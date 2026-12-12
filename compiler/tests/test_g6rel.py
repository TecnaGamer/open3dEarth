"""G6-1 tests: size-relative footprint tolerance with an exact outline-support check, opt-in (lidar_shapes.footprint_support,
`produce` with g6_rel; research/places/g6/DESIGN.md). Synthetic fixtures only.
Run: O3E_TEST_TMP=... nice -n 19 <venv python> -I -B -m unittest discover -s compiler/tests -t . -p test_g6rel.py
Mutation harness: <data>/build/tmp/g6/r5/mut.py."""
import copy
import hashlib
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
import shapely

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "compiler" / "adapters")]

from beamng import lidar_shapes as LS  # noqa: E402
from beamng.release import Release  # noqa: E402
from compiler.tests import test_acc2 as A2  # noqa: E402
from compiler.tests import test_acc8 as A8  # noqa: E402
from compiler.tests import test_demo10 as T10  # noqa: E402
from compiler.tests import test_demo14 as T14  # noqa: E402
from compiler.tests import test_lidar1 as T1  # noqa: E402

TALL = T14.TALL
PRM = dict(LS.P_PLANES, **LS.G6REL_KEYS)


class Bld:
    def __init__(self, fp, base=0.0):
        self.footprint, self.base = fp, base


def rect(w, h):
    return shapely.box(0, 0, w, h)


def shell(S, K=None, z0=0.0, z1=10.0, kz=None):
    """(V, T) with an up-facing roof plan S at z1 and a down-facing cap plan K at z0 (or kz). Walls are not needed by
    footprint_support (it reads only up- and down-facing triangles)."""
    K = S if K is None else K
    V, T = [], []
    for g, z, up in ((S, z1, True), (K, z0 if kz is None else kz, False)):
        for tri in shapely.get_parts(shapely.constrained_delaunay_triangles(g)):
            c = np.asarray(tri.exterior.coords)[:3]
            if shapely.is_ccw(tri.exterior) != up:
                c = c[::-1]
            T.append([len(V), len(V) + 1, len(V) + 2])
            V += [[x, y, z] for x, y in c]
    return np.array(V), np.array(T)


def outset(g, d):
    return g.buffer(d, join_style="mitre")


def verdict(F, S, K=None, **kw):
    V, T = shell(S, K, **kw)
    return LS.footprint_support(V, T, Bld(F), PRM)


