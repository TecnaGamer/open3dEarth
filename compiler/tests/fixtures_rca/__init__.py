"""Permanent review counterexample fixtures for the exact ownership gate (ADR-reassessment 1a acceptance).

Geometry is written in local ENU metres on the exact 0/1 ENU frame at lat 0, lon 0 (E=+Y, N=+Z, U=+X), where a
local offset of k quanta is exactly k quanta of ECEF, so every fixture is exact in the shipped integer quanta.
Sources: reviews/M0-review.md R03; reviews/M0-review-2.md B, C, D; ADR-reassessment section 1a.
"""
from __future__ import annotations

import numpy as np

from compiler import coordinates as C
from compiler.ownership_exact import Claim, Crossing

QPM = 2 ** 17                                    # quanta per metre
A_Q = int(C.WGS84_A) * QPM
FRAME = C.LocalFrame((A_Q, 0, 0), tuple(float(v).hex() for v in (0.0, 1.0, 0.0, 0.0, 0.0, 1.0, 1.0, 0.0, 0.0)))


def q(m) -> int:
    return int(round(m * QPM))


def claim_q(owner, cls, tris_q, frame=FRAME) -> Claim:
    """tris_q: (m,3,3) local (e, n, u) in integer quanta -> Claim with int64 ECEF quanta (exact)."""
    t = np.asarray(tris_q, np.int64).reshape(-1, 3)
    uniq, inv = np.unique(t, axis=0, return_inverse=True)
    o = np.asarray(frame.origin_q, np.int64)
    pos = o + uniq[:, [2, 0, 1]]                 # ECEF offset = (u, e, n) on this frame
    return Claim(owner, cls, pos.astype(np.int64), inv.reshape(-1, 3).astype(np.int64))


def claim_m(owner, cls, tris_m) -> Claim:
    return claim_q(owner, cls, np.vectorize(q)(np.asarray(tris_m, np.float64)))


def rect(x0, y0, x1, y1, z=0.0):
    """Two triangles (CCW from above) of a horizontal rectangle, metres."""
    return [[(x0, y0, z), (x1, y0, z), (x1, y1, z)], [(x0, y0, z), (x1, y1, z), (x0, y1, z)]]


def cells(x0, y0, x1, y1, n, z=0.0):
    """Rectangle triangulated into n x n cells."""
    xs, ys = np.linspace(x0, x1, n + 1), np.linspace(y0, y1, n + 1)
    out = []
    for i in range(n):
        for j in range(n):
            out += rect(xs[i], ys[j], xs[i + 1], ys[j + 1], z)
    return out


def wall(x0, x1, y, z0, z1, facing):
    """Vertical wall in the plane n = y between e = x0..x1, u = z0..z1; facing +1 normal -n, -1 normal +n."""
    a, b, c, d = (x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)
    t = [[a, b, c], [a, c, d]]
    return t if facing > 0 else [[p[0], p[2], p[1]] for p in t]


# ---- must FAIL ------------------------------------------------------------------------------------------------------
def r03_coplanar_2cm():
    return [claim_m("f-a", "road", rect(0, 0, 0.02, 0.02)), claim_m("f-b", "road", rect(0, 0, 0.02, 0.02))], []


def r03_vertical_same_facing():
    return [claim_m("f-a", "building", wall(0, 10, 0, 0, 5, +1)),
            claim_m("f-b", "building", wall(2, 12, 0, 0, 5, +1))], []


def r03_opposite_order():
    a = rect(0, 0, 10, 10, 0) + rect(50, 0, 60, 10, 0)
    b = rect(0, 0, 10, 10, 5) + rect(50, 0, 60, 10, -5)
    return [claim_m("f-a", "road", a), claim_m("f-b", "road", b)], []


def r2b_strip():
    return [claim_m("f-a", "road", rect(0, 0, 1, 0.004)), claim_m("f-b", "road", rect(0, 0, 1, 0.004))], []


def r2b_cells():
    return [claim_m("f-a", "road", rect(0, 0, 1, 1)), claim_m("f-b", "terrain", cells(0, 0, 1, 1, 100))], []


def r2b_stack_plus_patch():
    upper = rect(0, 0, 1, 1, 5) + rect(3, 3, 3.03, 3.03, 0)
    lower = rect(0, 0, 1, 1, 0) + rect(3, 3, 3.03, 3.03, 0)
    return ([claim_m("f-deck", "bridge_deck", upper), claim_m("f-road", "road", lower)],
            [Crossing("f-deck", "f-road", 1000, "rel-1")])


def r2c_band():
    upper = rect(0.04, 0, 10, 10, 5) + rect(0, 0, 0.04, 10, 0)
    return ([claim_m("f-deck", "bridge_deck", upper), claim_m("f-road", "road", rect(0, 0, 10, 10, 0))],
            [Crossing("f-deck", "f-road", 1000, "rel-1")])


def r2d_tiny_triangle():
    """Claim b: one large triangle far away plus one 1.28e-6 m^2 triangle coincident with claim a."""
    s = 0.0016                                    # legs 1.6 mm -> area 1.28e-6 m^2
    b = [[(100, 100, 0), (110, 100, 0), (100, 110, 0)], [(5, 5, 0), (5 + s, 5, 0), (5, 5 + s, 0)]]
    return [claim_m("f-a", "road", rect(0, 0, 10, 10)), claim_m("f-b", "road", b)], []


