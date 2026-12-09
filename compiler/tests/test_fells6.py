"""FELLS-6 tests: a wall whose own eave differs from the building eave gets its own storey grid (stepped masses,
deep rear wings, lidar-shaped roofs); walls of a building with one eave keep the building grid, unchanged
(compiler/adapters/beamng/DESIGN.md 15.8). Synthetic fixtures only.

Run: O3E_TEST_TMP=... nice -n 19 <venv python> -I -B -m unittest discover -s compiler/tests -t . -p test_fells6.py
"""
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

from beamng import facade as FA  # noqa: E402
from beamng import check as CK  # noqa: E402
from beamng import level as LV  # noqa: E402
from beamng import road as RL  # noqa: E402
from beamng import route as RT  # noqa: E402
from beamng.release import Release  # noqa: E402
from compiler import product_formats as pf  # noqa: E402
from compiler.real import products_real  # noqa: E402
from compiler.tests import test_demo2 as T2  # noqa: E402
from compiler.tests import test_demo10 as T10  # noqa: E402

Z0 = T10.Z0
HI, LO = 12.0, 6.0                 # main block and rear wing heights above Z0


def back_building(x0=10.0, x1=16.0, y0=12.0, ym=20.0, y1=40.0, hi=HI, lo=LO):
    """A narrow front block (hi) with a long, low rear wing (lo) behind it: the wing's walls are most of the wall
    length, so the building eave (length-weighted median wall top) is the wing's."""
    H, L = Z0 + hi, Z0 + lo
    return T10._polys([
        [(x0, y0, Z0), (x1, y0, Z0), (x1, y0, H), (x0, y0, H)],                       # front (-y), street
        [(x1, y1, Z0), (x0, y1, Z0), (x0, y1, L), (x1, y1, L)],                       # back (+y)
        [(x1, ym, L), (x0, ym, L), (x0, ym, H), (x1, ym, H)],                         # step wall over the wing (+y)
        [(x1, y0, Z0), (x1, ym, Z0), (x1, ym, H), (x1, y0, H)],                       # east, block (+x)
        [(x1, ym, Z0), (x1, y1, Z0), (x1, y1, L), (x1, ym, L)],                       # east, wing
        [(x0, ym, Z0), (x0, y0, Z0), (x0, y0, H), (x0, ym, H)],                       # west, block (-x)
        [(x0, y1, Z0), (x0, ym, Z0), (x0, ym, L), (x0, y1, L)],                       # west, wing
        [(x0, y0, H), (x1, y0, H), (x1, ym, H), (x0, ym, H)],                         # block roof
        [(x0, ym, L), (x1, ym, L), (x1, y1, L), (x0, y1, L)]])                        # wing roof


BUILDINGS = {
    "f-back": (back_building, [["roof_type", "multiple horizontal"]]),
    "f-gable": (lambda: T10.gable_house(x0=24.0, x1=34.0), [["roof_type", "slanted"]]),
    "f-box": (lambda: T2._box(40, 50, 12, 24, Z0, Z0 + 10.0), [["roof_type", "horizontal"]]),
}


def make_release(d: Path):
    d.mkdir(parents=True, exist_ok=True)
    T2.make_release(d / "base")
    feats = [f for f in pf.find_features(d / "base")[1]["features"] if f["class"] != "building"]
    for f in feats:
        f["positions_q"] = np.asarray(f["positions_q"], np.int64).reshape(-1, 3)
        f["triangles"] = np.asarray(f["triangles"], np.int64).reshape(-1, 3)
    for fid, (mk, attrs) in BUILDINGS.items():
        P, T = mk()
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


def run(rel_dir, style, layouts=None):
    rel = Release(rel_dir)
    fac = FA.Facades(rel, rel.features()["features"], LV.TextureSets(None), None, None, style, log=lambda *a: None)
    for vm in rel.visual_meshes():
        if vm["class"] == "building":
            fac.take(vm, vm["T"])
    fac.generate(layouts)
    return fac


def wall(fac, fid, n):
    """The layout wall of building fid whose outward normal is n (unit axis), the longest if several."""
    ws = [w for w in fac.layouts[fid]["walls"] if np.dot(w["plane"]["n"], n) > 0.99]
    return max(ws, key=lambda w: w["u"][1] - w["u"][0])


def rows(w, kinds=("window",)):
    return sorted({round(e["v"][0], 2) for e in w["elements"] if e["type"] in kinds})