class Rule(unittest.TestCase):
    # ---- size-relative behaviour -------------------------------------------------------------------------------------
    def test_large_building_with_snap_noise_is_admitted_where_the_absolute_gate_refuses(self):
        F = rect(200, 120)                                           # L = 640 m
        S = outset(F, 0.0008)                                        # 0.8 mm everywhere: sd 0.51 m2 >> 0.05
        self.assertGreaterEqual(S.symmetric_difference(F).area, LS.P["G6_max_m2"])
        ok, ev = verdict(F, S)
        self.assertTrue(ok, ev)

    def test_relative_bar_is_per_metre_and_scales_with_size(self):
        for d, want in ((0.0009, True), (0.0011, False)):             # 1 mm per metre of outline, large and small
            for F in (rect(200, 120), rect(3, 3)):
                ok, ev = verdict(F, outset(F, d))
                self.assertEqual(ok, want, (d, F.bounds, ev))
                if not want:
                    self.assertEqual(ev["failed"], ["R1 area"], ev)    # vertices are 1.1 mm out: only the area rule says no

    def test_the_small_building_the_old_gate_admits_is_not_made_stricter_by_the_producer(self):
        F = rect(3, 3)
        S = outset(F, 0.0015)                                        # sd/L = 1.5 mm/m but sd 0.018 < 0.05
        self.assertLess(S.symmetric_difference(F).area, LS.P["G6_max_m2"])
        self.assertFalse(verdict(F, S)[0])                           # the rule itself would refuse it ...
        rec = {"status": "corrected", "reasons": []}
        self.assertIsNone(LS._g6_promote(rec, shell(S), Bld(F), PRM))   # ... but it only ever re-judges kept G6 refusals

    def test_identical_outline_passes(self):
        ok, ev = verdict(rect(30, 20), rect(30, 20))
        self.assertTrue(ok, ev)
        self.assertEqual(ev["failed"], [])

    # ---- planted invented geometry: each must be refused --------------------------------------------------------------
    def test_F1_five_cm_shifted_edge(self):
        F = rect(200, 120)
        S = shapely.box(0, 0, 200.05, 120)
        ok, ev = verdict(F, S)
        self.assertFalse(ok)
        self.assertIn("R1 area", ev["failed"])
        self.assertIn("R4 region", ev["failed"])

    def test_F2_two_cm_spike_on_a_large_building_passes_the_area_rule_but_not_the_support(self):
        F = rect(200, 120)
        S = shapely.Polygon([(0, 0), (100, 0), (100.005, -0.02), (100.01, 0), (200, 0), (200, 120), (0, 120)])
        ok, ev = verdict(F, S)
        self.assertFalse(ok)
        self.assertNotIn("R1 area", ev["failed"], ev)                 # the area bar is satisfied: the guard is the support
        self.assertIn("R2 vertex", ev["failed"])
        self.assertIn("R3 edge", ev["failed"])

    def test_F3_one_cm_notch(self):
        F = rect(200, 120)
        S = shapely.Polygon([(0, 0), (100, 0), (100.005, 0.01), (100.01, 0), (200, 0), (200, 120), (0, 120)])
        ok, ev = verdict(F, S)
        self.assertFalse(ok)
        self.assertNotIn("R1 area", ev["failed"])
        self.assertTrue({"R2 vertex", "R3 edge"} & set(ev["failed"]), ev)

    def test_F4_dropped_vertex_of_an_L_shaped_outline(self):
        F = shapely.Polygon([(0, 0), (60, 0), (60, 20), (20, 20), (20, 60), (0, 60)])
        S = shapely.Polygon([(0, 0), (60, 0), (60, 20), (20.3, 19.7), (20, 60), (0, 60)])     # reflex vertex moved 0.4 m
        ok, ev = verdict(F, S)
        self.assertFalse(ok)
        self.assertIn("R2 vertex", ev["failed"])

    def test_F5_wall_moved_8_mm_passes_the_area_rule_but_not_the_support(self):
        F = rect(200, 120)
        S = shapely.Polygon([(0, 0), (200, 0), (200, 120), (100, 120), (100, 120.008), (80, 120.008), (80, 120), (0, 120)])
        ok, ev = verdict(F, S)
        self.assertFalse(ok)
        self.assertNotIn("R1 area", ev["failed"], ev)
        self.assertIn("R2 vertex", ev["failed"])
        self.assertIn("R4 region", ev["failed"])

    def test_support_distance_boundary(self):
        F = rect(200, 120)
        for d, want in ((0.0035, True), (0.0045, False)):             # one 20 m wall moved d (sd tiny against c L)
            S = shapely.Polygon([(0, 0), (200, 0), (200, 120), (100, 120), (100, 120 + d), (80, 120 + d), (80, 120), (0, 120)])
            self.assertEqual(verdict(F, S)[0], want, d)

    def test_F6_floating_body_joined_by_a_coincident_edge(self):
        F = rect(40, 20)
        left, right = shapely.box(0, 0, 20, 20), shapely.box(20, 0, 40, 20)
        V1, T1_ = shell(left)                                          # grounded: roof 10, cap at base
        V2, T2 = shell(right, z0=5.0)                                  # raised body: its underside is 5 m above the base
        V = np.vstack([V1, V2])
        T = np.vstack([T1_, T2 + len(V1)])
        self.assertAlmostEqual(LS._poly_of_tris(V[T][np.cross(V[T][:, 1] - V[T][:, 0], V[T][:, 2] - V[T][:, 0])[:, 2] > 1e-9][:, :, :2]).symmetric_difference(F).area, 0.0, 6)   # roof plan alone = F
        ok, ev = LS.footprint_support(V, T, Bld(F), PRM)
        self.assertFalse(ok)
        self.assertIn("R5 underside", ev["failed"])
        self.assertIn("R1 area", ev["failed"])
        self.assertIn("R4 region", ev["failed"])

    def test_F7_whole_shell_floating(self):
        F = rect(40, 20)
        ok, ev = verdict(F, F, kz=2.0)
        self.assertFalse(ok)
        self.assertIn("error", ev)

    def test_F8_small_underside_above_the_base_is_refused_by_R5_alone(self):
        F = rect(40, 20)
        V, T = shell(F)
        V2, T2 = shell(shapely.box(5, 5, 6, 6), z0=1.0)                  # a 1 m2 down-facing face 1 m above the base
        V = np.vstack([V, V2])
        T = np.vstack([T, T2 + len(V) - len(V2)])
        T = T[np.cross(V[T][:, 1] - V[T][:, 0], V[T][:, 2] - V[T][:, 0])[:, 2] < 1e-9]     # keep the down faces of the extra body only
        V0, T0 = shell(F)
        T = np.vstack([T0, T[len(T0):] if len(T) > len(T0) else T])
        ok, ev = LS.footprint_support(V, T, Bld(F), PRM)
        self.assertFalse(ok)
        self.assertEqual(ev["failed"], ["R5 underside"], ev)

    def test_F9_cap_with_an_8_mm_step_is_refused_by_the_region_rule_alone(self):
        F = rect(200, 120)
        K = shapely.Polygon([(0, 0), (200, 0), (200, 120), (100, 120), (100, 120 - 0.008), (80, 120 - 0.008), (80, 120), (0, 120)])
        ok, ev = verdict(F, F, K)
        self.assertFalse(ok)
        self.assertEqual(ev["failed"], ["R4 region"], ev)

    def test_empty_nonfinite_and_garbage_fail_closed(self):
        F = rect(10, 10)
        for V, T in ((np.zeros((0, 3)), np.zeros((0, 3), int)), (np.full((3, 3), np.nan), np.array([[0, 1, 2]])),
                     (np.zeros((3, 3)), np.array([[0, 1, 9]]))):
            ok, ev = LS.footprint_support(V, T, Bld(F), PRM)
            self.assertFalse(ok)

    def test_the_shipped_four_decimal_vertices_are_judged(self):
        F = rect(100, 100)
        V, T = shell(outset(F, 0.0005))
        V = V + 0.00004                                                # rounding to 4 decimals happens inside
        self.assertEqual(LS.footprint_support(V, T, Bld(F), PRM)[0], LS.footprint_support(LS._shipped_vertices(V), T, Bld(F), PRM)[0])

    def test_promotion_never_mutates_its_input(self):
        F = rect(200, 120)
        rec = {"status": "kept", "reasons": ["G6 footprint changed by 0.510 m2"], "k": [1]}
        before = copy.deepcopy(rec)
        out = LS._g6_promote(rec, shell(outset(F, 0.0008)), Bld(F), PRM)
        self.assertEqual((out["status"], out["reasons"]), ("corrected", []))
        self.assertEqual(rec, before)
        self.assertNotIn("g6_relative", rec)
        self.assertIsNone(LS._g6_promote(dict(rec, reasons=rec["reasons"] + ["G3 gain: x"]), shell(outset(F, 0.0008)), Bld(F), PRM))

    def test_the_shipped_rounded_vertex_is_the_one_measured(self):
        F = rect(200, 120)
        S = shapely.Polygon([(0, 0), (200, 0), (200, 120), (100, 120), (100, 120.00397), (80, 120.00397), (80, 120), (0, 120)])
        ok, ev = verdict(F, S)
        self.assertEqual(ev["max_vertex_to_released_m"], 0.004)          # 120.00397 is stored as 120.004

    # ---- exact comparisons in the registered unit (G6-1 fix round) ---------------------------------------------------
    def test_area_limit_is_compared_exactly(self):
        F = rect(100, 100)                                            # L = 400 m: c L = 0.4 m2 exactly
        prm = dict(PRM, G6R_w_m=0.1)                                  # isolate the area rule
        strip = shapely.box(0, 0, 100, 100.004)                        # sd = 0.4 m2
        ok, ev = LS.footprint_support(*shell(strip), Bld(F), prm)
        self.assertTrue(ok, ev)
        bump = shapely.union(strip, shapely.box(100, 0, 100.0003, 0.0001))     # + 3e-8 m2: 0.40000003 m2
        ok, ev = LS.footprint_support(*shell(bump), Bld(F), prm)
        self.assertFalse(ok)
        self.assertEqual(ev["failed"], ["R1 area"], ev)
        self.assertEqual(ev["sd_roof_m2"], 0.4)                       # the evidence is rounded (display); the verdict was not

    def test_judge_thresholds_have_no_rounding_slack(self):
        base = {"L": 400.0, "sd_roof": 4 * 10 ** 17, "sd_cap": 0, "vs": 0.004, "vf": 0.0, "un_s": 0.0, "un_f": 1e-9,
                "reg": {"S_out": 10 ** 9, "S_in": 0, "K_out": 0, "K_in": 0}, "D": 0}
        self.assertEqual(LS._g6_judge(base, PRM), [])                 # every limit exactly at its bar
        for k, v, rule in (("sd_roof", 4 * 10 ** 17 + 1, "R1 area"), ("vs", 0.0040000000000000001 + 1e-18, "R2 vertex"),
                           ("un_f", 1.0000001e-9, "R3 edge"), ("un_s", 1.0000001e-9, "R3 edge")):
            if k == "vs":
                v = 0.004000000000000001                              # the next float above 0.004
            self.assertEqual(LS._g6_judge(dict(base, **{k: v}), PRM), [rule], k)
        self.assertEqual(LS._g6_judge(dict(base, reg=dict(base["reg"], K_out=10 ** 9 + 1)), PRM), ["R4 region"])
        self.assertEqual(LS._g6_judge(dict(base, D=1), PRM), ["R5 underside"])

    def test_cap_only_8_mm_outward_step_is_refused_by_the_cap_region_rule_alone(self):
        F = rect(200, 120)
        K = shapely.Polygon([(0, 0), (200, 0), (200, 120), (100, 120), (100, 120.008), (80, 120.008), (80, 120), (0, 120)])
        ok, ev = verdict(F, F, K)
        self.assertFalse(ok)
        self.assertEqual(ev["failed"], ["R4 region"], ev)
        self.assertGreater(ev["region_m2"]["K_out"], 0)
        self.assertEqual(ev["region_m2"]["K_in"], 0)

    def test_released_edge_with_no_shell_near_it_is_refused_by_the_reverse_edge_rule_alone(self):
        sq = lambda x: shapely.box(x, 0, x + 10, 10)
        bridge = shapely.box(10, 4.0, 20, 4.0 + 4e-10)                # a 0.4 nm hairline joining two squares
        F = shapely.union_all([sq(0), sq(20), bridge])
        self.assertEqual(len(shapely.get_parts(F)), 1)
        S = shapely.union_all([sq(0), sq(20)])                        # the shell has no bridge
        ok, ev = LS.footprint_support(*shell(S), Bld(F), PRM)
        self.assertFalse(ok)
        self.assertEqual(ev["failed"], ["R3 edge"], ev)               # vertices, area and regions all pass
        self.assertGreater(ev["unsupported_released_edge_m"], 9.0)

    def test_released_vertex_rule_is_implied_by_the_reverse_edge_rule(self):
        # a released vertex farther than w from the shell lies on an outline piece that is then also unsupported
        F = shapely.union(rect(40, 20), shapely.box(10, 20, 10.01, 20.02))      # a 1 x 2 cm tab
        ok, ev = verdict(F, rect(40, 20))
        self.assertFalse(ok)
        self.assertIn("R2 vertex", ev["failed"])
        self.assertIn("R3 edge", ev["failed"])

    def test_shipment_rounding_matters_at_the_cap_height(self):
        F = rect(40, 20)
        ok, ev = verdict(F, F, kz=0.00204)                             # stored as 0.0020: still the base cap
        self.assertTrue(ok, ev)
        self.assertEqual(ev["D_underside"], 0)
        with mock.patch.object(LS, "_shipped_vertices", lambda V: np.asarray(V, float)):
            ok, ev = verdict(F, F, kz=0.00204)                         # unrounded 2.04 mm: an underside above the cap band
        self.assertFalse(ok)
        self.assertIn("error", ev)                                      # no cap at all

    def test_pure_and_deterministic(self):
        F = rect(200, 120)
        V, T = shell(outset(F, 0.0008))
        V0, T0 = V.copy(), T.copy()
        a = LS.footprint_support(V, T, Bld(F), PRM)
        b = LS.footprint_support(V, T, Bld(F), PRM)
        self.assertEqual(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))
        self.assertTrue((V == V0).all() and (T == T0).all())

    def test_default_parameters_are_untouched(self):
        for k in LS.G6REL_KEYS:
            self.assertNotIn(k, LS.P)
            self.assertNotIn(k, LS.P_PLANES)
            self.assertNotIn(k, LS.LADDER_KEYS)
        self.assertEqual(LS.P["G6_max_m2"], 0.05)


