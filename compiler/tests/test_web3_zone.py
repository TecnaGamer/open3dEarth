"""WEB-3 part B tests: privacy-zone core with generic detail (research/places/web3/DESIGN_NOTES.md B).

Fail-first (against the HEAD scanner these fail): inside Z a look triangle is accepted only when the generic level has the
same triangle (5 mm) in the same material; a triangle carrying a fact-only material, a moved triangle, and a material that
is drawn only near the zone are rejected; a generic level with any per-building observed fact is refused. Without a generic
level the scanner keeps the strict WEB-1/2 rule. Synthetic zones only; the real-site check skips when outputs are absent.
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
GEN = "o3e_v_gen_wall_brick_red"
FACT = "o3e_v_roof_colour_fact_7"            # a material only a fact-driven level would draw
LIB = {m: {"color": [0.5, 0.3, 0.2], "roughness": 0.9, "metalness": 0.0, "maps": {}}
       for m in (GEN, FACT, "o3e_v_asphalt", BASE_PREFIX + "terrain")}


def tri_lvl(x, y, size=1.0, z=5.0):
    return np.array([[x, y, z], [x + size, y, z], [x, y + size, z + 1.0]])


def glb_of(tris_by_mat):
    prims = []
    for mat, tris in tris_by_mat:
        lvl = np.concatenate(tris)
        n = len(lvl)
        prims.append({"mat": mat, "pos": np.stack([lvl[:, 0], lvl[:, 2], -lvl[:, 1]], axis=1),
                      "nrm": np.tile([0.0, 1.0, 0.0], (n, 1)), "uv": np.zeros((n, 2)), "idx": np.arange(n)})
    return gltf.write_tile(prims, LIB)


class GenericScanner(unittest.TestCase):
    def setUp(self):
        self.z = Zone.from_local_shapes(discs=[(0.0, 0.0, 5.0)])
        self.t = tri_lvl(0.2, -0.3)
        self.ref = scan.GenericRef({GEN: self.t[None]})

    def test_generic_triangle_inside_zone_passes(self):
        st = scan.scan_tile(glb_of([(GEN, [self.t])]), self.z, None, LIB, "ok", self.ref)
        self.assertEqual(st["triangles"], 1)

    def test_vertex_order_does_not_matter(self):
        st = scan.scan_tile(glb_of([(GEN, [self.t[[2, 0, 1]]])]), self.z, None, LIB, "perm", self.ref)
        self.assertEqual(st["triangles"], 1)

    def test_without_generic_level_the_strict_rule_holds(self):
        with self.assertRaises(scan.ScanError):
            scan.scan_tile(glb_of([(GEN, [self.t])]), self.z, None, LIB, "strict")

    def test_moved_triangle_is_rejected(self):
        with self.assertRaises(scan.ScanError):
            scan.scan_tile(glb_of([(GEN, [self.t + np.array([0.02, 0.0, 0.0])])]), self.z, None, LIB, "moved", self.ref)

    def test_fact_material_on_generic_geometry_is_rejected(self):
        with self.assertRaises(scan.ScanError):
            scan.scan_tile(glb_of([(FACT, [self.t])]), self.z, None, LIB, "fact", self.ref)

    def test_one_foreign_triangle_among_generic_ones_is_rejected(self):
        other = tri_lvl(-2.0, 1.0)
        with self.assertRaises(scan.ScanError):
            scan.scan_tile(glb_of([(GEN, [self.t, other])]), self.z, None, LIB, "mixed", self.ref)

    def test_foreign_triangle_2mm_inside_zone_is_rejected(self):
        edge_x = self.z.geom.bounds[2]
        bad = tri_lvl(edge_x - 1.0 - 0.002, 0.0)
        with self.assertRaises(scan.ScanError):
            scan.scan_tile(glb_of([(GEN, [bad])]), self.z, None, LIB, "edge", self.ref)

    def test_outside_zone_anything_goes(self):
        far = tri_lvl(100.0, 100.0)
        st = scan.scan_tile(glb_of([(FACT, [far])]), self.z, None, LIB, "far", self.ref)
        self.assertEqual(st["triangles"], 1)


class Alias(unittest.TestCase):
    """a zone-only generic tint is drawn with a far-used look material of the same textures; the scanner accepts the
    generic geometry under that name only through the explicit alias"""

    def setUp(self):
        self.z = Zone.from_local_shapes(discs=[(0.0, 0.0, 5.0)])
        self.t = tri_lvl(0.2, -0.3)
        self.ref = scan.GenericRef({GEN: self.t[None]})

    def test_alias_needed(self):
        with self.assertRaises(scan.ScanError):
            scan.scan_tile(glb_of([("o3e_v_asphalt", [self.t])]), self.z, None, LIB, "noalias", self.ref)
        self.ref.alias = {"o3e_v_asphalt": {GEN}}
        self.assertEqual(scan.scan_tile(glb_of([("o3e_v_asphalt", [self.t])]), self.z, None, LIB, "alias",
                                        self.ref)["triangles"], 1)
        with self.assertRaises(scan.ScanError):                 # the alias does not excuse other geometry
            scan.scan_tile(glb_of([("o3e_v_asphalt", [tri_lvl(-2.0, 1.0)])]), self.z, None, LIB, "x", self.ref)

    def test_generic_alias_picks_same_textures_nearest_tint(self):
        def m(c, mp=None):
            st = {"baseColorFactor": c + [1]}
            if mp:
                st["baseColorMap"] = mp
            return {"Stages": [st]}
        amats = {"o3e_v_lib_wall_a_n": m([0.5, 0.3, 0.2]), "o3e_v_lib_wall_a_p": m([0.9, 0.9, 0.9]),
                 "o3e_v_lib_wall_b": m([0.5, 0.3, 0.2], "/x.png")}
        gam = {"o3e_v_lib_wall_a_q": m([0.55, 0.3, 0.2])}
        with __import__("tempfile").TemporaryDirectory() as td:
            out = WB.generic_alias({"o3e_v_lib_wall_a_q"}, set(amats), amats, Path(td), gam, Path(td))
        self.assertEqual(out, {"o3e_v_lib_wall_a_q": "o3e_v_lib_wall_a_n"})


class Markers(unittest.TestCase):
    def setUp(self):
        self.z = Zone.from_local_shapes(discs=[(0.0, 0.0, 5.0)])
        self.t = tri_lvl(0.2, -0.3)
        self.ref = scan.GenericRef({GEN: self.t[None]})

    def test_material_only_near_the_zone_is_rejected(self):
        marks = {}
        scan.scan_tile(glb_of([(GEN, [self.t])]), self.z, None, LIB, "in", self.ref, marks)
        scan.scan_tile(glb_of([("o3e_v_asphalt", [tri_lvl(400.0, 0.0)])]), self.z, None, LIB, "far", self.ref, marks)
        with self.assertRaises(scan.ScanError):
            scan.check_markers(marks.get("zone", set()), marks.get("far", set()))

    def test_material_also_used_far_away_passes(self):
        marks = {}
        scan.scan_tile(glb_of([(GEN, [self.t])]), self.z, None, LIB, "in", self.ref, marks)
        scan.scan_tile(glb_of([(GEN, [tri_lvl(400.0, 0.0)])]), self.z, None, LIB, "far", self.ref, marks)
        scan.check_markers(marks.get("zone", set()), marks.get("far", set()))

    def test_band_is_not_far(self):
        marks = {}
        scan.scan_tile(glb_of([(GEN, [self.t])]), self.z, None, LIB, "in", self.ref, marks)
        scan.scan_tile(glb_of([(GEN, [tri_lvl(60.0, 0.0)])]), self.z, None, LIB, "band", self.ref, marks)
        with self.assertRaises(scan.ScanError):
            scan.check_markers(marks.get("zone", set()), marks.get("far", set()))


def clean_report():
    return {"facades": {"buildings": {}}, "roof_elements": {"buildings_by_source": {"observed": 0, "prior": 3}},
            "frame": "sha256:x", "release": "r"}


def clean_layouts():
    return {"layouts": {"f-1": {"source": "INVENTED (procedural, seeded by the building's stable source key; x)"}}}


class GenericLevelGate(unittest.TestCase):
    def test_clean_level_passes(self):
        self.assertEqual(scan.generic_problems(clean_report(), clean_layouts()), [])

    def test_each_fact_input_is_refused(self):
        for key, val in (("building_shapes", {"file": "s"}), ("height_facts", {"open_only": True, "applied": 1}),
                         ("roof_colour", {"x": 1}), ("pavilions", {"order": 2}), ("waterfront", {"licence_class": "OPEN"}),
                         ("replaced_features", ["f-2"])):
            rep = clean_report()
            rep[key] = val
            self.assertTrue(scan.generic_problems(rep, clean_layouts()), key)

    def test_facade_observations_are_refused(self):
        rep = clean_report()
        rep["facades"]["observations"] = {"open_only": True}
        self.assertTrue(scan.generic_problems(rep, clean_layouts()))

    def test_observed_roof_elements_are_refused(self):
        rep = clean_report()
        rep["roof_elements"]["buildings_by_source"]["observed"] = 5
        self.assertTrue(scan.generic_problems(rep, clean_layouts()))

    def test_observed_layout_is_refused(self):
        lay = clean_layouts()
        lay["layouts"]["f-1"]["source"] = "INVENTED (x); OBSERVED facts replace drawn values: construction_year"
        self.assertTrue(scan.generic_problems(clean_report(), lay))
        self.assertTrue(scan.generic_problems(clean_report(), None))

    def test_private_class_is_refused(self):
        rep = clean_report()
        rep["tree_policy_look"] = {"licence_class": "PRIVATE"}
        self.assertTrue(scan.generic_problems(rep, clean_layouts()))


class Options(unittest.TestCase):
    def test_generic_core_needs_a_generic_level_and_the_blend(self):
        for kw in ({"zone_core": "generic"}, {"zone_core": "massing", "generic_build": "/x"},
                   {"zone_core": "generic", "generic_build": "/x", "zone_edge": "hard"}, {"zone_core": "other"}):
            with self.assertRaises(WB.BuildError):
                WB.build_site("/nonexistent", "/nonexistent", "/nonexistent", "/tmp/x", None, None, None, **kw)


class RealSite(unittest.TestCase):
    """the written WEB-3 site (<data root>/web3/site) scans clean with the owner's denylist against its generic level, and
    the zone core is detailed (non-base triangles meet Z). Skipped when absent."""

    def test_site_scans_clean_and_core_is_detailed(self):
        site, gb = DATA / "web3/site", DATA / "web3/build_generic"
        rep_p, deny = gb / "build_report.json", DATA / "private/denylist.json"
        if not (site.is_dir() and rep_p.is_file() and deny.is_file()):
            self.skipTest("web3 site, generic level or denylist not present")
        rep = json.loads(rep_p.read_text())
        region = json.loads((ROOT / "compiler/real/regions/fellspoint_place3_cv9r.json").read_text())
        z, d = Zone.load(deny, region, rep["frame"])
        g = WB.load_generic(gb, rep["release"], rep, z, log=lambda *a: None)
        ap = DATA / "web3/site.generic_alias.json"
        for gm, m in (json.loads(ap.read_text()) if ap.is_file() else {}).items():
            g["ref"].alias.setdefault(m, set()).add(gm)
        st = scan.scan_site(site, z, d, generic=g["ref"])
        self.assertEqual(st["tiles"], st["pack_tiles"])
        with self.assertRaises(scan.ScanError):              # the same site fails the strict (massing) rule
            scan.scan_site(site, z, d)


if __name__ == "__main__":
    unittest.main()
