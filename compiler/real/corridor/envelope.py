"""Earthwork envelope as ONE order-independent height law (DESIGN_TERR3 3.5), verified EXACTLY on the shared lattice kernel
(TERR-3-S1a-3; DESIGN_KERNEL.md supersedes the numerical parts of DESIGN_VERIFY.md).

  F_i(p) = z_i(foot) - mf_i d_i(p)    C_i(p) = z_i(foot) + mc_i d_i(p)    active on A_i = {d_i <= d_max} n {outward side}
  H0 = min(max(B, max F_i), min C_i);  U_k(p) = min_{q in D_k} (z_u,k(q) - gap_k + m_u,k |p - q|) active on K_k;  H = min(H0, U)

Inputs are snapped ONCE to the 2^-17 m lattice (kernel.snap); slopes are exact rationals.  Every decision is an exact sign:
  * incidence (explicit records): every Segment names the barrier Face it bounds (its inner side) and must lie on that face's
    ring with its outward side pointing out of the face; at each end it has exactly one same-face chain neighbour, or a
    declared end face (end_a / end_b) containing the vertex, else it is rejected (free_end).  Collinear overlapping
    boundaries facing the same way (boundary_overlap) and properly crossing boundaries (boundary_crossing) are rejected;
  * pair conflict: exact 'max over [0,1]^2 of z(q_i) - z(q_j) - m |q_i - q_j| > 0', gated by the exact overlap of the
    domain hulls (bbox of the half-stadium n outward half-plane, conservative);
  * seams: d_max offset line, outward quarter arcs and the edge-line extension rays, decided in Q(sqrt s, sqrt t); a ray
    point is covered by the chain neighbour only where that neighbour is active on BOTH sides of the ray (strictly
    outward) and dominates; live barrier interiors (open) exempt offset-line and ray points;
  * caps: reach K_k = conv(D_k) (+) lattice octagon of circumradius d_max; D_k must be convex unless the cap declares
    reach='hull' (the hull across a notch is then an explicit decision); U_k >= max(B, F_i) on every edge of K_k (exact vs B;
    vs F_i with rational upper bounds of F_i, conservative by <= mf * 2^-40 relative); contact = exact 'z_edge > U_k' on the
    part of the edge inside K_k only.
Fallback: removed contributors form NO_CLOSURE components (union over conflict/cap links, shared vertices AND overlapping
footprints), so every fallback point has exactly one owner ("NC:" + smallest id); seam_with lists the retained contributors
whose footprints meet the component.  evaluate() reads B exactly in the fallback area.
"""
from __future__ import annotations

import dataclasses
import math
from dataclasses import dataclass, field
from fractions import Fraction as Fr

import numpy as np

from . import kernel as K
from . import plgeom as G

M_DEFAULT = 0.67           # 1:1.5 [E]
M_W = 10.0                 # wall batter 1:10 [E]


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
    face: str = ""                  # the barrier face this edge bounds (its inner side); required by solve
    end_a: str = ""                 # declared end face at a (only needed where a has no same-face chain neighbour)
    end_b: str = ""


def _m(i):
    return K.to_m(i)


@dataclass(frozen=True)
class Face:
    """A barrier face (platform, junction, structure, water, building): its OPEN interior exempts seams while it is live."""
    id: str
    ring: tuple
    kind: str = "platform"

    def __post_init__(self):
        r = K.canon_ring([K.snap_pt(p) for p in self.ring])
        object.__setattr__(self, "ring", tuple((_m(x), _m(y)) for x, y in r))

    @property
    def q(self):
        return tuple(K.snap_pt(p) for p in self.ring)


@dataclass(frozen=True)
class Cap:
    id: str
    outline: tuple                  # deck footprint polygon (any orientation; canonicalised on the lattice)
    z_under: object = 0.0           # underside plane: z0 or (z0, gx, gy)  (one planar cap per underside face)
    gap: float = 0.5
    m_u: float = M_DEFAULT
    reach: str = ""                 # "" = conv(outline) (+) octagon, outline must be convex; "hull" = declared hull

    def __post_init__(self):
        r = K.canon_ring([K.snap_pt(p) for p in self.outline])
        object.__setattr__(self, "outline", tuple((_m(x), _m(y)) for x, y in r))
        z = self.z_under
        pl = (float(z), 0.0, 0.0) if np.isscalar(z) else tuple(float(v) for v in z)
        if len(pl) != 3:
            raise ValueError("z_under must be a number or (z0, gx, gy)")
        object.__setattr__(self, "z_under", (_m(K.snap(pl[0])), pl[1], pl[2]))
        object.__setattr__(self, "gap", _m(K.snap(self.gap)))
        if self.reach not in ("", "hull"):
            raise ValueError("Cap.reach must be '' or 'hull'")


@dataclass(frozen=True)
class NoClosure:
    code: str
    component: tuple
    reason: str
    fallback: str = "legacy_path"
    owner: str = ""                 # the ONE owner of the component's fallback faces and corridor/legacy traces
    seam_with: tuple = ()           # retained contributors whose footprints meet the component (where its traces run)


@dataclass
class Solution:
    segments: list                  # all segments with final slopes, sorted by id
    caps: list
    no_closure: list
    d_max: float
    cap_contacts: list = field(default_factory=list)
    faces: tuple = ()
    live_faces: tuple = ()          # ids of the faces with no removed edge (barriers everywhere)
    barriers: list = field(default_factory=list)    # [(ring, dead zones)]: the exact barrier set verify() re-uses

    def removed_ids(self):
        return {i for n in self.no_closure for i in n.component}

    def retained_segments(self):
        g = self.removed_ids()
        return [s for s in self.segments if s.id not in g]

    def retained_caps(self):
        g = self.removed_ids()
        return [c for c in self.caps if c.id not in g]

    @property
    def platforms(self):
        return tuple(f.ring for f in self.faces if f.id in self.live_faces)


