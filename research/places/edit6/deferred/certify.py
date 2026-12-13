"""Recompute and certify (EDIT-5 DESIGN section 5, EDIT-6): the locality certificate of a footprint edit.

The edited release is the ORDINARY compile of the edited source records (merge.py changes records only, never geometry).
What is left to prove is a LOCALITY statement: the edit changed nothing it had no right to change. It is made on the
INPUT side and checked on the output with exact equality only, no tolerance, no area, plane or float32 argument:

  E     the old and new source polygons of the footprint ops (integer mm / 1000, the records the builder reads);
  K     the cluster: source building polygons (S0 and S1) within the contact distance of E, closed transitively
        (clean_footprints works in key order, so a change can chain);
  C     drape cells (integer indices on the region grid) that meet the polygons of E and K, dilated by R_CELLS;
  T     terrain tiles that meet C.
All of it is EXACT (exact.py): integer grid arithmetic, rational contact and cell predicates (the float geometry only
brackets), every field the release encodes compared, polyline and vertex primitives compared like triangles.
Certificate (every check exact, fail closed):
  C1    a feature that exists in only one build, and is not an op target, has every triangle in C;
  C2    every other feature is bit for bit equal in both builds (merge.same_feature) EXCEPT the ones below;
  C3    a feature that differs must be admissible: terrain tile in T, building in K, any other class only with the exact
        triangle multiset difference (both directions, canonical rotation) inside C; an attribute-only change needs a
        vertex in C. A changed triangle outside C names the feature, the cell distance and the nearest op.
Inside C nothing is compared geometrically (the unchanged exact ownership gate judges the edited scene). Nothing here
builds or edits a mesh; the module only reads feature arrays.
"""
from __future__ import annotations

import hashlib
import json
import math
from collections import Counter
from dataclasses import dataclass, field
from fractions import Fraction

import numpy as np
import shapely

from . import exact
from .exact import XPoly

WELD_MM = 1                      # snap-rounding grid of the level-0 arrangement (meshing.WELD_MM)
TOUCH_MM = 50                    # edit3 touch distance (merge pre-flight of the cut version)
R_CELLS = 2                      # cell dilation of C (declared; P0 measurement in research/places/edit6/SCORES.md)
BUILDING_REACH_MM = 0            # extra reach of K beyond contact (set from the P0 measurement, 0 = contact only)


def contact_distance_mm(P: dict) -> int:
    """Contact distance d_c of the cluster rule: twice the opening radius of clean_footprints
    (footprint_min_half_width_mm), the weld, and the touch distance, whichever is largest, plus the building reach."""
    eps = int(P.get("footprint_min_half_width_mm", 0))
    return max(2 * eps, WELD_MM, TOUCH_MM) + BUILDING_REACH_MM




def tile_key_mm(x_mm: int, y_mm: int) -> str:
    return f"terrain-tile:E{round(Fraction(x_mm, 1000))}N{round(Fraction(y_mm, 1000))}"


def _flat_polys(g):
    """the Polygon parts of any shapely geometry, nested collections flattened"""
    if g.is_empty:
        return []
    if g.geom_type == "Polygon":
        return [g]
    if g.geom_type in ("MultiPolygon", "GeometryCollection", "MultiLineString", "MultiPoint"):
        return [p for q in g.geoms for p in _flat_polys(q)]
    return []


def as_x(g) -> list:
    """XPoly parts of a polygon-ish value: an XPoly, or the POSITIVE-AREA Polygon parts of a shapely geometry. This is the
    builder's extraction policy (scene_osm.clean_footprints keeps Polygon parts of positive area): a line or point
    component of a clipped collection owns no area and is ignored. Area is the EXACT rational one (a GEOS-valid sliver whose
    float area is 0 is kept, whatever its ring order); only an exactly zero-area part is dropped. Coordinates outside the numeric domain raise
    exact.DomainError."""
    if isinstance(g, XPoly):
        return [g]
    return [x for x in (XPoly.from_shapely(p) for p in _flat_polys(g)) if x.area2_mm2() > 0]      # exact rational area, not the GEOS float one


