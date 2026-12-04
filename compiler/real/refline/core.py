"""REF-1 prototype: OpenDRIVE-style reference-line road model (plan view, elevation, superelevation, lateral shape,
width/lanes) and its strip mesh on ONE shared station set. Pure numpy/shapely; deterministic (no randomness, fixed
iteration counts, fixed bisection steps). Not wired into the compiler (prototype; see compiler/real/DESIGN_REF1.md).

Model (DEDUCED from the OpenDRIVE 1.6 concepts; z(s, t) is exactly the PC-1 deck model a(s) + b(s) t + c(s) t^2):
  plan view   x(s), y(s): a C2 smoothing B-spline of a source centreline, re-parametrised by arc length
              (exportable as OpenDRIVE paramPoly3 pieces; records: max deviation from the source polyline)
  elevation   z0(s)                    (OpenDRIVE elevationProfile)
  crossfall   b(s) = dz/dt             (OpenDRIVE superelevation: atan(b), left-up positive)
  shape       c(s) t^2                 (OpenDRIVE lateralProfile/shape, quadratic in t)
  width       wl(s), wr(s) >= 0        (laneSection widths; lane boundaries t_k(s) = anchor + cumulative widths)
  sections    [s_a, s_b] -> kind (road | deck), level  (OpenDRIVE: one road; the bridge is an object over an s-range)
Every surface section is meshed on the SAME station rows and the SAME lateral fractions, so two sections that meet at
s_j share every node of row s_j bit-for-bit: their joint has no step by construction, not by tolerance."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
import shapely

# ---------------------------------------------------------------------------------------------------------------------
# uniform cubic B-spline (1D)
# ---------------------------------------------------------------------------------------------------------------------
_MB = np.array([[1, 4, 1, 0], [-3, 0, 3, 0], [3, -6, 3, 0], [-1, 3, -3, 1]], float) / 6.0   # power basis in f


def _basis(f, d):
    if d == 0:
        return np.stack([(1 - f) ** 3, 3 * f ** 3 - 6 * f ** 2 + 4, -3 * f ** 3 + 3 * f ** 2 + 3 * f + 1, f ** 3], 1) / 6
    if d == 1:
        return np.stack([-0.5 * (1 - f) ** 2, 1.5 * f ** 2 - 2 * f, -1.5 * f ** 2 + f + 0.5, 0.5 * f ** 2], 1)
    if d == 2:
        return np.stack([1 - f, 3 * f - 2, -3 * f + 1, f], 1)
    if d == 3:
        return np.tile(np.array([-1.0, 3.0, -3.0, 1.0]), (len(f), 1))
    raise ValueError(d)


@dataclass
class Spline1D:
    s_lo: float
    h: float
    coef: np.ndarray

    @property
    def n(self):
        return len(self.coef) - 3

    def _loc(self, s):
        u = (np.atleast_1d(np.asarray(s, float)) - self.s_lo) / self.h
        i = np.clip(np.floor(u).astype(np.int64), 0, self.n - 1)
        return i, u - i

    def design(self, s, d=0):
        i, f = self._loc(s)
        return i, _basis(f, d) / self.h ** d

    def __call__(self, s, d=0):
        i, B = self.design(s, d)
        idx = i[:, None] + np.arange(4)
        return np.einsum("ij,ij->i", B, self.coef[idx])

    @staticmethod
    def fit(s, z, w, s_lo, s_hi, h, lam, order=2, pins=(), prior=None):
        """Penalised least squares: sum w (z - f(s))^2 + lam * integral (f^(order))^2 ds [+ prior weight * f^2],
        with hard equality pins [(s, value, derivative order)] (KKT). Deterministic dense solve."""
        n = max(1, int(math.ceil((s_hi - s_lo) / h - 1e-9)))
        he = (s_hi - s_lo) / n
        K = n + 3
        sp = Spline1D(s_lo, he, np.zeros(K))
        N = np.zeros((K, K))
        rhs = np.zeros(K)
        s = np.asarray(s, float)
        if len(s):
            i, B = sp.design(s, 0)
            idx = i[:, None] + np.arange(4)
            w = np.asarray(w, float)
            for a in range(4):
                np.add.at(rhs, idx[:, a], w * B[:, a] * np.asarray(z, float))
                for b in range(4):
                    np.add.at(N, (idx[:, a], idx[:, b]), w * B[:, a] * B[:, b])
        D = np.eye(K)
        for _ in range(order):
            D = D[1:] - D[:-1]
        N += lam * he / he ** (2 * order) * (D.T @ D)
        if prior is not None:                       # weak pull to a constant (keeps unsupported spans defined)
            N += prior[1] * np.eye(K)
            rhs += prior[1] * prior[0]
        N += 1e-9 * np.eye(K)
        if pins:
            G = np.zeros((len(pins), K))
            g = np.zeros(len(pins))
            for r, (ps, pv, pd) in enumerate(pins):
                i, B = sp.design([ps], pd)
                G[r, i[0]:i[0] + 4] = B[0]
                g[r] = pv
            KKT = np.block([[N, G.T], [G, np.zeros((len(pins), len(pins)))]])
            sol = np.linalg.solve(KKT, np.concatenate([rhs, g]))
            sp.coef = sol[:K]
        else:
            sp.coef = np.linalg.solve(N, rhs)
        return sp

    def poly_pieces(self):
        """Exact piecewise power-basis form per knot interval: [(s_start, a, b, c, d)] with
        f(s) = a + b ds + c ds^2 + d ds^3 (OpenDRIVE elevation/superelevation record form)."""
        out = []
        for i in range(self.n):
            p = _MB @ self.coef[i:i + 4]
            h = self.h
            out.append((self.s_lo + i * h, p[0], p[1] / h, p[2] / h ** 2, p[3] / h ** 3))
        return out


def const_spline(s_lo, s_hi, v):
    return Spline1D(s_lo, max(s_hi - s_lo, 1e-6), np.full(4, float(v)))


# ---------------------------------------------------------------------------------------------------------------------
# plan view
# ---------------------------------------------------------------------------------------------------------------------
class RefLine:
    """Arc-length parametrised C2 reference line from a source polyline (x, y in a metric source CRS)."""

    def __init__(self, xy, tol_m=0.10, knot_m=4.0, step_m=1.0):
        xy = np.asarray(xy, float)[:, :2]
        line = shapely.linestrings(xy)
        L0 = line.length
        u = np.linspace(0.0, L0, max(int(math.ceil(L0 / step_m)), 2) + 1)
        P = shapely.get_coordinates(shapely.line_interpolate_point(line, u))
        self.source = line
        # largest smoothing (penalty on the 3rd derivative: curvature varies ~linearly, clothoid-like) whose max
        # deviation from the source polyline is <= tol_m; fixed 40-step bisection on log10(lam)
        lo, hi = -6.0, 8.0
        best = None
        for _ in range(40):
            mid = 0.5 * (lo + hi)
            sx = Spline1D.fit(u, P[:, 0], np.ones(len(u)), 0.0, L0, knot_m, 10 ** mid, order=3)
            sy = Spline1D.fit(u, P[:, 1], np.ones(len(u)), 0.0, L0, knot_m, 10 ** mid, order=3)
            ud = np.linspace(0.0, L0, int(L0 / 0.25) + 2)
            dev = shapely.distance(shapely.points(np.c_[sx(ud), sy(ud)]), line).max()
            if dev <= tol_m:
                best, lo = (sx, sy, dev), mid
            else:
                hi = mid
        if best is None:
            sx = Spline1D.fit(u, P[:, 0], np.ones(len(u)), 0.0, L0, knot_m, 1e-6, order=3)
            sy = Spline1D.fit(u, P[:, 1], np.ones(len(u)), 0.0, L0, knot_m, 1e-6, order=3)
            ud = np.linspace(0.0, L0, int(L0 / 0.25) + 2)
            best = (sx, sy, shapely.distance(shapely.points(np.c_[sx(ud), sy(ud)]), line).max())
        self.sx, self.sy, self.max_dev_m = best
        # arc-length table u(s)
        ud = np.linspace(0.0, L0, int(L0 / 0.05) + 2)
        sp = np.hypot(self.sx(ud, 1), self.sy(ud, 1))
        s = np.concatenate([[0.0], np.cumsum(0.5 * (sp[1:] + sp[:-1]) * np.diff(ud))])
        self._u_tab, self._s_tab = ud, s
        self.length = float(s[-1])
        sd = np.r_[np.arange(0.0, self.length, 0.25), self.length]
        self._dense = shapely.linestrings(np.c_[self.xy(sd), ]) if len(sd) > 1 else line
        self._dense_s = sd

    def _u(self, s):
        return np.interp(np.atleast_1d(np.asarray(s, float)), self._s_tab, self._u_tab)

    def xy(self, s):
        u = self._u(s)
        return np.c_[self.sx(u), self.sy(u)]

    def tangent(self, s):
        u = self._u(s)
        d = np.c_[self.sx(u, 1), self.sy(u, 1)]
        return d / np.linalg.norm(d, axis=1)[:, None]

    def normal(self, s):                    # left of the direction of travel
        T = self.tangent(s)
        return np.c_[-T[:, 1], T[:, 0]]

    def heading(self, s):
        T = self.tangent(s)
        return np.arctan2(T[:, 1], T[:, 0])

    def kappa(self, s):
        u = self._u(s)
        x1, y1, x2, y2 = self.sx(u, 1), self.sy(u, 1), self.sx(u, 2), self.sy(u, 2)
        return (x1 * y2 - y1 * x2) / np.hypot(x1, y1) ** 3

    def point(self, s, t):
        s = np.atleast_1d(np.asarray(s, float))
        return self.xy(s) + np.asarray(t, float)[..., None] * self.normal(s)

    def st(self, xy):
        """(s, t) of plan points: dense locate + 2 Newton steps (exact to < 1e-6 m on the C2 line)."""
        xy = np.atleast_2d(np.asarray(xy, float))
        s = shapely.line_locate_point(self._dense, shapely.points(xy))
        for _ in range(2):
            d = xy - self.xy(s)
            s = np.clip(s + np.einsum("ij,ij->i", d, self.tangent(s)), 0.0, self.length)
        d = xy - self.xy(s)
        return s, np.einsum("ij,ij->i", d, self.normal(s))

    def param_poly3(self, tol_m=0.001, max_len=200.0):
        """Greedy OpenDRIVE paramPoly3 (arcLength-normalised Hermite cubics) pieces within tol_m of the line."""
        out, s0 = [], 0.0
        while s0 < self.length - 1e-6:
            lo, hi = min(0.5, self.length - s0), min(max_len, self.length - s0)
            if self._hermite_dev(s0, hi) <= tol_m:
                ok = hi
            else:
                ok = lo
                for _ in range(24):
                    L = 0.5 * (lo + hi)
                    if self._hermite_dev(s0, L) <= tol_m:
                        ok, lo = L, L
                    else:
                        hi = L
            out.append({"s": s0, "length": ok, "dev_m": self._hermite_dev(s0, ok)})
            s0 += ok
        return out

    def _hermite_dev(self, s0, L):
        p0, p1 = self.xy([s0])[0], self.xy([s0 + L])[0]
        t0, t1 = self.tangent([s0])[0] * L, self.tangent([s0 + L])[0] * L
        f = np.linspace(0, 1, 33)[:, None]
        H = (2 * f ** 3 - 3 * f ** 2 + 1) * p0 + (f ** 3 - 2 * f ** 2 + f) * t0 + (-2 * f ** 3 + 3 * f ** 2) * p1 \
            + (f ** 3 - f ** 2) * t1
        return float(shapely.distance(shapely.points(H), self._dense).max())


# ---------------------------------------------------------------------------------------------------------------------
# road = reference line + profiles + sections, and its shared-station strip mesh
# ---------------------------------------------------------------------------------------------------------------------
@dataclass
class Road:
    ref: RefLine
    elev: Spline1D
    xfall: Spline1D
    shape: Spline1D
    wl: Spline1D
    wr: Spline1D
    sections: list = field(default_factory=list)   # [(s_a, s_b, kind, level, name)]
    lanes: list = field(default_factory=list)      # lane boundary fractions in [-1, 1] (of wr / wl), sorted
    prov: dict = field(default_factory=dict)

    def z(self, s, t):
        s = np.asarray(s, float)
        t = np.asarray(t, float)
        return self.elev(s.ravel()).reshape(s.shape) + self.xfall(s.ravel()).reshape(s.shape) * t \
            + self.shape(s.ravel()).reshape(s.shape) * t * t

    def stations(self, s_lo, s_hi, must=(), ds_max=2.0, ds_min=0.25, xy_tol=0.01, z_tol=0.002):
        """ONE station set for every section: chord-error bounded in plan (|kappa| L^2 / 8 <= xy_tol at the widest
        edge) and in height (|z''| L^2 / 8, |b''| w L^2 / 8 <= z_tol), clipped to [ds_min, ds_max]; every `must`
        station (section bounds) is included exactly."""
        fine = np.arange(s_lo, s_hi, ds_min / 2)
        k = np.abs(self.ref.kappa(fine))
        w = np.maximum(self.wl(fine), self.wr(fine))
        k_edge = k / np.maximum(1 - k * w, 0.2)
        z2 = np.abs(self.elev(fine, 2)) + w * np.abs(self.xfall(fine, 2)) + w * w * np.abs(self.shape(fine, 2))
        with np.errstate(divide="ignore"):
            L = np.minimum(np.sqrt(8 * xy_tol / np.maximum(k_edge, 1e-12)), np.sqrt(8 * z_tol / np.maximum(z2, 1e-12)))
        L = np.clip(L, ds_min, ds_max)
        st, s = [s_lo], s_lo
        must = sorted(m for m in must if s_lo < m < s_hi)
        while s < s_hi - 1e-9:
            j = np.searchsorted(fine, s, side="right") - 1
            # the step is limited by the smallest L over the step itself (look ahead)
            nxt = s + float(L[max(j, 0)])
            win = (fine >= s) & (fine <= nxt)
            if win.any():
                nxt = s + float(min(L[win].min(), L[max(j, 0)]))
            for m in must:
                if s < m < nxt + 0.5 * ds_min:
                    nxt = m
                    break
            nxt = min(nxt, s_hi)
            if s_hi - nxt < 0.5 * ds_min:
                nxt = s_hi
            st.append(nxt)
            s = nxt
        return np.array(st)

    def lateral_fracs(self, max_dt=2.0):
        wl = max(float(np.max(self.wl.coef)), 0.0)
        wr = max(float(np.max(self.wr.coef)), 0.0)
        nl, nr = max(1, int(math.ceil(wl / max_dt))), max(1, int(math.ceil(wr / max_dt)))
        f = set(np.round(np.r_[-np.arange(nr, 0, -1) / nr, 0.0, np.arange(1, nl + 1) / nl], 12).tolist())
        f |= set(np.round(self.lanes, 12).tolist())
        return np.array(sorted(f))

    def grid(self, st, fr):
        """(len(st), len(fr), 3) node grid. t = fr * wl (fr > 0) or fr * wr (fr < 0)."""
        wl, wr = self.wl(st), self.wr(st)
        T = np.where(fr[None, :] >= 0, fr[None, :] * wl[:, None], fr[None, :] * wr[:, None])
        XY = self.ref.xy(st)[:, None, :] + T[..., None] * self.ref.normal(st)[:, None, :]
        Z = self.z(np.repeat(st[:, None], len(fr), 1), T)
        return np.concatenate([XY, Z[..., None]], axis=2), T

    @staticmethod
    def strip(G, i0, i1, flip=False):
        """Triangles of rows i0..i1 of grid G (shared rows -> identical nodes); returns (V, T)."""
        sub = G[i0:i1 + 1]
        n, m = sub.shape[:2]
        V = sub.reshape(-1, 3)
        a = (np.arange(n - 1)[:, None] * m + np.arange(m - 1)[None, :]).ravel()
        tri = np.r_[np.c_[a, a + m, a + m + 1], np.c_[a, a + m + 1, a + 1]]
        # orientation: rows advance along +s, columns along +t (right -> left) => (a, a+m, a+m+1) is clockwise seen
        # from above when t increases to the left; fix to counter-clockwise (up normals)
        P = V[tri]
        nz = (P[:, 1, 0] - P[:, 0, 0]) * (P[:, 2, 1] - P[:, 0, 1]) - (P[:, 1, 1] - P[:, 0, 1]) * (P[:, 2, 0] - P[:, 0, 0])
        tri = np.where((nz < 0)[:, None] != flip, tri[:, [0, 2, 1]], tri)
        return V, tri

    def slab(self, G, i0, i1, thickness):
        """Deck slab below the top strip: underside (down-facing) + two fascias (vertical) on the SAME nodes."""
        top = G[i0:i1 + 1]
        bot = top.copy()
        th = np.broadcast_to(np.asarray(thickness, float).reshape(-1, 1) if np.ndim(thickness) else thickness,
                             top.shape[:2])
        bot[..., 2] -= th
        Vb, Tb = Road.strip(bot, 0, len(bot) - 1, flip=True)
        out = [(Vb, Tb)]
        for j in (0, top.shape[1] - 1):
            e_top, e_bot = top[:, j], bot[:, j]
            n = len(e_top)
            V = np.r_[e_top, e_bot]
            a = np.arange(n - 1)
            T = np.r_[np.c_[a, a + 1, n + a + 1], np.c_[a, n + a + 1, n + a]]
            if j == 0:
                T = T[:, [0, 2, 1]]
            out.append((V, T))
        return out
