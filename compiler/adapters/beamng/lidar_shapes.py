"""DEMO-14: lidar-checked building shapes. A standalone producer plus a loader for the BeamNG adapter.

What it does
  1. measure: for every released building near a route, how its shape disagrees with a classified point cloud. This
     covers wrong heights, flat tops, roof spikes, missing mass, roof setbacks, overhangs and wall protrusions.
  2. correct: a lidar terrace shape (LoD1.3-like) on the building's own released footprint. It is accepted per
     building only when gates G1-G8 hold (fixed before results, handoffs/DEMO-14-1.md). Every other building stays
     as released.
  3. the result file (kind `o3e-building-shapes@1`) and `ShapedRelease`. ShapedRelease wraps a `release.Release` so
     that every reader (build.py, facade.py `Facades`, check.py, ...) sees the corrected building as one closed
     shell. That shell is visual AND collision, like replace.py; it is a declared exception to invariant I1 for the
     listed buildings.

Nothing here is specific to one city or survey:
  - The point cloud is any classified cloud in the region's source CRS (ASPRS LAS codes: building 6, ground 2).
  - It is georeferenced with the release's own coordinate record (geodesy.Converter, the furniture.georef pattern).
  - Footprints are the plan outline of the released building triangles.

Labels:
  - Surface heights: OBSERVED (lidar).
  - Terrace shape (flat levels, vertical steps): INFERRED.
  - Footprint: as released.
  - Overhangs, arcades and protrusions: measured only. Aerial lidar sees no undersides, and arcades are occluded.

CLI (paths are arguments; nothing is written into the repository):
  crop     LAZ/LAS tiles -> points npz in the source CRS (needs laspy with a LAZ backend)
  frame    points npz -> release-frame npz (needs the release's geodesy record)
  run      measure + correct + write the shapes file and report
  render   before/after images with points
"""
from __future__ import annotations

import argparse
import copy
import datetime as _dt
from fractions import Fraction
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np

KIND = "o3e-building-shapes@1"
VERSION = "lidar-shapes@2"
MAX_VERTS, MAX_TRIS = 100_000, 200_000   # per shell in a shapes file (largest real one: 778 / 1552)
MAX_COORD_M = 1e6
FOOTPRINT_MARGIN_M = 3.0                 # a shell's XY bounds may pass its released building's by this much
CLS_BUILDING, CLS_GROUND = (6,), (2,)          # ASPRS LAS 1.4 standard classes (not survey-specific)
GPS_EPOCH = _dt.datetime(1980, 1, 6, tzinfo=_dt.timezone.utc)

# Parameters and acceptance gates: fixed before any result was looked at (handoffs/DEMO-14-1.md). Never tune these
# to make a building pass.
P = {
    "corridor_m": 60.0,          # buildings whose footprint is within this distance of the lane
    "cell_m": 1.0,               # roof cell size
    "inner_m": 0.5,              # scoring cells: footprint shrunk by this (wall/edge mixing)
    "min_pts": 3,                # points per cell for a cell height
    "grow_step_m": 1.0,          # region growing: neighbour cells within this height join one level
    "min_level_m2": 15.0,        # smaller levels merge into the nearest-height neighbour
    "merge_dz_m": 1.5,           # adjacent levels closer than this merge
    "simplify_m": 0.6,           # coverage simplification of level outlines (footprint boundary kept)
    "grid": "dominant",          # DEMO-14b: cells aligned to the footprint's dominant wall direction ("global": axis grid)
    "thin_m": 0.6,               # DEMO-14b: level strips narrower than 2 x thin_m go to the neighbour their points match
    "regularise": True,          # DEMO-14b: level outlines -> straight walls snapped to dominant directions
    "reg_tol_m": 1.0, "reg_min_edge_m": 1.5, "reg_snap_deg": 20.0,
    "round_m": 0.05,             # level heights rounded to this
    # gates
    "G1_min_coverage": 0.70,
    "G3_ratio": 0.5, "G3_abs_m": 0.5,
    "G6_max_m2": 0.05,
    "G8_top_margin_m": 0.5, "G8_min_above_base_m": 2.5,
    # measurement
    "spike_m": 3.0, "missing_m": 3.0,
    "ring_lo_m": 0.5, "ring_hi_m": 4.0, "above_base_m": 3.0, "roof_band_m": 3.0,
    # global datum checks (fail closed)
    "D1_max_m": 0.25, "D2_max_m": 0.5,
}


# DEMO-14 staircase version (axis-aligned cells, no thin-strip cleanup), kept for comparison and regression tests
P_STAIRCASE = dict(P, grid="global", thin_m=0.0, simplify_m=0.6, regularise=False)

# LIDAR-1 (DESIGN_LIDAR1.md): sloped roof planes and a building-point rule for clouds without class 6. Fixed before
# results; ESTIMATES. P itself is untouched (it is written into every shapes file: L2 byte identity).
PLANE_KEYS = {
    "roof": "planes",
    "building_classes": (1,), "last_return_only": True, "min_hag_m": 2.0, "ground_cell_m": 1.0,
    "plane_tol_m": 0.25, "plane_deg": 15.0, "min_plane_m2": 6.0, "merge_deg": 6.0, "merge_dz_m": 0.25,
    "flat_deg": 2.0, "max_slope_deg": 60.0, "planar_rms_m": 0.15,
    "choose_gain_m": 0.05, "seam_tol_m": 0.15, "ridge_snap_m": 1.0,
    "obj_rise_m": 0.6, "obj_min_pts": 4, "obj_radius_m": 0.75,
    "parapet_band_m": 0.75, "parapet_lo_m": 0.3, "parapet_hi_m": 2.0,
}
P_PLANES = dict(P, **PLANE_KEYS)

# ACC-2 (research/places/acc2/DESIGN.md): shape fallback ladder and form-aware G3. Fixed before results; ESTIMATES. Opt-in
# (`run --ladder`): P / P_PLANES are untouched, so a default run writes the same bytes as before.
VERSION_LADDER = "lidar-shapes@3"
LADDER_KEYS = {
    "ladder": True,
    "G3F_abs_m": 0.2,            # form-aware G3: absolute gain bar for a flat box under a pitched shell (G3_abs_m: 0.5)
    "G3F_pitched_share": 0.3,    # shell roof area on planes steeper than G3F_slope_deg that counts as pitched
    "G3F_slope_deg": 15.0,
    # ACC-3 (research/places/acc3/DESIGN.md): caps measured from the shells of level 28b (542 shells: median 236, p90 346,
    # p99 612, max 1038 triangles; shapes file 36.3 bytes per shell triangle against the reader's 16 MiB spec limit)
    "cap_tris_shell": 1100,      # a shell above this falls to the next rung, then to the box
    "cap_tris_total": 200_000,   # about 7.3 MB = 43 % of 16 MiB; above it the largest shells revert to the box
}
# ACC-8 (research/places/acc8/DESIGN.md): a shell is bound to the OBSERVATION of the released building it was measured on:
# each corrected record stores the building's `external_keys` and `observations` exactly as read from the release it was
# produced on; the loader demands exact equality with the consumed release. No geometry, no tolerance.
VERSION_BOUND = "lidar-shapes@5"
BIND_KEYS = {"bind": True}
# G6-1 (research/places/g6/DESIGN.md): size-relative footprint tolerance plus an exact outline-support check, opt-in
# (`run --ladder --bind --g6-rel`). Only re-judges a ladder candidate whose reasons are ALL G6; P / the ladder keys are untouched.
G6REL_KEYS = {
    "g6_rel": True,
    "G6R_c_m": 0.001,            # area change per metre of released outline: 1 mm (mesher snap 0.71 mm + 4-decimal rounding 0.07 mm)
    "G6R_w_m": 0.004,            # support distance for every vertex / edge / region: 4 x GRID_M
    "G6R_eps_m2": 1e-9,          # float overlay noise floor (areas) and edge-length floor (m)
    "G6R_dz_m": 0.002,           # a cap triangle is one whose highest vertex is within this of the released base
}
LEGACY_VERSIONS = ("lidar-shapes@1", "lidar-shapes@2", VERSION_LADDER)   # unbound writers: loadable only on their own release
SHAPE_VERSIONS = LEGACY_VERSIONS + (VERSION_BOUND,)                      # the consumer rejects any other version
RUNGS = ("regularised", "unregularised")                                  # rung values of a shipped (corrected) shell


class ShapeError(ValueError):
    pass


def dominant_frame(fp):
    """(theta, origin): the length-weighted dominant wall direction of a footprint (mod 90 deg) and the start of the
    longest edge in that direction, so that one family of cell lines runs along the walls."""
    import shapely
    segs = []
    for q in shapely.get_parts(fp):
        for ring in [q.exterior, *q.interiors]:
            c = np.asarray(ring.coords)
            segs.append(np.concatenate([c[:-1], c[1:]], axis=1))
    S = np.concatenate(segs)
    d = S[:, 2:] - S[:, :2]
    L = np.hypot(d[:, 0], d[:, 1])
    ang = np.degrees(np.arctan2(d[:, 1], d[:, 0])) % 90.0
    hist = np.zeros(90)
    np.add.at(hist, np.floor(ang).astype(int) % 90, L)
    sm = hist + 0.5 * (np.roll(hist, 1) + np.roll(hist, -1))
    k = int(np.argmax(sm))
    near = (np.abs(((ang - (k + 0.5)) + 45) % 90 - 45) <= 1.5)
    w = L * near
    a4 = np.radians(4.0 * ang)
    th = (math.degrees(math.atan2(float((w * np.sin(a4)).sum()), float((w * np.cos(a4)).sum()))) / 4.0) % 90.0
    i = int(np.argmax(np.where(near, L, -1)))
    return math.radians(th), S[i, :2].copy()


def _rot(th):
    c, s_ = math.cos(th), math.sin(th)
    return np.array([[c, -s_], [s_, c]])


# ======================================================================================================================
# point clouds
# ======================================================================================================================
def crop(laz_paths, bbox, out_npz, label=""):
    """LAZ/LAS tiles -> one npz (x, y, z float64 in the file CRS; cls u1; src u2; t f8; rn u1, nr u1) of the points
    inside bbox (xmin, ymin, xmax, ymax). Points repeated by overlapping (buffered) tiles are dropped once."""
    import laspy
    parts = []
    for p in laz_paths:
        with laspy.open(str(p)) as f:
            for chunk in f.chunk_iterator(2_000_000):
                x, y = np.asarray(chunk.x), np.asarray(chunk.y)
                m = (x >= bbox[0]) & (x < bbox[2]) & (y >= bbox[1]) & (y < bbox[3])
                if not m.any():
                    continue
                parts.append({"x": x[m], "y": y[m], "z": np.asarray(chunk.z)[m],
                              "cls": np.asarray(chunk.classification, np.uint8)[m],
                              "src": np.asarray(chunk.point_source_id, np.uint16)[m],
                              "t": np.asarray(chunk.gps_time, np.float64)[m],
                              "rn": np.asarray(chunk.return_number, np.uint8)[m],
                              "nr": np.asarray(chunk.number_of_returns, np.uint8)[m]})
    d = {k: np.concatenate([q[k] for q in parts]) for k in parts[0]}
    key = np.stack([np.round(d["x"] * 1000), np.round(d["y"] * 1000), np.round(d["z"] * 1000), d["t"]], axis=1)
    _, first = np.unique(key, axis=0, return_index=True)
    first.sort()
    d = {k: v[first] for k, v in d.items()}
    np.savez(out_npz, label=np.array(label), bbox=np.array(bbox, np.float64), **d)
    return {"points": int(len(d["x"])), "duplicates_dropped": int(len(key) - len(first))}


def crop_pdal(laz_paths, bbox, out_npz, workdir, label=""):
    """LIDAR-1: the same npz as `crop` (plus `intensity`), read through the project's PDAL path
    (compiler/real/pointcloud.py: pinned binary, no network, reproducible LAS) instead of laspy's LAZ backend.
    Point format 1 keeps GPS time; every class is kept. Overlap duplicates are dropped as in `crop`."""
    import laspy
    from compiler.real import pointcloud as PC
    workdir = Path(workdir)
    parts = []
    for i, p in enumerate(laz_paths):
        out = workdir / f"crop_{i}.las"
        pipe = PC.extract_pipeline(Path(p), out, list(bbox), range(0, 32),
                                   offset_mm=(int(bbox[0] * 1000), int(bbox[1] * 1000)))
        pipe["pipeline"][-1]["dataformat_id"] = 1                     # format 1 = format 0 + GPS time
        PC.run_pdal(pipe, workdir)
        las = laspy.read(str(out))
        x, y = np.asarray(las.x), np.asarray(las.y)
        m = (x >= bbox[0]) & (x < bbox[2]) & (y >= bbox[1]) & (y < bbox[3])
        parts.append({"x": x[m], "y": y[m], "z": np.asarray(las.z)[m],
                      "cls": np.asarray(las.classification, np.uint8)[m],
                      "src": np.asarray(las.point_source_id, np.uint16)[m],
                      "t": np.asarray(las.gps_time, np.float64)[m],
                      "rn": np.asarray(las.return_number, np.uint8)[m],
                      "nr": np.asarray(las.number_of_returns, np.uint8)[m],
                      "intensity": np.asarray(las.intensity, np.uint16)[m]})
        out.unlink()
    d = {k: np.concatenate([q[k] for q in parts]) for k in parts[0]}
    key = np.stack([np.round(d["x"] * 1000), np.round(d["y"] * 1000), np.round(d["z"] * 1000), d["t"]], axis=1)
    _, first = np.unique(key, axis=0, return_index=True)
    first.sort()
    d = {k: v[first] for k, v in d.items()}
    np.savez(out_npz, label=np.array(label), bbox=np.array(bbox, np.float64), pdal=np.array(PC.pdal_version()), **d)
    return {"points": int(len(d["x"])), "duplicates_dropped": int(len(key) - len(first)),
            "classes": {int(c): int(n) for c, n in zip(*np.unique(d["cls"], return_counts=True))}}


def capture_dates(t):
    """Adjusted standard GPS time (LAS global encoding bit 0 = 1: GPS seconds - 1e9) -> (first, last) ISO dates.
    Week-second time (< 604800) carries no date: (None, None). Leap seconds (~18 s) are ignored."""
    t = np.asarray(t, np.float64)
    if not len(t) or np.nanmax(t) < 604800:
        return None, None
    lo, hi = np.percentile(t, [0.1, 99.9]) + 1e9
    f = lambda s: (GPS_EPOCH + _dt.timedelta(seconds=float(s))).date().isoformat()
    return f(lo), f(hi)


def to_frame(src_npz, rel, out_npz):
    """Source-CRS points -> release-frame ENU through the release's own coordinate record (fails closed if this
    machine's geodesy authority does not reproduce it)."""
    from compiler import canon
    from compiler.real import geodesy as G
    man = json.loads((rel.dir / "manifest.json").read_text())
    rec = man.get("config", {}).get("coordinate_conversion")
    if not rec:
        raise ShapeError("release manifest lacks config.coordinate_conversion")
    cv = G.Converter(rec["profile"])
    if canon.digest_obj(cv.record) != canon.digest_obj(rec):
        raise ShapeError("this machine's geodesy record differs from the release's coordinate_conversion record")
    d = dict(np.load(src_npz))
    xyz = np.stack([d["x"], d["y"], d["z"]], axis=1)
    out = np.empty_like(xyz)
    for i in range(0, len(xyz), 1_000_000):
        out[i:i + 1_000_000] = rel.frame.ecef_q_to_local(cv.to_ecef_q(xyz[i:i + 1_000_000]))
    extra = {k: d[k] for k in ("rn", "nr", "intensity") if k in d}      # LIDAR-1: per-point attributes carried along
    np.savez(out_npz, xyz=out, cls=d["cls"], src=d["src"], t=d["t"], frame=np.array(rel.frame_digest),
             crs_record=np.array(canon.hex_of(canon.digest_obj(rec))), label=d.get("label", np.array("")), **extra)
    return {"points": int(len(out)), "profile": rec["profile"]}


