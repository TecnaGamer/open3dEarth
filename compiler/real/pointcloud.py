"""PC-1: OBSERVED bridge-deck heights from airborne point clouds (AHN4 class 26 inside BGT deck polygons).

Ownership (one authority per concern; DEDUCED unless stated):
  * Horizontal deck identity/extent: BGT (relatieveHoogteligging >= 1 pieces) and NWB centrelines. Not changed here.
  * Deck HEIGHT: this module. A robust longitudinal profile z(s, t) = a(s) + b(s) t + c(s) t^2 along an axis (NWB chain
    inside the deck component, else the long axis of its minimum rotated rectangle), a/b/c piecewise linear in station s
    with a curvature penalty on a (vertical-curve smoothness) and slope penalties on b and c, fitted by IRLS with Tukey
    biweight on 1 m (s, t) cell medians of AHN class 26 points. Replaces the scene's plateau/ramp RULE wherever the
    profile is supported by observations; the rule remains the fallback outside that support.
  * Vertical datum: heights stay in the SOURCE datum (NAP, AHN4 native). The NAP -> ellipsoidal transform is owned by
    GEO-1 (compiler/real/geodesy.py); records carry `datum_transform: pending`. No transform is written here.
  * Point extraction: PDAL (BSD-3, external CLI, TOOLS-1 REUSE). Ground filters are NOT used (TOOLS-1: SMRF/PMF/CSF label
    61-82 % of deck points as ground); AHN's own classification selects deck (26), ground (2) and water (9) points.

Property-level evidence of a fitted deck: horizontal = BGT/NWB OBSERVED; height = point cloud OBSERVED (fit; n, rmse,
MAD per deck and per knot); stations inside short data gaps = INFERRED (interpolated); per-end continuity ramps to the
adjoining ground = INFERRED.

Determinism: points are converted to int64 millimetres and sorted before any computation; tiles are trimmed to their
half-open core extents (GeoTiles sub-tiles overlap by 20 m); fitted coefficients are quantized (mm, um/m, 1e-6/m) and all
statistics are computed from the quantized model; JSON is canonical (sorted keys, no whitespace variation).
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
from dataclasses import dataclass, asdict, field
from pathlib import Path

import numpy as np
import shapely
from shapely.geometry import LineString

PC_VERSION = "pointcloud@1"
PDAL_ENV = "O3E_PDAL"
DEFAULT_PDAL = Path("/home/tecnagamer/open3dearth-data/envs/pdal/.pixi/envs/default/bin/pdal")
GEOTILES_BUFFER_M = 20          # LOCAL-MEASURED: sub-tile header extents exceed the nominal 1 x 1.25 km tile by 20 m

# observation codes returned by DeckFit.z_at
NO_DATA, OBSERVED, INFERRED_INTERP, INFERRED_RAMP, OBSERVED_TOP = 0, 1, 2, 3, 4
CODE_NAMES = {NO_DATA: "none", OBSERVED: "OBSERVED (deck class points)", INFERRED_INTERP: "INFERRED(interpolated gap)",
              INFERRED_RAMP: "INFERRED(continuity ramp)",
              OBSERVED_TOP: "OBSERVED (top surface classed ground inside the deck polygon: solid approach ramp)"}
OBSERVED_CODES = (OBSERVED, OBSERVED_TOP)


class PointCloudError(RuntimeError):
    pass


@dataclass(frozen=True)
class FitParams:
    knot_spacing_m: float = 5.0        # profile knot spacing (station)
    cell_m: float = 1.0                # (s, t) reduction cell; one robust median per cell
    lam_curv: float = 1.0              # curvature penalty on a(s), scaled by mean cells per knot
    lam_cross: float = 4.0             # first-difference penalty on b(s), c(s), scaled likewise
    ridge: float = 1e-6                # numerical ridge (keeps unsupported knots solvable; scaled likewise)
    tukey_c: float = 4.685
    scale_floor_m: float = 0.03        # robust scale never below this (AHN4 vertical noise ~ 0.05 m: ESTIMATE)
    max_iter: int = 40
    tol_m: float = 1e-5
    min_cells_per_knot: int = 3        # a knot interval is OBSERVED when it holds this many inlier cells
    max_interp_gap_m: float = 20.0     # longer gaps are not bridged (no height there)
    min_points: int = 50               # fewer deck points -> insufficient evidence
    edge_inset_m: float = 0.3          # deck points are taken from the polygon shrunk by this
    axis_extend_m: float = 60.0
    landing_strip_m: float = 8.0       # ground strip beyond a deck end used for the adjoining elevation
    landing_tol_m: float = 0.25        # |step| <= tol -> continuous landing, no ramp
    landing_max_step_m: float = 1.0    # |step| > this -> elevated end (abutment / quay wall / junction), no ramp
    max_robust_sd_m: float = 0.20      # fit quality gate: robust dispersion of inlier residuals (deck and interval)
    top_surface_classes: tuple = (2,)  # see fit_group: top-surface extension in intervals without deck-class cells
    max_outlier_share: float = 0.5     # fit quality gate: share of deck points rejected
    ramp_grade: float = 0.05           # INFERRED continuity ramp grade (same 5 % as the scene rule)
    min_ramp_len_m: float = 2.0
    slice_edge_tol_m: float = 3.0
    deck_classes: tuple = (26,)
    ground_classes: tuple = (2,)
    water_classes: tuple = (9,)

    def record(self) -> dict:
        d = asdict(self)
        return {k: (list(v) if isinstance(v, tuple) else v) for k, v in sorted(d.items())}


# ---------------------------------------------------------------------------------------------------------------------
# Points
# ---------------------------------------------------------------------------------------------------------------------
@dataclass
class Points:
    """Point set in int64 millimetres of the source CRS/datum, sorted lexicographically by (x, y, z, cls)."""
    x: np.ndarray
    y: np.ndarray
    z: np.ndarray
    cls: np.ndarray

    @staticmethod
    def from_mm(x, y, z, cls) -> "Points":
        x = np.asarray(x, np.int64)
        y = np.asarray(y, np.int64)
        z = np.asarray(z, np.int64)
        cls = np.asarray(cls, np.int64)
        if not (len(x) == len(y) == len(z) == len(cls)):
            raise PointCloudError("ragged point arrays")
        o = np.lexsort((cls, z, y, x))
        return Points(x[o], y[o], z[o], cls[o])

    @staticmethod
    def concat(parts) -> "Points":
        parts = list(parts)
        if not parts:
            return Points.from_mm([], [], [], [])
        return Points.from_mm(*(np.concatenate([getattr(p, k) for p in parts]) for k in ("x", "y", "z", "cls")))

    def __len__(self):
        return int(len(self.x))

    def select(self, m) -> "Points":
        return Points(self.x[m], self.y[m], self.z[m], self.cls[m])

    def of_classes(self, classes) -> "Points":
        return self.select(np.isin(self.cls, np.asarray(classes, np.int64)))

    def xy_m(self):
        return self.x.astype(np.float64) / 1000.0, self.y.astype(np.float64) / 1000.0

    def digest(self) -> str:
        h = hashlib.sha256()
        for a in (self.x, self.y, self.z, self.cls):
            h.update(np.ascontiguousarray(a, dtype="<i8").tobytes())
        return "sha256:" + h.hexdigest()


def pdal_binary() -> Path:
    p = Path(os.environ.get(PDAL_ENV, str(DEFAULT_PDAL)))
    if not p.exists():
        raise PointCloudError(f"PDAL binary not found at {p} (set {PDAL_ENV})")
    return p


def pdal_version(pdal=None) -> str:
    pdal = Path(pdal) if pdal else pdal_binary()
    r = subprocess.run([str(pdal), "--version"], capture_output=True, text=True, env=_pdal_env(), timeout=60)
    for line in r.stdout.splitlines():
        if line.startswith("pdal "):
            return line.strip()
    raise PointCloudError(f"cannot read PDAL version: {r.stdout!r} {r.stderr!r}")


def _pdal_env() -> dict:
    # Never `pixi run` (TOOLS-1: activation forces PROJ_NETWORK=ON). No reprojection is done here anyway.
    return {"PATH": "/usr/bin:/bin", "PROJ_NETWORK": "OFF", "OMP_NUM_THREADS": "4", "LC_ALL": "C",
            "HOME": os.environ.get("HOME", "/tmp")}


def extract_pipeline(src: Path, out: Path, bounds, classes, polygon_wkt=None, offset_mm=(0, 0)) -> dict:
    """PDAL pipeline: one LAS/LAZ -> crop (bounds, optional polygon) -> class filter -> uncompressed LAS 1.2 PDF 0 with
    0.001 m scale, fixed integer offsets and a fixed creation date (so the output bytes are reproducible)."""
    stages = [{"type": "readers.las", "filename": str(src)},
              {"type": "filters.crop", "bounds": f"([{bounds[0]},{bounds[2]}],[{bounds[1]},{bounds[3]}])"}]
    if polygon_wkt:
        stages.append({"type": "filters.crop", "polygon": polygon_wkt})
    stages.append({"type": "filters.range",
                   "limits": ",".join(f"Classification[{c}:{c}]" for c in sorted(set(int(c) for c in classes)))})
    stages.append({"type": "writers.las", "filename": str(out), "minor_version": 2, "dataformat_id": 0,
                   "scale_x": 0.001, "scale_y": 0.001, "scale_z": 0.001,
                   "offset_x": int(offset_mm[0] // 1000), "offset_y": int(offset_mm[1] // 1000), "offset_z": 0,
                   "creation_doy": 1, "creation_year": 2000})
    return {"pipeline": stages}


def run_pdal(pipeline: dict, workdir: Path, pdal=None) -> dict:
    pdal = Path(pdal) if pdal else pdal_binary()
    workdir.mkdir(parents=True, exist_ok=True)
    pj = workdir / ("pipeline-" + hashlib.sha256(_canon(pipeline)).hexdigest()[:16] + ".json")
    pj.write_bytes(_canon(pipeline))
    r = subprocess.run(["nice", "-n", "19", str(pdal), "pipeline", str(pj)], capture_output=True, text=True,
                       env=_pdal_env(), timeout=3600)
    out = Path(pipeline["pipeline"][-1]["filename"])
    # TOOLS-1: PDAL can log an error and still exit 0 with an empty output -> check the file, not only the exit code
    if r.returncode != 0 or not out.exists() or out.stat().st_size <= 227:
        raise PointCloudError(f"PDAL failed (exit {r.returncode}): {r.stderr[-2000:]}")
    return {"pipeline_sha256": hashlib.sha256(_canon(pipeline)).hexdigest(), "stderr_tail": r.stderr[-500:]}


def read_las_mm(path: Path, core=None) -> Points:
    """Uncompressed LAS (written by extract_pipeline: scale 0.001, integer offsets) -> Points in int64 mm.
    core: half-open (x0, y0, x1, y1) in mm; points outside are dropped (removes GeoTiles overlap duplicates)."""
    import laspy
    las = laspy.read(str(path))
    h = las.header
    if any(abs(s - 0.001) > 1e-12 for s in h.scales):
        raise PointCloudError(f"{path}: scale {h.scales} != 0.001")
    off = [int(round(o * 1000)) for o in h.offsets]
    if any(abs(o * 1000 - k) > 1e-6 for o, k in zip(h.offsets, off)):
        raise PointCloudError(f"{path}: non-integer-mm offsets {h.offsets}")
    x = np.asarray(las.X, np.int64) + off[0]
    y = np.asarray(las.Y, np.int64) + off[1]
    z = np.asarray(las.Z, np.int64) + off[2]
    c = np.asarray(las.classification, np.int64)
    if core is not None:
        m = (x >= core[0]) & (x < core[2]) & (y >= core[1]) & (y < core[3])
        x, y, z, c = x[m], y[m], z[m], c[m]
    return Points.from_mm(x, y, z, c)


def geotiles_core_mm(info_min_xy, info_max_xy, buffer_m=GEOTILES_BUFFER_M):
    """Half-open core extent (mm) of a GeoTiles sub-tile from its lasinfo min/max (which include the overlap buffer)."""
    x0 = int(round(info_min_xy[0])) + buffer_m
    y0 = int(round(info_min_xy[1])) + buffer_m
    x1 = int(round(info_max_xy[0] + 0.001)) - buffer_m
    y1 = int(round(info_max_xy[1] + 0.001)) - buffer_m
    return (x0 * 1000, y0 * 1000, x1 * 1000, y1 * 1000)


# ---------------------------------------------------------------------------------------------------------------------
# Deck parts, groups, axes
# ---------------------------------------------------------------------------------------------------------------------
@dataclass
class DeckPart:
    source_id: str          # e.g. nl.bgt.wegdeel
    key: str                # BGT lokaal_id
    level: int              # relatieveHoogteligging (>= 1)
    geom: object            # shapely polygonal, metres
    props: dict = field(default_factory=dict)


@dataclass
class DeckGroup:
    group_id: str
    level: int
    geom: object
    members: list           # [DeckPart]


def group_parts(parts) -> list:
    """Connected components of the union of same-level deck parts (the scene's deck component definition: union of
    level-L pieces). group_id = digest of level + sorted (source_id, key) members (stable across compiles)."""
    out = []
    for L in sorted({p.level for p in parts}):
        lp = sorted((p for p in parts if p.level == L), key=lambda p: (p.source_id, p.key))
        u = shapely.union_all(np.array([p.geom for p in lp], dtype=object))
        for g in shapely.get_parts(u):
            mem = [p for p in lp if p.geom.intersects(g) and shapely.area(shapely.intersection(p.geom, g)) > 1e-6]
            ident = json.dumps([L, [[p.source_id, p.key] for p in mem]], separators=(",", ":"))
            gid = "deckgrp-" + hashlib.sha256(ident.encode()).hexdigest()[:16]
            out.append(DeckGroup(gid, L, g, mem))
    return sorted(out, key=lambda g: g.group_id)


def _orient(line: LineString) -> LineString:
    c = np.asarray(line.coords)
    a, b = np.rint(c[0, :2] * 1000), np.rint(c[-1, :2] * 1000)
    return line if (a[0], a[1]) <= (b[0], b[1]) else LineString(c[::-1])


def _extend(line: LineString, d: float) -> LineString:
    c = np.asarray(line.coords)[:, :2]
    t0 = c[0] - c[1]
    t1 = c[-1] - c[-2]
    t0 /= max(np.hypot(*t0), 1e-12)
    t1 /= max(np.hypot(*t1), 1e-12)
    return LineString(np.vstack([c[0] + d * t0, c, c[-1] + d * t1]))


def axis_for_group(geom, nwb_lines=(), extend_m=60.0, min_frac=0.5):
    """Axis polyline and its source. NWB: longest merged chain of NWB lines inside the deck (buffered 1 m) if it spans at
    least min_frac of the deck's long side; else the long axis of the minimum rotated rectangle (BGT-derived)."""
    rect = shapely.minimum_rotated_rectangle(geom)
    rc = np.asarray(rect.exterior.coords)[:4]
    e0, e1 = rc[1] - rc[0], rc[2] - rc[1]
    long_side = max(np.hypot(*e0), np.hypot(*e1))
    src, line = None, None
    if len(nwb_lines):
        buf = geom.buffer(1.0)
        pieces = []
        for key, ln in nwb_lines:
            g = shapely.intersection(ln, buf)
            for part in shapely.get_parts(g):
                if part.geom_type == "LineString" and part.length > 0.5:
                    pieces.append((key, part))
        if pieces:
            merged = shapely.line_merge(shapely.union_all(np.array([p for _, p in pieces], dtype=object)))
            cand = sorted(shapely.get_parts(merged), key=lambda l: (-round(l.length, 3), l.wkt))
            if cand and cand[0].geom_type == "LineString" and cand[0].length >= min_frac * long_side:
                best = cand[0]
                keys = sorted({k for k, p in pieces if p.distance(best) < 0.01})
                line, src = shapely.simplify(best, 0.05), "nwb:" + ",".join(keys)
    if line is None:
        if np.hypot(*e0) >= np.hypot(*e1):
            a, b = (rc[0] + rc[3]) / 2, (rc[1] + rc[2]) / 2
        else:
            a, b = (rc[0] + rc[1]) / 2, (rc[3] + rc[2]) / 2
        line, src = LineString([a, b]), "bgt:min_rotated_rectangle"
    line = _orient(_extend(_orient(LineString(np.asarray(line.coords)[:, :2])), extend_m))
    return line, src


