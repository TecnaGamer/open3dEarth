"""INSTR-2 facade-shell layer (BSHL chunk): what the reader-side facade expander needs besides the layout records.

Per building (in the tile's FACD record order) the released wall triangles of every wall segment, in the segment's own
frame, plus the building's rest-wall and steep-roof soups. The segment frame is NOT stored: it is the layout record's
wall plane (n to 1e-7, d to 0.1 mm), and record walls[i] <-> segment i (the generator writes one record wall per
segment, in segment order). Vertex coordinates are integers in quanta of q (header, micrometres; 1 mm default):
  segment vertex  (u, z, w): u along the wall (record u0 subtracted), z height, w off-plane (0 for a planar wall)
  soup vertex     (x, y, z): level-frame millimetre-quanta minus the tile's SW corner
Triangles are welded per segment / per soup in canonical first-use order (mesh.canon: exact duplicates welded,
degenerate triangles dropped). Wall vertices sit on few distinct u per segment and few distinct z per building
(corners, ground, eaves), so u and z are palettes and every vertex is a pair of palette indices (-34 % on Fells,
LOCAL-MEASURED). Streams (all varints): 1 header [nb, q_um, tile_x, tile_y]; 2 per building [nseg, nz,
nv_rest_wall, nt_rest_wall, nv_rest_roof, nt_rest_roof]; 3 per segment [nv, nt, nu]; 4 index codes (high-water mark,
restarting per mesh); 5 u palettes (sorted, zigzag deltas, each segment's first from 0); 6 u index per vertex;
7 z palettes (sorted, zigzag deltas, each building's first from the record's floors z0); 8 z index per vertex;
9 w per vertex (zigzag); 10/11/12 soup dx, dy, dz (zigzag deltas, continuing).
decode(encode(x)) gives every vertex to within q/2 (+ the frame's 1e-7 rounding) of the generator's triangles.
"""
from __future__ import annotations

import numpy as np

from . import codec as C
from . import mesh as M
from .codec import InstrError

TILE = 128.0


def _frame(wall):
    n = np.asarray(wall["plane"]["n"], np.float64)
    d = float(wall["plane"]["d"])
    return n, np.array([-n[1], n[0]]), n * d


def encode(buildings, tile_xy, q_um=1000) -> bytes:
    """buildings: [{"layout": record, "segs": [(k,3,3) float m], "rest_wall": (k,3,3), "rest_roof": (k,3,3)}]"""
    q = q_um / 1e6
    tx, ty = tile_xy
    org = np.array([tx * TILE, ty * TILE, 0.0])
    s2, s3, codes, pu, iu, pz, iz, sw, sx, sy, szz = [], [], [], [], [], [], [], [], [], [], []

    def add_mesh(Pq):
        V, T, _ = M.canon(Pq, np.arange(len(Pq)).reshape(-1, 3))
        flat = T.ravel()
        hwm = np.maximum.accumulate(np.concatenate([[-1], flat[:-1]])) if len(flat) else flat
        codes.append(hwm + 1 - flat)
        return V, len(T)

    for b in buildings:
        walls = b["layout"]["walls"]
        if len(walls) != len(b["segs"]):
            raise InstrError("shell: record walls and segments differ in number")
        Vs = []
        for w, tri in zip(walls, b["segs"]):
            n, r, o = _frame(w)
            P = np.asarray(tri, np.float64).reshape(-1, 3)
            u = (P[:, :2] - o) @ r - float(w["u"][0])
            ww = (P[:, :2] - o) @ n
            V, nt = add_mesh(np.round(np.stack([u, P[:, 2], ww], axis=1) / q).astype(np.int64))
            pal, inv = np.unique(V[:, 0], return_inverse=True)
            s3 += [len(V), nt, len(pal)]
            pu.append(np.diff(np.concatenate([[0], pal])))
            iu.append(inv.ravel())
            sw.append(V[:, 2])
            Vs.append(V)
        zall = np.concatenate([V[:, 1] for V in Vs]) if Vs else np.zeros(0, np.int64)
        zpal, zinv = np.unique(zall, return_inverse=True)
        z0 = int(round(float(b["layout"]["floors"]["z0"]) / q))
        pz.append(np.diff(np.concatenate([[z0], zpal])))
        iz.append(zinv.ravel())
        rest = []
        for key in ("rest_wall", "rest_roof"):
            P = np.asarray(b[key], np.float64).reshape(-1, 3)
            if len(P):
                V, nt = add_mesh(np.round((P - org) / q).astype(np.int64))
            else:
                V, nt = np.zeros((0, 3), np.int64), 0
            rest += [len(V), nt]
            sx.append(V[:, 0]); sy.append(V[:, 1]); szz.append(V[:, 2])
        s2 += [len(walls), len(zpal)] + rest

    def cat(parts):
        return np.concatenate(parts).astype(np.int64) if parts else np.zeros(0, np.int64)

    def dz(parts):
        a = cat(parts)
        return C.svarint_encode(np.diff(np.concatenate([[0], a]))), len(a)
    cd = cat(codes)
    streams = [(1, 4, C.uvarint_encode([len(buildings), q_um, C.zigzag([tx])[0], C.zigzag([ty])[0]])),
               (2, len(s2), C.uvarint_encode(s2)), (3, len(s3), C.uvarint_encode(s3)),
               (4, len(cd), C.uvarint_encode(cd))]
    for tag, parts, signed in ((5, pu, True), (6, iu, False), (7, pz, True), (8, iz, False), (9, sw, True)):
        a = cat(parts)
        streams.append((tag, len(a), C.svarint_encode(a) if signed else C.uvarint_encode(a)))
    for tag, parts in ((10, sx), (11, sy), (12, szz)):
        data, n = dz(parts)
        streams.append((tag, n, data))
    return C.pack_streams(streams)


