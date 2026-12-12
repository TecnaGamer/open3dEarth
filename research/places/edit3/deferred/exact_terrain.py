# DEFERRED (not importable from compiler/): exact rational terrain gate for footprint edits, removed from Milestone A.
# Milestone A accepts only edits that cannot change terrain (building.set, tree ops, review-mark, note); footprint ops
# (building.add/replace/delete) are rejected with OPS_FOOTPRINT_DEFERRED. Kept for the later milestone with a redesigned gate.
# Open review findings (item 20 stays open):
#  1. Real (nonplanar) terrain: a retriangulation near a cut changes heights by more than one float32 step, so this exact
#     gate would refuse legitimate footprint edits on real tiles; only planar toy terrain was validated.
#  2. The cut is taken from the edited buildings' own meshes; a sliver/8 um shift class of changes outside the cut was
#     closed here only for planar fixtures (area equality + one float32 spacing), not shown for real terrain.
"""EXACT comparison of two terrain meshes outside the cut footprint (EDIT-3 fix round 5; replaces every tolerance-based
terrain gate). All geometry is evaluated in exact rational arithmetic (fractions.Fraction built from the float64 vertex
values, which are float32 heights and coordinates held exactly); nothing is sampled, no area threshold exists, and no
float geometry library decides an outcome (shapely's STRtree is used only to PRE-SELECT candidate pairs by bounding box,
which can only add pairs, never remove one).

The invariant, per terrain tile, with `cut` the union of the triangles of the edited buildings' own meshes (old and new):
  (S) triangles identical in both meshes (same three (x, y, z) vertices) are common and need no further test;
  (D) domain: for every triangle T that is not common, the exact area of T outside the cut equals the sum, over the
      triangles U of the OTHER mesh, of the exact area of T and U outside the cut (checked in both directions: nothing
      lost, nothing added, nothing double-covered);
  (H) height: on every piece of positive exact area where a triangle of one mesh overlaps a triangle of the other outside
      the cut, the two planes differ by at most ONE float32 spacing (np.spacing at the largest |z| involved) at every
      vertex of the piece (linear functions: the maximum is at a vertex). That is the float32 representation limit of the
      heights themselves (a vertex inserted on the cut boundary is stored rounded to float32), not a geometric slack:
      at 10 m it is 0.95 micrometre, and a 8 micrometre uniform shift is rejected."""
from __future__ import annotations

from collections import Counter
from fractions import Fraction

import numpy as np
import shapely

ZERO = Fraction(0)


def _F(v):
    return Fraction(float(v))


def _area2(poly) -> Fraction:
    s = ZERO
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        s += x0 * y1 - x1 * y0
    return s


def _ccw(tri):
    """vertices (x, y) as Fractions, counter-clockwise"""
    if _area2(tri) < 0:
        return [tri[0], tri[2], tri[1]]
    return list(tri)


def _clip_half(poly, p, q, keep_left: bool):
    """Sutherland-Hodgman against the half-plane left (or right) of the directed line p->q, exact; closed half-plane"""
    if not poly:
        return poly
    out = []
    dx, dy = q[0] - p[0], q[1] - p[1]

    def side(r):
        v = dx * (r[1] - p[1]) - dy * (r[0] - p[0])
        return v if keep_left else -v
    n = len(poly)
    for i in range(n):
        r, s = poly[i], poly[(i + 1) % n]
        sr, ss = side(r), side(s)
        if sr >= 0:
            out.append(r)
        if (sr > 0 and ss < 0) or (sr < 0 and ss > 0):
            t = sr / (sr - ss)
            out.append((r[0] + t * (s[0] - r[0]), r[1] + t * (s[1] - r[1])))
    return out


def _clip_tri(poly, tri_ccw):
    for i in range(3):
        poly = _clip_half(poly, tri_ccw[i], tri_ccw[(i + 1) % 3], True)
        if not poly:
            break
    return poly


def _minus_tri(poly, tri_ccw):
    """poly minus a convex triangle: convex pieces (some may be degenerate)"""
    pieces, rest = [], poly
    for i in range(3):
        p, q = tri_ccw[i], tri_ccw[(i + 1) % 3]
        pieces.append(_clip_half(rest, p, q, False))
        rest = _clip_half(rest, p, q, True)
        if not rest:
            break
    return [x for x in pieces if len(x) >= 3]


def _pos(poly) -> bool:
    return len(poly) >= 3 and _area2(poly) != 0