def station_offset(axis: LineString, x, y):
    """(s, t): station along the axis and signed lateral offset (left of the direction of travel positive)."""
    x = np.asarray(x, np.float64)
    y = np.asarray(y, np.float64)
    pts = shapely.points(x, y)
    s = shapely.line_locate_point(axis, pts)
    L = axis.length
    p0 = shapely.get_coordinates(shapely.line_interpolate_point(axis, s))
    pa = shapely.get_coordinates(shapely.line_interpolate_point(axis, np.clip(s - 0.5, 0, L)))
    pb = shapely.get_coordinates(shapely.line_interpolate_point(axis, np.clip(s + 0.5, 0, L)))
    tg = pb - pa
    n = np.hypot(tg[:, 0], tg[:, 1])
    n[n == 0] = 1.0
    tg /= n[:, None]
    dx, dy = x - p0[:, 0], y - p0[:, 1]
    t = tg[:, 0] * dy - tg[:, 1] * dx
    return s, t


# ---------------------------------------------------------------------------------------------------------------------
# Robust profile fit
# ---------------------------------------------------------------------------------------------------------------------
def _cells(s, t, z, cell):
    """Median z per (s, t) cell; returns cell centres (s, t), medians, point counts. Deterministic (sorted keys)."""
    ks = np.floor(s / cell).astype(np.int64)
    kt = np.floor(t / cell).astype(np.int64)
    o = np.lexsort((z, kt, ks))
    ks, kt, zz = ks[o], kt[o], z[o]
    brk = np.flatnonzero((np.diff(ks) != 0) | (np.diff(kt) != 0)) + 1
    starts = np.concatenate([[0], brk])
    ends = np.concatenate([brk, [len(zz)]])
    cnt = ends - starts
    lo = starts + (cnt - 1) // 2
    hi = starts + cnt // 2
    med = 0.5 * (zz[lo] + zz[hi])                 # z sorted within each cell -> exact median
    return (ks[starts] + 0.5) * cell, (kt[starts] + 0.5) * cell, med, cnt


