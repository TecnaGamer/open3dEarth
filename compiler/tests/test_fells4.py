"""FELLS-4 tests: one footprint is one building unless evidence splits it, one appearance per property (`group`),
storeys under the eave with a lower ground storey, painted walls, trim paints, per-wall layout, painted shopfronts
and window hoods (compiler/adapters/beamng/DESIGN.md 15.7). Synthetic fixtures only (the FAC-FP row release).

Run: O3E_TEST_TMP=... nice -n 19 <venv python> -I -B -m unittest discover -s compiler/tests -t . -p test_fells4.py
"""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "compiler" / "adapters")]

from beamng import facade as FA  # noqa: E402
from beamng import facade_tex as FT  # noqa: E402
from beamng.release import Release  # noqa: E402
from compiler.tests import test_facfp as FP  # noqa: E402
from compiler.tests.test_demo12 import fact, obs_doc  # noqa: E402

Z0 = FP.Z0
ROWS = FP.ROWS
O = FP.O
LAYOUT_FACTS = {
    "floors": O(3), "shop": O(True), "wall": O({"material": "painted", "rgb": [205, 82, 58]}),
    "frame": O("royal_blue"), "trim": O({"colour": "sky_blue"}), "lintels": O("none"),
    "cornice": O({"kind": "bracketed", "colour": "royal_blue", "frieze": "sky_blue"}),
    "shopfront": O({"colour": "royal_blue", "fascia": "sky_blue", "kick": "marble_green", "mullions": 2,
                    "transom": True, "cornice": True}),
    "wall_layout": O([{"facing": 180.0, "bays": 3, "at": [0.2, 0.5, 0.8],
                       "ground": [{"kind": "shop_door", "at": 0.1, "w": 1.0}, {"kind": "shop", "at": 0.3, "w": 2.6},
                                  {"kind": "door", "at": 0.9, "w": 1.0}],
                       "hoods": {"kind": "round", "floors": [1]}},
                      {"facing": 90.0, "bays": 0}])}


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = Path(os.environ.get("O3E_TEST_TMP", tempfile.gettempdir()))
        base.mkdir(parents=True, exist_ok=True)
        cls.tmp = Path(tempfile.mkdtemp(prefix="fells4_", dir=base))
        cls.rel = FP.make_release(cls.tmp / "rel")
        cls.frame = Release(cls.rel).frame_digest

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def run_obs(self, per_building, style=FP.STYLE, **kw):
        return FP.run(self.rel, style, obs_doc(self.frame, per_building), **kw)


class OneBuildingUnlessEvidence(Base):
    def test_row_style_does_not_invent_houses(self):                       # fail-first: HEAD split every row
        fac = FP.run(self.rel)
        for fid in ROWS:
            self.assertFalse(any("spans" in w for w in fac.layouts[fid]["walls"]), fid)
            self.assertNotIn("houses", fac.report["buildings"][fid])
        self.assertFalse(FP.elements(fac, "stoop"))                         # stoops were a per-house draw

    def test_houses_fact_still_splits(self):
        fac = self.run_obs({f: {"houses": O({"width_m": 4.4})} for f in ROWS})
        for fid in ROWS:
            self.assertGreaterEqual(len(FP.front(fac, fid)["spans"]), 2)

    def test_one_property_one_appearance(self):
        key = {"group": O({"key": "test:lot 1"})}
        fac = self.run_obs({f: dict(key) for f in ROWS})
        rep = fac.report["buildings"]
        a, b = (rep[f] for f in sorted(ROWS))
        self.assertEqual((a["wall"], a["frame"], a["family"]["value"]), (b["wall"], b["frame"], b["family"]["value"]))
        self.assertIn("group", a["observed"])
        alone = FP.run(self.rel)                       # without the fact each footprint draws from its own id
        self.assertEqual([alone.report["buildings"][f]["wall"] for f in sorted(ROWS)],
                         [FP.run(self.rel).report["buildings"][f]["wall"] for f in sorted(ROWS)])

    def test_bad_group_refused(self):
        for v in ({"key": ""}, {"key": 3}, {"key": "a", "x": 1}, "lot"):
            with self.assertRaises(ValueError):
                FA.load_observations(obs_doc(self.frame, {"f-row-two": {"group": O(v)}}), self.frame)


