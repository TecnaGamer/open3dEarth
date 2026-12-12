"""CV-9: opt-in roof colour facts (`--roof-colour-facts F --roof-colour-facts-sha256 S --roof-colour-denylist D
--roof-colour-denylist-sha256 S2`).

Design: research/places/cv9/DESIGN.md. OWNER OVERRIDE (requirements item 25b) of the failed pre-registered CV-8 bar RX
(cross-sensor agreement); within-image stability passed. The facts are numbers (one integer quantised colour per building
from the median of clean aerial cells, tools/colour_facts.py sample()): no photo and no texture is read here, and nothing in
this module reads imagery.

ONE reader (`load`) and ONE producer (tools/roof_colour_measure.py). Invariant: a colour may change only the roof material
of the building it is bound to, only when the pinned file is bound to THIS release building by building (exact external keys,
observation ids AND the digest of the released footprint the colour was measured on), covers exactly the released buildings,
and every number is well formed. Any violation rejects the WHOLE file. The facts file does NOT encode the owner's private
zone: it is measured for every eligible building and holds colour numbers for the private zone too, so it stays in the data
root (load refuses a path inside the repository). The private zone is applied ONLY here, at consumption, from a pinned
data-root denylist: a denied building simply keeps its default roof. Without the flag nothing here runs.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from fractions import Fraction
from pathlib import Path

import numpy as np

KIND = "o3e-roof-colour-facts@1"
STEP = 0.02                      # quantisation step of the colour facts (CV-8 tools/colour_facts.py)
Q_MAX = 50                       # 50 * 0.02 = 1.0
MIN_AREA_M2 = 6                  # CV-8 roof_min_area_m2
MAX_AREA_M2 = 10 ** 6
# colour rule, ALL integer arithmetic on 8-bit sRGB values (ESTIMATE constants; Lab is not used: no float rounding decides a material)
GRID = 8                         # material colour grid: channel values are multiples of 8 in 0..TOP; bounds the material count
TOP = 248
Y_MIN, Y_MAX = 40, 232           # luma 54R+183G+19B (/256, gamma-encoded) envelope; analogue of CIELAB L 15..92
CHROMA_MAX = 64                  # max(R,G,B) - min(R,G,B); multiple of GRID; analogue of CIELAB C <= 40
PREFIX = "o3e_v_rc_"
O3E_ID = "o3e.mat.roof_colour_fact"
SOURCE_KEYS = {"id", "date", "licence", "acknowledgement", "method_sha256", "note"}
BUILDING_KEYS = {"external_keys", "observations", "footprint_sha256"}
DENY_KEYS = {"note", "crs_epsg", "feature_keys", "discs", "polygons_wkt"}
REGION_EPSG = 6347
UP_DOT = 0.05                    # a released triangle is "up-facing" when n.p > 0.05 |n||p| (p = position vector: ECEF up)
REPO_ROOT = Path(__file__).resolve().parents[3]
OVERRIDE_TEXT = ("OWNER OVERRIDE (requirements item 25b) of the failed pre-registered CV-8 bar RX (cross-sensor agreement); "
                 "within-image stability passed. The colour is what one aerial image shows for the footprint.")


class RoofColourError(ValueError):
    pass


def _is_int(v):
    return type(v) is int


def _hex64(s):
    return isinstance(s, str) and len(s) == 64 and all(c in "0123456789abcdef" for c in s)


def refuse_inside_repo(path, what):
    """Facts hold colour numbers for the private zone: never inside the repository (never committed or shared)."""
    try:
        Path(path).resolve().relative_to(REPO_ROOT)
    except ValueError:
        return
    raise RoofColourError(f"{what} is inside the repository tree: roof colour facts and the denylist live in the data root only")


def write_new(path, data):
    """Create `path` as a FRESH file holding `data`: the destination must not exist (no overwrite, no symlink or hard link
    target), its real parent directory must not be inside the repository, the bytes go to a temp file made with O_EXCL |
    O_NOFOLLOW in the same directory and are linked into place without clobbering (never rename over something)."""
    import os
    p = Path(path)
    refuse_inside_repo(p.parent, "the output directory")           # real path: a symlinked parent resolves into the repo
    refuse_inside_repo(p, "the output path")
    if os.path.lexists(p):
        raise RoofColourError(f"{p.name}: destination exists (never overwritten, never followed)")
    tmp = p.parent / f".{p.name}.{os.getpid()}.tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        os.link(tmp, p)                                             # fails if p appeared meanwhile
    except FileExistsError:
        raise RoofColourError(f"{p.name}: destination exists (never overwritten, never followed)") from None
    finally:
        os.unlink(tmp)


# ---- released geometry: footprint digest (binding) and hull (denylist) ----------------------------------------------------
def building_geometry(rel):
    """{building feature id: (hull, tris_mm)} in the region CRS EPSG:6347.
    hull: convex hull of ALL released points of the building (closed set; conservative superset, used by the denylist).
    tris_mm: int64 (n, 3, 2): the up-facing triangles of the released mesh, plan coordinates snapped to integer mm, degenerate
    ones dropped, vertices sorted within a triangle and triangles sorted: the canonical footprint of the release."""
    import shapely
    from compiler import coordinates as C
    from compiler.real.sources_no import LonLatToRegion
    conv = LonLatToRegion(REGION_EPSG)
    out = {}
    for f in rel.features()["features"]:
        if f["class"] != "building":
            continue
        ecef = C.dequantize_ecef(np.asarray(f["positions_q"], np.int64).reshape(-1, 3))
        g = C.ecef_to_geodetic(ecef)
        xy = np.asarray(conv([{"lon": float(lo), "lat": float(la)} for la, lo, _ in g]), float).reshape(-1, 2)
        T = np.asarray(f["triangles"], np.int64).reshape(-1, 3)
        A, Bv, Cv = ecef[T[:, 0]], ecef[T[:, 1]], ecef[T[:, 2]]
        n = np.cross(Bv - A, Cv - A)
        up = np.einsum("ij,ij->i", n, A) > UP_DOT * np.linalg.norm(n, axis=1) * np.linalg.norm(A, axis=1)
        mm = np.rint(xy * 1000.0).astype(np.int64)[T[up]]                     # (m, 3, 2)
        a2 = (mm[:, 1, 0] - mm[:, 0, 0]) * (mm[:, 2, 1] - mm[:, 0, 1]) - (mm[:, 2, 0] - mm[:, 0, 0]) * (mm[:, 1, 1] - mm[:, 0, 1])
        mm = mm[a2 != 0]
        tris = sorted(tuple(sorted((int(x), int(y)) for x, y in t)) for t in mm)
        out[f["feature_id"]] = (shapely.MultiPoint(xy).convex_hull, np.asarray(tris, np.int64).reshape(-1, 3, 2))
    return out


def footprint_digest(tris_mm):
    """sha256 of the canonical released footprint (the integer-mm up-facing triangles)."""
    return hashlib.sha256(json.dumps(np.asarray(tris_mm).tolist(), separators=(",", ":")).encode()).hexdigest()


def footprint_polygon(tris_mm):
    """The footprint polygon (metres) of the same integer triangles the digest covers (what a measurement may sample)."""
    import shapely
    return shapely.union_all([shapely.Polygon((np.asarray(t, float) / 1000.0)) for t in tris_mm])


def footprints(rel):
    """{building feature id: convex hull, region CRS metres} (closed set)."""
    return {k: v[0] for k, v in building_geometry(rel).items()}


# ---- denylist (private; data root only; pinned) -----------------------------------------------------------------------------
def _disc_touches(hull, e, n, r_mm):
    """EXACT closed-disc test in the registered unit: hull (closed convex set of float vertices, taken at their exact binary
    values) meets the disc (centre e, n metres; radius r_mm millimetres) iff dist(centre, hull) <= r. Fraction arithmetic."""
    cx, cy, r = Fraction(e), Fraction(n), Fraction(int(r_mm), 1000)
    if hull.geom_type == "Polygon":
        pts = [(Fraction(x), Fraction(y)) for x, y in hull.exterior.coords]
    else:
        pts = [(Fraction(x), Fraction(y)) for x, y in hull.coords]
    if hull.geom_type == "Polygon":                        # centre inside the closed hull -> touches
        area2 = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:]))
        sgn = 1 if area2 > 0 else -1
        if area2 != 0 and all(sgn * ((b[0] - a[0]) * (cy - a[1]) - (b[1] - a[1]) * (cx - a[0])) >= 0 for a, b in zip(pts, pts[1:])):
            return True
    r2 = r * r
    if len(pts) == 1:
        pts = pts * 2
    for a, b in zip(pts, pts[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        L2 = dx * dx + dy * dy
        t = Fraction(0) if L2 == 0 else max(Fraction(0), min(Fraction(1), ((cx - a[0]) * dx + (cy - a[1]) * dy) / L2))
        px, py = a[0] + t * dx, a[1] + t * dy
        if (cx - px) ** 2 + (cy - py) ** 2 <= r2:
            return True
    return False


def load_denylist(path, sha256, rel, hulls):
    """-> set of building feature ids the owner's denylist covers. The file lives in the data root (never in the repo); it is
    MANDATORY (an empty list is explicit) and PINNED: the sha256 pin is required and exact, a symlink is refused, an empty
    file is refused; missing, unreadable, malformed, duplicate keys, unknown keys, wrong types, a self-intersecting or
    non-closed polygon, or a feature key that names no building of this release (stale) all fail closed. Format (EDIT-4 3.4,
    plus polygons_wkt): {"crs_epsg": 6347, "feature_keys": ["way/..."], "discs": [{"e": m, "n": m, "r_mm": int}],
    "polygons_wkt": ["POLYGON(...)"]}. A building is covered when its released convex hull meets a closed disc (exact
    arithmetic) or a closed polygon, or a feature key equals one of its external keys. Polygons are used as given: a buffer
    around a mask must be written already circumscribed (a superset of the intended zone), never an inscribed polygon."""
    import shapely
    from beamng import spec as S
    if not path:
        raise RoofColourError("--roof-colour-facts needs --roof-colour-denylist (the private denylist; an empty list is explicit)")
    if not _hex64(sha256):
        raise RoofColourError("--roof-colour-denylist needs --roof-colour-denylist-sha256 (64 lowercase hex)")
    refuse_inside_repo(path, "the denylist")
    p = Path(path)
    if p.is_symlink():
        raise RoofColourError("denylist: a symlink is refused (it could be re-pointed at an empty file)")
    try:
        raw = S.read_bytes(p)
        if not raw.strip():
            raise RoofColourError("denylist: an empty file is refused (an empty list is written explicitly)")
        if hashlib.sha256(raw).hexdigest() != sha256:
            raise RoofColourError("denylist: sha256 mismatch")
        d = S.parse(raw, p.name, no_duplicates=True)
    except (OSError, S.SpecError) as e:
        raise RoofColourError(f"denylist unreadable: {e}") from None
    if not isinstance(d, dict) or not set(d) <= DENY_KEYS or not _is_int(d.get("crs_epsg")) or d["crs_epsg"] != REGION_EPSG:
        raise RoofColourError(f"denylist: need an object with integer crs_epsg {REGION_EPSG} and keys within {sorted(DENY_KEYS)}")
    keys, discs, polys = d.get("feature_keys", []), d.get("discs", []), d.get("polygons_wkt", [])
    if not (isinstance(keys, list) and all(type(k) is str for k in keys) and isinstance(discs, list)
            and isinstance(polys, list) and all(type(w) is str for w in polys)):
        raise RoofColourError("denylist: feature_keys / polygons_wkt must be lists of text, discs a list")
    if "note" in d and type(d["note"]) is not str:
        raise RoofColourError("denylist: note must be text")
    dl = []
    for c in discs:
        if not (isinstance(c, dict) and set(c) == {"e", "n", "r_mm"}
                and all(isinstance(c[k], (int, float)) and not isinstance(c[k], bool) and np.isfinite(c[k]) for k in ("e", "n"))
                and _is_int(c["r_mm"]) and c["r_mm"] > 0):
            raise RoofColourError("denylist: a disc needs numeric e, n and an integer r_mm > 0")
        dl.append((c["e"], c["n"], c["r_mm"]))
    zones = []
    for w in polys:
        try:
            g = shapely.from_wkt(w)
        except Exception:
            raise RoofColourError("denylist: unreadable or non-closed polygon") from None
        if g is None or g.is_empty or g.geom_type != "Polygon" or len(g.interiors) or not g.is_valid:
            raise RoofColourError("denylist: polygons_wkt entries must be valid, closed, non-empty polygons without holes "
                                  "(self-intersections and holes are refused)")
        zones.append(g)
    ext = {}
    for f in rel.features()["features"]:
        if f["class"] == "building":
            for _, k in f["external_keys"]:
                ext.setdefault(k, set()).add(f["feature_id"])
    stale = [k for k in keys if k not in ext]
    if stale:
        raise RoofColourError(f"denylist: {len(stale)} feature key(s) are not buildings of this release (stale list?)")
    denied = {fid for k in keys for fid in ext[k]}
    for fid, h in hulls.items():
        if fid in denied:
            continue
        if any(_disc_touches(h, e, n, r) for e, n, r in dl) or any(h.intersects(z) for z in zones):
            denied.add(fid)
    return denied


# ---- colour rule: integer arithmetic only ------------------------------------------------------------------------------------
def dequant(q):
    """quantised fact (0..50, step 0.02) -> 8-bit: floor(q * 5.1 + 0.5), exact in integers."""
    return [(51 * int(c) + 5) // 10 for c in q]


def snap(v):
    """channel value -> the grid of 8 (round half up), at most TOP. Monotone."""
    return min(TOP, (int(v) + GRID // 2) // GRID * GRID)


def luma(rgb):
    return (54 * rgb[0] + 183 * rgb[1] + 19 * rgb[2] + 128) >> 8


def roof_rgb(q):
    """quantised fact -> the sRGB triple (ints) of the roof material, then (clamped: bool).
    1. dequantise; 2. snap every channel to the grid of 8; 3. chroma: if max-min > CHROMA_MAX, scale the channels about their
    middle onto a grid-aligned range of exactly CHROMA_MAX (the hue order is kept); 4. luma: shift ALL channels together by a
    multiple of 8 into Y_MIN..Y_MAX (a uniform shift keeps the chroma and a neutral stays neutral). Final colour: grid
    values, max-min <= CHROMA_MAX, Y_MIN <= luma <= Y_MAX (fixture: tests sweep every RGB triple on a coarse lattice)."""
    return fit(dequant(q))


def fit(rgb8):
    """8-bit sRGB -> (grid colour inside the envelope, changed-by-the-envelope: bool); see roof_rgb."""
    s = [snap(v) for v in rgb8]
    s0 = list(s)
    lo, hi = min(s), max(s)
    rng = hi - lo
    if rng > CHROMA_MAX:
        lo2 = min(snap(lo + (rng - CHROMA_MAX) // 2), TOP - CHROMA_MAX)
        s = [min(lo2 + CHROMA_MAX, max(lo2, snap(lo2 + ((c - lo) * CHROMA_MAX + rng // 2) // rng))) for c in s]
    y = luma(s)
    sh = -GRID * ((y - Y_MAX + GRID - 1) // GRID) if y > Y_MAX else GRID * ((Y_MIN - y + GRID - 1) // GRID) if y < Y_MIN else 0
    s = [c + sh for c in s]
    return s, s != s0


# ---- loader (the one reader) ----------------------------------------------------------------------------------------
class RoofColour:
    """fid -> (r, g, b); the report; the material names."""

    def __init__(self, colours, report):
        self.colours, self.report, self.used = colours, report, {}

    def has(self, fid):
        return fid in self.colours

    def name(self, fid):
        r, g, b = self.colours[fid]
        return f"{PREFIX}{r:02x}{g:02x}{b:02x}"

    def owns(self, name):
        return name.startswith(PREFIX)

    def info(self, name):
        if not self.owns(name) or len(name) != len(PREFIX) + 6:
            raise RoofColourError(f"not a roof colour material: {name!r}")
        c = [int(name[len(PREFIX) + i:len(PREFIX) + i + 2], 16) for i in (0, 2, 4)]
        return {"colour": [round((v / 255.0) ** 2.2, 4) for v in c], "roughness": 0.9, "metallic": 0.0}

    def mark(self, fid, kind, n):
        """Record that n triangles (kind 'flat' | 'steep') of building fid were painted with its colour."""
        self.used.setdefault(fid, {})
        self.used[fid][kind] = self.used[fid].get(kind, 0) + int(n)

    def finish(self, pavilion_skipped=0):
        """-> the applied block of the build report (deterministic)."""
        t = {"flat": 0, "steep": 0}
        for u in self.used.values():
            for k, v in u.items():
                t[k] += v
        self.report["applied"] = {"buildings": len(self.used), "triangles": t, "buildings_with_colour_not_painted":
                                  len(set(self.colours) - set(self.used)), "pavilion_owned_not_tinted": int(pavilion_skipped),
                                  "materials_used": len({self.name(f) for f in self.used})}
        return self.report


def read_doc(path, sha256, rel):
    """The validated document. Fails closed on the whole file."""
    from beamng import spec as S
    if not sha256:
        raise RoofColourError("a roof colour file needs its sha256 (--roof-colour-facts-sha256)")
    refuse_inside_repo(path, "the roof colour facts file")
    try:
        raw = S.read_bytes(path)
        if hashlib.sha256(raw).hexdigest() != sha256:
            raise RoofColourError(f"{Path(path).name}: sha256 mismatch")
        doc = S.parse(raw, Path(path).name, no_duplicates=True)
    except (OSError, S.SpecError) as e:
        raise RoofColourError(str(e)) from None
    if not isinstance(doc, dict) or set(doc) != {"kind", "frame", "source", "quant_step", "buildings"}:
        raise RoofColourError("roof colour file: unexpected top-level keys")
    if doc["kind"] != KIND:
        raise RoofColourError(f"roof colour file: kind {doc['kind']!r} is not {KIND}")
    if doc["frame"] != rel.frame_digest:
        raise RoofColourError("roof colour file: frame differs from the release frame")
    if doc["quant_step"] != STEP or type(doc["quant_step"]) is not float:
        raise RoofColourError(f"roof colour file: quant_step must be {STEP}")
    s = doc["source"]
    if not isinstance(s, dict) or set(s) != SOURCE_KEYS or not all(type(s[k]) is str and s[k].strip() for k in s) \
            or not _hex64(s["method_sha256"]):
        raise RoofColourError("roof colour file: source must be exactly id, date, licence, acknowledgement, note (text) and "
                              "method_sha256")
    return doc


def load(path, sha256, rel, denylist, denylist_sha256, report=None):
    """-> RoofColour. See the module docstring for the failure cases (all reject the whole file). A building covered by the
    denylist is simply left without a colour (its roof keeps the default material); nothing about it is counted or reported."""
    doc = read_doc(path, sha256, rel)
    ident = {f["feature_id"]: ([list(e) for e in f["external_keys"]], list(f["observations"]))
             for f in rel.features()["features"] if f["class"] == "building"}
    geo = building_geometry(rel)
    denied = load_denylist(denylist, denylist_sha256, rel, {k: v[0] for k, v in geo.items()})
    blds = doc["buildings"]
    if not isinstance(blds, dict):
        raise RoofColourError("roof colour file: no building table")
    missing, extra = sorted(set(ident) - set(blds)), sorted(set(blds) - set(ident))
    if extra:
        raise RoofColourError(f"{len(extra)} id(s) are not buildings of this release: {', '.join(extra[:20])}")
    if missing:
        raise RoofColourError(f"{len(missing)} released building(s) are absent from the file (stale or incomplete): "
                              f"{', '.join(missing[:20])}")
    stale, colours, clamped = [], {}, 0
    for fid in sorted(blds):
        r = blds[fid]
        if not isinstance(r, dict) or not set(r) <= BUILDING_KEYS | {"colour"} or not BUILDING_KEYS <= set(r):
            raise RoofColourError(f"{fid}: record needs external_keys, observations and footprint_sha256 (and optionally colour)")
        keys, obs = r["external_keys"], r["observations"]
        if not (isinstance(keys, list) and keys and all(isinstance(e, list) and len(e) == 2 and all(type(x) is str for x in e)
                                                        for e in keys)
                and isinstance(obs, list) and obs and all(type(o) is str for o in obs) and _hex64(r["footprint_sha256"])):
            raise RoofColourError(f"{fid}: external_keys / observations must be non-empty lists of text, footprint_sha256 hex")
        if (keys, obs) != ident[fid] or r["footprint_sha256"] != footprint_digest(geo[fid][1]):
            stale.append(fid)                    # another observation, or the released footprint is not the one measured
        if "colour" not in r:
            continue
        c = r["colour"]
        if not (isinstance(c, list) and len(c) == 4 and all(_is_int(v) for v in c) and all(0 <= v <= Q_MAX for v in c[:3])
                and MIN_AREA_M2 <= c[3] <= MAX_AREA_M2):
            raise RoofColourError(f"{fid}: colour must be [q, q, q, area m2] of ints, q in 0..{Q_MAX}, area >= {MIN_AREA_M2}")
        if fid in denied:
            continue                                # private zone: keeps the default roof, not counted, not reported
        rgb, cl = roof_rgb(c[:3])
        colours[fid] = tuple(rgb)
        clamped += cl
    if stale:
        raise RoofColourError(f"{len(stale)} record(s) were measured on another observation or footprint than the released "
                              f"building (stale file, reused id, split, merge or changed footprint): {', '.join(stale[:50])}"
                              + (" ..." if len(stale) > 50 else ""))
    rep = {"kind": KIND, "sha256": sha256, "source": doc["source"], "buildings_in_file": len(blds),
           "clamped_to_envelope": clamped, "envelope": {"luma": [Y_MIN, Y_MAX], "chroma_max": CHROMA_MAX},
           "bucket_srgb_step": GRID, "override": OVERRIDE_TEXT,
           "denylist": "applied (contents, hash and counts are not reported)",
           "label": "LOCAL-MEASURED aerial colour of one image; ESTIMATE envelope and bucket"}
    if report is not None:
        report.update(rep)
    return RoofColour(colours, rep)


def readme_lines(rep):
    if not rep or not rep.get("applied"):
        return []
    s = rep["source"]
    return ["", "## Roof colours from aerial colour facts (CV-9, opt-in)",
            f"- {rep['applied']['buildings']} buildings have a flat-colour roof material taken from one number each (median of clean "
            f"aerial pixels inside the footprint), image {s['id']} ({s['date']}). No photo or texture is used; the facts file is pinned "
            f"by sha256 {rep['sha256'][:12]} and bound to the released buildings by exact keys and footprint digest.",
            f"- {rep['override']}", f"- Credit: {s['acknowledgement']} ({s['licence']})."]


def canonical(doc):
    return (json.dumps(doc, sort_keys=True, separators=(",", ":"), ensure_ascii=True) + "\n").encode()
