"""Persistent feature identity: the identity ledger is the ONLY authority for feature IDs (see compiler/ADR-identity.md).

The ledger is an append-only, hash-chained log of explicit identity DECISIONS. All state (entries, alias map,
selections, lineage, next serial) is derived by replaying it through one transition function, so a snapshot can never
disagree with the log, and live operations and replay obey the same rules.

* Feature IDs are opaque: fid = "f-<authority>-<serial>", serial allocated monotonically from 1 and recorded in an
  explicit CREATE / SPLIT / MERGE decision. Nothing about content, position, class, tile or source key enters an ID;
  a serial is never reused (retired IDs included).
* Source keys (source_id, external_key) are ALIASES. An alias is bound to at most one active feature. Retiring a
  feature releases its aliases; a released alias can only be bound again by an explicit decision (reuse_released).
* Several aliases may observe one feature; the canonical geometry is chosen by an explicit SELECT decision. Without
  one, reconciliation fails closed (UNRESOLVED_MULTI_OBSERVATION).
* Every operation is validated against the current state BEFORE any mutation (validate-then-mutate), so a rejected
  request leaves in-memory state and the persisted log unchanged. Replay uses the same validation.
* Reproducibility: same ledger checkpoint + same declared inputs => same IDs. A fresh workspace replays from genesis;
  unmatched source keys get CREATE decisions in sorted source-key order (never observation-content order).
"""
from __future__ import annotations

import copy
import re
from dataclasses import dataclass, field

from . import canon

LEDGER_SCHEMA = "o3e.identity_ledger"
AUTHORITY_RE = re.compile(r"^[a-z0-9][a-z0-9.]*(-[a-z0-9.]+)*$")
SERIAL_WIDTH = 10
EVENT_FIELDS = {"CREATE": {"fid", "serial", "aliases", "reuse_released"}, "ALIAS": {"fid", "alias", "reuse_released"},
                "RELEASE_ALIAS": {"alias"}, "MOVE_ALIAS": {"alias", "from", "to"}, "SELECT": {"fid", "alias"},
                "SPLIT": {"parent", "children", "released"}, "MERGE": {"parents", "child", "aliases", "select"},
                "RETIRE": {"fid", "released"}, "IMPORT": {"fid", "aliases"},
                # M0-S1: allocation high-water mark (ADR-reassessment section 2). RESERVE raises next_serial to the
                # workspace HWM before allocation; RECOVER records an explicit older-generation selection, raises
                # next_serial to the HWM and tombstones the abandoned branch's IDs (never reissued, never bound).
                "RESERVE": {"next_serial"}, "RECOVER": {"from_commit", "next_serial", "tombstones"}}
EVENT_TYPES = tuple(EVENT_FIELDS)


class IdentityError(ValueError):
    pass


def _alias(a) -> tuple:
    if not isinstance(a, (list, tuple)) or len(a) != 2 or not all(isinstance(x, str) and x for x in a):
        raise IdentityError(f"alias must be a (source_id, external_key) pair of non-empty strings, got {a!r}")
    return (a[0], a[1])


def _aliases(xs) -> list:
    out = [_alias(a) for a in xs]
    if len(set(out)) != len(out):
        raise IdentityError(f"duplicate alias in {out}")
    return sorted(out)


def _int(v, what) -> int:
    if type(v) is not int:                         # bool is an int subclass: True == 1 would alias serial 1
        raise IdentityError(f"{what} must be an int, got {type(v).__name__}")
    return v


def _bool(v, what) -> bool:
    if type(v) is not bool:
        raise IdentityError(f"{what} must be a bool, got {type(v).__name__}")
    return v


def _reason(r):
    if not isinstance(r, str) or not r.strip():
        raise IdentityError("every identity decision needs a non-empty reason")
    return r


@dataclass
class Reconciliation:
    assignment: dict                                   # observation_id -> fid
    geometry: dict                                     # fid -> Observation providing the canonical geometry
    supporting: dict = field(default_factory=dict)     # fid -> [Observation] (non-selected aliases), sorted by id
    created: list = field(default_factory=list)        # fids created by this reconciliation
    selection: dict = field(default_factory=dict)      # fid -> {"alias": [..], "seq": n} for multi-observation fids


