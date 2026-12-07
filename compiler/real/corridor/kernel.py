"""ONE shared exact kernel for corridor geometry (TERR-3-S1a-3; see DESIGN_KERNEL.md).

Every corridor coordinate and height is snapped ONCE to the project lattice of compiler.coordinates (Q_EXP = -17, i.e.
2^-17 m), with round-half-even on the exact binary value.  From then on every decision is a sign of an exact expression:
  * lattice points and heights are Python ints (lattice units); slopes are Fractions (shortest decimal of the float);
  * the PL baseline is read exactly (grid origin/spacing on the lattice, node heights = the exact binary value of the float);
  * Euclidean distances enter only through square roots of rationals.  Values are kept in the field Q(sqrt s, sqrt t)
    (class N) and their signs are decided exactly by repeated squaring (sign2 / sign4); no inverse of an irrational is ever
    formed, so no degenerate field case arises.
There is no epsilon anywhere in this module.  Floats appear only as (a) inputs to snap() and (b) approximate start values of
floor(), which are then corrected by exact sign tests.
"""
from __future__ import annotations

import math
from fractions import Fraction as Fr
from functools import cmp_to_key

from compiler.coordinates import Q_EXP

LOG2 = -Q_EXP                       # 17
SCALE = 1 << LOG2                   # lattice units per metre
UNIT_M = math.ldexp(1.0, Q_EXP)     # metres per lattice unit (exact power of two)


# ------------------------------------------------------------------------------------------------------ lattice
def snap(x) -> int:
    """metres -> lattice int, round-half-even of the exact value (float scaling by 2^17 is exact)."""
    if isinstance(x, Fr):
        return round(x * SCALE)
    v = float(x) * SCALE
    if not math.isfinite(v):
        raise ValueError("non-finite coordinate")
    return round(v)


def snap_pt(p):
    return (snap(p[0]), snap(p[1]))


def to_m(i) -> float:
    """lattice int -> metres (exact float for |i| < 2^53)."""
    return math.ldexp(float(i), Q_EXP) if isinstance(i, int) else float(i) * UNIT_M


def ratio(m) -> Fr:
    """A slope given as float -> the Fraction of its shortest decimal repr (0.67 -> 67/100): deterministic, platform free."""
    return m if isinstance(m, Fr) else Fr(repr(float(m)))


def sgn(x) -> int:
    return (x > 0) - (x < 0)


# ------------------------------------------------------------------------------------------------ surd signs
def sign2(a, b, s) -> int:
    """sign(a + b sqrt(s)), a, b, s rational, s >= 0."""
    sa, sb = sgn(a), sgn(b)
    if sb == 0 or s == 0:
        return sa
    if sa == 0 or sa == sb:
        return sb if sa == 0 else sa
    return sa * sgn(a * a - b * b * s)


def sign4(a, b, c, d, s, t) -> int:
    """sign(a + b sqrt s + c sqrt t + d sqrt(st)) = sign(X + Y sqrt t), X = a + b sqrt s, Y = c + d sqrt s."""
    sX = sign2(a, b, s)
    sY = sign2(c, d, s) if t else 0
    if sY == 0:
        return sX
    if sX == 0 or sX == sY:
        return sY if sX == 0 else sX
    p = a * a + b * b * s - t * (c * c + d * d * s)
    q = 2 * (a * b - t * c * d)
    return sX * sign2(p, q, s)


