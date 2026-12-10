"""TREE-1 tests (DESIGN_TREE1.md): opt-in `--tree-policy admit-credible` keeps only credible released trees (street
zone + OSM-confirmed; no lidar-only rule met its held-out bar), refuses trunks in/near buildings, on the carriageway
or near the driven lane, and draws kept trees as PROCEDURAL low-poly crowns. Synthetic fixtures only.

Run: O3E_TEST_TMP=... nice -n 19 <venv python> -I -B -m unittest discover -s compiler/tests -t . -p test_tree1.py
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
from beamng import tree_policy as TP  # noqa: E402
from beamng.release import Release  # noqa: E402
from compiler import product_formats as pf  # noqa: E402
from compiler.real import products_real  # noqa: E402
from compiler.tests import test_demo2 as T2  # noqa: E402
from compiler.tests import test_fells1 as F1  # noqa: E402

FRAME = F1.FRAME
Z0 = 1.12
# id -> (x, y, OSM-confirmed). Road y -5..5 (one-way centre line y = 0), footways 5..9 / -9..-5, building x 10..30,
# y 12..30.
TREES = {
    "f-tree-good": (50.0, 7.0, True),        # footway, OSM-confirmed: admitted
    "f-tree-good2": (-40.0, -7.0, True),     # footway, OSM-confirmed: admitted
    "f-tree-inbld": (20.0, 13.0, True),      # INVALID: inside the building (street zone)
    "f-tree-road": (-60.0, 2.0, True),       # INVALID: on the carriageway
    "f-tree-below": (80.0, 7.0, False),      # INVALID: below the admitted class (lidar only)
    "f-tree-yard": (-100.0, 40.0, True),     # INVALID: outside the street zone (40 m from the centre line)
}


def make_release(d: Path):
    d.mkdir(parents=True, exist_ok=True)
    feats, rows = [], []
    P, T = T2._grid(-150, 150, -5, 5, 1.0)
    feats.append(F1._feature("f-road-1", "road", P, T, [], [["org.osm.overpass", "way/1"]], "asphalt"))
    for k, (y0, y1) in enumerate(((5, 9), (-9, -5))):
        P2, T3 = T2._grid(-150, 150, y0, y1, Z0)
        feats.append(F1._feature(f"f-foot-{k}", "footway", P2, T3, [], [["org.osm.overpass", f"way/9{k}"]],
                                 "pavement"))
    PB, TB = T2._box(10, 30, 12, 30, Z0, 15.0)
    feats.append(F1._feature("f-bld-1", "building", PB, TB, [], [["org.osm.overpass", "way/50"]], "building"))
    for k, (x0, x1) in enumerate(((-150, -F1.GAP / 2), (F1.GAP / 2, 150))):
        PL = np.array([(x, 0.0, 1.0) for x in np.linspace(x0, x1, 7)])
        attrs = sorted([["osm_highway", "residential"], ["osm_name", "Test Street"], ["part", 0],
                        ["osm_oneway", "yes"]])
        feats.append(F1._feature(f"f-cl-{k}", "road_centerline", PL, np.zeros((0, 3), np.int64), attrs,
                                 [["org.osm.overpass", f"way/{k + 1}#cl"]], "centerline"))
    PT, TT = T2._box(-0.15, 0.15, -0.15, 0.15, 0.0, 3.0)
    for i, (fid, (x, y, _)) in enumerate(sorted(TREES.items())):
        attrs = sorted([["height_mm", 9000], ["crown_diameter_mm", 6000], ["relocated_mm", 0]])
        feats.append(F1._feature(fid, "tree", PT + [x, y, Z0], TT, attrs,
                                 [["us.usgs.3dep.canopy", f"tree:r1c{i}"]], "bark"))
        rows.append({"feature_id": fid, "class": "tree", "asset_id": T2.ASSET,
                     "anchor_q": [int(v) for v in FRAME.local_to_ecef_q(np.array([[x, y, Z0]]))[0]],
                     "yaw_mdeg": 90000, "scale_ppm": [1000000, 1000000, 3000000], "height_mm": 9000,
                     "crown_diameter_mm": 6000, "seed": 1, "kind": "INFERRED", "visual": "VISUAL-ONLY",
                     "collision": "feature-proxy"})
    feats.sort(key=lambda f: f["feature_id"])
    blobs = [pf.feature_record_bytes(f) for f in feats]
    (d / "features.arrow").write_bytes(pf.features_arrow(blobs, FRAME.to_record()))
    (d / "visual.glb").write_bytes(products_real.visual_glb(feats, FRAME))
    (d / "collision.o3col").write_bytes(products_real.collision_o3col(feats, FRAME))
    mat_of = {"road": "o3e.mat.asphalt", "footway": "o3e.mat.paving_block", "building": "o3e.mat.facade_generic",
              "road_centerline": "o3e.mat.road_marking", "tree": "o3e.mat.bark"}
    (d / "materials.json").write_text(json.dumps({"assignments": [[f["feature_id"], mat_of[f["class"]], "r", "DEDUCED"]
                                                                  for f in feats], "materials": T2.MATERIALS}))
    (d / "instances.arrow").write_bytes(pf.instances_arrow(rows, FRAME.to_record(),
                                                           [{"asset_id": T2.ASSET, "kind": "tree", "name": "t"}]))
    PA, TA = T2._box(-1, 1, -0.2, 0.2, 0, 3)
    (d / "assets.glb").write_bytes(T2._glb([(T2.ASSET, [(PA, TA, 0)])], [{"name": "o3e.mat.bark"}]))
    return d


class Tree1(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = Path(os.environ.get("O3E_TEST_TMP", tempfile.gettempdir()))
        base.mkdir(parents=True, exist_ok=True)
        cls.tmp = Path(tempfile.mkdtemp(prefix="tree1_", dir=base))
        cls.rel = make_release(cls.tmp / "rel")
        cls.ev = cls.tmp / "ev.json"
        cls.ev.write_text(json.dumps({"kind": "o3e-tree-evidence@1", "frame": Release(cls.rel).frame_digest,
                                      "rule": "test", "unconfirmed": [],
                                      "confirmed": {f: {"osm": "node/1", "distance_m": 1.0}
                                                    for f, (_, _, o) in TREES.items() if o}}))
        cls.route = cls.tmp / "route.json"
        cls.route.write_text(json.dumps(F1.ROUTE))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def _build(self, name, **kw):
        return B.build(self.rel, self.tmp / name, self.route, None, log=lambda *a: None, write_zip=False,
                       level="o3e_test_place", **kw)

    def test_admission_and_invalid_fixtures(self):
        rel = Release(self.rel)
        out = TP.dropped_trees(rel, "admit-credible", self.ev)
        self.assertEqual(out["admitted"], {"f-tree-good": "osm", "f-tree-good2": "osm"})
        self.assertEqual(out["ids"], set(TREES) - {"f-tree-good", "f-tree-good2"})
        by = out["report"]["by_class"]
        self.assertEqual(by.get("refused_building"), 1)          # candidate inside a building
        self.assertEqual(by.get("refused_carriageway"), 1)       # candidate on the carriageway
        self.assertEqual(by.get("below"), 2)                     # lidar-only, and outside the street zone
        f = out["features"]
        self.assertTrue(f["f-tree-road"]["on_road"])
        self.assertLessEqual(f["f-tree-inbld"]["d_bldg"], TP.BUILDING_CLEAR_M)
        self.assertGreater(f["f-tree-yard"]["d_cl"], TP.STREET_ZONE_M)

    def test_lane_refusal_and_rule_below(self):
        t = dict(x=0, y=0, h=9, cd=6, reloc=0, d_bldg=5, d_cl=3, on_road=False, row=0, osm=True)
        self.assertEqual(TP.refusal(t, 1.5, 1.1), "lane")        # trunk 1.5 m from the driven lane path
        self.assertIsNone(TP.refusal(t, 5.0, 1.1))
        self.assertEqual(TP.classify(dict(t, osm=False)), "below")          # RULE None: lidar alone never admits
        rule = {"h_min": 10.0}
        self.assertEqual(TP.classify(dict(t, osm=False), rule), "below")    # below a (hypothetical) rule
        self.assertEqual(TP.classify(dict(t, osm=False, h=11.0), rule), "rule")
        self.assertEqual(TP.classify(dict(t, reloc=4.0)), "below")         # relocated too far

    def test_rule_is_branch_b(self):
        self.assertIsNone(TP.RULE)            # DESIGN_TREE1.md 5: no lidar-only rule met its development bar

    def test_without_evidence_admits_nothing(self):
        out = TP.dropped_trees(Release(self.rel), "admit-credible")
        self.assertEqual(out["admitted"], {})
        self.assertEqual(out["ids"], set(TREES))

    def test_flags_refused(self):
        with self.assertRaises(ValueError):
            self._build("bad1", tree_policy="admit-credible", drop_trees="all")
        with self.assertRaises(ValueError):
            self._build("bad2", tree_policy="everything")

    def test_mesh_cap_and_ground(self):
        a = np.array([3.0, 4.0, 1.12])
        for h, cd in ((3.0, 1.0), (9.0, 6.0), (25.0, 20.0)):
            ci, trunk, crown = TP.tree_mesh("f-x", a, h, cd)
            self.assertLessEqual(len(trunk[1]) + len(crown[1]), TP.TRI_CAP)
            self.assertAlmostEqual(trunk[0][:, 2].min(), a[2] - 0.3, places=6)   # sunk into the anchor ground
            self.assertLessEqual(crown[0][:, 2].max(), a[2] + max(h, 3.0) + 1e-6)
            self.assertIn(ci, range(len(TP.CROWN_COLOURS)))
        m1 = TP.tree_mesh("f-x", a, 9, 6)
        m2 = TP.tree_mesh("f-x", a, 9, 6)
        self.assertTrue(np.array_equal(m1[2][0], m2[2][0]))

    def test_build_keeps_admitted_visual_and_collision_only(self):
        drop = self._build("out_drop", drop_trees="all")
        rep = self._build("out_pol", tree_policy="admit-credible", tree_evidence=str(self.ev))
        rt = rep["released_trees"]
        self.assertEqual((rt["kept"], rt["left_out"], rt["released"]), (2, 4, 6))
        per_tree = drop["collision_excluded"]["dropped_tree_tris"] // len(TREES)
        self.assertEqual(drop["tiles"]["collision_tris"] + 2 * per_tree, rep["tiles"]["collision_tris"])
        look = rep["tree_policy_look"]
        self.assertEqual(look["trees"], 2)
        self.assertLessEqual(look["max_tris"], TP.TRI_CAP)
        self.assertEqual(rep["tiles"]["visual_tris"] - drop["tiles"]["visual_tris"], look["tris"])
        self.assertTrue(rep["check"]["route"]["pass"])
        self.assertIn("obstruction", rep["check"]["route"])
        self.assertIn("TREE-1", (self.tmp / "out_pol/README.md").read_text())
        self.assertTrue({"procedural.tree1_crown"} & {m["o3e_id"] for m in rep["materials"].values()})
        again = self._build("out_pol2", tree_policy="admit-credible", tree_evidence=str(self.ev))
        self.assertEqual(F1._files(self.tmp / "out_pol"), F1._files(self.tmp / "out_pol2"))
        self.assertEqual(rep["tiles"], again["tiles"])

    def test_default_build_has_no_policy_output(self):
        rep = self._build("out_plain")
        self.assertNotIn("tree_policy_look", rep)
        self.assertNotIn("TREE-1", (self.tmp / "out_plain/README.md").read_text())


if __name__ == "__main__":
    unittest.main()
