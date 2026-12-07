"""TERR-3-S0 fixture 2: KNOWN-WIDTH SYNTHETIC CONTROL (DESIGN_TERR3 section 10 S0 (b)).

Synthetic 45 deg hillside (slope 1.0) with a 4.0 m true flat carriageway bench; the DTM is generated from it on a 1 m node
grid and blurred ([1 2 1]/4 along x) then read bilinearly.  CURRENT-PATH MODEL (DEDUCED from TERR-3a: delivered mesh crossfall ==
DTM crossfall; lateral stations <= 2 m apart): a strip of the given width draped on the DTM.
 - width 4.0 (width SUPPORTED, equals the true carriageway): current path gives the expected result (max grade 0.125 <= 0.15).
 - width 6.5 (default 2 x 3250, UNSUPPORTED): current drape shows crossfall > 0.15 (50 % of area; max 0.67).
The harness thus distinguishes width-supported from unsupported.  The corridor-side half (OBSERVED 4.0 passes G1-G5/D_g, INFERRED
6.5 FAILS D_g) is exercised in test_s0_encroach.py with the pure D_g function.  Labels: DEDUCED model on LOCAL-MEASURED arithmetic.
"""
import unittest

from compiler.tests.terr3 import common as C


class TestKnownWidthControl(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.xs, cls.ys, cls.Z = C.make_dtm(w_true=4.0, slope=1.0)

    def stats(self, width):
        g, w = C.drape_strip(self.xs, self.ys, self.Z, width)
        return g, w, float(w[g > C.LIMIT].sum() / w.sum())

    def test_supported_width_gives_expected_result(self):
        g, w, share = self.stats(4.0)
        self.assertEqual(share, 0.0)
        self.assertAlmostEqual(float(g.max()), 0.125, places=6)

    def test_unsupported_default_width_shows_crossfall_over_limit(self):
        g, w, share = self.stats(6.5)
        self.assertGreater(share, 0.4)
        self.assertGreater(float(g.max()), 0.5)

    def test_harness_distinguishes_supported_from_unsupported(self):
        self.assertGreater(self.stats(6.5)[2] - self.stats(4.0)[2], 0.4)

    def test_true_ground_is_exactly_the_45deg_hill_outside_the_bench(self):
        self.assertAlmostEqual(float(C.ground_profile(5.0)), 3.0)
        self.assertAlmostEqual(float(C.ground_profile(1.9)), 0.0)

    @unittest.expectedFailure
    def test_inferred_65_drape_meets_crossfall_limit(self):
        """EXPECTED-FAIL: the intended behaviour (6.5 INFERRED must not deliver a drivable strip over 0.15, it must be flagged
        WIDTH_UNSUPPORTED / fail D_g) is not what the current path does: it drapes silently."""
        self.assertEqual(self.stats(6.5)[2], 0.0)


if __name__ == "__main__":
    unittest.main()
