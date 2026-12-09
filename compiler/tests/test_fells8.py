"""FELLS-8 tests (synthetic fixtures; dimensions read from the release at the reported spot, no place data):

  * ground surfaces are decided per POCKET of unclassified ground (a connected piece between released features): a
    brick walk band with sidewalk footways meeting it at right angles no longer grows stair-stepped brick teeth into
    the ground between the footways (the 4 m nearest-walk raster, applied per whole 2 m ground triangle, did);
  * a pocket whose walk border is mixed is split by nearest walk border, cut exactly (straight line, off the grid);
  * the drawn ground is the released ground (area and plane kept);
  * ONE level id names the package: zip name, levels/<id>/ folder and every path or same-family id inside; a renamed
    zip or a foreign id inside is caught; the menu title carries the id; stale package zips of another id are removed;
    a bad id or a place route without --level is refused.

Run: O3E_TEST_TMP=... nice -n 19 <venv python> -I -B -m unittest discover -s compiler/tests -t . -p test_fells8.py
"""
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

import numpy as np
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "compiler" / "adapters")]

from beamng import build as B  # noqa: E402
from beamng import check as CK  # noqa: E402
from beamng import level as LV  # noqa: E402
from beamng import road as RL  # noqa: E402
from beamng import route as RT  # noqa: E402
from beamng import run as RUN  # noqa: E402
from beamng.release import Release  # noqa: E402
from compiler import product_formats as pf  # noqa: E402
from compiler.real import products_real  # noqa: E402
from compiler.tests import test_demo2 as T2  # noqa: E402
from compiler.tests import test_fells2 as F2  # noqa: E402

# The spot (release measured in level metres, shifted to this origin): a brick footway band 2.7 m wide along a sett
# carriageway; sidewalk footways 2.3-2.5 m wide meet it at right angles, 4.3-10.6 m apart, 8.4 m long; the ground
# between them is DEM ground in ~2 m triangles. Mixed strip: two collinear walks meeting at x = 0.37 (off the grid).
BAND = (0.0, 27.5, 0.0, 2.7)
FOOTWAYS = ((-2.5, 0.0, 0.0, 13.0), (10.6, 13.1, 2.7, 11.1), (17.4, 19.7, 2.7, 11.1), (25.0, 27.5, 2.7, 11.1),
            (-2.5, 27.5, 11.1, 13.0))
POCKETS = ((0.0, 10.6, 2.7, 11.1), (13.1, 17.4, 2.7, 11.1), (19.7, 25.0, 2.7, 11.1))
SPLIT_X = 0.37
STRIP = (-20.0, 21.0, -12.0, -10.0)
# a pocket bordered only by a brick walk (not the default surface): brick reaches NEAR_WALK_M (4 m) from it, exactly
REACH_WALK = (0.0, 30.0, 40.0, 42.3)
REACH = (0.0, 30.0, 42.3, 51.0)
LEVEL = "o3e_test_fells8_5"
ROUTE = {"level_route_id": "fells8_test", "segments": ["way/1#cl"], "lane_offset_m": 1.5, "junction_gap_m": 10.0,
         "cameras": [0.02, 0.12, 0.22, 0.32, 0.42, 0.52, 0.62, 0.72, 0.82, 0.92],
         "place": {"title": "Open3DEarth test place (FELLS-4)", "area": "a synthetic test area"}}


def _tmp(prefix):
    base = Path(os.environ.get("O3E_TEST_TMP", tempfile.gettempdir()))
    base.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix=prefix, dir=base))


def _z(x, y):
    return 1.1 + 0.005 * x + 0.01 * y


def _rect(x0, x1, y0, y1, step=2.0, z=None):
    """Grid triangles (diagonals like the DEM ground) covering the rectangle exactly; z = _z unless given."""
    xs = np.linspace(x0, x1, max(1, int(np.ceil((x1 - x0) / step - 1e-9))) + 1)
    ys = np.linspace(y0, y1, max(1, int(np.ceil((y1 - y0) / step - 1e-9))) + 1)
    X, Y = np.meshgrid(xs, ys)
    P = np.column_stack([X.ravel(), Y.ravel(), _z(X.ravel(), Y.ravel()) if z is None else np.full(X.size, z)])
    nx = len(xs)
    T = []
    for j in range(len(ys) - 1):
        for i in range(nx - 1):
            a, b, c, d = j * nx + i, j * nx + i + 1, (j + 1) * nx + i, (j + 1) * nx + i + 1
            T += [(a, b, d), (a, d, c)]
    return P, np.array(T, np.int64)


def _merge(parts):
    Ps, Ts, o = [], [], 0
    for P, T in parts:
        Ps.append(P)
        Ts.append(T + o)
        o += len(P)
    return np.concatenate(Ps), np.concatenate(Ts)


