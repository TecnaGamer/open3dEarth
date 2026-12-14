"""VERIFY-11: the bounded close-out round on REVIEW4 (research/places/verify1/FIX_NOTES4.md).

M1  a stroke across a car road with a width tag commits (the kind of the road centreline flips with the z kind: free `kind` under the RECOMPUTED derivation
    D_KIND_MEET = meet(assertion kinds)), and a kind that is not the meet of the layered assertions is refused in each of the four places that carry it.
H2  every safety mechanism REVIEW4 found with no test gets a real switch-off test (a patch that deletes it; a mutant that becomes ACCEPT must fail some test).
M2  waivers are keyed by the content of their site.
"""
import copy
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest import mock

import numpy as np

os.environ["O3E_VERIFY_TEST_PRODUCER"] = "1"

from compiler import canon                                                      # noqa: E402
from compiler.ops import toy                                                    # noqa: E402
from compiler.tests.test_terrain1 import fstroke                                # noqa: E402
from compiler.tests.test_verify_v5 import V5Base, codes                         # noqa: E402
from compiler.tests import test_verify_v7 as T7, test_verify_v9 as T9          # noqa: E402     (modules, not classes: pytest must not collect their tests here)
from compiler.verify import ceilings as CE, compare as C, delta as D, laws as L, mutations as M, release as R    # noqa: E402


# ================================================================ M1: width-tagged road, through compile_region ===============================================
class GateWidth(unittest.TestCase):
    """the Gate toy with `width=7` on the car road way/900 (an OSM_TAG width is OBSERVED: the centreline kind = meet(footprint, height, surface, width) follows the z kind)"""

    pin = classmethod(T9.Gate.pin.__func__)
    compile = T9.Gate.compile
    manifest = T9.Gate.manifest
    ROAD = T9.Gate.ROAD
    _n = 0

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(dir="/tmp")
        cls.root = Path(cls.tmp.name)
        orig = toy._sidecar

        def tagged(p, *a, **k):
            p = Path(p)
            if p.name == "overpass.json":
                d = json.loads(p.read_text())
                for e in d["elements"]:
                    if e.get("id") == 900:
                        e["tags"]["width"] = "7"
                p.write_text(json.dumps(d, sort_keys=True, indent=0))
            return orig(p, *a, **k)
        with mock.patch.object(toy, "_sidecar", tagged):
            cls.region = json.loads(toy.make_toy(cls.root).read_text())

    def test_m1_a_stroke_across_a_width_tagged_car_road_commits(self):
        res = self.compile("roadw", [fstroke(**self.ROAD)])
        self.assertIn("verification", self.manifest(res))
        r1 = R.load_release(Path(res["release_dir"]))
        b0 = next((self.root / "out_roadw.verify" / "baseline").rglob("manifest.json")).parent
        r0 = R.load_release(b0)
        cls = [o for o in r1.owners("features.arrow") if o[1] == "road_centerline"]
        self.assertTrue(cls)
        flipped = 0
        for o in cls:
            a0 = {a[0]: a[1] for a in r0.records[("features.arrow", o)].values["assertions"]}
            a1 = {a[0]: a[1] for a in r1.records[("features.arrow", o)].values["assertions"]}
            self.assertEqual(a1["width"], "OBSERVED")                                           # the width tag is evidence
            if a0["height"] == "OBSERVED" and a1["height"] == "INFERRED":
                flipped += 1
                self.assertEqual(r1.feature_by_owner[o]["kind"], "INFERRED")
                self.assertEqual(r0.feature_by_owner[o]["kind"], "OBSERVED")                    # the feature kind itself flipped: the allowance is exercised
        self.assertGreaterEqual(flipped, 1)


