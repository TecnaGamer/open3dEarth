"""TERR-3 S0 shared helpers: fixture loading into the validator's Scene, slope statistics (same definitions as
compiler.validate.connectivity.drivable_slope), and pure-function renderings of the DESIGN_TERR3 rule text that the
R-TERR3b counter-examples target.  Test support only; changes nothing in the compiler."""
from __future__ import annotations

import dataclasses
import json
import math
from pathlib import Path

import numpy as np

from compiler.validate import artifacts as A
from compiler.validate.geometry import area_xy
from compiler.validate.policy import DEFAULT_POLICY as POL, DRIVABLE

FIX = Path(__file__).resolve().parent / "fixtures"
LIMIT = POL.drivable_grade_max          # 0.15 (provisional policy value)


def load_fixture_scene(npz: str, prefix: str):
    d = np.load(FIX / npz, allow_pickle=False)
    meta = json.loads(bytes(d[prefix + "meta"]).decode())
    return A.Scene(fids=[m["fid"] for m in meta], cls=np.array([m["cls"] for m in meta], dtype=object),
                   attrs=[m["attrs"] for m in meta], level=np.array([m["level"] for m in meta], dtype=np.int64),
                   V=d[prefix + "V"], T=d[prefix + "T"].astype(np.int64), S=d[prefix + "S"].astype(np.int64))


def slope_stats(sc, classes=DRIVABLE):
    """Validator definition: up-facing non-vertical triangles of drivable classes; g = hypot(a,b); plan-area weights."""
    up = sc.up_mask(POL)
    isd = np.isin(sc.cls, list(classes))[sc.S]
    t = np.flatnonzero(up & isd)
    a, b, _ = sc.planes()
    g = np.hypot(a[t], b[t])
    w = area_xy(sc, t)
    tot = float(w.sum())
    return {"tris": int(len(t)), "area_m2": tot, "g": g, "w": w, "t": t,
            "over_015_m2": float(w[g > LIMIT].sum()), "over_031_m2": float(w[g > 0.31].sum()),
            "over_45deg_m2": float(w[g > 1.0].sum()),
            "over_015_share": float(w[g > LIMIT].sum() / tot) if tot else 0.0}


# ---------------------------------------------------------------------------------------------- synthetic hillside
def ground_profile(x, w_true=4.0, slope=1.0, wall=None):
    """True ground across a hillside road: a flat carriageway bench |x| <= w_true/2 cut into a hill of the given slope
    (45 deg = 1.0): ground rises on the +x side (cut), falls on the -x side (fill).  `wall` = (x0, x1, h): extra
    terrace-wall height h added on x0 <= x <= x1 (vertical-ish step modelled as a ramp-free step on the 1 m DTM)."""
    x = np.asarray(x, float)
    h = w_true / 2.0
    z = np.where(x > h, slope * (x - h), np.where(x < -h, slope * (x + h), 0.0))
    if wall:
        x0, x1, hh = wall
        z = z + np.where((x >= x0) & (x <= x1), hh, 0.0)
    return z


def make_dtm(w_true=4.0, slope=1.0, wall=None, wall_y=None, half=12, ny=40, blur=True):
    """1 m DTM node grid: nodes at integer (x, y); ground from `ground_profile`, then a [1 2 1]/4 blur along x (1 m
    DTM smoothing, model of the 1 m Hoydedata bilinear support).  Returns (xs, ys, Z[ny, nx])."""
    xs = np.arange(-half, half + 1, 1.0)
    ys = np.arange(0, ny + 1, 1.0)
    Z = np.empty((len(ys), len(xs)))
    for j, y in enumerate(ys):
        wl = wall if (wall and (wall_y is None or wall_y[0] <= y <= wall_y[1])) else None
        Z[j] = ground_profile(xs, w_true, slope, wl)
    if blur:
        P = np.pad(Z, ((0, 0), (1, 1)), mode="edge")
        Z = 0.25 * P[:, :-2] + 0.5 * P[:, 1:-1] + 0.25 * P[:, 2:]
    return xs, ys, Z


def bilinear(xs, ys, Z, x, y):
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    i = np.clip(np.floor(x - xs[0]).astype(int), 0, len(xs) - 2)
    j = np.clip(np.floor(y - ys[0]).astype(int), 0, len(ys) - 2)
    u = x - xs[i]
    v = y - ys[j]
    return (Z[j, i] * (1 - u) * (1 - v) + Z[j, i + 1] * u * (1 - v) + Z[j + 1, i] * (1 - u) * v
            + Z[j + 1, i + 1] * u * v)


