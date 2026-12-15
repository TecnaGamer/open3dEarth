"""WEB-1 tests: tile container, zone rule, scanners, open-only gate (research/places/web1/DESIGN_NOTES.md).

Fail-first style: every scanner test first shows that a deliberately bad fixture is REJECTED, then that the matching good
fixture passes. Synthetic denylists only (the owner's denylist is never read by tests). The optional real-build checks skip
when the data root outputs are absent.
"""
import json
import os
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT)]

from compiler.ops.ui import privacy  # noqa: E402
from compiler.web import build as WB  # noqa: E402
from compiler.web import gltf, scan  # noqa: E402
from compiler.web.zone import BASE_PREFIX, Zone  # noqa: E402

DATA = Path(os.environ.get("O3E_DATA_ROOT") or Path.home() / "open3dearth-data")
LIB = {"o3e_v_gen_wall_brick": {"color": [0.5, 0.3, 0.2], "roughness": 0.9, "metalness": 0.0, "maps": {}},
       BASE_PREFIX + "building": {"color": [0.6, 0.6, 0.6], "roughness": 1.0, "metalness": 0.0, "maps": {}}}


def tri_prim(mat, xy, z=5.0, size=2.0):
    """one triangle near level point xy, as a glTF-axis primitive"""
    x, y = xy
    lvl = np.array([[x, y, z], [x + size, y, z], [x, y + size, z + 1]], np.float64)
    return {"mat": mat, "pos": np.stack([lvl[:, 0], lvl[:, 2], -lvl[:, 1]], axis=1),
            "nrm": np.tile([0.0, 1.0, 0.0], (3, 1)), "uv": np.zeros((3, 2)), "idx": np.array([0, 1, 2])}


def zone_at(x=100.0, y=100.0, r=10.0):
    return Zone.from_local_shapes(discs=[(x, y, r)])


def deny_keys(*keys):
    return privacy.Denylist(list(keys), [], [], 6347)


class TileContainer(unittest.TestCase):
    def test_round_trip_quantised(self):
        rng = np.random.default_rng(1)
        lvl = rng.uniform([-64, -64, 0], [64, 64, 40], (200, 3))
        prim = {"mat": "o3e_v_gen_wall_brick", "pos": np.stack([lvl[:, 0], lvl[:, 2], -lvl[:, 1]], axis=1),
                "nrm": rng.normal(size=(200, 3)), "uv": rng.uniform(-50, 50, (200, 2)),
                "idx": rng.integers(0, 200, 300)}
        glb = gltf.write_tile([prim], LIB)
        js, doc, _ = gltf.split(glb)
        self.assertEqual(doc["extensionsRequired"], ["KHR_mesh_quantization"])
        (mat, pos, tri), = gltf.read_tile(glb)
        step = doc["nodes"][0]["scale"][0]
        self.assertEqual(mat, "o3e_v_gen_wall_brick")
        self.assertLessEqual(np.abs(pos - prim["pos"]).max(), step / 2 + 1e-9)
        self.assertLess(step, 0.003)
        self.assertTrue(np.array_equal(tri.ravel(), prim["idx"]))
        self.assertEqual(glb, gltf.write_tile([prim], LIB))          # deterministic bytes

    def test_reader_refuses_foreign_layouts(self):
        glb = gltf.write_tile([tri_prim("o3e_v_gen_wall_brick", (0, 0))], LIB)
        js, doc, binary = gltf.split(glb)
        doc["nodes"].append({"mesh": 0})
        bad = json.dumps(doc).encode()
        bad += b" " * (-len(bad) % 4)
        glb2 = (b"glTF" + (2).to_bytes(4, "little") + (28 + len(bad) + len(binary)).to_bytes(4, "little")
                + len(bad).to_bytes(4, "little") + b"JSON" + bad + len(binary).to_bytes(4, "little") + b"BIN\0" + binary)
        with self.assertRaises(gltf.TileError):
            gltf.read_tile(glb2)
        with self.assertRaises(gltf.TileError):
            gltf.read_tile(glb[:-4])


