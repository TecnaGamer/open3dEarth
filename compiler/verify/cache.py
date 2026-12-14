"""VERIFY-3 V4: cached release loads. A decoded Release (the universe: owner -> record digests + the decoded arrays the laws read) is stored once per
(manifest digest, mechanism digest) in a cache directory and reloaded instead of being decoded again (the baseline of an edit loop is decoded once).

Safety rules (each has a test):
  * the key is H(manifest.json bytes, mechanism digest): any change of the verifier's closure (decoders, writers, laws) is a different key;
  * a hit still RE-HASHES every product file and ledger.json against the manifest (cheap: ~0.1 s for 40 MB) and re-reads the manifest bytes, so a product
    edited under an unchanged manifest is refused (STALE), never served from the cache;
  * the payload carries its own sha256 (corruption / truncation = miss, the entry is rebuilt);
  * pickle is used for the arrays: the cache directory is a TRUSTED LOCAL path owned by the user (same trust as the release directory; threat model
    DESIGN.md section 10). Never point it at a directory another party can write."""
from __future__ import annotations

import hashlib
import os
import pickle
import time
from pathlib import Path

from .. import canon
from . import release as R


def _expired(deadline) -> bool:
    return deadline is not None and time.time() > deadline


def key_for(release_dir, mech: str) -> str:
    mb = (Path(release_dir) / "manifest.json").read_bytes()
    return hashlib.sha256(mb + b"\x00" + mech.encode()).hexdigest()


def _rehash(rel: R.Release):
    """cheap integrity pass on a cache hit: every product + ledger equals the manifest's digest and size"""
    m = rel.manifest
    for n, p in {**m["products"], "ledger.json": m["identity"]["ledger"]}.items():
        data = (rel.dir / n).read_bytes()
        if canon.digest_bytes(data) != p["digest"] or len(data) != p["size"]:
            R.refuse(n, "digest/size differs from the manifest (cached universe refused)", "MANIFEST_DIGEST")
    present = sorted(x.name for x in rel.dir.iterdir())
    if present != sorted(set(m["products"]) | set(R.SIDE_FILES)):
        R.refuse("release", "file set differs from the manifest (cached universe refused)", "UNKNOWN_FILE")


def load(release_dir, cache_dir, mech: str | None = None, stats: dict | None = None, deadline: float | None = None) -> R.Release:
    from . import admission
    mech = mech or admission.mechanism_digest()
    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    if _expired(deadline):
        R.refuse("release", "wall-clock cap exceeded before the cached load", "TIME_CAP")
    key = key_for(release_dir, mech)
    f = cache_dir / f"{key}.universe"
    if f.is_file():
        try:
            raw = f.read_bytes()
            head, _, payload = raw.partition(b"\n")
            if head.decode() == hashlib.sha256(payload).hexdigest():
                rel = pickle.loads(payload)
                if isinstance(rel, R.Release) and rel.manifest_digest == canon.digest_bytes((Path(release_dir) / "manifest.json").read_bytes()):
                    rel.dir = Path(release_dir)
                    _rehash(rel)
                    if stats is not None:
                        stats["cache"] = "hit"
                    return rel
        except R.ReleaseRefusal:
            raise
        except Exception:                                                  # noqa: BLE001 unreadable entry = miss
            pass
    rel = R.load_release(release_dir, deadline)                           # L-D: a miss decodes under the same wall-clock cap
    payload = pickle.dumps(rel, protocol=pickle.HIGHEST_PROTOCOL)
    tmp = cache_dir / f".{key}.{os.getpid()}.tmp"
    tmp.write_bytes(hashlib.sha256(payload).hexdigest().encode() + b"\n" + payload)
    os.replace(tmp, f)
    if stats is not None:
        stats["cache"] = "miss"
    return rel

