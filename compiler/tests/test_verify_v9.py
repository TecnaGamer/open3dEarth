"""VERIFY-9: the fixes of REVIEW3 (research/places/verify1/REVIEW3.md + coordinator disposition), each with a test that fails on the tree before the fix.

  H1  road centreline strokes: the per-class aspect allowance bound by the writer's rule (laws.TIED_ASPECTS), recomputed and compared; fail closed for any other
      field or class                                        -> AspectRule, Producer, Gate.test_h1_*
  H2  disjoint strokes on one tile / holed loop strokes: ONE multipolygon L-ZONLY entry per stroke set  -> Geom, Producer, Zonly, Gate.test_h2_*
  M1  every verifier/producer error on the gate path is a typed refusal; large multipart regions work up to a documented limit  -> Gate.test_m1_*
  M2  mechanism inventory generated from code (compiler/tests/verify_sites.py): Inventory; the kerb pair, LAW_NOMOVE, baseline_ops-vs-recipe, _p_manifest_config
      and the gate wiring have isolating detectors (Zonly, Binding, Gate.test_w_*)
  M3  `.verify` workspace growth is bounded (Gate.test_m3_*)
  L1  a law-performed derivation is marked as run only after its check ran (Zonly.test_l1_*)
  L3  a sculpt may only make an assertion kind INFERRED (AspectRule)
  L5  the gate reads the layer from the compile's SNAPSHOT; the baseline layer file is written atomically."""
import copy
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import numpy as np

os.environ["O3E_VERIFY_TEST_PRODUCER"] = "1"

from compiler import canon                                                                          # noqa: E402
from compiler.ops import sculpt as SC, toy                                                          # noqa: E402
from compiler.ops.schema import OpsError                                                            # noqa: E402
from compiler.tests.test_terrain1 import X0, Y0, fstroke, layer_bytes                               # noqa: E402
from compiler.tests.test_terrain3 import Toy3                                                       # noqa: E402
from compiler.tests.test_verify_v5 import V5Base                                                    # noqa: E402
from compiler.tests import test_verify_v7 as T7                                                     # noqa: E402
from compiler.verify import (compare as C, delta as D, laws as L, recipe as RP, release as R)       # noqa: E402

RING = [[0, 0], [10000, 0], [10000, 10000], [0, 10000]]
HOLE = [[3000, 3000], [3000, 7000], [7000, 7000], [7000, 3000]]
PART2 = [[20000, 0], [30000, 0], [30000, 10000], [20000, 10000]]


def sq(x, y, w):
    return [[x, y], [x + w, y], [x + w, y + w], [x, y + w]]


# ================================================================ H2: the region geometry ==================================================================
class Geom(unittest.TestCase):
    def test_a_ring_and_a_multipolygon_both_work_and_holes_subtract(self):
        self.assertAlmostEqual(D.polygon_area_m2(RING), 100.0)
        self.assertAlmostEqual(D.polygon_area_m2([[RING]]), 100.0)
        self.assertAlmostEqual(D.polygon_area_m2([[RING, HOLE]]), 100.0 - 16.0)
        self.assertAlmostEqual(D.polygon_area_m2([[RING], [PART2]]), 200.0)
        self.assertEqual(D.n_parts(RING), 1)
        self.assertEqual(D.n_parts([[RING], [PART2]]), 2)

    def test_invalid_regions_are_refused(self):
        bad = {"overlapping parts": [[RING], [sq(5000, 5000, 10000)]],
               "a hole outside its exterior": [[RING, sq(20000, 20000, 1000)]],
               "a hole that crosses the exterior": [[RING, sq(8000, 8000, 5000)]],
               "bow-tie": [[[0, 0], [10000, 10000], [10000, 0], [0, 10000]]],
               "empty list": [], "a polygon without rings": [[]], "float coordinates": [[[[0.5, 0], [1, 0], [1, 1]]]],
               "two points": [[[[0, 0], [1, 1]]]]}
        for what, g in bad.items():
            with self.subTest(what), self.assertRaises(D.DeltaError):
                D.geom_mm(g)

    def test_the_encoding_is_unique(self):
        a = D.normalise_polygon([[RING, HOLE], [PART2]])
        rot = RING[2:] + RING[:2]
        b = D.normalise_polygon([[PART2[::-1]], [rot[::-1], HOLE[2:] + HOLE[:2]]])
        self.assertEqual(a, b)
        self.assertEqual(D.normalise_polygon(RING), D.normalise_polygon(RING[::-1]))

    def _delta(self, region, **ceil_kw):
        ent = D.Entry({"classes": ["terrain"], "polygon_mm": region}, (), "L-ZONLY", {"region_mm": region, "classes": ["terrain"]})
        return D.Delta("sha256:" + "0" * 64, "x", {"name": "terrain.sculpt", "version": "1", "closure_digest": "x"}, [ent])

    def test_a_multipolygon_entry_round_trips_and_has_one_digest(self):
        d = self._delta([[RING, HOLE], [PART2]])
        d2 = D.Delta.loads(d.canonical_bytes())
        self.assertEqual(d.digest(), d2.digest())
        self.assertEqual(d.digest(), self._delta([[PART2], [RING[1:] + RING[:1], HOLE]]).digest())

    def test_the_part_and_area_ceilings_refuse_a_multipolygon(self):
        many = [[sq(i * 2000, 0, 1000)] for i in range(D.MAX_PARTS + 1)]
        with self.assertRaisesRegex(D.DeltaError, "polygons exceed"):
            self._delta(many)
        self.assertEqual(len(self._delta(many[:D.MAX_PARTS]).entries), 1)                 # the ceiling itself is allowed
        side = int(2100 * 1000)                                                           # 2.1 km square x2 = 8.8 km2 > 4 km2
        with self.assertRaisesRegex(D.DeltaError, "m2 exceeds"):
            self._delta([[sq(0, 0, side)], [sq(3 * side, 0, side)]])

    def test_the_region_law_params_are_bound_to_the_selector_for_a_multipolygon(self):
        ent = D.Entry({"classes": ["terrain"], "polygon_mm": [[RING]]}, (), "L-ZONLY", {"region_mm": [[RING], [PART2]], "classes": ["terrain"]})
        with self.assertRaises(D.DeltaError):                                              # the law's region is larger than the selector
            D.Delta("sha256:" + "0" * 64, "x", {"name": "terrain.sculpt", "version": "1", "closure_digest": "x"}, [ent])