class Cloud:
    """Release-frame points with class, strip id and time; an xy grid index for fast polygon queries."""

    def __init__(self, xyz, cls, src=None, t=None, cell=8.0):
        self.xyz = np.asarray(xyz, np.float64)
        self.cls = np.asarray(cls, np.uint8)
        self.src = np.zeros(len(self.xyz), np.uint16) if src is None else np.asarray(src)
        self.t = np.zeros(len(self.xyz)) if t is None else np.asarray(t, np.float64)
        self.cell = cell
        k = np.floor(self.xyz[:, :2] / cell).astype(np.int64)
        self.k0 = k.min(axis=0) if len(k) else np.zeros(2, np.int64)
        k -= self.k0
        self.ny = int(k[:, 1].max()) + 1 if len(k) else 1
        key = k[:, 0] * self.ny + k[:, 1]
        self.order = np.argsort(key, kind="stable")
        self.key = key[self.order]
        # holdout halves for honest scoring (see `halves`)
        self.half_index = (np.arange(len(self.xyz)) % 2).astype(np.uint8)
        self.split = "point index parity (interleaved halves)"
        self.extra = {}                  # LIDAR-1: optional per-point rn, nr, intensity
        self.bmask = None                # LIDAR-1: building points by a declared rule (None: class 6, unchanged)
        self.selection = None

    def select_building(self, prm):
        """LIDAR-1 invariant L1: the ONE place that decides which points are building points when the cloud has no
        building class. Class in prm['building_classes'], last-or-only return (if asked), and at least min_hag_m
        above the ground-class surface (1 m cell medians, nearest-cell fill). -> summary dict (also kept)."""
        g = self.cls == CLS_GROUND[0]
        if not g.any():
            raise ShapeError("no ground-class points: cannot measure height above ground")
        c = prm["ground_cell_m"]
        gk = np.floor(self.xyz[g, :2] / c).astype(np.int64)
        k0 = gk.min(axis=0)
        gk -= k0
        nx, ny = int(gk[:, 0].max()) + 1, int(gk[:, 1].max()) + 1
        key = gk[:, 0] * ny + gk[:, 1]
        o = np.lexsort((self.xyz[g, 2], key))
        key_s, z_s = key[o], self.xyz[g, 2][o]
        u, st, cnt = np.unique(key_s, return_index=True, return_counts=True)
        med = z_s[st + (cnt - 1) // 2]                        # lower median, deterministic
        grid = np.full(nx * ny, np.nan)
        grid[u] = med
        grid = grid.reshape(nx, ny)
        have = np.isfinite(grid)
        for _ in range(max(nx, ny)):                          # fill gaps (under buildings) ring by ring: mean of
            if have.all():                                    # the filled 8-neighbours (deterministic, bounded memory)
                break
            s, n = np.zeros_like(grid), np.zeros_like(grid)
            gz = np.where(have, grid, 0.0)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    if dx or dy:
                        sh = np.zeros_like(grid)
                        hh = np.zeros_like(grid)
                        xs, xd = (slice(max(dx, 0), nx + min(dx, 0)), slice(max(-dx, 0), nx + min(-dx, 0)))
                        ys, yd = (slice(max(dy, 0), ny + min(dy, 0)), slice(max(-dy, 0), ny + min(-dy, 0)))
                        sh[xd, yd] = gz[xs, ys]
                        hh[xd, yd] = have[xs, ys]
                        s += sh
                        n += hh
            new = ~have & (n > 0)
            grid[new] = s[new] / n[new]
            have = have | new
        pk = np.floor(self.xyz[:, :2] / c).astype(np.int64) - k0
        pk[:, 0] = np.clip(pk[:, 0], 0, nx - 1)
        pk[:, 1] = np.clip(pk[:, 1], 0, ny - 1)
        hag = self.xyz[:, 2] - grid[pk[:, 0], pk[:, 1]]
        m = np.isin(self.cls, list(prm["building_classes"])) & (hag >= prm["min_hag_m"])
        if prm.get("last_return_only"):
            if "rn" not in self.extra or "nr" not in self.extra:
                raise ShapeError("last_return_only needs return numbers in the points file")
            m &= self.extra["rn"] == self.extra["nr"]
        self.bmask = m
        self.hag = hag
        self.selection = {"rule": "classes + height above ground-class surface" +
                                  (" + last-or-only return" if prm.get("last_return_only") else ""),
                          "building_classes": list(prm["building_classes"]), "min_hag_m": prm["min_hag_m"],
                          "ground_cell_m": c, "last_return_only": bool(prm.get("last_return_only")),
                          "points_selected": int(m.sum()), "points_total": int(len(m))}
        return self.selection

    def halves(self, idx):
        """Always point index parity (interleaved, so both halves cover the same surface). Strip parity was tried
        first and dropped: balanced point counts did not mean spatial overlap (AHN5 flight blocks split one tower's
        roof between the halves; LOCAL-MEASURED, handoffs/DEMO-14-final.md)."""
        return self.half_index[idx], "index_parity"

    @classmethod
    def load(cls, path, frame_digest=None):
        d = np.load(path)
        if frame_digest is not None and str(d["frame"]) != frame_digest:
            raise ShapeError(f"{path}: point frame differs from the release frame")
        c = cls(d["xyz"], d["cls"], d["src"], d["t"])
        c.extra = {k: d[k] for k in ("rn", "nr", "intensity") if k in d.files}
        return c

    def in_bbox(self, lo, hi):
        """Indices of points with lo <= xy < hi (cell-granular prefilter, then exact)."""
        a = np.floor((np.asarray(lo) - self.k0 * self.cell) / self.cell).astype(np.int64)
        b = np.floor((np.asarray(hi) - self.k0 * self.cell) / self.cell).astype(np.int64)
        a = np.maximum(a, 0)
        out = []
        for i in range(a[0], b[0] + 1):
            s = np.searchsorted(self.key, i * self.ny + a[1], "left")
            e = np.searchsorted(self.key, i * self.ny + b[1], "right")
            out.append(self.order[s:e])
        idx = np.concatenate(out) if out else np.zeros(0, np.int64)
        p = self.xyz[idx, :2]
        return idx[np.all((p >= lo) & (p < hi), axis=1)]

    def in_poly(self, poly, classes=None, pad=0.0):
        import shapely
        x0, y0, x1, y1 = poly.bounds
        idx = self.in_bbox((x0 - pad, y0 - pad), (x1 + pad, y1 + pad))
        if classes is CLS_BUILDING and self.bmask is not None:      # L1: the declared building-point rule
            idx = idx[self.bmask[idx]]
        elif classes is not None:
            idx = idx[np.isin(self.cls[idx], classes)]
        return idx[shapely.contains_xy(poly, self.xyz[idx, 0], self.xyz[idx, 1])]


# ======================================================================================================================
# released buildings
# ======================================================================================================================
def _cross2(a, b):
    return a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]


def _poly_of_tris(tri2):
    import shapely
    polys = shapely.polygons(tri2)
    area = np.abs(_cross2(tri2[:, 1] - tri2[:, 0], tri2[:, 2] - tri2[:, 0])) * 0.5
    g = shapely.union_all(polys[area > 1e-8], grid_size=1e-4)
    return shapely.make_valid(g)


class Building:
    """One released building: triangles, footprint (plan outline of its up-facing triangles), base, roof surface."""

    def __init__(self, fid, P, T, attrs=None):
        import shapely
        from . import check as CK
        from . import mesh as M
        self.fid, self.P, self.T, self.attrs = fid, np.asarray(P, np.float64), np.asarray(T, np.int64), attrs or {}
        fn, ar = M.face_normals(self.P, self.T)
        self.nz = fn[:, 2]
        up = (self.nz > 0.01) & (ar > 1e-9)
        tri = self.P[self.T[up]]
        self.footprint = _poly_of_tris(tri[:, :, :2])
        if self.footprint.is_empty:
            raise ShapeError(f"{fid}: no up-facing triangles")
        self.base = float(self.P[:, 2].min())
        self.top = float(self.P[:, 2].max())
        self.roof = CK.Ground(tri)
        self.wall_tris = self.P[self.T[np.abs(self.nz) < 0.01]]
        self.lod = str(self.attrs.get("lod", ""))
        self.area = float(self.footprint.area)
        self._shp = shapely

    def surface(self, xy):
        """Top of this building's own roof at each xy (nan outside)."""
        xy = np.asarray(xy, np.float64).reshape(-1, 2)
        rows, z, _ = self.roof.heights(xy)
        out = np.full(len(xy), -np.inf)
        np.maximum.at(out, rows, z)
        out[~np.isfinite(out)] = np.nan
        return out


def released_buildings(rel):
    feats = {f["feature_id"]: f for f in rel.features()["features"] if f["class"] == "building"}
    acc = {}
    for vm in rel.visual_meshes():
        if vm["class"] != "building" or not len(vm["T"]):
            continue
        a = acc.setdefault(vm["feature_id"], ([], []))
        a[1].append(vm["T"] + sum(len(p) for p in a[0]))
        a[0].append(vm["P"])
    out = {}
    for fid in sorted(acc):
        Pp, Tt = acc[fid]
        attrs = dict(feats[fid].get("attributes", [])) if fid in feats else {}
        out[fid] = Building(fid, np.concatenate(Pp), np.concatenate(Tt), attrs)
    return out


# ======================================================================================================================
# cells and levels
# ======================================================================================================================
def cell_grid(poly, cell, inner=None):
    """Cells (ix, iy) of a global grid that intersect `poly`; centre inside `inner` flags the scoring cells."""
    import shapely
    x0, y0, x1, y1 = poly.bounds
    ix = np.arange(math.floor(x0 / cell), math.floor(x1 / cell) + 1)
    iy = np.arange(math.floor(y0 / cell), math.floor(y1 / cell) + 1)
    gx, gy = np.meshgrid(ix, iy, indexing="ij")
    gx, gy = gx.ravel(), gy.ravel()
    boxes = shapely.box(gx * cell, gy * cell, (gx + 1) * cell, (gy + 1) * cell)
    hit = shapely.intersects(poly, boxes) & ~shapely.touches(poly, boxes)
    gx, gy = gx[hit], gy[hit]
    cx, cy = (gx + 0.5) * cell, (gy + 0.5) * cell
    interior = shapely.contains_xy(inner, cx, cy) if inner is not None and not inner.is_empty else np.zeros(len(gx), bool)
    return gx, gy, interior


def cell_stats(xyz, gx, gy, cell, min_pts):
    """Per cell (gx, gy): median z, max z and count of the given points (nan / 0 where fewer than min_pts)."""
    n = len(gx)
    med, mx, cnt = np.full(n, np.nan), np.full(n, np.nan), np.zeros(n, np.int64)
    if not len(xyz) or not n:
        return med, mx, cnt
    key = {(int(a), int(b)): i for i, (a, b) in enumerate(zip(gx, gy))}
    px, py = np.floor(xyz[:, 0] / cell).astype(np.int64), np.floor(xyz[:, 1] / cell).astype(np.int64)
    ci = np.array([key.get((int(a), int(b)), -1) for a, b in zip(px, py)], np.int64)
    m = ci >= 0
    ci, z = ci[m], xyz[m, 2]
    order = np.lexsort((z, ci))
    ci, z = ci[order], z[order]
    bounds = np.searchsorted(ci, np.arange(n + 1))
    for i in range(n):
        s, e = bounds[i], bounds[i + 1]
        cnt[i] = e - s
        if e - s >= min_pts:
            med[i] = float(np.median(z[s:e]))
            mx[i] = float(z[e - 1])
    return med, mx, cnt


def segment_levels(gx, gy, h, prm=P):
    """Cells with heights (nan = no data, filled from the nearest data cell) -> (level label per cell, level heights).
    Region growing on 4-neighbours within grow_step, then merges of small and near-equal adjacent levels."""
    n = len(gx)
    h = np.asarray(h, np.float64).copy()
    data = np.isfinite(h)
    if not data.any():
        raise ShapeError("no data cells")
    if (~data).any():                                      # nearest-data fill (plan distance, deterministic)
        dx = gx[~data][:, None] - gx[data][None, :]
        dy = gy[~data][:, None] - gy[data][None, :]
        h[~data] = h[data][np.argmin(dx * dx + dy * dy, axis=1)]
    idx = {(int(a), int(b)): i for i, (a, b) in enumerate(zip(gx, gy))}
    pairs = []
    for i, (a, b) in enumerate(zip(gx, gy)):
        for j in (idx.get((int(a) + 1, int(b))), idx.get((int(a), int(b) + 1))):
            if j is not None:
                pairs.append((i, j))
    pairs = np.array(pairs, np.int64).reshape(-1, 2)
    parent = np.arange(n)

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for i, j in pairs:
        if abs(h[i] - h[j]) <= prm["grow_step_m"]:
            ri, rj = find(i), find(j)
            if ri != rj:
                parent[max(ri, rj)] = min(ri, rj)
    lab = np.array([find(i) for i in range(n)])
    area1 = prm["cell_m"] ** 2

    def level_h(cells):
        d = cells[data[cells]]
        return float(np.median(h[d] if len(d) else h[cells]))
    while True:
        comps = {int(c): np.nonzero(lab == c)[0] for c in np.unique(lab)}
        med = {c: level_h(v) for c, v in comps.items()}
        adj = {}
        if len(pairs):
            la, lb = lab[pairs[:, 0]], lab[pairs[:, 1]]
            for a, b in zip(la[la != lb], lb[la != lb]):
                adj.setdefault(int(a), set()).add(int(b))
                adj.setdefault(int(b), set()).add(int(a))
        best = None
        for c in sorted(comps):                           # small levels first (smallest area, then id)
            if len(comps[c]) * area1 < prm["min_level_m2"] and adj.get(c):
                o = min(adj[c], key=lambda k: (abs(med[k] - med[c]), k))
                cand = (0, len(comps[c]), c, o)
                best = cand if best is None or cand < best else best
        if best is None:
            for c in sorted(comps):
                for o in sorted(adj.get(c, ())):
                    d = abs(med[o] - med[c])
                    if o > c and d < prm["merge_dz_m"]:
                        cand = (1, d, c, o)
                        best = cand if best is None or cand < best else best
        if best is None:
            break
        _, _, c, o = best
        lab[lab == max(c, o)] = min(c, o)
    uniq = sorted(np.unique(lab))
    ren = {c: i for i, c in enumerate(uniq)}
    lab = np.array([ren[int(c)] for c in lab])
    hz = [round(level_h(np.nonzero(lab == i)[0]) / prm["round_m"]) * prm["round_m"] for i in range(len(uniq))]
    return lab, np.array(hz)


def fit_plane(p, trim=True):
    """Least-squares plane z = a x + b y + c of points p (n, 3), centred for conditioning, with one 3-MAD trim.
    -> (array [a, b, c], rms of the kept residuals)."""
    m = p[:, :2].mean(axis=0)
    A = np.c_[p[:, 0] - m[0], p[:, 1] - m[1], np.ones(len(p))]
    sol = np.linalg.lstsq(A, p[:, 2], rcond=None)[0]
    r = p[:, 2] - A @ sol
    keep = np.ones(len(p), bool)
    if trim and len(p) >= 6:
        mad = 1.4826 * float(np.median(np.abs(r - np.median(r))))
        keep = np.abs(r) <= max(3.0 * mad, 0.05)
        if 3 <= keep.sum() < len(p):
            sol = np.linalg.lstsq(A[keep], p[keep, 2], rcond=None)[0]
            r = p[:, 2] - A @ sol
    a, b, c0 = (float(v) for v in sol)
    return np.array([a, b, c0 - a * m[0] - b * m[1]]), float(np.sqrt(np.mean(r[keep] ** 2)))


def _normal(pl):
    n = np.array([-pl[0], -pl[1], 1.0])
    return n / np.linalg.norm(n)


