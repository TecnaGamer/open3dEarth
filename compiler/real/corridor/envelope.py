"""Earthwork envelope as ONE order-independent height law (DESIGN_TERR3 3.5), with EXACT verification (TERR-3-S1a-2).

  F_i(p) = z_i(foot) - mf_i d_i(p)    C_i(p) = z_i(foot) + mc_i d_i(p)    active on A_i = {d_i <= d_max} n {outward side}
  H0 = min(max(B, max F_i), min C_i)
  U_k(p) = min_{q in D_k} (z_u,k(q) - gap_k + m_u,k |p - q|)   (inf-convolution: continuous, orientation free)   active on K_k
  H = min(H0, min_k U_k)          K_k = conv(D_k) (+) regular octagon of circumradius d_max (polygonal reach)

Verification (see DESIGN_VERIFY.md; B must be a plgeom PLField/ConstField, no sampling parameter exists):
  * pair conflict: exact max of z(q_i) - z(q_j) - m |q_i - q_j| over [0,1]^2 (closed-form candidates), only for pairs whose
    domains may meet (outer-rectangle SAT, conservative) -- spatial grid prefilter first;
  * seams of every segment domain A_i: d_max offset line and the two outward quarter arcs (exact against PL B), and the two
    edge-line extension rays beyond the endpoints (exact; a ray point is accepted where B daylights the cone, where it lies
    inside a platform polygon, or where a retained neighbour sharing that vertex dominates: F_i <= F_j / C_i >= C_j);
  * cap reach: U_k >= max(B, F_i) on every edge of K_k (exact vs B and vs F_i where i's foot is interior; vs F_i in the
    endpoint regimes conservatively with |p - e| >= dist(e, piece));
  * cap contact: exact max of z_edge - U_k along every retained edge.
Slopes: initial pair conflicts escalate (fill of the upper, cut of the lower); then rounds (each a set function of the current
state): a failing seam escalates its failing slope to m_w, or, already at m_w, removes the contributor; a failing cap escalates
m_u, or removes the cap AND every segment whose domain may meet its reach.  Removed contributors form NO_CLOSURE components
(union over shared vertices, conflict links and cap links); evaluate() reads B wherever only removed contributors were active.
"""
from __future__ import annotations

import dataclasses
import math
from dataclasses import dataclass, field

import numpy as np

from . import plgeom as G

M_DEFAULT = 0.67           # 1:1.5 [E]
M_W = 10.0                 # wall batter 1:10 [E]
Q_XY = 1e-3                # coordinate snap (1 mm)
Q_Z = 1e-4                 # height quantisation (0.1 mm)
EPS = G.EPS                # the ONLY tolerance (numerical), m
CONFLICT_EPS = EPS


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


def _canon_ring(poly):
    """CCW, starting at the lexicographically smallest vertex: one representation per point set."""
    p = G.ccw(poly)
    k = min(range(len(p)), key=lambda i: p[i])
    return tuple(p[k:] + p[:k])


@dataclass(frozen=True)
class Cap:
    id: str
    outline: tuple                  # deck footprint polygon (any orientation; canonicalised)
    z_under: object = 0.0           # underside plane: z0 or (z0, gx, gy)  (one planar cap per underside face)
    gap: float = 0.5
    m_u: float = M_DEFAULT

    def __post_init__(self):
        object.__setattr__(self, "outline", _canon_ring(self.outline))
        z = self.z_under
        pl = (float(z), 0.0, 0.0) if np.isscalar(z) else tuple(float(v) for v in z)
        if len(pl) != 3:
            raise ValueError("z_under must be a number or (z0, gx, gy)")
        object.__setattr__(self, "z_under", pl)


@dataclass(frozen=True)
class NoClosure:
    code: str
    component: tuple
    reason: str
    fallback: str = "legacy_path"
    owner: str = ""                 # the record that owns the corridor/legacy seam traces of this component
    seam_with: tuple = ()           # retained segments sharing a vertex with the component (where those traces run)


