"""M3-T2: error-bounded greedy TIN ground surface (design: compiler/real/DESIGN_M3T2.md).

ONE ground surface: the TIN of the source-resolution node lattice. Nodes = DTM pixel centres (raw observations,
void-filled INFERRED, road-graded as M2), padded with one ring of linearly extrapolated virtual nodes so the hull
covers the region. Refinement = Garland-Heckbert greedy insertion in batches: GEOS Delaunay of the current vertex
set (exact: integer node coordinates < 2^13), each new triangle evaluated exactly in integer node coordinates, the
worst non-vertex care node inside each failing triangle inserted; repeat until every triangle passes:
    max |z_n - plane_T(n)| over the care nodes n inside closed T  <=  eps.
Every TIN edge is noded into the level-0 arrangement, so every face lies inside one TIN triangle and every emitted
draped vertex is a sample of the TIN: the delivered draped mesh IS the TIN (to the 1 mm snap rounding), and
|mesh - z_n| <= eps at every care node (raw DTM pixel centre) by construction. Triangles grow far beyond the 2 m
clearance cell on planar ground and shrink to node spacing where relief demands (kerbs, ditches, embankments).
Clearance bounds per 2 m cell are the EXACT max/min of the PL surface over the closed cell (cell corners, TIN vertices
inside, TIN edge / cell side crossings), so they hold for large triangles too.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import shapely

TIN_VERSION = "terrain-tin@1"
_CHUNK = 6_000_000          # enumerated (triangle, node) pairs per vectorised block


def _delaunay(pts: np.ndarray, nxp: int) -> np.ndarray:
    """pts (n,2) int64 (I, J) -> (m,3) int64 linear node ids (J * nxp + I), counter-clockwise."""
    tri = shapely.delaunay_triangles(shapely.multipoints(pts.astype(np.float64)))
    parts = shapely.get_parts(tri)
    ci = np.rint(shapely.get_coordinates(parts).reshape(-1, 4, 2)[:, :3, :]).astype(np.int64)
    a, b, d = ci[:, 0], ci[:, 1], ci[:, 2]
    cr = (b[:, 0] - a[:, 0]) * (d[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (d[:, 0] - a[:, 0])
    ci, cr = ci[cr != 0], cr[cr != 0]
    cw = cr < 0
    ci[cw] = ci[cw][:, [0, 2, 1]]
    return ci[:, :, 1] * nxp + ci[:, :, 0]


def _enumerate(T, nxp, fn):
    """Call fn(rep, qi, qj, c0, c1, c2, area2) on blocks of (triangle, lattice node in its bbox) pairs; c_k = cross of
    edge k (vertex k -> k + 1) with (node - vertex k), exact int64; node inside closed T <=> all c_k >= 0."""
    J, I = T // nxp, T % nxp
    i0, j0 = I.min(1), J.min(1)
    w, h = I.max(1) - i0 + 1, J.max(1) - j0 + 1
    n = w * h
    dx = np.roll(I, -1, 1) - I
    dy = np.roll(J, -1, 1) - J
    area2 = dy[:, 0] * dx[:, 2] - dx[:, 0] * dy[:, 2]          # cross(p1 - p0, p2 - p0) = -cross(d0, d2)
    starts = np.cumsum(n) - n
    m, s = len(T), 0
    while s < m:
        e, tot = s, 0
        while e < m and (tot + n[e] <= _CHUNK or e == s):
            tot += n[e]
            e += 1
        idx = np.arange(s, e)
        rep = np.repeat(idx, n[idx])
        k = np.arange(len(rep)) - np.repeat(starts[idx] - starts[s], n[idx])
        qi = i0[rep] + k % w[rep]
        qj = j0[rep] + k // w[rep]
        c = [dx[rep, q] * (qj - J[rep, q]) - dy[rep, q] * (qi - I[rep, q]) for q in range(3)]
        fn(rep, qi, qj, c[0], c[1], c[2], area2[rep])
        s = e


def _evaluate(T, zp, care, is_vertex):
    """Per triangle: (max |residual| over care nodes inside closed T, worst free care node id or -1)."""
    nyp, nxp = zp.shape
    zf, cf = zp.ravel(), care.ravel()
    z3 = zf[T]
    err = np.zeros(len(T))
    cand = np.full(len(T), -1, np.int64)

    def fn(rep, qi, qj, c0, c1, c2, a2):
        ins = (c0 >= 0) & (c1 >= 0) & (c2 >= 0)
        rep, qi, qj, c0, c1, c2, a2 = rep[ins], qi[ins], qj[ins], c0[ins], c1[ins], c2[ins], a2[ins]
        nid = qj * nxp + qi
        plane = (c1 * z3[rep, 0] + c2 * z3[rep, 1] + c0 * z3[rep, 2]) / a2.astype(np.float64)
        r = np.where(cf[nid], np.abs(zf[nid] - plane), 0.0)
        np.maximum.at(err, rep, r)
        score = np.where(cf[nid] & ~is_vertex[nid], r, -1.0)
        order = np.lexsort((-nid, score, rep))             # per triangle: last row = max score (ties: lowest id)
        last = np.r_[rep[order][1:] != rep[order][:-1], True]
        sel = order[last]
        cand[rep[sel]] = np.where(score[sel] >= 0, nid[sel], -1)
    _enumerate(T, nxp, fn)
    return err, cand


def _flags(T, nxp, flag):
    """Per triangle: True if any node inside closed T carries flag."""
    ff = flag.ravel()
    out = np.zeros(len(T), bool)

    def fn(rep, qi, qj, c0, c1, c2, a2):
        ins = (c0 >= 0) & (c1 >= 0) & (c2 >= 0)
        hit = ins & ff[qj * nxp + qi]
        out[rep[hit]] = True
    _enumerate(T, nxp, fn)
    return out


def _keys(T):
    s = np.sort(T, 1)
    return s[:, 0] * (1 << 23) + s[:, 1], s[:, 2]


def _lookup(ck1, ck2, k1, k2):
    """Index into the cache for every (k1, k2) present, else -1 (exact triangle identity)."""
    src = np.full(len(k1), -1, np.int64)
    if not len(ck1):
        return src
    o = np.lexsort((ck2, ck1))
    sk1, sk2 = ck1[o], ck2[o]
    p = np.searchsorted(sk1, k1)
    alive = p < len(sk1)
    while alive.any():
        a = np.flatnonzero(alive)
        same1 = sk1[p[a]] == k1[a]
        m2 = same1 & (sk2[p[a]] == k2[a])
        src[a[m2]] = o[p[a[m2]]]
        p[a] += 1
        alive[a[~same1 | m2]] = False
        alive &= p < len(sk1)
    return src


def build_tin(zp: np.ndarray, care: np.ndarray, eps: float, step: int, max_iter: int = 200):
    """zp: padded node values (nyp, nxp); care: bool (nyp, nxp) nodes the bound applies to; eps (m); step: initial
    lattice spacing in nodes (every edge <= step * sqrt(2) node spacings). Returns (tris (m,3) linear node ids, stats).
    Deterministic: sorted vertex set, GEOS Delaunay on exact integer coordinates."""
    nyp, nxp = zp.shape
    if max(nyp, nxp) >= (1 << 13):
        raise ValueError("tile too large for exact integer Delaunay (split the region)")
    xs = np.unique(np.r_[np.arange(0, nxp, step), nxp - 1])
    ys = np.unique(np.r_[np.arange(0, nyp, step), nyp - 1])
    X, Y = np.meshgrid(xs, ys)
    pts = np.column_stack([X.ravel(), Y.ravel()]).astype(np.int64)
    is_vertex = np.zeros(nyp * nxp, bool)
    is_vertex[pts[:, 1] * nxp + pts[:, 0]] = True
    ck1 = ck2 = np.zeros(0, np.int64)
    cerr, ccand = np.zeros(0), np.zeros(0, np.int64)
    it = evaluated = 0
    while True:
        it += 1
        T = _delaunay(pts, nxp)
        k1, k2 = _keys(T)
        src = _lookup(ck1, ck2, k1, k2)
        hit = src >= 0
        hit[hit] &= ~((ccand[src[hit]] >= 0) & is_vertex[np.maximum(ccand[src[hit]], 0)])   # stale candidate
        err, cand = np.zeros(len(T)), np.full(len(T), -1, np.int64)
        err[hit], cand[hit] = cerr[src[hit]], ccand[src[hit]]
        new = np.flatnonzero(~hit)
        if len(new):
            err[new], cand[new] = _evaluate(T[new], zp, care, is_vertex)
            evaluated += len(new)
        ck1, ck2, cerr, ccand = k1, k2, err, cand
        fail = err > eps
        if not fail.any():
            break
        if it >= max_iter or (cand[fail] < 0).any():
            raise RuntimeError(f"TIN refinement stuck after {it} iterations ({int(fail.sum())} triangles over eps)")
        add = np.unique(cand[fail])
        is_vertex[add] = True
        pts = np.concatenate([pts, np.column_stack([add % nxp, add // nxp])])
        pts = pts[np.lexsort((pts[:, 0], pts[:, 1]))]
    return T, {"version": TIN_VERSION, "iterations": it, "vertices": int(len(pts)), "triangles": int(len(T)),
               "triangles_evaluated": int(evaluated), "max_err_mm": int(np.ceil(1000 * float(err.max())))}


def tin_edges(T: np.ndarray) -> np.ndarray:
    e = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
    e.sort(1)
    return np.unique(e, axis=0)


@dataclass
class TinSurface:
    """PL surface on padded node ids. World position of padded node (J, I): (x0 + (I - .5) f, y0 + (J - .5) f)."""
    T: np.ndarray
    zp: np.ndarray
    x0: float
    y0: float
    fcell: float
    tri_inferred: np.ndarray = None
    tri_graded: np.ndarray = None

    def __post_init__(self):
        nyp, nxp = self.zp.shape
        self.nxp, self.nyp = nxp, nyp
        T = self.T
        J, I = T // nxp, T % nxp
        # node squares [i, i+1] x [j, j+1] (padded node units) met by each closed triangle: exact SAT in doubled units
        sq_t, sq_id = [], []
        i0, j0 = I.min(1), J.min(1)
        w = np.maximum(I.max(1) - i0, 1)
        h = np.maximum(J.max(1) - j0, 1)
        n = w * h
        dx = np.roll(I, -1, 1) - I
        dy = np.roll(J, -1, 1) - J
        starts = np.cumsum(n) - n
        m, s = len(T), 0
        while s < m:
            e, tot = s, 0
            while e < m and (tot + n[e] <= _CHUNK or e == s):
                tot += n[e]
                e += 1
            idx = np.arange(s, e)
            rep = np.repeat(idx, n[idx])
            k = np.arange(len(rep)) - np.repeat(starts[idx] - starts[s], n[idx])
            si = np.minimum(i0[rep] + k % w[rep], nxp - 2)
            sj = np.minimum(j0[rep] + k // w[rep], nyp - 2)
            ok = np.ones(len(rep), bool)
            for q in range(3):
                c2 = dx[rep, q] * (2 * sj + 1 - 2 * J[rep, q]) - dy[rep, q] * (2 * si + 1 - 2 * I[rep, q])
                ok &= c2 + np.abs(dx[rep, q]) + np.abs(dy[rep, q]) >= 0
            sq_t.append(rep[ok])
            sq_id.append((sj * (nxp - 1) + si)[ok])
            s = e
        sq_t, sq_id = np.concatenate(sq_t), np.concatenate(sq_id)
        o = np.lexsort((sq_t, sq_id))
        self._cand = sq_t[o].astype(np.int64)
        self._ptr = np.searchsorted(sq_id[o], np.arange((nxp - 1) * (nyp - 1) + 1))
        self._P = np.stack([I, J], -1).astype(np.float64)                 # (m,3,2) padded node units
        self._Z = self.zp.ravel()[T]

    def _locate(self, x, y):
        """-> (triangle id, barycentric (k,3)) per query point; the candidate with the largest min-barycentric wins
        (points on a shared edge: both triangles give the same value)."""
        u = (np.asarray(x, np.float64).ravel() - self.x0) / self.fcell + 0.5
        v = (np.asarray(y, np.float64).ravel() - self.y0) / self.fcell + 0.5
        si = np.clip(np.floor(u).astype(np.int64), 0, self.nxp - 2)
        sj = np.clip(np.floor(v).astype(np.int64), 0, self.nyp - 2)
        sq = sj * (self.nxp - 1) + si
        a, b = self._ptr[sq], self._ptr[sq + 1]
        cnt = b - a
        if (cnt == 0).any():
            raise ValueError("point outside the TIN")
        rep = np.repeat(np.arange(len(u)), cnt)
        k = np.arange(len(rep)) - np.repeat(np.cumsum(cnt) - cnt, cnt)
        t = self._cand[a[rep] + k]
        P = self._P[t]
        d = (P[:, 1, 0] - P[:, 0, 0]) * (P[:, 2, 1] - P[:, 0, 1]) - (P[:, 1, 1] - P[:, 0, 1]) * (P[:, 2, 0] - P[:, 0, 0])
        px, py = u[rep], v[rep]
        l1 = ((px - P[:, 0, 0]) * (P[:, 2, 1] - P[:, 0, 1]) - (py - P[:, 0, 1]) * (P[:, 2, 0] - P[:, 0, 0])) / d
        l2 = ((P[:, 1, 0] - P[:, 0, 0]) * (py - P[:, 0, 1]) - (P[:, 1, 1] - P[:, 0, 1]) * (px - P[:, 0, 0])) / d
        l0 = 1.0 - l1 - l2
        score = np.minimum(np.minimum(l0, l1), l2)
        order = np.lexsort((-t, score, rep))
        last = np.r_[rep[order][1:] != rep[order][:-1], True]
        sel = order[last]
        return t[sel], np.column_stack([l0[sel], l1[sel], l2[sel]])

    def sample(self, x, y):
        shp = np.shape(x)
        if np.size(x) == 0:
            return np.zeros(shp)
        t, lam = self._locate(x, y)
        return (lam * self._Z[t]).sum(1).reshape(shp)

    def tri_flag(self, flag, x, y):
        shp = np.shape(x)
        if np.size(x) == 0:
            return np.zeros(shp)
        t, _ = self._locate(x, y)
        return flag[t].astype(np.float64).reshape(shp)

    def world_edges(self):
        e = tin_edges(self.T)
        I, J = e % self.nxp, e // self.nxp
        X = self.x0 + (I - 0.5) * self.fcell
        Y = self.y0 + (J - 0.5) * self.fcell
        return np.stack([np.stack([X[:, 0], Y[:, 0]], 1), np.stack([X[:, 1], Y[:, 1]], 1)], 1)

    def cell_extrema(self, cell: float, nxc: int, nyc: int):
        """EXACT (max, min) of the PL surface over every closed cell [x0 + i c, x0 + (i+1) c] x [...]: the extremum of a
        PL function over a convex cell is attained at a cell corner, a TIN vertex inside, or a TIN edge / cell side
        crossing."""
        cmax = np.full((nyc, nxc), -np.inf)
        cmin = np.full((nyc, nxc), np.inf)

        def put(ci, cj, z):
            ok = (ci >= 0) & (ci < nxc) & (cj >= 0) & (cj < nyc)
            np.maximum.at(cmax, (cj[ok], ci[ok]), z[ok])
            np.minimum.at(cmin, (cj[ok], ci[ok]), z[ok])
        gx, gy = np.meshgrid(self.x0 + np.arange(nxc + 1) * cell, self.y0 + np.arange(nyc + 1) * cell)
        zc = self.sample(gx, gy)
        for dj in (0, 1):
            for di in (0, 1):
                cmax = np.maximum(cmax, zc[dj:dj + nyc, di:di + nxc])
                cmin = np.minimum(cmin, zc[dj:dj + nyc, di:di + nxc])
        vid = np.unique(self.T)
        vx = self.x0 + (vid % self.nxp - 0.5) * self.fcell
        vy = self.y0 + (vid // self.nxp - 0.5) * self.fcell
        put(np.floor((vx - self.x0) / cell).astype(np.int64), np.floor((vy - self.y0) / cell).astype(np.int64),
            self.zp.ravel()[vid])
        E = self.world_edges()
        ez = self.zp.ravel()[tin_edges(self.T)]
        for ax in (0, 1):                                   # ax 0: vertical grid lines x = const; 1: horizontal
            a, b = E[:, 0, ax], E[:, 1, ax]
            o = self.x0 if ax == 0 else self.y0
            lo = np.floor((np.minimum(a, b) - o) / cell).astype(np.int64) + 1
            hi = np.ceil((np.maximum(a, b) - o) / cell).astype(np.int64) - 1
            cnt = np.maximum(hi - lo + 1, 0)
            rep = np.repeat(np.arange(len(E)), cnt)
            g = lo[rep] + np.arange(len(rep)) - np.repeat(np.cumsum(cnt) - cnt, cnt)
            lv = o + g * cell
            t = (lv - a[rep]) / (b[rep] - a[rep])
            other = E[rep, 0, 1 - ax] + t * (E[rep, 1, 1 - ax] - E[rep, 0, 1 - ax])
            z = ez[rep, 0] + t * (ez[rep, 1] - ez[rep, 0])
            o2 = self.y0 if ax == 0 else self.x0
            for side in (-1, 0):
                for tiny in (-1e-7, 1e-7):
                    c_line = g + side
                    c_oth = np.floor((other + tiny - o2) / cell).astype(np.int64)
                    put(*((c_line, c_oth) if ax == 0 else (c_oth, c_line)), z)
        return cmax, cmin