def lateral_stations(width, max_dt=2.0):
    """Current-path lateral stations: equal spacing <= max_dt (compiler/real/refline/core.py Road.lateral_fracs(max_dt=2.0))."""
    n = max(1, math.ceil(width / max_dt))
    return np.linspace(-width / 2, width / 2, n + 1)


def drape_strip(xs, ys, Z, width, step=1.0):
    """CURRENT-PATH MODEL (DEDUCED from TERR-3a: delivered road crossfall == DTM crossfall): a road strip along +y of the
    given width, vertices on the lateral stations x station rows, z = DTM bilinear at the vertex.  Returns triangle
    planes (grade, plan area).  Quad split along one fixed diagonal."""
    t = lateral_stations(width)
    rows = np.arange(ys[0], ys[-1] + 1e-9, step)
    X, Y = np.meshgrid(t, rows)
    H = bilinear(xs, ys, Z, X, Y)
    g, w = [], []
    for j in range(len(rows) - 1):
        for i in range(len(t) - 1):
            q = [(X[j, i], Y[j, i], H[j, i]), (X[j, i + 1], Y[j, i + 1], H[j, i + 1]),
                 (X[j + 1, i + 1], Y[j + 1, i + 1], H[j + 1, i + 1]), (X[j + 1, i], Y[j + 1, i], H[j + 1, i])]
            for tri in ((q[0], q[1], q[2]), (q[0], q[2], q[3])):
                p = np.array(tri)
                n = np.cross(p[1] - p[0], p[2] - p[0])
                a, b = -n[0] / n[2], -n[1] / n[2]
                g.append(math.hypot(a, b))
                w.append(abs(n[2]) / 2)
    return np.array(g), np.array(w)


# ----------------------------------------------------------------------------------- ground displacement (D_g)
DG_MAX = 0.30            # ESTIMATE [E], DESIGN_TERR3 3.3 dg_max


def displacement_over_area(xs, ys, Z, z_road, width, s_stations=None, step_s=1.0, edge_pts=True):
    """D_g = max |z_r(t) - B_obs(s,t)| over the supported area of the strip: field-node lattice inside the strip, the strip
    edge lines, and points BETWEEN stations (default: every 1 m along s).  z_road(t) is the corridor height law
    (function of the lateral offset t only, height relative to the centreline)."""
    rows = np.arange(ys[0], ys[-1] + 1e-9, step_s) if s_stations is None else np.asarray(s_stations, float)
    ts = np.unique(np.concatenate([np.arange(-math.floor(width / 2), math.floor(width / 2) + 1, 1.0),
                                   [-width / 2, width / 2] if edge_pts else []]))
    ts = ts[np.abs(ts) <= width / 2 + 1e-9]
    X, Y = np.meshgrid(ts, rows)
    dz = np.abs(z_road(X) - bilinear(xs, ys, Z, X, Y))
    return float(dz.max())


# --------------------------------------------------------------- DESIGN_TERR3 rule text as pure functions (S1a inputs)
def bilinear_centre_on_triangulation(c00, c10, c11, c01, diagonal):
    """Centre height of the PL interpolant of the 4 corner heights of one cell for a chosen diagonal:
    'sw_ne' (c00-c11) -> mean(c00, c11); 'se_nw' (c10-c01) -> mean(c10, c01).  The bilinear value is the mean of all 4."""
    return 0.5 * (c00 + c11) if diagonal == "sw_ne" else 0.5 * (c10 + c01)


def g7_source_supported(g_long_signed, g_src, g_cross, law, tol_long=0.02, tol_cross=0.01):
    """DESIGN_TERR3.md 6.3 bucket S, AS WRITTEN: 'g_long <= g_src(window) + 0.02 and g_cross <= law + 0.01'."""
    return g_long_signed <= g_src + tol_long and g_cross <= law + tol_cross


def g1_area_within_tolerance(missing_m2, boundary_length_m, tol_m=0.02):
    """DESIGN_TERR3.md 6.2 G1, AS WRITTEN: 'missing = F_I \\ D ... each <= chord tolerance x boundary length (0.02 m)'."""
    return missing_m2 <= tol_m * boundary_length_m
