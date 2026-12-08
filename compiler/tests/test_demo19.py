"""DEMO-19 tests: arrangement facts read from street photos (windows, balconies, string courses, awnings) and two
observed-only palette entries, fed into the DEMO-10/12 generator (compiler/adapters/beamng/DESIGN.md 15.1).
Synthetic fixtures only (the DEMO-10 street with four buildings); no photo or city-model data.

Run: O3E_TEST_TMP=... nice -n 19 <venv python> -I -B -m unittest discover -s compiler/tests -t . -p test_demo19.py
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

from beamng import facade as FA  # noqa: E402
from beamng import facade_tex as FT  # noqa: E402
from beamng.release import Release  # noqa: E402
from compiler.tests import test_demo10 as T10  # noqa: E402
from compiler.tests.test_demo12 import fact, obs_doc, run  # noqa: E402

PHOTO = dict(lic="OPEN", src="street photo, visual reading (test)")


def elements(rec, typ, role=None):
    return [e for w in rec["walls"] for e in w["elements"] if e["type"] == typ and (role is None or e.get("role") == role)]


class Demo19(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = Path(os.environ.get("O3E_TEST_TMP", tempfile.gettempdir()))
        base.mkdir(parents=True, exist_ok=True)
        cls.tmp = Path(tempfile.mkdtemp(prefix="demo19_", dir=base))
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

    # ---- without the new facts nothing changes ------------------------------------------------------------------------
    def test_other_buildings_unchanged_and_no_rng_drift(self):
        f = self.with_facts("f-bld-tall", {"windows": fact("ribbon", **PHOTO),
                                           "balconies": fact({"kind": "none"}, **PHOTO),
                                           "course": fact(True, **PHOTO), "awning": fact(False, **PHOTO)})
        for fid in ("f-bld-low", "f-bld-gable", "f-bld-step"):
            self.assertEqual(json.dumps(f.layouts[fid], sort_keys=True),
                             json.dumps(self.base.layouts[fid], sort_keys=True), fid)
        self.assertNotEqual(json.dumps(f.layouts["f-bld-tall"], sort_keys=True),
                            json.dumps(self.base.layouts["f-bld-tall"], sort_keys=True))

    def test_new_facts_matching_the_draw_change_nothing(self):
        """A fact equal to what was drawn gives the same geometry: the facts replace values, they add no draw."""
        rec = self.base.layouts["f-bld-tall"]
        ribbon = any(e["type"] == "window" and e["v"][0] > rec["floors"]["z0"] + rec["floors"]["ground_m"]
                     for e in elements(rec, "window")) and self.base_plan("f-bld-tall")["ribbon"]
        crs = bool(elements(rec, "band", "course"))
        f = self.with_facts("f-bld-tall", {"windows": fact("ribbon" if ribbon else "punched", **PHOTO),
                                           "course": fact(crs, **PHOTO)})
        a, b = copy.deepcopy(f.layouts["f-bld-tall"]), copy.deepcopy(rec)
        for r in (a, b):
            r.pop("observed", None)
            r.pop("source", None)
        self.assertEqual(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))

    def base_plan(self, fid):
        rel = Release(self.rel)
        fac = FA.Facades(rel, rel.features()["features"], None, log=lambda *a: None,
                         observations=obs_doc(self.frame, self.old))
        for vm in rel.visual_meshes():
            if vm["class"] == "building":
                fac.take(vm, vm["T"])
        C = np.concatenate(fac.walls[fid])
        segs = FA.wall_segments(C)
        return fac._plan(fid, segs, float(C[:, :, 2].min()), FA._rng(fid))

    # ---- each fact does what it says -----------------------------------------------------------------------------------
    def test_ribbon_and_punched_windows(self):
        rib = self.with_facts("f-bld-tall", {"windows": fact("ribbon", **PHOTO)}).layouts["f-bld-tall"]
        pun = self.with_facts("f-bld-tall", {"windows": fact("punched", **PHOTO),
                                             "win_frac": fact(0.4, **PHOTO)}).layouts["f-bld-tall"]
        top = rib["floors"]["z0"] + rib["floors"]["ground_m"]

        def widths(rec):
            out = []
            for w in rec["walls"]:
                us = [e for e in w["elements"] if e["type"] in ("window", "balcony_door") and e["v"][0] >= top]
                out += [e["u"][1] - e["u"][0] for e in us if e["type"] == "window"]
            return np.array(out)
        wr, wp = widths(rib), widths(pun)
        self.assertTrue(len(wr) and len(wp))
        self.assertGreater(np.median(wr), 1.6 * np.median(wp))          # bands: bay - 0.36 m; punched: 0.4 bay
        self.assertEqual(rib["observed"]["windows"]["value"], "ribbon")

    def test_balconies_none_slab_french(self):
        none = self.with_facts("f-bld-tall", {"balconies": fact({"kind": "none"}, **PHOTO)}).layouts["f-bld-tall"]
        self.assertEqual(elements(none, "balcony"), [])
        self.assertEqual(elements(none, "balcony_door"), [])
        slab = self.with_facts("f-bld-tall", {"balconies": fact({"kind": "slab", "rail": "glass", "every_bay": True},
                                                                **PHOTO)}).layouts["f-bld-tall"]
        b = elements(slab, "balcony")
        self.assertTrue(b)
        self.assertTrue(all(e["kind"] == "slab" and e["rail"] == "rail_glass" and e["depth"] == 1.2 for e in b))
        alt = self.with_facts("f-bld-tall", {"balconies": fact({"kind": "slab", "rail": "glass", "every_bay": False},
                                                               **PHOTO)}).layouts["f-bld-tall"]
        self.assertLess(len(elements(alt, "balcony")), len(b))           # every other bay
        fr = self.with_facts("f-bld-tall", {"balconies": fact({"kind": "french", "rail": "bars"}, **PHOTO)})
        e = elements(fr.layouts["f-bld-tall"], "balcony")
        self.assertTrue(e)
        self.assertTrue(all(x["kind"] == "french" and x["depth"] == 0.25 and x["rail"] == "rail_bars" for x in e))

    def test_course_and_awning(self):
        on = self.with_facts("f-bld-low", {"course": fact(True, **PHOTO), "awning": fact(True, **PHOTO)})
        off = self.with_facts("f-bld-low", {"course": fact(False, **PHOTO), "awning": fact(False, **PHOTO)})
        r_on, r_off = on.layouts["f-bld-low"], off.layouts["f-bld-low"]
        if r_on["floors"]["upper"] >= 1:
            self.assertTrue(elements(r_on, "band", "course"))
        self.assertEqual(elements(r_off, "band", "course"), [])
        self.assertTrue(elements(r_on, "awning"))                         # shop ground floor (old OPEN fact)
        self.assertEqual(elements(r_off, "awning"), [])
        self.assertEqual(sorted(r_on["observed"]), ["awning", "course", "shop"])

    def test_invariants_hold_with_new_facts(self):
        f = self.with_facts("f-bld-tall", {"windows": fact("ribbon", **PHOTO),
                                           "balconies": fact({"kind": "slab", "every_bay": True}, **PHOTO),
                                           "course": fact(True, **PHOTO)})
        self.assertEqual(T10.edge_violations(f.elements), [])
        for fid, (wall, holes) in f.areas.items():
            C, _ = T10.released_walls(fid)
            A = 0.5 * np.linalg.norm(np.cross(C[:, 1] - C[:, 0], C[:, 2] - C[:, 0]), axis=1).sum()
            self.assertAlmostEqual(wall + holes, A, delta=1e-3 * A)
        self.assertEqual(f.report["buildings"]["f-bld-tall"]["rejected"], 0)
        self.assertEqual(f.report["summary"]["rejected"], self.base.report["summary"]["rejected"])   # fixture's own

    # ---- licence handling is unchanged ---------------------------------------------------------------------------------
    def test_open_only_keeps_open_photo_facts_and_drops_private(self):
        facts = {"windows": fact("ribbon", **PHOTO), "balconies": fact({"kind": "none"}, "PRIVATE")}
        f = self.with_facts("f-bld-tall", facts, open_only=True)
        o = f.report["buildings"]["f-bld-tall"]["observed"]
        self.assertIn("windows", o)
        self.assertNotIn("balconies", o)
        g = self.with_facts("f-bld-tall", {"windows": fact("ribbon", **PHOTO)})
        self.assertEqual(json.dumps(f.layouts, sort_keys=True), json.dumps(g.layouts, sort_keys=True))

    # ---- fail closed ---------------------------------------------------------------------------------------------------
    def test_bad_values_refused(self):
        bad = [("windows", "curtain"), ("windows", None), ("balconies", "slab"), ("balconies", {"kind": "loggia"}),
               ("balconies", {"kind": "slab", "rail": "rope"}), ("balconies", {"kind": "slab", "every_bay": "yes"}),
               ("balconies", {"kind": "slab", "depth": 2.0}), ("course", "yes"), ("awning", 1)]
        for name, v in bad:
            doc = obs_doc(self.frame, {"f-bld-tall": {name: fact(v, **PHOTO)}})
            with self.assertRaises(ValueError, msg=f"{name}={v!r}"):
                FA.load_observations(doc, self.frame)

    # ---- palette -------------------------------------------------------------------------------------------------------
    def test_observed_only_palette(self):
        self.assertEqual(FA.nearest_wall([70, 70, 72], "brick"), "brick_charcoal")
        self.assertEqual(FA.nearest_wall([100, 122, 152], "render"), "render_blue")
        self.assertEqual(FA.nearest_wall([150, 62, 42], "brick"), "brick_red")       # DEMO-12 readings unchanged
        for name, F in FA.FAMILIES.items():
            self.assertFalse(set(F["walls"]) & set(FT.OBSERVED_ONLY), name)
        for st in FA.STYLE_SETS.values():
            for w in st["walls"].values():
                self.assertFalse(set(w) & set(FT.OBSERVED_ONLY))
        for name in ("brick_charcoal", "render_blue"):
            img = FT.wall_texture(name, None)
            self.assertEqual(img.shape, (FT.WALL_PX, FT.WALL_PX, 3))
            self.assertLess(np.abs(img.reshape(-1, 3).mean(axis=0) - FT.WALL_TYPES[name][1]).max(), 40, name)
        f = self.with_facts("f-bld-tall", {"wall": fact({"rgb": [68, 68, 70], "material": "brick"}, **PHOTO)})
        self.assertEqual(f.layouts["f-bld-tall"]["wall_material"], "brick_charcoal")


if __name__ == "__main__":
    unittest.main()
