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
    while not path.exists():
        path = path.parent
    return path


@contextmanager
def run_lock(work):
    import fcntl
    # Serialize scratch preparation and serial stitch batches with city-build.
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
    def __init__(self, work, *, guard_bytes=0, statvfs=None, device=None):
        self.work = Path(work).resolve()
        self.guard = _bytes(guard_bytes)
        self.peaks = {}
        self.statvfs = statvfs or os.statvfs
        self.device = device or (lambda p: _existing(p).stat().st_dev)
        self.home = self.device(HOME)
        self.dev = self.device(self.work)
        self._stitch = None

    def _require(self, path, n):
        dev = self.device(path)
        v = self.statvfs(_existing(path))
        free = v.f_bavail * v.f_frsize
        floor = HOME_FLOOR if dev == self.home else 0
        if free < floor + self.guard + n:
            raise DiskFloor(f"disk floor on device {dev}: {free} available, "
                            f"{floor} floor + {self.guard} guard + {n} required")

    def check(self, n=0, rows=None, token=None, *, path=None, _draw=None):
        """Under the job lock. An owner's bounded write draws on its own reservation."""
        target = self.work if path is None else Path(path)
        dev = self.device(target)
        need = {self.home: 0, dev: _bytes(n)}
        stitch = self._stitch
        if _draw is not None:
            if stitch is not _draw or dev != stitch.dev:
                raise DiskFloor("write without a live stitch reservation on this volume")
            need[dev] = stitch.required(target, n)
        elif stitch is not None:
            need[stitch.dev] = need.get(stitch.dev, 0) + stitch.remaining
        found = token is None
        for name, row in (rows or {}).items():
            if row["state"] != "building":
                continue
            claim = row["disk"]
            if claim["dev"] != self.dev:
                raise DiskFloor("work volume changed during the run")
            allocated = _allocated(self.work, name, self.dev, row["owner"]["pid"])
            growth = max(0, allocated - _bytes(claim["baseline"]))
            self.peaks[name] = max(self.peaks.get(name, 0), growth)
            remaining = max(0, _bytes(claim["bytes"]) - growth)
            if token is not None and token == row["owner"]["token"]:
                if found or dev != self.dev or n > remaining:
                    raise DiskFloor("write exceeds its reservation")
                found = True
                remaining -= n
            need[self.dev] = need.get(self.dev, 0) + remaining
        if not found:
            raise DiskFloor("write without a live reservation")
        for fs, count in need.items():
            volume = HOME if fs == self.home else target if fs == dev else self.work
            if stitch is not None and fs == stitch.dev:
                volume = stitch.path
            self._require(volume, count)

    def reserve(self, name, n, rows):
        """Return the record for the caller to install in the SAME locked claim."""
        if not _bytes(n):
            raise ValueError("empty reservation")
        self.check(n, rows)
        return {"dev": self.dev, "bytes": n, "baseline": _allocated(self.work, name, self.dev, os.getpid())}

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
        self.dev = budget.device(path)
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
