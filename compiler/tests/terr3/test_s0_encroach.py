"""TERR-3-S0 fixture 3: OBSERVED-GROUND ENCROACHMENT (DESIGN_TERR3 3.3 width promotion blocker, section 10 S0 (c); R-TERR3b).

D_g = max |z_r - B_obs| over the supported area (field-node lattice inside the strip, the STRIP EDGE and points BETWEEN
stations), limit dg_max = 0.30 m [ESTIMATE].  z_r here is the flat corridor height law (corridor surface has no crossfall).
All checks are pure functions on a synthetic 1 m DTM (DEDUCED/LOCAL-MEASURED arithmetic).  The current path has no corridor and
no D_g (its z_r == B by construction), which is the RED part.
"""
import unittest

from compiler.tests.terr3 import common as C

FLAT = staticmethod(lambda t: 0.0 * t)


def dg(xs, ys, Z, width, **kw):
    return C.displacement_over_area(xs, ys, Z, lambda t: 0.0 * t, width, **kw)


class TestEncroachment(unittest.TestCase):
    def test_hillside_observed_4m_passes_inferred_65_fails(self):
        xs, ys, Z = C.make_dtm(w_true=4.0, slope=1.0)
        self.assertLessEqual(dg(xs, ys, Z, 4.0), C.DG_MAX)
        self.assertGreater(dg(xs, ys, Z, 6.5), C.DG_MAX)
        self.assertAlmostEqual(dg(xs, ys, Z, 6.5), 1.25, places=6)

    def test_terrace_wall_inside_inferred_strip_is_detected(self):
        """1.5 m terrace wall 1 m outside a 4 m road (x = 3), inside the 6.5 m strip, on flat ground (unblurred DTM)."""
        xs, ys, Z = C.make_dtm(w_true=4.0, slope=0.0, wall=(3.0, 3.0, 1.5), blur=False)
        self.assertEqual(dg(xs, ys, Z, 4.0), 0.0)                      # observed 4.0 m road: wall is outside
        self.assertAlmostEqual(dg(xs, ys, Z, 6.5), 1.5, places=6)      # inferred 6.5 m: fails by 1.5 m (> 0.30)

    def test_between_stations_wall_is_missed_by_station_only_check(self):
        """Wall only for rows 13..15; stations every 10 m (0,10,20,..) never sample it: station-only D_g passes, area D_g fails."""
        xs, ys, Z = C.make_dtm(w_true=4.0, slope=0.0, wall=(3.0, 3.0, 1.5), wall_y=(13.0, 15.0), blur=False)
        stations = [0, 10, 20, 30, 40]
        self.assertEqual(dg(xs, ys, Z, 6.5, s_stations=stations), 0.0)
        self.assertGreater(dg(xs, ys, Z, 6.5), C.DG_MAX)

    def test_strip_edge_only_failure_needs_edge_sampling(self):
        """Width 4.6: node lattice (|t| <= 2) passes (0.25) but the edge t = 2.3 is 0.475 off: the edge must be sampled."""
        xs, ys, Z = C.make_dtm(w_true=4.0, slope=1.0)
        self.assertLessEqual(dg(xs, ys, Z, 4.6, edge_pts=False), C.DG_MAX)
        self.assertGreater(dg(xs, ys, Z, 4.6, edge_pts=True), C.DG_MAX)

    def test_current_path_is_blind_to_encroachment(self):
        """Current path z_r == B_obs by construction (drape): D_g == 0 for the 6.5 m strip although the hillside crossfall is
        over 0.15 (control).  Self-referential measure = no detection."""
        xs, ys, Z = C.make_dtm(w_true=4.0, slope=1.0)
        d = C.displacement_over_area(xs, ys, Z, lambda t: C.bilinear(xs, ys, Z, t, 20.0), 6.5, s_stations=[20.0])
        self.assertEqual(d, 0.0)
        g, w = C.drape_strip(xs, ys, Z, 6.5)
        self.assertGreater(float(w[g > C.LIMIT].sum() / w.sum()), 0.4)

    def test_corridor_module_delivers_displacement_detector_and_register(self):
        """FLIPPED (S1a-1): compiler.real.corridor.displacement is the pure D_g detector + register naming the encroachment.
        Real-path (pipeline) integration remains outside S1a-1; see test_s1a_xsec_width.TestDisplacementOutcome."""
        from compiler.real.corridor import displacement as D, width as W, xsec
        xs, ys, Z = C.make_dtm(w_true=4.0, slope=1.0)
        ref = xsec.RefLine([(0, 0), (0, 40)], z=[0.0, 0.0])
        from compiler.real.corridor import plgeom as G
        B = G.PLField(xs[0], ys[0], 1.0, Z)          # S1a-2: delivered PL field (== bilinear here: Z constant along y)
        r = D.decide(ref, [W.WidthRun(0.0, 40.0, 3.25, 3.25, "default_lanes", "INFERRED", True, ("-",), [])], B)[0]
        self.assertEqual(r.outcome, "WIDTH_UNSUPPORTED")
        self.assertAlmostEqual(r.d_g, dg(xs, ys, Z, 6.5), places=6)       # agrees with the S0 reference function
        self.assertTrue(r.register)


if __name__ == "__main__":
    unittest.main()
