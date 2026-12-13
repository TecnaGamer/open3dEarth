"""Exact planar predicates for the footprint gate (EDIT-6 round 2). No float decides anything here.

Every coordinate is a Fraction in MILLIMETRES: an op polygon is integer mm; a source or candidate polygon (float64 metres)
is converted to the exact rational value of its float64 numbers (float.as_integer_ratio), times 1000. The shapely float
geometry kept next to it (`XPoly.g`, metres) is used for ONE thing only: a certified bracket. A float distance or
intersection is trusted only when it is further than MARGIN_M from the decision boundary (float64 error at these
magnitudes is below 1e-8 m, the margin is 1e-6 m).

NUMERIC DOMAIN (checked, never assumed): every coordinate is a finite float64 metre value with |v| <= DOMAIN_M (1e8 m =
1e11 mm; the largest supported grid coordinate is about 1e6 m). Inside it float(Fraction) is correctly rounded, so a float
mm value differs from the exact one by at most 1e11 * 2**-53 = 1.1e-5 mm, less than a hundredth of the bracket
margin MARGIN_M * 1000 = 1e-3 mm. A coordinate outside it (NaN, an infinity, a larger magnitude) raises DomainError, which
the callers turn into a coded failure.

WHAT THE FLOAT MAY DO: only SELECT CANDIDATES conservatively (a float bounding-box filter widened by the margin: a superset
of the exact answer inside the domain). Every final decision (within, touches, overlap, meets_box, floor index of a
boundary-near value) is made in rationals. No GEOS predicate, buffer or distance decides anything here.
"""
from __future__ import annotations

import math
from fractions import Fraction

import numpy as np
import shapely

MARGIN_M = 1e-6                     # half-width of the conservative float candidate filter (metres); never a decision threshold
DOMAIN_M = 1e8                      # numeric domain: finite coordinates with |v| <= DOMAIN_M metres
_Z = Fraction(0)


class DomainError(ValueError):
    """a coordinate outside the numeric domain (NaN, infinity, or beyond DOMAIN_M)"""


def check_domain(a, what: str = "coordinates"):
    v = np.asarray(a, np.float64)
    if v.size and not (np.isfinite(v).all() and float(np.abs(v).max()) <= DOMAIN_M):
        raise DomainError(f"{what}: a non-finite value or a magnitude above {DOMAIN_M:g} m")


def _F(v) -> Fraction:
    return v if isinstance(v, Fraction) else Fraction(v)


def mm_of_float_m(v: float) -> Fraction:
    """exact millimetres of a float64 metre value"""
    return Fraction(float(v)) * 1000


def orient(a, b, c) -> int:
    v = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    return (v > 0) - (v < 0)


def area2(ring) -> Fraction:
    return sum((ring[i][0] * ring[(i + 1) % len(ring)][1] - ring[(i + 1) % len(ring)][0] * ring[i][1]) for i in range(len(ring)))


def on_seg(a, b, p) -> bool:
    return (orient(a, b, p) == 0 and min(a[0], b[0]) <= p[0] <= max(a[0], b[0]) and min(a[1], b[1]) <= p[1] <= max(a[1], b[1]))


