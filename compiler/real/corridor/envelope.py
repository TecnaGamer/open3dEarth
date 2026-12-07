"""Earthwork envelope as ONE order-independent height law (DESIGN_TERR3 3.5), pure functions.

Inputs are a SET of contributors (platform-edge Segments and clearance Caps); the result depends only on the set (all inputs are
canonically sorted by id, slopes are decided as set functions of the INITIAL slopes, evaluation is max/min/clamp).

  F_i(p) = z_i(p) - mf_i d_i(p)      C_i(p) = z_i(p) + mc_i d_i(p)      active iff d_i(p) <= d_max and p on the outward side
  H0 = min(max(B, max_i F_i), min_i C_i)          U_k(p) = z_under_k(q) - gap + m_u,k * dist(p, outline_k)    (q = nearest outline point)
  H  = min(H0, min_k U_k)  with cap k active iff dist(p, outline_k) <= d_max.

Deviations from DESIGN_TERR3 rev 2 text (each is a finding for the design, see handoff):
 * The clearance cap does NOT jump to +inf at the deck outline (R-TERR3b finding 1): U_k grows with slope m_u beyond the outline and
   is dropped only at d_max, where the cap must satisfy a "cap daylight" condition U_k >= H0 on the whole reach boundary, else the
   cap slope is escalated to the 1:10 batter, else ENVELOPE_NO_CLOSURE for that cap.
 * Daylight / cap-daylight are checked on the DENSE arc-length sampling of the true reach boundary (stadium / offset outline,
   curved at the ends), not at field-cell crossings.  An optional Lipschitz constant makes the check conservative (sampling error
   <= (L_B + |grade|) ds / 2).  Without it the check is a dense-sample test, not a certificate (HYPOTHESIS-level for rough B).
 * Pair conflict is evaluated exactly (concave maximisation, nested ternary search) not on a 41-point sampling.
"""
from __future__ import annotations

import dataclasses
import math
from dataclasses import dataclass, field

import numpy as np

M_DEFAULT = 0.67           # 1:1.5 [E]
M_W = 10.0                 # wall batter 1:10 [E]
TOL_Z = 0.002              # daylight tolerance, z_tol of REF-2
Q_XY = 1e-3                # coordinate snap (1 mm)
Q_Z = 1e-4                 # height quantisation (0.1 mm)
CONFLICT_EPS = 1e-9


@dataclass(frozen=True)
class Segment:
    id: str
    a: tuple
    za: float
    b: tuple
    zb: float
    side: int = +1                  # outward normal = side * left-normal(a->b)
    mf: float = M_DEFAULT
    mc: float = M_DEFAULT
    route: str = ""


@dataclass(frozen=True, eq=False)
class Cap:
    id: str
    outline: tuple                  # polygon vertices (deck outline)
    z_under: object                 # callable (n,2) -> underside heights
    gap: float = 0.5
    m_u: float = M_DEFAULT


@dataclass(frozen=True)
class NoClosure:
    code: str
    component: tuple
    reason: str
    fallback: str = "legacy_path"


@dataclass
class Solution:
    segments: list                  # closed AND failed segments with final slopes, sorted by id
    caps: list
    no_closure: list
    d_max: float
    cap_contacts: list = field(default_factory=list)

    def removed_ids(self):
        return {i for n in self.no_closure for i in n.component}


# ------------------------------------------------------------------------------------------------ geometry
def _q(seg: Segment) -> Segment:
    r = lambda v: round(v / Q_XY) * Q_XY
    z = lambda v: round(v / Q_Z) * Q_Z
    return dataclasses.replace(seg, a=(r(seg.a[0]), r(seg.a[1])), b=(r(seg.b[0]), r(seg.b[1])), za=z(seg.za), zb=z(seg.zb))