# ================================================================ M1: D_KIND_MEET on the toy releases =========================================================
class KindMeet(V5Base):
    def _kind_of(self):
        return self.r1.feature_by_owner[self.covered[0]]["kind"]

    def _other(self):
        return "OBSERVED" if self._kind_of() != "OBSERVED" else "INFERRED"

    def test_control_the_genuine_sculpt_is_accepted_and_the_kind_is_the_meet(self):
        from compiler.observations import meet
        o = self.covered[0]
        self.assertEqual(self._kind_of(), meet(a[1] for a in self.r1.feature_by_owner[o]["assertions"]).value)
        self.assertEqual(self.vf(self.sculpt_delta()).status, "ACCEPT")

    def test_m1_feature_kind_not_the_meet_of_the_assertions(self):
        d = self.mk(self.b1, lambda f: self.feat_edit(f, lambda recs: self.rec_of(recs, self.covered[0]).__setitem__("kind", self._other())))
        v = self.vf(self.sculpt_delta(), d)
        self.assertEqual(v.status, "REJECT")
        self.assertIn(("CROSS_PRODUCT", "kind"), {(x.code, x.field) for x in v.violations})

    def test_m1_provenance_feature_kind_not_the_meet(self):
        fid = self.r1.feature_by_owner[self.covered[0]]["feature_id"]

        def edit(doc):
            next(r for r in doc["features"] if r["feature_id"] == fid)["kind"] = self._other()
        d = self.mk(self.b1, lambda f: self.jedit(f, "provenance.json", edit))
        v = self.vf(self.sculpt_delta(), d)
        self.assertEqual(v.status, "REJECT")
        self.assertIn(("CROSS_PRODUCT", "kind"), {(x.code, x.field) for x in v.violations})

    def test_m1_geometry_observation_kind_not_the_meet(self):
        d = self.mut_prov_kind(self._other())
        v = self.vf(self.sculpt_delta(), d)
        self.assertEqual(v.status, "REJECT")
        self.assertIn(("CROSS_PRODUCT", "obs.0.kind"), {(x.code, x.field) for x in v.violations})

    def test_m1_glb_node_kind_not_the_meet(self):
        def edit(f):
            j, vb, arrs = M._glb(f, "visual.glb")
            fid = self.r1.feature_by_owner[self.covered[0]]["feature_id"]
            next(n for n in j["nodes"] if n["extras"]["feature_id"] == fid)["extras"]["kind"] = self._other()
            M._put_glb(f, "visual.glb", j, vb)
        d = self.mk(self.b1, edit)
        v = self.vf(self.sculpt_delta(), d)
        self.assertEqual(v.status, "REJECT")
        self.assertIn(("CROSS_PRODUCT", "extras.kind"), {(x.code, x.field) for x in v.violations})

    def test_m1_all_four_kinds_changed_together_to_a_kind_that_is_not_the_meet(self):
        """the four places agree with each other but not with the assertions: a bare permission would accept it, the recomputed derivation does not"""
        o, other = self.covered[0], self._other()
        fid = self.r1.feature_by_owner[o]["feature_id"]

        def go(f):
            self.cons_obs_edit(f, o, lambda b: b.__setitem__("kind", other))
            self.feat_edit(f, lambda recs: self.rec_of(recs, o).__setitem__("kind", other))
            self.jedit(f, "provenance.json", lambda doc: next(r for r in doc["features"] if r["feature_id"] == fid).__setitem__("kind", other))
            j, vb, arrs = M._glb(f, "visual.glb")
            next(n for n in j["nodes"] if n["extras"]["feature_id"] == fid)["extras"]["kind"] = other
            M._put_glb(f, "visual.glb", j, vb)
        d = self.mk(self.b1, go)
        v = self.vf(self.sculpt_delta(), d)
        self.assertEqual(v.status, "REJECT")
        self.assertIn("CROSS_PRODUCT", codes(v))

    def test_m1_other_extras_keys_and_supporting_kinds_are_still_not_free(self):
        fid = self.r1.feature_by_owner[self.covered[0]]["feature_id"]

        def edit(f):
            j, vb, arrs = M._glb(f, "visual.glb")
            next(n for n in j["nodes"] if n["extras"]["feature_id"] == fid)["extras"]["material"] = "water_x"
            M._put_glb(f, "visual.glb", j, vb)
        v = self.vf(self.sculpt_delta(), self.mk(self.b1, edit))
        self.assertEqual(v.status, "REJECT")
        self.assertIn(("LAW_FIELD", "extras"), {(x.code, x.field) for x in v.violations})

    cons_obs_edit = T7.V7.cons_obs_edit

    def mut_prov_kind(self, kind):
        def go(f):
            self.cons_obs_edit(f, self.covered[0], lambda b: b.__setitem__("kind", kind))
        return self.mk(self.b1, go)

    def test_m1_registry_names_the_derivation(self):
        names = {ff.derivation for ff in L.FREED if ff.pattern.endswith("kind")}
        self.assertEqual(names, {"D_KIND_MEET"})
        self.assertIn("D_KIND_MEET", L.DERIVATIONS)
        self.assertEqual(L.registry_problems(), [])