class XPoly:
    """A polygon with holes. rings[0] is the shell, CCW; the others holes, CW: the interior is LEFT of every directed edge.
    Coordinates are Fraction mm. `g` is the float shapely geometry in metres (bracket only)."""
    __slots__ = ("rings", "g", "_segs", "_edges")

    def __init__(self, rings, g):
        self.rings, self.g, self._segs, self._edges = rings, g, None, None

    # ---- constructors -----------------------------------------------------------------------------------------------
    @classmethod
    def from_op(cls, geom: dict):
        """geom: {"ring": [[x_mm, y_mm]...], "holes": [...]} integer mm (schema-validated)"""
        rings = [[(Fraction(int(x)), Fraction(int(y))) for x, y in geom["ring"]]]
        rings += [[(Fraction(int(x)), Fraction(int(y))) for x, y in h] for h in geom.get("holes") or []]
        g = shapely.Polygon([(x / 1000.0, y / 1000.0) for x, y in geom["ring"]],
                            [[(x / 1000.0, y / 1000.0) for x, y in h] for h in geom.get("holes") or []])
        return cls(cls._orient(rings), g)

    @classmethod
    def from_shapely(cls, g):
        """a single polygon (float metres). A MultiPolygon is refused (callers pass the parts)."""
        if g.geom_type != "Polygon":
            raise ValueError(f"exact polygon needs a Polygon, got {g.geom_type}")
        check_domain(np.array([c for r in [g.exterior] + list(g.interiors) for c in r.coords], np.float64).reshape(-1, 2)[:, :2], "polygon")
        rings = [[(mm_of_float_m(x), mm_of_float_m(y)) for x, y, *_ in r.coords[:-1]] for r in [g.exterior] + list(g.interiors)]
        return cls(cls._orient(rings), g)

    @staticmethod
    def _dedup(r):
        """drop consecutive (cyclic) repeated vertices: the closed region is unchanged and no edge has zero length"""
        out = []
        for p in r:
            if not out or p != out[-1]:
                out.append(p)
        while len(out) > 1 and out[0] == out[-1]:
            out.pop()
        return out

    @classmethod
    def _orient(cls, rings):
        out = []
        for i, r in enumerate(rings):
            r = cls._dedup(r)
            s = area2(r)
            ccw = s > 0
            out.append(list(r) if ccw == (i == 0) else list(reversed(r)))
        return out

    # ---- derived ----------------------------------------------------------------------------------------------------
    def edges(self):
        """[(p, q)] directed edges, interior on the left"""
        if self._edges is None:
            self._edges = [(r[i], r[(i + 1) % len(r)]) for r in self.rings for i in range(len(r))]
        return self._edges

    def segs(self) -> np.ndarray:
        """(n, 4) float mm (x0, y0, x1, y1) of the edges: for prefilters only"""
        if self._segs is None:
            self._segs = np.array([[float(p[0]), float(p[1]), float(q[0]), float(q[1])] for p, q in self.edges()], np.float64).reshape(-1, 4)
        return self._segs

    def bbox_mm(self):
        """float (x0, y0, x1, y1) in mm of the vertices (within 1.1e-5 mm of exact inside the domain)"""
        s = self.segs()
        if not len(s):
            return (0.0, 0.0, -1.0, -1.0)
        return (float(min(s[:, 0].min(), s[:, 2].min())), float(min(s[:, 1].min(), s[:, 3].min())),
                float(max(s[:, 0].max(), s[:, 2].max())), float(max(s[:, 1].max(), s[:, 3].max())))

    def area2_mm2(self) -> Fraction:
        """twice the exact area in mm^2"""
        return sum((area2(r) for r in self.rings[:1]), _Z) - sum((-area2(r) for r in self.rings[1:]), _Z)

    def point(self, p) -> int:
        """1 strictly inside, 0 on the boundary, -1 outside (exact, holes honoured)"""
        for a, b in self._near_edges(p):
            if on_seg(a, b, p):
                return 0
        inside = False
        x, y = p
        s = self.segs()
        tol = MARGIN_M * 1000.0
        py = float(y)
        m = (np.minimum(s[:, 1], s[:, 3]) - tol <= py) & (py <= np.maximum(s[:, 1], s[:, 3]) + tol)
        e = self.edges()
        for i in np.nonzero(m)[0].tolist():                # candidates only (a superset of the edges that straddle y); exact below
            a, b = e[i]
            if (a[1] > y) != (b[1] > y):
                # x of the crossing compared exactly with x: p is left of the crossing iff orientation sign matches
                t = (y - a[1]) / (b[1] - a[1])
                if x < a[0] + t * (b[0] - a[0]):
                    inside = not inside
        return 1 if inside else -1

    def _near_edges(self, p):
        s = self.segs()
        if not len(s):
            return []
        px, py = float(p[0]), float(p[1])
        tol = MARGIN_M * 1000.0
        m = ((np.minimum(s[:, 0], s[:, 2]) - tol <= px) & (px <= np.maximum(s[:, 0], s[:, 2]) + tol)
             & (np.minimum(s[:, 1], s[:, 3]) - tol <= py) & (py <= np.maximum(s[:, 1], s[:, 3]) + tol))
        e = self.edges()
        return [e[i] for i in np.nonzero(m)[0]]


