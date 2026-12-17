"""Private format-2 checkpoints and recoverable Linux directory publication."""
from __future__ import annotations

import ctypes
import fcntl
import hashlib
import json
import os
import re
import shutil
from contextlib import contextmanager
from pathlib import Path

from . import chunks, objects5, tilewriter
from .store import parse_key


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


@contextmanager
def publisher(out):
    """Exclude another work tree targeting this directory. No stale lock file."""
    if out.is_symlink() or (out.exists() and not out.is_dir()):
        raise objects5.ObjectError("invalid stitch destination")
    fd = os.open(out.parent, os.O_DIRECTORY)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise objects5.ObjectError("another stitch owns the output directory") from None
        yield
    finally:
        os.close(fd)


def _sync(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _exchange(a, b):
    """One namespace operation. Never fall back to removing the live path."""
    libc = ctypes.CDLL(None, use_errno=True)
    if not hasattr(libc, "renameat2"):
        raise objects5.ObjectError("atomic directory exchange unavailable")
    at_fdcwd, rename_exchange = -100, 2
    if libc.renameat2(at_fdcwd, os.fsencode(a), at_fdcwd, os.fsencode(b), rename_exchange):
        code = ctypes.get_errno()
        raise OSError(code, os.strerror(code))


def _tree(path, *, sync=False):
    """Fingerprint all served bytes, including latest.json and the shell."""
    files = {}
    for root, dirs, names in os.walk(path, topdown=False, onerror=_raise):
        root = Path(root)
        for name in dirs + names:
            if (root / name).is_symlink():
                raise objects5.ObjectError("link in staged site")
        for name in names:
            p = root / name
            if sync:
                _sync(p)
            files[p.relative_to(path).as_posix()] = chunks.sha256_file(p)
        if sync:
            _sync(root)
    return _digest(files)


def _raise(error):
    raise error


def _inode(path):
    return path.stat().st_ino if path.exists() else None


class StitchCache:
    """Only a durable per-tile record permits reuse. Only the publish journal
    permits 'site' to contain a previous release. Resolve it before cleanup.
    """
    def __init__(self, out, work):
        self.out = out
        self.reused = 0
        self.root = out.parent / f".{out.name}.stitch-{_digest(str(work.resolve()))[:16]}"
        self.marker = self.root / "owner"
        self.owner = _digest(["o3e.stitch@1", str(work.resolve()), str(out.resolve())]).encode()
        self.stage = self.root / "site"
        self.journal = self.root / "publish.json"
        if any(p.is_symlink() for p in (self.root, self.marker, self.stage, self.journal)):
            raise objects5.ObjectError("invalid stitch checkpoint directory")
        if self.root.exists():
            if self.marker.is_file() and self.marker.read_bytes() == self.owner:
                self._recover()
                self.discard_stage()
            elif any(not (p.is_file() and re.fullmatch(r"\.owner\.\d+\.tmp", p.name))
                     for p in self.root.iterdir()):
                raise objects5.ObjectError("unrecognized stitch checkpoint directory")

    def discard_stage(self):
        if not self.journal.exists() and self.stage.exists():
            shutil.rmtree(self.stage)

    def start(self, budget):
        self.budget = budget
        self.root.mkdir(mode=0o700, exist_ok=True)
        if not self.marker.exists():
            chunks.atomic_write(self.marker, self.owner, budget=budget)
            _sync(self.out.parent)
        self.stage.mkdir()

    def _load(self, name):
        path = self.root / name
        meta = path.with_suffix(".json")
        if path.is_symlink() or meta.is_symlink() or not path.is_file() or not meta.is_file():
            return None
        try:
            doc = json.loads(meta.read_bytes())
            rec = doc["record"]
            if (doc["digest"] == _digest([self.pin, rec]) and rec["file"] == name
                    and path.stat().st_size == rec["bytes"] and chunks.sha256_file(path) == rec["sha256"]):
                return rec
        except (ValueError, KeyError, TypeError):
            pass
        return None

    def plan(self, stores, ground_cells, hashes, library, files):
        """Estimate uncached compressed output from uncompressed store sections.
        Include one writer batch (threshold plus crossing tile), or one scan
        batch even on a full cache hit. Actual bounded checks remain mandatory.
        """
        self.pin = _digest([hashes, chunks.code_version(), library, files])
        sizes = {(0, *xy): 256 << 10 for xy in ground_cells}
        for store in stores:
            for prefix, level in (("l2", 2), ("fac", 2), ("l1", 1), ("p0", 0)):
                for name in store.names(prefix + "/"):
                    key = (level, *parse_key(name))
                    size = store.sections[name][2]
                    if prefix == "fac":
                        size = max(size, store.get(name)["raw"])
                    sizes[key] = sizes.get(key, 0) + size
        self.pending, self.hits = {}, {}
        scan_sizes = []
        for key, size in sizes.items():
            rec = self._load(tilewriter._name(key) + objects5.SUFFIX)
            if rec is None:
                # Object, checkpoint and filesystem block rounding.
                self.pending[key] = size + (16 << 10)
                scan_sizes.append(size)
            else:
                self.hits[key] = rec
                scan_sizes.append(rec["raw"])
        # Writer stages raw geometry, float64 corner truth and merged files.
        # Allow 5x the 64 MiB trigger plus an oversized final tile and manifests.
        writer_peak = 0
        if self.pending:
            writer_peak = 5 * ((64 << 20) + max(self.pending.values())) + (2 << 20)
        self.index = (1 << 20) + 4096 * len(sizes)
        scan_peak = sum(sorted(scan_sizes, reverse=True)[:16])
        return sum(self.pending.values()) + self.index, max(writer_peak, scan_peak)

    def _save(self, src, rec):
        data = json.dumps({"record": rec, "digest": _digest([self.pin, rec])}).encode()
        dst = self.root / src.name
        with self.budget.stitch_batch(self.root, len(data)):
            _sync(src)
            dst.unlink(missing_ok=True)
            os.link(src, dst)
            chunks.atomic_write(dst.with_suffix(".json"), data)

    def write(self, tiles, deny):
        out = self.stage / objects5.DIR
        writer = tilewriter.Writer(out, deny, budget=self.budget)
        info = {}

        def pending():
            for tile in tiles:
                rec = self.hits.get(tile.key)
                if rec is None:
                    yield tile
                else:
                    os.link(self.root / rec["file"], out / rec["file"])
                    info[tile.key] = rec
                    self.reused += 1

        for key, rec in writer.write_tiles(pending()):
            self._save(out / rec["file"], rec)
            self.budget.complete(self.pending.pop(key))
            info[key] = rec
        # Empty cells are known only after expansion. Scan uses the real sizes.
        self.budget.complete(sum(self.pending.values()))
        self.budget.scratch = sum(sorted((r["raw"] for r in info.values()), reverse=True)[:16])
        return info

    def _sync_parents(self):
        _sync(self.out.parent)
        _sync(self.root)

    def _recover(self):
        if not self.journal.exists():
            return
        record = json.loads(self.journal.read_bytes())
        if not isinstance(record, dict) or record.pop("checksum", None) != _digest(record):
            raise objects5.ObjectError("damaged stitch publication journal")
        new, old = record["new"], record["old"]
        pair = _inode(self.out), _inode(self.stage)
        if pair == (new, old):
            self._sync_parents()
            if _tree(self.out) != record["digest"]:
                self._rollback(old)
        elif old is not None and pair == (None, old):
            self.stage.rename(self.out)
            self._sync_parents()
        elif pair not in ((old, new), (old, None)):
            raise objects5.ObjectError("ambiguous interrupted stitch publication")
        self._forget()

    def _rollback(self, old):
        if old is None:
            self.out.rename(self.stage)
        else:
            _exchange(self.out, self.stage)
        self._sync_parents()

    def _forget(self):
        self.journal.unlink()
        _sync(self.root)

    def publish(self, expected):
        digest = _digest(expected)
        if _tree(self.stage, sync=True) != digest:
            raise objects5.ObjectError("staged site differs from the checked output")
        self.budget.check(4096, path=self.root)
        old = _inode(self.out)
        record = dict(new=_inode(self.stage), old=old, digest=digest)
        record["checksum"] = _digest(record)
        chunks.atomic_write(self.journal, json.dumps(record).encode(), budget=self.budget)
        try:
            if old is None:
                self.stage.rename(self.out)
            else:
                _exchange(self.stage, self.out)
            self._sync_parents()
            if _tree(self.out) != digest:
                raise objects5.ObjectError("installed site failed verification")
        except BaseException:
            if _inode(self.out) == record["new"]:
                self._rollback(old)
            self._forget()
            raise
        self._forget()
        # The journal is durably absent before deleting any old files. Keep
        # ownership recognizable until even the last cache entry is gone.
        self.discard_stage()
        for p in self.root.iterdir():
            if p != self.marker:
                p.unlink()
        self.marker.unlink()
        self.root.rmdir()
        _sync(self.out.parent)
