"""FELLS-1 tests: a place-independent BeamNG adapter (OSM route keys, legal one-way direction, junction gaps, place
texts) and leaving released trees out (visual and collision). Synthetic fixtures only.

Run: O3E_TEST_TMP=... nice -n 19 <venv python> -I -B -m unittest discover -s compiler/tests -t . -p test_fells1.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "compiler" / "adapters")]

from beamng import build as B  # noqa: E402
from beamng import route as RT  # noqa: E402
from beamng.release import Release  # noqa: E402
from compiler import product_formats as pf  # noqa: E402
from compiler.coordinates import frame_from_geodetic  # noqa: E402
from compiler.real import products_real  # noqa: E402
from compiler.tests import test_demo2 as T2  # noqa: E402

FRAME = frame_from_geodetic(39.2825, -76.5935, -30.0)      # a US place: nothing Dutch in this fixture
GAP = 8.0


def _feature(fid, cls, P, T, attrs, keys, material):
    return dict(T2._feature(fid, cls, np.zeros((0, 3)), T, attrs, keys, material), frame=FRAME.digest,
                positions_q=FRAME.local_to_ecef_q(P).reshape(-1, 3))


def make_osm_release(d: Path, oneway="yes"):
    """A 300 m x 10 m road between footways, a building, one tree instance and TWO OSM centrelines way/1#cl
    (x -150 .. -GAP/2, digitised west to east) and way/2#cl (GAP/2 .. 150): a junction cut of GAP metres."""
    d.mkdir(parents=True, exist_ok=True)
    feats = []
    P, T = T2._grid(-150, 150, -5, 5, 1.0)
    feats.append(_feature("f-road-1", "road", P, T, [], [["org.osm.overpass", "way/1"]], "asphalt"))
    for k, (y0, y1) in enumerate(((5, 9), (-9, -5))):
        P2, T3 = T2._grid(-150, 150, y0, y1, 1.12)
        feats.append(_feature(f"f-foot-{k}", "footway", P2, T3, [], [["org.osm.overpass", f"way/9{k}"]],
                                 "pavement"))
    PB, TB = T2._box(10, 30, 12, 30, 1.12, 15.0)
    feats.append(_feature("f-bld-1", "building", PB, TB, [], [["org.osm.overpass", "way/50"]], "building"))
    for k, (x0, x1) in enumerate(((-150, -GAP / 2), (GAP / 2, 150))):
        PL = np.array([(x, 0.0, 1.0) for x in np.linspace(x0, x1, 7)])
        attrs = [["osm_highway", "residential"], ["osm_name", "Test Street"], ["part", 0]]
        if oneway:
            attrs.append(["osm_oneway", oneway])
        feats.append(_feature(f"f-cl-{k}", "road_centerline", PL, np.zeros((0, 3), np.int64), sorted(attrs),
                                 [["org.osm.overpass", f"way/{k + 1}#cl"]], "centerline"))
    PT, TT = T2._box(-0.15, 0.15, -0.15, 0.15, 0.0, 3.0)
    feats.append(_feature("f-tree-1", "tree", PT + [50, 12, 1.12], TT, [], [["us.usgs.3dep.canopy", "tree:r1c1"]],
                             "bark"))
    feats.sort(key=lambda f: f["feature_id"])
    blobs = [pf.feature_record_bytes(f) for f in feats]
    (d / "features.arrow").write_bytes(pf.features_arrow(blobs, FRAME.to_record()))
    (d / "visual.glb").write_bytes(products_real.visual_glb(feats, FRAME))
    (d / "collision.o3col").write_bytes(products_real.collision_o3col(feats, FRAME))
    mat_of = {"road": "o3e.mat.asphalt", "footway": "o3e.mat.paving_block", "building": "o3e.mat.facade_generic",
              "road_centerline": "o3e.mat.road_marking", "tree": "o3e.mat.bark"}
    (d / "materials.json").write_text(json.dumps({"assignments": [[f["feature_id"], mat_of[f["class"]], "r", "DEDUCED"]
                                                                  for f in feats], "materials": T2.MATERIALS}))
    rows = [{"feature_id": "f-tree-1", "class": "tree", "asset_id": T2.ASSET,
             "anchor_q": [int(v) for v in FRAME.local_to_ecef_q(np.array([[50.0, 12.0, 1.12]]))[0]],
             "yaw_mdeg": 90000, "scale_ppm": [1000000, 1000000, 2000000], "height_mm": 6000,
             "crown_diameter_mm": 3000, "seed": 1, "kind": "INFERRED", "visual": "VISUAL-ONLY",
             "collision": "feature-proxy"}]
    (d / "instances.arrow").write_bytes(pf.instances_arrow(rows, FRAME.to_record(),
                                                           [{"asset_id": T2.ASSET, "kind": "tree", "name": "t"}]))
    PA, TA = T2._box(-1, 1, -0.2, 0.2, 0, 3)
    (d / "assets.glb").write_bytes(T2._glb([(T2.ASSET, [(PA, TA, 0)])], [{"name": "o3e.mat.bark"}]))
    return d