# ---- segment arithmetic ------------------------------------------------------------------------------------------------
def seg_inter(a, b, c, d):
    """intersection of closed segments ab and cd. -> None | ("pt", point, ta, tc) | ("col", [points of the overlap])"""
    r = (b[0] - a[0], b[1] - a[1])
    s = (d[0] - c[0], d[1] - c[1])
    den = r[0] * s[1] - r[1] * s[0]
    ca = (c[0] - a[0], c[1] - a[1])
    if den != 0:
        ta = (ca[0] * s[1] - ca[1] * s[0]) / den
        tc = (ca[0] * r[1] - ca[1] * r[0]) / den
        if 0 <= ta <= 1 and 0 <= tc <= 1:
            return ("pt", (a[0] + ta * r[0], a[1] + ta * r[1]), ta, tc)
        return None
    if ca[0] * r[1] - ca[1] * r[0] != 0:
        return None                                              # parallel, not collinear
    pts = [p for p in (a, b) if on_seg(c, d, p)] + [p for p in (c, d) if on_seg(a, b, p)]
    if not pts:
        return None
    return ("col", pts)


def point_seg_d2(p, a, b) -> Fraction:
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = dx * dx + dy * dy
    if L == 0:
        return (p[0] - a[0]) ** 2 + (p[1] - a[1]) ** 2
    t = ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L
    t = _Z if t < 0 else Fraction(1) if t > 1 else t
    qx, qy = a[0] + t * dx, a[1] + t * dy
    return (p[0] - qx) ** 2 + (p[1] - qy) ** 2


def seg_seg_d2(a, b, c, d) -> Fraction:
    if seg_inter(a, b, c, d) is not None:
        return _Z
    return min(point_seg_d2(a, c, d), point_seg_d2(b, c, d), point_seg_d2(c, a, b), point_seg_d2(d, a, b))


def _pairs(sa: np.ndarray, sb: np.ndarray, reach_mm: float):
    """index pairs of segments whose float bounding boxes come within reach_mm (+ the bracket margin): a SUPERSET filter"""
    if not len(sa) or not len(sb):
        return np.zeros(0, np.int64), np.zeros(0, np.int64)
    tol = reach_mm + MARGIN_M * 1000.0
    ax0, ax1 = np.minimum(sa[:, 0], sa[:, 2]), np.maximum(sa[:, 0], sa[:, 2])
    ay0, ay1 = np.minimum(sa[:, 1], sa[:, 3]), np.maximum(sa[:, 1], sa[:, 3])
    bx0, bx1 = np.minimum(sb[:, 0], sb[:, 2]), np.maximum(sb[:, 0], sb[:, 2])
    by0, by1 = np.minimum(sb[:, 1], sb[:, 3]), np.maximum(sb[:, 1], sb[:, 3])
    m = ((ax0[:, None] - tol <= bx1[None, :]) & (bx0[None, :] - tol <= ax1[:, None])
         & (ay0[:, None] - tol <= by1[None, :]) & (by0[None, :] - tol <= ay1[:, None]))
    return np.nonzero(m)