@dataclass
class Solution:
    segments: list                  # all segments with final slopes, sorted by id
    caps: list
    no_closure: list
    d_max: float
    cap_contacts: list = field(default_factory=list)
    platforms: tuple = ()

    def removed_ids(self):
        return {i for n in self.no_closure for i in n.component}

    def retained_segments(self):
        g = self.removed_ids()
        return [s for s in self.segments if s.id not in g]

    def retained_caps(self):
        g = self.removed_ids()
        return [c for c in self.caps if c.id not in g]


# ------------------------------------------------------------------------------------------------ geometry
def _q(seg: Segment) -> Segment:
    r = lambda v: round(v / Q_XY) * Q_XY
    z = lambda v: round(v / Q_Z) * Q_Z
    return dataclasses.replace(seg, a=(r(seg.a[0]), r(seg.a[1])), b=(r(seg.b[0]), r(seg.b[1])), za=z(seg.za), zb=z(seg.zb))


def _frame(s):
    a = np.asarray(s.a, float); b = np.asarray(s.b, float)
    d = b - a
    L = math.hypot(d[0], d[1])
    if L == 0:
        raise ValueError("degenerate segment %s" % s.id)
    u = d / L
    n = s.side * np.array([-u[1], u[0]])
    return a, b, u, n, L


def _foot(P, s):
    a, b, u, n, L = _frame(s)
    sig = np.clip(((P - a) @ u) / L, 0.0, 1.0)
    Q = a + (sig * L)[:, None] * u
    return sig, np.hypot(*(P - Q).T)


def dist_to_segment(P, seg):
    return _foot(np.asarray(P, float).reshape(-1, 2), seg)[1]


def _outward(P, s):
    a, b, u, n, L = _frame(s)
    return (P - a) @ n


def _active(P, s, D):
    return (_foot(P, s)[1] <= D) & (_outward(P, s) >= 0.0)


def outer_polygon(s, D):
    """Rectangle containing the half-stadium domain A_s (used only for 'may meet' tests: conservative)."""
    a, b, u, n, L = _frame(s)
    return [tuple(a - D * u), tuple(b + D * u), tuple(b + D * u + D * n), tuple(a - D * u + D * n)]


_OCT = [(math.cos(k * math.pi / 4), math.sin(k * math.pi / 4)) for k in range(8)]


def cap_reach_polygon(cap: Cap, D: float):
    return G.convex_hull([(x + D * cx, y + D * cy) for (x, y) in cap.outline for (cx, cy) in _OCT])


def _edges(poly):
    return [(np.asarray(poly[k], float), np.asarray(poly[(k + 1) % len(poly)], float)) for k in range(len(poly))]


# ------------------------------------------------------------------------------------- pair conflict (exact)
def pair_margin(i: Segment, j: Segment, m: float = None) -> float:
    """max over q_i on i, q_j on j of z(q_i) - z(q_j) - m |q_i - q_j|  (exact; closed-form candidates)."""
    m = min(i.mf, j.mc) if m is None else m
    ai, bi = np.asarray(i.a, float), np.asarray(i.b, float)
    aj, bj = np.asarray(j.a, float), np.asarray(j.b, float)
    return G.max_affine_minus_norm(i.za - j.za, i.zb - i.za, -(j.zb - j.za), ai - aj, bi - ai, -(bj - aj), m)


def pair_conflicts(i: Segment, j: Segment, mf_i=None, mc_j=None, d_max=None) -> bool:
    if d_max is not None and i is not j and not G.convex_overlap(outer_polygon(i, d_max), outer_polygon(j, d_max)):
        return False
    m = min(i.mf if mf_i is None else mf_i, j.mc if mc_j is None else mc_j)
    return pair_margin(i, j, m) > CONFLICT_EPS


