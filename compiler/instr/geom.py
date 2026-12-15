"""INSTR-4 GEOM codec: compact, predictive, integer-only tile geometry (research/places/instr4/DESIGN_NOTES.md section 3).

The mesh fallback for every tile class that has no parametric record yet: the generator's own triangles, in the
generator's order, with every attribute stored as an integer residual against a prediction the reader repeats exactly.

GEOM payload = stream set: tag 1 [n_mesh, pos quantum um, uv units per repeat], tag 2 + m = the m-th mesh's stream set:
  1 [nv, nt, flags (1 normals, 2 uv)]   2 index codes (INSTR-1 high-water mark: hwm + 1 - i, a new vertex is 0)
  3-5 position residuals (x east, y north, z up; integer units from the tile origin)
  6-8 normal residuals (int8 target minus the prediction from the introducing triangle's face normal)
  9-10 uv residuals (integer uv units)
Vertices: exact weld of identical (position, normal, uv) integer tuples, first-use order; triangles kept as they are
(degenerate ones too: the count is exact). Context per new vertex v, in triangle order, edges registered after each
triangle (first registration wins): A, B = the introducing triangle's other corners already known (id < v), C = the
third vertex of the first earlier triangle on edge (A, B).
  position  pred = P[A] + P[B] - P[C]  |  P[A]  |  P[v-1]  |  0
  normal    pred = floor(127 * n + 0.5), n = unit face normal (float64, fixed operation order) of the introducing triangle;
            0 for a degenerate one
  uv        pred = floor(UV[A] + lb * (UV[B] - UV[A]) + lc * (UV[C] - UV[A]) + 0.5), (lb, lc) = barycentric coordinates
            of P[v] in triangle (A, B, C) projected along that triangle's dominant normal axis (exact for a part whose uv is
            affine in position); |lb|, |lc| <= 1000 and a non-zero denominator, else UV[A] | UV[v-1] | 0
Every operation is integer or IEEE float64 in the order written here; compiler/instr/js/geom_decode.mjs repeats it and the
build compares its output with the generator's triangles (geom_check.mjs).
"""
from __future__ import annotations

import numpy as np

from . import codec as C
from .codec import InstrError

FLAG_NRM, FLAG_UV = 1, 2
POS_Q_UM = 1000                 # 1 mm
UV_UNITS = 10000                # 1e-4 repeat: the DAE's own uv decimals (adapter mesh.UV_DECIMALS)
BARY_MAX = 1000.0


def canon(P, N, UV, T):
    """exact weld of (P, N, UV) integer tuples, first-use order, triangles kept -> (P, N, UV, T)"""
    P = np.asarray(P, np.int64).reshape(-1, 3)
    T = np.asarray(T, np.int64).reshape(-1, 3)
    cols = [P] + ([np.asarray(N, np.int64).reshape(-1, 3)] if N is not None else []) + \
           ([np.asarray(UV, np.int64).reshape(-1, 2)] if UV is not None else [])
    key = np.concatenate(cols, axis=1)
    if not len(T):
        raise InstrError("GEOM: empty mesh")
    uq, inv = np.unique(key, axis=0, return_inverse=True)
    T2 = inv.ravel()[T]
    flat = T2.ravel()
    _, first = np.unique(flat, return_index=True)
    order = flat[np.sort(first)]
    remap = np.full(len(uq), -1, np.int64)
    remap[order] = np.arange(len(order))
    K = uq[order]
    P2 = K[:, :3]
    N2 = K[:, 3:6] if N is not None else None
    UV2 = K[:, -2:] if UV is not None else None
    return P2, N2, UV2, remap[T2]


def context(T, nv):
    """-> (intro triangle, A, B, C) per vertex (-1 = none); T in first-use order"""
    intro = np.full(nv, -1, np.int64)
    A = np.full(nv, -1, np.int64)
    B = np.full(nv, -1, np.int64)
    Cn = np.full(nv, -1, np.int64)
    edge = {}
    nxt = 0
    for j, (i0, i1, i2) in enumerate(T.tolist()):
        tri = (i0, i1, i2)
        for k in range(3):
            v = tri[k]
            if v != nxt:
                continue
            o1, o2 = tri[(k + 1) % 3], tri[(k + 2) % 3]
            known = [o for o in (o1, o2) if o < v]
            intro[v] = j
            if len(known) == 2:
                a, b = known
                A[v], B[v] = a, b
                Cn[v] = edge.get((a, b) if a < b else (b, a), -1)
            elif known:
                A[v] = known[0]
            nxt += 1
        for p, q, r in ((i0, i1, i2), (i1, i2, i0), (i2, i0, i1)):
            edge.setdefault((p, q) if p < q else (q, p), r)
    if nxt != nv:
        raise InstrError("GEOM: triangles not in first-use order")
    return intro, A, B, Cn


