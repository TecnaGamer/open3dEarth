"""Exact piecewise-linear kernels for corridor verification (TERR-3-S1a-2; see DESIGN_VERIFY.md).

Float evaluation and REPORTING helpers only (TERR-3-S1a-3): every corridor DECISION is made by kernel.py on the 2^-17 m
lattice with exact predicates (DESIGN_KERNEL.md).  The float polygon predicates and EPS that used to live here were removed
so they cannot be used for decisions again.  None of these routines takes a sampling density.

  PLField    delivered baseline: node grid, every cell split along its SW-NE diagonal (fixed rule, == DESIGN_TERR3 3.5.2
             preservation contract (b)).  NaN node = no observation: every triangle touching it is unsupported (NaN).
  ConstField constant baseline (tests).
"""
from __future__ import annotations

import math

import numpy as np


# ------------------------------------------------------------------------------------------------------ fields
class ConstField:
    def __init__(self, z):
        self.z = float(z)

    def __call__(self, P):
        return np.full(len(np.asarray(P, float).reshape(-1, 2)), self.z)

    def grad(self, P):
        return np.zeros((len(np.asarray(P, float).reshape(-1, 2)), 2))

    def line_breaks(self, p0, p1):
        return np.array([0.0, 1.0])

    def arc_breaks(self, c, r):
        return np.zeros(0)

    def triangles(self, xmin, ymin, xmax, ymax):
        """(tri (n,3,2), coef (n,3): z = a + b x + c y, supported (n,))"""
        x0, y0, x1, y1 = xmin - 1.0, ymin - 1.0, xmax + 1.0, ymax + 1.0
        T = np.array([[[x0, y0], [x1, y0], [x1, y1]], [[x0, y0], [x1, y1], [x0, y1]]])
        return T, np.array([[self.z, 0.0, 0.0]] * 2), np.array([True, True])


