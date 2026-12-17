"""City disk admission. The caller owns the run lock and the atomic jobs.json ledger.

A building row holds one reservation until its done/release transition. statvfs already
charges finished output and surviving partial files. Never subtract their sizes again.
"""
from __future__ import annotations

import errno
import math
import os
import stat
from contextlib import contextmanager
from pathlib import Path

HOME = Path("/home")
HOME_FLOOR = 100_000_000_000
MIN_JOB = 4000 * 2**20
RATE_PER_WORKER = 100_000_000  # ESTIMATE bytes/s, including uninstrumented child steps


class DiskFloor(Exception):
    """A resumable stop, including an actual out-of-space error."""


def disk_error(exc):
    return isinstance(exc, DiskFloor) or isinstance(exc, OSError) and exc.errno in (errno.ENOSPC, errno.EDQUOT)


def _bytes(n):
    if type(n) is not int or n < 0:
        raise ValueError("expected nonnegative integer bytes")
    return n


def guard_band(rate, workers, poll_s):
    if not math.isfinite(poll_s) or poll_s <= 0 or workers < 1 or _bytes(rate) <= 0:
        raise ValueError("invalid disk watchdog parameters")
    return math.ceil(rate * workers * poll_s)


def _existing(path):
    path = Path(path).resolve()
    while True:
        try:
            path.stat()
            return path
        except FileNotFoundError:
            if path == path.parent:
                raise
            path = path.parent


def _pool_id(path):
    """Linux local filesystems. Btrfs st_dev and statvfs f_fsid can both
    vary across subvolumes. FS_INFO returns the containing filesystem UUID.
    Refuse other types unless their independent device accounting is known.
    """
    import ctypes
    import fcntl
    import sys

    if sys.platform != "linux":
        return None
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        # Linux struct statfs starts with f_type. Reserve space for the whole
        # native structure without relying on its trailing fields or padding.
        info = (ctypes.c_long * 64)()
        if ctypes.CDLL(None).fstatfs(fd, info):
            return None
        kind = info[0] & 0xffffffff
        if kind == 0x9123683e:  # BTRFS_SUPER_MAGIC
            # linux/btrfs.h, _IOR(0x94, 31, struct btrfs_ioctl_fs_info_args)
            fsid = fcntl.ioctl(fd, 0x8400941f, bytes(1024))[16:32]
            return "btrfs:" + fsid.hex() if any(fsid) else None
        if kind in (0x01021994, 0xef53, 0x58465342):  # tmpfs, ext2/3/4, XFS
            return f"local:{os.fstat(fd).st_dev}"
        return None
    finally:
        os.close(fd)


def _mount_points():
    """Field five of Linux mountinfo, with octal path escapes decoded."""
    import re
    with open("/proc/self/mountinfo", "rb") as mounts:
        for line in mounts:
            point = line.split(b" ", 5)[4]
            yield Path(os.fsdecode(re.sub(rb"\\([0-7]{3})", lambda m: bytes([int(m[1], 8)]), point)))


def _check_layout(work, output):
    # Child processes write throughout work without individual path checks.
    # A destination mount cannot be exchanged with its sibling stage.
    work = Path(work).resolve()
    out = Path(output).resolve() if output is not None else None
    try:
        for point in _mount_points():
            if point != work and point.is_relative_to(work):
                raise DiskFloor("nested mount in city work directory")
            if out is not None and point.is_relative_to(out):
                raise DiskFloor("mount at or inside city output directory")
    except OSError as exc:
        raise DiskFloor("cannot verify city mount layout") from exc


@contextmanager
def run_lock(work, *, output=None):
    import fcntl
    # Serialize scratch preparation and serial stitch batches with city-build.
    _check_layout(work, output)
    with open(Path(work) / "city.lock", "a+") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError("another city run owns the work directory") from None
        yield


def _allocated(work, name, dev, pid):
    """Credit only net growth of private job directories on this volume, never
    shared textures, symlinks, hard links, logical sparse lengths or prior output."""
    def blocks(path):
        try:
            st = os.lstat(path)
        except FileNotFoundError:
            return 0
        if st.st_dev == dev and stat.S_ISREG(st.st_mode) and st.st_nlink == 1:
            return st.st_blocks * 512
        return 0

    total = blocks(work / f".{name}.o3cs.{pid}.tmp") + blocks(work / f"{name}.o3cs")
    for parent in (work, work / "inputs", work / "tmp"):
        root = parent / name
        if root.is_symlink():
            continue
        for base, _, files in os.walk(root):
            for f in files:
                total += blocks(os.path.join(base, f))
    return total