def _prev(X, v_idx):
    out = np.zeros((len(v_idx), X.shape[1]), np.int64)
    m = v_idx > 0
    out[m] = X[v_idx[m] - 1]
    return out


def pred_pos(P, A, B, Cn):
    v = np.arange(len(P))
    out = _prev(P, v)
    ma = A >= 0
    out[ma] = P[A[ma]]
    mc = Cn >= 0
    out[mc] = P[A[mc]] + P[B[mc]] - P[Cn[mc]]
    return out


def face_pred(P, T, intro):
    """int8 prediction of each vertex's normal from its introducing triangle (fixed float64 operation order)"""
    t = T[intro]
    a, b, c = (P[t[:, k]].astype(np.float64) for k in range(3))
    e1, e2 = b - a, c - a
    cx = e1[:, 1] * e2[:, 2] - e1[:, 2] * e2[:, 1]
    cy = e1[:, 2] * e2[:, 0] - e1[:, 0] * e2[:, 2]
    cz = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
    ln = np.sqrt(cx * cx + cy * cy + cz * cz)
    ok = ln > 0
    lns = np.where(ok, ln, 1.0)
    out = np.zeros((len(P), 3), np.int64)
    for k, cc in enumerate((cx, cy, cz)):
        out[:, k] = np.where(ok, np.floor(127.0 * (cc / lns) + 0.5), 0).astype(np.int64)
    return out


def pred_uv(P, UV, A, B, Cn):
    v = np.arange(len(P))
    out = _prev(UV, v)
    ma = A >= 0
    out[ma] = UV[A[ma]]
    mc = np.flatnonzero(Cn >= 0)
    if len(mc):
        a, b, c, p = (P[i].astype(np.float64) for i in (A[mc], B[mc], Cn[mc], mc))
        e1, e2 = b - a, c - a
        nrm = np.stack([e1[:, 1] * e2[:, 2] - e1[:, 2] * e2[:, 1], e1[:, 2] * e2[:, 0] - e1[:, 0] * e2[:, 2],
                        e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]], axis=1)
        ax = np.argmax(np.abs(nrm), axis=1)
        i0 = np.where(ax == 0, 1, 0)
        i1 = np.where(ax == 2, 1, 2)
        r = np.arange(len(mc))
        ax_, ay_ = a[r, i0], a[r, i1]
        bx, by, cx, cy, px, py = b[r, i0] - ax_, b[r, i1] - ay_, c[r, i0] - ax_, c[r, i1] - ay_, p[r, i0] - ax_, p[r, i1] - ay_
        den = bx * cy - cx * by
        ok = den != 0
        dd = np.where(ok, den, 1.0)
        lb = (px * cy - cx * py) / dd
        lc = (bx * py - px * by) / dd
        ok &= (np.abs(lb) <= BARY_MAX) & (np.abs(lc) <= BARY_MAX)
        ua, ub, uc = (UV[i].astype(np.float64) for i in (A[mc], B[mc], Cn[mc]))
        pr = np.floor(ua + lb[:, None] * (ub - ua) + lc[:, None] * (uc - ua) + 0.5).astype(np.int64)
        sel = mc[ok]
        out[sel] = pr[ok]
    return out


def encode_mesh(P, N, UV, T) -> bytes:
    """P (n,3) int units, N (n,3) int8 values or None, UV (n,2) int or None, T (m,3) -> mesh stream set bytes"""
    P, N, UV, T = canon(P, N, UV, T)
    nv = len(P)
    intro, A, B, Cn = context(T, nv)
    flat = T.ravel()
    hwm = np.maximum.accumulate(np.concatenate([[-1], flat[:-1]]))
    code = hwm + 1 - flat
    flags = (FLAG_NRM if N is not None else 0) | (FLAG_UV if UV is not None else 0)
    s = [(1, 3, C.uvarint_encode([nv, len(T), flags])), (2, len(flat), C.uvarint_encode(code))]
    rp = P - pred_pos(P, A, B, Cn)
    s += [(3 + k, nv, C.svarint_encode(rp[:, k])) for k in range(3)]
    if N is not None:
        if np.abs(N).max() > 127:
            raise InstrError("GEOM: normal outside int8")
        rn = N - face_pred(P, T, intro)
        s += [(6 + k, nv, C.svarint_encode(rn[:, k])) for k in range(3)]
    if UV is not None:
        ru = UV - pred_uv(P, UV, A, B, Cn)
        s += [(9 + k, nv, C.svarint_encode(ru[:, k])) for k in range(2)]
    return C.pack_streams(s)


