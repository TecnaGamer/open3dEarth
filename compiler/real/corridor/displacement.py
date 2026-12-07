"""Ground-displacement limit D_g (DESIGN_TERR3 3.3 width promotion blocker), EXACT on the ONE delivered platform
(TERR-3-S1a-3; DESIGN_KERNEL.md).

The platform is platform.Platform (lattice-snapped rows at reference vertices and real width changes only).  Per side, the
decision UNIT is a maximal station interval of constant half width (Platform.units): a width-neutral record split changes
neither the TIN nor the unit, so D_g, support and promotion are partition-invariant (R-TERR3d).

  D_g(unit, side) = max |z_T(p) - B_obs(p)| over the unit's delivered triangles T intersected with the SUPPORTED baseline
  triangles.  Both are linear on every overlap piece, so the maximum is attained at a piece vertex: T's vertices, baseline
  nodes inside T, and the crossings of T's edges with baseline triangle edges.  Every candidate is a rational point;
  every value is an exact Fraction (lattice units); the comparison with dg_max (30/100 m) is exact.
  support(unit, side) = area(T n supported) / area(T), exact rational: area(T n field) - sum over unsupported baseline
  triangles of area(T n tri); compared with 1/2 exactly.

A run's side needs the check when its side evidence is not OBSERVED (width.py); gated sides read their unit's D_g and support.
A footprint with a fold, an interior overlap or a non-simple face ring (Platform.problems) is FOOTPRINT_INVALID for every run.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from fractions import Fraction as Fr

import numpy as np

from . import kernel as K
from .platform import Platform

DG_MAX = 0.30            # ESTIMATE [E]
MIN_SUPPORT = 0.5        # [E]
SIDES = (("left", +1), ("right", -1))


@dataclass
class Decision:
    run: object
    outcome: str
    reason: str
    d_g: float
    worst_side: str = ""
    worst_s: float = math.nan
    worst_t: float = math.nan
    support_fraction: float = 1.0
    fallback: str = ""
    register: list = field(default_factory=list)
    support: dict = field(default_factory=dict)
    per_side: dict = field(default_factory=dict)
    d_g_exact: object = None          # Fraction (metres) or None
    support_exact: dict = field(default_factory=dict)
    problems: list = field(default_factory=list)


def _tri_z(T, Z, p):
    """Exact plane value of the lattice triangle T (heights Z) at the rational point p."""
    a2 = K.cross(T[0], T[1], T[2])
    w0 = K.cross(p, T[1], T[2]); w1 = K.cross(T[0], p, T[2]); w2 = K.cross(T[0], T[1], p)
    return Fr(w0 * Z[0] + w1 * Z[1] + w2 * Z[2]) / a2


def tri_displacement(T, Z, F: K.ExactField):
    """(max |z_T - z_B| as Fraction in lattice units or None, worst point, supported area2, total area2) for one CCW
    lattice triangle."""
    tot = K.cross(T[0], T[1], T[2])
    cands = [tuple(map(Fr, v)) for v in T]
    if not F.const:
        xs = [v[0] for v in T]; ys = [v[1] for v in T]
        h = F.h
        i0 = max(K.floor_div(min(xs), F.x0, h), 0); i1 = min(K.floor_div(max(xs), F.x0, h) + 1, F.nx - 1)
        j0 = max(K.floor_div(min(ys), F.y0, h), 0); j1 = min(K.floor_div(max(ys), F.y0, h) + 1, F.ny - 1)
        for i in range(i0, i1 + 1):
            for j in range(j0, j1 + 1):
                p = (F.x0 + i * h, F.y0 + j * h)
                if all(K.orient(T[k], T[(k + 1) % 3], p) >= 0 for k in range(3)):
                    cands.append((Fr(p[0]), Fr(p[1])))
        for k in range(3):
            P, Q = T[k], T[(k + 1) % 3]
            V = (Q[0] - P[0], Q[1] - P[1])
            for tau in F.line_breaks(P, V, 0, 1):
                cands.append((P[0] + tau * V[0], P[1] + tau * V[1]))
    best, where = None, None
    for p in cands:
        zt = _tri_z(T, Z, p)
        if F.const:
            vals = [F.zc]
        else:
            vals = []
            for t in F.containing(p):
                pl = F.plane(*t)
                if pl is not None:
                    vals.append(pl[0] + pl[1] * p[0] + pl[2] * p[1])
        for zb in vals:
            d = abs(zt - zb)
            if best is None or d > best:
                best, where = d, p
    sup = tot
    if not F.const:
        sup = _supported_area2(T, F)
    return best, where, sup, tot


def _supported_area2(T, F):
    h = F.h
    box = [(F.x0, F.y0), (F.x0 + (F.nx - 1) * h, F.y0), (F.x0 + (F.nx - 1) * h, F.y0 + (F.ny - 1) * h),
           (F.x0, F.y0 + (F.ny - 1) * h)]
    inside = K.clip_convex([tuple(map(Fr, v)) for v in T], box)
    a = K.area2(inside) if len(inside) >= 3 else 0
    xs = [v[0] for v in T]; ys = [v[1] for v in T]
    i0 = max(K.floor_div(min(xs), F.x0, h), 0); i1 = min(K.floor_div(max(xs), F.x0, h), F.nx - 2)
    j0 = max(K.floor_div(min(ys), F.y0, h), 0); j1 = min(K.floor_div(max(ys), F.y0, h), F.ny - 2)
    if i1 < i0 or j1 < j0:
        return a
    sub = np.asarray(F.B.Z[j0:j1 + 2, i0:i1 + 2], float)
    if np.all(np.isfinite(sub)):
        return a
    for i in range(i0, i1 + 1):
        for j in range(j0, j1 + 1):
            for up in (False, True):
                if F.plane(i, j, up) is None:
                    c = K.clip_convex([tuple(map(Fr, v)) for v in T], list(F.tri_vertices(i, j, up)))
                    if len(c) >= 3:
                        a -= K.area2(c)
    return a


def unit_displacement(pf: Platform, sg, s0, s1, F):
    best, where, sup, tot = None, None, Fr(0), Fr(0)
    for t in pf.triangles(sg, s0, s1):
        d, p, sa, ta = tri_displacement(t["xy"], t["z"], F)
        sup += sa; tot += ta
        if d is not None and (best is None or d > best):
            best, where = d, p
    return best, where, sup, tot


def decide(ref, runs, B, limit=DG_MAX, min_support=MIN_SUPPORT, platform=None):
    if not hasattr(B, "triangles"):
        raise TypeError("B must be a piecewise-linear field (plgeom.PLField / ConstField)")
    runs = sorted(runs, key=lambda r: r.s0)
    pf = platform or Platform(ref, [(r.s0, r.s1, r.wl, r.wr) for r in runs])
    F = K.ExactField(B)
    probs = pf.problems()
    lim = K.ratio(limit) * K.SCALE
    msup = K.ratio(min_support)
    unit_res = {}
    for name, sg in SIDES:
        for (a, b, w) in pf.units(sg):
            unit_res[(sg, a, b)] = unit_displacement(pf, sg, a, b, F)
    out = []
    for run in runs:
        needs = getattr(run, "side_needs", None) or (run.needs_displacement_check,) * 2
        reg, sides, support, sup_ex = [], {}, {}, {}
        for (name, sg), need in zip(SIDES, needs):
            a, b, w = next(u for u in pf.units(sg) if u[0] <= run.s0 and run.s1 <= u[1])
            d, where, sa, ta = unit_res[(sg, a, b)]
            frac = Fr(sa) / ta if ta else Fr(0)
            support[name] = float(frac); sup_ex[name] = frac
            sides[name] = (d, where, need)
            reg.append({"s0": a, "s1": b, "s": 0.5 * (a + b), "side": name,
                        "d_g": float(d) / K.SCALE if d is not None else math.nan, "support": float(frac)})
        known = [(k, v) for k, v in sides.items() if v[0] is not None]
        if known:
            wname, (dw, pw, _) = max(known, key=lambda kv: kv[1][0])
            d_g = float(dw) / K.SCALE
            S, T, _ = ref.locate(np.array([[float(pw[0]) / K.SCALE, float(pw[1]) / K.SCALE]]))
            ws, wt = float(S[0]), float(T[0])
            dex = Fr(dw) / K.SCALE
        else:
            d_g, wname, ws, wt, dex = math.nan, "", math.nan, math.nan, None
        gated = [k for k, v in sides.items() if v[2]]
        if probs:
            outcome, reason, fb = "FOOTPRINT_INVALID", probs[0].split()[0], "legacy_path"
        elif gated and any(sup_ex[k] < msup for k in gated):
            outcome, reason, fb = "WIDTH_UNSUPPORTED", "NO_OBSERVED_SUPPORT", "legacy_path"
        elif gated and any(sides[k][0] is None or sides[k][0] > lim for k in gated):
            outcome, reason, fb = "WIDTH_UNSUPPORTED", "D_G_EXCEEDED", "legacy_path"
        elif gated:
            outcome, reason, fb = "SUPPORTED", "D_G_WITHIN_LIMIT", ""
        else:
            outcome, reason, fb = "SUPPORTED", "OBSERVED_WIDTH", ""
        out.append(Decision(run, outcome, reason, d_g, wname, ws, wt, min(support.values()), fb, reg, support,
                            {k: (float(v[0]) / K.SCALE if v[0] is not None else math.nan) for k, v in sides.items()},
                            dex, sup_ex, probs))
    return out