class PLField:
    def __init__(self, x0, y0, h, Z):
        self.x0, self.y0, self.h = float(x0), float(y0), float(h)
        self.Z = np.asarray(Z, float)
        self.ny, self.nx = self.Z.shape
        if self.nx < 2 or self.ny < 2 or not self.h > 0:
            raise ValueError("PLField needs >= 2 x 2 nodes and h > 0")

    @classmethod
    def from_function(cls, f, x0, y0, h, nx, ny):
        X, Y = np.meshgrid(x0 + h * np.arange(nx), y0 + h * np.arange(ny))
        return cls(x0, y0, h, np.asarray(f(np.stack([X.ravel(), Y.ravel()], 1)), float).reshape(ny, nx))

    def _cell(self, P):
        gx = (P[:, 0] - self.x0) / self.h
        gy = (P[:, 1] - self.y0) / self.h
        tol = 1e-9
        ins = (gx >= -tol) & (gx <= self.nx - 1 + tol) & (gy >= -tol) & (gy <= self.ny - 1 + tol)
        i = np.clip(np.floor(gx).astype(np.int64), 0, self.nx - 2)
        j = np.clip(np.floor(gy).astype(np.int64), 0, self.ny - 2)
        u = np.clip(gx - i, 0.0, 1.0)
        v = np.clip(gy - j, 0.0, 1.0)
        return i, j, u, v, ins

    def _corners(self, i, j):
        Z = self.Z
        return Z[j, i], Z[j, i + 1], Z[j + 1, i + 1], Z[j + 1, i]

    def __call__(self, P):
        P = np.asarray(P, float).reshape(-1, 2)
        i, j, u, v, ins = self._cell(P)
        z00, z10, z11, z01 = self._corners(i, j)
        z = np.where(u >= v, z00 + (z10 - z00) * u + (z11 - z10) * v, z00 + (z11 - z01) * u + (z01 - z00) * v)
        return np.where(ins, z, np.nan)

    def grad(self, P):
        P = np.asarray(P, float).reshape(-1, 2)
        i, j, u, v, ins = self._cell(P)
        z00, z10, z11, z01 = self._corners(i, j)
        lo = u >= v
        gx = np.where(lo, z10 - z00, z11 - z01) / self.h
        gy = np.where(lo, z11 - z10, z01 - z00) / self.h
        g = np.stack([gx, gy], 1)
        g[~ins] = np.nan
        return g

    def line_breaks(self, p0, p1):
        """Parameters t in [0, 1] where p0 + t (p1 - p0) crosses a triangle edge (grid lines and diagonals); B is linear between
        consecutive values."""
        h = self.h
        gx0, gy0 = (p0[0] - self.x0) / h, (p0[1] - self.y0) / h
        gx1, gy1 = (p1[0] - self.x0) / h, (p1[1] - self.y0) / h
        ts = [np.array([0.0, 1.0])]
        for a0, a1 in ((gx0, gx1), (gy0, gy1), (gx0 - gy0, gx1 - gy1)):
            if a1 != a0:
                lo, hi = (a0, a1) if a0 < a1 else (a1, a0)
                k = np.arange(math.ceil(lo), math.floor(hi) + 1, dtype=float)
                ts.append((k - a0) / (a1 - a0))
        return np.unique(np.clip(np.concatenate(ts), 0.0, 1.0))

    def arc_breaks(self, c, r):
        """Angles in [0, 2 pi) where the circle (c, r) crosses a triangle edge."""
        cx, cy = float(c[0]), float(c[1])
        h = self.h
        out = []
        for k in range(math.ceil((cx - r - self.x0) / h), math.floor((cx + r - self.x0) / h) + 1):
            a = math.acos(max(-1.0, min(1.0, (self.x0 + k * h - cx) / r)))
            out += [a, -a]
        for k in range(math.ceil((cy - r - self.y0) / h), math.floor((cy + r - self.y0) / h) + 1):
            a = math.asin(max(-1.0, min(1.0, (self.y0 + k * h - cy) / r)))
            out += [a, math.pi - a]
        base = self.x0 - self.y0
        rr = r * math.sqrt(2.0)
        for k in range(math.ceil((cx - cy - rr - base) / h), math.floor((cx - cy + rr - base) / h) + 1):
            w = (base + k * h - cx + cy) / rr
            a = math.acos(max(-1.0, min(1.0, w)))
            out += [-math.pi / 4 + a, -math.pi / 4 - a]
        return np.mod(np.array(out, float), 2 * math.pi)

    def triangles(self, xmin, ymin, xmax, ymax):
        h = self.h
        i0 = max(int(math.floor((xmin - self.x0) / h)), 0); i1 = min(int(math.floor((xmax - self.x0) / h)), self.nx - 2)
        j0 = max(int(math.floor((ymin - self.y0) / h)), 0); j1 = min(int(math.floor((ymax - self.y0) / h)), self.ny - 2)
        if i1 < i0 or j1 < j0:
            return np.zeros((0, 3, 2)), np.zeros((0, 3)), np.zeros(0, bool)
        I, J = np.meshgrid(np.arange(i0, i1 + 1), np.arange(j0, j1 + 1))
        I = I.ravel(); J = J.ravel()
        xa = self.x0 + I * h; ya = self.y0 + J * h
        z00, z10, z11, z01 = self._corners(I, J)
        # lower (u >= v): (00, 10, 11); upper: (00, 11, 01)
        bl = (z10 - z00) / h; cl = (z11 - z10) / h
        bu = (z11 - z01) / h; cu = (z01 - z00) / h
        Tl = np.stack([np.stack([xa, ya], 1), np.stack([xa + h, ya], 1), np.stack([xa + h, ya + h], 1)], 1)
        Tu = np.stack([np.stack([xa, ya], 1), np.stack([xa + h, ya + h], 1), np.stack([xa, ya + h], 1)], 1)
        Cl = np.stack([z00 - bl * xa - cl * ya, bl, cl], 1)
        Cu = np.stack([z00 - bu * xa - cu * ya, bu, cu], 1)
        okl = np.isfinite(z00) & np.isfinite(z10) & np.isfinite(z11)
        oku = np.isfinite(z00) & np.isfinite(z11) & np.isfinite(z01)
        return np.concatenate([Tl, Tu]), np.concatenate([Cl, Cu]), np.concatenate([okl, oku])


# ----------------------------------------------------------------------------------------- 1-D / arc profiles
def line_profile(B, p0, p1, extra=()):
    """(t, B(p(t))) at every triangle-edge crossing of the segment p0->p1 plus `extra` parameters; B is linear between."""
    p0 = np.asarray(p0, float); p1 = np.asarray(p1, float)
    t = np.unique(np.concatenate([B.line_breaks(p0, p1), np.clip(np.asarray(extra, float), 0.0, 1.0)]))
    return t, B(p0 + t[:, None] * (p1 - p0))


