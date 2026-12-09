"""Offline package check (DESIGN.md section 7). Reads ONLY the built package (and the route file written next to it):
references resolve (I5), spawn/cameras exist, and the delivered collision under the route has no gaps and no steps.

Run: <venv python> -I -B compiler/adapters/beamng/check_cli.py <package root> <route.json> [report.json]
"""
from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path

import numpy as np

from . import dae as D

STEP_LIMIT_M = 0.03
SAMPLE_STEP_M = 0.05
WHEEL_OFFSETS_M = (-0.8, 0.0, 0.8)
RAY_ABOVE_M = 1.5
RAY_BELOW_M = 3.0
CELL_M = 1.0


class Ground:
    """Vertical ray queries against a triangle soup (world coordinates). Up-facing triangles are the only floor
    (static collision is one-sided, invariant I3); down-facing triangles are tracked to diagnose winding."""

    def __init__(self, tris: np.ndarray, labels=None):
        tris = np.asarray(tris, np.float64).reshape(-1, 3, 3)
        a, b, c = tris[:, 0], tris[:, 1], tris[:, 2]
        n = np.cross(b - a, c - a)
        self.tris = tris
        self.nz = n[:, 2]
        self.labels = np.asarray(labels) if labels is not None else np.full(len(tris), "", dtype=object)
        keep = np.abs(self.nz) > 1e-12                      # vertical faces never answer a vertical ray
        self.idx = np.nonzero(keep)[0]
        lo = np.floor(tris[self.idx, :, :2].min(axis=1) / CELL_M).astype(np.int64)
        hi = np.floor(tris[self.idx, :, :2].max(axis=1) / CELL_M).astype(np.int64)
        self.origin = lo.min(axis=0) if len(lo) else np.zeros(2, np.int64)
        self.shape = (hi.max(axis=0) - self.origin + 1) if len(hi) else np.ones(2, np.int64)
        span = hi - lo + 1
        cnt = span[:, 0] * span[:, 1]
        owners = np.repeat(self.idx, cnt)
        local = np.arange(int(cnt.sum())) - np.repeat(np.concatenate([[0], np.cumsum(cnt)[:-1]]), cnt)
        sy = np.repeat(span[:, 1], cnt)
        cx = np.repeat(lo[:, 0], cnt) + local // sy - self.origin[0]
        cy = np.repeat(lo[:, 1], cnt) + local % sy - self.origin[1]
        cells = cx * self.shape[1] + cy
        order = np.argsort(cells, kind="stable")
        self.cell_sorted, self.owner_sorted = cells[order], owners[order]

    def _candidates(self, xy):
        c = np.floor(xy / CELL_M).astype(np.int64) - self.origin
        ok = (c[:, 0] >= 0) & (c[:, 1] >= 0) & (c[:, 0] < self.shape[0]) & (c[:, 1] < self.shape[1])
        key = c[:, 0] * self.shape[1] + c[:, 1]
        lo = np.searchsorted(self.cell_sorted, key, "left")
        hi = np.searchsorted(self.cell_sorted, key, "right")
        hi = np.where(ok, hi, lo)
        cnt = hi - lo
        rows = np.repeat(np.arange(len(xy)), cnt)
        starts = np.repeat(lo - np.concatenate([[0], np.cumsum(cnt)[:-1]]), cnt)
        tri = self.owner_sorted[np.arange(cnt.sum()) + starts]
        return rows, tri

    def heights(self, xy):
        """For each xy: list of (z, triangle index, up?) of all non-vertical triangles containing xy."""
        xy = np.asarray(xy, np.float64).reshape(-1, 2)
        rows, tri = self._candidates(xy)
        P = xy[rows]
        a, b, c = self.tris[tri, 0], self.tris[tri, 1], self.tris[tri, 2]
        v0, v1 = b[:, :2] - a[:, :2], c[:, :2] - a[:, :2]
        w = P - a[:, :2]
        den = v0[:, 0] * v1[:, 1] - v0[:, 1] * v1[:, 0]
        den = np.where(np.abs(den) < 1e-18, np.nan, den)
        s = (w[:, 0] * v1[:, 1] - w[:, 1] * v1[:, 0]) / den
        t = (v0[:, 0] * w[:, 1] - v0[:, 1] * w[:, 0]) / den
        eps = 1e-9
        inside = (s >= -eps) & (t >= -eps) & (s + t <= 1 + eps)
        z = a[:, 2] + s * (b[:, 2] - a[:, 2]) + t * (c[:, 2] - a[:, 2])
        return rows[inside], z[inside], tri[inside]

    def max_z_within(self, poly_xy, z_lo, z_hi, min_nz=0.0, minus=None):
        """Exact highest z of the UP-facing surface (unit normal z > min_nz) over a convex XY polygon: each triangle is clipped to the
                polygon (z is linear on it, so the maximum is at a clipped vertex). A clipped piece wholly above z_hi or
        wholly below z_lo is another level and ignored. minus=(a, b, c): maximise z - (a x + b y + c) instead
        (the levels are still judged on z). -> float, or None if nothing is there."""
        q = np.asarray(poly_xy, np.float64)
        x, y = q[:, 0], q[:, 1]
        if np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)) < 0:
            q = q[::-1]
        lo = np.maximum(np.floor(q.min(axis=0) / CELL_M).astype(np.int64) - self.origin, 0)
        hi = np.minimum(np.floor(q.max(axis=0) / CELL_M).astype(np.int64) - self.origin, self.shape - 1)
        found = set()
        for cx in range(int(lo[0]), int(hi[0]) + 1):
            a = np.searchsorted(self.cell_sorted, cx * self.shape[1] + lo[1], "left")
            b = np.searchsorted(self.cell_sorted, cx * self.shape[1] + hi[1], "right")
            if hi[1] >= lo[1]:
                found.update(self.owner_sorted[a:b].tolist())
        best = None
        idx = np.fromiter(sorted(found), np.int64, len(found))
        T = np.asarray(self.tris)[idx]
        near = ((T[:, :, :2].max(axis=1) >= q.min(axis=0) - 1e-6).all(axis=1) &
                (T[:, :, :2].min(axis=1) <= q.max(axis=0) + 1e-6).all(axis=1) &
                (T[:, :, 2].min(axis=1) <= z_hi) & (T[:, :, 2].max(axis=1) >= z_lo))
        idx, T = idx[near], T[near]
        base = 0.0 if minus is None else float(min(minus[0] * p[0] + minus[1] * p[1] + minus[2] for p in q))
        bound = T[:, :, 2].max(axis=1) - base            # no clipped vertex of a triangle can score above this
        for j in np.argsort(-bound, kind="stable"):
            if best is not None and bound[j] <= best:
                break
            ti, t = idx[j], T[j]
            if self.nz[ti] <= 0 or self.nz[ti] < min_nz * np.linalg.norm(np.cross(t[1] - t[0], t[2] - t[0])):
                continue
            poly = list(t)
            for i in range(len(q)):
                e0, e = q[i], q[(i + 1) % len(q)] - q[i]
                side = [e[0] * (p[1] - e0[1]) - e[1] * (p[0] - e0[0]) for p in poly]
                nxt = []
                for j, p in enumerate(poly):
                    k = (j + 1) % len(poly)
                    if side[j] >= -1e-9:
                        nxt.append(p)
                    if (side[j] < -1e-9) != (side[k] < -1e-9):
                        nxt.append(p + (poly[k] - p) * (side[j] / (side[j] - side[k])))
                poly = nxt
                if not poly:
                    break
            if not poly:
                continue
            zs = [float(p[2]) for p in poly]
            if min(zs) > z_hi or max(zs) < z_lo:
                continue
            if minus is not None:
                zs = [float(p[2] - (minus[0] * p[0] + minus[1] * p[1] + minus[2])) for p in poly]
            if best is None or max(zs) > best:
                best = max(zs)
        return best

    def floor(self, xy, z_ref):
        """Highest UP-facing hit within [z_ref - RAY_BELOW_M, z_ref + RAY_ABOVE_M] per point -> (z or nan, tri or -1,
        down_only flag: a down-facing triangle is there but no up-facing one)."""
        xy = np.asarray(xy, np.float64).reshape(-1, 2)
        z_ref = np.broadcast_to(np.asarray(z_ref, np.float64), (len(xy),))
        rows, z, tri = self.heights(xy)
        win = (z <= z_ref[rows] + RAY_ABOVE_M) & (z >= z_ref[rows] - RAY_BELOW_M)
        rows, z, tri = rows[win], z[win], tri[win]
        up = self.nz[tri] > 0
        out_z = np.full(len(xy), np.nan)
        out_t = np.full(len(xy), -1, np.int64)
        down = np.zeros(len(xy), bool)
        down[rows[~up]] = True
        r, zz, tt = rows[up], z[up], tri[up]
        order = np.lexsort((zz, r))
        r, zz, tt = r[order], zz[order], tt[order]
        last = np.ones(len(r), bool)
        last[:-1] = r[1:] != r[:-1]
        out_z[r[last]] = zz[last]
        out_t[r[last]] = tt[last]
        down &= np.isnan(out_z)
        return out_z, out_t, down


