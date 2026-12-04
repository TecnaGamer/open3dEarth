"""Workspace state: content-addressed commit objects + ONE reference (M0-S1; compiler/ADR-reassessment.md section 2).

Invariants
  S1  Exactly one durable fact defines committed state: CURRENT = {schema o3e.ref/1, commit: <digest>} names an
      immutable, canonical commit object {schema o3e.commit/1, authority, generation, parent, release, manifest,
      ledger, ledger_head, next_serial}. Commit objects live in the CAS and in the commits/ index (same bytes, name =
      digest). Releases, ledger snapshots and manifests are content-addressed data reachable from a commit.
  S2  The allocation high-water mark (HWM) is monotone: allocation always starts at max(ledger.next_serial, HWM),
      where HWM = max next_serial claimed by any commit object, release/quarantined manifest or ledger snapshot
      present (claims are counted even when unverified: a claim can only burn serials, never reissue them). Raising
      the start is logged as a RESERVE ledger event.

Write order (build.commit_generation): release dir -> ledger + manifest CAS copies -> commit object (CAS, then
commits/ index) -> CURRENT (THE switch). A crash before the release dir is published leaves no evidence; any later
crash leaves evidence and costs serials, never reuses them.

Startup (load_ledger, used by every compile; read_current, used by verify): CURRENT -> commit object (rehash) ->
manifest (CAS or release dir, rehash) whose identity.ledger {digest, head, next_serial} must equal the commit's ->
ledger replay whose head and next_serial must equal the commit's. Every mismatch fails closed (review-2 I). Missing
CURRENT with ANY evidence present -> refuse (LEDGER_LOST; review-2 F); there is no initialization marker.
Two verified commits with the same generation -> FORK_DETECTED.

recover: default rolls forward to the highest-generation verifiable commit (ref write only). An explicit --release /
--commit selection appends a RECOVER event (next_serial := HWM, abandoned branch IDs tombstoned with their aliases)
and publishes a new generation with the selected products (review-2 A). A rollback that keeps old IDs reusable is a
new authority (fork), never the same one.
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
HEX_RE = re.compile(r"^[0-9a-f]{64}$")
REF_SCHEMA = "o3e.ref"
COMMIT_SCHEMA = "o3e.commit"
COMMIT_FIELDS = ("authority", "generation", "parent", "release", "manifest", "ledger", "ledger_head", "next_serial")
_LEDGER_TAIL = re.compile(rb'"next_serial":(\d+),"schema":"o3e\.identity_ledger","schema_version":1}\Z')
_AUTH_HEAD = re.compile(rb'^\{"authority":"([a-z0-9.\-]{1,64})",')


@dataclass(frozen=True)
class Commit:
    digest: str
    authority: str
    generation: int
    parent: object            # digest str or None (first commit of this authority's chain)
    release: str              # release directory name (manifest hex, optional ~n copy suffix)
    manifest: str
    ledger: str
    ledger_head: str
    next_serial: int

    def record(self) -> dict:
        return commit_record(**{k: getattr(self, k) for k in COMMIT_FIELDS})


CurrentRecord = Commit        # compat name (M0-fix); fields release/manifest/ledger keep their meaning


def commit_record(authority, generation, parent, release, manifest, ledger, ledger_head, next_serial) -> dict:
    return {"schema": COMMIT_SCHEMA, "schema_version": 1, "authority": authority, "generation": generation,
            "parent": parent, "release": release, "manifest": manifest, "ledger": ledger,
            "ledger_head": ledger_head, "next_serial": next_serial}


def parse_commit(data: bytes, digest: str) -> Commit:
    if canon.digest_bytes(data) != digest:
        raise StoreError(f"commit object {digest} corrupt (digest mismatch)")
    try:
        r = json.loads(data)
    except ValueError:
        raise StoreError(f"commit object {digest} unreadable") from None
    if not isinstance(r, dict) or set(r) != set(COMMIT_FIELDS) | {"schema", "schema_version"} or \
            r["schema"] != COMMIT_SCHEMA or r["schema_version"] != 1 or canon.canonical_bytes(r) != data:
        raise StoreError(f"commit object {digest} malformed")
    ok = (isinstance(r["authority"], str) and type(r["generation"]) is int and r["generation"] >= 1 and
          (r["parent"] is None or (isinstance(r["parent"], str) and DIGEST_RE.fullmatch(r["parent"]))) and
          isinstance(r["release"], str) and RELEASE_NAME_RE.fullmatch(r["release"]) and
          all(isinstance(r[k], str) and DIGEST_RE.fullmatch(r[k]) for k in ("manifest", "ledger", "ledger_head")) and
          type(r["next_serial"]) is int and r["next_serial"] >= 1)
    if not ok or r["manifest"] != "sha256:" + RELEASE_NAME_RE.fullmatch(r["release"]).group(1):
        raise StoreError(f"commit object {digest} has invalid fields")
    return Commit(digest, **{k: r[k] for k in COMMIT_FIELDS})


# ---- the reference -----------------------------------------------------------------------------------------------
def parse_ref(data: bytes) -> str:
    try:
        r = json.loads(data)
    except ValueError:
        raise StoreError("CURRENT is malformed (not a reference)") from None
    if isinstance(r, dict) and r.get("schema") == "o3e.current":
        raise StoreError("LEGACY_POINTER: CURRENT uses the pre-commit-object format (o3e.current/1); run "
                         "`compiler recover --out <dir> --release <name>` to create a commit object")
    if not isinstance(r, dict) or set(r) != {"schema", "schema_version", "commit"} or r["schema"] != REF_SCHEMA or \
            r["schema_version"] != 1 or not isinstance(r["commit"], str) or not DIGEST_RE.fullmatch(r["commit"]):
        raise StoreError("CURRENT is malformed (wrong schema/fields)")
    if canon.canonical_bytes(r) != data:
        raise StoreError("CURRENT is not canonical")
    return r["commit"]


def read_ref(root: Path):
    try:
        data = (Path(root) / "CURRENT").read_bytes()
    except FileNotFoundError:
        return None
    return parse_ref(data)


def write_ref(root: Path, commit_digest: str):
    atomic_write_bytes(Path(root) / "CURRENT", canon.canonical_bytes(
        {"schema": REF_SCHEMA, "schema_version": 1, "commit": commit_digest}))


# ---- commit objects ----------------------------------------------------------------------------------------------
def _index(root) -> Path:
    return Path(root) / "commits"


def store_commit(root: Path, rec: dict) -> str:
    data = canon.canonical_bytes(rec)
    d = CAS(root).put(data)
    atomic_write_bytes(_index(root) / canon.hex_of(d), data)
    return d


def load_commit(root: Path, digest: str) -> Commit:
    """From the CAS, else the commits/ index (either copy must re-hash). StoreError if neither verifies."""
    root = Path(root)
    for p in (CAS(root).path(digest), _index(root) / canon.hex_of(digest)):
        try:
            data = p.read_bytes()
        except OSError:
            continue
        if canon.digest_bytes(data) == digest:
            return parse_commit(data, digest)
    raise StoreError(f"LEDGER_LOST: commit object {digest} named by CURRENT is missing or corrupt; run "
                     "`compiler recover --out <dir>` (roll forward) or select a release explicitly")


def release_dir(root: Path, cur) -> Path:
    return Path(root) / "releases" / cur.release


def _verified_bytes(root: Path, digest: str, fallback: Path):
    cas = CAS(root)
    if cas.verify(digest):
        return cas.get(digest)
    try:
        b = fallback.read_bytes()
    except OSError:
        return None
    return b if canon.digest_bytes(b) == digest else None


def _binding_problem(manifest_bytes: bytes, c: Commit):
    try:
        m = json.loads(manifest_bytes)
        idn = m["identity"]
        led = idn["ledger"]
        got = (led["digest"], led["head"], led["next_serial"], idn["namespace"])
    except (ValueError, KeyError, TypeError):
        return "manifest has no identity.ledger binding"
    want = (c.ledger, c.ledger_head, c.next_serial, c.authority)
    if got != want:
        return f"manifest identity binding {got} != commit {want}"
    return None


def read_current(root: Path):
    """The committed generation (a verified Commit), or None if there is no CURRENT. A malformed or legacy
    reference, a missing/corrupt commit object, or a manifest whose ledger binding disagrees with the commit raises
    StoreError (review-2 I). If the manifest is unavailable the commit is returned and release verification reports
    the damage."""
    root = Path(root)
    ref = read_ref(root)
    if ref is None:
        return None
    c = load_commit(root, ref)
    mb = _verified_bytes(root, c.manifest, release_dir(root, c) / "manifest.json")
    if mb is not None:
        prob = _binding_problem(mb, c)
        if prob:
            raise StoreError(f"REF_MISMATCH: {prob}")
    return c


def check_commit(root: Path, c: Commit, authority: str) -> IdentityLedger:
    """Full startup check of one commit: authority, manifest binding, ledger replay == commit. Fails closed."""
    root = Path(root)
    if c.authority != authority:
        raise IdentityError(f"commit authority {c.authority!r} != requested {authority!r}")
    mb = _verified_bytes(root, c.manifest, release_dir(root, c) / "manifest.json")
    if mb is None:
        raise IdentityError(f"LEDGER_LOST: manifest {c.manifest} of commit {c.digest} is missing or corrupt in both "
                            "the CAS and the release directory")
    prob = _binding_problem(mb, c)
    if prob:
        raise IdentityError(f"REF_MISMATCH: {prob}")
    led = ledger_of(root, c, authority)
    if led.head != c.ledger_head or led.next_serial != c.next_serial:
        raise IdentityError("REF_MISMATCH: replayed ledger head/next_serial differ from the commit object")
    return led


def ledger_of(root: Path, cur, authority: str) -> IdentityLedger:
    data = _verified_bytes(root, cur.ledger, release_dir(root, cur) / "ledger.json")
    if data is None:
        raise IdentityError(f"LEDGER_LOST: ledger snapshot {cur.ledger} is missing or corrupt in both the CAS and the "
                            "release directory; recover from another commit or release")
    led = IdentityLedger.from_bytes(data)
    if led.authority != authority:
        raise IdentityError(f"ledger authority {led.authority!r} != requested {authority!r}")
    return led


# ---- evidence and the high-water mark ----------------------------------------------------------------------------
@dataclass
class Evidence:
    any: bool                 # any commit, manifest, release or ledger snapshot exists (= workspace initialized)
    hwm: int                  # max next_serial claimed for the authority (>= 1)
    max_generation: int       # max generation claimed by any commit object (0 if none)
    commits: dict             # digest -> Commit (verified copies only)
    ledgers: list             # paths of ledger snapshots (for tombstones on explicit recovery)


def _head_tail(p: Path, n_head: int = 96, n_tail: int = 160):
    """First and last bytes of a file without reading the middle (ledger snapshots are large). data is the whole
    content when the file is small enough to have been read entirely, else None."""
    with open(p, "rb") as f:
        head = f.read(n_head)
        if len(head) < n_head or not head.startswith(b'{"authority":'):
            return head, head, head
        size = f.seek(0, 2)
        if size <= n_head + n_tail:
            f.seek(0)
            data = f.read()
            return data[:n_head], data[-n_tail:], data
        f.seek(size - n_tail)
        return head, f.read(), None


def _claim_ledger_bytes(data: bytes, authority: str):
    m, t = _AUTH_HEAD.match(data[:96]), _LEDGER_TAIL.search(data[-160:])
    if m and t and m.group(1).decode() == authority:
        return int(t.group(1))
    return None


def scan(root: Path, authority: str) -> Evidence:
    """Every place a serial can be claimed: commit objects (commits/ index + CAS), CAS ledger snapshots, release and
    quarantined directories (manifest + ledger.json). tmp/ is scratch and never evidence."""
    root = Path(root)
    ev = Evidence(False, 1, 0, {}, [])

    def claim_commit(data: bytes, digest=None):
        try:
            r = json.loads(data)
        except ValueError:
            return
        if not isinstance(r, dict) or r.get("schema") != COMMIT_SCHEMA:
            return
        if type(r.get("generation")) is int:
            ev.max_generation = max(ev.max_generation, r["generation"])
        if r.get("authority") == authority and type(r.get("next_serial")) is int:
            ev.hwm = max(ev.hwm, r["next_serial"])
        if digest is not None and digest not in ev.commits:
            try:
                ev.commits[digest] = parse_commit(data, digest)
            except StoreError:
                pass

    idx = _index(root)
    if idx.is_dir():
        for p in idx.iterdir():
            ev.any = True
            try:
                data = p.read_bytes()
            except OSError:
                continue
            claim_commit(data, "sha256:" + p.name if HEX_RE.fullmatch(p.name) else None)
    blobs = CAS(root).blobs
    if blobs.is_dir():
        for p in blobs.glob("??/*"):
            try:
                head, tail, data = _head_tail(p)
            except OSError:
                continue
            if not head.startswith(b'{"authority":'):
                continue
            if _LEDGER_TAIL.search(tail):                   # anchored at the end: cannot be faked by a reason
                ev.any = True
                ev.ledgers.append(p)
                n = _claim_ledger_bytes(head + tail, authority)
                if n is not None:
                    ev.hwm = max(ev.hwm, n)
            elif tail.endswith(b'"schema":"o3e.commit","schema_version":1}'):
                ev.any = True
                try:
                    data = data if data is not None else p.read_bytes()
                except OSError:
                    continue
                claim_commit(data, "sha256:" + p.name if HEX_RE.fullmatch(p.name) else None)
    for parent in (root / "releases", root / "quarantine"):
        if not parent.is_dir():
            continue
        for d in parent.iterdir():
            ev.any = True
            try:
                m = json.loads((d / "manifest.json").read_bytes())
                idn = m["identity"]
                if idn["namespace"] == authority and type(idn["ledger"]["next_serial"]) is int:
                    ev.hwm = max(ev.hwm, idn["ledger"]["next_serial"])
            except (OSError, ValueError, KeyError, TypeError):
                pass
            lp = d / "ledger.json"
            try:
                head, tail, _ = _head_tail(lp)
            except OSError:
                continue
            ev.ledgers.append(lp)
            n = _claim_ledger_bytes(head + tail, authority)
            if n is not None:
                ev.hwm = max(ev.hwm, n)
    return ev


def _forks(ev: Evidence) -> list:
    by_gen = {}
    for c in ev.commits.values():
        by_gen.setdefault(c.generation, set()).add(c.digest)
    return sorted((g, sorted(ds)) for g, ds in by_gen.items() if len(ds) > 1)


# ---- startup -----------------------------------------------------------------------------------------------------
def load_ledger(root: Path, authority: str):
    """Return (ledger, Commit|None) for a compile. Caller holds the output lock. The returned ledger already starts
    allocation at max(next_serial, HWM) (RESERVE event if raised)."""
    root = Path(root)
    if (root / "state" / "registry.json").exists():
        raise IdentityError("LEGACY_REGISTRY: workspace uses the pre-ledger registry; see ADR-identity.md "
                            "(migration via IdentityLedger.import_legacy or a fresh output directory)")
    ev = scan(root, authority)
    ref = read_ref(root)
    if ref is None:
        if ev.any:
            raise IdentityError("LEDGER_LOST: workspace has commit/release/ledger evidence but no CURRENT reference; "
                                "refusing to start a new identity genesis. Run `compiler recover --out <dir>` (roll "
                                "forward to the newest verifiable commit) or select one with --release.")
        return IdentityLedger(authority), None
    c = load_commit(root, ref)
    forks = _forks(ev)
    if forks:
        raise IdentityError(f"FORK_DETECTED: several commit objects share a generation: {forks}")
    led = check_commit(root, c, authority)
    if ev.hwm > led.next_serial:
        led.reserve(ev.hwm, reason=f"HWM: serials below {ev.hwm} are claimed by surviving commit/release/ledger "
                                   "evidence (interrupted or abandoned generations); never reissued")
    return led, c


def new_commit_record(root: Path, ledger: IdentityLedger, release: str, manifest_digest: str, parent) -> dict:
    """Validate that a new commit keeps every invariant, and return its record (not yet stored)."""
    root = Path(root)
    ev = scan(root, ledger.authority)
    if ledger.next_serial < ev.hwm:
        raise IdentityError(f"HWM_DECREASE: ledger next_serial {ledger.next_serial} < workspace HWM {ev.hwm}")
    if parent is not None:
        pc = load_commit(root, parent)
        prevs = {e["prev"] for e in ledger.events}
        if pc.ledger_head != ledger.head and pc.ledger_head not in prevs:
            raise IdentityError("NOT_A_DESCENDANT: the new ledger does not extend the parent commit's ledger")
        if pc.next_serial > ledger.next_serial:
            raise IdentityError("HWM_DECREASE: ledger next_serial below the parent commit's")
    return commit_record(ledger.authority, ev.max_generation + 1, parent, release, manifest_digest,
                         canon.digest_bytes(ledger.canonical_bytes()), ledger.head, ledger.next_serial)


# ---- explicit recovery -------------------------------------------------------------------------------------------
def _tombstones(ev: Evidence, base: IdentityLedger, authority: str) -> list:
    out = {}
    for p in ev.ledgers:
        try:
            led = IdentityLedger.from_bytes(p.read_bytes())
        except (OSError, IdentityError):
            continue
        if led.authority != authority:
            continue
        for fid, e in led.entries.items():
            s = e["serial"]
            if s is not None and s >= base.next_serial and fid not in base.entries and fid not in out:
                al = sorted(e["aliases"]) or [tuple(a) for a in e.get("abandoned_aliases", [])]
                out[fid] = [fid, s, sorted(al)]
    return sorted(out.values(), key=lambda t: t[1])


def recover(root: Path, release_name: str = None, authority: str = "o3e-default", commit: str = None) -> dict:
    """Default (no selection): roll forward to the highest-generation verifiable commit (ref write only).
    Explicit selection (release name or commit digest): append RECOVER to the selected ledger (next_serial := HWM,
    abandoned IDs tombstoned) and publish it with the selected products as a new generation."""
    from .build import Builder, commit_generation, verify_release
    from .store import OutputLock, purge_tmp
    root = Path(root)
    with OutputLock(root):
        purge_tmp(root)
        ev = scan(root, authority)
        if release_name is None and commit is None:
            ok = []
            for c in ev.commits.values():
                try:
                    check_commit(root, c, authority)
                except (IdentityError, StoreError):
                    continue
                ok.append(c)
            if not ok:
                raise StoreError("NO_COMMIT: no verifiable commit object to roll forward to; select a release "
                                 "explicitly with --release <name> (its ledger is raised to the HWM)")
            top = max(c.generation for c in ok)
            best = [c for c in ok if c.generation == top]
            if len(best) > 1:
                raise IdentityError(f"FORK_DETECTED: verifiable commits {[c.digest for c in best]} share generation "
                                    f"{top}; select one explicitly with --commit")
            c = best[0]
            write_ref(root, c.digest)
            return {"status": "OK", "mode": "roll-forward", "commit": c.digest, "generation": c.generation,
                    "release": c.release, "ledger": c.ledger, "hwm": ev.hwm,
                    "release_integrity": verify_release(release_dir(root, c))["status"]}
        if commit is not None:
            if not isinstance(commit, str) or not DIGEST_RE.fullmatch(commit):
                raise StoreError(f"invalid commit digest {commit!r}")
            target = load_commit(root, commit)
            if release_name is not None and release_name != target.release:
                raise StoreError("--release and --commit name different releases")
            release_name = target.release
        if not RELEASE_NAME_RE.fullmatch(release_name):
            raise StoreError(f"invalid release name {release_name!r}")
        rel = root / "releases" / release_name
        integ = verify_release(rel)
        if integ["status"] != "OK":
            raise StoreError(f"release {release_name} failed verification: {integ['problems']}")
        if commit is None:                       # newest verifiable commit of this release, if any
            cands = []
            for c in ev.commits.values():
                if c.release == release_name:
                    try:
                        check_commit(root, c, authority)
                        cands.append(c)
                    except (IdentityError, StoreError):
                        pass
            target = max(cands, key=lambda c: c.generation) if cands else None
        if target is not None:
            base = check_commit(root, target, authority)
            parent, origin = target.digest, target.digest
        else:
            base = IdentityLedger.from_bytes((rel / "ledger.json").read_bytes())
            if base.authority != authority:
                raise IdentityError(f"ledger authority {base.authority!r} != requested {authority!r}")
            parent, origin = None, "release:" + release_name
        tombs = _tombstones(ev, base, authority)
        base.recover_from(origin, max(ev.hwm, base.next_serial), tombs,
                          reason="explicit recovery of an older generation: later serials burnt, abandoned IDs "
                                 "tombstoned")
        b = Builder(root)
        for fname, p in integ["manifest"]["products"].items():
            if not b.cas.verify(p["digest"]):
                b.cas.put((rel / fname).read_bytes())
        manifest = json.loads((rel / "manifest.json").read_bytes())
        mhex = commit_generation(b, manifest, base, parent=parent)
        purge_tmp(root)
        c = read_current(root)
        return {"status": "OK", "mode": "explicit", "selected": origin, "commit": c.digest, "generation": c.generation,
                "release": mhex, "ledger": c.ledger, "next_serial": c.next_serial, "tombstones": len(tombs)}