def _basis(s, s0, h, K):
    u = (s - s0) / h
    k = np.clip(np.floor(u).astype(np.int64), 0, K - 2)
    f = np.clip(u - k, 0.0, 1.0)
    return k, f


def _design(s, t, s0, h, K):
    k, f = _basis(s, s0, h, K)
    w0, w1 = 1.0 - f, f
    idx = np.stack([k, k + 1, K + k, K + k + 1, 2 * K + k, 2 * K + k + 1], axis=1)
    val = np.stack([w0, w1, w0 * t, w1 * t, w0 * t * t, w1 * t * t], axis=1)
    return idx, val


def _eval(coef_a, coef_b, coef_c, s, t, s0, h):
    K = len(coef_a)
    k, f = _basis(s, s0, h, K)
    a = coef_a[k] * (1 - f) + coef_a[k + 1] * f
    b = coef_b[k] * (1 - f) + coef_b[k + 1] * f
    c = coef_c[k] * (1 - f) + coef_c[k + 1] * f
    return a + b * t + c * t * t


def _diff_matrix(K, order):
    D = np.eye(K)
    for _ in range(order):
        D = D[1:] - D[:-1]
    return D


def robust_profile(s, t, z, s_lo, s_hi, P: FitParams):
    """IRLS fit of z(s,t) on cell medians. Returns dict with quantized coefficients and per-cell residual info."""
    cs, ct, cz, cn = _cells(s, t, z, P.cell_m)
    h = P.knot_spacing_m
    s0 = h * np.floor(s_lo / h) - h
    K = int(np.ceil((s_hi + h - s0) / h)) + 1
    K = max(K, 3)
    M = 3 * K
    idx, val = _design(cs, ct, s0, h, K)
    per_knot = max(len(cz) / K, 1.0)
    pen = np.zeros((M, M))
    D2 = _diff_matrix(K, 2)
    D1 = _diff_matrix(K, 1)
    pen[:K, :K] += P.lam_curv * per_knot * (D2.T @ D2)
    pen[K:2 * K, K:2 * K] += P.lam_cross * per_knot * (D1.T @ D1)
    pen[2 * K:, 2 * K:] += P.lam_cross * per_knot * 100.0 * (D1.T @ D1)
    pen += P.ridge * per_knot * np.eye(M)
    # initial a: per-knot-bin median of cell medians; b = c = 0
    kb = np.clip(np.rint((cs - s0) / h).astype(np.int64), 0, K - 1)
    a0 = np.full(K, np.nan)
    for k in np.unique(kb):
        a0[k] = np.median(cz[kb == k])
    good = np.isfinite(a0)
    a0 = np.interp(np.arange(K), np.flatnonzero(good), a0[good])
    x = np.concatenate([a0, np.zeros(2 * K)])
    w = np.ones(len(cz))
    sigma = None
    it = 0
    for it in range(1, P.max_iter + 1):
        r = cz - _eval(x[:K], x[K:2 * K], x[2 * K:], cs, ct, s0, h)
        if sigma is None or it <= 3:
            sigma = max(1.4826 * float(np.median(np.abs(r))), P.scale_floor_m)
        else:
            inl = w > 0
            sigma = max(1.4826 * float(np.median(np.abs(r[inl]))) if inl.any() else sigma, P.scale_floor_m)
        u = r / (P.tukey_c * sigma)
        w = np.where(np.abs(u) < 1.0, (1.0 - u * u) ** 2, 0.0)
        N = np.zeros(M * M)
        rhs = np.zeros(M)
        for i in range(6):
            rhs += np.bincount(idx[:, i], weights=w * val[:, i] * cz, minlength=M)
            for j in range(6):
                N += np.bincount(idx[:, i] * M + idx[:, j], weights=w * val[:, i] * val[:, j], minlength=M * M)
        xn = np.linalg.solve(N.reshape(M, M) + pen, rhs)
        dx = float(np.max(np.abs(xn - x)))
        x = xn
        if dx < P.tol_m and it > 3:
            break
    # quantize: a in mm, b in um/m (1e-6), c in 1e-6 / m
    qa = np.rint(x[:K] * 1000.0).astype(np.int64)
    qb = np.rint(x[K:2 * K] * 1e6).astype(np.int64)
    qc = np.rint(x[2 * K:] * 1e6).astype(np.int64)
    A, B, C = qa / 1000.0, qb / 1e6, qc / 1e6
    r = cz - _eval(A, B, C, cs, ct, s0, h)
    inl = np.abs(r) < P.tukey_c * sigma
    return {"s0": s0, "h": h, "K": K, "qa": qa, "qb": qb, "qc": qc, "A": A, "B": B, "C": C, "sigma": sigma,
            "iterations": it, "cells": (cs, ct, cz, cn), "resid": r, "inlier": inl}


