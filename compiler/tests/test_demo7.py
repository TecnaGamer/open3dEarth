"""DEMO-7 tests: procedural leaf-card trees in the BeamNG adapter (compiler/adapters/beamng/DESIGN.md 13).
Synthetic fixtures only (the DEMO-2 street release with three tree instances); the real package is built by
run.py --trees.

Run: O3E_TEST_TMP=... nice -n 19 <venv python> -I -B -m unittest discover -s compiler/tests -t . -p test_demo7.py
"""
import hashlib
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

from beamng import build as B  # noqa: E402
from beamng import dae as D  # noqa: E402
from beamng import trees as TR  # noqa: E402
from beamng.release import Release  # noqa: E402
from compiler import product_formats as pf  # noqa: E402
from compiler.tests import test_demo2 as T2  # noqa: E402

ROUND = "sha256:" + "01" * 32
COLUMNAR = "sha256:" + "02" * 32
BARE = "sha256:" + "03" * 32          # bark only: no crown in the release -> keeps its released parts
FOLIAGE = {"id": "o3e.mat.foliage", "pbr": {"base_color_factor_ppm": [60000, 140000, 40000, 1000000],
                                            "metallic_permille": 0, "roughness_permille": 900}, "uv_tile_mm": 1000}
# name, anchor (local), yaw deg, scale, crown (cz, rx, rz) of the asset (bounds of the foliage part)
TREES = [("f-tree-1", ROUND, (50.0, 12.0, 1.12), 90.0, (1.0, 1.0, 1.0)),
         ("f-tree-2", COLUMNAR, (20.0, 12.0, 1.12), 30.0, (0.8, 0.8, 1.2)),
         ("f-tree-3", ROUND, (-30.0, -12.0, 1.12), 0.0, (2.0, 2.0, 1.5)),
         ("f-tree-4", BARE, (-80.0, 12.0, 1.12), 0.0, (1.0, 1.0, 1.0))]


def _ellipsoid(cz, r, rz):
    from compiler.real.assets import library as L
    v, f = L._icosphere()
    return v * [r, r, rz] + [0, 0, cz], f


def make_release(d: Path):
    d = T2.make_release(d)
    rows, idx = [], []
    for fid, asset, a, yaw, s in TREES:
        rows.append({"feature_id": fid, "class": "tree", "asset_id": asset,
                     "anchor_q": [int(v) for v in T2.FRAME.local_to_ecef_q(np.array([a]))[0]],
                     "yaw_mdeg": int(yaw * 1000), "scale_ppm": [int(v * 1e6) for v in s], "height_mm": 0,
                     "crown_diameter_mm": 0, "seed": 1, "kind": "INFERRED", "visual": "VISUAL-ONLY",
                     "collision": "feature-proxy"})
    idx = [{"asset_id": ROUND, "kind": "tree", "name": "tree_broadleaf_round"},
           {"asset_id": COLUMNAR, "kind": "tree", "name": "tree_broadleaf_columnar"},
           {"asset_id": BARE, "kind": "tree", "name": "tree_test"}]
    (d / "instances.arrow").write_bytes(pf.instances_arrow(rows, T2.FRAME.to_record(), idx))
    PB, TB = T2._box(-0.16, 0.16, -0.16, 0.16, -0.3, 5.2)
    PR, TR_ = _ellipsoid(6.8, 3.0, 3.2)
    PC, TC = _ellipsoid(6.2, 1.5, 3.8)
    (d / "assets.glb").write_bytes(T2._glb([(ROUND, [(PB, TB, 0), (PR, TR_, 1)]),
                                            (COLUMNAR, [(PB, TB, 0), (PC, TC, 1)]), (BARE, [(PB, TB, 0)])],
                                           [{"name": "o3e.mat.bark"}, {"name": "o3e.mat.foliage"}]))
    m = json.loads((d / "materials.json").read_text())
    m["materials"].append(FOLIAGE)
    (d / "materials.json").write_text(json.dumps(m))
    return d


