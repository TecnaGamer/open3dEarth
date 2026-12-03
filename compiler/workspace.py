"""Workspace commit record: ONE atomic pointer (CURRENT) commits a complete generation = release directory + identity
ledger snapshot (see compiler/ADR-identity.md).

CURRENT (canonical JSON, schema o3e.current/1) = {release: <dir name>, manifest: <manifest digest>, ledger: <ledger
digest>}. The ledger snapshot is stored in the CAS and inside the release directory (ledger.json), and its digest is in
the manifest, so the release, the manifest and the identity state can never come from different generations.

Startup rule (fail closed): the authoritative ledger is the one named by CURRENT. A workspace is initialized once a
generation has been committed (state/workspace.json says so) or once any release directory exists without a pending
marker; an initialized workspace without a valid CURRENT refuses to compile (LEDGER_LOST) until an explicit
`recover` selects a verified release. Only a never-initialized workspace starts from the genesis ledger.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from . import canon
from .identity import IdentityError, IdentityLedger
from .store import CAS, StoreError, atomic_write_bytes

RELEASE_NAME_RE = re.compile(r"^([0-9a-f]{64})(~[0-9]{1,6})?$")
DIGEST_RE = re.compile(r"^sha256:[0-9a-f]{64}$")


@dataclass(frozen=True)
class CurrentRecord:
    release: str
    manifest: str
    ledger: str

    def to_bytes(self) -> bytes:
        return canon.canonical_bytes({"schema": "o3e.current", "schema_version": 1, "release": self.release,
                                      "manifest": self.manifest, "ledger": self.ledger})


def parse_current(data: bytes) -> CurrentRecord:
    try:
        r = json.loads(data)
    except ValueError:
        raise StoreError("CURRENT is malformed (not a commit record)") from None
    if not isinstance(r, dict) or set(r) != {"schema", "schema_version", "release", "manifest", "ledger"} or \
            r["schema"] != "o3e.current" or r["schema_version"] != 1:
        raise StoreError("CURRENT is malformed (wrong schema/fields)")
    rel, man, led = r["release"], r["manifest"], r["ledger"]
    if not all(isinstance(x, str) for x in (rel, man, led)):
        raise StoreError("CURRENT is malformed (non-string field)")
    m = RELEASE_NAME_RE.match(rel)
    if not m or not DIGEST_RE.match(man) or not DIGEST_RE.match(led) or man != "sha256:" + m.group(1):
        raise StoreError("CURRENT is malformed (bad release name or digest)")
    if canon.canonical_bytes(r) != data:
        raise StoreError("CURRENT is not canonical")
    return CurrentRecord(rel, man, led)


def read_current(root: Path):
    """The committed generation, or None if there is no CURRENT. Malformed CURRENT raises StoreError."""
    p = Path(root) / "CURRENT"
    try:
        data = p.read_bytes()
    except FileNotFoundError:
        return None
    return parse_current(data)


def release_dir(root: Path, cur: CurrentRecord) -> Path:
    return Path(root) / "releases" / cur.release


def write_current(root: Path, cur: CurrentRecord):
    atomic_write_bytes(Path(root) / "CURRENT", cur.to_bytes())


# ---- initialization marker -------------------------------------------------------------------------------------------
def _marker_path(root):
    return Path(root) / "state" / "workspace.json"


def read_marker(root: Path):
    p = _marker_path(root)
    try:
        r = json.loads(p.read_bytes())
    except FileNotFoundError:
        return None
    except ValueError:
        raise StoreError("state/workspace.json is malformed") from None
    if not isinstance(r, dict) or r.get("schema") != "o3e.workspace" or r.get("state") not in ("pending", "initialized"):
        raise StoreError("state/workspace.json is malformed")
    return r


def write_marker(root: Path, state: str, authority: str):
    atomic_write_bytes(_marker_path(root), canon.canonical_bytes(
        {"schema": "o3e.workspace", "schema_version": 1, "state": state, "authority": authority}))


def _has_releases(root: Path) -> bool:
    d = Path(root) / "releases"
    return d.is_dir() and any(d.iterdir())


def load_ledger(root: Path, authority: str):
    """Return (ledger, CurrentRecord|None) for a compile. Caller holds the output lock."""
    root = Path(root)
    cur = read_current(root)
    marker = read_marker(root)
    if cur is None:
        if (marker and marker["state"] == "initialized") or (marker is None and _has_releases(root)):
            raise IdentityError("LEDGER_LOST: initialized workspace has no CURRENT commit record; refusing to start "
                                "a new identity genesis. Run `compiler recover --out <dir> --release <name>` to select "
                                "a verified release (its ledger snapshot becomes authoritative).")
        if (root / "state" / "registry.json").exists():
            raise IdentityError("LEGACY_REGISTRY: workspace uses the pre-ledger registry; see ADR-identity.md "
                                "(migration via IdentityLedger.import_legacy or a fresh output directory)")
        if marker is None:
            write_marker(root, "pending", authority)
        return IdentityLedger(authority), None
    return ledger_of(root, cur, authority), cur


def ledger_of(root: Path, cur: CurrentRecord, authority: str) -> IdentityLedger:
    data = None
    cas = CAS(root)
    if cas.verify(cur.ledger):
        data = cas.get(cur.ledger)
    else:
        p = release_dir(root, cur) / "ledger.json"
        try:
            b = p.read_bytes()
            if canon.digest_bytes(b) == cur.ledger:
                data = b
        except OSError:
            pass
    if data is None:
        raise IdentityError(f"LEDGER_LOST: ledger snapshot {cur.ledger} named by CURRENT is missing or corrupt in both "
                            "the CAS and the release directory; recover from a backup or another release")
    led = IdentityLedger.from_bytes(data)
    if led.authority != authority:
        raise IdentityError(f"ledger authority {led.authority!r} != requested {authority!r}")
    return led


def recover(root: Path, release_name: str, authority: str) -> dict:
    """Explicitly select a verified release as the committed generation (its ledger becomes authoritative)."""
    from .build import verify_release
    from .store import OutputLock
    root = Path(root)
    with OutputLock(root):
        if not RELEASE_NAME_RE.match(release_name):
            raise StoreError(f"invalid release name {release_name!r}")
        rel = root / "releases" / release_name
        integ = verify_release(rel)
        if integ["status"] != "OK":
            raise StoreError(f"release {release_name} failed verification: {integ['problems']}")
        m = integ["manifest"]
        cur = CurrentRecord(release_name, "sha256:" + release_name.split("~")[0], m["identity"]["ledger"]["digest"])
        led = IdentityLedger.from_bytes((rel / "ledger.json").read_bytes())
        if led.authority != authority:
            raise IdentityError(f"ledger authority {led.authority!r} != requested {authority!r}")
        CAS(root).put((rel / "ledger.json").read_bytes())
        write_current(root, cur)
        write_marker(root, "initialized", authority)
        return {"status": "OK", "release": release_name, "ledger": cur.ledger}
