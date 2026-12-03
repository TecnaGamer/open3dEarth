"""Crash-safe file primitives and the content-addressed blob store.

Rule: no file that a reader may consume is ever written in place. Bytes go to a temp file in the destination
directory (or <root>/tmp), are fsynced, then os.replace()d; the directory is fsynced afterwards. CAS blobs are
named by their digest and verified on every cache hit.
"""
from __future__ import annotations

import os
import shutil
import uuid
from pathlib import Path

from . import canon


def _fsync_dir(d: Path):
    """fsync a directory entry table. Errors propagate (supported scope: local POSIX filesystems; power-loss
    durability is NOT qualified by tests, only process crashes are)."""
    fd = os.open(d, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def mkdirs(d: Path):
    """mkdir -p that fsyncs the parent of every directory it creates, so new entries are durable."""
    d = Path(d)
    missing = []
    while not d.exists():
        missing.append(d)
        d = d.parent
    for m in reversed(missing):
        try:
            m.mkdir()
        except FileExistsError:
            continue
        _fsync_dir(m.parent)


def _write_tmp(tmp: Path, data: bytes):
    with open(tmp, "xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())


def atomic_write_bytes(path: Path, data: bytes):
    path = Path(path)
    mkdirs(path.parent)
    tmp = path.parent / f".{path.name}.tmp-{uuid.uuid4().hex}"
    try:
        _write_tmp(tmp, data)
        os.replace(tmp, path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    _fsync_dir(path.parent)


class StoreError(RuntimeError):
    pass


class CAS:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.blobs = self.root / "cas" / canon.DIGEST_ALGO
        self.tmp = self.root / "tmp"

    def path(self, digest: str) -> Path:
        h = canon.hex_of(digest)
        return self.blobs / h[:2] / h

    def put(self, data: bytes) -> str:
        d = canon.digest_bytes(data)
        p = self.path(d)
        if p.exists() and self.verify(d):
            return d
        mkdirs(p.parent)
        mkdirs(self.tmp)
        tmp = self.tmp / f"blob-{uuid.uuid4().hex}"
        try:
            _write_tmp(tmp, data)
            os.replace(tmp, p)
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
        _fsync_dir(p.parent)
        return d

    def get(self, digest: str) -> bytes:
        data = self.path(digest).read_bytes()
        if canon.digest_bytes(data) != digest:
            raise StoreError(f"CAS blob {digest} corrupt")
        return data

    def verify(self, digest: str) -> bool:
        p = self.path(digest)
        try:
            return canon.digest_bytes(p.read_bytes()) == digest
        except OSError:
            return False


def purge_tmp(root: Path):
    """Remove leftovers of interrupted writes. Caller must hold the output lock."""
    t = Path(root) / "tmp"
    if t.exists():
        shutil.rmtree(t)
    for p in Path(root).rglob(".*.tmp-*"):
        p.unlink(missing_ok=True)


class OutputLock:
    """Exclusive advisory lock on <root>/.lock (POSIX flock; released automatically if the process dies)."""

    def __init__(self, root: Path):
        self.path = Path(root) / ".lock"
        self.fd = None

    def __enter__(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.fd = os.open(self.path, os.O_RDWR | os.O_CREAT, 0o644)
        try:
            import fcntl
            try:
                fcntl.flock(self.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                os.close(self.fd)
                raise StoreError(f"output directory {self.path.parent} is locked by another compile") from None
        except ImportError:
            os.close(self.fd)
            raise StoreError("writer exclusion unavailable (no fcntl.flock): refusing to write; supported scope is "
                             "local POSIX filesystems") from None
        return self

    def __exit__(self, *exc):
        os.close(self.fd)
        return False


def publish_dir(staging: Path, final: Path):
    """Atomically move a fully written staging directory into place. If `final` exists it must be identical
    content (same name = same manifest digest), so the staging copy is discarded."""
    mkdirs(final.parent)
    if final.exists():
        shutil.rmtree(staging)
        return
    for p in staging.iterdir():
        with open(p, "rb") as f:
            os.fsync(f.fileno())
    _fsync_dir(staging)
    os.rename(staging, final)
    _fsync_dir(final.parent)
    _fsync_dir(staging.parent)          # the source directory entry is gone too
