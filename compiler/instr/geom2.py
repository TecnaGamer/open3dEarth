"""INSTR-5 GEO2 codec: GEOM v2, compact predictive integer-only tile geometry. Byte-exact specification:
research/places/instr5/FORMAT_V2.md; measurements: research/places/instr5/DESIGN_NOTES.md.

Same content as GEOM v1 (compiler/instr/geom.py): the generator's triangles in the generator's order (corner order kept),
output vertices = exact weld of (position, normal, uv) integer tuples in first-use order, positions in integer quanta from
the tile origin, int8 normals, uv in integer units: the reader builds byte-identical GPU arrays. What changes (INSTR-4
finding: per-corner normals stop the tuple weld, so v1 predicted on triangle soups):
  * index codes with a 32-entry most-recently-used vertex list (0 new, 1..32 MRU slot, 33 + distance below the high-water
    mark otherwise);
  * POSITION TOPOLOGY: positions welded on their own; each output vertex carries a position reference code (0 new, else
    count_so_far - id);
  * TRAVERSAL ORDER for every attribute: a breadth-first walk over the position mesh (triangles adjacent through shared
    position edges, seeds in triangle order). A triangle reached across edge (a, b) from triangle s has at most one
    unknown position, predicted by the parallelogram a + b - c (c = s's third corner); a new output vertex takes the uv of
    s's corner at the same position, else the barycentric extrapolation over s, and its normal from the same-position
    corner of s when the two differ in uv (a seam of a smooth surface), else the face normal of its own triangle;
  * streams grouped per tile (all meshes' index codes together, all x residuals together, ...) for the entropy stage.
Decoding is linear: index codes, position references, the walk (from connectivity only), positions, then uv + normals.
"""
from __future__ import annotations

import math

import numpy as np

from . import codec as C
from .codec import InstrError
from .geom import BARY_MAX, FLAG_NRM, FLAG_UV, POS_Q_UM, UV_UNITS, canon

VERSION = 2
MRU = 32
NONE = -1
MAX_MESHES = 65536
MAX_VERTICES = 1 << 20
MAX_CORNERS = 3 << 20
MAX_POSITION = 1 << 51
MAX_WORK_PER_TRIANGLE = 768


# ---- connectivity ---------------------------------------------------------------------------------------------------
def weld_positions(P):
    """output-vertex positions (first-use order) -> (position table, position id per output vertex)"""
    P = np.asarray(P, np.int64).reshape(-1, 3)
    uq, inv = np.unique(P, axis=0, return_inverse=True)
    inv = inv.ravel()
    _, first = np.unique(inv, return_index=True)
    order = inv[np.sort(first)]
    remap = np.full(len(uq), -1, np.int64)
    remap[order] = np.arange(len(order))
    return uq[order], remap[inv]


def ref_codes(pid):
    """position reference code per output vertex: 0 = new position (the next id), else count_so_far - id"""
    cnt = np.maximum.accumulate(np.concatenate([[-1], pid[:-1]])) + 1
    code = cnt - pid
    code[pid == cnt] = 0
    return code


def index_codes(flat) -> list:
    """corner ids (first-use order) -> MRU codes"""
    out, mru, h = [], [], -1
    for v in flat:
        if v == h + 1:
            out.append(0)
            h = v
        elif v in mru:
            out.append(1 + mru.index(v))
            mru.remove(v)
        else:
            out.append(MRU + 1 + h - v)
        mru.insert(0, v)
        if len(mru) > MRU:
            mru.pop()
    return out


def index_decode(code, nv) -> list:
    out, mru, h = [], [], -1
    for c in code:
        if c == 0:
            h += 1
            v = h
        elif c <= MRU:
            if c > len(mru):
                raise InstrError("GEO2: index code outside the recent-vertex list")
            v = mru.pop(c - 1)
        else:
            v = h - (c - MRU - 1)
            if v < 0:
                raise InstrError("GEO2: index code below the first vertex")
            if v in mru:
                mru.remove(v)
        mru.insert(0, v)
        if len(mru) > MRU:
            mru.pop()
        out.append(v)
    if h + 1 != nv:
        raise InstrError("GEO2: index codes do not introduce every vertex")
    return out


