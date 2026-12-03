import json
import random
import unittest
from pathlib import Path

import numpy as np

from compiler import canon
from compiler.identity import IdentityError, Registry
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
    def test_reproducible_and_order_independent(self):
        batch = [obs(f"k{i}", z=i) for i in range(30)]
        r1, r2 = Registry(), Registry()
        a1 = r1.assign(batch)
        shuffled = batch[:]
        random.Random(7).shuffle(shuffled)
        a2 = r2.assign(shuffled)
        self.assertEqual(a1, a2)
        self.assertEqual(r1.digest, r2.digest)
        self.assertEqual(len(set(a1.values())), 30)

    def test_id_persists_through_geometry_class_and_source_key_change(self):
        r = Registry()
        fid = r.assign([obs("way/1", z=0)])[obs("way/1").observation_id]
        moved = obs("way/1", z=500, cls="bridge_deck")
        self.assertEqual(r.assign([moved])[moved.observation_id], fid)        # UPDATE, same ID
        self.assertEqual(r.events[-1]["type"], "UPDATE")
        r.remap(("src-b", "renumbered/9"), fid)                                 # source changed its ID scheme
        o3 = obs("renumbered/9", src="src-b", z=7)
        self.assertEqual(r.assign([o3])[o3.observation_id], fid)
        self.assertNotIn("way/1", fid)
        self.assertNotIn(moved.observation_id[4:20], fid)                      # not the current content hash

    def test_reused_ids_rejected(self):
        r = Registry()
        fid = r.assign([obs("a")])[obs("a").observation_id]
        with self.assertRaises(IdentityError):
            r.import_id(fid, [("src-x", "y")], "bk")
        r.retire(fid, "demolished")
        with self.assertRaises(IdentityError):                                  # retired IDs are never reused
            r.import_id(fid, [("src-x", "z")], "bk")
        with self.assertRaises(IdentityError):                                  # retired mapping needs explicit remap
            r.assign([obs("a", z=3)])
        with self.assertRaises(IdentityError):                                  # duplicate external key in a batch
            Registry().assign([obs("dup", z=1), obs("dup", z=2)])
        # re-allocation with the same birth key after retirement yields a fresh ID
        r2 = Registry()
        f1 = r2.assign([obs("b")])[obs("b").observation_id]
        r2.retire(f1, "gone")
        self.assertNotEqual(r2._allocate(obs("b").observation_id), f1)

    def test_split_merge_lineage(self):
        r = Registry()
        a = r.assign([obs("a"), obs("b", z=1)])
        fa, fb = a[obs("a").observation_id], a[obs("b", z=1).observation_id]
        s1, s2 = r.split(fa, ["bk-s1", "bk-s2"], {("src-a", "a"): 0})
        self.assertEqual(r.resolve(fa), sorted([s1, s2]))
        self.assertEqual(r.extmap[("src-a", "a")], s1)
        m = r.merge([s2, fb], "bk-m")
        self.assertEqual(r.resolve(fa), sorted([s1, m]))
        self.assertEqual(r.resolve(fb), [m])
        self.assertEqual(r.entries[m]["predecessors"], sorted([s2, fb]))
        self.assertEqual(r.extmap[("src-a", "b")], m)

    def test_persistence_and_tamper_detection(self):
        r = Registry()
        r.assign([obs(f"k{i}", z=i) for i in range(5)])
        p = self.tmp / "registry.json"
        r.save(p)
        r2 = Registry.load(p)
        self.assertEqual(r2.digest, r.digest)
        self.assertEqual(r2.extmap, r.extmap)
        rec = json.loads(p.read_bytes())
        rec["events"] = rec["events"][:-1]                                     # truncated log
        p.write_bytes(canon.canonical_bytes(rec))
        with self.assertRaises(IdentityError):
            Registry.load(p)
        rec = json.loads(canon.canonical_bytes(r.to_record()))
        rec["events"][1]["fid"] = rec["events"][0]["fid"]                      # duplicated allocation
        with self.assertRaises(IdentityError):
            Registry.from_record(rec)
        p.write_bytes(b"{not json")
        with self.assertRaises(IdentityError):
            Registry.load(p)


if __name__ == "__main__":
    unittest.main()