def segment_planes(gx, gy, pts, prm):
    """LIDAR-1: cells (gx, gy) of size prm['cell_m'] and the fit-half points (local frame) -> (label per cell,
    planes (k, 3): z = a x + b y + c). Region growing on cell medians from the most planar cells (local 3 x 3 plane
    fits); small regions and cells no region took go to the neighbour that predicts them best (no-data cells: the
    lowest-numbered neighbour region); near-equal neighbours merge; final planes by trimmed least squares; slopes
    under flat_deg become flat (median height); steeper than max_slope_deg are dissolved. Deterministic."""
    cell = prm["cell_m"]
    n = len(gx)
    idx = {(int(a), int(b)): i for i, (a, b) in enumerate(zip(gx, gy))}
    nbr = [[idx.get((int(a) + dx, int(b) + dy)) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))] for a, b in zip(gx, gy)]
    nbr = [[j for j in q if j is not None] for q in nbr]
    px, py = np.floor(pts[:, 0] / cell).astype(np.int64), np.floor(pts[:, 1] / cell).astype(np.int64)
    ci = np.array([idx.get((int(a), int(b)), -1) for a, b in zip(px, py)], np.int64)
    ok = ci >= 0
    P, ci = pts[ok], ci[ok]
    o = np.argsort(ci, kind="stable")
    P, ci = P[o], ci[o]
    st = np.searchsorted(ci, np.arange(n + 1))
    cpts = lambda i: P[st[i]:st[i + 1]]
    cnt = np.diff(st)
    centre = np.c_[(gx + 0.5) * cell, (gy + 0.5) * cell]
    med = np.array([float(np.median(cpts(i)[:, 2])) if cnt[i] >= prm["min_pts"] else np.nan for i in range(n)])
    data = np.isfinite(med)
    if not data.any():
        raise ShapeError("no data cells")
    loc, rms = np.zeros((n, 3)), np.full(n, np.inf)
    for i in np.nonzero(data)[0]:
        q = np.concatenate([cpts(i)] + [cpts(j) for j in nbr[i]] +
                           [cpts(idx[k]) for k in ((int(gx[i]) + 1, int(gy[i]) + 1), (int(gx[i]) - 1, int(gy[i]) - 1),
                                                   (int(gx[i]) + 1, int(gy[i]) - 1), (int(gx[i]) - 1, int(gy[i]) + 1))
                            if k in idx])
        if len(q) >= 6:
            loc[i], rms[i] = fit_plane(q, trim=False)
    planar = rms < prm["planar_rms_m"]
    cosd = math.cos(math.radians(prm["plane_deg"]))
    lab = np.full(n, -1, np.int64)
    planes = []

    def region_fit(cells):
        q = np.concatenate([cpts(i) for i in cells])
        return fit_plane(q)[0] if len(q) >= 3 else None
    for s in sorted(np.nonzero(planar)[0], key=lambda i: (rms[i], i)):
        if lab[s] != -1:
            continue
        r = len(planes)
        pl = loc[s].copy()
        lab[s] = r
        members, queue, k = [s], [s], 0
        while queue:
            i = queue.pop(0)
            for j in nbr[i]:
                if lab[j] != -1 or not data[j]:
                    continue
                pred = pl[0] * centre[j, 0] + pl[1] * centre[j, 1] + pl[2]
                if abs(med[j] - pred) > prm["plane_tol_m"]:
                    continue
                if planar[j] and float(_normal(loc[j]) @ _normal(pl)) < cosd:
                    continue
                lab[j] = r
                members.append(j)
                queue.append(j)
                k += 1
                if k % 8 == 0:
                    f = region_fit(members)
                    if f is not None:
                        pl = f
        f = region_fit(members)
        planes.append(f if f is not None else pl)
    if not planes:                                           # no planar cell at all: one plane of everything
        lab[:] = 0
        f = region_fit(list(np.nonzero(data)[0]))
        if f is None:
            raise ShapeError("no plane")
        planes = [f]

    def area(r):
        return float((lab == r).sum()) * cell * cell

    def reassign(alive):
        """Cells with lab -1 -> neighbour region (data: best prediction; no data: lowest id), until stable."""
        for _ in range(n + 1):
            todo = [i for i in range(n) if lab[i] == -1]
            if not todo:
                return
            changed = False
            upd = {}
            for i in todo:
                cand = sorted({int(lab[j]) for j in nbr[i] if lab[j] != -1 and int(lab[j]) in alive})
                if not cand:
                    continue
                if data[i]:
                    r = min(cand, key=lambda c: (abs(med[i] - (planes[c][0] * centre[i, 0] + planes[c][1] * centre[i, 1]
                                                               + planes[c][2])), c))
                else:
                    r = cand[0]
                upd[i] = r
            for i, r in upd.items():
                lab[i] = r
                changed = True
            if not changed:
                lab[lab == -1] = min(alive)                  # disconnected leftovers (should not happen)
                return
    alive = set(range(len(planes)))
    for _ in range(4 * len(planes) + 4):
        # dissolve one offending region at a time (smallest first), then re-fit and repeat
        reassign(alive)
        bad = [r for r in sorted(alive) if area(r) < prm["min_plane_m2"] or
               math.degrees(math.atan(math.hypot(planes[r][0], planes[r][1]))) > prm["max_slope_deg"]]
        if not bad or len(alive) == 1:
            break
        r = min(bad, key=lambda c: (area(c), c))
        alive.discard(r)
        lab[lab == r] = -1
    reassign(alive)
    for r in sorted(alive):
        f = region_fit(list(np.nonzero(lab == r)[0]))
        if f is not None:
            planes[r] = f
    cosm = math.cos(math.radians(prm["merge_deg"]))
    while True:                                              # merge near-equal neighbours (closest pair first)
        best = None
        for i in range(n):
            for j in nbr[i]:
                a, b = int(lab[i]), int(lab[j])
                if a >= b:
                    continue
                if float(_normal(planes[a]) @ _normal(planes[b])) < cosm:
                    continue
                dz = abs((planes[a][0] - planes[b][0]) * centre[i, 0] + (planes[a][1] - planes[b][1]) * centre[i, 1]
                         + planes[a][2] - planes[b][2])
                if dz < prm["merge_dz_m"] and (best is None or (dz, a, b) < best):
                    best = (dz, a, b)
        if best is None:
            break
        _, a, b = best
        lab[lab == b] = a
        alive.discard(b)
        f = region_fit(list(np.nonzero(lab == a)[0]))
        if f is not None:
            planes[a] = f
    for _ in range(len(planes) + 1):                         # merges re-fit planes: refuse steep ones again
        alive &= set(int(v) for v in lab)
        steep = [r for r in sorted(alive) if
                 math.degrees(math.atan(math.hypot(planes[r][0], planes[r][1]))) > prm["max_slope_deg"]]
        if not steep or len(alive) == 1:
            break
        r = min(steep, key=lambda c: (area(c), c))
        alive.discard(r)
        lab[lab == r] = -1
        reassign(alive)
        for q in sorted(alive):
            f = region_fit(list(np.nonzero(lab == q)[0]))
            if f is not None:
                planes[q] = f
    uniq = sorted(alive & set(int(v) for v in lab))
    ren = {r: k for k, r in enumerate(uniq)}
    lab = np.array([ren[int(v)] for v in lab], np.int64)
    out = []
    for r in uniq:
        pl = np.array(planes[r], np.float64)
        if math.degrees(math.atan(math.hypot(pl[0], pl[1]))) < prm["flat_deg"]:
            q = np.concatenate([cpts(i) for i in np.nonzero(lab == ren[r])[0]] or [np.zeros((0, 3))])
            pl = np.array([0.0, 0.0, float(np.median(q[:, 2])) if len(q) else float(pl[2])])
        out.append([round(float(pl[0]), 5), round(float(pl[1]), 5), round(float(pl[2]), 3)])
    return lab, np.array(out, np.float64)


# ======================================================================================================================
# terrace mesh (one closed shell)
# ======================================================================================================================
GRID_M = 1e-3                    # mesh precision grid: every terrace vertex is snapped to 1 mm (one grid, no mixing)


def _unpinch(g, move_m=0.003):
    """Where boundary rings touch at one vertex (two parts sharing a corner, a hole touching the outline), every
    occurrence but the first moves move_m into its own polygon. Otherwise the shell would have a non-manifold
    vertical edge there. Area change is about move_m x the adjacent edge lengths / 2 (gated by G6)."""
    import shapely
    polys = [q for q in shapely.get_parts(g) if q.geom_type == "Polygon"]
    rings = [[list(q.exterior.coords)[:-1]] + [list(h.coords)[:-1] for h in q.interiors] for q in polys]
    K = lambda c: (int(round(c[0] / GRID_M)), int(round(c[1] / GRID_M)))
    seen, moved = set(), 0
    for pi, rs in enumerate(rings):
        for ri, r in enumerate(rs):
            for i, c in enumerate(r):
                k = K(c)
                if k not in seen:
                    seen.add(k)
                    continue
                pv, nx = np.array(r[i - 1]), np.array(r[(i + 1) % len(r)])
                u = (pv - c) / max(np.linalg.norm(pv - c), 1e-12) + (nx - c) / max(np.linalg.norm(nx - c), 1e-12)
                if np.linalg.norm(u) < 1e-9:
                    u = np.array([-(nx - pv)[1], (nx - pv)[0]])
                u = u / np.linalg.norm(u)
                q = np.asarray(c) + move_m * u
                if not polys[pi].contains(shapely.Point(*q)):
                    q = np.asarray(c) - move_m * u
                r[i] = (float(q[0]), float(q[1]))
                moved += 1
    if not moved:
        return g
    parts = []
    for rs in rings:
        q = shapely.Polygon(rs[0], rs[1:])
        if not q.is_valid:
            q = shapely.make_valid(q)
        parts += [x for x in shapely.get_parts(q) if x.geom_type == "Polygon" and x.area > 0]
    out = shapely.set_precision(shapely.union_all(parts, grid_size=GRID_M), GRID_M)
    if not out.is_valid:
        raise ShapeError("un-pinching left an invalid outline")
    return out


def clean_footprint(fp, min_m2=0.01):
    """Snapped to the 1 mm grid; parts and holes under min_m2 dropped (union slivers of released triangles); rings
    touching at a point separated (`_unpinch`)."""
    import shapely
    g = shapely.set_precision(fp, GRID_M)
    parts = []
    for q in shapely.get_parts(g):
        if q.geom_type != "Polygon" or q.area < min_m2:
            continue
        holes = [h for h in q.interiors if shapely.Polygon(h).area >= min_m2]
        parts.append(shapely.Polygon(q.exterior, holes))
    if not parts:
        raise ShapeError("empty footprint after cleaning")
    g = _unpinch(shapely.set_precision(shapely.MultiPolygon(parts) if len(parts) > 1 else parts[0], GRID_M))
    if not g.is_valid:
        raise ShapeError("footprint invalid after cleaning")
    return g


def footprint_dirs(fp, peaks=2):
    """Dominant wall directions (radians, mod pi/2) of a footprint: up to `peaks` length-weighted histogram maxima at
    least 10 deg apart."""
    import shapely
    segs = []
    for q in shapely.get_parts(fp):
        for ring in [q.exterior, *q.interiors]:
            c = np.asarray(ring.coords)
            segs.append(np.concatenate([c[:-1], c[1:]], axis=1))
    S = np.concatenate(segs)
    d = S[:, 2:] - S[:, :2]
    L = np.hypot(d[:, 0], d[:, 1])
    ang = np.degrees(np.arctan2(d[:, 1], d[:, 0])) % 90.0
    hist = np.zeros(90)
    np.add.at(hist, np.floor(ang).astype(int) % 90, L)
    sm = hist + 0.5 * (np.roll(hist, 1) + np.roll(hist, -1))
    out = []
    for k in np.argsort(-sm, kind="stable"):
        if sm[k] <= 0 or len(out) >= peaks:
            break
        if all(min(abs(k - j), 90 - abs(k - j)) >= 10 for j in out):
            out.append(int(k))
    res = []
    for k in out:
        near = np.abs(((ang - (k + 0.5)) + 45) % 90 - 45) <= 1.5
        w = L * near
        a4 = np.radians(4.0 * ang)
        res.append(math.radians((math.degrees(math.atan2(float((w * np.sin(a4)).sum()),
                                                          float((w * np.cos(a4)).sum()))) / 4.0) % 90.0))
    return res


def _reg_ring(c, dirs, min_edge, snap, dense=None, tol=1.0):
    """One closed ring (n,2, not repeated) -> straight-edged ring: edges >= min_edge snapped to the nearest direction
    (mod 90 deg) within `snap`, collinear neighbours merged, corners at line intersections; a step between two
    parallel lines gets a perpendicular connector at the junction. None if fewer than 3 lines."""
    n = len(c)
    lines = []                                            # [unit u, offset along normal, start pt, end pt, length]
    for i in range(n):
        a, b = c[i], c[(i + 1) % n]
        L = float(np.hypot(*(b - a)))
        if L < min_edge:
            continue
        ang = math.atan2(b[1] - a[1], b[0] - a[0])
        best = None
        for d in dirs:
            for k in range(4):
                t = d + k * math.pi / 2
                dd = (ang - t + math.pi) % (2 * math.pi) - math.pi
                if abs(dd) <= snap and (best is None or abs(dd) < abs(best[1])):
                    best = (t, dd)
        if best is not None:
            ang = best[0]
        u = np.array([math.cos(ang), math.sin(ang)])
        nv = np.array([-u[1], u[0]])
        off = float(nv @ ((a + b) / 2))
        if lines and abs(lines[-1][0] @ u - 1) < 1e-9 and abs(lines[-1][1] - off) < 0.5:
            l0 = lines[-1]
            l0[1] = (l0[1] * l0[4] + off * L) / (l0[4] + L)
            l0[3], l0[4] = b, l0[4] + L
            continue
        lines.append([u, off, a, b, L])
    if len(lines) >= 2 and abs(lines[-1][0] @ lines[0][0] - 1) < 1e-9 and abs(lines[-1][1] - lines[0][1]) < 0.5:
        l0, l1 = lines[0], lines.pop()
        l0[1] = (l0[1] * l0[4] + l1[1] * l1[4]) / (l0[4] + l1[4])
        l0[2], l0[4] = l1[2], l0[4] + l1[4]
    if len(lines) < 3:
        return None
    if dense is not None and len(dense):                 # offsets: least squares to the unsimplified cell outline
        for ln in lines:
            u, off = ln[0], ln[1]
            nv = np.array([-u[1], u[0]])
            t0, t1 = sorted((float(u @ ln[2]), float(u @ ln[3])))
            t, dd = dense @ u, dense @ nv - off
            m = (t >= t0 - 0.5) & (t <= t1 + 0.5) & (np.abs(dd) <= tol)
            if m.sum() >= 3:
                ln[1] = off + float(dd[m].mean())
    pts = []
    for i in range(len(lines)):
        u1, o1, _, e1, _ = lines[i - 1]
        u2, o2, s2, _, _ = lines[i]
        n1, n2 = np.array([-u1[1], u1[0]]), np.array([-u2[1], u2[0]])
        J = (e1 + s2) / 2
        det = n1[0] * n2[1] - n1[1] * n2[0]
        X = None
        if abs(det) > math.sin(math.radians(10)):
            X = np.linalg.solve(np.array([n1, n2]), np.array([o1, o2]))
            if np.hypot(*(X - J)) > 5.0:
                X = None
        if X is None:                                     # parallel or nearly: step via the junction
            pts.append(J + (o1 - n1 @ J) * n1)
            pts.append(J + (o2 - n2 @ J) * n2)
        else:
            pts.append(X)
    return np.array(pts)


def _reg_ring_runs(ring, dirs, min_edge, step=0.25, half=1.5):
    """A cell-staircase ring -> straight-edged ring. The ring is resampled every `step`; the local direction is the
    chord over +-`half` of arc length (averages out cell steps), snapped to the nearest allowed direction; runs of one
    direction shorter than min_edge join a neighbour; each run becomes a line at its least-squares offset; corners are
    line intersections, and parallel neighbours get a connector at their junction. None if fewer than 3 runs."""
    import shapely
    q = np.asarray(shapely.segmentize(shapely.LinearRing(ring), step).coords)[:-1]
    n = len(q)
    if n < 8:
        return None
    k = max(1, int(round(half / step)))
    ch = q[(np.arange(n) + k) % n] - q[(np.arange(n) - k) % n]
    ang = np.arctan2(ch[:, 1], ch[:, 0])
    w = np.hypot(*(q[(np.arange(n) + 1) % n] - q).T)

    def dev(d):                                            # length-weighted deviation from one family (mod 90 deg)
        return float((w * np.abs((ang - d + math.pi / 4) % (math.pi / 2) - math.pi / 4)).sum())
    a4 = 4.0 * ang                                         # the ring's own mean direction (mod 90 deg), from chords
    own = (math.atan2(float((w * np.sin(a4)).sum()), float((w * np.cos(a4)).sum())) / 4.0) % (math.pi / 2)
    fam = min(list(dirs) + [own], key=dev)                 # ONE direction family per ring: no corner connectors
    cand = np.array([fam + m * math.pi / 2 for m in range(4)])
    diff = np.abs((ang[:, None] - cand[None, :] + math.pi) % (2 * math.pi) - math.pi)
    lab = np.argmin(diff, axis=1)
    seglen = np.hypot(*(q[(np.arange(n) + 1) % n] - q).T)

    def runs_of(lab):
        start = int(np.nonzero(lab != np.roll(lab, 1))[0][0]) if (lab != lab[0]).any() else 0
        order = (np.arange(n) + start) % n
        out, cur = [], [order[0]]
        for i in order[1:]:
            if lab[i] == lab[cur[-1]]:
                cur.append(i)
            else:
                out.append(cur)
                cur = [i]
        out.append(cur)
        return out
    for _ in range(50):                                    # absorb short runs into the longer neighbour
        runs = runs_of(lab)
        if len(runs) < 2:
            break
        L = [float(seglen[r].sum()) for r in runs]
        i = int(np.argmin(L))
        if L[i] >= min_edge:
            break
        a, b = runs[i - 1], runs[(i + 1) % len(runs)]
        lab[runs[i]] = lab[a[0]] if L[i - 1] >= L[(i + 1) % len(runs)] else lab[b[0]]
    runs = runs_of(lab)
    if len(runs) < 3:
        return None
    lines = []
    for r in runs:
        th = cand[lab[r[0]]]
        u = np.array([math.cos(th), math.sin(th)])
        nv = np.array([-u[1], u[0]])
        lines.append((u, float((q[r] @ nv).mean()), q[r[0]], q[r[-1]]))
    pts = []
    for i in range(len(lines)):
        u1, o1, _, e1 = lines[i - 1]
        u2, o2, s2, _ = lines[i]
        n1, n2 = np.array([-u1[1], u1[0]]), np.array([-u2[1], u2[0]])
        J = (e1 + s2) / 2
        det = n1[0] * n2[1] - n1[1] * n2[0]
        X = np.linalg.solve(np.array([n1, n2]), np.array([o1, o2])) if abs(det) > 0.17 else None
        if X is None or np.hypot(*(X - J)) > 5.0:
            pts += [J + (o1 - n1 @ J) * n1, J + (o2 - n2 @ J) * n2]
        else:
            pts.append(X)
    return np.array(pts)


def regularise(poly, dirs, prm=P):
    """A level polygon -> straight walls along dominant directions (its own minimum-rectangle direction added);
    falls back to the plain simplification when the result is invalid or changes the area by more than 25 %."""
    import shapely
    out = []
    for q in shapely.get_parts(poly):
        if q.geom_type != "Polygon" or q.area <= 0:
            continue
        mrr = q.minimum_rotated_rectangle
        mc = np.asarray(mrr.exterior.coords) if mrr.geom_type == "Polygon" else None
        dd = list(dirs)
        if mc is not None and len(mc) >= 3:
            dd.append(math.atan2(mc[1][1] - mc[0][1], mc[1][0] - mc[0][0]) % (math.pi / 2))
        simp = q.simplify(prm["reg_tol_m"], preserve_topology=True)
        rings = []
        for k, ring in enumerate([q.exterior, *q.interiors]):
            r = _reg_ring_runs(np.asarray(ring.coords)[:-1], dd, prm["reg_min_edge_m"])
            if r is None and k == 0:
                rings = None
                break
            if r is not None:
                rings.append(r)
        cand = None
        if rings:
            cand = shapely.make_valid(shapely.Polygon(rings[0], rings[1:]))
            cand = shapely.union_all([x for x in shapely.get_parts(cand) if x.geom_type == "Polygon"] or
                                     [shapely.Polygon()])
        if cand is None or cand.is_empty or abs(cand.area - q.area) > 0.25 * q.area:
            cand = simp
        out.append(cand)
    return shapely.union_all(out) if out else shapely.Polygon()