def pair_candidates(segs, D):
    """Index pairs (p <= q) whose outer rectangles share a 2*D grid cell (spatial prefilter; sorted, deterministic)."""
    cell = 2.0 * D
    buckets = {}
    for k, s in enumerate(segs):
        P = np.asarray(outer_polygon(s, D))
        lo = np.floor(P.min(0) / cell).astype(int); hi = np.floor(P.max(0) / cell).astype(int)
        for cx in range(lo[0], hi[0] + 1):
            for cy in range(lo[1], hi[1] + 1):
                buckets.setdefault((cx, cy), []).append(k)
    out = {(k, k) for k in range(len(segs))}
    for ks in buckets.values():
        for x in range(len(ks)):
            for y in range(x + 1, len(ks)):
                out.add((min(ks[x], ks[y]), max(ks[x], ks[y])))
    return sorted(out)


def _conflicts(segs, cur, cand, D):
    out = []
    for p, q in cand:
        for x, y in (((p, q), (q, p)) if p != q else ((p, p),)):
            si, sj = cur[segs[x].id], cur[segs[y].id]
            if pair_conflicts(si, sj, d_max=D):
                out.append((si.id, sj.id))
    return sorted(set(out))


# ------------------------------------------------------------------------------------------- seam checks
def _piece_bad(B, p0, p1, cone0, cone1, kind, platforms, covers=()):
    """Exact: is there a point of p0->p1 outside every platform, not covered, where the cone violates B?
    fill ('f'): cone > B + EPS; cut ('c'): cone < B - EPS; NaN B counts as a violation.  covers: (lo, hi, g0, g1) in the
    piece parameter: covered where lo <= t <= hi and g0 + g1 t >= -EPS.  Every set involved is a union of intervals whose
    ends are breakpoints, and the cone - B difference is linear between breakpoints, so testing breakpoint values and
    sub-interval midpoints decides exactly."""
    p0 = np.asarray(p0, float); p1 = np.asarray(p1, float)
    extra = []
    for poly in platforms:
        extra += G.segment_poly_params(p0, p1, poly)
    for lo, hi, g0, g1 in covers:
        extra += [lo, hi]
        if g1 != 0.0:
            extra.append(-g0 / g1)
    t, b = G.line_profile(B, p0, p1, extra)
    cone = cone0 + t * (cone1 - cone0)
    viol = (cone - b > EPS) if kind == "f" else (b - cone > EPS)
    viol |= ~np.isfinite(b)
    if not viol.any():
        return False
    if len(t) == 1:
        return True
    mid = 0.5 * (t[:-1] + t[1:])
    free = np.ones(len(mid), bool)
    if platforms:
        Pm = p0 + mid[:, None] * (p1 - p0)
        for poly in platforms:
            free &= ~G.point_in_poly(Pm, poly)
    for lo, hi, g0, g1 in covers:
        free &= ~((mid >= lo) & (mid <= hi) & (g0 + g1 * mid >= -EPS))
    return bool(np.any(free & (viol[:-1] | viol[1:])))


def _quarter(nv, xv):
    tn = math.atan2(nv[1], nv[0]); tx = math.atan2(xv[1], xv[0])
    d = (tx - tn) % (2 * math.pi)
    return tn if abs(d - math.pi / 2) < 1e-6 else tx


