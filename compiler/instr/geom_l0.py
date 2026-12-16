"""INSTR-4 HGRD: the L0 ground grid as a parametric heightfield record (research/places/instr4/DESIGN_NOTES.md section 2).

compiler/web/build.ground_grid samples the release ground at the corners of a 16 m grid and draws one quad per cell whose
centre has a ground material and whose 4 corners have a height. HGRD stores exactly those inputs for the cells of one
L0 tile; the reader (compiler/instr/js/geom_l0.mjs) builds the quads in the generator's order: per material (name
order), rows j, columns i; vertices (i, j), (i+1, j), (i+1, j+1), (i, j+1); triangles [k, k+1, k+2], [k, k+2, k+3].
Payload stream set: 1 [nx, ny, step_mm, n_names], 2 [x0_mm, y0_mm] zigzag (grid origin, level frame, from the tile origin),
3 heights: compiler/instr/grid.py stream set over the (ny+1) x (nx+1) corners (integer mm, nodata mask),
4 cell material index + 1 (0 = no quad) per cell row-major, 5 material names (canonical JSON list, UTF-8).
"""
from __future__ import annotations

import json

import numpy as np

from . import codec as C
from . import grid as Gd
from .codec import InstrError


def encode(x0_mm, y0_mm, step_mm, z_mm, valid, cell, names) -> bytes:
    """z_mm (ny+1, nx+1) int64, valid same shape bool, cell (ny, nx) int (-1 none, else index into names)"""
    ny, nx = cell.shape
    if z_mm.shape != (ny + 1, nx + 1) or valid.shape != z_mm.shape:
        raise InstrError("HGRD: grid shapes")
    if nx < 1 or ny < 1 or not 1 <= step_mm <= C.MAX_SAFE:
        raise InstrError("HGRD: invalid dimensions or step")
    if z_mm.size > 1 << 18 or len(names) > 65536:
        raise InstrError("HGRD: grid or name budget exceeded")
    if cell.min() < -1 or cell.max() >= len(names):
        raise InstrError("HGRD: invalid material index")
    for name in names:
        try:
            if not isinstance(name, str) or not 1 <= len(name.encode("utf-16-le")) // 2 < 200:
                raise InstrError("HGRD: expected 1..199 UTF-16 units per name")
        except UnicodeEncodeError as exc:
            raise InstrError("HGRD: invalid Unicode name") from exc

    valid = np.asarray(valid, bool)
    step_mm, x0_mm, y0_mm = map(int, (step_mm, x0_mm, y0_mm))
    if max(abs(x0_mm), abs(y0_mm)) > C.MAX_SAFE // 2:
        raise InstrError("HGRD: origin outside signed range")
    # Only cells with four valid corners and a material emit coordinates.
    drawn = (cell >= 0) & valid[:-1, :-1] & valid[1:, :-1] & valid[:-1, 1:] & valid[1:, 1:]
    if drawn.any():
        rows, cols = np.nonzero(drawn)
        for origin, indices in ((x0_mm, cols), (y0_mm, rows)):
            end = int(indices.max()) + 1
            # Positive step makes the last emitted corner the upper bound.
            # The reader rounds the product before adding a negative origin.
            if max(origin + end * step_mm, origin + end * float(step_mm)) > C.MAX_SAFE:
                raise InstrError("HGRD: unsafe coordinate")

    # The reader reconstructs even masked corners. Check the plane fill as well.
    heights = Gd.fill_nodata(np.where(valid, z_mm, 0), valid)
    magnitude = max(-int(heights.min()), int(heights.max()))
    if magnitude > C.MAX_SAFE:
        raise InstrError("HGRD: unsafe height")
    grid = Gd.encode(heights, valid, step_mm)
    # r + up = z - left + diag. Above this fast-path bound, replay the
    # reader's operation order. Agreement at each corner proves the next
    # corner starts with the same neighbours, including across nodata runs.
    if magnitude > C.MAX_SAFE // 3:
        residuals = C.unpack_streams(grid)[2]
        r = C.svarint_decode(residuals[2], heights.size).reshape(heights.shape)
        padded = np.pad(heights.astype(np.float64), ((1, 0), (1, 0)))
        reconstructed = r + padded[:-1, 1:] + padded[1:, :-1] - padded[:-1, :-1]
        if not np.array_equal(reconstructed, heights):
            raise InstrError("HGRD: inexact height reconstruction")
    nm = json.dumps(list(names), separators=(",", ":"), ensure_ascii=False).encode()
    return C.pack_streams([(1, 4, C.uvarint_encode([nx, ny, step_mm, len(names)])),
                           (2, 2, C.svarint_encode([x0_mm, y0_mm])),
                           (3, 1, grid),
                           (4, nx * ny, C.uvarint_encode((np.asarray(cell, np.int64) + 1).ravel())),
                           (5, len(names), nm)])


def decode(buf: bytes):
    st = C.unpack_streams(buf, [1, 2, 3, 4, 5])
    nx, ny, step, nn = (int(v) for v in C.uvarint_decode(st[0][2], 4))
    x0, y0 = (int(v) for v in C.svarint_decode(st[1][2], 2))
    h, mask, gstep = Gd.decode(st[2][2])
    if h.shape != (ny + 1, nx + 1) or gstep != step:
        raise InstrError("HGRD: height grid does not match the header")
    cell = C.uvarint_decode(st[3][2], nx * ny).astype(np.int64).reshape(ny, nx) - 1
    names = json.loads(st[4][2].decode("utf-8"))
    if len(names) != nn or cell.max(initial=-1) >= nn:
        raise InstrError("HGRD: material index outside the names")
    return x0, y0, step, h, mask, cell, names


def expand(buf: bytes):
    """reference expander -> [(name, P (n,3) int mm, T (m,3))] in the generator's order"""
    x0, y0, s, h, mask, cell, names = decode(buf)
    ny, nx = cell.shape
    out = []
    for k, name in enumerate(names):
        P, T = [], []
        for j in range(ny):
            for i in range(nx):
                if cell[j, i] != k or not (mask[j, i] and mask[j, i + 1] and mask[j + 1, i + 1] and mask[j + 1, i]):
                    continue
                b = len(P)
                P += [[x0 + i * s, y0 + j * s, h[j, i]], [x0 + (i + 1) * s, y0 + j * s, h[j, i + 1]],
                      [x0 + (i + 1) * s, y0 + (j + 1) * s, h[j + 1, i + 1]], [x0 + i * s, y0 + (j + 1) * s, h[j + 1, i]]]
                T += [[b, b + 1, b + 2], [b, b + 2, b + 3]]
        if T:
            out.append((name, np.asarray(P, np.int64), np.asarray(T, np.int64)))
    return out
