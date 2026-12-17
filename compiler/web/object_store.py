"""Immutable format-2 objects. Build the union privately under publisher(out).

The release-relative o/ names are compatibility hard links. Only the full
stored SHA determines the site address. Never open an existing object for
writing, including during interrupted publication recovery.
"""
from __future__ import annotations

import json
import os
import re
import shutil
from pathlib import Path

from . import chunks, manifest, objects5, stitch_cache


def path(site, sha):
    if not isinstance(sha, str) or not re.fullmatch("[0-9a-f]{64}", sha):
        raise objects5.ObjectError("invalid stored object digest")
    return site / "objects" / sha[:2] / (sha + objects5.SUFFIX)


def check_journals(site):
    """Only the originating work tree can reconcile a pending exchange."""
    for entry in site.parent.iterdir():
        if (entry.name.startswith(f".{site.name}.stitch-")
                and (entry / "publish.json").exists()):
            raise objects5.ObjectError("resume interrupted publication before modifying site")


def install_legacy(stage, out):
    """A format-1 comparison build may replace only a non-store output."""
    with stitch_cache.publisher(out):
        check_journals(out)
        if (out / "objects").exists() or any(out.glob("tiles/*/*/pin.json")):
            raise objects5.ObjectError("cannot replace an object store with a legacy site")
        if out.exists():
            shutil.rmtree(out)
        stage.rename(out)


def regular_files(site):
    """Refuse links before traversing even a non-current release."""
    for root, dirs, names in os.walk(site, onerror=stitch_cache._raise):
        root = Path(root)
        if any((root / d).is_symlink() for d in dirs):
            raise objects5.ObjectError("symlink in site")
        for name in names:
            p = root / name
            if p.is_symlink() or not p.is_file():
                raise objects5.ObjectError("non-regular file in site")
            yield p


def check_address(site, p):
    sha = p.name.removesuffix(objects5.SUFFIX)
    if path(site, sha) != p or chunks.sha256_file(p) != sha:
        raise objects5.ObjectError("stored object digest mismatch")
    return sha


def _link(src, dst, budget):
    budget.check(4096, path=dst.parent)
    dst.parent.mkdir(parents=True, exist_ok=True)
    os.link(src, dst)


def _retain(out, stage, area, expected, budget):
    """Carry immutable dependencies forward, preserving their inodes. Shared
    reader paths cannot safely serve two different pinned representations.
    """
    from . import scan
    if not out.exists():
        return
    files = list(regular_files(out))
    if (out / "tiles").exists():
        for ip, index, _, _ in scan.release_indexes(out):
            if "manifest" not in index:
                raise objects5.ObjectError("cannot combine different site formats")
            # Upgrade a single-generation C-3a site on its first additive publish.
            if not (ip.parent / "pin.json").exists() and not (out / "objects").exists():
                base = stage / ip.parent.relative_to(out)
                if not (base / "pin.json").exists():
                    _link(ip.parent.parent / "latest.json", base / "pin.json", budget)
                    expected[(base / "pin.json").relative_to(stage).as_posix()] = chunks.sha256_file(base / "pin.json")
                for n in index["nodes"]:
                    if "obj" in n:
                        obj = n["obj"]
                        dst = path(stage, obj["sha256"])
                        src = ip.parent / "o" / (n["id"] + objects5.SUFFIX)
                        if chunks.sha256_file(src) != obj["sha256"]:
                            raise objects5.ObjectError("legacy object digest mismatch")
                        _link(src, dst, budget)
                        expected[dst.relative_to(stage).as_posix()] = obj["sha256"]
    for src in files:
        rel = src.relative_to(out)
        if rel.parts[0] not in ("tiles", "objects", "materials", "instr"):
            continue
        if rel == Path("tiles") / area / "latest.json":
            continue
        dst = stage / rel
        sha = check_address(out, src) if rel.parts[0] == "objects" else chunks.sha256_file(src)
        if dst.exists():
            if sha != chunks.sha256_file(dst):
                raise objects5.ObjectError(f"immutable release path conflict: {rel}")
        else:
            _link(src, dst, budget)
        expected.setdefault(rel.as_posix(), sha)


