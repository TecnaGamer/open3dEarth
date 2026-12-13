"""Initial seeding of the registry from the code (R0). Writes only when the data files do not exist (`--seed`); afterwards the
registry is maintained by hand and `registry harvest` is a read-only report of what is missing."""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import registry as R

_FORMAT = re.compile(r"VERSION|SCHEMA|MAGIC|FORMAT|ENCODING|^_?PREC$|_PREC$")
_MATH = re.compile(r"^_?(PI|TWO_PI|HALF_PI|E|EPS\w*|SQRT\w*|DEG2RAD|RAD2DEG|\w*_EPS)$")
_INVARIANT = re.compile(r"^(GATE_T_MM|GATE_T)$")
# constants worth exposing first (design EDIT-16 section 1): promoted from legacy to registered knobs
# symbol -> (type, default, bounds, doc); bounds are curated, the default must equal the in-code value (test checks)
_PROMOTE = {
    "compiler/real/buildings_detail.py:FACADE_BAY_MM": ("int", 2400, {"min": 1200, "max": 6000},
                                                        "window bay spacing of the procedural facade grid, mm (ESTIMATE)"),
    "compiler/adapters/beamng/facade.py:CLEAR_ABOVE_GROUND_M": ("float", 2.5, {"min": 1.5, "max": 5.0},
                                                                "overhead facade protrusions: minimum underside height above ground, m"),
}


def _type_of(vals) -> str:
    ts = {("bool" if isinstance(v, bool) else "int" if isinstance(v, int) else "float" if isinstance(v, float)
           else "str" if isinstance(v, str) else "list" if isinstance(v, list) else "dict" if isinstance(v, dict) else "?")
          for v in vals if v is not None}
    if ts <= {"int", "float"} and "float" in ts:
        return "float"
    return ts.pop() if len(ts) == 1 else "str" if not ts else "float" if ts <= {"int", "float"} else "str"


def classify_constant(sym: str):
    name = sym.rsplit(":", 1)[1]
    if _INVARIANT.match(name):
        return "exempt", "invariant"
    if _FORMAT.search(name):
        return "exempt", "format"
    if _MATH.match(name):
        return "exempt", "math"
    return "legacy", None


def seed(root: Path = R.REPO, out: Path = R.HERE) -> dict:
    sc, rk = R.scan(root), R.region_keys(root)
    region_vals = {}
    for f in sorted((root / "compiler/real/regions").glob("*.json")):
        try:
            d = json.loads(f.read_text())
        except Exception:
            continue
        for k, v in (d.get("params") or {}).items() if isinstance(d, dict) else ():
            region_vals.setdefault(k, []).append(v)
    core, adapters = [], {}
    for key in sorted(set(sc["params"]) | set(rk)):
        info = sc["params"].get(key, {"readers": [], "defaults": []})
        readers = info["readers"]
        vals = region_vals.get(key, [])
        defaults = [d for d in info["defaults"] if d is not None]
        distinct = {json.dumps(d, sort_keys=True) for d in defaults}
        default = defaults[0] if len(distinct) == 1 else None
        typ = _type_of(vals + defaults)
        ad_only = bool(readers) and all(R.is_adapter(r) for r in readers)
        owner = sorted({r for r in readers})[0] if readers else "compiler/real/regions"
        k = {"id": key, "kind": "param", "type": typ, "default": default, "bounds": None, "scope": ["region"],
             "owner": owner, "status": "seeded",
             "doc": "seeded by R0 harvest; bounds and description not yet curated"
                    + ("" if len(distinct) <= 1 else f"; code defaults differ by reader ({len(distinct)} distinct)")}
        if ad_only:
            adapters.setdefault(R.adapter_name(readers[0]), []).append(k)
        else:
            core.append(k)
    exempt, legacy = {}, []
    for sym in sc["constants"]:
        if sym in _PROMOTE:
            continue
        kind, why = classify_constant(sym)
        if kind == "exempt":
            exempt[sym] = why
        else:
            legacy.append(sym)
    for sym, (typ, dflt, bounds, doc) in _PROMOTE.items():
        if sym in sc["constants"]:
            rel, name = sym.split(":")
            k = {"id": (f"adapter.{R.adapter_name(rel)}.{name}" if R.is_adapter(rel) else f"const.{name}"), "kind": "constant",
                 "type": typ, "default": dflt, "bounds": bounds, "scope": ["region"], "owner": rel, "status": "curated",
                 "doc": doc, "symbol": sym}
            (adapters.setdefault(R.adapter_name(rel), []) if R.is_adapter(rel) else core).append(k)
    reg = {"schema": R.SCHEMA, "core": core, "adapters": dict(sorted(adapters.items()))}
    cons = {"exempt": dict(sorted(exempt.items())), "legacy": sorted(legacy)}
    out.mkdir(exist_ok=True)
    (out / "registry.json").write_bytes(R.canon(reg))
    (out / "constants.json").write_bytes(R.canon(cons))
    (out / "ratchet.json").write_bytes(R.canon({"legacy_count": len(legacy)}))
    (out / "registry.pin").write_text(R.digest(reg, cons) + "\n")
    return {"core": len(core), "adapters": {a: len(v) for a, v in adapters.items()}, "exempt": len(exempt), "legacy": len(legacy)}
