"""FURN-1 tests: OSM street furniture, opt-in `--osm-furniture` (compiler/adapters/beamng/DESIGN_FURN1.md).
Synthetic fixtures only (the DEMO-2 street release and a fake Overpass file); the georeference is replaced by a fixed
shift (the real one is furniture.georef, the release's own coordinate record).

Run: O3E_TEST_TMP=... nice -n 19 <venv python> -I -B -m unittest discover -s compiler/tests -t . -p test_furn1.py
"""
import hashlib
import json
import os
import shutil
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "compiler" / "adapters")]

from beamng import build as B  # noqa: E402
from beamng import furniture as FU  # noqa: E402
from beamng import osm_furniture as OF  # noqa: E402
from compiler.tests import test_demo2 as T2  # noqa: E402
from compiler.tests import test_demo13 as T13  # noqa: E402

# synthetic street (test_demo2): road y -5..5 at z 1.0 (asphalt carriageway), footways 5..9 / -9..-5 at z 1.12,
# building x 10..30 y 12..30, nothing else; the route lane runs at y = -1.6 towards +x; tile seam at x = 0.
_n = T13._node
NODES = [
    _n(101, 40.0, 7.0, highway="street_lamp", lamp_mount="straight_mast"),
    _n(102, 0.05, -7.0, highway="street_lamp"),                                  # untagged mount; on a tile seam
    _n(103, 70.0, 7.0, highway="street_lamp", lamp_mount="wall"),                # not drawn
    _n(104, 80.0, 7.5, amenity="bench", backrest="no"),
    _n(105, 20.0, 20.0, amenity="waste_basket"),                                 # INVALID: inside the building
    _n(106, 30.0, 7.0, amenity="waste_basket"),
    _n(107, 90.0, 7.0, amenity="bicycle_parking", bicycle_parking="stands", capacity="4"),
    _n(108, 95.0, 7.0, amenity="bicycle_parking", bicycle_parking="wall_loops"),  # not drawn
    _n(109, 100.0, 3.0, barrier="bollard"),                                      # INVALID: on the carriageway
    _n(110, 100.0, 4.0, barrier="bollard", motor_vehicle="no"),                  # closes the road: allowed
    _n(111, 110.0, 7.0, amenity="post_box"),
    _n(112, 115.0, -7.0, emergency="fire_hydrant", **{"fire_hydrant:type": "pillar"}),
    _n(113, 116.0, -7.0, emergency="fire_hydrant", **{"fire_hydrant:type": "underground"}),   # not drawn
    _n(114, 120.0, 7.5, man_made="planter", material="wood"),
    _n(115, 125.0, -7.5, leisure="picnic_table", material="stone"),
    _n(116, 130.0, 3.0, amenity="waste_basket"),                                 # INVALID: on the carriageway
    _n(117, 0.0, 80.0, amenity="bench"),                                         # outside the 60 m corridor
    _n(118, 30.3, 7.0, amenity="waste_basket"),                                  # INVALID: duplicate node of 106
    _n(119, 50.0, 5.2, barrier="kerb", kerb="lowered"),
    _n(120, 50.0, 5.8, amenity="waste_basket"),                                  # INVALID: in the ramp keep-clear
    _n(121, -20.0, 8.9, amenity="post_box"),                                     # INVALID: plan off the footway
    _n(122, 60.0, 7.0, amenity="bicycle_parking", indoor="yes"),                 # indoor: not drawn
    # owned by DEMO-13 (--furniture spec of test_demo13: node/1 waste basket, BGT bin b1 at (20, -7.5))
    _n(1, 20.0, -7.0, amenity="waste_basket"),                                   # INVALID with --furniture: same key
    _n(141, 21.0, -7.2, amenity="waste_basket"),                                 # INVALID with --furniture: dup
]
EXPECT = {"street_lamp": {"built": 2}, "bench": {"built": 1, "outside_corridor": 1},
          "waste_basket": {"built": 3, "inside_building": 1, "on_carriageway": 1, "duplicate_node": 1,
                           "ramp_keepclear": 1},
          "bike_stands": {"built": 1}, "bollard": {"built": 1, "on_carriageway": 1}, "post_box": {"built": 1,
                                                                                             "floor_step": 1},
          "hydrant": {"built": 1}, "planter": {"built": 1}, "picnic_table": {"built": 1}}


