"""AUTO-1 tests: the fact-scoring harness (tools/eval/auto1_facts.py) and the classical photo extractor
(tools/acquire/facade_facts.py). Synthetic fixtures only (no photos); each validation is shown to reject a
deliberately invalid input.

Run: nice -n 19 <venv python with numpy> -I -B -m unittest discover -s compiler/tests -t . -p test_auto1.py
"""
import json
import math
import os
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / "eval"), str(ROOT / "tools" / "acquire")]

import auto1_facts as EV  # noqa: E402
import facade_facts as FF  # noqa: E402


def _fact(value, photo=True):
    return {"value": value, "source": "s", "licence_class": "PRIVATE",
            "ids": ["mapillary:1"] if photo else ["register:1"]}


class Harness(unittest.TestCase):
    def test_ciede2000_published_pairs(self):
        # Sharma, Wu, Dalal (2005) test data, pairs 1, 7 and 17
        self.assertAlmostEqual(EV.delta_e2000_lab((50, 2.6772, -79.7751), (50, 0, -82.7485)), 2.0425, places=3)
        self.assertAlmostEqual(EV.delta_e2000_lab((50, 0, 0), (50, -1, 2)), 2.3669, places=3)
        self.assertAlmostEqual(EV.delta_e2000_lab((50, 2.5, 0), (73, 25, -18)), 27.1492, places=3)
        self.assertAlmostEqual(EV.delta_e2000([120, 60, 50], [120, 60, 50]), 0.0, places=9)

    def test_canonical_truth_reads_photo_facts_only(self):
        facts = {"floors": _fact(3), "shop": _fact(True), "wall": _fact({"material": "brick", "rgb": [150, 62, 42]}),
                 "houses": _fact({"width_m": 6.0, "bays": 3}), "frame": _fact("white"),
                 "cornice": _fact({"kind": "plain", "colour": "black"}), "shutters": _fact({"kind": "none"}),
                 "awning": _fact({"kind": "black"}), "construction_year": _fact(1900, photo=False),
                 "use": _fact({"main": "retail"}, photo=False)}
        t = EV.canonical_truth(facts)
        self.assertEqual(t["floors"], 3)
        self.assertTrue(t["shop"])
        self.assertEqual(t["wall_rgb"], [150, 62, 42])
        self.assertEqual(t["material"], "brick")
        self.assertAlmostEqual(t["bay_spacing_m"], 2.0)
        self.assertTrue(t["frame_light"])
        self.assertTrue(t["cornice"])
        self.assertFalse(t["cornice_bracketed"])
        self.assertFalse(t["shutters"])
        self.assertTrue(t["awning"])
        self.assertNotIn("construction_year", t)
        # a register fact alone gives no photo truth
        self.assertEqual(EV.canonical_truth({"floors": _fact(3, photo=False)}), {})
        # an upper zone wall wins over the building wall (the extractor reads the upper wall)
        t = EV.canonical_truth({"wall": _fact({"material": "brick", "rgb": [1, 2, 3]}),
                                "zones": _fact({"upper": {"floors": 1, "wall": {"material": "painted",
                                                                                "rgb": [200, 200, 200]}}})})
        self.assertEqual(t["wall_rgb"], [200, 200, 200])

    def test_invalid_truth_fails_closed(self):
        for bad in ({"floors": _fact(0)}, {"floors": _fact("3")}, {"shop": _fact("yes")},
                    {"wall": _fact({"material": "brick", "rgb": [300, 0, 0]})},
                    {"houses": _fact({"width_m": 5.0, "bays": 0})}):
            with self.assertRaises(ValueError, msg=str(bad)):
                EV.canonical_truth(bad)

    def test_binary_scores_and_abstention(self):
        truth = {"a": {"shop": True}, "b": {"shop": True}, "c": {"shop": False}, "d": {"shop": True}}
        pred = {"a": {"shop": {"value": True}}, "b": {"shop": {"value": False}}, "c": {"shop": {"value": True}}}
        s = EV.score(truth, pred)["shop"]          # d abstains
        self.assertEqual(s["n"], 4)
        self.assertAlmostEqual(s["coverage"], 0.75)
        self.assertAlmostEqual(s["precision"], 0.5)          # a right, c wrong
        self.assertAlmostEqual(s["recall"], 1 / 3)           # a of a, b, d (abstention is a miss)
        self.assertAlmostEqual(s["accuracy_covered"], 1 / 3)
        self.assertAlmostEqual(s["majority_baseline_accuracy"], 0.75)

    def test_floors_colour_bays(self):
        truth = {"a": {"floors": 3, "wall_rgb": [150, 62, 42], "bay_spacing_m": 2.0, "house_width_m": 6.0,
                       "house_bays": 3},
                 "b": {"floors": 2, "wall_rgb": [210, 208, 202]}}
        pred = {"a": {"floors": {"value": 3}, "wall_rgb": {"value": [150, 62, 42]}, "bay_spacing_m": {"value": 2.2}},
                "b": {"floors": {"value": 4}}}
        s = EV.score(truth, pred)
        self.assertAlmostEqual(s["floors"]["exact"], 0.5)
        self.assertAlmostEqual(s["floors"]["within1"], 0.5)
        self.assertAlmostEqual(s["wall_rgb"]["coverage"], 0.5)
        self.assertAlmostEqual(s["wall_rgb"]["de2000_median"], 0.0, places=6)
        self.assertAlmostEqual(s["bay_spacing_m"]["abs_err_median"], 0.2, places=6)
        self.assertAlmostEqual(s["bay_spacing_m"]["house_bays_exact"], 1.0)

    def test_split_is_deterministic(self):
        ids = [f"f-o3e-default-{i:010d}" for i in range(300)]
        a = [EV.split_of(i) for i in ids]
        self.assertEqual(a, [EV.split_of(i) for i in ids])
        self.assertTrue(0.25 < a.count("test") / len(a) < 0.42)

    def test_wrong_kinds_refused(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "x.json")
            Path(p).write_text(json.dumps({"kind": "other", "buildings": {}}))
            with self.assertRaises(ValueError):
                EV.load_truth(p)
            with self.assertRaises(ValueError):
                EV.load_predictions(p)


