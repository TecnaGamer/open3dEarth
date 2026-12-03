"""Persistent feature identity: the ONLY allocator of feature IDs.

The registry is an append-only, hash-chained event log; all state (entries, external-ID map) is derived by
replaying it, so a snapshot can never disagree with the log. Feature IDs are opaque 128-bit values:
    fid = "f-" + sha256(canon(["o3e.fid/1", namespace, birth_key, counter]))[:32]
birth_key is the content digest of the seeding observation. It is used once, at allocation; afterwards the
feature is found through the external-ID map, so later changes of position, class, tile or source key never change
the ID. counter bumps on collision with any ever-allocated ID (retired included): IDs are never reused.
Allocation iterates birth keys in sorted order, so assignment is independent of input order.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

from . import canon

FID_DOMAIN = "o3e.fid/1"


class IdentityError(ValueError):
    pass


def _key(source_key) -> tuple:
    s, k = source_key
    return (str(s), str(k))


class Registry:
    def __init__(self, namespace: str = "o3e-default"):
        if not namespace:
            raise IdentityError("namespace required")
        self.namespace = namespace
        self.events: list[dict] = []
        self.head = canon.digest_obj(["o3e.registry.genesis", namespace])
        self.entries: dict[str, dict] = {}
        self.extmap: dict[tuple, str] = {}

    # ---- persistence ----------------------------------------------------------------------------------------
    def to_record(self) -> dict:
        return {"schema": "o3e.registry", "schema_version": 1, "namespace": self.namespace,
                "events": self.events, "head": self.head}

    @property
    def digest(self) -> str:
        return self.head

    @classmethod
    def from_record(cls, rec: dict) -> "Registry":
        rec = canon.migrate(rec)
        reg = cls(rec["namespace"])
        for i, ev in enumerate(rec["events"]):
            if ev.get("seq") != i or ev.get("prev") != reg.head:
                raise IdentityError(f"registry event chain broken at seq {i}")
            reg._apply(ev)
            reg.events.append(ev)
            reg.head = canon.digest_obj(ev)
        if reg.head != rec["head"]:
            raise IdentityError("registry head mismatch (truncated or tampered log)")
        reg.verify()
        return reg

    @classmethod
    def load(cls, path: Path, namespace: str = "o3e-default") -> "Registry":
        path = Path(path)
        if not path.exists():
            return cls(namespace)
        import json
        try:
            rec = json.loads(path.read_bytes())
        except ValueError as e:
            raise IdentityError(f"registry file unreadable: {e}") from None
        reg = cls.from_record(rec)
        if reg.namespace != namespace:
            raise IdentityError(f"registry namespace {reg.namespace!r} != requested {namespace!r}")
        return reg

    def save(self, path: Path):
        from .store import atomic_write_bytes
        atomic_write_bytes(Path(path), canon.canonical_bytes(self.to_record()))

    # ---- event machinery --------------------------------------------------------------------------------------
    def _append(self, ev: dict):
        ev = dict(ev, seq=len(self.events), prev=self.head)
        self._apply(ev)
        self.events.append(ev)
        self.head = canon.digest_obj(ev)

    def _new_entry(self, fid, birth_key, preds=()):
        if fid in self.entries:
            raise IdentityError(f"REUSED_ID: {fid} already allocated")
        self.entries[fid] = {"status": "active", "birth_key": birth_key, "last_obs": None,
                             "predecessors": sorted(preds), "successors": []}

    def _retire(self, fid, successors=()):
        e = self._active(fid)
        e["status"] = "retired"
        e["successors"] = sorted(successors)

    def _active(self, fid) -> dict:
        e = self.entries.get(fid)
        if e is None:
            raise IdentityError(f"unknown feature {fid}")
        if e["status"] != "active":
            raise IdentityError(f"feature {fid} is retired")
        return e

    def _apply(self, ev: dict):
        t = ev["type"]
        if t == "CREATE":
            self._new_entry(ev["fid"], ev["birth_key"])
            self.entries[ev["fid"]]["last_obs"] = ev["birth_key"]
            k = _key(ev["key"])
            if k in self.extmap:
                raise IdentityError(f"external key {k} already mapped")
            self.extmap[k] = ev["fid"]
        elif t == "IMPORT":
            self._new_entry(ev["fid"], ev["birth_key"])
            for k in ev["keys"]:
                k = _key(k)
                if k in self.extmap:
                    raise IdentityError(f"external key {k} already mapped")
                self.extmap[k] = ev["fid"]
        elif t == "UPDATE":
            self._active(ev["fid"])["last_obs"] = ev["obs"]
        elif t == "REMAP":
            self._active(ev["fid"])
            self.extmap[_key(ev["key"])] = ev["fid"]
        elif t == "SPLIT":
            new = [n["fid"] for n in ev["new"]]
            for n in ev["new"]:
                self._new_entry(n["fid"], n["birth_key"], preds=[ev["fid"]])
            self._retire(ev["fid"], new)
            for src, key, fid in ev["moves"]:
                if fid not in new:
                    raise IdentityError("split move targets a non-successor")
                self.extmap[(src, key)] = fid
        elif t == "MERGE":
            for f in ev["fids"]:
                self._active(f)
            self._new_entry(ev["new_fid"], ev["birth_key"], preds=ev["fids"])
            for f in ev["fids"]:
                self._retire(f, [ev["new_fid"]])
            for k, v in list(self.extmap.items()):
                if v in ev["fids"]:
                    self.extmap[k] = ev["new_fid"]
        elif t == "RETIRE":
            self._retire(ev["fid"])
        else:
            raise IdentityError(f"unknown event type {t}")

    # ---- allocation and lifecycle -----------------------------------------------------------------------------
    def _allocate(self, birth_key: str) -> str:
        counter = 0
        while True:
            h = hashlib.sha256(canon.canonical_bytes([FID_DOMAIN, self.namespace, birth_key, counter])).hexdigest()
            fid = "f-" + h[:32]
            if fid not in self.entries:
                return fid
            counter += 1

    def import_id(self, fid: str, keys, birth_key: str):
        """Register an externally supplied ID (e.g. migration). Rejects any ID ever seen (no reuse)."""
        if fid in self.entries:
            raise IdentityError(f"REUSED_ID: {fid} already allocated (status {self.entries[fid]['status']})")
        self._append({"type": "IMPORT", "fid": fid, "keys": [list(_key(k)) for k in sorted(map(_key, keys))],
                      "birth_key": birth_key})

    def assign(self, observations) -> dict:
        """Map each observation to a feature ID. Returns {observation_id: fid}. Order-independent."""
        seen: dict[tuple, str] = {}
        for o in observations:
            k = _key(o.source_key)
            if k in seen:
                raise IdentityError(f"REUSED_EXTERNAL_ID: {k} used by {seen[k]} and {o.observation_id}")
            seen[k] = o.observation_id
        out = {}
        new = []
        for o in sorted(observations, key=lambda o: o.observation_id):
            k = _key(o.source_key)
            fid = self.extmap.get(k)
            if fid is None:
                new.append(o)
                continue
            e = self.entries[fid]
            if e["status"] != "active":
                raise IdentityError(f"external key {k} maps to retired {fid} (successors {e['successors']}); "
                                    "explicit REMAP required")
            if e["last_obs"] != o.observation_id:
                self._append({"type": "UPDATE", "fid": fid, "obs": o.observation_id})
            out[o.observation_id] = fid
        for o in new:                                   # already sorted by observation_id (birth key)
            fid = self._allocate(o.observation_id)
            self._append({"type": "CREATE", "fid": fid, "birth_key": o.observation_id, "key": list(_key(o.source_key))})
            out[o.observation_id] = fid
        return out

    def split(self, fid: str, birth_keys: list, moves: dict) -> list:
        """Split fid into len(birth_keys) successors. moves: {source_key: successor index}."""
        self._active(fid)
        new = []
        for bk in birth_keys:
            nf = self._allocate(bk)
            while nf in [n["fid"] for n in new]:
                nf = self._allocate(bk + "#")
            new.append({"fid": nf, "birth_key": bk})
        mv = sorted([list(_key(k)) + [new[i]["fid"]] for k, i in moves.items()])
        self._append({"type": "SPLIT", "fid": fid, "new": new, "moves": mv})
        return [n["fid"] for n in new]

    def merge(self, fids: list, birth_key: str) -> str:
        nf = self._allocate(birth_key)
        self._append({"type": "MERGE", "fids": sorted(fids), "new_fid": nf, "birth_key": birth_key})
        return nf

    def retire(self, fid: str, reason: str):
        self._append({"type": "RETIRE", "fid": fid, "reason": reason})

    def remap(self, source_key, fid: str):
        self._append({"type": "REMAP", "key": list(_key(source_key)), "fid": fid})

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

    def verify(self):
        for k, fid in self.extmap.items():
            if fid not in self.entries:
                raise IdentityError(f"dangling external mapping {k} -> {fid}")
        for fid, e in self.entries.items():
            for s in e["successors"] + e["predecessors"]:
                if s not in self.entries:
                    raise IdentityError(f"dangling lineage link {fid} -> {s}")