# ================================================================ H2: the safety mechanisms REVIEW4 found with no test ========================================
class H2Laws(unittest.TestCase):
    """law/check level (no release): each case is a record the mechanism must judge; deleting the mechanism turns the verdict into "nothing"."""
    MV = {"m": 1, "n": 4, "topology": False, "dmax_mm": 3.0, "dz_mm": 3.0}
    O = ("R", "stacked", "F/terrain/x", "F/road/y", 0)
    LAW = L.LAWS["L-DERIVED-OWN"]

    def ctx(self, moved="mv", budget=10):
        return NS(pending={}, ran=set(), piece_budget=lambda: budget, moved_by_str=lambda s: self.MV if moved == "mv" else moved)

    @staticmethod
    def st(sep, pieces=1, extra=None):
        return NS(fields=dict({"pieces": str(pieces), "min_separation_mm_approx": str(sep)}, **(extra or {})),
                  values={"tree": {"pieces": pieces, "min_separation_mm_approx": sep}})

    def codes(self, out):
        return [(x.code, x.field) for x in out]

    # ---- L-DERIVED-OWN is part of the sculpt Delta (producer terrain.sculpt, selector {report: ownership.json}) -------------------------------------------
    def test_h2_own_control_a_small_separation_change_with_a_moved_owner_is_fine(self):
        self.assertEqual(self.LAW.check(self.ctx(), self.O, "ownership.json", self.st(5), self.st(6), {}), [])

    def test_h2_own_a_non_freed_field_of_a_stacked_record_changes(self):
        out = self.LAW.check(self.ctx(), self.O, "ownership.json", self.st(5, extra={"policy": "a"}), self.st(5, extra={"policy": "b"}), {})
        self.assertEqual(self.codes(out), [("LAW_FIELD", "policy")])

    def test_h2_own_a_stacked_change_with_no_moved_owner(self):
        out = self.LAW.check(self.ctx(moved=None), self.O, "ownership.json", self.st(5), self.st(6), {})
        self.assertEqual(self.codes(out), [("LAW_DERIVED", "stacked")])

    def test_h2_own_separation_bound(self):
        out = self.LAW.check(self.ctx(), self.O, "ownership.json", self.st(5), self.st(5000), {})
        self.assertEqual(self.codes(out), [("LAW_DERIVED", "min_separation_mm_approx")])

    def test_h2_own_piece_budget(self):
        out = self.LAW.check(self.ctx(budget=10), self.O, "ownership.json", self.st(5, pieces=1), self.st(5, pieces=999), {})
        self.assertEqual(self.codes(out), [("LAW_DERIVED", "pieces")])
        out = self.LAW.check(self.ctx(budget=None), self.O, "ownership.json", self.st(5, pieces=1), self.st(5, pieces=2), {})
        self.assertEqual(self.codes(out), [("LAW_DERIVED", "pieces")])

    @staticmethod
    def stat(a, b):
        return NS(fields={"v": str(a)}, values={"tree": a}), NS(fields={"v": str(b)}, values={"tree": b})

    def test_h2_own_the_triangle_count_never_changes(self):
        a, b = self.stat(100, 999)
        out = self.LAW.check(self.ctx(), ("R", "stats", "triangles"), "ownership.json", a, b, {})
        self.assertEqual(self.codes(out), [("LAW_DERIVED", "stats")])

    def test_h2_own_a_statistic_with_no_moved_owner(self):
        a, b = self.stat(5, 6)
        out = self.LAW.check(self.ctx(budget=None), ("R", "stats", "pieces"), "ownership.json", a, b, {})
        self.assertEqual(self.codes(out), [("LAW_DERIVED", "stats")])

    def test_h2_own_a_statistic_must_be_an_integer(self):
        a, b = self.stat(5, 6.5)
        out = self.LAW.check(self.ctx(), ("R", "stats", "pieces"), "ownership.json", a, b, {})
        self.assertEqual(self.codes(out), [("LAW_DERIVED", "stats")])

    def test_h2_own_a_statistic_over_the_budget(self):
        a, b = self.stat(5, 500)
        out = self.LAW.check(self.ctx(budget=10), ("R", "stats", "pieces"), "ownership.json", a, b, {})
        self.assertEqual(self.codes(out), [("LAW_DERIVED", "stats")])

    def test_h2_own_covers_stacked_and_stats_only_and_only_ownership_json(self):
        a, b = self.stat(5, 6)
        self.assertEqual(self.codes(self.LAW.check(self.ctx(), ("R", "other", "x"), "ownership.json", a, b, {})), [("LAW_FIELD", "-")])
        self.assertEqual(self.codes(self.LAW.check(self.ctx(), self.O, "features.arrow", a, b, {})), [("LAW_CLASS", "-")])

    # ---- Law.check: a derived attribute that is not an integer -----------------------------------------------------------------------------------------------
    def test_h2_a_derived_attribute_that_is_not_an_integer_is_refused(self):
        def mk(a):
            return NS(fields={f"attr:{n}": repr(a.get(n)) for n in a}, values={"attr_values": dict(a), "positions_q": np.zeros(9, np.int64), "assertions": []})
        ctx = NS(moved=lambda o: {"topology": False, "m": 1, "n": 4, "dmax_mm": 100.0, "dz_mm": 100.0}, pending={}, ran=set())
        P = {"classes": ["terrain"], "attrs": ["z_shore_lift_max_mm"], "attr_kinds": {"z_shore_lift_max_mm": "max"}}
        o = ("F", "terrain", "s\x1fk")
        self.assertEqual(L.LAWS["L-ZONLY"].check(ctx, o, "features.arrow", mk({"z_shore_lift_max_mm": 5}), mk({"z_shore_lift_max_mm": 7}), P), [])       # control
        out = L.LAWS["L-ZONLY"].check(ctx, o, "features.arrow", mk({"z_shore_lift_max_mm": 5}), mk({"z_shore_lift_max_mm": 5.0e9}), P)
        self.assertEqual(self.codes(out), [("LAW_DERIVED", "attr:z_shore_lift_max_mm")])

    # ---- ceilings.check: the region cannot be recomputed from the layer ---------------------------------------------------------------------------------
    def test_h2_a_region_that_cannot_be_recomputed_from_the_layer_is_a_problem(self):
        sq = [[0, 0], [10 ** 7, 0], [10 ** 7, 10 ** 7], [0, 10 ** 7]]
        d = NS(producer={"name": "terrain.sculpt"}, layer=CE.layer_digest(b"x"), entries=[NS(selector={"polygon_mm": sq}, params={})])
        with mock.patch.dict(CE.LAYER_PRODUCERS, {"terrain.sculpt": lambda *a: 1 / 0}):
            probs = CE.check(d, None, b"x")
        self.assertEqual(len(probs), 1)
        self.assertIn("cannot be recomputed", probs[0])

    # ---- d_obs_ids: the provenance ids differ from the feature's observation list -----------------------------------------------------------------------
    def test_h2_provenance_ids_that_differ_from_the_feature_list_are_refused(self):
        body = {"k": 1}
        oid = "obs-" + canon.hex_of(canon.digest_obj(body))
        o = ("F", "terrain", "s\x1fk")
        r1 = NS(prov_obs={o: [{"observation_id": oid, "body": body}]}, feature_by_owner={o: {"observations": [oid]}})
        self.assertEqual(L.d_obs_ids(NS(r1=r1), o, {}), [])
        r1 = NS(prov_obs={o: [{"observation_id": oid, "body": body}]}, feature_by_owner={o: {"observations": ["obs-" + "0" * 64]}})
        self.assertEqual([(x.code, x.field) for x in L.d_obs_ids(NS(r1=r1), o, {})], [("CROSS_PRODUCT", "obs.ids")])


