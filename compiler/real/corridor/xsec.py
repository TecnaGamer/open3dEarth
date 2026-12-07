"""Reference line + cross-section height law (DESIGN_TERR3 3.2/3.3).

z(s, t) = z_ref(s) + c_side(s) * |t|,  t > 0 left, t < 0 right.  c_l / c_r are OUTWARD-signed crossfall (dz per metre moving away
from the reference line on that side; a crown is negative on both sides).  z_ref is the measured elevation, linear between
vertices: no grade clamp, no smoothing.  The law takes no ground argument.

TERR-3-S1a-3: the delivered platform (rows, triangles, edge contributors, face ring) exists ONLY in platform.Platform, snapped
once to the 2^-17 m lattice; the float edge/row helpers that used to live here were removed so no second geometry remains.
"""
from __future__ import annotations

import numpy as np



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