ROUTE = {"level_route_id": "osm_test", "segments": ["way/1#cl", "way/2#cl"], "lane_offset_m": 1.5,
         "junction_gap_m": 10.0, "cameras": [0.02, 0.12, 0.22, 0.32, 0.42, 0.52, 0.62, 0.72, 0.82, 0.92],
         "place": {"title": "Test place level", "area": "Test Town", "look_at": "the test street",
                   "water": "no water here", "extent": "nothing outside the strip"}}


def _files(root: Path) -> dict:
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


class Fells1(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = Path(os.environ.get("O3E_TEST_TMP", tempfile.gettempdir()))
        base.mkdir(parents=True, exist_ok=True)
        cls.tmp = Path(tempfile.mkdtemp(prefix="fells1_", dir=base))
        cls.rel = make_osm_release(cls.tmp / "rel")
        cls.cl = RT.centerlines(Release(cls.rel).features()["features"], FRAME)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def _route(self, **kw):
        p = self.tmp / f"route_{len(list(self.tmp.glob('route_*')))}.json"
        p.write_text(json.dumps(dict(ROUTE, **kw)))
        return p

    # ---- route by OSM keys ---------------------------------------------------------------------------------------
    def test_osm_keys_resolve_across_junction_cut(self):
        self.assertEqual(set(self.cl), {"way/1#cl", "way/2#cl"})
        rt = RT.resolve(dict(ROUTE), self.cl)
        self.assertAlmostEqual(rt["s"][-1], 300.0, delta=0.5)
        self.assertEqual([s["osm"] for s in rt["segments"]], ["way/1#cl", "way/2#cl"])
        self.assertIsNone(rt["segments"][0]["bridged_gap_m"])
        self.assertAlmostEqual(rt["segments"][1]["bridged_gap_m"], GAP, places=2)
        # the bridge is straight and on the line: no sample leaves y = 0 (one-way: centre line)
        self.assertLess(np.abs(rt["lane"][:, 1]).max(), 1e-3)   # quantised positions (um)

    def test_gap_needs_explicit_tolerance(self):
        with self.assertRaises(RT.RouteError):
            RT.resolve({k: v for k, v in ROUTE.items() if k != "junction_gap_m"}, self.cl)
        with self.assertRaises(RT.RouteError):
            RT.resolve(dict(ROUTE, junction_gap_m=GAP - 1.0), self.cl)
        with self.assertRaises(RT.RouteError):                       # bounded: no route file can bridge 100 m
            RT.resolve(dict(ROUTE, junction_gap_m=100.0), self.cl)

    def test_nwb_join_tolerance_unchanged(self):
        """The wider gap applies to OSM-to-OSM joins only; an NWB route still needs its 1 m join."""
        base = Path(tempfile.mkdtemp(prefix="nwb_", dir=self.tmp))
        cl = RT.centerlines(Release(T2.make_release(base / "rel")).features()["features"], T2.FRAME)
        cl["101"]["xyz"] = cl["101"]["xyz"] + [3.0, 0, 0]
        with self.assertRaises(RT.RouteError):
            RT.resolve(dict(T2.ROUTE, junction_gap_m=20.0), cl)

    def test_trim_stops_short_of_the_edge(self):
        rt = RT.resolve(dict(ROUTE, trim_m=[4.0, 6.0]), self.cl)
        self.assertAlmostEqual(rt["s"][-1], 290.0, delta=0.05)
        self.assertAlmostEqual(rt["lane"][0, 0], -146.0, places=3)
        self.assertAlmostEqual(rt["lane"][-1, 0], 144.0, places=3)
        for bad in ([4.0], [-1.0, 0.0], [0.0, 60.0], [0.0, "x"]):
            with self.assertRaises(RT.RouteError):
                RT.resolve(dict(ROUTE, trim_m=bad), self.cl)

    def test_oneway_legal_direction(self):
        rt = RT.resolve(dict(ROUTE), self.cl)                       # west to east = digitised direction
        self.assertGreater(rt["lane"][-1, 0], rt["lane"][0, 0])
        with self.assertRaises(RT.RouteError):                       # east to west drives against oneway=yes
            RT.resolve(dict(ROUTE, segments=["way/2#cl", "way/1#cl"]), self.cl)
        rev = RT.centerlines(Release(make_osm_release(self.tmp / "rel_rev", oneway="-1")).features()["features"],
                             FRAME)
        RT.resolve(dict(ROUTE, segments=["way/2#cl", "way/1#cl"]), rev)
        with self.assertRaises(RT.RouteError):
            RT.resolve(dict(ROUTE), rev)

    def test_two_way_drives_right_lane(self):
        two = RT.centerlines(Release(make_osm_release(self.tmp / "rel_two", oneway=None)).features()["features"],
                             FRAME)
        rt = RT.resolve(dict(ROUTE), two)
        mid = rt["lane"][len(rt["lane"]) // 2]
        self.assertAlmostEqual(mid[1], -1.5, places=3)               # eastbound: right of travel is south (-y)
        self.assertEqual(rt["segments"][0]["dir"], "B")

    def test_place_block_validated(self):
        RT.load_spec(self._route())
        for bad in ({"area": "no title"}, {"title": ""}, {"title": "t", "extra": "x"}, {"title": 3}):
            with self.assertRaises(RT.RouteError):
                RT.load_spec(self._route(place=bad))

    # ---- build: place texts, trees left out ------------------------------------------------------------------------
    def _build(self, name, **kw):
        return B.build(self.rel, self.tmp / name, self._route(), None, log=lambda *a: None, write_zip=False,
                       level="o3e_test_place", **kw)

    def test_build_place_texts_and_check(self):
        rep = self._build("out_plain")
        self.assertTrue(rep["check"]["references_ok"])
        self.assertTrue(rep["check"]["route"]["pass"])
        info = json.loads((self.tmp / "out_plain/package/levels/o3e_test_place/info.json").read_text())
        self.assertEqual(info["title"], "Test place level [o3e_test_place]")   # FELLS-8: the level id in the title
        self.assertIn("Test Town", info["description"])
        readme = (self.tmp / "out_plain/README.md").read_text()
        self.assertNotIn("Rotterdam", readme)
        self.assertNotIn("Maas", readme)
        self.assertIn("the test street", readme)
        self.assertEqual(json.loads((self.tmp / "out_plain/route.json").read_text())["segments"][1]["osm"], "way/2#cl")

    def test_drop_all_trees_removes_visual_and_collision(self):
        base = self._build("out_keep")
        rep = self._build("out_drop", drop_trees="all")
        self.assertEqual(rep["released_trees"]["left_out"], 1)
        self.assertGreater(rep["collision_excluded"]["dropped_tree_tris"], 0)
        self.assertEqual(base["tiles"]["collision_tris"] - rep["tiles"]["collision_tris"],
                         rep["collision_excluded"]["dropped_tree_tris"])
        self.assertLess(rep["tiles"]["visual_tris"], base["tiles"]["visual_tris"])
        self.assertNotIn("o3e.mat.bark", {m["o3e_id"] for m in rep["materials"].values()})
        self.assertIn("o3e.mat.bark", {m["o3e_id"] for m in base["materials"].values()})
        self.assertTrue(rep["check"]["route"]["pass"])
        self.assertIn("Released trees left out", (self.tmp / "out_drop/README.md").read_text())

    def test_drop_unconfirmed_uses_evidence(self):
        ev = self.tmp / "ev.json"
        doc = {"kind": "o3e-tree-evidence@1", "frame": Release(self.rel).frame_digest, "rule": "test",
               "confirmed": {"f-tree-1": {"osm": "node/1", "distance_m": 1.0}}, "unconfirmed": []}
        ev.write_text(json.dumps(doc))
        rep = self._build("out_conf", drop_trees="unconfirmed", tree_evidence=str(ev))
        self.assertEqual((rep["released_trees"]["kept"], rep["released_trees"]["left_out"]), (1, 0))
        self.assertEqual(rep["collision_excluded"]["dropped_tree_tris"], 0)
        for bad in (dict(doc, frame="sha256:" + "0" * 64), dict(doc, confirmed={"f-bld-1": {}}),
                    dict(doc, kind="other")):
            ev.write_text(json.dumps(bad))
            with self.assertRaises(ValueError):
                self._build("out_bad", drop_trees="unconfirmed", tree_evidence=str(ev))
        with self.assertRaises(ValueError):
            self._build("out_bad", drop_trees="unconfirmed")
        with self.assertRaises(ValueError):
            self._build("out_bad", tree_evidence=str(ev))

    # ---- Rotterdam path byte-identical ----------------------------------------------------------------------------
    def test_nwb_build_identical_to_head_adapter(self):
        """The DEMO-2 NWB fixture built by the HEAD versions of build.py, route.py and run.py (the other adapter
        modules as in the working tree) equals the build by the FELLS-1 versions: package, route, reports, README."""
        try:
            head = {f: subprocess.run(["git", "-C", str(ROOT), "show", f"HEAD:compiler/adapters/beamng/{f}"],
                                      capture_output=True, check=True).stdout for f in ("build.py", "route.py", "run.py")}
        except (OSError, subprocess.CalledProcessError):
            self.skipTest("git HEAD not available")
        if b"drop_trees" in head["build.py"]:
            self.skipTest("HEAD already holds FELLS-1")
        hp = self.tmp / "headpkg"
        shutil.copytree(ROOT / "compiler/adapters/beamng", hp / "beamng",
                        ignore=shutil.ignore_patterns("__pycache__", "tree_evidence.py"))
        for f, b in head.items():
            (hp / "beamng" / f).write_bytes(b)
        nwb = T2.make_release(self.tmp / "nwb_rel")
        tex = T2.make_textures(self.tmp / "nwb_tex")
        (self.tmp / "nwb_route.json").write_text(json.dumps(T2.ROUTE))
        outs = {}
        for side in ("head", "mine"):
            path = str(hp) if side == "head" else str(ROOT / "compiler/adapters")
            code = ("import sys; sys.path[:0] = [sys.argv[1], sys.argv[2]]; from beamng import build as B; "
                    "B.build(sys.argv[3], sys.argv[4], sys.argv[5], sys.argv[6], log=lambda *a: None, trees=True, "
                    "daylight=True)")
            out = self.tmp / f"nwb_out_{side}"
            subprocess.run([sys.executable, "-I", "-B", "-c", code, str(ROOT), path, str(nwb), str(out),
                            str(self.tmp / "nwb_route.json"), str(tex)], check=True)
            outs[side] = _files(out)
        self.assertEqual(sorted(outs["head"]), sorted(outs["mine"]))
        diff = [k for k in outs["head"] if outs["head"][k] != outs["mine"][k]]
        self.assertEqual(diff, [])


if __name__ == "__main__":
    unittest.main()
