"""M0-S2: evidence meet, key closure and payload immutability (ADR-reassessment 1b; review-2 E, J, K)."""
import json
import random
import tempfile
import unittest
from pathlib import Path

import numpy as np

from compiler import canon
from compiler.observations import FEATURE_ASSERTIONS, Kind, Observation, Provenance, ProvenanceError, Relation, meet
from compiler.terms import TermsRegistry, check_provenance

STRENGTH = {Kind.OBSERVED: 3, Kind.INFERRED: 2, Kind.PROCEDURAL: 1, Kind.UNKNOWN: 0}
PROV = Provenance("nl.bgt.wegdeel", "v1; sha256:" + "0" * 64, "2026", "2026-12-03", "CC0-1.0", "BGT", ("bgt-ogc@1",),
                  ("nl.bgt@1",))


def obs(**kw):
    a = dict(external_key="k", feature_class="road", kind=Kind.OBSERVED, frame_digest="sha256:" + "0" * 64,
             positions_q=np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0]], np.int64), triangles=np.array([[0, 1, 2]]),
             provenance=PROV)
    a.update(kw)
    return Observation(**a)


class Meet(unittest.TestCase):
    def test_one_inferred_contribution_flips_the_kind(self):
        rng = random.Random(5)
        for _ in range(500):
            ks = [rng.choice(list(Kind)) for _ in range(rng.randint(1, 30))]
            self.assertEqual(meet(ks), min(ks, key=STRENGTH.get))
            obs_only = [Kind.OBSERVED] * rng.randint(1, 30)
            self.assertEqual(meet(obs_only), Kind.OBSERVED)
            obs_only.insert(rng.randint(0, len(obs_only)), Kind.INFERRED)
            self.assertEqual(meet(obs_only), Kind.INFERRED)

    def test_record_kind_must_equal_meet_of_assertions(self):
        o = obs(kind=Kind.INFERRED, assertions=(("footprint", Kind.OBSERVED), ("height", Kind.INFERRED),
                                                ("surface", Kind.OBSERVED)))
        self.assertEqual(dict(o.assertions)["height"], Kind.INFERRED)
        with self.assertRaises(ProvenanceError):
            obs(kind=Kind.OBSERVED, assertions=(("footprint", Kind.OBSERVED), ("height", Kind.INFERRED)))
        self.assertEqual([n for n, _ in obs().assertions], sorted(FEATURE_ASSERTIONS))


class FixturesE(unittest.TestCase):
    """review-2 E: one void-filled vertex out of 20, an extruded building, a crossing with policy clearance."""

    def test_one_void_filled_vertex_of_twenty_is_inferred(self):
        from compiler.real.scene import SceneBuilder

        class Field:
            def __init__(self, w):
                self.w = w

            def inferred_weight(self, x, y):
                return self.w

            def graded_weight(self, x, y):
                return np.zeros(len(x))

            def sample(self, x, y):
                return np.zeros(len(x))
        sb = SceneBuilder.__new__(SceneBuilder)
        v = np.zeros((20, 3))
        w = np.zeros(20)
        sb.field = Field(w)
        self.assertEqual(sb.z_kind(v)[0], Kind.OBSERVED)
        w[7] = 0.01                                    # a single vertex with a small void-fill weight
        self.assertEqual(sb.z_kind(v), (Kind.INFERRED, 50))

    def test_extruded_building_and_policy_clearance_are_inferred(self):
        from compiler.real import scene, scene_no
        reg = TermsRegistry.load()
        for steps in (scene.STEP_EVIDENCE, scene_no.STEP_EVIDENCE):
            self.assertEqual((steps["extrude-lod1"], steps["clearance-policy"]), ("INFERS", "INFERS"))
        b = Provenance("nl.bgt.pand", "v", "2026", "2026", "CC0-1.0", "BGT", ("bgt-ogc@1", "extrude-lod1@1"),
                       ("nl.bgt@1",))
        with self.assertRaises(ProvenanceError):
            check_provenance(b, Kind.OBSERVED, reg, scene.STEP_EVIDENCE, "building")
        check_provenance(b, Kind.INFERRED, reg, scene.STEP_EVIDENCE, "building")
        rp = PROV.with_step("crossing-from-relatieveHoogteligging@1").with_step("clearance-policy@1")
        with self.assertRaises(ProvenanceError):
            check_provenance(rp, Kind.OBSERVED, reg, scene.STEP_EVIDENCE, "crossing")
        r = Relation("crossing", ("a", "1"), ("b", "2"), 150, Kind.INFERRED, rp,
                     (("order", Kind.OBSERVED), ("clearance", Kind.INFERRED)))
        self.assertEqual(r.to_record()["assertions"], [["clearance", "INFERRED"], ["order", "OBSERVED"]])
        with self.assertRaises(ProvenanceError):        # an OBSERVED relation cannot carry an inferred clearance
            Relation("crossing", ("a", "1"), ("b", "2"), 150, Kind.OBSERVED, rp,
                     (("order", Kind.OBSERVED), ("clearance", Kind.INFERRED)))