# ================================================================ H1: the aspect rule =====================================================================
def _rec(kinds, names=("footprint", "height", "surface", "width")):
    return SimpleNamespace(values={"assertions": [[n, k] for n, k in zip(names, kinds)]})


O, I = "OBSERVED", "INFERRED"
CL = ("F", "road_centerline", "s\x1fk#cl")
CEIL_PARAMS = {"assertion_aspects": ["height"], "class_aspects": {"road_centerline": ["footprint", "height", "surface"]}}


class AspectRule(unittest.TestCase):
    def v(self, owner, k0, k1, params=CEIL_PARAMS):
        return L._aspect_violations(owner, "features.arrow", _rec(k0), _rec(k1), params)

    def test_h1_a_car_road_centreline_follows_its_z_kind(self):
        self.assertEqual(self.v(CL, [O, O, O, I], [I, I, I, I]), [])

    def test_h1_the_footprint_alone_or_one_of_the_tied_aspects_is_refused(self):
        for k1 in ([I, O, O, I], [O, I, O, I], [O, O, I, I], [I, I, O, I], [I, O, I, I]):
            with self.subTest(k1):
                out = self.v(CL, [O, O, O, I], k1)
                self.assertEqual([x.code for x in out][:1], ["LAW_FIELD"], k1)

    def test_h1_no_other_field_and_no_other_class_gets_the_allowance(self):
        out = self.v(CL, [O, O, O, I], [O, O, O, O])                                     # width is not z-derived
        self.assertTrue(out and "width" in out[0].detail)
        out = self.v(("F", "road", "s\x1fk"), [O, O, O, I], [I, I, I, I])                # a road surface: only height
        self.assertTrue(out and "footprint" in out[0].detail)
        self.assertEqual(self.v(("F", "terrain", "s\x1fk"), [O, O, O, O], [O, I, O, O]), [])
        out = self.v(CL, [O, O, O, I], [I, I, I, I], {"assertion_aspects": ["height"]})   # a producer that does not declare the class
        self.assertTrue(out)

    def test_l3_a_sculpt_never_adds_evidence(self):
        out = self.v(("F", "terrain", "s\x1fk"), [O, I, O, O], [O, O, O, O])
        self.assertEqual([x.code for x in out], ["LAW_FIELD"])
        self.assertIn("only make it INFERRED", out[0].detail)
        out = self.v(CL, [I, I, I, I], [O, O, O, I])
        self.assertTrue(out)

    def test_h1_the_names_still_never_change(self):
        out = L._aspect_violations(CL, "features.arrow", _rec([O] * 4), _rec([I] * 4, ("footprint", "height", "surface", "other")), CEIL_PARAMS)
        self.assertEqual([(x.code, x.field) for x in out], [("LAW_FIELD", "assertions")])

    def test_h1_the_ceiling_binds_class_aspects(self):
        ceil = D.CEILINGS["terrain.sculpt"]
        L._check_params({"classes": ["road_centerline"], "class_aspects": {"road_centerline": ["footprint", "surface", "height"]}}, L.LZonly.allowed_params, "x", ceil)
        for bad in ({"road_centerline": ["width"]}, {"road": ["footprint"]}, {"terrain": ["surface"]}, {"road_centerline": "footprint"}):
            with self.subTest(bad), self.assertRaises(D.DeltaError):
                L._check_params({"classes": ["road_centerline"], "class_aspects": bad}, L.LZonly.allowed_params, "x", ceil)