class H2Kind(unittest.TestCase):
    def test_m1_assertions_without_evidence_kinds_cannot_be_recomputed(self):
        o = ("F", "terrain", "s\x1fk")
        r1 = NS(feature_by_owner={o: {"kind": "INFERRED", "assertions": [["height", "BOGUS"]]}}, prov_obs={}, prov_kind={}, glb_kind={})
        out = L.d_kind_meet(NS(r1=r1), o, {})
        self.assertEqual([(x.code, x.field) for x in out], [("CROSS_PRODUCT", "kind")])
        r1.feature_by_owner[o]["assertions"] = [["height", "INFERRED"]]
        self.assertEqual(L.d_kind_meet(NS(r1=r1), o, {}), [])


class H2Toy(V5Base):
    """through C.verify on the toy releases (the genuine sculpt is ACCEPT): a law that raises, an owner that exists in one build only"""

    def test_control_the_genuine_sculpt_is_accepted(self):
        self.assertEqual(self.vf(self.sculpt_delta()).status, "ACCEPT")

    def _boom(self, *a, **k):
        raise RuntimeError("boom")

    def test_h2_a_law_check_that_raises_is_a_violation_not_a_pass(self):
        with mock.patch.object(L.LZonly, "check", self._boom):
            v = self.vf(self.sculpt_delta())
        self.assertEqual(v.status, "REJECT")
        self.assertIn("LAW_ERROR", codes(v))

    def test_h2_a_law_post_that_raises_is_a_violation_not_a_pass(self):
        with mock.patch.object(L.LZonly, "post", self._boom):
            v = self.vf(self.sculpt_delta())
        self.assertEqual(v.status, "REJECT")
        self.assertIn("LAW_ERROR", codes(v))

    def test_h2_a_law_cross_that_raises_is_a_violation_not_a_pass(self):
        with mock.patch.object(L.LZonly, "cross", self._boom):
            v = self.vf(self.sculpt_delta())
        self.assertEqual(v.status, "REJECT")
        self.assertIn("LAW_ERROR", codes(v))

    def test_h2_an_owner_that_exists_in_one_build_only_is_a_violation(self):
        """a CONSISTENT drop of an uncovered owner's record from the layered release (the decoders are not in the way: the Release object is edited after decoding)"""
        r1 = copy.copy(self.r1)
        victim = next(k for k in sorted(r1.records) if k[0] == "features.arrow" and k[1] not in self.covered)
        r1.records = {k: v for k, v in r1.records.items() if k != victim}
        v = self.vf(self.sculpt_delta(), r1)
        self.assertEqual(v.status, "REJECT")
        self.assertIn(("OWNER_SET", victim[1]), {(x.code, x.owner) for x in v.violations})