def _foot(P, seg):
    a = np.asarray(seg.a, float); b = np.asarray(seg.b, float)
    d = b - a
    L2 = float(d @ d)
    u = np.clip(((P - a) @ d) / L2, 0.0, 1.0) if L2 > 0 else np.zeros(len(P))
    Q = a + u[:, None] * d
    r = P - Q
    return u, np.hypot(r[:, 0], r[:, 1])


def dist_to_segment(P, seg):
    return _foot(np.asarray(P, float).reshape(-1, 2), seg)[1]


def _outward(P, seg):
    """signed offset toward the outward side (>= 0 : on the outward side of the edge line)."""
    a = np.asarray(seg.a, float); d = np.asarray(seg.b, float) - a
    left = np.array([-d[1], d[0]]) / math.hypot(*d)
    return seg.side * ((P - a) @ left)


def _seg_seg_dist(s1, s2):
    p, q, r, s = map(lambda v: np.asarray(v, float), (s1.a, s1.b, s2.a, s2.b))
    def cross(u, v): return u[0] * v[1] - u[1] * v[0]
    d1, d2 = q - p, s - r
    den = cross(d1, d2)
    if den != 0:
        t = cross(r - p, d2) / den; u = cross(r - p, d1) / den
        if 0 <= t <= 1 and 0 <= u <= 1:
            return 0.0
    c = np.array([p, q, r, s])
    return float(min(dist_to_segment(c[:2], s2).min(), dist_to_segment(c[2:], s1).min()))


# ------------------------------------------------------------------------------------- pair conflict (exact)
def _tmax(f, lo=0.0, hi=1.0, it=70):
    for _ in range(it):
        m1 = lo + (hi - lo) / 3.0; m2 = hi - (hi - lo) / 3.0
        if f(m1) < f(m2):
            lo = m1
        else:
            hi = m2
    x = 0.5 * (lo + hi)
    return f(x)


def conflict_margin(si: Segment, sj: Segment, m: float) -> float:
    """max over q_i on i, q_j on j of z(q_i) - z(q_j) - m |q_i - q_j|  (concave in (u, v): exact by nested ternary search)."""
    ax, ay = si.a; bx, by = si.b; cx, cy = sj.a; dx, dy = sj.b
    def g(u, v):
        return ((si.za + u * (si.zb - si.za)) - (sj.za + v * (sj.zb - sj.za))
                - m * math.hypot(ax + u * (bx - ax) - cx - v * (dx - cx), ay + u * (by - ay) - cy - v * (dy - cy)))
    return _tmax(lambda u: _tmax(lambda v: g(u, v), it=45), it=45)


def pair_conflicts(i: Segment, j: Segment, mf_i=None, mc_j=None) -> bool:
    m = min(i.mf if mf_i is None else mf_i, j.mc if mc_j is None else mc_j)
    if max(i.za, i.zb) - min(j.za, j.zb) - m * (0.0 if i is j else _seg_seg_dist(i, j)) <= CONFLICT_EPS:
        return False                                 # cheap exact upper bound
    return conflict_margin(i, j, m) > CONFLICT_EPS


# ---------------------------------------------------------------------------------- reach boundary sampling
def _reach_candidates(edges, d, ds):
    pts = []
    ends = {}
    for a, b in edges:
        a = np.asarray(a, float); b = np.asarray(b, float)
        v = b - a; L = float(np.hypot(*v)); n = np.array([-v[1], v[0]]) / L
        k = max(int(math.ceil(L / ds)), 1)
        u = np.linspace(0, 1, k + 1)[:, None]
        for sgn in (1, -1):
            pts.append(a + sgn * d * n + u * v)
        ends[tuple(np.round(a, 9))] = a; ends[tuple(np.round(b, 9))] = b
    for c in ends.values():
        m = max(int(math.ceil(2 * math.pi * d / ds)), 16)
        th = np.linspace(0, 2 * math.pi, m, endpoint=False)
        pts.append(c + d * np.stack([np.cos(th), np.sin(th)], 1))
    return np.vstack(pts)