def _thin_cleanup(lv, hz, pts, r, polys, rounds=3):
    """Level strips narrower than 2r (what a mitred opening of radius r removes) are edge-cell artefacts or real narrow
    parts. A strip moves to an adjacent level only when its own points (median height) are closer to that level's
    height than to its own; with no points in it, it joins the neighbour sharing the longest boundary.
    `hz`: level heights, or LIDAR-1 level planes (n, 3) evaluated at the strip's centroid."""
    import shapely
    lv = list(lv)
    if np.ndim(hz) == 2:
        planes = np.asarray(hz, np.float64)
        _zat = lambda k, pc: float(planes[k, 0] * pc.x + planes[k, 1] * pc.y + planes[k, 2])
    else:
        _zat = lambda k, pc: float(hz[k])
    for _ in range(rounds):
        changed = False
        for i in sorted(range(len(lv)), key=lambda k: (lv[k].area, k)):
            g = lv[i]
            if g.is_empty:
                continue
            core = g.buffer(-r, join_style="mitre", mitre_limit=20.0).buffer(r, join_style="mitre", mitre_limit=20.0)
            thin = polys(shapely.difference(g, core, grid_size=GRID_M))
            for piece in shapely.get_parts(thin):
                if piece.is_empty or piece.area < 0.05:
                    continue
                nb = [j for j in range(len(lv)) if j != i and not lv[j].is_empty and
                      shapely.intersection(piece.buffer(2 * GRID_M), lv[j].boundary).length > 2 * GRID_M]
                if not nb:
                    continue
                z = None
                if pts is not None and len(pts):
                    x0, y0, x1, y1 = piece.bounds
                    m = (pts[:, 0] >= x0) & (pts[:, 0] <= x1) & (pts[:, 1] >= y0) & (pts[:, 1] <= y1)
                    m[m] = shapely.contains_xy(piece, pts[m, 0], pts[m, 1])
                    if m.sum() >= 3:
                        z = float(np.median(pts[m, 2]))
                if z is None:
                    j = max(nb, key=lambda k: (shapely.intersection(piece.buffer(2 * GRID_M), lv[k].boundary).length, -k))
                else:
                    pc = piece.centroid
                    j = min(nb + [i], key=lambda k: (abs(_zat(k, pc) - z), k))
                    if j == i:
                        continue
                lv[i] = polys(shapely.difference(lv[i], piece, grid_size=GRID_M))
                lv[j] = polys(shapely.union(lv[j], piece, grid_size=GRID_M))
                changed = True
        if not changed:
            break
    return lv


def _snap_ridges(lv, planes, fp, polys, reach):
    """LIDAR-1: move the boundary between two adjacent sloped levels onto the line where their planes meet (a ridge,
    hip or valley), within `reach` of the old boundary. Cell boundaries put it up to half a cell off, which would
    leave a sliver wall along every ridge. A pair is snapped only when the planes cross between the two levels (each
    side's own sample on its own side of the line) and the line lies within `reach` of the whole shared boundary;
    otherwise it is a real step and stays a wall. The levels stay an exact coverage of the footprint (checked)."""
    import shapely
    lv = list(lv)
    tot0 = shapely.union_all([g_ for g_ in lv if not g_.is_empty], grid_size=GRID_M).area
    sum0 = sum(g_.area for g_ in lv)
    pairs = []
    for i in range(len(lv)):
        for j in range(i + 1, len(lv)):
            if lv[i].is_empty or lv[j].is_empty:
                continue
            sh = shapely.intersection(lv[i].boundary, lv[j].boundary, grid_size=GRID_M)
            if sh.length > 0.5:
                pairs.append((-sh.length, i, j))
    for _, i, j in sorted(pairs):
        A, B = lv[i], lv[j]
        sh = shapely.intersection(A.boundary, B.boundary, grid_size=GRID_M)
        if sh.length <= 0.5:
            continue
        d = planes[i] - planes[j]                           # f(x, y) = dA x + dB y + dC: zero on the meeting line
        g = math.hypot(d[0], d[1])
        if g < 0.05:                                        # (near-)parallel planes: no meeting line nearby
            continue
        f = lambda x, y: d[0] * x + d[1] * y + d[2]
        zone = shapely.intersection(shapely.union(A, B), sh.buffer(reach, cap_style="flat"), grid_size=GRID_M)
        za, zb = shapely.intersection(zone, A), shapely.intersection(zone, B)
        if za.is_empty or zb.is_empty:
            continue
        pa, pb = za.representative_point(), zb.representative_point()
        sa, sb = f(pa.x, pa.y), f(pb.x, pb.y)
        if not (sa * sb < 0):                               # same side: one plane above the other, a real step
            continue
        q = np.asarray(sh.segmentize(0.5).coords if sh.geom_type == "LineString" else
                       [c for part in shapely.get_parts(sh) for c in part.coords])
        if len(q) == 0 or np.max(np.abs(f(q[:, 0], q[:, 1])) / g) > reach:
            continue
        x0, y0, x1, y1 = zone.bounds
        box = [(x0 - 1, y0 - 1), (x1 + 1, y0 - 1), (x1 + 1, y1 + 1), (x0 - 1, y1 + 1)]
        side = []                                           # clip the box to A's side of the line
        for k in range(4):
            p1, p2 = box[k], box[(k + 1) % 4]
            f1, f2 = f(*p1) * np.sign(sa), f(*p2) * np.sign(sa)
            if f1 >= 0:
                side.append(p1)
            if f1 * f2 < 0:
                t = f1 / (f1 - f2)
                side.append((p1[0] + t * (p2[0] - p1[0]), p1[1] + t * (p2[1] - p1[1])))
        if len(side) < 3:
            continue
        half = shapely.Polygon(side)
        newA = polys(shapely.union(shapely.difference(A, zone, grid_size=GRID_M),
                                   shapely.intersection(zone, half, grid_size=GRID_M), grid_size=GRID_M))
        newB = polys(shapely.difference(shapely.union(A, B, grid_size=GRID_M), newA, grid_size=GRID_M))
        if newA.is_empty or newB.is_empty or not (newA.is_valid and newB.is_valid):
            continue
        if abs(newA.area + newB.area - A.area - B.area) > 1e-6 * max(1.0, A.area + B.area):
            continue
        if any(shapely.intersection(newA, lv[k], grid_size=GRID_M).area > 1e-6 for k in range(len(lv))
               if k not in (i, j) and not lv[k].is_empty):
            continue
        lv[i], lv[j] = newA, newB
    tot = shapely.union_all([g_ for g_ in lv if not g_.is_empty], grid_size=GRID_M)
    if abs(tot.area - tot0) > 1e-6 * max(1.0, fp.area) or abs(sum(g_.area for g_ in lv) - sum0) > 1e-6 * max(1.0, fp.area):
        raise ShapeError("ridge snapping changed the level coverage")
    return lv


def terrace_mesh(footprint, gx, gy, lab, hz, base, prm=P, pts=None):
    """Level cells -> one closed triangle shell on the (1 mm snapped) footprint. Faces of one exact noding get flat
    roofs; every face edge whose two sides differ (outside = base) gets a vertical wall split at every height incident
    to its end vertices (no T-junctions); the bottom is capped at `base`. Sides come from directed face edges (the
    face lies left of its counter-clockwise ring), not from point location. -> (V (n,3), T (m,3), level polygons)."""
    import shapely
    cell = prm["cell_m"]
    fp = clean_footprint(footprint)
    boxes = shapely.box(gx * cell, gy * cell, (gx + 1) * cell, (gy + 1) * cell)
    polys = lambda g: shapely.union_all([q for q in shapely.get_parts(g) if q.geom_type == "Polygon"]
                                        or [shapely.Polygon()], grid_size=GRID_M)
    lv = [polys(shapely.intersection(shapely.union_all(boxes[lab == i], grid_size=GRID_M), fp, grid_size=GRID_M))
          for i in range(len(hz))]
    if prm.get("regularise") and len(lv) > 1:
        # every level gets straight outlines (towers their own direction); the regularised outlines are overlaid and
        # each face of the overlay goes to the level whose ORIGINAL cells cover most of it (lidar decides conflicts
        # and gaps), so the levels stay an exact coverage of the footprint
        dirs = footprint_dirs(fp)
        regs = [polys(shapely.intersection(polys(regularise(g, dirs, prm)), fp, grid_size=GRID_M))
                if not g.is_empty else g for g in lv]
        lines = shapely.union_all([shapely.boundary(g) for g in regs if not g.is_empty] + [shapely.boundary(fp)],
                                  grid_size=GRID_M)
        pieces = [f for f in shapely.get_parts(shapely.polygonize(list(shapely.get_parts(shapely.node(lines)))))
                  if f.area > 0 and fp.contains(f.representative_point())]
        acc = [[] for _ in lv]
        for f in pieces:
            rp = f.representative_point()
            cand = [i for i, g in enumerate(regs) if not g.is_empty and g.contains(rp)] or list(range(len(lv)))
            ov = [(shapely.intersection(f, lv[i]).area if not lv[i].is_empty else 0.0, -i) for i in cand]
            if max(ov)[0] <= 0:
                ov = [(shapely.intersection(f, lv[i]).area if not lv[i].is_empty else 0.0, -i) for i in range(len(lv))]
            acc[-max(ov)[1]].append(f)
        lv = [polys(shapely.union_all(a, grid_size=GRID_M)) if a else shapely.Polygon() for a in acc]
    if prm.get("thin_m", 0) > 0 and len(lv) > 1:
        lv = _thin_cleanup(lv, hz, pts, prm["thin_m"], polys)
    if len(lv) > 1 and all(not g.is_empty for g in lv):
        simp = shapely.coverage_simplify(np.array(lv, object), prm["simplify_m"], simplify_boundary=False)
        simp = [polys(shapely.set_precision(q, GRID_M)) for q in simp]
        if all(q.is_valid for q in simp) and \
                abs(shapely.union_all(simp, grid_size=GRID_M).area - fp.area) < 1e-6 * max(1.0, fp.area) and \
                abs(sum(q.area for q in simp) - fp.area) < 1e-6 * max(1.0, fp.area):
            lv = list(simp)
    if np.ndim(hz) == 2 and prm.get("ridge_snap_m", 0) > 0 and len(lv) > 1:
        lv = _snap_ridges(lv, np.asarray(hz, np.float64), fp, polys, prm["ridge_snap_m"])
    # one polygon per distinct surface, un-pinched (levels touching themselves at a corner would give a 4-wall edge).
    # LIDAR-1 (L3): a surface is a plane (a, b, c), z = a x + b y + c; a flat level is (0, 0, h), which evaluates to
    # exactly h, so flat shells are bit-identical to DEMO-14b. Plane heights are rounded to 1 mm at each vertex.
    sloped = np.ndim(hz) == 2
    surf = [tuple(float(v) for v in p) for p in hz] if sloped else [(0.0, 0.0, float(z)) for z in hz]
    hs = sorted(set(surf))
    grp = [_unpinch(polys(shapely.union_all([g for g, s in zip(lv, surf) if s == h], grid_size=GRID_M)))
           for h in hs]
    lines = shapely.union_all([shapely.boundary(g) for g in grp if not g.is_empty] + [shapely.boundary(fp)],
                              grid_size=GRID_M)
    faces = [shapely.orient_polygons(f) for f in shapely.get_parts(shapely.polygonize(
        list(shapely.get_parts(shapely.node(lines)))))]
    K = lambda x, y: (int(round(x / GRID_M)), int(round(y / GRID_M)))

    weld = {}                                    # LIDAR-1 seams: (vertex, surface) -> welded height (sloped only)

    def Z(h, k):
        if weld:
            w = weld.get((k, h))
            if w is not None:
                return w
        z = h[0] * (k[0] * GRID_M) + h[1] * (k[1] * GRID_M) + h[2]
        return round(z, 3) if sloped else z

    def ring_edges(f):
        for ring in [f.exterior, *f.interiors]:
            ks = [K(x, y) for x, y in ring.coords]
            for ka, kb in zip(ks[:-1], ks[1:]):
                if ka != kb:
                    yield ka, kb
    face_h = []
    for f in faces:
        rp = f.representative_point()
        inside = fp.contains(rp)
        gi = next((i for i, g in enumerate(grp) if not g.is_empty and g.contains(rp)), -1) if inside else -1
        face_h.append(hs[gi] if gi >= 0 else ("gap" if inside else None))
    owner = {e: k for k, f in enumerate(faces) for e in ring_edges(f)}
    for k, f in enumerate(faces):                # gaps left by un-pinching: the lowest neighbouring height
        if face_h[k] == "gap":
            nb = [face_h[owner[(b, a)]] for a, b in ring_edges(f) if (b, a) in owner]
            nb = [h for h in nb if isinstance(h, tuple)]
            face_h[k] = min(nb) if nb else hs[0]
    if sloped:                                   # L3: split every edge where the two side surfaces cross
        sides = {}
        for f, h in zip(faces, face_h):
            if h is not None:
                for e in ring_edges(f):
                    sides[e] = h
        split = {}
        for (ka, kb), hl in sides.items():
            hr = sides.get((kb, ka))
            za = Z(hl, ka) - (Z(hr, ka) if hr is not None else base)
            zb = Z(hl, kb) - (Z(hr, kb) if hr is not None else base)
            if za * zb < 0:
                t = za / (za - zb)
                q = K(ka[0] * GRID_M + t * (kb[0] - ka[0]) * GRID_M, ka[1] * GRID_M + t * (kb[1] - ka[1]) * GRID_M)
                if q != ka and q != kb:
                    split[(ka, kb)] = split[(kb, ka)] = q
        if split:
            nf = []
            for f in faces:
                rings = []
                for ring in [f.exterior, *f.interiors]:
                    ks = [K(x, y) for x, y in ring.coords][:-1]
                    out = []
                    for i, ka in enumerate(ks):
                        out.append(ka)
                        q = split.get((ka, ks[(i + 1) % len(ks)]))
                        if q is not None:
                            out.append(q)
                    rings.append([(a * GRID_M, b * GRID_M) for a, b in out])
                g = shapely.Polygon(rings[0], rings[1:])
                if not g.is_valid:
                    raise ShapeError("splitting a crossing edge made an invalid face")
                nf.append(shapely.orient_polygons(g))
            faces = nf
    if sloped and prm.get("seam_tol_m", 0) > 0:  # weld near-equal surfaces at each vertex (ridges, hips): no sliver walls
        at = {}
        for f, h in zip(faces, face_h):
            if h is not None:
                for ka, _ in ring_edges(f):
                    at.setdefault(ka, set()).add(h)
        for k, hs_k in at.items():
            vals = sorted((Z(h, k), h) for h in hs_k)
            grp_k = [[vals[0]]]
            for v in vals[1:]:
                (grp_k[-1].append(v) if v[0] - grp_k[-1][-1][0] <= prm["seam_tol_m"] else grp_k.append([v]))
            for g_ in grp_k:
                if len(g_) > 1:
                    m_ = round(sum(v[0] for v in g_) / len(g_), 3)
                    for v in g_:
                        weld[(k, v[1])] = m_
    left, heights_at = {}, {}                    # directed ring edge -> surface of the face on its left
    for f, h in zip(faces, face_h):
        if h is None:
            continue
        for ka, kb in ring_edges(f):
            left[(ka, kb)] = h
            heights_at.setdefault(ka, set()).update({Z(h, ka), base})
    V, Vi = [], {}

    def vid(k, z):
        key = (k[0], k[1], round(z, 4))
        if key not in Vi:
            Vi[key] = len(V)
            V.append((k[0] * GRID_M, k[1] * GRID_M, z))
        return Vi[key]
    T = []
    for f, h in zip(faces, face_h):
        if h is None:
            continue
        ring_keys = {K(x, y) for r in [f.exterior, *f.interiors] for x, y in r.coords}
        tris = shapely.get_parts(shapely.constrained_delaunay_triangles(f))
        used, area = set(), 0.0
        for t in tris:
            c = np.array(t.exterior.coords)[:3]
            ks = [K(*q) for q in c]
            if not set(ks) <= ring_keys:
                raise ShapeError("triangulation added a vertex")
            cr = _cross2(np.subtract(ks[1], ks[0]), np.subtract(ks[2], ks[0]))
            if cr == 0:
                continue
            if cr < 0:
                ks = ks[::-1]
            used |= set(ks)
            area += abs(cr) * 0.5 * GRID_M * GRID_M
            T.append([vid(ks[0], Z(h, ks[0])), vid(ks[1], Z(h, ks[1])), vid(ks[2], Z(h, ks[2]))])
            T.append([vid(ks[0], base), vid(ks[2], base), vid(ks[1], base)])
        if used != ring_keys or abs(area - f.area) > 1e-6 * max(1.0, f.area):
            raise ShapeError("triangulation does not cover its face exactly")
    done = set()
    for (ka, kb), hl in sorted(left.items()):
        if (kb, ka) in done:
            continue
        done.add((ka, kb))
        hr = left.get((kb, ka))                                # right side of a->b (outside: base)
        zla, zlb = Z(hl, ka), Z(hl, kb)
        zra, zrb = (Z(hr, ka), Z(hr, kb)) if hr is not None else (base, base)
        if zla == zra and zlb == zrb:
            continue
        loa, hia, lob, hib = min(zla, zra), max(zla, zra), min(zlb, zrb), max(zlb, zrb)
        ha = sorted(z for z in heights_at[ka] | {loa, hia} if loa <= z <= hia)
        hb = sorted(z for z in heights_at[kb] | {lob, hib} if lob <= z <= hib)
        # the wall faces the lower side: walk p0 -> p1 with the lower side on the right (sides never cross: split)
        p0, p1, h0, h1 = (ka, kb, ha, hb) if zra + zrb < zla + zlb else (kb, ka, hb, ha)
        i = j = 0
        while i < len(h0) - 1 or j < len(h1) - 1:
            if j < len(h1) - 1 and (i == len(h0) - 1 or h1[j + 1] <= h0[i + 1]):
                T.append([vid(p0, h0[i]), vid(p1, h1[j]), vid(p1, h1[j + 1])])
                j += 1
            else:
                T.append([vid(p0, h0[i]), vid(p1, h1[j]), vid(p0, h0[i + 1])])
                i += 1
    return np.array(V, np.float64), np.array(T, np.int64), lv


