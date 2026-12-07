"""TERR-3-S0 fixture 4: historical K_B cliff / open-edge reproduction (BRG-4 S2b, handoffs/BRG-4-S2b-final.md cluster B).

Fixtures: three windows (start approach r 45 m at (-70,190); connector r 30 m at (-310,-255); far approach r 45 m at (-288,-490))
extracted from REG-3 Bergen (a538dbd8, before) and the BRG-4 S2b opt-in release (88ce3587..., after).  The checks run the
validator's own continuity.joints / closure.run on the windowed Scene.
LOCAL-MEASURED (windows only; whole-release figures from the S2b handoff: road_road_steps 14 -> 24, void_edges 5 -> 14, neighbour
steps 0.85-3 m).  void_edges are counted only inside the window core (r - 10 m) so the window cut does not create findings.
Pass condition (DESIGN_TERR3 section 9 item 9): at the unit heads road_road_steps / void_edges not above REG-3 -> the S2b output is RED.
"""
import hashlib
import unittest

import numpy as np

from compiler.tests.terr3 import common as C
from compiler.validate import closure as CL, continuity as CT
from compiler.validate.policy import DEFAULT_POLICY as POL

SITES = {"start": (-70.0, 190.0, 45.0), "connector": (-310.0, -255.0, 30.0), "far": (-288.0, -490.0, 45.0)}
DIGESTS = {"kb_reg3.npz": "3bffe881d9192047", "kb_s2b.npz": "729a648676e6c33c"}


def measure(rel):
    steps, voids = {}, {}
    for site, (x, y, r) in SITES.items():
        sc = C.load_fixture_scene(f"kb_{rel}.npz", site + "_")
        J = CT.joints(sc, POL)
        steps[site] = sorted(round(j["max_step_m"], 2) for k, j in J.items()
                             if CT.joint_kind(sc, *k) == "road_road" and j["max_step_m"] > POL.step_max_m)
        v = [s for s in CL.run(sc, POL) if s["id"] == "void_edges"][0]
        voids[site] = sum(1 for f in v["findings"] if np.hypot(f["at"][0] - x, f["at"][1] - y) < r - 10)
    return steps, voids


class TestKBHistorical(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.before = measure("reg3")
        cls.after = measure("s2b")

    def test_fixture_digests_pinned(self):
        for n, d in DIGESTS.items():
            self.assertTrue(hashlib.sha256((C.FIX / n).read_bytes()).hexdigest().startswith(d), n)

    def test_reg3_windows_are_clean(self):
        """LOCAL-MEASURED: REG-3 has no road_road joint over the step limit and no interior void edge in these windows."""
        self.assertEqual(self.before[0], {k: [] for k in SITES})
        self.assertEqual(self.before[1], {k: 0 for k in SITES})

    def test_s2b_reproduces_neighbour_cliffs(self):
        """LOCAL-MEASURED: S2b adds 5 road_road joints over the 0.05 m step limit (policy.step_max_m): 0.85-1.63 and 4.22 m."""
        self.assertEqual(self.after[0], {"start": [1.63, 4.22], "connector": [0.85, 1.35], "far": [1.29]})
        self.assertEqual(sum(len(v) for v in self.after[0].values()), 5)

    def test_s2b_reproduces_new_interior_void_edges(self):
        """LOCAL-MEASURED: S2b adds 4 interior void edges at the approach ends (start 3, connector 1)."""
        self.assertEqual(self.after[1], {"start": 3, "connector": 1, "far": 0})

    @unittest.expectedFailure
    def test_intended_road_road_steps_not_above_reg3(self):
        """EXPECTED-FAIL: S2b has 5 over-step neighbour joints against 0 in REG-3 (cluster B: cut+conform without taper)."""
        self.assertLessEqual(sum(len(v) for v in self.after[0].values()), sum(len(v) for v in self.before[0].values()))

    @unittest.expectedFailure
    def test_intended_void_edges_not_above_reg3(self):
        """EXPECTED-FAIL: S2b has 4 interior void edges against 0 in REG-3 (open edge at the approach end)."""
        self.assertLessEqual(sum(self.after[1].values()), sum(self.before[1].values()))


if __name__ == "__main__":
    unittest.main()
