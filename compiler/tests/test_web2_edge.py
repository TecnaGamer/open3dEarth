"""WEB-2 part A tests: the blended zone edge (compiler/web/build.py EdgePlan; research/places/web2/DESIGN_NOTES.md).

Fail-first: the scanner must still reject a fade-variant (look) triangle 2 mm inside Z and a textured massing material,
before the matching good fixtures pass. Synthetic zones only (the owner's denylist is read only by the optional real-site
check, which skips when the data root outputs are absent).
"""
import json
import os
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT)]

from compiler.web import build as WB  # noqa: E402
from compiler.web import gltf, scan  # noqa: E402
from compiler.web.zone import BASE_PREFIX, Zone  # noqa: E402

DATA = Path(os.environ.get("O3E_DATA_ROOT") or Path.home() / "open3dearth-data")
VAR = "o3e_v_gen_wall_brick" + WB.VARIANT_SEP + "4"
LIB = {"o3e_v_gen_wall_brick": {"color": [0.5, 0.3, 0.2], "roughness": 0.9, "metalness": 0.0, "maps": {}},
       VAR: {"color": [0.5, 0.3, 0.2], "roughness": 0.9, "metalness": 0.0, "maps": {}},
       BASE_PREFIX + "massing_wall": {"color": [0.27, 0.1, 0.1], "roughness": 0.9, "metalness": 0.0, "maps": {}}}


def box_building(x0, y0, x1, y1, h=10.0):
    P = np.array([[x0, y0, 0], [x1, y0, 0], [x1, y1, 0], [x0, y1, 0],
                  [x0, y0, h], [x1, y0, h], [x1, y1, h], [x0, y1, h]], np.float64)
    T = np.array([[4, 5, 6], [4, 6, 7], [0, 1, 5], [0, 5, 4], [1, 2, 6], [1, 6, 5], [2, 3, 7], [2, 7, 6],
                  [3, 0, 4], [3, 4, 7]])
    return ("building", "building", P, T)


def tri_glb(mat, x, y, size=1.0):
    lvl = np.array([[x, y, 5.0], [x + size, y, 5.0], [x, y + size, 6.0]])
    prim = {"mat": mat, "pos": np.stack([lvl[:, 0], lvl[:, 2], -lvl[:, 1]], axis=1),
            "nrm": np.tile([0.0, 1.0, 0.0], (3, 1)), "uv": np.zeros((3, 2)), "idx": np.array([0, 1, 2])}
    return gltf.write_tile([prim], LIB)


class FadeShape(unittest.TestCase):
    def test_levels_monotonic_bounded_and_zero_beyond_band(self):
        d = np.linspace(0, 200, 2001)
        lv = WB.edge_level(d)
        self.assertEqual(int(lv[0]), WB.EDGE_LEVELS)
        self.assertTrue(np.all(np.diff(lv) <= 0))                          # never more detail nearer the zone
        self.assertTrue(np.all(lv[d >= WB.EDGE_BAND_M] == 0))
        self.assertTrue(np.all(lv[d < WB.EDGE_BAND_M] >= 1))
        self.assertEqual(set(lv.tolist()), set(range(WB.EDGE_LEVELS + 1)))

    def test_levels_radial_symmetric_offset_free(self):
        """same distance from a disc zone -> same level in every direction (cell quantisation aside)"""
        z = Zone.from_local_shapes(discs=[(0.0, 0.0, 10.0)])                 # radius about 55.5 m
        plan = WB.EdgePlan(z, {"features": []})
        r0 = 55.5
        for d in (4.0, 20.0, 41.0, 63.0, 85.0, 120.0):
            ang = np.linspace(0, 2 * np.pi, 64, endpoint=False)
            pts = np.c_[np.cos(ang), np.sin(ang)] * (r0 + d)
            tris = np.stack([pts, pts + [0.01, 0], pts + [0, 0.01]], axis=1)
            lv = plan.levels(tris)
            want = int(WB.edge_level([d])[0])
            # an EDGE_CELL_M cell centre is at most 0.71 * cell from the point: allow one level of quantisation
            self.assertTrue(np.all(np.abs(lv - want) <= 1), (d, sorted(set(lv.tolist())), want))

    def test_draw_is_deterministic_and_zone_free(self):
        import shapely
        fp = shapely.box(10, 10, 20, 18)
        u = WB.edge_draw(fp)
        self.assertEqual(u, WB.edge_draw(shapely.box(10, 10, 20, 18)))
        self.assertTrue(0 <= u < 1)
        self.assertNotEqual(u, WB.edge_draw(shapely.box(30, 10, 40, 18)))