def corridor_filter(tris, path_xy, radius, cell=4.0):
    """Mask of triangles whose XY bounding box touches a cell within `radius` of the path (summed-area test)."""
    tris = np.asarray(tris).reshape(-1, 3, 3)
    p = np.asarray(path_xy, np.float64)[:, :2]
    o = np.floor((p.min(axis=0) - radius - cell) / cell)
    n = (np.floor((p.max(axis=0) + radius + cell) / cell) - o + 1).astype(np.int64)
    occ = np.zeros((n[0] + 1, n[1] + 1), np.int64)
    r = int(np.ceil(radius / cell))
    pc = (np.floor(p / cell) - o).astype(np.int64)
    for dx in range(-r, r + 1):
        for dy in range(-r, r + 1):
            q = pc + (dx, dy)
            q = q[(q[:, 0] >= 0) & (q[:, 1] >= 0) & (q[:, 0] < n[0]) & (q[:, 1] < n[1])]
            occ[q[:, 0] + 1, q[:, 1] + 1] = 1
    sat = occ.cumsum(0).cumsum(1)
    lo = np.clip((np.floor(tris[:, :, :2].min(axis=1) / cell) - o).astype(np.int64), 0, n - 1)
    hi = np.clip((np.floor(tris[:, :, :2].max(axis=1) / cell) - o).astype(np.int64), 0, n - 1)
    out_lo = (tris[:, :, :2].max(axis=1) / cell - o < 0).any(axis=1)
    out_hi = (tris[:, :, :2].min(axis=1) / cell - o > n).any(axis=1)
    tot = sat[hi[:, 0] + 1, hi[:, 1] + 1] - sat[lo[:, 0], hi[:, 1] + 1] - sat[hi[:, 0] + 1, lo[:, 1]] + sat[lo[:, 0], lo[:, 1]]
    return (tot > 0) & ~out_lo & ~out_hi


