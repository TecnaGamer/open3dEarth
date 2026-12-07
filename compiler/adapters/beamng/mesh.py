"""Visual-only mesh preparation: normals, world-space UVs, tiling, de-duplication and splitting (DESIGN.md 3, 5).

Nothing here touches collision positions except tiling/dedup (exact copies, invariant I1/I2).
"""
from __future__ import annotations

import numpy as np

TILE_M = 128                     # tile edge (integer metres, so tile-relative vertices reproduce world vertices)
MAX_TUPLES = 60000               # per geometry; importer limit is ~65 532 (DESIGN.md section 4, ESTIMATE)
SMOOTH_NZ = 0.7                  # faces with |n_z| >= this get smoothed normals (ground, roofs); steeper stay flat
POS_DECIMALS = 4                 # 0.1 mm, tile-relative
NRM_DECIMALS = 3
UV_DECIMALS = 4


def face_normals(P, T):
    n = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
    ln = np.linalg.norm(n, axis=1)
    return n / np.maximum(ln, 1e-18)[:, None], ln * 0.5


def corner_normals(P, T, N=None):
    """(m,3,3) normal per triangle corner. Given vertex normals are kept; otherwise up-facing faces (|nz| >= SMOOTH_NZ)
    are smoothed over faces sharing an exact vertex position (area-weighted), steep faces stay flat."""
    if N is not None:
        return N[T]
    fn, area = face_normals(P, T)
    out = np.repeat(fn[:, None, :], 3, axis=1)
    smooth = np.abs(fn[:, 2]) >= SMOOTH_NZ
    if smooth.any():
        _, vid = np.unique(P, axis=0, return_inverse=True)
        vid = vid.ravel()
        acc = np.zeros((vid.max() + 1, 3))
        ts = T[smooth]
        w = (fn[smooth] * area[smooth][:, None])
        for k in range(3):
            np.add.at(acc, vid[ts[:, k]], w)
        nn = acc / np.maximum(np.linalg.norm(acc, axis=1), 1e-18)[:, None]
        sm = nn[vid[ts]]                                       # (k,3,3)
        # keep the smoothed normal only where it stays within ~45 deg of the face (no smoothing across creases)
        ok = (sm * fn[smooth][:, None, :]).sum(axis=2) > 0.7
        cur = out[smooth]
        cur[ok] = sm[ok]
        out[smooth] = cur
    return out


def corner_uvs(P, T, tile_m):
    """(m,3,2) world-space planar UV per corner, projected along the face's dominant normal axis, `tile_m` metres per
    texture repeat (scalar or (u, v) pair). Walls: u runs to the viewer's right, v up. Continuous across tiles
    (world positions)."""
    fn, _ = face_normals(P, T)
    C = P[T]                                                    # (m,3,3)
    ax = np.argmax(np.abs(fn), axis=1)[:, None]
    u = np.where(ax == 2, C[:, :, 0],
                 np.where(ax == 0, C[:, :, 1] * np.sign(fn[:, 0])[:, None], -C[:, :, 0] * np.sign(fn[:, 1])[:, None]))
    v = np.where(ax == 2, C[:, :, 1], C[:, :, 2])
    rep = np.broadcast_to(np.asarray(tile_m, np.float64), (2,))
    return np.stack([u / rep[0], v / rep[1]], axis=2)


def tile_of(P, T, tile_m=TILE_M):
    """(m,2) int tile index of each triangle's centroid."""
    c = P[T].mean(axis=1)
    return np.floor(c[:, :2] / tile_m).astype(np.int64)


def dedup(rows, decimals):
    """Round then de-duplicate rows -> (unique (k,d), index (n,)). Rounding is on tile-relative values."""
    r = np.round(rows, decimals)
    r[r == 0] = 0.0                                             # no negative zero in the text
    u, inv = np.unique(r, axis=0, return_inverse=True)
    return u, inv.ravel()


def split_by_tuples(idx, max_tuples=MAX_TUPLES):
    """idx: (m, 3, k) per-corner index tuples. Yield triangle index arrays whose distinct tuples stay <= max_tuples
    (greedy in triangle order; locality of the source order is kept)."""
    m = idx.shape[0]
    if m == 0:
        return
    flat = idx.reshape(m * 3, -1)
    _, tid = np.unique(flat, axis=0, return_inverse=True)
    tid = tid.ravel().reshape(m, 3)
    start = 0
    while start < m:
        # grow a window by doubling then bisect on the distinct count
        lo, hi = start + 1, m
        if len(np.unique(tid[start:hi])) <= max_tuples:
            yield np.arange(start, hi)
            return
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if len(np.unique(tid[start:mid])) <= max_tuples:
                lo = mid
            else:
                hi = mid - 1
        if lo == start:
            raise ValueError("a single triangle exceeds the tuple limit")
        yield np.arange(start, lo)
        start = lo
