"""O3I container v0.1 (INSTR-1 DESIGN.md section 4). Little-endian, 8-byte aligned, integers only.

Header (64 bytes):
  0  8  magic  89 'O3I' 0D 0A 1A 0A   (PNG-style: catches text-mode and 7-bit mangling)
  8  2  major (u16)      a reader refuses any major it does not know
  10 2  minor (u16)      higher minor = same layout; unknown ANCILLARY chunk types are skipped
  12 4  flags (u32)      must be 0 in v0
  16 4  chunk count (u32)
  20 4  CRC32 of bytes [0,20) + [24,64) + the chunk table (cheap first check, catches truncated/mangled headers)
  24 8  file length (u64) truncation check without reading the end
  32 32 root digest: sha256 over the chunk table entries with offsets zeroed (= over every chunk's type, key and
        raw-payload digest), independent of the entropy codec: the content identity of the file
Chunk table: count x 64 bytes, sorted by (level, y, x, type) with no duplicate (type, level, x, y):
  0 4 type (4 ASCII bytes)   4 2 flags (bit0 CRITICAL: a reader that does not know the type must refuse)
  6 1 codec   7 1 dictionary id (0 none)   8 1 level   9 3 zero   12 4 x (i32)   16 4 y (i32)
  20 4 CRC32 of the STORED bytes (a change that decodes to the same raw bytes, e.g. deflate tail bits, is still caught)
  24 8 offset   32 8 stored length   40 8 raw length   48 16 sha256[:16] of the RAW payload
Chunks follow in table order, each at an 8-aligned offset; gaps are zero bytes (checked).
"""
from __future__ import annotations

import hashlib
import struct
import zlib

from . import codec as C
from .codec import InstrError

MAGIC = b"\x89O3I\r\n\x1a\n"
MAJOR, MINOR = 0, 1
HEAD, ENTRY = 64, 64
CRITICAL = 1


def _pack_entry(t, flags, codec, dict_id, level, x, y, off, stored, raw, dig, scrc=0) -> bytes:
    b = (t + struct.pack("<HBBB3x", flags, codec, dict_id, level) + struct.pack("<iiI", x, y, scrc)
         + struct.pack("<QQQ", off, stored, raw) + dig)
    assert len(b) == ENTRY
    return b


def _unpack_entry(b: bytes) -> dict:
    t = b[0:4]
    flags, codec, dict_id, level = struct.unpack_from("<HBBB", b, 4)
    if b[9:12] != b"\0\0\0":
        raise InstrError("non-zero reserved bytes in chunk entry")
    x, y, scrc = struct.unpack_from("<iiI", b, 12)
    off, stored, raw = struct.unpack_from("<QQQ", b, 24)
    return {"type": t, "flags": flags, "codec": codec, "dict": dict_id, "level": level, "x": x, "y": y,
            "offset": off, "stored": stored, "raw": raw, "digest": bytes(b[48:64]), "scrc": scrc}


def _sortkey(c):
    return (c["level"], c["y"], c["x"], c["type"])


def write(chunks: list, dicts: dict | None = None) -> bytes:
    """chunks: [{"type": b"XXXX", "level", "x", "y", "payload": raw bytes, "codec", "zlevel", "dict": id, "critical"}]
    -> file bytes. Deterministic for given inputs and zstd library version (the root digest is codec independent)."""
    dicts = dicts or {}
    items = []
    for c in chunks:
        t = c["type"]
        if not (isinstance(t, bytes) and len(t) == 4 and all(32 < ch < 127 or ch == 32 for ch in t)):
            raise InstrError(f"bad chunk type {t!r}")
        raw = bytes(c["payload"])
        did = int(c.get("dict", 0))
        stored = C.compress(raw, int(c.get("codec", C.RAW)), int(c.get("zlevel", 19)), dicts.get(did) if did else None)
        items.append({"type": t, "flags": CRITICAL if c.get("critical", True) else 0, "codec": int(c.get("codec", 0)),
                      "dict": did, "level": int(c.get("level", 0)), "x": int(c.get("x", 0)), "y": int(c.get("y", 0)),
                      "stored_bytes": stored, "raw": len(raw), "digest": hashlib.sha256(raw).digest()[:16]})
    items.sort(key=_sortkey)
    keys = [(i["type"], i["level"], i["x"], i["y"]) for i in items]
    if len(set(keys)) != len(keys):
        raise InstrError("duplicate chunk (type, level, x, y)")
    off = HEAD + ENTRY * len(items)
    table, root_tab, body = [], [], []
    for i in items:
        pad = -off % 8
        body.append(b"\0" * pad)
        off += pad
        table.append(_pack_entry(i["type"], i["flags"], i["codec"], i["dict"], i["level"], i["x"], i["y"], off,
                                 len(i["stored_bytes"]), i["raw"], i["digest"],
                                 zlib.crc32(i["stored_bytes"]) & 0xFFFFFFFF))
        root_tab.append(_pack_entry(i["type"], i["flags"], 0, 0, i["level"], i["x"], i["y"], 0, 0, i["raw"],
                                    i["digest"]))
        body.append(i["stored_bytes"])
        off += len(i["stored_bytes"])
    tab = b"".join(table)
    root = hashlib.sha256(b"".join(root_tab)).digest()
    tail = struct.pack("<Q", off) + root
    pre = MAGIC + struct.pack("<HHII", MAJOR, MINOR, 0, len(items))
    crc = zlib.crc32(pre + tail + tab) & 0xFFFFFFFF
    return pre + struct.pack("<I", crc) + tail + tab + b"".join(body)