def _dist_edges(P, edges):
    best = np.full(len(P), np.inf)
    for a, b in edges:
        s = Segment("", tuple(a), 0.0, tuple(b), 0.0)
        best = np.minimum(best, _foot(P, s)[1])
    return best


def reach_boundary_samples(seg: Segment, d_max: float, ds: float = 0.05):
    """Dense samples of the outward half of the d_max stadium boundary of one segment (offset line + end arcs)."""
    seg = _q(seg)
    P = _reach_candidates([(seg.a, seg.b)], d_max, ds)
    keep = (np.abs(dist_to_segment(P, seg) - d_max) < 1e-6) & (_outward(P, seg) >= -1e-9)
    return P[keep]


def _in_poly(P, poly):
    poly = np.asarray(poly, float); x, y = P[:, 0], P[:, 1]
    inside = np.zeros(len(P), bool)
    n = len(poly)
    for k in range(n):
        x1, y1 = poly[k]; x2, y2 = poly[(k + 1) % n]
        c = ((y1 > y) != (y2 > y)) & (x < (x2 - x1) * (y - y1) / (y2 - y1 + 1e-300) + x1)
        inside ^= c
    return inside


def _poly_edges(poly):
    return [(poly[k], poly[(k + 1) % len(poly)]) for k in range(len(poly))]


def cap_reach_samples(cap: Cap, d: float, ds: float = 0.05):
    ed = _poly_edges(cap.outline)
    P = _reach_candidates(ed, d, ds)
    keep = (np.abs(_dist_edges(P, ed) - d) < 1e-6) & ~_in_poly(P, cap.outline)
    return P[keep]


def crossing_samples(seg: Segment, d_max: float, xs, ys):
    """What the rev-2 text samples: the reach boundary ONLY where it crosses field cell lines x in xs / y in ys (test control)."""
    seg = _q(seg)
    out = []
    a = np.asarray(seg.a, float); b = np.asarray(seg.b, float)
    v = b - a; L = math.hypot(*v); n = np.array([-v[1], v[0]]) / L
    for sgn in (1, -1):
        p0, p1 = a + sgn * d_max * n, b + sgn * d_max * n
        for xv in xs:
            if min(p0[0], p1[0]) <= xv <= max(p0[0], p1[0]) and p1[0] != p0[0]:
                t = (xv - p0[0]) / (p1[0] - p0[0]); out.append(p0 + t * (p1 - p0))
        for yv in ys:
            if min(p0[1], p1[1]) <= yv <= max(p0[1], p1[1]) and p1[1] != p0[1]:
                t = (yv - p0[1]) / (p1[1] - p0[1]); out.append(p0 + t * (p1 - p0))
    for c in (a, b):
        for xv in xs:
            if abs(xv - c[0]) <= d_max:
                for sg in (1, -1):
                    out.append(np.array([xv, c[1] + sg * math.sqrt(max(d_max ** 2 - (xv - c[0]) ** 2, 0.0))]))
        for yv in ys:
            if abs(yv - c[1]) <= d_max:
                for sg in (1, -1):
                    out.append(np.array([c[0] + sg * math.sqrt(max(d_max ** 2 - (yv - c[1]) ** 2, 0.0)), yv]))
    P = np.array(out).reshape(-1, 2)
    keep = (np.abs(dist_to_segment(P, seg) - d_max) < 1e-6) & (_outward(P, seg) >= -1e-9)
    return P[keep]


# ------------------------------------------------------------------------------------------- evaluation
def _cone_terms(seg, P, d_max):
    u, d = _foot(P, seg)
    z = seg.za + u * (seg.zb - seg.za)
    act = (d <= d_max + 1e-12) & (_outward(P, seg) >= 0.0)
    return z - seg.mf * d, z + seg.mc * d, act


def bounds(sol: Solution, P):
    """(F_R, C_R) over the CLOSED contributors (those not in a NO_CLOSURE component); -inf/+inf where none is active."""
    P = np.asarray(P, float).reshape(-1, 2)
    gone = sol.removed_ids()
    F = np.full(len(P), -np.inf); C = np.full(len(P), np.inf)
    for s in sol.segments:
        if s.id in gone:
            continue
        f, c, act = _cone_terms(s, P, sol.d_max)
        F = np.where(act, np.maximum(F, f), F)
        C = np.where(act, np.minimum(C, c), C)
    return F, C


