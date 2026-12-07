"""Reference line + cross-section height law (DESIGN_TERR3 3.2/3.3).

z(s, t) = z_ref(s) + c_side(s) * |t|,  t > 0 left, t < 0 right.  c_l / c_r are OUTWARD-signed crossfall (dz per metre moving away
from the reference line on that side; a crown is negative on both sides).  z_ref is the measured elevation, linear between
vertices: no grade clamp, no smoothing.  The law takes no ground argument.
"""
from __future__ import annotations

import numpy as np

from .envelope import Segment


class RefLine:
    def __init__(self, xy, z, cross_l=None, cross_r=None):
        self.xy = np.asarray(xy, float).reshape(-1, 2)
        n = len(self.xy)
        self.z = np.asarray(z, float).reshape(n)
        self.cl = np.zeros(n) if cross_l is None else np.asarray(cross_l, float).reshape(n)
        self.cr = np.zeros(n) if cross_r is None else np.asarray(cross_r, float).reshape(n)
        d = np.diff(self.xy, axis=0)
        self.seg_len = np.hypot(d[:, 0], d[:, 1])
        if n < 2 or np.any(self.seg_len <= 0):
            raise ValueError("reference line needs >= 2 distinct vertices")
        self.s = np.concatenate([[0.0], np.cumsum(self.seg_len)])
        self.dir = d / self.seg_len[:, None]
        self.nrm = np.stack([-self.dir[:, 1], self.dir[:, 0]], 1)     # left normal
        self.length = float(self.s[-1])

    # --- longitudinal
    def z_ref(self, s):
        return np.interp(s, self.s, self.z)

    def cross(self, s):
        return np.interp(s, self.s, self.cl), np.interp(s, self.s, self.cr)

    def height_st(self, s, t):
        s, t = np.broadcast_arrays(np.asarray(s, float), np.asarray(t, float))
        cl, cr = self.cross(s)
        return self.z_ref(s) + np.where(t >= 0, cl, cr) * np.abs(t)

    def seg_index(self, s):
        return np.clip(np.searchsorted(self.s, s, side="right") - 1, 0, len(self.seg_len) - 1)

    def xy_st(self, s, t):
        s = np.asarray(s, float)
        k = self.seg_index(s)
        base = self.xy[k] + (s - self.s[k])[..., None] * self.dir[k]
        return base + np.asarray(t, float)[..., None] * self.nrm[k]

    # --- inverse
    def locate(self, P):
        """(s, t, seg) of the nearest reference segment for each point (ties -> lower index); s clamped, t measured to the clamped foot."""
        P = np.asarray(P, float).reshape(-1, 2)
        best_d = np.full(len(P), np.inf)
        S = np.zeros(len(P)); T = np.zeros(len(P)); K = np.zeros(len(P), int)
        for k in range(len(self.seg_len)):
            a = self.xy[k]
            u = np.clip((P - a) @ self.dir[k], 0.0, self.seg_len[k])
            foot = a + u[:, None] * self.dir[k]
            r = P - foot
            d = np.hypot(r[:, 0], r[:, 1])
            m = d < best_d - 1e-12
            best_d[m] = d[m]; S[m] = self.s[k] + u[m]; T[m] = (r @ self.nrm[k])[m]; K[m] = k
        return S, T, K

    def height_xy(self, P):
        S, T, _ = self.locate(P)
        return self.height_st(S, T)

    # --- structure
    def subdivide(self, s_list):
        """New RefLine with vertices inserted at the given stations (z and crossfall interpolated: geometry unchanged)."""
        ss = np.unique(np.concatenate([self.s, [x for x in s_list if 0.0 < x < self.length]]))
        P = self.xy_st(np.minimum(ss, np.nextafter(self.length, 0.0)), 0.0)
        P[-1] = self.xy[-1]
        return RefLine(P, self.z_ref(ss), np.interp(ss, self.s, self.cl), np.interp(ss, self.s, self.cr))

    def edge_vertices(self, side, width_fn, miter_max=3.0):
        """Outer-edge polyline of one side (+1 left / -1 right), width_fn(s) -> half width; mitred at vertices.
        Returns (xy (n,2), z (n,))."""
        w = np.array([float(width_fn(float(s))) for s in self.s])
        pts = np.empty_like(self.xy)
        for i in range(len(self.xy)):
            if i == 0:
                n = self.nrm[0]; k = 1.0
            elif i == len(self.xy) - 1:
                n = self.nrm[-1]; k = 1.0
            else:
                m = self.nrm[i - 1] + self.nrm[i]
                ln = np.hypot(*m)
                n = m / ln
                k = min(1.0 / max(float(n @ self.nrm[i]), 1e-9), miter_max)
            pts[i] = self.xy[i] + side * w[i] * k * n
        c = self.cl if side > 0 else self.cr
        return pts, self.z + c * w

    def edge_segments(self, side, width_fn, prefix="E", **kw):
        pts, z = self.edge_vertices(side, width_fn)
        return [Segment(f"{prefix}{i:04d}", tuple(pts[i]), float(z[i]), tuple(pts[i + 1]), float(z[i + 1]),
                        side=_outward_sign(side, pts[i], pts[i + 1], self.xy[i]), **kw) for i in range(len(pts) - 1)]

    # --- the DELIVERED platform (TERR-3-S1a-2): ONE piecewise-linear surface that D_g, the envelope and L0C all read
    def _row(self, s, side, w, miter_max=3.0):
        """(centre xy, centre z, edge xy, edge z) of the station row at s.  Interior reference vertices are mitred exactly as
        edge_vertices; any other station uses the normal of its reference segment."""
        k = int(np.searchsorted(self.s, s))
        if k < len(self.s) and self.s[k] == s:
            cxy = self.xy[k]
            if k == 0 or k == len(self.s) - 1:
                n = self.nrm[min(k, len(self.nrm) - 1)]; f = 1.0
            else:
                m = self.nrm[k - 1] + self.nrm[k]
                n = m / np.hypot(*m)
                f = min(1.0 / max(float(n @ self.nrm[k]), 1e-9), miter_max)
        else:
            j = int(self.seg_index(s))
            cxy = self.xy[j] + (s - self.s[j]) * self.dir[j]
            n = self.nrm[j]; f = 1.0
        cl, cr = self.cross(s)
        zc = float(self.z_ref(s))
        return cxy, zc, cxy + side * w * f * n, zc + float(cl if side > 0 else cr) * w

    def platform_rows(self, s0, s1):
        return [float(s0)] + [float(x) for x in self.s if s0 < x < s1] + [float(s1)]

    def platform_triangles(self, side, w, s0=0.0, s1=None):
        """Delivered half-strip [s0, s1] x [0, w] of one side (+1 left / -1 right) as plan triangles with vertex heights.
        Rows at s0, s1 and every reference vertex between; quad (C_a, C_b, E_b, E_a) split along C_a-E_b (fixed rule).
        Returns [(xy (3,2), z (3,))]."""
        s1 = self.length if s1 is None else s1
        out = []
        rows = [self._row(s, side, w) for s in self.platform_rows(s0, s1)]
        for (ca, za, ea, zea), (cb, zb, eb, zeb) in zip(rows[:-1], rows[1:]):
            out.append((np.array([ca, cb, eb]), np.array([za, zb, zeb])))
            out.append((np.array([ca, eb, ea]), np.array([za, zeb, zea])))
        return out

    def platform_polygons(self, wl, wr):
        """Plan quads of the platform (both sides) for constant half widths: the barriers passed to envelope.solve."""
        out = []
        for side, w in ((+1, wl), (-1, wr)):
            rows = [self._row(s, side, w) for s in self.platform_rows(0.0, self.length)]
            for (ca, _, ea, _), (cb, _, eb, _) in zip(rows[:-1], rows[1:]):
                out.append([tuple(ca), tuple(cb), tuple(eb), tuple(ea)])
        return out

    def end_segments(self, wl, wr, prefix="X", **kw):
        """Free-end rows (eligible contributors, DESIGN_TERR3 3.5.3) at s = 0 and s = L: left edge -> centre -> right edge."""
        out = []
        for tag, s, outward in (("0", 0.0, -self.dir[0]), ("1", self.length, self.dir[-1])):
            cl, zc, el, zl = self._row(s, +1, wl)
            _, _, er, zr = self._row(s, -1, wr)
            for k, (p, zp, q, zq) in enumerate(((el, zl, cl, zc), (cl, zc, er, zr))):
                d = np.subtract(q, p)
                side = 1 if float(np.array([-d[1], d[0]]) @ outward) > 0 else -1
                out.append(Segment(f"{prefix}{tag}{k}", tuple(p), float(zp), tuple(q), float(zq), side=side, **kw))
        return out


def _outward_sign(side, a, b, c):
    """Segment a->b outward normal sign (+1 = left normal of a->b) such that it points AWAY from the reference vertex c."""
    d = np.subtract(b, a)
    left = np.array([-d[1], d[0]])
    return 1 if float(left @ (np.asarray(a) - np.asarray(c))) >= 0 else -1