class ZoneScan(unittest.TestCase):
    """the denylist scan REJECTS a deliberately bad tile"""

    def test_look_geometry_inside_zone_is_rejected(self):
        z = zone_at()
        bad = gltf.write_tile([tri_prim("o3e_v_gen_wall_brick", (100, 100))], LIB)
        with self.assertRaises(scan.ScanError):
            scan.scan_tile(bad, z, None, LIB)
        # just inside the 45 m buffer (disc r 10 m + 45 m + margin): still rejected
        near = gltf.write_tile([tri_prim("o3e_v_gen_wall_brick", (100 + 10 + 44.0, 100))], LIB)
        with self.assertRaises(scan.ScanError):
            scan.scan_tile(near, z, None, LIB)

    def test_same_geometry_as_public_base_passes_and_far_look_passes(self):
        z = zone_at()
        scan.scan_tile(gltf.write_tile([tri_prim(BASE_PREFIX + "building", (100, 100))], LIB), z, None, LIB)
        scan.scan_tile(gltf.write_tile([tri_prim("o3e_v_gen_wall_brick", (300, 300))], LIB), z, None, LIB)

    def test_large_triangle_spanning_zone_without_vertex_inside_is_rejected(self):
        z = zone_at(r=1.0)
        p = tri_prim("o3e_v_gen_wall_brick", (-400, -400), size=1200.0)   # covers (100,100) with all vertices far away
        with self.assertRaises(scan.ScanError):
            scan.scan_tile(gltf.write_tile([p], LIB), z, None, LIB)

    def test_degenerate_sliver_inside_zone_is_rejected(self):
        z = zone_at()
        p = tri_prim("o3e_v_gen_wall_brick", (100, 100))
        lvl = np.array([[99, 100, 5], [101, 100, 5], [103, 100, 5]], np.float64)     # zero area
        p["pos"] = np.stack([lvl[:, 0], lvl[:, 2], -lvl[:, 1]], axis=1)
        with self.assertRaises(scan.ScanError):
            scan.scan_tile(gltf.write_tile([p], LIB), z, None, LIB)

    def test_denied_key_in_tile_text_is_rejected(self):
        lib = dict(LIB, **{"mat_way/424242": dict(LIB["o3e_v_gen_wall_brick"])})
        bad = gltf.write_tile([tri_prim("mat_way/424242", (500, 500))], lib)
        with self.assertRaises(scan.ScanError):
            scan.scan_tile(bad, zone_at(), deny_keys("way/424242"), lib)
        scan.scan_tile(bad, zone_at(), deny_keys("way/999999"), lib)

    def test_public_text_rule_in_tile_is_rejected(self):
        name = "wall 1234 " + "Example Street"          # built at run time: the repo file itself must pass the public-text check
        lib = dict(LIB, **{name: dict(LIB["o3e_v_gen_wall_brick"])})
        bad = gltf.write_tile([tri_prim(name, (500, 500))], lib)
        with self.assertRaises(scan.ScanError):
            scan.scan_tile(bad, None, None, lib)

    def test_unknown_material_is_rejected(self):
        lib = dict(LIB, other={"color": [1, 1, 1], "maps": {}})
        glb = gltf.write_tile([tri_prim("other", (500, 500))], lib)
        with self.assertRaises(scan.ScanError):
            scan.scan_tile(glb, None, None, LIB)

    def test_textured_public_base_material_is_rejected(self):
        lib = {BASE_PREFIX + "x": {"color": [1, 1, 1], "maps": {"map": "materials/abc.webp"}}}
        with self.assertRaises(scan.ScanError):
            scan.scan_library(lib)
        with self.assertRaises(scan.ScanError):
            scan.scan_library({"m": {"maps": {"map": "../secret.png"}}})


class CutRegion(unittest.TestCase):
    def box_building(self, x0, y0, x1, y1, h=9.0):
        P = np.array([[x0, y0, h], [x1, y0, h], [x1, y1, h], [x0, y1, h]], np.float64)
        return ("building", "building", P, np.array([[0, 1, 2], [0, 2, 3]]))

    def test_buildings_meeting_zone_become_base_and_neighbours_keep_their_footprint(self):
        import shapely
        z = zone_at(0, 0, 5)                                 # Z radius about 50.5 m
        rel = {"features": [self.box_building(40, -5, 60, 5),       # meets Z
                            self.box_building(60, -5, 70, 5),       # shares a wall, footprint outside Z
                            self.box_building(200, 0, 210, 10)]}    # far
        R, inb = WB.cut_region(z, rel)
        self.assertEqual(inb, {0})
        self.assertTrue(R.contains(z.geom.buffer(-0.01)))
        self.assertFalse(R.intersects(shapely.box(60.5, -4.5, 69.5, 4.5)))   # neighbour interior is not cut
        self.assertTrue(R.contains(shapely.Point(62, 6)))                     # pad of the base building outside the neighbour


