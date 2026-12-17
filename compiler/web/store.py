"""CITY-1 chunk store (research/places/city1/DESIGN_NOTES.md section 3): the owned output of one chunk as ONE file of
independently readable sections, so the stitch reads one section at a time (bounded memory) and the output is compact.

Layout: b"O3CS1\\n" | section payloads | footer JSON {"schema", "sections": {name: [offset, length, raw_length, sha256 hex]}}
| footer length (8 bytes little-endian) | b"O3CSEND1".
Payload = zstd-10 of a pickle (protocol 5) in which every numpy array is replaced by a lossless narrowed form: float64 kept
as float32 only when every value round-trips bit-exactly, int64 kept as int32/int16 when every value fits; restored to the
original dtype and shape on read (bit-identical values). The pickle only ever holds plain Python types and these tuples.
A section is checked against its sha256 on read (fail closed: StoreError)."""
from __future__ import annotations

import hashlib
import json
import os
import pickle
from pathlib import Path

import numpy as np

MAGIC, END = b"O3CS1\n", b"O3CSEND1"
SCHEMA = "o3e.web.chunkstore@1"
ZLEVEL = 10


class StoreError(ValueError):
    pass


def _zc(data: bytes) -> bytes:
    from compression import zstd
    return zstd.compress(data, ZLEVEL)


def _zd(data: bytes) -> bytes:
    from compression import zstd
    return zstd.decompress(data)


_A = "__o3cs_nd__"


def _narrow(a: np.ndarray):
    a = np.ascontiguousarray(a)
    dt = a.dtype
    store = a
    if dt == np.float64 and a.size:
        f = a.astype(np.float32)
        if np.array_equal(f.astype(np.float64).view(np.uint64), a.view(np.uint64)):
            store = f
    elif dt == np.int64 and a.size:
        lo, hi = int(a.min()), int(a.max())
        for nt in (np.int16, np.int32):
            ii = np.iinfo(nt)
            if ii.min <= lo and hi <= ii.max:
                store = a.astype(nt)
                break
    return (_A, dt.str, a.shape, store.dtype.str, store.tobytes())


def _widen(t):
    _, dt, shape, sdt, raw = t
    return np.frombuffer(raw, sdt).astype(np.dtype(dt)).reshape(shape)


def _enc(o):
    if isinstance(o, np.ndarray):
        if o.dtype == object:
            raise StoreError("object arrays are not stored")
        return _narrow(o)
    if isinstance(o, dict):
        return {k: _enc(v) for k, v in o.items()}
    if isinstance(o, list):
        return [_enc(v) for v in o]
    if isinstance(o, tuple):
        return tuple(_enc(v) for v in o)
    if isinstance(o, (np.integer, np.floating, np.bool_)):
        return o.item()
    return o


def _dec(o):
    if isinstance(o, tuple):
        if len(o) == 5 and o[0] == _A:
            return _widen(o)
        return tuple(_dec(v) for v in o)
    if isinstance(o, dict):
        return {k: _dec(v) for k, v in o.items()}
    if isinstance(o, list):
        return [_dec(v) for v in o]
    return o


def encode_section(obj) -> bytes:
    return pickle.dumps(_enc(obj), protocol=5)


def write_store(path, sections: dict, *, check=None) -> str:
    """sections {name: python object} -> the store file, written atomically (tmp + fsync + rename + dir fsync; the tmp file
    is removed on any error, e.g. disk full). -> sha256 hex of the file."""
    path = Path(path)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    h = hashlib.sha256()
    try:
        with open(tmp, "wb") as f:
            def checked_write(data):
                if check is not None:
                    f.flush()  # account for previous buffered sections before sampling available blocks
                    check(len(data))
                f.write(data)

            checked_write(MAGIC)
            h.update(MAGIC)
            off, index = len(MAGIC), {}
            for name in sorted(sections):
                raw = encode_section(sections[name])
                z = _zc(raw)
                index[name] = [off, len(z), len(raw), hashlib.sha256(z).hexdigest()]
                checked_write(z)
                h.update(z)
                off += len(z)
            foot = json.dumps({"schema": SCHEMA, "sections": index}, sort_keys=True, separators=(",", ":")).encode()
            tail = foot + len(foot).to_bytes(8, "little") + END
            checked_write(tail)
            h.update(tail)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    fd = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    return h.hexdigest()


class Store:
    """read access to one chunk store; sections are read on demand (seek + decompress + sha256 check)"""

    def __init__(self, path):
        self.path = Path(path)
        with open(self.path, "rb") as f:
            if f.read(len(MAGIC)) != MAGIC:
                raise StoreError(f"{self.path.name}: not a chunk store")
            f.seek(-(8 + len(END)), os.SEEK_END)
            tail = f.read()
            if tail[8:] != END:
                raise StoreError(f"{self.path.name}: truncated chunk store")
            n = int.from_bytes(tail[:8], "little")
            f.seek(-(8 + len(END) + n), os.SEEK_END)
            doc = json.loads(f.read(n))
        if doc.get("schema") != SCHEMA:
            raise StoreError(f"{self.path.name}: unknown chunk store schema")
        self.sections = doc["sections"]

    def names(self, prefix: str = "") -> list:
        return sorted(n for n in self.sections if n.startswith(prefix))

    def has(self, name: str) -> bool:
        return name in self.sections

    def get(self, name: str, default=None):
        if name not in self.sections:
            return default
        off, ln, raw_len, sha = self.sections[name]
        with open(self.path, "rb") as f:
            f.seek(off)
            z = f.read(ln)
        if len(z) != ln or hashlib.sha256(z).hexdigest() != sha:
            raise StoreError(f"{self.path.name}: section {name} damaged")
        raw = _zd(z)
        if len(raw) != raw_len:
            raise StoreError(f"{self.path.name}: section {name} damaged")
        return _dec(pickle.loads(raw))


def key_name(prefix: str, key) -> str:
    return f"{prefix}/{int(key[0])}_{int(key[1])}"


def parse_key(name: str) -> tuple:
    x, y = name.rsplit("/", 1)[1].split("_")
    return int(x), int(y)
