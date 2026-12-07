"""DEMO-6 tests: aerial photo on ground and roofs in the BeamNG adapter (compiler/adapters/beamng/DESIGN.md 12).
Synthetic fixtures only: a synthetic RD New photo of a synthetic street junction, rendered through a KNOWN
local -> RD map (rotation like Rotterdam's -0.71 deg). The real package is built by run.py --ortho.

Run: O3E_TEST_TMP=... nice -n 19 <venv python> -I -B -m unittest discover -s compiler/tests -t . -p test_demo6.py
"""
import hashlib
import json
import os
import shutil
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "compiler" / "adapters")]

from beamng import build as B  # noqa: E402
from beamng import dae as D  # noqa: E402
from beamng import level as LV  # noqa: E402
from beamng import ortho as OR  # noqa: E402
from compiler import product_formats as pf  # noqa: E402
from compiler.real import products_real  # noqa: E402
from compiler.tests import test_demo2 as T2  # noqa: E402

THETA = np.radians(-0.712)          # local x axis -> RD: rotated like the Rotterdam frame (LOCAL-MEASURED there)
SCALE = 0.99992
ORIGIN_RD = np.array([92800.0, 435900.0])
GSD = 0.08
TILE_PX = 600
GX0, GY1 = 92704.0, 435952.0        # mosaic outer corner: 4 x 2 tiles of 48 m
LEAN = (0.4, -0.9)                  # the synthetic roof appears here relative to its footprint (relief displacement)
COL = {"road": (50, 52, 58), "foot": (178, 166, 150), "roof": (150, 60, 50), "grass": (95, 120, 80)}
ROUTE = {"level_route_id": "t6", "segments": ["100", "101"], "lane_offset_m": 1.6,
         "cameras": [0.02, 0.12, 0.22, 0.32, 0.42, 0.52, 0.62, 0.72, 0.82, 0.92]}
BLD = (12.0, 30.0, 14.0, 30.0)


def local_to_rd(x, y):
    c, s = np.cos(THETA), np.sin(THETA)
    return ORIGIN_RD[0] + SCALE * (c * x - s * y), ORIGIN_RD[1] + SCALE * (s * x + c * y)


def forward(X, Y, H):
    """RD New + NAP -> local (the synthetic stand-in for the release's geodesy path)."""
    dx, dy = (np.asarray(X) - ORIGIN_RD[0]) / SCALE, (np.asarray(Y) - ORIGIN_RD[1]) / SCALE
    c, s = np.cos(THETA), np.sin(THETA)
    return np.stack([c * dx + s * dy, -s * dx + c * dy, np.asarray(H, np.float64)], axis=1)


RD_BBOX = [GX0, GY1 - 2 * TILE_PX * GSD, GX0 + 4 * TILE_PX * GSD, GY1]


def is_road(x, y):
    return (((np.abs(y) < 5) & (np.abs(x) <= 60)) | ((np.abs(x) < 4) & (y >= 5) & (y <= 39))
            | ((np.abs(x + 40) < 4) & (y <= -5) & (y >= -39)))


def is_foot(x, y):
    ew = ((5 <= y) & (y <= 9) | (-9 <= y) & (y <= -5)) & (np.abs(x) <= 60)
    ns = ((np.abs(x) >= 4) & (np.abs(x) <= 8) & (y >= 9) & (y <= 39)) | \
         ((np.abs(x + 40) >= 4) & (np.abs(x + 40) <= 8) & (y <= -9) & (y >= -39))
    return (ew | ns) & ~is_road(x, y)


def is_roof(x, y):
    x0, x1, y0, y1 = BLD
    return (x - LEAN[0] >= x0) & (x - LEAN[0] <= x1) & (y - LEAN[1] >= y0) & (y - LEAN[1] <= y1)


def expected_colour(x, y, z):
    if z > 5:
        return COL["roof"]
    return COL["road"] if is_road(x, y) else (COL["foot"] if is_foot(x, y) else COL["grass"])