def prepare(out, stage, index, latest, expected, budget):
    """Add checked objects and all old releases before sealing the staged pointer.

    The entire candidate, including old releases, is scanned before exchange.
    Keep a full pin per release so a later latest.json does not weaken checks.
    """
    check_journals(out)
    area = index["area"]
    base = stage / "tiles" / area / index["build"]
    pin = base / "pin.json"
    data = json.dumps(latest).encode()
    chunks.atomic_write(pin, data, budget=budget)
    expected[pin.relative_to(stage).as_posix()] = chunks.sha256_file(pin)
    _retain(out, stage, area, expected, budget)
    reused = set()
    for node in index["nodes"]:
        if "obj" not in node:
            continue
        obj = node["obj"]
        sha = obj["sha256"]
        dst = path(stage, sha)
        alias = base / obj["file"]
        expected[alias.relative_to(stage).as_posix()] = sha
        if chunks.sha256_file(alias) != sha:
            raise objects5.ObjectError("staged object digest mismatch")
        if dst.exists():
            # _retain already verified the address and its content.
            if not dst.samefile(alias):
                alias.unlink()
                _link(dst, alias, budget)
            reused.add(sha)
        else:
            _link(alias, dst, budget)
        expected[dst.relative_to(stage).as_posix()] = sha
    return reused


class DigestCache(stitch_cache.StitchCache):
    """Source pin + verified stored digest. The private flat digest links
    survive a killed stitch and are retired by the existing journal protocol.
    """
    def __init__(self, out, work):
        super().__init__(out, work)
        check_journals(out)
        # A single private lookup table, never a second copy of served bytes.
        self.lookup = out.parent / f".{out.name}.resume-{self.owner[:16].decode()}.json"
        self.previous = None
        self.published = {}

    def remember(self, info):
        """A hint only. Even after a crash, a hit requires the matching input
        pin and a checked object actually present at the public digest path.
        """
        records = {rec["file"]: rec for rec in info.values()}
        data = json.dumps(dict(records=records, digest=stitch_cache._digest([self.pin, records]))).encode()
        tmp = self.root / "resume.json"
        chunks.atomic_write(tmp, data, budget=self.budget)
        tmp.replace(self.lookup)
        stitch_cache._sync(self.out.parent)

    def _previous(self):
        if self.lookup.is_file() and not self.lookup.is_symlink():
            try:
                doc = manifest.loads(self.lookup.read_bytes())
                records = doc["records"]
                if isinstance(records, dict) and doc["digest"] == stitch_cache._digest([self.pin, records]):
                    return records
            except (ValueError, KeyError, TypeError, RecursionError):
                pass  # Torn or stale metadata never grants a hit.
        return {}

    def start(self, budget):
        super().start(budget)
        for name, src in self.published.items():
            # The inherited writer consumes a private logical link on a hit.
            alias = self.root / name
            alias.unlink(missing_ok=True)
            _link(src, alias, budget)

    def _save(self, src, rec):
        digest_file = self.root / path(self.stage, rec["sha256"]).name
        if chunks.sha256_file(src) != rec["sha256"]:
            raise objects5.ObjectError("checkpoint object digest mismatch")
        digest_file.unlink(missing_ok=True)  # private, never the served path
        _link(src, digest_file, self.budget)
        super()._save(src, rec)  # fsync object before committing metadata

    def _load(self, name):
        rec = super()._load(name)
        if rec is not None:
            digest_file = self.root / path(self.stage, rec["sha256"]).name
            if not digest_file.is_symlink() and digest_file.is_file() and digest_file.samefile(self.root / name):
                return rec
        if self.previous is None:
            self.previous = self._previous()
        rec = self.previous.get(name)
        if rec is not None and rec["file"] == name:
            src = path(self.out, rec["sha256"])
            if (not src.is_symlink() and not src.parent.is_symlink() and not src.parent.parent.is_symlink()
                    and src.is_file() and src.stat().st_size == rec["bytes"]
                    and chunks.sha256_file(src) == rec["sha256"]):
                self.published[name] = src
                return rec
        return None