# ================================================================ static Delta / parameter validation: one malformed input per guard ============================
class StaticValidation(unittest.TestCase):
    """REVIEW4 H2 re-audit: every DeltaError guard of Delta.from_record / loads / validate, geom_mm, _check_params and the law validate_params gets the malformed
    input that reaches exactly it (the inventory switch-off test then notices the guard's deletion: the malformed Delta would construct)"""
    R = [[0, 0], [10000, 0], [10000, 10000], [0, 10000]]

    def rec(self, producer="terrain.sculpt", law="L-ZONLY", selector=None, params=None, products=(), **top):
        sel = selector if selector is not None else {"classes": ["terrain"], "polygon_mm": self.R}
        par = params if params is not None else {"region_mm": self.R, "classes": ["terrain"]}
        r = {"schema": D.SCHEMA, "layer": "l", "baseline_recipe": "r", "baseline_ops": "none",
             "producer": {"name": producer, "version": "1", "closure_digest": "c"},
             "entries": [{"selector": sel, "products": list(products), "law": law, "params": par}]}
        r.update(top)
        return r

    def own(self, **kw):
        kw.setdefault("law", "L-DERIVED-OWN")
        kw.setdefault("params", {})
        return self.rec(**kw)

    def test_control_the_base_records_construct(self):
        D.Delta.from_record(self.rec())
        D.Delta.from_record(self.own(selector={"report": "ownership.json"}))

    def sq(self, i):
        return [[i * 3000, 0], [i * 3000 + 1000, 0], [i * 3000 + 1000, 1000], [i * 3000, 1000]]

    def cases(self):
        big = [[0, 0], [5000000, 0], [5000000, 5000000], [0, 5000000]]
        multi = [[self.sq(i)] for i in range(D.MAX_PARTS + 1)]
        e = self.rec()
        e2 = copy.deepcopy(e)
        e2["entries"][0].pop("params")
        e3 = copy.deepcopy(e)
        e3["entries"][0]["products"] = "ownership.json"
        e4 = copy.deepcopy(e)
        e4["producer"] = {"name": "x"}
        return {
            "from_record: not an o3e.delta record": (self.rec(schema="nope"), "exact key set"),
            "from_record: entry keys": (e2, "exact keys"),
            "from_record: products not a list": (e3, "products must be a list"),
            "from_record: producer keys": (e4, "producer must be"),
            "validate: baseline_ops not a string": (self.rec(baseline_ops=5), "must be a string"),
            "validate: producer fields not strings": (self.rec(producer="terrain.sculpt", **{}) | {"producer": {"name": "terrain.sculpt", "version": 1, "closure_digest": "c"}}, "producer must be"),
            "validate: too many entries": (self.rec(producer="none"), "exceed the ceiling"),
            "validate: unknown law": (self.rec(law="L-ANY"), "unknown law"),
            "validate: law not in the producer ceiling": (self.rec(law="L-OWNGEOM-Z", params={}), "may not declare law"),
            "validate: selector not an object": (self.own(selector=5), "selector must be an object"),
            "validate: keys not triples": (self.own(selector={"keys": [["a"]]}), "triples"),
            "validate: keys class outside the ceiling": (self.own(selector={"keys": [["building", "s", "k"]]}), "outside the"),
            "validate: report selector names a non-report": (self.own(selector={"report": "features.arrow"}), "report selector names"),
            "validate: classes not a non-empty list": (self.own(selector={"classes": [], "polygon_mm": self.R}), "non-empty list"),
            "validate: too many polygons": (self.own(selector={"classes": ["terrain"], "polygon_mm": multi}), "polygons exceed"),
            "validate: area over the ceiling": (self.own(selector={"classes": ["terrain"], "polygon_mm": big}), "exceeds the ceiling"),
            "validate: selector of no known shape": (self.own(selector={"foo": 1}), "selector must be exactly"),
            "validate: report-only law with a polygon selector": (self.own(selector={"classes": ["terrain"], "polygon_mm": self.R}), "report selector only"),
            "params: attrs not a list of names": (self.rec(params={"region_mm": self.R, "classes": ["terrain"], "attrs": "x"}), "attrs must be a list"),
            "params: classes not a list": (self.rec(params={"region_mm": self.R, "classes": "terrain"}), "classes must be a list"),
            "params: assertion_aspects not a list": (self.rec(params={"region_mm": self.R, "classes": ["terrain"], "assertion_aspects": "height"}), "assertion_aspects must be"),
            "L-ZONLY: region and classes are needed": (self.rec(params={"classes": ["terrain"]}), "needs region_mm and classes"),
            "L-ZONLY: classes beyond the selector's": (self.rec(params={"region_mm": self.R, "classes": ["terrain", "road"]}), "not a subset"),
            "L-ZONLY: a polygon selector is needed": (self.rec(selector={"report": "ownership.json"}), "needs a polygon selector"),
        }

    def test_each_malformed_delta_is_refused_with_its_own_message(self):
        for what, (rec, frag) in self.cases().items():
            with self.subTest(what):
                with self.assertRaises(D.DeltaError) as cm:
                    D.Delta.from_record(rec)
                self.assertIn(frag, str(cm.exception))

    def test_loads_refusals(self):
        good = json.dumps(self.rec()).encode()
        D.Delta.loads(D.Delta.from_record(self.rec()).canonical_bytes())
        for what, data, frag in (("unreadable", b"{", "unreadable delta"), ("duplicate key", b'{"a":1,"a":2}', "unreadable delta"),
                                 ("not canonical", json.dumps(self.rec(params={"region_mm": self.R, "classes": ["terrain", "terrain"]})).encode(), "round trip")):
            with self.subTest(what):
                with self.assertRaises(D.DeltaError) as cm:
                    D.Delta.loads(data)
                self.assertIn(frag, str(cm.exception))

    def test_region_with_more_polygons_than_the_hard_bound(self):
        with self.assertRaises(D.DeltaError):
            D.geom_mm([[self.sq(i)] for i in range(D.MAX_PARTS_HARD + 1)])

    def test_law_parameter_guards_called_directly(self):
        z = L.LAWS["L-ZONLY"]
        two = [[self.sq(0)], [self.sq(1)]]
        big = [[0, 0], [5000000, 0], [5000000, 5000000], [0, 5000000]]
        with self.assertRaises(D.DeltaError):
            z.validate_params({"region_mm": two, "classes": ["terrain"]}, D.CEILINGS["test"])                      # more polygons than the ceiling's one
        with self.assertRaises(D.DeltaError):
            z.validate_params({"region_mm": big, "classes": ["terrain"]}, D.CEILINGS["test"])                     # area over the ceiling
        g = L.LAWS["L-OWNGEOM-Z"]
        sel = {"keys": [["building", "s", "k"]]}
        ok = {"classes": ["building"], "base": {"F/building/s\x1fk": [0]}}
        g.validate_params(ok, D.CEILINGS["test"], sel)
        for what, par, selector in (("no classes", {"base": ok["base"]}, sel), ("base shape", {"classes": ["building"], "base": {"x": []}}, sel),
                                    ("selector not keys", ok, {"classes": ["building"], "polygon_mm": self.R}),
                                    ("base owners differ", {"classes": ["building"], "base": {"F/building/s\x1fother": [0]}}, sel)):
            with self.subTest(what):
                with self.assertRaises(D.DeltaError):
                    g.validate_params(par, D.CEILINGS["test"], selector)


if __name__ == "__main__":
    unittest.main()