def make_ortho(d: Path, claim_shift=(0.0, 0.0)):
    """Synthetic photo tiles (PNG, lossless) + .jgw + manifest. claim_shift: the world files and manifest claim the
    photo lies this far (east, north) from where its content really is = a deliberately misregistered photo."""
    from PIL import Image
    d.mkdir(parents=True, exist_ok=True)
    (d / "tiles").mkdir(exist_ok=True)
    rng = np.random.default_rng(6)
    n = TILE_PX
    tiles = []
    for r in range(2):
        for c in range(4):
            x0, y1 = GX0 + c * n * GSD, GY1 - r * n * GSD
            cols, rows = np.meshgrid(np.arange(n), np.arange(n))
            X, Y = x0 + (cols + 0.5) * GSD, y1 - (rows + 0.5) * GSD
            L = forward(X.ravel(), Y.ravel(), np.zeros(X.size))
            lx, ly = L[:, 0].reshape(n, n), L[:, 1].reshape(n, n)
            img = np.empty((n, n, 3), np.float64)
            img[:] = COL["grass"]
            img[is_foot(lx, ly)] = COL["foot"]
            img[is_road(lx, ly)] = COL["road"]
            img[is_roof(lx, ly)] = COL["roof"]
            img += rng.normal(0, 6, img.shape)
            name = f"r{r}_c{c}"
            Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).save(d / "tiles" / f"{name}.png")
            cx0, cy1 = x0 + claim_shift[0], y1 + claim_shift[1]
            (d / "tiles" / f"{name}.pgw").write_text(f"{GSD}\n0.0\n0.0\n{-GSD}\n{cx0 + GSD / 2:.3f}\n{cy1 - GSD / 2:.3f}\n")
            tiles.append({"file": f"tiles/{name}.png", "world_file": f"tiles/{name}.pgw", "row": r, "col": c,
                          "geotransform_gdal": [cx0, GSD, 0, cy1, 0, -GSD],
                          "sha256": hashlib.sha256((d / "tiles" / f"{name}.png").read_bytes()).hexdigest()})
    (d / "manifest.json").write_text(json.dumps({"crs": "EPSG:28992", "gsd_m": GSD, "licence": "CC BY 4.0 (test)",
                                                 "attribution": OR.ATTRIBUTION, "tiles": tiles}))
    return d