def _seam_failures(s, nbr_a, nbr_b, B, D, platforms):
    """(fill_fails, cut_fails) of segment s on the boundary of its active domain (exact; conservative only in that neighbours
    are the sole coverage considered and only rays are exempted inside platforms)."""
    a, b, u, n, L = _frame(s)
    fb = _piece_bad(B, a + D * n, b + D * n, s.za - s.mf * D, s.zb - s.mf * D, "f", platforms)
    cb = _piece_bad(B, a + D * n, b + D * n, s.za + s.mc * D, s.zb + s.mc * D, "c", platforms)
    for e, ze, x in ((a, s.za, -u), (b, s.zb, u)):
        th0 = _quarter(n, x)
        lo, hi = G.arc_minmax(B, e, D, th0, th0 + math.pi / 2)
        if not (math.isfinite(lo) and math.isfinite(hi)):
            return True, True
        fb |= ze - s.mf * D > lo + EPS
        cb |= ze + s.mc * D < hi - EPS
    for e, ze, w, nbrs in ((a, s.za, -u, nbr_a), (b, s.zb, u, nbr_b)):
        covF, covC = [], []
        for j in nbrs:
            aj, bj, uj, nj, Lj = _frame(j)
            if tuple(aj) == tuple(e):
                o, zje, zo = bj, j.za, j.zb
            else:
                o, zje, zo = aj, j.zb, j.za
            if float(w @ nj) < -1e-12:                      # j inactive on this ray (wrong side of j's line)
                continue
            de = (o - e) / Lj
            c = float(w @ de); sn = abs(w[0] * de[1] - w[1] * de[0])
            if c <= 0.0:
                kF, kC, hi_t = -j.mf, j.mc, 1.0
            else:
                gr = (zo - zje) * c / Lj
                kF, kC, hi_t = gr - j.mf * sn, gr + j.mc * sn, min(1.0, Lj / (c * D))
            covF.append((0.0, hi_t, zje - ze, (kF + s.mf) * D))       # F_j - F_i >= 0
            covC.append((0.0, hi_t, ze - zje, (s.mc - kC) * D))       # C_i - C_j >= 0
        fb |= _piece_bad(B, e, e + D * w, ze, ze - s.mf * D, "f", platforms, covF)
        cb |= _piece_bad(B, e, e + D * w, ze, ze + s.mc * D, "c", platforms, covC)
    return bool(fb), bool(cb)


# ------------------------------------------------------------------------------------------------------- caps
def cap_U(cap: Cap, P):
    """U_k(p) = min_{q in D} (z_u(q) - gap + m_u |p - q|), exact (min of the inside term and per-edge closed-form minima)."""
    P = np.asarray(P, float).reshape(-1, 2)
    z0, gx, gy = cap.z_under
    g = np.array([gx, gy])
    best = np.full(len(P), np.inf)
    for A, Bo in _edges(cap.outline):
        Qe = Bo - A
        best = np.minimum(best, -G.max1d(-(z0 + g @ A), -(g @ Qe), A - P, Qe, cap.m_u))
    ins = G.point_in_poly(P, cap.outline)
    best = np.where(ins, np.minimum(best, z0 + P @ g), best)
    return best - cap.gap


def _cone_pieces_on_line(s, P0, P1, D):
    """Upper bounds of F_s along P0 + t (P1 - P0), t in [0,1], where s is active: [(lo, hi, f0, f1)] with F_s <= f0 + f1 t.
    Interior-foot regime: exact (F_s is affine there).  Endpoint regimes: z_e - mf dist(e, piece) (conservative)."""
    a, b, u, n, L = _frame(s)
    P0 = np.asarray(P0, float); d = np.asarray(P1, float) - P0
    s0, s1 = float((P0 - a) @ u) / L, float(d @ u) / L
    o0, o1 = float((P0 - a) @ n), float(d @ n)
    half = G.linear_interval(o0, o1, 0.0, math.inf)
    out = []
    I = G.intersect((0.0, 1.0), half, G.linear_interval(s0, s1, 0.0, 1.0), G.linear_interval(o0, o1, -math.inf, D))
    if I is not None:
        dz = s.zb - s.za
        out.append((I[0], I[1], s.za + s0 * dz - s.mf * o0, s1 * dz - s.mf * o1))
    for e, ze, rng in ((a, s.za, (-math.inf, 0.0)), (b, s.zb, (1.0, math.inf))):
        J = G.intersect((0.0, 1.0), half, G.linear_interval(s0, s1, *rng), G.line_interval_disk(P0, d, e, D))
        if J is None:
            continue
        q0, q1 = P0 + J[0] * d, P0 + J[1] * d
        w = q1 - q0
        tt = 0.0 if float(w @ w) == 0 else min(max(float((e - q0) @ w) / float(w @ w), 0.0), 1.0)
        dmin = float(np.hypot(*(q0 + tt * w - e)))
        out.append((J[0], J[1], ze - s.mf * dmin, 0.0))
    return out


