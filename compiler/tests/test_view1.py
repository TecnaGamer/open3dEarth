"""VIEW-1: tools/beamng/web_view.py on a tiny synthetic level (made with the adapter's own writers)."""
import base64
import gzip
import importlib.util
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "compiler" / "adapters"))
from beamng import dae as D  # noqa: E402
from beamng import level as LV  # noqa: E402

_spec = importlib.util.spec_from_file_location("o3e_web_view", ROOT / "tools" / "beamng" / "web_view.py")
WV = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(WV)


def _level(root: Path, texture_ref: str = None) -> Path:
    out = root / "out"
    lvl = out / "package" / "levels" / "toy"
    art = lvl / "art/o3e"
    (art / "tiles").mkdir(parents=True)
    (art / "textures").mkdir()
    Image.new("RGB", (64, 64), (200, 100, 50)).save(art / "textures/a_b.color.png")
    ref = texture_ref or "/levels/toy/art/o3e/textures/a_b.color.png"
    mats = {"o3e_v_a": LV.material_json("o3e_v_a", (1, 1, 1), 0.9, 0.0, {"baseColorMap": ref}),
            "o3e_col_asphalt": LV.material_json("o3e_col_asphalt", (0.5,) * 3, 0.9, 0.0, ground_type="ASPHALT")}
    (art / "main.materials.json").write_text(json.dumps(mats))
    ground = np.array([[[0, 0, 1], [10, 0, 1], [10, 10, 1]], [[0, 0, 1], [10, 10, 1], [0, 10, 1]]], float)
    wall = np.array([[[0, 10, 1], [10, 10, 1], [10, 10, 5]]], float)
    vis = np.concatenate([ground, wall])
    nrm = np.array([[[0, 0, 1]] * 3] * 2 + [[[0, -1, 0]] * 3], float)
    xml, _ = D.tile_dae([("o3e_v_a", vis, nrm, vis[:, :, :2] / 2)],
                        [("o3e_col_asphalt", np.concatenate([ground, wall]))], {})
    (art / "tiles/t_0_0.dae").write_text(xml)
    items = lvl / "main/MissionGroup/O3E_Tiles"
    items.mkdir(parents=True)
    (items / "items.level.json").write_text(LV.ndjson(
        [{"name": "o3e_t_0_0", "position": [100, 200, 0], "shapeName": "/levels/toy/art/o3e/tiles/t_0_0.dae"}]))
    (out / "build_report.json").write_text(json.dumps({"release": "abc", "texture_sets_used": {
        "a": {"licence": "CC0-1.0", "asset_id": "Toy1"}}}))
    (out / "cameras.json").write_text(json.dumps(
        {"cameras": [{"name": "o3e_cam01", "position": [101, 201, 2.2], "direction": [1, 0, 0]}]}))
    (out / "route.json").write_text(json.dumps({"lane": [[101, 201, 1], [108, 201, 1]]}))
    return out


def _payload(path: Path, prefix: str, suffix: str):
    text = path.read_text()
    assert text.startswith(prefix) and text.endswith(suffix), path
    return json.loads(text[len(prefix):-len(suffix)])


class View1(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=os.environ.get("O3E_TEST_TMP"))
        self.root = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)
        self.three = self.root / "three"
        for f in WV.THREE_FILES.values():
            (self.three / f).parent.mkdir(parents=True, exist_ok=True)
            (self.three / f).write_text("/* stub */")
        self.release = self.root / "abc"
        self.release.mkdir()
        (self.release / "provenance.json").write_text(json.dumps(
            {"attribution": [{"attribution": "(c) Toy Mappers | Toy Survey"}]}))

    def _build(self, out, **kw):
        kw.setdefault("release", self.release)
        return WV.build(out, self.root / "viewer", self.three, **kw)

    def test_page_holds_the_level(self):
        res = self._build(_level(self.root), spots=["corner: a:101,202,2.65,450"])
        v = self.root / "viewer"
        self.assertEqual((res["status"], res["triangles"], res["ground_triangles"]), ("OK", 3, 2))   # wall: not ground
        tile = _payload(v / "tile_00.js", "O3E_TILES.push(", ");\n")
        self.assertEqual(tile["offset"], [100, 200, 0])
        m, = tile["meshes"]
        blob = gzip.decompress(base64.b64decode(tile["gz"]))
        self.assertEqual(len(blob), m["nv"] * 20 + (m["nv"] * 3 + 3) // 4 * 4 + m["ni"] * 4)
        pos = np.frombuffer(blob, "<f4", m["nv"] * 3).reshape(-1, 3)
        idx = np.frombuffer(blob, "<u4", m["ni"], len(blob) - m["ni"] * 4)
        self.assertAlmostEqual(float(pos[idx].reshape(-1, 3, 3)[:, :, 2].max()), 5.0)
        scene = _payload(v / "scene.js", "window.O3E_SCENE=", ";\n")
        self.assertEqual(scene["spots"], [{"name": "corner: a", "position": [101.0, 202.0, 2.65], "heading": 90.0}])
        self.assertEqual(scene["cameras"][0]["heading"], 90.0)                     # direction +x is east
        g = np.frombuffer(gzip.decompress(base64.b64decode(scene["ground"])), "<f4").reshape(-1, 3, 3)
        self.assertEqual(g[:, :, 0].min(), 100.0)                                   # level, not tile, coordinates
        for text in ("(c) Toy Mappers", "Toy Survey", "Toy1 (CC0-1.0)"):
            self.assertIn(text, (v / "ATTRIBUTION.txt").read_text())
        html = (v / "index.html").read_text()
        self.assertNotRegex(html, r"(src|href)=[\"'](https?:|//|\.\./|/)")        # self-contained folder
        self.assertNotIn("__", html.split("<script>")[0])

    def test_refusals(self):
        out = _level(self.root)
        for bad in ("noheading:1,2,3", ":1,2,3,4", "x:1,2,3,nan", "x:a,b,c,d"):
            with self.assertRaises(ValueError, msg=bad):
                self._build(out, spots=[bad])
        with self.assertRaisesRegex(ValueError, "attribution"):
            self._build(out, release=None)
        other = self.root / "other"
        other.mkdir()
        with self.assertRaisesRegex(ValueError, "not the one"):
            self._build(out, release=other)
        with self.assertRaisesRegex(ValueError, "inside the repository"):
            WV.build(out, ROOT / "view1_must_not_exist", self.three, release=self.release)
        self.assertFalse((ROOT / "view1_must_not_exist").exists())

    def test_texture_outside_the_package_is_refused(self):
        Image.new("RGB", (8, 8)).save(self.root / "secret.png")
        out = _level(self.root, texture_ref="/levels/toy/../../../../secret.png")
        with self.assertRaisesRegex(ValueError, "inside the package"):
            self._build(out)
        self.assertFalse((self.root / "viewer" / "index.html").exists())


if __name__ == "__main__":
    unittest.main()
