"""Action cache, manifest, release publication and stale/corruption detection.

Action key = digest(action name, builder version, compiler version, tool versions, declared input digests). A cached
action is reused only if its result blob still re-hashes to the recorded digest. No timestamps or mtimes are used.
An optional per-call `variant` (the engine that produces/verifies the result) keys a separate cache entry without
changing the action key recorded in manifests (RUST-3b).
"""
from __future__ import annotations

import json
import platform
import shutil
import sys
import uuid
from pathlib import Path

import numpy as np

from . import COMPILER_VERSION, canon
from .store import CAS, StoreError, atomic_write_bytes, mkdirs, publish_dir


def tool_versions() -> dict:
    import pyarrow       # BIN-1: features.arrow bytes are produced by the Arrow IPC writer
    return {"python": platform.python_implementation() + "-" + platform.python_version(),
            "numpy": np.__version__, "pyarrow": pyarrow.__version__, "byteorder": sys.byteorder}


class Builder:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.cas = CAS(self.root)
        self.actions_dir = self.root / "cache" / "actions"
        self.executed: list[str] = []
        self.skipped: list[str] = []
        self.tools = tool_versions()

    def action_key(self, name: str, builder_version: str, inputs) -> str:
        return canon.digest_obj({"schema": "o3e.action", "schema_version": 1, "name": name,
                                 "builder": builder_version, "compiler": COMPILER_VERSION, "tools": self.tools,
                                 "inputs": inputs})

    def run(self, name: str, builder_version: str, inputs, fn, variant=None) -> tuple:
        """Return (result digest, action key). fn() -> bytes is called only on a cache miss.
        variant (RUST-3b): identity of HOW the result is produced when that may differ from the default (e.g. the
        ownership gate engine, native_bridge.Engine.variant()). It selects a separate cache entry but does NOT enter the
        returned action key, which is recorded in the manifest: release bytes do not depend on the engine (the engines
        must produce identical bytes; shadow verifies it). variant None = the legacy entry, byte-identical."""
        key = self.action_key(name, builder_version, inputs)
        ckey = key if variant is None else canon.digest_obj({"schema": "o3e.action-variant", "schema_version": 1,
                                                             "key": key, "variant": variant})
        entry = self.actions_dir / f"{canon.hex_of(ckey)}.json"
        if entry.exists():
            try:
                rec = json.loads(entry.read_bytes())
                if isinstance(rec, dict) and rec.get("key") == key and rec.get("name") == name and \
                        rec.get("variant") == variant and \
                        isinstance(rec.get("digest"), str) and isinstance(rec.get("size"), int) and \
                        self.cas.verify(rec["digest"]) and self.cas.path(rec["digest"]).stat().st_size == rec["size"]:
                    self.skipped.append(name)
                    return rec["digest"], key
            except (ValueError, OSError, canon.CanonicalError):
                pass  # unreadable/malformed entry: treat as miss and overwrite atomically
        data = fn()
        digest = self.cas.put(data)
        rec = {"key": key, "name": name, "digest": digest, "size": len(data)}
        if variant is not None:
            rec["variant"] = variant
        atomic_write_bytes(entry, canon.canonical_bytes(rec))
        self.executed.append(name)
        return digest, key


RELEASE_FILES = ("features.arrow", "ownership.json", "provenance.json", "visual.glb", "collision.o3col")
GENERATION_FILES = RELEASE_FILES + ("manifest.json", "ledger.json")
# M3-V (compiler/real/DESIGN_M3V.md): optional product GROUP, all-or-none, emitted when a region enables instances.
OPTIONAL_RELEASE_FILES = ("assets.glb", "instances.arrow", "materials.json")
# INT-3 (compiler/real/DESIGN_INT3.md): derived VISUAL-ONLY / semantic products, one single-file group each.
MARKINGS_FILES = ("markings.json",)
BRIDGE_RECORD_FILES = ("bridges.json",)
OPTIONAL_GROUPS = (OPTIONAL_RELEASE_FILES, MARKINGS_FILES, BRIDGE_RECORD_FILES)
# manifest config.derived_products key -> the product group it enables (INT-3b F5: ONE table; release_integrity,
# the pipeline and the validators agree through it)
DERIVED_PRODUCT_GROUPS = {"markings": MARKINGS_FILES, "bridge_records": BRIDGE_RECORD_FILES}


