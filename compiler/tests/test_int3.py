"""INT-3 tests: markings + bridge records as release products (compiler/real/DESIGN_INT3.md).

Synthetic only (no data root needed). Fail-first style: every validator subcheck added by INT-3 must FAIL a
deliberately invalid fixture, and the valid fixture must pass. Run:
  PYTHONPATH=. <venv python> -B -m unittest compiler.tests.test_int3
"""
import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from compiler import build as B
from compiler.release_integrity import ReleaseIntegrityError, check_release
from compiler.real.bridges import release as BR
from compiler.real.markings import generate as G
from compiler.real.markings import lanes as LN
from compiler.real.markings import product as PR
from compiler.real.markings import release as MR
from compiler.real.refline.core import RefLine
from compiler.tests.test_mark1 import FRAME, FREC, HALF, LEN, _fixture
from compiler.validate import bridge_records as VB
from compiler.validate import markings as VM
from compiler.validate.artifacts import scene_from_features
from compiler.validate.report import FAIL, NOT_CHECKED, PASS, classify_unchecked, overall

OPT = dict(MR.DEFAULTS)
FEAT_DIGEST = "sha256:" + "ab" * 32


def _features():
    ref, surf, feats = _fixture()
    for f in feats:
        f["class"] = "road"
        f["external_keys"] = [["test.src", f["feature_id"]]]
        f["attributes"] = []
    return ref, feats


def _markings(origin_mm=0, felt="1,2"):
    ref, feats = _features()
    acc = MR._Acc()
    key = "test:road"
    table = LN.from_nvdb(key, felt, True)
    ctx = MR._ctx("NO", 50, "OBSERVED (test)")
    MR._road(acc, key, ref, feats, FREC, {f["feature_id"]: f for f in feats}, table, ctx, [], [], None, OPT,
             "identity: test", origin_mm, "test origin")
    data = MR.encode_acc(acc, FREC, FEAT_DIGEST, [{"name": "t", "source_id": "test.src", "digest": "x",
                                                   "licence_id": "CC0-1.0"}], OPT)
    return data, feats


def _scene(feats, rel, digests, config):
    sc = scene_from_features([{"feature_id": f["feature_id"], "class": f["class"], "ext": f["external_keys"],
                               "V": FRAME.ecef_q_to_local(np.asarray(f["positions_q"]).reshape(-1, 3)),
                               "T": np.asarray(f["triangles"]).reshape(-1, 3)} for f in feats])
    sc.meta = {"release_dir": str(rel), "digests": digests, "config": config, "frame_digest": FRAME.digest,
               "feature_product": "features.arrow", "scene_digest": "sha256:scene"}
    return sc


def _subs(res):
    return {s["id"]: s for s in res}


class ProductSets(unittest.TestCase):
    def test_groups_are_whole(self):
        sets = B.admissible_product_sets()
        base = frozenset(B.RELEASE_FILES)
        for extra in ((), B.MARKINGS_FILES, B.BRIDGE_RECORD_FILES, B.MARKINGS_FILES + B.BRIDGE_RECORD_FILES,
                      B.OPTIONAL_RELEASE_FILES + B.MARKINGS_FILES + B.BRIDGE_RECORD_FILES):
            self.assertIn(base | frozenset(extra), sets)
        self.assertNotIn(base | {"assets.glb"}, sets)                     # partial M3-V group still refused
        self.assertNotIn(base | {"markings.json", "assets.glb"}, sets)
        self.assertEqual(len(sets), 8)


