"""PLACE-2: country-neutral region profile `generic` (OSM + DTM + lidar), NAD83(2011) + NAVD88 geodesy (GEOID18).

Design: compiler/real/DESIGN_PLACE2.md. Fail-first: written before the implementation; against HEAD every test that
names the new profile, builder or helpers fails (missing profile / module), while the nl/no identity tests pass on
HEAD and must still pass after the change (the pinned digests below were computed on HEAD code on 2026-12-08).
Run: <venv python> -I -B -m unittest compiler.tests.test_place2
"""
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np
import shapely

from compiler.real import geodesy as G

GRID = "us_noaa_g2018u0.tif"
# HEAD (pre-change) values: conversion record digests name every feature's crs-transform step; the frame digests are
# in every product. They must not move (invariant I5).
HEAD_DIGESTS = {"nl-rdnap2018": "0079d255b6e6323e7cba6230ca9dd3849bb2895d69bba2653b7e860d794e0417",
                "no-utm32-nn2000": "549c9dc1f804d2cfbc13bd6f8a7c8d27710727249d571d973da26ec7c45682e8",
                "no-utm33-nn2000": "9886d1bf7a903187870625905c23f510d988cd6999a92b940df24aebe134133d"}
HEAD_FRAMES = {("nl-rdnap2018", 92800.0, 435900.0): "sha256:e4f7e43d94be60e2bba0bdc7fcaa61f1afccb9bf8a901d94d257b57e1464e415",
               ("no-utm33-nn2000", -31170.0, 6733600.0): "sha256:fb3bbc4d17ddcbd0a4c5f8ea2a85df7db91086e425f461c01fe523c8a6cf9bbf"}
HEAD_WGS_RECORD = "sha256:df3b413434fec3e150d652d1264cd29cd5cde3a13c8f3f292532b5bd49250868"
FELLS = (362580.0, 4349350.0)            # NAD83(2011) / UTM 18N, Thames Street / Broadway (DEDUCED from the OSM box)
US_REGION = {"profile": "generic", "crs_epsg": 6347, "vertical_epsg": 5703}


def _have_grid():
    return G.grid_path(GRID).is_file()


class TestExistingProfilesUnchanged(unittest.TestCase):
    def test_conversion_records_identical_to_head(self):
        for pid, d in HEAD_DIGESTS.items():
            self.assertEqual(G.Converter(pid).digest, d, pid)

    def test_frames_identical_to_head(self):
        for (pid, x, y), d in HEAD_FRAMES.items():
            self.assertEqual(G.Converter(pid).frame(x, y).digest, d, pid)

    def test_wgs84_record_identical_to_head(self):
        from compiler import canon
        self.assertEqual(canon.digest_obj(G.Wgs84ToRegion(25833).record), HEAD_WGS_RECORD)

    def test_nl_no_profile_selection_unchanged(self):
        self.assertEqual(G.profile_for_region({}), "nl-rdnap2018")
        self.assertEqual(G.profile_for_region({"profile": "no", "crs_epsg": 25833}), "no-utm33-nn2000")