class IdentityLedger:
    def __init__(self, authority: str = "o3e-default"):
        if not isinstance(authority, str) or not AUTHORITY_RE.fullmatch(authority) or len(authority) > 64:
            raise IdentityError(f"invalid identity authority {authority!r}")
        self.authority = authority
        self.events: list = []
        self.head = canon.digest_obj(["o3e.identity_ledger.genesis", authority])
        self.next_serial = 1
        self.entries: dict = {}       # fid -> {status, serial, aliases(set), selected, select_seq, predecessors, successors}
        self.aliases: dict = {}       # alias -> active fid
        self.released: set = set()    # aliases released by retirement/unalias (rebinding needs an explicit decision)

    # ---- identity format -------------------------------------------------------------------------------------
    def format_fid(self, serial: int) -> str:
        return f"f-{self.authority}-{serial:0{SERIAL_WIDTH}d}"

    @property
    def digest(self) -> str:
        return self.head

    def fid_of(self, alias):
        return self.aliases.get(_alias(alias))

    # ---- persistence -----------------------------------------------------------------------------------------
    def _record(self) -> dict:
        return {"schema": LEDGER_SCHEMA, "schema_version": 1, "authority": self.authority, "events": self.events,
                "head": self.head, "next_serial": self.next_serial}

    def to_record(self) -> dict:
        """A deep copy: callers can never alias committed events (review-2 G)."""
        return copy.deepcopy(self._record())

    def canonical_bytes(self) -> bytes:
        return canon.canonical_bytes(self._record())       # serialization never mutates

    @classmethod
    def from_record(cls, rec) -> "IdentityLedger":
        if not isinstance(rec, dict) or rec.get("schema") != LEDGER_SCHEMA:
            raise IdentityError("not an identity ledger record")
        try:
            rec = canon.migrate(rec)
        except canon.SchemaError as e:
            raise IdentityError(str(e)) from None
        led = cls(rec.get("authority"))
        evs = rec.get("events")
        if not isinstance(evs, list):
            raise IdentityError("ledger events must be a list")
        for i, ev in enumerate(evs):
            if not isinstance(ev, dict) or ev.get("seq") != i or ev.get("prev") != led.head:
                raise IdentityError(f"ledger event chain broken at seq {i}")
            body = {k: v for k, v in ev.items() if k not in ("seq", "prev")}
            led._commit(body, seq=i, prev=ev["prev"], expect=ev)
        if led.head != rec.get("head"):
            raise IdentityError("ledger head mismatch (truncated or tampered log)")
        if led.next_serial != rec.get("next_serial"):
            raise IdentityError("ledger next_serial mismatch")
        return led

    @classmethod
    def from_bytes(cls, data: bytes) -> "IdentityLedger":
        import json
        try:
            rec = json.loads(data)
        except ValueError as e:
            raise IdentityError(f"ledger unreadable: {e}") from None
        return cls.from_record(rec)

    def state_record(self) -> dict:
        """Derived state in canonical form (for tests/audit)."""
        return {"next_serial": self.next_serial,
                "entries": {f: {"status": e["status"], "serial": e["serial"], "aliases": sorted(map(list, e["aliases"])),
                                "selected": list(e["selected"]) if e["selected"] else None,
                                "predecessors": e["predecessors"], "successors": e["successors"]}
                            for f, e in sorted(self.entries.items())},
                "aliases": sorted([list(a), f] for a, f in self.aliases.items()),
                "released": sorted(map(list, self.released))}

    # ---- the single transition function ----------------------------------------------------------------------
    def _commit(self, body: dict, seq=None, prev=None, expect=None):
        """Validate `body` against the current state, then apply it. Raises IdentityError without mutating."""
        # deep copy: committed events never alias the caller's record (review-2 G)
        ev = copy.deepcopy(dict(body, seq=len(self.events) if seq is None else seq,
                                prev=self.head if prev is None else prev))
        try:
            evb = canon.canonical_bytes(ev)
            if expect is not None and evb != canon.canonical_bytes(expect):   # byte equality: True != 1
                raise IdentityError(f"malformed ledger event at seq {ev['seq']}")
        except canon.CanonicalError as e:
            raise IdentityError(f"non-canonical ledger event: {e}") from None
        try:
            plan = self._validate(ev)      # pure: raises or returns the plan; never mutates
        except (KeyError, TypeError, AttributeError) as e:
            raise IdentityError(f"malformed ledger event {ev.get('type')!r}: {type(e).__name__} {e}") from None
        self._apply(ev, plan)
        self.events.append(ev)
        self.head = canon.digest_obj(ev)

    def _active(self, fid) -> dict:
        e = self.entries.get(fid)
        if e is None:
            raise IdentityError(f"unknown feature {fid}")
        if e["status"] != "active":
            raise IdentityError(f"feature {fid} is {e['status']}")
        return e

    def _fresh(self, fid, serial, offset):
        _int(serial, "serial")
        if serial != self.next_serial + offset:
            raise IdentityError(f"serial {serial} is not the next serial {self.next_serial + offset}")
        if fid != self.format_fid(serial) or fid in self.entries:
            raise IdentityError(f"REUSED_ID or malformed fid {fid}")

    def _bindable(self, aliases, reuse):
        reuse = set(map(tuple, reuse))
        for a in aliases:
            if a in self.aliases:
                raise IdentityError(f"alias {a} already bound to {self.aliases[a]}")
            if a in self.released and a not in reuse:
                raise IdentityError(f"RELEASED_SOURCE_KEY: alias {a} was released; rebinding needs reuse_released")
        if not reuse <= set(aliases):
            raise IdentityError("reuse_released lists aliases that are not being bound")

    def _validate(self, ev: dict) -> dict:
        t = ev.get("type")
        if t not in EVENT_TYPES:
            raise IdentityError(f"unknown ledger event type {t!r}")
        if set(ev) != EVENT_FIELDS[t] | {"type", "reason", "seq", "prev"}:
            raise IdentityError(f"{t} event has fields {sorted(ev)}, expected {sorted(EVENT_FIELDS[t])}")
        _reason(ev.get("reason"))
        if t == "CREATE":
            al = _aliases(ev["aliases"])
            if al != [tuple(a) for a in ev["aliases"]]:
                raise IdentityError("CREATE aliases must be sorted")
            self._fresh(ev["fid"], ev["serial"], 0)
            if not isinstance(ev["reuse_released"], list):
                raise IdentityError("CREATE reuse_released must be a list of aliases")
            self._bindable(al, [_alias(a) for a in ev["reuse_released"]])
            return {"serials": 1}
        if t == "ALIAS":
            self._active(ev["fid"])
            a = _alias(ev["alias"])
            self._bindable([a], [a] if _bool(ev["reuse_released"], "ALIAS reuse_released") else [])
            return {}
        if t == "RELEASE_ALIAS":
            a = _alias(ev["alias"])
            if a not in self.aliases:
                raise IdentityError(f"alias {a} is not bound")
            return {}
        if t == "MOVE_ALIAS":
            a = _alias(ev["alias"])
            if a not in self.aliases or self.aliases[a] != ev["from"]:
                raise IdentityError(f"alias {a} is not bound to {ev['from']}")
            self._active(ev["to"])
            if ev["to"] == ev["from"]:
                raise IdentityError("MOVE_ALIAS to the same feature")
            return {}
        if t == "SELECT":
            e = self._active(ev["fid"])
            a = _alias(ev["alias"])
            if a not in e["aliases"]:
                raise IdentityError(f"SELECT alias {a} is not bound to {ev['fid']}")
            return {}
        if t == "SPLIT":
            pe = self._active(ev["parent"])
            kids = ev["children"]
            if not isinstance(kids, list) or len(kids) < 2:
                raise IdentityError("SPLIT needs at least two children")
            disposed = []
            for i, k in enumerate(kids):
                self._fresh(k["fid"], k["serial"], i)
                al = _aliases(k["aliases"])
                if al != [tuple(a) for a in k["aliases"]]:
                    raise IdentityError("SPLIT child aliases must be sorted")
                disposed += al
            disposed += _aliases(ev["released"])
            if sorted(disposed) != sorted(pe["aliases"]) or len(set(disposed)) != len(disposed):
                raise IdentityError("SPLIT must dispose every alias of the parent exactly once (child or released); "
                                    f"parent has {sorted(pe['aliases'])}, got {sorted(disposed)}")
            return {"serials": len(kids)}
        if t == "MERGE":
            ps = ev["parents"]
            if not isinstance(ps, list) or len(ps) < 2 or len(set(ps)) != len(ps) or ps != sorted(ps):
                raise IdentityError("MERGE needs at least two distinct parents (sorted)")
            union = []
            for p in ps:
                union += self._active(p)["aliases"]
            self._fresh(ev["child"]["fid"], ev["child"]["serial"], 0)
            if _aliases(ev["aliases"]) != sorted(union) or [tuple(a) for a in ev["aliases"]] != sorted(union):
                raise IdentityError("MERGE alias set must equal the union of the parents' aliases")
            if ev["select"] is not None and _alias(ev["select"]) not in union:
                raise IdentityError("MERGE select alias not among the merged aliases")
            return {"serials": 1}
        if t == "RETIRE":
            e = self._active(ev["fid"])
            if _aliases(ev["released"]) != sorted(e["aliases"]):
                raise IdentityError("RETIRE must release exactly the feature's aliases")
            return {}
        if t == "IMPORT":
            fid = ev["fid"]
            if not isinstance(fid, str) or not fid.startswith("f-") or fid in self.entries:
                raise IdentityError(f"REUSED_ID or malformed imported fid {fid!r}")
            if fid.startswith(f"f-{self.authority}-"):
                raise IdentityError("imported (legacy) IDs may not use this authority's serial namespace")
            self._bindable(_aliases(ev["aliases"]), [])
            return {}
        if t == "RESERVE":
            if _int(ev["next_serial"], "RESERVE next_serial") <= self.next_serial:
                raise IdentityError(f"RESERVE must raise next_serial above {self.next_serial}")
            return {"set_serial": ev["next_serial"]}
        if t == "RECOVER":
            if not isinstance(ev["from_commit"], str) or not ev["from_commit"]:
                raise IdentityError("RECOVER needs the selected commit (or release) reference")
            ns = _int(ev["next_serial"], "RECOVER next_serial")
            if ns < self.next_serial:
                raise IdentityError("RECOVER can never lower next_serial")
            tombs = ev["tombstones"]
            if not isinstance(tombs, list):
                raise IdentityError("RECOVER tombstones must be a list")
            seen = []
            for tb in tombs:
                if not isinstance(tb, list) or len(tb) != 3:
                    raise IdentityError("tombstone must be [fid, serial, aliases]")
                fid, s, al = tb
                _int(s, "tombstone serial")
                if not (self.next_serial <= s < ns) or fid != self.format_fid(s) or fid in self.entries:
                    raise IdentityError(f"tombstone {fid} not in the burnt serial range [{self.next_serial}, {ns})")
                if _aliases(al) != [tuple(a) for a in al]:
                    raise IdentityError("tombstone aliases must be sorted")
                seen.append(s)
            if seen != sorted(set(seen)):
                raise IdentityError("tombstones must be sorted by serial and unique")
            return {"set_serial": ns}
        raise AssertionError(t)

    def _new_entry(self, fid, serial, aliases, preds=()):
        self.entries[fid] = {"status": "active", "serial": serial, "aliases": set(), "selected": None,
                             "select_seq": None, "predecessors": sorted(preds), "successors": []}
        for a in aliases:
            self._bind(tuple(a), fid)

    def _bind(self, a, fid):
        self.released.discard(a)
        self.aliases[a] = fid
        self.entries[fid]["aliases"].add(a)

    def _unbind(self, a, release=True):
        fid = self.aliases.pop(a)
        e = self.entries[fid]
        e["aliases"].discard(a)
        if e["selected"] == a:
            e["selected"], e["select_seq"] = None, None
        if release:
            self.released.add(a)

    def _retire(self, fid, successors):
        e = self.entries[fid]
        for a in sorted(e["aliases"]):
            self._unbind(a)
        e["status"] = "retired"
        e["successors"] = sorted(successors)

    def _apply(self, ev: dict, plan: dict):
        t = ev["type"]
        if t == "CREATE":
            self._new_entry(ev["fid"], ev["serial"], ev["aliases"])
        elif t == "ALIAS":
            self._bind(_alias(ev["alias"]), ev["fid"])
        elif t == "RELEASE_ALIAS":
            self._unbind(_alias(ev["alias"]))
        elif t == "MOVE_ALIAS":
            a = _alias(ev["alias"])
            self._unbind(a, release=False)
            self._bind(a, ev["to"])
        elif t == "SELECT":
            e = self.entries[ev["fid"]]
            e["selected"], e["select_seq"] = _alias(ev["alias"]), ev["seq"]
        elif t == "SPLIT":
            parent = ev["parent"]
            moved = {tuple(a): k["fid"] for k in ev["children"] for a in k["aliases"]}
            for a in sorted(self.entries[parent]["aliases"]):
                self._unbind(a, release=a not in moved)
            for k in ev["children"]:
                self._new_entry(k["fid"], k["serial"], k["aliases"], preds=[parent])
            self._retire(parent, [k["fid"] for k in ev["children"]])
        elif t == "MERGE":
            child = ev["child"]["fid"]
            for p in ev["parents"]:
                for a in sorted(self.entries[p]["aliases"]):
                    self._unbind(a, release=False)
            self._new_entry(child, ev["child"]["serial"], ev["aliases"], preds=ev["parents"])
            for p in ev["parents"]:
                self._retire(p, [child])
            if ev["select"] is not None:
                self.entries[child]["selected"], self.entries[child]["select_seq"] = _alias(ev["select"]), ev["seq"]
        elif t == "RETIRE":
            self._retire(ev["fid"], [])
        elif t == "IMPORT":
            self.entries[ev["fid"]] = {"status": "active", "serial": None, "aliases": set(), "selected": None,
                                       "select_seq": None, "predecessors": [], "successors": []}
            for a in ev["aliases"]:
                self._bind(tuple(a), ev["fid"])
        elif t == "RECOVER":
            for fid, s, al in ev["tombstones"]:     # issued on an abandoned branch: known, never bound, never reused
                self.entries[fid] = {"status": "abandoned", "serial": s, "aliases": set(), "selected": None,
                                     "select_seq": None, "predecessors": [], "successors": [],
                                     "abandoned_aliases": [list(a) for a in al]}
        self.next_serial += plan.get("serials", 0)
        if "set_serial" in plan:
            self.next_serial = plan["set_serial"]

    # ---- decisions (public API; each is one atomic, validated event) -----------------------------------------
    def create(self, aliases, reason: str, reuse_released: bool = False) -> str:
        al = _aliases(aliases)
        fid = self.format_fid(self.next_serial)
        self._commit({"type": "CREATE", "fid": fid, "serial": self.next_serial, "aliases": [list(a) for a in al],
                      "reuse_released": [list(a) for a in al if a in self.released] if reuse_released else [],
                      "reason": _reason(reason)})
        return fid

    def add_alias(self, fid: str, alias, reason: str, reuse_released: bool = False):
        self._commit({"type": "ALIAS", "fid": fid, "alias": list(_alias(alias)),
                      "reuse_released": bool(reuse_released), "reason": _reason(reason)})

    def release_alias(self, alias, reason: str):
        self._commit({"type": "RELEASE_ALIAS", "alias": list(_alias(alias)), "reason": _reason(reason)})

    def move_alias(self, alias, to_fid: str, reason: str):
        a = _alias(alias)
        self._commit({"type": "MOVE_ALIAS", "alias": list(a), "from": self.aliases.get(a), "to": to_fid,
                      "reason": _reason(reason)})

    def select(self, fid: str, alias, reason: str):
        self._commit({"type": "SELECT", "fid": fid, "alias": list(_alias(alias)), "reason": _reason(reason)})

    def split(self, parent: str, children_aliases: list, reason: str, released=()) -> list:
        """children_aliases: one alias list per child (fresh IDs allocated in order). Every alias of the parent must
        be given to exactly one child or listed in `released`."""
        kids = [{"fid": self.format_fid(self.next_serial + i), "serial": self.next_serial + i,
                 "aliases": [list(a) for a in _aliases(al)]} for i, al in enumerate(children_aliases)]
        self._commit({"type": "SPLIT", "parent": parent, "children": kids,
                      "released": [list(a) for a in _aliases(released)], "reason": _reason(reason)})
        return [k["fid"] for k in kids]

    def merge(self, parents: list, reason: str, select=None) -> str:
        ps = list(parents)
        union = []
        for p in ps:
            e = self.entries.get(p)
            union += sorted(e["aliases"]) if e else []
        fid = self.format_fid(self.next_serial)
        self._commit({"type": "MERGE", "parents": sorted(ps), "child": {"fid": fid, "serial": self.next_serial},
                      "aliases": [list(a) for a in sorted(union)],
                      "select": list(_alias(select)) if select is not None else None, "reason": _reason(reason)})
        return fid

    def retire(self, fid: str, reason: str):
        e = self.entries.get(fid)
        al = sorted(e["aliases"]) if e else []
        self._commit({"type": "RETIRE", "fid": fid, "released": [list(a) for a in al], "reason": _reason(reason)})

    def reserve(self, next_serial: int, reason: str):
        """Raise the allocation start to the workspace high-water mark (explicit, logged)."""
        self._commit({"type": "RESERVE", "next_serial": next_serial, "reason": _reason(reason)})

    def recover_from(self, from_commit: str, next_serial: int, tombstones, reason: str):
        """Record an explicit older-generation selection: next_serial := HWM, abandoned IDs tombstoned."""
        tb = sorted([[f, s, [list(a) for a in _aliases(al)]] for f, s, al in tombstones], key=lambda x: x[1])
        self._commit({"type": "RECOVER", "from_commit": from_commit, "next_serial": next_serial,
                      "tombstones": tb, "reason": _reason(reason)})

    def import_legacy(self, fid: str, aliases, reason: str = "legacy registry migration"):
        self._commit({"type": "IMPORT", "fid": fid, "aliases": [list(a) for a in _aliases(aliases)],
                      "reason": _reason(reason)})

    # ---- reconciliation ----------------------------------------------------------------------------------------
    def reconcile(self, observations, create_unmatched: bool = True) -> Reconciliation:
        """Bind a batch of observations to features. Validates the whole batch before recording any decision.
        Unmatched (never-seen) source keys get CREATE decisions in sorted source-key order if create_unmatched;
        otherwise they are held (IdentityError UNRESOLVED_NEW_KEYS). Released keys always need a decision."""
        by_alias = {}
        for o in observations:
            a = _alias(o.source_key)
            if a in by_alias:
                raise IdentityError(f"REUSED_EXTERNAL_ID: {a} used by {by_alias[a].observation_id} and "
                                    f"{o.observation_id}")
            by_alias[a] = o
        new = []
        for a in sorted(by_alias):
            if a in self.aliases:
                continue
            if a in self.released:
                raise IdentityError(f"RELEASED_SOURCE_KEY: {a} belonged to a retired feature; record an explicit "
                                    "decision (create(..., reuse_released=True) or add_alias)")
            new.append(a)
        if new and not create_unmatched:
            raise IdentityError(f"UNRESOLVED_NEW_KEYS: {len(new)} unmatched source keys held, e.g. {new[:3]}")
        # multi-observation check against the post-creation binding (new keys are singletons)
        groups = {}
        for a, o in by_alias.items():
            groups.setdefault(self.aliases.get(a, ("new",) + a), []).append((a, o))
        for fid, members in groups.items():
            if len(members) > 1:
                sel = self.entries[fid]["selected"]
                if sel is None or sel not in by_alias:
                    raise IdentityError(f"UNRESOLVED_MULTI_OBSERVATION: {fid} observed by {sorted(a for a, _ in members)}"
                                        " with no SELECT decision naming one of them")
        created = [self.create([a], reason="auto: unmatched source key") for a in new]
        out = Reconciliation({}, {}, {}, created, {})
        groups = {}
        for a, o in by_alias.items():
            groups.setdefault(self.aliases[a], []).append((a, o))
        for fid, members in sorted(groups.items()):
            if len(members) == 1:
                geo = members[0][1]
            else:
                sel = self.entries[fid]["selected"]
                geo = by_alias[sel]
                out.supporting[fid] = sorted((o for a, o in members if a != sel), key=lambda o: o.observation_id)
                out.selection[fid] = {"alias": list(sel), "seq": self.entries[fid]["select_seq"]}
            out.geometry[fid] = geo
            for _, o in members:
                out.assignment[o.observation_id] = fid
        return out

    def resolve(self, fid: str) -> list:
        """Current active successors of fid (itself if active). Old IDs always resolve."""
        e = self.entries.get(fid)
        if e is None:
            raise IdentityError(f"unknown feature {fid}")
        if e["status"] == "active":
            return [fid]
        out = []
        for s in e["successors"]:
            out.extend(self.resolve(s))
        return sorted(set(out))

    def copy(self) -> "IdentityLedger":
        return copy.deepcopy(self)
