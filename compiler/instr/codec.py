"""Primitive codecs: LEB128 unsigned varints (vectorised), zigzag, stream sets, entropy stage.

Rules (INSTR-1 DESIGN.md section 4):
- Every varint is canonical (no overlong form, so encode(decode(b)) == b) and < 2^53 (exact in a JS Number).
- A stream set is: uvarint n, then n x (uvarint tag, uvarint count, uvarint nbytes), then the stream bytes in order.
  Decoders check tags, counts and lengths exactly; trailing bytes are an error.
- Entropy codecs: 0 raw, 1 deflate-raw (zlib wbits -15; browser DecompressionStream "deflate-raw"), 2 zstd
  (stdlib compression.zstd, optional dictionary). Brotli (3) is measured from node only (no Python brotli here).
"""
from __future__ import annotations

import zlib

import numpy as np

MAX_SAFE = (1 << 53) - 1
RAW, DEFLATE, ZSTD, BROTLI = 0, 1, 2, 3


class InstrError(ValueError):
    """Any malformed, truncated, unknown-version or inconsistent instruction stream. Fail closed."""


# ---- varints ------------------------------------------------------------------------------------------------------
def zigzag(v) -> np.ndarray:
    v = np.asarray(v, np.int64)
    if len(v) and (v.max() > MAX_SAFE // 2 or v.min() < -(MAX_SAFE // 2)):
        raise InstrError("signed value outside the JS-safe range")
    return ((v << 1) ^ (v >> 63)).astype(np.uint64)


def unzigzag(z) -> np.ndarray:
    z = np.asarray(z, np.uint64)
    return ((z >> np.uint64(1)).astype(np.int64)) ^ (-(z & np.uint64(1)).astype(np.int64))


def uvarint_encode(v) -> bytes:
    v = np.asarray(v, np.uint64).ravel()
    if not len(v):
        return b""
    if int(v.max()) > MAX_SAFE:
        raise InstrError("varint value >= 2^53")
    nb = np.ones(len(v), np.int64)
    t = v >> np.uint64(7)
    while t.any():
        nb += t > 0
        t = t >> np.uint64(7)
    starts = np.concatenate([[0], np.cumsum(nb)[:-1]])
    out = np.empty(int(nb.sum()), np.uint8)
    for k in range(int(nb.max())):
        m = nb > k
        byte = ((v[m] >> np.uint64(7 * k)) & np.uint64(0x7F)).astype(np.uint8)
        out[starts[m] + k] = byte | ((nb[m] > k + 1).astype(np.uint8) << 7)
    return out.tobytes()


def uvarint_decode(buf, count: int | None = None) -> np.ndarray:
    b = np.frombuffer(bytes(buf), np.uint8)
    if not len(b):
        if count:
            raise InstrError("varint stream truncated")
        return np.zeros(0, np.uint64)
    ends = np.flatnonzero(b < 0x80)
    if not len(ends) or ends[-1] != len(b) - 1:
        raise InstrError("varint stream truncated")
    starts = np.concatenate([[0], ends[:-1] + 1])
    lens = ends - starts + 1
    if lens.max() > 8:                         # 8 x 7 = 56 bits >= 53
        raise InstrError("varint too long")
    if np.any((lens > 1) & (b[ends] == 0)):
        raise InstrError("non-canonical (overlong) varint")
    pos = np.arange(len(b)) - np.repeat(starts, lens)
    vals = (b & 0x7F).astype(np.uint64) << (7 * pos).astype(np.uint64)
    out = np.add.reduceat(vals, starts)
    if int(out.max()) > MAX_SAFE:
        raise InstrError("varint value >= 2^53")
    if count is not None and len(out) != count:
        raise InstrError(f"varint count {len(out)} != {count}")
    return out


def svarint_encode(v) -> bytes:
    return uvarint_encode(zigzag(v))


def svarint_decode(buf, count=None) -> np.ndarray:
    return unzigzag(uvarint_decode(buf, count))


def read_uvarint(buf: bytes, i: int) -> tuple:
    """Scalar reader for headers -> (value, next index)."""
    v, shift = 0, 0
    while True:
        if i >= len(buf):
            raise InstrError("truncated varint")
        c = buf[i]
        i += 1
        v |= (c & 0x7F) << shift
        if c < 0x80:
            if shift and c == 0:
                raise InstrError("non-canonical varint")
            break
        shift += 7
        if shift > 49:
            raise InstrError("varint too long")
    if v > MAX_SAFE:
        raise InstrError("varint value >= 2^53")
    return v, i


# ---- stream sets --------------------------------------------------------------------------------------------------
def pack_streams(streams: list) -> bytes:
    """streams: [(tag:int, count:int, data:bytes)] -> bytes"""
    head = [len(streams)]
    for tag, count, data in streams:
        head += [tag, count, len(data)]
    return uvarint_encode(np.asarray(head, np.uint64)) + b"".join(d for _, _, d in streams)


def unpack_streams(buf: bytes, tags: list | None = None) -> list:
    """-> [(tag, count, data)]; exact length; optional exact tag list."""
    n, i = read_uvarint(buf, 0)
    if n > 1 << 20:
        raise InstrError("too many streams")
    meta = []
    for _ in range(n):
        t, i = read_uvarint(buf, i)
        c, i = read_uvarint(buf, i)
        ln, i = read_uvarint(buf, i)
        meta.append((t, c, ln))
    out = []
    for t, c, ln in meta:
        if i + ln > len(buf):
            raise InstrError("stream truncated")
        out.append((t, c, buf[i:i + ln]))
        i += ln
    if i != len(buf):
        raise InstrError("trailing bytes after streams")
    if tags is not None and [t for t, _, _ in out] != list(tags):
        raise InstrError(f"unexpected stream tags {[t for t, _, _ in out]} != {list(tags)}")
    return out


# ---- entropy stage ------------------------------------------------------------------------------------------------
def _zstd():
    from compression import zstd
    return zstd


def compress(raw: bytes, codec: int, level: int = 19, zdict=None) -> bytes:
    if codec == RAW:
        return raw
    if codec == DEFLATE:
        c = zlib.compressobj(min(level, 9), zlib.DEFLATED, -15, 9)
        return c.compress(raw) + c.flush()
    if codec == ZSTD:
        z = _zstd()
        opts = {z.CompressionParameter.checksum_flag: 0, z.CompressionParameter.content_size_flag: 1,
                z.CompressionParameter.dict_id_flag: 0}
        return z.compress(raw, level=None, options={z.CompressionParameter.compression_level: level, **opts},
                          zstd_dict=zdict)
    raise InstrError(f"codec {codec} not writable here")


def decompress(data: bytes, codec: int, raw_len: int, zdict=None) -> bytes:
    try:
        if codec == RAW:
            out = bytes(data)
        elif codec == DEFLATE:
            d = zlib.decompressobj(-15)
            out = d.decompress(data, raw_len + 1)
            if not d.eof or d.unused_data:
                raise InstrError("deflate stream not terminated exactly")
        elif codec == ZSTD:
            out = _zstd().decompress(data, zstd_dict=zdict)
        else:
            raise InstrError(f"unknown codec {codec}")
    except InstrError:
        raise
    except Exception as e:                     # zlib.error, ZstdError: corrupted input
        raise InstrError(f"entropy decode failed: {type(e).__name__}") from None
    if len(out) != raw_len:
        raise InstrError(f"decoded length {len(out)} != {raw_len}")
    return out
