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
    nm = json.dumps(list(names), separators=(",", ":"), ensure_ascii=False).encode()
    return C.pack_streams([(1, 4, C.uvarint_encode([nx, ny, step_mm, len(names)])),
                           (2, 2, C.svarint_encode([x0_mm, y0_mm])),
                           (3, 1, Gd.encode(np.where(valid, z_mm, 0), valid, step_mm)),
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