class Integrity(unittest.TestCase):
    """release_integrity covers the new products: tamper / delete / unbound extra -> integrity FAIL."""

    def _release(self, d, products):
        files = {}
        for n in products:
            b = (n + " bytes").encode()
            (d / n).write_bytes(b)
            files[n] = {"digest": "sha256:" + hashlib.sha256(b).hexdigest(), "size": len(b)}
        lb = b"ledger"
        (d / "ledger.json").write_bytes(lb)
        man = {"schema": "o3e.manifest", "products": files,
               "identity": {"ledger": {"digest": "sha256:" + hashlib.sha256(lb).hexdigest(), "size": len(lb)}}}
        (d / "manifest.json").write_text(json.dumps(man))

    def test_markings_and_bridges_bound(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            self._release(d, B.RELEASE_FILES + B.MARKINGS_FILES + B.BRIDGE_RECORD_FILES)
            self.assertIn("markings.json", check_release(d)["files"])
            (d / "markings.json").write_bytes(b"tampered")
            with self.assertRaises(ReleaseIntegrityError):
                check_release(d)
            (d / "markings.json").unlink()
            with self.assertRaises(ReleaseIntegrityError):
                check_release(d)

    def test_unbound_extra_product(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            self._release(d, B.RELEASE_FILES)
            (d / "bridges.json").write_bytes(b"{}")
            with self.assertRaises(ReleaseIntegrityError):
                check_release(d)


class Generator(unittest.TestCase):
    def test_deterministic_and_v2(self):
        a, _ = _markings()
        b, _ = _markings()
        self.assertEqual(a, b)
        doc = PR.decode(a)
        self.assertEqual(doc["schema_version"], 2)
        self.assertTrue(doc["markings"])
        for m in doc["markings"]:
            self.assertEqual(m["evidence_class"], "inferred")
            self.assertTrue(m["support_features"])
            for p in m["pieces"]:
                self.assertEqual(p["part_id"], f"{m['marking_id']}/p{p['s0_mm']}")

    def test_phase_anchored_at_source_origin(self):
        for origin in (0, 1234, 7777):
            doc = PR.decode(_markings(origin_mm=origin)[0])
            dashed = [m for m in doc["markings"] if m["pattern"].get("kind") == "dashed"]
            self.assertTrue(dashed)
            for m in dashed:
                P = m["pattern"]["line_mm"] + m["pattern"]["gap_mm"]
                self.assertEqual(m["pattern"]["origin_mm"], origin)
                for p in m["pieces"]:
                    if not p["clipped"]:
                        self.assertEqual((p["s0_mm"] + origin) % P, 0)       # dash k at k*P on the SOURCE measure

    def test_no_reported_unverified_value_without_label(self):
        doc = PR.decode(_markings()[0])
        for m in doc["markings"]:
            for f, items in m["value_status"].items():
                for it in items:
                    self.assertFalse(it.startswith("OBSERVED"))
            self.assertEqual(m["values_verified"], all(it.endswith("/VERIFIED-PRIMARY")
                                                       for v in m["value_status"].values() for it in v))

    def test_midline_cut(self):
        """Two ways on one 8 m carriageway: the corridor of each stops at the midline (no double paint)."""
        import shapely
        ref = RefLine(np.c_[np.arange(0, 60.0), np.zeros(60)], tol_m=0.01)
        U = shapely.box(-1, -6, 70, 2)                                     # carriageway t in [-6, 2]
        other = shapely.linestrings(np.c_[np.arange(0, 60.0), np.full(60, -4.0)])
        cor = MR.corridor(ref, U, "k", other)
        ok = cor.valid
        self.assertTrue(ok.any())
        self.assertTrue(np.allclose(cor.tr[ok], -2.0, atol=0.01))
        cor2 = MR.corridor(ref, U, "k", None)
        self.assertTrue(np.allclose(cor2.tr[cor2.valid], -6.0, atol=0.01))

    def test_fold_limit(self):
        """Inner offset of a curve with radius < 2|t| is invalid (the offset line would fold)."""
        import shapely
        u = np.linspace(0, np.pi, 200)
        ref = RefLine(np.c_[5 * np.cos(u), 5 * np.sin(u)], tol_m=0.01)        # R = 5 m, left = inside
        U = shapely.buffer(shapely.linestrings(np.c_[5 * np.cos(u), 5 * np.sin(u)]), 4.0, cap_style="flat")
        cor = MR.corridor(ref, U, "k", None)
        self.assertFalse(cor.valid.any())


class Arrows(unittest.TestCase):
    """Fail-first for the arrow defect found by the Rotterdam release overlap check: an arrow whose s-range falls on
    invalid corridor stations (tl = tr = 0) collapsed onto t = 0 and stacked with the other lanes' arrows."""

    def _cor(self, valid_hi):
        s = np.arange(0.0, 100.0, 0.5)
        ok = s <= valid_hi
        tl, tr = np.where(ok, 6.0, 0.0), np.where(ok, -6.0, 0.0)
        return G.Corridor("k", s, tl, tr, ok)

    def test_arrows_need_one_valid_interval(self):
        table, _ = LN.from_osm("k", {"lanes": "2", "oneway": "yes", "turn:lanes": "left|through"}, True, "NL")
        cor = self._cor(99.5)
        a = G.arrows(table, cor, "high", 50)
        self.assertEqual(len(a), 2)
        ts = sorted(round(float(np.mean(m["pieces"][0]["t"])), 1) for m in a)
        self.assertNotEqual(ts[0], ts[1])                                      # one arrow per lane, not stacked
        for m in a:
            self.assertIn("/", m["evidence"]["colour"])                        # registry label (verified-values rule)
        cor2 = self._cor(10.0)                                                 # only 10 m valid: no room for 15 m + 5 m
        self.assertEqual(G.arrows(table, cor2, "high", 50), [])


class DecodeFailClosed(unittest.TestCase):
    def test_versions_and_keys(self):
        data, _ = _markings()
        doc = json.loads(data)
        from compiler import canon
        for mut in ("version", "evidence_class", "part", "missing"):
            d = copy.deepcopy(doc)
            if mut == "version":
                d["schema_version"] = 3
            elif mut == "evidence_class":
                d["markings"][0]["evidence_class"] = "observed-ish"
            elif mut == "part":
                d["markings"][0]["pieces"][0]["part_id"] = "x"
            else:
                del d["markings"][0]["value_status"]
            with self.assertRaises(PR.MarkingsFormatError, msg=mut):
                PR.decode(canon.canonical_bytes(d))


class MarkingsValidator(unittest.TestCase):
    def _run(self, data, feats, config=None, present=True):
        with tempfile.TemporaryDirectory() as t:
            rel = Path(t)
            digests = {"features.arrow": FEAT_DIGEST}
            if present:
                (rel / "markings.json").write_bytes(data)
                digests["markings.json"] = "sha256:x"
            cfg = {"derived_products": {"markings": {}}} if config is None else config
            sc = _scene(feats, rel, digests, cfg)
            with mock.patch.object(VM, "delivered_features", lambda rel: feats):
                return _subs(VM.run(sc, None))

    def test_valid_passes(self):
        data, feats = _markings()
        s = self._run(data, feats)
        for k in ("markings_product", "markings_schema", "markings_binding", "markings_attachment",
                  "markings_gate_neutral", "markings_value_labels", "markings_on_surface", "markings_inside_road",
                  "markings_provenance", "markings_boundary_state"):
            self.assertEqual(s[k]["status"], PASS, (k, s[k]))

    def _mutated(self, fn):
        data, feats = _markings()
        d = json.loads(data)
        fn(d)
        from compiler import canon
        return canon.canonical_bytes(d), feats

    def test_observed_value_fails(self):
        def f(d):
            d["markings"][0]["evidence"]["width"] = "OBSERVED/VERIFIED-PRIMARY"
            d["markings"][0]["value_status"]["width"] = ["OBSERVED/VERIFIED-PRIMARY"]
        s = self._run(*self._mutated(f))
        self.assertEqual(s["markings_value_labels"]["status"], FAIL)

    def test_verified_flag_lie_fails(self):
        def f(d):
            d["markings"][0]["values_verified"] = True
        s = self._run(*self._mutated(f))
        self.assertEqual(s["markings_value_labels"]["status"], FAIL)

    def test_unknown_carrier_fails(self):
        def f(d):
            d["markings"][0]["support_features"] = d["markings"][0]["support_features"] + ["f-not-delivered"]
        s = self._run(*self._mutated(f))
        self.assertEqual(s["markings_attachment"]["status"], FAIL)

    def test_wrong_carrier_class_fails(self):
        data, feats = _markings()
        feats[0]["class"] = "building"
        s = self._run(data, feats)
        self.assertEqual(s["markings_attachment"]["status"], FAIL)

    def test_binding_fails_on_other_features_product(self):
        def f(d):
            d["inputs"]["features.arrow"] = "sha256:" + "cd" * 32
        s = self._run(*self._mutated(f))
        self.assertEqual(s["markings_binding"]["status"], FAIL)

    def test_floating_marking_fails(self):
        def f(d):
            m = d["markings"][0]
            q = np.asarray(m["pieces"][0]["runs_q"][0], np.int64).reshape(-1, 3)
            enu = FRAME.ecef_q_to_local(q + np.asarray(FREC["origin_q"], np.int64))
            enu[:, 2] += 0.05
            q2 = FRAME.local_to_ecef_q(enu) - np.asarray(FREC["origin_q"], np.int64)
            m["pieces"][0]["runs_q"][0] = [int(v) for v in q2.ravel()]
        s = self._run(*self._mutated(f))
        self.assertEqual(s["markings_on_surface"]["status"], FAIL)

    def test_gate_neutral_fails_on_marking_feature(self):
        data, feats = _markings()
        feats[0] = dict(feats[0], **{"class": "road_marking"})
        s = self._run(data, feats)
        self.assertEqual(s["markings_gate_neutral"]["status"], FAIL)

    def test_absent_states(self):
        data, feats = _markings()
        s = self._run(data, feats, config={}, present=False)
        self.assertEqual(list(s), ["markings_product"])
        self.assertEqual(s["markings_product"]["status"], NOT_CHECKED)
        self.assertEqual(classify_unchecked("markings", "markings_product"), "OPTIONAL_PRODUCT_ABSENT")
        ov = overall([{"check": "markings", "status": NOT_CHECKED, "subchecks": list(s.values())}], ["markings"])
        self.assertEqual(ov["state"], "COMPLETE_PASS")
        self.assertEqual(ov["optional_products_absent"], ["markings.markings_product"])
        s = self._run(data, feats, config=None, present=False)                  # enabled but not delivered
        self.assertEqual(s["markings_product"]["status"], FAIL)
        s = self._run(data, feats, config={}, present=True)                     # delivered but not enabled
        self.assertEqual(s["markings_product"]["status"], FAIL)


def _bridge_doc(feats):
    rec = {"record_id": "brg2:test:1", "structure_id": "brg2:test:1", "structure_type": "unknown",
           "structure_type_basis": "unknown", "quality_level": "L1", "evidence_class": "observed",
           "licence_summary": {"class": "open"}, "attachment": "matched",
           "physical_parts": [{"part_id": "brg2:test:1/deck/test.src:f-deck", "role": "deck",
                               "feature_id": "f-deck", "class": "bridge_structure",
                               "source_key": ["test.src", "f-deck"]}]}
    return {"schema": BR.SCHEMA, "schema_version": BR.SCHEMA_VERSION, "frame": FRAME.digest,
            "inputs": {"features.arrow": FEAT_DIGEST, "scene": "sha256:scene"}, "records": [rec]}


class BridgeRecordsValidator(unittest.TestCase):
    def _run(self, doc, feats):
        with tempfile.TemporaryDirectory() as t:
            rel = Path(t)
            (rel / "bridges.json").write_bytes(BR.dumps(doc))
            sc = _scene(feats, rel, {"features.arrow": FEAT_DIGEST, "bridges.json": "x"},
                        {"derived_products": {"bridge_records": {}}})
            with mock.patch.object(VB, "validate_brg2", lambda r: []):
                return _subs(VB.run(sc, None))

    def _feats(self):
        _, feats = _features()
        for f in feats:
            if f["feature_id"] == "f-deck":
                f["class"] = "bridge_structure"
        return feats

    def test_valid(self):
        feats = self._feats()
        s = self._run(_bridge_doc(feats), feats)
        for k in ("bridge_records_schema", "bridge_records_binding", "bridge_records_attachment",
                  "bridge_records_evidence"):
            self.assertEqual(s[k]["status"], PASS, (k, s[k]))

    def test_shared_part_fails(self):
        feats = self._feats()
        doc = _bridge_doc(feats)
        r2 = copy.deepcopy(doc["records"][0])
        r2["record_id"] = r2["structure_id"] = "brg2:test:2"
        r2["physical_parts"][0]["part_id"] = "brg2:test:2/deck/test.src:f-deck"
        doc["records"].append(r2)
        self.assertEqual(self._run(doc, feats)["bridge_records_attachment"]["status"], FAIL)

    def test_missing_feature_and_role_fail(self):
        feats = self._feats()
        doc = _bridge_doc(feats)
        doc["records"][0]["physical_parts"][0]["feature_id"] = "f-a"            # class road, role deck
        self.assertEqual(self._run(doc, feats)["bridge_records_attachment"]["status"], FAIL)

    def test_type_basis_disagreement_fails(self):
        feats = self._feats()
        doc = _bridge_doc(feats)
        doc["records"][0]["structure_type"] = "slab"
        self.assertEqual(self._run(doc, feats)["bridge_records_evidence"]["status"], FAIL)

    def test_decode_fail_closed(self):
        feats = self._feats()
        doc = _bridge_doc(feats)
        for mut in ("version", "dup", "noncanon"):
            d = copy.deepcopy(doc)
            if mut == "version":
                d["schema_version"] = 2
                data = BR.dumps(d)
            elif mut == "dup":
                d["records"].append(copy.deepcopy(d["records"][0]))
                data = BR.dumps(d)
            else:
                data = json.dumps(d, indent=1).encode()
            with self.assertRaises(BR.BridgeRecordsFormatError, msg=mut):
                BR.decode(data)


if __name__ == "__main__":
    unittest.main()
