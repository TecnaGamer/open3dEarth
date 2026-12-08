"""DEMO-20 tests: continuous glazing bands, storey zones (podium / top floors with their own wall, windows, frame and
balconies), observed awning placement, balcony floor/bay limits, one observed-only palette entry
(compiler/adapters/beamng/DESIGN.md 15.2). Synthetic fixtures only (the DEMO-10 street with four buildings); no photo
or city-model data.

Run: O3E_TEST_TMP=... nice -n 19 <venv python> -I -B -m unittest discover -s compiler/tests -t . -p test_demo20.py
"""
import copy
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "compiler" / "adapters")]

from beamng import build as B  # noqa: E402
from beamng import facade as FA  # noqa: E402
from beamng import facade_tex as FT  # noqa: E402
from beamng.release import Release  # noqa: E402
from compiler.tests import test_demo2 as T2  # noqa: E402
from compiler.tests import test_demo10 as T10  # noqa: E402
from compiler.tests.test_demo12 import fact, obs_doc, run  # noqa: E402

PHOTO = dict(lic="OPEN", src="street photo, visual reading (test)")
Z0 = T10.Z0


def elements(rec, typ, role=None):
    return [e for w in rec["walls"] for e in w["elements"] if e["type"] == typ and (role is None or e.get("role") == role)]


def street_wall(rec):
    """The street-facing (-y) wall of the fixture box."""
    return next(w for w in rec["walls"] if w["plane"]["n"][1] < -0.99)


