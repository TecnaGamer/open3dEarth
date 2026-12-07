"""Ground-displacement limit D_g (DESIGN_TERR3 3.3 width promotion blocker), EXACT on the delivered corridor surface
(TERR-3-S1a-2).

D_g(run, side) = max |z_T(p) - B_obs(p)| over the DELIVERED platform triangles T of that half-strip (xsec.platform_triangles:
rows at the run ends and every reference vertex, mitred corners, crossfall included) intersected with the SUPPORTED triangles
of the PL observed field (no NaN node).  Both surfaces are linear on every overlap polygon, so the maximum is attained at an
overlap-polygon vertex: exact, independent of any grid or run partition (max over a union = max of the maxima).
Support is per side: area(T n supported) / area(T) >= MIN_SUPPORT on EVERY side that needs the check, else
WIDTH_UNSUPPORTED (NO_OBSERVED_SUPPORT).  Fallback legacy_path.  The register lists D_g per station interval and side.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from . import plgeom as G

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


def _plane(xy, z):
    A = np.column_stack([np.ones(3), xy])
    return np.linalg.solve(A, z)


def side_displacement(tris, B):
    """(d_g, worst_xy, supported_area, total_area) over delivered triangles [(xy, z)] against the PL field B."""
    best, where = -1.0, None
    sup = tot = 0.0
    for xy, z in tris:
        area = abs(G.poly_area(xy))
        if area <= 0.0:
            continue
        tot += area
        cT = _plane(xy, z)
        lo = xy.min(0); hi = xy.max(0)
        Tb, Cb, ok = B.triangles(lo[0], lo[1], hi[0], hi[1])
        for k in range(len(Tb)):
            if not ok[k]:
                continue
            poly = G.clip_convex(xy, Tb[k])
            if len(poly) < 3:
                continue
            a = abs(G.poly_area(poly))
            if a <= 0.0:
                continue
            sup += a
            V = np.asarray(poly)
            dz = np.abs((cT[0] + V @ cT[1:]) - (Cb[k, 0] + V @ Cb[k, 1:]))
            i = int(np.argmax(dz))
            if dz[i] > best:
                best, where = float(dz[i]), V[i]
    return best, where, sup, tot


def decide(ref, runs, B, limit=DG_MAX, min_support=MIN_SUPPORT):
    if not hasattr(B, "triangles"):
        raise TypeError("B must be a piecewise-linear field (plgeom.PLField / ConstField)")
    out = []
    for run in runs:
        needs = getattr(run, "side_needs", None) or (run.needs_displacement_check,) * 2
        reg, sides, support = [], {}, {}
        for (name, sg), need in zip(SIDES, needs):
            w = run.wl if sg > 0 else run.wr
            if w <= 0:
                continue
            rows = ref.platform_rows(run.s0, run.s1)
            dg_side, where_side, sup_side, tot_side = -1.0, None, 0.0, 0.0
            for r0, r1 in zip(rows[:-1], rows[1:]):
                d, wxy, sa, ta = side_displacement(ref.platform_triangles(sg, w, r0, r1), B)
                sup_side += sa; tot_side += ta
                if d >= 0:
                    reg.append({"s0": r0, "s1": r1, "s": 0.5 * (r0 + r1), "side": name, "d_g": d,
                                "support": sa / ta if ta else 0.0})
                if d > dg_side:
                    dg_side, where_side = d, wxy
            support[name] = sup_side / tot_side if tot_side else 0.0
            sides[name] = (dg_side, where_side, need)
        worst = max(sides.items(), key=lambda kv: kv[1][0], default=None)
        if worst is None or worst[1][0] < 0:
            d_g, wname, ws, wt = math.nan, "", math.nan, math.nan
        else:
            d_g, wname = worst[1][0], worst[0]
            S, T, _ = ref.locate(worst[1][1][None])
            ws, wt = float(S[0]), float(T[0])
        gated = [k for k, v in sides.items() if v[2]]
        sup_total = min(support.values()) if support else 0.0
        if gated and any(support[k] < min_support for k in gated):
            outcome, reason, fb = "WIDTH_UNSUPPORTED", "NO_OBSERVED_SUPPORT", "legacy_path"
        elif gated and any(sides[k][0] > limit for k in gated):
            outcome, reason, fb = "WIDTH_UNSUPPORTED", "D_G_EXCEEDED", "legacy_path"
        elif gated:
            outcome, reason, fb = "SUPPORTED", "D_G_WITHIN_LIMIT", ""
        else:
            outcome, reason, fb = "SUPPORTED", "OBSERVED_WIDTH", ""
        out.append(Decision(run, outcome, reason, d_g, wname, ws, wt, sup_total, fb, reg, support,
                            {k: v[0] for k, v in sides.items()}))
    return out
