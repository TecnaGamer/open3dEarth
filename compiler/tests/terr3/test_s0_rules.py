"""TERR-3-S0: R-TERR3b specific S1a counter-examples as pure functions of the DESIGN_TERR3 rule text (rev 2).
Each EXPECTED-FAIL test asserts the intended behaviour; it fails because the rule AS WRITTEN admits the counter-example
(DEDUCED, reviewer-supplied and reproduced in memory).  A design change that closes the hole turns it into an unexpected success."""
import unittest

from compiler.tests.terr3 import common as C


class TestBilinearDiagonalAmbiguity(unittest.TestCase):
    """DESIGN 3.5.2 (b): 'vertex heights == B ... same kind of PL interpolant of B'.  One corner 1 m, others 0 m."""
    corners = (1.0, 0.0, 0.0, 0.0)

    def test_pin_the_two_diagonals_disagree_at_the_centre(self):
        a = C.bilinear_centre_on_triangulation(*self.corners, "sw_ne")
        b = C.bilinear_centre_on_triangulation(*self.corners, "se_nw")
        self.assertEqual((a, b), (0.5, 0.0))

    @unittest.expectedFailure
    def test_delivered_surface_independent_of_triangulation_choice(self):
        """EXPECTED-FAIL: identical corner heights must give one delivered surface; rule (b) fixes vertices, not triangle planes."""
        a = C.bilinear_centre_on_triangulation(*self.corners, "sw_ne")
        b = C.bilinear_centre_on_triangulation(*self.corners, "se_nw")
        self.assertEqual(a, b)


class TestG7SignedGrade(unittest.TestCase):
    def test_pin_legit_cases(self):
        self.assertTrue(C.g7_source_supported(0.17, 0.16, 0.05, 0.05))
        self.assertFalse(C.g7_source_supported(0.20, 0.16, 0.05, 0.05))

    @unittest.expectedFailure
    def test_reversed_grade_minus_1_2_is_not_source_supported(self):
        """EXPECTED-FAIL: signed g_long = -1.2 against g_src 0.16 satisfies 'g_long <= g_src + 0.02' as written."""
        self.assertFalse(C.g7_source_supported(-1.2, 0.16, 0.05, 0.05))


class TestG1AreaAllowance(unittest.TestCase):
    perimeter = 2 * (1000.0 + 6.5)

    def test_pin_allowance_is_40_26_m2(self):
        self.assertAlmostEqual(0.02 * self.perimeter, 40.26, places=2)
        self.assertTrue(C.g1_area_within_tolerance(40.26, self.perimeter))
        self.assertFalse(C.g1_area_within_tolerance(200.0, self.perimeter))      # a gross hole is caught

    @unittest.expectedFailure
    def test_full_width_5m_hole_is_not_admitted(self):
        """EXPECTED-FAIL: a 5 m full-width missing section of a 1 km x 6.5 m strip (32.5 m2) passes the perimeter allowance."""
        self.assertFalse(C.g1_area_within_tolerance(5.0 * 6.5, self.perimeter))

    @unittest.expectedFailure
    def test_40_26_m2_hole_is_not_admitted(self):
        """EXPECTED-FAIL: the reviewer's 40.26 m2 hole is exactly at the allowance."""
        self.assertFalse(C.g1_area_within_tolerance(40.26, self.perimeter))


if __name__ == "__main__":
    unittest.main()