class Demo20(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = Path(os.environ.get("O3E_TEST_TMP", tempfile.gettempdir()))
        base.mkdir(parents=True, exist_ok=True)
        cls.tmp = Path(tempfile.mkdtemp(prefix="demo20_", dir=base))
        cls.rel = T10.make_release(cls.tmp / "rel")
        cls.frame = Release(cls.rel).frame_digest
        cls.old = {"f-bld-tall": {"construction_year": fact(1965, "OPEN", "BAG bouwjaar")},
                   "f-bld-low": {"shop": fact(True, "OPEN", "OSM POI")}}
        cls.base = run(cls.rel, obs_doc(cls.frame, cls.old))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def with_facts(self, fid, facts, open_only=False):
        d = copy.deepcopy(self.old)
        d.setdefault(fid, {}).update(facts)
        return run(self.rel, obs_doc(self.frame, d), open_only=open_only)

    def invariants(self, f):
        self.assertEqual(T10.edge_violations(f.elements), [])
        for fid, (wall, holes) in f.areas.items():
            C, _ = T10.released_walls(fid)
            A = 0.5 * np.linalg.norm(np.cross(C[:, 1] - C[:, 0], C[:, 2] - C[:, 0]), axis=1).sum()
            self.assertAlmostEqual(wall + holes, A, delta=1e-3 * A)
        self.assertEqual(f.report["summary"]["rejected"], self.base.report["summary"]["rejected"])

    # ---- opt-in: other buildings and other facts are untouched ---------------------------------------------------------
    def test_new_facts_change_only_their_building(self):
        f = self.with_facts("f-bld-tall", {"windows": fact("band", **PHOTO),
                                           "zones": fact({"lower": {"floors": 2, "wall": {"material": "concrete",
                                                                                          "rgb": [44, 44, 46]}}},
                                                         **PHOTO)})
        for fid in ("f-bld-low", "f-bld-gable", "f-bld-step"):
            self.assertEqual(json.dumps(f.layouts[fid], sort_keys=True),
                             json.dumps(self.base.layouts[fid], sort_keys=True), fid)
        self.assertNotIn("wall_zones", self.base.layouts["f-bld-tall"])          # absent unless observed
        self.assertFalse(any("mullions" in (e.get("frame") or {}) for r in self.base.layouts.values()
                             for e in elements(r, "window")))

    # ---- (1) continuous glazing bands --------------------------------------------------------------------------------
    def test_band_windows_are_continuous(self):
        nob = {"balconies": fact({"kind": "none"}, **PHOTO)}
        f = self.with_facts("f-bld-tall", {"windows": fact("band", **PHOTO), **nob})
        rec = f.layouts["f-bld-tall"]
        w = street_wall(rec)
        L = w["u"][1] - w["u"][0]
        top = rec["floors"]["z0"] + rec["floors"]["ground_m"]
        ups = [e for e in w["elements"] if e["type"] == "window" and e["v"][0] > top]
        self.assertTrue(ups)
        by_storey = {}
        for e in ups:
            by_storey.setdefault(round(e["v"][0], 2), []).append(e)
        self.assertEqual(len(by_storey), rec["floors"]["upper"])
        for v, es in by_storey.items():
            self.assertEqual(len(es), 1, v)                                     # one opening per storey on this wall
            e = es[0]
            self.assertGreaterEqual(e["u"][1] - e["u"][0], 0.7 * L)
            self.assertTrue(e["frame"]["mullions"])
            ms = [e["u"][0]] + e["frame"]["mullions"] + [e["u"][1]]
            self.assertLess(max(np.diff(ms)), 3.6)                              # panels at most about one bay
            self.assertIn(e["glass"][len("bare_"):], FA.BAND_GLASS)               # plain glass repeats cleanly
        old = [e for e in street_wall(self.with_facts("f-bld-tall", {"windows": fact("ribbon", **PHOTO), **nob})
                                      .layouts["f-bld-tall"])["elements"] if e["type"] == "window" and e["v"][0] > top]
        self.assertGreater(len(old), 2 * len(ups))                              # ribbon (DEMO-19) is still per bay
        self.invariants(f)
        self.assertEqual(f.report["buildings"]["f-bld-tall"]["rejected"], 0)

    def test_band_on_wall_with_sub_mm_lean(self):
        """Regression (02679 short tower facets got no glazing): released walls are not exactly vertical at the
        wall ends; a band cell must not be region-tested right up to the wall end. A 9 m x 14 m wall far from every
        building whose top corners lean 0.3 mm inward gets one band per storey and balcony runs, like a plumb one."""
        rel = Release(self.rel)
        fac = FA.Facades(rel, rel.features()["features"], None, log=lambda *a: None,
                         observations=obs_doc(self.frame, self.old))
        for vm in rel.visual_meshes():
            if vm["class"] == "building":
                fac.take(vm, vm["T"])
        C0 = np.concatenate(fac.walls["f-bld-tall"])
        B = fac._plan("f-bld-tall", FA.wall_segments(C0), float(C0[:, :, 2].min()), FA._rng("f-bld-tall"))
        B.update(band=True, balcony=True, bal_alt=False, balcony_kind="slab")
        z0, lean = B["z0"], 3e-4
        x0, x1, y, zt = 300.0, 309.0, 400.0, B["z0"] + 14.0
        quad = [(x0, y, z0), (x1, y, z0), (x1 - lean, y, zt), (x0 + lean, y, zt)]   # faces -y (outward)
        C = np.array([[quad[0], quad[1], quad[2]], [quad[0], quad[2], quad[3]]])
        seg = FA.wall_segments(C)[0]
        self.assertLess(seg.n[1], -0.99)
        nb, b = 3, seg.length / 3
        zlo = z0 + B["g"] + B["s"]                                              # storey 2 (balcony height)
        els = fac._layout_band(seg, 2, nb, b, zlo, zlo + B["s"], B, True)
        win = [e for e in els if e["type"] == "window"]
        bal = [e for e in els if e["type"] == "balcony"]
        self.assertEqual(len(win), 1, els)
        self.assertGreaterEqual(win[0]["u"][1] - win[0]["u"][0], 0.9 * seg.length)
        self.assertEqual(len(bal), 1, els)
        self.assertGreaterEqual(bal[0]["u"][1] - bal[0]["u"][0], 0.9 * seg.length)
        for e in els:                                                           # F3 on the leaning wall
            self.assertTrue(seg.region.rect_inside(e["u"][0] - FA.SIDE_MARGIN, e["u"][1] + FA.SIDE_MARGIN,
                                                   e["v"][0], e["v"][1]), e)

    def test_band_respects_party_wall_and_region(self):
        """The tall building's +x wall is a party wall below the low neighbour's roof (Z0 + 8): no band there."""
        f = self.with_facts("f-bld-tall", {"windows": fact("band", **PHOTO)})
        party = [e for e in f.elements if e[0] == "f-bld-tall" and e[10][0] > 0.99 and e[1] == "windows"]
        self.assertTrue(all(e[4] > Z0 + 8.0 for e in party))
        self.invariants(f)

    def test_band_with_balcony_runs(self):
        f = self.with_facts("f-bld-tall", {"windows": fact("band", **PHOTO),
                                           "balconies": fact({"kind": "slab", "rail": "glass", "every_bay": True},
                                                             **PHOTO)})
        rec = f.layouts["f-bld-tall"]
        bal = elements(rec, "balcony")
        self.assertTrue(bal)
        self.assertEqual(elements(rec, "balcony_door"), [])
        self.assertTrue(any(e["u"][1] - e["u"][0] > 6.0 for e in bal))           # runs, not one per bay
        for e in f.elements:
            if e[0] == "f-bld-tall" and e[1] == "balconies":
                self.assertGreaterEqual(e[4], Z0 + FA.CLEAR_ABOVE_GROUND_M - 0.01)
                self.assertLessEqual(e[7], 1.25)
        self.invariants(f)

    def test_band_balconies_respect_the_lane(self):
        """A lane right in front of the street wall: no balcony run enters the envelope."""
        lane = np.array([[28.0, 10.6, Z0 + 0.2], [52.0, 10.6, Z0 + 0.2]])
        s = np.array([0.0, 24.0])
        rel = Release(self.rel)
        d = copy.deepcopy(self.old)
        d["f-bld-tall"].update({"windows": fact("band", **PHOTO),
                                "balconies": fact({"kind": "slab", "every_bay": True}, **PHOTO)})
        fac = FA.Facades(rel, rel.features()["features"], None, lane, s, log=lambda *a: None,
                         observations=obs_doc(self.frame, d))
        for vm in rel.visual_meshes():
            if vm["class"] == "building":
                fac.take(vm, vm["T"])
        fac.generate()
        for name, (P, T, N, UV) in fac.out.arrays():
            self.assertFalse(fac.guard.hits(P), name)

    # ---- (2) storey zones ----------------------------------------------------------------------------------------------
    def zoned(self):
        return self.with_facts("f-bld-tall", {
            "wall": fact({"material": "brick", "rgb": [184, 144, 98]}, **PHOTO),
            "zones": fact({"lower": {"floors": 2, "wall": {"material": "concrete", "rgb": [44, 44, 46]},
                                     "windows": "band", "frame": "dark"},
                           "upper": {"floors": 1, "wall": {"material": "glass", "rgb": [64, 78, 90]},
                                     "windows": "none"}}, **PHOTO)})

    def test_zones_split_wall_material_by_storey(self):
        f = self.zoned()
        rec = f.layouts["f-bld-tall"]
        fl = rec["floors"]
        zl = fl["z0"] + fl["ground_m"] + fl["storey_m"]                          # top of storey 1
        zu = fl["z0"] + fl["ground_m"] + (fl["upper"] - 1) * fl["storey_m"]       # bottom of the top storey
        self.assertEqual(rec["wall_material"], "brick_tan")
        self.assertEqual([z["material"] for z in rec["wall_zones"]], ["concrete_black", "glass_curtain"])
        self.assertAlmostEqual(rec["wall_zones"][0]["v"][1], zl, places=3)
        self.assertAlmostEqual(rec["wall_zones"][1]["v"][0], zu, places=3)
        arr = dict(f.out.arrays())
        for name, lo, hi in (("concrete_black", -1e9, zl), ("glass_curtain", zu, 1e9), ("brick_tan", zl, zu)):
            P = arr[FA.wall_mat(name)][0]
            P = P[(P[:, 0] > 29.9) & (P[:, 0] < 50.1) & (P[:, 1] > 11.9) & (P[:, 1] < 26.1)]   # this building
            self.assertTrue(len(P), name)
            self.assertGreaterEqual(P[:, 2].min(), lo - 1e-3, name)
            self.assertLessEqual(P[:, 2].max(), hi + 1e-3, name)
        ws = [e for e in elements(rec, "window") if e["v"][0] >= zu]
        self.assertEqual(ws, [])                                                 # glazed top storey: no windows
        low = [e for e in elements(rec, "window") if fl["z0"] + fl["ground_m"] < e["v"][0] < zl]
        self.assertTrue(low and all(e["frame"].get("mullions") is not None and
                                    e["frame"]["material"] == "solid_frame_dark_grey" for e in low))
        mid = [e for e in elements(rec, "window") if zl < e["v"][0] < zu]
        self.assertTrue(mid and all("mullions" not in e["frame"] for e in mid))   # building rule between zones
        self.invariants(f)
        info = f.report["buildings"]["f-bld-tall"]
        self.assertEqual(info["zones"]["lower"]["wall"], "concrete_black")
        self.assertIn("zones", info["observed"])

    def test_zone_balconies_off_on_podium(self):
        f = self.with_facts("f-bld-tall", {
            "balconies": fact({"kind": "slab", "every_bay": True}, **PHOTO),
            "zones": fact({"lower": {"floors": 3, "balconies": {"kind": "none"}}}, **PHOTO)})
        rec = f.layouts["f-bld-tall"]
        fl = rec["floors"]
        zl = fl["z0"] + fl["ground_m"] + 2 * fl["storey_m"]
        bal = elements(rec, "balcony")
        self.assertTrue(bal)
        self.assertTrue(all(e["v"][1] >= zl - 1e-3 for e in bal))
        self.assertNotIn("wall_zones", rec)                                      # no zone wall: no record field
        self.invariants(f)

    def test_zone_record_round_trip_and_refusals(self):
        f = self.zoned()
        rec = json.loads(json.dumps(f.layouts["f-bld-tall"]))
        g = T10.run_facades(self.rel, layouts={"f-bld-tall": rec})
        a, b = dict(f.out.arrays()), dict(g.out.arrays())
        for name in a:
            if name.startswith("o3e_v_gen_wall_concrete_black") or name.startswith("o3e_v_gen_wall_glass"):
                self.assertEqual(a[name][0].shape, b[name][0].shape)
                self.assertTrue(np.allclose(a[name][0], b[name][0], atol=1e-3))
        bad = copy.deepcopy(rec)
        bad["wall_zones"][0]["material"] = "unobtainium"
        with self.assertRaises(ValueError):
            FA.check_layout(bad)
        bad = copy.deepcopy(rec)
        w = next(e for e in elements(bad, "window") if e["frame"].get("mullions"))
        w["frame"]["mullions"] = [w["u"][1] + 1.0]
        with self.assertRaises(ValueError):
            FA.check_layout(bad)

    # ---- (3) awnings ---------------------------------------------------------------------------------------------------
    def low_ground(self, facts):
        fams = {k: dict(v, ground=(3.1, 3.15)) for k, v in FA.FAMILIES.items()}
        with mock.patch.object(FA, "FAMILIES", fams):
            return self.with_facts("f-bld-low", facts)

    def test_awning_root_cause_low_ground_storey(self):
        """Root cause (DEMO-19 02614): with a ground storey below about 3.8 m the DEMO-19 awning (hung under the
        fascia, 1.3 m below the storey top) is dropped by the shop-height precheck and the clearance rule, silently.
        The observed placement (just under the storey top) keeps the 2.5 m clearance and is placed."""
        old = self.low_ground({"awning": fact(True, **PHOTO)})
        self.assertLess(old.layouts["f-bld-low"]["floors"]["ground_m"], 3.8)
        self.assertEqual(elements(old.layouts["f-bld-low"], "awning"), [])
        new = self.low_ground({"awning": fact({"kind": "white"}, **PHOTO)})
        aw = elements(new.layouts["f-bld-low"], "awning")
        self.assertTrue(aw)
        for e in aw:
            self.assertGreaterEqual(e["v"][0] - e["valance"], Z0 + FA.CLEAR_ABOVE_GROUND_M - 1e-6)
            self.assertEqual(e["material"], "solid_stone_light")
        run_ = self.low_ground({"awning": fact({"kind": "stripe_green", "run": True}, **PHOTO)})
        ar = elements(run_.layouts["f-bld-low"], "awning")
        self.assertTrue(ar)
        self.assertLess(len(ar), len(aw))
        self.assertGreater(max(e["u"][1] - e["u"][0] for e in ar), max(e["u"][1] - e["u"][0] for e in aw))
        self.invariants(new)

    def test_awning_too_low_is_dropped_and_counted(self):
        fams = {k: dict(v, ground=(2.75, 2.8)) for k, v in FA.FAMILIES.items()}   # g 3.15-3.2: shops, low awning
        with mock.patch.object(FA, "FAMILIES", fams):
            f = self.with_facts("f-bld-tall", {"awning": fact({"kind": "black"}, **PHOTO)})
        rec = f.layouts["f-bld-tall"]
        self.assertLess(rec["floors"]["ground_m"], 3.35)                     # lowest point would be < 2.5 m
        self.assertTrue(elements(rec, "shop"))
        self.assertEqual(elements(rec, "awning"), [])
        self.assertGreater(f.report["skipped"].get("awning_low", 0), 0)

    # ---- (4) balcony limits --------------------------------------------------------------------------------------------
    def test_balcony_floors_and_end_bays(self):
        f = self.with_facts("f-bld-tall", {"balconies": fact({"kind": "french", "rail": "bars", "floors": [1],
                                                              "bays": "ends"}, **PHOTO)})
        rec = f.layouts["f-bld-tall"]
        fl = rec["floors"]
        z1 = fl["z0"] + fl["ground_m"]
        for w in rec["walls"]:
            bal = [e for e in w["elements"] if e["type"] == "balcony"]
            self.assertLessEqual(len(bal), 2)
            for e in bal:
                self.assertAlmostEqual(e["v"][1], z1, places=3)
                uc = 0.5 * (e["u"][0] + e["u"][1])
                self.assertTrue(uc - w["u"][0] < 4.0 or w["u"][1] - uc < 4.0)
        self.assertTrue(elements(rec, "balcony"))
        allb = self.with_facts("f-bld-tall", {"balconies": fact({"kind": "french", "rail": "bars"}, **PHOTO)})
        self.assertGreater(len(elements(allb.layouts["f-bld-tall"], "balcony")), len(elements(rec, "balcony")))
        self.invariants(f)

    # ---- fail closed ---------------------------------------------------------------------------------------------------
    def test_bad_values_refused(self):
        bad = [("windows", "bands"), ("awning", {"kind": "plaid"}), ("awning", {"run": "yes"}),
               ("awning", {"depth": 2.0}), ("balconies", {"kind": "slab", "floors": []}),
               ("balconies", {"kind": "slab", "floors": [0]}), ("balconies", {"kind": "slab", "bays": "centre"}),   # "middle" became valid in DEMO-29
               ("zones", {}), ("zones", {"middle": {"floors": 2, "windows": "none"}}),
               ("zones", {"lower": {"floors": 0, "windows": "none"}}), ("zones", {"lower": {"floors": 2}}),
               ("zones", {"lower": {"floors": True, "windows": "none"}}),
               ("zones", {"lower": {"floors": 2, "wall": {"material": "wood"}}}),
               ("zones", {"lower": {"floors": 2, "wall": {"rgb": [1, 2]}}}),
               ("zones", {"lower": {"floors": 2, "windows": "curtain"}}),
               ("zones", {"lower": {"floors": 2, "win_frac": 1.5}}),
               ("zones", {"lower": {"floors": 2, "colour": "red"}})]
        for name, v in bad:
            doc = obs_doc(self.frame, {"f-bld-tall": {name: fact(v, **PHOTO)}})
            with self.assertRaises(ValueError, msg=f"{name}={v!r}"):
                FA.load_observations(doc, self.frame)

    # ---- palette -------------------------------------------------------------------------------------------------------
    def test_observed_only_black_panel(self):
        self.assertEqual(FA.nearest_wall([40, 40, 44], "concrete"), "concrete_black")
        self.assertEqual(FA.nearest_wall([172, 172, 168], "concrete"), "concrete")       # DEMO-19 02551 unchanged
        self.assertEqual(FA.nearest_wall([190, 140, 100]), "brick_tan")      # no class: the black panel takes nothing
        self.assertIn("concrete_black", FT.OBSERVED_ONLY)
        for F in FA.FAMILIES.values():
            self.assertNotIn("concrete_black", F["walls"])
        img = FT.wall_texture("concrete_black", None)
        self.assertLess(np.abs(img.reshape(-1, 3).mean(axis=0) - FT.WALL_TYPES["concrete_black"][1]).max(), 20)

    # ---- the build path ------------------------------------------------------------------------------------------------
    def test_build_with_new_facts_passes_the_package_check(self):
        (self.tmp / "route.json").write_text(json.dumps(T2.ROUTE))
        tex = T2.make_textures(self.tmp / "tex")
        d = copy.deepcopy(self.old)
        d["f-bld-tall"].update({"windows": fact("band", **PHOTO),
                                "balconies": fact({"kind": "slab", "every_bay": True}, **PHOTO),
                                "zones": fact({"lower": {"floors": 2, "wall": {"material": "concrete",
                                                                               "rgb": [44, 44, 46]},
                                                         "balconies": {"kind": "none"}}}, **PHOTO)})
        d["f-bld-low"]["awning"] = fact({"kind": "white", "run": True}, **PHOTO)
        p = self.tmp / "obs.json"
        p.write_text(json.dumps(obs_doc(self.frame, d)))
        rep = B.build(self.rel, self.tmp / "out", self.tmp / "route.json", tex, log=lambda *a: None,
                      write_zip=False, facades="temperate_brick", facade_observations=str(p))
        self.assertEqual(rep["check"]["errors"], [])
        self.assertEqual(rep["facades"]["lane_clearance"]["hits"], [])
        mats = json.loads(next((self.tmp / "out" / "package").rglob("main.materials.json")).read_text())
        self.assertIn(FA.wall_mat("concrete_black"), mats)


if __name__ == "__main__":
    unittest.main()