# ---------------------------------------------------------------------------------------------------------------------
# Deck fit (model object) and evaluation
# ---------------------------------------------------------------------------------------------------------------------
@dataclass
class DeckFit:
    group_id: str
    level: int
    axis_mm: list                 # [[x, y], ...] int mm
    axis_source: str
    s0_mm: int
    h_mm: int
    a_mm: list
    b_um_per_m: list
    c_per_m_e6: list
    seg_code: list                # per knot interval [s_k, s_k+1]: OBSERVED / INFERRED_INTERP / NO_DATA
    seg_n_cells: list             # inlier cells in the interval
    seg_sigma_mm: list            # robust dispersion of inlier cell residuals in the interval
    seg_se_mm: list               # sigma / sqrt(n) (statistical only; excludes model error)
    ramps: list                   # per end continuity record
    stats: dict
    members: list                 # per-piece records
    status: str = "fitted"        # fitted | poor_fit | insufficient_evidence (only `fitted` yields heights)

    _axis_cache: object = field(default=None, repr=False, compare=False)

    def axis(self) -> LineString:
        if self._axis_cache is None:
            self._axis_cache = LineString(np.asarray(self.axis_mm, np.float64) / 1000.0)
        return self._axis_cache

    def z_at(self, x, y, apply_ramps: bool = True):
        """(z NAP m, code) at plan points. z is NaN where code == NO_DATA. Applies INFERRED continuity ramps unless
        apply_ramps is False (the scene owns landing detection and may apply them only at its own landings)."""
        x = np.atleast_1d(np.asarray(x, np.float64))
        y = np.atleast_1d(np.asarray(y, np.float64))
        if self.status != "fitted":
            return np.full(x.shape, np.nan), np.zeros(x.shape, np.int64)
        s, t = station_offset(self.axis(), x, y)
        s0, h = self.s0_mm / 1000.0, self.h_mm / 1000.0
        A = np.asarray(self.a_mm) / 1000.0
        B = np.asarray(self.b_um_per_m) / 1e6
        C = np.asarray(self.c_per_m_e6) / 1e6
        z = _eval(A, B, C, s, t, s0, h)
        sc = np.asarray(self.seg_code, np.int64)
        u = (s - s0) / h
        k = np.floor(u).astype(np.int64)
        inside = (k >= 0) & (k < len(sc))
        code = np.where(inside, sc[np.clip(k, 0, len(sc) - 1)], NO_DATA)
        for rp in (self.ramps if apply_ramps else ()):
            if rp["class"] != "ramp_inferred":
                continue
            se = rp["s_mm"] / 1000.0
            Lr = rp["ramp_len_mm"] / 1000.0
            d = (s - se) if rp["end"] == "start" else (se - s)
            wgt = np.clip(1.0 - d / Lr, 0.0, 1.0) * (d >= 0)
            z = z + wgt * (rp["step_target_mm"] / 1000.0)
            code = np.where((wgt > 0) & (code != NO_DATA), INFERRED_RAMP, code)
        z = np.where(code == NO_DATA, np.nan, z)
        return z, code

    def to_record(self) -> dict:
        d = {k: v for k, v in asdict(self).items() if not k.startswith("_")}
        return d

    @staticmethod
    def from_record(r: dict) -> "DeckFit":
        return DeckFit(**{k: v for k, v in r.items() if k in DeckFit.__dataclass_fields__ and not k.startswith("_")})


def _robust_sd(r):
    return float(1.4826 * np.median(np.abs(r - np.median(r)))) if len(r) else float("nan")


def _mm(v):
    return int(round(float(v) * 1000.0))


def occluders_for(group: DeckGroup, groups) -> object:
    """Union of higher-level deck groups overlapping this one in plan. Airborne lidar sees the upper deck there, so
    those points must never be fitted to the lower deck (BGT order: higher relatieveHoogteligging is above)."""
    up = [g.geom for g in groups if g.level > group.level and g.geom.intersects(group.geom)]
    return shapely.union_all(np.array(up, dtype=object)) if up else None