def _cap_fail(cap: Cap, segs, B, D):
    """Exact/conservative test of U_k >= max(B, F_i) on every edge of the reach polygon K_k (strict up to EPS)."""
    K = cap_reach_polygon(cap, D)
    z0, gx, gy = cap.z_under
    g = np.array([gx, gy]); m = cap.m_u
    outl = _edges(cap.outline)
    near = [s for s in segs if G.convex_overlap(outer_polygon(s, D), K)]
    for P0, P1 in _edges(K):
        dP = P1 - P0
        t, bv = G.line_profile(B, P0, P1)
        if not np.all(np.isfinite(bv)):
            return True
        pieces = []
        for k in range(len(t) - 1):
            ta, tb = t[k], t[k + 1]
            if tb > ta:
                sl = (bv[k + 1] - bv[k]) / (tb - ta)
                pieces.append((ta, tb, bv[k] - sl * ta, sl))
        for s in near:
            pieces += _cone_pieces_on_line(s, P0, P1, D)
        for lo, hi, f0, f1 in pieces:
            for A, Bo in outl:
                Qe = Bo - A
                val = G.max_affine_minus_norm(-(z0 + g @ A) + f0, f1, -(g @ Qe), P0 - A, dP, -Qe, m, lo, hi, 0.0, 1.0)
                if -val - cap.gap < -EPS:
                    return True
    return False


def _contact_depth(cap: Cap, s: Segment):
    """Exact max over the edge of z_edge - U_k (> EPS means the deck is in contact: BRG-3 decides)."""
    z0, gx, gy = cap.z_under
    g = np.array([gx, gy])
    ai, bi = np.asarray(s.a, float), np.asarray(s.b, float)
    di = bi - ai
    best = -math.inf
    for A, Bo in _edges(cap.outline):
        Qe = Bo - A
        best = max(best, G.max_affine_minus_norm(s.za - (z0 + g @ A), s.zb - s.za, -(g @ Qe), ai - A, di, -Qe, cap.m_u)
                   + cap.gap)
    ts = np.unique(np.concatenate([[0.0, 1.0], G.segment_poly_params(ai, bi, cap.outline)]))
    for t0, t1 in zip(ts[:-1], ts[1:]):
        if G.point_in_poly((ai + 0.5 * (t0 + t1) * di)[None], cap.outline)[0]:
            for t in (t0, t1):
                p = ai + t * di
                best = max(best, s.za + t * (s.zb - s.za) - (z0 + g @ p - cap.gap))
    return best


# ------------------------------------------------------------------------------------------- evaluation
def _cone_terms(seg, P, d_max):
    sig, d = _foot(P, seg)
    z = seg.za + sig * (seg.zb - seg.za)
    act = (d <= d_max) & (_outward(P, seg) >= 0.0)
    return z - seg.mf * d, z + seg.mc * d, act


def bounds(sol: Solution, P):
    """(F_R, C_R) over the RETAINED contributors; -inf/+inf where none is active."""
    P = np.asarray(P, float).reshape(-1, 2)
    F = np.full(len(P), -np.inf); C = np.full(len(P), np.inf)
    for s in sol.retained_segments():
        f, c, act = _cone_terms(s, P, sol.d_max)
        F = np.where(act, np.maximum(F, f), F)
        C = np.where(act, np.minimum(C, c), C)
    return F, C


def _in_cap_reach(cap, P, D):
    K = cap_reach_polygon(cap, D)
    inside = np.ones(len(P), bool)
    for A, Bo in _edges(K):
        e = Bo - A
        inside &= (e[0] * (P[:, 1] - A[1]) - e[1] * (P[:, 0] - A[0])) >= 0.0
    return inside