# ---- polygon predicates -----------------------------------------------------------------------------------------------
def dist2(a: XPoly, b: XPoly, reach_mm: float | None = None) -> Fraction:
    """exact squared distance (mm^2) between two closed polygonal regions. `reach_mm` (a float superset bound, optional)
    limits the segment pairs examined; the caller guarantees the true distance is within it."""
    if _contains_vertex(a, b) or _contains_vertex(b, a):
        return _Z
    ea, eb = a.edges(), b.edges()
    if reach_mm is None:
        ii, jj = np.meshgrid(np.arange(len(ea)), np.arange(len(eb)), indexing="ij")
        ii, jj = ii.ravel(), jj.ravel()
    else:
        ii, jj = _pairs(a.segs(), b.segs(), reach_mm)
    best = None
    for i, j in zip(ii.tolist(), jj.tolist()):
        d = seg_seg_d2(ea[i][0], ea[i][1], eb[j][0], eb[j][1])
        if best is None or d < best:
            best = d
            if best == 0:
                return _Z
    if best is None:
        raise ValueError("no segment pair within the reach: the caller's bound is wrong")
    return best


def _contains_vertex(a: XPoly, b: XPoly) -> bool:
    """some vertex of b lies in the closed region of a (then the regions meet)"""
    for r in b.rings:
        for p in r[:1]:
            if a.point(p) >= 0:
                return True
    return False


def float_dist_mm(a: XPoly, b: XPoly) -> float:
    """GEOS distance in mm: DIAGNOSTIC ONLY (messages); no decision uses it"""
    return shapely.distance(a.g, b.g) * 1000.0


def _bbox_gap_mm(a: XPoly, b: XPoly) -> float:
    """float lower bound (to within the margin) of the distance between two polygons: the gap of their bounding boxes"""
    ax0, ay0, ax1, ay1 = a.bbox_mm()
    bx0, by0, bx1, by1 = b.bbox_mm()
    dx, dy = max(ax0 - bx1, bx0 - ax1, 0.0), max(ay0 - by1, by0 - ay1, 0.0)
    return math.hypot(dx, dy)


def within(a: XPoly, b: XPoly, d_mm: int) -> bool:
    """exact: distance(a, b) <= d_mm (closed regions). The bounding boxes (widened by the margin) and the segment-pair filter
    only choose candidates; the decision is a rational squared distance against d_mm squared."""
    if _bbox_gap_mm(a, b) > d_mm + MARGIN_M * 1000.0:
        return False
    if _contains_vertex(a, b) or _contains_vertex(b, a):
        return True
    ea, eb = a.edges(), b.edges()
    ii, jj = _pairs(a.segs(), b.segs(), float(d_mm) + 1.0)
    lim = Fraction(d_mm) ** 2
    for i, j in zip(ii.tolist(), jj.tolist()):
        if seg_seg_d2(ea[i][0], ea[i][1], eb[j][0], eb[j][1]) <= lim:
            return True
    return False


def touches_or_meets(a: XPoly, b: XPoly) -> bool:
    """exact: the closed regions share a point"""
    return within(a, b, 0)


def overlap(a: XPoly, b: XPoly) -> bool:
    """exact: the INTERIORS of a and b intersect (positive-area overlap, however small). Touching along an edge or at a
    point is not an overlap. See the module notes: a boundary piece of one polygon lying strictly inside the other, or
    along the other's boundary with the interiors on the same side, or a proper crossing, exist iff the interiors meet."""
    if _bbox_gap_mm(a, b) > MARGIN_M * 1000.0:
        return False
    return _one_way(a, b) or _one_way(b, a)