def make_foliage(d: Path, bad_sha=False):
    """A tiny foliage set (colour + opacity, 3 x 3 leaf grid like LeafSet024) in a manifest; optionally a wrong
    opacity sha256 (must fall back to procedural leaves)."""
    from PIL import Image, ImageDraw
    (d / "foliage").mkdir(parents=True, exist_ok=True)
    c = Image.new("RGB", (96, 96), (90, 140, 60))
    o = Image.new("L", (96, 96), 0)
    dr = ImageDraw.Draw(o)
    for i in range(3):
        for j in range(3):
            dr.ellipse((j * 32 + 8, i * 32 + 2, j * 32 + 24, i * 32 + 30), fill=255)
    c.save(d / "foliage" / "color.png")
    o.save(d / "foliage" / "opacity.png")
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    man = {"normal_convention": "OpenGL", "materials": [
        {"name": "foliage", "licence": "CC0-1.0", "repeat_size_m": [0.4, 0.4], "asset_id": "LeafTest",
         "source_page": "https://example.invalid/leaf",
         "files": {"color": {"file": "foliage/color.png", "sha256": sha(d / "foliage" / "color.png")},
                   "opacity": {"file": "foliage/opacity.png",
                               "sha256": "0" * 64 if bad_sha else sha(d / "foliage" / "opacity.png")}}}]}
    (d / "manifest.json").write_text(json.dumps(man))
    return d


def nodes(out):
    pkg = out / "package"
    lvl = next((pkg / "levels").iterdir())
    for f in (lvl / "main").rglob("items.level.json"):
        for line in f.read_text().splitlines():
            o = json.loads(line)
            if o.get("class") == "TSStatic":
                for nd in D.read_dae(pkg / o["shapeName"].lstrip("/"))["nodes"]:
                    yield np.array(o["position"], float), nd


def tree_of(out):
    return {k: np.concatenate([nd["tris"] + pos for pos, nd in nodes(out) if nd["name"].startswith(k + "_")] or
                              [np.zeros((0, 3, 3))]) for k in (TR.LEAF_MATERIAL, "o3e_v_bark")}


def files(out):
    return {p.relative_to(out).as_posix(): p.read_bytes() for p in sorted(out.rglob("*")) if p.is_file()}