def evaluate(sol: Solution, P, B):
    """(H, legacy).  legacy marks the declared fallback area: points where a removed contributor was active and no retained
    contributor is; H == B there exactly (no edited height inside a fallback area)."""
    P = np.asarray(P, float).reshape(-1, 2)
    F, C = bounds(sol, P)
    H = np.minimum(np.maximum(B(P), F), C)
    gone = sol.removed_ids()
    kept = np.zeros(len(P), bool)
    lost = np.zeros(len(P), bool)
    for cap in sol.caps:
        ink = _in_cap_reach(cap, P, sol.d_max)
        if cap.id in gone:
            lost |= ink
        else:
            kept |= ink
            H = np.where(ink, np.minimum(H, cap_U(cap, P)), H)
    for s in sol.segments:
        act = _active(P, s, sol.d_max)
        if s.id in gone:
            lost |= act
        else:
            kept |= act
    return H, lost & ~kept


# ------------------------------------------------------------------------------------------------ solve
def _vertex_map(segs):
    vm = {}
    for s in segs:
        for v in (s.a, s.b):
            vm.setdefault(v, []).append(s.id)
    return vm


def _on_ring(p, ring):
    p = np.asarray(p, float)
    for A, Bo in _edges(ring):
        e = Bo - A
        t = min(max(float((p - A) @ e) / float(e @ e), 0.0), 1.0)
        if math.hypot(*(A + t * e - p)) <= 1e-9:
            return True
    return False


def _barriers(platforms, removed_segs):
    """A platform stays a barrier only while none of its edges went to fallback: a legacy platform reads H_R (3.5.5), so
    seams entering it are verified like any other."""
    return tuple(r for r in platforms if not any(_on_ring(s.a, r) and _on_ring(s.b, r) for s in removed_segs))


def _round_state(cur, alive_ids, caps_cur, cap_alive, B, D, platforms, m_w):
    """One verification round (a set function of the current state).  Returns (escalations, cap_escalations, removals)."""
    alive = [cur[i] for i in sorted(alive_ids)]
    vm = _vertex_map(alive)
    esc, cap_esc, rem = {}, {}, {}
    for s in alive:
        na = [cur[k] for k in vm[s.a] if k != s.id]
        nb = [cur[k] for k in vm[s.b] if k != s.id]
        fb, cb = _seam_failures(s, na, nb, B, D, platforms)
        if not (fb or cb):
            continue
        if (fb and s.mf >= m_w) or (cb and s.mc >= m_w):
            rem[s.id] = {"daylight"}
        else:
            esc[s.id] = {"mf": m_w} if fb else {}
            if cb:
                esc[s.id]["mc"] = m_w
    for cid in sorted(cap_alive):
        c = caps_cur[cid]
        if _cap_fail(c, alive, B, D):
            if c.m_u < m_w:
                cap_esc[cid] = m_w
            else:
                rem[cid] = {"cap_reach"}
    return esc, cap_esc, rem


