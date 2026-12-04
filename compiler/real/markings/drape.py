"""MARK-1 projection onto the FINAL delivered road surface.

The support surface of a marking is the set of delivered up-facing triangles of the features that carry its road key
(identity, not 'topmost surface': a marking on a road under a bridge never jumps onto the deck). A plan polyline is
split at every crossing with a support-triangle edge and each vertex takes the height of the triangle that contains
the sub-segment's midpoint, so every draped sub-segment lies INSIDE one planar triangle: the draped line is on the
piecewise-linear surface to float rounding (no chord floating over a crest or burying in a sag), on curves, slopes,
banking, decks and tunnel roads alike. Sub-segments with no support are cut out and reported (never extrapolated)."""
from __future__ import annotations

import numpy as np
import shapely


class Surface:
    def __init__(self, V, T, tri_feature):
        """V (n,3) ENU metres, T (m,3) int, tri_feature (m,) feature id per triangle (up-facing only are kept)."""
        V = np.asarray(V, float)
        T = np.asarray(T, np.int64)
        P = V[T]
        nz = (P[:, 1, 0] - P[:, 0, 0]) * (P[:, 2, 1] - P[:, 0, 1]) - (P[:, 1, 1] - P[:, 0, 1]) * (P[:, 2, 0] - P[:, 0, 0])
        # keep UP-facing triangles only (delivered winding is counter-clockwise seen from outside): drops walls,
        # kerbs, fascias and slab undersides, which a marking can never lie on
        keep = nz > 1e-10
        self.P = P[keep]
        self.fid = np.asarray(tri_feature)[keep]
        self.polys = shapely.polygons(self.P[:, :, :2])
        self.tree = shapely.STRtree(self.polys)
        self.step_tol = 0.001            # m: a support step larger than this breaks the marking (reported)
        self.steps = []

    def union(self, grid=0.0005):
        return shapely.union_all(self.polys, grid_size=grid)

    def _bary(self, i, xy):
        a, b, c = self.P[i, 0, :2], self.P[i, 1, :2], self.P[i, 2, :2]
        d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        l1 = ((b[1] - c[1]) * (xy[0] - c[0]) + (c[0] - b[0]) * (xy[1] - c[1])) / d
        l2 = ((c[1] - a[1]) * (xy[0] - c[0]) + (a[0] - c[0]) * (xy[1] - c[1])) / d
        return l1, l2, 1.0 - l1 - l2

    def z_on(self, i, xy):
        l1, l2, l3 = self._bary(i, xy)
        return l1 * self.P[i, 0, 2] + l2 * self.P[i, 1, 2] + l3 * self.P[i, 2, 2]

    def locate(self, xy, cand=None, eps=1e-9):
        cand = self.tree.query(shapely.points(xy)) if cand is None else cand
        for i in cand:
            l = self._bary(int(i), xy)
            if min(l) >= -eps:
                return int(i)
        return -1

    def drape(self, xy):
        """Plan polyline (k,2) -> list of draped runs [(k',3) ENU array, [feature id per segment]], plus the
        unsupported plan length (m)."""
        xy = np.asarray(xy, float)
        runs, cur, curf, miss = [], [], [], 0.0
        for a, b in zip(xy[:-1], xy[1:]):
            seg = shapely.linestrings([a, b])
            cand = self.tree.query(seg)
            d = b - a
            ts = {0.0, 1.0}
            for i in cand:
                for e in range(3):
                    p, q = self.P[i, e, :2], self.P[i, (e + 1) % 3, :2]
                    r = q - p
                    den = d[0] * r[1] - d[1] * r[0]
                    if abs(den) < 1e-15:
                        continue
                    w = p - a
                    t = (w[0] * r[1] - w[1] * r[0]) / den
                    u = (w[0] * d[1] - w[1] * d[0]) / den
                    if 0.0 < t < 1.0 and -1e-12 <= u <= 1 + 1e-12:
                        ts.add(float(t))
            ts = sorted(ts)
            for t0, t1 in zip(ts[:-1], ts[1:]):
                if t1 - t0 < 1e-9:
                    continue
                m = a + 0.5 * (t0 + t1) * d
                i = self.locate(m, cand)
                p0, p1 = a + t0 * d, a + t1 * d
                if i < 0:
                    miss += (t1 - t0) * float(np.hypot(*d))
                    if cur:
                        runs.append((np.array(cur), curf))
                    cur, curf = [], []
                    continue
                z0, z1 = self.z_on(i, p0), self.z_on(i, p1)
                if cur and abs(z0 - cur[-1][2]) > self.step_tol:
                    # non-conforming support edge (a surface step): the marking breaks here, both runs stay on their
                    # own triangles; reported as a joint step, never smoothed
                    self.steps.append((float(p0[0]), float(p0[1]), float(z0 - cur[-1][2])))
                    runs.append((np.array(cur), curf))
                    cur, curf = [], []
                if not cur:
                    cur.append([p0[0], p0[1], z0])
                cur.append([p1[0], p1[1], z1])
                curf.append(self.fid[i])
        if cur:
            runs.append((np.array(cur), curf))
        return runs, miss