@dataclass
class Influence:
    x0: int                                        # grid origin, integer mm
    y0: int
    cell: int                                      # drape cell, integer mm
    nx: int
    ny: int
    C: np.ndarray                                  # bool (nx, ny): cells of the influence set
    K: set = field(default_factory=set)            # building keys of the cluster (targets included)
    T: set = field(default_factory=set)            # terrain tile keys
    Q: dict = field(default_factory=dict)          # candidate key -> input kind, within contact of the cluster
    touch: set = field(default_factory=set)        # building keys whose closed region meets an edit polygon exactly
    polys: list = field(default_factory=list)      # ((op id, role), XPoly) of E
    cluster_polys: list = field(default_factory=list)
    contact_mm: int = 0
    r_cells: int = R_CELLS
    bsrc: str = ""                                 # source_id of the building input: K names buildings of THIS source only
    _sat: np.ndarray = None

    def sat(self) -> np.ndarray:
        """integral image of C (summed-area table) for exact 'every cell of a rectangle is in C' tests"""
        if self._sat is None:
            s = np.zeros((self.nx + 1, self.ny + 1), np.int64)
            s[1:, 1:] = self.C.astype(np.int64).cumsum(0).cumsum(1)
            self._sat = s
        return self._sat

    def summary(self) -> dict:
        return {"contact_mm": self.contact_mm, "r_cells": self.r_cells, "cells": int(self.C.sum()), "tiles": len(self.T),
                "cluster_buildings": len(self.K), "candidates": len(self.Q)}


def _cells_meeting(parts, x0, y0, cell, nx, ny) -> np.ndarray:
    """bool (nx, ny): cells whose CLOSED square meets one of the polygons, exactly. Candidates are the cells of the polygon's
    bounding-box index range plus one cell each side (a superset); every candidate is decided in rationals (exact.meets_box)."""
    out = np.zeros((nx, ny), bool)
    for xp in parts:
        if xp.g.is_empty or not len(xp.segs()):
            continue
        bx0, by0, bx1, by1 = (v / 1000.0 for v in xp.bbox_mm())
        i, _ = exact.cell_index(np.array([bx0, bx1]), x0, cell)
        j, _ = exact.cell_index(np.array([by0, by1]), y0, cell)
        i0, i1 = max(0, int(i[0]) - 1), min(nx - 1, int(i[1]) + 1)
        j0, j1 = max(0, int(j[0]) - 1), min(ny - 1, int(j[1]) + 1)
        for a in range(i0, i1 + 1):
            for b in range(j0, j1 + 1):
                if exact.meets_box(xp, Fraction(x0 + a * cell), Fraction(y0 + b * cell), Fraction(x0 + (a + 1) * cell), Fraction(y0 + (b + 1) * cell)):
                    out[a, b] = True
    return out


def dilate(mask: np.ndarray, r: int) -> np.ndarray:
    """Chebyshev dilation of a bool grid by r cells (integer, exact)"""
    out = mask.copy()
    for _ in range(r):
        p = np.pad(out, 1)
        out = np.zeros_like(mask)
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                out |= p[1 + di:1 + di + mask.shape[0], 1 + dj:1 + dj + mask.shape[1]]
    return out