class Demo7(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = Path(os.environ.get("O3E_TEST_TMP", tempfile.gettempdir()))
        base.mkdir(parents=True, exist_ok=True)
        cls.tmp = Path(tempfile.mkdtemp(prefix="demo7_", dir=base))
        (cls.tmp / "route.json").write_text(json.dumps(T2.ROUTE))
        cls.rel = make_release(cls.tmp / "rel")
        cls.tex = make_foliage(cls.tmp / "tex")
        q = lambda *a: None
        cls.off = B.build(cls.rel, cls.tmp / "off", cls.tmp / "route.json", cls.tex, log=q)
        cls.on = B.build(cls.rel, cls.tmp / "on", cls.tmp / "route.json", cls.tex, log=q, trees=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_package_passes(self):
        self.assertEqual(self.on["check"]["errors"], [])
        self.assertTrue(self.on["check"]["route"]["pass"])

    def test_default_path_never_touches_tree_code(self):
        """Without the flag the package is exactly what it is when trees.py cannot run at all."""
        with mock.patch.object(TR, "tree_meshes", side_effect=AssertionError("called")), \
                mock.patch.object(TR, "leaf_atlas", side_effect=AssertionError("called")):
            B.build(self.rel, self.tmp / "off2", self.tmp / "route.json", self.tex, log=lambda *a: None)
        self.assertEqual(files(self.tmp / "off"), files(self.tmp / "off2"))
        self.assertNotIn("trees", self.off)
        mats = json.loads(next((self.tmp / "off/package/levels").iterdir()).joinpath(
            "art/o3e/main.materials.json").read_text())
        self.assertNotIn(TR.LEAF_MATERIAL, mats)
        self.assertFalse(any("alphaTest" in m for m in mats.values()))

    def test_collision_identical(self):
        col = lambda out: sorted((tuple(pos), nd["material"], nd["tris"].round(4).tobytes())
                                 for pos, nd in nodes(out) if nd["name"] == D.COLLISION_NODE)
        self.assertEqual(col(self.tmp / "off"), col(self.tmp / "on"))

    def test_deterministic_and_seeded_by_id(self):
        B.build(self.rel, self.tmp / "on2", self.tmp / "route.json", self.tex, log=lambda *a: None, trees=True)
        self.assertEqual(files(self.tmp / "on"), files(self.tmp / "on2"))
        rel = Release(self.rel)
        dims = TR.released_dims(rel.asset_meshes()[ROUND], (1, 1, 1))
        a = TR.TreeMaker().tree("x-1", "round", dims, np.zeros(3), 0.0)
        b = TR.TreeMaker().tree("x-1", "round", dims, np.zeros(3), 0.0)
        c = TR.TreeMaker().tree("x-2", "round", dims, np.zeros(3), 0.0)
        np.testing.assert_array_equal(a["leaves"][0], b["leaves"][0])
        self.assertFalse(np.array_equal(a["leaves"][0][:8], c["leaves"][0][:8]))

    def test_placement_height_and_crown_kept(self):
        rel = Release(self.rel)
        assets = rel.asset_meshes()
        got = dict(TR.tree_meshes(rel))
        self.assertEqual(sorted(got), ["f-tree-1", "f-tree-2", "f-tree-3"])
        for fid, asset, anchor, yaw, s in TREES[:3]:
            d = TR.released_dims(assets[asset], s)
            cls = "columnar" if asset == COLUMNAR else "round"
            P, T, _, _ = got[fid]["wood"]
            base = P[:8].mean(axis=0)                     # bottom ring of the trunk (first tube, 8 distinct corners)
            np.testing.assert_allclose(base, np.array(anchor) + [0, 0, d["trunk_bottom"]], atol=1e-5)
            self.assertAlmostEqual(P[:, 2].min(), anchor[2] + d["trunk_bottom"] - d["trunk_r"], delta=d["trunk_r"])
            L = got[fid]["leaves"][0]
            top = anchor[2] + d["crown_z1"]
            size = float(np.clip(TR.STYLE[cls]["size"] * d["crown_rx"], 0.7, 2.8))
            self.assertLessEqual(L[:, 2].max(), top + TR.CROWN_TOP_SLACK * size + 1e-6)
            self.assertGreaterEqual(L[:, 2].max(), top - 0.25 * (d["crown_z1"] - d["crown_z0"]))
            r = np.linalg.norm(L[:, :2] - anchor[:2], axis=1)
            self.assertLessEqual(r.max(), d["crown_rx"] + 1.3 * size)              # crown radius kept (+ card)
            self.assertGreaterEqual(r.max(), 0.7 * d["crown_rx"])

    def test_cards_two_sided_and_textured(self):
        L = tree_of(self.tmp / "on")[TR.LEAF_MATERIAL]
        self.assertGreater(len(L), 0)
        key = lambda t: tuple(sorted(map(tuple, t.round(3))))
        n = {}
        for t in L:
            fn = np.cross(t[1] - t[0], t[2] - t[0])
            n.setdefault(key(t), []).append(fn / np.linalg.norm(fn))
        for k, fns in n.items():                    # every leaf triangle has a twin facing the other way
            self.assertEqual(len(fns), 2, k)
            self.assertLess(np.dot(fns[0], fns[1]), -0.999)

    def test_alpha_material_and_atlas(self):
        from PIL import Image
        lvl = next((self.tmp / "on/package/levels").iterdir())
        m = json.loads((lvl / "art/o3e/main.materials.json").read_text())[TR.LEAF_MATERIAL]
        self.assertTrue(m["alphaTest"])
        self.assertEqual(m["alphaRef"], TR.ALPHA_REF)
        self.assertNotIn("doubleSided", m)
        st = m["Stages"][0]
        self.assertTrue(st["baseColorMap"].endswith(".color.png"))
        im = Image.open(self.tmp / "on/package" / st["baseColorMap"].lstrip("/"))
        self.assertEqual(im.mode, "RGBA")
        w, h = im.size
        self.assertTrue(w == h and w & (w - 1) == 0)
        a = np.asarray(im)[:, :, 3]
        self.assertTrue(set(np.unique(a).tolist()) <= {0, 255})
        self.assertGreater((a > 0).mean(), 0.2)
        op = np.asarray(Image.open(self.tmp / "on/package" / st["opacityMap"].lstrip("/")))
        np.testing.assert_array_equal(op, a)
        self.assertIn("CC0", self.on["trees"]["atlas"]["licence"])
        self.assertIn("foliage set", self.on["trees"]["atlas"]["source"])

    def test_foliage_sha_mismatch_falls_back_to_procedural(self):
        tex = make_foliage(self.tmp / "tex_bad", bad_sha=True)
        rep = B.build(self.rel, self.tmp / "on_bad", self.tmp / "route.json", tex, log=lambda *a: None,
                      trees=True, write_zip=False)
        self.assertIn("procedural", rep["trees"]["atlas"]["source"])
        rep = B.build(self.rel, self.tmp / "on_none", self.tmp / "route.json", None, log=lambda *a: None,
                      trees=True, write_zip=False)
        self.assertEqual(rep["check"]["errors"], [])
        self.assertIn("procedural", rep["trees"]["atlas"]["source"])

    def test_tree_without_crown_keeps_released_parts(self):
        self.assertEqual(self.on["trees"]["skipped_no_dims"], 1)
        bark = tree_of(self.tmp / "on")["o3e_v_bark"]
        c = bark.mean(axis=1)
        near = np.linalg.norm(c[:, :2] - [-80.0, 12.0], axis=1) < 0.5
        self.assertEqual(int(near.sum()), 10)                    # the released bark box of f-tree-4, unchanged

    def test_readme_and_report_label_invented(self):
        txt = (self.tmp / "on/README.md").read_text()
        self.assertIn("INVENTED", txt)
        self.assertIn("HYPOTHESES", txt)
        self.assertIn("INVENTED", self.on["trees"]["appearance"])
        t = self.on["trees"]
        self.assertEqual(t["trees"], 3)
        self.assertEqual(t["by_class"], {"round": 2, "columnar": 1})


class Demo7Units(unittest.TestCase):
    def test_crown_class(self):
        self.assertEqual(TR.crown_class("tree_broadleaf_columnar"), "columnar")
        self.assertEqual(TR.crown_class("tree_conifer"), "conifer")
        self.assertEqual(TR.crown_class("tree_broadleaf_spreading"), "spreading")
        self.assertEqual(TR.crown_class("whatever"), "round")

    def test_card_winding_matches_crown_normals(self):
        """Front copy of each card is CCW about its own normal; back copy reversed (fail-first: a flipped
        assembly would make both copies face the same way and this fails)."""
        dims = {"crown_z0": 3.6, "crown_z1": 10.0, "crown_rx": 3.0, "crown_ry": 3.0, "crown_cx": 0.0, "crown_cy": 0.0,
                "trunk_r": 0.16, "trunk_top": 5.2, "trunk_bottom": -0.3}
        for cls in ("round", "columnar", "spreading", "conifer"):
            t = TR.TreeMaker().tree("u-1", cls, dims, np.zeros(3), 0.0)
            P, T, N, UV = t["leaves"]
            fn = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
            fn /= np.linalg.norm(fn, axis=1)[:, None]
            self.assertTrue(np.allclose(fn[0::4], fn[1::4], atol=1e-6) and np.allclose(fn[0::4], -fn[2::4], atol=1e-6))
            self.assertTrue((UV >= 0).all() and (UV <= 1).all())
            self.assertLessEqual(P[:, 2].max(), 10.0 + TR.CROWN_TOP_SLACK * 2.8 + 1e-6)
            W = t["wood"][0]
            self.assertAlmostEqual(W[:, 2].min(), -0.3 - 0.16, delta=0.2)


if __name__ == "__main__":
    unittest.main()