def sample_line(ground: Ground, pts: np.ndarray, z0: float, chunk=512):
    """Walk a sampled line, each ray referenced to the previous hit (so overhead structures and lower levels are not
    picked up). -> z (n,), tri (n,), down_only (n,)."""
    n = len(pts)
    z = np.full(n, np.nan)
    tri = np.full(n, -1, np.int64)
    down = np.zeros(n, bool)
    ref = z0
    for i in range(0, n, chunk):
        # chunked: reference = last hit before the chunk; within a chunk the reference is refined once
        sl = slice(i, min(n, i + chunk))
        zz, tt, dd = ground.floor(pts[sl, :2], ref)
        ok = ~np.isnan(zz)
        if ok.any():
            # second pass per point: reference = previous valid hit inside the chunk (closer than the chunk start)
            prev = np.where(ok, zz, np.nan)
            idx = np.where(ok, np.arange(len(zz)), -1)
            np.maximum.accumulate(idx, out=idx)
            refs = np.where(idx >= 0, prev[np.maximum(idx, 0)], ref)
            refs = np.concatenate([[ref], refs[:-1]])
            zz, tt, dd = ground.floor(pts[sl, :2], refs)
        z[sl], tri[sl], down[sl] = zz, tt, dd
        okz = ~np.isnan(zz)
        if okz.any():
            ref = float(zz[np.nonzero(okz)[0][-1]])
    return z, tri, down


def route_collision(ground: Ground, route: dict) -> dict:
    """Gap/step report along the route's lane path for each wheel line."""
    from .route import offset_right, resample
    lane = np.asarray(route["lane"], np.float64)
    s = np.asarray(route["s"], np.float64)
    out = {"sample_step_m": SAMPLE_STEP_M, "step_limit_m": STEP_LIMIT_M, "wheel_offsets_m": list(WHEEL_OFFSETS_M),
           "length_m": round(float(s[-1]), 2), "lines": [], "gaps": [], "steps": [], "down_only": 0,
           "non_asphalt_runs": []}
    for off in WHEEL_OFFSETS_M:
        line = offset_right(lane, off)
        pts, ss = resample(line, s, SAMPLE_STEP_M)
        z, tri, down = sample_line(ground, pts, float(lane[0, 2]))
        gap = np.isnan(z)
        lab = np.where(tri >= 0, ground.labels[np.maximum(tri, 0)], "")
        dz = np.diff(z)
        step = np.abs(dz) > STEP_LIMIT_M
        out["lines"].append({"offset_m": off, "samples": int(len(z)), "gaps": int(gap.sum()),
                             "steps": int(np.nansum(step)), "down_only": int(down.sum()),
                             "max_abs_dz_m": round(float(np.nanmax(np.abs(dz))) if np.isfinite(dz).any() else 0.0, 4),
                             "z_min": round(float(np.nanmin(z)), 3) if (~gap).any() else None,
                             "z_max": round(float(np.nanmax(z)), 3) if (~gap).any() else None})
        out["down_only"] += int(down.sum())
        other = np.nonzero((lab != "ASPHALT") & ~gap)[0]          # wheels on a non-asphalt groundType (verge, paving)
        if len(other):
            for r in np.split(other, np.nonzero(np.diff(other) > 1)[0] + 1):
                out["non_asphalt_runs"].append({"offset_m": off, "s_from": round(float(ss[r[0]]), 2),
                                                "s_to": round(float(ss[r[-1]]), 2), "ground_type": str(lab[r[0]]),
                                                "x": round(float(pts[r[0], 0]), 1), "y": round(float(pts[r[0], 1]), 1)})
        for i in np.nonzero(gap)[0]:
            out["gaps"].append({"offset_m": off, "s_m": round(float(ss[i]), 2), "x": round(float(pts[i, 0]), 2),
                                "y": round(float(pts[i, 1]), 2), "down_facing_only": bool(down[i])})
        for i in np.nonzero(step)[0]:
            out["steps"].append({"offset_m": off, "s_m": round(float(ss[i]), 2), "x": round(float(pts[i, 0]), 2),
                                 "y": round(float(pts[i, 1]), 2), "dz_m": round(float(dz[i]), 4),
                                 "from": str(lab[i]), "to": str(lab[i + 1])})
    out["gap_runs"] = _runs(out["gaps"])
    out["pass"] = not out["gaps"] and not out["steps"]
    return out