class N:
    """Exact element a + b sqrt(s) + c sqrt(t) + d sqrt(s t) of Q(sqrt s, sqrt t) (s, t >= 0 rational; 0 = unused)."""
    __slots__ = ("a", "b", "c", "d", "s", "t")

    def __init__(self, a=0, b=0, c=0, d=0, s=0, t=0):
        self.a, self.b, self.c, self.d, self.s, self.t = a, b, c, d, s, t

    @staticmethod
    def _st(x, y):
        s = x.s or y.s
        t = x.t or y.t
        if (x.s and y.s and x.s != y.s) or (x.t and y.t and x.t != y.t):
            raise ValueError("mixing elements of different surd fields")
        return s, t

    def _co(self, o):
        if isinstance(o, N):
            return o
        return N(o)

    def __add__(self, o):
        o = self._co(o); s, t = N._st(self, o)
        return N(self.a + o.a, self.b + o.b, self.c + o.c, self.d + o.d, s, t)

    __radd__ = __add__

    def __neg__(self):
        return N(-self.a, -self.b, -self.c, -self.d, self.s, self.t)

    def __sub__(self, o):
        return self + (-self._co(o))

    def __rsub__(self, o):
        return self._co(o) + (-self)

    def __mul__(self, o):
        if not isinstance(o, N):
            return N(self.a * o, self.b * o, self.c * o, self.d * o, self.s, self.t)
        s, t = N._st(self, o)
        a, b, c, d = self.a, self.b, self.c, self.d
        e, f, g, h = o.a, o.b, o.c, o.d
        return N(a * e + b * f * s + c * g * t + d * h * s * t,
                 a * f + b * e + (c * h + d * g) * t,
                 a * g + c * e + (b * h + d * f) * s,
                 a * h + d * e + b * g + c * f, s, t)

    __rmul__ = __mul__

    def sign(self) -> int:
        return sign4(self.a, self.b, self.c, self.d, self.s, self.t)

    def __float__(self):
        rs, rt = math.sqrt(self.s), math.sqrt(self.t)
        return float(self.a) + float(self.b) * rs + float(self.c) * rt + float(self.d) * rs * rt

    def __repr__(self):
        return "N(%s, %s, %s, %s | s=%s t=%s)" % (self.a, self.b, self.c, self.d, self.s, self.t)


def sign(x) -> int:
    return x.sign() if isinstance(x, N) else sgn(x)


def cmp(x, y) -> int:
    return sign(x - y) if (isinstance(x, N) or isinstance(y, N)) else sgn(x - y)


def surd(q, s) -> N:
    """q sqrt(s) as an element (q, s rational)."""
    return N(0, q, 0, 0, s, 0)


def surd_t(q, t) -> N:
    return N(0, 0, q, 0, 0, t)


def floor_div(x, x0, h) -> int:
    """floor((x - x0) / h) exactly (x rational or N; x0, h rational, h > 0)."""
    if not isinstance(x, N):
        return math.floor(Fr(x - x0) / h)
    k = math.floor((float(x) - float(x0)) / float(h))
    while sign(x - (x0 + k * h)) < 0:
        k -= 1
    while sign(x - (x0 + (k + 1) * h)) >= 0:
        k += 1
    return k


