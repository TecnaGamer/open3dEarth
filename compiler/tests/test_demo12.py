"""DEMO-12 tests: observed facade facts fed into the DEMO-10 generator (compiler/adapters/beamng/DESIGN.md 15.1), and the
palette fix. Synthetic fixtures only (the DEMO-10 street with four buildings); no city-model or photo data.

Run: O3E_TEST_TMP=... nice -n 19 <venv python> -I -B -m unittest discover -s compiler/tests -t . -p test_demo12.py
"""
import copy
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

from beamng import build as B  # noqa: E402
from beamng import facade as FA  # noqa: E402
from beamng import facade_tex as FT  # noqa: E402
from beamng import level as LV  # noqa: E402
from beamng.release import Release  # noqa: E402
from compiler.tests import test_demo2 as T2  # noqa: E402
from compiler.tests import test_demo10 as T10  # noqa: E402


def fact(value, lic="PRIVATE", src="city texture (test)", **kw):
    if lic == "OPEN":
        kw.setdefault("ids", ["testopen:1"])        # an OPEN fact cites a declared open source (DEMO-REV3)
    return dict(value=value, source=src, licence_class=lic, label="OBSERVED", **kw)


def obs_doc(frame, buildings):
    return {"kind": FA.OBS_KIND, "frame": frame, "sources": {"test": {"licence_class": "PRIVATE"}, "testopen": "test source, CC0"},
            "buildings": {fid: {"facts": f} for fid, f in buildings.items()}}


def run(rel_dir, observations=None, open_only=False):
    rel = Release(rel_dir)
    fac = FA.Facades(rel, rel.features()["features"], LV.TextureSets(None), log=lambda *a: None,
                     observations=observations, open_only=open_only)
    for vm in rel.visual_meshes():
        if vm["class"] == "building":
            fac.take(vm, vm["T"])
    fac.generate()
    return fac