def decode(buf: bytes, layouts) -> list:
    """-> [{"segs": [(k,3,3)], "rest_wall": (k,3,3), "rest_roof": (k,3,3)}] in metres (level frame)"""
    st = C.unpack_streams(buf, list(range(1, 13)))
    nb, q_um, zx, zy = (int(v) for v in C.uvarint_decode(st[0][2], 4))
    tx, ty = (int(v) for v in C.unzigzag(np.array([zx, zy], np.uint64)))
    if nb != len(layouts):
        raise InstrError("shell: building count differs from the records")
    q = q_um / 1e6
    org = np.array([tx * TILE, ty * TILE, 0.0])
    s2 = C.uvarint_decode(st[1][2], st[1][1]).astype(np.int64)
    s3 = C.uvarint_decode(st[2][2], st[2][1]).astype(np.int64)
    cd = C.uvarint_decode(st[3][2], st[3][1]).astype(np.int64)
    PU = C.svarint_decode(st[4][2], st[4][1])
    IU = C.uvarint_decode(st[5][2], st[5][1]).astype(np.int64)
    PZ = C.svarint_decode(st[6][2], st[6][1])
    IZ = C.uvarint_decode(st[7][2], st[7][1]).astype(np.int64)
    W = C.svarint_decode(st[8][2], st[8][1])
    X = np.cumsum(C.svarint_decode(st[9][2], st[9][1]))
    Y = np.cumsum(C.svarint_decode(st[10][2], st[10][1]))
    ZZ = np.cumsum(C.svarint_decode(st[11][2], st[11][1]))
    if len(s2) != 6 * nb or len(IU) != len(W) or len(IZ) != len(W) or len(Y) != len(X) or len(ZZ) != len(X):
        raise InstrError("shell: table sizes")
    ic = iv = jv = k3 = ju = jz = 0

    def tris(nv, nt, ic):
        c = cd[ic:ic + 3 * nt]
        if len(c) != 3 * nt:
            raise InstrError("shell: index codes truncated")
        z = c == 0
        flat = (np.cumsum(z) - z) - c
        if len(flat) and (flat.min() < 0 or int(z.sum()) != nv):
            raise InstrError("shell: index codes invalid")
        return flat.reshape(-1, 3), ic + 3 * nt
    out = []
    for bi, L in enumerate(layouts):
        nseg, nz, nvw, ntw, nvr, ntr = (int(v) for v in s2[6 * bi:6 * bi + 6])
        walls = L["walls"]
        if nseg != len(walls) or jz + nz > len(PZ):
            raise InstrError("shell: segment count differs from the record")
        zpal = (np.cumsum(PZ[jz:jz + nz]) + int(round(float(L["floors"]["z0"]) / q))) * q
        jz += nz
        segs = []
        for w in walls:
            if k3 + 3 > len(s3):
                raise InstrError("shell: segment table truncated")
            nv, nt, nu = (int(v) for v in s3[k3:k3 + 3])
            k3 += 3
            T, ic = tris(nv, nt, ic)
            if ju + nu > len(PU) or iv + nv > len(IU):
                raise InstrError("shell: palette truncated")
            upal = np.cumsum(PU[ju:ju + nu]) * q + float(w["u"][0])
            ju += nu
            ui, zi = IU[iv:iv + nv], IZ[iv:iv + nv]
            if (len(ui) and ui.max() >= nu) or (len(zi) and zi.max() >= nz):
                raise InstrError("shell: palette index out of range")
            n, r, o = _frame(w)
            u, zz, ww = upal[ui], zpal[zi], W[iv:iv + nv] * q
            iv += nv
            xy = o + u[:, None] * r + ww[:, None] * n
            segs.append(np.column_stack([xy, zz])[T])
        rest = []
        for nv, nt in ((nvw, ntw), (nvr, ntr)):
            T, ic = tris(nv, nt, ic)
            V = np.column_stack([X[jv:jv + nv], Y[jv:jv + nv], ZZ[jv:jv + nv]]) * q + org
            jv += nv
            rest.append(V[T] if nt else np.zeros((0, 3, 3)))
        out.append({"segs": segs, "rest_wall": rest[0], "rest_roof": rest[1]})
    if ic != len(cd) or iv != len(IU) or jv != len(X) or k3 != len(s3) or ju != len(PU) or jz != len(PZ):
        raise InstrError("shell: streams not fully consumed")
    return out
