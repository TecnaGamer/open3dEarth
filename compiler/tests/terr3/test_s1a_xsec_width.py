"""TERR-3-S1a-1: corridor cross-section/height law, width provenance and ground-displacement (D_g) outcome.
Pure-function tests, synthetic data only.  Written fail-first (module compiler.real.corridor absent -> red)."""
import itertools
import random
import unittest

import numpy as np

from compiler.tests.terr3 import common as C
from compiler.real.corridor import xsec, width, displacement as D, plgeom as G


def S0_B(xs, ys, Z):
    """S1a-2: the delivered PL field of the same nodes (equal to the bilinear one wherever Z is constant along y)."""
    return G.PLField(xs[0], ys[0], 1.0, Z)


class TestCrossSection(unittest.TestCase):
    def line(self):
        return xsec.RefLine([(0, 0), (30, 0), (30, 40)], z=[10.0, 10.0, 18.0], cross_l=[-0.025] * 3, cross_r=[-0.025] * 3)

    def test_measured_elevation_reproduced_no_clamp(self):
        """0.20 grade over 40 m, then a 0.35 grade: delivered = measured, no grade cap, no smoothing."""
        r = xsec.RefLine([(0, 0), (10, 0), (50, 0), (65, 0)], z=[0.0, 0.0, 8.0, 13.25])
        for s, z in ((0.0, 0.0), (10.0, 0.0), (30.0, 4.0), (50.0, 8.0), (65.0, 13.25)):
            self.assertAlmostEqual(float(r.z_ref(s)), z, places=12)
        g = (r.z_ref(50.0) - r.z_ref(10.0 + 1e-9)) / 40.0
        self.assertAlmostEqual(float(g), 0.2, places=6)
        self.assertAlmostEqual(float((r.z_ref(65.0) - r.z_ref(50.0)) / 15.0), 0.35, places=9)

    def test_crossfall_height_law(self):
        r = self.line()
        self.assertAlmostEqual(float(r.height_st(15.0, 0.0)), 10.0 + 0 * 1, places=12)
        self.assertAlmostEqual(float(r.height_st(15.0, 3.0)), 10.0 - 0.075, places=12)
        self.assertAlmostEqual(float(r.height_st(15.0, -3.0)), 10.0 - 0.075, places=12)

    def test_height_xy_matches_height_st_roundtrip(self):
        r = self.line()
        rng = random.Random(3)
        for _ in range(50):
            s, t = rng.uniform(0.5, 29.0), rng.uniform(-3, 3)
            p = r.xy_st(s, t)
            z = r.height_xy(np.array([p]))[0]
            self.assertAlmostEqual(float(z), float(r.height_st(s, t)), places=9)

    def test_crossfall_independent_of_ground(self):
        """Law is a function of reference line + crossfall only: it has no ground argument at all."""
        import inspect
        self.assertNotIn("ground", inspect.signature(xsec.RefLine.height_st).parameters)

    def test_edge_segments_share_vertices_and_heights(self):
        """S1a-3: edges come from the ONE snapped Platform (closed face ring: consecutive edges share vertices)."""
        from compiler.real.corridor.platform import Platform
        r = self.line()
        segs = Platform(r, [(0.0, r.length, 3.0, 3.0)]).edge_segments()
        self.assertEqual(len(segs), 2 + 1 + 1 + 2 + 2)               # right edge, end row x2, left edge, start row x2
        for s0, s1 in zip(segs, segs[1:] + segs[:1]):
            self.assertEqual(s0.b, s1.a)
        self.assertAlmostEqual(segs[0].za, 10.0 - 0.075, delta=2.0 ** -18)       # snapped once