def mesh_closed(V, T):
    """-> (closed, problems). Closed: every directed edge has exactly one reverse partner, no zero-area triangle,
    positive enclosed volume."""
    probs = []
    if not len(T):
        return False, ["empty"]
    if V.ndim != 2 or V.shape[1] != 3 or T.ndim != 2 or T.shape[1] != 3:
        return False, ["V and T must be (n, 3)"]
    if not np.isfinite(V).all():
        return False, ["non-finite vertex"]
    if T.min() < 0 or T.max() >= len(V):                  # a negative index wraps here and aliases elsewhere later
        return False, ["index out of range"]
    e = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
    if (e[:, 0] == e[:, 1]).any():
        probs.append("degenerate index")
    de = {}
    for a, b in map(tuple, e):
        de[(a, b)] = de.get((a, b), 0) + 1
    bad = sum(1 for k, c in de.items() if c != 1 or de.get((k[1], k[0]), 0) != 1)
    if bad:
        probs.append(f"{bad} unpaired or repeated directed edges")
    tri = V[T]
    cr = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    if (np.linalg.norm(cr, axis=1) < 1e-9).any():
        probs.append("zero-area triangle")
    vol = float(np.einsum("ij,ij->i", tri[:, 0], np.cross(tri[:, 1], tri[:, 2])).sum() / 6.0)
    if vol <= 0:
        probs.append(f"volume {vol:.3f} <= 0")
    return not probs, probs


# ======================================================================================================================
# measurement and correction of one building
# ======================================================================================================================
def _err(surface, ref):
    m = np.isfinite(surface) & np.isfinite(ref)
    if not m.any():
        return None
    e = surface[m] - ref[m]
    return {"cells": int(m.sum()), "mae_m": round(float(np.abs(e).mean()), 3),
            "p90_m": round(float(np.percentile(np.abs(e), 90)), 3), "median_m": round(float(np.median(e)), 3)}


def _mesh_surface(V, T):
    from . import check as CK
    tri = V[T]
    nz = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])[:, 2]
    g = CK.Ground(tri[nz > 1e-9])

    def f(xy):
        rows, z, _ = g.heights(np.asarray(xy, np.float64).reshape(-1, 2))
        out = np.full(len(xy), -np.inf)
        np.maximum.at(out, rows, z)
        out[~np.isfinite(out)] = np.nan
        return out
    return f


def _choose_planes(rec, V, T, lv, hz, fp_l, gxl, gyl, pts_fit, base, prm, to_world, cxy, interior, med_a):
    """LIDAR-1 (L4): fit the plane shell next to the terrace shell; keep the planes only when their fit-half MAE is at
    least choose_gain_m lower. The held-out half is not looked at here. -> (V, T, level polygons, hz or planes)."""
    try:
        lab_p, pl = segment_planes(gxl, gyl, pts_fit, prm)
        Vp, Tp, lvp = terrace_mesh(fp_l, gxl, gyl, lab_p, pl, base, prm, pts=pts_fit)
        closed, probs = mesh_closed(Vp, Tp)
        if not closed and prm.get("regularise"):
            # known defect (LIDAR-1 handoff): a regularised level ring touching itself on the outline can leave a
            # doubled wall column; the cell outlines (no regularisation) are tried once, A1 then judges the walls
            Vp, Tp, lvp = terrace_mesh(fp_l, gxl, gyl, lab_p, pl, base, dict(prm, regularise=False), pts=pts_fit)
            closed, probs2 = mesh_closed(Vp, Tp)
            rec["roof_planes_unregularised"] = {"regularised_open": probs, "closed_without": closed}
            probs = probs2
    except Exception as ex:                                        # fail closed to the terrace shell
        rec["roof_choice"] = {"model": "terrace", "reason": f"planes failed: {type(ex).__name__}: {ex}"}
        return V, T, lv, hz
    et = _err(_mesh_surface(to_world(V), T)(cxy)[interior], med_a[interior])
    ep = _err(_mesh_surface(to_world(Vp), Tp)(cxy)[interior], med_a[interior])
    force = prm.get("roof_force")                                  # ACC-3: the ladder's staircase compares the SAME roof model
    if force == "terrace":
        rec["roof_choice"] = {"model": "terrace", "reason": "forced to the regularised fit's model"}
        return V, T, lv, hz
    slopes = [math.degrees(math.atan(math.hypot(p_[0], p_[1]))) for p_ in pl]
    use = bool(closed and et and ep and (force == "planes" or ep["mae_m"] <= et["mae_m"] - prm["choose_gain_m"]))
    rec["roof_choice"] = {"model": "planes" if use else "terrace",
                          "fit_half_mae_terrace": et and et["mae_m"], "fit_half_mae_planes": ep and ep["mae_m"],
                          "planes": len(pl), "sloped_planes": int(sum(s_ > 0 for s_ in slopes)),
                          "max_slope_deg": round(max(slopes), 1) if slopes else None,
                          **({} if closed else {"planes_open": probs})}
    return (Vp, Tp, lvp, pl) if use else (V, T, lv, hz)


def _plane_range(V, T, g):
    import shapely
    tri = V[T]
    up = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])[:, 2] > 1e-9
    q = tri[up].reshape(-1, 3)
    m = shapely.contains_xy(g.buffer(0.01), q[:, 0], q[:, 1])
    return [round(float(q[m, 2].min()), 2), round(float(q[m, 2].max()), 2)] if m.any() else None


def roof_detail(xyz, surf, fp, density, prm):
    """LIDAR-1, measured only (nothing built): roof objects (chimneys, dormers, roof units) as clusters of building
    points at least obj_rise_m above the fitted roof, away from the outline; and a parapet as points in the outline
    band rising parapet_lo_m..parapet_hi_m above the roof. Detectability from the point density: a 0.6 m2 chimney
    gets density x 0.6 returns (ESTIMATE of a small chimney's plan area)."""
    import shapely
    S = surf(xyz[:, :2])
    r = xyz[:, 2] - S
    ok = np.isfinite(r)
    dist = shapely.distance(fp.boundary, shapely.points(xyz[:, :2]))
    inner = dist > prm["parapet_band_m"]
    obj = ok & inner & (r >= prm["obj_rise_m"])
    out = {"density_per_m2": density, "points_per_small_chimney_est": round(0.6 * density, 1),
           "small_objects_detectable": bool(0.6 * density >= prm["obj_min_pts"]), "objects": []}
    if obj.any():
        c = prm["obj_radius_m"]
        k = np.floor(xyz[obj, :2] / c).astype(np.int64)
        keys = {}
        for i, kk in enumerate(map(tuple, k)):
            keys.setdefault(kk, []).append(i)
        seen, comps = set(), []
        for kk in sorted(keys):
            if kk in seen:
                continue
            stack, comp = [kk], []
            seen.add(kk)
            while stack:
                q = stack.pop()
                comp += keys[q]
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        nb = (q[0] + dx, q[1] + dy)
                        if nb in keys and nb not in seen:
                            seen.add(nb)
                            stack.append(nb)
            comps.append(comp)
        ro = r[obj]
        for comp in comps:
            if len(comp) < prm["obj_min_pts"]:
                continue
            a = len(comp) / max(density, 1e-6)
            out["objects"].append({"points": len(comp), "rise_max_m": round(float(ro[comp].max()), 2),
                                   "area_est_m2": round(a, 1),
                                   "kind": "chimney/vent" if a < 1.5 else ("dormer/roof unit" if a < 8 else "roof structure")})
    band = ok & ~inner
    par = band & (r >= prm["parapet_lo_m"]) & (r <= prm["parapet_hi_m"])
    L = fp.boundary.length
    if L > 0 and band.any():
        s = np.arange(0.5, L, 1.0)
        sp = shapely.line_interpolate_point(fp.boundary, s) if fp.boundary.geom_type == "LineString" else \
            shapely.line_interpolate_point(shapely.line_merge(fp.boundary), s) if \
            shapely.line_merge(fp.boundary).geom_type == "LineString" else None
        if sp is not None and par.any():
            tree = shapely.STRtree(shapely.points(xyz[par, :2]))
            hit = np.array([len(tree.query(p_, predicate="dwithin", distance=1.0)) > 0 for p_ in sp])
            cov = float(hit.mean())
        else:
            cov = 0.0 if sp is not None else None
        out["parapet"] = {"band_points": int(band.sum()), "rising_points": int(par.sum()),
                          "outline_coverage": None if cov is None else round(cov, 2),
                          "median_rise_m": round(float(np.median(r[par])), 2) if par.any() else None}
    return out


def _mae_raw(surface, ref):
    """Unrounded MAE over the cells both have (None if none): the record values are rounded to 1 mm."""
    m = np.isfinite(surface) & np.isfinite(ref)
    return float(np.abs(surface[m] - ref[m]).mean()) if m.any() else None


def _form_gain(lod, levels, prm):
    """ACC-2 form-aware G3 precondition: the released building is a flat extrusion (LoD1) and the fitted shell is pitched:
    more than G3F_pitched_share of its roof area lies on planes steeper than G3F_slope_deg. `levels`: (area_m2, slope_deg)
    pairs, UNROUNDED (ACC-3: the rounded record values would admit boundary cases). Both comparisons are strict."""
    if not str(lod).startswith("LoD1"):
        return False
    tot = sum(a for a, _ in levels)
    steep = sum(a for a, sl in levels if sl > prm["G3F_slope_deg"])
    return tot > 0 and steep > prm["G3F_pitched_share"] * tot


def assess(b: Building, cloud: Cloud, others, prm=P, built_year=None, capture=(None, None)):
    """Measure one building against the cloud and try the terrace correction. -> (record, mesh or None).
    `others`: shapely geometry of every other released footprint (points there are not this building's)."""
    import shapely
    cell = prm["cell_m"]
    fp = b.footprint
    inner = fp.buffer(-prm["inner_m"])
    gx, gy, interior = cell_grid(fp, cell, inner)
    cx, cy = (gx + 0.5) * cell, (gy + 0.5) * cell
    pin = cloud.in_poly(fp, CLS_BUILDING)
    xyz = cloud.xyz[pin]
    half, split = cloud.halves(pin)
    med_all, max_all, cnt_all = cell_stats(xyz, gx, gy, cell, prm["min_pts"])
    med_a, _, _ = cell_stats(xyz[half == 0], gx, gy, cell, prm["min_pts"])
    med_b, _, cnt_b = cell_stats(xyz[half == 1], gx, gy, cell, prm["min_pts"])
    R = b.surface(np.stack([cx, cy], axis=1))
    rec = {"lod": b.lod, "footprint_m2": round(b.area, 1), "base_z": round(b.base, 3), "released_top_z": round(b.top, 3),
           "points_in_footprint": int(len(pin)), "split": split,
           "point_density_per_m2": round(len(pin) / max(b.area, 1e-6), 2)}
    n_int = int(interior.sum())
    cov = float((np.isfinite(med_b) & interior).sum() / n_int) if n_int else 0.0
    rec["coverage"] = round(cov, 3)
    # ---- measurement (all points) ------------------------------------------------------------------------------------
    meas = {}
    sc = interior & np.isfinite(med_all)
    if sc.any():
        e = R[sc] - med_all[sc]
        ok = np.isfinite(e)
        meas["height"] = _err(R[sc], med_all[sc])
        meas["spike_m2"] = round(float(((R[sc] - max_all[sc])[ok] > prm["spike_m"]).sum() * cell * cell), 1)
        meas["missing_m2"] = round(float(((med_all[sc] - R[sc])[ok] > prm["missing_m"]).sum() * cell * cell), 1)
        meas["lidar_top_z"] = round(float(np.percentile(xyz[:, 2], 99.5)), 2) if len(xyz) else None
        try:
            lab_l, hz_l = segment_levels(gx[sc], gy[sc], med_all[sc], prm)
            meas["lidar_levels"] = [round(float(z), 2) for z in hz_l]
        except ShapeError:
            meas["lidar_levels"] = []
        Rf = np.where(np.isfinite(R[sc]), R[sc], np.nan)
        if np.isfinite(Rf).any():
            try:
                _, hz_r = segment_levels(gx[sc], gy[sc], Rf, prm)
                meas["released_levels"] = [round(float(z), 2) for z in hz_r]
            except ShapeError:
                meas["released_levels"] = []
    # overhang / protrusion: building points 0.5-4 m outside the footprint, not in another footprint
    ring = fp.buffer(prm["ring_hi_m"]).difference(fp.buffer(prm["ring_lo_m"]))
    if others is not None and not others.is_empty:
        ring = ring.difference(others)
    out_idx = cloud.in_poly(ring, CLS_BUILDING) if not ring.is_empty else np.zeros(0, np.int64)
    oz = cloud.xyz[out_idx, 2]
    oz = oz[oz > b.base + prm["above_base_m"]]
    near_top = float(np.nanmax(med_all)) if np.isfinite(med_all).any() else b.top
    upper = oz >= near_top - prm["roof_band_m"]
    meas["outside_points"] = {"upper (overhang/eave)": int(upper.sum()), "mid (balconies/bays/other)": int((~upper).sum()),
                              "upper_area_m2_est": round(float(upper.sum()) / max(rec["point_density_per_m2"], 1e-6), 1)}
    gin = cloud.in_poly(inner, CLS_GROUND) if not inner.is_empty else np.zeros(0, np.int64)
    meas["ground_points_inside"] = int(len(gin))
    if len(pin):
        meas["capture"] = capture_dates(cloud.t[pin])
    rec["measure"] = meas
    # ---- correction -----------------------------------------------------------------------------------------------------
    reasons = []
    if cov < prm["G1_min_coverage"]:
        reasons.append(f"G1 coverage {cov:.2f} < {prm['G1_min_coverage']}")
    if built_year is not None and capture[1] is not None and int(built_year) > int(capture[1][:4]):
        reasons.append(f"G2 stale: built {built_year} after capture {capture[1]}")
    if reasons:
        rec.update(status="kept", reasons=reasons)
        return rec, None
    try:
        if prm.get("grid", "global") == "dominant":
            th, o = dominant_frame(fp)
            Rm = _rot(th)                                         # local -> world: x_w = Rm @ x_l + o
            fp_l = shapely.transform(fp, lambda c: (c - o) @ Rm)
            xyz_l = np.c_[(xyz[:, :2] - o) @ Rm, xyz[:, 2]]
            gxl, gyl, _ = cell_grid(fp_l, cell)
            med_l, _, _ = cell_stats(xyz_l[half == 0], gxl, gyl, cell, prm["min_pts"])
            lab, hz = segment_levels(gxl, gyl, med_l, prm)
            V, T, lv = terrace_mesh(fp_l, gxl, gyl, lab, hz, b.base, prm, pts=xyz_l[half == 0])
            if prm.get("roof") == "planes":                       # LIDAR-1: sloped planes, chosen on the fit half
                V, T, lv, hz = _choose_planes(rec, V, T, lv, hz, fp_l, gxl, gyl, xyz_l[half == 0], b.base, prm,
                                              lambda VV: np.c_[VV[:, :2] @ Rm.T + o, VV[:, 2]],
                                              np.stack([cx, cy], axis=1), interior, med_a)
            V = np.c_[V[:, :2] @ Rm.T + o, V[:, 2]]
            lv = [shapely.transform(g, lambda c: c @ Rm.T + o) for g in lv]
        else:
            lab, hz = segment_levels(gx, gy, med_a, prm)
            V, T, lv = terrace_mesh(fp, gx, gy, lab, hz, b.base, prm)
    except Exception as ex:                                       # shapely / segmentation failure: fail closed
        rec.update(status="kept", reasons=[f"fit failed: {type(ex).__name__}: {ex}"])
        return rec, None
    S = _mesh_surface(V, T)(np.stack([cx, cy], axis=1))
    before, after = _err(R[interior], med_b[interior]), _err(S[interior], med_b[interior])
    raw_levels = []
    if np.ndim(hz) == 2:                                          # LIDAR-1 plane levels (z range over the level)
        raw_levels = [(float(g.area), math.degrees(math.atan(math.hypot(p_[0], p_[1])))) for p_, g in zip(hz, lv)]
        rec["levels"] = [{"slope_deg": round(math.degrees(math.atan(math.hypot(p_[0], p_[1]))), 1),
                          "z_range": _plane_range(V, T, g), "area_m2": round(float(g.area), 1)} for p_, g in zip(hz, lv)]
    else:
        rec["levels"] = [{"z": round(float(z), 3), "area_m2": round(float(g.area), 1)} for z, g in zip(hz, lv)]
    rec["error_before"], rec["error_after"] = before, after
    if before is None or after is None:
        reasons.append("no scoring cells")
    else:
        g3_ok = (after["mae_m"] <= prm["G3_ratio"] * before["mae_m"] and
                 before["mae_m"] - after["mae_m"] >= prm["G3_abs_m"])
        if not g3_ok and "G3F_abs_m" in prm and _form_gain(rec.get("lod", ""), raw_levels, prm):
            mb, ma = _mae_raw(R[interior], med_b[interior]), _mae_raw(S[interior], med_b[interior])   # ACC-3: unrounded
            if ma <= prm["G3_ratio"] * mb and mb - ma >= prm["G3F_abs_m"]:
                g3_ok = True                                      # ACC-2: a flat box cannot show the pitch the lidar has
                rec["g3_form"] = True
        if "ladder" in prm:                                       # ACC-3 A3: the shell adds no cell the box did not have > 2 m off
            def _off(surface):
                d = np.abs(surface[interior] - med_b[interior])
                return int((d[np.isfinite(d)] > 2.0).sum())
            rec["off_cells"] = {"before": _off(R), "after": _off(S)}
            if rec["off_cells"]["after"] > rec["off_cells"]["before"]:
                reasons.append(f"A3 off cells {rec['off_cells']['before']} -> {rec['off_cells']['after']}")
        if not g3_ok:
            reasons.append(f"G3 gain: MAE {before['mae_m']} -> {after['mae_m']}")
        if after["p90_m"] > before["p90_m"]:
            reasons.append(f"G4 tail: P90 {before['p90_m']} -> {after['p90_m']}")
    closed, probs = mesh_closed(V, T)
    if not closed:
        reasons.append("G5 not closed: " + "; ".join(probs))
    tri = V[T]
    plan = _poly_of_tris(tri[np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])[:, 2] > 1e-9][:, :, :2])
    sd = float(plan.symmetric_difference(fp).area)
    rec["footprint_change_m2"] = round(sd, 4)
    if sd >= prm["G6_max_m2"]:
        reasons.append(f"G6 footprint changed by {sd:.3f} m2")
    if len(xyz):
        zmax = float(xyz[:, 2].max())
        if float(V[:, 2].max()) > zmax + prm["G8_top_margin_m"]:
            reasons.append(f"G8 top {V[:, 2].max():.2f} above highest point {zmax:.2f}")
    lowest = (np.asarray(hz) if np.ndim(hz) == 1 else
              np.array([V[T][np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])[:, 2] > 1e-9][:, :, 2].min()]))
    if (lowest < b.base + prm["G8_min_above_base_m"]).any():
        reasons.append(f"G8 a level below base + {prm['G8_min_above_base_m']} m")
    if prm.get("roof") == "planes" and len(xyz):                 # LIDAR-1: measured only, not built
        rec["roof_detail"] = roof_detail(xyz, _mesh_surface(V, T), fp, rec["point_density_per_m2"], prm)
    rec["status"] = "kept" if reasons else "corrected"
    rec["reasons"] = reasons
    return rec, (V, T)


