"""INSTR-2 stored-mesh layer v2: the v1 canonical form (mesh.py) with PARALLELOGRAM prediction of positions and UVs.

Same canonical mesh (integer mm positions, welded, first-use vertex order, optional UV in 1/1024 texture metres) and
the same index codes; only the residual streams change. Walking the triangles in order, a vertex is predicted when
it first appears:
  - if the triangle's other two corners are already known and an earlier triangle shares that edge, by the
    parallelogram rule  pred = p + q - o  (o = that triangle's third vertex; the latest one registered on the edge),
  - otherwise by the previously decoded vertex (the v1 delta).
The residual (value - pred) is zigzag-varint coded, per axis in its own stream; UVs use the same rule in UV space.
The adapter's meshes are mostly quads split into two triangles with affine UVs, which the rule predicts exactly.
Integer arithmetic only: decoders in Python and JS give identical results. Streams: 1 header [nv, nt, has_uv, 2],
2 index codes, 3/4/5 position residuals, 6/7 UV residuals.
"""
from __future__ import annotations

import numpy as np

from . import codec as C
from .codec import InstrError

VERSION = 2


def _walk(T, nv, emit):
    """Visit vertices in creation order: emit(new id, predictor kind, a, b, c) where kind 0 = previous vertex,
    1 = parallelogram a + b - c."""
    edge = {}
    nxt = 0
    for t in T:
        t0, t1, t2 = int(t[0]), int(t[1]), int(t[2])
        tri = (t0, t1, t2)
        for k in range(3):
            v = tri[k]
            if v != nxt:
                continue
            p, q = tri[(k + 1) % 3], tri[(k + 2) % 3]
            o = edge.get((p, q) if p < q else (q, p)) if p < nxt and q < nxt else None
            if o is not None:
                emit(v, 1, p, q, o)
            else:
                emit(v, 0, v - 1, 0, 0)
            nxt += 1
        for a, b, c in ((t0, t1, t2), (t1, t2, t0), (t2, t0, t1)):
            edge[(a, b) if a < b else (b, a)] = c
    if nxt != nv:
        raise InstrError("mesh2: vertex count does not match the index codes")


def encode(V, T, UV=None) -> bytes:
    V = np.asarray(V, np.int64)
    T = np.asarray(T, np.int64).reshape(-1, 3)
    flat = T.ravel()
    hwm = np.maximum.accumulate(np.concatenate([[-1], flat[:-1]])) if len(flat) else flat
    code = hwm + 1 - flat
    if len(flat) and (code.min() < 0 or flat.max() != len(V) - 1):
        raise InstrError("mesh not in canonical first-use order")
    A = V if UV is None else np.concatenate([V, np.asarray(UV, np.int64)], axis=1)
    R = np.zeros_like(A)
    Al = A.tolist()

    def emit(v, kind, a, b, c):
        if kind == 1:
            R[v] = [Al[v][i] - (Al[a][i] + Al[b][i] - Al[c][i]) for i in range(A.shape[1])]
        elif a >= 0:
            R[v] = [Al[v][i] - Al[a][i] for i in range(A.shape[1])]
        else:
            R[v] = Al[v]
    _walk(T.tolist(), len(V), emit)
    s = [(1, 4, C.uvarint_encode([len(V), len(T), UV is not None, VERSION])), (2, len(flat), C.uvarint_encode(code))]
    for k in range(A.shape[1]):
        s.append((3 + k, len(V), C.svarint_encode(R[:, k])))
    return C.pack_streams(s)


def decode(buf: bytes):
    st = C.unpack_streams(buf)
    if [t for t, _, _ in st][:5] != [1, 2, 3, 4, 5] or len(st) not in (5, 7):
        raise InstrError("mesh2: unexpected streams")
    nv, nt, has_uv, ver = (int(v) for v in C.uvarint_decode(st[0][2], 4))
    if ver != VERSION or has_uv not in (0, 1) or len(st) != 5 + 2 * has_uv:
        raise InstrError("mesh2: header")
    code = C.uvarint_decode(st[1][2], 3 * nt).astype(np.int64)
    z = code == 0
    flat = (np.cumsum(z) - z) - code
    if len(flat) and (flat.min() < 0 or int(z.sum()) != nv):
        raise InstrError("mesh2: index codes invalid")
    T = flat.reshape(-1, 3)
    R = np.stack([C.svarint_decode(st[k][2], nv) for k in range(2, len(st))], axis=1).tolist() if nv else []
    A = [None] * nv

    def emit(v, kind, a, b, c):
        r = R[v]
        if kind == 1:
            A[v] = [r[i] + A[a][i] + A[b][i] - A[c][i] for i in range(len(r))]
        elif a >= 0:
            A[v] = [r[i] + A[a][i] for i in range(len(r))]
        else:
            A[v] = list(r)
    _walk(T.tolist(), nv, emit)
    A = np.asarray(A, np.int64).reshape(nv, -1) if nv else np.zeros((0, 3 + 2 * has_uv), np.int64)
    return A[:, :3], T, (A[:, 3:5] if has_uv else None)


def from_v1(buf: bytes) -> bytes:
    """re-code one v1 mesh (mesh.py) as v2 (same canonical mesh)"""
    from . import mesh as M
    V, T, UV = M.decode(buf)
    return encode(V, T, UV)


def chunk_from_v1(payload: bytes) -> bytes:
    """a v1 mesh-list chunk payload (measure.mesh_payload: n, (material, nbytes) x n, meshes) -> the same list in v2"""
    n, i = C.read_uvarint(payload, 0)
    head = []
    for _ in range(2 * n):
        v, i = C.read_uvarint(payload, i)
        head.append(v)
    parts = []
    for k in range(n):
        ln = head[2 * k + 1]
        parts.append((head[2 * k], from_v1(payload[i:i + ln])))
        i += ln
    if i != len(payload):
        raise InstrError("mesh list: trailing bytes")
    out_head = [n] + [x for mid, b in parts for x in (mid, len(b))]
    return C.uvarint_encode(out_head) + b"".join(b for _, b in parts)