def admissible_product_sets() -> tuple:
    """Base products + any union of whole optional groups (each group all-or-none)."""
    out = []
    for mask in range(1 << len(OPTIONAL_GROUPS)):
        extra = tuple(n for i, g in enumerate(OPTIONAL_GROUPS) if mask >> i & 1 for n in g)
        out.append(frozenset(RELEASE_FILES + extra))
    return tuple(out)

# Test-only crash injection (in-process model test): called with "staged", "published", "committed", "switched".
_CRASH_HOOK = None


def _crash_point(name: str):
    if _CRASH_HOOK is not None:
        _CRASH_HOOK(name)


def stage_ledger_identity(manifest: dict, ledger) -> bytes:
    """set manifest.identity.ledger from the ledger snapshot (what commit_generation publishes) and return the snapshot bytes; idempotent. The V5 verification
    gate calls it BEFORE the commit so that the manifest it verifies is byte-for-byte the manifest the commit publishes (plus the verification block)."""
    lbytes = ledger.canonical_bytes()
    manifest["identity"]["ledger"] = {"digest": canon.digest_bytes(lbytes), "size": len(lbytes), "head": ledger.head, "next_serial": ledger.next_serial}
    return lbytes


def commit_generation(builder: Builder, manifest: dict, ledger, parent=...) -> str:
    """Publish products + manifest + ledger snapshot as one release directory, then store an immutable commit object
    and switch CURRENT to it (THE commit point; compiler/ADR-reassessment.md section 2). Returns the manifest hex.
    parent: the commit the ledger descends from (default: the one CURRENT names). Caller holds the output lock.
    Write order: release dir -> CAS copies of ledger + manifest -> commit object (CAS, commits/ index) -> CURRENT.
    Nothing outside tmp/ is written before the release directory is published (no evidence on early crash)."""
    from .workspace import RELEASE_NAME_RE, load_commit, new_commit_record, read_ref, store_commit, write_ref
    root = builder.root
    if parent is ...:
        parent = read_ref(root)
    lbytes = stage_ledger_identity(manifest, ledger)
    mbytes = canon.canonical_bytes(manifest)
    mhex = canon.hex_of(canon.digest_bytes(mbytes))
    rels = root / "releases"
    corrupt = []
    target = None
    for n in range(0, 1000):                        # first existing valid copy, else first free name
        name = mhex if n == 0 else f"{mhex}~{n}"
        d = rels / name
        if not d.exists():
            if target is None:
                target = d
            break
        if verify_release(d)["status"] == "OK":
            target = d
            break
        corrupt.append(d)
    if target is None:
        raise StoreError("too many corrupt copies of one release")
    assert RELEASE_NAME_RE.fullmatch(target.name)
    rec = new_commit_record(root, ledger, target.name, "sha256:" + mhex, parent)    # validated before any write
    if parent is not None and target.exists():
        pc = load_commit(root, parent)
        keys = ("release", "manifest", "ledger", "ledger_head", "next_serial")
        if all(getattr(pc, k) == rec[k] for k in keys):
            return mhex                              # warm no-op: CURRENT already commits exactly this generation
    if not target.exists():
        staging = root / "tmp" / f"release-{uuid.uuid4().hex}"
        mkdirs(staging)
        for fname in sorted(manifest["products"]):
            (staging / fname).write_bytes(builder.cas.get(manifest["products"][fname]["digest"]))
        (staging / "ledger.json").write_bytes(lbytes)
        (staging / "manifest.json").write_bytes(mbytes)
        _crash_point("staged")
        publish_dir(staging, target)
    _crash_point("published")
    builder.cas.put(lbytes)                         # copies: startup survives a damaged release directory
    builder.cas.put(mbytes)
    cdig = store_commit(root, rec)
    _crash_point("committed")
    write_ref(root, cdig)                           # THE commit point
    _crash_point("switched")
    for d in corrupt:                                # only after CURRENT has moved off them: never a live path
        q = root / "quarantine" / f"{d.name}-{uuid.uuid4().hex}"
        mkdirs(q.parent)
        d.rename(q)
    return mhex