def arc_minmax(B, c, r, th0, th1):
    """Exact (min, max) of the PL field over the circular arc c + r (cos th, sin th), th in [th0, th1] (th1 - th0 <= 2 pi).
    Candidates: arc ends, triangle-edge crossings, and per sub-arc the two angles where the arc tangent is orthogonal to
    the triangle gradient.  NaN if the arc touches unsupported ground."""
    c = np.asarray(c, float)
    two = 2 * math.pi
    br = th0 + np.mod(B.arc_breaks(c, r) - th0, two)
    th = np.unique(np.concatenate([[th0, th1], br[br <= th1]]))
    cand = [th]
    if len(th) > 1:
        mid = 0.5 * (th[:-1] + th[1:])
        g = B.grad(c + r * np.stack([np.cos(mid), np.sin(mid)], 1))
        for k in range(len(mid)):
            if not np.all(np.isfinite(g[k])):
                return math.nan, math.nan
            if g[k, 0] == 0.0 and g[k, 1] == 0.0:
                continue
            phi = math.atan2(g[k, 1], g[k, 0])
            for a in (phi, phi + math.pi):
                a = th[k] + (a - th[k]) % two
                if a < th[k + 1]:
                    cand.append(np.array([a]))
    tt = np.concatenate(cand)
    v = B(c + r * np.stack([np.cos(tt), np.sin(tt)], 1))
    if not np.all(np.isfinite(v)):
        return math.nan, math.nan
    return float(v.min()), float(v.max())


# ------------------------------------------------------------------------------------ linear - m |affine| maxima
def max1d(alpha, beta, P, Q, m, x0=0.0, x1=1.0):
    """max over x in [x0, x1] of alpha + beta x - m |P + x Q|, vectorised over the rows of P (and alpha/beta).
    Concave: candidates are the ends and the closed-form stationary point (or the kink |P + xQ| minimal when P || Q)."""
    P = np.atleast_2d(np.asarray(P, float)); Q = np.asarray(Q, float)
    n = len(P)
    alpha = np.broadcast_to(np.asarray(alpha, float), (n,)); beta = np.broadcast_to(np.asarray(beta, float), (n,))
    f = lambda x: alpha + beta * x - m * np.hypot(P[:, 0] + x * Q[0], P[:, 1] + x * Q[1])
    best = np.maximum(f(x0), f(x1))
    q = math.hypot(Q[0], Q[1])
    if q > 0 and m > 0 and x1 > x0:
        Qh = Q / q
        pp = P @ Qh
        hh = np.abs(P[:, 0] * Qh[1] - P[:, 1] * Qh[0])
        k = beta / (m * q)
        ok = np.abs(k) < 1.0
        ks = np.where(ok, k, 0.0)
        y = ks * hh / np.sqrt(1.0 - ks * ks)
        x = (y - pp) / q
        inside = ok & (x > x0) & (x < x1)
        best = np.where(inside, np.maximum(best, f(np.where(inside, x, x0))), best)
    return best


def max_affine_minus_norm(c0, cu, cv, M0, Mu, Mv, m, u0=0.0, u1=1.0, v0=0.0, v1=1.0):
    """Exact max over the box [u0,u1] x [v0,v1] of c0 + cu u + cv v - m |M0 + Mu u + Mv v|  (m >= 0; concave).
    Candidates: 4 corners, the 1-D maxima on the 4 box edges, and the interior kink M = 0.  (An interior smooth stationary
    point of linear - m|w| exists only along a ray through the kink, so its value is attained at the kink or on the box
    boundary; a singular [Mu Mv] makes f linear along the null direction, so the boundary attains the max.)"""
    M0 = np.asarray(M0, float); Mu = np.asarray(Mu, float); Mv = np.asarray(Mv, float)
    best = -math.inf
    for u in (u0, u1):
        best = max(best, float(max1d(c0 + cu * u, cv, (M0 + Mu * u)[None], Mv, m, v0, v1)[0]))
    for v in (v0, v1):
        best = max(best, float(max1d(c0 + cv * v, cu, (M0 + Mv * v)[None], Mu, m, u0, u1)[0]))
    det = Mu[0] * Mv[1] - Mu[1] * Mv[0]
    if det != 0.0:
        u = (-M0[0] * Mv[1] + Mv[0] * M0[1]) / det
        v = (-Mu[0] * M0[1] + M0[0] * Mu[1]) / det
        if u0 <= u <= u1 and v0 <= v <= v1:
            best = max(best, c0 + cu * u + cv * v - m * math.hypot(*(M0 + Mu * u + Mv * v)))
    return best


# -------------------------------------------------------------------------------------------------- polygons
def point_in_poly(P, poly):
    """Even-odd test (orientation free).  Points exactly on an edge are unspecified; callers only test interior points."""
    P = np.asarray(P, float).reshape(-1, 2)
    poly = np.asarray(poly, float)
    x, y = P[:, 0], P[:, 1]
    inside = np.zeros(len(P), bool)
    n = len(poly)
    for k in range(n):
        x1, y1 = poly[k]; x2, y2 = poly[(k + 1) % n]
        if y1 == y2:
            continue
        c = ((y1 > y) != (y2 > y)) & (x < (x2 - x1) * (y - y1) / (y2 - y1) + x1)
        inside ^= c
    return inside
