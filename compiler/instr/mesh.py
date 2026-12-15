"""Stored-mesh layer codec (INSTR-1 DESIGN.md 3.2). Positions are integers (millimetres from the tile origin); no floats.

Canonical form (what round-trips bit-exactly): exact duplicate vertices welded, degenerate triangles dropped,
vertices in first-use order of the triangle list, unused vertices dropped. Normals are NOT stored (the reader computes
flat face normals, as the adapter's per-face meshes are flat-shaded). UVs optional (1/1024 texture-metre units).
Streams: 1 header [nv, nt, has_uv], 2 index codes (high-water mark: c = hwm + 1 - i, a new vertex is 0),
3/4/5 dx/dy/dz (zigzag deltas in first-use order), 6/7 du/dv.
"""
from __future__ import annotations

import numpy as np

from . import codec as C
from .codec import InstrError

UV_Q = 1024


def canon(P_mm, T, uv_q=None):
    """-> (V int64 (k,3), T int64 (m,3), UV int64 (k,2) or None) in canonical form."""
    P_mm = np.asarray(P_mm, np.int64).reshape(-1, 3)
    T = np.asarray(T, np.int64).reshape(-1, 3)
    key = P_mm if uv_q is None else np.concatenate([P_mm, np.asarray(uv_q, np.int64).reshape(-1, 2)], axis=1)
    if not len(T):
        return np.zeros((0, 3), np.int64), np.zeros((0, 3), np.int64), (None if uv_q is None else np.zeros((0, 2), np.int64))
    uq, inv = np.unique(key, axis=0, return_inverse=True)
    T2 = inv.ravel()[T]
    ok = (T2[:, 0] != T2[:, 1]) & (T2[:, 1] != T2[:, 2]) & (T2[:, 0] != T2[:, 2])
    T2 = T2[ok]
    flat = T2.ravel()
    _, first = np.unique(flat, return_index=True)
    order = flat[np.sort(first)]                     # vertices in first-use order
    remap = np.full(len(uq), -1, np.int64)
    remap[order] = np.arange(len(order))
    Vk = uq[order]
    V = Vk[:, :3]
    UV = None if uv_q is None else Vk[:, 3:5]
    return V, remap[T2], UV


def encode(V, T, UV=None) -> bytes:
    V = np.asarray(V, np.int64)
    T = np.asarray(T, np.int64)
    flat = T.ravel()
    hwm = np.maximum.accumulate(np.concatenate([[-1], flat[:-1]])) if len(flat) else flat
    code = hwm + 1 - flat
    if len(flat) and (code.min() < 0 or flat.max() != len(V) - 1):
        raise InstrError("mesh not in canonical first-use order")
    d = np.diff(np.concatenate([np.zeros((1, 3), np.int64), V]), axis=0)
    s = [(1, 3, C.uvarint_encode([len(V), len(T), UV is not None])),
         (2, len(flat), C.uvarint_encode(code)),
         (3, len(V), C.svarint_encode(d[:, 0])), (4, len(V), C.svarint_encode(d[:, 1])),
         (5, len(V), C.svarint_encode(d[:, 2]))]
    if UV is not None:
        du = np.diff(np.concatenate([np.zeros((1, 2), np.int64), np.asarray(UV, np.int64)]), axis=0)
        s += [(6, len(V), C.svarint_encode(du[:, 0])), (7, len(V), C.svarint_encode(du[:, 1]))]
    return C.pack_streams(s)


def decode(buf: bytes):
    st = C.unpack_streams(buf)
    if [t for t, _, _ in st][:5] != [1, 2, 3, 4, 5] or len(st) not in (5, 7):
        raise InstrError("mesh: unexpected streams")
    nv, nt, has_uv = (int(v) for v in C.uvarint_decode(st[0][2], 3))
    if has_uv not in (0, 1) or len(st) != 5 + 2 * has_uv or [t for t, _, _ in st][5:] != [6, 7][:2 * has_uv]:
        raise InstrError("mesh: uv streams inconsistent")
    code = C.uvarint_decode(st[1][2], 3 * nt).astype(np.int64)
    z = code == 0
    before = np.cumsum(z) - z
    flat = before - code
    if len(flat) and (flat.min() < 0 or int(z.sum()) != nv):
        raise InstrError("mesh: index codes invalid")
    V = np.stack([np.cumsum(C.svarint_decode(st[k][2], nv)) for k in (2, 3, 4)], axis=1) if nv else np.zeros((0, 3), np.int64)
    UV = None
    if has_uv:
        UV = np.stack([np.cumsum(C.svarint_decode(st[k][2], nv)) for k in (5, 6)], axis=1)
    return V, flat.reshape(-1, 3), UV