def sqrt_lo(x: Fr, bits=40) -> Fr:
    """A rational <= sqrt(x) (x >= 0), within 2^-bits relative."""
    x = Fr(x)
    if x <= 0:
        return Fr(0)
    n, d = x.numerator, x.denominator
    k = max(0, bits - (n.bit_length() - d.bit_length()) // 2)
    r = math.isqrt(n * d << (2 * k))
    return Fr(r, d << k)


def sqrt_hi(x: Fr, bits=40) -> Fr:
    x = Fr(x)
    if x <= 0:
        return Fr(0)
    n, d = x.numerator, x.denominator
    k = max(0, bits - (n.bit_length() - d.bit_length()) // 2)
    r = math.isqrt(n * d << (2 * k))
    if r * r != n * d << (2 * k):
        r += 1
    return Fr(r, d << k)


# --------------------------------------------------------------------------------------------- planar predicates
def cross(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def orient(o, a, b) -> int:
    return sign(cross(o, a, b))


def ring_area2(ring):
    n = len(ring)
    return sum(ring[k][0] * ring[(k + 1) % n][1] - ring[(k + 1) % n][0] * ring[k][1] for k in range(n))


def canon_ring(ring):
    """Lattice ring (ints) -> CCW, starting at the lexicographically smallest vertex.  Exact integer area: a zero-area ring
    is rejected (it has no orientation)."""
    r = [(int(x), int(y)) for x, y in ring]
    a = ring_area2(r)
    if a == 0:
        raise ValueError("ring with zero signed area")
    if a < 0:
        r = r[::-1]
    k = min(range(len(r)), key=lambda i: r[i])
    return tuple(r[k:] + r[:k])


def on_segment(p, a, b) -> bool:
    """p on the CLOSED segment a-b (exact)."""
    if sign(cross(a, b, p)) != 0:
        return False
    return (sign(min(a[0], b[0]) - p[0]) <= 0 <= sign(max(a[0], b[0]) - p[0])
            and sign(min(a[1], b[1]) - p[1]) <= 0 <= sign(max(a[1], b[1]) - p[1]))


def pip(p, ring) -> int:
    """+1 strictly inside, 0 on the boundary, -1 outside (exact; p rational or N, ring of rationals)."""
    n = len(ring)
    inside = False
    for k in range(n):
        a, b = ring[k], ring[(k + 1) % n]
        if on_segment(p, a, b):
            return 0
        ya, yb = a[1], b[1]
        if (sign(ya - p[1]) > 0) != (sign(yb - p[1]) > 0):
            # x of the edge at p.y compared with p.x:  sign(xint - px) * sign(yb - ya)
            s = sign((b[0] - a[0]) * (p[1] - ya) - (p[0] - a[0]) * (yb - ya)) * sgn(yb - ya)
            if s > 0:
                inside = not inside
    return 1 if inside else -1


def is_convex(ring) -> bool:
    n = len(ring)
    s = [sgn(cross(ring[k], ring[(k + 1) % n], ring[(k + 2) % n])) for k in range(n)]
    return all(v >= 0 for v in s) or all(v <= 0 for v in s)


def proper_cross(p, q, a, b) -> bool:
    """Open segments p-q and a-b cross at a single interior point of both (exact)."""
    d1, d2 = orient(p, q, a), orient(p, q, b)
    d3, d4 = orient(a, b, p), orient(a, b, q)
    return d1 * d2 < 0 and d3 * d4 < 0


def collinear_overlap(p, q, a, b) -> bool:
    """Collinear segments sharing a sub-segment of positive length (exact)."""
    if orient(p, q, a) != 0 or orient(p, q, b) != 0:
        return False
    d = (q[0] - p[0], q[1] - p[1])
    pr = lambda r: (r[0] - p[0]) * d[0] + (r[1] - p[1]) * d[1]
    lo1, hi1 = 0, pr(q)
    lo2, hi2 = sorted((pr(a), pr(b)))
    return min(hi1, hi2) > max(lo1, lo2)


def ring_simple(ring) -> bool:
    n = len(ring)
    for i in range(n):
        p, q = ring[i], ring[(i + 1) % n]
        for j in range(i + 1, n):
            a, b = ring[j], ring[(j + 1) % n]
            adj = j == i + 1 or (i == 0 and j == n - 1)
            if proper_cross(p, q, a, b) or collinear_overlap(p, q, a, b):
                return False
            if not adj and (on_segment(a, p, q) or on_segment(b, p, q) or on_segment(p, a, b) or on_segment(q, a, b)):
                return False
    return True


def convex_hull_int(points):
    pts = sorted(set((int(x), int(y)) for x, y in points))
    if len(pts) <= 2:
        return pts
    lo, up = [], []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(up) >= 2 and cross(up[-2], up[-1], p) <= 0:
            up.pop()
        up.append(p)
    return lo[:-1] + up[:-1]


def clip_halfplane(poly, a, b):
    """Convex polygon (rational vertices) clipped to the closed LEFT side of the directed line a->b (exact)."""
    out = []
    n = len(poly)
    for i in range(n):
        p, q = poly[i], poly[(i + 1) % n]
        sp, sq = cross(a, b, p), cross(a, b, q)
        if sp >= 0:
            out.append(p)
        if (sp > 0 and sq < 0) or (sp < 0 and sq > 0):
            t = Fr(sp) / (sp - sq)
            out.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
    return out


def clip_convex(subject, clip_ccw):
    out = list(subject)
    n = len(clip_ccw)
    for k in range(n):
        if not out:
            break
        out = clip_halfplane(out, clip_ccw[k], clip_ccw[(k + 1) % n])
    return out


def area2(poly):
    """Twice the signed area (exact rational)."""
    return ring_area2(poly) if len(poly) >= 3 else 0


def convex_overlap(P, Q) -> bool:
    """Closed convex polygons (rational) intersect (touching counts): separating-axis test, exact."""
    for A, Bp in ((P, Q), (Q, P)):
        n = len(A)
        for k in range(n):
            e = (A[(k + 1) % n][0] - A[k][0], A[(k + 1) % n][1] - A[k][1])
            nx, ny = -e[1], e[0]
            pa = [v[0] * nx + v[1] * ny for v in A]
            pb = [v[0] * nx + v[1] * ny for v in Bp]
            if max(pa) < min(pb) or max(pb) < min(pa):
                return False
    return True


def tri_interiors_overlap(T, U) -> bool:
    """Open interiors of two CCW lattice triangles intersect (exact SAT; touching is NOT overlap)."""
    for A, Bp in ((T, U), (U, T)):
        for k in range(3):
            e = (A[(k + 1) % 3][0] - A[k][0], A[(k + 1) % 3][1] - A[k][1])
            nx, ny = -e[1], e[0]
            pa = [v[0] * nx + v[1] * ny for v in A]
            pb = [v[0] * nx + v[1] * ny for v in Bp]
            if max(pa) <= min(pb) or max(pb) <= min(pa):
                return False
    return True


def segment_clip_param(P, V, poly_ccw):
    """[t0, t1] (rational) of the line P + t V inside a closed convex CCW polygon, or None."""
    lo, hi = None, None
    n = len(poly_ccw)
    for k in range(n):
        a, b = poly_ccw[k], poly_ccw[(k + 1) % n]
        e = (b[0] - a[0], b[1] - a[1])
        c0 = e[0] * (P[1] - a[1]) - e[1] * (P[0] - a[0])         # >= 0 inside
        c1 = e[0] * V[1] - e[1] * V[0]
        if c1 == 0:
            if c0 < 0:
                return None
            continue
        r = Fr(-c0) / c1
        if c1 > 0:
            lo = r if lo is None else max(lo, r)
        else:
            hi = r if hi is None else min(hi, r)
    return lo, hi


# --------------------------------------------------------------------------- exact maxima of linear - m |affine|
def _pos_at(alpha, beta, P, V, m, x) -> bool:
    g = alpha + beta * x
    q = (P[0] + x * V[0]) ** 2 + (P[1] + x * V[1]) ** 2
    return sign2(g, -m, q) > 0 if m else g > 0


def exists_pos_1d(alpha, beta, P, V, m, x0, x1) -> bool:
    """Exact: is alpha + beta x - m |P + x V| > 0 for some x in [x0, x1]?  (all rational, m >= 0, x0 <= x1)
    f is concave.  If neither end is positive, a positive set strictly inside is an interval (r1, r2) between the roots of
    h = g^2 - m^2 |P + xV|^2 with h's leading coefficient < 0; it is positive iff g > 0 at the vertex c of h and c is
    strictly inside (x0, x1)."""
    if x1 < x0:
        return False
    if _pos_at(alpha, beta, P, V, m, x0) or _pos_at(alpha, beta, P, V, m, x1):
        return True
    if x1 == x0 or m == 0:
        return False
    A = V[0] ** 2 + V[1] ** 2
    Bq = 2 * (P[0] * V[0] + P[1] * V[1])
    C = P[0] ** 2 + P[1] ** 2
    m2 = m * m
    a2 = beta * beta - m2 * A
    a1 = 2 * alpha * beta - m2 * Bq
    a0 = alpha * alpha - m2 * C
    if a2 >= 0:
        return False
    if a1 * a1 - 4 * a2 * a0 <= 0:
        return False
    c = Fr(-a1) / (2 * a2)
    return x0 < c < x1 and alpha + beta * c > 0


def exists_pos_box(c0, cu, cv, M0, Mu, Mv, m, u0=0, u1=1, v0=0, v1=1) -> bool:
    """Exact: is c0 + cu u + cv v - m |M0 + Mu u + Mv v| > 0 somewhere on the box?  Concave: the maximum is on the box
    boundary or at the interior kink M = 0 (a smooth interior stationary point lies on a ray through the kink and has the
    kink's value; a singular [Mu Mv] makes f linear along its null direction)."""
    if u1 < u0 or v1 < v0:
        return False
    for u in (u0, u1):
        if exists_pos_1d(c0 + cu * u, cv, (M0[0] + Mu[0] * u, M0[1] + Mu[1] * u), Mv, m, v0, v1):
            return True
    for v in (v0, v1):
        if exists_pos_1d(c0 + cv * v, cu, (M0[0] + Mv[0] * v, M0[1] + Mv[1] * v), Mu, m, u0, u1):
            return True
    det = Mu[0] * Mv[1] - Mu[1] * Mv[0]
    if det != 0:
        u = Fr(-M0[0] * Mv[1] + Mv[0] * M0[1]) / det
        v = Fr(-Mu[0] * M0[1] + M0[0] * Mu[1]) / det
        if u0 <= u <= u1 and v0 <= v <= v1 and c0 + cu * u + cv * v > 0:
            return True
    return False


# ----------------------------------------------------------------------------------------- exact baseline access
class ExactField:
    """Exact view of a plgeom.PLField / ConstField in lattice units.  planes are (c0, cx, cy) Fractions in lattice units
    (z = c0 + cx x + cy y); None = unsupported (NaN node) or outside the field."""

    def __init__(self, B):
        self.B = B
        self.const = not hasattr(B, "Z")
        if self.const:
            self.zc = Fr(float(B.z)) * SCALE
            return
        self.x0, self.y0, self.h = snap(B.x0), snap(B.y0), snap(B.h)
        if (to_m(self.x0), to_m(self.y0), to_m(self.h)) != (B.x0, B.y0, B.h):
            raise ValueError("PLField origin/spacing must lie on the 2^-17 m lattice")
        self.nx, self.ny = B.nx, B.ny
        self._cache = {}

    def node_z(self, i, j):
        z = float(self.B.Z[j, i])
        return None if not math.isfinite(z) else Fr(z) * SCALE

    def plane(self, i, j, upper):
        key = (i, j, upper)
        if key in self._cache:
            return self._cache[key]
        out = None
        if 0 <= i < self.nx - 1 and 0 <= j < self.ny - 1:
            z00, z10, z11, z01 = self.node_z(i, j), self.node_z(i + 1, j), self.node_z(i + 1, j + 1), self.node_z(i, j + 1)
            h = self.h
            xa, ya = self.x0 + i * h, self.y0 + j * h
            if not upper and None not in (z00, z10, z11):
                cx, cy = (z10 - z00) / h, (z11 - z10) / h
                out = (z00 - cx * xa - cy * ya, cx, cy)
            elif upper and None not in (z00, z11, z01):
                cx, cy = (z11 - z01) / h, (z01 - z00) / h
                out = (z00 - cx * xa - cy * ya, cx, cy)
        self._cache[key] = out
        return out

    def tri_vertices(self, i, j, upper):
        h = self.h
        xa, ya = self.x0 + i * h, self.y0 + j * h
        if upper:
            return ((xa, ya), (xa + h, ya + h), (xa, ya + h))
        return ((xa, ya), (xa + h, ya), (xa + h, ya + h))

    def containing(self, p):
        """[(i, j, upper)] of the field triangles whose CLOSURE contains p (exact); [] outside the field."""
        if self.const:
            return [None]
        h = self.h
        ki, kj = floor_div(p[0], self.x0, h), floor_div(p[1], self.y0, h)
        out = []
        for i in (ki - 1, ki):
            for j in (kj - 1, kj):
                if not (0 <= i < self.nx - 1 and 0 <= j < self.ny - 1):
                    continue
                for up in (False, True):
                    T = self.tri_vertices(i, j, up)
                    if all(orient(T[k], T[(k + 1) % 3], p) >= 0 for k in range(3)):
                        out.append((i, j, up))
        return out

    def value(self, p):
        """(supported, z) at p: supported iff p is in the field and EVERY triangle whose closure contains p is supported."""
        if self.const:
            return True, self.zc
        tris = self.containing(p)
        if not tris:
            return False, None
        pl = [self.plane(*t) for t in tris]
        if any(q is None for q in pl):
            return False, None
        c0, cx, cy = pl[0]
        return True, c0 + cx * p[0] + cy * p[1]

    def plane_at(self, p):
        """plane of a supported triangle containing p, None if unsupported/outside."""
        if self.const:
            return (self.zc, 0, 0)
        tris = self.containing(p)
        if not tris:
            return None
        pl = [self.plane(*t) for t in tris]
        return None if any(q is None for q in pl) else pl[0]

    # -- crossings of a parametric line P + tau V (P rational or N, V rational) with triangle edges, tau in (t0, t1)
    def line_breaks(self, P, V, t0, t1):
        if self.const:
            return []
        out = []
        h = self.h
        fP = (float(P[0]), float(P[1]))
        f0, f1 = float(t0), float(t1)
        for comp, base, dv in ((lambda q: q[0], self.x0, V[0]), (lambda q: q[1], self.y0, V[1]),
                               (lambda q: q[0] - q[1], self.x0 - self.y0, V[0] - V[1])):
            if dv == 0:
                continue
            pv = comp(fP)
            ends = sorted(((pv + f0 * dv - base) / h, (pv + f1 * dv - base) / h))
            for k in range(math.floor(ends[0]) - 1, math.ceil(ends[1]) + 2):
                num = base + k * h - comp(P)
                tau = num * Fr(1, dv) if isinstance(num, N) else Fr(num) / dv
                if cmp(tau, t0) > 0 and cmp(tau, t1) < 0:
                    out.append(tau)
        return out


def sort_unique(vals):
    vals = sorted(vals, key=cmp_to_key(cmp))
    out = []
    for v in vals:
        if not out or cmp(v, out[-1]) != 0:
            out.append(v)
    return out


def mid(a, b):
    return (a + b) * Fr(1, 2)


def point_on(P, V, tau):
    return (P[0] + tau * V[0], P[1] + tau * V[1])


def polygon_breaks(P, V, ring, t0, t1):
    """tau in (t0, t1) where P + tau V crosses an edge of the ring (rational ring; P rational or N, V rational)."""
    out = []
    n = len(ring)
    for k in range(n):
        a, b = ring[k], ring[(k + 1) % n]
        E = (b[0] - a[0], b[1] - a[1])
        den = V[0] * E[1] - V[1] * E[0]
        if den == 0:
            continue
        w = (a[0] - P[0], a[1] - P[1])
        tn = w[0] * E[1] - w[1] * E[0]
        mn = w[0] * V[1] - w[1] * V[0]
        tau = tn * Fr(1, den)
        mu = mn * Fr(1, den)
        if sign(mu) >= 0 and sign(mu - 1) <= 0 and cmp(tau, t0) > 0 and cmp(tau, t1) < 0:
            out.append(tau)
    return out