class Produce(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = Path(os.environ.get("O3E_TEST_TMP", tempfile.gettempdir()))
        base.mkdir(parents=True, exist_ok=True)
        cls.tmp = Path(tempfile.mkdtemp(prefix="g6rel_", dir=base))
        cls.real = Release(T10.make_release(cls.tmp / "rel"))
        cls.rel = A8.View(cls.real)
        cls.lane, _ = T14.lane_of(cls.real)
        with mock.patch.object(T1, "true_gable", A2.gentle_gable):
            cls.cloud = T1.unclassified_cloud(cls.real, trees=False)
        cls.cloud.select_building(LS.P_PLANES)
        cls.P_L = dict(LS.P_PLANES, **LS.LADDER_KEYS, **LS.BIND_KEYS)
        cls.P_R = dict(cls.P_L, **LS.G6REL_KEYS)
        cls.n = 0

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def run_produce(self, prm, **kw):
        real = LS.released_buildings

        def lod1(rel):
            out = real(rel)
            for b in out.values():
                b.lod = "LoD1-like extrusion of OSM footprint"
            return out
        Produce.n += 1
        name = f"r{Produce.n}"
        with mock.patch.object(LS, "released_buildings", lod1):
            out = LS.produce(self.rel, self.cloud, self.lane, self.tmp / name, log=lambda *a: None, prm=prm, **kw)
        return out + (self.tmp / name / "building_shapes.json",)

    def forced(self, prm):
        """G6 refuses everything by its absolute bar (a negative limit): the only thing left to decide is the new rule."""
        return dict(prm, G6_max_m2=-1.0)

    def test_flag_on_without_any_g6_refusal_changes_nothing_but_the_header(self):
        a = self.run_produce(self.P_L)
        b = self.run_produce(self.P_R)
        self.assertEqual(a[0].keys(), b[0].keys())
        for k in a[0]:
            self.assertEqual(json.dumps(a[0][k], sort_keys=True), json.dumps(b[0][k], sort_keys=True), k)
            self.assertNotIn("g6_relative", b[0][k])
        for k in a[1]:
            self.assertTrue((a[1][k][0] == b[1][k][0]).all() and (a[1][k][1] == b[1][k][1]).all())
        da, db = json.loads(a[4].read_text()), json.loads(b[4].read_text())
        self.assertEqual({k: v for k, v in da["params"].items()}, {k: v for k, v in db["params"].items() if k not in LS.G6REL_KEYS})
        da["params"] = db["params"] = None
        self.assertEqual(da, db)

    def test_g6_only_refusal_flips_to_a_shell_with_the_new_rule_only(self):
        off = self.run_produce(self.forced(self.P_L))
        self.assertEqual(off[0][TALL]["status"], "kept")
        self.assertTrue(all(str(x).startswith("G6") for x in off[0][TALL]["reasons"]), off[0][TALL]["reasons"])
        on = self.run_produce(self.forced(self.P_R))
        r = on[0][TALL]
        self.assertEqual((r["status"], r["rung"]), ("corrected", "regularised"), r.get("reasons"))
        self.assertEqual(r["reasons"], [])
        self.assertEqual(r["g6_relative"]["failed"], [])
        self.assertTrue(LS.mesh_closed(*on[1][TALL])[0])
        self.assertEqual(r["external_keys"], [["org.osm.overpass", "way/" + TALL]])      # exact-key binding of the flipped record
        doc, out = LS.load_shapes_doc(on[4], self.rel)
        self.assertIn(TALL, out)
        self.assertEqual(doc["version"], LS.VERSION_BOUND)

    def test_the_loader_rejects_a_stale_flipped_record(self):
        on = self.run_produce(self.forced(self.P_R))
        view = A8.View(self.real, {TALL: {"observations": ["obs-other"]}})
        with self.assertRaises(LS.ShapeError):
            LS.load_shapes_doc(on[4], view)

    def test_planted_unsupported_shell_stays_a_box_with_the_default_record(self):
        real = LS.assess

        def planted(b, cloud, others, prm=LS.P, *a, **kw):
            rec, mesh = real(b, cloud, others, prm, *a, **kw)
            if mesh is not None and b.fid == TALL:
                V, T = mesh
                V = V.copy()
                x1 = b.footprint.bounds[2]
                V[np.isclose(V[:, 0], x1, atol=1e-3), 0] += 0.05           # the east wall moved 5 cm
                mesh = (V, T)
            return rec, mesh
        off = self.run_produce(self.forced(self.P_L))
        with mock.patch.object(LS, "assess", planted):
            on = self.run_produce(self.forced(self.P_R))
        self.assertEqual(on[0][TALL]["status"], "kept")
        self.assertNotIn(TALL, on[1])
        self.assertEqual(json.dumps(on[0][TALL], sort_keys=True), json.dumps(off[0][TALL], sort_keys=True))

    def test_a_promoted_shell_refused_downstream_leaves_the_default_record_untouched(self):
        prm = dict(self.forced(self.P_R), cap_tris_shell=4)               # the cap refuses every shell
        on = self.run_produce(prm)
        off = self.run_produce(dict(self.forced(self.P_L), cap_tris_shell=4))
        self.assertEqual(on[0][TALL]["status"], "kept")
        self.assertEqual(json.dumps(on[0][TALL], sort_keys=True), json.dumps(off[0][TALL], sort_keys=True))
        self.assertTrue(all(str(x).startswith("G6") for x in on[0][TALL]["reasons"]))      # still eligible for height facts

    def test_other_gate_reasons_are_never_overridden(self):
        prm = self.forced(dict(self.P_R, G3_abs_m=99.0, G3F_abs_m=99.0))      # G3 refuses too
        on = self.run_produce(prm)
        self.assertEqual(on[0][TALL]["status"], "kept")
        self.assertTrue(any(x.startswith("G3") for x in on[0][TALL]["reasons"]))
        self.assertNotIn("g6_relative", on[0][TALL])

    def test_rule_off_means_no_promotion_even_with_the_helper_present(self):
        on = self.run_produce(self.forced(self.P_L))
        self.assertEqual(on[0][TALL]["status"], "kept")
        self.assertNotIn("g6_relative", on[0][TALL])

    def test_flag_needs_the_ladder(self):
        with self.assertRaises(LS.ShapeError):
            self.run_produce(dict(LS.P_PLANES, **LS.G6REL_KEYS))
        with self.assertRaises(SystemExit):
            LS.main(["run", "--release", "x", "--points", "x", "--route", "x", "--out", "x", "--g6-rel"])

    # ---- promotions never change a default result (G6-1 fix round) ---------------------------------------------------
    def _prism(self, b):
        x0, y0, x1, y1 = b.footprint.bounds
        z0, z1 = float(b.base), float(b.top)
        V = [[x, y, z] for z in (z0, z1) for (x, y) in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
        T = [[0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7], [0, 1, 5], [0, 5, 4], [1, 2, 6], [1, 6, 5], [2, 3, 7], [2, 7, 6],
             [3, 0, 4], [3, 4, 7]]
        return np.array(V), np.array(T)

    def with_default_shipment(self, prm, flag):
        """'step' ships by default (a synthetic prism); TALL is a G6-only refusal that the new rule can promote."""
        real = LS.assess

        def f(b, cloud, others, p=LS.P, *a, **kw):
            rec, mesh = real(b, cloud, others, p, *a, **kw)
            if b.fid.endswith("step"):
                rec = dict(rec, status="corrected", reasons=[])
                return rec, self._prism(b)
            if b.fid == TALL and rec["status"] == "corrected":
                rec = dict(rec, status="kept", reasons=["G6 footprint changed by 0.510 m2"])
            return rec, mesh
        with mock.patch.object(LS, "assess", f):
            return self.run_produce(dict(prm, **(LS.G6REL_KEYS if flag else {})))

    def same(self, a, b):
        self.assertEqual(json.dumps(a[0], sort_keys=True), json.dumps(b[0], sort_keys=True))
        self.assertEqual(a[1].keys(), b[1].keys())
        for k in a[1]:
            self.assertTrue((a[1][k][0] == b[1][k][0]).all() and (a[1][k][1] == b[1][k][1]).all())

    def test_total_cap_zero_flag_on_equals_flag_off(self):
        for cap in (0, 11):                                            # nothing ships by default; a promotion must not appear
            prm = dict(self.P_L, cap_tris_total=cap)
            off, on = self.with_default_shipment(prm, False), self.with_default_shipment(prm, True)
            self.same(off, on)
            self.assertNotIn("g6_relative", json.dumps(on[0]))
            self.assertTrue(all(str(x).startswith("G6") for x in on[0][TALL]["reasons"]), on[0][TALL]["reasons"])
            self.assertEqual(on[0][TALL]["status"], "kept")

    def test_promotion_uses_only_the_headroom_and_never_evicts(self):
        base = self.with_default_shipment(self.P_L, False)
        step = next(k for k in base[1])
        n_step = len(base[1][step][1])
        n_tall = len(self.with_default_shipment(self.P_L, True)[1][TALL][1])
        self.assertEqual(self.with_default_shipment(self.P_L, True)[0][TALL]["status"], "corrected")
        for cap, fits in ((n_step + n_tall - 1, False), (n_step + n_tall, True), (200_000, True)):
            prm = dict(self.P_L, cap_tris_total=cap)
            off, on = self.with_default_shipment(prm, False), self.with_default_shipment(prm, True)
            self.assertEqual(on[0][TALL]["status"], "corrected" if fits else "kept", cap)
            self.assertEqual(json.dumps(on[0][step], sort_keys=True), json.dumps(off[0][step], sort_keys=True))     # nothing moved
            self.assertTrue((on[1][step][0] == off[1][step][0]).all())
            if not fits:
                self.same(off, on)                                     # the whole result is the flag-off result
            else:
                self.assertEqual(sum(len(m[1]) for m in on[1].values()), n_step + n_tall)

    def test_promotion_trial_counts_the_same_total_the_default_pass_counts(self):
        # the default pass evicts the larger shell first; a promotion never takes the freed room
        prm = dict(self.P_L, cap_tris_total=5)                          # below even the 12-triangle prism: it is dropped
        off, on = self.with_default_shipment(prm, False), self.with_default_shipment(prm, True)
        self.same(off, on)

    def test_promoted_candidate_still_runs_the_a1_a2_retry(self):
        on = self.run_produce(self.forced(self.P_R), expected_walls={TALL: 100})
        r = on[0][TALL]
        self.assertEqual((r["status"], r["rung"]), ("corrected", "unregularised"), r.get("reasons"))
        self.assertTrue(any(x.startswith("A1 wall planes") for x in r["ladder"]["regularised_reasons"]))

    def test_flag_needs_binding(self):
        with self.assertRaises(LS.ShapeError):
            self.run_produce(dict(LS.P_PLANES, **LS.LADDER_KEYS, **LS.G6REL_KEYS))
        with self.assertRaises(SystemExit):
            LS.main(["run", "--release", "x", "--points", "x", "--route", "x", "--out", "x", "--g6-rel", "--ladder"])

    def test_deterministic(self):
        a = self.run_produce(self.forced(self.P_R))[3]
        b = self.run_produce(self.forced(self.P_R))[3]
        self.assertEqual(a, b)

    def test_mesh_of_a_flipped_shell_equals_the_unpromoted_mesh(self):
        off_mesh = LS.assess(LS.released_buildings(self.real)[TALL], self.cloud, None, self.forced(self.P_L))[1]
        on = self.run_produce(self.forced(self.P_R))
        self.assertTrue((on[1][TALL][0] == off_mesh[0]).all() and (on[1][TALL][1] == off_mesh[1]).all())


if __name__ == "__main__":
    unittest.main()
