"""VERIFY-3 V4: the VERIFICATION BLOCK of a committed manifest and `release verify --recheck` (DESIGN.md section 4).

The block records what was decided and by what, so a release can be re-checked offline by anyone who holds the baseline release and the Delta:
  { schema "o3e.verification/1", status "ACCEPT", mechanism_digest, delta_digest, recipe_digest, baseline_manifest_digest, layered_core_digest,
    verdict_digest, stats {records, changed, covered_changed} }
CIRCULARITY RULE: the block lives inside the layered manifest, so the verdict cannot bind the manifest's own digest. It binds the CORE digest = canonical
digest of the manifest WITHOUT the `verification` key; `attach` writes a new release directory whose name is the digest of the manifest WITH the block.
The block is unsigned (threat model: DESIGN.md section 10): it detects staleness and accidents (changed verifier, baseline, Delta, products), not forgery."""
from __future__ import annotations

import os
import shutil
from dataclasses import dataclass, field
from pathlib import Path

from .. import canon
from . import admission, cache as CA, compare as C, recipe, release as R
from .delta import Delta

SCHEMA = "o3e.verification/1"
KEYS = {"schema", "status", "mechanism_digest", "delta_digest", "recipe_digest", "baseline_manifest_digest", "layered_core_digest", "verdict_digest", "stats"}


class BlockError(ValueError):
    pass


def make_block(verdict, delta: Delta, r0: R.Release, r1: R.Release) -> dict:
    if verdict.status != "ACCEPT":
        raise BlockError("a verification block records an ACCEPT verdict only")
    rec = verdict.to_record(False)
    return {"schema": SCHEMA, "status": "ACCEPT", "mechanism_digest": rec["mechanism"], "delta_digest": delta.digest(), "recipe_digest": delta.baseline_recipe,
            "baseline_manifest_digest": r0.manifest_digest, "layered_core_digest": r1.manifest_core_digest, "verdict_digest": rec["digest"],
            "stats": {k: verdict.stats[k] for k in ("records", "changed", "covered_changed")}}


def check_block(b) -> None:
    if not isinstance(b, dict) or set(b) != KEYS or b["schema"] != SCHEMA or b["status"] != "ACCEPT":
        raise BlockError("not an o3e.verification/1 ACCEPT block (exact key set required)")
    for k in KEYS - {"schema", "status", "stats"}:
        if not isinstance(b[k], str) or not b[k]:
            raise BlockError(f"{k} must be a non-empty string")
    st = b["stats"]
    if not isinstance(st, dict) or set(st) != {"records", "changed", "covered_changed"} or not all(type(v) is int and v >= 0 for v in st.values()):
        raise BlockError("stats must be the three non-negative counters records/changed/covered_changed")


def attach(layered_dir, block: dict, dest_root) -> Path:
    """write a copy of the layered release with the block in its manifest under dest_root/<new manifest digest>; products are hard-linked.
    The block must be the one made for THIS manifest (layered_core_digest is asserted, L5), and the release is staged in a temporary sibling and renamed into
    place: a crash leaves a `.tmp-*` directory, never a digest-named directory without a manifest."""
    import json
    import uuid
    src, dest_root = Path(layered_dir), Path(dest_root)
    check_block(block)
    mb0 = (src / "manifest.json").read_bytes()
    m = json.loads(mb0)
    core = canon.digest_obj({k: v for k, v in m.items() if k != "verification"})
    if block["layered_core_digest"] != core:
        raise BlockError(f"the block was made for another layered manifest (core {block['layered_core_digest']}, this one {core})")
    m["verification"] = block
    mb = canon.canonical_bytes(m)
    dest = dest_root / canon.hex_of(canon.digest_bytes(mb))
    if dest.exists():
        raise FileExistsError(dest)
    dest_root.mkdir(parents=True, exist_ok=True)
    tmp = dest_root / f".tmp-{uuid.uuid4().hex}"
    tmp.mkdir()
    try:
        for n in sorted(set(m["products"]) | {"ledger.json"}):
            try:
                os.link(src / n, tmp / n)
            except OSError:
                shutil.copyfile(src / n, tmp / n)
        (tmp / "manifest.json").write_bytes(mb)
        os.rename(tmp, dest)
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    return dest


@dataclass
class Recheck:
    status: str                      # OK | NO_BLOCK | BLOCK_INVALID | STALE_MECHANISM | BASELINE_MISMATCH | DELTA_MISMATCH | RECIPE_MISMATCH | CORE_MISMATCH | VERDICT_MISMATCH | NOT_ACCEPT
    detail: str = ""
    recomputed: dict = field(default_factory=dict)

    @property
    def ok(self):
        return self.status == "OK"


def recheck(layered_dir, baseline_dir, delta: Delta, cache_dir=None, layer_ops=None) -> Recheck:
    """re-run the comparison offline and compare with the stored block. Order: the cheap binding checks first, then the recomputed verdict."""
    try:
        r1 = R.load_release(layered_dir) if cache_dir is None else CA.load(layered_dir, cache_dir)
        r0 = R.load_release(baseline_dir) if cache_dir is None else CA.load(baseline_dir, cache_dir)
    except R.ReleaseRefusal as e:
        return Recheck("BLOCK_INVALID" if e.code == "MANIFEST_KEYS" else "NOT_ACCEPT", f"{e.code}: {e}")
    b = r1.verification
    if b is None:
        return Recheck("NO_BLOCK", "the release has no verification block")
    try:
        check_block(b)
    except BlockError as e:
        return Recheck("BLOCK_INVALID", str(e))
    if b["baseline_manifest_digest"] != r0.manifest_digest:
        return Recheck("BASELINE_MISMATCH", f"block names baseline {b['baseline_manifest_digest']}, given {r0.manifest_digest}")
    if b["delta_digest"] != delta.digest():
        return Recheck("DELTA_MISMATCH", f"block names Delta {b['delta_digest']}, given {delta.digest()}")
    if b["recipe_digest"] != recipe.digest() or delta.baseline_recipe != b["recipe_digest"]:
        return Recheck("RECIPE_MISMATCH", f"block recipe {b['recipe_digest']}, live recipe {recipe.digest()}, Delta recipe {delta.baseline_recipe}")
    if b["layered_core_digest"] != r1.manifest_core_digest:
        return Recheck("CORE_MISMATCH", "the layered manifest (without the block) is not the one the verdict was made for")
    v = C.verify(r0, r1, delta, layer_ops=layer_ops)
    rec = v.to_record(False)
    out = {"status": v.status, "verdict_digest": rec["digest"], "mechanism": rec["mechanism"]}
    if v.status != "ACCEPT":
        return Recheck("NOT_ACCEPT", f"recomputed verdict is {v.status} ({len(v.violations)} violations)", out)
    if b["mechanism_digest"] != admission.mechanism_digest():
        return Recheck("STALE_MECHANISM", "the verdict was made by other verifier code; recomputed under the live mechanism it is ACCEPT "
                       f"(live {out['verdict_digest']}, stored {b['verdict_digest']})", out)
    if b["verdict_digest"] != rec["digest"]:
        return Recheck("VERDICT_MISMATCH", f"recomputed verdict digest {rec['digest']} != stored {b['verdict_digest']}", out)
    return Recheck("OK", "recomputed verdict equals the stored one", out)