# ------------------------------------------------------------------------------------------------ snapping
def _q(seg: Segment) -> Segment:
    """Snap a segment to the lattice (idempotent)."""
    r = lambda v: _m(K.snap(v))
    return dataclasses.replace(seg, a=(r(seg.a[0]), r(seg.a[1])), b=(r(seg.b[0]), r(seg.b[1])), za=r(seg.za), zb=r(seg.zb))


class _X:
    """Exact view of a (snapped) segment: lattice ints, rational slopes."""
    __slots__ = ("id", "a", "b", "za", "zb", "side", "mf", "mc", "d", "s", "N", "face", "end_a", "end_b", "seg")

    def __init__(self, s: Segment):
        self.seg = s
        self.id = s.id
        self.a, self.b = K.snap_pt(s.a), K.snap_pt(s.b)
        self.za, self.zb = K.snap(s.za), K.snap(s.zb)
        self.side = s.side
        self.mf, self.mc = K.ratio(s.mf), K.ratio(s.mc)
        self.d = (self.b[0] - self.a[0], self.b[1] - self.a[1])
        self.s = self.d[0] ** 2 + self.d[1] ** 2
        if self.s == 0:
            raise ValueError("degenerate segment %s" % s.id)
        self.N = (-self.side * self.d[1], self.side * self.d[0])      # outward, |N| = sqrt(s)
        self.face, self.end_a, self.end_b = s.face, s.end_a, s.end_b


def _hull(x: _X, D):
    """Closed convex superset of the domain A_x: bbox of the stadium n outward half-plane (rational)."""
    lo = (min(x.a[0], x.b[0]) - D, min(x.a[1], x.b[1]) - D)
    hi = (max(x.a[0], x.b[0]) + D, max(x.a[1], x.b[1]) + D)
    box = [lo, (hi[0], lo[1]), hi, (lo[0], hi[1])]
    return K.clip_halfplane(box, x.a, x.b) if x.side > 0 else K.clip_halfplane(box, x.b, x.a)


def _octagon(D):
    q = math.isqrt(2 * D * D)
    c = (q + 1) // 2                                     # round(D / sqrt 2), integer-only
    return [(D, 0), (c, c), (0, D), (-c, c), (-D, 0), (-c, -c), (0, -D), (c, -c)]


def _reach(cap: Cap, D):
    out = [K.snap_pt(p) for p in cap.outline]
    if cap.reach != "hull" and not K.is_convex(out):
        raise ValueError("cap %s: non-convex outline; pass one cap per convex face or declare reach='hull'" % cap.id)
    return K.convex_hull_int([(x + ox, y + oy) for (x, y) in out for (ox, oy) in _octagon(D)])


def cap_reach_polygon(cap: Cap, D: float):
    return [(_m(x), _m(y)) for x, y in _reach(cap, K.snap(D))]


def outer_polygon(s, D):
    return [(float(x) / K.SCALE, float(y) / K.SCALE) for x, y in _hull(_X(_q(s)), K.snap(D))]


def _edges(poly):
    return [(poly[k], poly[(k + 1) % len(poly)]) for k in range(len(poly))]


# ------------------------------------------------------------------------------------- pair conflict (exact)
def pair_margin(i: Segment, j: Segment, m: float = None) -> float:
    """Float value of max z(q_i) - z(q_j) - m |q_i - q_j| (REPORTING only; decisions use pair_conflicts)."""
    m = min(i.mf, j.mc) if m is None else m
    ai, bi = np.asarray(i.a, float), np.asarray(i.b, float)
    aj, bj = np.asarray(j.a, float), np.asarray(j.b, float)
    return G.max_affine_minus_norm(i.za - j.za, i.zb - i.za, -(j.zb - j.za), ai - aj, bi - ai, -(bj - aj), m)


def _conflict_x(xi: _X, xj: _X, m) -> bool:
    return K.exists_pos_box(xi.za - xj.za, xi.zb - xi.za, -(xj.zb - xj.za),
                            (xi.a[0] - xj.a[0], xi.a[1] - xj.a[1]), xi.d, (-xj.d[0], -xj.d[1]), m)


def pair_conflicts(i: Segment, j: Segment, mf_i=None, mc_j=None, d_max=None) -> bool:
    xi, xj = _X(_q(i)), _X(_q(j))
    if d_max is not None and i is not j and i.id != j.id:
        D = K.snap(d_max)
        if not K.convex_overlap(_hull(xi, D), _hull(xj, D)):
            return False
    m = min(xi.mf if mf_i is None else K.ratio(mf_i), xj.mc if mc_j is None else K.ratio(mc_j))
    return _conflict_x(xi, xj, m)


