"""Lossless columnar codec for JSON-shaped records (INSTR-1 DESIGN.md 3.3), e.g. facade layout records.

decode(encode(x)) == x exactly, including int/float type, key order and every float bit (a float is stored as an
integer n and a decimal count d with n / 10**d == x; IEEE division is correctly rounded in Python and JS, so the
reader gets the same double on every platform). Floats with no short decimal form (none in the measured inputs)
escape to a raw float64 stream.

Layout: the document is walked in order; a token stream says what comes next; dict shapes (key tuples) and strings
are interned; numbers and string ids go to one column per path (list items share a path), numbers delta-coded per
column; every dict is registered per path and a repeated dict becomes a back-reference (frames, sills, lintels).
"""
from __future__ import annotations

import json
import math
import struct

import numpy as np

from . import codec as C
from .codec import InstrError

T_NULL, T_FALSE, T_TRUE, T_INT, T_FRAW, T_STR, T_LIST, T_REF, T_DICT, T_DEC = range(10)   # T_DEC + d, d in 0..15
MAX_D = 15


def _decimals(x: float):
    if x == 0 and math.copysign(1.0, x) < 0:
        return None
    for d in range(MAX_D + 1):
        n = round(x * 10 ** d)
        if abs(n) < (1 << 52) and n / 10 ** d == x:
            return d, n
    return None


class _Enc:
    def __init__(self):
        self.tok, self.lens, self.shp, self.refs, self.fraw = [], [], [], [], []
        self.shapes, self.strings, self.cols, self.seen = {}, {}, {}, {}

    def col(self, path, kind):
        k = (path, kind)
        if k not in self.cols:
            self.cols[k] = []
        return self.cols[k]

    def sid(self, s):
        if s not in self.strings:
            self.strings[s] = len(self.strings)
        return self.strings[s]

    def walk(self, v, path):
        if v is None:
            self.tok.append(T_NULL)
        elif v is True or v is False:
            self.tok.append(T_TRUE if v else T_FALSE)
        elif isinstance(v, int):
            self.tok.append(T_INT)
            self.col(path, "n").append(v)
        elif isinstance(v, float):
            dn = _decimals(v)
            if dn is None:
                self.tok.append(T_FRAW)
                self.fraw.append(v)
            else:
                self.tok.append(T_DEC + dn[0])
                self.col(path, "n").append(dn[1])
        elif isinstance(v, str):
            self.tok.append(T_STR)
            self.col(path, "s").append(self.sid(v))
        elif isinstance(v, list):
            self.tok.append(T_LIST)
            self.lens.append(len(v))
            p = path + ("*",)
            for x in v:
                self.walk(x, p)
        elif isinstance(v, dict):
            key = json.dumps(v, separators=(",", ":"))
            seen = self.seen.setdefault(path, {})
            if key in seen:
                self.tok.append(T_REF)
                self.refs.append(seen[key])
                return
            seen[key] = len(seen)
            ks = tuple(v)
            if any(not isinstance(k, str) for k in ks):
                raise InstrError("non-string key")
            if ks not in self.shapes:
                self.shapes[ks] = len(self.shapes)
            self.tok.append(T_DICT)
            self.shp.append(self.shapes[ks])
            for k in ks:
                self.walk(v[k], path + (k,))
        else:
            raise InstrError(f"unsupported value type {type(v).__name__}")