def walk(Tp: list) -> list:
    """breadth-first walk over the position mesh -> [(t, s, ea, eb)]: triangle t reached from s across positions (ea, eb);
    s = -1 for a seed (the lowest unvisited triangle)"""
    edges = {}
    for t, (a, b, c) in enumerate(Tp):
        for p, q in ((a, b), (b, c), (c, a)):
            if p != q:
                edges.setdefault((p, q) if p < q else (q, p), []).append(t)
    vis = bytearray(len(Tp))
    out = []
    for seed in range(len(Tp)):
        if vis[seed]:
            continue
        vis[seed] = 1
        qu = [(seed, NONE, NONE, NONE)]
        i = 0
        while i < len(qu):
            t, s, ea, eb = qu[i]
            i += 1
            out.append((t, s, ea, eb))
            tr = Tp[t]
            for k in range(3):
                p, q = tr[k], tr[(k + 1) % 3]
                if p == q:
                    continue
                for s2 in edges[(p, q) if p < q else (q, p)]:
                    if not vis[s2]:
                        vis[s2] = 1
                        qu.append((s2, t, p, q))
    return out


# ---- predictions (shared by the writer and the reference decoder) ------------------------------------------------------
def pos_pred(Tp, Ppl, known, last, t, s, ea, eb):
    if s >= 0:
        for x in Tp[s]:
            if x != ea and x != eb:
                return [Ppl[ea][i] + Ppl[eb][i] - Ppl[x][i] for i in range(3)]
        return Ppl[ea]
    for x in Tp[t]:
        if known[x]:
            return Ppl[x]
    return last if last is not None else [0, 0, 0]


def uv_bary(pa, pb, pc, pv, ua, ub, uc):
    """v1's barycentric extrapolation (geom.pred_uv; float64, fixed operation order) -> int pair or None"""
    e1 = [pb[i] - pa[i] for i in range(3)]
    e2 = [pc[i] - pa[i] for i in range(3)]
    an = [abs(e1[1] * e2[2] - e1[2] * e2[1]), abs(e1[2] * e2[0] - e1[0] * e2[2]), abs(e1[0] * e2[1] - e1[1] * e2[0])]
    ax = 0 if an[0] >= an[1] and an[0] >= an[2] else (1 if an[1] >= an[2] else 2)
    i0 = 1 if ax == 0 else 0
    i1 = 1 if ax == 2 else 2
    bx, by = float(pb[i0] - pa[i0]), float(pb[i1] - pa[i1])
    cx, cy = float(pc[i0] - pa[i0]), float(pc[i1] - pa[i1])
    px, py = float(pv[i0] - pa[i0]), float(pv[i1] - pa[i1])
    den = bx * cy - cx * by
    if den == 0:
        return None
    lb = (px * cy - cx * py) / den
    lc = (bx * py - px * by) / den
    if not (abs(lb) <= BARY_MAX and abs(lc) <= BARY_MAX):
        return None
    return [math.floor(ua[k] + lb * (ub[k] - ua[k]) + lc * (uc[k] - ua[k]) + 0.5) for k in range(2)]


def face_n8(pa, pb, pc):
    """int8 face normal prediction (geom.face_pred operation order)"""
    e1 = [float(pb[i] - pa[i]) for i in range(3)]
    e2 = [float(pc[i] - pa[i]) for i in range(3)]
    c = [e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0]]
    ln = math.sqrt(c[0] * c[0] + c[1] * c[1] + c[2] * c[2])
    if not ln > 0:
        return [0, 0, 0]
    return [math.floor(127.0 * (x / ln) + 0.5) for x in c]