def _outside(pieces, cut_cands):
    for c in cut_cands:
        nxt = []
        for pc in pieces:
            nxt.extend(_minus_tri(pc, c))
        pieces = [x for x in nxt if _pos(x)]
        if not pieces:
            break
    return pieces


class _Mesh:
    def __init__(self, f):
        self.f = f
        v, t = f.verts, f.tris
        self.tri_xyz = v[t] if len(t) else np.zeros((0, 3, 3))
        self.xy = self.tri_xyz[:, :, :2]
        self.polys = shapely.polygons(np.concatenate([self.xy, self.xy[:, :1]], axis=1)) if len(t) else np.array([], dtype=object)
        self.tree = shapely.STRtree(self.polys) if len(t) else None
        self.fx = {}

    def tri(self, i):
        if i not in self.fx:
            self.fx[i] = [tuple(_F(c) for c in p) for p in self.tri_xyz[i].tolist()]     # (x, y, z) Fractions
        return self.fx[i]

    def key(self, i):
        return tuple(sorted(tuple(p) for p in self.tri_xyz[i].tolist()))


def _plane(t3):
    (ax, ay, az), (bx, by, bz), (cx, cy, cz) = t3
    ux, uy, uz, vx, vy, vz = bx - ax, by - ay, bz - az, cx - ax, cy - ay, cz - az
    nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
    return ax, ay, az, nx, ny, nz


def _z(pl, x, y):
    ax, ay, az, nx, ny, nz = pl
    return az - (nx * (x - ax) + ny * (y - ay)) / nz


def _tol(ta3, tb3) -> Fraction:
    zm = max(abs(p[2]) for p in ta3 + tb3)
    return Fraction(float(np.spacing(np.float32(float(zm)))))


def _against(A: _Mesh, B: _Mesh, idx, cut_polys, cut_tris, swap: bool) -> bool:
    """every triangle idx of A (non common): domain coverage by B and height agreement (see module doc)"""
    for i in idx:
        ta = A.tri(i)
        ta_ccw = _ccw([(p[0], p[1]) for p in ta])
        if _area2(ta_ccw) == 0:
            continue
        cands = [] if cut_polys is None else list(cut_polys.query(A.polys[i]))
        cuts = [cut_tris[j] for j in cands]
        want = sum((_area2(x) for x in _outside([ta_ccw], cuts)), ZERO)
        got = ZERO
        pa = _plane(ta)
        if B.tree is not None:
            for j in B.tree.query(A.polys[i]):
                tb = B.tri(j)
                tb_ccw = _ccw([(p[0], p[1]) for p in tb])
                if _area2(tb_ccw) == 0:
                    continue
                inter = _clip_tri(ta_ccw, tb_ccw)
                if not _pos(inter):
                    continue
                pieces = _outside([inter], cuts)
                if not pieces:
                    continue
                pb = _plane(tb)
                tol = _tol(ta, tb)
                for pc in pieces:
                    got += _area2(pc)
                    for (x, y) in pc:
                        if abs(_z(pa, x, y) - _z(pb, x, y)) > tol:
                            return False
        if got != want:
            return False
    return True


def same_terrain_outside(a, b, cut_tri_xy) -> bool:
    """a, b: SceneFeature terrain meshes; cut_tri_xy: (n, 3, 2) float array, triangles of the edited buildings' meshes"""
    A, B = _Mesh(a), _Mesh(b)
    ca, cb = Counter(A.key(i) for i in range(len(a.tris))), Counter(B.key(i) for i in range(len(b.tris)))
    common = ca & cb
    left_a, left_b = [], []
    seen = Counter()
    for i in range(len(a.tris)):
        k = A.key(i)
        if seen[k] < common[k]:
            seen[k] += 1
        else:
            left_a.append(i)
    seen = Counter()
    for i in range(len(b.tris)):
        k = B.key(i)
        if seen[k] < common[k]:
            seen[k] += 1
        else:
            left_b.append(i)
    if not left_a and not left_b:
        return True
    cut_tris = [_ccw([(_F(x), _F(y)) for x, y in t]) for t in cut_tri_xy.tolist()]
    cut_polys = None
    if len(cut_tri_xy):
        cut_polys = shapely.STRtree(shapely.polygons(np.concatenate([cut_tri_xy, cut_tri_xy[:, :1]], axis=1)))
    return _against(A, B, left_a, cut_polys, cut_tris, False) and _against(B, A, left_b, cut_polys, cut_tris, True)
