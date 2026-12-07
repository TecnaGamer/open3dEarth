"""DEMO-2 tests: BeamNG export adapter (compiler/adapters/beamng/DESIGN.md). Synthetic release fixtures only; the real
package is built and checked by compiler/adapters/beamng/run.py.

Run: O3E_TEST_TMP=... nice -n 19 <venv python> -I -B -m unittest discover -s compiler/tests -t . -p test_demo2.py
"""
import hashlib
import json
import os
import shutil
import struct
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "compiler" / "adapters")]

from beamng import build as B  # noqa: E402
from beamng import check as CK  # noqa: E402
from beamng import dae as D  # noqa: E402
from beamng import level as LV  # noqa: E402
from beamng import mesh as M  # noqa: E402
from beamng import route as RT  # noqa: E402
from compiler import canon  # noqa: E402
from compiler import product_formats as pf  # noqa: E402
from compiler.coordinates import frame_from_geodetic  # noqa: E402
from compiler.real import products_real  # noqa: E402

FRAME = frame_from_geodetic(51.905, 4.470, 45.0)
FD = FRAME.digest
ASSET = "sha256:" + "ab" * 32


def _grid(x0, x1, y0, y1, z, step=2.0):
    xs = np.arange(x0, x1 + 1e-9, step)
    ys = np.arange(y0, y1 + 1e-9, step)
    P = np.array([(x, y, z) for y in ys for x in xs], np.float64)
    nx = len(xs)
    T = []
    for j in range(len(ys) - 1):
        for i in range(nx - 1):
            a, b, c, d = j * nx + i, j * nx + i + 1, (j + 1) * nx + i, (j + 1) * nx + i + 1
            T += [(a, b, d), (a, d, c)]                       # CCW seen from +z
    return P, np.array(T, np.int64)