class OpenOnlyGate(unittest.TestCase):
    CLEAN = {"facades": {"observations": {"open_only": True, "credits": [{"licence_class": "OPEN"}]}},
             "height_facts": {"open_only": True, "facts_kept": {"OPEN": 1}}}

    def test_private_class_is_rejected(self):
        r = json.loads(json.dumps(self.CLEAN))
        r["facades"]["observations"]["credits"].append({"licence_class": "PRIVATE"})
        self.assertTrue(scan.open_only_problems(r))

    def test_private_inputs_and_closed_imagery_are_rejected(self):
        for extra in ({"waterfront": {"licence_class": "PRIVATE"}}, {"roof_colour": {"sha256": "x"}},
                      {"pavilions": {"facts": {"sha256": "x"}}}, {"plaza_paving": {"facts": []}},
                      {"ortho": {}}, {"anything": {"deep": ["PRIVATE"]}}):
            r = dict(json.loads(json.dumps(self.CLEAN)), **extra)
            self.assertTrue(scan.open_only_problems(r), extra)

    def test_not_loaded_open_only_is_rejected(self):
        r = json.loads(json.dumps(self.CLEAN))
        r["height_facts"]["open_only"] = False
        self.assertTrue(scan.open_only_problems(r))

    def test_clean_report_passes(self):
        self.assertEqual(scan.open_only_problems(self.CLEAN), [])

    def test_existing_cv9_build_is_detected_as_not_open(self):
        p = DATA / "out/cv9/build/build_report.json"
        if not p.is_file():
            self.skipTest("cv9 build not present")
        self.assertTrue(scan.open_only_problems(json.loads(p.read_text())))

    def test_web1_build_is_open_only(self):
        p = DATA / "web1/build/build_report.json"
        if not p.is_file():
            self.skipTest("web1 build not present")
        lay = DATA / "web1/build/facade_layouts.json"
        self.assertEqual(scan.open_only_problems(json.loads(p.read_text()),
                                                 json.loads(lay.read_text()) if lay.is_file() else None), [])


class SiteScan(unittest.TestCase):
    def make_site(self, d: Path, prim):
        base = d / "tiles/a/b1"
        glb = gltf.write_tile([prim], LIB)
        z = zlib.compress(glb, 9)
        (base / "t").mkdir(parents=True)
        (base / "packs").mkdir()
        (base / "t/2_0_0.glbz").write_bytes(z)
        hj = json.dumps({"tiles": {"2_0_0": [8 + 64, len(z)]}}).encode()
        hj += b" " * (64 - len(hj))
        (base / "packs/0_0.o3p").write_bytes(b"O3P1" + len(hj).to_bytes(4, "little") + hj + z)
        (base / "materials.json").write_text(json.dumps(LIB))
        (base / "index.json").write_text(json.dumps({"nodes": [{"id": "2_0_0", "file": "t/2_0_0.glbz"}],
                                                     "views": [{"eye": [900, 900, 50], "target": [800, 800, 0]}]}))
        (d / "index.html").write_text("<p>ok</p>")
        return base

    def test_site_scan_rejects_bad_tile_tampered_pack_and_near_view(self):
        z = zone_at()
        with tempfile.TemporaryDirectory() as t:
            d = Path(t) / "good"
            self.make_site(d, tri_prim("o3e_v_gen_wall_brick", (500, 500)))
            st = scan.scan_site(d, z, deny_keys("way/424242"))
            self.assertEqual((st["tiles"], st["pack_tiles"]), (1, 1))
            d = Path(t) / "bad"
            self.make_site(d, tri_prim("o3e_v_gen_wall_brick", (100, 100)))
            with self.assertRaises(scan.ScanError):
                scan.scan_site(d, z, None)
            d = Path(t) / "tamper"
            b = self.make_site(d, tri_prim("o3e_v_gen_wall_brick", (500, 500)))
            other = zlib.compress(gltf.write_tile([tri_prim("o3e_v_gen_wall_brick", (510, 500))], LIB), 9)
            (b / "packs/0_0.o3p").write_bytes(b"O3P1" + (64).to_bytes(4, "little")
                                              + json.dumps({"tiles": {"2_0_0": [72, len(other)]}}).encode().ljust(64)
                                              + other)
            with self.assertRaises(scan.ScanError):
                scan.scan_site(d, z, None)
            d = Path(t) / "view"
            b = self.make_site(d, tri_prim("o3e_v_gen_wall_brick", (500, 500)))
            idx = json.loads((b / "index.json").read_text())
            idx["views"] = [{"eye": [100, 100, 300], "target": [900, 900, 0]}]
            (b / "index.json").write_text(json.dumps(idx))
            with self.assertRaises(scan.ScanError):
                scan.scan_site(d, z, None)
            d = Path(t) / "text"
            self.make_site(d, tri_prim("o3e_v_gen_wall_brick", (500, 500)))
            (d / "index.html").write_text("<p>see way/424242</p>")
            with self.assertRaises(scan.ScanError):
                scan.scan_site(d, z, deny_keys("way/424242"))


class SitePublished(unittest.TestCase):
    """the written M1 site (data root) passes the full scan with the owner's denylist; skipped when absent"""

    def test_published_site_scans_clean(self):
        site = DATA / "web1/site"
        rep = DATA / "web1/build/build_report.json"
        deny = DATA / "private/denylist.json"
        if not (site.is_dir() and rep.is_file() and deny.is_file()):
            self.skipTest("web1 site, build or denylist not present")
        region = json.loads((ROOT / "compiler/real/regions/fellspoint_place3_cv9r.json").read_text())
        z, d = Zone.load(deny, region, json.loads(rep.read_text())["frame"])
        st = scan.scan_site(site, z, d)
        self.assertGreater(st["tiles"], 0)
        self.assertEqual(st["tiles"], st["pack_tiles"])


if __name__ == "__main__":
    unittest.main()