STYLES = ("midatlantic_rowhouse", "temperate_brick")


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = Path(os.environ.get("O3E_TEST_TMP", tempfile.gettempdir()))
        base.mkdir(parents=True, exist_ok=True)
        cls.tmp = Path(tempfile.mkdtemp(prefix="fells6_", dir=base))
        cls.rel = make_release(cls.tmp / "rel")
        cls.fac = {st: run(cls.rel, st) for st in STYLES}

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)


class OwnEave(Base):
    def test_premise_building_eave_is_the_wing(self):                # the fixture shows the defect's premise
        for st in STYLES:
            fl = self.fac[st].layouts["f-back"]["floors"]
            top = fl["z0"] + fl["ground_m"] + fl["upper"] * fl["storey_m"]
            self.assertLess(top, Z0 + LO + 0.01, st)

    def test_front_storeys_fill_the_front(self):                     # fail-first: one grid fitted to the wing
        for st in STYLES:
            fac = self.fac[st]
            front = wall(fac, "f-back", (0.0, -1.0))
            first_up = min(v for v in rows(front) if v > Z0 + 2.5)      # lowest upper-storey window
            self.assertLess(first_up, Z0 + 5.5, st)                     # not above a 5.7 m fallback ground storey
            fl = front.get("floors")
            self.assertIsNotNone(fl, st)
            self.assertAlmostEqual(fl["eave"], Z0 + HI, places=3)
            self.assertLessEqual(fl["ground_m"], 4.7, st)            # no tall ground storey (drawn g + shop 0.4)
            self.assertGreaterEqual(fl["upper"], 2, st)
            r = Z0 + HI - (fac.layouts["f-back"]["floors"]["z0"] + fl["ground_m"] + fl["upper"] * fl["storey_m"])
            self.assertAlmostEqual(r, FA.TOP_MARGIN, delta=0.01)    # whole storeys under the front's own eave
            up = [v for v in rows(front) if v > fl["ground_m"] + fac.layouts["f-back"]["floors"]["z0"] - 0.5]
            self.assertGreaterEqual(len(up), fl["upper"], st)         # every upper storey has its window row
            self.assertEqual(fac.report["buildings"]["f-back"]["wall_grids"],
                             sum("floors" in w for w in fac.layouts["f-back"]["walls"]))

    def test_inside_the_walls(self):                                  # F3 on the stepped outline, every element
        for st in STYLES:
            fac = self.fac[st]
            n = 0
            for f, kind, u0, u1, v0, v1, w0, w1, o, r, nn in fac.elements:
                if f != "f-back" or kind in ("band", "cornice"):
                    continue
                for u in (u0, u1):
                    p = o + u * r                                    # on the wall line: the block reaches y 20
                    top = Z0 + (HI if p[1] <= 20.0 + 1e-6 else LO)
                    self.assertLessEqual(v1, top + 1e-6, (st, kind, p, v1))
                n += 1
            self.assertGreater(n, 10, st)

    def test_supplied_record_rebuilds(self):                          # DEMO-30: one schema, same output
        for st in STYLES:
            fac = self.fac[st]
            sup = run(self.rel, st, layouts=json.loads(json.dumps(fac.layouts)))
            self.assertEqual(sup.out.tris(), fac.out.tris(), st)
            self.assertEqual(sup.report["buildings"]["f-back"]["rejected"], 0)

    def test_bad_wall_floors_refused(self):
        rec = json.loads(json.dumps(self.fac[STYLES[0]].layouts["f-back"]))
        w = next(w for w in rec["walls"] if "floors" in w)
        for bad in ({"eave": "x"}, dict(w["floors"], eave=float("nan")), dict(w["floors"], extra=1), [1, 2]):
            r2 = json.loads(json.dumps(rec))
            next(x for x in r2["walls"] if "floors" in x)["floors"] = bad
            with self.assertRaises(ValueError):
                FA.check_layout(r2)