def _box(x0, x1, y0, y1, z0, z1):
    P = np.array([(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
                  (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], np.float64)
    T = np.array([(4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4), (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6),
                  (3, 0, 4), (3, 4, 7)], np.int64)                # outward CCW, no floor
    return P, T


def _feature(fid, cls, P, T, attrs, keys, material):
    return {"schema": "o3e.feature", "schema_version": 1, "feature_id": fid, "class": cls, "kind": "INFERRED",
            "frame": FD, "observations": [], "external_keys": keys,
            "attributes": sorted([["material", material]] + attrs), "assertions": [],
            "positions_q": FRAME.local_to_ecef_q(P).reshape(-1, 3), "triangles": np.asarray(T, np.int64).reshape(-1, 3)}


def _glb(meshes, materials):
    """Minimal GLB writer for the asset fixture: meshes [(name, [(P_enu, T, material index)])]."""
    bins, views, accs, gm = [], [], [], []
    off = 0
    for name, prims in meshes:
        ps = []
        for P, T, mi in prims:
            gl = np.stack([P[:, 0], P[:, 2], -P[:, 1]], axis=1).astype("<f4")
            for arr, typ, comp in ((gl, "VEC3", 5126), (np.asarray(T).astype("<u4").ravel(), "SCALAR", 5125)):
                raw = arr.tobytes()
                raw += b"\0" * (-len(raw) % 4)
                views.append({"buffer": 0, "byteOffset": off, "byteLength": len(raw)})
                acc = {"bufferView": len(views) - 1, "componentType": comp, "type": typ,
                       "count": int(len(arr) if typ == "VEC3" else arr.size)}
                accs.append(acc)
                bins.append(raw)
                off += len(raw)
            ps.append({"attributes": {"POSITION": len(accs) - 2}, "indices": len(accs) - 1, "material": mi, "mode": 4})
        gm.append({"name": name, "primitives": ps})
    binary = b"".join(bins)
    g = {"asset": {"version": "2.0"}, "meshes": gm, "materials": materials, "accessors": accs, "bufferViews": views,
         "buffers": [{"byteLength": len(binary)}], "nodes": [], "scenes": [{"nodes": []}], "scene": 0}
    js = json.dumps(g).encode()
    js += b" " * (-len(js) % 4)
    return (struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(js) + 8 + len(binary)) + struct.pack("<I4s", len(js), b"JSON")
            + js + struct.pack("<I4s", len(binary), b"BIN\x00") + binary)


MATERIALS = [
    {"id": "o3e.mat.asphalt", "pbr": {"base_color_factor_ppm": [48172, 48172, 57805, 1000000], "metallic_permille": 0,
                                     "roughness_permille": 900}, "uv_tile_mm": 4000},
    {"id": "o3e.mat.paving_block", "pbr": {"base_color_factor_ppm": [401978, 376262, 327778, 1000000],
                                          "metallic_permille": 0, "roughness_permille": 850}, "uv_tile_mm": 2000},
    {"id": "o3e.mat.facade_generic", "pbr": {"base_color_factor_ppm": [630757, 564712, 467784, 1000000],
                                            "metallic_permille": 0, "roughness_permille": 800}, "uv_tile_mm": 3000},
    {"id": "o3e.mat.water", "pbr": {"base_color_factor_ppm": [34340, 116971, 287441, 1000000],
                                   "metallic_permille": 0, "roughness_permille": 50}, "uv_tile_mm": 8000},
    {"id": "o3e.mat.road_marking", "pbr": {"base_color_factor_ppm": [1000000, 686685, 0, 1000000],
                                          "metallic_permille": 0, "roughness_permille": 600}, "uv_tile_mm": 1000},
    {"id": "o3e.mat.bark", "pbr": {"base_color_factor_ppm": [107023, 61246, 34340, 1000000], "metallic_permille": 0,
                                  "roughness_permille": 950}, "uv_tile_mm": 1000},
]


def make_release(d: Path, road_mutator=None, flip_patch=False, hole=False, step=False):
    """Synthetic release: a 300 m x 10 m road (2 m grid) from x = -150 to 150 crossing tile seams at x = 0 and 128,
    footways either side, a building, a water quad, a two-segment NWB centreline, a tree instance, one marking."""
    d.mkdir(parents=True, exist_ok=True)
    feats = []
    P, T = _grid(-150, 150, -5, 5, 1.0)
    if road_mutator:
        P = road_mutator(P)
    if hole:
        c = P[T].mean(axis=1)
        T = T[~((np.abs(c[:, 0] - 40) < 1.5) & (np.abs(c[:, 1] + 1.6) < 1.5))]
    if flip_patch:
        c = P[T].mean(axis=1)
        m = (np.abs(c[:, 0] + 60) < 1.5) & (np.abs(c[:, 1] + 1.6) < 1.5)
        T[m] = T[m][:, ::-1]
    if step:                                     # vertical 5 cm step at x = 70: two road features, no ramp
        c = P[T].mean(axis=1)
        hi = c[:, 0] > 70.0
        P2 = P.copy()
        P2[:, 2] += 0.05
        feats.append(_feature("f-road-2", "road", P2, T[hi], [], [["nl.bgt.wegdeel", "r2"]], "asphalt"))
        T = T[~hi]
    feats.append(_feature("f-road-1", "road", P, T, [], [["nl.bgt.wegdeel", "r1"]], "asphalt"))
    for k, (y0, y1) in enumerate(((5, 9), (-9, -5))):
        P2, T2 = _grid(-150, 150, y0, y1, 1.12)
        feats.append(_feature(f"f-foot-{k}", "footway", P2, T2, [], [["nl.bgt.wegdeel", f"fw{k}"]], "pavement"))
    PB, TB = _box(10, 30, 12, 30, 1.12, 15.0)
    feats.append(_feature("f-bld-1", "building", PB, TB, [], [["nl.3dbag", "b1"]], "building"))
    PW, TW = _grid(-60, -20, -40, -20, 0.2, step=10.0)
    feats.append(_feature("f-water-1", "water", PW, TW, [], [["nl.bgt.waterdeel", "w1"]], "water"))
    for k, (x0, x1, a, b) in enumerate(((-150, 0, "J1", "J2"), (0, 150, "J2", "J3"))):
        PL = np.array([(x, 0.0, 1.0) for x in np.linspace(x0, x1, 7)])
        feats.append(_feature(f"f-cl-{k}", "road_centerline", PL, np.zeros((0, 3), np.int64),
                              [["src_stt_naam", "Teststraat"], ["src_jte_id_beg", a], ["src_jte_id_end", b],
                               ["src_rijrichtng", "B"], ["src_bst_code", "RB"], ["over_deck_permille", 0],
                               ["part", 0]], [["nl.nwb.wegvakken", f"10{k}"]], "centerline"))
    PT, TT = _box(-0.15, 0.15, -0.15, 0.15, 0.0, 3.0)
    feats.append(_feature("f-tree-1", "tree", PT + [50, 12, 1.12], TT, [], [["nl.ahn4.canopy", "t1"]], "bark"))
    feats.sort(key=lambda f: f["feature_id"])
    blobs = [pf.feature_record_bytes(f) for f in feats]
    (d / "features.arrow").write_bytes(pf.features_arrow(blobs, FRAME.to_record()))
    (d / "visual.glb").write_bytes(products_real.visual_glb(feats, FRAME))
    (d / "collision.o3col").write_bytes(products_real.collision_o3col(feats, FRAME))
    mat_of = {"road": "o3e.mat.asphalt", "footway": "o3e.mat.paving_block", "building": "o3e.mat.facade_generic",
              "water": "o3e.mat.water", "road_centerline": "o3e.mat.road_marking", "tree": "o3e.mat.bark"}
    (d / "materials.json").write_text(json.dumps({"assignments": [[f["feature_id"], mat_of[f["class"]], "r", "DEDUCED"]
                                                                  for f in feats], "materials": MATERIALS}))
    asset_index = [{"asset_id": ASSET, "kind": "tree", "name": "tree_test"}]
    rows = [{"feature_id": "f-tree-1", "class": "tree", "asset_id": ASSET,
             "anchor_q": [int(v) for v in FRAME.local_to_ecef_q(np.array([[50.0, 12.0, 1.12]]))[0]],
             "yaw_mdeg": 90000, "scale_ppm": [1000000, 1000000, 2000000], "height_mm": 6000,
             "crown_diameter_mm": 3000, "seed": 1, "kind": "INFERRED", "visual": "VISUAL-ONLY",
             "collision": "feature-proxy"}]
    (d / "instances.arrow").write_bytes(pf.instances_arrow(rows, FRAME.to_record(), asset_index))
    PA, TA = _box(-1, 1, -0.2, 0.2, 0, 3)                       # asymmetric: yaw is observable
    (d / "assets.glb").write_bytes(_glb([(ASSET, [(PA, TA, 0)])], [{"name": "o3e.mat.bark"}]))
    run = FRAME.local_to_ecef_q(np.array([[-100.0, 0.0, 1.0], [100.0, 0.0, 1.0]])) - np.array(FRAME.origin_q)
    (d / "markings.json").write_text(json.dumps({"frame": FD, "frame_record": FRAME.to_record(), "markings": [
        {"marking_id": "mk-1", "colour_class": "white", "width_mm": 100, "geometry_kind": "line",
         "pieces": [{"runs_q": [[int(v) for v in run.ravel()]]}]}]}))
    return d


def make_textures(d: Path):
    from PIL import Image
    (d / "asphalt").mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (8, 8), (90, 90, 90)).save(d / "asphalt" / "color.png")
    Image.new("RGB", (8, 8), (128, 128, 255)).save(d / "asphalt" / "normal.png")
    (d / "facade_window").mkdir(exist_ok=True)
    Image.new("RGB", (8, 8), (200, 0, 0)).save(d / "facade_window" / "color.png")     # sha256 will not match
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    man = {"normal_convention": "OpenGL (+Y up, glTF)", "materials": [
        {"name": "asphalt", "licence": "CC0-1.0", "repeat_size_m": [2.0, 2.0], "asset_id": "X", "source_page": "x",
         "files": {"color": {"file": "asphalt/color.png", "sha256": sha(d / "asphalt" / "color.png")},
                   "normal": {"file": "asphalt/normal.png", "sha256": sha(d / "asphalt" / "normal.png")}}},
        {"name": "facade_window", "licence": "CC0-1.0", "repeat_size_m": [13, 13],
         "files": {"color": {"file": "facade_window/color.png", "sha256": "0" * 64}}}]}
    (d / "manifest.json").write_text(json.dumps(man))
    return d