def make_release(d: Path):
    """A junction: E-W road (|y| < 5, |x| <= 60), N-S roads north at x = 0 and south at x = -40, footways along all
    of them, one 10.9 m building, a two-segment NWB centreline on y = 0 and the DEMO-2 tree instance."""
    d.mkdir(parents=True, exist_ok=True)
    G, F, FR, FD = T2._grid, T2._feature, T2.FRAME, T2.FD
    feats = []
    roads = [G(-60, 60, -5, 5, 1.0), G(-4, 4, 5, 39, 1.0), G(-44, -36, -39, -5, 1.0)]
    for k, (P, T) in enumerate(roads):
        feats.append(F(f"f-road-{k}", "road", P, T, [], [["nl.bgt.wegdeel", f"r{k}"]], "asphalt"))
    foots = [G(-60, -4, 5, 9, 1.12), G(4, 60, 5, 9, 1.12), G(-60, -44, -9, -5, 1.12), G(-36, 60, -9, -5, 1.12),
             G(-8, -4, 9, 39, 1.12), G(4, 8, 9, 39, 1.12), G(-48, -44, -39, -9, 1.12), G(-36, -32, -39, -9, 1.12)]
    for k, (P, T) in enumerate(foots):
        feats.append(F(f"f-foot-{k}", "footway", P, T, [], [["nl.bgt.wegdeel", f"fw{k}"]], "pavement"))
    PB, TB = T2._box(BLD[0], BLD[1], BLD[2], BLD[3], 1.12, 12.0)
    TB = np.concatenate([TB, [(4, 5, 6), (4, 6, 7)]])            # (the box fixture's first 2 faces are the roof)
    feats.append(F("f-bld-1", "building", PB, TB[2:], [], [["nl.3dbag", "b1"]], "building"))
    for k, (x0, x1, a, b) in enumerate(((-60, 0, "J1", "J2"), (0, 60, "J2", "J3"))):
        PL = np.array([(x, 0.0, 1.0) for x in np.linspace(x0, x1, 7)])
        feats.append(F(f"f-cl-{k}", "road_centerline", PL, np.zeros((0, 3), np.int64),
                       [["src_stt_naam", "Teststraat"], ["src_jte_id_beg", a], ["src_jte_id_end", b],
                        ["src_rijrichtng", "B"], ["src_bst_code", "RB"], ["over_deck_permille", 0], ["part", 0]],
                       [["nl.nwb.wegvakken", f"10{k}"]], "centerline"))
    PT, TT = T2._box(-0.15, 0.15, -0.15, 0.15, 0.0, 3.0)
    feats.append(F("f-tree-1", "tree", PT + [50, 12, 1.12], TT, [], [["nl.ahn4.canopy", "t1"]], "bark"))
    feats.sort(key=lambda f: f["feature_id"])
    (d / "features.arrow").write_bytes(pf.features_arrow([pf.feature_record_bytes(f) for f in feats], FR.to_record()))
    (d / "visual.glb").write_bytes(products_real.visual_glb(feats, FR))
    (d / "collision.o3col").write_bytes(products_real.collision_o3col(feats, FR))
    mat_of = {"road": "o3e.mat.asphalt", "footway": "o3e.mat.paving_block", "building": "o3e.mat.facade_generic",
              "road_centerline": "o3e.mat.road_marking", "tree": "o3e.mat.bark"}
    (d / "materials.json").write_text(json.dumps({"assignments": [[f["feature_id"], mat_of[f["class"]], "r", "DEDUCED"]
                                                                  for f in feats], "materials": T2.MATERIALS}))
    rows = [{"feature_id": "f-tree-1", "class": "tree", "asset_id": T2.ASSET,
             "anchor_q": [int(v) for v in FR.local_to_ecef_q(np.array([[50.0, 12.0, 1.12]]))[0]],
             "yaw_mdeg": 0, "scale_ppm": [1000000, 1000000, 1000000], "height_mm": 3000, "crown_diameter_mm": 3000,
             "seed": 1, "kind": "INFERRED", "visual": "VISUAL-ONLY", "collision": "feature-proxy"}]
    (d / "instances.arrow").write_bytes(pf.instances_arrow(rows, FR.to_record(),
                                                           [{"asset_id": T2.ASSET, "kind": "tree", "name": "t"}]))
    PA, TA = T2._box(-1, 1, -0.2, 0.2, 0, 3)
    (d / "assets.glb").write_bytes(T2._glb([(T2.ASSET, [(PA, TA, 0)])], [{"name": "o3e.mat.bark"}]))
    return d


def synthetic_map():
    return OR.RDMap.fit(forward, RD_BBOX, label="synthetic")


def dae_uv_triangles(path):
    """[(material, P (m,3,3) tile-relative, UV (m,3,2))] for visual geometries of one tile DAE."""
    ns = D.NS
    root = ET.parse(path).getroot()
    out = {}
    for g in root.iter(f"{ns}geometry"):
        mesh = g.find(f"{ns}mesh")
        src = {}
        for s in mesh.findall(f"{ns}source"):
            acc = s.find(f"{ns}technique_common/{ns}accessor")
            src["#" + s.get("id")] = np.array(s.find(f"{ns}float_array").text.split(), float).reshape(
                -1, int(acc.get("stride")))
        tri = mesh.find(f"{ns}triangles")
        ins = {i.get("semantic"): (int(i.get("offset")), i.get("source")) for i in tri.findall(f"{ns}input")}
        if "TEXCOORD" not in ins or "NORMAL" not in ins:
            continue
        stride = max(o for o, _ in ins.values()) + 1
        p = np.array(tri.find(f"{ns}p").text.split(), np.int64).reshape(-1, stride)
        pos = src[mesh.find(f"{ns}vertices/{ns}input").get("source")][p[:, ins["VERTEX"][0]]]
        uv = src[ins["TEXCOORD"][1]][p[:, ins["TEXCOORD"][0]]]
        out.setdefault(tri.get("material"), []).append((pos.reshape(-1, 3, 3), uv.reshape(-1, 3, 2)))
    return {k: (np.concatenate([a for a, _ in v]), np.concatenate([b for _, b in v])) for k, v in out.items()}