def attr_pred(Tl, Tpl, Pl, Ul, Nl, kv, lastv, t, s, k, w):
    """(uv prediction, same-position corner of s or None) for output vertex w at corner k of triangle t"""
    q = Tpl[t][k]
    sw = None
    if s >= 0:
        for j in range(3):
            if Tpl[s][j] == q:
                sw = Tl[s][j]
                break
    pu = None
    if Ul is not None:
        if sw is not None:
            pu = Ul[sw]
        elif s >= 0:
            so = Tl[s]
            pu = uv_bary(Pl[so[0]], Pl[so[1]], Pl[so[2]], Pl[w], Ul[so[0]], Ul[so[1]], Ul[so[2]])
            if pu is None:
                pu = Ul[so[0]]
        else:
            pu = None
            for x in Tl[t]:
                if kv[x]:
                    pu = Ul[x]
                    break
            if pu is None:
                pu = Ul[lastv] if lastv >= 0 else [0, 0]
    return pu, sw


def nrm_pred(Tl, Pl, Ul, Nl, t, sw, w):
    if sw is not None and Ul is not None and Ul[sw] != Ul[w]:
        return Nl[sw]
    a, b, c = Tl[t]
    return face_n8(Pl[a], Pl[b], Pl[c])


# ---- mesh ------------------------------------------------------------------------------------------------------------
def _mesh_streams(P, N, UV, T, *, vertices_left):
    """canonical mesh -> (header, index codes, ref codes, pos residuals, uv residuals | None, normal residuals | None)"""
    P, N, UV, T = canon(P, N, UV, T)
    if len(P) > vertices_left:
        raise InstrError("GEO2: vertex budget exceeded")
    if P.min() < -MAX_POSITION or P.max() > MAX_POSITION:
        raise InstrError("GEO2: position outside ±2^51")
    if UV is not None and (UV.min() < -C.MAX_SAFE or UV.max() > C.MAX_SAFE):
        raise InstrError("GEO2: unsafe UV")
    if N is not None and (N.min() < -127 or N.max() > 127):
        raise InstrError("GEO2: normal outside int8")
    Pp, pid = weld_positions(P)
    # geo2.rs scans all incident corners of a for each directed edge (a,b), a != b.
    tp = pid[T]
    valence = np.bincount(tp.ravel())
    work = valence[tp[tp != np.roll(tp, -1, axis=1)]].sum(dtype=np.int64)
    if work > MAX_WORK_PER_TRIANGLE * len(T):
        raise InstrError("GEO2: incidence work budget exceeded")
    Tl, Tpl, Pl, Ppl = T.tolist(), tp.tolist(), P.tolist(), Pp.tolist()
    Ul = UV.tolist() if UV is not None else None
    Nl = N.tolist() if N is not None else None
    # With spans <= 2^26 the cross products used to choose the UV projection
    # axis are exact through subtraction. For larger spans compare the reader's
    # binary64 choice before emitting the original integer-based residual.
    reader_pl = P.astype(float).tolist() if UV is not None and np.ptp(P, axis=0).max() > 1 << 26 else None
    vis = walk(Tpl)
    known, rp, last = bytearray(len(Ppl)), [], None
    for t, s, ea, eb in vis:
        for q in Tpl[t]:
            if known[q]:
                continue
            pr = pos_pred(Tpl, Ppl, known, last, t, s, ea, eb)
            rp.append([Ppl[q][i] - pr[i] for i in range(3)])
            known[q] = 1
            last = Ppl[q]
    ru, rn = [], []
    if Ul is not None or Nl is not None:
        kv, lastv = bytearray(len(Pl)), NONE
        for t, s, ea, eb in vis:
            for k in range(3):
                w = Tl[t][k]
                if kv[w]:
                    continue
                pu, sw = attr_pred(Tl, Tpl, Pl, Ul, Nl, kv, lastv, t, s, k, w)
                if Ul is not None:
                    if reader_pl is not None and s >= 0 and sw is None:
                        reader_pu, _ = attr_pred(Tl, Tpl, reader_pl, Ul, Nl, kv, lastv, t, s, k, w)
                        if reader_pu != pu:
                            raise InstrError("GEO2: inexact UV projection")
                    residual = [Ul[w][0] - pu[0], Ul[w][1] - pu[1]]
                    if max(map(abs, residual)) > C.MAX_SAFE // 2:
                        raise InstrError("GEO2: UV residual outside signed range")
                    ru.append(residual)
                if Nl is not None:
                    pn = nrm_pred(Tl, Pl, Ul, Nl, t, sw, w)
                    rn.append([Nl[w][i] - pn[i] for i in range(3)])
                kv[w] = 1
                lastv = w
    flags = (FLAG_NRM if N is not None else 0) | (FLAG_UV if UV is not None else 0)
    return ([len(Pl), len(Tl), flags, len(Ppl)], index_codes(T.ravel().tolist()), ref_codes(pid).tolist(), rp,
            ru if Ul is not None else None, rn if Nl is not None else None)


