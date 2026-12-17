"""Private C-1b checkpoints. One work lock, same-volume hard links, no served ledger."""
from __future__ import annotations

import hashlib
import json
import os
import shutil

from . import chunks, objects5, tilewriter


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


class StitchCache:
    """Completion is one atomic small record per tile, after both batch checks.

    The temporary site and writer scratch can disappear at any time. A stale
    or incomplete pair is a cache miss. All reused bytes still pass scan_site.
    """
    def __init__(self, out, work, budget):
        self.budget = budget
        self.reused = 0
        self.root = out.parent / f".{out.name}.stitch-{_digest(str(work.resolve()))[:16]}"
        if self.root.is_symlink():
            raise objects5.ObjectError("invalid stitch checkpoint directory")
        marker = self.root / "owner"
        owner = _digest(["o3e.stitch@1", str(work.resolve()), str(out.resolve())]).encode()
        if self.root.exists():
            if marker.is_symlink() or not marker.is_file() or marker.read_bytes() != owner:
                raise objects5.ObjectError("unrecognized stitch checkpoint directory")
        else:
            self.root.mkdir(mode=0o700)
            chunks.atomic_write(marker, owner, budget=budget)
        self.stage = self.root / "site"
        if self.stage.exists():
            shutil.rmtree(self.stage)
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

    def _save(self, src, rec):
        data = json.dumps({"record": rec, "digest": _digest([self.pin, rec])}).encode()
        dst = self.root / src.name
        with self.budget.stitch_batch(self.root, len(data)):
            with src.open("rb") as fh:
                os.fsync(fh.fileno())
            dst.unlink(missing_ok=True)
            os.link(src, dst)
            chunks.atomic_write(dst.with_suffix(".json"), data)

    def write(self, tiles, deny, hashes, library, files):
        self.pin = _digest([hashes, chunks.code_version(), library, files])
        out = self.stage / objects5.DIR
        writer = tilewriter.Writer(out, deny, budget=self.budget)
        info = {}

        def pending():
            for tile in tiles:
                name = tilewriter._name(tile.key) + objects5.SUFFIX
                rec = self._load(name)
                if rec is None:
                    yield tile
                else:
                    os.link(self.root / name, out / name)
                    info[tile.key] = rec
                    self.reused += 1

        for key, rec in writer.write_tiles(pending()):
            self._save(out / rec["file"], rec)
            info[key] = rec
        return info

    def finish(self):
        shutil.rmtree(self.root)