def fit_group(group: DeckGroup, pts: Points, P: FitParams, nwb_lines=(), slice_bbox=None, occluder=None) -> DeckFit:
    """Fit one deck group. pts: all extracted points (any class) in the group's neighbourhood. occluder: plan area of
    higher-level decks above this one (see occluders_for); points there are excluded."""
    axis, axis_src = axis_for_group(group.geom, nwb_lines, P.axis_extend_m)
    axis_mm = np.rint(np.asarray(axis.coords) * 1000).astype(np.int64)
    axis = LineString(axis_mm / 1000.0)
    inner = group.geom.buffer(-P.edge_inset_m) if P.edge_inset_m > 0 else group.geom
    if inner.is_empty:
        inner = group.geom
    if occluder is not None and not occluder.is_empty:
        inner = shapely.difference(inner, occluder.buffer(P.edge_inset_m))
    deck = pts.of_classes(P.deck_classes)
    dx, dy = deck.xy_m()
    m = shapely.contains_xy(inner, dx, dy) if len(deck) else np.zeros(0, bool)
    deck = deck.select(m)
    # station range of the polygon
    bnd = shapely.get_coordinates(shapely.segmentize(shapely.boundary(group.geom), 1.0))
    bs, _ = station_offset(axis, bnd[:, 0], bnd[:, 1])
    s_lo, s_hi = float(bs.min()), float(bs.max())
    # Top-surface extension: airborne lidar sees the top-most surface, so inside a deck polygon, in knot intervals that
    # hold NO deck-class cells, ground-classed points are that top surface (AHN classes solid approach ramps as ground).
    # Only used when the group has deck-class evidence; intervals with any deck-class cells never use ground points
    # (ground under a deck is visible at its edges only).
    n26 = len(deck)
    top_seg = np.zeros(0, np.int64)
    if n26 >= P.min_points and P.top_surface_classes:
        h_ = P.knot_spacing_m
        s0_ = h_ * np.floor(s_lo / h_) - h_
        d26s, _ = station_offset(axis, *deck.xy_m())
        g2 = pts.of_classes(P.top_surface_classes)
        g2x, g2y = g2.xy_m()
        mg = shapely.contains_xy(inner, g2x, g2y) if len(g2) else np.zeros(0, bool)
        g2 = g2.select(mg)
        if len(g2):
            g2s, _ = station_offset(axis, *g2.xy_m())
            seg26 = np.floor((d26s - s0_) / h_).astype(np.int64)
            seg2 = np.floor((g2s - s0_) / h_).astype(np.int64)
            has26 = set(np.unique(seg26).tolist())
            use = ~np.isin(seg2, np.asarray(sorted(has26), np.int64))
            if use.sum() >= P.min_points:
                top_seg = np.unique(seg2[use])
                deck = Points.concat([deck, g2.select(use)])
    cls_hist = {}
    gx, gy = pts.xy_m()
    if len(pts):
        inside_all = shapely.contains_xy(group.geom, gx, gy)
        u, c = np.unique(pts.cls[inside_all], return_counts=True)
        cls_hist = {str(int(a)): int(b) for a, b in zip(u, c)}
    base = dict(group_id=group.group_id, level=group.level, axis_mm=axis_mm.tolist(), axis_source=axis_src,
                s0_mm=0, h_mm=_mm(P.knot_spacing_m), a_mm=[], b_um_per_m=[], c_per_m_e6=[], seg_code=[],
                seg_n_cells=[], seg_sigma_mm=[], seg_se_mm=[], ramps=[])
    members0 = [{"source_id": p.source_id, "key": p.key, "level": p.level,
                 "area_m2": round(float(p.geom.area), 1)} for p in group.members]
    if len(deck) < P.min_points:
        st = {"n_points_deck": int(len(deck)), "class_histogram_in_polygon": cls_hist,
              "polygon_area_m2": round(float(group.geom.area), 1), "reason": f"fewer than {P.min_points} deck-class points"}
        return DeckFit(**base, stats=st, members=members0, status="insufficient_evidence")
    xs, ys = deck.xy_m()
    s, t = station_offset(axis, xs, ys)
    z = deck.z.astype(np.float64) / 1000.0
    fit = robust_profile(s, t, z, s_lo, s_hi, P)
    K, s0, h = fit["K"], fit["s0"], fit["h"]
    cs, ct, cz, cn = fit["cells"]
    r, inl = fit["resid"], fit["inlier"]
    # interval support: segment j = [s0 + j h, s0 + (j+1) h)
    nseg = K - 1
    seg_of = np.floor((cs - s0) / h).astype(np.int64)
    top_seg_set = set(top_seg.tolist())
    kcode = np.full(nseg, NO_DATA, np.int64)
    ncell = np.zeros(nseg, np.int64)
    ksig = np.zeros(nseg, np.int64)
    kse = np.zeros(nseg, np.int64)
    for k in range(nseg):
        mk = inl & (seg_of == k)
        ncell[k] = int(mk.sum())
        if ncell[k] >= P.min_cells_per_knot:
            sd = max(_robust_sd(r[mk]), 0.0)
            ksig[k] = _mm(sd)
            kse[k] = _mm(sd / np.sqrt(ncell[k]))
            if k in top_seg_set:
                kcode[k] = OBSERVED_TOP if sd <= P.max_robust_sd_m else NO_DATA
            else:
                kcode[k] = OBSERVED
    obs = np.flatnonzero(np.isin(kcode, OBSERVED_CODES))
    if len(obs):
        for a_, b_ in zip(obs[:-1], obs[1:]):
            if b_ - a_ > 1 and (b_ - a_ - 1) * h <= P.max_interp_gap_m:
                kcode[a_ + 1:b_] = INFERRED_INTERP
    # point-level statistics (from the quantized model)
    zf = _eval(fit["A"], fit["B"], fit["C"], s, t, s0, h)
    rp = z - zf
    thr = P.tukey_c * fit["sigma"]
    pin = np.abs(rp) < thr
    stats = {"n_points_deck": int(len(deck)), "n_cells": int(len(cz)), "n_cells_inlier": int(inl.sum()),
             "n_points_inlier": int(pin.sum()), "outlier_share_permille": int(round(1000 * (1 - pin.mean()))),
             "rmse_inlier_mm": _mm(np.sqrt(np.mean(rp[pin] ** 2))) if pin.any() else None,
             "mad_mm": _mm(np.median(np.abs(rp))), "robust_sd_mm": _mm(_robust_sd(rp[pin])) if pin.any() else None,
             "bias_inlier_mm": _mm(np.median(rp[pin])) if pin.any() else None,
             "outliers_above_permille": int(round(1000 * np.mean(rp >= thr))),
             "outliers_below_permille": int(round(1000 * np.mean(rp <= -thr))),
             "sigma_scale_mm": _mm(fit["sigma"]), "iterations": int(fit["iterations"]),
             "class_histogram_in_polygon": cls_hist, "polygon_area_m2": round(float(group.geom.area), 1),
             "station_range_m": [round(s_lo, 2), round(s_hi, 2)],
             "observed_length_m": round(float(np.isin(kcode, OBSERVED_CODES).sum() * h), 1),
             "top_surface_length_m": round(float((kcode == OBSERVED_TOP).sum() * h), 1),
             "n_points_deck_class": int(n26),
             "polygon_length_m": round(s_hi - s_lo, 1)}
    fitobj = DeckFit(**{**base, "s0_mm": _mm(s0), "a_mm": fit["qa"].tolist(), "b_um_per_m": fit["qb"].tolist(),
                        "c_per_m_e6": fit["qc"].tolist(), "seg_code": kcode.tolist(), "seg_n_cells": ncell.tolist(),
                        "seg_sigma_mm": ksig.tolist(), "seg_se_mm": kse.tolist()},
                     stats=stats, members=members0)
    stats["quality_gate"] = {"max_robust_sd_mm": _mm(P.max_robust_sd_m),
                             "max_outlier_share_permille": int(round(1000 * P.max_outlier_share))}
    if (stats["robust_sd_mm"] is None or stats["robust_sd_mm"] > _mm(P.max_robust_sd_m)
            or stats["outlier_share_permille"] > 1000 * P.max_outlier_share):
        fitobj.status = "poor_fit"
    zz, cc = fitobj.z_at(xs, ys) if fitobj.status == "fitted" else (np.full(len(xs), np.nan), None)
    stats["observed_z_range_mm"] = [_mm(np.nanmin(zz)), _mm(np.nanmax(zz))] if np.isfinite(zz).any() else None
    fitobj.ramps = _landings(fitobj, group, pts, P, s_lo, s_hi, t, slice_bbox)
    fitobj.members = _member_stats(fitobj, group, deck, rp, pin)
    return fitobj


