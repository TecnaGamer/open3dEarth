"""M3-T: error-bounded adaptive terrain (design: compiler/real/DESIGN_M3T.md). Active only when the region sets
params.terrain_mode = "adaptive"; otherwise terrain.build_field and the uniform drape grid are used unchanged.

ONE ground field at source resolution (AdaptiveField): one node per DTM pixel, AT the pixel centre, value = the raw
observation (void-filled by pull-push and flagged INFERRED; road-graded as in M2 with the same metric window). It
keeps terrain.Field's API with the 2 m drape cell as the clearance/ownership cell. Refinement (per 2 m cell, then per
1 m half-cell while a cell spans more than 2 nodes per axis): a cell stays a few triangles while the least-squares
plane over every node whose bilinear patch touches the closed cell misses a node by at most eps/2; otherwise it is
split on its grid-aligned midlines, and a cell of <= 2 nodes per axis receives lines through its node rows/columns,
so the raw observations themselves become mesh vertices. Lines join the level-0 arrangement as extra (unowned)
linework (GEOS snap-rounding nodes them with every feature boundary: no T-junctions, owners unchanged).
Bound (DEDUCED): every emitted vertex is a bilinear sample of the field; field - plane is the bilinear interpolant of
node residuals; a PL interpolant reproduces the plane: |mesh - field| <= 2 * (eps / 2) in every unsplit cell, whatever
feature boundaries cut it. At the region border the field extrapolates linearly over the outer half pixel (virtual
nodes 2 z0 - z1), so planes stay planes and the bound covers the border strip.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import shapely
from numpy.lib.stride_tricks import sliding_window_view

from .terrain import Field, _box, _pull_push
from .terrain_tin import TinSurface, build_tin

ADAPTIVE_VERSION = "terrain-adaptive@2"         # @2: pixel-centre nodes (raw observations), node lines at the finest level
DRAPED_CLASSES = ("terrain", "road", "road_verge", "ground_unclassified", "footway")


def _pad_linear(a: np.ndarray) -> np.ndarray:
    """One virtual node on every side, linearly extrapolated (columns first, then rows: corners bilinear)."""
    p = np.empty((a.shape[0] + 2, a.shape[1] + 2))
    p[1:-1, 1:-1] = a
    p[1:-1, 0] = 2 * a[:, 0] - a[:, 1]
    p[1:-1, -1] = 2 * a[:, -1] - a[:, -2]
    p[0, :] = 2 * p[1, :] - p[2, :]
    p[-1, :] = 2 * p[-2, :] - p[-3, :]
    return p


@dataclass
class AdaptiveField(Field):
    """z / inferred / graded: the 2 m grid-corner VIEW (bilinear samples), so cell-indexed callers keep their shapes.
    zf / inferred_f / graded_f: the authoritative node lattice, node (j, i) at (x0 + (i + .5) fcell, y0 + (j + .5) fcell).
    upper / lower / cell_max: max / min over every node (incl. virtual border nodes) whose bilinear patch touches the
    closed 2 m cell, which bounds every draped vertex in the cell and therefore every planar triangle inside it."""
    zf: np.ndarray = None
    inferred_f: np.ndarray = None
    graded_f: np.ndarray = None
    fcell: float = 0.0

    @property
    def k(self) -> int:
        return int(round(self.cell / self.fcell))

    def _fbil(self, arr, x, y, extrapolate):
        fx = (np.asarray(x, np.float64) - self.x0) / self.fcell - 0.5
        fy = (np.asarray(y, np.float64) - self.y0) / self.fcell - 0.5
        ny, nx = arr.shape
        if not extrapolate:
            fx = np.clip(fx, 0.0, nx - 1.0)
            fy = np.clip(fy, 0.0, ny - 1.0)
        i = np.clip(np.floor(fx).astype(np.int64), 0, nx - 2)
        j = np.clip(np.floor(fy).astype(np.int64), 0, ny - 2)
        tx, ty = fx - i, fy - j
        a = arr.astype(np.float64)
        return ((a[j, i] * (1 - tx) + a[j, i + 1] * tx) * (1 - ty)
                + (a[j + 1, i] * (1 - tx) + a[j + 1, i + 1] * tx) * ty)

    def sample(self, x, y):
        return self._fbil(self.zf, x, y, True)

    def inferred_weight(self, x, y):
        return self._fbil(self.inferred_f, x, y, False)

    def graded_weight(self, x, y):
        return self._fbil(self.graded_f, x, y, False)

    def _cells(self, red):
        """Per 2 m cell (c_j, c_i): red over padded nodes [c k, c k + k + 1] (= real nodes [c k - 1, c k + k])."""
        k = self.k
        nyc, nxc = self.z.shape[0] - 1, self.z.shape[1] - 1
        w = sliding_window_view(_pad_linear(self.zf), (k + 2, k + 2))[::k, ::k][:nyc, :nxc]
        return red(w, axis=(2, 3))

    def cell_max(self, ii, jj):
        if getattr(self, "_cellmax", None) is None:
            self._cellmax = self._cells(np.max)
        return self._cellmax[np.asarray(jj, np.int64), np.asarray(ii, np.int64)]

    def _dilated(self, attr, fn, red):
        if getattr(self, attr, None) is None:
            cm = self._cells(red)
            p = np.pad(cm, 1, mode="edge")
            d = cm.copy()
            for dj in (0, 1, 2):
                for di in (0, 1, 2):
                    d = fn(d, p[dj: dj + cm.shape[0], di: di + cm.shape[1]])
            setattr(self, attr, d)
        return getattr(self, attr)

    def _lookup(self, d, x, y):
        ny, nx = d.shape
        i = np.clip(np.floor((np.asarray(x, np.float64) - self.x0) / self.cell).astype(np.int64), 0, nx - 1)
        j = np.clip(np.floor((np.asarray(y, np.float64) - self.y0) / self.cell).astype(np.int64), 0, ny - 1)
        return d[j, i]

    def upper(self, x, y):
        return self._lookup(self._dilated("_cm", np.maximum, np.max), x, y)

    def lower(self, x, y):
        return self._lookup(self._dilated("_cmin", np.minimum, np.min), x, y)


def build_adaptive_field(dtm, bbox, cell: float, fcell: float, road_geom=None, grading_window: int = 1) -> AdaptiveField:
    x0, y0, x1, y1 = bbox
    if abs(dtm.x0 - x0) > 1e-9:
        raise ValueError("DTM and bbox west edges differ")
    if abs(fcell - dtm.res) > 1e-9:
        raise ValueError("terrain_fine_cell must equal the DTM resolution (nodes are the pixel centres)")
    k = cell / fcell
    if abs(k - round(k)) > 1e-9 or round(k) < 1:
        raise ValueError("terrain_fine_cell must divide drape_cell")
    k = int(round(k))
    nx, ny = int(round((x1 - x0) / fcell)), int(round((y1 - y0) / fcell))
    raw = np.full((ny, nx), np.nan)
    a = dtm.z[::-1, :]                                           # row 0 = south
    h, w = min(a.shape[0], ny), min(a.shape[1], nx)
    raw[:h, :w] = a[:h, :w]
    inferred = np.isnan(raw)
    z = _pull_push(raw)
    graded = np.zeros_like(inferred)
    if road_geom is not None and not road_geom.is_empty and grading_window > 1:
        X, Y = np.meshgrid(x0 + (np.arange(nx) + 0.5) * fcell, y0 + (np.arange(ny) + 0.5) * fcell)
        shapely.prepare(road_geom)
        graded = shapely.contains_xy(road_geom, X, Y)
        z = np.where(graded, _box(z, (grading_window // 2) * k), z)       # same metric window as the 2 m grading
    f = AdaptiveField(None, None, None, x0, y0, cell, zf=z, inferred_f=inferred, graded_f=graded, fcell=fcell)
    gx, gy = np.meshgrid(x0 + np.arange(nx // k + 1) * cell, y0 + np.arange(ny // k + 1) * cell)
    f.z = f.sample(gx, gy)
    f.inferred = f.inferred_weight(gx, gy) > 0
    f.graded = f.graded_weight(gx, gy) > 0
    return f


def plane_residual(zp: np.ndarray, ja: np.ndarray, ia: np.ndarray, m: int) -> np.ndarray:
    """Max |node - least-squares plane| over padded nodes [ja, ja + m + 1] x [ia, ia + m + 1] (the m + 2 nodes per
    axis whose bilinear patches touch the cell [ja, ja + m] x [ia, ia + m] in grid units)."""
    n = m + 2
    u = np.arange(n, dtype=np.float64) - (n - 1) / 2.0
    U = np.broadcast_to(u[None, :], (n, n))
    V = np.broadcast_to(u[:, None], (n, n))
    su2 = float((U * U).sum())
    out = np.empty(len(ja))
    chunk = max(1, 4_000_000 // (n * n))
    for s in range(0, len(ja), chunk):
        jj = ja[s:s + chunk, None, None] + np.arange(n)[None, :, None]
        ii = ia[s:s + chunk, None, None] + np.arange(n)[None, None, :]
        w = zp[jj, ii]
        a = w.mean(axis=(1, 2))
        b = (w * U).sum(axis=(1, 2)) / su2
        c = (w * V).sum(axis=(1, 2)) / su2
        r = w - (a[:, None, None] + b[:, None, None] * U + c[:, None, None] * V)
        out[s:s + chunk] = np.abs(r).max(axis=(1, 2))
    return out


def refine_cells(field: AdaptiveField, eps: float, skip_geom=None, exclude_geom=None):
    """Returns (segments (n,4) int64 [axis, fixed, a, b] in HALF fine-cell units from (x0, y0) (axis 0: vertical
    line x = fixed, y in [a, b]; axis 1: horizontal; even = grid-aligned, odd = through node centres), stats)."""
    k = field.k
    zp = _pad_linear(field.zf)
    nyc, nxc = field.z.shape[0] - 1, field.z.shape[1] - 1
    jc, ic = np.meshgrid(np.arange(nyc), np.arange(nxc), indexing="ij")
    ja, ia = (jc.ravel() * k).astype(np.int64), (ic.ravel() * k).astype(np.int64)
    skipped = 0
    if skip_geom is not None and not skip_geom.is_empty:
        fc = field.fcell
        boxes = shapely.box(field.x0 + ia * fc, field.y0 + ja * fc, field.x0 + (ia + k) * fc, field.y0 + (ja + k) * fc)
        shapely.prepare(skip_geom)
        sk = shapely.covers(skip_geom, boxes)
        skipped = int(sk.sum())
        ja, ia = ja[~sk], ia[~sk]
    excluded = 0
    if exclude_geom is not None and not exclude_geom.is_empty:     # declared exception: M2 2 m cells kept there
        fc = field.fcell
        boxes = shapely.box(field.x0 + ia * fc, field.y0 + ja * fc, field.x0 + (ia + k) * fc, field.y0 + (ja + k) * fc)
        shapely.prepare(exclude_geom)
        ex = shapely.intersects(exclude_geom, boxes)
        excluded = int(ex.sum())
        ja, ia = ja[~ex], ia[~ex]
    segs, per_level = [], []
    m = k
    node_cells = 0
    while len(ja) and m >= 1:
        res = plane_residual(zp, ja, ia, m)
        split = res > eps / 2.0
        per_level.append({"cell_mm": int(round(m * field.fcell * 1000)), "cells": int(len(ja)), "split": int(split.sum()),
                          "max_residual_mm": int(round(1000 * float(res.max())))})
        js, is_ = ja[split], ia[split]
        if not len(js):
            break
        if m > 2 and m % 2 == 0:                      # grid-aligned midlines -> four children
            h = m // 2
            segs.append(np.stack([np.zeros(len(js), np.int64), 2 * (is_ + h), 2 * js, 2 * (js + m)], 1))
            segs.append(np.stack([np.ones(len(js), np.int64), 2 * (js + h), 2 * is_, 2 * (is_ + m)], 1))
            ja = np.concatenate([js, js, js + h, js + h])
            ia = np.concatenate([is_, is_ + h, is_, is_ + h])
            m = h
            continue
        for t in range(m):                            # finest: lines through the cell's node rows / columns
            segs.append(np.stack([np.zeros(len(js), np.int64), 2 * (is_ + t) + 1, 2 * js, 2 * (js + m)], 1))
            segs.append(np.stack([np.ones(len(js), np.int64), 2 * (js + t) + 1, 2 * is_, 2 * (is_ + m)], 1))
        node_cells = int(len(js))
        break
    segs = np.concatenate(segs) if segs else np.zeros((0, 4), np.int64)
    return segs, {"cells_skipped_water": skipped, "cells_excluded_near_decks": excluded, "levels": per_level,
                  "node_resolution_cells": node_cells}


def merge_segments(segs: np.ndarray) -> np.ndarray:
    """Merge collinear overlapping/touching intervals per (axis, fixed); sorted, deterministic."""
    if not len(segs):
        return segs
    o = np.lexsort((segs[:, 3], segs[:, 2], segs[:, 1], segs[:, 0]))
    s = segs[o]
    key_new = np.r_[True, (s[1:, 0] != s[:-1, 0]) | (s[1:, 1] != s[:-1, 1])]
    out = []
    cur = s[0].copy()
    for r, new in zip(s[1:], key_new[1:]):
        if not new and r[2] <= cur[3]:
            if r[3] > cur[3]:
                cur[3] = r[3]
        else:
            out.append(cur)
            cur = r.copy()
    out.append(cur)
    return np.array(out, np.int64)


def segments_to_lines(segs: np.ndarray, field: AdaptiveField):
    if not len(segs):
        return []
    hc, x0, y0 = field.fcell / 2.0, field.x0, field.y0
    fixed, a, b = segs[:, 1] * hc, segs[:, 2] * hc, segs[:, 3] * hc
    v = (segs[:, 0] == 0)[:, None]
    p0 = np.where(v, np.stack([x0 + fixed, y0 + a], 1), np.stack([x0 + a, y0 + fixed], 1))
    p1 = np.where(v, np.stack([x0 + fixed, y0 + b], 1), np.stack([x0 + b, y0 + fixed], 1))
    return list(shapely.linestrings(np.stack([p0, p1], 1)))


def prepare(dtm, bbox, P: dict, road_geoms=(), skip_geoms=(), deck_outlines=(), carriage_geoms=()):
    """Region params -> (AdaptiveField, refinement lines, report). road_geoms: raw level-0 road source polygons
    (grading mask, decided before the partition so the field is final); skip_geoms: water polygons (constant level,
    never draped: cells they cover are not refined); deck_outlines: elevated-structure outlines. Cells within
    terrain_deck_margin_mm of them keep the M2 2 m tessellation (declared exception, reported): deck landings and
    at-grade deck cells are built from the level-0 nodes there (M2-b/c), and a source-resolution ground under a
    landing produced a steep road/deck coincidence in Rotterdam (gate DOUBLE_OWNERSHIP, LOCAL-MEASURED)."""
    f = prepare_field(dtm, bbox, P, road_geoms, carriage_geoms)
    lines, rep = refine_lines(f, P, skip_geoms, deck_outlines)
    return f, lines, rep


def kerbs_enabled(P: dict) -> bool:
    """M3-T3: two-domain kerb ground (KerbTinField) only with the TIN ground and params.kerbs == 'dtm'."""
    return P.get("kerbs") == "dtm" and P.get("terrain_mode", "grid") == "adaptive" and \
        P.get("terrain_mesh", "quadtree") == "tin"


def prepare_field(dtm, bbox, P: dict, road_geoms=(), carriage_geoms=()) -> AdaptiveField:
    roads = [shapely.make_valid(g) for g in road_geoms if g is not None and not g.is_empty]
    road_union = shapely.union_all(np.array(roads, dtype=object)) if roads else None
    car = [shapely.make_valid(g) for g in carriage_geoms if g is not None and not g.is_empty]
    if kerbs_enabled(P) and car:
        base = build_adaptive_field(dtm, bbox, P["drape_cell_mm"] / 1000.0, P["terrain_fine_cell_mm"] / 1000.0, None, 1)
        return KerbTinField.build(base, P, shapely.union_all(np.array(car, dtype=object)), road_union)
    f = build_adaptive_field(dtm, bbox, P["drape_cell_mm"] / 1000.0, P["terrain_fine_cell_mm"] / 1000.0, road_union,
                             int(P.get("road_grading_window_cells", 1)))
    if P.get("terrain_mesh", "quadtree") == "tin":          # M3-T2: the greedy TIN of the nodes IS the ground surface
        f = TinField.from_nodes(f, P["terrain_max_error_mm"] / 1000.0, int(P.get("terrain_tin_step_mm", 64000)))
    return f


def refine_lines(f: AdaptiveField, P: dict, skip_geoms=(), deck_outlines=()):
    """(refinement lines, report) for a built field; see prepare for the arguments."""
    if isinstance(f, TinField):
        return f.lines(P, skip_geoms, deck_outlines)
    eps = P["terrain_max_error_mm"] / 1000.0
    skip = [shapely.make_valid(g) for g in skip_geoms if g is not None and not g.is_empty]
    skip_union = shapely.union_all(np.array(skip, dtype=object)) if skip else None
    outl = [g for g in deck_outlines if g is not None and not g.is_empty]
    margin = P.get("terrain_deck_margin_mm", 4000) / 1000.0
    excl = shapely.buffer(shapely.union_all(np.array(outl, dtype=object)), margin) if outl else None
    segs, st = refine_cells(f, eps, skip_union, excl)
    merged = merge_segments(segs)
    lines = segments_to_lines(merged, f)
    rep = {"version": ADAPTIVE_VERSION, "fine_cell_mm": P["terrain_fine_cell_mm"], "max_error_mm": P["terrain_max_error_mm"],
           "deck_margin_mm": int(P.get("terrain_deck_margin_mm", 4000)),
           "fine_nodes": int(f.zf.size), "fine_inferred_nodes": int(f.inferred_f.sum()),
           "fine_graded_nodes": int(f.graded_f.sum()), "split_segments": int(len(segs)), "merged_lines": int(len(lines)),
           **st}
    return lines, rep


def mark_shading(features, P: dict):
    """Visual-only normal policy (adaptive mode): draped level-0 surfaces get ("shading", "crease<deg>"); the glb
    exporter derives crease-angle normals across all flagged features. Collision and geometry are unaffected."""
    if P.get("terrain_mode", "grid") != "adaptive":
        return 0
    tag = f"crease{int(P.get('terrain_crease_deg', 35))}"
    n = 0
    for f in features:
        if f.lines or f.cls not in DRAPED_CLASSES or not len(f.tris):
            continue
        if int(f.attrs.get("level", 0) or 0) != 0:
            continue
        f.attrs["shading"] = tag
        n += 1
    return n


def level0_cell(P: dict) -> float:
    """Grid cell noded into the LEVEL-0 arrangement: 0 with the M3-T2 TIN (its edges and the 2 m guard cells are
    supplied as extra lines instead); the drape cell otherwise (elevated levels always keep the drape cell)."""
    if P.get("terrain_mode", "grid") == "adaptive" and P.get("terrain_mesh", "quadtree") == "tin":
        return 0.0
    return P["drape_cell_mm"] / 1000.0


@dataclass
class TinField(AdaptiveField):
    """M3-T2 ground surface = greedy TIN of the node lattice (terrain_tin.py, DESIGN_M3T2.md). sample() is the PL
    TIN; inferred/graded weights are per-triangle flags (1 if any node inside the triangle is void-filled / graded);
    cell_max / upper / lower use the EXACT extrema of the TIN over each closed 2 m cell (dilated 3 x 3 as before)."""
    tin: TinSurface = None
    tin_stats: dict = None
    eps: float = 0.0

    @classmethod
    def from_nodes(cls, f: AdaptiveField, eps: float, step_mm: int):
        zp = _pad_linear(f.zf)
        care = np.pad(~f.inferred_f, 1, mode="edge")           # bound applies to observed (incl. graded) nodes
        step = max(2, int(round(step_mm / 1000.0 / f.fcell)))
        T, st = build_tin(zp, care, eps, step)
        inf_p = np.pad(f.inferred_f, 1, mode="edge")
        gr_p = np.pad(f.graded_f, 1, mode="edge")
        from .terrain_tin import _flags
        s = TinSurface(T, zp, f.x0, f.y0, f.fcell, _flags(T, zp.shape[1], inf_p), _flags(T, zp.shape[1], gr_p))
        t = cls(None, None, None, f.x0, f.y0, f.cell, zf=f.zf, inferred_f=f.inferred_f, graded_f=f.graded_f,
                fcell=f.fcell, tin=s, tin_stats=st, eps=eps)
        nxc, nyc = f.z.shape[1] - 1, f.z.shape[0] - 1
        t._tmax, t._tmin = s.cell_extrema(f.cell, nxc, nyc)
        gx, gy = np.meshgrid(f.x0 + np.arange(nxc + 1) * f.cell, f.y0 + np.arange(nyc + 1) * f.cell)
        t.z = s.sample(gx, gy)
        t.inferred = s.tri_flag(s.tri_inferred, gx, gy) > 0
        t.graded = s.tri_flag(s.tri_graded, gx, gy) > 0
        return t

    def sample(self, x, y):
        return self.tin.sample(x, y)

    def inferred_weight(self, x, y):
        return self.tin.tri_flag(self.tin.tri_inferred, x, y)

    def graded_weight(self, x, y):
        return self.tin.tri_flag(self.tin.tri_graded, x, y)

    def _cells(self, red):
        return self._tmax if red is np.max else self._tmin

    def guard_cells(self, skip_geoms=(), deck_outlines=(), margin=4.0):
        """2 m cells that keep their grid lines (faces never leave them): cells meeting a water boundary (shore rule:
        shore-raised vertices bound only the cells they touch) and cells within `margin` of an elevated outline or
        inside it (landings / at-grade deck cells are resolved per cell, M2-a/b). Returns bool (nyc, nxc)."""
        nyc, nxc = self.z.shape[0] - 1, self.z.shape[1] - 1
        jc, ic = np.meshgrid(np.arange(nyc), np.arange(nxc), indexing="ij")
        boxes = shapely.box(self.x0 + ic * self.cell, self.y0 + jc * self.cell, self.x0 + (ic + 1) * self.cell,
                            self.y0 + (jc + 1) * self.cell).ravel()
        g = np.zeros(boxes.shape, bool)
        zones = []
        water = [shapely.make_valid(w) for w in skip_geoms if w is not None and not w.is_empty]
        if water:
            zones.append(shapely.boundary(shapely.union_all(np.array(water, dtype=object))))
        outl = [o for o in deck_outlines if o is not None and not o.is_empty]
        if outl:
            u = shapely.union_all(np.array(outl, dtype=object))
            filled = shapely.union_all(shapely.get_parts(shapely.polygonize(shapely.get_parts(shapely.union_all(
                shapely.get_parts(u))))))
            zones.append(shapely.buffer(u, margin))
            if not filled.is_empty:
                zones.append(filled)
        for zn in zones:
            if zn.is_empty:
                continue
            shapely.prepare(zn)
            g |= shapely.intersects(zn, boxes)
        return g.reshape(nyc, nxc)

    def lines(self, P: dict, skip_geoms=(), deck_outlines=()):
        margin = P.get("terrain_deck_margin_mm", 0) / 1000.0       # TIN: no margin needed (both regions pass the gate)
        g = self.guard_cells(skip_geoms, deck_outlines, margin)
        k = self.k
        jj, ii = np.nonzero(g)
        segs = np.concatenate([                                  # the four sides of every guard cell, half-fine units
            np.stack([np.zeros(len(ii), np.int64), 2 * k * ii, 2 * k * jj, 2 * k * (jj + 1)], 1),
            np.stack([np.zeros(len(ii), np.int64), 2 * k * (ii + 1), 2 * k * jj, 2 * k * (jj + 1)], 1),
            np.stack([np.ones(len(ii), np.int64), 2 * k * jj, 2 * k * ii, 2 * k * (ii + 1)], 1),
            np.stack([np.ones(len(ii), np.int64), 2 * k * (jj + 1), 2 * k * ii, 2 * k * (ii + 1)], 1)]) \
            if len(ii) else np.zeros((0, 4), np.int64)
        grid = segments_to_lines(merge_segments(segs), self)
        E = self.tin.world_edges()
        tin_lines = list(shapely.linestrings(E))
        rep = {"version": ADAPTIVE_VERSION + "+" + self.tin_stats["version"], "mesh": "tin",
               "max_error_mm": P["terrain_max_error_mm"], "fine_cell_mm": P["terrain_fine_cell_mm"],
               "deck_margin_mm": int(round(margin * 1000)), "fine_nodes": int(self.zf.size),
               "fine_inferred_nodes": int(self.inferred_f.sum()), "fine_graded_nodes": int(self.graded_f.sum()),
               "guard_cells": int(g.sum()), "cells": int(g.size), "guard_lines": len(grid), "tin_edges": len(tin_lines),
               "tin_triangles_inferred": int(self.tin.tri_inferred.sum()),
               "tin_triangles_graded": int(self.tin.tri_graded.sum()), **{"tin_" + k_: v for k_, v in self.tin_stats.items()}}
        return tin_lines + grid, rep


# ---- M3-T3: two-domain ground for kerbs (DESIGN_M3T3.md) ---------------------------------------------------------------
KERB_VERSION = "kerb-domains@1"


def _masked_box(z, m, r):
    """Box mean of z over the nodes where m is True (normalised convolution, window 2r+1); NaN where no m node."""
    from .terrain import _box
    num = _box(np.where(m, z, 0.0), r)
    den = _box(m.astype(np.float64), r)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(den > 0, num / np.where(den > 0, den, 1.0), np.nan)


def _dilate(m, r):
    """Square binary dilation by r nodes (edge-padded)."""
    p = np.pad(m, r, mode="constant")
    out = np.zeros_like(m)
    for dj in range(2 * r + 1):
        for di in range(2 * r + 1):
            out |= p[dj: dj + m.shape[0], di: di + m.shape[1]]
    return out


@dataclass
class KerbTinField(TinField):
    """M3-T3: the ground is TWO error-bounded TINs, one per domain: the CARRIAGEWAY domain (union of level-0 drivable
    road source polygons) and the REST. Each domain's nodes are graded over their own domain only (masked box mean,
    same metric window as M2), void outside the domain and pull-push extended (INFERRED, never bound); each TIN bounds
    |G - z| <= eps at its own observed nodes. Carriageway faces drape on G_C, every other draped face on G_R, so a kerb
    observed in the DTM survives as a height difference at the shared boundary (scene-level kerb decision: kerbs.py).
    sample() = G_C on the closed carriageway domain, else G_R (walls, buildings, clamps). Clearance cell bounds: max of
    G_C extrema over cells meeting the domain and G_R extrema over cells meeting its complement (exact per surface)."""
    tin_c: TinField = None
    tin_r: TinField = None
    cdom: object = None
    obs_c: np.ndarray = None           # observed carriageway node within kerb_obs_reach of the node (dilated mask)
    obs_r: np.ndarray = None
    c_offset: object = None            # kerbs.py lowering-only blend fields (set after the kerb decisions), <= 0
    r_offset: object = None
    r_fn: object = None                # M3-K (kerbs@2): rest-side field (kerb band); replaces tin_r + r_offset when set

    @classmethod
    def build(cls, base: AdaptiveField, P: dict, carriage_union, road_union):
        eps = P["terrain_max_error_mm"] / 1000.0
        step = int(P.get("terrain_tin_step_mm", 64000))
        fc = base.fcell
        ny, nx = base.zf.shape
        X, Y = np.meshgrid(base.x0 + (np.arange(nx) + 0.5) * fc, base.y0 + (np.arange(ny) + 0.5) * fc)
        shapely.prepare(carriage_union)
        C = shapely.contains_xy(carriage_union, X, Y)
        Rd = np.zeros_like(C)
        if road_union is not None and not road_union.is_empty:
            shapely.prepare(road_union)
            Rd = shapely.contains_xy(road_union, X, Y) & ~C
        raw_inf = base.inferred_f
        z = base.zf                                     # raw observations, voids pull-push filled (INFERRED)
        r = (int(P.get("road_grading_window_cells", 1)) // 2) * base.k
        zg = z.copy()
        if r > 0:
            obs = ~raw_inf
            for m in (C, Rd):                           # grade each road domain over its own observed nodes only
                g = _masked_box(z, m & obs, r)
                zg = np.where(m & np.isfinite(g), g, zg)
        graded = (C | Rd) if r > 0 else np.zeros_like(C)

        def domain_field(dom):
            vals = np.where(dom & ~raw_inf, zg, np.nan)
            ext = _pull_push(vals)                      # extension beyond the domain: INFERRED, never bound
            f = AdaptiveField(None, None, None, base.x0, base.y0, base.cell, zf=ext, inferred_f=~(dom & ~raw_inf),
                              graded_f=graded & dom, fcell=fc)
            f.z = base.z
            return TinField.from_nodes(f, eps, step)
        tc, tr = domain_field(C), domain_field(~C)
        reach = max(1, int(round(P.get("kerb_obs_reach_mm", 1000) / 1000.0 / fc)))
        t = cls(None, None, None, base.x0, base.y0, base.cell, zf=np.where(C, tc.zf, tr.zf), inferred_f=raw_inf,
                graded_f=graded, fcell=fc, tin=tr.tin, tin_stats={"version": tr.tin_stats["version"] + "+" + KERB_VERSION,
                                                                  "carriageway": tc.tin_stats, "rest": tr.tin_stats},
                eps=eps, tin_c=tc, tin_r=tr, cdom=carriage_union,
                obs_c=_dilate(C & ~raw_inf, reach), obs_r=_dilate(~C & ~raw_inf, reach))
        nyc, nxc = base.z.shape[0] - 1, base.z.shape[1] - 1
        jc, ic = np.meshgrid(np.arange(nyc), np.arange(nxc), indexing="ij")
        boxes = shapely.box(base.x0 + ic * base.cell, base.y0 + jc * base.cell, base.x0 + (ic + 1) * base.cell,
                            base.y0 + (jc + 1) * base.cell)
        meet_c = shapely.intersects(carriage_union, boxes)
        meet_r = ~shapely.covers(carriage_union, boxes)
        t._tmax = np.maximum(np.where(meet_c, tc._tmax, -np.inf), np.where(meet_r, tr._tmax, -np.inf))
        t._tmin = np.minimum(np.where(meet_c, tc._tmin, np.inf), np.where(meet_r, tr._tmin, np.inf))
        t.z = t.sample(*np.meshgrid(base.x0 + np.arange(nxc + 1) * base.cell, base.y0 + np.arange(nyc + 1) * base.cell))
        t.inferred = t.inferred_weight(*np.meshgrid(base.x0 + np.arange(nxc + 1) * base.cell,
                                                    base.y0 + np.arange(nyc + 1) * base.cell)) > 0
        t.graded = np.zeros_like(t.inferred)
        t.domain_stats = {"version": KERB_VERSION, "carriageway_nodes": int(C.sum()), "road_rest_nodes": int(Rd.sum()),
                          "grading_radius_nodes": int(r), "obs_reach_nodes": int(reach),
                          "tin_c_vertices": int(tc.tin_stats.get("vertices", 0)), "tin_r_vertices": int(tr.tin_stats.get("vertices", 0))}
        return t

    def in_c(self, x, y):
        return shapely.intersects_xy(self.cdom, np.asarray(x, np.float64), np.asarray(y, np.float64))

    def sample_c(self, x, y):
        z = self.tin_c.sample(x, y)
        return z if self.c_offset is None else z + self.c_offset(x, y)

    def sample_r(self, x, y):
        if self.r_fn is not None:
            return self.r_fn(x, y)
        z = self.tin_r.sample(x, y)
        return z if self.r_offset is None else z + self.r_offset(x, y)

    def sample(self, x, y):
        x, y = np.asarray(x, np.float64), np.asarray(y, np.float64)
        return np.where(self.in_c(x, y), self.sample_c(x, y), self.sample_r(x, y))

    def _flag(self, name, x, y):
        x, y = np.asarray(x, np.float64), np.asarray(y, np.float64)
        a = getattr(self.tin_c, name)(x, y)
        b = getattr(self.tin_r, name)(x, y)
        return np.where(self.in_c(x, y), a, b)

    def inferred_weight(self, x, y):
        return self._flag("inferred_weight", x, y)

    def graded_weight(self, x, y):
        return self._flag("graded_weight", x, y)

    def observed_both(self, x, y):
        """Kerb height support: an observed carriageway node AND an observed rest node within kerb_obs_reach."""
        i = np.clip(np.floor((np.asarray(x, np.float64) - self.x0) / self.fcell).astype(np.int64), 0, self.zf.shape[1] - 1)
        j = np.clip(np.floor((np.asarray(y, np.float64) - self.y0) / self.fcell).astype(np.int64), 0, self.zf.shape[0] - 1)
        return self.obs_c[j, i] & self.obs_r[j, i]

    def lines(self, P: dict, skip_geoms=(), deck_outlines=()):
        """G_C edges inside the closed carriageway domain + G_R edges outside its interior (+ guard cells): every face
        of a carriageway piece lies inside one G_C triangle and every other draped face (outside the domain) inside
        one G_R triangle, so the delivered mesh IS the domain's TIN (invariant 1 of DESIGN_M3T2, per domain)."""
        grid_and_r, rep = TinField.lines(self.tin_r, P, skip_geoms, deck_outlines)
        n_r = len(self.tin_r.tin.world_edges())
        r_lines = np.array(grid_and_r[:n_r], dtype=object)
        guard = grid_and_r[n_r:]
        cdom = self.cdom
        shapely.prepare(cdom)
        c_lines = np.array(list(shapely.linestrings(self.tin_c.tin.world_edges())), dtype=object)
        # M3-K: G_C edges also inside the rest-side kerb band (kerb_band + kerb_blend), so every rest face there lies in
        # ONE G_C triangle and the band surface G_C + h is affine on it (DESIGN_M3T3 M3-K)
        reach = (P.get("kerb_band_mm", 250) + P.get("kerb_blend_mm", 750)) / 1000.0
        cnode = shapely.buffer(cdom, reach) if reach > 0 else cdom
        shapely.prepare(cnode)
        keep_c = shapely.intersects(cnode, c_lines)
        c_in = shapely.intersection(c_lines[keep_c], cnode)
        inner = shapely.buffer(cdom, -1e-4)
        shapely.prepare(inner)
        cov = shapely.covered_by(r_lines, inner)
        cross = shapely.intersects(inner, r_lines) & ~cov
        r_out = list(r_lines[~cov & ~cross]) + list(shapely.difference(r_lines[cross], inner))
        out = [g for g in list(c_in) + r_out if g is not None and not g.is_empty]
        rep = dict(rep, kerb_domains=self.domain_stats, tin_edges_c=int(keep_c.sum()), tin_edges_r=int((~cov).sum()))
        return out + list(guard), rep