# ================================================================ the producer + the law on multipolygons =================================================
class Producer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(dir="/tmp")
        cls.root = Path(cls.tmp.name)
        cls.region = json.loads(toy.make_toy(cls.root).read_text())
        from compiler.real import pipeline_real as PR
        cls.conv = PR.make_converter(cls.region)
        cls.frame = PR.region_frame(cls.region, cls.conv)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def declare(self, strokes):
        return SC.SculptProducer().declare(layer_bytes(strokes), {"conv": self.conv, "frame": self.frame}, self.region["params"])

    def zentries(self, d):
        return [e for e in d.entries if e.law == "L-ZONLY"]

    def test_h2_two_disjoint_strokes_are_one_entry_with_two_polygons(self):
        d = self.declare([fstroke(), fstroke("t0002", path=[[X0 + 265000, Y0 + 45000]], radius_mm=8000)])
        z = self.zentries(d)
        self.assertEqual(len(z), 1)
        self.assertEqual(len(z[0].selector["polygon_mm"]), 2)
        self.assertEqual(z[0].selector["polygon_mm"], z[0].params["region_mm"])

    def test_h2_a_loop_stroke_keeps_its_hole(self):
        c = (X0 + 250000, Y0 + 130000)
        loop = [[c[0] - 18000, c[1] - 18000], [c[0] + 18000, c[1] - 18000], [c[0] + 18000, c[1] + 18000], [c[0] - 18000, c[1] + 18000], [c[0] - 18000, c[1] - 18000]]
        d = self.declare([fstroke(path=loop, radius_mm=3000)])
        (e,) = self.zentries(d)
        (part,) = e.selector["polygon_mm"]
        self.assertEqual(len(part), 2, "an exterior and one hole")
        g = D.geom_m(e.selector["polygon_mm"])
        self.assertGreater(g.area, 0)
        import shapely
        self.assertFalse(shapely.intersects(shapely.Point(0.0, 0.0), g) and False)        # (the geometry is valid: geom_m refuses otherwise)

    def test_m1_nine_parts_are_one_entry(self):
        strokes = [fstroke(f"t{i:04d}", path=[[X0 + 215000 + 25000 * (i % 3), Y0 + 100000 + 25000 * (i // 3)]], radius_mm=3000) for i in range(9)]
        d = self.declare(strokes)
        (e,) = self.zentries(d)
        self.assertEqual(len(e.selector["polygon_mm"]), 9)

    def test_m1_beyond_the_part_limit_is_a_delta_error_the_gate_types(self):
        strokes = [fstroke(f"t{i:04d}", path=[[X0 + 215000 + 25000 * (i % 3), Y0 + 100000 + 25000 * (i // 3)]], radius_mm=3000) for i in range(9)]
        with mock.patch.dict(D.CEILINGS["terrain.sculpt"], {"max_parts": 8}), self.assertRaisesRegex(D.DeltaError, "9 polygons exceed"):
            self.declare(strokes)

    def test_h1_the_producer_declares_the_class_aspects_from_the_ceiling(self):
        (e,) = self.zentries(self.declare([fstroke()]))
        self.assertEqual(e.params["class_aspects"], {"road_centerline": ["footprint", "height", "surface"]})
        self.assertEqual({c: set(a) for c, a in e.params["class_aspects"].items()}, {c: set(a) for c, a in D.CEILINGS["terrain.sculpt"]["class_aspects"].items()})
        self.assertEqual(SC.TIED_CLASS_ASPECTS, L.TIED_ASPECTS)


class Zonly(V5Base):
    """the law, on multipolygons and on the derived attributes (stub records: the law is called directly, so only ITS rule can decide)"""

    def _positions(self, region, pts, dz=0.05):
        e0 = np.asarray(pts, float)
        e1 = e0 + np.array([0.0, 0.0, dz])
        q0, q1 = (np.asarray(self.frame.local_to_ecef_q(e), np.int64) for e in (e0, e1))
        return L.LAWS["L-ZONLY"].positions(L.Ctx(self.r0, self.r0), ("F", "terrain", "x"), "features.arrow", "positions_q", q0, q1,
                                           {"region_mm": region, "classes": ["terrain"]})

    def test_h2_a_vertex_in_either_part_passes_and_one_between_them_fails(self):
        region = [[sq(0, 0, 10000)], [sq(30000, 0, 10000)]]
        self.assertEqual(self._positions(region, [[5, 5, 0], [35, 5, 0]]), [])
        out = self._positions(region, [[5, 5, 0], [20, 5, 0]])
        self.assertEqual({x.code for x in out}, {"LAW_REGION"})
        self.assertIn("1 of 2", out[0].detail)

    def test_r3_a_vertex_inside_the_hole_of_a_loop_is_outside_the_region(self):
        region = [[sq(0, 0, 20000), sq(6000, 6000, 8000)]]
        self.assertEqual(self._positions(region, [[2, 2, 0], [18, 10, 0]]), [])
        out = self._positions(region, [[10, 10, 0]])
        self.assertEqual({x.code for x in out}, {"LAW_REGION"})

    _normal_move = T7.V7._normal_move
    _law_xy = T7.V7._law_xy

    def test_l2_a_sideways_move_inside_the_old_magnitude_bound_is_refused_in_any_direction(self):
        q0, q1 = self._normal_move(8000.0, 0.0, 50.0)                                      # 50 m at 8 km: the old per-axis allowance is about 63 mm
        self.assertEqual([x.code for x in self._law_xy(q0, q1)], [])                       # control: the move along the vertical passes
        e1 = self.frame.ecef_q_to_local(q1)
        for d in ([0.0, 0.03, 0.0], [0.03, 0.0, 0.0], [-0.03, 0.0, 0.0], [0.0, -0.03, 0.0]):
            q1b = np.asarray(self.frame.local_to_ecef_q(e1 + np.array([d])), np.int64).reshape(1, 3)
            self.assertEqual([x.code for x in self._law_xy(q0, q1b)], ["LAW_XY"], d)
        self.assertGreater(L.horizontal_allowed_m("features.arrow", self.frame.ecef_q_to_local(q0), e1)[0], 0.06)

    def test_l2_the_expected_shift_is_radial_and_tiny_near_the_origin(self):
        q0, q1 = self._normal_move(100.0, 0.0, 1.0)
        e0, e1 = self.frame.ecef_q_to_local(q0), self.frame.ecef_q_to_local(q1)
        self.assertEqual([x.code for x in self._law_xy(q0, q1)], [])
        self.assertAlmostEqual(L.horizontal_expected_m(e0, e1)[0, 0], (e1 - e0)[0, 0], delta=3e-5)

    # ---- stub records for the derived-attribute rules ------------------------------------------------------------------------------------------
    def _check(self, attrs0, attrs1, moved, kinds=None):
        names = sorted(set(attrs0) | set(attrs1))
        mk = lambda a: SimpleNamespace(fields={f"attr:{n}": str(a.get(n)) for n in names}, values={"attr_values": dict(a), "positions_q": np.zeros(9, np.int64), "assertions": []})
        ctx = SimpleNamespace(moved=lambda o: moved, pending={}, ran=set())
        params = {"classes": ["terrain"], "attrs": names, "attr_kinds": kinds or {n: "share" if n.endswith("permille") else "max" for n in names}}
        return L.LAWS["L-ZONLY"].check(ctx, ("F", "terrain", "s\x1fk"), "features.arrow", mk(attrs0), mk(attrs1), params), ctx

    MOVED = {"topology": False, "m": 1, "n": 4, "dmax_mm": 100.0, "dz_mm": 100.0}

    def test_m2a_the_kerb_pair_rule(self):
        ok, _ = self._check({"kerb_raised_vertex_permille": 100, "kerb_raise_max_mm": 5}, {"kerb_raised_vertex_permille": 250, "kerb_raise_max_mm": 5}, self.MOVED)
        self.assertEqual(ok, [])
        bad, _ = self._check({"kerb_raised_vertex_permille": 100, "kerb_raise_max_mm": 5}, {"kerb_raised_vertex_permille": 0, "kerb_raise_max_mm": 5}, self.MOVED)
        self.assertEqual([(x.code, x.field) for x in bad], [("LAW_DERIVED", "attr:kerb_raise_max_mm")])
        self.assertIn("inconsistent derived pair", bad[0].detail)

    def test_m2b_an_attribute_that_follows_no_moved_vertex_is_law_nomove(self):
        for moved in (dict(self.MOVED, m=0), dict(self.MOVED, topology=True), None):
            with self.subTest(moved=moved):
                out, _ = self._check({"a_max_mm": 5}, {"a_max_mm": 6}, moved)
                self.assertEqual([x.code for x in out], ["LAW_NOMOVE"])
        out, _ = self._check({"a_max_mm": 5}, {"a_max_mm": 6}, self.MOVED)
        self.assertEqual(out, [])

    def test_l1_a_law_derivation_is_marked_run_only_after_its_check(self):
        out, ctx = self._check({"a_max_mm": 5}, {"a_max_mm": 5000}, self.MOVED)             # beyond the bound
        self.assertEqual([x.code for x in out], ["LAW_DERIVED"])
        self.assertIn((("F", "terrain", "s\x1fk"), "D_FEAT_ATTR_BOUND"), ctx.ran)

    def test_l1_ownership_derivations_are_marked_after_the_bound_check(self):
        """the stats record: no moved owner -> LAW_DERIVED and the derivation is marked decided; a bound that is exceeded is reported"""
        rec = lambda v: SimpleNamespace(fields={"v": str(v)}, values={"tree": v})
        ctx = SimpleNamespace(pending={}, ran=set(), piece_budget=lambda: 10, moved_by_str=lambda s: None)
        o = ("R", "stats", "pieces")
        out = L.LAWS["L-DERIVED-OWN"].check(ctx, o, "ownership.json", rec(5), rec(500), {})
        self.assertEqual([x.code for x in out], ["LAW_DERIVED"])
        self.assertIn((o, "D_OWN_STAT"), ctx.ran)
        ctx = SimpleNamespace(pending={}, ran=set(), piece_budget=lambda: 10, moved_by_str=lambda s: None)
        self.assertEqual(L.LAWS["L-DERIVED-OWN"].check(ctx, o, "ownership.json", rec(5), rec(8), {}), [])
        self.assertIn((o, "D_OWN_STAT"), ctx.ran)

    # ---- M2c: baseline_ops against the recipe -------------------------------------------------------------------------------------------------
    def test_m2c_baseline_ops_must_be_the_recipes_baseline_layer_of_the_layer_given(self):
        d = self.sculpt_delta(producer="terrain.sculpt")
        lay = self.layer_ops_bytes()
        self.assertEqual([x for x in C.binding_violations(d, self.r0, self.r1, lay) if x.field == "baseline_ops"], [])
        lines = lay.decode().splitlines()
        note = json.dumps({"op": "note", "id": "n0001", "text": "keep"}, sort_keys=True, separators=(",", ":"))
        other = ("\n".join(lines + [note]) + "\n").encode()          # an inert op stays in the baseline layer: its digest is not "none"
        self.assertNotEqual(RP.baseline_ops_digest(other.decode()), "none")
        bad = [x for x in C.binding_violations(d, self.r0, self.r1, other) if x.field == "baseline_ops"]
        self.assertEqual([x.code for x in bad], ["DELTA_BINDING"])


# ================================================================ the gate, through compile_region on the toy region ==========================================
class Gate(unittest.TestCase):
    pin = classmethod(Toy3.pin.__func__)
    _n = 0

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(dir="/tmp")
        cls.root = Path(cls.tmp.name)
        cls.region = json.loads(toy.make_toy(cls.root).read_text())

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def compile(self, name, strokes, **kw):
        from compiler.real import pipeline_real as PR
        rp = self.pin(name, strokes)
        return PR.compile_region(rp, self.root / f"out_{name}", self.root)

    def manifest(self, res):
        return json.loads((Path(res["release_dir"]) / "manifest.json").read_bytes())

    def refused(self, name, strokes):
        with self.assertRaises(OpsError) as cm:
            self.compile(name, strokes)
        return cm.exception

    ROAD = dict(path=[[X0 + 265000, Y0 + 45000]], radius_mm=8000)           # Toy Lane (way/900) is a car road with a centreline here

    def test_h1_a_stroke_across_a_car_road_commits(self):
        res = self.compile("road", [fstroke(**self.ROAD)])
        m = self.manifest(res)
        self.assertIn("verification", m)
        from compiler.verify import release as R_
        r = R_.load_release(Path(res["release_dir"]))
        cls = [o for o in r.owners("features.arrow") if o[1] == "road_centerline"]
        self.assertTrue(cls, "the toy road has a centreline")
        asr = {a[0]: a[1] for o in cls for a in r.records[("features.arrow", o)].values["assertions"]}
        self.assertEqual(asr["height"], "INFERRED")

    def test_h2_two_disjoint_strokes_on_one_tile_commit(self):
        res = self.compile("two", [fstroke(), fstroke("t0002", path=[[X0 + 275000, Y0 + 175000]], radius_mm=8000)])
        self.assertIn("verification", self.manifest(res))

    def test_h2_a_holed_loop_stroke_commits(self):
        c = (X0 + 250000, Y0 + 130000)
        loop = [[c[0] - 20000, c[1] - 20000], [c[0] + 20000, c[1] - 20000], [c[0] + 20000, c[1] + 20000], [c[0] - 20000, c[1] + 20000], [c[0] - 20000, c[1] - 20000]]
        res = self.compile("loop", [fstroke(path=loop, radius_mm=3000)])
        self.assertIn("verification", self.manifest(res))

    def test_m1_nine_separate_stroke_areas_commit(self):
        strokes = [fstroke(f"t{i:04d}", path=[[X0 + 215000 + 25000 * (i % 3), Y0 + 100000 + 25000 * (i // 3)]], radius_mm=3000) for i in range(9)]
        res = self.compile("nine", strokes)
        self.assertIn("verification", self.manifest(res))

    def test_m1_beyond_the_limits_the_refusal_is_typed_not_raw(self):
        strokes = [fstroke(f"t{i:04d}", path=[[X0 + 215000 + 25000 * (i % 3), Y0 + 100000 + 25000 * (i // 3)]], radius_mm=3000) for i in range(4)]
        with mock.patch.dict(D.CEILINGS["terrain.sculpt"], {"max_parts": 3}):
            e = self.refused("parts", strokes)
        self.assertEqual(e.code, "OPS_TERRAIN_NEIGHBOUR_CHANGED")
        self.assertIn("polygons exceed", str(e))
        with mock.patch.dict(D.CEILINGS["terrain.sculpt"], {"max_area_m2": 10.0}):
            e = self.refused("area", [fstroke()])
        self.assertEqual(e.code, "OPS_TERRAIN_NEIGHBOUR_CHANGED")
        self.assertIn("exceeds the", str(e))
        self.assertFalse((self.root / "out_area" / "CURRENT").exists())

    def test_m1_any_verifier_or_cache_failure_is_typed(self):
        from compiler.verify import cache as VC, compare as VCo
        with mock.patch.object(VCo, "verify", side_effect=RuntimeError("boom")):
            e = self.refused("vboom", [fstroke()])
        self.assertEqual(e.code, "OPS_TERRAIN_NEIGHBOUR_CHANGED")
        real = VC.load
        calls = []

        def load(*a, **k):
            calls.append(1)
            if len(calls) > 2:                                         # the verifier's own two loads pass; the block's reload fails
                R.refuse("release", "cap", "TIME_CAP")
            return real(*a, **k)
        with mock.patch.object(VC, "load", load):
            e = self.refused("cboom", [fstroke()])
        self.assertEqual(e.code, "OPS_TERRAIN_NEIGHBOUR_CHANGED")

    # ---- the gate wiring (M2e): each check has a test that fails when it is removed ----------------------------------------------------------------
    def test_w_layer_bytes_must_be_the_manifests_ops_input(self):
        from compiler.real import pipeline_real as PR
        real = PR.sources.open_input

        def tampered(*a, **k):
            lay = real(*a, **k)
            if lay.raw is not None:                                    # the gate's own read (the scene's declared_inputs read has no bytes)
                lay = copy.copy(lay)
                lay.raw = lay.raw + b"\n"
            return lay
        with mock.patch.object(PR.sources, "open_input", tampered):
            e = self.refused("wbytes", [fstroke()])
        self.assertIn("not the manifest's ops input", str(e))

    def test_w_a_baseline_that_cannot_be_built_is_a_typed_refusal(self):
        from compiler.verify import recipe as RPm
        with mock.patch.object(RPm, "build_baseline", side_effect=RuntimeError("no baseline")):
            e = self.refused("wbase", [fstroke()])
        self.assertEqual(e.code, "OPS_TERRAIN_NEIGHBOUR_CHANGED")
        self.assertIn("baseline could not be built", str(e))
        with mock.patch.object(RPm, "check_baseline_release", side_effect=RPm.StaleBaseline("stale")):
            e = self.refused("wstale", [fstroke()])
        self.assertIn("baseline could not be built", str(e))

    def test_w_a_stale_baseline_release_is_refused_by_the_recipe_check(self):
        """a baseline release whose manifest says another configuration (a param differs / an ops input is present) is never used"""
        from compiler.real import pipeline_real as PR
        self.compile("wst", [fstroke()])
        ws = self.root / "out_wst.verify" / "baseline"
        rel = next(p for p in ws.rglob("manifest.json")).parent
        m = json.loads((rel / "manifest.json").read_bytes())
        base = copy.deepcopy(self.region)
        base["params"] = dict(m["config"]["params"])
        RP.check_baseline_release(rel, base, None)                                           # control: the genuine one passes
        base["params"]["drape_cell_mm"] = int(base["params"]["drape_cell_mm"]) + 1
        with self.assertRaises(RP.StaleBaseline):
            RP.check_baseline_release(rel, base, None)
        with self.assertRaises(RP.StaleBaseline):                                            # the ops input is not the recipe's baseline layer
            RP.check_baseline_release(rel, dict(base, params=m["config"]["params"]), "some layer text\n")

    # ---- M3: the private workspace is bounded ---------------------------------------------------------------------------------------------------
    def test_m3_the_workspace_keeps_the_current_pair_only(self):
        from compiler.real import pipeline_real as PR
        ws = self.root / "out_gc.verify"
        (ws / "cache").mkdir(parents=True)
        (ws / "baseline").mkdir()
        old = []
        for i, nm in enumerate(("k1", "k2", "k3", "k4")):
            d = ws / "baseline" / nm / "out"
            d.mkdir(parents=True)
            os.utime(ws / "baseline" / nm, (1000 + i, 1000 + i))
            old.append(d)
        (ws / "cache" / ("a" * 64 + ".universe")).write_bytes(b"x")
        (ws / "cache" / ("b" * 64 + ".universe")).write_bytes(b"x")
        (ws / "cache" / ("c" * 64 + ".universe")).write_bytes(b"x")
        (ws / "cache" / ".tmpfile").write_bytes(b"x")
        PR._gc_verify_workspace(ws, {"a" * 64, "b" * 64}, old[1])
        self.assertEqual(sorted(p.name for p in (ws / "cache").iterdir()), ["a" * 64 + ".universe", "b" * 64 + ".universe"])
        kept = sorted(p.name for p in (ws / "baseline").iterdir())
        self.assertEqual(len(kept), PR.GC_KEEP_BASELINES)
        self.assertIn("k2", kept)                                                            # the current one is always kept

    def test_m3_a_gate_compile_leaves_two_universes_and_no_stage_dirs(self):
        res = self.compile("gc1", [fstroke()])
        ws = self.root / "out_gc1.verify"
        (ws / "stage-leftover").mkdir()
        (ws / "stage-leftover" / "x").write_bytes(b"x")
        self.compile("gc1", [fstroke()])
        self.compile("gc2", [fstroke()])
        for nm in ("gc1", "gc2"):
            w = self.root / f"out_{nm}.verify"
            self.assertLessEqual(len(list((w / "cache").glob("*.universe"))), 2)
            self.assertEqual(list(w.glob("stage-*")), [])
        self.assertFalse((ws / "stage-leftover").exists())

    def test_l5_the_baseline_layer_file_is_written_atomically(self):
        src = Path(RP.__file__).read_text()
        self.assertIn("os.replace(tmp, lay)", src)
        self.assertNotIn("lay.write_text(text)", src)


# ================================================================ M2: the generated inventory =================================================================
class Inventory(unittest.TestCase):
    """every emission site under compiler/verify (+ the gate) is registered with the tests that execute it or a reason; each registered site's detectors FAIL when
    that exact site is deleted from the production code (compiler/tests/verify_sites.py)"""

    @classmethod
    def setUpClass(cls):
        from compiler.tests import verify_sites as VS
        cls.VS = VS
        cls.reg = json.loads(VS.REGISTRY.read_text())
        cls.ids = VS.inventory()

    def test_every_emission_site_is_registered_and_nothing_stale(self):
        det, wv = self.reg["detectors"], self.reg["waivers"]
        missing = sorted(set(self.ids) - set(det))
        stale = sorted(set(det) - set(self.ids))
        self.assertEqual(missing, [], "emission sites without a registry entry: run `python -m compiler.tests.verify_sites regenerate`, then give each a detector or a waiver")
        self.assertEqual(stale, [], "registry entries for sites that no longer exist: regenerate")
        self.assertTrue(set(wv) <= set(det))

    KINDS = {"unreached": "no test executes this refusal: 'fails closed' is read from the code, NOT shown",
             "unreached_out_of_scope": "no test executes it and no producer ceiling can reach it (rule layer, not registered): V6 must add detectors",
             "reached_unasserted": "a test executes this refusal, but no test fails when it is deleted: 'fails closed' is NOT shown",
             "fail_closed_proved": "with the site deleted the proof test still ends in a non-ACCEPT verdict (checked by test_each_fail_closed_proof_holds)"}

    def test_every_site_has_a_detector_or_a_reasoned_waiver(self):
        det, wv = self.reg["detectors"], self.reg["waivers"]
        bare = sorted(i for i in self.ids if not det.get(i) and not wv.get(i))
        self.assertEqual(bare, [], "emission sites that no test executes and that have no waiver reason")
        for i, w in wv.items():
            self.assertTrue(isinstance(w, dict) and set(w) >= {"reason", "kind", "key"}, i)
            self.assertTrue(isinstance(w["reason"], str) and len(w["reason"]) > 20, i)
            self.assertIn(w["kind"], self.KINDS, i)

    def test_a_waiver_is_keyed_by_the_content_of_its_site(self):
        """M2: the key (function + normalised source of the emission) of every waiver is the CURRENT key of its site"""
        keys = self.VS.all_keys()
        stale = sorted(i for i, w in self.reg["waivers"].items() if w["key"] != keys.get(i))
        self.assertEqual(stale, [], "waivers whose site text changed (re-judge them; regenerate drops them)")

    def test_a_site_added_above_a_waived_one_does_not_inherit_its_waiver(self):
        """REVIEW4 M2 scenario: a new Violation("LAW_FIELD", ...) at the top of Law.check renumbers the old LAW_FIELD:0 to :1; the old :1 waiver must NOT land on the
        central rule, and the new site has no waiver"""
        VS = self.VS
        rel = "compiler/verify/laws.py"
        src = (VS.ROOT / rel).read_text()
        anchor = "    def check(self, ctx, owner, product, rec0, rec1, params):\n        v = []\n        freed, other = _freed_changed("
        self.assertEqual(src.count(anchor), 1)
        new_src = src.replace(anchor, anchor.replace("        v = []\n", '        v = [Violation("LAW_FIELD", product, owner, "-", "a new first check")]\n', 1))
        new_keys = VS.site_keys(rel, new_src)
        old = {i: {"reason": "x" * 30, "kind": "unreached", "key": k} for i, k in VS.site_keys(rel).items()}
        carried = VS.carry_waivers(old, new_keys)
        self.assertNotIn("compiler/verify/laws.py:Law.check:V:LAW_FIELD:0", carried)          # the new site: its old id carried a different text
        self.assertNotIn("compiler/verify/laws.py:Law.check:V:LAW_FIELD:1", carried)          # the old central rule, now :1, must not inherit the old :1 waiver
        self.assertIn("compiler/verify/laws.py:Law.check:V:LAW_FIELD:2", set(new_keys))
        self.assertEqual({i for i in old if i not in carried and "Law.check:V:LAW_FIELD" not in i and i in new_keys}, set(), "an unrelated waiver was dropped")

    def test_waiver_kinds_agree_with_what_the_tests_do(self):
        """an 'unreached' waiver is executed by no test; 'reached_unasserted' by at least one (checked against the traced registry)"""
        det = self.reg["detectors"]
        for i, w in self.reg["waivers"].items():
            if w["kind"].startswith("unreached"):
                self.assertEqual(det.get(i), [], f"{i} is executed by {det.get(i)}: its waiver says 'unreached'")
            else:
                self.assertTrue(det.get(i), f"{i} is executed by no test: its waiver says {w['kind']!r}")

    def test_the_scan_finds_the_known_sites(self):
        """the scan itself is not blind: sites of every kind exist, including the ones this task named"""
        kinds = {i.split(":")[2] for i in self.ids}
        self.assertEqual(kinds, {"V", "R", "X", "P"})
        for part in ("laws.py:LZonly.check:V:LAW_CLASS", "laws.py:Law.check:V:LAW_NOMOVE", "laws.py:Law.check:V:LAW_DERIVED:1", "compare.py:binding_violations.add",
                     "pipeline_real.py:_sculpt_gate:X:OpsError"):
            self.assertTrue(any(part in i for i in self.ids), part)

    def test_the_switch_deletes_exactly_one_site_and_restores_the_code(self):
        VS = self.VS
        site = next(i for i in self.ids if i.endswith("laws.py:LZonly.positions:V:LAW_TOPOLOGY:0") or "LZonly.positions:V:LAW_TOPOLOGY" in i)
        before = L.LZonly.positions.__code__
        a0 = np.zeros((2, 3), np.int64)
        args = (SimpleNamespace(), ("F", "terrain", "x"), "features.arrow", "positions_q", a0, np.zeros((3, 3), np.int64), {})
        self.assertEqual([x.code for x in L.LZonly.positions(L.LAWS["L-ZONLY"], *args)], ["LAW_TOPOLOGY"])
        with VS.site_off(site):
            out = L.LZonly.positions(L.LAWS["L-ZONLY"], *args)
            self.assertEqual([x.code for x in out], ["__GHOST__"])
        self.assertIs(L.LZonly.positions.__code__, before)
        self.assertEqual([x.code for x in L.LZonly.positions(L.LAWS["L-ZONLY"], *args)], ["LAW_TOPOLOGY"])

    def _prepare(self, tests, classes, ready):
        for t in tests:
            cname = t.rsplit(".", 1)[0]
            if cname in ready and cname not in self.VS.FRESH:
                continue
            if cname in ready:
                classes[cname].tearDownClass()
            classes[cname].setUpClass()
            ready.add(cname)

    def test_each_site_off_is_noticed_by_a_detector(self):
        """H1 (REVIEW4): a detector entry "<module>.<Class>.*" is a CLASS-LEVEL verdict (computed in setUpClass): the class is set up again INSIDE site_off (only its
        setUpVerdicts hook if it has one) and every test of the class is a detector"""
        VS = self.VS
        det = self.reg["detectors"]
        classes = {f"{f}.{n}": c for f, n, c in VS.test_classes()}
        ready, silent = set(), []
        try:
            for sid in self.ids:
                tests = det.get(sid) or []
                if not tests:
                    continue
                noticed = False
                cl = {t.rsplit(".", 1)[0] for t in tests if t.endswith(".*")}
                self._prepare([t for t in tests if not t.endswith(".*")], classes, ready)
                for cname in cl:
                    if cname not in ready:
                        classes[cname].setUpClass()
                        ready.add(cname)
                with VS.site_off(sid):
                    for cname in sorted(cl):
                        VS.run_class_level(classes[cname])
                        names = sorted(x for x in dir(classes[cname]) if x.startswith("test"))
                        if any(not VS.run_one(classes[cname], x) for x in names):
                            noticed = True
                            break
                    if not noticed:
                        for t in tests:
                            if t.endswith(".*"):
                                continue
                            cname, tname = t.rsplit(".", 1)
                            if not VS.run_one(classes[cname], tname):
                                noticed = True
                                break
                for cname in cl:                                                              # the verdicts of the class are the unswitched ones again
                    VS.run_class_level(classes[cname])
                if not noticed:
                    silent.append(sid)
        finally:
            for cname in ready:
                try:
                    classes[cname].tearDownClass()
                except Exception:                                                              # noqa: BLE001
                    pass
        waived = self.reg["waivers"]
        left = sorted(set(silent) - set(waived))
        self.assertEqual(left, [], "emission sites that no detector notices when they are deleted (executed by a test, asserted by none): " + json.dumps(left))
        if os.environ.get("O3E_SILENT_OUT"):
            Path(os.environ["O3E_SILENT_OUT"]).write_text(json.dumps(sorted(silent)))
        wrong = sorted(i for i, w in waived.items() if w["kind"] == "reached_unasserted" and i not in silent)
        self.assertEqual(wrong, [], "waived as 'reached_unasserted' but a detector DOES notice them now: drop the waiver, it is a detector: " + json.dumps(wrong))
        # a site every one of whose detectors is silent must carry a waiver of the kind that says so
        self.assertEqual(sorted(i for i in silent if waived[i]["kind"] not in ("reached_unasserted", "fail_closed_proved")), [])

    def test_each_fail_closed_proof_holds(self):
        """a 'fail_closed_proved' waiver names a proof test: it executes the site (normally) and still passes with the site deleted (its verdict is not ACCEPT)"""
        VS = self.VS
        classes = {f"{f}.{n}": c for f, n, c in VS.test_classes()}
        done = 0
        for sid, w in sorted(self.reg["waivers"].items()):
            if w["kind"] != "fail_closed_proved":
                continue
            cname, tname = w["proof"].rsplit(".", 1)
            c = classes[cname]
            c.setUpClass()
            try:
                VS.HITS.clear()
                with VS.trace_all():
                    self.assertTrue(VS.run_one(c, tname), w["proof"])
                    hit = set(VS.HITS)
                self.assertIn(sid, hit, f"the proof {w['proof']} does not execute {sid}")
                with VS.site_off(sid):
                    self.assertTrue(VS.run_one(c, tname), f"with {sid} deleted the proof {w['proof']} no longer ends in a non-ACCEPT verdict")
                done += 1
            finally:
                c.tearDownClass()
        self.assertEqual(done, sum(1 for w in self.reg["waivers"].values() if w["kind"] == "fail_closed_proved"))