# ---------------------------------------------------------------- synthetic panorama
WALL = {"n": [0.0, -1.0], "d": -10.0, "u": [-6.0, 6.0], "z": [0.0, 10.0], "len": 12.0}   # plane y = 10, faces south
WALL_RGB = np.array([150.0, 62.0, 42.0])
WIN_RGB = np.array([25.0, 25.0, 30.0])
SKY_RGB = np.array([110.0, 160.0, 230.0])


def _is_window(u, z):
    upper = ((z > 4.4) & (z < 6.0)) | ((z > 7.6) & (z < 9.2))
    cols = (np.mod(u + 6.0, 2.0) > 0.5) & (np.mod(u + 6.0, 2.0) < 1.5)
    shop = (z > 0.4) & (z < 3.0) & (np.abs(u) < 5.0)
    return (upper & cols) | shop


def synthetic_pano(heading=0.0, W=2048, H=1024, sky_only=False):
    """Equirect panorama seen from (0, 0, 2.3): one brick wall with three opening rows, blue sky, grey ground."""
    jj, ii = np.meshgrid(np.arange(W) + 0.5, np.arange(H) + 0.5)
    brg = np.radians((jj / W - 0.5) * 360.0 + heading)
    el = np.radians((0.5 - ii / H) * 180.0)
    d = np.stack([np.sin(brg) * np.cos(el), np.cos(brg) * np.cos(el), np.sin(el)], -1)
    img = np.where((d[..., 2] > 0)[..., None], SKY_RGB, np.array([90.0, 90.0, 90.0]))
    if sky_only:
        return np.broadcast_to(SKY_RGB, (H, W, 3)).astype(np.uint8).copy()
    t = np.where(d[..., 1] > 1e-6, 10.0 / np.maximum(d[..., 1], 1e-6), np.inf)
    fin = np.isfinite(t)
    x = np.where(fin, d[..., 0] * np.where(fin, t, 0.0), 1e9)
    z = np.where(fin, 2.3 + d[..., 2] * np.where(fin, t, 0.0), 1e9)
    hit = np.isfinite(t) & (np.abs(x) <= 6.0) & (z >= 0.0) & (z <= 10.0)
    win = _is_window(x, z)
    img = np.where((hit & ~win)[..., None], WALL_RGB, img)
    img = np.where((hit & win)[..., None], WIN_RGB, img)
    return img.astype(np.uint8)


