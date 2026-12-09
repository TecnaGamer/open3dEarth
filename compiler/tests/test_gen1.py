"""GEN-1 tests: building scale class, storey profiles and the class bay module (opt-in `--facade-scale`,
compiler/adapters/beamng/DESIGN_GEN1.md). Synthetic fixtures only.

Run: O3E_TEST_TMP=... nice -n 19 <venv python> -I -B -m unittest discover -s compiler/tests -t . -p test_gen1.py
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
from beamng import level as LV  # noqa: E402
from beamng.release import Release  # noqa: E402
from compiler import product_formats as pf  # noqa: E402
from compiler.real import products_real  # noqa: E402
from compiler.tests import test_demo2 as T2  # noqa: E402
from compiler.tests import test_demo10 as T10  # noqa: E402

Z0 = T10.Z0
BUILDINGS = {     # fid: (box x0, x1, y0, y1, height above Z0), release attributes
    "f-civic": ((60, 100, 12, 42, 13.3), [["construction_year", 1920], ["floors", 2]]),      # 1,200 m2, old
    "f-civic-nofl": ((120, 160, 12, 42, 13.3), [["construction_year", 1910]]),               # no storey count
    "f-office": ((-100, -60, 12, 42, 20.0), [["construction_year", 1990], ["usage", "office"]]),
    "f-modern": ((-50, -10, 12, 42, 15.0), [["construction_year", 1990]]),                     # large, use unknown
    "f-row": ((10, 16, 12, 24, 10.0), [["construction_year", 1900]]),                          # small: domestic
    "f-flats": ((20, 56, 12, 42, 13.3), [["construction_year", 1920], ["usage", "residential"]]),
}


def make_release(d: Path):
    d.mkdir(parents=True, exist_ok=True)
    T2.make_release(d / "base")
    feats = [f for f in pf.find_features(d / "base")[1]["features"] if f["class"] != "building"]
    for f in feats:
        f["positions_q"] = np.asarray(f["positions_q"], np.int64).reshape(-1, 3)
        f["triangles"] = np.asarray(f["triangles"], np.int64).reshape(-1, 3)
    for fid, ((x0, x1, y0, y1, h), attrs) in BUILDINGS.items():
        P, T = T2._box(x0, x1, y0, y1, Z0, Z0 + h)
        feats.append(T2._feature(fid, "building", P, T, attrs, [["nl.3dbag", fid]], "building"))
    feats.sort(key=lambda f: f["feature_id"])
    blobs = [pf.feature_record_bytes(f) for f in feats]
    (d / "features.arrow").write_bytes(pf.features_arrow(blobs, T2.FRAME.to_record()))
    (d / "visual.glb").write_bytes(products_real.visual_glb(feats, T2.FRAME))
    (d / "collision.o3col").write_bytes(products_real.collision_o3col(feats, T2.FRAME))
    mat_of = {"road": "o3e.mat.asphalt", "footway": "o3e.mat.paving_block", "building": "o3e.mat.facade_generic",
              "water": "o3e.mat.water", "road_centerline": "o3e.mat.road_marking", "tree": "o3e.mat.bark"}
    (d / "materials.json").write_text(json.dumps({"assignments": [[f["feature_id"], mat_of[f["class"]], "r",
                                                                   "DEDUCED"] for f in feats],
                                                  "materials": T2.MATERIALS}))
    for f in ("instances.arrow", "assets.glb", "markings.json"):
        shutil.copy(d / "base" / f, d / f)
    shutil.rmtree(d / "base")
    return d


def run(rel_dir, style, layouts=None, walls_only=False, **kw):
    rel = Release(rel_dir)
    fac = FA.Facades(rel, rel.features()["features"], LV.TextureSets(None), None, None, style, log=lambda *a: None,
                     **kw)
    for vm in rel.visual_meshes():
        if vm["class"] == "building":
            T = vm["T"]
            if walls_only:                     # as with --ortho: the drape takes the roofs before the facades
                fn, _ = FA.M.face_normals(vm["P"], T)
                T = T[np.abs(fn[:, 2]) < FA.WALL_NZ]
            fac.take(vm, T)
    fac.generate(layouts)
    return fac


def front(fac, fid):
    """The street-facing (-y) wall of a box building."""
    return next(w for w in fac.layouts[fid]["walls"] if np.dot(w["plane"]["n"], (0.0, -1.0)) > 0.99)


def wins(w, kinds=("window",)):
    return [e for e in w["elements"] if e["type"] in kinds]


def rows(w):
    return sorted({round(e["v"][0], 2) for e in wins(w)})


STYLES = ("midatlantic_rowhouse", "temperate_brick")


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = Path(os.environ.get("O3E_TEST_TMP", tempfile.gettempdir()))
        base.mkdir(parents=True, exist_ok=True)
        cls.tmp = Path(tempfile.mkdtemp(prefix="gen1_", dir=base))
        cls.rel = make_release(cls.tmp / "rel")
        cls.old = {st: run(cls.rel, st) for st in STYLES}
        cls.new = {st: run(cls.rel, st, scale=True) for st in STYLES}

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)


class ScaleClass(Base):
    def test_classes(self):
        want = {"f-civic": "civic", "f-civic-nofl": "civic", "f-office": "commercial", "f-modern": "domestic",
                "f-row": "domestic", "f-flats": "domestic"}
        for st in STYLES:
            got = {f: self.new[st].report["buildings"][f]["scale"]["value"] for f in want}
            self.assertEqual(got, want, st)
            self.assertTrue(all(self.new[st].report["buildings"][f]["scale"]["source"].startswith("INFERRED")
                                for f in want))
            self.assertEqual(self.new[st].report["summary"]["by_scale"], {"civic": 2, "commercial": 1, "domestic": 3})

    def test_class_independent_of_roof_path(self):      # held-out defect: with --ortho take() saw no roofs
        fac = run(self.rel, STYLES[1], scale=True, walls_only=True)
        for fid in BUILDINGS:
            want = self.new[STYLES[1]].report["buildings"][fid]["scale"]
            self.assertEqual(fac.report["buildings"][fid]["scale"], want, fid)

    def test_default_off_has_no_trace(self):              # opt-in: no key, no record field without the flag
        for st in STYLES:
            fac = self.old[st]
            self.assertNotIn("by_scale", fac.report["summary"])
            for fid, rec in fac.layouts.items():
                self.assertNotIn("scale", rec)
                self.assertNotIn("profile", rec["floors"])
                self.assertNotIn("scale", fac.report["buildings"][fid])

    def test_domestic_layouts_identical(self):            # no new draw: domestic buildings are byte-identical
        for st in STYLES:
            for fid in ("f-row", "f-modern", "f-flats"):
                self.assertEqual(json.dumps(self.old[st].layouts[fid], sort_keys=True),
                                 json.dumps(self.new[st].layouts[fid], sort_keys=True), (st, fid))


class Profile(Base):
    def test_observed_count_taken_with_unequal_storeys(self):     # fail-first: 2 storeys over 13 m were refused
        for st in STYLES:
            fl = self.new[st].layouts["f-civic"]["floors"]
            self.assertEqual(fl["upper"], 1, st)
            self.assertEqual(len(fl["profile"]), 2)
            self.assertGreater(fl["profile"][0], fl["profile"][1] + 1.0)        # a tall ground storey
            self.assertAlmostEqual(fl["z0"] + sum(fl["profile"]) + FA.TOP_MARGIN, Z0 + 13.3, places=3)
            self.assertEqual(len(rows(front(self.new[st], "f-civic"))), 2, st)
            self.assertGreaterEqual(len(rows(front(self.old[st], "f-civic"))), 3, st)   # the old grid, refused count

    def test_fitted_profile_without_count(self):
        for st in STYLES:
            fl = self.new[st].layouts["f-civic-nofl"]["floors"]
            pr = fl["profile"]
            self.assertTrue(all(2.8 - 1e-9 <= h / w <= 7.5 + 1e-9
                                for h, w in zip(pr, FA.profile_weights("civic", len(pr)))))
            self.assertGreater(pr[0], pr[1])
            self.assertLess(len(pr), 1 + self.old[st].layouts["f-civic-nofl"]["floors"]["upper"] + 1)  # fewer rows

    def test_windows_follow_their_storey(self):
        for st in STYLES:
            fac = self.new[st]
            w = front(fac, "f-civic")
            fl = fac.layouts["f-civic"]["floors"]
            top_row = [e for e in wins(w) if e["v"][0] > fl["z0"] + fl["profile"][0]]
            self.assertTrue(top_row)
            for e in top_row:                              # win_h x its own storey, not the domestic 3 m one
                self.assertGreater(e["v"][1] - e["v"][0], 0.5 * fl["profile"][1])
            ground = [e for e in wins(w) if e["v"][0] < fl["z0"] + fl["profile"][0]]
            for e in ground:
                self.assertGreater(e["v"][1] - e["v"][0], 2.5)

    def test_inside_the_walls(self):                       # F3 holds on the new grid: every element under the top
        for st in STYLES:
            fac = self.new[st]
            n = 0
            for f, kind, u0, u1, v0, v1, w0, w1, o, r, nn in fac.elements:
                if f not in ("f-civic", "f-civic-nofl", "f-office") or kind in ("band", "cornice"):
                    continue
                h = BUILDINGS[f][0][4]
                self.assertLessEqual(v1, Z0 + h - FA.TOP_MARGIN + 1e-6, (st, f, kind))
                n += 1
            self.assertGreater(n, 30, st)


class Bays(Base):
    def test_wide_bays_on_large_walls(self):               # fail-first: 1.8-2.9 m domestic bays on a 40 m front
        for st in STYLES:
            for fid in ("f-civic", "f-civic-nofl"):
                w = front(self.new[st], fid)
                top = max(e["v"][0] for e in wins(w))
                cs = sorted(0.5 * (e["u"][0] + e["u"][1]) for e in wins(w) if abs(e["v"][0] - top) < 1e-6)
                pitch = float(np.median(np.diff(cs)))
                rec = self.new[st].layouts[fid]
                fl = rec["floors"]
                self.assertAlmostEqual(pitch, 40.0 / len(cs), places=3)
                self.assertGreater(pitch, 0.6 * fl["storey_m"], (st, fid))
                self.assertGreater(pitch, 3.0, (st, fid))
                self.assertEqual(len(cs) % 2, 1, (st, fid))                 # a centre axis
                old = front(self.old[st], fid)
                otop = max(e["v"][0] for e in wins(old))
                self.assertGreater(sum(abs(e["v"][0] - otop) < 1e-6 for e in wins(old)), len(cs))

    def test_symmetric_front(self):                         # openings mirrored about the wall centre
        for st in STYLES:
            w = front(self.new[st], "f-civic")
            um = 0.5 * (w["u"][0] + w["u"][1])
            for kinds in (("window",), ("door",)):
                cs = sorted(round(0.5 * (e["u"][0] + e["u"][1]) - um, 4) for e in wins(w, kinds))
                if kinds == ("door",) and not cs:
                    continue
                self.assertEqual(cs, sorted(round(-c, 4) for c in cs), (st, kinds))

    def test_supplied_record_rebuilds_and_bad_fields_refused(self):
        st = STYLES[0]
        fac = self.new[st]
        sup = run(self.rel, st, layouts=json.loads(json.dumps(fac.layouts)))
        self.assertEqual(sup.out.tris(), fac.out.tris())
        rec = fac.layouts["f-civic"]
        FA.check_layout(rec)
        for path, bad in ((("floors", "profile"), []), (("floors", "profile"), ["x"]), (("scale", "class"), "big"),
                          (("scale", "k"), "x")):
            r2 = json.loads(json.dumps(rec))
            r2[path[0]][path[1]] = bad
            with self.assertRaises(ValueError, msg=(path, bad)):
                FA.check_layout(r2)


class Units(unittest.TestCase):
    def test_fit_profile(self):
        pr, s, src = FA.fit_profile(13.3, "civic", 4.4, 2)
        self.assertEqual(src, "observed count")
        self.assertAlmostEqual(sum(pr), 13.0)
        self.assertAlmostEqual(pr[0], 1.25 * s)
        pr, s, src = FA.fit_profile(20.3, "civic", 4.4, None)
        self.assertEqual(src, "fitted to eave height")
        self.assertEqual(pr[-1], 0.8 * s)                   # an attic storey from 4 storeys
        self.assertIsNone(FA.fit_profile(2.0, "civic", 4.4))
        self.assertEqual(FA.fit_profile(13.3, "civic", 4.4, 30)[2], "fitted to eave height")   # count refused

    def test_odd_bays_and_doors(self):
        self.assertEqual(FA.odd_bays(46.0, 5.0), 9)
        self.assertEqual(FA.odd_bays(8.0, 5.0), 2)          # short wall: no forced axis
        self.assertEqual(FA.odd_bays(40.0, 5.0) % 2, 1)
        self.assertEqual(FA.sym_doors(9, 1), {4})
        self.assertEqual(FA.sym_doors(9, 2), {2, 6})
        self.assertEqual(FA.sym_doors(9, 3), {1, 4, 7})

    def test_storey_lines_old_expression(self):          # without a profile: exactly the old grid
        B = {"z0": 1.1, "g": 3.7, "s": 3.06}
        for k in range(1, 6):
            self.assertEqual(FA.storey_z(B, k), 1.1 + 3.7 + (k - 1) * 3.06)
        self.assertEqual(FA.storey_rows(B, 14.0)[-1][2], 1.1 + 3.7 + 3 * 3.06)
        P = dict(B, profile=[5.0, 4.0, 3.2], s=4.0)
        np.testing.assert_allclose([FA.storey_z(P, k) for k in range(5)], [1.1, 6.1, 10.1, 13.3, 17.3], atol=1e-9)
        self.assertEqual(FA.storey_of(P, 10.2), 2)
        self.assertTrue(FA.profile_fits(13.3 + 0.3, P))
        self.assertFalse(FA.profile_fits(13.3 + 1.5, P))


if __name__ == "__main__":
    unittest.main()
