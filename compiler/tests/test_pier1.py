"""PIER-1: quay edges and pier decks from lidar (DESIGN_PIER1.md, invariants S1-S6).

Fail-first: on the pre-PIER-1 code the shore_surface module, the shore_measure tool and the shore_obs input kind do
not exist (import / lookup errors), and the behavioural fixture (a quay node next to hydro-flattened water) is
dragged down by the block mean (checked here against the unchanged terrain.build_field)."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import shapely

from compiler.adapters import AdapterError
from compiler.real import terrain
from compiler.real.sources import DTM

QUAY, WATER = 1.5, -0.3


def quay_dtm(n=40, edge=20, smear=True):
    """n x n 1 m DEM (row 0 = north, x0 = 0, y1 = n): land x < edge at QUAY, hydro-flattened water x >= edge at WATER;
    with smear the two land cells next to the edge are a TIN ramp (as the real DEM edge)."""
    a = np.full((n, n), QUAY)
    a[:, edge:] = WATER
    if smear:
        a[:, edge - 2] = 1.1
        a[:, edge - 1] = 0.4
    return DTM(a, 0.0, float(n), 1.0, 0)


def water_poly(n=40, edge=20):
    return shapely.box(edge, 0, n, n)


class BlockMeanFailFirst(unittest.TestCase):
    """The defect itself, on the unchanged field code: a land node beside the water is pulled down (the old path)."""

    def test_old_field_drags_quay_down(self):
        d = quay_dtm(smear=False)
        f = terrain.build_field(d, (0, 0, 40, 40), 2.0, None, 1)
        z = f.sample(np.array([19.9]), np.array([20.0]))[0]          # a land vertex 0.1 m from the water edge
        self.assertLess(z, QUAY - 0.5)                                # blended with the -0.3 water cells


class RuleW(unittest.TestCase):
    def test_water_cells_excluded(self):
        from compiler.real import shore_surface as SS
        d = quay_dtm(smear=False)
        d2, st = SS.corrected_dtm(d, water_poly(), shapely.Polygon(), None, 3.0)
        f = terrain.build_field(d2, (0, 0, 40, 40), 2.0, None, 1)
        z = f.sample(np.array([19.9, 10.0]), np.array([20.0, 20.0]))
        self.assertAlmostEqual(z[0], QUAY, delta=0.02)
        self.assertAlmostEqual(z[1], QUAY, delta=1e-9)
        self.assertEqual(st["water_cells_excluded"], 40 * 20)
        self.assertTrue(np.isnan(d.z).sum() == 0, "input array untouched")

    def test_smeared_edge_needs_band(self):
        """W alone keeps the DEM's TIN ramp (the Q rule exists for this): without a document the band cells are
        excluded (NaN), so the land nodes are not pulled down by the ramp either."""
        from compiler.real import shore_surface as SS
        d = quay_dtm(smear=True)
        d2, st = SS.corrected_dtm(d, water_poly(), shapely.Polygon(), None, 3.0)
        self.assertEqual(st["band_cells"], 40 * 3)
        f = terrain.build_field(d2, (0, 0, 40, 40), 2.0, None, 1)
        self.assertAlmostEqual(float(f.sample(np.array([19.9]), np.array([20.0]))[0]), QUAY, delta=0.02)


def obs_doc(dtm, piers=(), band=()):
    from compiler.real import shore_surface as SS
    return {"schema": "o3e.shore_obs", "schema_version": 1, "grid": SS.grid_record(dtm), "region": "t",
            "piers": list(piers), "band": {"cells": [list(c) for c in band]}}


class RuleQ(unittest.TestCase):
    def test_band_cells_take_measurement(self):
        from compiler.real import shore_surface as SS
        d = quay_dtm(smear=True)
        band = [(c, r, 1480, 3) for r in range(40) for c in (17, 18, 19)]        # measured quay top 1.48 m
        d2, st = SS.corrected_dtm(d, water_poly(), shapely.Polygon(), obs_doc(d, band=band), 3.0)
        self.assertEqual(st["band_cells_measured"], 120)
        self.assertTrue(np.allclose(d2.z[:, 18:20], 1.48))
        f = terrain.build_field(d2, (0, 0, 40, 40), 2.0, None, 1)
        self.assertAlmostEqual(float(f.sample(np.array([19.9]), np.array([20.0]))[0]), 1.48, delta=0.03)

    def test_band_cell_outside_band_ignored(self):
        from compiler.real import shore_surface as SS
        d = quay_dtm(smear=False)
        d2, _ = SS.corrected_dtm(d, water_poly(), shapely.Polygon(), obs_doc(d, band=[(5, 5, 9999, 3)]), 3.0)
        self.assertEqual(d2.z[5, 5], QUAY)

    def test_grid_mismatch_refused(self):
        from compiler.real import shore_surface as SS
        d = quay_dtm()
        doc = obs_doc(d)
        doc["grid"]["x0_mm"] += 1000
        with self.assertRaises(AdapterError):
            SS.corrected_dtm(d, water_poly(), shapely.Polygon(), doc, 3.0)


class RuleP(unittest.TestCase):
    def deck(self, mask, z0=1.7, car=None, boat=None, seed=0):
        rng = np.random.default_rng(seed)
        ny, nx = mask.shape
        cols, rows, zs = [], [], []
        for j in range(ny):
            for i in range(nx):
                for _ in range(4):
                    cols.append(i)
                    rows.append(j)
                    z = z0 + rng.normal(0, 0.02)
                    if car is not None and car[0] <= j < car[1] and car[2] <= i < car[3]:
                        z = z0 + 1.4 + rng.normal(0, 0.05)
                    zs.append(z)
        from compiler.real.places import shore_measure as M
        return M.deck_cells(np.array(cols), np.array(rows), np.array(zs), mask)

    def test_car_removed_by_opening(self):
        mask = np.ones((12, 30), bool)
        val, deck, filled = self.deck(mask, car=(4, 6, 10, 14))       # a 2 x 4 m car
        self.assertFalse(deck[4:6, 10:14].any())
        self.assertTrue(filled[4:6, 10:14].all())
        self.assertLess(np.abs(val[mask] - 1.7).max(), 0.08)

    def test_flat_deck_outlier_block_dropped(self):
        """A narrow (5 m) flat floating deck with an 8 m long raised end (a boat or gangway landing wider than the
        pier): the opening cannot remove it (it spans the pier width), the robust-plane rule does."""
        mask = np.ones((5, 30), bool)
        val, deck, filled = self.deck(mask, z0=0.6, car=(0, 5, 22, 30))
        self.assertFalse(deck[:, 23:].any())
        self.assertLess(np.nanmax(np.abs(val[deck | filled] - 0.6)), 0.1)

    def test_unmeasured_pier_cells_take_pier_median(self):
        from compiler.real.places import shore_measure as M
        g = shapely.box(2, 2, 12, 8)
        grid = (0.0, 10.0, 1.0, 14, 10)
        rng = np.random.default_rng(2)
        x = rng.uniform(2, 8, 1500)                         # no returns on the east 4 m of the deck
        y = rng.uniform(2, 8, 1500)
        z = 0.6 + rng.normal(0, 0.01, 1500)
        r = M.measure_pier("way/1", g, {}, "area", (x, y, z, np.ones(1500, np.int64)), grid, None, 0.07)
        self.assertTrue(r["accepted"])
        self.assertEqual(len(r["cells"]), 60)               # every pier cell has a value
        self.assertGreater(r["median_filled_cells"], 0)
        self.assertTrue(all(abs(v[2] - 600) <= 30 for v in r["cells"]))

    def test_ground_class_wins(self):
        """A cell with provider ground (class 2) returns takes their median even where the opening would call it
        non-deck (a raised class-2 terrace next to a lower deck)."""
        from compiler.real.places import shore_measure as M
        mask = np.ones((10, 10), bool)
        jj, ii = np.mgrid[0:10, 0:10]
        col, row = np.repeat(ii.ravel(), 3), np.repeat(jj.ravel(), 3)
        z = np.where(col < 7, 1.7, 2.3)                      # 3 m wide terrace 0.6 m higher (narrower than 7 m)
        val0, deck0, _ = M.deck_cells(col, row, z, mask)
        self.assertFalse(deck0[:, 8].any())                  # the filter alone removes it
        val, deck, _ = M.deck_cells(col, row, z, mask, col >= 7)
        self.assertTrue(deck[:, 7:].all())
        self.assertTrue(np.allclose(val[:, 8], 2.3))

    def test_measure_pier_accepts_and_rejects(self):
        from compiler.real.places import shore_measure as M
        g = shapely.box(2, 2, 12, 8)
        grid = (0.0, 10.0, 1.0, 14, 10)
        rng = np.random.default_rng(1)
        x = rng.uniform(2, 12, 2000)
        y = rng.uniform(2, 8, 2000)
        z = 1.7 + rng.normal(0, 0.02, 2000)
        c = np.ones(2000, np.int64)
        r = M.measure_pier("way/1", g, {}, "area", (x, y, z, c), grid, None, 0.07)
        self.assertTrue(r["accepted"])
        self.assertEqual(len(r["cells"]), 60)
        self.assertAlmostEqual(np.median([v[2] for v in r["cells"]]) / 1000, 1.7, delta=0.02)
        # water-level returns (tide, slips) never count as deck; masts above the window neither
        z2 = np.where(np.arange(2000) % 2 == 0, 0.1, 9.0)
        r2 = M.measure_pier("way/1", g, {}, "area", (x, y, z2, c), grid, None, 0.07)
        self.assertFalse(r2["accepted"])
        self.assertEqual(r2["reason"], "too_few_deck_cells")
        # a bridge over the pier: its cells are not measured
        br = shapely.buffer(shapely.LineString([(7, 0), (7, 10)]), 1.5)
        r3 = M.measure_pier("way/1", g, {}, "area", (x, y, z, c), grid, None, 0.07, br)
        self.assertGreater(r3["bridge_cells_skipped"], 0)
        self.assertTrue(all(v[3] == 2 for v in r3["cells"] if 5.5 < v[0] + 0.5 < 8.5))   # never measured there

    def test_pier_cells_applied_only_inside_accepted_piers(self):
        from compiler.real import shore_surface as SS
        d = quay_dtm(smear=False)
        pier = shapely.box(20, 10, 30, 14)                              # over the water
        cells = [[c, r, 1700, 0] for r in range(26, 30) for c in range(20, 30)]
        piers = [{"key": "way/1", "accepted": True, "cells": cells},
                 {"key": "way/2", "accepted": False, "cells": [[35, 5, 5000, 0]]}]
        water = SS.water_geometry(water_poly(), [], pier)
        d2, st = SS.corrected_dtm(d, water, pier, obs_doc(d, piers=piers), 3.0)
        self.assertEqual(st["pier_cells_measured"], 40)
        self.assertTrue(np.allclose(d2.z[26:30, 20:30], 1.7))
        self.assertTrue(np.isnan(d2.z[5, 35]))                          # still water (rejected pier ignored)


class OsmPiers(unittest.TestCase):
    def test_rules(self):
        from compiler.real import shore_surface as SS
        lon0, lat0 = -76.59, 39.28

        def pt(dx, dy):
            return {"lon": lon0 + dx * 1e-5, "lat": lat0 + dy * 1e-5}
        els = [{"type": "way", "id": 1, "tags": {"man_made": "pier", "area": "yes"},
                "geometry": [pt(0, 0), pt(10, 0), pt(10, 5), pt(0, 5), pt(0, 0)]},
               {"type": "way", "id": 2, "tags": {"man_made": "pier"}, "geometry": [pt(20, 0), pt(20, 10)]},
               {"type": "way", "id": 3, "tags": {"man_made": "pier", "width": "2"}, "geometry": [pt(30, 0), pt(30, 10)]},
               {"type": "way", "id": 4, "tags": {"highway": "footway", "bridge": "yes"},
                "geometry": [pt(5, -5), pt(5, 10)]}]
        with tempfile.TemporaryDirectory(dir=os.environ.get("O3E_TEST_TMP")) as t:
            p = Path(t) / "o.json"
            p.write_text(json.dumps({"elements": els}))
            from compiler.real.sources_no import LonLatToRegion
            xy = LonLatToRegion(6347)([pt(-10, -10), pt(50, 30)])
            bbox = (xy[0, 0], xy[0, 1], xy[1, 0], xy[1, 1])
            out = {k: (g, rule) for k, g, _, rule in SS.osm_piers(p, bbox, 6347)}
            br = SS.osm_bridges(p, 6347, 0.5)
            e3 = LonLatToRegion(6347)([pt(30, 0), pt(30, 10)])
        self.assertEqual(out["way/1"][1], "area")
        self.assertEqual(out["way/2"], (None, "line_without_width"))
        self.assertEqual(out["way/3"][1], "width_tag")
        self.assertAlmostEqual(out["way/3"][0].area / float(np.hypot(*(e3[1] - e3[0]))), 2.0, delta=0.01)
        self.assertTrue(shapely.intersects(br, out["way/1"][0]))


class Opt(unittest.TestCase):
    def test_off_by_default_and_step_switch(self):
        from compiler.real import pipeline_real, shore_surface as SS
        root = Path(__file__).resolve().parents[1] / "real" / "regions"
        k = json.loads((root / "fellspoint_place3_kerb1.json").read_text())
        self.assertFalse(SS.enabled(k["params"]))
        self.assertNotIn("shore-surface", pipeline_real.step_effects(k))
        p = json.loads((root / "fellspoint_place3_pier1.json").read_text())
        self.assertTrue(SS.enabled(p["params"]))
        self.assertEqual(pipeline_real.step_effects(p)["shore-surface"], "INFERS")

    def test_kind_registered_and_pinned(self):
        from compiler.real import crs_evidence, sources
        self.assertIn("shore_obs", sources.PINNED_KINDS)
        self.assertEqual(sources.ADAPTER_VERSIONS["shore_obs"], "shore-obs-document@1")
        self.assertIn("shore_obs", crs_evidence.ELEVATION_INPUTS)

    def test_fail_closed_unsupported(self):
        from compiler.real import shore_surface as SS
        b = SimpleNamespace(P={"shore_surface": True, "terrain_mode": "adaptive"}, region={"profile": "generic"})
        with self.assertRaises(AdapterError):
            SS.apply(b)
        b = SimpleNamespace(P={"shore_surface": True}, region={"profile": "no"})
        with self.assertRaises(AdapterError):
            SS.apply(b)

    def test_provenance_marking(self):
        from compiler.real import shore_surface as SS
        d = quay_dtm(smear=False)
        f0 = terrain.build_field(d, (0, 0, 40, 40), 2.0, None, 1)
        d2, _ = SS.corrected_dtm(d, water_poly(), shapely.Polygon(), None, 3.0)
        b = SimpleNamespace(field=terrain.build_field(d2, (0, 0, 40, 40), 2.0, None, 1), _shore_field0=f0)
        self.assertGreater(SS.field_dz(b, np.array([[19.9, 20.0, 0.0]])), 0.5)
        self.assertEqual(SS.field_dz(b, np.array([[5.0, 20.0, 0.0]])), 0.0)
        self.assertEqual(SS.field_dz(SimpleNamespace(field=f0), np.array([[19.9, 20.0, 0.0]])), 0.0)


if __name__ == "__main__":
    unittest.main()