ROUTE = {"level_route_id": "test", "segments": ["100", "101"], "lane_offset_m": 1.6,
         "cameras": [0.02, 0.12, 0.22, 0.32, 0.42, 0.52, 0.62, 0.72, 0.82, 0.92]}


class Demo2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = Path(os.environ.get("O3E_TEST_TMP", tempfile.gettempdir()))
        base.mkdir(parents=True, exist_ok=True)
        cls.tmp = Path(tempfile.mkdtemp(prefix="demo2_", dir=base))
        (cls.tmp / "route.json").write_text(json.dumps(ROUTE))
        cls.tex = make_textures(cls.tmp / "tex")
        cls.rel = make_release(cls.tmp / "rel")
        cls.out = cls.tmp / "out"
        cls.rep = B.build(cls.rel, cls.out, cls.tmp / "route.json", cls.tex, log=lambda *a: None)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def _nodes(self):
        pkg = self.out / "package"
        lvl = next((pkg / "levels").iterdir())
        for f in (lvl / "main").rglob("items.level.json"):
            for line in f.read_text().splitlines():
                o = json.loads(line)
                if o.get("class") == "TSStatic":
                    for nd in D.read_dae(pkg / o["shapeName"].lstrip("/"))["nodes"]:
                        yield o, nd

    def _build(self, name, **kw):
        rel = make_release(self.tmp / f"rel_{name}", **kw)
        return B.build(rel, self.tmp / f"out_{name}", self.tmp / "route.json", None, log=lambda *a: None,
                       write_zip=False)

    # ---- happy path ------------------------------------------------------------------------------------------------
    def test_package_passes(self):
        ck = self.rep["check"]
        self.assertEqual(ck["errors"], [])
        self.assertTrue(ck["route"]["pass"], ck["route"]["gaps"][:3] + ck["route"]["steps"][:3])
        self.assertAlmostEqual(ck["route"]["length_m"], 300.0, delta=0.5)
        self.assertEqual(ck["cameras"], 10)
        self.assertTrue((self.out / "o3e_rotterdam_demo2.zip").is_file())
        self.assertTrue((self.out / "README.md").read_text().count("o3e_cam") >= 10)
        self.assertFalse(any(p.name.startswith(".tmp-build") for p in self.out.iterdir()))

    def test_spawn_and_cameras_on_collision(self):
        route = json.loads((self.out / "route.json").read_text())
        self.assertTrue(route["spawn"]["on_collision"])
        self.assertAlmostEqual(route["spawn"]["position"][2], 1.5, places=3)
        self.assertAlmostEqual(route["spawn"]["position"][1], -1.6, delta=0.05)    # right lane of +x travel
        cams = json.loads((self.out / "cameras.json").read_text())["cameras"]
        self.assertEqual(len(cams), 10)
        for c in cams:
            self.assertTrue(c["on_collision"])
            self.assertAlmostEqual(c["position"][2], 1.0 + RT.EYE_HEIGHT_M, places=3)
            r = np.array(c["rotationMatrix"]).reshape(3, 3)
            np.testing.assert_allclose(r @ r.T, np.eye(3), atol=1e-5)
            np.testing.assert_allclose(r[1], c["direction"], atol=1e-5)          # row Y = view direction
            self.assertGreater(np.linalg.det(r), 0.999)

    def test_collision_reproduces_o3col_exactly(self):
        """I1/I2: every delivered collision vertex is an o3col vertex (ENU) within the 0.1 mm text rounding, water is
        absent (I4), visual-only things (markings, asset crowns) are absent."""
        pkg = self.out / "package"
        lvl = next((pkg / "levels").iterdir())
        objs = [json.loads(l) for f in (lvl / "main").rglob("items.level.json") for l in f.read_text().splitlines()]
        got = []
        for o in objs:
            if o.get("class") == "TSStatic":
                for nd in D.read_dae(pkg / o["shapeName"].lstrip("/"))["nodes"]:
                    if nd["name"] == D.COLLISION_NODE:
                        got.append(nd["tris"] + np.array(o["position"], float))
        got = np.concatenate(got)
        col = pf.read_o3col((self.rel / "collision.o3col").read_bytes())
        V = pf.collision_enu(col, FRAME)
        phys = np.array([s["physics_material"] for s in col["header"]["surfaces"]])[col["S"]]
        want = V[col["T"][phys != "water_surface"]]
        self.assertEqual(len(got), len(want))
        key = lambda a: np.round(a.reshape(len(a), 9), 3)
        g, w = key(got), key(want)
        g, w = g[np.lexsort(g.T[::-1])], w[np.lexsort(w.T[::-1])]
        np.testing.assert_allclose(g, w, atol=2e-4)

    def test_visual_axes_and_uvs(self):
        """glTF -> ENU conversion and world-space UVs: the road's visual vertices sit at the release ENU positions,
        and UV = world xy / repeat (2 m textured asphalt)."""
        pkg = self.out / "package"
        lvl = next((pkg / "levels").iterdir())
        mats = json.loads((lvl / "art/o3e/main.materials.json").read_text())
        asph = mats[LV.visual_material_name("o3e.mat.asphalt")]
        self.assertTrue(asph["Stages"][0]["baseColorMap"].endswith("asphalt_b.color.png"))
        self.assertEqual(mats[LV.collision_material_name("ASPHALT")]["groundType"], "ASPHALT")
        self.assertNotIn("baseColorMap", mats[LV.visual_material_name("o3e.mat.facade_generic.wall")]["Stages"][0],
                         "a set failing its sha256 must fall back to flat colour")
        self.assertIn("facade_window: sha256 mismatch", " ".join(self.rep["texture_problems"]))
        road = [nd["tris"] + np.array(o["position"], float) for o, nd in self._nodes()
                if nd["material"] == LV.visual_material_name("o3e.mat.asphalt")]
        road = np.concatenate(road).reshape(-1, 3)
        np.testing.assert_allclose(road.min(axis=0), [-150, -5, 1.0], atol=2e-4)
        np.testing.assert_allclose(road.max(axis=0), [150, 5, 1.0], atol=2e-4)
        P = np.array([[10.0, 2.0, 1.0], [12.0, 2.0, 1.0], [12.0, 4.0, 1.0]])
        uv = M.corner_uvs(P, np.array([[0, 1, 2]]), (2.0, 2.0))[0]
        np.testing.assert_allclose(uv, [[5, 1], [6, 1], [6, 2]])
        wall = np.array([[0.0, 0.0, 0.0], [0.0, 4.0, 0.0], [0.0, 4.0, 3.0]])    # faces +x (CCW from +x)
        uvw = M.corner_uvs(wall, np.array([[0, 1, 2]]), 1.0)[0]
        np.testing.assert_allclose(uvw[:, 1], [0, 0, 3])                         # v = height
        self.assertGreater(uvw[1, 0], uvw[0, 0])                                   # u to the viewer's right

    def test_instance_yaw_and_scale(self):
        from beamng.release import Release
        parts = list(Release(self.rel).instance_meshes())
        self.assertEqual(len(parts), 1)
        P = parts[0]["P"]
        # asset x half-length 1 m, yaw 90 deg -> extends along y; z scaled x2 -> 6 m tall
        self.assertAlmostEqual(P[:, 1].max() - P[:, 1].min(), 2.0, places=4)
        self.assertAlmostEqual(P[:, 0].max() - P[:, 0].min(), 0.4, places=4)
        self.assertAlmostEqual(P[:, 2].max() - 1.12, 6.0, places=4)

    def test_deterministic(self):
        rep2 = B.build(self.rel, self.tmp / "out_again", self.tmp / "route.json", self.tex, log=lambda *a: None)
        self.assertEqual((self.out / "o3e_rotterdam_demo2.zip").read_bytes(),
                         (self.tmp / "out_again" / "o3e_rotterdam_demo2.zip").read_bytes())
        self.assertEqual(rep2["check"]["route"]["pass"], True)

    # ---- the check must detect defects (deliberately invalid fixtures) ------------------------------------------------
    def test_detects_hole(self):
        r = self._build("hole", hole=True)["check"]["route"]
        self.assertFalse(r["pass"])
        self.assertTrue(r["gap_runs"])
        self.assertTrue(all(abs(g["x"] - 40) < 2.5 for g in r["gaps"]))

    def test_detects_5cm_step(self):
        r = self._build("step", step=True)["check"]["route"]
        self.assertFalse(r["pass"])
        self.assertFalse(r["gaps"])
        self.assertEqual(len(r["steps"]), 3)                      # one per wheel line, all at x = 70
        for st in r["steps"]:
            self.assertAlmostEqual(st["dz_m"], 0.05, places=3)
            self.assertAlmostEqual(st["x"], 70.0, delta=0.06)
            self.assertEqual((st["from"], st["to"]), ("ASPHALT", "ASPHALT"))

    def test_detects_flipped_winding(self):
        r = self._build("flip", flip_patch=True)["check"]["route"]
        self.assertFalse(r["pass"])
        self.assertGreater(r["down_only"], 0)
        self.assertTrue(all(g["down_facing_only"] for g in r["gaps"]))

    def test_detects_missing_texture_and_dangling_shape(self):
        pkg = self.tmp / "broken"
        shutil.copytree(self.out / "package", pkg)
        lvl = next((pkg / "levels").iterdir())
        next((lvl / "art/o3e/textures").rglob("*.png")).unlink()
        items = lvl / "main/MissionGroup/O3E_Tiles/items.level.json"
        lines = items.read_text().splitlines()
        o = json.loads(lines[0])
        o["shapeName"] = o["shapeName"].replace(".dae", "_missing.dae")
        items.write_text("\n".join([json.dumps(o)] + lines[1:]) + "\n")
        rep = CK.check_package(pkg, None)
        self.assertFalse(rep["references_ok"])
        txt = " ".join(rep["errors"])
        self.assertIn("missing", txt)
        self.assertIn("_missing.dae", txt)
        self.assertIn("Map", txt)

    def test_reports_lane_off_carriageway(self):
        """A lane path on the footway is reported (non_asphalt_runs, COBBLESTONE): not gated, never hidden."""
        route = json.loads((self.out / "route.json").read_text())
        lane = np.array(route["lane"])
        lane[:, 1] -= 4.6                                          # y = -6.2: wheel lines -7.0 .. -5.4 on the footway
        route["lane"] = lane.tolist()
        (self.tmp / "route_off.json").write_text(json.dumps(route))
        r = CK.check_package(self.out / "package", self.tmp / "route_off.json")["route"]
        gts = {q["ground_type"] for q in r["non_asphalt_runs"]}
        self.assertEqual(gts, {"COBBLESTONE"})
        self.assertTrue(all(q["s_to"] - q["s_from"] > 290 for q in r["non_asphalt_runs"]))

    # ---- units ---------------------------------------------------------------------------------------------------------
    def test_split_by_tuples(self):
        idx = np.arange(3000).reshape(1000, 3, 1)
        parts = list(M.split_by_tuples(idx, max_tuples=300))
        self.assertEqual(sum(len(p) for p in parts), 1000)
        self.assertTrue(all(len(np.unique(idx[p])) <= 300 for p in parts))

    def test_route_must_join(self):
        from beamng.release import Release
        cl = RT.centerlines(Release(self.rel).features()["features"], FRAME)
        cl["101"]["xyz"] = cl["101"]["xyz"] + [0, 5.0, 0]
        with self.assertRaises(RT.RouteError):
            RT.resolve(dict(ROUTE), cl)
        with self.assertRaises(RT.RouteError):
            RT.resolve(dict(ROUTE, segments=["100", "999"]), cl)

    def test_replacement_hook(self):
        """A DEMO-4 style index replaces the building's visual AND collision by the GLB (declared exception)."""
        d = self.tmp / "demo4"
        d.mkdir(exist_ok=True)
        PB, TB = _box(10, 30, 12, 30, 1.12, 25.0)                 # taller than the released 15 m box
        (d / "b.glb").write_bytes(_glb([("b", [(PB, TB, 0)])], [{"name": "brick", "pbrMetallicRoughness":
                                                                 {"baseColorFactor": [0.5, 0.2, 0.1, 1]}}]))
        sha = hashlib.sha256((d / "b.glb").read_bytes()).hexdigest()
        group = {"file": "b.glb", "sha256": sha, "usable": True, "feature_ids": ["f-bld-1"]}
        rejected = {"file": "absent.glb", "sha256": sha, "usable": False, "feature_ids": ["f-other"]}
        (d / "index.json").write_text(json.dumps({"frame_digest": FD, "groups": [group, rejected]}))
        rep = B.build(self.rel, self.tmp / "out_repl", self.tmp / "route.json", None, d / "index.json",
                      log=lambda *a: None, write_zip=False)
        self.assertEqual(rep["check"]["errors"], [])
        self.assertEqual(rep["replaced_features"], ["f-bld-1"])
        pkg = self.tmp / "out_repl" / "package"
        zmax_col = max(float((nd["tris"][:, :, 2]).max()) for f in pkg.rglob("*.dae")
                       for nd in D.read_dae(f)["nodes"] if nd["name"] == D.COLLISION_NODE)
        self.assertAlmostEqual(zmax_col, 25.0, places=3)
        bad = dict(json.loads((d / "index.json").read_text()), frame_digest="sha256:" + "0" * 64)
        (d / "bad.json").write_text(json.dumps(bad))
        with self.assertRaises(ValueError):
            B.build(self.rel, self.tmp / "out_bad", self.tmp / "route.json", None, d / "bad.json",
                    log=lambda *a: None, write_zip=False)


if __name__ == "__main__":
    unittest.main()
