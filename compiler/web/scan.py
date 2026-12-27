"""WEB-1 scans. Every published file passes these, or the site is not written (build.py) and `scan-site` exits 1.

  scan_tile     one tile (GLB bytes): denylist text rule on the JSON (export_package.FoldedDenylist: NFKC + case fold, escaped
                spellings decoded), public-text patterns (tools/check_public_text.py), closed container subset (gltf.read_tile),
                and the zone rule: no triangle of a non-base material meets Z (zone.py).
  scan_library  the shared material library: base materials are flat (no texture), every texture path is a library file.
  open_only_problems  the build report of the level: no PRIVATE-class fact, no non-open input section (fail closed), except
                the sections the caller accepts by name (WEB-4: owner decision; attribution.py then requires a reviewed
                entry with credits for each, compiler/terms/level_sections.json).
WEB-4: the zone rule and the start-view distance rule apply only when a zone is given (build privacy_zone "on"); by default
the zone is empty and the denylist text rule + public-text rule are the privacy gate.
  scan_site     all of the above over a written site directory, plus every text file and the start views.
Messages are fixed text plus file names inside the site; never denylist content."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import re
import zlib
from pathlib import Path

import numpy as np

from . import gltf
from .zone import BASE_PREFIX

REPO = Path(__file__).resolve().parents[2]
FRAME_REQUIRES = "o3e-facade-frame@1"
TEXT_SUFFIXES = {".html", ".js", ".json", ".css", ".txt", ".md", ".mjs"}
# report sections that carry inputs whose terms are not open unless the section itself says licence_class OPEN
NEEDS_OPEN_CLASS = ("waterfront", "plaza_paving")
REFUSED_SECTIONS = ("roof_colour", "ortho")          # imagery-derived (MD iMAP 3/6-inch: no redistribution; aerial photo)
RELEASE_ID_NAMESPACES = ("wall",)   # fact ids naming parts of the release itself (facade.RELEASE_ID_NAMESPACES)


def section_get(report: dict, name: str):
    """WEB-5: a report section by dotted name ("pavilions.facts"); None when absent."""
    o = report
    for part in name.split("."):
        if not isinstance(o, dict) or part not in o:
            return None
        o = o[part]
    return o


def _without_section(report: dict, name: str) -> dict:
    head, _, rest = name.partition(".")
    if head not in report:
        return report
    if not rest:
        return {k: v for k, v in report.items() if k != head}
    sub = report[head]
    return dict(report, **{head: _without_section(sub, rest)}) if isinstance(sub, dict) else report


def fact_accepted(f, keys) -> bool:
    """WEB-5: a facade fact accepted by owner decision: every id it cites outside the release namespaces names an
    accepted fact-source key (and it cites at least one). A fact citing any other key is not accepted."""
    if not (keys and isinstance(f, dict)):
        return False
    ns = {n for n, sep, _ in (str(i).partition(":") for i in f.get("ids") or []) if sep and n not in RELEASE_ID_NAMESPACES}
    return bool(ns) and ns <= set(keys)


def _strip_accepted_facts(report: dict, layouts, keys):
    """-> (report, layouts) copies without the accepted non-OPEN facts, the accepted source records and the credit
    entries that name only accepted facts; plus the problems the acceptance itself finds."""
    report = json.loads(json.dumps(report))
    probs = []
    fac = report.get("facades") if isinstance(report.get("facades"), dict) else {}
    texts_kept, texts_acc = set(), set()
    for b in (fac.get("buildings") or {}).values():
        obs = b.get("observed") if isinstance(b, dict) else None
        if not isinstance(obs, dict):
            continue
        for name in list(obs):
            f = obs[name]
            if isinstance(f, dict) and f.get("licence_class") != "OPEN" and fact_accepted(f, keys):
                texts_acc.add(f.get("source"))
                del obs[name]
            elif isinstance(f, dict):
                texts_kept.add(f.get("source"))
    o = fac.get("observations")
    if isinstance(o, dict):
        src = o.get("sources") or {}
        for k in keys:
            if isinstance(src, dict):
                src.pop(k, None)
        cr = o.get("credits")
        if isinstance(cr, list):
            o["credits"] = [c for c in cr if not (isinstance(c, dict) and c.get("source") in texts_acc
                                                  and c.get("source") not in texts_kept)]
        o.pop("open_only", None)               # judged by what is left (the walk), not by the adapter switch
    hf = report.get("height_facts")
    if isinstance(hf, dict) and hf.get("open_only") is not True:
        if set((hf.get("facts_kept") or {})) - {"OPEN"}:
            probs.append("report.height_facts: non-OPEN height facts (not covered by an accepted fact source)")
        hf["open_only"] = True
    if layouts is not None:
        layouts = json.loads(json.dumps(layouts))
        for x in layouts.get("layouts") or [] if isinstance(layouts, dict) else []:
            obs = x.get("observed") if isinstance(x, dict) else None
            if isinstance(obs, dict):
                for name in [n for n, f in obs.items() if isinstance(f, dict) and f.get("licence_class") != "OPEN"
                             and fact_accepted(f, keys)]:
                    del obs[name]
    return report, layouts, probs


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


# ---- WEB-3 generic zone core (research/places/web3/DESIGN_NOTES.md B) --------------------------------------------------------
GENERIC_TOL_M = 0.005        # tile quantisation moves a vertex by <= half a step (about 1.1 mm for a 140 m tile)
FAR_M = 150.0                # "far from Z": a triangle whose box lies this far outside Z's bounds (> EDGE_BAND_M + margin)
# report sections that carry per-building OBSERVED facts or non-public inputs: none may exist in the generic level
GENERIC_FORBIDDEN = ("building_shapes", "height_facts", "roof_colour", "ortho", "street", "waterfront", "plaza_paving",
                     "pavilions")


def generic_problems(report: dict, layouts) -> list:
    """-> fixed-text problems; empty = the level may supply the zone core: open-only, and no per-building observed fact of
    any class (facade observations, lidar shapes, height facts, observed roof elements, pavilion facts/order, replacements),
    every facade layout INVENTED"""
    probs = list(open_only_problems(report, layouts))
    for k in GENERIC_FORBIDDEN:
        if report.get(k):
            probs.append(f"report.{k}: per-building facts or non-public input in the generic level")
    if (report.get("facades") or {}).get("observations"):
        probs.append("report.facades.observations: observed facade facts in the generic level")
    if report.get("replaced_features"):
        probs.append("report.replaced_features: replaced features in the generic level")
    re_ = report.get("roof_elements") or {}
    if re_ and (re_.get("observations") or (re_.get("buildings_by_source") or {}).get("observed")):
        probs.append("report.roof_elements: observed roof elements in the generic level")
    if layouts is None:
        probs.append("generic level without facade layouts")
    else:
        lays = layouts.get("layouts", {})
        for rec in (lays.values() if isinstance(lays, dict) else lays):
            src = str(rec.get("source", ""))
            if not src.startswith("INVENTED") or "OBSERVED" in src.upper() or rec.get("observed"):
                probs.append("layouts: a facade layout that is not INVENTED")
                break
    return sorted(set(probs))


class GenericRef:
    """the triangles of the generic level that meet Z (level metres, by material): the scanner's proof that a look triangle
    inside Z is generic (same material, every vertex within GENERIC_TOL_M, any vertex order)"""

    P = np.array([1000003, 2654435761, 40503, 97], np.int64)

    def __init__(self, tris_by_mat: dict, tol_m: float = GENERIC_TOL_M):
        self.tol = tol_m
        self.cell = 0.01
        self.codes = {m: i for i, m in enumerate(sorted(tris_by_mat))}
        keys, verts = [], []
        for m, t in tris_by_mat.items():
            t = np.asarray(t, np.float64).reshape(-1, 3, 3)
            if not len(t):
                continue
            keys.append(self._key(np.full(len(t), self.codes[m]), self._cells(t)))
            verts.append(t)
        self.n = int(sum(len(v) for v in verts))
        self.alias = {}              # tile material -> generic materials it stands for (build.generic_alias; tint only)
        if keys:
            k, v = np.concatenate(keys), np.concatenate(verts)
            o = np.argsort(k, kind="stable")
            self.k, self.v = k[o], v[o]
        else:
            self.k, self.v = np.zeros(0, np.int64), np.zeros((0, 3, 3))

    @property
    def materials(self) -> set:
        return set(self.codes) | set(self.alias)

    def _cells(self, t):
        return np.floor(t.mean(axis=1) / self.cell).astype(np.int64)

    def _key(self, code, c):
        return code * self.P[0] + c[:, 0] * self.P[1] + c[:, 1] * self.P[2] + c[:, 2] * self.P[3]

    def covers(self, mat: str, tris_lvl: np.ndarray, probe: int = 8) -> np.ndarray:
        import itertools
        t = np.asarray(tris_lvl, np.float64).reshape(-1, 3, 3)
        out = np.zeros(len(t), bool)
        names = sorted(({mat} & set(self.codes)) | set(self.alias.get(mat, ())))
        if not names or not len(self.k) or not len(t):
            return out
        if len(names) > 1:
            for nm in names:
                rest = ~out
                out[rest] = self._covers1(nm, t[rest], probe)
            return out
        return self._covers1(names[0], t, probe)

    def _covers1(self, mat, t, probe):
        import itertools
        out = np.zeros(len(t), bool)
        if mat not in self.codes or not len(t):
            return out
        code = np.full(len(t), self.codes[mat])
        c = self._cells(t)
        perms = [list(p) for p in itertools.permutations(range(3))]
        r = int(math.ceil(self.tol / self.cell))
        for dx in range(-r, r + 1):
            for dy in range(-r, r + 1):
                for dz in range(-r, r + 1):
                    todo = np.nonzero(~out)[0]
                    if not len(todo):
                        return out
                    k = self._key(code[todo], c[todo] + np.array([dx, dy, dz]))
                    pos = np.searchsorted(self.k, k)
                    for j in range(probe):
                        q = np.minimum(pos + j, len(self.k) - 1)
                        ok = (pos + j < len(self.k)) & (self.k[q] == k)
                        if not ok.any():
                            break
                        cand = self.v[q]
                        d = np.min([np.abs(cand[:, p] - t[todo]).max(axis=(1, 2)) for p in perms], axis=0)
                        out[todo[ok & (d <= self.tol)]] = True
        return out


def check_markers(zone_mats: set, far_mats: set) -> None:
    """no revealing marker: every material drawn inside Z is also drawn far from Z (no name exists only near the zone)"""
    if set(zone_mats) - set(far_mats):
        raise ScanError("a material is used only near the private zone")


# ---- tiles --------------------------------------------------------------------------------------------------------------
def scan_tile(glb: bytes, zone, deny, library: dict, name="tile", generic: GenericRef | None = None,
              marks: dict | None = None) -> dict:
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
        if zone is None or zone.empty:
            continue
        xy = np.stack([pos[:, 0], -pos[:, 2]], axis=1)[tri]          # glTF (e, u, -n) -> level (e, n)
        if marks is not None:                                          # WEB-3: where each material is drawn
            x0, y0, x1, y1 = zone.geom.bounds
            lo, hi = xy.min(axis=1), xy.max(axis=1)
            far = (hi[:, 0] < x0 - FAR_M) | (lo[:, 0] > x1 + FAR_M) | (hi[:, 1] < y0 - FAR_M) | (lo[:, 1] > y1 + FAR_M)
            if far.any():
                marks.setdefault("far", set()).add(mat)
        if mat.startswith(BASE_PREFIX) and generic is None:
            continue
        hit = zone.tri_hits(xy)
        if not hit.any():
            continue
        if marks is not None:
            marks.setdefault("zone", set()).add(mat)
        if mat.startswith(BASE_PREFIX):
            continue
        if generic is None:
            raise ScanError(f"{name}: non-base geometry inside the private zone")
        lvl = np.stack([pos[:, 0], -pos[:, 2], pos[:, 1]], axis=1)[tri[hit]]
        if mat not in generic.materials or not generic.covers(mat, lvl).all():
            raise ScanError(f"{name}: geometry inside the private zone that is not from the generic level")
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
def open_only_problems(report: dict, layouts=None, accept=(), accept_fact_sources=()) -> list:
    """-> list of fixed-text problems; empty = the level was built from open-class facts only (as far as the report and the
    facade layouts state; an input the report does not describe cannot be judged here: build.py also runs
    attribution.build(distributable=True)). accept (WEB-4): top-level report sections accepted by owner decision although
    their input is not OPEN class (skipped here; attribution.build(sections=...) must then accept each one with credits).
    Only sections a reviewed entry could cover may be named: never a refused section (imagery) or the facade facts.
    WEB-5: dotted names reach nested sections ("pavilions.facts"). accept_fact_sources: facade fact-source keys accepted
    by owner decision (e.g. "mapillary"): a non-OPEN fact whose ids cite only accepted keys is skipped (report and
    layouts), with its source record and credits; then the observations need not be loaded open-only. Every other
    non-OPEN fact (another key, mixed keys) still fails; attribution.build(accept_fact_sources=...) must accept the keys."""
    accept = tuple(accept or ())
    keys = tuple(accept_fact_sources or ())
    bad = [k for k in accept if k.split(".")[0] in REFUSED_SECTIONS or k in ("facades", "height_facts", "building_shapes")
           or k.split(".")[0] in ("facades", "height_facts", "building_shapes")]
    if bad:
        return [f"accept names a section that cannot be accepted here: {k}" for k in bad]
    if any(not isinstance(k, str) or not k or ":" in k or k in RELEASE_ID_NAMESPACES for k in keys):
        return ["accept_fact_sources names an invalid fact-source key"]
    for k in accept:
        report = _without_section(report, k)
    probs = []
    if keys:
        report, layouts, probs = _strip_accepted_facts(report, layouts, keys)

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
    if obs and obs.get("open_only") is not True and not keys:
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


def check_facade_frame(nid, frame):
    """Column-major glTF chunk-to-site placement, shared by both formats and the writer."""
    try:
        valid = isinstance(frame, list) and len(frame) == 16 and all(
            type(v) in (int, float) and math.isfinite(v) for v in frame)
    except OverflowError:  # JSON integers outside binary64
        valid = False
    if not valid:
        raise ScanError(f"{nid}: facade frame is not 16 finite numbers")
    m = np.asarray(frame, np.float64).reshape(4, 4).T
    r = m[:3, :3]
    # Bound entries before multiplying to avoid overflow on malformed input.
    if (frame[3::4] != [0, 0, 0, 1] or np.abs(r).max() > 1 + 1e-9
            or np.abs(r @ r.T - np.eye(3)).max() > 1e-9 or np.linalg.det(r) <= 0):
        raise ScanError(f"{nid}: facade frame is not a rigid motion")


def scan_facades(site: Path, base: Path, index: dict, zone, deny) -> int:
    """INSTR-3: the facade instruction objects of one build (research/places/instr3/DESIGN_NOTES.md). Every object named by
    an L2 node exists, and nothing else is in f/; brotli decodes; the O3I container validates (CRC, raw sha256, root);
    the root digest, stored and raw sizes equal the index; only FACD, BSHL, FMAT (critical) and IDS (ancillary) chunks, one
    of each critical type; the denylist TEXT rule on every payload and decoded record and the public-text patterns on the
    decoded records; the reader's expander tables are the pinned file; with a zone, no expanded triangle meets it.
    -> number of objects. Fails closed (ScanError, fixed text + site-relative names)."""
    import tempfile
    from ..instr import container as K
    from ..instr import facade_file as F
    from ..instr import records as R
    from ..instr.codec import InstrError
    from . import facades as FC
    framed = [n for n in index["nodes"] if "fac" in n and "frame" in n["fac"]]
    want = [FC.REQUIRES] + ([FRAME_REQUIRES] if framed else [])
    have = [r for r in index.get("requires") or [] if r != "o3e-geom-o3i@1"]       # INSTR-4 geometry objects: scan_geoms
    if have != want or "facades" not in index:
        raise ScanError("index: facade objects without the facades block and requirement")
    for n in framed:
        check_facade_frame(n["id"], n["fac"]["frame"])
    fb = index["facades"]
    tab = site / fb["tables"]
    if not tab.is_file() or hashlib.sha256(tab.read_bytes()).hexdigest() != fb["tables_sha256"]:
        raise ScanError(f"{fb['tables']}: not the pinned expander tables")
    for name in FC.SITE_JS:
        if not (site / FC.SITE_DIR / name).is_file():
            raise ScanError(f"{FC.SITE_DIR}/{name}: missing reader file")
    named = {n["fac"]["file"]: n for n in index["nodes"] if "fac" in n}
    if any(n["lvl"] != 2 for n in named.values()):
        raise ScanError("a facade object on a non-L2 tile")
    on_disk = {p.relative_to(base).as_posix() for p in (base / "f").rglob("*") if p.is_file()} if (base / "f").exists() else set()
    if on_disk != set(named):
        raise ScanError("facade objects on disk and in the index differ")
    known = frozenset(FC.ALLOWED_TYPES)
    with tempfile.TemporaryDirectory(prefix="o3e_fac_scan_") as td:
        pairs = [(base / f, Path(td) / f"{i}.o3i") for i, f in enumerate(sorted(named))]
        try:
            FC.brotli(pairs, "decompress")
        except FC.FacadeError:
            raise ScanError("a facade object is not a valid brotli stream") from None
        for (src, dst), f in zip(pairs, sorted(named)):
            n, buf = named[f], dst.read_bytes()
            rel = src.relative_to(site).as_posix()
            if src.stat().st_size != n["fac"]["bytes"] or len(buf) != n["fac"]["raw"]:
                raise ScanError(f"{rel}: size differs from the index")
            try:
                t = K.read(buf, known)
            except InstrError:
                raise ScanError(f"{rel}: invalid instruction container") from None
            if t["root"].hex() != n["fac"]["root"]:
                raise ScanError(f"{rel}: not the object the index names (root digest)")
            types = [c["type"] for c in t["chunks"]]
            if any(c["type"] in FC.CRITICAL_TYPES and not c["flags"] & K.CRITICAL for c in t["chunks"]) or \
                    sorted(x for x in types if x in FC.CRITICAL_TYPES) != sorted(FC.CRITICAL_TYPES):
                raise ScanError(f"{rel}: facade chunks missing, doubled or not critical")
            if f"2_{t['chunks'][0]['x']}_{t['chunks'][0]['y']}" != n["id"] or \
                    any((c["level"], c["x"], c["y"]) != (2, t["chunks"][0]["x"], t["chunks"][0]["y"]) for c in t["chunks"]):
                raise ScanError(f"{rel}: chunks not keyed to their L2 tile")
            try:
                F.text_gate([{"type": c["type"], "payload": c["payload"]} for c in t["chunks"]], deny)
            except F.DeniedText:
                raise ScanError(f"{rel}: contains a denied identifier") from None
            for c in t["chunks"]:
                if c["type"] != b"BSHL":
                    doc = json.dumps(R.decode_records(c["payload"]), ensure_ascii=False, sort_keys=True)
                    if text_denied(deny, doc.encode()) or public_text_problems(doc.replace("},", "},\n")):
                        raise ScanError(f"{rel}: decoded records fail the text rules")
            if zone is not None and not zone.empty:
                try:
                    F.scan_file(dst, zone)
                except InstrError:
                    raise ScanError(f"{rel}: an expanded facade meets the private zone") from None
    return len(named)


def scan_geoms(site: Path, base: Path, index: dict, library: dict, deny) -> int:
    """INSTR-4: the geometry instruction objects of one build (research/places/instr4/DESIGN_NOTES.md). The index names
    the requirement and the geoms block; the reader files are the pinned ones; every object named by a node exists and
    nothing else is in g/; brotli decodes; the O3I container validates (CRC, raw sha256, root); root, stored and raw sizes
    equal the index; only GEOM, GMAT, HGRD chunks, all critical, keyed to the node's (level, x, y), GEOM with GMAT; the
    denylist TEXT rule on every payload; material names exist in the library and pass the public-text check. -> objects"""
    import tempfile
    from ..instr import container as K
    from ..instr import geom_l0 as H
    from ..instr.codec import InstrError
    from . import facades as FC
    from . import geoms as GM
    if GM.REQUIRES not in (index.get("requires") or []) or "geoms" not in index:
        raise ScanError("index: geometry objects without the geoms block and requirement")
    for name, sha in sorted(index["geoms"].get("files", {}).items()):
        p = site / name
        if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest() != sha:
            raise ScanError(f"{name}: not the pinned geometry reader file")
    for name in GM.SITE_JS:
        if f"{GM.SITE_DIR}/{name}" not in index["geoms"].get("files", {}):
            raise ScanError(f"{GM.SITE_DIR}/{name}: geometry reader file not pinned")
    named = {n["geo"]["file"]: n for n in index["nodes"] if "geo" in n}
    on_disk = {p.relative_to(base).as_posix() for p in (base / "g").rglob("*") if p.is_file()} if (base / "g").exists() else set()
    if on_disk != set(named):
        raise ScanError("geometry objects on disk and in the index differ")
    known = frozenset(GM.ALLOWED_TYPES)
    with tempfile.TemporaryDirectory(prefix="o3e_geo_scan_") as td:
        pairs = [(base / f, Path(td) / f"{i}.o3i") for i, f in enumerate(sorted(named))]
        try:
            FC.brotli(pairs, "decompress")
        except FC.FacadeError:
            raise ScanError("a geometry object is not a valid brotli stream") from None
        for (src, dst), f in zip(pairs, sorted(named)):
            n, buf = named[f], dst.read_bytes()
            rel = src.relative_to(site).as_posix()
            if src.stat().st_size != n["geo"]["bytes"] or len(buf) != n["geo"]["raw"]:
                raise ScanError(f"{rel}: size differs from the index")
            try:
                t = K.read(buf, known)
            except InstrError:
                raise ScanError(f"{rel}: invalid instruction container") from None
            if t["root"].hex() != n["geo"]["root"]:
                raise ScanError(f"{rel}: not the object the index names (root digest)")
            types = [c["type"] for c in t["chunks"]]
            if any(not c["flags"] & K.CRITICAL for c in t["chunks"]) or len(set(types)) != len(types) or \
                    (b"GEOM" in types) != (b"GMAT" in types) or not types:
                raise ScanError(f"{rel}: geometry chunks missing, doubled or not critical")
            if any(f"{c['level']}_{c['x']}_{c['y']}" != n["id"] for c in t["chunks"]):
                raise ScanError(f"{rel}: chunks not keyed to their tile")
            names = []
            for c in t["chunks"]:
                if text_denied(deny, bytes(c["payload"])):
                    raise ScanError(f"{rel}: contains a denied identifier")
                try:
                    if c["type"] == b"GMAT":
                        names += json.loads(c["payload"].decode("utf-8"))
                    elif c["type"] == b"HGRD":
                        names += H.decode(c["payload"])[6]
                except (InstrError, ValueError):
                    raise ScanError(f"{rel}: unreadable material names") from None
            if any(not isinstance(x, str) or x not in library for x in names):
                raise ScanError(f"{rel}: a material not in the library")
            if public_text_problems("\n".join(names)):
                raise ScanError(f"{rel}: material names fail the public-text check")
    return len(named)


def _object_layout(index, expected_frames):
    """Validate placement and feature declarations before any file lookups."""
    from . import objects5 as O5
    ob = index.get("objects")
    framed = [n for n in index["nodes"] if "frame" in n.get("fac", {})]
    want = [O5.REQUIRES] + ([FRAME_REQUIRES] if framed else [])
    if index.get("requires") != want or not isinstance(ob, dict) or ob.get("format") != O5.FORMAT \
            or "facades" in index or "geoms" in index:
        raise ScanError("index: tile objects without exactly the format-2 block and requirement")
    # A duplicate would shadow one placement in the ID or file lookup.
    if len({n["id"] for n in index["nodes"]}) != len(index["nodes"]):
        raise ScanError("index: duplicate format-2 node ID")
    for n in framed:
        check_facade_frame(n["id"], n["fac"]["frame"])
    if expected_frames is not None and {n["id"]: n["fac"]["frame"] for n in framed} != expected_frames:
        raise ScanError("index: facade frames differ from the source chunks")
    for n in index["nodes"]:
        if "frame" in n.get("geo", {}) or "frame" in n or "frame" in n.get("obj", {}):
            raise ScanError(f"{n['id']}: frame outside the facade part")
    named = {n["obj"]["file"]: n for n in index["nodes"] if "obj" in n}
    if len(named) != sum("obj" in n for n in index["nodes"]):
        raise ScanError("index: duplicate format-2 object file")
    return ob, named


def scan_objects(site: Path, base: Path, index: dict, library: dict, zone, deny, *, budget=None,
                 expected_frames=None) -> dict:
    """INSTR-5 (format 2): ONE instruction object per tile o/<lvl>_<x>_<y>.o3i.br (research/places/instr5/DESIGN_NOTES.md).
    The index requires format 2 and additionally the frame token iff a facade has a rigid placement.
    During stitch, expected_frames pins those placements by node ID to the source stores, including cache hits.
    The reader files are the pinned ones; no
    INSTR-3/4 object folder or per-part file is left; every object named by a node exists and nothing else is in o/;
    brotli decodes; the container validates (CRC, raw sha256, root) and root, stored and raw sizes equal the index; every
    chunk is keyed to the node's (level, x, y), no type twice, only known types; the facade set (FACD, BSHL, FMAT critical,
    IDS ancillary) exactly when the node names facades, GEO2 with GMAT (or HGRD) exactly when it names geometry; the
    denylist TEXT rule on every payload and the decoded facade records; material names in the library and public.
    -> {"objects", "facade_parts", "geometry_parts"}. Fails closed (ScanError)."""
    import tempfile
    from ..instr import container as K
    from ..instr import facade_file as F
    from ..instr import geom_l0 as H
    from ..instr import records as R
    from ..instr.codec import InstrError
    from . import facades as FC
    from . import objects5 as O5
    ob, named = _object_layout(index, expected_frames)
    if "bake" in ob:
        policy = ob["bake"]
        if (not isinstance(policy, dict) or type(policy.get("v")) is not int or policy["v"] != O5.BAKE["v"]
                or type(policy.get("max_groups")) is not int or policy["max_groups"] != O5.BAKE["max_groups"]):
            raise ScanError("index: invalid bake policy")
    if (base / "f").exists() or (base / "g").exists():
        raise ScanError("a format-2 build with INSTR-3/4 object folders")
    for name, sha in sorted(ob.get("files", {}).items()):
        p = site / name
        if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest() != sha:
            raise ScanError(f"{name}: not the pinned tile reader file")
    for name in O5.SITE_JS:
        if f"{O5.SITE_DIR}/{name}" not in ob.get("files", {}):
            raise ScanError(f"{O5.SITE_DIR}/{name}: tile reader file not pinned")
    if ob.get("worker") != f"{O5.SITE_DIR}/tile_worker.mjs":
        raise ScanError("index: the tile worker is not the pinned one")
    for n in index["nodes"]:
        if any("file" in n.get(k, {}) or "root" in n.get(k, {}) for k in ("fac", "geo")):
            raise ScanError(f"{n['id']}: a per-part object in a format-2 build")
        if "bake" in n.get("obj", {}):
            hint = n["obj"]["bake"]
            if ("bake" not in ob or not isinstance(hint, dict) or type(hint.get("fits")) is not bool
                    or type(hint.get("layout")) is not int or hint["layout"] not in (0, 2)
                    or (hint["layout"] == 2 and not hint["fits"])):
                raise ScanError(f"{n['id']}: invalid bake hint")
        if ("obj" in n) != ("fac" in n or "geo" in n):
            raise ScanError(f"{n['id']}: tile object and its parts disagree")
    on_disk = {p.relative_to(base).as_posix() for p in (base / O5.DIR).rglob("*") if p.is_file()} \
        if (base / O5.DIR).exists() else set()
    if on_disk != set(named):
        raise ScanError("tile objects on disk and in the index differ")
    if any(n["lvl"] != 2 for n in named.values() if "fac" in n):
        raise ScanError("a facade part on a non-L2 tile")
    if any("fac" in n for n in named.values()):
        tab = site / ob.get("tables", "")
        if not ob.get("tables") or not tab.is_file() or hashlib.sha256(tab.read_bytes()).hexdigest() != ob.get("tables_sha256"):
            raise ScanError("tile objects: not the pinned expander tables")
    if zone is not None and not zone.empty:
        raise ScanError("tile objects (format 2) need privacy_zone off")
    known = frozenset(O5.ALLOWED_TYPES)
    geo_types = {b"GEO2", b"GMAT", b"HGRD"}
    out = {"objects": len(named), "facade_parts": 0, "geometry_parts": 0}

    sources = {f: base / f for f in named}
    if "manifest" in index:
        from . import object_store
        for f, n in named.items():
            if f != f"o/{n['id']}{O5.SUFFIX}":
                raise ScanError("object not keyed to its tile")
            try:
                stored = object_store.path(site, n["obj"].get("sha256"))
                if (stored.is_symlink() or stored.parent.is_symlink() or (site / "objects").is_symlink()
                        or (base / "o").is_symlink() or sources[f].is_symlink()
                        or not stored.is_file() or not stored.samefile(sources[f])):
                    raise ScanError("manifest stored object digest path mismatch")
            except (O5.ObjectError, OSError) as e:
                raise ScanError("invalid stored object digest") from e
            sources[f] = stored

    def decoded():
        files = sorted(named)
        from .diskbudget import StitchReservation
        # Stitch recovery owns the stage subtree. A standalone GC scan
        # keeps all temporary output outside the live site.
        scratch = site if isinstance(budget, StitchReservation) else site.parent if budget else None
        size = 16
        for i in range(0, len(files), size):
            batch = files[i:i + size]
            with tempfile.TemporaryDirectory(prefix="o3e_obj_scan_", dir=scratch) as td:
                pairs = [(sources[f], Path(td) / f"{j}.o3i") for j, f in enumerate(batch)]
                if budget:
                    budget.check(sum(named[f]["obj"]["raw"] for f in batch), path=td)
                try:
                    FC.brotli(pairs, "decompress")
                except FC.FacadeError:
                    raise ScanError("a tile object is not a valid brotli stream") from None
                for (src, dst), f in zip(pairs, batch):
                    if "manifest" in index and hashlib.sha256(src.read_bytes()).hexdigest() != named[f]["obj"].get("sha256"):
                        raise ScanError(f"{f}: manifest stored object digest mismatch")
                    yield src, named[f], dst.read_bytes()

    for src, n, buf in decoded():
        rel = src.relative_to(site).as_posix()
        if src.stat().st_size != n["obj"]["bytes"] or len(buf) != n["obj"]["raw"]:
            raise ScanError(f"{rel}: size differs from the index")
        try:
            t = K.read(buf, known)
        except InstrError:
            raise ScanError(f"{rel}: invalid instruction container") from None
        if t["root"].hex() != n["obj"]["root"]:
            raise ScanError(f"{rel}: not the object the index names (root digest)")
        types = [c["type"] for c in t["chunks"]]
        if len(set(types)) != len(types) or any(not c["known"] for c in t["chunks"]):
            raise ScanError(f"{rel}: unknown or doubled chunks")
        if any(f"{c['level']}_{c['x']}_{c['y']}" != n["id"] for c in t["chunks"]):
            raise ScanError(f"{rel}: chunks not keyed to their tile")
        crit = {c["type"]: bool(c["flags"] & K.CRITICAL) for c in t["chunks"]}
        fac_t = sorted(x for x in types if x in FC.ALLOWED_TYPES)
        geo_t = {x for x in types if x in geo_types}
        if "fac" in n:
            if sorted(x for x in fac_t if x in FC.CRITICAL_TYPES) != sorted(FC.CRITICAL_TYPES) or \
                    not all(crit[x] for x in FC.CRITICAL_TYPES):
                raise ScanError(f"{rel}: facade chunks missing or not critical")
            out["facade_parts"] += 1
        elif fac_t:
            raise ScanError(f"{rel}: facade chunks the index does not name")
        if "geo" in n:
            if (b"GEO2" in geo_t) != (b"GMAT" in geo_t) or not (geo_t & {b"GEO2", b"HGRD"}) or \
                    not all(crit[x] for x in geo_t):
                raise ScanError(f"{rel}: geometry chunks missing or not critical")
            out["geometry_parts"] += 1
        elif geo_t:
            raise ScanError(f"{rel}: geometry chunks the index does not name")
        for c in t["chunks"]:
            if text_denied(deny, bytes(c["payload"])):
                raise ScanError(f"{rel}: contains a denied identifier")
        if "fac" in n:
            try:
                F.text_gate([{"type": c["type"], "payload": c["payload"]} for c in t["chunks"]
                             if c["type"] in FC.ALLOWED_TYPES], deny)
            except F.DeniedText:
                raise ScanError(f"{rel}: contains a denied identifier") from None
            for c in t["chunks"]:
                if c["type"] in FC.ALLOWED_TYPES and c["type"] != b"BSHL":
                    doc = json.dumps(R.decode_records(c["payload"]), ensure_ascii=False, sort_keys=True)
                    if text_denied(deny, doc.encode()) or public_text_problems(doc.replace("},", "},\n")):
                        raise ScanError(f"{rel}: decoded records fail the text rules")
        names = []
        for c in t["chunks"]:
            try:
                if c["type"] == b"GMAT":
                    names += json.loads(c["payload"].decode("utf-8"))
                elif c["type"] == b"HGRD":
                    names += H.decode(c["payload"])[6]
            except (InstrError, ValueError):
                raise ScanError(f"{rel}: unreadable material names") from None
        if any(not isinstance(x, str) or x not in library for x in names):
            raise ScanError(f"{rel}: a material not in the library")
        if public_text_problems("\n".join(names)):
            raise ScanError(f"{rel}: material names fail the public-text check")
    return out


def _site_index(ip, pin_path, snapshots, expected_frames):
    from . import build, frame_record, manifest
    base = ip.parent
    lib = base / "materials.json"
    try:
        data = ip.read_bytes()
        index = manifest.loads(data)
        materials = lib.read_bytes()
        library = manifest.loads(materials)
        raw = pin_path.read_bytes() if pin_path.exists() else None
        pin = manifest.loads(raw) if raw is not None else {}
        if ("manifest_sha256" in pin or "manifest" in index or "objects" in index or (base / "o").exists()
                or any("obj" in n for n in index["nodes"])):
            try:
                manifest.verify(index, pin, base, materials, build.CELL_M)
            except ValueError:
                # Preserve specific frame, duplicate and requirement diagnostics.
                _object_layout(index, expected_frames)
                raise
            # Reconstruct the only legal hierarchy with the writer's grid rule.
            nodes = index["nodes"]
            linked = [dict(id=n["id"], lvl=n["lvl"], children=[]) for n in nodes]
            build.link_nodes(linked)
            if (index["roots"] != [n["id"] for n in nodes if n["lvl"] == 0]
                    or any(type(n["lvl"]) is not int or n["children"] != ref["children"]
                           for n, ref in zip(nodes, linked))):
                raise ScanError("invalid manifest hierarchy")
            for path, content in ((ip, data), (pin_path, raw), (lib, materials)):
                snapshots[path] = hashlib.sha256(content).digest()
            record = base / frame_record.NAME                # optional: older builds have none
            if record.is_symlink():
                raise ScanError("symlink in site")
            if record.exists():
                try:
                    content = frame_record.check(record.read_bytes(), index["manifest"]["frame"])
                except (ValueError, OSError) as e:
                    raise ScanError("invalid frame record") from e
                snapshots[record] = hashlib.sha256(content).digest()
        return index, library
    except ScanError:
        raise
    except (ValueError, OSError, TypeError, KeyError, AttributeError, RecursionError) as e:
        raise ScanError("invalid or mismatched site manifest") from e


def release_indexes(site, snapshots=None, expected_frames=None, expected_base=None):
    """Resolve one current release per area before opening any historical pins."""
    from . import manifest
    snapshots = {} if snapshots is None else snapshots
    paths = sorted(site.glob("tiles/*/*/index.json"))
    if not paths:
        raise ScanError("site without a tile index")
    current = {}
    managed = (site / "objects").exists()
    for area in (site / "tiles").iterdir():
        latest = area / "latest.json"
        if managed:
            if not area.is_dir() or not latest.is_file():
                raise ScanError("missing area or latest manifest")
            for release in area.iterdir():
                if release != latest and not (release / "index.json").is_file():
                    raise ScanError("missing retained release index")
        if not latest.is_file():
            continue
        try:
            data = latest.read_bytes()
            pin = manifest.loads(data)
            if managed or "manifest_sha256" in pin:
                if not re.fullmatch("[0-9a-f]{16}", pin["build"]) or "manifest_sha256" not in pin:
                    raise ScanError("invalid current manifest name")
                base = area / pin["build"]
                if base / "index.json" not in paths:
                    raise ScanError("missing current manifest")
                current[area] = base
                snapshots[latest] = hashlib.sha256(data).digest()
        except (ValueError, TypeError, KeyError, OSError) as e:
            raise ScanError("invalid latest manifest pointer") from e
    if expected_base is not None and expected_base not in current.values():
        raise ScanError("staged release is not current")
    for ip in paths:
        base, area = ip.parent, ip.parent.parent
        active = current.get(area) == base
        pin_path = area / "latest.json" if active or area not in current else base / "pin.json"
        frames = expected_frames if active and expected_base in (None, base) else None
        index, library = _site_index(ip, pin_path, snapshots, frames)
        if "manifest" in index and area not in current:
            raise ScanError("missing current manifest pointer")
        yield ip, index, library, frames


def scan_site(site: Path, zone, deny, vendor_ok=("vendor/",), generic: GenericRef | None = None, *,
              budget=None, expected_frames=None, expected_base=None) -> dict:
    site = Path(site)
    marks = {}
    stats = {"tiles": 0, "pack_tiles": 0, "text_files": 0, "triangles": 0}
    snapshots = {}
    for ip, index, library, frames in release_indexes(site, snapshots, expected_frames, expected_base):
        base = ip.parent
        scan_library(library, site)
        for v in index.get("views", []):
            if zone is not None and not zone.point_clear(v["target"][0], v["target"][1]) \
                    or zone is not None and not zone.point_clear(v["eye"][0], v["eye"][1]):
                raise ScanError("a start view lies near the private zone")
        # CITY-1: a sha256 per scanned tile instead of the raw bytes (same check, memory O(nodes)); a packs-only site
        # (no node names a tile file) is scanned from its packs, each index node exactly once, at its index offset
        # Object-only nodes (including facade-only format 2) have no GLB bytes or pack entry.
        object_only = {n["id"] for n in index["nodes"] if ("geo" in n or "obj" in n)
                       and "file" not in n and "pack" not in n}
        for n in index["nodes"]:
            if n["id"] in object_only and (n.get("bytes") or n.get("raw") or "off" in n):
                raise ScanError(f"{n['id']}: object-only tile names GLB bytes")
        has_file = [("file" in n) for n in index["nodes"] if n["id"] not in object_only]
        if any(has_file) and not all(has_file):
            raise ScanError("index mixes tile files and packs-only nodes")
        seen, packs_only = {}, not any(has_file)
        for node in index["nodes"]:
            if packs_only or node["id"] in object_only:
                continue
            stored = (base / node["file"]).read_bytes()
            if "manifest" in index and hashlib.sha256(stored).hexdigest() != node.get("sha256"):
                raise ScanError("manifest GLB digest mismatch")
            raw = zlib.decompress(stored)
            stats["triangles"] += scan_tile(raw, zone, deny, library, node["id"], generic, marks)["triangles"]
            stats["tiles"] += 1
            seen[node["id"]] = hashlib.sha256(raw).digest()
        byid = {n["id"]: n for n in index["nodes"]}
        in_pack = set()
        for pp in sorted(base.glob("packs/*.o3p")):
            data = pp.read_bytes()
            for tid, raw in read_pack(data).items():
                if "manifest" in index and not packs_only:
                    n = byid.get(tid)
                    if (not n or tid in in_pack or n.get("pack") != f"packs/{pp.name}"
                            or hashlib.sha256(data[n["off"]:n["off"] + n["len"]]).hexdigest() != n.get("sha256")):
                        raise ScanError("manifest pack digest mismatch")
                    in_pack.add(tid)
                if packs_only:
                    n = byid.get(tid)
                    if n is None or tid in in_pack or n.get("pack") != f"packs/{pp.name}" or \
                            zlib.decompress(data[n["off"]:n["off"] + n["len"]]) != raw:
                        raise ScanError(f"{pp.name}: pack tile not named by the index at its offset")
                    stats["triangles"] += scan_tile(raw, zone, deny, library, tid, generic, marks)["triangles"]
                    stats["tiles"] += 1
                    in_pack.add(tid)
                elif seen.get(tid) != hashlib.sha256(raw).digest():
                    raise ScanError(f"{pp.name}: pack tile differs from the scanned tile file")
                stats["pack_tiles"] += 1
            del data
        if packs_only and in_pack != set(byid) - object_only:
            raise ScanError("an index node is in no pack")
        if stats["pack_tiles"] != stats["tiles"]:
            raise ScanError("pack tiles and tile files differ in number")
        if "objects" in index or (base / "o").exists() or any("obj" in n for n in index["nodes"]):
            r5 = scan_objects(site, base, index, library, zone, deny, budget=budget, expected_frames=frames)
            if "manifest" in index:
                from . import manifest
                pin_file = base / "pin.json"
                try:
                    data = pin_file.read_bytes()
                    if manifest.loads(data) != manifest.pointer(index):
                        raise ScanError("release pin mismatch")
                    snapshots[pin_file] = hashlib.sha256(data).digest()
                except (OSError, ValueError) as e:
                    raise ScanError("invalid release pin") from e
            for k, v in r5.items():
                stats["tile_" + k] = stats.get("tile_" + k, 0) + v
        elif "facades" in index or (base / "f").exists() or any("fac" in n for n in index["nodes"]):
            n_obj = scan_facades(site, base, index, zone, deny)          # INSTR-3
            stats["facade_objects"] = stats.get("facade_objects", 0) + n_obj
        if "objects" not in index and ("geoms" in index or (base / "g").exists() or any("geo" in n for n in index["nodes"])):
            stats["geometry_objects"] = stats.get("geometry_objects", 0) + scan_geoms(site, base, index, library, deny)
    check_markers(marks.get("zone", set()), marks.get("far", set()))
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
    for path, expected in snapshots.items():
        try:
            if hashlib.sha256(path.read_bytes()).digest() != expected:
                raise ScanError("manifest changed during scan")
        except OSError as e:
            raise ScanError("manifest unavailable after scan") from e
    return stats