class OneEaveUnchanged(Base):
    def test_box_and_gable_eave_walls_keep_the_building_grid(self):
        for st in STYLES:
            fac = self.fac[st]
            self.assertFalse(any("floors" in w for w in fac.layouts["f-box"]["walls"]), st)
            self.assertNotIn("wall_grids", fac.report["buildings"]["f-box"])
            for n in ((0.0, -1.0), (0.0, 1.0)):                       # the gable house's eave walls
                self.assertNotIn("floors", wall(fac, "f-gable", n), (st, n))

    def test_identical_to_one_grid_where_one_eave(self):              # the default path, record for record
        for st in STYLES:
            with mock.patch.object(FA.Facades, "_wall_plan", lambda self, seg, B: B):
                one = run(self.rel, st)
            fac = self.fac[st]
            self.assertEqual(json.dumps(one.layouts["f-box"], sort_keys=True),
                             json.dumps(fac.layouts["f-box"], sort_keys=True), st)
            self.assertNotEqual(json.dumps(one.layouts["f-back"], sort_keys=True),
                                json.dumps(fac.layouts["f-back"], sort_keys=True), st)

    def test_grid_fits(self):
        self.assertTrue(FA.grid_fits(10.0 + 3.5 + 2 * 3.0 + 0.3, 10.0, 3.5, 3.0))     # exact whole storeys
        self.assertTrue(FA.grid_fits(10.0 + 3.5 + 0.7, 10.0, 3.5, 3.0))               # within the slack
        self.assertFalse(FA.grid_fits(10.0 + 3.5 + 1.5, 10.0, 3.5, 3.0))              # a blank band of 1.5 m
        self.assertFalse(FA.grid_fits(10.0 + 3.0, 10.0, 3.5, 3.0))                    # below the ground storey
        self.assertEqual(FA.eave_of([]), None)


class ReleasedCurbWalls(unittest.TestCase):
    """A release with curb walls (KERB-1, class `kerb`) gets no second, coplanar road-look face on top of them."""

    @classmethod
    def setUpClass(cls):
        base = Path(os.environ.get("O3E_TEST_TMP", tempfile.gettempdir()))
        base.mkdir(parents=True, exist_ok=True)
        cls.tmp = Path(tempfile.mkdtemp(prefix="fells6k_", dir=base))
        (cls.tmp / "route.json").write_text(json.dumps(T2.ROUTE))
        cls.tex = T2.make_textures(cls.tmp / "tex")
        cls.rel = T2.make_release(cls.tmp / "rel")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def _rl(self):
        r = Release(self.rel)
        rt = RT.resolve(RT.load_spec(self.tmp / "route.json"), RT.centerlines(r.features()["features"], r.frame))
        rl = RL.RoadLook(r, LV.TextureSets(self.tex), rt["lane"], r.instance_feature_ids(), "auto", False,
                         log=lambda *a: None)
        V, T, _, _ = r.collision_soup()
        return rl, CK.Ground(V[T])

    def test_face_only_where_the_release_has_no_wall(self):
        rl, g = self._rl()
        self.assertIsNone(rl.kerb_cells)                                # no class kerb: the old path
        parts = rl.strips(g)
        st = rl.report["strips"]
        self.assertGreater(st["face_m"], 100.0)                         # the fixture's step gets a drawn face
        self.assertNotIn("face_released_kerb_m", st)
        name = next(k for k in parts if k.startswith("o3e_v_road_edge_"))
        P, T = parts[name][0], parts[name][1]
        C = P[T]
        n = np.cross(C[:, 1] - C[:, 0], C[:, 2] - C[:, 0])
        walls = C[np.abs(n[:, 2]) < 0.1 * np.linalg.norm(n, axis=1)]   # the drawn face = where a released wall is
        rl2, g2 = self._rl()
        rl2.kerb_cells = RL._wall_cells(walls)
        rl2.strips(g2)
        st2 = rl2.report["strips"]
        self.assertLess(st2.get("face_m", 0.0), 0.05 * st["face_m"])
        self.assertAlmostEqual(st2["face_released_kerb_m"], st["face_m"], delta=0.1 * st["face_m"])
        self.assertEqual(st2["kerb_m"], st["kerb_m"])                   # the kerb top band is still drawn

    def test_cells(self):
        C = np.array([[(0.0, 0.0, 0.0), (2.0, 0.0, 0.0), (2.0, 0.0, 0.15)]])
        cells = RL._wall_cells(C)
        self.assertTrue(RL._near_cells(cells, [(1.0, 0.05), (1.9, -0.05)]).all())
        self.assertFalse(RL._near_cells(cells, [(1.0, 0.5), (3.0, 0.0)]).any())


if __name__ == "__main__":
    unittest.main()