class TestWidthProvenance(unittest.TestCase):
    R = width.Record

    def runs(self, recs, lanes=2, L=100.0):
        return width.resolve_width(recs, lanes=lanes, length=L)

    def test_default_lanes_inferred(self):
        out = self.runs([])
        self.assertEqual(len(out), 1)
        o = out[0]
        self.assertEqual((o.wl, o.wr), (3.25, 3.25))
        self.assertEqual(o.source, "default_lanes")
        self.assertEqual(o.evidence, "INFERRED")
        self.assertTrue(o.needs_displacement_check)

    def test_order_nvdb_width_beats_dekke_beats_default(self):
        recs = [self.R("d1", "nvdb_838_dekke_upper_bound", 0, 100, total=8.0),
                self.R("w1", "nvdb_838_kjorebane", 20, 60, left=3.5, right=3.5)]     # S1a-3: explicit sides (OBSERVED placement)
        out = self.runs(recs)
        by = [(o.s0, o.s1, o.source, o.wl + o.wr) for o in out]
        self.assertEqual(by, [(0.0, 20.0, "default_lanes_clipped_to_dekke", 6.5),
                              (20.0, 60.0, "nvdb_838_kjorebane", 7.0),
                              (60.0, 100.0, "default_lanes_clipped_to_dekke", 6.5)])
        self.assertEqual(out[1].evidence, "OBSERVED")
        self.assertFalse(out[1].needs_displacement_check)

    def test_dekke_upper_bound_is_not_a_promotion(self):
        """R-TERR3b: an 8 m Dekkebredde leaves the 6.5 m lane prior intact; it is still unsupported-until-D_g (needs the check)."""
        o = self.runs([self.R("d1", "nvdb_838_dekke_upper_bound", 0, 100, total=8.0)])[0]
        self.assertEqual(o.wl + o.wr, 6.5)
        self.assertTrue(o.needs_displacement_check)
        self.assertEqual(o.evidence, "DERIVED")

    def test_dekke_below_prior_clips(self):
        o = self.runs([self.R("d1", "nvdb_838_dekke_upper_bound", 0, 100, total=5.0)])[0]
        self.assertEqual(o.wl + o.wr, 5.0)

    def test_per_side_allocation_and_same_rank_selection(self):
        recs = [self.R("a", "nvdb_838_kjorebane", 0, 100, left=3.0, right=3.5, accuracy=0.1),
                self.R("b", "nvdb_838_kjorebane", 0, 100, total=9.0, accuracy=1.0),   # worse accuracy: loses
                ]
        o = self.runs(recs)[0]
        self.assertEqual((o.wl, o.wr), (3.0, 3.5))

    def test_total_splits_evenly(self):
        o = self.runs([self.R("a", "nvdb_838_kjorebane", 0, 100, total=7.0)])[0]
        self.assertEqual((o.wl, o.wr), (3.5, 3.5))

    def test_same_rank_overlap_is_interval_selection_and_permutation_invariant(self):
        recs = [self.R("a", "nvdb_838_kjorebane", 0, 60, total=6.0, accuracy=0.2),
                self.R("b", "nvdb_838_kjorebane", 40, 100, total=7.0, accuracy=0.1),
                self.R("c", "nvdb_583_kjorebane", 0, 100, total=5.0),
                self.R("d", "nvdb_838_dekke_upper_bound", 0, 100, total=9.0),
                self.R("e", "nvdb_838_dekke_upper_bound", 30, 70, total=6.0)]
        ref = None
        for perm in itertools.permutations(recs):
            out = self.runs(list(perm))
            key = [(o.s0, o.s1, o.wl, o.wr, o.source, o.record_ids) for o in out]
            ref = ref or key
            self.assertEqual(key, ref)
        srcs = [(o.s0, o.s1, o.source) for o in self.runs(recs)]
        self.assertEqual(srcs, [(0.0, 40.0, "nvdb_838_kjorebane"), (40.0, 100.0, "nvdb_838_kjorebane")])
        # 40-60: a (acc .2) vs b (acc .1): b (better accuracy) wins
        self.assertEqual(self.runs(recs)[1].wl * 2, 7.0)

    def test_observed_disagreement_registered_not_averaged(self):
        recs = [self.R("a", "nvdb_838_kjorebane", 0, 100, total=6.0, accuracy=0.1),
                self.R("b", "nvdb_838_kjorebane", 0, 100, total=7.0, accuracy=0.2)]
        o = self.runs(recs)[0]
        self.assertEqual(o.wl + o.wr, 6.0)
        self.assertEqual([(e["code"], e["side"], e["ids"], e["delta"]) for e in o.register],      # S1a-2: station-scoped dicts
                         [("OBSERVED_WIDTH_DISAGREEMENT", "total", ("a", "b"), 1.0)])

    def test_dekke_same_rank_picks_tightest_bound(self):
        recs = [self.R("a", "nvdb_838_dekke_upper_bound", 0, 100, total=8.0), self.R("b", "nvdb_838_dekke_upper_bound", 0, 100, total=6.0)]
        o = self.runs(recs)[0]
        self.assertEqual(o.wl + o.wr, 6.0)

    def test_observed_never_narrowed_by_dekke(self):
        recs = [self.R("w", "nvdb_838_kjorebane", 0, 100, total=7.0), self.R("d", "nvdb_838_dekke_upper_bound", 0, 100, total=6.0)]
        o = self.runs(recs)[0]
        self.assertEqual(o.wl + o.wr, 7.0)

    def test_lanes_scale(self):
        o = self.runs([], lanes=1)[0]
        self.assertEqual(o.wl + o.wr, 3.25)

    def test_unknown_source_rejected(self):
        with self.assertRaises(ValueError):
            self.R("x", "osm_guess", 0, 1, total=3.0)