def steep_flat_straddle():
    """Two near-coincident planes through the hinge line u = 0, n = 0, tilted 59.5 deg (F) and 60.5 deg (S) from
    up, both facing the same way: angle between normals 1 deg < alpha."""
    out = []
    for owner, deg in (("f-a", 59.5), ("f-b", 60.5)):
        t = np.radians(deg)                             # tilt of the plane (and of its normal) from up
        d = np.array([0.0, np.cos(t), -np.sin(t)])      # in-plane direction perpendicular to the hinge (n, u)
        p = lambda e, s: (e, s * d[1], s * d[2])        # noqa: E731
        out.append(claim_m(owner, "terrain", [[p(0, 0), p(10, 0), p(10, 4)], [p(0, 0), p(10, 4), p(0, 4)]]))
    return out, []


def tjunction_sliver():
    """b has a vertex 1 quantum inside a's edge: a sliver of width 1 quantum at equal height."""
    a = [[(0, 0, 0), (q(1), 0, 0), (q(1), q(1), 0)], [(0, 0, 0), (q(1), q(1), 0), (0, q(1), 0)]]
    m = (q(1) - 1, q(0.5), 0)
    b = [[(q(1), 0, 0), (q(2), 0, 0), m], [m, (q(2), 0, 0), (q(2), q(1), 0)], [m, (q(2), q(1), 0), (q(1), q(1), 0)]]
    return [claim_q("f-a", "road", a), claim_q("f-b", "terrain", b)], []


MUST_FAIL = {  # name -> required error codes (subset)
    "r03_coplanar_2cm": {"DOUBLE_OWNERSHIP"},
    "r03_vertical_same_facing": {"DOUBLE_OWNERSHIP"},
    "r03_opposite_order": {"INCONSISTENT_STACK_ORDER"},
    "r2b_strip": {"DOUBLE_OWNERSHIP"},
    "r2b_cells": {"DOUBLE_OWNERSHIP"},
    "r2b_stack_plus_patch": {"DOUBLE_OWNERSHIP", "COLLAPSED_STACKED_CROSSING"},
    "r2c_band": {"DOUBLE_OWNERSHIP", "COLLAPSED_STACKED_CROSSING"},
    "r2d_tiny_triangle": {"DOUBLE_OWNERSHIP"},
    "steep_flat_straddle": {"DOUBLE_OWNERSHIP"},
    "tjunction_sliver": {"DOUBLE_OWNERSHIP"},
}


# ---- must PASS ------------------------------------------------------------------------------------------------------
def shared_edge_contact():
    """Adjacent squares; b has an extra vertex exactly ON the shared edge (exact zero orientation)."""
    a = [[(0, 0, 0), (q(1), 0, 0), (q(1), q(1), 0)], [(0, 0, 0), (q(1), q(1), 0), (0, q(1), 0)]]
    m = (q(1), q(0.5), 0)
    b = [[(q(1), 0, 0), (q(2), 0, 0), m], [m, (q(2), 0, 0), (q(2), q(1), 0)], [m, (q(2), q(1), 0), (q(1), q(1), 0)]]
    return [claim_q("f-a", "road", a), claim_q("f-b", "terrain", b)], []


def party_walls():
    return [claim_m("f-a", "building", wall(0, 10, 0, 0, 5, +1)),
            claim_m("f-b", "building", wall(0, 10, 0, 0, 7, -1))], []


def declared_deck():
    return ([claim_m("f-deck", "bridge_deck", rect(0, 0, 10, 10, 6.5)), claim_m("f-road", "road", rect(0, 0, 10, 10))],
            [Crossing("f-deck", "f-road", 4500, "rel-1")])


MUST_PASS = ("shared_edge_contact", "party_walls", "declared_deck")


# ---- M1-fix: reviews/M1-review.md LOCAL-MEASURED reproductions (permanent) -------------------------------------------
M1R01_N = 158228532


def m1r01_cancellation_flat_steep():
    """M1-R01: a flat triangle (exact normal direction ~ (-12, 0, 7): tilt 59.7 deg) whose float normal cancels to
    'horizontal', overlapping a same-facing steep triangle (normal ~ (-7, 0, 4): tilt 60.3 deg) within alpha. The old
    float tilt prefilter dropped the flat triangle from the mixed broad phase: OK with zero steep candidates."""
    n = M1R01_N
    a = claim_q("f-a", "road", [[(0, 0, 0), (7 * n, n - 1, 12 * n), (7 * (n + 1), n, 12 * (n + 1))]])
    b = claim_q("f-b", "road", [[(-400, -500, -700), (400, -500, 700), (400, 500, 700)]])
    return [a, b], []


MUST_FAIL["m1r01_cancellation_flat_steep"] = {"DOUBLE_OWNERSHIP"}


def m1r08_skinny_stack(dz=100000):
    """M1-R08: two identical skinny plan triangles separated by dz quanta (100000 q = 762.9 mm). The old report gave
    min_separation_mm_approx = 0 (rounded normals lost their denominator)."""
    t = [(0, 0, 0), (100000000, 99999999, 0), (100000001, 100000000, 0)]
    return [claim_q("f-a", "road", [t]), claim_q("f-b", "road", [[(x, y, z + dz) for x, y, z in t]])], []