def encode_tile(meshes: list, q_um=POS_Q_UM, uv_units=UV_UNITS) -> bytes:
    """meshes: [(P int quanta, N int8 values | None, UV int units | None, T)] in order -> GEO2 payload"""
    if not meshes:
        raise InstrError("GEO2: no meshes")
    if len(meshes) > MAX_MESHES or sum(np.size(m[3]) for m in meshes) > MAX_CORNERS:
        raise InstrError("GEO2: mesh or corner budget exceeded")
    if not (1 <= q_um <= C.MAX_SAFE and 1 <= uv_units <= C.MAX_SAFE):
        raise InstrError("GEO2: invalid position or UV units")
    hd, ic, rc, rp, ru, rn = [], [], [], [], [], []
    for m in meshes:
        h, i, r, p, u, n = _mesh_streams(*m, vertices_left=MAX_VERTICES - len(rc))
        hd += h
        ic += i
        rc += r
        rp += p
        ru += u or []
        rn += n or []
    rp = np.asarray(rp, np.int64).reshape(-1, 3)
    ru = np.asarray(ru, np.int64).reshape(-1, 2)
    rn = np.asarray(rn, np.int64).reshape(-1, 3)
    s = [(1, 4, C.uvarint_encode([VERSION, len(meshes), q_um, uv_units])), (2, len(hd), C.uvarint_encode(hd)),
         (3, len(ic), C.uvarint_encode(ic)), (4, len(rc), C.uvarint_encode(rc))]
    s += [(5 + k, len(rp), C.svarint_encode(rp[:, k])) for k in range(3)]
    s += [(8 + k, len(ru), C.svarint_encode(ru[:, k])) for k in range(2)]
    s += [(10 + k, len(rn), C.svarint_encode(rn[:, k])) for k in range(3)]
    return C.pack_streams(s)


