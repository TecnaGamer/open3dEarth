"""REF-1 prototype: build reference-line roads (deck + approaches on one station set) from observations, in the
region's SOURCE CRS (RD New + NAP / UTM33 + NN2000), and convert to the release frame exactly as the compiler does
(geodesy.Converter.to_ecef_q -> LocalFrame). Read-only on releases and raw inputs."""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import shapely

from ...coordinates import LocalFrame
from .. import geodesy
from .core import RefLine, Road, Spline1D, const_spline, _basis

DATA = Path("/home/tecnagamer/open3dearth-data")


class Datum:
    """Source (x, y, H) -> release ENU / ECEF quanta (the compiler's ONE transform), plus a local inverse for xy and
    height (affine / quadratic least squares over the site box; residuals recorded)."""

    def __init__(self, region: dict, frame_record: dict, box):
        self.conv = geodesy.converter_for_region(region)
        self.frame = LocalFrame.from_record(frame_record)
        x0, y0, x1, y1 = box
        gx, gy = np.meshgrid(np.linspace(x0, x1, 15), np.linspace(y0, y1, 15))
        gx, gy = gx.ravel(), gy.ravel()
        e0 = self.enu(np.c_[gx, gy, np.zeros_like(gx)])
        e1 = self.enu(np.c_[gx, gy, np.full_like(gx, 10.0)])
        A = np.c_[e0[:, 0], e0[:, 1], np.ones_like(gx), e0[:, 0] ** 2, e0[:, 1] ** 2, e0[:, 0] * e0[:, 1]]
        self._cx = np.linalg.lstsq(A, gx, rcond=None)[0]
        self._cy = np.linalg.lstsq(A, gy, rcond=None)[0]
        B = np.c_[gx - x0, gy - y0, np.ones_like(gx), (gx - x0) ** 2, (gy - y0) ** 2, (gx - x0) * (gy - y0)]
        self._o = (x0, y0)
        self._cz = np.linalg.lstsq(B, e0[:, 2], rcond=None)[0]                    # ENU z of H = 0
        self._cs = np.linalg.lstsq(B, (e1[:, 2] - e0[:, 2]) / 10.0, rcond=None)[0]  # dz_enu / dH
        rx = np.abs(A @ self._cx - gx).max()
        ry = np.abs(A @ self._cy - gy).max()
        rz = np.abs(B @ self._cz - e0[:, 2]).max()
        self.inverse_residual_m = float(max(rx, ry, rz))

    def q(self, xyz):
        return self.conv.to_ecef_q(np.asarray(xyz, float).reshape(-1, 3))

    def enu(self, xyz):
        return self.frame.ecef_q_to_local(self.q(xyz))

    def src_xy(self, exy):
        e = np.atleast_2d(np.asarray(exy, float))
        A = np.c_[e[:, 0], e[:, 1], np.ones(len(e)), e[:, 0] ** 2, e[:, 1] ** 2, e[:, 0] * e[:, 1]]
        return np.c_[A @ self._cx, A @ self._cy]

    def H_from_enu(self, sxy, z_enu):
        """Native height at source xy of an ENU height z (vertical at the point; tilt error ~1e-4 x lever, recorded)."""
        sxy = np.atleast_2d(np.asarray(sxy, float))
        dx, dy = sxy[:, 0] - self._o[0], sxy[:, 1] - self._o[1]
        B = np.c_[dx, dy, np.ones(len(dx)), dx ** 2, dy ** 2, dx * dy]
        return (np.asarray(z_enu, float) - B @ self._cz) / (B @ self._cs)


def raster_bilinear(path: Path, xy):
    import rasterio
    with rasterio.open(path) as r:
        x, y = xy[:, 0], xy[:, 1]
        col, row = ~r.transform * (x, y)
        col, row = np.asarray(col) - 0.5, np.asarray(row) - 0.5
        c0, r0 = np.floor(col).astype(int), np.floor(row).astype(int)
        W = rasterio.windows.Window(max(c0.min() - 1, 0), max(r0.min() - 1, 0),
                                    c0.max() - max(c0.min() - 1, 0) + 3, r0.max() - max(r0.min() - 1, 0) + 3)
        a = r.read(1, window=W, boundless=False).astype(float)
        nod = r.nodata
        if nod is not None:
            a[a == nod] = np.nan
        a[a < -1000] = np.nan
        cc, rr = c0 - int(W.col_off), r0 - int(W.row_off)
        ok = (cc >= 0) & (rr >= 0) & (cc + 1 < a.shape[1]) & (rr + 1 < a.shape[0])
        out = np.full(len(x), np.nan)
        fc, fr = col - c0, row - r0
        cc, rr, fc, fr = cc[ok], rr[ok], fc[ok], fr[ok]
        out[ok] = (a[rr, cc] * (1 - fc) * (1 - fr) + a[rr, cc + 1] * fc * (1 - fr) + a[rr + 1, cc] * (1 - fc) * fr
                   + a[rr + 1, cc + 1] * fc * fr)
        return out


