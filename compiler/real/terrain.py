"""Bare-earth height field from the AHN DTM (vectorised numpy; no per-cell Python loops).

Field nodes sit on a regular grid of `cell` metres aligned to the slice's SW corner. Node value = mean of the valid
0.5 m DTM cells in the cell-sized window centred on the node (OBSERVED). Nodes with no valid DTM cell (water, building
footprints, bridge shadows: AHN DTM is ground-only) are filled by pull-push pyramid interpolation and flagged INFERRED in
`inferred` (bool per node). Road grading: inside road footprints the field is replaced by a box-smoothed copy (a simple,
documented grading; curbs/cross-fall are NOT modelled). All surfaces sample this ONE field, so shared edges get identical
heights (single authority for ground Z).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import shapely

TERRAIN_VERSION = "terrain-field@1"


@dataclass
class Field:
    z: np.ndarray            # (ny, nx) float64 m NAP, row 0 = south (y0)
    inferred: np.ndarray     # (ny, nx) bool
    graded: np.ndarray       # (ny, nx) bool
    x0: float
    y0: float
    cell: float

    @property
    def shape(self):
        return self.z.shape

    def _bilinear(self, arr, x, y):
        fx = (np.asarray(x, np.float64) - self.x0) / self.cell
        fy = (np.asarray(y, np.float64) - self.y0) / self.cell
        ny, nx = arr.shape
        fx = np.clip(fx, 0.0, nx - 1.000001)
        fy = np.clip(fy, 0.0, ny - 1.000001)
        i = np.floor(fx).astype(np.int64)
        j = np.floor(fy).astype(np.int64)
        tx, ty = fx - i, fy - j
        a = arr.astype(np.float64)
        return ((a[j, i] * (1 - tx) + a[j, i + 1] * tx) * (1 - ty)
                + (a[j + 1, i] * (1 - tx) + a[j + 1, i + 1] * tx) * ty)

    def sample(self, x, y):
        return self._bilinear(self.z, x, y)

    def upper(self, x, y):
        """Conservative upper bound of ANY draped level-0 surface near (x, y): max of the field nodes of the containing
        cell and its 8 neighbours. Every draped triangle lies inside one grid cell and its vertices are bilinear
        samples (within the cell's node range), so a deck vertex >= upper + gap clears every lower draped triangle in
        the cells it can touch (rigorous for the planar triangles, not merely at vertices)."""
        if getattr(self, "_cm", None) is None:
            z = self.z
            cm = np.maximum(np.maximum(z[:-1, :-1], z[1:, :-1]), np.maximum(z[:-1, 1:], z[1:, 1:]))
            p = np.pad(cm, 1, mode="edge")
            d = cm.copy()
            for dj in (0, 1, 2):
                for di in (0, 1, 2):
                    d = np.maximum(d, p[dj: dj + cm.shape[0], di: di + cm.shape[1]])
            self._cm = d
        ny, nx = self._cm.shape
        i = np.clip(np.floor((np.asarray(x, np.float64) - self.x0) / self.cell).astype(np.int64), 0, nx - 1)
        j = np.clip(np.floor((np.asarray(y, np.float64) - self.y0) / self.cell).astype(np.int64), 0, ny - 1)
        return self._cm[j, i]

    def lower(self, x, y):
        """Conservative LOWER bound of any draped level-0 surface near (x, y): min of the field nodes of the containing
        cell and its 8 neighbours (mirror of upper(); M1-b tunnel cover check). A vertex at or below lower - gap lies
        below every draped triangle in each cell it can touch."""
        if getattr(self, "_cmin", None) is None:
            z = self.z
            cm = np.minimum(np.minimum(z[:-1, :-1], z[1:, :-1]), np.minimum(z[:-1, 1:], z[1:, 1:]))
            p = np.pad(cm, 1, mode="edge")
            d = cm.copy()
            for dj in (0, 1, 2):
                for di in (0, 1, 2):
                    d = np.minimum(d, p[dj: dj + cm.shape[0], di: di + cm.shape[1]])
            self._cmin = d
        ny, nx = self._cmin.shape
        i = np.clip(np.floor((np.asarray(x, np.float64) - self.x0) / self.cell).astype(np.int64), 0, nx - 1)
        j = np.clip(np.floor((np.asarray(y, np.float64) - self.y0) / self.cell).astype(np.int64), 0, ny - 1)
        return self._cmin[j, i]

    def cell_max(self, ii, jj):
        """Max field height over cell (ii, jj) itself: its four nodes (draped vertices in the cell are bilinear samples
        of them). terrain_adaptive.AdaptiveField overrides it with the max over the cell's fine nodes (M3-T)."""
        zc = self.z
        return np.maximum(np.maximum(zc[jj, ii], zc[jj + 1, ii]), np.maximum(zc[jj, ii + 1], zc[jj + 1, ii + 1]))

    def inferred_weight(self, x, y):
        return self._bilinear(self.inferred, x, y)

    def graded_weight(self, x, y):
        """Bilinear weight of road-graded (smoothed, i.e. inferred) nodes at (x, y); > 0 -> height not observed."""
        return self._bilinear(self.graded, x, y)


def _block_mean(dtm, x0, y0, cell, nx, ny):
    """Mean of valid DTM cells in a cell x cell window centred on each node."""
    k = int(round(cell / dtm.res))
    if abs(k * dtm.res - cell) > 1e-9 or k % 2:
        raise ValueError("cell must be an even multiple of the DTM resolution")
    a = dtm.z[::-1, :]                         # row 0 = south
    h = k // 2
    # node (j,i) window covers DTM cols [i*k - h, i*k + h) relative to x0 (x0 == dtm.x0 asserted by caller)
    pad = np.full((a.shape[0] + 2 * h + k, a.shape[1] + 2 * h + k), np.nan)
    pad[h:h + a.shape[0], h:h + a.shape[1]] = a
    win = pad[: ny * k, : nx * k].reshape(ny, k, nx, k)
    valid = np.isfinite(win)
    cnt = valid.sum(axis=(1, 3))
    s = np.where(valid, win, 0.0).sum(axis=(1, 3))
    with np.errstate(invalid="ignore", divide="ignore"):
        m = s / cnt
    m[cnt == 0] = np.nan
    return m


def _pull_push(z):
    """Fill NaNs: build a mean pyramid of valid values, then fill each level's holes from the coarser level
    (bilinear-free nearest upsampling followed by one 3x3 smoothing of filled cells only)."""
    levels = [z]
    cur = z
    while np.isnan(cur).any() and min(cur.shape) > 1:
        ny, nx = cur.shape
        p = np.full(((ny + 1) // 2 * 2, (nx + 1) // 2 * 2), np.nan)
        p[:ny, :nx] = cur
        w = p.reshape(p.shape[0] // 2, 2, p.shape[1] // 2, 2)
        v = np.isfinite(w)
        c = v.sum(axis=(1, 3))
        s = np.where(v, w, 0.0).sum(axis=(1, 3))
        with np.errstate(invalid="ignore", divide="ignore"):
            nxt = s / c
        nxt[c == 0] = np.nan
        levels.append(nxt)
        cur = nxt
    if np.isnan(levels[-1]).all():
        raise ValueError("DTM has no valid cells")
    levels[-1] = np.where(np.isnan(levels[-1]), np.nanmean(levels[-1]), levels[-1])
    for li in range(len(levels) - 2, -1, -1):
        fine, coarse = levels[li], levels[li + 1]
        up = np.repeat(np.repeat(coarse, 2, axis=0), 2, axis=1)[: fine.shape[0], : fine.shape[1]]
        hole = np.isnan(fine)
        filled = np.where(hole, up, fine)
        if hole.any():
            sm = _box(filled, 1)
            filled = np.where(hole, sm, fine)
        levels[li] = filled
    return levels[0]


def _box(a, r):
    """Box mean with radius r (window 2r+1), edge-replicated; exact elementwise ops."""
    p = np.pad(a, r, mode="edge")
    out = np.zeros_like(a)
    n = 2 * r + 1
    for dj in range(n):
        for di in range(n):
            out = out + p[dj: dj + a.shape[0], di: di + a.shape[1]]
    return out / float(n * n)


def build_field(dtm, bbox, cell: float, road_geom=None, grading_window: int = 3) -> Field:
    x0, y0, x1, y1 = bbox
    if abs(dtm.x0 - x0) > 1e-9:
        raise ValueError("DTM and bbox west edges differ")
    nx = int(round((x1 - x0) / cell)) + 1
    ny = int(round((y1 - y0) / cell)) + 1
    raw = _block_mean(dtm, x0, y0, cell, nx, ny)
    inferred = np.isnan(raw)
    z = _pull_push(raw)
    graded = np.zeros_like(inferred)
    if road_geom is not None and not road_geom.is_empty and grading_window > 1:
        gx = x0 + np.arange(nx) * cell
        gy = y0 + np.arange(ny) * cell
        X, Y = np.meshgrid(gx, gy)
        shapely.prepare(road_geom)
        graded = shapely.contains_xy(road_geom, X, Y)
        z = np.where(graded, _box(z, grading_window // 2), z)
    return Field(z, inferred, graded, x0, y0, cell)


# TERRAIN-5: the height-derived METADATA of ground features, declared by the compiler (the only attributes a sculpt may change on a ground feature that
# owns a moved vertex; the verifier (verify/laws.py) checks the change against the rule's bound and refuses every other attribute change).
#   "share": permille of the feature's vertices (one vertex changes it by at most 1/n)       producers: scene_no tile z_inferred_permille,
#                                                                                              kerbs kerb_raised_vertex_permille
#   "max":   a maximum over per-vertex terms each of which moves by at most the vertex's height change   producers: z_shore_lift_max_mm, kerb_raise_max_mm
# Adding a name here is a claim about its producer; a name that is not here cannot change in a sculpted compile.
HEIGHT_DERIVED = {"z_inferred_permille": "share", "kerb_raised_vertex_permille": "share",
                  "z_shore_lift_max_mm": "max", "kerb_raise_max_mm": "max"}


def sculpt_enabled(P: dict) -> bool:
    """region switch params.terrain_sculpt (TERRAIN-1; on by default since TERRAIN-ON): absent or "ops" -> terrain.sculpt ops of an ops layer are
    applied; any other value (the documented one is "off") -> they are refused (OPS_NOT_ENABLED). The ONE rule: the compile (ops/merge.py), the
    editor (ops/ui/server.py) and the verifier's layer region (verify/ceilings.py) all call this. A compile with zero terrain.sculpt ops never
    enters the sculpt path whatever the switch says, so the default changes no flags-off output."""
    return P.get("terrain_sculpt", "ops") == "ops"


def sculpt_clear_mm(P: dict) -> int:
    """refusal clearance around bridges, tunnels and covered ways (param terrain_sculpt_clear_mm)"""
    return int(P.get("terrain_sculpt_clear_mm", 20000))


def sculpt_reach_mm(P: dict) -> int:
    """how far beyond its own cell a ground reader looks (locality margin, ops/sculpt.py): kerb offsets read ground_z at the nearest kerb
    point, up to kerb_band + kerb_blend away (kerb_osm.offset); 0 without kerbs"""
    from . import kerb_osm
    return kerb_osm.param(P, "kerb_band_mm") + kerb_osm.param(P, "kerb_blend_mm") if kerb_osm.enabled(P) else 0


def finish_field(field: Field, sculpt_ops=None) -> Field:
    """THE ONE factory where a Field becomes final (TERRAIN-1, research/places/edit14/DESIGN.md 2.1). Every builder that makes a Field
    for the draped surfaces passes it through here (static scan: tests/test_terrain1.py). Without sculpt ops the SAME object comes
    back (flag off: nothing is read, copied or recomputed). With ops (compiler/ops/sculpt.py): the delta is added to a COPY of the node
    heights; nodes with delta 0 keep their exact float bits; the DEM raster and every source are untouched; sculpted nodes are marked
    inferred (their height is an edit, not an observation). Lazy caches (_cm, _cmin) are built after, so upper()/lower() see it.
    Raises ValueError for an out-of-region or over-budget stroke (merge.Ctx.apply_terrain pre-checks and maps it to an ops error)."""
    if not sculpt_ops:
        return field
    from ..ops import sculpt
    if type(field) is not Field:
        raise ValueError("terrain.sculpt needs the uniform grid Field (terrain_mode grid)")
    cell_mm = int(round(field.cell * 1000))
    x0_mm, y0_mm = int(round(field.x0 * 1000)), int(round(field.y0 * 1000))
    delta, stats = sculpt.evaluate(sculpt_ops, field.z, x0_mm, y0_mm, cell_mm)
    nz = delta != 0
    f = Field(np.where(nz, field.z + delta / 1000.0, field.z), np.where(nz, True, field.inferred), field.graded, field.x0, field.y0, field.cell)
    f.sculpt = stats
    return f