class Demo12(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = Path(os.environ.get("O3E_TEST_TMP", tempfile.gettempdir()))
        base.mkdir(parents=True, exist_ok=True)
        cls.tmp = Path(tempfile.mkdtemp(prefix="demo12_", dir=base))
        (cls.tmp / "route.json").write_text(json.dumps(T2.ROUTE))
        cls.tex = T2.make_textures(cls.tmp / "tex")
        cls.rel = T10.make_release(cls.tmp / "rel")
        cls.frame = Release(cls.rel).frame_digest
        cls.facts = {
            "f-bld-tall": {"wall": fact({"rgb": [178, 84, 58], "material": "brick"}, ids=["tile-a"]),
                           "floors": fact(5), "bay_m": fact(3.1), "win_frac": fact(0.45), "frame": fact("light"),
                           "shop": fact(False, "OPEN", "BAG gebruiksdoel"),
                           "construction_year": fact(1905, "OPEN", "BAG bouwjaar")},
            "f-bld-low": {"wall": fact({"rgb": [222, 205, 168], "material": "render"}),
                          "shop": fact(True, "OPEN", "OSM POI inside footprint")},
        }
        cls.doc = obs_doc(cls.frame, cls.facts)
        cls.base = run(cls.rel)
        cls.obs = run(cls.rel, cls.doc)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    # ---- without observations nothing changes --------------------------------------------------------------------------
    def test_no_or_empty_observations_draw_exactly_as_demo10(self):
        empty = run(self.rel, obs_doc(self.frame, {}))
        self.assertEqual(json.dumps(empty.layouts, sort_keys=True), json.dumps(self.base.layouts, sort_keys=True))
        self.assertIsNone(self.base.obs)
        self.assertNotIn("observations", self.base.report)
        self.assertNotIn("observed", self.base.report["summary"])

    def test_unobserved_buildings_unchanged(self):
        for fid in ("f-bld-gable", "f-bld-step"):
            self.assertEqual(json.dumps(self.obs.layouts[fid], sort_keys=True),
                             json.dumps(self.base.layouts[fid], sort_keys=True))

    # ---- facts are applied and labelled -------------------------------------------------------------------------------
    def test_observed_facts_replace_draws_and_are_labelled(self):
        info = self.obs.report["buildings"]["f-bld-tall"]
        o = info["observed"]
        self.assertEqual(sorted(o), ["bay_m", "construction_year", "floors", "frame", "shop", "wall", "win_frac"])
        self.assertEqual(info["floors"]["value"], 5)
        self.assertEqual(info["family"]["value"], "masonry_old")
        self.assertEqual(FT.WALL_TYPES[info["wall"]][0], "brick")
        self.assertIn(info["frame"], FA.LIGHT_FRAMES)
        self.assertEqual(o["wall"]["licence_class"], "PRIVATE")
        self.assertEqual(o["wall"]["ids"], ["tile-a"])
        self.assertEqual(o["shop"]["licence_class"], "OPEN")
        rec = self.obs.layouts["f-bld-tall"]
        self.assertEqual(rec["observed"], o)
        self.assertIn("OBSERVED", rec["source"])
        self.assertEqual(rec["floors"]["upper"], 4)
        self.assertEqual(rec["wall_material"], info["wall"])
        self.assertEqual(info["shopfronts"], 0)                                 # observed: no shop
        low = self.obs.report["buildings"]["f-bld-low"]
        self.assertEqual(FT.WALL_TYPES[low["wall"]][0], "render")
        self.assertEqual(low["use"]["source"], "OSM POI inside footprint")
        sm = self.obs.report["summary"]["observed"]
        self.assertEqual(sm["buildings_with_observed_facts"], 2)
        self.assertEqual(sm["buildings_with_private_facts"], 2)

    def test_bay_spacing_observed(self):
        rec = self.obs.layouts["f-bld-tall"]
        for w in rec["walls"]:
            us = sorted(0.5 * (e["u"][0] + e["u"][1]) for e in w["elements"] if e["type"] == "window")
            if len(us) >= 4 and w["u"][1] - w["u"][0] > 12:
                d = np.diff(sorted(set(round(u, 2) for u in us)))
                self.assertTrue(np.all(np.abs(d[d > 0.5] - np.median(d[d > 0.5])) < 0.6))
                self.assertLess(abs(np.median(d[d > 0.5]) - 3.1), 0.5)

    def test_floors_that_do_not_fit_the_eave_fall_back(self):
        doc = obs_doc(self.frame, {"f-bld-low": {"floors": fact(9)}})     # 9 storeys in 8 m: refused by fit_floors
        info = run(self.rel, doc).report["buildings"]["f-bld-low"]
        self.assertNotIn("floors", info.get("observed", {}))
        self.assertNotEqual(info["floors"]["value"], 9)

    def test_invariants_hold_with_observations(self):
        self.assertEqual(T10.edge_violations(self.obs.elements), [])
        for fid, (wall, holes) in self.obs.areas.items():
            C, _ = T10.released_walls(fid)
            A = 0.5 * np.linalg.norm(np.cross(C[:, 1] - C[:, 0], C[:, 2] - C[:, 0]), axis=1).sum()
            self.assertAlmostEqual(wall + holes, A, delta=1e-3 * A)

    # ---- PRIVATE facts can be left out ---------------------------------------------------------------------------------
    def test_open_only_drops_private_facts(self):
        f = run(self.rel, self.doc, open_only=True)
        rep = f.report["observations"]
        self.assertTrue(rep["open_only"])
        self.assertEqual(rep["private_facts_dropped"], 6)
        for info in f.report["buildings"].values():
            self.assertFalse(any(v["licence_class"] == "PRIVATE" for v in info.get("observed", {}).values()))
        only_open = {fid: {k: v for k, v in fs.items() if v["licence_class"] == "OPEN"} for fid, fs in self.facts.items()}
        g = run(self.rel, obs_doc(self.frame, only_open))
        self.assertEqual(json.dumps(f.layouts, sort_keys=True), json.dumps(g.layouts, sort_keys=True))
        self.assertEqual(f.report["summary"]["observed"]["buildings_with_private_facts"], 0)

    # ---- the file fails closed -----------------------------------------------------------------------------------------
    def test_bad_observation_files_refused(self):
        bad = []
        d = copy.deepcopy(self.doc); d["kind"] = "something"; bad.append(d)
        d = copy.deepcopy(self.doc); d["frame"] = "sha256:other"; bad.append(d)
        d = copy.deepcopy(self.doc); d["buildings"]["f-bld-low"]["facts"]["balcony_depth"] = fact(1.0); bad.append(d)
        d = copy.deepcopy(self.doc); del d["buildings"]["f-bld-low"]["facts"]["wall"]["licence_class"]; bad.append(d)
        d = copy.deepcopy(self.doc); d["buildings"]["f-bld-low"]["facts"]["wall"]["source"] = ""; bad.append(d)
        for doc in bad:
            with self.assertRaises(ValueError):
                FA.load_observations(doc, self.frame)

    # ---- palette -------------------------------------------------------------------------------------------------------
    def test_nearest_wall_stays_in_material_class(self):
        self.assertEqual(FT.WALL_TYPES[FA.nearest_wall([150, 62, 42], "brick")][0], "brick")
        self.assertEqual(FA.nearest_wall([150, 62, 42], "brick"), "brick_red")
        self.assertEqual(FT.WALL_TYPES[FA.nearest_wall([150, 62, 42], "render")][0], "render")
        self.assertEqual(FA.nearest_wall([226, 222, 212]), "render_white")
        for name, (kind, col, _, _) in FT.WALL_TYPES.items():
            self.assertEqual(FA.nearest_wall(col, kind), name)

    def test_fallback_palette_warm_and_varied(self):
        """Palette fix: every family's wall table is mostly warm (brick or cream/ochre/sand render), and every
        listed wall type exists."""
        for name, F in FA.FAMILIES.items():
            w = F["walls"]
            self.assertTrue(set(w) <= set(FT.WALL_TYPES), name)
            warm = sum(v for k, v in w.items() if FA._lab(FT.WALL_TYPES[k][1])[2] > 8)   # CIELAB b* > 8: warm
            self.assertGreaterEqual(warm / sum(w.values()), 0.6, name)
            self.assertGreaterEqual(len(w), 8, name)

    def test_brick_texture_not_washed_out(self):
        """The mean colour of each brick texture keeps at least 75% of its brick colour's chroma (DEMO-10: grey
        mortar pulled brick_red to 'pink-grey')."""
        for name, (kind, col, _, _) in FT.WALL_TYPES.items():
            if kind != "brick" or name == "brick_grey":
                continue
            img = FT.wall_texture(name, None).reshape(-1, 3).mean(axis=0)
            c_img, c_col = FA._lab(img)[1:], FA._lab(col)[1:]
            self.assertGreaterEqual(np.hypot(*c_img), 0.75 * np.hypot(*c_col), name)

    def test_glass_wall_texture(self):
        img = FT.wall_texture("glass_curtain", None)
        self.assertEqual(img.shape, (FT.WALL_PX, FT.WALL_PX, 3))
        self.assertLess(img.mean(), 120)

    # ---- the build flag ------------------------------------------------------------------------------------------------
    def test_build_with_observation_file(self):
        p = self.tmp / "obs.json"
        p.write_text(json.dumps(self.doc))
        rep = B.build(self.rel, self.tmp / "out_obs", self.tmp / "route.json", self.tex, log=lambda *a: None,
                      write_zip=False, facades="temperate_brick", facade_observations=str(p))
        self.assertEqual(rep["check"]["errors"], [])
        self.assertTrue(rep["facades"]["lane_clearance"]["pass"])
        self.assertEqual(rep["facades"]["observations"]["buildings"], 2)
        lay = json.loads((self.tmp / "out_obs" / "facade_layouts.json").read_text())
        self.assertTrue(any(r.get("observed") for r in lay["layouts"]))
        with self.assertRaises(ValueError):
            B.build(self.rel, self.tmp / "out_obs2", self.tmp / "route.json", self.tex, log=lambda *a: None,
                    write_zip=False, facade_observations=str(p))


if __name__ == "__main__":
    unittest.main()
