"""CAL-1/CAL-2: helpers, fit functions on synthetic fixtures (parameters recovered; invalid inputs rejected) and the pinned facts files."""
import json
import os
import sys
import unittest

from compiler.calibration import common as C

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools", "eval"))
FACTS = os.path.join(ROOT, "compiler", "calibration", "facts")


def rec(levels, typ, truth, held=False):
    return {"levels": levels, "type": typ, "truth_mm": truth, "heldout": held}


class TestHelpers(unittest.TestCase):
    def test_median_and_rounding_exact(self):
        self.assertEqual(C.median2([3, 1, 2]), 4)
        self.assertEqual(C.median2([1, 2, 3, 4]), 5)
        self.assertEqual(C.round_to(C.median2([1, 2, 3, 4]), 1), 3)       # 2.5 half up
        self.assertEqual(C.round_to(2 * 9364, 10), 9360)
        self.assertEqual(C.round_to(2 * 9365, 10), 9370)
        with self.assertRaises(ValueError):
            C.median2([])

    def test_split_is_deterministic_and_balanced(self):
        a = [C.is_heldout("fells", x * 37.0, y * 41.0) for x in range(60) for y in range(60)]
        self.assertEqual(a, [C.is_heldout("fells", x * 37.0, y * 41.0) for x in range(60) for y in range(60)])
        share = sum(a) / len(a)
        self.assertTrue(0.25 < share < 0.42, share)
        self.assertNotEqual(a, [C.is_heldout("bergen", x * 37.0, y * 41.0) for x in range(60) for y in range(60)])

    def test_canonical_rejects_float(self):
        with self.assertRaises(ValueError):
            C.canonical_bytes({"a": {"b": 1.5}})
        self.assertEqual(C.canonical_bytes({"b": 1, "a": [2]}), b'{"a":[2],"b":1}\n')


class TestHeightFit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import cal1_heights as H
        cls.H = H

    def test_recovers_known_parameters(self):
        rs = [rec(L, "yes", 3300 * L + 500) for L in (1, 2, 3, 4, 5) for _ in range(6)]
        rs += [rec(None, "shed", 4000)] * 12 + [rec(None, "yes", 9000)] * 15 + [rec(None, "rare", 20000)] * 3
        p, sup = self.H.fit(rs)
        self.assertEqual((p["storey_height_mm"], p["roof_allowance_mm"]), (3300, 500))
        self.assertEqual(p["default_heights_mm"]["shed"], 4000)
        self.assertNotIn("rare", p["default_heights_mm"])                  # n < 10 falls to "*"
        self.assertEqual(p["default_heights_mm"]["yes"], 9000)
        self.assertEqual(sup["types_n"], {"shed": 12, "yes": 15})
        self.assertEqual(self.H.predict(p, rec(None, "rare", 0)), p["default_heights_mm"]["*"])

    def test_deterministic_ties(self):
        rs = [rec(2, "yes", 7000)] * 5
        self.assertEqual(self.H.fit(rs), self.H.fit(list(rs)))


class TestStreetFit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import cal1_streets as S
        cls.S = S
        cls.P0 = {"kerb_default_mm": 150, "lane_width_mm": 3000, "highway_widths_mm": {"*": 5000, "residential": 7500, "primary": 12000}}

    def way(self, hw, w, k, tags=None):
        return {"highway": hw, "width_mm": w, "kerb_mm": k, "tags": tags or {}, "heldout": False, "eop_mm": None}

    def test_fit_needs_support(self):
        rs = [self.way("residential", 9000 + 100 * i, 120) for i in range(5)] + [self.way("primary", 14000, 100)] * 3
        P, sup = self.S.fit(rs, self.P0)
        self.assertEqual(P["highway_widths_mm"]["residential"], 9200)
        self.assertEqual(P["highway_widths_mm"]["primary"], 12000)         # n = 3 < 4: unchanged
        self.assertEqual(P["kerb_default_mm"], 120)
        self.assertEqual(sup["class_fitted"], ["residential"])

    def test_width_tagged_ways_are_excluded_from_fit_and_ladder_rung_rule(self):
        rs = [self.way("residential", 20000, 120, {"width": "20"})] * 6
        P, sup = self.S.fit(rs, self.P0)
        self.assertEqual(P["highway_widths_mm"]["residential"], 7500)
        self.assertFalse(self.S.ladder_rung(rs[0]))
        self.assertFalse(self.S.ladder_rung(self.way("residential", 1, 1, {"lanes": "2"})))
        self.assertTrue(self.S.ladder_rung(self.way("residential", 1, 1, {"lanes": "x"})))


class TestFactsFiles(unittest.TestCase):
    def load(self, name):
        raw = open(os.path.join(FACTS, name), "rb").read()
        obj = json.loads(raw)
        self.assertEqual(raw, C.canonical_bytes(obj), "facts file is not canonical bytes")
        return obj

    def test_heights_facts(self):
        f = self.load("cal1_heights.json")
        p = f["params"]
        self.assertEqual(p["storey_height_mm"] % 50, 0)
        self.assertTrue(all(v % 10 == 0 for v in p["default_heights_mm"].values()))
        self.assertIn("*", p["default_heights_mm"])
        self.assertTrue(f["inputs_sha256"])

    def test_street_facts_do_not_use_eop(self):
        f = self.load("cal1_streets.json")
        self.assertFalse(f["eop_used_as_fit_input"])
        self.assertNotIn("edge_of_pavement", json.dumps(f["inputs_sha256"]))
        self.assertEqual(f["params"]["kerb_default_mm"] % 5, 0)
        self.assertTrue(all(v % 50 == 0 for v in f["params"]["highway_widths_mm"].values()))
        self.assertIsNone(f["footway_default"])


if __name__ == "__main__":
    unittest.main()