PHOTO = {"id": "p", "xy": [0.0, 0.0], "heading": 0.0, "pano": True, "w": 2048, "h": 1024}


class Extractor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pano = synthetic_pano()

    def test_view_selection_and_occlusion(self):
        c = FF.view_candidates(WALL, [PHOTO], [])
        self.assertEqual(len(c), 1)
        self.assertAlmostEqual(c[0][3], 1.0, places=6)          # frontal
        blocker = [(np.array([-20.0, 5.0]), np.array([20.0, 5.0]))]   # a wall between camera and facade
        self.assertEqual(FF.view_candidates(WALL, [PHOTO], blocker), [])
        behind = dict(PHOTO, xy=[0.0, 20.0])                      # camera behind the wall
        self.assertEqual(FF.view_candidates(WALL, [behind], []), [])

    def test_rectify_and_extract(self):
        rgb, inside = FF.rectify(self.pano, PHOTO, WALL)
        self.assertEqual(rgb.shape[:2], (200, 240))                # 10 m x 12 m at 20 px/m
        self.assertTrue(inside.all())
        ok, st = FF.gate(rgb, inside, 0.0, 10.0)
        self.assertTrue(ok, st)
        m = FF.extract_view(rgb, inside, 0.0, 10.0)
        self.assertLess(np.abs(np.array(m["wall_rgb"]) - WALL_RGB).max(), 6)
        self.assertEqual(m["floors_bands"], 3)
        self.assertAlmostEqual(m["bay_spacing_m"], 2.0, delta=0.1)
        self.assertGreater(m["ground_open"], 0.6)
        p = FF.fuse([m], 10.0)
        self.assertEqual(p["floors"]["value"], 3)
        self.assertEqual(p["material"]["value"], "brick")
        self.assertTrue(p["shop"]["value"])

    def test_gate_rejects_bad_views(self):
        # wrong heading by 60 deg: the wall is not where the pose says -> sky and ground in the crop
        rgb, inside = FF.rectify(self.pano, dict(PHOTO, heading=60.0), WALL)
        ok, st = FF.gate(rgb, inside, 0.0, 10.0)
        self.assertFalse(ok, st)
        # a sky-only image
        sky = synthetic_pano(sky_only=True)
        rgb, inside = FF.rectify(sky, PHOTO, WALL)
        self.assertFalse(FF.gate(rgb, inside, 0.0, 10.0)[0])
        # no readable view -> no facts at all (abstain)
        self.assertEqual(FF.fuse([], 10.0), {})

    def test_heading_refinement_recovers_offset(self):
        off = FF.refine_heading(synthetic_pano(heading=0.0), dict(PHOTO, heading=8.0), [WALL], 0.0, min_corners=2)
        self.assertAlmostEqual(off[0], -8.0, delta=1.0)
        self.assertGreaterEqual(off[1], 1.15)
        # no corners in view -> no correction
        self.assertEqual(FF.refine_heading(self.pano, PHOTO, [], 0.0)[0], 0.0)
        # too few corners for the default rule -> no correction
        self.assertEqual(FF.refine_heading(synthetic_pano(), dict(PHOTO, heading=8.0), [WALL], 0.0)[0], 0.0)

    def test_floors_prior(self):
        self.assertEqual(FF.floors_prior(3.9), 1)
        self.assertEqual(FF.floors_prior(10.0), 3)
        self.assertGreaterEqual(FF.floors_prior(1.0), 1)


if __name__ == "__main__":
    unittest.main()