class Floors(unittest.TestCase):
    def test_lower_ground_storey_lets_storeys_fit(self):                    # fail-first: one 9 m storey before
        g, s, n, src = FA.fit_floors(9.46, 4.5, 3.1, lower=True)
        self.assertEqual(n, 2)
        self.assertTrue(FA.GROUND_MIN_M <= g < 4.5 and 2.6 <= s <= 4.2)
        self.assertAlmostEqual(g + n * s + FA.TOP_MARGIN, 9.46, places=6)
        g, s, n, src = FA.fit_floors(9.46, 4.5, 2.85, n_floors=3, lower=True)
        self.assertEqual((n, src), (2, "release attribute floors"))
        self.assertAlmostEqual(s, 2.85, places=6)

    def test_other_style_sets_keep_the_old_fit(self):                      # Rotterdam identity
        self.assertEqual(FA.fit_floors(9.46, 4.5, 3.1), (9.16, 3.0, 0, "fitted: tall ground floor"))
        self.assertNotEqual(FA.fit_floors(9.46, 4.5, 3.1, n_floors=3)[3], "release attribute floors")
        self.assertTrue(FA.STYLE_SETS["midatlantic_rowhouse"].get("lower_ground"))
        self.assertFalse(any(FA.STYLE_SETS[s].get("lower_ground") for s in ("temperate_brick", "rendered")))

    def test_no_count_fits_keeps_the_fallback(self):
        self.assertEqual(FA.fit_floors(6.0, 4.5, 3.1, lower=True)[3], "fitted: tall ground floor")


class Palette(unittest.TestCase):
    def test_painted_snaps_among_painted_only(self):
        self.assertEqual(FA.nearest_wall([205, 82, 58], "painted"), "brick_painted_vermilion")
        pool = FA.STYLE_SETS["midatlantic_rowhouse"]["pool"]
        for rgb in ([205, 82, 58], [62, 124, 122], [218, 166, 164]):        # older classes never reach them
            for mat in (None, "brick", "render"):
                self.assertNotIn(FA.nearest_wall(rgb, mat, pool), FT.OBSERVED_PAINT)
        self.assertTrue(set(FT.OBSERVED_PAINT) <= set(FT.PAINTED))
        for st in FA.STYLE_SETS.values():
            used = {k for w in st["walls"].values() for k in w} | set(st.get("pool", ()))
            self.assertFalse(set(FT.OBSERVED_PAINT) & used)

    def test_atlas_second_tier_only_when_used(self):
        base = FT.detail_atlas(True)[0]
        for name in FT.EXTRA2_CELLS:
            x0, y0, x1, y1 = FT.CELLS[name]
            self.assertEqual(base[y0:y1, x0:x1].max(), 0)
            self.assertGreater(FT.detail_atlas(True, True)[0][y0:y1, x0:x1].max(), 0)
        old = [n for n in FT.CELLS if n not in FT.EXTRA2_CELLS]
        self.assertEqual(old, list(FT.CELLS)[:len(old)])                    # every older cell keeps its place