def _poly_dist(P, poly):
    return _dist_edges(P, _poly_edges(poly))


def _cap_U(cap: Cap, P):
    """(U, dist) : underside - gap at the nearest outline point (itself inside) + m_u * dist."""
    inside = _in_poly(P, cap.outline)
    ed = _poly_edges(cap.outline)
    best = np.full(len(P), np.inf); Q = P.copy()
    for a, b in ed:
        a = np.asarray(a, float); b = np.asarray(b, float); v = b - a
        u = np.clip(((P - a) @ v) / float(v @ v), 0, 1)
        F = a + u[:, None] * v
        dd = np.hypot(*(P - F).T)
        m = dd < best
        best = np.where(m, dd, best); Q[m] = F[m]
    dist = np.where(inside, 0.0, best)
    Q = np.where(inside[:, None], P, Q)
    zu = np.broadcast_to(np.asarray(cap.z_under(Q), float), (len(P),))
    return zu - cap.gap + cap.m_u * dist, dist


def evaluate(sol: Solution, P, B):
    """(H, legacy_mask).  legacy_mask marks points influenced by a NO_CLOSURE component (they read the baseline B there)."""
    P = np.asarray(P, float).reshape(-1, 2)
    gone = sol.removed_ids()
    F, C = bounds(sol, P)
    H = np.minimum(np.maximum(B(P), F), C)
    for cap in sol.caps:
        U, dist = _cap_U(cap, P)
        if cap.id in gone:
            continue
        H = np.where(dist <= sol.d_max + 1e-12, np.minimum(H, U), H)
    legacy = np.zeros(len(P), bool)
    for s in sol.segments:
        if s.id in gone:
            _, d = _foot(P, s)
            legacy |= (d <= sol.d_max + 1e-12) & (_outward(P, s) >= 0.0)
    for cap in sol.caps:
        if cap.id in gone:
            legacy |= _cap_U(cap, P)[1] <= sol.d_max + 1e-12
    return H, legacy


# ------------------------------------------------------------------------------------------------ solve
def _group(failing, links, segs):
    """connected components over failing ids + conflict partners, then expanded along shared vertices (contiguous edge runs)."""
    ids = sorted({i for i in failing} | {j for l in links for j in l})
    parent = {i: i for i in ids}
    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]; x = parent[x]
        return x
    for l in links:
        l = sorted(l)
        for j in l[1:]:
            parent[find(j)] = find(l[0])
    by = {s.id: s for s in segs}
    verts = {}
    for s in segs:
        for v in (s.a, s.b):
            verts.setdefault(v, []).append(s.id)
    grown = set(ids)
    todo = [i for i in ids if i in by]
    while todo:
        i = todo.pop()
        for v in (by[i].a, by[i].b):
            for j in verts[v]:
                if j not in grown:
                    grown.add(j); parent.setdefault(j, j); parent[find(j)] = find(i); todo.append(j)
    comp = {}
    for i in grown:
        comp.setdefault(find(i), set()).add(i)
    return [tuple(sorted(c)) for c in sorted(comp.values(), key=lambda c: sorted(c))]


