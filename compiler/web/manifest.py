"""Format-2 identity. The only derived index field is top-level build.

Hash compact UTF-8 JSON. Keys sort by UTF-16 code units, strings use JSON
escapes without ASCII folding or Unicode normalization, arrays keep order.
Numbers are finite binary64 in the safe integer range, printed as in
JSON.stringify (shortest round trip, fixed from 1e-6, either zero as 0).
The full digest lives only in the pointer, so no nested key is exempt.
"""
from __future__ import annotations

import hashlib
import json
import re
from decimal import Decimal


def _number(n):
    if not -2**53 < n < 2**53:
        raise ValueError("nonfinite or unsafe manifest number")
    if isinstance(n, int) or n.is_integer():
        return str(int(n))
    s = repr(float(n))
    if "e" not in s:
        return s
    if abs(n) >= 1e-6:
        return format(Decimal(s), "f")
    digits, exponent = s.split("e")
    return digits + "e" + str(int(exponent))


def _encode(value):
    if isinstance(value, dict):
        if not all(isinstance(k, str) for k in value):
            raise ValueError("non-string manifest key")
        keys = sorted(value, key=lambda k: k.encode("utf-16-be"))
        return "{" + ",".join(_encode(k) + ":" + _encode(value[k]) for k in keys) + "}"
    if isinstance(value, (list, tuple)):
        return "[" + ",".join(map(_encode, value)) + "]"
    if isinstance(value, str) or value is None or isinstance(value, bool):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, (int, float)):
        return _number(value)
    raise ValueError("non-JSON manifest value")


def canonical(index: dict) -> bytes:
    """Canonical identity bytes of a complete index or one awaiting its build ID."""
    return _encode({k: v for k, v in index.items() if k != "build"}).encode("utf-8")


def digest(value) -> str:
    """Digest a JSON input in full, including any key named build."""
    return hashlib.sha256(_encode(value).encode("utf-8")).hexdigest()


def loads(data: bytes):
    def unique(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ValueError("duplicate JSON key")
        return obj
    return json.loads(data.decode("utf-8"), object_pairs_hook=unique)


def pointer(index):
    sha = hashlib.sha256(canonical(index)).hexdigest()
    return {"build": sha[:16], "manifest_sha256": sha}


def seal(index, materials, frame, crs_epsg, cell_m, daylight, store_plan_sha256=None, water_only=None, no_terrain=None):
    """Finish the index after all tile locations, dependencies and hints are final."""
    index["manifest"] = {
        "version": 1, "frame": frame, "crs_epsg": crs_epsg, "cell_m": cell_m,
        "materials_sha256": hashlib.sha256(materials).hexdigest(),
        "daylight_sha256": digest(daylight), "store_plan_sha256": store_plan_sha256,
    }
    if water_only is not None:
        index["manifest"]["water_only"] = sorted(water_only)
    if no_terrain is not None:
        index["manifest"]["no_terrain"] = sorted(no_terrain)
    pin = pointer(index)
    index["build"] = pin["build"]
    return pin


def verify(index, latest, base, materials, cell_m):
    """Verify all independent references, including the suffix beyond the URL prefix."""
    pin = pointer(index)
    if (latest != pin or index["build"] != pin["build"] or base.name != pin["build"]
            or index["area"] != base.parent.name):
        raise ValueError("manifest pointer, path or digest mismatch")
    meta = index["manifest"]
    if ("manifest_sha256" in index or index["schema"] != "o3e.web.index"
            or type(index["version"]) is not int or index["version"] != 1
            or type(meta["version"]) is not int or meta["version"] != 1
            or not re.fullmatch(r"sha256:[0-9a-f]{64}", meta["frame"])
            or type(meta["crs_epsg"]) is not int or meta["crs_epsg"] <= 0 or meta["cell_m"] != cell_m
            or not re.fullmatch(r"[0-9a-f]{64}", meta["daylight_sha256"])
            or (meta["store_plan_sha256"] is not None and
                not re.fullmatch(r"[0-9a-f]{64}", meta["store_plan_sha256"]))):
        raise ValueError("invalid manifest metadata")
    if index["materials"] != "materials.json" or meta["materials_sha256"] != hashlib.sha256(materials).hexdigest():
        raise ValueError("manifest material digest mismatch")
