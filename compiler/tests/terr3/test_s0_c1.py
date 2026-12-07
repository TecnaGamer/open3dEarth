"""TERR-3-S0 fixture 1: real C1 hillside cluster (Forskjonnelsen / Fjellveien / Ovre Kalfarlien, ~E161 N261, r 80 m).

Source: REG-3 Bergen release a538dbd8 (existing build, extracted by tools/eval/terr3_s0_extract.py; fixtures/c1_cluster.npz).
Population: drivable up-facing non-vertical triangles, plan-area weighted, validator definitions (TERR-3a).
Evidence label: LOCAL-MEASURED (current default path).  Runtime well under 60 s.

Pass condition from DESIGN_TERR3 6.3 / 3.3 [D]: on a corridor carriageway with supported grades the combined grade cannot
exceed ~0.31 and A (artefact) over 45 deg = 0 m2.  The fixture has no source z, so the conservative reading is used:
no drivable area above 0.31 and none above 45 deg.  The current path is expected to be RED (expectedFailure); the pin test
documents the measured numbers so a change of the default output is noticed.
"""
import hashlib
import unittest

from compiler.tests.terr3 import common as C


class TestC1Cluster(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sc = C.load_fixture_scene("c1_cluster.npz", "c1_")
        cls.s = C.slope_stats(cls.sc)

    def test_fixture_digest_pinned(self):
        d = hashlib.sha256((C.FIX / "c1_cluster.npz").read_bytes()).hexdigest()
        self.assertTrue(d.startswith("35d99c77ba2950e2"), d)

    def test_current_path_pin_measured(self):
        """LOCAL-MEASURED pin (REG-3 current path): 2528 m2 drivable; 1216 m2 (48.1 %) > 0.15; 1003 m2 > 0.31; 304 m2 > 45 deg."""
        s = self.s
        self.assertAlmostEqual(s["area_m2"], 2528.3, delta=1.0)
        self.assertAlmostEqual(s["over_015_m2"], 1215.7, delta=1.0)
        self.assertAlmostEqual(s["over_031_m2"], 1002.7, delta=1.0)
        self.assertAlmostEqual(s["over_45deg_m2"], 304.2, delta=1.0)

    def test_current_path_is_over_limit_in_the_regime_of_terr3a(self):
        """The cluster-level share is far above the region-wide 18.55 % (TERR-3a), as C1 is the worst cluster."""
        self.assertGreater(self.s["over_015_share"], 0.30)

    @unittest.expectedFailure
    def test_intended_no_area_above_031(self):
        """EXPECTED-FAIL: intended criterion (6.3 [D]) is no carriageway area above ~0.31; current path has ~1003 m2 above it."""
        self.assertEqual(self.s["over_031_m2"], 0.0)

    @unittest.expectedFailure
    def test_intended_no_area_above_45deg(self):
        """EXPECTED-FAIL: intended A over 45 deg = 0 m2 (6.3); current path has ~304 m2 above 45 deg in this cluster."""
        self.assertEqual(self.s["over_45deg_m2"], 0.0)


if __name__ == "__main__":
    unittest.main()