def decode_mesh(buf: bytes):
    """reference decoder (sequential, as the JS one) -> (P, N or None, UV or None, T)"""
    st = C.unpack_streams(buf)
    tags = [t for t, _, _ in st]
    if tags[:5] != [1, 2, 3, 4, 5]:
        raise InstrError("GEOM mesh: unexpected streams")
    nv, nt, flags = (int(v) for v in C.uvarint_decode(st[0][2], 3))
    want = [1, 2, 3, 4, 5] + ([6, 7, 8] if flags & FLAG_NRM else []) + ([9, 10] if flags & FLAG_UV else [])
    if flags & ~3 or tags != want:
        raise InstrError("GEOM mesh: streams do not match the flags")
    code = C.uvarint_decode(st[1][2], 3 * nt).astype(np.int64)
    z = code == 0
    flat = (np.cumsum(z) - z) - code
    if len(flat) and (flat.min() < 0 or int(z.sum()) != nv):
        raise InstrError("GEOM mesh: index codes invalid")
    T = flat.reshape(-1, 3)
    intro, A, B, Cn = context(T, nv)
    rp = np.stack([C.svarint_decode(st[k][2], nv) for k in (2, 3, 4)], axis=1).astype(np.int64)
    P = np.zeros((nv, 3), np.int64)
    for v in range(nv):                      # sequential: each prediction uses decoded vertices only
        if Cn[v] >= 0:
            p = P[A[v]] + P[B[v]] - P[Cn[v]]
        elif A[v] >= 0:
            p = P[A[v]]
        elif v:
            p = P[v - 1]
        else:
            p = 0
        P[v] = p + rp[v]
    N = UV = None
    i = 5
    if flags & FLAG_NRM:
        rn = np.stack([C.svarint_decode(st[k][2], nv) for k in (5, 6, 7)], axis=1).astype(np.int64)
        N = face_pred(P, T, intro) + rn
        i = 8
    if flags & FLAG_UV:
        ru = np.stack([C.svarint_decode(st[k][2], nv) for k in (i, i + 1)], axis=1).astype(np.int64)
        UV = np.zeros((nv, 2), np.int64)
        for v in range(nv):
            UV[v] = pred_uv_one(P, UV, A[v], B[v], Cn[v], v) + ru[v]
    return P, N, UV, T


def pred_uv_one(P, UV, a, b, c, v):
    if c >= 0:
        pr = pred_uv(P[[a, b, c, v]], np.concatenate([UV[[a, b, c]], [[0, 0]]]), np.array([-1, -1, -1, 0]),
                     np.array([-1, -1, -1, 1]), np.array([-1, -1, -1, 2]))[3]
        return pr
    if a >= 0:
        return UV[a]
    return UV[v - 1] if v else np.zeros(2, np.int64)


def encode_tile(meshes: list, q_um=POS_Q_UM, uv_units=UV_UNITS) -> bytes:
    """meshes: [(P, N, UV, T)] in order (the GMAT names give each its material) -> GEOM payload"""
    if not meshes:
        raise InstrError("GEOM: no meshes")
    s = [(1, 3, C.uvarint_encode([len(meshes), q_um, uv_units]))]
    s += [(2 + m, 1, encode_mesh(*x)) for m, x in enumerate(meshes)]
    return C.pack_streams(s)


def decode_tile(buf: bytes) -> tuple:
    st = C.unpack_streams(buf)
    if not st or st[0][0] != 1:
        raise InstrError("GEOM: header stream missing")
    n, q_um, uv_units = (int(v) for v in C.uvarint_decode(st[0][2], 3))
    if [t for t, _, _ in st] != list(range(1, n + 2)) or any(c != 1 for _, c, _ in st[1:]):
        raise InstrError("GEOM: mesh streams do not match the header")
    return q_um, uv_units, [decode_mesh(d) for _, _, d in st[1:]]
