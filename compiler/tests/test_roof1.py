"""ROOF-1 tests: roof-owned elements (opt-in `--roof-elements`, compiler/adapters/beamng/DESIGN_ROOF1.md).
Synthetic fixtures only (boxes and a generated point cloud; no place data).

Run: O3E_TEST_TMP=... nice -n 19 <venv python> -I -B -m unittest discover -s compiler/tests -t . -p test_roof1.py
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

from beamng import build as B  # noqa: E402
from beamng import lidar_shapes as LS  # noqa: E402
from beamng import roof_elements as RE  # noqa: E402
from beamng.release import Release  # noqa: E402
from compiler import product_formats as pf  # noqa: E402
from compiler.real import products_real  # noqa: E402
from compiler.tests import test_demo2 as T2  # noqa: E402
from compiler.tests import test_demo10 as T10  # noqa: E402

Z0 = T10.Z0
BUILDINGS = {     # fid: (box x0, x1, y0, y1, height above Z0), release attributes
    "f-row-a": ((10, 16, 12, 24, 10.0), [["construction_year", 1890]]),     # rowhouse pair sharing x = 16
    "f-row-b": ((16, 22, 12, 24, 10.0), [["construction_year", 1890]]),
    "f-shop": ((-60, -20, 12, 42, 12.0), [["construction_year", 1990], ["usage", "commercial"]]),
    "f-civic": ((60, 100, 12, 42, 13.3), [["construction_year", 1920], ["floors", 2]]),
}
CHIMNEY = (13.0, 18.0, 0.8, 1.5)          # on f-row-a: centre x, y, side, rise
PLANT = (-40.0, 27.0, 4.0, 3.0, 2.0)      # on f-shop: centre x, y, size x, size y, rise
TREE = (80.0, 27.0, 1.0, 3.0)             # on f-civic: centre, radius, rise (multi-return)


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


def make_cloud(skip=(), step=0.32):
    """Roof returns on a regular grid (about 9.8 / m2), class 6; a chimney, a plant box, a parapet band on f-shop and
    a multi-return tree crown. `skip`: buildings without returns (unobservable)."""
    xyz, nr = [], []
    for fid, ((x0, x1, y0, y1, h), _) in sorted(BUILDINGS.items()):
        if fid in skip:
            continue
        gx, gy = np.meshgrid(np.arange(x0 + step / 2, x1, step), np.arange(y0 + step / 2, y1, step), indexing="ij")
        x, y = gx.ravel(), gy.ravel()
        z = np.full(len(x), Z0 + h)
        n = np.ones(len(x), np.uint8)
        if fid == "f-row-a":
            cx, cy, s, r = CHIMNEY
            z[(np.abs(x - cx) <= s / 2) & (np.abs(y - cy) <= s / 2)] += r
        if fid == "f-shop":
            cx, cy, sx, sy, r = PLANT
            z[(np.abs(x - cx) <= sx / 2) & (np.abs(y - cy) <= sy / 2)] += r
            edge = np.minimum.reduce([x - x0, x1 - x, y - y0, y1 - y])
            z[edge <= 0.5] += 1.0
        if fid == "f-civic":
            cx, cy, rad, r = TREE
            m = np.hypot(x - cx, y - cy) <= rad
            z[m] += r
            n[m] = 2
        xyz.append(np.stack([x, y, z], axis=1))
        nr.append(n)
    xyz = np.concatenate(xyz)
    c = LS.Cloud(xyz, np.full(len(xyz), 6, np.uint8))
    c.extra = {"nr": np.concatenate(nr), "rn": np.concatenate(nr)}
    return c


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = Path(os.environ.get("O3E_TEST_TMP", tempfile.gettempdir()))
        base.mkdir(parents=True, exist_ok=True)
        cls.tmp = Path(tempfile.mkdtemp(prefix="roof1_", dir=base))
        (cls.tmp / "route.json").write_text(json.dumps(T2.ROUTE))
        cls.tex = T2.make_textures(cls.tmp / "tex")
        cls.reld = make_release(cls.tmp / "rel")
        cls.rel = Release(cls.reld)
        cls.doc = RE.measure(cls.rel, make_cloud(), log=lambda *a: None)
        cls.obs = cls.tmp / "obs.json"
        cls.obs.write_text(json.dumps(cls.doc, sort_keys=True))
        cls.doc_skip = RE.measure(cls.rel, make_cloud(skip=("f-row-b",)), log=lambda *a: None)
        cls.obs_skip = cls.tmp / "obs_skip.json"
        cls.obs_skip.write_text(json.dumps(cls.doc_skip, sort_keys=True))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    @classmethod
    def _build(cls, name, **kw):
        return B.build(cls.reld, cls.tmp / f"out_{name}", cls.tmp / "route.json", cls.tex, log=lambda *a: None,
                       write_zip=False, **kw)

    def _files(self, name):
        root = self.tmp / f"out_{name}"
        return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


class Measure(Base):
    def test_chimney_and_plant_box_found_where_they_are(self):
        a = self.doc["buildings"]["f-row-a"]["objects"]
        self.assertEqual([o["kind"] for o in a], ["chimney"])
        self.assertLess(np.hypot(a[0]["c"][0] - CHIMNEY[0], a[0]["c"][1] - CHIMNEY[1]), 0.2)
        self.assertAlmostEqual(a[0]["rise"], CHIMNEY[3], delta=0.05)
        self.assertTrue(0.6 <= a[0]["size"][0] <= 1.2, a[0]["size"])
        s = self.doc["buildings"]["f-shop"]["objects"]
        self.assertEqual([o["kind"] for o in s], ["plant_box"])
        self.assertLess(np.hypot(s[0]["c"][0] - PLANT[0], s[0]["c"][1] - PLANT[1]), 0.3)
        self.assertAlmostEqual(sorted(s[0]["size"])[1], 4.0, delta=0.5)

    def test_tree_like_cluster_refused(self):
        c = self.doc["buildings"]["f-civic"]
        self.assertEqual(c["objects"], [])
        self.assertEqual([r["why"] for r in c["refused"]], ["multi-return (tree or wire)"])

    def test_parapets_on_exterior_edges_only(self):
        self.assertEqual(len(self.doc["buildings"]["f-shop"]["parapets"]), 4)
        for p in self.doc["buildings"]["f-shop"]["parapets"]:
            self.assertAlmostEqual(p["rise"], 1.0, delta=0.05)
        for fid in ("f-row-a", "f-row-b", "f-civic"):
            self.assertEqual(self.doc["buildings"][fid]["parapets"], [], fid)

    def test_unobservable_marked(self):
        self.assertFalse(self.doc_skip["buildings"]["f-row-b"]["observable"])
        self.assertTrue(all(r["observable"] for r in self.doc["buildings"].values()))

    def test_classify_bounds(self):
        self.assertEqual(RE.classify(0.6, 0.8, 1.2, 0.0), "chimney")
        self.assertEqual(RE.classify(4.0, 2.4, 1.5, 35.0), "dormer")
        self.assertEqual(RE.classify(12.0, 4.0, 2.0, 0.0), "plant_box")
        self.assertIsNone(RE.classify(200.0, 20.0, 6.0, 0.0))          # massing: lidar_shapes' business


class Build(Base):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.off = cls._build("off")
        cls.on = cls._build("on", roof_elements=str(cls.obs))
        cls.prior = cls._build("prior", roof_elements="prior")
        cls.skip = cls._build("skip", roof_elements=str(cls.obs_skip))

    def kinds(self, rep, fid=None):
        return sorted((e["kind"], e["label"].split(" ")[0]) for e in rep["roof_elements"]["list"]
                      if fid is None or e["feature_id"] == fid)

    def test_off_has_no_trace(self):
        self.assertNotIn("roof_elements", self.off)
        self.assertFalse(any("o3e_v_roof_" in k for k in self.off["materials"]))

    def test_observed_elements_built(self):
        self.assertEqual(self.kinds(self.on, "f-row-a"), [("chimney", "OBSERVED")])
        self.assertEqual(self.kinds(self.on, "f-row-b"), [])                      # observed absence: no prior
        self.assertEqual(self.kinds(self.on, "f-shop"), [("parapet", "OBSERVED")] * 4 + [("plant_box", "OBSERVED")])
        top = [e["z_top"] for e in self.on["roof_elements"]["list"] if e["kind"] == "chimney"][0]
        self.assertAlmostEqual(top, Z0 + 10.0 + CHIMNEY[3], delta=0.08)

    def test_priors_only_where_unobservable(self):
        self.assertEqual(self.kinds(self.skip, "f-row-b"), [("chimney", "INFERRED")])
        self.assertEqual(self.kinds(self.skip, "f-row-a"), [("chimney", "OBSERVED")])
        self.assertIn(("chimney", "INFERRED"), self.kinds(self.prior, "f-row-a"))
        self.assertIn(("plant_box", "INFERRED"), self.kinds(self.prior, "f-shop"))
        self.assertIn(("parapet", "INFERRED"), self.kinds(self.prior, "f-civic"))

    def test_collision_unchanged_and_lane_clear(self):
        for rep in (self.on, self.prior):
            self.assertEqual(rep["tiles"]["collision_tris"], self.off["tiles"]["collision_tris"])
            self.assertTrue(rep["check"]["route"]["obstruction"]["pass"])
            self.assertGreater(rep["tiles"]["visual_tris"], self.off["tiles"]["visual_tris"])
        a, b = self._files("off"), self._files("on")
        coll = lambda fs: sorted(k for k in fs if k.endswith(".dae"))              # noqa: E731
        self.assertEqual(coll(a), coll(b))

    def test_elements_inside_own_roof(self):
        """R4 on every vertex: inside the building's box; R2: bases below the drawn roof (never floating)."""
        rel = Release(self.reld)
        re_ = RE.RoofElements(rel, str(self.obs), rel.features()["features"], log=lambda *a: None)
        re_.build()
        boxes = {f: v[0] for f, v in BUILDINGS.items()}
        k = 0
        for m in sorted(re_.parts):
            for P, T in re_.parts[m]:
                k += 1
                inside = [f for f, (x0, x1, y0, y1, h) in boxes.items()
                          if P[:, 0].min() >= x0 and P[:, 0].max() <= x1 and P[:, 1].min() >= y0 and P[:, 1].max() <= y1]
                self.assertEqual(len(inside), 1, P[:, :2].round(2).tolist())
                h = boxes[inside[0]][4]
                self.assertLess(P[:, 2].min(), Z0 + h)
        self.assertEqual(k, len(re_.elements))

    def test_outside_footprint_refused(self):
        rel = Release(self.reld)
        re_ = RE.RoofElements(rel, None, rel.features()["features"], log=lambda *a: None)
        re_.info = {f: RE.building_info(f, re_.blds[f], None, None) for f in re_.keys}
        b = re_.blds["f-row-a"]
        oth = RE._others(re_.fps, "f-row-a", re_.tree, re_.keys)
        ok = re_._box_elem("f-row-a", b, oth, "chimney", "o3e_v_roof_brick", np.array([15.9, 18.0]),
                           np.array([1.0, 0.0]), (1.0, 0.6), Z0 + 12.0, "test")
        self.assertFalse(ok)
        self.assertEqual(re_.refused, {"chimney: outside its own roof": 1})

    def test_prior_chimney_without_party_wall(self):
        """A detached domestic roof: the prior stack goes to the pole of inaccessibility (inside the roof)."""
        rel = Release(self.reld)
        re_ = RE.RoofElements(rel, None, rel.features()["features"], log=lambda *a: None)
        re_.info = {f: RE.building_info(f, re_.blds[f], None, None) for f in re_.keys}
        re_._priors("f-row-a", re_.blds["f-row-a"], None)
        self.assertEqual([e["kind"] for e in re_.elements], ["chimney"])
        c = re_.elements[0]["c"]                  # a 6 x 12 m box: the pole lies on its medial axis x = 13
        self.assertAlmostEqual(c[0], 13.0, delta=0.15)
        self.assertTrue(15.0 - 0.15 <= c[1] <= 21.0 + 0.15, c)

    def test_stale_observations_refused(self):
        bad = json.loads(self.obs.read_text())
        bad["buildings"]["f-row-a"]["roof_sha256"] = "0" * 64
        p = self.tmp / "stale.json"
        p.write_text(json.dumps(bad))
        with self.assertRaises(RE.RoofError):
            self._build("stale", roof_elements=str(p))
        bad = json.loads(self.obs.read_text())
        bad["shapes"] = {"file": "x.json", "sha256": "1" * 64}
        p.write_text(json.dumps(bad))
        with self.assertRaises(RE.RoofError):
            self._build("stale2", roof_elements=str(p))
        bad = json.loads(self.obs.read_text())
        bad["frame"] = "sha256:" + "2" * 64
        p.write_text(json.dumps(bad))
        with self.assertRaises(RE.RoofError):
            self._build("stale3", roof_elements=str(p))

    def test_deterministic(self):
        self._build("on2", roof_elements=str(self.obs))
        a, b = self._files("on"), self._files("on2")
        self.assertEqual(sorted(a), sorted(b))
        diff = [k for k in a if a[k] != b[k]]
        self.assertEqual(diff, [])

    def test_mesh_budget(self):
        rep = self.prior["roof_elements"]
        self.assertLessEqual(rep["triangles"] / rep["buildings"], 60)
        self.assertLessEqual(len({m for m in self.prior["materials"] if m.startswith("o3e_v_roof_")}), 5)


