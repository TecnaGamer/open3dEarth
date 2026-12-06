"""INT-3 / INT-3b tests: markings + bridge records as release products (compiler/real/DESIGN_INT3.md).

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
               "feature_product": "features.arrow", "scene_digest": "sha256:scene", "frame_record": FREC}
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
        derived = {k: {} for k, g in B.DERIVED_PRODUCT_GROUPS.items() if g[0] in products}
        if derived:
            man["config"] = {"derived_products": derived}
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
            self.assertEqual(m["values_verified"], all(it.partition("@")[0].endswith("/VERIFIED-PRIMARY")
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


    # ------------------------------------------------------------------ INT-3b (R-INT3 findings F1, F2, F4)
    def _first_ru(self, d):
        """(marking, field) of a generated value labelled REPORTED-UNVERIFIED."""
        for m in d["markings"]:
            for f, items in m["value_status"].items():
                if any("/REPORTED-UNVERIFIED" in i for i in items):
                    return m, f
        raise AssertionError("fixture has no REPORTED-UNVERIFIED value")

    def test_f1_upgraded_label_fails(self):
        def f(d):
            m, fld = self._first_ru(d)
            up = m["evidence"][fld].replace("REPORTED-UNVERIFIED", "VERIFIED-PRIMARY")
            m["evidence"][fld] = up
            m["value_status"][fld] = sorted(up.split("+"))
            m["values_verified"] = all(i.partition("@")[0].endswith("/VERIFIED-PRIMARY")
                                       for v in m["value_status"].values() for i in v)
        self.assertEqual(self._run(*self._mutated(f))["markings_value_labels"]["status"], FAIL)

    def test_f1_stripped_labels_fail(self):
        def f(d):
            m = d["markings"][0]
            for k in ("width", "pattern", "colour", "edge_offset"):
                m["evidence"].pop(k, None)
            m["value_status"] = {}
            m["values_verified"] = False
        self.assertEqual(self._run(*self._mutated(f))["markings_value_labels"]["status"], FAIL)

    def test_f1_stripped_single_label_fails(self):
        def f(d):
            m, fld = self._first_ru(d)
            m["evidence"].pop(fld)
            m["value_status"].pop(fld)
            m["values_verified"] = all(i.partition("@")[0].endswith("/VERIFIED-PRIMARY")
                                       for v in m["value_status"].values() for i in v)
        self.assertEqual(self._run(*self._mutated(f))["markings_value_labels"]["status"], FAIL)

    def test_f1_observed_topology_fails(self):
        def f(d):
            m = d["markings"][0]
            m["provenance"] = "observed"
            m["evidence_class"] = "observed"
            m["confirms_topology"] = True
        self.assertEqual(self._run(*self._mutated(f))["markings_value_labels"]["status"], FAIL)

    def test_f1_label_without_record_fails(self):
        def f(d):
            m, fld = self._first_ru(d)
            m["evidence"][fld] = "PUBLISHED/REPORTED-UNVERIFIED"                  # no registry record named
            m["value_status"][fld] = [m["evidence"][fld]]
        self.assertEqual(self._run(*self._mutated(f))["markings_value_labels"]["status"], FAIL)

    def test_f1_label_of_another_value_fails(self):
        """A VERIFIED-PRIMARY registry record that exists but holds another value cannot vouch for this width."""
        def f(d):
            m = d["markings"][0]
            m["evidence"]["width"] = "PUBLISHED/VERIFIED-PRIMARY@NL/zebra/stripe_range_mm"
            m["value_status"]["width"] = [m["evidence"]["width"]]
            m["values_verified"] = False
        self.assertEqual(self._run(*self._mutated(f))["markings_value_labels"]["status"], FAIL)

    def test_f1_conventions_digest_bound(self):
        def f(d):
            d["conventions"]["digest"] = "sha256:" + "00" * 32
        s = self._run(*self._mutated(f))
        self.assertEqual(s["markings_binding"]["status"], FAIL)

    def test_f1_arrow_width_labelled(self):
        table, _ = LN.from_osm("k", {"lanes": "2", "oneway": "yes", "turn:lanes": "left|through"}, True, "NL")
        s = np.arange(0.0, 100.0, 0.5)
        cor = G.Corridor("k", s, np.full(len(s), 6.0), np.full(len(s), -6.0), np.ones(len(s), bool))
        for m in G.arrows(table, cor, "high", 50):
            self.assertIn("width", m["evidence"])
            self.assertTrue(m["evidence"]["width"].startswith("ESTIMATE"))

    def test_f2_empty_frame_record_fails_not_raises(self):
        def f(d):
            d["markings"][0]  # noqa
            d["frame_record"] = {}
        s = self._run(*self._mutated(f))
        self.assertTrue(any(v["status"] == FAIL for v in s.values()), s.keys())

    def test_f2_frame_record_bound_to_manifest(self):
        def f(d):
            d["frame_record"] = dict(d["frame_record"], origin_q=[int(v) + 131072 for v in d["frame_record"]["origin_q"]])
            d["frame"] = __import__("compiler.canon", fromlist=["x"]).digest_obj(d["frame_record"])
        s = self._run(*self._mutated(f))
        self.assertTrue(any(v["status"] == FAIL for v in s.values()))

    def test_f2_malformed_shapes_fail_not_raise(self):
        muts = {"markings_not_list": lambda d: d.__setitem__("markings", {"a": 1}),
                "pieces_not_list": lambda d: d["markings"][0].__setitem__("pieces", 5),
                "support_not_list": lambda d: d["markings"][0].__setitem__("support_features", "f-a"),
                "evidence_not_dict": lambda d: d["markings"][0].__setitem__("evidence", [1]),
                "width_str": lambda d: d["markings"][0].__setitem__("width_mm", "100"),
                "zones_junk": lambda d: d.__setitem__("junction_zones", [{"x": 1}]),
                "reflines_junk": lambda d: d.__setitem__("reference_lines", {"k": "abc"}),
                "report_missing": lambda d: d.pop("report"),
                "inputs_list": lambda d: d.__setitem__("inputs", [])}
        for name, fn in muts.items():
            with self.subTest(name):
                s = self._run(*self._mutated(fn))
                self.assertTrue(any(v["status"] == FAIL for v in s.values()), name)

    def test_f4_empty_run_carrier_fails(self):
        def f(d):
            for m in d["markings"]:
                for p in m["pieces"]:
                    if p["runs_q"] and p["runs_q"][0]:
                        p["run_surface_features"][0] = []
                        return
        s = self._run(*self._mutated(f))
        self.assertEqual(s["markings_attachment"]["status"], FAIL)

    def test_f4_geometry_checked_against_the_runs_own_carriers(self):
        """A run claims a delivered road carrier that is NOT under it, while another carrier of the marking is: the
        marking-wide union passes, the per-run check must not."""
        def f(d):
            for m in d["markings"]:
                for p in m["pieces"]:
                    if p["runs_q"] and p["runs_q"][0]:
                        own = set(p["run_surface_features"][0])
                        other = sorted({"f-a", "f-c"} - own)
                        if own and other and len(p["run_surface_features"]) == 1 and own <= {"f-a", "f-c"}:
                            p["run_surface_features"][0] = [other[0]]
                            m["support_features"] = sorted(set(m["support_features"]) | {other[0]})
                            return
            raise AssertionError("no suitable run in fixture")
        s = self._run(*self._mutated(f))
        self.assertEqual(s["markings_attachment"]["status"], PASS, s["markings_attachment"])
        self.assertEqual(s["markings_on_surface"]["status"], FAIL)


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

    def test_f2_malformed_records_fail_not_raise(self):
        feats = self._feats()
        muts = {"part_without_feature_id": lambda d: d["records"][0]["physical_parts"][0].pop("feature_id"),
                "licence_list": lambda d: d["records"][0].__setitem__("licence_summary", ["open"]),
                "no_records": lambda d: d.pop("records"),
                "records_dict": lambda d: d.__setitem__("records", {"a": 1}),
                "part_not_dict": lambda d: d["records"][0].__setitem__("physical_parts", [5]),
                "source_key_str": lambda d: d["records"][0]["physical_parts"][0].__setitem__("source_key", "x"),
                "inputs_list": lambda d: d.__setitem__("inputs", []),
                "no_structure_type": lambda d: d["records"][0].pop("structure_type")}
        for name, fn in muts.items():
            with self.subTest(name):
                doc = _bridge_doc(feats)
                fn(doc)
                s = self._run(doc, feats)
                self.assertTrue(any(v["status"] == FAIL for v in s.values()), name)


class IntegrityConfigBinding(unittest.TestCase):
    """F5: config.derived_products and the bound product set must agree (shared integrity check)."""

    def _rel(self, d, products, derived):
        Integrity()._release(d, products)
        man = json.loads((d / "manifest.json").read_text())
        man["config"] = {"derived_products": {k: {"options": {}} for k in derived}}
        (d / "manifest.json").write_text(json.dumps(man))

    def test_agreeing(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            self._rel(d, B.RELEASE_FILES + B.MARKINGS_FILES + B.BRIDGE_RECORD_FILES, ("markings", "bridge_records"))
            check_release(d)

    def test_enabled_but_unbound_fails(self):
        for derived in (("markings",), ("bridge_records",), ("markings", "bridge_records")):
            with tempfile.TemporaryDirectory() as t:
                d = Path(t)
                self._rel(d, B.RELEASE_FILES, derived)
                with self.assertRaises(ReleaseIntegrityError, msg=derived):
                    check_release(d)

    def test_bound_but_not_enabled_fails(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            self._rel(d, B.RELEASE_FILES + B.MARKINGS_FILES, ())
            with self.assertRaises(ReleaseIntegrityError):
                check_release(d)

    def test_malformed_config_fails(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            Integrity()._release(d, B.RELEASE_FILES)
            man = json.loads((d / "manifest.json").read_text())
            man["config"] = {"derived_products": ["markings"]}
            (d / "manifest.json").write_text(json.dumps(man))
            with self.assertRaises(ReleaseIntegrityError):
                check_release(d)


class DerivedIdentity(unittest.TestCase):
    """F3 (one verified snapshot) and F6 (shared dependency digests in the derived action identity)."""

    def test_f3_snapshot_is_what_is_keyed_and_read(self):
        from compiler.real import pipeline_real as PL
        with tempfile.TemporaryDirectory() as t:
            root, dest = Path(t) / "data", Path(t) / "snap"
            (root / "x").mkdir(parents=True)
            payload = b'{"a": 1}'
            (root / "x" / "f.json").write_bytes(payload)
            (root / "x" / "f.json.provenance.json").write_text(json.dumps(
                {"licence_id": "CC0-1.0", "attribution": "t", "sha256": hashlib.sha256(payload).hexdigest()}))
            spec = {"path": "x/f.json", "source_id": "test.src", "kind": "vector"}
            snap = PL.snapshot_inputs({"n": spec}, root, dest)
            (root / "x" / "f.json").write_bytes(b"replaced after the snapshot")     # a racing writer
            self.assertEqual((snap / "x" / "f.json").read_bytes(), payload)
            self.assertNotEqual(snap, root)

    def test_f3_snapshot_refuses_inconsistent_pair(self):
        from compiler.real import pipeline_real as PL
        with tempfile.TemporaryDirectory() as t:
            root, dest = Path(t) / "data", Path(t) / "snap"
            (root / "x").mkdir(parents=True)
            (root / "x" / "f.json").write_bytes(b"payload")
            (root / "x" / "f.json.provenance.json").write_text(json.dumps(
                {"licence_id": "CC0-1.0", "attribution": "t", "sha256": "0" * 64}))
            with self.assertRaises(Exception):
                PL.snapshot_inputs({"n": {"path": "x/f.json", "source_id": "s", "kind": "vector"}}, root, dest)

    def test_f3_manifest_identity_uses_the_given_snapshot_identity(self):
        import inspect
        from compiler.real import pipeline_real as PL
        self.assertIn("derived", inspect.signature(PL.dependency_identity).parameters)

    def test_f6_shared_dependency_changes_both_derived_digests(self):
        from compiler.real import code_closure as CC
        before = (MR.code_digest(), BR.code_digest())
        real_read = CC.read_bytes

        def patched(p):
            b = real_read(p)
            return b + b"\n# edit" if Path(p).name == "geodesy.py" else b
        with mock.patch.object(CC, "read_bytes", patched):
            after = (MR.code_digest(), BR.code_digest())
        self.assertNotEqual(before[0], after[0])
        self.assertNotEqual(before[1], after[1])

    def test_f6_unrelated_module_does_not_change_digests(self):
        from compiler.real import code_closure as CC
        before = (MR.code_digest(), BR.code_digest())
        real_read = CC.read_bytes
        with mock.patch.object(CC, "read_bytes", lambda p: real_read(p) + (b"#x" if Path(p).name == "delivery.py" else b"")):
            self.assertEqual(before, (MR.code_digest(), BR.code_digest()))


if __name__ == "__main__":
    unittest.main()