def _landings(fit: DeckFit, group, pts, P, s_lo, s_hi, t_deck, slice_bbox):
    axis = fit.axis()
    gnd = pts.of_classes(P.ground_classes)
    gx, gy = gnd.xy_m()
    out = []
    if len(gnd):
        gs, gt = station_offset(axis, gx, gy)
    for end, se in (("start", s_lo), ("end", s_hi)):
        p = shapely.line_interpolate_point(axis, se)
        rec = {"end": end, "s_mm": _mm(se), "xy_mm": [_mm(p.x), _mm(p.y)], "class": None, "deck_z_mm": None,
               "ground_z_mm": None, "ground_n": 0, "ground_mad_mm": None, "step_mm": None, "ramp_len_mm": 0,
               "step_target_mm": 0, "evidence": None}
        if slice_bbox is not None:
            bb = shapely.box(*slice_bbox)
            if bb.exterior.distance(p) <= P.slice_edge_tol_m or not bb.contains(p):
                rec.update({"class": "clipped_at_slice_edge", "evidence": "none"})
                out.append(rec)
                continue
        # deck end height: the profile evaluated at the polygon end (axis centre line); the interval must be OBSERVED
        inward = 1.0 if end == "start" else -1.0
        s_in = se + inward * 0.05
        zc, cc = fit.z_at(*_xy_at(axis, s_in, 0.0))
        if not np.isfinite(zc[0]) or cc[0] not in OBSERVED_CODES:
            rec.update({"class": "no_data_at_end", "evidence": "none"})
            out.append(rec)
            continue
        rec["deck_z_mm"] = _mm(zc[0])
        if not len(gnd):
            rec.update({"class": "no_ground_points", "evidence": "none"})
            out.append(rec)
            continue
        if end == "start":
            ms = (gs < se) & (gs >= se - P.landing_strip_m)
        else:
            ms = (gs > se) & (gs <= se + P.landing_strip_m)
        ms &= np.abs(gt) <= 3.0
        ms &= ~shapely.contains_xy(group.geom, gx, gy) if ms.any() else ms
        if ms.sum() < 10:
            rec.update({"class": "no_ground_points", "ground_n": int(ms.sum()), "evidence": "none"})
            out.append(rec)
            continue
        gz = gnd.z[ms].astype(np.float64) / 1000.0
        dist = np.abs(gs[ms] - se)
        g, gsd = _robust_line_intercept(dist, gz, P)            # adjoining elevation extrapolated to the deck end
        step = g - zc[0]
        rec.update({"ground_z_mm": _mm(g), "ground_n": int(ms.sum()), "ground_mad_mm": _mm(gsd),
                    "step_mm": _mm(step)})
        if abs(step) <= P.landing_tol_m:
            rec.update({"class": "continuous", "evidence": "OBSERVED (deck fit and AHN ground points agree)"})
        elif abs(step) <= P.landing_max_step_m:
            Lr = max(abs(step) / P.ramp_grade, P.min_ramp_len_m)
            rec.update({"class": "ramp_inferred", "ramp_len_mm": _mm(Lr), "step_target_mm": _mm(step),
                        "evidence": "INFERRED (linear blend to the adjoining AHN ground elevation)"})
        else:
            rec.update({"class": "elevated_end", "evidence": "OBSERVED (deck end stands above adjoining ground)"})
        out.append(rec)
    return out


def _robust_line_intercept(d, z, P: FitParams, iters=8):
    """Tukey-IRLS line z = g0 + g1 d; returns (g0, robust sd of inlier residuals). Deterministic."""
    w = np.ones(len(d))
    A = np.column_stack([np.ones(len(d)), d])
    g = np.array([np.median(z), 0.0])
    sig = P.scale_floor_m
    for _ in range(iters):
        r = z - A @ g
        sig = max(1.4826 * float(np.median(np.abs(r[w > 0] if (w > 0).any() else r))), P.scale_floor_m)
        u = r / (P.tukey_c * sig)
        w = np.where(np.abs(u) < 1, (1 - u * u) ** 2, 0.0)
        AtW = A.T * w
        g = np.linalg.solve(AtW @ A + 1e-9 * np.eye(2), AtW @ z)
    r = z - A @ g
    return float(g[0]), _robust_sd(r[np.abs(r) < P.tukey_c * sig])


def _xy_at(axis, s, t):
    L = axis.length
    p = shapely.get_coordinates(shapely.line_interpolate_point(axis, np.clip(s, 0, L)))[0]
    pa = shapely.get_coordinates(shapely.line_interpolate_point(axis, np.clip(s - 0.5, 0, L)))[0]
    pb = shapely.get_coordinates(shapely.line_interpolate_point(axis, np.clip(s + 0.5, 0, L)))[0]
    tg = (pb - pa) / max(np.hypot(*(pb - pa)), 1e-12)
    return np.array([p[0] - t * tg[1]]), np.array([p[1] + t * tg[0]])


def _member_stats(fit, group, deck, rp, pin):
    xs, ys = deck.xy_m()
    out = []
    for p in group.members:
        m = shapely.contains_xy(p.geom, xs, ys)
        rec = {"source_id": p.source_id, "key": p.key, "level": p.level, "area_m2": round(float(p.geom.area), 1),
               "n_points": int(m.sum())}
        if m.sum() >= 10:
            mi = m & pin
            zz, cc = fit.z_at(xs[m], ys[m])
            ok = np.isfinite(zz)
            rec.update({"n_inlier": int(mi.sum()),
                        "bias_mm": _mm(np.median(rp[mi])) if mi.any() else None,
                        "rmse_inlier_mm": _mm(np.sqrt(np.mean(rp[mi] ** 2))) if mi.any() else None,
                        "z_fit_range_mm": [_mm(np.nanmin(zz)), _mm(np.nanmax(zz))] if ok.any() else None,
                        "observed_share_permille": int(round(1000 * np.mean(np.isin(cc, OBSERVED_CODES))))})
        else:
            rec.update({"n_inlier": 0, "bias_mm": None, "rmse_inlier_mm": None, "z_fit_range_mm": None,
                        "observed_share_permille": 0})
        out.append(rec)
    return out