def make_spec(d: Path, nodes=NODES, bad_sha=False, kind=OF.SPEC_KIND, fmt="osm-overpass-json"):
    d.mkdir(parents=True, exist_ok=True)
    (d / "osm.json").write_text(json.dumps({"elements": nodes}))
    sha = "0" * 64 if bad_sha else hashlib.sha256((d / "osm.json").read_bytes()).hexdigest()
    (d / "osm_furniture.json").write_text(json.dumps({"kind": kind, "corridor_m": 60, "sources": {
        "osm": {"path": "osm.json", "format": fmt, "sha256": sha}}}))
    return d / "osm_furniture.json"


def vis_tris(out):
    return T13.mat_tris(out, "o3e_v_ofu_")


class Furn1(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = Path(os.environ.get("O3E_TEST_TMP", tempfile.gettempdir()))
        base.mkdir(parents=True, exist_ok=True)
        cls.tmp = Path(tempfile.mkdtemp(prefix="furn1_", dir=base))
        (cls.tmp / "route.json").write_text(json.dumps(T2.ROUTE))
        cls.rel = T2.make_release(cls.tmp / "rel")
        cls.spec = make_spec(cls.tmp / "spec")
        cls.fspec = T13.make_spec(cls.tmp / "fspec")
        q = lambda *a: None
        kw = dict(log=q, write_zip=False)
        cls.off = B.build(cls.rel, cls.tmp / "off", cls.tmp / "route.json", None, **kw)
        with mock.patch.object(FU, "georef", T13.fake_georef):
            cls.on = B.build(cls.rel, cls.tmp / "on", cls.tmp / "route.json", None, osm_furniture=cls.spec, **kw)
            cls.on2 = B.build(cls.rel, cls.tmp / "on2", cls.tmp / "route.json", None, osm_furniture=cls.spec, **kw)
            cls.fonly = B.build(cls.rel, cls.tmp / "fonly", cls.tmp / "route.json", None, furniture=cls.fspec, **kw)
            cls.both = B.build(cls.rel, cls.tmp / "both", cls.tmp / "route.json", None, furniture=cls.fspec,
                               osm_furniture=cls.spec, **kw)
        cls.of = cls.on["osm_furniture"]

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    # ---- FU6 / determinism ------------------------------------------------------------------------------------------
    def test_default_path_byte_identical_and_untouched(self):
        with mock.patch.object(OF, "OsmFurniture", side_effect=AssertionError("called")), \
                mock.patch.object(OF, "other_claims", side_effect=AssertionError("called")):
            B.build(self.rel, self.tmp / "off2", self.tmp / "route.json", None, log=lambda *a: None, write_zip=False)
        self.assertEqual(T13.files(self.tmp / "off"), T13.files(self.tmp / "off2"))
        self.assertNotIn("osm_furniture", self.off)

    def test_deterministic(self):
        self.assertEqual(T13.files(self.tmp / "on"), T13.files(self.tmp / "on2"))

    # ---- table and drop reasons ---------------------------------------------------------------------------------------
    def test_counts_and_reasons(self):
        c = {k: v for k, v in self.of["counts"].items()}
        self.assertEqual(c, EXPECT)
        rh = self.of["rules_hit"]
        self.assertEqual(rh["not drawn: lamp_mount=wall"], 1)
        self.assertEqual(rh["not drawn: bicycle_parking=wall_loops"], 1)
        self.assertEqual(rh["not drawn: fire_hydrant:type=underground"], 1)
        self.assertEqual(rh["not drawn: indoor"], 1)

    def test_invalid_inside_footprint_dropped_with_reason(self):
        keys = {o["key"] for o in self.of["objects"]}
        self.assertNotIn("node/105", keys)
        self.assertEqual(self.of["counts"]["waste_basket"]["inside_building"], 1)
        self.assertIn({"key": "node/105", "kind": "waste_basket", "reason": "inside_building"}, self.of["dropped"])
        n_drop = sum(n for v in self.of["counts"].values() for r, n in v.items()
                     if r not in ("built", "outside_corridor"))
        self.assertEqual(len(self.of["dropped"]), n_drop)
        P = vis_tris(self.tmp / "on")
        inside = (P[:, :, 0] > 10) & (P[:, :, 0] < 30) & (P[:, :, 1] > 12) & (P[:, :, 1] < 30)
        self.assertFalse(inside.any())

    def test_duplicate_of_existing_owner_refused(self):
        c = self.both["osm_furniture"]["counts"]["waste_basket"]
        self.assertEqual(c.get("owned_by_furniture"), 1)                      # node/1: DEMO-13 owns it
        self.assertEqual(c.get("duplicate_of_furniture"), 1)                  # node/141: next to DEMO-13's BGT bin
        keys = {o["key"] for o in self.both["osm_furniture"]["objects"]}
        self.assertFalse({"node/1", "node/141"} & keys)
        # DEMO-13's own output is unchanged by the second owner
        self.assertEqual(self.both["furniture"]["objects"], self.fonly["furniture"]["objects"])
        self.assertEqual(self.both["furniture"]["counts"], self.fonly["furniture"]["counts"])
        P = vis_tris(self.tmp / "both")
        near = np.linalg.norm(P.mean(axis=1)[:, :2] - [20.5, -7.1], axis=1) < 1.5
        self.assertFalse(near.any())

    def test_other_claims_waterfront_and_release(self):
        wf = types.SimpleNamespace(
            spec={"points": [{"osm_rule": {"highway": "street_lamp"}, "kind": "lantern_lamp"},
                             {"lonlat": [0, 0], "kind": "bench"}]},
            osm_nodes={"node/5": ({"highway": "street_lamp"}, np.array([1.0, 1.0])),
                       "node/6": ({"highway": "street_lamp"}, np.array([99.0, 1.0])),
                       "node/7": ({"amenity": "bench"}, np.array([2.0, 2.0]))},
            _in_scope=lambda xy: xy[:, 0] < 50)
        rel = types.SimpleNamespace(instances={"rows": [{"class": "streetlight", "anchor_q": [3, 4, 0]},
                                                        {"class": "tree", "anchor_q": [9, 9, 0]}]},
                                    frame=types.SimpleNamespace(ecef_q_to_local=lambda q: q.astype(float)))
        claimed, objs = OF.other_claims(rel, None, None, wf, {"objects": [{"kind": "bench", "xy": [5.0, 5.0]},
                                                                          {"kind": "railing", "key": "x"}]})
        self.assertEqual(claimed, {"node/5": "waterfront"})                  # in scope and matching only
        fams = sorted((o, f) for o, f, _ in objs)
        self.assertEqual(fams, [("release", "street_lamp"), ("waterfront", "bench")])

    # ---- FU1-FU4 on the built objects ---------------------------------------------------------------------------------
    def test_objects_on_floor_not_floating(self):
        P = vis_tris(self.tmp / "on")
        for o in self.of["objects"]:
            want = 1.0 if o["key"] == "node/110" else 1.12
            self.assertAlmostEqual(o["z"], want, places=3, msg=o["key"])
            near = np.linalg.norm(P.mean(axis=1)[:, :2] - o["xy"], axis=1) < 0.5 * max(o["plan_m"]) + 0.05
            self.assertAlmostEqual(float(P[near][:, :, 2].min()), o["z"], places=3, msg=o["key"])
            self.assertLessEqual(o["floor_span_m"], OF.FLOOR_TOL_M)

    def test_nothing_on_carriageway_except_closing_bollard(self):
        for o in self.of["objects"]:
            u = np.array(o["yaw_u"])
            props = {"hoops": int(round(o["plan_m"][0] / OF.KINDS["bike_stands"]["plan"][0]))} \
                if o["kind"] == "bike_stands" else {}
            pc = OF.plan_corners(o["kind"], np.array(o["xy"]), u, props)
            on_road = (np.abs(pc[:, 1]) < 5.0).any() or abs(o["xy"][1]) < 5.0
            self.assertEqual(on_road, o["key"] == "node/110", o["key"])

    def test_collision_only_declared_proxies(self):
        new, old = T13.col_tris(self.tmp / "on"), T13.col_tris(self.tmp / "off")
        key = lambda A: {t.tobytes() for t in A.round(4)}
        self.assertTrue(key(old) <= key(new))
        n = len(self.of["objects"])
        self.assertEqual(len(new) - len(old), OF.BOX_COLLISION_TRIS * n)
        self.assertEqual(self.of["collision_tris"], OF.BOX_COLLISION_TRIS * n)
        self.assertEqual(self.off["check"]["route"]["lines"], self.on["check"]["route"]["lines"])

    def test_triangle_caps_and_tile_seam(self):
        P = vis_tris(self.tmp / "on")
        self.assertEqual(len(P), self.of["visual_tris"])
        self.assertEqual(sum(o["tris"] for o in self.of["objects"]), self.of["visual_tris"])
        for o in self.of["objects"]:
            self.assertLessEqual(o["tris"], OF.KINDS[o["kind"]]["max_tris"])
        seam = [o for o in self.of["objects"] if o["key"] == "node/102"][0]       # lamp across the x = 0 seam
        near = np.linalg.norm(P.mean(axis=1)[:, :2] - seam["xy"], axis=1) < 0.4
        self.assertEqual(int(near.sum()), seam["tris"])
        self.assertTrue((P[near][:, :, 0] < 0).any() and (P[near][:, :, 0] > 0).any())

    def test_lamp_style_and_package_check(self):
        lamps = [o for o in self.of["objects"] if o["kind"] == "street_lamp"]
        self.assertEqual([o["style"] for o in lamps], ["post-top lantern"] * 2)
        P = vis_tris(self.tmp / "on")
        near = np.linalg.norm(P.mean(axis=1)[:, :2] - lamps[0]["xy"], axis=1) < 0.4
        self.assertAlmostEqual(float(P[near][:, :, 2].max()) - lamps[0]["z"], 3.9, places=3)
        ck = self.on["check"]
        self.assertEqual(ck["errors"], [])
        self.assertTrue(ck["route"]["pass"])
        self.assertTrue(ck["route"]["obstruction"]["pass"])
        self.assertTrue(self.of["lane_clearance"]["pass"])

    # ---- FU5 fail closed --------------------------------------------------------------------------------------------
    def test_spec_fail_closed(self):
        for kw in ({"bad_sha": True}, {"kind": "o3e-street-furniture@1"}, {"fmt": "bgt-geojson"}):
            p = make_spec(self.tmp / f"bad_{len(kw)}_{sorted(kw)[0]}", **kw)
            with self.assertRaises(OF.OsmFurnitureError):
                OF.load_spec(p)

    def test_classify_table(self):
        self.assertEqual(OF.classify({"highway": "street_lamp"}), ("street_lamp", None))
        self.assertEqual(OF.classify({"highway": "street_lamp", "lamp_mount": "bent_mast"}),
                         (None, "lamp_mount=bent_mast"))
        self.assertEqual(OF.classify({"amenity": "bicycle_parking", "bicycle_parking": "bollard"}),
                         ("bike_post", None))
        self.assertEqual(OF.classify({"amenity": "bench", "indoor": "yes"}), (None, "indoor"))
        self.assertEqual(OF.classify({"emergency": "fire_hydrant"}), ("hydrant", None))
        self.assertEqual(OF.classify({"shop": "bakery"}), (None, None))


if __name__ == "__main__":
    unittest.main()