class TestDisplacementOutcome(unittest.TestCase):
    """The S0 encroachment/control fixtures, evaluated on the corridor module (pure functions, no pipeline)."""

    def fixture(self, **kw):
        xs, ys, Z = C.make_dtm(**kw)
        ref = xsec.RefLine([(0, 0), (0, 40)], z=[0.0, 0.0])
        return ref, S0_B(xs, ys, Z)

    def rec(self, ref, B, w, **kw):
        runs = width.resolve_width([width.Record("o", "nvdb_838_kjorebane", 0, 40, total=w)] if kw.get("obs") else [], lanes=2, length=40.0)
        if not kw.get("obs"):
            runs = [width.WidthRun(0.0, 40.0, w / 2, w / 2, "default_lanes", "INFERRED", True, ("-",), [])]
        return runs

    def test_hillside_4m_observed_ok_65_inferred_unsupported(self):
        ref, B = self.fixture(w_true=4.0, slope=1.0)
        r4 = D.decide(ref, [width.WidthRun(0.0, 40.0, 2.0, 2.0, "default_lanes", "INFERRED", True, ("-",), [])], B)
        r65 = D.decide(ref, [width.WidthRun(0.0, 40.0, 3.25, 3.25, "default_lanes", "INFERRED", True, ("-",), [])], B)
        self.assertEqual(r4[0].outcome, "SUPPORTED")
        self.assertLessEqual(r4[0].d_g, 0.30)
        self.assertEqual(r65[0].outcome, "WIDTH_UNSUPPORTED")
        self.assertEqual(r65[0].fallback, "legacy_path")
        self.assertAlmostEqual(r65[0].d_g, 1.25, places=6)

    def test_observed_width_not_subject_but_reported(self):
        ref, B = self.fixture(w_true=4.0, slope=1.0)
        r = D.decide(ref, [width.WidthRun(0.0, 40.0, 3.25, 3.25, "nvdb_838_kjorebane", "OBSERVED", False, ("o",), [])], B)
        self.assertEqual(r[0].outcome, "SUPPORTED")
        self.assertAlmostEqual(r[0].d_g, 1.25, places=6)

    def test_terrace_wall_inside_inferred_strip(self):
        ref, B = self.fixture(w_true=4.0, slope=0.0, wall=(3.0, 3.0, 1.5), blur=False)
        r = D.decide(ref, [width.WidthRun(0.0, 40.0, 3.25, 3.25, "default_lanes", "INFERRED", True, ("-",), [])], B)[0]
        self.assertEqual(r.outcome, "WIDTH_UNSUPPORTED")
        self.assertAlmostEqual(r.d_g, 1.5, places=6)
        self.assertEqual(r.worst_side, "right")
        self.assertEqual(D.decide(ref, [width.WidthRun(0.0, 40.0, 2.0, 2.0, "default_lanes", "INFERRED", True, ("-",), [])], B)[0].d_g, 0.0)

    def test_wall_between_stations_found(self):
        """Only rows 13-15 have the wall; reference-line vertices at 0 and 40 only: detection must not be station-only."""
        ref, B = self.fixture(w_true=4.0, slope=0.0, wall=(3.0, 3.0, 1.5), wall_y=(13.0, 15.0), blur=False)
        r = D.decide(ref, [width.WidthRun(0.0, 40.0, 3.25, 3.25, "default_lanes", "INFERRED", True, ("-",), [])], B)[0]
        self.assertEqual(r.outcome, "WIDTH_UNSUPPORTED")
        self.assertGreater(r.d_g, 0.30)
        self.assertTrue(13.0 <= r.worst_s <= 15.0)

    def test_strip_edge_only_failure(self):
        ref, B = self.fixture(w_true=4.0, slope=1.0)
        r = D.decide(ref, [width.WidthRun(0.0, 40.0, 2.3, 2.3, "default_lanes", "INFERRED", True, ("-",), [])], B)[0]
        self.assertGreater(r.d_g, 0.30)
        self.assertEqual(r.outcome, "WIDTH_UNSUPPORTED")

    def test_register_per_station_side(self):
        ref, B = self.fixture(w_true=4.0, slope=1.0)
        r = D.decide(ref, [width.WidthRun(0.0, 40.0, 3.25, 3.25, "default_lanes", "INFERRED", True, ("-",), [])], B)[0]
        self.assertEqual({e["side"] for e in r.register}, {"left", "right"})
        self.assertTrue(all("s" in e and "d_g" in e for e in r.register))

    def test_no_observed_support_is_explicit_outcome(self):
        ref, _ = self.fixture()
        B = G.PLField(-10.0, 0.0, 1.0, np.full((41, 21), np.nan))
        r = D.decide(ref, [width.WidthRun(0.0, 40.0, 3.25, 3.25, "default_lanes", "INFERRED", True, ("-",), [])], B)[0]
        self.assertEqual(r.outcome, "WIDTH_UNSUPPORTED")
        self.assertEqual(r.reason, "NO_OBSERVED_SUPPORT")

    def test_crossfall_law_counts_in_displacement(self):
        """With a 45 deg hill and a crown law of -0.025, the corridor surface is still far from ground at 3.25 m."""
        xs, ys, Z = C.make_dtm(w_true=4.0, slope=1.0)
        ref = xsec.RefLine([(0, 0), (0, 40)], z=[0.0, 0.0], cross_l=[-0.025] * 2, cross_r=[-0.025] * 2)
        r = D.decide(ref, [width.WidthRun(0.0, 40.0, 3.25, 3.25, "default_lanes", "INFERRED", True, ("-",), [])], S0_B(xs, ys, Z))[0]
        self.assertGreater(r.d_g, 1.0)


if __name__ == "__main__":
    unittest.main()