@unittest.skipUnless(_have_grid(), "GEOID18 grid not present")
class TestUsProfile(unittest.TestCase):
    def test_selected_by_crs_not_country(self):
        self.assertEqual(G.profile_for_region(US_REGION), "us-utm18-navd88-geoid18")
        # the generic profile also reaches the existing Norway profile through the same lookup
        self.assertEqual(G.profile_for_region({"profile": "generic", "crs_epsg": 25833, "vertical_epsg": 5941}),
                         "no-utm33-nn2000")

    def test_unknown_combination_rejected(self):
        with self.assertRaises(G.GeodesyError):
            G.profile_for_region({"profile": "generic", "crs_epsg": 6347, "vertical_epsg": 5941})
        with self.assertRaises(G.GeodesyError):
            G.profile_for_region({"profile": "generic", "crs_epsg": 6347})

    def test_independent_path_within_1mm(self):
        """Independent check: inverse UTM by PROJ's own utm (no grid) + numpy bilinear GEOID18 sample read from the
        grid file with rasterio; ellipsoidal h = H + N (PROJ vgridshift +multiplier=1 convention, NAVD88 -> h)."""
        import pyproj
        import rasterio
        c = G.Converter("us-utm18-navd88-geoid18")
        H = 2.5
        lat, lon, h = c.geodetic3([FELLS[0]], [FELLS[1]], [H])
        inv = pyproj.Transformer.from_pipeline("+proj=pipeline +step +inv +proj=utm +zone=18 +ellps=GRS80 "
                                               "+step +proj=unitconvert +xy_in=rad +xy_out=deg")
        lo2, la2 = inv.transform(FELLS[0], FELLS[1])
        self.assertLess(abs(lo2 - lon[0]) * 1e5, 1e-3)
        self.assertLess(abs(la2 - lat[0]) * 1e5, 1e-3)
        with rasterio.open(G.grid_path(GRID)) as ds:
            t = ds.transform
            # pixel-is-point grid: node (r, c) sits at x = t.c + (c + 0.5) * t.a for an Area-registered transform
            lon360 = lo2 % 360.0
            fc = (lon360 - t.c) / t.a - 0.5
            fr = (la2 - t.f) / t.e - 0.5
            c0, r0 = int(np.floor(fc)), int(np.floor(fr))
            win = ds.read(1, window=((r0, r0 + 2), (c0, c0 + 2))).astype(np.float64)
        dx, dy = fc - c0, fr - r0
        N = (win[0, 0] * (1 - dx) * (1 - dy) + win[0, 1] * dx * (1 - dy) + win[1, 0] * (1 - dx) * dy
             + win[1, 1] * dx * dy)
        self.assertTrue(-40 < N < -30, N)               # GEOID18 in Maryland is about -33 m (DEDUCED)
        self.assertLess(abs((H + N) - h[0]), 0.001)

    def test_frame_names_nad83(self):
        f = G.Converter("us-utm18-navd88-geoid18").frame(*FELLS)
        self.assertEqual(f.crs.horizontal_datum, "NAD83(2011)")
        self.assertEqual(f.crs.crs_id, "EPSG:6317")
        rec = G.Converter("us-utm18-navd88-geoid18").record
        self.assertIn("NAD83(2011)", rec["target_crs"])
        self.assertNotIn("ETRS89", json.dumps(rec))

    def test_altered_grid_fails(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / Path(GRID).stem / GRID
            p.parent.mkdir()
            b = bytearray(G.grid_path(GRID).read_bytes())
            b[-1] ^= 1
            p.write_bytes(bytes(b))
            with self.assertRaises(G.GeodesyError):
                G.Converter("us-utm18-navd88-geoid18", root=d)

    def test_wgs84_label_names_the_datum(self):
        w = G.Wgs84ToRegion(6347)
        self.assertIn("NAD83(2011)", w.record["label"])
        self.assertNotIn("ETRS89", w.record["label"])


class TestUsGridAbsent(unittest.TestCase):
    """Not skipped without the grid: an empty grid directory is exactly the case under test."""

    def test_missing_grid_fails(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(G.GeodesyError):
                G.Converter("us-utm18-navd88-geoid18", root=d)


class TestPipelineProfile(unittest.TestCase):
    def test_generic_profile_accepted_unknown_rejected(self):
        from compiler.real import pipeline_real as PR
        from compiler.real import scene_osm
        self.assertEqual(PR.profile({"profile": "generic"}), "generic")
        self.assertIs(PR.scene_module({"profile": "generic"}), scene_osm)
        self.assertEqual(PR.region_bbox_mm({"profile": "generic", "bbox_mm": [1, 2, 3, 4]}), [1, 2, 3, 4])
        with self.assertRaises(ValueError):
            PR.profile({"profile": "us"})

    def test_generic_steps_registered(self):
        from compiler.real import scene_osm
        for s in ("osm-highway-buffer", "osm-width-tag", "osm-lanes-width", "osm-class-width", "lidar-roof-p70",
                  "lidar-surface-raster"):
            self.assertIn(s, scene_osm.STEP_EVIDENCE, s)
        self.assertEqual(scene_osm.STEP_EVIDENCE["osm-class-width"], "INFERS")
        self.assertEqual(scene_osm.STEP_EVIDENCE["lidar-roof-p70"], "INFERS")

    def test_lidar_surface_must_be_pinned(self):
        from compiler.adapters import AdapterError
        from compiler.real import sources
        self.assertIn("lidar_surface", sources.PINNED_KINDS)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "s.tif"
            p.write_bytes(b"x")
            import hashlib
            (Path(d) / "s.tif.provenance.json").write_text(json.dumps(
                {"licence_id": "X", "attribution": "x", "sha256": hashlib.sha256(b"x").hexdigest()}))
            with self.assertRaises(AdapterError):
                sources.open_input("lidar_surface", {"path": "s.tif", "source_id": "zz.none", "kind": "lidar_surface"},
                                   Path(d))

    def test_instance_existence_inferred_without_classes(self):
        from compiler.observations import Kind
        from compiler.real.assets import instances
        self.assertEqual(instances.existence_kind("nl"), Kind.OBSERVED)
        self.assertEqual(instances.existence_kind("no"), Kind.INFERRED)
        self.assertEqual(instances.existence_kind("generic"), Kind.INFERRED)


class TestWidthLadder(unittest.TestCase):
    P = {"lane_width_mm": 3000, "highway_widths_mm": {"residential": 6000, "footway": 2000, "*": 5000}}

    def test_parse_width(self):
        from compiler.real.scene_osm import parse_width
        self.assertAlmostEqual(parse_width("21'8\""), 6.604, places=3)
        self.assertAlmostEqual(parse_width("22'0\""), 6.7056, places=4)
        self.assertAlmostEqual(parse_width("7.5"), 7.5)
        self.assertAlmostEqual(parse_width("7.5 m"), 7.5)
        self.assertAlmostEqual(parse_width("24 ft"), 7.3152, places=4)
        for bad in ("", "wide", "0", "-3", "7,5;8", "120"):
            self.assertIsNone(parse_width(bad), bad)

    def test_ladder_order_and_labels(self):
        from compiler.real.scene_osm import road_width
        w, rule, ev = road_width({"highway": "residential", "width": "21'8\"", "lanes": "2"}, self.P)
        self.assertAlmostEqual(w, 6.604, places=3)
        self.assertEqual(ev, "OSM_TAG")
        w, rule, ev = road_width({"highway": "residential", "width": "wide", "lanes": "2"}, self.P)
        self.assertEqual((w, ev), (6.0, "INFERRED"))
        self.assertTrue(rule.startswith("osm_lanes"))
        w, rule, ev = road_width({"highway": "residential"}, self.P)
        self.assertEqual((w, rule, ev), (6.0, "class_default(residential)", "INFERRED"))
        w, rule, ev = road_width({"highway": "unknown_kind"}, self.P)
        self.assertEqual((w, rule, ev), (5.0, "class_default(*)", "INFERRED"))
        # footways never take a car lane count
        w, rule, ev = road_width({"highway": "footway", "lanes": "2"}, self.P)
        self.assertEqual((w, ev), (2.0, "INFERRED"))


class _Raster:
    def __init__(self, z, x0, y1, res):
        self.z, self.x0, self.y1, self.res = z, x0, y1, res


class TestLidarRoof(unittest.TestCase):
    P = {"roof_min_rise_mm": 2000, "roof_cover_permille": 500, "roof_shrink_mm": 500, "roof_percentile": 70}

    def _rasters(self, share):
        res = 0.5
        n = 60                                      # 30 m x 30 m
        ground = _Raster(np.full((n // 2, n // 2), 2.0), 0.0, 30.0, 1.0)
        z = np.full((n, n), np.nan)
        rng = np.random.default_rng(1)
        roof = 2.0 + 9.0 + rng.normal(0, 0.05, (n, n))
        m = rng.random((n, n)) < share
        z[m] = roof[m]
        return _Raster(z, 0.0, 30.0, res), ground

    def test_measured_when_covered(self):
        from compiler.real.scene_osm import lidar_roof
        surf, dtm = self._rasters(0.9)
        r = lidar_roof(surf, dtm, shapely.box(5, 5, 25, 25), self.P)
        self.assertIsNotNone(r)
        self.assertAlmostEqual(r["roof_m"], 11.0, delta=0.1)
        self.assertGreater(r["cover_permille"], 800)

    def test_falls_through_when_sparse(self):
        from compiler.real.scene_osm import lidar_roof
        surf, dtm = self._rasters(0.3)
        self.assertIsNone(lidar_roof(surf, dtm, shapely.box(5, 5, 25, 25), self.P))

    def test_low_returns_are_not_roof(self):
        from compiler.real.scene_osm import lidar_roof
        surf, dtm = self._rasters(1.0)
        surf.z[:] = 3.0                            # 1 m above ground everywhere: cars / walls, not a roof
        self.assertIsNone(lidar_roof(surf, dtm, shapely.box(5, 5, 25, 25), self.P))


class TestFootprintClean(unittest.TestCase):
    def test_sliver_between_rowhouses_removed(self):
        """Fail-first for the first Fells Point compile (DOUBLE_OWNERSHIP building x building): B wraps A's
        west wall with a 3 cm strip; plain differencing leaves B a part thinner than 2T; the cleaned pieces are disjoint and have none."""
        from compiler.real.scene_osm import clean_footprints
        A = shapely.box(0, 0, 10, 5)
        # B is mapped 3 cm past A's west wall: a 3 cm strip of B runs along A (as way/336287478 next to 336287477)
        B = shapely.Polygon([(-0.03, 0), (0.0, 0), (0.0, 4.97), (10, 4.99), (10, 10), (-0.03, 10)])
        plain = shapely.difference(B, A)
        op = shapely.buffer(shapely.buffer(plain, -0.05, join_style="mitre"), 0.05, join_style="mitre")
        self.assertGreater(shapely.difference(plain, op).area, 0.0)          # the hazard exists without cleaning
        new, moved = clean_footprints([("way/1", A), ("way/2", B)], 0.06)
        self.assertTrue(shapely.equals(new[0], A))
        self.assertLess(shapely.intersection(new[0], new[1]).area, 1e-9)
        op = shapely.buffer(shapely.buffer(new[1], -0.05, join_style="mitre"), 0.05, join_style="mitre")
        self.assertLess(shapely.difference(new[1], op).area, 1e-6)
        self.assertIn("way/2", moved)
        self.assertNotIn("way/1", moved)

    def test_thin_strip_over_notch_removed(self):
        """Fail-first for PLACE-3 (way/336287371, way/336288264): a 4 cm strip closes a courtyard notch. Removing it
        moves no vertex off the other outline, so a vertex-only distance reports 'unchanged'."""
        from compiler.real.scene_osm import clean_footprints
        A = shapely.Polygon([(0, 0), (3, 0), (3, 4.96), (7, 4.96), (7, 0), (10, 0), (10, 5), (0, 5)])
        new, moved = clean_footprints([("way/1", A)], 0.06)
        op = shapely.buffer(shapely.buffer(new[0], -0.05, join_style="mitre"), 0.05, join_style="mitre")
        self.assertLess(shapely.difference(new[0], op).area, 1e-6)
        self.assertAlmostEqual(new[0].area, 30.0, places=3)
        self.assertGreater(moved["way/1"], 0)

    def test_too_thin_footprint_removed(self):
        from compiler.real.scene_osm import clean_footprints
        new, moved = clean_footprints([("way/1", shapely.box(0, 0, 10, 0.1))], 0.06)
        self.assertIsNone(new[0])
        self.assertEqual(moved["way/1"], -1)


if __name__ == "__main__":
    unittest.main()