class Demo6Units(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = Path(os.environ.get("O3E_TEST_TMP", tempfile.gettempdir()))
        base.mkdir(parents=True, exist_ok=True)
        cls.tmp = Path(tempfile.mkdtemp(prefix="demo6u_", dir=base))
        cls.ortho_dir = make_ortho(cls.tmp / "ortho")
        cls.rm = synthetic_map()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_rdmap_fit_and_holdout(self):
        rec = self.rm.record
        self.assertLess(rec["fit_max_mm"], 0.01)
        self.assertLess(rec["holdout_max_mm"], 0.01)
        L = np.array([[13.0, -7.0, 1.0], [-55.0, 31.0, 20.0]])
        np.testing.assert_allclose(self.rm.to_rd(L), np.stack(local_to_rd(L[:, 0], L[:, 1]), axis=1), atol=1e-5)
        naive = L[:, :2] + ORIGIN_RD                           # the "no rotation" shortcut is visibly wrong
        self.assertGreater(np.abs(naive - self.rm.to_rd(L)).max(), 0.3)

    def test_rdmap_rejects_unsmooth_forward(self):
        def bad(X, Y, H):
            L = forward(X, Y, H)
            L[:, 0] += np.where(np.asarray(X) > 92800.0, 0.05, 0.0)    # 5 cm step: not a smooth projection
            return L
        with self.assertRaises(OR.OrthoError):
            OR.RDMap.fit(bad, RD_BBOX)

    def test_pixel_centre_convention_and_raster_orientation(self):
        from PIL import Image
        d = self.tmp / "conv"
        (d / "tiles").mkdir(parents=True)
        cols, rows = np.meshgrid(np.arange(64), np.arange(64))
        a = np.stack([cols * 3, rows * 3, np.zeros_like(cols)], axis=2).astype(np.uint8)
        Image.fromarray(a).save(d / "tiles" / "a.png")
        (d / "tiles" / "a.pgw").write_text("0.5\n0\n0\n-0.5\n1000.25\n2031.75\n")   # centre of the top-left pixel
        (d / "manifest.json").write_text(json.dumps({"crs": "EPSG:28992", "tiles": [
            {"file": "tiles/a.png", "world_file": "tiles/a.pgw", "geotransform_gdal": [1000, 0.5, 0, 2032, 0, -0.5],
             "sha256": hashlib.sha256((d / "tiles" / "a.png").read_bytes()).hexdigest()}]}))
        o = OR.Ortho(d)
        v, ok = o.sample(np.array([1000.0 + 20.5 * 0.5, 1000.0 + 21.0 * 0.5]), np.array([2032 - 10.5 * 0.5] * 2))
        self.assertTrue(ok.all())
        np.testing.assert_allclose(v[:, 0], [60.0, 61.5])         # col 20 centre exactly; 20.5 interpolated
        np.testing.assert_allclose(v[:, 1], [30.0, 30.0])         # row 10 (row 0 = north)
        ident = OR.RDMap(np.array([[0.0, 0.0], [1.0, 0.0], [0.0, 1.0]] + [[0.0, 0.0]] * 11), [0, 0, 0], 1.0, {})
        tex, cov = OR.raster(ident, o, 1004.0, 2004.0, 16.0, 32, 0.0)
        self.assertEqual(cov, 1.0)
        # texel (row 0, col 0) centre = (1004.25, 2019.75) = mosaic pixel (col 8, row 24): north row first
        np.testing.assert_array_equal(tex[0, 0, :2], [24, 72])
        np.testing.assert_array_equal(tex[31, 31, :2], [117, 165])
        uv = OR.photo_uv(np.array([[[1004.25, 2019.75, 0.0]] * 3]), 1004.0, 2004.0, 16.0)[0, 0]
        self.assertEqual((int((1 - uv[1]) * 32), int(uv[0] * 32)), (0, 0))   # Collada v up -> row 0 at v = 1

    def test_ortho_fails_closed_on_bad_inputs(self):
        d = self.tmp / "bad"
        shutil.copytree(self.ortho_dir, d)
        man = json.loads((d / "manifest.json").read_text())
        man["tiles"][0]["geotransform_gdal"][0] += 0.5              # world file and manifest disagree
        (d / "manifest.json").write_text(json.dumps(man))
        with self.assertRaises(OR.OrthoError):
            OR.Ortho(d)
        man["tiles"][0]["geotransform_gdal"][0] -= 0.5
        man["tiles"][1]["sha256"] = "0" * 64
        (d / "manifest.json").write_text(json.dumps(man))
        with self.assertRaises(OR.OrthoError):
            OR.Ortho(d)

    def _reg(self, ortho_dir):
        rel = make_release(self.tmp / "rel_u") if not (self.tmp / "rel_u").exists() else self.tmp / "rel_u"
        from beamng.release import Release
        from beamng import mesh as M
        tris, labs = [], []
        for vm in Release(rel).visual_meshes():
            if vm["class"] not in ("road", "footway"):
                continue
            fn, _ = M.face_normals(vm["P"], vm["T"])
            C = vm["P"][vm["T"][fn[:, 2] > 0.7]]
            tris.append(C)
            labs.append(np.full(len(C), 1 if vm["class"] == "road" else 2))
        return OR.register(self.rm, OR.Ortho(ortho_dir), np.concatenate(tris), np.concatenate(labs),
                           [(-40.0, -1.6), (20.0, -1.6)], 1.0)

    def test_registration_passes_on_aligned_photo(self):
        r = self._reg(self.ortho_dir)
        self.assertTrue(r["pass"], {k: v for k, v in r.items() if k != "windows"})
        self.assertLess(r["offset_abs_m"], 0.1)

    def test_registration_fails_on_misregistered_photo(self):
        for shift in ((1.0, 0.0), (0.0, 0.5)):
            r = self._reg(make_ortho(self.tmp / f"mis_{shift[0]}_{shift[1]}", claim_shift=shift))
            self.assertFalse(r["pass"], shift)
            np.testing.assert_allclose(r["offset_m"], shift, atol=0.15)

    def test_registration_inconclusive_with_one_edge_direction(self):
        rel = make_release(self.tmp / "rel_u") if not (self.tmp / "rel_u").exists() else self.tmp / "rel_u"
        from beamng.release import Release
        tris, labs = [], []
        for vm in Release(rel).visual_meshes():
            if vm["feature_id"] in ("f-road-0", "f-foot-0", "f-foot-1", "f-foot-2", "f-foot-3"):
                tris.append(vm["P"][vm["T"]])
                labs.append(np.full(len(vm["T"]), 1 if vm["class"] == "road" else 2))
        r = OR.register(self.rm, OR.Ortho(self.ortho_dir), np.concatenate(tris), np.concatenate(labs),
                        [(-20.0, 0.0)], 1.0, half=20.0)
        self.assertFalse(r["pass"])
        self.assertLess(r["edge_isotropy"], OR.REG_MIN_ISOTROPY)

    def test_roof_offset_measures_lean(self):
        x0, x1, y0, y1 = BLD
        P = np.array([(x0, y0, 12.0), (x1, y0, 12.0), (x1, y1, 12.0), (x0, y1, 12.0)])
        C = P[np.array([(0, 1, 2), (0, 2, 3)])]
        r = OR.roof_offset(self.rm, OR.Ortho(self.ortho_dir), C, 12.0, 10.9)
        self.assertTrue(r["ok"], r)
        np.testing.assert_allclose(r["offset_m"], LEAN, atol=0.12)
        self.assertFalse(OR.roof_offset(self.rm, OR.Ortho(self.ortho_dir), C, 12.0, 80.0)["ok"])


class Demo6Build(unittest.TestCase):
    """Whole package with and without the photo, from the same synthetic release."""

    @classmethod
    def setUpClass(cls):
        base = Path(os.environ.get("O3E_TEST_TMP", tempfile.gettempdir()))
        base.mkdir(parents=True, exist_ok=True)
        cls.tmp = Path(tempfile.mkdtemp(prefix="demo6b_", dir=base))
        (cls.tmp / "route.json").write_text(json.dumps(ROUTE))
        cls.rel = make_release(cls.tmp / "rel")
        cls.ortho = make_ortho(cls.tmp / "ortho")
        q = lambda *a: None
        cls.plain = B.build(cls.rel, cls.tmp / "plain", cls.tmp / "route.json", None, log=q, write_zip=False)
        with mock.patch.object(OR, "release_forward", lambda rel: (forward, RD_BBOX, "synthetic")):
            cls.rep = B.build(cls.rel, cls.tmp / "photo", cls.tmp / "route.json", None, log=q, write_zip=False,
                              ortho_root=cls.ortho)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def _lvl(self, name):
        return next(((self.tmp / name / "package") / "levels").iterdir())

    def _nodes(self, name):
        lvl = self._lvl(name)
        pkg = lvl.parents[1]
        out = {}
        for f in (lvl / "main").rglob("items.level.json"):
            for line in f.read_text().splitlines():
                o = json.loads(line)
                if o.get("class") == "TSStatic":
                    for nd in D.read_dae(pkg / o["shapeName"].lstrip("/"))["nodes"]:
                        key = "collision:" + nd["material"] if nd["name"] == D.COLLISION_NODE else nd["material"]
                        out.setdefault(key, []).append(nd["tris"] + np.array(o["position"], float))
        return {k: np.concatenate(v) for k, v in out.items()}

    @staticmethod
    def _sorted(t):
        t = np.round(t.reshape(len(t), 9), 4)
        return t[np.lexsort(t.T[::-1])]

    def test_package_ok_and_registered(self):
        self.assertTrue(self.rep["check"]["references_ok"], self.rep["check"]["errors"])
        o = self.rep["ortho"]
        self.assertTrue(o["registration"]["pass"])
        self.assertLess(o["registration"]["offset_abs_m"], 0.1)
        self.assertEqual(o["counts"]["roof_buildings_photo"], 1)
        np.testing.assert_allclose(o["roofs"]["f-bld-1"]["offset_m"], LEAN, atol=0.12)
        readme = (self.tmp / "photo" / "README.md").read_text()
        self.assertIn(OR.ATTRIBUTION, readme)
        self.assertNotIn("Luchtfoto", (self.tmp / "plain" / "README.md").read_text())

    def test_collision_and_carriageway_unchanged(self):
        a, b = self._nodes("plain"), self._nodes("photo")
        ca = sorted(k for k in a if k.startswith("collision:"))
        self.assertEqual(ca, sorted(k for k in b if k.startswith("collision:")))
        for k in ca:
            np.testing.assert_array_equal(self._sorted(a[k]), self._sorted(b[k]))
        asph = LV.visual_material_name("o3e.mat.asphalt")
        np.testing.assert_array_equal(self._sorted(a[asph]), self._sorted(b[asph]))
        ma = json.loads((self._lvl("plain") / "art/o3e/main.materials.json").read_text())
        mb = json.loads((self._lvl("photo") / "art/o3e/main.materials.json").read_text())
        self.assertEqual({k: v for k, v in ma.items() if "groundType" in v},
                         {k: v for k, v in mb.items() if "groundType" in v})
        self.assertEqual(ma[asph], mb[asph])
        photo = [k for k in b if k.startswith("o3e_v_photo_")]
        self.assertTrue(photo)
        for k in photo:                                           # no carriageway triangle took the photo
            c = b[k].mean(axis=1)
            self.assertFalse(is_road(c[:, 0], c[:, 1])[c[:, 2] < 5].any())

    def test_delivered_uvs_show_the_right_place(self):
        """End to end: every photo triangle's centroid, looked up in the delivered PNG at its delivered UV, shows
        the colour the synthetic photo has at that place (footway, or the roof displaced by its lean)."""
        from PIL import Image
        lvl = self._lvl("photo")
        mats = json.loads((lvl / "art/o3e/main.materials.json").read_text())
        hits = total = roof_hits = roof_total = 0
        for dae in sorted((lvl / "art/o3e/tiles").glob("*.dae")):
            tx, ty = [int(v.replace("m", "-")) for v in dae.stem.split("_")[1:]]
            for mat, (P, UV) in dae_uv_triangles(dae).items():
                if not mat.startswith("o3e_v_photo_"):
                    continue
                img_p = lvl.parents[1] / mats[mat]["Stages"][0]["baseColorMap"].lstrip("/")
                img = np.asarray(Image.open(img_p).convert("RGB"), float)
                n = img.shape[0]
                self.assertEqual(img.shape[:2], (n, n))
                self.assertEqual(n & (n - 1), 0, "power-of-two texture")
                # look-up points: each centroid, plus points just inside every corner (corner weight 0.96): roof
                # corners only show roof colour if the measured lean was applied to the roof UVs
                W = [np.full(3, 1 / 3)] + [np.roll([0.96, 0.02, 0.02], k) for k in range(3)]
                for w in W:
                    c = np.einsum("k,mkd->md", w, P) + [tx * 128, ty * 128, 0]
                    uv = np.einsum("k,mkd->md", w, UV)
                    px = img[np.clip(((1 - uv[:, 1]) * n).astype(int), 0, n - 1),
                             np.clip((uv[:, 0] * n).astype(int), 0, n - 1)]
                    for (x, y, z), got in zip(c, px):
                        exp = np.array(expected_colour(x, y, z), float)
                        ok = np.abs(got - exp).max() < 30
                        total += 1
                        hits += ok
                        if z > 5:
                            roof_total += 1
                            roof_hits += ok
        self.assertGreater(total, 400)
        self.assertGreater(hits / total, 0.97, (hits, total))
        self.assertEqual(roof_hits, roof_total, "every roof look-up point shows the (displaced) roof")
        self.assertGreaterEqual(roof_total, 8)

    def test_roofs_only_leaves_the_ground_alone(self):
        with mock.patch.object(OR, "release_forward", lambda rel: (forward, RD_BBOX, "synthetic")):
            rep = B.build(self.rel, self.tmp / "roofs", self.tmp / "route.json", None, log=lambda *a: None,
                          write_zip=False, ortho_root=self.ortho, ortho_ground=False)
        self.assertEqual(rep["ortho"]["counts"]["ground_tris"], 0)
        self.assertEqual(rep["ortho"]["surfaces"]["ground"], [])
        self.assertTrue(rep["ortho"]["registration"]["pass"])

    def test_misregistered_photo_refuses_to_build(self):
        bad = make_ortho(self.tmp / "ortho_bad", claim_shift=(1.0, 0.0))
        with mock.patch.object(OR, "release_forward", lambda rel: (forward, RD_BBOX, "synthetic")):
            with self.assertRaises(OR.OrthoError):
                B.build(self.rel, self.tmp / "bad", self.tmp / "route.json", None, log=lambda *a: None,
                        write_zip=False, ortho_root=bad)
        self.assertFalse((self.tmp / "bad" / "package").exists())


REAL_REL = (Path.home() / "open3dearth-data/out/reg4/rot/releases"
            / "da5521efed7f205b3ba5b58923efa64b93d6ce9bab78e12fb4266069e2b69b55")


@unittest.skipUnless(REAL_REL.is_dir(), "real Rotterdam release not on this machine")
class Demo6RealFrame(unittest.TestCase):
    def test_release_forward_reproduces_record_and_fits(self):
        from beamng.release import Release
        try:
            fwd, bbox, label = OR.release_forward(Release(REAL_REL))
        except Exception as e:                                    # grids absent -> the geodesy authority says so
            self.skipTest(f"geodesy unavailable: {e}")
        m = OR.RDMap.fit(fwd, bbox, label=label)
        self.assertLess(m.record["holdout_max_mm"], 1.0)
        # the frame axes are rotated ~0.71 deg from RD grid north at Rotterdam (meridian convergence)
        a = m.window_affine(-64, -64, 128, 0.0)
        self.assertAlmostEqual(np.degrees(np.arctan2(a[1, 1], a[0, 1])), -0.712, delta=0.01)


if __name__ == "__main__":
    unittest.main()