class DiskBudget:
    def __init__(self, work, *, guard_bytes=0, statvfs=None, device=None, pool=None):
        self.work = Path(work).resolve()
        self.guard = _bytes(guard_bytes)
        self.peaks = {}
        self.statvfs = statvfs or os.statvfs
        self.device = device or (lambda p: _existing(p).stat().st_dev)
        self._pool = pool or _pool_id
        self.home = self.pool(HOME)
        self.work_pool = self.pool(self.work)
        self.dev = self.device(self.work)
        self._stitch = None

    def pool(self, path):
        try:
            identity = self._pool(_existing(path))
        except OSError as exc:
            raise DiskFloor(f"cannot identify free-space pool for {path}") from exc
        if identity is None:
            raise DiskFloor(f"unknown free-space pool for {path}")
        return identity

    def _require(self, path, pool, n):
        v = self.statvfs(_existing(path))
        free = v.f_bavail * v.f_frsize
        floor = HOME_FLOOR if pool == self.home else 0
        if free < floor + self.guard + n:
            raise DiskFloor(f"disk floor on {path}: {free} available, "
                            f"{floor} floor + {self.guard} guard + {n} required")

    def check(self, n=0, rows=None, token=None, *, path=None, _draw=None):
        """Under the job lock. The caller must commit a returned claim
        extension in the same locked transition before allowing the write."""
        target = self.work if path is None else Path(path)
        stitch = self._stitch
        # Sample every view of a shared pool (including /home) so a more
        # restrictive local availability cannot be hidden by another path.
        paths = {HOME, self.work, target}
        if stitch is not None:
            paths.add(stitch.path)
        layout = {p: self.pool(p) for p in paths}
        if (layout[HOME] != self.home or layout[self.work] != self.work_pool
                or self.device(self.work) != self.dev):
            raise DiskFloor("home or work volume changed during the run")
        if stitch is not None and layout[stitch.path] != stitch.pool:
            raise DiskFloor("stitch volume changed during the run")
        pool = layout[target]
        need = {pool: _bytes(n)}
        if _draw is not None:
            if stitch is not _draw or pool != stitch.pool:
                raise DiskFloor("write without a live stitch reservation on this volume")
            need[pool] = stitch.required(target, n)
        elif stitch is not None:
            need[stitch.pool] = need.get(stitch.pool, 0) + stitch.remaining
        found = token is None
        extension = None
        for name, row in (rows or {}).items():
            if row["state"] != "building":
                continue
            claim = row["disk"]
            if claim["dev"] != self.dev or claim.get("pool") != self.work_pool:
                raise DiskFloor("work volume changed during the run")
            allocated = _allocated(self.work, name, self.dev, row["owner"]["pid"])
            growth = max(0, allocated - _bytes(claim["baseline"]))
            self.peaks[name] = max(self.peaks.get(name, 0), growth)
            remaining = max(0, _bytes(claim["bytes"]) - growth)
            if token is not None and token == row["owner"]["token"]:
                if found or pool != self.work_pool:
                    raise DiskFloor("invalid reservation owner or pool")
                found = True
                if n > remaining:
                    extension = name, growth + n
                remaining = max(0, remaining - n)  # need already includes n
            need[self.work_pool] = need.get(self.work_pool, 0) + remaining
        if not found:
            raise DiskFloor("write without a live reservation")
        try:
            for p, identity in layout.items():
                self._require(p, identity, need.get(identity, 0))
        except DiskFloor as exc:
            if extension:
                raise DiskFloor(f"cannot grow {extension[0]} reservation to {extension[1]} B: {exc}") from exc
            raise
        return extension

    def reserve(self, name, n, rows):
        """Return the record for the caller to install in the SAME locked claim."""
        if not _bytes(n):
            raise ValueError("empty reservation")
        self.check(n, rows)
        return {"dev": self.dev, "pool": self.work_pool, "bytes": n,
                "baseline": _allocated(self.work, name, self.dev, os.getpid())}

    @contextmanager
    def stitch_reservation(self, path, output, scratch):
        """One serial owner under run_lock. Death releases the lock and this
        in-memory claim together. statvfs still charges all surviving files."""
        if self._stitch is not None:
            raise DiskFloor("stitch already in flight")
        claim = StitchReservation(self, path, output, scratch)
        self.check(claim.remaining, path=path)
        self._stitch = claim
        try:
            yield claim
        finally:
            self._stitch = None

    @contextmanager
    def stitch_batch(self, path, n):
        """C-2b hook for a single serial batch under the run lock. The caller
        writes atomically and records completion only after successful exit."""
        self.check(n, path=path)
        try:
            yield
        except OSError as exc:
            if disk_error(exc):
                raise DiskFloor("out of space in stitch batch") from exc
            raise


class StitchReservation:
    """Budget interface for the writer and scanner. Keep future output covered
    even when a bounded temporary batch exceeds its initial estimate."""
    def __init__(self, budget, path, output, scratch):
        self.budget = budget
        self.path = Path(path)
        self.pool = budget.pool(path)
        self.output = _bytes(output)
        self.scratch = _bytes(scratch)

    @property
    def remaining(self):
        return self.output + self.scratch

    def complete(self, estimate):
        # The actual completed bytes are already reflected in statvfs.
        if _bytes(estimate) > self.output:
            raise ValueError("stitch output charged twice")
        self.output -= estimate

    def required(self, target, n):
        # Only credit temporary files of this one bounded batch, never old
        # output, previous attempts, sparse holes or checkpoint hard links.
        used = 0
        if target.name.startswith((".tiles_", "o3e_obj_scan_")):
            for p in target.iterdir():
                st = p.lstat()
                if stat.S_ISREG(st.st_mode) and st.st_nlink == 1:
                    used += st.st_blocks * 512
        return self.output + max(self.scratch - used, n)

    def check(self, n=0, *, path):
        self.budget.check(n, path=path, _draw=self)

    @contextmanager
    def stitch_batch(self, path, n):
        # The enclosing DiskBudget.stitch_batch translates ENOSPC/EDQUOT.
        self.check(n, path=path)
        yield
