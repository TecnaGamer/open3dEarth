import json
import random
import unittest
from pathlib import Path

import numpy as np

from compiler import canon
from compiler.identity import IdentityError, IdentityLedger
from compiler.observations import Kind, Observation, Provenance, ProvenanceError

from .helpers import TmpCase

PROV = Provenance("src-a", "1", "2026-01-01", "synthetic", "CC0-1.0", "Test data", ("gen@1",))
TRI = np.array([[0, 1, 2]], dtype=np.int64)


def obs(key, z=0, src="src-a", cls="road", prov=PROV, kind=Kind.OBSERVED):
    p = prov if src == prov.source_id else Provenance(src, "1", "2026", "synthetic", "CC0-1.0", "t", ("gen@1",))
    pos = np.array([[0, 0, z], [10, 0, z], [0, 10, z]], dtype=np.int64) + 10 ** 6
    return Observation(key, cls, kind, "sha256:" + "0" * 64, pos, TRI, p)


class Observations(unittest.TestCase):
    def test_content_addressed_and_immutable(self):
        a, b = obs("k1"), obs("k1")
        self.assertEqual(a.observation_id, b.observation_id)
        self.assertNotEqual(a.observation_id, obs("k1", z=1).observation_id)
        self.assertNotEqual(a.observation_id, obs("k1", kind=Kind.INFERRED).observation_id)
        with self.assertRaises(Exception):
            a.feature_class = "x"
        with self.assertRaises(ValueError):
            a.positions_q[0, 0] = 5

    def test_provenance_changes_id_and_is_required(self):
        p2 = Provenance("src-a", "2", "2026-01-01", "synthetic", "CC0-1.0", "Test data", ("gen@1",))
        self.assertNotEqual(obs("k").observation_id, obs("k", prov=p2).observation_id)
        for field in ("source_version", "vintage", "retrieved", "licence_id", "attribution"):
            kw = dict(source_id="s", source_version="1", vintage="v", retrieved="r", licence_id="l",
                      attribution="a", processing=("x@1",))
            kw[field] = ""
            with self.assertRaises(ProvenanceError):
                Provenance(**kw)
        with self.assertRaises(ProvenanceError):
            Observation("k", "road", Kind.OBSERVED, "d", np.zeros((3, 3), np.int64), TRI, None)

    def test_kinds_distinguishable_and_floats_rejected(self):
        self.assertEqual({k.value for k in Kind}, {"OBSERVED", "INFERRED", "PROCEDURAL", "UNKNOWN"})
        with self.assertRaises(canon.CanonicalError):
            Observation("k", "road", Kind.UNKNOWN, "d", np.zeros((3, 3), np.int64), TRI, PROV,
                        attributes=(("width_m", 7.5),))


class Identity(TmpCase):
    # M0-fix: adapted from the Registry API to the IdentityLedger API (same invariants; see handoffs/M0-fix-2.md)
    def test_reproducible_and_order_independent(self):
        batch = [obs(f"k{i}", z=i) for i in range(30)]
        r1, r2 = IdentityLedger(), IdentityLedger()
        a1 = r1.reconcile(batch).assignment
        shuffled = batch[:]
        random.Random(7).shuffle(shuffled)
        a2 = r2.reconcile(shuffled).assignment
        self.assertEqual(a1, a2)
        self.assertEqual(r1.digest, r2.digest)
        self.assertEqual(len(set(a1.values())), 30)

    def test_id_persists_through_geometry_class_and_source_key_change(self):
        r = IdentityLedger()
        fid = r.reconcile([obs("way/1", z=0)]).assignment[obs("way/1").observation_id]
        n_events = len(r.events)
        moved = obs("way/1", z=500, cls="bridge_deck")
        self.assertEqual(r.reconcile([moved]).assignment[moved.observation_id], fid)   # same ID
        self.assertEqual(len(r.events), n_events)            # content change is not an identity decision
        r.add_alias(fid, ("src-b", "renumbered/9"), reason="source changed its ID scheme")
        o3 = obs("renumbered/9", src="src-b", z=7)
        self.assertEqual(r.reconcile([o3]).assignment[o3.observation_id], fid)
        self.assertNotIn("way/1", fid)
        self.assertNotIn(moved.observation_id[4:20], fid)                      # not the current content hash

    def test_reused_ids_rejected(self):
        r = IdentityLedger()
        fid = r.reconcile([obs("a")]).assignment[obs("a").observation_id]
        with self.assertRaises(IdentityError):
            r.import_legacy(fid, [("src-x", "y")])
        r.retire(fid, reason="demolished")
        with self.assertRaises(IdentityError):                                  # retired IDs are never reused
            r.import_legacy(fid, [("src-x", "z")])
        with self.assertRaises(IdentityError):                                  # released key needs a decision
            r.reconcile([obs("a", z=3)])
        with self.assertRaises(IdentityError):                                  # duplicate external key in a batch
            IdentityLedger().reconcile([obs("dup", z=1), obs("dup", z=2)])
        # an explicit re-creation for the released key yields a fresh ID
        r2 = IdentityLedger()
        f1 = r2.reconcile([obs("b")]).assignment[obs("b").observation_id]
        r2.retire(f1, reason="gone")
        self.assertNotEqual(r2.create([("src-a", "b")], reason="recycled key", reuse_released=True), f1)

    def test_split_merge_lineage(self):
        r = IdentityLedger()
        a = r.reconcile([obs("a"), obs("b", z=1)]).assignment
        fa, fb = a[obs("a").observation_id], a[obs("b", z=1).observation_id]
        s1, s2 = r.split(fa, [[("src-a", "a")], []], reason="split")
        self.assertEqual(r.resolve(fa), sorted([s1, s2]))
        self.assertEqual(r.fid_of(("src-a", "a")), s1)
        m = r.merge([s2, fb], reason="merge")
        self.assertEqual(r.resolve(fa), sorted([s1, m]))
        self.assertEqual(r.resolve(fb), [m])
        self.assertEqual(r.entries[m]["predecessors"], sorted([s2, fb]))
        self.assertEqual(r.fid_of(("src-a", "b")), m)

    def test_persistence_and_tamper_detection(self):
        r = IdentityLedger()
        r.reconcile([obs(f"k{i}", z=i) for i in range(5)])
        p = self.tmp / "ledger.json"
        p.write_bytes(r.canonical_bytes())
        r2 = IdentityLedger.from_bytes(p.read_bytes())
        self.assertEqual(r2.digest, r.digest)
        self.assertEqual(r2.aliases, r.aliases)
        rec = json.loads(p.read_bytes())
        rec["events"] = rec["events"][:-1]                                     # truncated log
        with self.assertRaises(IdentityError):
            IdentityLedger.from_record(rec)
        rec = json.loads(r.canonical_bytes())
        rec["events"][1]["fid"] = rec["events"][0]["fid"]                      # duplicated allocation
        with self.assertRaises(IdentityError):
            IdentityLedger.from_record(rec)
        with self.assertRaises(IdentityError):
            IdentityLedger.from_bytes(b"{not json")


if __name__ == "__main__":
    unittest.main()