def pair_candidates(segs, D):
    """Index pairs (p <= q) whose hull bboxes share a grid cell (conservative prefilter on ints; deterministic)."""
    Dq = K.snap(D)
    cell = 2 * Dq
    buckets = {}
    for k, s in enumerate(segs):
        x = _X(_q(s))
        lo = (min(x.a[0], x.b[0]) - Dq, min(x.a[1], x.b[1]) - Dq)
        hi = (max(x.a[0], x.b[0]) + Dq, max(x.a[1], x.b[1]) + Dq)
        for cx in range(lo[0] // cell, hi[0] // cell + 1):
            for cy in range(lo[1] // cell, hi[1] // cell + 1):
                buckets.setdefault((cx, cy), []).append(k)
    out = {(k, k) for k in range(len(segs))}
    for ks in buckets.values():
        for x in range(len(ks)):
            for y in range(x + 1, len(ks)):
                out.add((min(ks[x], ks[y]), max(ks[x], ks[y])))
    return sorted(out)


def _conflicts(xs, cand, D, hulls):
    out = []
    for p, q in cand:
        for x, y in (((p, q), (q, p)) if p != q else ((p, p),)):
            xi, xj = xs[x], xs[y]
            if x != y and not K.convex_overlap(hulls[xi.id], hulls[xj.id]):
                continue
            if _conflict_x(xi, xj, min(xi.mf, xj.mc)):
                out.append((xi.id, xj.id))
    return sorted(set(out))


# ------------------------------------------------------------------------------------------- seam checks
def _exempt(pm, barriers):
    """The piece through pm lies in a barrier's CLOSED region and outside every dead zone of that barrier.  pip(pm) == 0 at
    a piece midpoint means the whole piece lies on a barrier edge (crossings are breakpoints), so one side of it is barrier:
    no envelope-envelope seam there.  barriers: [(ring, dead_zones)]; a dead zone is the footprint hull of a removed edge
    of that face (the face is legacy there, so it exempts nothing inside it)."""
    return any(K.pip(pm, ring) >= 0 and not any(K.pip(pm, z) >= 0 for z in zones) for ring, zones in barriers)


def _walk(F, P, V, t0, t1, barriers):
    """Pieces [(ta, tb, plane | None, exempt)] of P + tau V, tau in [t0, t1]: the baseline plane is fixed on each piece;
    exempt per _exempt."""
    br = F.line_breaks(P, V, t0, t1)
    for ring, zones in barriers:
        br += K.polygon_breaks(P, V, ring, t0, t1)
        for z in zones:
            br += K.polygon_breaks(P, V, z, t0, t1)
    ts = K.sort_unique([t0, t1] + br)
    out = []
    for ta, tb in zip(ts[:-1], ts[1:]):
        pm = K.point_on(P, V, K.mid(ta, tb))
        ex = _exempt(pm, barriers)
        out.append((ta, tb, None if ex else F.plane_at(pm), ex))
    return out


def _lin_at(c0, c1, t):
    return c0 + c1 * t


def _offset_line_bad(x: _X, F, D, barriers):
    kap = Fr(D, x.s)
    P = (x.a[0] + K.surd(kap * x.N[0], x.s), x.a[1] + K.surd(kap * x.N[1], x.s))
    fb = cb = False
    dz = x.zb - x.za
    for ta, tb, pl, ex in _walk(F, P, x.d, 0, 1, barriers):
        if ex:
            continue
        if pl is None:
            return True, True
        for t in (ta, tb):
            zb = pl[0] + pl[1] * (P[0] + t * x.d[0]) + pl[2] * (P[1] + t * x.d[1])
            z = x.za + t * dz
            fb = fb or K.sign(z - x.mf * D - zb) > 0
            cb = cb or K.sign(zb - (z + x.mc * D)) > 0
    return fb, cb


def _arc_candidates(F, e, D):
    """Points on the circle (e, D) where it crosses a baseline triangle edge, each in its own Q(sqrt t)."""
    out = []
    if F.const:
        return out
    h = F.h
    ex, ey = e
    for k in range(K.floor_div(ex - D, F.x0, h), K.floor_div(ex + D, F.x0, h) + 2):
        X = F.x0 + k * h
        t = D * D - (X - ex) ** 2
        if t >= 0:
            out += [(X, ey + K.surd(1, t)), (X, ey + K.surd(-1, t))] if t else [(X, ey)]
    for k in range(K.floor_div(ey - D, F.y0, h), K.floor_div(ey + D, F.y0, h) + 2):
        Y = F.y0 + k * h
        t = D * D - (Y - ey) ** 2
        if t >= 0:
            out += [(ex + K.surd(1, t), Y), (ex + K.surd(-1, t), Y)] if t else [(ex, Y)]
    base = F.x0 - F.y0
    lo = K.floor_div(ex - ey - 2 * D, base, h); hi = K.floor_div(ex - ey + 2 * D, base, h) + 2
    for k in range(lo, hi):
        c = base + k * h
        cp = c - ex + ey
        disc = 2 * D * D - cp * cp
        if disc >= 0:
            for sg in ((1, -1) if disc else (0,)):
                v = (Fr(-cp, 2) + K.surd(Fr(sg, 2), disc)) if disc else Fr(-cp, 2)
                out.append((ex + cp + v, ey + v))
    return out


def _arc_bad(F, e, ze, D, Nv, Xv, mf, mc):
    """Exact (fill_bad, cut_bad) on the quarter arc of radius D at e between directions Nv and Xv (unnormalised)."""
    s = Nv[0] ** 2 + Nv[1] ** 2
    kap = Fr(D, s)
    ends = [(e[0] + K.surd(kap * v[0], s), e[1] + K.surd(kap * v[1], s)) for v in (Nv, Xv)]

    def onq(p):
        w = (p[0] - e[0], p[1] - e[1])
        return K.sign(w[0] * Nv[0] + w[1] * Nv[1]) >= 0 and K.sign(w[0] * Xv[0] + w[1] * Xv[1]) >= 0

    cands = ends + [p for p in _arc_candidates(F, e, D) if onq(p)]
    if not F.const:
        tris = set()
        for p in cands:
            tris.update(F.containing(p))
        for t in sorted(tris):
            pl = F.plane(*t)
            if pl is None:
                return True, True
            q = pl[1] ** 2 + pl[2] ** 2
            if q == 0:
                continue
            T = F.tri_vertices(*t)
            for sg in (1, -1):
                p = (e[0] + K.surd(sg * D * pl[1] / q, q), e[1] + K.surd(sg * D * pl[2] / q, q))
                if onq(p) and all(K.orient(T[k], T[(k + 1) % 3], p) >= 0 for k in range(3)):
                    cands.append(p)
    fb = cb = False
    for p in cands:
        ok, z = F.value(p)
        if not ok:
            return True, True
        fb = fb or K.sign(ze - mf * D - z) > 0
        cb = cb or K.sign(z - (ze + mc * D)) > 0
    return fb, cb


def _cover(x: _X, e, ze, w, j: _X, kind):
    """Coverage of x's extension ray at e (direction w) by the chain neighbour j: (g0, g1, hi) with g = g0 + g1 tau >= 0
    meaning j dominates (F_j >= F_x for fill, C_x >= C_j for cut) and tau <= hi; None if j is not active on both sides."""
    if w[0] * j.N[0] + w[1] * j.N[1] <= 0:
        return None
    if j.a == e:
        o, zje, zo = j.b, j.za, j.zb
    else:
        o, zje, zo = j.a, j.zb, j.za
    de = (o[0] - e[0], o[1] - e[1])
    t = j.s
    wd = w[0] * de[0] + w[1] * de[1]
    cr = abs(w[0] * de[1] - w[1] * de[0])
    if wd > 0:
        hi = Fr(t, wd)
        gr = Fr((zo - zje) * wd, t)
        Gf = gr + K.surd_t(-j.mf * Fr(cr, t), t)
        Gc = gr + K.surd_t(j.mc * Fr(cr, t), t)
    else:
        hi = None
        Gf = K.surd(-j.mf, x.s)
        Gc = K.surd(j.mc, x.s)
    if kind == "f":
        return zje - ze, Gf - K.surd(-x.mf, x.s), hi
    return ze - zje, K.surd(x.mc, x.s) - Gc, hi


def _ray_bad(x: _X, e, ze, w, nbrs, F, D, barriers, kind):
    """Exact: is there a point of x's extension ray beyond e (length D) outside live barriers where x's cone violates B and
    no chain neighbour covers it?"""
    tmax = K.surd(Fr(D, x.s), x.s)
    cone1 = K.surd(-x.mf, x.s) if kind == "f" else K.surd(x.mc, x.s)
    covs = [c for c in (_cover(x, e, ze, w, j, kind) for j in nbrs) if c is not None]
    for ta, tb, pl, ex in _walk(F, e, w, 0, tmax, barriers):
        if ex:
            continue
        if pl is None:
            return True
        b0 = pl[0] + pl[1] * e[0] + pl[2] * e[1]
        b1 = pl[1] * w[0] + pl[2] * w[1]
        if kind == "f":
            v0, v1 = ze - b0, cone1 - b1
        else:
            v0, v1 = b0 - ze, b1 - cone1
        v = lambda t: v0 + v1 * t
        if not covs:
            if K.sign(v(ta)) > 0 or K.sign(v(tb)) > 0:
                return True
            continue
        for g0, g1, hi in covs:            # a chain vertex has exactly one same-face neighbour (incidence rule)
            tb2 = tb
            if hi is not None and K.cmp(hi, tb) < 0:
                L = ta if K.cmp(hi, ta) < 0 else hi
                if K.sign(v(tb)) > 0 or (K.cmp(L, tb) < 0 and K.sign(v(L)) > 0):
                    return True
                tb2 = L
            if K.cmp(tb2, ta) < 0:
                continue
            g = lambda t: g0 + g1 * t
            for t in (ta, tb2):
                if K.sign(v(t)) > 0 and K.sign(g(t)) < 0:
                    return True
            den = v1 + g1
            sd = K.sign(den)
            if sd:
                num = -(v0 + g0)
                if K.sign(num - ta * den) * sd > 0 and K.sign(tb2 * den - num) * sd > 0 \
                        and K.sign(v0 * den + v1 * num) * sd > 0:
                    return True
    return False


def _seam_failures(x: _X, nbr_a, nbr_b, F, D, barriers):
    fb, cb = _offset_line_bad(x, F, D, barriers)
    if fb and cb:
        return True, True
    for e, ze, w, nb in ((x.a, x.za, (-x.d[0], -x.d[1]), nbr_a), (x.b, x.zb, x.d, nbr_b)):
        f2, c2 = _arc_bad(F, e, ze, D, x.N, w, x.mf, x.mc)
        fb, cb = fb or f2, cb or c2
        if not fb:
            fb = _ray_bad(x, e, ze, w, nb, F, D, barriers, "f")
        if not cb:
            cb = _ray_bad(x, e, ze, w, nb, F, D, barriers, "c")
        if fb and cb:
            break
    return bool(fb), bool(cb)


# ------------------------------------------------------------------------------------------------------- caps
class _C:
    __slots__ = ("id", "ring", "z0", "gx", "gy", "gap", "m", "K", "cap")

    def __init__(self, c: Cap, D):
        self.cap, self.id = c, c.id
        self.ring = [K.snap_pt(p) for p in c.outline]
        self.z0 = K.snap(c.z_under[0])
        self.gx, self.gy = K.ratio(c.z_under[1]), K.ratio(c.z_under[2])
        self.gap = K.snap(c.gap)
        self.m = K.ratio(c.m_u)
        self.K = _reach(c, D)

    def zu(self, p):
        return self.z0 + self.gx * p[0] + self.gy * p[1]


def cap_U(cap: Cap, P):
    """U_k(p) = min_{q in D} (z_u(q) - gap + m_u |p - q|) in float (evaluation/reporting; the outline is the canonical
    lattice ring, so the value does not depend on ring orientation or start vertex)."""
    P = np.asarray(P, float).reshape(-1, 2)
    z0, gx, gy = cap.z_under
    g = np.array([gx, gy])
    best = np.full(len(P), np.inf)
    for A, Bo in _edges([np.asarray(v, float) for v in cap.outline]):
        Qe = Bo - A
        best = np.minimum(best, -G.max1d(-(z0 + g @ A), -(g @ Qe), A - P, Qe, cap.m_u))
    ins = G.point_in_poly(P, cap.outline)
    best = np.where(ins, np.minimum(best, z0 + P @ g), best)
    return best - cap.gap


def _lin_iv(f0, f1, lo=None, hi=None):
    """t-interval (rational) where lo <= f0 + f1 t <= hi; None = empty; +-None bounds = unbounded."""
    a, b = None, None
    for bound, is_lo in ((lo, True), (hi, False)):
        if bound is None:
            continue
        if f1 == 0:
            if (is_lo and f0 < bound) or (not is_lo and f0 > bound):
                return "empty"
            continue
        r = Fr(bound - f0) / f1
        if (f1 > 0) == is_lo:
            a = r if a is None else max(a, r)
        else:
            b = r if b is None else min(b, r)
    return a, b


def _inter(*ivs):
    lo, hi = Fr(0), Fr(1)
    for iv in ivs:
        if iv == "empty":
            return None
        a, b = iv
        if a is not None:
            lo = max(lo, a)
        if b is not None:
            hi = min(hi, b)
    return (lo, hi) if lo <= hi else None


def _cone_upper_pieces(x: _X, P0, V, D):
    """[(lo, hi, f0, f1)]: on t in [lo, hi] (a superset of where x is active, per regime) F_x(P0 + tV) <= f0 + f1 t,
    rational.  Interior foot: d = o / sqrt(s) >= o / Lhi.  Endpoint e: |p - e| >= a rational lower bound of the distance
    from e to the sub-piece."""
    Lhi = K.sqrt_hi(Fr(x.s))
    w0 = (P0[0] - x.a[0], P0[1] - x.a[1])
    s0 = Fr(w0[0] * x.d[0] + w0[1] * x.d[1], x.s); s1 = Fr(V[0] * x.d[0] + V[1] * x.d[1], x.s)
    o0 = w0[0] * x.N[0] + w0[1] * x.N[1]; o1 = V[0] * x.N[0] + V[1] * x.N[1]
    half = _lin_iv(o0, o1, lo=0)
    out = []
    I = _inter(half, _lin_iv(s0, s1, 0, 1), _lin_iv(o0, o1, hi=D * Lhi))
    dz = x.zb - x.za
    if I is not None:
        out.append((I[0], I[1], x.za + s0 * dz - x.mf * o0 / Lhi, s1 * dz - x.mf * o1 / Lhi))
    VV = V[0] ** 2 + V[1] ** 2
    Vhi = K.sqrt_hi(Fr(VV))
    for e, ze, rng in ((x.a, x.za, (None, 0)), (x.b, x.zb, (1, None))):
        pe0 = (P0[0] - e[0]) * V[0] + (P0[1] - e[1]) * V[1]
        J = _inter(half, _lin_iv(s0, s1, *rng), _lin_iv(pe0, VV, -D * Vhi, D * Vhi))
        if J is None:
            continue
        tt = min(max(Fr(-pe0, VV) if VV else Fr(0), J[0]), J[1])
        q = (P0[0] + tt * V[0] - e[0], P0[1] + tt * V[1] - e[1])
        dlo = K.sqrt_lo(q[0] ** 2 + q[1] ** 2)
        out.append((J[0], J[1], ze - x.mf * dlo, Fr(0)))
    return out


def _cap_fail(c: _C, xs, F, D, hulls):
    near = [x for x in xs if K.convex_overlap(hulls[x.id], c.K)]
    outl = _edges(c.ring)
    for P0, P1 in _edges(c.K):
        V = (P1[0] - P0[0], P1[1] - P0[1])
        pieces = []
        for ta, tb, pl, _ in _walk(F, P0, V, 0, 1, ()):
            if pl is None:
                return True
            pieces.append((ta, tb, pl[0] + pl[1] * P0[0] + pl[2] * P0[1], pl[1] * V[0] + pl[2] * V[1]))
        for x in near:
            pieces += _cone_upper_pieces(x, P0, V, D)
        for lo, hi, f0, f1 in pieces:
            for A, Bo in outl:
                Q = (Bo[0] - A[0], Bo[1] - A[1])
                if K.exists_pos_box(f0 - c.zu(A) + c.gap, f1, -(c.gx * Q[0] + c.gy * Q[1]),
                                    (P0[0] - A[0], P0[1] - A[1]), V, (-Q[0], -Q[1]), c.m, lo, hi, 0, 1):
                    return True
    return False


def _contact(c: _C, x: _X):
    """(exact contact?, float depth) of edge x against cap c, on the part of the edge inside the active reach K only."""
    iv = K.segment_clip_param(x.a, x.d, c.K)
    if iv is None:
        return False, -math.inf
    t0 = max(Fr(0), iv[0] if iv[0] is not None else Fr(0)); t1 = min(Fr(1), iv[1] if iv[1] is not None else Fr(1))
    if t0 > t1:
        return False, -math.inf
    hit = False
    dz = x.zb - x.za
    for A, Bo in _edges(c.ring):
        Q = (Bo[0] - A[0], Bo[1] - A[1])
        if K.exists_pos_box(x.za - c.zu(A) + c.gap, dz, -(c.gx * Q[0] + c.gy * Q[1]),
                            (x.a[0] - A[0], x.a[1] - A[1]), x.d, (-Q[0], -Q[1]), c.m, t0, t1, 0, 1):
            hit = True
            break
    ts = K.sort_unique([t0, t1] + K.polygon_breaks(x.a, x.d, c.ring, t0, t1))
    for ua, ub in zip(ts[:-1], ts[1:]):
        if K.pip(K.point_on(x.a, x.d, K.mid(ua, ub)), c.ring) >= 0:
            for u in (ua, ub):
                p = K.point_on(x.a, x.d, u)
                if x.za + u * dz - (c.zu(p) - c.gap) > 0:
                    hit = True
    if not hit:
        return False, -math.inf
    z0, gx, gy = c.cap.z_under
    g = np.array([gx, gy])
    ai, bi = np.asarray(x.seg.a, float), np.asarray(x.seg.b, float)
    di = bi - ai
    best = -math.inf
    for A, Bo in _edges([np.asarray(v, float) for v in c.cap.outline]):
        Qe = Bo - A
        best = max(best, G.max_affine_minus_norm(x.seg.za - (z0 + g @ A), x.seg.zb - x.seg.za, -(g @ Qe), ai - A, di, -Qe,
                                                 c.cap.m_u, float(t0), float(t1)) + c.cap.gap)
    for u in ts:
        p = ai + float(u) * di
        if G.point_in_poly(p[None], c.cap.outline)[0]:
            best = max(best, x.seg.za + float(u) * (x.seg.zb - x.seg.za) - (z0 + g @ p - c.cap.gap))
    return True, float(best)


# ------------------------------------------------------------------------------------------- evaluation (float)
def _foot(P, s):
    a = np.asarray(s.a, float); b = np.asarray(s.b, float)
    d = b - a
    L = math.hypot(d[0], d[1])
    u = d / L
    sig = np.clip(((P - a) @ u) / L, 0.0, 1.0)
    Q = a + (sig * L)[:, None] * u
    return sig, np.hypot(*(P - Q).T)


def dist_to_segment(P, seg):
    return _foot(np.asarray(P, float).reshape(-1, 2), seg)[1]


def _outward(P, s):
    a = np.asarray(s.a, float); d = np.asarray(s.b, float) - a
    n = s.side * np.array([-d[1], d[0]])
    return (P - a) @ n


def _active(P, s, D):
    return (_foot(P, s)[1] <= D) & (_outward(P, s) >= 0.0)


def _cone_terms(seg, P, d_max):
    sig, d = _foot(P, seg)
    z = seg.za + sig * (seg.zb - seg.za)
    act = (d <= d_max) & (_outward(P, seg) >= 0.0)
    return z - seg.mf * d, z + seg.mc * d, act


def bounds(sol: Solution, P):
    P = np.asarray(P, float).reshape(-1, 2)
    F = np.full(len(P), -np.inf); C = np.full(len(P), np.inf)
    for s in sol.retained_segments():
        f, c, act = _cone_terms(s, P, sol.d_max)
        F = np.where(act, np.maximum(F, f), F)
        C = np.where(act, np.minimum(C, c), C)
    return F, C


def _in_cap_reach(cap, P, D):
    Kp = cap_reach_polygon(cap, D)
    inside = np.ones(len(P), bool)
    for A, Bo in _edges([np.asarray(v, float) for v in Kp]):
        e = Bo - A
        inside &= (e[0] * (P[:, 1] - A[1]) - e[1] * (P[:, 0] - A[0])) >= 0.0
    return inside


def evaluate(sol: Solution, P, B):
    """(H, legacy): legacy marks the fallback area (a removed contributor active, no retained one); H == B there exactly."""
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


def fallback_owner(sol: Solution, P):
    """Owner of each point of the fallback area ('' elsewhere).  Unique by construction (components are closed under
    footprint overlap); a second owner raises."""
    P = np.asarray(P, float).reshape(-1, 2)
    _, leg = evaluate(sol, P, G.ConstField(0.0))
    own = {i: n.owner for n in sol.no_closure for i in n.component}
    out = [""] * len(P)
    acts = [(c.id, _in_cap_reach(c, P, sol.d_max)) for c in sol.caps if c.id in own]
    acts += [(s.id, _active(P, s, sol.d_max)) for s in sol.segments if s.id in own]
    for k in np.nonzero(leg)[0]:
        o = {own[i] for i, a in acts if a[k]}
        if len(o) != 1:
            raise AssertionError("fallback point with owners %s" % sorted(o))
        out[k] = o.pop()
    return out


# ------------------------------------------------------------------------------------------------ incidence
def _incidence(xs, faces, D):
    """Validate the explicit incidence records (ValueError on malformed input) and return {id: reason} of contributors
    rejected by the incidence rules (free_end, boundary_overlap, boundary_crossing)."""
    fq = {f.id: f.q for f in faces}
    for x in xs:
        if not x.face:
            raise ValueError("segment %s declares no face (explicit incidence is required)" % x.id)
        if x.face not in fq:
            raise ValueError("segment %s: unknown face %s" % (x.id, x.face))
        ring = fq[x.face]
        hit = None
        for A, Bo in _edges(ring):
            if K.on_segment(x.a, A, Bo) and K.on_segment(x.b, A, Bo):
                hit = (A, Bo)
                break
        if hit is None:
            raise ValueError("segment %s does not lie on the ring of its face %s" % (x.id, x.face))
        r = (hit[1][0] - hit[0][0], hit[1][1] - hit[0][1])
        if x.N[0] * -r[1] + x.N[1] * r[0] >= 0:
            raise ValueError("segment %s: outward side points into its face %s" % (x.id, x.face))
        for fid, v in ((x.end_a, x.a), (x.end_b, x.b)):
            if fid and (fid not in fq or K.pip(v, fq[fid]) < 0):
                raise ValueError("segment %s: declared end face %r does not contain the vertex" % (x.id, fid))
    rej = {}
    vm = {}
    for x in xs:
        for v in (x.a, x.b):
            vm.setdefault((x.face, v), []).append(x.id)
    for x in xs:
        for v, decl in ((x.a, x.end_a), (x.b, x.end_b)):
            n = len(vm[(x.face, v)]) - 1
            if n >= 2:
                raise ValueError("vertex %s of face %s has %d same-face edges (ring not simple)" % (v, x.face, n + 1))
            if n == 0 and not decl:
                rej.setdefault(x.id, set()).add("free_end")
    # collinear overlap facing the same way / proper crossing (exact; bbox grid prefilter)
    cell = 2 * D
    grid = {}
    for k, x in enumerate(xs):
        for gx in range(min(x.a[0], x.b[0]) // cell, max(x.a[0], x.b[0]) // cell + 1):
            for gy in range(min(x.a[1], x.b[1]) // cell, max(x.a[1], x.b[1]) // cell + 1):
                grid.setdefault((gx, gy), []).append(k)
    seen = set()
    for ks in grid.values():
        for i in range(len(ks)):
            for j in range(i + 1, len(ks)):
                p, q = xs[ks[i]], xs[ks[j]]
                key = (p.id, q.id)
                if key in seen:
                    continue
                seen.add(key)
                if K.collinear_overlap(p.a, p.b, q.a, q.b) and (p.face == q.face or p.N[0] * q.N[0] + p.N[1] * q.N[1] > 0):
                    for z in (p, q):
                        rej.setdefault(z.id, set()).add("boundary_overlap")
                elif K.proper_cross(p.a, p.b, q.a, q.b):
                    for z in (p, q):
                        rej.setdefault(z.id, set()).add("boundary_crossing")
    return rej


# ------------------------------------------------------------------------------------------------ solve
def _round_state(cur, alive, caps_cur, cap_alive, F, D, barriers, m_w, hulls):
    xs_alive = [cur[i] for i in sorted(alive)]
    vm = {}
    for x in xs_alive:
        for v in (x.a, x.b):
            vm.setdefault((x.face, v), []).append(x)
    esc, cap_esc, rem = {}, {}, {}
    for x in xs_alive:
        na = [y for y in vm[(x.face, x.a)] if y.id != x.id]
        nb = [y for y in vm[(x.face, x.b)] if y.id != x.id]
        fb, cb = _seam_failures(x, na, nb, F, D, barriers)
        if not (fb or cb):
            continue
        if (fb and x.mf >= m_w) or (cb and x.mc >= m_w):
            rem[x.id] = {"daylight"}
        else:
            esc[x.id] = {"mf": m_w} if fb else {}
            if cb:
                esc[x.id]["mc"] = m_w
    for cid in sorted(cap_alive):
        c = caps_cur[cid]
        if _cap_fail(c, xs_alive, F, D, hulls):
            if c.m < m_w:
                cap_esc[cid] = m_w
            else:
                rem[cid] = {"cap_reach"}
    return esc, cap_esc, rem


def _barrier_list(fring, cur, reasons, hulls):
    """[(ring, dead zones)] per face: the hulls of its removed edges (localised liveness: one failed edge does not make
    a 1 km platform face legacy everywhere)."""
    dead = {}
    for k in sorted(reasons):
        if k in cur:
            dead.setdefault(cur[k].face, []).append(hulls[k])
    return [(fring[f], tuple(dead.get(f, ()))) for f in sorted(fring)]


def _with_slopes(x: _X, mf=None, mc=None):
    s = x.seg
    kw = {}
    if mf is not None:
        kw["mf"] = float(mf)
    if mc is not None:
        kw["mc"] = float(mc)
    y = _X(dataclasses.replace(s, **kw))
    if mf is not None:
        y.mf = mf
    if mc is not None:
        y.mc = mc
    return y


def solve(segments, caps, B, d_max=8.0, m_w=M_W, faces=()):
    """Decide slopes as a SET function of the contributors, verify exactly, declare ENVELOPE_NO_CLOSURE components."""
    if not (hasattr(B, "line_breaks") and hasattr(B, "arc_breaks")):
        raise TypeError("B must be a piecewise-linear field (plgeom.PLField / ConstField): exact verification needs it")
    F = K.ExactField(B)
    D = K.snap(d_max)
    mw = K.ratio(m_w)
    segs = sorted((_q(s) for s in segments), key=lambda s: s.id)
    faces = tuple(sorted(faces, key=lambda f: f.id))
    ids = [s.id for s in segs] + [c.id for c in caps]
    if len(set(ids)) != len(ids) or len({f.id for f in faces}) != len(faces):
        raise ValueError("duplicate contributor or face id")
    init = {s.id: _X(s) for s in segs}
    xs = [init[s.id] for s in segs]
    hulls = {x.id: _hull(x, D) for x in xs}
    cobj = {c.id: _C(c, D) for c in sorted(caps, key=lambda c: c.id)}
    reasons = {k: set(v) for k, v in _incidence(xs, faces, D).items()}
    links = []
    cand = pair_candidates([x.seg for x in xs], d_max)
    live = [x for x in xs if x.id not in reasons]
    lidx = {x.id: k for k, x in enumerate(xs)}
    lset = {x.id for x in live}
    cand_l = [(p, q) for p, q in cand if xs[p].id in lset and xs[q].id in lset]
    up, lo = set(), set()
    for i, j in _conflicts(xs, cand_l, D, hulls):
        up.add(i); lo.add(j)
    cur = {k: (_with_slopes(x, mf=mw if k in up else None, mc=mw if k in lo else None)) for k, x in init.items()}
    xs_cur = [cur[x.id] for x in xs]
    for i, j in _conflicts(xs_cur, cand_l, D, hulls):
        reasons.setdefault(i, set()).add("conflict"); reasons.setdefault(j, set()).add("conflict")
        links.append((i, j))
    fring = {f.id: f.q for f in faces}
    while True:
        alive = {k for k in cur if k not in reasons}
        cap_alive = {k for k in cobj if k not in reasons}
        barriers = _barrier_list(fring, cur, reasons, hulls)
        esc, cap_esc, rem = _round_state(cur, alive, cobj, cap_alive, F, D, barriers, mw, hulls)
        for cid in sorted(k for k in rem if k in cobj):
            for k in sorted(alive):
                if K.convex_overlap(hulls[k], cobj[cid].K):
                    rem.setdefault(k, set()).add("cap_fallback")
                    links.append((cid, k))
        if not (esc or cap_esc or rem):
            break
        for k, ch in esc.items():
            if k not in rem:
                cur[k] = _with_slopes(cur[k], ch.get("mf"), ch.get("mc"))
        for k, mu in cap_esc.items():
            c = cobj[k]
            cobj[k] = _C(dataclasses.replace(c.cap, m_u=float(mu)), D)
            cobj[k].m = mu
        for k, why in rem.items():
            reasons.setdefault(k, set()).update(why)
    # components: links, shared vertices, overlapping footprints -> one owner per fallback point
    parent = {k: k for k in reasons}

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]; a = parent[a]
        return a

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)
    for a, b in links:
        union(a, b)
    foot = lambda k: hulls[k] if k in hulls else cobj[k].K
    rk = sorted(reasons)
    for i in range(len(rk)):
        for j in range(i + 1, len(rk)):
            a, b = rk[i], rk[j]
            if (a in cur and b in cur and ({cur[a].a, cur[a].b} & {cur[b].a, cur[b].b})) \
                    or K.convex_overlap(foot(a), foot(b)):
                union(a, b)
    comps = {}
    for k in reasons:
        comps.setdefault(find(k), []).append(k)
    retained = [k for k in sorted(cur) if k not in reasons] + [k for k in sorted(cobj) if k not in reasons]
    no_closure = []
    for comp in sorted(tuple(sorted(c)) for c in comps.values()):
        why = sorted({r for k in comp for r in reasons[k]})
        seam = sorted({r for r in retained if any(K.convex_overlap(foot(r), foot(k)) for k in comp)})
        no_closure.append(NoClosure("ENVELOPE_NO_CLOSURE", comp, "+".join(why) + " not closed with 1:%g batter" % m_w,
                                    "legacy_path", "NC:" + comp[0], tuple(seam)))
    dead_faces = {cur[k].face for k in reasons if k in cur}
    sol = Solution([cur[k].seg for k in sorted(cur)], [cobj[k].cap for k in sorted(cobj)], no_closure, K.to_m(D), [],
                   faces, tuple(f.id for f in faces if f.id not in dead_faces))
    sol.barriers = _barrier_list(fring, cur, reasons, hulls)
    for cid in sorted(k for k in cobj if k not in reasons):
        c = cobj[cid]
        for k in sorted(cur):
            if k in reasons or not K.convex_overlap(hulls[k], c.K):
                continue
            hit, dep = _contact(c, cur[k])
            if hit:
                sol.cap_contacts.append((k, cid, dep))
    sol.cap_contacts.sort()
    return sol


def verify(sol: Solution, B):
    """Independent exact re-check of the certificate (retained contributors only).  [] means closed."""
    F = K.ExactField(B)
    D = K.snap(sol.d_max)
    xs = [_X(s) for s in sol.retained_segments()]
    for x, s in zip(xs, sol.retained_segments()):
        x.mf, x.mc = K.ratio(s.mf), K.ratio(s.mc)
    hulls = {x.id: _hull(x, D) for x in xs}
    out = ["conflict %s>%s" % ij for ij in _conflicts(xs, pair_candidates([x.seg for x in xs], sol.d_max), D, hulls)]
    vm = {}
    for x in xs:
        for v in (x.a, x.b):
            vm.setdefault((x.face, v), []).append(x)
    barriers = sol.barriers
    for x in xs:
        fb, cb = _seam_failures(x, [y for y in vm[(x.face, x.a)] if y.id != x.id],
                                [y for y in vm[(x.face, x.b)] if y.id != x.id], F, D, barriers)
        if fb or cb:
            out.append("seam %s fill=%s cut=%s" % (x.id, fb, cb))
    for c in sol.retained_caps():
        if _cap_fail(_C(c, D), xs, F, D, hulls):
            out.append("cap_reach %s" % c.id)
    return out