CLEAR_HALF_W_M = 1.1          # car half width 0.95 m + margin, either side of the lane path (DEMO-9)
CLEAR_LO_M = 0.25             # above the lane floor: kerbs (~0.12 m) are the floor check's business, not this one
CLEAR_HI_M = 2.3              # car/van roof + margin; overhead wires and bridges are higher
CLEAR_STEP_M = 0.1            # triangle sampling pitch
CLEAR_LANE_STEP_M = 0.25


def _pt_seg(P, A, B):
    """Planar closest point on segments A-B to points P (all (n,2)) -> (distance, parameter on A-B)."""
    d = B - A
    dd = (d * d).sum(axis=1)
    t = np.where(dd > 0, ((P - A) * d).sum(axis=1) / np.where(dd > 0, dd, 1.0), 0.0)
    t = np.clip(t, 0.0, 1.0)
    return np.linalg.norm(P - (A + t[:, None] * d), axis=1), t


def _seg_seg(P0, P1, Q0, Q1):
    """Exact planar distance between segments P0-P1 and Q0-Q1 (all (n,2)) -> (distance, parameter on P, parameter
    on Q) of a closest pair (the crossing point when they cross)."""
    r, s = P1 - P0, Q1 - Q0
    den = r[:, 0] * s[:, 1] - r[:, 1] * s[:, 0]
    w = Q0 - P0
    safe = np.where(np.abs(den) > 1e-18, den, 1.0)
    tp = (w[:, 0] * s[:, 1] - w[:, 1] * s[:, 0]) / safe
    tq = (w[:, 0] * r[:, 1] - w[:, 1] * r[:, 0]) / safe
    cross = (np.abs(den) > 1e-18) & (tp >= 0) & (tp <= 1) & (tq >= 0) & (tq <= 1)
    d1, t1 = _pt_seg(P0, Q0, Q1)
    d2, t2 = _pt_seg(P1, Q0, Q1)
    d3, t3 = _pt_seg(Q0, P0, P1)
    d4, t4 = _pt_seg(Q1, P0, P1)
    D = np.stack([d1, d2, d3, d4], axis=1)
    k = D.argmin(axis=1)
    TP = np.stack([np.zeros_like(t1), np.ones_like(t2), t3, t4], axis=1)
    TQ = np.stack([t1, t2, np.zeros_like(t3), np.ones_like(t4)], axis=1)
    rows = np.arange(len(k))
    dist, tpp, tqq = D[rows, k], TP[rows, k], TQ[rows, k]
    return np.where(cross, 0.0, dist), np.where(cross, tp, tpp), np.where(cross, tq, tqq)