def decode_tile(buf: bytes) -> tuple:
    """reference decoder (FORMAT_V2.md 3.2) -> (q_um, uv_units, [(P, N | None, UV | None, T)])"""
    st = C.unpack_streams(buf)
    if [t for t, _, _ in st] != list(range(1, 13)):
        raise InstrError("GEO2: unexpected streams")
    ver, n, q_um, uv_units = (int(v) for v in C.uvarint_decode(st[0][2], 4))
    if ver != VERSION:
        raise InstrError(f"GEO2: unknown version {ver}")
    if st[0][1] != 4 or st[1][1] != 4 * n or n < 1 or q_um < 1 or uv_units < 1:
        raise InstrError("GEO2: header")
    hd = C.uvarint_decode(st[1][2], 4 * n).astype(np.int64).reshape(-1, 4)
    nv_t, nt_t = int(hd[:, 0].sum()), int(hd[:, 1].sum())
    npos_t = int(hd[:, 3].sum())
    nuv = int(hd[hd[:, 2] & FLAG_UV > 0, 0].sum())
    nnr = int(hd[hd[:, 2] & FLAG_NRM > 0, 0].sum())
    want = [4, 4 * n, 3 * nt_t, nv_t, npos_t, npos_t, npos_t, nuv, nuv, nnr, nnr, nnr]
    if [c for _, c, _ in st] != want or (hd[:, 2] & ~3).any() or (hd[:, 1] < 1).any() or (hd[:, 3] > hd[:, 0]).any():
        raise InstrError("GEO2: stream counts do not match the mesh headers")
    ic = C.uvarint_decode(st[2][2], 3 * nt_t).tolist()
    rc = C.uvarint_decode(st[3][2], nv_t).tolist()
    rp = np.stack([C.svarint_decode(st[4 + k][2], npos_t) for k in range(3)], 1).tolist()
    ru = np.stack([C.svarint_decode(st[7 + k][2], nuv) for k in range(2)], 1).tolist() if nuv else []
    rn = np.stack([C.svarint_decode(st[9 + k][2], nnr) for k in range(3)], 1).tolist() if nnr else []
    oi = orc = op = ou = on = 0
    out = []
    for nv, nt, flags, npos in hd.tolist():
        flat = index_decode(ic[oi:oi + 3 * nt], nv)
        oi += 3 * nt
        Tl = [flat[3 * j:3 * j + 3] for j in range(nt)]
        pid, cnt = [], 0
        for c in rc[orc:orc + nv]:
            if c == 0:
                pid.append(cnt)
                cnt += 1
            elif c <= cnt:
                pid.append(cnt - c)
            else:
                raise InstrError("GEO2: position reference outside the positions so far")
        orc += nv
        if cnt != npos:
            raise InstrError("GEO2: position count")
        Tpl = [[pid[a], pid[b], pid[c]] for a, b, c in Tl]
        vis = walk(Tpl)
        Ppl, known, last = [None] * npos, bytearray(npos), None
        for t, s, ea, eb in vis:
            for q in Tpl[t]:
                if known[q]:
                    continue
                pr = pos_pred(Tpl, Ppl, known, last, t, s, ea, eb)
                r = rp[op]
                op += 1
                Ppl[q] = [pr[0] + r[0], pr[1] + r[1], pr[2] + r[2]]
                known[q] = 1
                last = Ppl[q]
        Pl = [Ppl[x] for x in pid]
        Ul = [None] * nv if flags & FLAG_UV else None
        Nl = [None] * nv if flags & FLAG_NRM else None
        if Ul is not None or Nl is not None:
            kv, lastv = bytearray(nv), NONE
            for t, s, ea, eb in vis:
                for k in range(3):
                    w = Tl[t][k]
                    if kv[w]:
                        continue
                    pu, sw = attr_pred(Tl, Tpl, Pl, Ul, Nl, kv, lastv, t, s, k, w)
                    if Ul is not None:
                        r = ru[ou]
                        ou += 1
                        Ul[w] = [pu[0] + r[0], pu[1] + r[1]]
                    if Nl is not None:
                        pn = nrm_pred(Tl, Pl, Ul, Nl, t, sw, w)
                        r = rn[on]
                        on += 1
                        Nl[w] = [pn[i] + r[i] for i in range(3)]
                        if max(abs(x) for x in Nl[w]) > 127:
                            raise InstrError("GEO2: normal outside int8")
                    kv[w] = 1
                    lastv = w
        out.append((np.asarray(Pl, np.int64).reshape(-1, 3), None if Nl is None else np.asarray(Nl, np.int64).reshape(-1, 3),
                    None if Ul is None else np.asarray(Ul, np.int64).reshape(-1, 2), np.asarray(Tl, np.int64).reshape(-1, 3)))
    return q_um, uv_units, out
