"""Action cache, manifest, release publication and stale/corruption detection.

Action key = digest(action name, builder version, compiler version, tool versions, declared input digests). A cached
action is reused only if its result blob still re-hashes to the recorded digest. No timestamps or mtimes are used.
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
from .store import CAS, atomic_write_bytes, publish_dir


def tool_versions() -> dict:
    return {"python": platform.python_implementation() + "-" + platform.python_version(),
            "numpy": np.__version__, "byteorder": sys.byteorder}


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

    def run(self, name: str, builder_version: str, inputs, fn) -> tuple:
        """Return (result digest, action key). fn() -> bytes is called only on a cache miss."""
        key = self.action_key(name, builder_version, inputs)
        entry = self.actions_dir / f"{canon.hex_of(key)}.json"
        if entry.exists():
            try:
                rec = json.loads(entry.read_bytes())
                if rec.get("key") == key and self.cas.verify(rec["digest"]):
                    self.skipped.append(name)
                    return rec["digest"], key
            except (ValueError, KeyError):
                pass  # unreadable entry: treat as miss and overwrite atomically
        data = fn()
        digest = self.cas.put(data)
        atomic_write_bytes(entry, canon.canonical_bytes({"key": key, "name": name, "digest": digest,
                                                         "size": len(data)}))
        self.executed.append(name)
        return digest, key


RELEASE_FILES = ("features.json", "ownership.json", "provenance.json", "visual.glb", "collision.o3col")


def publish_release(builder: Builder, manifest: dict) -> str:
    """Write <root>/releases/<manifest hex>/ atomically, then move CURRENT. Returns the manifest hex."""
    mbytes = canon.canonical_bytes(manifest)
    mhex = canon.hex_of(canon.digest_bytes(mbytes))
    final = builder.root / "releases" / mhex
    if final.exists() and verify_release(final)["status"] != "OK":
        quarantine = builder.root / "quarantine" / f"{mhex}-{uuid.uuid4().hex}"
        quarantine.parent.mkdir(parents=True, exist_ok=True)
        final.rename(quarantine)
    if not final.exists():
        staging = builder.root / "tmp" / f"release-{uuid.uuid4().hex}"
        staging.mkdir(parents=True)
        for fname in RELEASE_FILES:
            (staging / fname).write_bytes(builder.cas.get(manifest["products"][fname]["digest"]))
        (staging / "manifest.json").write_bytes(mbytes)
        publish_dir(staging, final)
    atomic_write_bytes(builder.root / "CURRENT", (mhex + "\n").encode())
    return mhex


def verify_release(rel_dir: Path) -> dict:
    """Integrity only: manifest digest == directory name; every product re-hashes to the manifest digest."""
    problems = []
    try:
        mbytes = (rel_dir / "manifest.json").read_bytes()
        manifest = json.loads(mbytes)
    except (OSError, ValueError) as e:
        return {"status": "CORRUPT", "problems": [f"manifest unreadable: {e}"]}
    if canon.hex_of(canon.digest_bytes(mbytes)) != rel_dir.name:
        problems.append("manifest digest does not match release directory name")
    for fname, p in sorted(manifest.get("products", {}).items()):
        try:
            data = (rel_dir / fname).read_bytes()
        except OSError:
            problems.append(f"{fname}: missing")
            continue
        if canon.digest_bytes(data) != p["digest"] or len(data) != p["size"]:
            problems.append(f"{fname}: digest/size mismatch")
    return {"status": "CORRUPT" if problems else "OK", "problems": problems, "manifest": manifest}


def current_release(root: Path):
    cur = Path(root) / "CURRENT"
    if not cur.exists():
        return None
    return Path(root) / "releases" / cur.read_text().strip()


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
