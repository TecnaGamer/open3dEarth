"""Terrain height-grid codec (INSTR-1 DESIGN.md 3.1). Heights are integer millimetres; no floats in the stream.

Stream set: 1 header [nx, ny, step_mm, nodata_runs], 2 mask runs (alternating valid/nodata run lengths starting with
valid), 3 residuals r = 2-D finite difference of h with zero padding (h[i,j]-h[i-1,j]-h[i,j-1]+h[i-1,j-1]);
the reader inverts it with two cumulative sums. Nodata cells carry the plane prediction (residual 0) so they cost
almost nothing; the mask says which cells exist.
"""
from __future__ import annotations

import numpy as np

from . import codec as C
from .codec import InstrError


def _runs(mask):
    m = mask.ravel().astype(np.int8)
    # runs alternate starting with "valid" (1); a leading nodata run gives a first run of length 0
    bounds = np.concatenate([[0], np.flatnonzero(np.diff(m)) + 1, [len(m)]])
    runs = np.diff(bounds)
    if len(m) and m[0] == 0:
        runs = np.concatenate([[0], runs])
    return runs


def fill_nodata(h, mask):
    """Give nodata cells the value that makes their residual 0 (row-major, plane predictor)."""
    h = np.array(h, np.int64)
    ny, nx = h.shape
    prev = np.zeros(nx, np.int64)
    idx = np.arange(nx)
    for i in range(ny):                        # within a nodata run the step to the row above stays constant
        m = np.asarray(mask[i], bool)
        d = np.where(m, h[i] - prev, 0)
        last = np.maximum.accumulate(np.where(m, idx, -1))
        d = np.where(m, d, np.where(last >= 0, d[np.maximum(last, 0)], 0))
        h[i] = prev + d
        prev = h[i]
    return h


def encode(h_mm, mask, step_mm: int) -> bytes:
    h = fill_nodata(h_mm, mask)
    ny, nx = h.shape
    p = np.zeros((ny + 1, nx + 1), np.int64)
    p[1:, 1:] = h
    r = p[1:, 1:] - p[:-1, 1:] - p[1:, :-1] + p[:-1, :-1]
    runs = _runs(mask)
    return C.pack_streams([(1, 4, C.uvarint_encode([nx, ny, step_mm, len(runs)])),
                           (2, len(runs), C.uvarint_encode(runs)),
                           (3, nx * ny, C.svarint_encode(r.ravel()))])


def decode(buf: bytes):
    st = C.unpack_streams(buf, [1, 2, 3])
    nx, ny, step, nr = (int(v) for v in C.uvarint_decode(st[0][2], 4))
    runs = C.uvarint_decode(st[1][2], nr).astype(np.int64)
    if int(runs.sum()) != nx * ny:
        raise InstrError("grid: mask runs do not cover the grid")
    vals = np.zeros(len(runs), np.int8)
    vals[0::2] = 1
    mask = np.repeat(vals, runs).astype(bool).reshape(ny, nx)
    r = C.svarint_decode(st[2][2], nx * ny).reshape(ny, nx)
    h = np.cumsum(np.cumsum(r, axis=0), axis=1)
    return h, mask, step