def fit_surface(s, t, z, w, s_lo, s_hi, h=5.0, lam=(2e3, 2e4, 2e6), prior_c=1e2, robust_iter=0, tukey_c=4.685,
                info=None):
    """Robust variant: robust_iter fixed IRLS rounds with Tukey biweights on the standardised residual r*sqrt(w)
    (contradictory observations get weight 0 and are reported in info['rejected'], never silently averaged)."""
    s, t, z, w = (np.asarray(v, float) for v in (s, t, z, w))
    wr = np.ones(len(s))
    for it in range(robust_iter + 1):
        a, b, c = _fit_surface(s, t, z, w * wr, s_lo, s_hi, h, lam, prior_c)
        if it == robust_iter:
            break
        u = (z - (a(s) + b(s) * t + c(s) * t * t)) * np.sqrt(w) / tukey_c
        wr = np.where(np.abs(u) < 1.0, (1 - u * u) ** 2, 0.0)
    if info is not None:
        info["robust_weight"] = wr
    return a, b, c


def _fit_surface(s, t, z, w, s_lo, s_hi, h=5.0, lam=(2e3, 2e4, 2e6), prior_c=1e2):
    """Joint penalised fit of z = a(s) + b(s) t + c(s) t^2 (the PC-1 model, on THIS reference line):
    a order-2 (curvature) penalty, b order-2, c order-1 + weak prior to 0. Deterministic dense solve."""
    n = max(1, int(math.ceil((s_hi - s_lo) / h - 1e-9)))
    he = (s_hi - s_lo) / n
    K = n + 3
    sp = Spline1D(s_lo, he, np.zeros(K))
    i, B = sp.design(s, 0)
    idx = i[:, None] + np.arange(4)
    cols = np.c_[idx, idx + K, idx + 2 * K]
    vals = np.c_[B, B * t[:, None], B * (t * t)[:, None]]
    M = 3 * K
    N = np.zeros(M * M)
    rhs = np.zeros(M)
    for a in range(12):
        rhs += np.bincount(cols[:, a], weights=w * vals[:, a] * z, minlength=M)
        for b in range(12):
            N += np.bincount(cols[:, a] * M + cols[:, b], weights=w * vals[:, a] * vals[:, b], minlength=M * M)
    N = N.reshape(M, M)
    for blk, (lm, order) in enumerate(zip(lam, (2, 2, 1))):
        D = np.eye(K)
        for _ in range(order):
            D = D[1:] - D[:-1]
        N[blk * K:(blk + 1) * K, blk * K:(blk + 1) * K] += lm * he / he ** (2 * order) * (D.T @ D)
    N[2 * K:, 2 * K:] += prior_c * np.eye(K)
    N[K:2 * K, K:2 * K] += 1.0 * np.eye(K)
    N += 1e-9 * np.eye(M)
    x = np.linalg.solve(N, rhs)
    return Spline1D(s_lo, he, x[:K]), Spline1D(s_lo, he, x[K:2 * K]), Spline1D(s_lo, he, x[2 * K:])


def runs(mask):
    m = np.r_[False, mask, False].astype(int)
    d = np.diff(m)
    return list(zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1) - 1))


def width_profile(ref: RefLine, poly_src, s_grid, other_lines=(), wmin=1.5, wmax=12.0, h=10.0, lam=1e3):
    """Ray-cast width (left / right) from the reference line to the boundary of the carriageway polygons
    (INFERRED: BGT/NVDB polygon geometry), capped at half the distance to a neighbouring carriageway centreline."""
    P = ref.xy(s_grid)
    Nn = ref.normal(s_grid)
    shapely.prepare(poly_src)
    wl, wr = np.full(len(s_grid), np.nan), np.full(len(s_grid), np.nan)
    for k, (p, n) in enumerate(zip(P, Nn)):
        seg = shapely.linestrings([p - wmax * n, p + wmax * n])
        g = shapely.intersection(seg, poly_src)
        best = None
        for part in shapely.get_parts(g):
            if part.geom_type != "LineString" or part.length < 0.5:
                continue
            if part.distance(shapely.points(p)) <= 1.5:
                c = shapely.get_coordinates(part)
                tt = (c - p) @ n
                best = (tt.max(), -tt.min())
                break
        if best is None:
            continue
        l, r = best
        for ol in other_lines:
            for sgn in (1, -1):
                ray = shapely.linestrings([p, p + sgn * 2 * wmax * n])
                x = shapely.intersection(ray, ol)
                if not x.is_empty:
                    d = shapely.distance(shapely.points(p), x)
                    if sgn > 0:
                        l = min(l, 0.5 * d)
                    else:
                        r = min(r, 0.5 * d)
        wl[k], wr[k] = np.clip(l, wmin, wmax), np.clip(r, wmin, wmax)
    ok = np.isfinite(wl)
    s_lo, s_hi = 0.0, ref.length
    if ok.sum() < 3:
        return const_spline(s_lo, s_hi, 3.0), const_spline(s_lo, s_hi, 3.0), 0.0
    WL = Spline1D.fit(s_grid[ok], wl[ok], np.ones(ok.sum()), s_lo, s_hi, h, lam, order=2,
                      prior=(float(np.median(wl[ok])), 1e-3))
    WR = Spline1D.fit(s_grid[ok], wr[ok], np.ones(ok.sum()), s_lo, s_hi, h, lam, order=2,
                      prior=(float(np.median(wr[ok])), 1e-3))
    return WL, WR, float(ok.mean())