def _shipped_vertices(V):
    """The vertices exactly as `write_shapes` stores them (4 decimals)."""
    return np.array([[round(float(c), 4) for c in v] for v in np.asarray(V, np.float64)], np.float64).reshape(-1, 3)


def _fx(x):
    """A parameter or measured float as the exact rational of its shortest decimal (0.001 -> 1/1000)."""
    return Fraction(repr(float(x)))


def _area_nm2(g):
    """Exact area of a (multi)polygon in integer nm2: every coordinate is rounded to an integer nm (far below float
    resolution at building coordinates), then an integer shoelace; holes subtract. Nothing is rounded after that."""
    import shapely
    tot = Fraction(0)
    for q in shapely.get_parts(g):
        if q.geom_type != "Polygon" or q.is_empty:
            continue
        def ring(r):
            c = [(int(round(x * 1e9)), int(round(y * 1e9))) for x, y in r.coords]
            return Fraction(abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(c, c[1:]))), 2)
        tot += ring(q.exterior) - sum((ring(i) for i in q.interiors), Fraction(0))
    return tot


def _g6_judge(m, prm):
    """The G6-1 verdict from the measured quantities, compared exactly (no rounding before a compare). `m`: L (m), sd_roof /
    sd_cap (nm2), vs/vf (m), un_s/un_f (m), reg {S_out, S_in, K_out, K_in} (nm2), D. -> list of failed rule names."""
    c, w, eps = _fx(prm["G6R_c_m"]), _fx(prm["G6R_w_m"]), _fx(prm["G6R_eps_m2"])
    NM2 = 10 ** 18
    bad = []
    allow = c * _fx(m["L"]) * NM2
    if m["sd_roof"] > allow or m["sd_cap"] > allow:
        bad.append("R1 area")
    if _fx(m["vs"]) > w or _fx(m["vf"]) > w:
        bad.append("R2 vertex")
    if _fx(m["un_s"]) > eps or _fx(m["un_f"]) > eps:
        bad.append("R3 edge")
    if any(v > eps * NM2 for v in m["reg"].values()):
        bad.append("R4 region")
    if m["D"]:
        bad.append("R5 underside")
    return bad


def footprint_support(V, T, b, prm):
    """G6-1 (research/places/g6/DESIGN.md section 5): is the shell, as shipped, standing on the released footprint of `b`
    within a size-relative allowance AND with every outline vertex, edge and region supported by the released outline?
    -> (ok, evidence dict). Pure function of the rounded shell, b.footprint and b.base; fails closed (any error: not ok).
      R1 area(S sym-diff F) <= c L and area(K sym-diff F) <= c L (S roof plan, K base-cap plan, L = outline length of F)
      R2 every vertex of the outline of S is within w of the outline of F; every vertex of F's outline within w of S
      R3 length of S's outline farther than w from F's outline is 0; length of F's outline farther than w from S is 0
      R4 area(S - F+w) and area(F - S+w) <= eps, the same for K
      R5 no down-facing triangle above base + dz"""
    import shapely
    c, w, dz = prm["G6R_c_m"], prm["G6R_w_m"], prm["G6R_dz_m"]
    ev = {"c_m": c, "w_m": w}
    try:
        V = _shipped_vertices(V)
        T = np.asarray(T, np.int64)
        F = b.footprint
        if not np.isfinite(V).all() or not len(T) or F.is_empty:
            return False, dict(ev, error="empty or non-finite shell")
        tri = V[T]
        nz = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])[:, 2]
        down = nz < -1e-9
        cap = down & (tri[:, :, 2].max(axis=1) <= b.base + dz)
        S = _poly_of_tris(tri[nz > 1e-9][:, :, :2])
        K = _poly_of_tris(tri[cap][:, :, :2]) if cap.any() else shapely.Polygon()
        if S.is_empty or K.is_empty:
            return False, dict(ev, error="no roof plan or no base cap")
        L = float(F.length)
        Fb, Sb = F.boundary, S.boundary
        wb = lambda g: g.buffer(w, quad_segs=16)
        sdr, sdc = _area_nm2(S.symmetric_difference(F)), _area_nm2(K.symmetric_difference(F))
        ev.update(L_m=round(L, 3), D_underside=int((down & ~cap).sum()),
                  sd_roof_m2=round(float(sdr) / 1e18, 6), sd_cap_m2=round(float(sdc) / 1e18, 6))
        vs = shapely.get_coordinates(Sb)
        vf = shapely.get_coordinates(Fb)
        m_vs = float(shapely.distance(shapely.points(vs), Fb).max())
        m_vf = float(shapely.distance(shapely.points(vf), S).max())
        un_s, un_f = float(Sb.difference(wb(Fb)).length), float(Fb.difference(wb(S)).length)
        FW, SW, KW = wb(F), wb(S), wb(K)
        reg = {"S_out": _area_nm2(S.difference(FW)), "S_in": _area_nm2(F.difference(SW)),
               "K_out": _area_nm2(K.difference(FW)), "K_in": _area_nm2(F.difference(KW))}
        ev.update(max_vertex_to_released_m=round(m_vs, 6), max_released_vertex_to_shell_m=round(m_vf, 6),
                  unsupported_shell_edge_m=round(un_s, 6), unsupported_released_edge_m=round(un_f, 6),
                  region_m2={k: round(float(v) / 1e18, 9) for k, v in reg.items()})
        bad = _g6_judge({"L": L, "sd_roof": sdr, "sd_cap": sdc, "vs": m_vs, "vf": m_vf, "un_s": un_s, "un_f": un_f,
                         "reg": reg, "D": ev["D_underside"]}, prm)
        ev["failed"] = bad
        return not bad, ev
    except Exception as ex:                                       # fail closed: the default result stands
        return False, dict(ev, error=f"{type(ex).__name__}: {ex}")


def _g6_promote(rec, mesh, b, prm):
    """A ladder candidate whose reasons are ALL G6 footprint reasons and that stands on its footprint (footprint_support)
    -> a promoted COPY (corrected, no reasons, `g6_relative` evidence); anything else -> None. Never mutates `rec`."""
    if rec is None or mesh is None or rec.get("status") != "kept":
        return None
    rs = rec.get("reasons") or []
    if not rs or not all(str(r).startswith("G6 footprint") for r in rs):
        return None
    ok, ev = footprint_support(mesh[0], mesh[1], b, prm)
    if not ok:
        return None
    out = copy.deepcopy(rec)
    out["status"], out["reasons"], out["g6_relative"] = "corrected", [], ev
    return out


# ======================================================================================================================
# global datum checks
# ======================================================================================================================
def datum_checks(rel, cloud, buildings, lane, prm=P):
    """D1 vertical: lidar ground vs released ground near the lane. D2 horizontal: the shift that puts the most building
    points inside the released footprints. Raises ShapeError when either is out of bounds."""
    import shapely
    from . import check as CK
    V, T, phys, fid = rel.collision_soup()
    keep = ~np.isin(fid, list(buildings)) & (phys != "water_surface")
    tris = V[T[keep]]
    nz = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])[:, 2]
    ground = CK.Ground(tris[nz > 0])
    corridor = shapely.LineString(lane[:, :2]).buffer(prm["corridor_m"])
    gi = cloud.in_poly(corridor, CLS_GROUND)
    gi = gi[:: max(1, len(gi) // 200_000)]
    zg, _, _ = ground.floor(cloud.xyz[gi, :2], cloud.xyz[gi, 2])
    ok = np.isfinite(zg)
    d1 = float(np.median(cloud.xyz[gi[ok], 2] - zg[ok])) if ok.any() else float("nan")
    fps = shapely.union_all([b.footprint for b in buildings.values()])
    bi = cloud.in_poly(fps.buffer(3.0), CLS_BUILDING)
    bi = bi[:: max(1, len(bi) // 100_000)]
    best = (-1, 0.0, 0.0)
    pts = cloud.xyz[bi, :2]
    for dx in np.arange(-1.5, 1.51, 0.25):
        for dy in np.arange(-1.5, 1.51, 0.25):
            n = int(shapely.contains_xy(fps, pts[:, 0] + dx, pts[:, 1] + dy).sum())
            if n > best[0] or (n == best[0] and math.hypot(dx, dy) < math.hypot(best[1], best[2])):
                best = (n, float(dx), float(dy))
    n0 = int(shapely.contains_xy(fps, pts[:, 0], pts[:, 1]).sum())
    d2 = math.hypot(best[1], best[2])
    rep = {"D1_ground_offset_m": round(d1, 3), "D1_samples": int(ok.sum()),
           "D2_best_shift_m": [best[1], best[2]], "D2_inside_frac_at_best": round(best[0] / max(len(pts), 1), 4),
           "D2_inside_frac_at_zero": round(n0 / max(len(pts), 1), 4),
           "pass": bool(abs(d1) <= prm["D1_max_m"] and d2 <= prm["D2_max_m"])}
    if not rep["pass"]:
        raise ShapeError(f"datum check failed: {rep}")
    return rep


# ======================================================================================================================
# visibility from the route
# ======================================================================================================================
def visibility(buildings, lane, step_m=10.0, eye_m=1.5, ncol=720, max_r=600.0):
    """Visible solid angle (sr, summed over route samples every step_m) of each building's released walls, with
    horizon occlusion by every other building (a column raycaster on wall segments: walls stand on the ground)."""
    segs, owner = [], []
    for fid, b in buildings.items():
        w = b.wall_tris
        if not len(w):
            continue
        xy = w[:, :, :2]
        # the plan extent of a vertical triangle is a segment: its two farthest-apart corners
        d01 = np.linalg.norm(xy[:, 0] - xy[:, 1], axis=1)
        d02 = np.linalg.norm(xy[:, 0] - xy[:, 2], axis=1)
        d12 = np.linalg.norm(xy[:, 1] - xy[:, 2], axis=1)
        k = np.argmax(np.stack([d01, d02, d12], 1), axis=1)
        ia = np.array([0, 0, 1])[k]
        ib = np.array([1, 2, 2])[k]
        a, c = xy[np.arange(len(xy)), ia], xy[np.arange(len(xy)), ib]
        m = np.linalg.norm(a - c, axis=1) > 0.05
        segs.append(np.concatenate([a[m], c[m], w[m][:, :, 2].min(1, keepdims=True), w[m][:, :, 2].max(1, keepdims=True)], 1))
        owner += [fid] * int(m.sum())
    S = np.concatenate(segs)
    owner = np.array(owner)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(lane[:, :2], axis=0), axis=1))])
    samples = np.interp(np.arange(0, s[-1], step_m), s, np.arange(len(s)))
    score = {fid: 0.0 for fid in buildings}
    dth = 2 * math.pi / ncol
    for fi in samples:
        i = int(fi)
        f = fi - i
        p = lane[i] * (1 - f) + lane[min(i + 1, len(lane) - 1)] * f
        eye = p + np.array([0, 0, eye_m])
        A, B = S[:, 0:2] - eye[:2], S[:, 2:4] - eye[:2]
        near = (np.linalg.norm(A, axis=1) < max_r) | (np.linalg.norm(B, axis=1) < max_r)
        A, B, Z0, Z1, own = A[near], B[near], S[near, 4], S[near, 5], owner[near]
        ta, tb = np.arctan2(A[:, 1], A[:, 0]), np.arctan2(B[:, 1], B[:, 0])
        span = (tb - ta + math.pi) % (2 * math.pi) - math.pi
        lo = np.where(span >= 0, ta, tb)
        c0 = np.ceil((lo + math.pi) / dth - 0.5).astype(np.int64)
        nc = np.floor(np.abs(span) / dth).astype(np.int64) + 1
        si = np.repeat(np.arange(len(A)), nc)
        col = (np.repeat(c0, nc) + (np.arange(nc.sum()) - np.repeat(np.cumsum(nc) - nc, nc))) % ncol
        th = (col + 0.5) * dth - math.pi
        d = np.stack([np.cos(th), np.sin(th)], 1)
        a, e = A[si], B[si] - A[si]
        den = d[:, 0] * e[:, 1] - d[:, 1] * e[:, 0]
        ok = np.abs(den) > 1e-12
        t = np.where(ok, (a[:, 0] * e[:, 1] - a[:, 1] * e[:, 0]) / np.where(ok, den, 1), -1)
        u = np.where(ok, (a[:, 0] * d[:, 1] - a[:, 1] * d[:, 0]) / np.where(ok, den, 1), -1)
        hit = ok & (t > 0.5) & (u >= -1e-9) & (u <= 1 + 1e-9)
        si, col, r = si[hit], col[hit], t[hit]
        top = np.arctan2(Z1[si] - eye[2], r)
        bot = np.arctan2(Z0[si] - eye[2], r)
        order = np.lexsort((r, col))
        si, col, top, bot = si[order], col[order], top[order], bot[order]
        first = np.r_[True, col[1:] != col[:-1]]
        grp = np.cumsum(first) - 1
        # running max of the closer tops within each column (exclusive)
        run = top.copy()
        starts = np.nonzero(first)[0]
        horizon = np.full(len(top), -math.pi / 2)
        for g0, g1 in zip(starts, np.r_[starts[1:], len(top)]):
            cm = np.maximum.accumulate(run[g0:g1])
            horizon[g0 + 1:g1] = cm[:-1]
        vis = np.maximum(0.0, top - np.maximum(bot, horizon)) * dth
        for fid, v in zip(own[si], vis):
            score[fid] += float(v)
    return {k: round(v, 5) for k, v in score.items()}


# ======================================================================================================================
# result file and the adapter wrapper
# ======================================================================================================================
def write_shapes(path, rel, meshes, records, meta, version=VERSION):
    doc = {"kind": KIND, "version": version, "frame": rel.frame_digest, "release": rel.dir.name, **meta,
           "buildings": {}}
    for fid in sorted(records):
        r = dict(records[fid])
        if r.get("status") == "corrected":
            V, T = meshes[fid]
            r["mesh"] = {"V": [[round(float(c), 4) for c in v] for v in V], "T": T.tolist()}
        doc["buildings"][fid] = r
    raw = (json.dumps(doc, separators=(",", ":"), sort_keys=True) + "\n").encode()
    Path(path).write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def _mesh_arrays(m):
    """-> (V float (n,3), T int (m,3)) of a file mesh record, or ShapeError. Bounded sizes, real JSON numbers (no
    booleans or strings), indices that are integers (a float would be truncated silently). Ranges: mesh_closed."""
    V, T = (m.get("V"), m.get("T")) if isinstance(m, dict) else (None, None)
    if not (isinstance(V, list) and isinstance(T, list) and 0 < len(V) <= MAX_VERTS and 0 < len(T) <= MAX_TRIS):
        raise ShapeError(f"mesh needs 1..{MAX_VERTS} vertices and 1..{MAX_TRIS} triangles")
    if not all(isinstance(v, list) and len(v) == 3 and all(type(c) in (int, float) and abs(c) <= MAX_COORD_M
                                                           for c in v) for v in V):       # NaN fails the <=
        raise ShapeError(f"vertices must be finite [x, y, z] within {MAX_COORD_M:g} m")
    if not all(isinstance(t, list) and len(t) == 3 and all(type(i) is int and 0 <= i < len(V) for i in t) for t in T):
        raise ShapeError("triangles must be three vertex indices in range")
    return np.asarray(V, np.float64), np.asarray(T, np.int64)


def building_identity(rel):
    """{feature_id: (external_keys, observations)} of the released buildings, as the release stores them: lists of
    [source, key] string pairs and of observation id strings, in the release's own order (primary first)."""
    return {f["feature_id"]: ([list(e) for e in f["external_keys"]], list(f["observations"]))
            for f in rel.features()["features"] if f["class"] == "building"}


def _identity_ok(keys, obs):
    return (isinstance(keys, list) and keys and all(isinstance(e, list) and len(e) == 2 and all(type(x) is str for x in e)
                                                    for e in keys)
            and isinstance(obs, list) and obs and all(type(o) is str for o in obs))


