"""EDIT-31: the real z_rule labels (Fells and Rotterdam slice releases) pass the visual-product gate; free text and identifiers do not."""
import json
import re
import unittest
from pathlib import Path

from compiler.ops.ui import privacy as P

FIX = json.loads((Path(__file__).parent / "fixtures_edit31" / "real_node_strings.json").read_text())
REAL = Path("/home/tecnagamer/open3dearth-data/edit31fells")


class TestZRule(unittest.TestCase):
    def test_every_real_z_rule_of_the_real_releases_is_accepted(self):
        self.assertGreater(len(FIX["z_rule"]), 60)
        self.assertEqual([z for z in FIX["z_rule"] if not P.zrule_ok(z)], [])
        self.assertIn("default_height(yes)+step_lattice", FIX["z_rule"])      # the string that EDIT-30 refused
        self.assertIn("on_deck(>50% length over elevated BGT)", FIX["z_rule"])

    def test_other_node_strings_of_the_real_releases_pass_the_flat_text_gate(self):
        for v in FIX["material"] + FIX["paint"]:
            P._text(v)

    def test_free_text_and_identifiers_are_still_refused(self):
        for bad in ("default_height(Mc Donalds)", "default_height(some_cafe_name_x)", "default_height()", "default_height(house",
                    "lidar_roof_p70+w123456789", "osm_way_1234567", "dtm_field(house)", "free text here", "a" * 121, "x+" * 9 + "y",
                    "on_deck(>50% length over elevated BGT)+step_lattice", "default_height(house)(yes)", "a b", "n/a", "dtm_field;drop", 5, None,
                    "default_height(yes)+" + "a" * 49):
            self.assertFalse(P.zrule_ok(bad), bad)
            with self.assertRaises(P.PrivacyError):
                P._zrule(bad)

    def test_compiler_literals_stay_inside_the_vocabulary(self):
        """drift guard: a literal rule token written by the compiler for z_rule must pass (a new token that does not is a visible failure)"""
        root = Path(__file__).parents[1] / "real"
        lit = re.compile(r'z_rule\s*=\s*"([a-z0-9_+]+)"|"z_rule":\s*"([a-z0-9_+]+)"')
        seen = set()
        for f in ("scene.py", "scene_osm.py", "scene_no.py", "buildings_detail.py", "kerbs.py"):
            for m in lit.finditer((root / f).read_text()):
                seen.add(m.group(1) or m.group(2))
        self.assertGreater(len(seen), 10)
        self.assertEqual([z for z in sorted(seen) if not P.zrule_ok(z)], [])


@unittest.skipUnless(REAL.exists(), "real Fells window release not built here")
class TestRealRelease(unittest.TestCase):
    def test_the_real_window_release_passes_the_seal(self):
        from compiler.ops.ui.privacy import Denylist, Seal
        data = REAL.parent
        reg = REAL / "fellspoint_ui1_window.region.json"
        rel = (REAL / "out" / "releases")
        rels = sorted(rel.iterdir())
        self.assertTrue(rels)
        deny = Denylist.load(data / "private" / "denylist.json", int(json.loads(reg.read_text())["crs_epsg"]))
        seal = Seal(json.loads(reg.read_text()), reg.read_bytes(), data, deny)
        ver = seal.check_startup(rels[0])
        self.assertTrue(ver.glb)


if __name__ == "__main__":
    unittest.main()