class KeyClosureJ(unittest.TestCase):
    """review-2 J: a provenance-only change (sidecar attribution, payload bytes unchanged) changes the declared
    inputs (verify -> STALE) and the scene action key (warm runs rebuild the scene)."""

    def test_provenance_only_change_changes_manifest_inputs_and_scene_key(self):
        from compiler.real import pipeline_real as P
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            f = root / "raw" / "x.geojson"
            f.parent.mkdir(parents=True)
            f.write_bytes(b'{"type": "FeatureCollection", "features": []}')
            side = {"licence_id": "CC0-1.0", "attribution": "BGT v1", "sha256": canon.hex_of(canon.digest_bytes(f.read_bytes())),
                    "source_version": "1", "retrieval_time_utc": "2026-12-03T00:00:00Z"}
            sp = f.with_name(f.name + ".provenance.json")
            sp.write_text(json.dumps(side))
            region = json.loads((Path(P.__file__).parent / "regions" / "rotterdam_slice1.json").read_text())
            region["inputs"] = {"bgt_wegdeel": {"path": "raw/x.geojson", "source_id": "nl.bgt.wegdeel", "kind": "bgt"}}
            conv = P.make_converter(region)
            frame = P.region_frame(region, conv)
            a = P.declared_inputs(region, root)
            ka = P.scene_key_inputs(region, a, frame, conv)
            side["attribution"] = "BGT v2 (corrected attribution)"
            sp.write_text(json.dumps(side))
            b = P.declared_inputs(region, root)
            kb = P.scene_key_inputs(region, b, frame, conv)
            self.assertEqual(a[0]["digest"], b[0]["digest"])           # payload unchanged
            self.assertNotEqual(a[0]["sidecar"], b[0]["sidecar"])
            self.assertNotEqual(a[0]["provenance"], b[0]["provenance"])
            self.assertNotEqual(canon.digest_obj(ka), canon.digest_obj(kb))
            from compiler.build import check_stale
            self.assertTrue(check_stale({"inputs": a}, {"inputs": b}))


class ImmutabilityK(unittest.TestCase):
    """review-2 K: payload metadata cannot drift; the ID is rechecked at consumption."""

    def test_shape_and_content_of_payload_cannot_change(self):
        o = obs()
        oid = o.observation_id
        v = o.positions_q
        with self.assertRaises((ValueError, AttributeError)):
            v[0, 0] = 5
        try:
            v.shape = (9,)                              # deprecated in NumPy but accepted: affects only this view
        except (AttributeError, ValueError):
            pass
        self.assertEqual(o.positions_q.shape, (3, 3))
        self.assertEqual(o.recompute_id(), oid)
        with self.assertRaises(AttributeError):
            o.positions_q = np.zeros((3, 3), np.int64)
        o.verify_id()

    def test_tampered_body_detected_at_consumption(self):
        from compiler import products
        from compiler.observations import _Payload
        o = obs()
        o.__dict__["_positions_q"] = _Payload(np.array([[0, 0, 0], [2, 0, 0], [0, 1, 0]], np.int64))   # forged
        with self.assertRaises(ProvenanceError):
            o.verify_id()
        with self.assertRaises(ProvenanceError):
            products.feature_record("f-x", o, o.frame_digest)


if __name__ == "__main__":
    unittest.main()