def _problems_manifest(manifest) -> list:
    if not isinstance(manifest, dict) or manifest.get("schema") != "o3e.manifest":
        return ["manifest is not an o3e.manifest object"]
    prods = manifest.get("products")
    if not isinstance(prods, dict) or frozenset(prods) not in admissible_product_sets():
        return [f"manifest product set {sorted(prods) if isinstance(prods, dict) else type(prods).__name__} "
                f"!= {sorted(RELEASE_FILES)} (optionally + whole groups of {[list(g) for g in OPTIONAL_GROUPS]})"]
    out = []
    for n, p in sorted(prods.items()):
        if not isinstance(p, dict) or not isinstance(p.get("digest"), str) or type(p.get("size")) is not int:
            out.append(f"{n}: malformed product entry")
    led = manifest.get("identity", {}).get("ledger") if isinstance(manifest.get("identity"), dict) else None
    if not isinstance(led, dict) or not isinstance(led.get("digest"), str) or type(led.get("size")) is not int:
        out.append("identity.ledger entry missing or malformed")
    return out


def verify_release(rel_dir: Path) -> dict:
    """Integrity only: name == manifest digest (optionally ~n copy suffix); manifest shape and EXACT product set;
    every product and the ledger snapshot re-hash to the manifest. Never raises on bad content: returns CORRUPT."""
    from .workspace import RELEASE_NAME_RE
    rel_dir = Path(rel_dir)
    m = RELEASE_NAME_RE.fullmatch(rel_dir.name)
    if not m:
        return {"status": "CORRUPT", "problems": ["release directory name is not a manifest digest"]}
    try:
        mbytes = (rel_dir / "manifest.json").read_bytes()
        manifest = json.loads(mbytes)
    except (OSError, ValueError) as e:
        return {"status": "CORRUPT", "problems": [f"manifest unreadable: {e}"]}
    problems = []
    if canon.hex_of(canon.digest_bytes(mbytes)) != m.group(1):
        problems.append("manifest digest does not match release directory name")
    shape = _problems_manifest(manifest)
    if shape:
        return {"status": "CORRUPT", "problems": problems + shape}
    try:
        present = sorted(p.name for p in rel_dir.iterdir())
    except OSError as e:
        return {"status": "CORRUPT", "problems": problems + [f"release unreadable: {e}"]}
    want = sorted(set(GENERATION_FILES) | set(manifest["products"]))
    if present != want:
        problems.append(f"release file set {present} != {want}")
    entries = dict(manifest["products"])
    entries["ledger.json"] = manifest["identity"]["ledger"]
    for fname, p in sorted(entries.items()):
        try:
            data = (rel_dir / fname).read_bytes()
        except OSError:
            problems.append(f"{fname}: missing")
            continue
        if canon.digest_bytes(data) != p["digest"] or len(data) != p["size"]:
            problems.append(f"{fname}: digest/size mismatch")
    return {"status": "CORRUPT" if problems else "OK", "problems": problems, "manifest": manifest}


def current_release(root: Path):
    """Directory of the committed generation, or None (no CURRENT, or a malformed/unverifiable reference)."""
    from .workspace import read_current, release_dir
    try:
        cur = read_current(root)
    except StoreError:
        return None
    return None if cur is None else release_dir(root, cur)


def check_stale(manifest: dict, current_inputs: dict) -> list:
    """Compare a manifest's dependency identity with the current one. Returns a list of differences."""
    diffs = []
    for k in ("compiler", "tools", "adapter", "inputs", "builders", "config"):
        if manifest.get(k) != current_inputs.get(k):
            diffs.append(k)
    return diffs


def clean_tmp(root: Path):
    t = Path(root) / "tmp"
    if t.exists():
        shutil.rmtree(t)