def read_table(buf: bytes, known_types=frozenset()) -> dict:
    """Validate header and chunk table -> {"minor", "root", "chunks": [entry...]}. Unknown ancillary chunks are
    returned with "known": False (to be skipped); an unknown CRITICAL chunk is refused."""
    if len(buf) < HEAD:
        raise InstrError("truncated header")
    if buf[:8] != MAGIC:
        raise InstrError("bad magic")
    major, minor, flags, n = struct.unpack_from("<HHII", buf, 8)
    if major != MAJOR:
        raise InstrError(f"unknown major version {major}")
    if flags:
        raise InstrError("unknown header flags")
    (crc,) = struct.unpack_from("<I", buf, 20)
    (flen,) = struct.unpack_from("<Q", buf, 24)
    if flen != len(buf):
        raise InstrError(f"file length {len(buf)} != header {flen} (truncated or padded)")
    end_tab = HEAD + ENTRY * n
    if n > (1 << 24) or end_tab > len(buf):
        raise InstrError("chunk table truncated")
    tab = buf[HEAD:end_tab]
    if zlib.crc32(buf[:20] + buf[24:HEAD] + tab) & 0xFFFFFFFF != crc:
        raise InstrError("header/table CRC mismatch")
    chunks, prev_end, root_tab = [], end_tab, []
    for k in range(n):
        e = _unpack_entry(tab[k * ENTRY:(k + 1) * ENTRY])
        if e["flags"] & ~CRITICAL:
            raise InstrError("unknown chunk flags")
        if e["offset"] % 8 or e["offset"] < prev_end or e["offset"] - prev_end >= 8 \
                or e["offset"] + e["stored"] > len(buf):
            raise InstrError("chunk offset out of order, misaligned or outside the file")
        if any(buf[prev_end:e["offset"]]):
            raise InstrError("non-zero padding")
        if chunks and _sortkey(chunks[-1]) >= _sortkey(e):
            raise InstrError("chunk table not strictly sorted")
        prev_end = e["offset"] + e["stored"]
        e["known"] = e["type"] in known_types
        if not e["known"] and e["flags"] & CRITICAL:
            raise InstrError(f"unknown critical chunk {e['type']!r}")
        chunks.append(e)
        root_tab.append(_pack_entry(e["type"], e["flags"], 0, 0, e["level"], e["x"], e["y"], 0, 0, e["raw"],
                                    e["digest"]))
    if prev_end != len(buf):
        raise InstrError("trailing bytes after the last chunk")
    root = hashlib.sha256(b"".join(root_tab)).digest()
    if root != bytes(buf[32:64]):
        raise InstrError("root digest mismatch")
    return {"minor": minor, "root": root, "chunks": chunks}


def payload(buf: bytes, e: dict, dicts: dict | None = None) -> bytes:
    """Decode one chunk (e.g. after an HTTP range fetch of [offset, offset+stored)); checks raw length and digest."""
    data = buf[e["offset"]:e["offset"] + e["stored"]]
    if zlib.crc32(data) & 0xFFFFFFFF != e["scrc"]:
        raise InstrError(f"chunk {e['type']!r} stored-bytes CRC mismatch")
    zd = (dicts or {}).get(e["dict"]) if e["dict"] else None
    if e["dict"] and zd is None:
        raise InstrError(f"missing dictionary {e['dict']}")
    raw = C.decompress(data, e["codec"], e["raw"], zd)
    if hashlib.sha256(raw).digest()[:16] != e["digest"]:
        raise InstrError(f"chunk {e['type']!r} digest mismatch")
    return raw


def read(buf: bytes, known_types=frozenset(), dicts=None) -> dict:
    """-> {"minor", "root", "chunks": [entry + "payload" (known types only)]}"""
    t = read_table(buf, known_types)
    for e in t["chunks"]:
        if e["known"]:
            e["payload"] = payload(buf, e, dicts)
    return t