class LaneEnvelope:
    """DEMO-30: THE lane clearance region (DESIGN.md 7 and 15 F5); every producer and the package check use it.
    A point is inside when its planar distance to the lane POLYLINE (segments between the 0.25 m lane samples, not
    the samples) is at most half_w and, for a segment within that distance, its height lies in
    [min floor + z_lo, max floor + z_hi] of that segment (floor = the delivered floor under the two sample ends,
    linear in between). A triangle is inside when any of its points is: exact, from its boundary clipped to the
    height band and its interior (no sampling of the triangle or of the lane)."""

    def __init__(self, lane, s, ground, half_w=CLEAR_HALF_W_M, z_lo=CLEAR_LO_M, z_hi=CLEAR_HI_M):
        from .route import resample
        lane = np.asarray(lane, np.float64)
        s = np.asarray(s, np.float64)
        ss = np.union1d(resample(lane, s, CLEAR_LANE_STEP_M)[1], s)    # keep every delivered vertex: no cut bends
        L = np.stack([np.interp(ss, s, lane[:, k]) for k in range(3)], axis=1)
        if ground is not None:
            zf, _, _ = sample_line(ground, L, float(lane[0, 2]))
            ok = np.isfinite(zf)
            zf = np.interp(np.arange(len(zf)), np.nonzero(ok)[0], zf[ok]) if ok.any() else L[:, 2]
        else:
            zf = L[:, 2]
        self.L, self.ss, self.zf = L, ss, zf
        self.half_w, self.z_lo, self.z_hi = float(half_w), float(z_lo), float(z_hi)
        self.A, self.B = L[:-1, :2], L[1:, :2]
        self.blo = np.minimum(zf[:-1], zf[1:]) + self.z_lo
        self.bhi = np.maximum(zf[:-1], zf[1:]) + self.z_hi
        self.lo = np.minimum(self.A, self.B) - self.half_w
        self.hi = np.maximum(self.A, self.B) + self.half_w
        self.cell = 2.0
        c0 = np.floor(self.lo / self.cell).astype(np.int64)
        c1 = np.floor(self.hi / self.cell).astype(np.int64)
        self.grid = defaultdict(list)
        for j in range(len(self.A)):
            for cx in range(c0[j, 0], c1[j, 0] + 1):
                for cy in range(c0[j, 1], c1[j, 1] + 1):
                    self.grid[(cx, cy)].append(j)

    def _segments_near(self, lo, hi):
        c0 = np.floor(lo / self.cell).astype(np.int64)
        c1 = np.floor(hi / self.cell).astype(np.int64)
        out = set()
        for cx in range(c0[0], c1[0] + 1):
            for cy in range(c0[1], c1[1] + 1):
                out.update(self.grid.get((cx, cy), ()))
        if not out:
            return np.zeros(0, np.int64)
        j = np.fromiter(sorted(out), np.int64, len(out))
        return j[np.all((self.lo[j] <= hi) & (self.hi[j] >= lo), axis=1)]

    def distance(self, xy):
        """Exact planar distance of points to the lane polyline -> (distance, lane z there, arc length there)."""
        P = np.asarray(xy, np.float64).reshape(-1, 2)
        d = np.full(len(P), np.inf)
        z = np.zeros(len(P))
        sa = np.zeros(len(P))
        if not len(self.A):
            return d, z, sa
        for i in range(0, len(P), 256):
            q = P[i:i + 256]
            n, m = len(q), len(self.A)
            A = np.broadcast_to(self.A[None], (n, m, 2)).reshape(-1, 2)
            B = np.broadcast_to(self.B[None], (n, m, 2)).reshape(-1, 2)
            dd, t = _pt_seg(np.repeat(q, m, axis=0), A, B)
            dd, t = dd.reshape(n, m), t.reshape(n, m)
            k = dd.argmin(axis=1)
            tt = t[np.arange(n), k]
            d[i:i + n] = dd[np.arange(n), k]
            z[i:i + n] = self.L[k, 2] + tt * (self.L[k + 1, 2] - self.L[k, 2])
            sa[i:i + n] = self.ss[k] + tt * (self.ss[k + 1] - self.ss[k])
        return d, z, sa

    def pairs(self, tris):
        """Candidate (triangle, segment) pairs whose boxes and height bands overlap."""
        T = np.asarray(tris, np.float64).reshape(-1, 3, 3)
        ti, sj = [], []
        if not len(self.A) or not len(T):
            return np.zeros(0, np.int64), np.zeros(0, np.int64)
        lo, hi = T[:, :, :2].min(axis=1), T[:, :, :2].max(axis=1)
        zlo, zhi = T[:, :, 2].min(axis=1), T[:, :, 2].max(axis=1)
        for i in range(len(T)):
            j = self._segments_near(lo[i], hi[i])
            j = j[(self.blo[j] <= zhi[i]) & (self.bhi[j] >= zlo[i])]
            if len(j):
                ti.append(np.full(len(j), i, np.int64))
                sj.append(j)
        if not ti:
            return np.zeros(0, np.int64), np.zeros(0, np.int64)
        return np.concatenate(ti), np.concatenate(sj)

    def test(self, tris, ti, sj):
        """Exact test of pairs -> (inside mask, lateral distance, closest point xyz (n,3), parameter on the segment)."""
        T = np.asarray(tris, np.float64).reshape(-1, 3, 3)[ti]
        A, B = self.A[sj], self.B[sj]
        zl, zh = self.blo[sj], self.bhi[sj]
        n = len(ti)
        best = np.full(n, np.inf)
        bp = np.zeros((n, 3))
        bt = np.zeros(n)

        def take(d, P3, tq):
            nonlocal best
            better = d < best
            best = np.where(better, d, best)
            bp[better] = P3[better]
            bt[better] = tq[better]

        def edge(p, q):                                  # the part of edge p-q inside the height band
            dz = q[:, 2] - p[:, 2]
            flat = np.abs(dz) < 1e-12
            sdz = np.where(flat, 1.0, dz)
            t1, t2 = (zl - p[:, 2]) / sdz, (zh - p[:, 2]) / sdz
            a = np.where(flat, 0.0, np.maximum(0.0, np.minimum(t1, t2)))
            b = np.where(flat, 1.0, np.minimum(1.0, np.maximum(t1, t2)))
            ok = np.where(flat, (p[:, 2] >= zl) & (p[:, 2] <= zh), a <= b)
            return p + a[:, None] * (q - p), p + b[:, None] * (q - p), ok

        def seg(P0, P1, ok):
            d, tp, tq = _seg_seg(P0[:, :2], P1[:, :2], A, B)
            take(np.where(ok, d, np.inf), P0 + tp[:, None] * (P1 - P0), tq)
        V = [T[:, 0], T[:, 1], T[:, 2]]
        for i in range(3):                               # triangle edges clipped to the band
            seg(*edge(V[i], V[(i + 1) % 3]))
        for lev in (zl, zh):                             # cross-sections of the triangle at the band's two levels
            pts, oks = [], []
            for i in range(3):
                p, q = V[i], V[(i + 1) % 3]
                dz = q[:, 2] - p[:, 2]
                ok = (np.abs(dz) > 1e-12) & (np.minimum(p[:, 2], q[:, 2]) <= lev) & (np.maximum(p[:, 2], q[:, 2]) >= lev)
                t = np.clip((lev - p[:, 2]) / np.where(ok, dz, 1.0), 0.0, 1.0)
                pts.append(p + t[:, None] * (q - p))
                oks.append(ok)
            for i, j in ((0, 1), (1, 2), (0, 2)):
                seg(pts[i], pts[j], oks[i] & oks[j])
        # interior: a lane segment end inside the triangle's projection where the triangle is inside the band
        a, b, c = V
        den = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1])
        good = np.abs(den) > 1e-12
        sd = np.where(good, den, 1.0)
        l1 = ((A[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (A[:, 1] - a[:, 1])) / sd
        l2 = ((b[:, 0] - a[:, 0]) * (A[:, 1] - a[:, 1]) - (A[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1])) / sd
        zA = a[:, 2] + l1 * (b[:, 2] - a[:, 2]) + l2 * (c[:, 2] - a[:, 2])
        ins = good & (l1 >= 0) & (l2 >= 0) & (l1 + l2 <= 1) & (zA >= zl) & (zA <= zh)
        take(np.where(ins, 0.0, np.inf), np.c_[A, zA], np.zeros(n))
        return best <= self.half_w, best, bp, bt

    def hits(self, tris, labels=None):
        """-> (number of candidate triangles, [hit per triangle inside the envelope]) sorted by s."""
        T = np.asarray(tris, np.float64).reshape(-1, 3, 3)
        ti, sj = self.pairs(T)
        out = []
        if not len(ti):
            return 0, out
        parts = [self.test(T, ti[k:k + 100000], sj[k:k + 100000]) for k in range(0, len(ti), 100000)]
        inside, d, P, t = (np.concatenate([p[r] for p in parts]) for r in range(4))
        for i in np.unique(ti[inside]):
            m = np.nonzero(inside & (ti == i))[0]
            q = m[np.argmin(d[m])]
            j = sj[q]
            fl = self.zf[j] + t[q] * (self.zf[j + 1] - self.zf[j])
            out.append({"s_m": round(float(self.ss[j] + t[q] * (self.ss[j + 1] - self.ss[j])), 2),
                        "x": round(float(P[q, 0]), 2), "y": round(float(P[q, 1]), 2),
                        "lateral_m": round(float(d[q]), 3), "above_floor_m": round(float(P[q, 2] - fl), 3),
                        "ground_type": str(labels[i]) if labels is not None else ""})
        out.sort(key=lambda h: (h["s_m"], h["x"], h["y"]))
        return int(len(np.unique(ti))), out

    def any_hit(self, tris):
        T = np.asarray(tris, np.float64).reshape(-1, 3, 3)
        ti, sj = self.pairs(T)
        return any(self.test(T, ti[k:k + 100000], sj[k:k + 100000])[0].any() for k in range(0, len(ti), 100000))


def route_obstruction(tris, labels, ground: Ground, route: dict) -> dict:
    """Triangles inside the vehicle envelope along the lane path (LaneEnvelope: planar distance to the lane polyline
    <= CLEAR_HALF_W_M, CLEAR_LO_M..CLEAR_HI_M above the delivered floor under the lane). Exact per triangle (DEMO-30;
    it was sampled at 0.1 m against lane samples 0.25 m apart)."""
    env = LaneEnvelope(route["lane"], route["s"], ground)
    out = {"half_width_m": CLEAR_HALF_W_M, "z_from_m": CLEAR_LO_M, "z_to_m": CLEAR_HI_M, "hits": [], "pass": True}
    tris = np.asarray(tris, np.float64).reshape(-1, 3, 3)
    cand = np.nonzero(corridor_filter(tris, env.L, CLEAR_HALF_W_M + 0.5, cell=1.0))[0] if len(tris) else \
        np.zeros(0, np.int64)
    if not len(cand):
        out["candidates"] = 0
        return out
    _, hits = env.hits(tris[cand], None if labels is None else np.asarray(labels, dtype=object)[cand])
    out["candidates"] = int(len(cand))           # every triangle in the corridor is tested exactly
    out["hits"] = hits
    out["pass"] = not hits
    return out


def _nearest(pts, ref, chunk=2048):
    d = np.empty(len(pts))
    idx = np.empty(len(pts), np.int64)
    for i in range(0, len(pts), chunk):
        q = pts[i:i + chunk]
        dd = ((q[:, None, :] - ref[None, :, :]) ** 2).sum(axis=2)
        k = dd.argmin(axis=1)
        idx[i:i + chunk] = k
        d[i:i + chunk] = np.sqrt(dd[np.arange(len(q)), k])
    return d, idx


def _runs(gaps):
    """Collapse per-sample gaps into runs per wheel line: [{offset_m, s_from, s_to, n}]."""
    runs = []
    for g in gaps:
        if runs and runs[-1]["offset_m"] == g["offset_m"] and g["s_m"] - runs[-1]["s_to"] <= SAMPLE_STEP_M * 1.5:
            runs[-1]["s_to"], runs[-1]["n"] = g["s_m"], runs[-1]["n"] + 1
        else:
            runs.append({"offset_m": g["offset_m"], "s_from": g["s_m"], "s_to": g["s_m"], "n": 1,
                         "x": g["x"], "y": g["y"]})
    return runs


# ---- level identity (FELLS-8) ---------------------------------------------------------------------------------------
# ONE level id names a package: the zip `<id>.zip`, its only folder `levels/<id>/`, and every path or string inside that
# names a level. Two packages with different ids can then be installed together without colliding.
LEVEL_ID_RE = re.compile(r"[a-z0-9][a-z0-9_]*\Z")
TEXT_SUFFIXES = (".json", ".dae", ".md", ".txt", ".xml", ".cs", ".lua", ".ini", ".html", ".prefab")
_LEVELS_REF = re.compile(r"levels/([^/\"'\s<>]+)/")


def level_family(level: str) -> str:
    """The id without its trailing number: o3e_fellspoint_5 -> o3e_fellspoint_ (any o3e_fellspoint_<x> is a level id
    of the same family, so a different one inside the package is a leftover of another build)."""
    return re.sub(r"\d+\Z", "", level)


def level_identity(pkg, level=None) -> list:
    """Problems (empty = consistent) of a package directory (holding levels/) or a mod zip. level: the expected id;
    default the zip's own name (a zip) or its one level folder (a directory). Checked: the id's form; the zip name;
    exactly one folder levels/<id>/ and nothing outside it; every member path and every `levels/<x>/` reference or
    same-family id in a text member names <id>."""
    import zipfile
    pkg = Path(pkg)
    is_zip = pkg.is_file()
    if is_zip:
        with zipfile.ZipFile(pkg) as z:
            names = sorted(z.namelist())
            texts = {n: z.read(n) for n in names if n.lower().endswith(TEXT_SUFFIXES)}
    else:
        files = sorted(p for p in pkg.rglob("*") if p.is_file())
        names = [p.relative_to(pkg).as_posix() for p in files]
        texts = {p.relative_to(pkg).as_posix(): p.read_bytes() for p in files if p.name.lower().endswith(TEXT_SUFFIXES)}
    tops = sorted({n.split("/")[1] for n in names if n.startswith("levels/") and n.count("/") >= 2})
    out = []
    if is_zip and len(tops) == 1 and tops[0] != pkg.stem:
        out.append(f"zip name {pkg.name} does not match its level folder levels/{tops[0]}/ (renamed zip?)")
    if level is None:                              # the folder is the reference; a renamed zip is reported once above
        level = tops[0] if len(tops) == 1 else (pkg.stem if is_zip else "")
    elif is_zip and pkg.stem != level:
        out.append(f"zip name {pkg.name} does not match the level id {level}")
    if not LEVEL_ID_RE.match(level or ""):
        return out + [f"level id {level!r} is not of the form [a-z0-9][a-z0-9_]*"]
    if tops != [level]:
        out.append(f"level folders {tops} != [{level!r}]")
    outside = [n for n in names if not n.startswith(f"levels/{level}/")]
    if outside:
        out.append(f"{len(outside)} members outside levels/{level}/: {outside[:3]}")
    fam = re.compile(r"(?<![A-Za-z0-9_])" + re.escape(level_family(level)) + r"[a-z0-9]*")
    bad_paths = sorted({(n, m) for n in names for m in fam.findall(n) if m != level})
    if bad_paths:
        out.append(f"{len(bad_paths)} member paths name another level, e.g. {bad_paths[:3]}")
    for n, b in sorted(texts.items()):
        s = b.decode("utf-8", "replace")
        bad = sorted({m for m in _LEVELS_REF.findall(s) if m != level} | {m for m in fam.findall(s) if m != level})
        if bad:
            out.append(f"{n} names level(s) {bad}")
    return out


# ---- package references ---------------------------------------------------------------------------------------------
def _ndjson(path):
    return [json.loads(l) for l in Path(path).read_text().splitlines() if l.strip()]


def _resolve(pkg: Path, ref: str) -> Path:
    return pkg / ref.lstrip("/")


def check_package(pkg, route_file=None, load_collision=True, obstruction=False) -> dict:
    """pkg: the package root (holds levels/<name>/). -> report dict with "errors" (empty = references OK).
    obstruction=True (DEMO-9, opt-in so earlier reports stay byte-identical) also gates on route_obstruction."""
    pkg = Path(pkg)
    errors, notes = [], []
    levels = sorted(p for p in (pkg / "levels").iterdir() if p.is_dir()) if (pkg / "levels").is_dir() else []
    if len(levels) != 1:
        return {"errors": [f"expected exactly one level under {pkg}/levels, found {len(levels)}"], "pass": False}
    lvl = levels[0]
    info_p = lvl / "info.json"
    if not info_p.is_file():
        errors.append("info.json missing")
        info = {}
    else:
        info = json.loads(info_p.read_text())
    for pv in info.get("previews", []):
        if not (lvl / pv).is_file():
            errors.append(f"preview {pv} missing")
    # materials
    mats = {}
    for mf in sorted(lvl.rglob("*.materials.json")):
        for k, m in json.loads(mf.read_text()).items():
            if m.get("class") != "Material":
                continue
            if m.get("mapTo") in mats:
                errors.append(f"material mapTo {m.get('mapTo')} defined twice")
            mats[m.get("mapTo")] = m
            for st in m.get("Stages", []):
                for f, v in st.items():
                    if f.endswith("Map") and isinstance(v, str) and not _resolve(pkg, v).is_file():
                        errors.append(f"material {k}: {f} {v} missing")
    # scene tree
    objs = []
    for it in sorted((lvl / "main").rglob("items.level.json")):
        objs += _ndjson(it)
    names = {o.get("name") for o in objs}
    parents = {o.get("__parent") for o in objs if o.get("__parent")}
    groups = {o.get("name") for o in objs if o.get("class") == "SimGroup"}
    for p in sorted(parents - groups):
        errors.append(f"__parent {p} is not a SimGroup")
    sp = info.get("defaultSpawnPointName")
    spawns = [o for o in objs if o.get("class") == "SpawnSphere"]
    if not sp or sp not in {o.get("name") for o in spawns}:
        errors.append(f"default spawn point {sp!r} not in scene")
    cams = [o for o in objs if o.get("class") == "CameraBookmark"]
    if len(cams) != 10:
        errors.append(f"{len(cams)} camera bookmarks (want 10)")
    statics = [o for o in objs if o.get("class") == "TSStatic"]
    col_tris, col_labels, stats = [], [], {"tsstatics": len(statics), "dae_bytes_max": 0, "max_tuples": 0,
                                           "collision_tris": 0, "visual_tris": 0, "materials": len(mats)}
    for o in statics:
        shp = _resolve(pkg, o.get("shapeName", ""))
        if not shp.is_file():
            errors.append(f"TSStatic {o.get('name')}: shape {o.get('shapeName')} missing")
            continue
        stats["dae_bytes_max"] = max(stats["dae_bytes_max"], shp.stat().st_size)
        if not load_collision:
            continue
        d = D.read_dae(shp)
        if d["up_axis"] != "Z_UP":
            errors.append(f"{shp.name}: up_axis {d['up_axis']}")
        if o.get("rotationMatrix") not in (None, [1, 0, 0, 0, 1, 0, 0, 0, 1]) or o.get("scale") not in (None, [1, 1, 1]):
            errors.append(f"TSStatic {o.get('name')}: rotation/scale not supported by this check")
        pos = np.array(o.get("position", [0, 0, 0]), np.float64)
        for nd in d["nodes"]:
            stats["max_tuples"] = max(stats["max_tuples"], nd["tuples"])
            if nd["material"] not in mats:
                errors.append(f"{shp.name}: node {nd['name']} material {nd['material']} has no Material (mapTo)")
            if not nd["symbol_bound"]:
                errors.append(f"{shp.name}: node {nd['name']} material symbol not bound")
            if nd["name"] == D.COLLISION_NODE:
                stats["collision_tris"] += len(nd["tris"])
                if o.get("collisionType") == "Collision Mesh":
                    col_tris.append(nd["tris"] + pos)
                    gt = mats.get(nd["material"], {}).get("groundType", "")
                    col_labels.append(np.full(len(nd["tris"]), gt, dtype=object))
            else:
                stats["visual_tris"] += len(nd["tris"])
    if stats["max_tuples"] > 65532:
        errors.append(f"a geometry has {stats['max_tuples']} vertex tuples (> 65532)")
    rep = {"level": lvl.name, "errors": errors, "notes": notes, "stats": stats,
           "spawn": next((o for o in spawns if o.get("name") == sp), None), "cameras": len(cams)}
    if route_file and load_collision:
        route = json.loads(Path(route_file).read_text())
        if col_tris:
            allt, alll = np.concatenate(col_tris), np.concatenate(col_labels)
            keep = corridor_filter(allt, np.asarray(route["lane"]), 8.0)
            ground = Ground(allt[keep], alll[keep])
            rep["route"] = route_collision(ground, route)
            if obstruction:
                ob = route_obstruction(allt, alll, ground, route)
                rep["route"]["obstruction"] = ob
                rep["route"]["pass"] = rep["route"]["pass"] and ob["pass"]
        else:
            errors.append("no collision meshes in the package")
    rep["references_ok"] = not errors
    rep["pass"] = rep["references_ok"] and rep.get("route", {}).get("pass", route_file is None)
    return rep