class Plan(unittest.TestCase):
    def test_zone_buildings_base_far_buildings_untouched_band_mixed(self):
        z = Zone.from_local_shapes(discs=[(0.0, 0.0, 5.0)])                  # radius about 50.5 m
        feats = [box_building(40, -5, 60, 5)]                                 # meets Z
        feats += [box_building(400 + 12 * i, 0, 410 + 12 * i, 10) for i in range(10)]        # far
        near = [box_building(52 + 12 * i, 100, 60 + 12 * i, 108) for i in range(1)]
        # a ring of small buildings just outside Z (d about 2 m) and one at d about 80 m
        ring = []
        for a in np.linspace(0, 2 * np.pi, 80, endpoint=False):
            cx, cy = 58 * np.cos(a), 58 * np.sin(a)
            if abs(cx - 50) < 15 and abs(cy) < 10:
                continue
            ring.append(box_building(cx - 1.5, cy - 1.5, cx + 1.5, cy + 1.5))
        far_ring = []
        for a in np.linspace(0, 2 * np.pi, 80, endpoint=False):
            cx, cy = 135 * np.cos(a), 135 * np.sin(a)
            far_ring.append(box_building(cx - 1.5, cy - 1.5, cx + 1.5, cy + 1.5))
        rel = {"features": feats + near + ring + far_ring}
        plan = WB.EdgePlan(z, rel)
        self.assertIn(0, plan.base)
        self.assertFalse(plan.base & set(range(1, 11)))                       # beyond the band: never base
        i0 = len(feats) + len(near)
        ring_base = len(plan.base & set(range(i0, i0 + len(ring))))
        far_base = len(plan.base & set(range(i0 + len(ring), i0 + len(ring) + len(far_ring))))
        self.assertGreater(ring_base / len(ring), 0.8)                       # p(2 m) = 0.998
        self.assertLess(far_base / len(far_ring), 0.15)                      # p(about 79 m) = 0.03
        self.assertTrue(plan.R.contains(z.geom.buffer(-0.01)))
        self.assertTrue(plan.R_zone.contains(z.geom.buffer(-0.01)))

    def test_empty_zone_plan_cuts_and_fades_nothing(self):
        plan = WB.EdgePlan(Zone(None), {"features": [box_building(0, 0, 10, 10)]})
        self.assertEqual(plan.base, set())
        self.assertIsNone(plan.R)
        self.assertFalse(plan.levels(np.zeros((3, 3, 2))).any())

    def test_relief_cut_spares_ground_materials(self):
        z = Zone.from_local_shapes(discs=[(0.0, 0.0, 5.0)])
        # many buildings at d about 1 m so at least one is massing; check the relief strip next to a massing building
        rel = {"features": [box_building(52 + 4 * i, -1.5, 55 + 4 * i, 1.5) for i in range(1)]}
        plan = WB.EdgePlan(z, rel)
        if plan.R_relief is None:
            self.skipTest("the single band building was not drawn as massing")
        tri = np.array([[[55.5, 0.0], [56.0, 0.0], [55.5, 0.5]]])            # 0.5 m outside its footprint
        self.assertTrue(plan.cut("o3e_v_gen_detail", tri)[0])
        self.assertFalse(plan.cut("o3e_v_asphalt", tri)[0])

    def test_massing_prims_split_walls_and_roofs(self):
        _, _, P, T = box_building(0, 0, 10, 10)
        prims = WB.massing_prims(P, T)
        names = sorted(p["mat"] for p in prims)
        self.assertEqual(names, [BASE_PREFIX + "massing_roof", BASE_PREFIX + "massing_wall"])
        n = {p["mat"]: len(p["idx"]) // 3 for p in prims}
        self.assertEqual(n[BASE_PREFIX + "massing_roof"], 2)
        self.assertEqual(n[BASE_PREFIX + "massing_wall"], 8)


class ScannerStaysStrict(unittest.TestCase):
    """fail-first: the scanner checks Z only and treats fade variants as look geometry"""

    def setUp(self):
        self.z = Zone.from_local_shapes(discs=[(0.0, 0.0, 5.0)])
        self.edge_x = self.z.geom.bounds[2]          # east-most point of Z on the x axis (y = 0)

    def test_variant_triangle_2mm_inside_zone_is_rejected(self):
        bad = tri_glb(VAR, self.edge_x - 1.0 - 0.002, 0.0, size=1.0)      # its far vertex 2 mm inside Z
        with self.assertRaises(scan.ScanError):
            scan.scan_tile(bad, self.z, None, LIB, "bad")

    def test_variant_triangle_just_outside_passes_and_massing_inside_passes(self):
        good = tri_glb(VAR, self.edge_x + 0.01, 0.0)
        self.assertEqual(scan.scan_tile(good, self.z, None, LIB, "good")["triangles"], 1)
        inside = tri_glb(BASE_PREFIX + "massing_wall", 0.0, 0.0)
        self.assertEqual(scan.scan_tile(inside, self.z, None, LIB, "inside")["triangles"], 1)

    def test_textured_massing_material_is_rejected(self):
        lib = json.loads(json.dumps(LIB))
        lib[BASE_PREFIX + "massing_wall"]["maps"] = {"map": "materials/abc.webp"}
        with self.assertRaises(scan.ScanError):
            scan.scan_library(lib)


class Names(unittest.TestCase):
    def test_variant_round_trip(self):
        self.assertEqual(WB.variant_base(WB.variant_name("o3e_v_asphalt", 3)), ("o3e_v_asphalt", 3))
        self.assertEqual(WB.variant_name("o3e_v_asphalt", 0), "o3e_v_asphalt")
        self.assertEqual(WB.variant_base("o3e_v_asphalt"), ("o3e_v_asphalt", 0))


class RealSites(unittest.TestCase):
    """the written WEB-2 sites (data root) scan clean with the owner's denylist; the hard-mode site keeps the WEB-1 build id.
    Skipped when absent."""

    def zone(self):
        rep = DATA / "web1/build/build_report.json"
        deny = DATA / "private/denylist.json"
        if not (rep.is_file() and deny.is_file()):
            self.skipTest("web1 build or denylist not present")
        region = json.loads((ROOT / "compiler/real/regions/fellspoint_place3_cv9r.json").read_text())
        return Zone.load(deny, region, json.loads(rep.read_text())["frame"])

    def test_blend_site_scans_clean(self):
        site = DATA / "web2/site"
        if not site.is_dir():
            self.skipTest("web2 site not present")
        z, d = self.zone()
        st = scan.scan_site(site, z, d)
        self.assertEqual(st["tiles"], st["pack_tiles"])
        lib = json.loads(next(site.glob("tiles/*/*/materials.json")).read_text())
        self.assertTrue(any(WB.VARIANT_SEP in k for k in lib))
        self.assertIn(BASE_PREFIX + "massing_wall", lib)

    def test_hard_site_keeps_web1_build_id(self):
        p = DATA / "web2/site_hard/tiles/fellspoint/latest.json"
        if not p.is_file():
            self.skipTest("web2 hard-mode site not present")
        self.assertEqual(json.loads(p.read_text())["build"], "68b6ef0260d1c82a")


if __name__ == "__main__":
    unittest.main()