def _prepare(obj, e: _Enc):
    """Keys must be interned before values so shape tables can name them: pre-walk keys in document order."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            e.sid(k)
            _prepare(v, e)
    elif isinstance(obj, list):
        for v in obj:
            _prepare(v, e)


def encode_records(obj) -> bytes:
    e = _Enc()
    _prepare(obj, e)
    e.walk(obj, ())
    strs = sorted(e.strings, key=e.strings.get)
    sb = [s.encode("utf-8") for s in strs]
    shapes = sorted(e.shapes, key=e.shapes.get)
    shape_flat = []
    for ks in shapes:
        shape_flat += [len(ks)] + [e.strings[k] for k in ks]
    streams = [(1, len(e.tok), C.uvarint_encode(e.tok)), (2, len(e.lens), C.uvarint_encode(e.lens)),
               (3, len(e.shp), C.uvarint_encode(e.shp)), (4, len(e.refs), C.uvarint_encode(e.refs)),
               (5, len(shape_flat), C.uvarint_encode(shape_flat)),
               (6, len(sb), C.uvarint_encode([len(b) for b in sb]) + b"".join(sb)),
               (7, len(e.fraw), struct.pack(f"<{len(e.fraw)}d", *e.fraw))]
    for (path, kind), vals in e.cols.items():
        a = np.asarray(vals, np.int64)
        data = C.svarint_encode(np.diff(np.concatenate([[0], a]))) if kind == "n" else C.uvarint_encode(a)
        streams.append((8 if kind == "n" else 9, len(vals), data))
    return C.pack_streams(streams)


def decode_records(buf: bytes):
    st = C.unpack_streams(buf)
    if len(st) < 7 or [t for t, _, _ in st[:7]] != [1, 2, 3, 4, 5, 6, 7]:
        raise InstrError("records: unexpected streams")
    tok = C.uvarint_decode(st[0][2], st[0][1]).tolist()
    lens = C.uvarint_decode(st[1][2], st[1][1]).tolist()
    shp = C.uvarint_decode(st[2][2], st[2][1]).tolist()
    refs = C.uvarint_decode(st[3][2], st[3][1]).tolist()
    sflat = C.uvarint_decode(st[4][2], st[4][1]).tolist()
    ns = st[5][1]
    sl_bytes = st[5][2]
    # string table: ns varint lengths then the bytes
    i, sl = 0, []
    for _ in range(ns):
        v, i = C.read_uvarint(sl_bytes, i)
        sl.append(v)
    strs, j = [], i
    for n in sl:
        if j + n > len(sl_bytes):
            raise InstrError("records: string table truncated")
        strs.append(sl_bytes[j:j + n].decode("utf-8"))
        j += n
    if j != len(sl_bytes):
        raise InstrError("records: string table trailing bytes")
    if len(st[6][2]) != 8 * st[6][1]:
        raise InstrError("records: raw float stream length")
    fraw = list(struct.unpack(f"<{st[6][1]}d", st[6][2]))
    shapes, k = [], 0
    while k < len(sflat):
        n = sflat[k]
        if k + 1 + n > len(sflat) or any(x >= len(strs) for x in sflat[k + 1:k + 1 + n]):
            raise InstrError("records: shape table invalid")
        shapes.append(tuple(strs[x] for x in sflat[k + 1:k + 1 + n]))
        k += 1 + n
    cols_raw = st[7:]
    if any(t not in (8, 9) for t, _, _ in cols_raw):
        raise InstrError("records: unexpected column stream")
    cols_dec = []
    for t, c, data in cols_raw:
        a = C.uvarint_decode(data, c)
        cols_dec.append((t, (np.cumsum(C.unzigzag(a)) if t == 8 else a.astype(np.int64)).tolist()))
    colmap, cpos = {}, []
    it = {"t": 0, "l": 0, "s": 0, "r": 0, "f": 0}
    seen = {}

    def column(path, kind):
        key = (path, kind)
        if key not in colmap:
            ci = len(colmap)
            if ci >= len(cols_dec) or cols_dec[ci][0] != (8 if kind == "n" else 9):
                raise InstrError("records: column table does not match the structure")
            colmap[key] = ci
            cpos.append(0)
        ci = colmap[key]
        vals = cols_dec[ci][1]
        if cpos[ci] >= len(vals):
            raise InstrError("records: column exhausted")
        v = vals[cpos[ci]]
        cpos[ci] += 1
        return v

    def nxt(name, seq):
        if it[name] >= len(seq):
            raise InstrError("records: stream exhausted")
        v = seq[it[name]]
        it[name] += 1
        return v

    def walk(path, depth=0):
        if depth > 64:
            raise InstrError("records: nesting too deep")
        t = nxt("t", tok)
        if t == T_NULL:
            return None
        if t == T_FALSE:
            return False
        if t == T_TRUE:
            return True
        if t == T_INT:
            return int(column(path, "n"))
        if t == T_FRAW:
            return nxt("f", fraw)
        if t == T_STR:
            s = column(path, "s")
            if s >= len(strs):
                raise InstrError("records: string id out of range")
            return strs[s]
        if t == T_LIST:
            n = nxt("l", lens)
            p = path + ("*",)
            return [walk(p, depth + 1) for _ in range(n)]
        if t == T_REF:
            r = nxt("r", refs)
            lst = seen.get(path, [])
            if r >= len(lst):
                raise InstrError("records: back-reference out of range")
            return lst[r]
        if t == T_DICT:
            si = nxt("s", shp)
            if si >= len(shapes):
                raise InstrError("records: shape id out of range")
            lst = seen.setdefault(path, [])
            slot = len(lst)
            lst.append(None)
            d = {}
            for k in shapes[si]:
                d[k] = walk(path + (k,), depth + 1)
            lst[slot] = d
            return d
        if T_DEC <= t <= T_DEC + MAX_D:
            return column(path, "n") / 10 ** (t - T_DEC)
        raise InstrError(f"records: unknown token {t}")

    out = walk(())
    if it["t"] != len(tok) or it["l"] != len(lens) or it["s"] != len(shp) or it["r"] != len(refs) \
            or it["f"] != len(fraw) or len(colmap) != len(cols_dec) \
            or any(cpos[i] != len(cols_dec[i][1]) for i in range(len(cpos))):
        raise InstrError("records: streams not fully consumed")
    return out