def solve(segments, caps, B, d_max=8.0, ds=0.05, lipschitz=None, m_w=M_W):
    """Decide slopes as a SET function of the contributors, verify, and declare ENVELOPE_NO_CLOSURE where closure fails."""
    segs = sorted((_q(s) for s in segments), key=lambda s: s.id)
    caps = sorted(caps, key=lambda c: c.id)
    ids = [s.id for s in segs] + [c.id for c in caps]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate contributor id")
    init = {s.id: s for s in segs}
    # (4.1-4.4a) pair conflicts over the INITIAL slopes -> escalate upper fill / lower cut (one pass; incl. own grade i == j)
    up = set(); lo = set()
    for i in segs:
        for j in segs:
            if pair_conflicts(i, j):
                up.add(i.id); lo.add(j.id)
    cur = {s.id: dataclasses.replace(s, mf=m_w if s.id in up else s.mf, mc=m_w if s.id in lo else s.mc) for s in segs}
    # (4.4b) daylight on the dense reach boundary, escalate the failing slope
    def daylight(cur):
        bad = {}
        for s in (cur[k] for k in sorted(cur)):
            P = reach_boundary_samples(s, d_max, ds)
            if len(P) == 0:
                continue
            u, d = _foot(P, s)
            z = s.za + u * (s.zb - s.za)
            grade = abs(s.zb - s.za) / max(math.dist(s.a, s.b), 1e-12)
            margin = (lipschitz + grade) * ds / 2.0 if lipschitz is not None else 0.0
            b = B(P)
            fail_f = bool(np.max((z - s.mf * d) - b) > TOL_Z - margin)
            fail_c = bool(np.max(b - (z + s.mc * d)) > TOL_Z - margin)
            if fail_f or fail_c:
                bad[s.id] = (fail_f, fail_c)
        return bad
    bad = daylight(cur)
    for i, (ff, fc) in bad.items():
        cur[i] = dataclasses.replace(cur[i], mf=m_w if ff else cur[i].mf, mc=m_w if fc else cur[i].mc)
    # (4.5) verification with the final slopes
    fail_reason = {}
    links = []
    for i in segs:
        for j in segs:
            if pair_conflicts(cur[i.id], cur[j.id]):
                fail_reason.setdefault(i.id, set()).add("conflict")
                fail_reason.setdefault(j.id, set()).add("conflict")
                links.append((i.id, j.id))
    for i, (ff, fc) in daylight(cur).items():
        fail_reason.setdefault(i, set()).add("daylight")
    no_closure = []
    for comp in (_group(sorted(fail_reason), links, list(cur.values())) if fail_reason else []):
        why = sorted({r for i in comp for r in fail_reason.get(i, ())}) or ["adjacent_run"]
        no_closure.append(NoClosure("ENVELOPE_NO_CLOSURE", comp, "+".join(why) + " not closed with 1:%g batter" % m_w))
    sol = Solution([cur[k] for k in sorted(cur)], list(caps), no_closure, d_max)
    # caps: dense reach boundary condition U >= H0 (no jump where the cap is dropped), then escalate m_u, then declare
    def cap_ok(c):
        P = cap_reach_samples(c, d_max, ds)
        if len(P) == 0:
            return True
        tmp = Solution(sol.segments, [c], no_closure, d_max)
        F, C = bounds(tmp, P)
        H0 = np.minimum(np.maximum(B(P), F), C)
        U, _ = _cap_U(c, P)
        margin = (lipschitz + c.m_u) * ds / 2.0 if lipschitz is not None else 0.0
        return bool(np.max(H0 - U) <= TOL_Z - margin)
    final_caps = []
    for c in caps:
        if not cap_ok(c):
            c = dataclasses.replace(c, m_u=m_w)
            if not cap_ok(c):
                sol.no_closure.append(NoClosure("ENVELOPE_NO_CLOSURE", (c.id,), "cap_reach not closed with 1:%g batter" % m_w))
        final_caps.append(c)
    sol.caps = final_caps
    # cap contacts: a platform-edge vertex above the cap surface (BRG-3 contact rule decides)
    gone = sol.removed_ids()
    for c in final_caps:
        if c.id in gone:
            continue
        for s in sol.segments:
            if s.id in gone:
                continue
            for p, z in ((s.a, s.za), (s.b, s.zb)):
                U, _ = _cap_U(c, np.array([p], float))
                if U[0] < z - 1e-9:
                    sol.cap_contacts.append((s.id, c.id, float(z - U[0])))
    sol.cap_contacts.sort()
    return sol