def solve(segments, caps, B, d_max=8.0, m_w=M_W, platforms=()):
    """Decide slopes as a SET function of the contributors, verify exactly, and declare ENVELOPE_NO_CLOSURE components."""
    if not (hasattr(B, "line_breaks") and hasattr(B, "arc_breaks")):
        raise TypeError("B must be a piecewise-linear field (plgeom.PLField / ConstField): exact verification needs it")
    D = float(d_max)
    segs = sorted((_q(s) for s in segments), key=lambda s: s.id)
    caps = sorted(caps, key=lambda c: c.id)
    ids = [s.id for s in segs] + [c.id for c in caps]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate contributor id")
    snap = lambda v: round(v / Q_XY) * Q_XY                        # same 1 mm snap as the segments: shared vertices coincide
    plats = tuple(sorted(_canon_ring([(snap(x), snap(y)) for x, y in p]) for p in platforms))
    cand = pair_candidates(segs, D)
    init = {s.id: s for s in segs}
    # (3.5.4 items 2-4) pair conflicts over the INITIAL slopes (incl. own grade, i == j) -> escalate upper fill / lower cut
    up, lo = set(), set()
    for i, j in _conflicts(segs, init, cand, D):
        up.add(i); lo.add(j)
    cur = {k: dataclasses.replace(s, mf=m_w if k in up else s.mf, mc=m_w if k in lo else s.mc) for k, s in init.items()}
    # residual conflicts with the escalated slopes: removal (escalation and removal never create conflicts)
    reasons, links = {}, []
    for i, j in _conflicts(segs, cur, cand, D):
        reasons.setdefault(i, set()).add("conflict"); reasons.setdefault(j, set()).add("conflict")
        links.append((i, j))
    caps_cur = {c.id: c for c in caps}
    while True:
        alive = {k for k in cur if k not in reasons}
        cap_alive = {k for k in caps_cur if k not in reasons}
        bars = _barriers(plats, [cur[k] for k in sorted(reasons) if k in cur])
        esc, cap_esc, rem = _round_state(cur, alive, caps_cur, cap_alive, B, D, bars, m_w)
        for cid in sorted(k for k in rem if k in caps_cur):
            K = cap_reach_polygon(caps_cur[cid], D)
            for k in sorted(alive):
                if G.convex_overlap(outer_polygon(cur[k], D), K):
                    rem.setdefault(k, set()).add("cap_fallback")
                    links.append((cid, k))
        if not (esc or cap_esc or rem):
            break
        for k, ch in esc.items():
            if k not in rem:
                cur[k] = dataclasses.replace(cur[k], **ch)
        for k, mu in cap_esc.items():
            caps_cur[k] = dataclasses.replace(caps_cur[k], m_u=mu)
        for k, why in rem.items():
            reasons.setdefault(k, set()).update(why)
    # components: removed ids linked by conflicts, cap fallbacks and shared vertices
    parent = {k: k for k in reasons}
    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]; x = parent[x]
        return x
    def union(x, y):
        rx, ry = find(x), find(y)
        if rx != ry:
            parent[max(rx, ry)] = min(rx, ry)
    for x, y in links:
        union(x, y)
    removed_segs = [cur[k] for k in sorted(reasons) if k in cur]
    for v, ks in _vertex_map(removed_segs).items():
        for k in ks[1:]:
            union(ks[0], k)
    comps = {}
    for k in reasons:
        comps.setdefault(find(k), []).append(k)
    retained = [cur[k] for k in sorted(cur) if k not in reasons]
    vm_ret = _vertex_map(retained)
    no_closure = []
    for comp in sorted(tuple(sorted(c)) for c in comps.values()):
        why = sorted({r for k in comp for r in reasons[k]})
        seam = sorted({r for k in comp if k in cur for v in (cur[k].a, cur[k].b) for r in vm_ret.get(v, ())})
        no_closure.append(NoClosure("ENVELOPE_NO_CLOSURE", comp, "+".join(why) + " not closed with 1:%g batter" % m_w,
                                    "legacy_path", "NC:" + comp[0], tuple(seam)))
    sol = Solution([cur[k] for k in sorted(cur)], [caps_cur[k] for k in sorted(caps_cur)], no_closure, D, [],
                   _barriers(plats, removed_segs))
    for c in sol.retained_caps():
        K = cap_reach_polygon(c, D)
        for s in sol.retained_segments():
            if G.convex_overlap(outer_polygon(s, D), K):
                dep = _contact_depth(c, s)
                if dep > EPS:
                    sol.cap_contacts.append((s.id, c.id, float(dep)))
    sol.cap_contacts.sort()
    return sol


def verify(sol: Solution, B):
    """Independent re-check of the certificate of a Solution (retained contributors only).  [] means closed."""
    D = sol.d_max
    ret = sol.retained_segments()
    cur = {s.id: s for s in ret}
    out = ["conflict %s>%s" % ij for ij in _conflicts(ret, cur, pair_candidates(ret, D), D)]
    vm = _vertex_map(ret)
    for s in ret:
        fb, cb = _seam_failures(s, [cur[k] for k in vm[s.a] if k != s.id], [cur[k] for k in vm[s.b] if k != s.id],
                                B, D, sol.platforms)
        if fb or cb:
            out.append("seam %s fill=%s cut=%s" % (s.id, fb, cb))
    for c in sol.retained_caps():
        if _cap_fail(c, ret, B, D):
            out.append("cap_reach %s" % c.id)
    return out