def load_shapes_doc(path, rel, sha256=None, strict=False, report=None):
    """-> (doc, {feature_id: (V, T, physics)}): the parsed file (read ONCE, the same bytes are sha-checked, validated and
    returned) and its corrected buildings. Fails closed (whole file): wrong kind, another frame, a sha mismatch, a feature
    the release lacks or that is not a building, an oversized or malformed file or mesh, an open / inverted mesh, a shell
    reaching more than FOOTPRINT_MARGIN_M outside its released building, and (ACC-8) a shell not bound to the released
    building: lidar-shapes@5 records must carry `external_keys` and `observations` EXACTLY equal (strings, order) to the
    release's feature of that id; a legacy @1-@3 file (no such fields) is accepted only when its header `release` equals
    the consumed release (`rel.dir.name`). This binding is not optional. `strict` additionally refuses every
    legacy version. `report` (dict) receives the binding summary."""
    from . import spec as S              # lazy: this file also runs as a script
    try:
        raw = S.read_bytes(path)
        if sha256 is not None and hashlib.sha256(raw).hexdigest() != sha256:
            raise ShapeError(f"{path}: sha256 mismatch")
        doc = S.parse(raw, Path(path).name, no_duplicates=True)     # ACC-8: a duplicate building id rejects the file
    except S.SpecError as e:
        raise ShapeError(str(e)) from None
    if not isinstance(doc, dict) or not isinstance(doc.get("buildings"), dict):
        raise ShapeError(f"{path}: no building table")
    if doc.get("kind") != KIND:
        raise ShapeError(f"{path}: kind {doc.get('kind')!r} is not {KIND}")
    if doc.get("frame") != rel.frame_digest:
        raise ShapeError(f"{path}: frame differs from the release frame")
    ver = doc.get("version")
    if ver not in SHAPE_VERSIONS:            # ACC-3: an unknown writer version is not read (fail closed)
        raise ShapeError(f"{path}: version {ver!r} is not one of {SHAPE_VERSIONS}")
    bound = ver == VERSION_BOUND
    if not bound:
        if strict:
            raise ShapeError(f"{path}: {ver} is not bound to building observations; {VERSION_BOUND} is required")
        if doc.get("release") != rel.dir.name:       # ACC-8: a legacy file is valid only on the release it was produced on
            raise ShapeError(f"{path}: {ver} file was produced on release {doc.get('release')!r}, not the consumed release "
                             f"{rel.dir.name!r}; re-run the producer on this release (writes {VERSION_BOUND})")
    blds = {f["feature_id"] for f in rel.features()["features"] if f["class"] == "building"}
    ident = building_identity(rel) if bound else {}
    stale = []
    if bound:                                # the identity pass runs over the WHOLE file first, so every stale id is listed
        for k, r in sorted(doc["buildings"].items()):
            if not isinstance(r, dict) or r.get("status") != "corrected":
                continue
            if k not in ident:
                raise ShapeError(f"{path}: {k} is not a building of this release")
            keys, obs = r.get("external_keys"), r.get("observations")
            if not _identity_ok(keys, obs):
                raise ShapeError(f"{path}: {k}: a {VERSION_BOUND} shell needs external_keys ([[source, key], ...]) and "
                                 f"observations ([id, ...]) of strings")
            if (keys, obs) != ident[k]:
                stale.append(k)
        if stale:
            raise ShapeError(f"{path}: {len(stale)} shell(s) were measured on another observation than the released "
                             f"building (stale file, reused id, split or merge): {', '.join(stale[:50])}"
                             + (" ..." if len(stale) > 50 else ""))
    V0, T0, phys, fid = rel.collision_soup()
    out = {}
    for k, r in sorted(doc["buildings"].items()):
        if not isinstance(r, dict):
            raise ShapeError(f"{path}: {k} is not a record")
        if r.get("status") != "corrected":
            continue
        if "rung" in r and (ver not in (VERSION_LADDER, VERSION_BOUND) or r["rung"] not in RUNGS):
            raise ShapeError(f"{path}: {k}: rung {r['rung']!r} is not valid here (version {ver})")
        if ver == VERSION_LADDER and r.get("rung") not in RUNGS:
            raise ShapeError(f"{path}: {k}: a {VERSION_LADDER} shell needs rung in {RUNGS}")
        if k not in blds:
            raise ShapeError(f"{path}: {k} is not a building of this release")
        try:
            V, T = _mesh_arrays(r.get("mesh"))
        except ShapeError as e:
            raise ShapeError(f"{path}: {k}: {e}") from None
        closed, probs = mesh_closed(V, T)
        if not closed:
            raise ShapeError(f"{path}: {k} mesh not closed: {probs}")
        own = V0[T0[fid == k]].reshape(-1, 3)
        if not len(own):
            raise ShapeError(f"{path}: {k} has no released collision to correct")
        out_by = max(float((own[:, :2].min(axis=0) - V[:, :2].min(axis=0)).max()),
                     float((V[:, :2].max(axis=0) - own[:, :2].max(axis=0)).max()))
        if out_by > FOOTPRINT_MARGIN_M:
            raise ShapeError(f"{path}: {k} reaches {out_by:.1f} m outside its released building "
                             f"(limit {FOOTPRINT_MARGIN_M:g} m)")
        ph = phys[fid == k]
        out[k] = (V, T, str(ph[0]) if len(ph) else "building")
    if report is not None:
        report.update({"version": ver, "bound": len(out) if bound else 0,
                       "legacy_by_release": 0 if bound else len(out)})
    if not bound and out:
        print(f"WARNING lidar_shapes: {path}: {len(out)} shell(s) of {ver} carry no per-building identity (accepted only "
              f"because the file was produced on this very release); regenerate as {VERSION_BOUND}", file=sys.stderr)
    return doc, out


def load_shapes(path, rel, sha256=None, strict=False, report=None):
    """-> {feature_id: (V, T, physics)} of the corrected buildings; see `load_shapes_doc`."""
    return load_shapes_doc(path, rel, sha256, strict, report)[1]


class ShapedRelease:
    """A `release.Release` whose listed buildings are replaced by their corrected shells: visual_meshes() yields the
    shell in place of the released building primitives; collision_soup() drops the released building triangles
    and appends the shell with the building's own physics material. Everything else is delegated unchanged."""

    def __init__(self, rel, shapes):
        self._rel, self.shapes = rel, shapes

    def __getattr__(self, k):
        return getattr(self._rel, k)

    def visual_meshes(self, skip_feature_ids=()):
        done = set()
        for vm in self._rel.visual_meshes(skip_feature_ids):
            fid = vm["feature_id"]
            if vm["class"] == "building" and fid in self.shapes:
                if fid in done:
                    continue
                done.add(fid)
                V, T, _ = self.shapes[fid]
                yield dict(vm, P=V, T=T, N=None)
            else:
                yield vm

    def collision_soup(self):
        V, T, phys, fid = self._rel.collision_soup()
        if not self.shapes:
            return V, T, phys, fid
        keep = ~np.isin(fid, list(self.shapes))
        Vs, Ts, Ps, Fs = [V], [T[keep]], [phys[keep]], [fid[keep]]
        off = len(V)
        for k in sorted(self.shapes):
            Vk, Tk, ph = self.shapes[k]
            Vs.append(Vk)
            Ts.append(Tk + off)
            Ps.append(np.full(len(Tk), ph, dtype=phys.dtype if phys.dtype.kind == "U" and len(ph) <= phys.dtype.itemsize // 4 else object))
            Fs.append(np.full(len(Tk), k, dtype=object))
            off += len(Vk)
        return (np.concatenate(Vs), np.concatenate(Ts), np.concatenate([p.astype(object) for p in Ps]),
                np.concatenate([f.astype(object) for f in Fs]))


def apply(rel, path, sha256=None, strict=False):
    """The one integration call for build.py, pavilion.py, roof_elements.py: -> a ShapedRelease (or `rel` itself when
    path is None). The observation binding of `load_shapes_doc` is always on; `strict` also refuses legacy versions."""
    if path is None:
        return rel
    rep = {}
    sr = ShapedRelease(rel, load_shapes(path, rel, sha256, strict, rep))
    sr.binding = rep
    return sr


# ======================================================================================================================
# producer
# ======================================================================================================================
def wall_planes(V, T, min_len=1.0):
    """Number of facade wall units of a shell: `facade.wall_segments` of its vertical triangles at least min_len long
    (the generator lays out windows per segment, so this is what a staircase multiplies)."""
    from . import facade as FA
    tri = V[T]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
    return sum(1 for q in FA.wall_segments(tri[np.abs(n[:, 2]) < 0.01]) if q.length >= min_len)


def shape_gates(rec, mesh, rec_s, mesh_s, expected=None):
    """DEMO-14b A1/A2 (handoffs/DEMO-14b-1.md) of a regularised fit against the staircase fit of the same building.
    -> list of failure reasons (empty: pass)."""
    out = []
    n_r = wall_planes(*mesh)
    n_s = wall_planes(*mesh_s) if mesh_s is not None else None
    rec["wall_planes"] = {"regularised": n_r, "staircase": n_s, "expected": expected}
    if expected is not None:
        if not (0.5 * expected <= n_r <= 1.5 * expected + 4):
            out.append(f"A1 wall planes {n_r} outside [{0.5 * expected:g}, {1.5 * expected + 4:g}] (expected {expected})")
    elif n_s is not None and n_r > n_s:
        out.append(f"A1 wall planes {n_r} > staircase {n_s}")
    m_r = (rec.get("error_after") or {}).get("mae_m")
    m_s = (rec_s.get("error_after") or {}).get("mae_m")
    rec["staircase_mae_m"] = m_s
    if m_r is not None and m_s is not None and m_r > max(1.2 * m_s, m_s + 0.15):
        out.append(f"A2 shape error {m_r} > staircase {m_s} (+20 % / +0.15 m)")
    return out


def ladder_select(rec, mesh, rec_s, mesh_s, extra=None):
    """ACC-2/ACC-3: the ONE shape decision of a ladder run, the same acceptance for every rung in the registered order.
    rec/mesh: the regularised rung after G-gates and A1/A2; rec_s/mesh_s: the unregularised rung of the same roof model,
    assessed by the same gates. `extra(rec, mesh) -> [reasons]`: the checks that need the mesh (triangle cap, G7 lane
    clearance); a rung that has a reason is refused. -> (record, mesh).
    Rung 1 regularised (status corrected and no extra reason) -> as is. Rung 2 unregularised, only if its own G1-G8 status is
    corrected and it has no extra reason. Rung 3: the box (rung-1 record, kept), with the rung-2 refusals appended."""
    def extras(r, m):
        return list(extra(r, m)) if (extra is not None and m is not None) else []
    if rec["status"] == "corrected":
        bad = extras(rec, mesh)
        if not bad:
            rec["rung"] = "regularised"
            return rec, mesh
        rec["status"] = "kept"
        rec["reasons"] = rec.get("reasons", []) + bad
    bad_s = extras(rec_s, mesh_s) if (rec_s is not None and rec_s["status"] == "corrected") else []
    if rec_s is not None and mesh_s is not None and rec_s["status"] == "corrected" and not bad_s:
        out = dict(rec_s)
        out["rung"] = "unregularised"
        out["ladder"] = {"regularised_reasons": list(rec.get("reasons", [])),
                         "regularised_mae_m": (rec.get("error_after") or {}).get("mae_m"),
                         "wall_planes": rec.get("wall_planes")}
        return out, mesh_s
    rec["rung"] = "box"
    if rec_s is not None:
        rec["ladder"] = {"unregularised_reasons": list(rec_s.get("reasons", [])) + bad_s}
    return rec, None


def _staircase_params(prm):
    """The unregularised fit's parameters. Default runs: DEMO-14b behaviour, unchanged (P_STAIRCASE for the terrace model).
    Ladder runs (ACC-3): the caller's thresholds are kept in both models; only grid / thin / simplify / regularise differ."""
    if not prm.get("ladder"):
        return P_STAIRCASE if prm.get("roof") != "planes" else dict(prm, thin_m=0.0, regularise=False)
    if prm.get("roof") != "planes":
        return dict(prm, **{k: P_STAIRCASE[k] for k in ("grid", "thin_m", "simplify_m", "regularise")})
    return dict(prm, thin_m=0.0, regularise=False)


def produce(rel, cloud, lane, out_dir, built_years=None, log=print, prm=P, source=None, expected_walls=None):
    import shapely
    from . import check as CK
    if prm.get("g6_rel") and not (prm.get("ladder") and prm.get("regularise") and prm.get("bind")):
        raise ShapeError("g6_rel (G6-1) re-judges the ladder rungs: it needs the ladder, the regularised fit and binding (bind)")
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    allb = released_buildings(rel)
    ls = shapely.LineString(lane[:, :2])
    near = {k: b for k, b in allb.items() if b.footprint.distance(ls) <= prm["corridor_m"]}
    log(f"{len(near)} buildings within {prm['corridor_m']} m of the lane (of {len(allb)})")
    datum = datum_checks(rel, cloud, near, lane, prm)
    log(f"datum: {datum}")
    cap = capture_dates(cloud.t[cloud.cls == CLS_BUILDING[0]] if cloud.bmask is None else cloud.t[cloud.bmask])
    vis = visibility(allb, lane)
    recs, meshes = {}, {}
    trials = []                                                   # G6-1 promotions, decided after every default shipment
    lane_ctx = []

    def g7_hits(k, Vk, Tk):                                       # G7: one definition, built once and only when needed
        if not lane_ctx:
            V, T, phys, fid = rel.collision_soup()
            keep = ~np.isin(fid, list(allb)) & (phys != "water_surface")
            tris = V[T[keep]]
            nz = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])[:, 2]
            lane_ctx.append((CK.Ground(tris[nz > 0]),
                             {"lane": lane, "s": np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(lane[:, :2], axis=0), axis=1))])}))
        ground, route = lane_ctx[0]
        return CK.route_obstruction(Vk[Tk], np.full(len(Tk), k, dtype=object), ground, route)

    def make_extra(k):
        def extra(r, m):                                          # ACC-3: triangle cap per shell, then G7 on this candidate
            out = []
            if len(m[1]) > prm["cap_tris_shell"]:
                out.append(f"C7 shell triangles {len(m[1])} > cap {prm['cap_tris_shell']}")
            ob = g7_hits(k, *m)
            r["lane_clearance"] = {"candidates": ob.get("candidates", 0), "hits": len(ob["hits"])}
            if not ob["pass"] or ob["hits"]:
                out.append(f"G7 lane: {len(ob['hits'])} hits")
            return out
        return extra

    for fid, b in near.items():
        others = shapely.union_all([o.footprint for k, o in allb.items() if k != fid and
                                    o.footprint.distance(b.footprint) < prm["ring_hi_m"] + 1])
        rec, mesh = assess(b, cloud, others, prm, (built_years or {}).get(fid), cap)
        mesh_r = mesh                                           # G6-1: the regularised rung's mesh as assessed
        if prm.get("regularise") and mesh is not None:          # DEMO-14b A1/A2 against the staircase fit
            # A1/A2 compare like with like: the same roof model without outline regularisation (LIDAR-1: a plane
            # shell against a flat staircase counted roof steps as ribs; handoffs/LIDAR-1-final.md)
            stair = _staircase_params(prm)
            rec_s, mesh_s = assess(b, cloud, others, stair, (built_years or {}).get(fid), cap)
            if prm.get("ladder") and prm.get("roof") == "planes" and mesh_s is not None and \
                    (rec_s.get("roof_choice") or {}).get("model") != (rec.get("roof_choice") or {}).get("model"):
                # ACC-3: A1/A2 only compare the same roof model; refit the staircase with the regularised fit's model
                rec_s, mesh_s = assess(b, cloud, others, dict(stair, roof_force=rec["roof_choice"]["model"]),
                                       (built_years or {}).get(fid), cap)
                if (rec_s.get("roof_choice") or {}).get("model") != rec["roof_choice"]["model"]:
                    rec_s["status"] = "kept"
                    rec_s["reasons"] = rec_s.get("reasons", []) + ["roof model of the staircase differs from the regularised fit"]
            snap = (copy.deepcopy(rec), copy.deepcopy(rec_s)) if prm.get("g6_rel") else None      # G6-1: before any gate
            bad = shape_gates(rec, mesh, rec_s, mesh_s, (expected_walls or {}).get(fid))
            if bad and rec["status"] == "corrected":
                rec["status"] = "kept"
            rec["reasons"] = rec.get("reasons", []) + bad
            if prm.get("ladder"):
                rec, mesh = ladder_select(rec, mesh, rec_s, mesh_s, make_extra(fid))
            if snap is not None and rec["status"] != "corrected":
                # G6-1: the default decision was the box. Re-judge the rungs refused ONLY by G6; the same downstream gates
                # (A1/A2, triangle cap, G7) run on the promoted copies; unless a shell results the default stands untouched.
                p1, p2 = _g6_promote(snap[0], mesh_r, b, prm), _g6_promote(snap[1], mesh_s, b, prm)
                if p1 is not None or p2 is not None:
                    r1, r2 = p1 or snap[0], p2 or snap[1]
                    bad2 = shape_gates(r1, mesh_r, r2, mesh_s, (expected_walls or {}).get(fid))
                    if bad2 and r1["status"] == "corrected":
                        r1["status"] = "kept"
                    r1["reasons"] = r1.get("reasons", []) + bad2
                    r3, m3 = ladder_select(r1, mesh_r, r2, mesh_s, make_extra(fid))
                    if r3["status"] == "corrected":
                        trials.append((fid, b, r3, m3))             # a TRIAL: committed after the default caps, below
        elif prm.get("ladder"):
            if rec["status"] == "corrected":
                rec, mesh = ladder_select(rec, mesh, None, None, make_extra(fid))
            else:
                rec["rung"] = "box"
        rec["visibility_sr"] = vis.get(fid, 0.0)
        rec["distance_m"] = round(float(b.footprint.distance(ls)), 1)
        recs[fid] = rec
        if mesh is not None:
            meshes[fid] = mesh
        log(f"{fid} {rec['status']:9s} vis {rec['visibility_sr']:.4f} {rec.get('error_before')} -> {rec.get('error_after')} {rec.get('reasons')}")
    cap_dropped = []
    if prm.get("ladder"):                                         # ACC-3 aggregate cap: the largest shells revert to the box
        total = sum(len(meshes[k][1]) for k in meshes if recs[k]["status"] == "corrected")
        for k in sorted((k for k in meshes if recs[k]["status"] == "corrected"), key=lambda k: (-len(meshes[k][1]), k)):
            if total <= prm["cap_tris_total"]:
                break
            total -= len(meshes[k][1])
            cap_dropped.append(k)
            recs[k].update(status="kept", rung="box")
            recs[k]["reasons"] = recs[k].get("reasons", []) + [f"C7 aggregate cap {prm['cap_tris_total']} triangles"]
            del meshes[k]
    # G7 lane: corrected triangles must stay out of the lane envelope (same check as the build)
    for k in [k for k, r in recs.items() if r["status"] == "corrected"]:
        Vk, Tk = meshes[k]
        ob = g7_hits(k, Vk, Tk)
        recs[k]["lane_clearance"] = {"candidates": ob.get("candidates", 0), "hits": len(ob["hits"])}
        if not ob["pass"] or ob["hits"]:
            recs[k]["status"] = "kept"
            recs[k]["reasons"].append(f"G7 lane: {len(ob['hits'])} hits")
    if trials:                                        # G6-1: only the headroom left by the default shipments; nothing default moves
        total = sum(len(meshes[k][1]) for k in meshes if recs[k]["status"] == "corrected")
        for fid, b, r3, m3 in sorted(trials, key=lambda t: t[0]):
            if total + len(m3[1]) > prm["cap_tris_total"]:
                continue                                  # the original G6 refusal record stands, exactly as without the flag
            # G7 and the per-shell cap were already judged on this very mesh by make_extra inside ladder_select
            r3["visibility_sr"] = vis.get(fid, 0.0)
            r3["distance_m"] = round(float(b.footprint.distance(ls)), 1)
            recs[fid], meshes[fid] = r3, m3
            total += len(m3[1])
    rank = sorted(recs, key=lambda k: -recs[k]["visibility_sr"])
    for i, k in enumerate(rank):
        recs[k]["visibility_rank"] = i + 1
    meta = {"source": source or {}, "capture": {"first": cap[0], "last": cap[1],
                                               "basis": "LAS adjusted standard GPS time of building-class points (DEDUCED)"
                                                        if cloud.selection is None else
                                                        "LAS adjusted standard GPS time of the selected building points (DEDUCED)"},
            "split": cloud.split, "params": prm, "datum": datum,
            **({"building_points": cloud.selection} if cloud.selection is not None else {}),
            "labels": {"heights": "OBSERVED (lidar cell medians)", "shape": "INFERRED (flat terraces, vertical steps)",
                       "footprint": "as released", "overhang/arcade/protrusion": "measured only, not built",
                       **({"shape": "INFERRED (planar roof faces or flat terraces, vertical steps)",
                           "roof_detail": "measured only, not built (roof objects, parapets)"}
                          if prm.get("roof") == "planes" else {})},
            "summary": {"buildings": len(recs), "corrected": len([k for k in recs if recs[k]["status"] == "corrected"]),
                        "kept": len([k for k in recs if recs[k]["status"] != "corrected"])},
            **({"cap_dropped": cap_dropped} if prm.get("ladder") else {})}
    if prm.get("bind"):                               # ACC-8: bind every shell to the observation it was measured on
        ident = building_identity(rel)
        for k, r in recs.items():
            if r.get("status") == "corrected":
                r["external_keys"], r["observations"] = ident[k]
    sha = write_shapes(out_dir / "building_shapes.json", rel, meshes, recs, meta,
                       VERSION_BOUND if prm.get("bind") else VERSION_LADDER if prm.get("ladder") else VERSION)
    (out_dir / "building_shapes.json.sha256").write_text(sha + "\n")
    return recs, meshes, meta, sha