class WallLayout(Base):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.fac = FP.run(cls.rel, FP.STYLE, obs_doc(cls.frame, {"f-row-three": dict(LAYOUT_FACTS)}))
        cls.plain = FP.run(cls.rel)

    def test_observed_bays_hoods_and_ground_items(self):
        w = FP.front(self.fac, "f-row-three")
        L = w["u"][1] - w["u"][0]
        rec = self.fac.layouts["f-row-three"]
        z1 = rec["floors"]["z0"] + rec["floors"]["ground_m"]
        up = [e for e in w["elements"] if e["type"] == "window" and e["v"][0] > z1]
        cs = sorted({round((0.5 * (e["u"][0] + e["u"][1]) - w["u"][0]) / L, 3) for e in up})
        self.assertEqual(cs, [0.2, 0.5, 0.8])
        self.assertEqual(len(up), 3 * rec["floors"]["upper"])
        hooded = [e for e in up if e.get("hood")]
        self.assertEqual(len(hooded), 3)
        self.assertTrue(all(e["v"][0] < z1 + rec["floors"]["storey_m"] for e in hooded))      # storey 1 only
        self.assertTrue(all(e["lintel"] is None for e in up))
        kinds = sorted(e["type"] for e in w["elements"] if e["type"] in FA.OPENINGS and e["v"][0] < z1)
        self.assertEqual(kinds, ["door", "shop", "shop_door"])
        shop = [e for e in w["elements"] if e["type"] in ("shop", "shop_door")]
        self.assertTrue(all(e["frame"]["material"] == "solid_paint_royal_blue" for e in shop))
        self.assertEqual(len(next(e for e in shop if e["type"] == "shop")["frame"]["mullions"]), 2)
        roles = {e.get("role") for e in w["elements"] if e["type"] == "band"}
        self.assertTrue({"pilaster", "fascia"} <= roles)
        self.assertTrue(any(e["type"] == "cornice" and e["v"][1] < z1 + 0.5 for e in w["elements"]))   # shop cornice
        self.assertTrue(any(e["type"] == "cornice" and e.get("frieze") == "solid_paint_sky_blue"
                            for e in w["elements"]))
        side = [x for x in rec["walls"] if x["plane"]["n"][0] > 0.99][0]
        self.assertFalse([e for e in side["elements"] if e["type"] in FA.OPENINGS])           # bays 0
        self.assertNotIn("spans", w)
        self.assertEqual(self.fac.report["buildings"]["f-row-three"]["wall"], "brick_painted_vermilion")

    def test_invariants_hold(self):
        fid = "f-row-three"
        x0, x1, h = ROWS[fid]
        wall_m2, open_m2 = self.fac.areas[fid]
        self.assertAlmostEqual(wall_m2 + open_m2, 2 * ((x1 - x0) + 10.0) * h, delta=0.05)   # F2
        for f, kind, u0, u1, v0, v1, w0, w1, o, r, n in self.fac.elements:                  # F3
            if f != fid:
                continue
            for p in (o + u0 * r, o + u1 * r):
                self.assertTrue(x0 - 0.7 <= p[0] <= x1 + 0.7 and 11.3 <= p[1] <= 22.7, kind)
            self.assertLessEqual(v1, Z0 + h + 1e-6, kind)
        sup = FP.run(self.rel, layouts=json.loads(json.dumps(self.fac.layouts)))           # record rebuilds
        self.assertEqual(sup.report["buildings"][fid]["rejected"], 0)
        self.assertEqual(sup.out.tris(), self.fac.out.tris())
        self.assertTrue(FA.Facades._uses_extra_cells(self.fac.layouts, FT.EXTRA2_CELLS))
        self.assertFalse(FA.Facades._uses_extra_cells(self.plain.layouts, FT.EXTRA2_CELLS))

    def test_clear_of_the_lane(self):
        from beamng import check as CK
        lane, s = FP.Placement.lane(None, 9.5)
        fac = FP.run(self.rel, FP.STYLE, obs_doc(self.frame, {"f-row-three": dict(LAYOUT_FACTS)}), lane=lane, s=s)
        X = np.concatenate([P[T] for _, (P, T, N, UV) in fac.out.arrays()])
        self.assertFalse(CK.LaneEnvelope(lane, s, fac.ground).any_hit(X))

    def test_wall_entry_material_and_length_selector(self):
        teal = {"facing": 180.0, "wall": {"material": "painted", "rgb": [62, 124, 122]}}
        fac = self.run_obs({"f-row-two": {"wall_layout": O([teal])}})
        w = FP.front(fac, "f-row-two")
        self.assertEqual([x["material"] for x in w["spans"]], ["brick_painted_teal"])
        self.assertFalse(any("spans" in x for x in fac.layouts["f-row-two"]["walls"] if x is not w))
        none = self.run_obs({"f-row-two": {"wall_layout": O([dict(teal, len=[0.0, 1.0])])}})
        self.assertFalse(any("spans" in x for x in none.layouts["f-row-two"]["walls"]))

    def test_bad_values_refused(self):
        bad = {"wall": {"material": "painted"}, "frame": "purple", "trim": {"colour": "red", "x": 1},
               "lintels": "wood", "cornice": {"kind": "plain", "frieze": "pink"},
               "shopfront": {"colour": "royal_blue", "kick": "gold"},
               "wall_layout": [{"facing": 400.0, "bays": 2}]}
        bad_layouts = [[{"facing": 90.0}], [{"facing": 90.0, "bays": 2, "at": [0.5]}],
                       [{"facing": 90.0, "bays": 2, "at": [0.6, 0.4]}],
                       [{"facing": 90.0, "ground": [{"kind": "garage", "at": 0.5}]}],
                       [{"facing": 90.0, "ground": [{"kind": "shop", "at": 1.5}]}],
                       [{"facing": 90.0, "hoods": {"kind": "round", "floors": [0]}}],
                       [{"facing": 90.0, "tol": 90.0, "bays": 1}], [{"facing": 90.0, "bays": 0, "at": [0.5]}],
                       [{"facing": 90.0, "len": [3.0, 1.0], "bays": 1}]]
        for name, v in list(bad.items()) + [("wall_layout", x) for x in bad_layouts]:
            with self.assertRaises(ValueError, msg=(name, v)):
                FA.load_observations(obs_doc(self.frame, {"f-row-two": {name: O(v)}}), self.frame)

    def test_bad_records_refused(self):
        rec = json.loads(json.dumps(self.fac.layouts["f-row-three"]))
        w = FP.front(self.fac, "f-row-three")
        e = next(x for x in json.loads(json.dumps(w["elements"])) if x.get("hood"))
        for k, v in (("rise", 2.0), ("kind", "gothic"), ("material", "nope")):
            bad = json.loads(json.dumps(e))
            bad["hood"][k] = v
            with self.assertRaises(ValueError):
                FA._check_element(bad)
        bad = json.loads(json.dumps(e))
        bad["lintel"] = {"material": "solid_stone_light", "h": 0.2, "over": 0.1, "out": 0.03}
        with self.assertRaises(ValueError):
            FA._check_element(bad)
        self.assertTrue(rec)


if __name__ == "__main__":
    unittest.main()