class Pediment(Base):
    def test_front_from_layout_and_prism(self):
        rel = Release(self.reld)
        lay = {"f-civic": {"walls": [{"plane": {"n": [0.0, -1.0], "d": -12.0}, "u": [-100.0, -60.0],
                                      "elements": [{"type": "door"}]},
                                     {"plane": {"n": [1.0, 0.0], "d": 100.0}, "u": [12.0, 42.0], "elements": []}],
                           "scale": {"class": "civic", "k": 0.8}, "wall_material": "brick_brown"}}
        re_ = RE.RoofElements(rel, None, rel.features()["features"], layouts=lay, log=lambda *a: None)
        rep = re_.build()
        ped = [e for e in rep["list"] if e["kind"] == "pediment"]
        self.assertEqual(len(ped), 1)
        self.assertAlmostEqual(ped[0]["c"][0], 80.0, delta=0.01)
        self.assertAlmostEqual(ped[0]["c"][1], 12.0, delta=0.05)
        w = 40.0 / 3
        self.assertAlmostEqual(ped[0]["z_top"], Z0 + 13.3 + np.tan(np.radians(15)) * w / 2, delta=0.01)
        P, T = next(pt for pt in re_.parts["o3e_v_roof_stone"] if len(pt[1]) == 6)      # the prism
        self.assertTrue(P[:, 1].min() >= 12.0 and P[:, 1].max() <= 12.6)       # inside the front, 0.5 m deep
        fn = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
        front = np.abs(fn[:, 2]) < 1e-9
        self.assertTrue(np.any(fn[front, 1] < 0))                                 # the front face looks out (-y)

    def test_pediment_set_back_from_a_projecting_front_line(self):
        """Front line 0.6 m outside the wall (a pavilion's face): the pediment sits on the first face inside."""
        rel = Release(self.reld)
        lay = {"f-civic": {"walls": [{"plane": {"n": [0.0, -1.0], "d": -11.4}, "u": [-100.0, -60.0],
                                      "elements": [{"type": "door"}]}],
                           "scale": {"class": "civic", "k": 0.8}, "wall_material": "brick_brown"}}
        re_ = RE.RoofElements(rel, None, rel.features()["features"], layouts=lay, log=lambda *a: None)
        rep = re_.build()
        P, T = next(pt for pt in re_.parts["o3e_v_roof_stone"] if len(pt[1]) == 6)
        self.assertTrue(12.0 <= P[:, 1].min() <= 12.15, P[:, 1].min())
        self.assertNotIn("pediment: outside its own roof", rep["refused"])

    def test_no_pediment_for_domestic(self):
        rel = Release(self.reld)
        re_ = RE.RoofElements(rel, None, rel.features()["features"], log=lambda *a: None)
        rep = re_.build()
        self.assertFalse(any(e["kind"] == "pediment" for e in rep["list"]))


if __name__ == "__main__":
    unittest.main()