def _one_way(a: XPoly, b: XPoly) -> bool:
    ea, eb = a.edges(), b.edges()
    ii, jj = _pairs(a.segs(), b.segs(), 0.0)
    near = {}
    for i, j in zip(ii.tolist(), jj.tolist()):
        near.setdefault(i, []).append(j)
    for i, (p, q) in enumerate(ea):
        if p == q:
            continue                                          # a zero-length edge bounds nothing (constructors also drop them)
        ts = {_Z, Fraction(1)}
        cols = []
        for j in near.get(i, ()):
            c, d = eb[j]
            res = seg_inter(p, q, c, d)
            if res is None:
                continue
            if res[0] == "pt":
                _, pt, ta, tc = res
                if 0 < ta < 1 and 0 < tc < 1:
                    return True                               # proper crossing of two boundaries
                ts.add(ta)
            else:
                cols.append((c, d))
                dx, dy = q[0] - p[0], q[1] - p[1]
                for pt in res[1]:
                    ts.add(((pt[0] - p[0]) * dx + (pt[1] - p[1]) * dy) / (dx * dx + dy * dy))
        order = sorted(ts)
        for t0, t1 in zip(order, order[1:]):
            if t0 == t1:
                continue
            tm = (t0 + t1) / 2
            m = (p[0] + tm * (q[0] - p[0]), p[1] + tm * (q[1] - p[1]))
            where = b.point(m)
            if where > 0:
                return True
            if where == 0:
                for c, d in cols:
                    if on_seg(c, d, m):
                        if (q[0] - p[0]) * (d[0] - c[0]) + (q[1] - p[1]) * (d[1] - c[1]) > 0:
                            return True                       # the interiors lie on the same side of the shared piece
                        break
    return False


def meets_box(a: XPoly, x0, y0, x1, y1) -> bool:
    """exact: the closed rectangle [x0,x1] x [y0,y1] (mm Fractions) shares a point with the closed region of a"""
    corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    sg = a.segs()
    tol = MARGIN_M * 1000.0
    fx0, fy0, fx1, fy1 = float(x0), float(y0), float(x1), float(y1)
    near = ((np.maximum(sg[:, 0], sg[:, 2]) >= fx0 - tol) & (np.minimum(sg[:, 0], sg[:, 2]) <= fx1 + tol)
            & (np.maximum(sg[:, 1], sg[:, 3]) >= fy0 - tol) & (np.minimum(sg[:, 1], sg[:, 3]) <= fy1 + tol))
    ed = a.edges()
    for p, q in (ed[i] for i in np.nonzero(near)[0].tolist()):         # candidate edges by a conservative float filter
        if (x0 <= p[0] <= x1 and y0 <= p[1] <= y1) or (x0 <= q[0] <= x1 and y0 <= q[1] <= y1):
            return True
        if (max(p[0], q[0]) < x0 or min(p[0], q[0]) > x1 or max(p[1], q[1]) < y0 or min(p[1], q[1]) > y1):
            continue
        for k in range(4):
            if seg_inter(p, q, corners[k], corners[(k + 1) % 4]) is not None:
                return True
    return a.point(corners[0]) >= 0                    # no boundary reaches the box: it is wholly inside or wholly outside


# ---- exact grid indices -----------------------------------------------------------------------------------------------
def cell_index(v_m: np.ndarray, origin_mm: int, cell_mm: int):
    """(floor index, on_boundary) of float64 metre values on the grid origin_mm + k * cell_mm (integers), exactly.
    The float quotient only SELECTS the entries that lie within 1e-6 of a boundary; those are resolved in rationals."""
    v = np.asarray(v_m, np.float64)
    check_domain(v, "grid coordinate")
    q = (v * 1000.0 - origin_mm) / cell_mm
    n = np.floor(q).astype(np.int64)
    bnd = np.zeros(v.shape, bool)
    # rounding error of q: three float operations, each within 2**-53 of its result (bounded by the operand magnitudes);
    # an entry within that bound of an integer is resolved in rationals, the others cannot change floor
    tol = 1e-9 + 6 * 1.2e-16 * (np.abs(v) * 1000.0 + abs(origin_mm) + np.abs(q) * cell_mm) / cell_mm
    near = np.nonzero(np.abs(q - np.round(q)) <= tol)
    for idx in zip(*near):
        f = (Fraction(float(v[idx])) * 1000 - origin_mm) / cell_mm
        n[idx] = f.numerator // f.denominator
        bnd[idx] = f.denominator == 1
    return n, bnd