# ======================================================================================================================
# before/after renders (diagnostic; PIL only)
# ======================================================================================================================
def _look(eye, target, fov_deg, W, H):
    f = np.asarray(target, float) - eye
    f /= np.linalg.norm(f)
    r = np.cross(f, [0, 0, 1.0])
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    foc = (H / 2) / math.tan(math.radians(fov_deg) / 2)

    def proj(X):
        d = np.asarray(X, float) - eye
        x, y, z = d @ r, d @ u, d @ f
        return np.stack([W / 2 + foc * x / np.maximum(z, 1e-6), H / 2 - foc * y / np.maximum(z, 1e-6), z], -1)
    return proj, (r, u, f)


def rasterize(tris, colours, proj, W, H, near=0.5, light=(0.4, -0.6, 0.7)):
    """Z-buffered flat-shaded triangles -> (rgb uint8 (H, W, 3), depth (H, W))."""
    img = np.full((H, W, 3), (196, 214, 230), np.float64)            # sky
    zb = np.full((H, W), np.inf)
    L = np.asarray(light, float) / np.linalg.norm(light)
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
    shade = 0.45 + 0.55 * np.abs(n @ L)
    S = proj(tris.reshape(-1, 3)).reshape(-1, 3, 3)
    for k in range(len(tris)):
        s = S[k]
        if (s[:, 2] < near).any():
            continue                                                   # behind or crossing the near plane: skipped
        x0, x1 = int(max(0, np.floor(s[:, 0].min()))), int(min(W - 1, np.ceil(s[:, 0].max())))
        y0, y1 = int(max(0, np.floor(s[:, 1].min()))), int(min(H - 1, np.ceil(s[:, 1].max())))
        if x0 > x1 or y0 > y1:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        (ax, ay, az), (bx, by, bz), (cx, cy, cz) = s
        den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(den) < 1e-12:
            continue
        w0 = ((by - cy) * (gx - cx) + (cx - bx) * (gy - cy)) / den
        w1 = ((cy - ay) * (gx - cx) + (ax - cx) * (gy - cy)) / den
        w2 = 1 - w0 - w1
        m = (w0 >= 0) & (w1 >= 0) & (w2 >= 0)
        if not m.any():
            continue
        z = 1.0 / (w0 / az + w1 / bz + w2 / cz)
        sub = zb[y0:y1 + 1, x0:x1 + 1]
        m &= z < sub
        sub[m] = z[m]
        img[y0:y1 + 1, x0:x1 + 1][m] = np.asarray(colours[k], float) * shade[k]
    return img, zb


def draw_points(img, zb, pts, proj, colours, tol=0.6, size=1):
    S = proj(pts)
    H, W = zb.shape
    x, y, z = S[:, 0].astype(int), S[:, 1].astype(int), S[:, 2]
    ok = (z > 0.5) & (x >= size) & (y >= size) & (x < W - size) & (y < H - size)
    ok[ok] &= z[ok] <= zb[y[ok], x[ok]] * (1 + 0.01) + tol
    for dx in range(-size + 1, size):
        for dy in range(-size + 1, size):
            img[y[ok] + dy, x[ok] + dx] = colours[ok]
    return img


def height_ramp(z, lo, hi):
    t = np.clip((np.asarray(z) - lo) / max(hi - lo, 1e-6), 0, 1)[:, None]
    a, b, c = np.array([30, 60, 200.0]), np.array([240, 220, 40.0]), np.array([220, 30, 30.0])
    return np.where(t < 0.5, a + (b - a) * t * 2, b + (c - b) * (t - 0.5) * 2)


def render_pair(path, scene_tris, scene_col, focus_before, focus_after, pts, eye, target, title, W=760, H=560,
                fov=70.0):
    """One PNG: released (left) and corrected (right) focus building in the same scene and camera, the lidar points
    of the focus building drawn on both (colour = height)."""
    from PIL import Image, ImageDraw
    proj, _ = _look(np.asarray(eye, float), target, fov, W, H)
    panels = []
    zlo, zhi = (float(np.percentile(pts[:, 2], 1)), float(np.percentile(pts[:, 2], 99.5))) if len(pts) else (0, 1)
    pc = height_ramp(pts[:, 2], zlo, zhi) if len(pts) else np.zeros((0, 3))
    for lab, (fv, col) in (("released", focus_before), ("lidar-corrected" if focus_after is not None else
                                                          "kept as released", focus_after or focus_before)):
        tris = np.concatenate([scene_tris, fv]) if len(scene_tris) else fv
        cols = np.concatenate([scene_col, np.tile(col, (len(fv), 1))]) if len(scene_tris) else np.tile(col, (len(fv), 1))
        img, zb = rasterize(tris, cols, proj, W, H)
        img = draw_points(img, zb, pts, proj, pc)
        im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, W, 18], fill=(0, 0, 0))
        d.text((4, 3), f"{lab}: {title}", fill=(255, 255, 255))
        panels.append(im)
    out = Image.new("RGB", (2 * W + 6, H), (0, 0, 0))
    out.paste(panels[0], (0, 0))
    out.paste(panels[1], (W + 6, 0))
    out.save(path)


def render_all(rel, cloud, lane, shapes_path, out_dir, fids, log=print):
    import shapely
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    doc, _ = load_shapes_doc(shapes_path, rel)     # ACC-8: the consumer's validation and binding, bytes read once
    allb = released_buildings(rel)
    V, T, phys, fid = rel.collision_soup()
    keep = ~np.isin(fid, list(allb)) & (phys != "water_surface")
    gt = V[T[keep]]
    gn = np.cross(gt[:, 1] - gt[:, 0], gt[:, 2] - gt[:, 0])[:, 2]
    gt = gt[gn > 0]
    ls = shapely.LineString(lane[:, :2])
    made = []
    for k in fids:
        b = allb[k]
        r = doc["buildings"][k]
        c = np.array(b.footprint.centroid.coords[0])
        p = np.array(shapely.ops.nearest_points(ls, b.footprint)[0].coords[0]) if hasattr(shapely, "ops") else None
        if p is None:
            import shapely.ops as so
            p = np.array(so.nearest_points(ls, b.footprint)[0].coords[0])
        zl = float(lane[np.argmin(np.linalg.norm(lane[:, :2] - p, axis=1)), 2])
        aft = None
        if r.get("status") == "corrected":
            Vc, Tc = np.asarray(r["mesh"]["V"]), np.asarray(r["mesh"]["T"])
            aft = (Vc[Tc], (90, 200, 190))
        bef = (b.P[b.T], (235, 150, 70))
        pin = cloud.in_poly(b.footprint.buffer(4.0), CLS_BUILDING)
        pts = cloud.xyz[pin]
        top = max(b.top, float(pts[:, 2].max()) if len(pts) else b.top)
        size = max(math.sqrt(b.area), 10.0)
        views = []
        # street: a driver's eye (1.7 m) on the lane sample whose distance to the footprint is closest to 50 m
        dl = shapely.distance(b.footprint, shapely.points(lane[:, :2]))
        li = int(np.argmin(np.abs(dl - 50.0)))
        eye_s = lane[li] + np.array([0, 0, 1.7])
        d = c - p
        dist = max(np.linalg.norm(d), 1e-3)
        dh = float(np.linalg.norm(c - eye_s[:2]))
        views.append(("street", eye_s, np.array([*c, eye_s[2] + min(top - eye_s[2], 1.2 * dh) * 0.5])))
        # aerial oblique from the lane side
        R = 1.6 * size + 0.6 * (top - b.base) + 30
        eye_a = np.array([*(c - d / dist * R * 0.8), top + R * 0.7])
        views.append(("aerial", eye_a, np.array([*c, b.base + 0.5 * (top - b.base)])))
        for name, eye, tgt in views:
            near = [o for kk, o in allb.items() if kk != k and o.footprint.distance(shapely.Point(*eye[:2])) < 300]
            st = [o.P[o.T] for o in near]
            sc = [np.tile((175, 175, 175), (len(o.T), 1)) for o in near]
            gsel = np.linalg.norm(gt.mean(axis=1)[:, :2] - eye[:2], axis=1) < 250
            st.append(gt[gsel])
            sc.append(np.tile((110, 110, 105), (int(gsel.sum()), 1)))
            e = r.get("error_before") or {}
            e2 = r.get("error_after") or {}
            title = (f"{k[-6:]} {r['status']} MAE {e.get('mae_m')} -> {e2.get('mae_m')} m  vis rank {r.get('visibility_rank')}"
                     f"  ({name})")
            fn = out_dir / f"{k}_{name}.png"
            render_pair(fn, np.concatenate(st), np.concatenate(sc).astype(float), bef, aft, pts, eye, tgt, title)
            made.append(str(fn))
            log(f"rendered {fn.name}")
    return made


# ======================================================================================================================
# CLI
# ======================================================================================================================
def _paths():
    root = Path(__file__).resolve().parents[3]
    for p in (str(root), str(root / "compiler" / "adapters")):
        if p not in sys.path:
            sys.path.insert(0, p)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="lidar_shapes")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("crop")
    c.add_argument("--bbox", type=float, nargs=4, required=True)
    c.add_argument("--out", required=True)
    c.add_argument("--label", default="")
    c.add_argument("laz", nargs="+")
    cp = sub.add_parser("crop-pdal", help="as crop, through the project's PDAL binary (LIDAR-1)")
    cp.add_argument("--bbox", type=float, nargs=4, required=True)
    cp.add_argument("--out", required=True)
    cp.add_argument("--workdir", required=True)
    cp.add_argument("--label", default="")
    cp.add_argument("laz", nargs="+")
    f = sub.add_parser("frame")
    f.add_argument("--release", required=True)
    f.add_argument("--src", required=True)
    f.add_argument("--out", required=True)
    r = sub.add_parser("run")
    r.add_argument("--release", required=True)
    r.add_argument("--points", required=True)
    r.add_argument("--route", required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--source-json", default=None)
    r.add_argument("--expected-walls", default=None, help="JSON {feature_id: hand-counted wall planes} (A1)")
    v = sub.add_parser("render")
    v.add_argument("--release", required=True)
    v.add_argument("--points", required=True)
    v.add_argument("--route", required=True)
    v.add_argument("--shapes", required=True)
    v.add_argument("--out", required=True)
    v.add_argument("fids", nargs="+")
    r.add_argument("--ladder", action="store_true",
                   help="ACC-2: fall back to the unregularised shell when A1/A2 refuse the regularised one; form-aware G3 "
                        "(writes lidar-shapes@3; default off = byte-identical output)")
    r.add_argument("--bind", action="store_true",
                   help="ACC-8: bind every shell to the released building's external keys and observation ids "
                        "(writes lidar-shapes@5; run it on the release that will be consumed; default off)")
    r.add_argument("--g6-rel", action="store_true",
                   help="G6-1: re-judge buildings refused ONLY by the footprint gate G6 with a size-relative tolerance and "
                        "an exact outline-support check (research/places/g6/DESIGN.md); needs --ladder; default off")
    for q in (r, v):                                    # LIDAR-1 options (defaults: DEMO-14b behaviour, unchanged)
        q.add_argument("--roof", choices=("terrace", "planes"), default="terrace",
                       help="planes: sloped roof faces chosen per building on the fit half (DESIGN_LIDAR1.md)")
        q.add_argument("--building-classes", default=None, metavar="C[,C...]",
                       help="clouds without class 6: building points = these classes, last-or-only return, "
                            "min_hag_m above the ground-class surface (rule L1)")
        q.add_argument("--corridor-m", type=float, default=None, help="buildings within this distance of the lane")
    a = ap.parse_args(argv)
    if a.cmd == "run" and a.g6_rel and not (a.ladder and a.bind):
        ap.error("--g6-rel needs --ladder and --bind")
    if a.cmd == "crop":
        print(json.dumps(crop(a.laz, a.bbox, a.out, a.label)))
        return
    _paths()
    if a.cmd == "crop-pdal":
        print(json.dumps(crop_pdal(a.laz, a.bbox, a.out, a.workdir, a.label)))
        return
    from beamng.release import Release
    rel = Release(a.release)
    if a.cmd == "frame":
        print(json.dumps(to_frame(a.src, rel, a.out)))
        return
    cloud = Cloud.load(a.points, rel.frame_digest)
    prm = P_PLANES if a.roof == "planes" else P
    if a.corridor_m is not None:
        prm = dict(prm, corridor_m=a.corridor_m)
    if a.building_classes:
        prm = dict(prm, **{k: v for k, v in PLANE_KEYS.items() if k not in prm and k != "roof"},
                   building_classes=tuple(int(c) for c in a.building_classes.split(",")))
        print(json.dumps({"building_points": cloud.select_building(prm)}))
    if a.cmd == "run" and a.ladder:
        prm = dict(prm, **LADDER_KEYS)
    if a.cmd == "run" and a.bind:
        prm = dict(prm, **BIND_KEYS)
    if a.cmd == "run" and a.g6_rel:
        prm = dict(prm, **G6REL_KEYS)
    lane = np.asarray(json.loads(Path(a.route).read_text())["lane"], np.float64)
    if a.cmd == "render":
        render_all(rel, cloud, lane, a.shapes, a.out, a.fids)
        return
    src = json.loads(Path(a.source_json).read_text()) if a.source_json else {}
    ew = json.loads(Path(a.expected_walls).read_text()) if a.expected_walls else None
    recs, meshes, meta, sha = produce(rel, cloud, lane, a.out, source=src, expected_walls=ew, prm=prm)
    print(json.dumps({"summary": meta["summary"], "sha256": sha, "capture": meta["capture"], "datum": meta["datum"]}))


if __name__ == "__main__":
    if __package__ in (None, ""):
        _paths()
        from beamng import lidar_shapes as _m          # run as a module of the adapter package (relative imports)
        _m.main()
    else:
        main()