def grid_of(bbox_mm, P: dict):
    """integer grid: (x0, y0, cell, nx, ny, tile, per) in mm; cells and tiles tile the bbox from its lower-left corner"""
    x0, y0, x1, y1 = (int(v) for v in bbox_mm)
    cell, tile = int(P["drape_cell_mm"]), int(P["terrain_tile_mm"])
    if tile % cell:
        raise ValueError(f"terrain_tile_mm {tile} is not a multiple of drape_cell_mm {cell}")
    return x0, y0, cell, -(-(x1 - x0) // cell), -(-(y1 - y0) // cell), tile, tile // cell


def _query_box(tree, xp, reach_m: float):
    """STRtree candidates: every geometry whose bounding box meets xp's bounding box widened by reach_m (an exact float
    envelope test; a superset of 'within reach')"""
    x0, y0, x1, y1 = xp.g.bounds
    return tree.query(shapely.box(x0 - reach_m, y0 - reach_m, x1 + reach_m, y1 + reach_m))


def influence(ops_polys: list, geoms0: dict, geoms1: dict, bbox_mm, P: dict, cands=(), r_cells: int | None = None,
              contact_mm: int | None = None, *, building_source: str) -> Influence:
    """ops_polys: [((op_id, role), polygon)] = E (XPoly, or a shapely polygon in metres). geoms0 / geoms1: {building key:
    polygon} of the source records before / after the merge (S0, S1). bbox_mm: the region bbox, integer mm. cands:
    [(input kind, key, polygon)] of the level-0 candidates (roads, water...), used only to list the candidates within
    contact of the cluster. building_source: source_id of the building input (K is a set of keys OF THAT SOURCE). Pure: inputs
    and constants only, never an output mesh. Every predicate is exact (exact.py); GEOS only selects candidates by envelope."""
    d_c = contact_distance_mm(P) if contact_mm is None else int(contact_mm)
    r = R_CELLS if r_cells is None else r_cells
    x0, y0, cell, nx, ny, tile, per = grid_of(bbox_mm, P)
    E = [(n, xp) for n, g in ops_polys for xp in as_x(g)]
    names = []
    for src in (geoms0, geoms1):
        for k, g in src.items():
            names += [(k, xp) for xp in as_x(g)]
    tree = shapely.STRtree([xp.g for _, xp in names]) if names else None
    reach = (d_c + exact.MARGIN_M * 1000.0 * 2) / 1000.0
    K, touch, cluster, seen = set(), set(), [], set()
    frontier = [xp for _, xp in E]
    first = True
    while frontier and tree is not None:
        nxt = []
        for ep in frontier:
            for i in sorted(int(j) for j in _query_box(tree, ep, reach)):
                key, xp = names[i]
                if first and exact.touches_or_meets(ep, xp):
                    touch.add(key)
                if i in seen or not exact.within(ep, xp, d_c):
                    continue
                seen.add(i)
                K.add(key)
                cluster.append(xp)
                nxt.append(xp)
        frontier, first = nxt, False
    region = [xp for _, xp in E] + cluster
    C = dilate(_cells_meeting(region, x0, y0, cell, nx, ny), r)
    ntx, nty = -(-nx // per), -(-ny // per)
    T = {tile_key_mm(x0 + a * tile, y0 + b * tile) for a, b in {(int(i) // per, int(j) // per) for i, j in zip(*np.nonzero(C))}
         if a < ntx and b < nty}
    Q = {}
    if region and len(cands):
        gtree = shapely.STRtree([xp.g for xp in region])
        for inp, key, g in cands:
            if inp == "building" or g is None or g.is_empty:
                continue
            for cp in as_x(g):
                if any(exact.within(region[int(i)], cp, d_c) for i in _query_box(gtree, cp, reach)):
                    Q[key] = inp
                    break
    return Influence(x0, y0, cell, nx, ny, C, K, T, Q, touch, list(E), cluster, d_c, r, building_source)


# ---- exact feature comparison -----------------------------------------------------------------------------------------
def enc(v):
    """lossless, order-stable encoding of an attribute value; floats by their hex, so 1.0 and 1 and -0.0 differ"""
    if isinstance(v, (bool, np.bool_)):
        return ["b", bool(v)]
    if isinstance(v, (int, np.integer)):
        return ["i", int(v)]
    if isinstance(v, (float, np.floating)):
        return ["f", float(v).hex()]
    if isinstance(v, str):
        return ["s", v]
    if v is None:
        return ["n"]
    if isinstance(v, (bytes, bytearray)):
        return ["y", bytes(v).hex()]
    if isinstance(v, np.ndarray):
        return ["a", str(v.dtype), list(v.shape), v.tobytes().hex()]
    if isinstance(v, dict):
        return ["d", [[enc(k), enc(x)] for k, x in sorted(v.items(), key=lambda kv: json.dumps(enc(kv[0])))]]
    if isinstance(v, (list, tuple)):
        return ["l" if isinstance(v, list) else "t", [enc(x) for x in v]]
    if isinstance(v, (set, frozenset)):
        return ["S", sorted(json.dumps(enc(x)) for x in v)]
    if isinstance(v, shapely.geometry.base.BaseGeometry):
        return ["g", shapely.to_wkb(v).hex()]
    if hasattr(v, "value"):
        return ["e", type(v).__name__, enc(v.value)]
    return ["o", type(v).__name__, repr(v)]


# every field of a SceneFeature (compiler/real/scene.py) as the release encodes it (pipeline_real.encode_scene: source,
# key, cls, kind, assertions, attrs, provenance, nv, nt, verts, tris; plus `lines` and `fp` which shape the output)
FIELDS = ("source_id", "cls", "kind", "assertions", "attrs", "prov", "lines", "fp", "verts", "tris")


def _arr(a) -> list:
    a = np.ascontiguousarray(a)
    return ["a", str(a.dtype), list(a.shape), hashlib.sha256(a.tobytes()).hexdigest()]


def feature_fields(f) -> dict:
    prov = f.prov.to_record() if hasattr(f.prov, "to_record") else f.prov
    return {"source_id": enc(f.source_id), "cls": enc(f.cls), "kind": enc(f.kind), "assertions": enc(sorted((str(n), enc(k)) for n, k in f.assertions)),
            "attrs": enc(f.attrs), "prov": enc(prov), "lines": enc(bool(f.lines)), "fp": enc(f.fp),
            "verts": _arr(np.asarray(f.verts, np.float64)), "tris": _arr(np.asarray(f.tris, np.int64))}


def field_diff(a, b) -> list:
    """names of the fields in which two features differ (exact). A missing feature differs in every field."""
    if a is None or b is None:
        return ["presence"]
    fa, fb = feature_fields(a), feature_fields(b)
    return [k for k in FIELDS if fa[k] != fb[k]]


def same_feature(a, b) -> bool:
    return not field_diff(a, b)


def rel_record(r) -> str:
    return json.dumps(enc(r.to_record()), sort_keys=True)


# ---- exact geometry primitives ----------------------------------------------------------------------------------------
def tri_rows(verts, tris) -> np.ndarray:
    """(n, 9) float64: every triangle as three xyz vertices rotated so that the lexicographically smallest vertex (x, y, z)
    comes first; the winding is kept. Equal coordinates get equal rank, so the rotation is a function of the triangle."""
    tris = np.asarray(tris, np.int64).reshape(-1, 3)
    if not len(tris):
        return np.zeros((0, 9), np.float64)
    V = np.asarray(verts, np.float64).reshape(-1, 3)
    uniq, inv = np.unique(V, axis=0, return_inverse=True)       # sorted lexicographically by (x, y, z)
    rank = np.asarray(inv).reshape(-1)[tris]                      # (n, 3)
    k = np.argmin(rank, axis=1)
    idx = (np.arange(3)[None, :] + k[:, None]) % 3
    T = np.take_along_axis(tris, idx, axis=1)
    return V[T].reshape(len(T), 9)


def seg_rows(verts) -> np.ndarray:
    """(n, 6): the consecutive vertex pairs of a polyline (direction kept)"""
    V = np.asarray(verts, np.float64).reshape(-1, 3)
    if len(V) < 2:
        return np.zeros((0, 6), np.float64)
    return np.concatenate([V[:-1], V[1:]], axis=1)


WEDGE = ("wedge_tri_from", "wedge_tri_count", "wedge_tri_sig")


class WedgeError(ValueError):
    pass


def wedge_flags(f) -> np.ndarray:
    """bool per triangle row: the triangle lies in the wedge block (walk material). The block is a row RANGE in the encoded
    feature; here it is dereferenced to a property of each triangle. A malformed wedge attribute raises WedgeError."""
    nt = len(np.asarray(f.tris, np.int64).reshape(-1, 3))
    a = {k: f.attrs[k] for k in WEDGE if k in f.attrs}
    out = np.zeros(nt, bool)
    if not a:
        return out
    if sorted(a) != sorted(WEDGE[:2]) or any(type(v) is not int for v in a.values()) or f.lines:
        raise WedgeError(f"wedge attributes {sorted(a)} are malformed")
    w0, wn = a["wedge_tri_from"], a["wedge_tri_count"]
    if wn <= 0 or w0 < 0 or w0 + wn > nt:
        raise WedgeError(f"wedge range ({w0}, {wn}) is invalid for {nt} triangles")
    out[w0:w0 + wn] = True
    return out


def tri_records(f) -> np.ndarray:
    """(n, 10): canonical rotated triangle (9 coordinates) + the wedge flag of THAT triangle (index free)"""
    V = np.asarray(f.verts, np.float64).reshape(-1, 3)
    rows = tri_rows(V, f.tris)
    return np.concatenate([rows, wedge_flags(f).astype(np.float64)[:, None]], axis=1) if len(rows) else np.zeros((0, 10))


def prims(f) -> dict:
    """the geometry of a feature as three row sets: triangles (10: coordinates + wedge flag), polyline segments (6) and vertices (3)"""
    if f is None:
        return {"tri": np.zeros((0, 10)), "seg": np.zeros((0, 6)), "pt": np.zeros((0, 3))}
    V = np.asarray(f.verts, np.float64).reshape(-1, 3)
    return {"tri": tri_records(f), "seg": seg_rows(V) if f.lines else np.zeros((0, 6)), "pt": V}


def row_counter(rows: np.ndarray) -> Counter:
    return Counter(r.tobytes() for r in np.ascontiguousarray(rows))


def diff_rows(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """rows of the symmetric multiset difference of a and b (exact bytes)"""
    w = a.shape[1] if a.ndim == 2 and a.shape[1] else b.shape[1]
    ca, cb = row_counter(a), row_counter(b)
    out = [np.frombuffer(k, np.float64) for k in (ca - cb).elements()] + [np.frombuffer(k, np.float64) for k in (cb - ca).elements()]
    return np.array(out, np.float64).reshape(-1, w)


def geom_diff(a, b) -> dict:
    pa, pb = prims(a), prims(b)
    return {k: diff_rows(pa[k], pb[k]) for k in ("tri", "seg", "pt")}


def _lohi(rows: np.ndarray, width: int, infl: Influence):
    """per row: exact cell ranges [i0, i1] x [j0, j1] a primitive's closed bounding box obliges: the cells whose interior it
    overlaps, and for a zero-width extent lying exactly on a grid line BOTH neighbouring cells"""
    P3 = rows.reshape(len(rows), width // 3, 3)
    out = []
    for d, (o, n) in enumerate(((infl.x0, infl.nx), (infl.y0, infl.ny))):
        v = P3[:, :, d]
        lo, hi = v.min(axis=1), v.max(axis=1)
        nl, bl = exact.cell_index(lo, o, infl.cell)
        nh, bh = exact.cell_index(hi, o, infl.cell)
        degenerate = lo == hi
        i0 = nl - (degenerate & bl).astype(np.int64)
        i1 = nh - ((bh & ~degenerate)).astype(np.int64)
        out.append((i0, np.maximum(i1, i0), n))
    return out


def rows_in_cells(rows: np.ndarray, infl: Influence, width: int = 9) -> np.ndarray:
    """bool per row: every cell the primitive's closed bounding box obliges (see _lohi) is in C. Exact integer test on the
    summed-area table; a primitive outside the grid is not in C. width 9 triangles, 6 segments."""
    if not len(rows):
        return np.zeros(0, bool)
    (i0, i1, nx), (j0, j1, ny) = _lohi(rows, width, infl)
    ok = (i0 >= 0) & (j0 >= 0) & (i1 < nx) & (j1 < ny)
    S = infl.sat()
    a0, b0 = np.clip(i0, 0, nx), np.clip(j0, 0, ny)
    a1, b1 = np.clip(i1 + 1, 0, nx), np.clip(j1 + 1, 0, ny)
    cnt = S[a1, b1] - S[a0, b1] - S[a1, b0] + S[a0, b0]
    return ok & (cnt == (i1 - i0 + 1) * (j1 - j0 + 1))


def points_in_C(pts: np.ndarray, infl: Influence) -> np.ndarray:
    """bool per vertex row: some closed cell containing the point is in C (the point lies in the union of the closed cells)"""
    if not len(pts):
        return np.zeros(0, bool)
    ni, bi = exact.cell_index(pts[:, 0], infl.x0, infl.cell)
    nj, bj = exact.cell_index(pts[:, 1], infl.y0, infl.cell)
    res = np.zeros(len(pts), bool)
    for di in (0, 1):
        for dj in (0, 1):
            ci, cj = ni - di, nj - dj
            valid = ((di == 0) | bi) & ((dj == 0) | bj) & (ci >= 0) & (cj >= 0) & (ci < infl.nx) & (cj < infl.ny)
            res |= valid & infl.C[np.clip(ci, 0, infl.nx - 1), np.clip(cj, 0, infl.ny - 1)]
    return res


def verts_touch_C(verts, infl: Influence) -> bool:
    V = np.asarray(verts, np.float64).reshape(-1, 3)
    return bool(points_in_C(V, infl).any()) if len(V) else False


def _nearest(infl: Influence, rows: np.ndarray, width: int = 9):
    """(op id, distance in cells) of the nearest edit polygon to the first offending primitive (for the message only)"""
    if not len(rows) or not infl.polys:
        return None, None
    c = rows.reshape(len(rows), width // 3, 3)[0, :, :2].mean(axis=0)
    pt = shapely.Point(float(c[0]), float(c[1]))
    best = min(infl.polys, key=lambda kg: shapely.distance(pt, kg[1].g))
    return best[0][0], int(math.ceil(shapely.distance(pt, best[1].g) * 1000.0 / infl.cell))


class SceneError(ValueError):
    """a scene the comparator cannot index (duplicate release identity)"""


def ident(f) -> tuple:
    """RELEASE IDENTITY of a feature: (source_id, external key). The class is a compared field, not part of the identity
    (compiler/real/scene.py: `identity key = (provenance source_id, external key)`)."""
    return (f.source_id, f.key)


def index_scene(feats) -> dict:
    """{(source_id, key): feature} of a scene given as a list of features or a dict of them. A repeated full identity is
    refused BEFORE anything is indexed (a dict would let the last entry hide the first): SceneError."""
    items = list(feats.values()) if isinstance(feats, dict) else list(feats)
    out, dup = {}, []
    for f in items:
        i = ident(f)
        if i in out:
            dup.append(i)
        out.setdefault(i, f)
    if dup:
        raise SceneError("duplicate release identity (source_id, key) in a scene: " + ", ".join(f"{a}/{b}" for a, b in sorted(set(dup))[:5]))
    return out


def _targets(targets) -> set:
    t = set(targets)
    bad = [x for x in t if not (isinstance(x, tuple) and len(x) == 2 and all(isinstance(y, str) for y in x))]
    if bad:
        raise TypeError(f"targets are full identities (source_id, key); got {bad[:3]!r}")
    return t


def canonical_far(f, infl: Influence) -> tuple:
    """INDEX-FREE ordered content of a feature outside the influence set. No vertex or triangle INDEX is compared as such:
    every triangle is dereferenced to its three coordinate triples (as encoded: winding and start kept) plus the wedge flag of
    THAT triangle; every polyline segment to its two coordinate triples; the sharing of vertices is the first-appearance
    labelling of the references of the triangles kept. A primitive with a coordinate in C is still a token (its far parts
    count); only a primitive lying WHOLLY in C (every cell its bounding box needs is in C) is skipped, so local rows may appear,
    vanish or move without shifting anything outside. Far vertices, triangle tokens and segment tokens are compared in order."""
    V = np.asarray(f.verts, np.float64).reshape(-1, 3)
    T = np.asarray(f.tris, np.int64).reshape(-1, 3)
    lv = points_in_C(V, infl)
    out = [V[~lv].tobytes()]
    if len(T):
        flag = wedge_flags(f)
        keep = ~rows_in_cells(V[T].reshape(len(T), 9), infl, 9)      # skipped only if the WHOLE triangle lies in C
        Tk = T[keep]
        refs = Tk.reshape(-1)
        uniq, first = np.unique(refs, return_index=True)
        order = np.argsort(first)                          # labels by first appearance
        rank = np.empty(len(uniq), np.int64)
        rank[order] = np.arange(len(uniq))
        label = rank[np.searchsorted(uniq, refs)].reshape(-1, 3)
        out += [V[Tk].reshape(len(Tk), 9).tobytes(), flag[keep].tobytes(), label.tobytes()]
    if f.lines and len(V) > 1:
        S = np.concatenate([V[:-1], V[1:]], axis=1)
        out.append(S[~rows_in_cells(S, infl, 6)].tobytes())
    return tuple(out)


def _finite_problems(*scenes) -> list:
    out = []
    for sc in scenes:
        for i, f in sc.items():
            try:
                exact.check_domain(f.verts, "vertices")
            except exact.DomainError as e:
                out.append({"cls": f.cls, "key": f.key, "check": "C0-domain", "op": None, "cells": None,
                            "why": f"{f.cls} {f.key} (source {f.source_id}) has {e}"})
                continue
            try:
                wedge_flags(f)
            except WedgeError as e:
                out.append({"cls": f.cls, "key": f.key, "check": "C0-wedge", "op": None, "cells": None,
                            "why": f"{f.cls} {f.key} (source {f.source_id}): {e}"})
    return out


def certify(base, new, infl: Influence, targets: set, same=None, base_rels=(), new_rels=()) -> list:
    """base, new: the features of B0 (layer-free baseline) and B1 (edited), as lists (or dicts) of SceneFeature, indexed by
    FULL release identity (source_id, key); a repeated identity is a violation (C0-identity). targets: the full identities
    the ops own; only those are exempt. Every field the release encodes is compared (FIELDS), every geometry primitive
    (triangles, polyline segments, vertices) must lie in C, and the ENCODED ORDER of the vertices and triangles outside C is
    compared (C5-order). Non-finite or out-of-domain vertices anywhere are a violation (C0-domain). `same` is accepted for
    older callers and ignored. -> list of violations {cls, key, check, why, op, cells}; empty = certified.
    Relations are compared as records and their endpoints resolve by full identity."""
    try:
        ia, ib = index_scene(base), index_scene(new)
    except SceneError as e:
        return [{"cls": "scene", "key": "", "check": "C0-identity", "why": str(e), "op": None, "cells": None}]
    targets = _targets(targets)
    bad = _finite_problems(ia, ib)
    if bad:
        return bad
    out = []
    for ik in sorted(set(ia) | set(ib)):
        if ik in targets:
            continue
        a, b = ia.get(ik), ib.get(ik)
        cls, key = (b or a).cls, ik[1]
        fd = field_diff(a, b)
        if not fd:
            continue
        what = "missing from the edited scene" if b is None else "absent from the baseline" if a is None else "changed"
        if a is not None and b is not None and a.cls != b.cls:
            out.append(_v(cls, key, "C0-class", f"{key} (source {ik[0]}) changed class {a.cls} -> {b.cls}", infl, np.zeros((0, 9))))
            continue
        gd = geom_diff(a, b)
        nrows = sum(len(v) for v in gd.values())
        n0 = len(out)
        if cls == "terrain" and key not in infl.T:
            out.append(_v(cls, key, "C3-tile", f"terrain tile {key} {what} but is outside the influence tiles ({', '.join(fd)})", infl, gd["tri"][:, :9]))
            continue
        if cls == "building" and not (ik[0] == infl.bsrc and key in infl.K):
            out.append(_v(cls, key, "C3-cluster", f"building {key} (source {ik[0]}) {what} but is outside the footprint cluster ({', '.join(fd)})", infl, gd["tri"][:, :9]))
            continue
        bad = {"tri": gd["tri"][~rows_in_cells(gd["tri"][:, :9], infl, 9)], "seg": gd["seg"][~rows_in_cells(gd["seg"], infl, 6)],
               "pt": gd["pt"][~points_in_C(gd["pt"], infl)]}
        nbad = sum(len(v) for v in bad.values())
        if nbad:
            first = next(k for k in ("tri", "seg", "pt") if len(bad[k]))
            out.append(_v(cls, key, "C1" if (a is None or b is None) else "C3-cell",
                          f"{cls} {key} {what}: {nbad} of {nrows} differing primitives ({', '.join(f'{len(v)} {k}' for k, v in bad.items() if len(v))}) "
                          f"lie outside the influence cells; fields {', '.join(fd)}", infl, bad[first][:, :{"tri": 9, "seg": 6, "pt": 3}[first]], {"tri": 9, "seg": 6, "pt": 3}[first]))
        elif not nrows:                       # fields, vertex order or an empty feature only: it must touch C
            vv = (b if b is not None else a).verts
            if not verts_touch_C(vv, infl):
                out.append(_v(cls, key, "C2", f"{cls} {key} {what} ({', '.join(fd)}) with no vertex in the influence cells", infl, np.zeros((0, 9))))
        if len(out) == n0 and a is not None and b is not None and canonical_far(a, infl) != canonical_far(b, infl):
            out.append(_v(cls, key, "C5-order", f"{cls} {key} (source {ik[0]}): the encoded order of the vertices or triangles outside the "
                          f"influence cells changed ({', '.join(fd)})", infl, np.zeros((0, 9))))
    out += _relations(ia, ib, infl, targets, base_rels, new_rels)
    return out


def _relations(ia, ib, infl, targets, base_rels, new_rels) -> list:
    """Relations are compared as records, FAIL CLOSED: a relation (a crossing of two features, no location recorded) that
    appears, vanishes or changes is a violation C4, whatever its endpoints touch. A relation carries no geometry, so no
    reading of 'near' can show that its crossing lies inside C (a near endpoint may cross a far one far away). An edit that
    must change a crossing is refused."""
    ra, rb = Counter(rel_record(r) for r in base_rels), Counter(rel_record(r) for r in new_rels)
    if ra == rb:
        return []
    ends = {}
    for r in list(base_rels) + list(new_rels):
        ends[rel_record(r)] = [tuple(r.over), tuple(r.under)]
    return [{"cls": "relation", "key": "|".join(f"{a}/{b}" for a, b in ends[rec]), "check": "C4", "op": None, "cells": None,
             "why": f"relation between {', '.join(f'{a}/{b}' for a, b in ends[rec])} changed (relations are never admitted as local)"}
            for rec in sorted(set((ra - rb).elements()) | set((rb - ra).elements()))]


def _v(cls, key, check, why, infl, rows, width: int = 9) -> dict:
    op, cells = _nearest(infl, rows, width)
    return {"cls": cls, "key": key, "check": check, "why": why, "op": op, "cells": cells}


def neighbours(base, new, infl: Influence, targets: set, same=None) -> list:
    """The report list: every changed non-target feature with its reason (cluster | tile | candidate | cells), AND every
    neighbour of the edit whose output is unchanged: the building cluster (touching ones flagged) and the candidates within
    contact (change: unchanged). Features are indexed by full identity (an unindexable scene lists nothing: certify refuses it)."""
    try:
        ia, ib = index_scene(base), index_scene(new)
    except SceneError:
        return []
    targets = _targets(targets)
    out, listed = [], set()
    for ik in sorted(set(ia) | set(ib)):
        if ik in targets:
            continue
        a, b = ia.get(ik), ib.get(ik)
        if a is not None and b is not None and same_feature(a, b):
            continue
        cls, key = (b or a).cls, ik[1]
        reason = ("cluster" if cls == "building" and ik[0] == infl.bsrc and key in infl.K else "tile" if cls == "terrain" and key in infl.T
                  else "candidate" if key.split("#")[0] in infl.Q else "cells")
        out.append({"class": cls, "key": key, "reason": reason, "change": "removed" if b is None else "added" if a is None else "changed"})
        listed.add(key)
    for k in sorted(infl.K - {t[1] for t in targets if t[0] == infl.bsrc} - listed):
        out.append({"class": "building", "key": k, "reason": "cluster", "change": "unchanged", "touching": k in infl.touch})
    for k, inp in sorted(infl.Q.items()):
        if k not in listed:
            out.append({"class": inp, "key": k, "reason": "candidate", "change": "unchanged"})
    for e in out:
        if e["class"] == "building" and "touching" not in e:
            e["touching"] = e["key"] in infl.touch
    return out