# ---------------------------------------------------------------------------------------------------------------------
# Serialization
# ---------------------------------------------------------------------------------------------------------------------
def _canon(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()


def code_digest() -> str:
    return "sha256:" + hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def observation_record(fits, inputs: dict, params: FitParams, extra: dict) -> dict:
    """Normalized deck-height observation document with property-level provenance."""
    return {
        "schema": "o3e.deck_height_observations", "schema_version": 1, "producer": PC_VERSION,
        "code_digest": code_digest(), "params": params.record(), "inputs": inputs,
        "vertical_datum": "NAP (AHN4 native heights; source datum)",
        "datum_transform": "pending: NAP -> ETRS89 ellipsoidal is owned by GEO-1 (compiler/real/geodesy.py); not applied",
        "property_evidence": {
            "horizontal": "OBSERVED (BGT deck polygons; NWB centreline or BGT rectangle axis)",
            "height": "OBSERVED (AHN4 class 26 robust profile fit; per-deck n/rmse/MAD, per-knot sigma)",
            "height_in_interpolated_gaps": "INFERRED (seg_code 2)",
            "height_top_surface": "OBSERVED (seg_code 4: ground-classed top surface inside the deck polygon where no deck-class points exist; solid approach)",
            "continuity_ramps": "INFERRED (ramps[].class == ramp_inferred)",
            "order_between_levels": "OBSERVED order from BGT relatieveHoogteligging; heights checked, not imposed"},
        "codes": {str(k): v for k, v in CODE_NAMES.items()},
        "decks": [f.to_record() for f in sorted(fits, key=lambda f: f.group_id)],
        **extra,
    }


def load_observations(path: Path) -> list:
    doc = json.loads(Path(path).read_bytes())
    if doc.get("schema") != "o3e.deck_height_observations":
        raise PointCloudError(f"{path}: not a deck height observation document")
    return [DeckFit.from_record(r) for r in doc["decks"]]


# ---------------------------------------------------------------------------------------------------------------------
# Rotterdam driver (adapter-as-data: writes a sidecar in the data root; the compiler does not call this)
# ---------------------------------------------------------------------------------------------------------------------
ROTTERDAM_DECK_INPUTS = ("bgt_wegdeel", "bgt_ondersteunendwegdeel", "bgt_begroeidterreindeel", "bgt_onbegroeidterreindeel",
                         "bgt_overbruggingsdeel", "bgt_kunstwerkdeel_vlak")


def rotterdam_deck_parts(region: dict, data_root: Path):
    from . import sources as S
    bbox = [v / 1000.0 for v in region["bbox_rd_mm"]]
    parts, skipped, digests = [], [], {}
    for name in ROTTERDAM_DECK_INPUTS + ("bgt_pand",):
        spec = region["inputs"][name]
        inp = S.open_input(name, spec, data_root)
        digests[name] = {"source_id": spec["source_id"], "sha256": inp.digest, "path": spec["path"]}
        recs, _ = S.load_bgt(inp, bbox)
        for r in recs:
            if r.level < 1:
                continue
            if name == "bgt_pand":
                skipped.append({"source_id": spec["source_id"], "key": r.key, "level": r.level, "reason": "building (not a deck)"})
                continue
            if name == "bgt_overbruggingsdeel" and r.props.get("type_overbruggingsdeel") == "pijler":
                skipped.append({"source_id": spec["source_id"], "key": r.key, "level": r.level, "reason": "pier (pijler)"})
                continue
            g = r.geom
            if g.area < 1.0:
                skipped.append({"source_id": spec["source_id"], "key": r.key, "level": r.level, "reason": "area < 1 m2"})
                continue
            parts.append(DeckPart(spec["source_id"], r.key, r.level, g, dict(r.props)))
    spec = region["inputs"]["nwb_wegvakken"]
    inp = S.open_input("nwb_wegvakken", spec, data_root)
    digests["nwb_wegvakken"] = {"source_id": spec["source_id"], "sha256": inp.digest, "path": spec["path"]}
    nwb, _ = S.load_nwb(inp, bbox)
    lines = []
    for r in nwb:
        if r.level < 0:            # NWB rel_hoogte < 0: underground (tunnel); never a deck axis
            continue
        for part in shapely.get_parts(r.geom):
            if part.geom_type == "LineString":
                lines.append((r.key, LineString(np.asarray(part.coords)[:, :2])))
    return parts, skipped, lines, digests, bbox


def build_rotterdam(region_path: Path, data_root: Path, tiles: list, out_dir: Path, params: FitParams = FitParams()):
    """tiles: [(laz_path, lasinfo_min_xy, lasinfo_max_xy, provenance_sidecar_path)]. Writes deck_fits.json and its
    provenance sidecar into out_dir. Returns (doc, fits, points)."""
    region = json.loads(Path(region_path).read_text())
    parts, skipped, lines, digests, bbox = rotterdam_deck_parts(region, data_root)
    groups = group_parts(parts)
    crop = shapely.union_all(np.array([g.geom.buffer(params.landing_strip_m + 12.0) for g in groups], dtype=object))
    crop = shapely.intersection(crop, shapely.box(*bbox))
    crop = shapely.set_precision(crop, 0.001)
    wkt = shapely.to_wkt(crop, rounding_precision=3, trim=True)
    work = out_dir / "work"
    pts_parts, tile_recs = [], []
    pv = pdal_version()
    for laz, mn, mx, side in sorted(tiles, key=lambda t: str(t[0])):
        core = geotiles_core_mm(mn, mx)
        cb = [max(core[0] / 1000.0, bbox[0]), max(core[1] / 1000.0, bbox[1]),
              min(core[2] / 1000.0, bbox[2]), min(core[3] / 1000.0, bbox[3])]
        rec = {"laz": str(laz), "core_mm": list(core),
               "sidecar": json.loads(Path(side).read_text()) if side else None}
        if cb[0] >= cb[2] or cb[1] >= cb[3]:
            rec["points"] = 0
            tile_recs.append(rec)
            continue
        out = work / (Path(laz).stem + ".deckcrop.las")
        pl = extract_pipeline(Path(laz), out, cb, params.deck_classes + params.ground_classes + params.water_classes,
                              polygon_wkt=wkt, offset_mm=(int(bbox[0]) * 1000, int(bbox[1]) * 1000))
        info = run_pdal(pl, work)
        p = read_las_mm(out, core)
        rec.update({"pipeline_sha256": info["pipeline_sha256"], "points": len(p), "points_digest": p.digest()})
        tile_recs.append(rec)
        pts_parts.append(p)
    pts = Points.concat(pts_parts)
    fits = []
    gx, gy = pts.xy_m()
    for g in groups:
        near = shapely.contains_xy(g.geom.buffer(params.landing_strip_m + 10.0), gx, gy)
        fits.append(fit_group(g, pts.select(near), params, lines, slice_bbox=bbox, occluder=occluders_for(g, groups)))
    stacking = stacking_checks(fits, groups, pts, params)
    inputs = {"bgt_nwb": digests, "point_tiles": tile_recs, "pdal": pv, "crop_polygon_sha256":
              hashlib.sha256(wkt.encode()).hexdigest(), "points_total": len(pts), "points_digest": pts.digest()}
    doc = observation_record(fits, inputs, params, {"region": region["name"], "skipped_parts": skipped,
                                                     "stacking_checks": stacking})
    write_sidecar(out_dir, doc, tile_recs, digests)
    return doc, fits, pts


def write_sidecar(out_dir: Path, doc: dict, tile_recs, digests):
    out_dir.mkdir(parents=True, exist_ok=True)
    body = _canon(doc)
    p = out_dir / "deck_fits.json"
    tmp = p.with_suffix(".json.tmp")
    tmp.write_bytes(body)
    os.replace(tmp, p)
    side = {"file": p.name, "sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body), "task": "PC-1",
            "producer": PC_VERSION, "code_digest": doc["code_digest"],
            "licence_id": "CC0-1.0 AND CC-BY-4.0",
            "licence": "Derived from AHN4 points (CC0-1.0), GeoTiles sub-tiling (CC BY 4.0), BGT and NWB (CC0-1.0)",
            "attribution": "AHN (Rijkswaterstaat/Het Waterschapshuis); sub-tiling GeoTiles.nl (TU Delft); BGT Kadaster/PDOK; "
                           "NWB Rijkswaterstaat/PDOK",
            "inputs": {"tiles": [{"laz": t["laz"], "sha256": (t["sidecar"] or {}).get("sha256")} for t in tile_recs],
                       "vectors": digests},
            "vertical_datum": doc["vertical_datum"], "datum_transform": doc["datum_transform"]}
    sp = out_dir / "deck_fits.json.provenance.json"
    tmp = sp.with_suffix(".tmp")
    tmp.write_bytes(json.dumps(side, sort_keys=True, indent=1).encode())
    os.replace(tmp, sp)


def stacking_checks(fits, groups, pts: Points, P: FitParams):
    """Order checks between fitted decks of different BGT levels that overlap in plan, and clearance of each deck over
    AHN water (class 9) and ground (class 2) points inside its footprint (visible only near edges / under gaps)."""
    by_id = {f.group_id: f for f in fits}
    gmap = {g.group_id: g for g in groups}
    out = []
    ids = sorted(by_id)
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            ga, gb = gmap[a], gmap[b]
            if ga.level == gb.level or not ga.geom.intersects(gb.geom):
                continue
            ov = shapely.intersection(ga.geom, gb.geom)
            if ov.area < 1.0:
                continue
            hi, lo = (a, b) if ga.level > gb.level else (b, a)
            sp = shapely.get_coordinates(shapely.segmentize(shapely.boundary(ov), 2.0))
            rp = shapely.get_coordinates(shapely.points(sp))
            zh, ch = by_id[hi].z_at(rp[:, 0], rp[:, 1])
            zl, cl = by_id[lo].z_at(rp[:, 0], rp[:, 1])
            ok = np.isfinite(zh) & np.isfinite(zl)
            d = zh[ok] - zl[ok]
            out.append({"upper": hi, "lower": lo, "upper_level": gmap[hi].level, "lower_level": gmap[lo].level,
                        "overlap_m2": round(float(ov.area), 1), "n_samples": int(ok.sum()),
                        "min_sep_mm": _mm(d.min()) if ok.any() else None,
                        "median_sep_mm": _mm(np.median(d)) if ok.any() else None,
                        "order_consistent": bool((d > 0).all()) if ok.any() else None})
    px, py = pts.xy_m()
    for f in fits:
        if f.status != "fitted":
            continue
        g = gmap[f.group_id]
        for name, classes in (("water", P.water_classes), ("ground", P.ground_classes)):
            m = np.isin(pts.cls, classes) & shapely.contains_xy(g.geom, px, py)
            if m.sum() < 10:
                continue
            zz, cc = f.z_at(px[m], py[m])
            ok = np.isfinite(zz)
            if not ok.any():
                continue
            d = zz[ok] - pts.z[m][ok] / 1000.0
            out.append({"deck": f.group_id, "level": f.level, "below": name, "n": int(ok.sum()),
                        "clearance_p05_mm": _mm(np.quantile(d, 0.05)), "clearance_median_mm": _mm(np.median(d)),
                        "share_below_deck_permille": int(round(1000 * np.mean(d > 0)))})
    return out


# ---------------------------------------------------------------------------------------------------------------------
# Bergen: NVDB centreline Z (OBSERVED, with NVDB height accuracy) cross-checked against the Hoydedata DOM
# ---------------------------------------------------------------------------------------------------------------------
def nvdb_bridge_evidence(bru_doc: dict, vegnett_doc: dict, dom, dtm, sample_m: float = 2.0, window_m: float = 1.5):
    """Per NVDB Bru: centreline Z stats, the vegnett geometry height quality of the linked segments
    (datafangstmetodeHoyde, noyaktighetHoyde in cm), and DOM/DTM sampled along the centreline.
    dom/dtm: objects with z (rows, cols), x0, y1, res (as sources.DTM). Heights NN2000 (NVDB srid 5973; DOM/DTM assumed)."""
    segs = {}
    for sg in vegnett_doc if isinstance(vegnett_doc, list) else vegnett_doc.get("objekter", []):
        segs.setdefault(int(sg["veglenkesekvensid"]), []).append(sg)
    out = []
    objs = bru_doc.get("objekter", bru_doc) if isinstance(bru_doc, dict) else bru_doc
    for o in sorted(objs, key=lambda o: int(o["id"])):
        E = {e["navn"]: e.get("verdi") for e in o.get("egenskaper", [])}
        vertical_props = sorted(k for k in E if any(w in k.lower() for w in ("høyde", "hoyde", "klaring", "seilings", "frihøyde")))
        g = shapely.from_wkt(o["geometri"]["wkt"])
        c = shapely.get_coordinates(g, include_z=True)
        line2 = LineString(c[:, :2])
        n = max(int(np.ceil(line2.length / sample_m)), 1)
        sp = np.linspace(0, line2.length, n + 1)
        pxy = shapely.get_coordinates(shapely.line_interpolate_point(line2, sp))
        # NVDB Z along the line (linear in 2D length between vertices)
        cum = np.concatenate([[0], np.cumsum(np.hypot(np.diff(c[:, 0]), np.diff(c[:, 1])))])
        zn = np.interp(sp, cum, c[:, 2])
        zdom = _raster_window_stat(dom, pxy, window_m, np.median)
        zdtm = _raster_window_stat(dtm, pxy, window_m, np.median)
        bad = zn <= -1000
        ok = np.isfinite(zdom) & ~bad
        d = zdom[ok] - zn[ok]
        quals = []
        for st in o.get("lokasjon", {}).get("stedfestinger", []):
            for sg in segs.get(int(st.get("veglenkesekvensid", -1)), []):
                if sg["sluttposisjon"] <= st["startposisjon"] or sg["startposisjon"] >= st["sluttposisjon"]:
                    continue
                k = sg.get("geometri", {}).get("kvalitet", {}) or {}
                quals.append((k.get("datafangstmetodeHøyde"), k.get("nøyaktighetHøyde"), k.get("datafangstmetode"),
                              sg.get("geometri", {}).get("datafangstdato")))
        qset = sorted({q for q in quals}, key=lambda q: tuple("" if v is None else str(v) for v in q))
        above = (zn - zdtm)[np.isfinite(zdtm) & ~bad]
        out.append({
            "nvdb_id": int(o["id"]), "name": E.get("Navn"), "category": E.get("Brukategori"),
            "length_m": E.get("Lengde"), "width_m": E.get("Bredde"), "egengeometri": o["geometri"].get("egengeometri"),
            "vertical_properties_present": vertical_props,
            "nvdb_z_range_mm": [_mm(zn[~bad].min()), _mm(zn[~bad].max())] if (~bad).any() else None,
            "nvdb_z_end_mm": [_mm(zn[0]), _mm(zn[-1])],
            "segment_height_quality": [{"datafangstmetodeHoyde": q[0], "noyaktighetHoyde_cm": q[1],
                                        "datafangstmetode": q[2], "datafangstdato": q[3]} for q in qset],
            "n_samples": int(len(sp)), "n_dom": int(ok.sum()),
            "dom_minus_nvdb_median_mm": _mm(np.median(d)) if ok.any() else None,
            "dom_minus_nvdb_robust_sd_mm": _mm(_robust_sd(d)) if ok.any() else None,
            "dom_minus_nvdb_p10_p90_mm": [_mm(np.quantile(d, 0.1)), _mm(np.quantile(d, 0.9))] if ok.any() else None,
            "share_within_0p5m_permille": int(round(1000 * np.mean(np.abs(d) <= 0.5))) if ok.any() else None,
            "nvdb_minus_dtm_max_mm": _mm(above.max()) if len(above) else None,
            "nvdb_minus_dtm_median_mm": _mm(np.median(above)) if len(above) else None,
        })
    return out


def _raster_window_stat(r, pxy, win, fn):
    out = np.full(len(pxy), np.nan)
    rows, cols = r.z.shape
    for i, (x, y) in enumerate(pxy):
        c0 = int(np.floor((x - win - r.x0) / r.res))
        c1 = int(np.floor((x + win - r.x0) / r.res))
        r0 = int(np.floor((r.y1 - (y + win)) / r.res))
        r1 = int(np.floor((r.y1 - (y - win)) / r.res))
        c0, r0 = max(c0, 0), max(r0, 0)
        c1, r1 = min(c1, cols - 1), min(r1, rows - 1)
        if c0 > c1 or r0 > r1:
            continue
        v = r.z[r0:r1 + 1, c0:c1 + 1]
        v = v[np.isfinite(v)]
        if len(v):
            out[i] = fn(v)
    return out