def make_release(d: Path, frame=F2.FRAME_US):
    d.mkdir(parents=True, exist_ok=True)

    def feat(fid, cls, P, T, attrs, key, material):
        return dict(T2._feature(fid, cls, np.zeros((0, 3)), T, attrs, [["org.osm.overpass", key]], material),
                    frame=frame.digest, positions_q=frame.local_to_ecef_q(P).reshape(-1, 3))
    feats = []
    P, T = _rect(-20.0, 50.0, -8.0, 0.0, 1.0, z=1.0)
    feats.append(feat("f-road-0", "road", P, T, [["osm_highway", "residential"], ["osm_surface", "sett"]], "way/1",
                      "paved"))
    P, T = _rect(*BAND)
    feats.append(feat("f-walk-band", "road", P, T, [["osm_highway", "footway"], ["osm_surface", "bricks"]],
                      "way/w-band", "pavement"))
    for k, r in enumerate(FOOTWAYS):
        P, T = _rect(*r)
        feats.append(feat(f"f-walk-{k}", "road", P, T, [["osm_highway", "footway"]], f"way/w-{k}", "pavement"))
    P, T = _rect(-20.0, SPLIT_X, -10.0, -8.0)
    feats.append(feat("f-walk-sw", "road", P, T, [["osm_highway", "footway"]], "way/w-sw", "pavement"))
    P, T = _rect(SPLIT_X, 21.0, -10.0, -8.0)
    feats.append(feat("f-walk-se", "road", P, T, [["osm_highway", "footway"], ["osm_surface", "bricks"]], "way/w-se",
                      "pavement"))
    P, T = _rect(*REACH_WALK)
    feats.append(feat("f-walk-reach", "road", P, T, [["osm_highway", "footway"], ["osm_surface", "bricks"]],
                      "way/w-reach", "pavement"))
    P, T = _merge([_rect(*r) for r in POCKETS] + [_rect(*STRIP), _rect(*REACH)])
    feats.append(feat("f-gnd", "terrain", P, T, [["class_note", "DTM ground not owned"]], "t/0", "ground"))
    nb = 0
    for y0, y1 in ((-30.0, -12.0), (13.0, 30.0), (51.0, 60.0)):
        for x0 in range(-20, 50, 10):
            PB, TB = T2._box(x0 + 0.5, x0 + 9.5, y0, y1, 1.1, 10.0)
            feats.append(feat(f"f-bld-{nb:02d}", "building", PB, TB, [], f"way/b{nb}", "building"))
            nb += 1
    PL = np.array([(x, -4.0, 1.0) for x in np.linspace(-18.0, 48.0, 12)])
    feats.append(feat("f-cl-0", "road_centerline", PL, np.zeros((0, 3), np.int64),
                      [["osm_highway", "residential"], ["part", 0]], "way/1#cl", "centerline"))
    feats.sort(key=lambda f: f["feature_id"])
    blobs = [pf.feature_record_bytes(f) for f in feats]
    (d / "features.arrow").write_bytes(pf.features_arrow(blobs, frame.to_record()))
    (d / "visual.glb").write_bytes(products_real.visual_glb(feats, frame))
    (d / "collision.o3col").write_bytes(products_real.collision_o3col(feats, frame))
    mat = {f["feature_id"]: F2.MAT_OF[dict(f["attributes"])["material"]] for f in feats}
    (d / "materials.json").write_text(json.dumps({"assignments": [[f, m, "r", "DEDUCED"] for f, m in sorted(mat.items())],
                                                  "materials": T2.MATERIALS + F2.EXTRA_MATERIALS}))
    (d / "instances.arrow").write_bytes(pf.instances_arrow([], frame.to_record(), []))
    PA, TA = T2._box(-1, 1, -0.2, 0.2, 0, 3)
    (d / "assets.glb").write_bytes(T2._glb([(T2.ASSET, [(PA, TA, 0)])], [{"name": "o3e.mat.bark"}]))
    return d


def _area(C):
    e1, e2 = C[:, 1, :2] - C[:, 0, :2], C[:, 2, :2] - C[:, 0, :2]
    return 0.5 * (e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0])


def _inside(c, r, eps=1e-6):
    return (c[:, 0] > r[0] - eps) & (c[:, 0] < r[1] + eps) & (c[:, 1] > r[2] - eps) & (c[:, 1] < r[3] + eps)


