"""WEB-1 scans. Every published file passes these, or the site is not written (build.py) and `scan-site` exits 1.

  scan_tile     one tile (GLB bytes): denylist text rule on the JSON (export_package.FoldedDenylist: NFKC + case fold, escaped
                spellings decoded), public-text patterns (tools/check_public_text.py), closed container subset (gltf.read_tile),
                and the zone rule: no triangle of a non-base material meets Z (zone.py).
  scan_library  the shared material library: base materials are flat (no texture), every texture path is a library file.
  open_only_problems  the build report of the level: no PRIVATE-class fact, no non-open input section (fail closed).
  scan_site     all of the above over a written site directory, plus every text file and the start views.
Messages are fixed text plus file names inside the site; never denylist content."""
from __future__ import annotations

import importlib.util
import json
import zlib
from pathlib import Path

import numpy as np

from . import gltf
from .zone import BASE_PREFIX

REPO = Path(__file__).resolve().parents[2]
TEXT_SUFFIXES = {".html", ".js", ".json", ".css", ".txt", ".md"}
# report sections that carry inputs whose terms are not open unless the section itself says licence_class OPEN
NEEDS_OPEN_CLASS = ("waterfront", "plaza_paving")
REFUSED_SECTIONS = ("roof_colour", "ortho")          # imagery-derived (MD iMAP 3/6-inch: no redistribution; aerial photo)


class ScanError(ValueError):
    """a published file fails a scan (fixed text + site-relative name)"""


_PT = None


