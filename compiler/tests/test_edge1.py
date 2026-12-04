"""EDGE-1 construction-side tests: PC-1 sidecar dependency set (M2-R2-06) and the exact deck minimum over a pier
footprint used for the gate-admissible bearing (pier head T + 1 mm below the lowest underside point)."""
import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import shapely

TMP = os.environ.get("O3E_TEST_TMP")


class SidecarDependencySet(unittest.TestCase):
    def _doc(self, deps):
        return {"schema": "o3e.deck_height_observations", "schema_version": 1, "vertical_datum": "NAP (test)",
                "inputs": {"bgt_nwb": deps}, "decks": [], "codes": {}}

    def test_missing_or_empty_dependency_map_fails(self):
        from compiler.adapters import AdapterError
        from compiler.real.scene import DECK_FIT_DEPENDENCIES, load_deck_fits
        inputs = {n: SimpleNamespace(digest="sha256:" + hashlib.sha256(n.encode()).hexdigest())
                  for n in DECK_FIT_DEPENDENCIES}
        full = {n: {"sha256": inputs[n].digest} for n in DECK_FIT_DEPENDENCIES}
        with tempfile.TemporaryDirectory(prefix="o3e-edge1-", dir=TMP) as td:
            p = Path(td) / "fits.json"
            inp = SimpleNamespace(name="deck_fits", path=p)
            for deps in ({}, {k: v for k, v in full.items() if k != "bgt_wegdeel"}):
                p.write_text(json.dumps(self._doc(deps)))
                with self.assertRaises(AdapterError) as cm:
                    load_deck_fits(inp, inputs)
                self.assertIn("dependency set incomplete", str(cm.exception))
            stale = dict(full, bgt_wegdeel={"sha256": "sha256:" + "0" * 64})
            p.write_text(json.dumps(self._doc(stale)))
            with self.assertRaises(AdapterError) as cm:
                load_deck_fits(inp, inputs)
            self.assertIn("STALE", str(cm.exception))
            p.write_text(json.dumps(self._doc(full)))
            try:                                  # the complete set passes the dependency gate (payload may be empty)
                load_deck_fits(inp, inputs)
            except AdapterError as e:
                self.assertNotIn("dependency", str(e))
                self.assertNotIn("STALE", str(e))
            except Exception:
                pass


class ExactDeckMinimum(unittest.TestCase):
    def test_exact_minimum_over_footprint_is_not_the_triangle_minimum(self):
        """A large sloped underside triangle whose lowest vertex lies outside the pier footprint: the lattice-free
        bearing needs the minimum over the footprint (clipped polygon vertices), not the triangle's vertex minimum."""
        from compiler.real.scene import SceneBuilder
        b = SceneBuilder.__new__(SceneBuilder)
        b.P = {"deck_thickness_mm": 1000, "min_gap_mm": 150}
        v = np.array([[0.0, 0.0, 5.0], [100.0, 0.0, 6.0], [0.0, 100.0, 5.0], [100.0, 100.0, 6.0]])   # 1 % slope in x
        tri = np.array([[0, 1, 3], [0, 3, 2]])
        b._deck_meshes, b._deck_index = [(v, tri, True)], None
        foot = shapely.box(50, 40, 52, 42)
        coarse = b.deck_ceiling(foot)
        exact = b.deck_ceiling(foot, exact=True)
        self.assertAlmostEqual(coarse, 5.0 - 0.15, places=9)          # triangle vertex minimum (outside the footprint)
        self.assertAlmostEqual(exact, 5.5 - 0.15, places=9)           # z at x = 50 over the footprint
        self.assertGreater(exact, coarse)


if __name__ == "__main__":
    unittest.main()