class GroundPockets(unittest.TestCase):
    """RoadLook on the spot fixture: the drawn ground pieces and their surfaces."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = _tmp("fells8g_")
        cls.rel = Release(make_release(cls.tmp / "rel"))
        tex = LV.TextureSets(F2.make_textures(cls.tmp / "tex", 2.0))
        (cls.tmp / "route.json").write_text(json.dumps(ROUTE))
        rt = RT.resolve(RT.load_spec(cls.tmp / "route.json"), RT.centerlines(cls.rel.features()["features"],
                                                                                 cls.rel.frame))
        cls.rl = RL.RoadLook(cls.rel, tex, rt["lane"], cls.rel.instance_feature_ids(), "granite_curb", False,
                             log=lambda *a: None)
        pieces, cls.released = [], []
        for vm in cls.rel.visual_meshes():
            if vm["class"] != "terrain":
                continue
            C = vm["P"][vm["T"]]
            cls.released.append(C)
            for d, P, T, N, UV in cls.rl.surface_parts(vm["feature_id"], "terrain", vm["material"], vm["P"],
                                                       vm["T"], vm["N"]):
                pieces += [(d[1] if d else None, t) for t in P[T]]
        cls.surf = np.array([s for s, _ in pieces], dtype=object)
        cls.C = np.array([t for _, t in pieces])
        cls.cen = cls.C.mean(axis=1)
        cls.released = np.concatenate(cls.released)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_no_brick_teeth_beyond_the_band(self):                  # fail-first: stair-stepped brick into the pockets
        pocket = np.any([_inside(self.cen, r) for r in POCKETS], axis=0)
        self.assertGreater(pocket.sum(), 30)
        self.assertEqual(sorted(set(self.surf[pocket])), ["sidewalk"])
        # so the brick drawn there is exactly the released band: its north edge is the band's straight edge
        brick = self.C[(self.surf == "brick") & (self.cen[:, 1] < REACH_WALK[2])]     # the spot, not the reach pocket
        self.assertFalse(np.any(brick[:, :, 1].max(axis=1) > STRIP[3] + 1e-4))   # 1e-4: fixture quantisation

    def test_one_surface_per_pocket_when_one_walk_dominates(self):
        for r in POCKETS:
            on = _inside(self.cen, r)
            self.assertEqual(len(set(self.surf[on])), 1, r)
        rep = self.rl.report["ground_pockets"]
        self.assertEqual(rep["pockets"], 5)
        self.assertEqual(rep["by_decision"].get("one walk surface"), 3)
        self.assertEqual(rep["by_decision"].get("one walk surface (within reach)"), 1)
        self.assertEqual(rep["by_decision"].get("split among walk surfaces"), 1)

    def test_mixed_pocket_split_on_a_straight_line_off_the_grid(self):   # fail-first: split on triangle edges
        on = _inside(self.cen, STRIP)
        br, sw = on & (self.surf == "brick"), on & (self.surf == "sidewalk")
        self.assertEqual(int((on & ~(self.surf == "brick") & ~(self.surf == "sidewalk")).sum()), 0)
        self.assertTrue(np.all(self.C[br][:, :, 0] >= SPLIT_X - 1e-4))
        self.assertTrue(np.all(self.C[sw][:, :, 0] <= SPLIT_X + 1e-4))
        h = STRIP[3] - STRIP[2]
        self.assertAlmostEqual(float(_area(self.C[br]).sum()), (STRIP[1] - SPLIT_X) * h, delta=1e-3)
        self.assertAlmostEqual(float(_area(self.C[sw]).sum()), (SPLIT_X - STRIP[0]) * h, delta=1e-3)
        self.assertGreater(self.rl.report["ground_pocket_cut"]["triangles_cut"], 0)

    def test_walk_surface_reaches_4_m_on_an_exact_line(self):       # fail-first: a staircase 4 m out
        on = _inside(self.cen, REACH)
        br, sw = on & (self.surf == "brick"), on & (self.surf == "sidewalk")
        self.assertEqual(int((on & ~br & ~sw).sum()), 0)
        line = REACH[2] + RL.NEAR_WALK_M
        self.assertTrue(np.all(self.C[br][:, :, 1] <= line + 1e-4))
        self.assertTrue(np.all(self.C[sw][:, :, 1] >= line - 1e-4))
        self.assertAlmostEqual(float(_area(self.C[br]).sum()), (REACH[1] - REACH[0]) * RL.NEAR_WALK_M, delta=1e-2)

    def test_drawn_ground_is_the_released_ground(self):
        self.assertTrue(np.all(_area(self.C) > 0))
        self.assertAlmostEqual(float(_area(self.C).sum()), float(_area(self.released).sum()), places=6)
        self.assertLess(float(np.abs(self.C[:, :, 2] - _z(self.C[:, :, 0], self.C[:, :, 1])).max()), 1e-4)

    def test_readme_names_the_pocket_rule(self):
        self.rl.surfaces_report()
        text = " ".join(RL.readme_lines(dict(self.rl.report, strips={})))
        self.assertIn("one surface per piece between released features", text)
        self.assertNotIn("within 4 m", text)


class LevelIdentity(unittest.TestCase):
    """A real build of the fixture (place route) as LEVEL, with stale zips in the output directory beforehand."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = _tmp("fells8b_")
        (cls.tmp / "route.json").write_text(json.dumps(ROUTE))
        cls.tex = F2.make_textures(cls.tmp / "tex", 2.0)
        cls.relp = make_release(cls.tmp / "rel")
        cls.out = cls.tmp / "out"
        cls.out.mkdir()
        with zipfile.ZipFile(cls.out / "o3e_test_fells8_4.zip", "w") as z:        # an earlier build's package
            z.writestr("levels/o3e_test_fells8_4/info.json", "{}")
        with zipfile.ZipFile(cls.out / "notes.zip", "w") as z:                    # not a package: kept
            z.writestr("notes.txt", "x")
        cls.rep = B.build(cls.relp, cls.out, cls.tmp / "route.json", cls.tex, level=LEVEL, log=lambda *a: None,
                          road_look="granite_curb")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_package_names_only_its_level_id(self):
        self.assertEqual(CK.level_identity(self.out / "package", LEVEL), [])
        self.assertEqual(CK.level_identity(self.out / f"{LEVEL}.zip"), [])
        info = json.loads((self.out / "package/levels" / LEVEL / "info.json").read_text())
        self.assertIn(f"[{LEVEL}]", info["title"])
        self.assertIn(f"[{LEVEL}]", (self.out / "README.md").read_text())

    def test_stale_package_zip_removed_other_zip_kept(self):
        self.assertFalse((self.out / "o3e_test_fells8_4.zip").exists())
        self.assertTrue((self.out / "notes.zip").exists())

    def test_renamed_zip_is_caught(self):                             # fail-first: the game test's o3e_fellspoint_5
        dst = self.tmp / "o3e_test_fells8_6.zip"
        shutil.copy(self.out / f"{LEVEL}.zip", dst)
        bad = CK.level_identity(dst)
        self.assertTrue(any("zip name" in b and "renamed" in b for b in bad), bad)
        self.assertTrue(any("level folders" in b for b in CK.level_identity(dst, "o3e_test_fells8_6")))
        self.assertEqual(RUN.main(["check", "--zip", str(dst)]), 1)
        self.assertEqual(RUN.main(["check", "--zip", str(self.out / f"{LEVEL}.zip")]), 0)

    def test_foreign_id_inside_is_caught(self):
        src = self.out / f"{LEVEL}.zip"
        dst = self.tmp / f"{LEVEL}.zip"
        with zipfile.ZipFile(src) as zi, zipfile.ZipFile(dst, "w") as zo:
            for n in zi.namelist():
                b = zi.read(n)
                if n.endswith("info.json"):
                    b = b.replace(f"{LEVEL}_preview".encode(), b"o3e_test_fells8_4_preview")
                zo.writestr(n, b)
        bad = CK.level_identity(dst)
        self.assertTrue(any("o3e_test_fells8_4" in b for b in bad), bad)
        # a scene file pointing into another level's folder (another family) is caught too
        d = self.tmp / "pkgcopy"
        shutil.copytree(self.out / "package", d)
        items = d / "levels" / LEVEL / "main/MissionGroup/O3E_Tiles/items.level.json"
        items.write_text(items.read_text().replace(f"/levels/{LEVEL}/", "/levels/o3e_rotterdam_demo2/", 1))
        bad = CK.level_identity(d, LEVEL)
        self.assertTrue(any("o3e_rotterdam_demo2" in b for b in bad), bad)

    def test_brick_edge_in_the_package_is_the_band_edge(self):       # the spot, in the built DAE tiles
        mats = F2._tris_by_material(self.out)
        brick = mats["o3e_v_road_surface_brick"]
        c = brick.mean(axis=1)
        north = brick[(c[:, 1] > 0.0) & (c[:, 1] < REACH_WALK[2])]                  # the spot, not the reach pocket
        self.assertGreater(len(north), 0)
        self.assertLess(float(north[:, :, 1].max()), BAND[3] + 1e-3)

    def test_bad_level_id_and_place_route_without_level_are_refused(self):
        for bad in ("../x", "O3E", "a/b", ""):
            with self.assertRaises(ValueError):
                B.build(self.relp, self.tmp / "never", self.tmp / "route.json", self.tex, level=bad,
                        log=lambda *a: None)
        self.assertFalse((self.tmp / "never").exists())
        with self.assertRaises(SystemExit), mock.patch("sys.stderr", io.StringIO()):
            RUN.main(["build", "--release", str(self.relp), "--out", str(self.tmp / "never"),
                      "--route", str(self.tmp / "route.json")])
        self.assertFalse((self.tmp / "never").exists())


if __name__ == "__main__":
    unittest.main()