def _public_text_patterns():
    global _PT
    if _PT is None:
        spec = importlib.util.spec_from_file_location("o3e_check_public_text", REPO / "tools" / "check_public_text.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _PT = (mod.PATTERNS, mod.ALLOW)
    return _PT


def public_text_problems(text: str) -> list:
    """tools/check_public_text.py rules, applied to a string: -> [(line, rule name)] (no matched text: callers print names)"""
    pats, allow = _public_text_patterns()
    out = []
    for n, line in enumerate(text.splitlines(), 1):
        for name, rx in pats:
            m = rx.search(line)
            if m and not allow.search(m.group(0)):
                out.append((n, name))
    return out


def folded(deny):
    from ..ops.export_package import FoldedDenylist
    return FoldedDenylist.of(deny)


def text_denied(deny, data) -> bool:
    if deny is None:
        return False
    f = folded(deny)
    if f.text_denied(data):
        return True
    if isinstance(data, (bytes, bytearray)):
        try:
            return f.obj_denied(json.loads(bytes(data)))
        except (ValueError, RecursionError):
            return False
    return False


# ---- tiles --------------------------------------------------------------------------------------------------------------
def scan_tile(glb: bytes, zone, deny, library: dict, name="tile") -> dict:
    js, doc, _ = gltf.split(glb)
    if text_denied(deny, js):
        raise ScanError(f"{name}: contains a denied identifier")
    if public_text_problems(js.decode("utf-8", "replace")):
        raise ScanError(f"{name}: fails the public-text check")
    try:
        prims = gltf.read_tile(glb)
    except gltf.TileError as e:
        raise ScanError(f"{name}: {e}") from None
    tris = 0
    for mat, pos, tri in prims:
        if mat not in library:
            raise ScanError(f"{name}: material not in the shared library")
        tris += len(tri)
        if mat.startswith(BASE_PREFIX) or zone is None or zone.empty:
            continue
        xy = np.stack([pos[:, 0], -pos[:, 2]], axis=1)[tri]          # glTF (e, u, -n) -> level (e, n)
        if zone.tri_hits(xy).any():
            raise ScanError(f"{name}: non-base geometry inside the private zone")
    return {"triangles": tris}


def scan_library(library: dict, site: Path | None = None) -> None:
    for name, m in library.items():
        maps = m.get("maps") or {}
        if name.startswith(BASE_PREFIX) and maps:
            raise ScanError("a public-base material carries a texture")
        for v in maps.values():
            if not (isinstance(v, str) and v.startswith("materials/") and "/" not in v[len("materials/"):]):
                raise ScanError("a material texture path is not a library file")
            if site is not None and not (site / v).is_file():
                raise ScanError("a material texture is missing from the site")


# ---- the open-only gate over the level's build report ------------------------------------------------------------------
def open_only_problems(report: dict, layouts=None) -> list:
    """-> list of fixed-text problems; empty = the level was built from open-class facts only (as far as the report and the
    facade layouts state; an input the report does not describe cannot be judged here: build.py also runs
    attribution.build(distributable=True))."""
    probs = []

    def walk(o, path):
        if isinstance(o, dict):
            for k, v in o.items():
                if k in ("licence_class", "fact_class", "content_licence_class") and v != "OPEN":
                    probs.append(f"{path}.{k} is not OPEN")
                walk(v, f"{path}.{k}" if not k.startswith("f-") else f"{path}.*")
        elif isinstance(o, list):
            for v in o:
                walk(v, path + "[]")
        elif isinstance(o, str) and o.strip().upper() == "PRIVATE":
            probs.append(f"{path} names a PRIVATE class")

    walk(report, "report")
    if layouts is not None:
        walk(layouts, "layouts")
    for k in REFUSED_SECTIONS:
        if k in report:
            probs.append(f"report.{k}: input not open for redistribution")
    for k in NEEDS_OPEN_CLASS:
        if k in report and report[k].get("licence_class") != "OPEN":
            probs.append(f"report.{k}: input without an OPEN licence class")
    pav = report.get("pavilions") or {}
    if isinstance(pav, dict) and pav.get("facts") and (pav["facts"] or {}).get("licence_class") != "OPEN":
        probs.append("report.pavilions.facts: observed facts without an OPEN licence class")
    obs = (report.get("facades") or {}).get("observations")
    if obs and obs.get("open_only") is not True:
        probs.append("report.facades.observations: not loaded open-only")
    hf = report.get("height_facts")
    if hf and hf.get("open_only") is not True:
        probs.append("report.height_facts: not loaded open-only")
    return sorted(set(probs))


# ---- the whole site ----------------------------------------------------------------------------------------------------
def read_pack(data: bytes) -> dict:
    """pack layout: b"O3P1" + uint32 header length + header JSON {"tiles": {id: [offset, length]}} + zlib streams"""
    if data[:4] != b"O3P1":
        raise ScanError("pack without its magic")
    n = int.from_bytes(data[4:8], "little")
    head = json.loads(data[8:8 + n])
    out = {}
    for tid, (o, ln) in head["tiles"].items():
        out[tid] = zlib.decompress(data[o:o + ln])
    return out


def scan_site(site: Path, zone, deny, vendor_ok=("vendor/",)) -> dict:
    site = Path(site)
    stats = {"tiles": 0, "pack_tiles": 0, "text_files": 0, "triangles": 0}
    idx_paths = sorted(site.glob("tiles/*/*/index.json"))
    if not idx_paths:
        raise ScanError("site without a tile index")
    for ip in idx_paths:
        index = json.loads(ip.read_text())
        base = ip.parent
        library = json.loads((base / "materials.json").read_text())
        scan_library(library, site)
        for v in index.get("views", []):
            if zone is not None and not zone.point_clear(v["target"][0], v["target"][1]) \
                    or zone is not None and not zone.point_clear(v["eye"][0], v["eye"][1]):
                raise ScanError("a start view lies near the private zone")
        seen = {}
        for node in index["nodes"]:
            raw = zlib.decompress((base / node["file"]).read_bytes())
            stats["triangles"] += scan_tile(raw, zone, deny, library, node["id"])["triangles"]
            stats["tiles"] += 1
            seen[node["id"]] = raw
        for pp in sorted(base.glob("packs/*.o3p")):
            for tid, raw in read_pack(pp.read_bytes()).items():
                if seen.get(tid) != raw:
                    raise ScanError(f"{pp.name}: pack tile differs from the scanned tile file")
                stats["pack_tiles"] += 1
        if stats["pack_tiles"] != stats["tiles"]:
            raise ScanError("pack tiles and tile files differ in number")
    for p in sorted(site.rglob("*")):
        if not p.is_file() or p.suffix not in TEXT_SUFFIXES:
            continue
        rel = p.relative_to(site).as_posix()
        data = p.read_bytes()
        if text_denied(deny, data):
            raise ScanError(f"{rel}: contains a denied identifier")
        if not rel.startswith(tuple(vendor_ok)) and public_text_problems(data.decode("utf-8", "replace")):
            raise ScanError(f"{rel}: fails the public-text check")
        stats["text_files"] += 1
    return stats
