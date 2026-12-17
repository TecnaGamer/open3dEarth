"""CITY-2 offline mosaic contract. No downloads or decoder required."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import rasterio
from rasterio.transform import from_origin

from compiler.web import city, chunks, diskbudget
from tools import city_mosaic as m


class MosaicTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_wrong_crs(self):
        path = self.root / "bad.tif"
        with rasterio.open(path, "w", driver="GTiff", width=10012, height=10012, count=1,
                           transform=from_origin(359994, 4350006, 1, 1), dtype="float32",
                           crs="EPSG:6347", nodata=m.ND, SPARSE_OK=True) as ds:
            with self.assertRaisesRegex(ValueError, "CRS"):
                m.check_dem(ds, (360000, 4340000, 370000, 4350000))

    def test_missing_tile(self):
        with self.assertRaisesRegex(ValueError, "missing"):
            m.check_file(self.root / "absent.laz", "a" * 64)

    def test_overlap(self):
        a = np.array([[1, m.ND, 3]], np.float32)
        b = np.array([[1.00013, 2, m.ND]], np.float32)
        m.check_overlap(a, b)
        b[0, 0] = 1.001
        with self.assertRaisesRegex(ValueError, "overlap"):
            m.check_overlap(a, b)

    def test_config(self):
        cfg = city.load_config()
        self.assertEqual(cfg["region_json"], "derived/city2/region.json")
        region = m.frame(cfg, "city")
        self.assertEqual(region["bbox_mm"], cfg["frame_box_mm"])
        self.assertEqual(region["crs_epsg"], 6347)
        self.assertFalse(region["params"]["instances"])
        self.assertTrue(region["params"]["shore_surface"])
        self.assertEqual({k: v["kind"] for k, v in region["inputs"].items()},
                         {"dtm": "dem", "lidar_surface": "lidar_surface", "shore_obs": "shore_obs", "osm": "osm"})
        path = self.root / cfg["region_json"]
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(region))
        with patch.object(chunks, "build_run", return_value="accepted"), patch.object(chunks, "dirty_overlay", return_value=[]):
            self.assertEqual(city.city_build(city.DEFAULT, path, self.root, self.root, "python"), "accepted")

    def test_duplicate_and_stale_plan(self):
        budget = diskbudget.DiskBudget(self.root)
        with m.writer_lock(self.root):
            with self.assertRaises(BlockingIOError), m.writer_lock(self.root):
                self.fail("second writer")
            first = m.bind(self.root, b"plan 1", budget)
        with m.writer_lock(self.root):
            self.assertEqual(first, m.bind(self.root, b"plan 1", budget))
            with self.assertRaisesRegex(ValueError, "stale"):
                m.bind(self.root, b"plan 2", budget)

    def test_cache_crash_corruption_and_reused_id(self):
        budget = diskbudget.DiskBudget(self.root)
        tile = m.Tile(Path("tile.laz"), (), (), "raw", "xml")
        a = np.arange(10, dtype=np.float32)
        calls = []

        def compute():
            calls.append(1)
            return a, a*2

        for _ in range(2):
            result = m.cached(self.root, tile, "plan", budget, compute)
            np.testing.assert_array_equal(result[1], a*2)
        self.assertEqual(len(calls), 1)
        (self.root / "tile.zst").write_bytes(b"partial")
        m.cached(self.root, tile, "plan", budget, compute)
        (self.root / "tile.done").unlink()
        m.cached(self.root, tile, "plan", budget, compute)
        m.cached(self.root, m.Tile(tile.path, (), (), "changed", "xml"), "plan", budget, compute)
        self.assertEqual(len(calls), 4)

    def test_no_partial_raster_on_failure_or_disk_stop(self):
        budget = diskbudget.DiskBudget(self.root)
        path = self.root / "file"
        with self.assertRaises(RuntimeError), m.staged(path, budget, 100) as tmp:
            tmp.write_bytes(b"partial")
            raise RuntimeError
        self.assertFalse(path.exists() or tmp.exists())
        with patch.object(budget, "check", side_effect=diskbudget.DiskFloor), self.assertRaises(diskbudget.DiskFloor):
            with m.staged(path, budget, 100):
                self.fail("wrote below floor")

    def test_exact_boundaries(self):
        a = np.full((2001, 2001), np.iinfo(np.int32).min, np.int32)
        pts = []
        # Four points along the y=1000 join, one on the east join of the tile.
        m.accumulate(a, pts, np.full_like(a, 2), (0, 0, 1000, 1000), (0, 0, 2000, 2000),
                     np.array([0, 0, 500, 1000000]), np.array([1000000]*4),
                     np.array([1, 2, 3, 4]), np.ones(4))
        self.assertEqual(a[0, [0, 1, 2000]].tolist(), [2, 3, 4])
        self.assertEqual(pts[0][:, 1].tolist(), [1000]*4)
        # Surface chooses the north row while shore chooses the south row.
        out = np.full((2, 2), np.nan)
        m.merge_surface(out, (0, 1000, 1, 1001), (0, 0, 1000, 1000), a)
        self.assertEqual(out[1].tolist(), [2, 3])
        self.assertTrue(np.isnan(out[0]).all())
        a[0, :2] = [1, 5]
        m.merge_surface(out, (0, 1000, 1, 1001), (0, 0, 1000, 1000), a)
        self.assertEqual(out[1].tolist(), [2, 5])

    def test_dem_cores_halos_and_void(self):
        from types import SimpleNamespace
        rect = (0, 0, 4, 1)

        def part(cell, values):
            tile = m.Tile(Path("a"), cell, rect, "", "")
            return tile, SimpleNamespace(read=lambda *a, **kw: np.array([values], np.float32))

        left = part((0, 0, 1, 1), [1, 2, 3, m.ND])
        right = part((1, 0, 4, 1), [1.0001, 2.0001, m.ND, m.ND])
        for parts in ([left, right], [right, left]):
            a = m.dem_block(rect, parts)
            np.testing.assert_array_equal(a, np.array([[1, 2.0001, 3, m.ND]], np.float32))
        # A comparison against only the selected sample misses the outer pair.
        other = part((5, 0, 6, 1), [0.99985, 2, 3, m.ND])
        with self.assertRaisesRegex(ValueError, "overlap"):
            m.dem_block(rect, [left, right, other])

    def test_missing_manifest_entry_and_broken_source(self):
        folder = self.root / "downloads/city-stage2/dem1m"
        folder.mkdir(parents=True)
        manifest = folder / "MANIFEST.sha256"
        manifest.write_text("")
        with self.assertRaisesRegex(ValueError, "sha256"):
            m.inventory(self.root, "dem1m", (0, 0, 1, 1))
        name = "USGS_1M_18_x36y435_MD_4County_D24.tif"
        manifest.write_text(("0"*64+"  "+name+"\n")*2)
        with patch.dict(m.PINS, dem1m=m.sha(manifest)), self.assertRaisesRegex(ValueError, "duplicate"):
            m.inventory(self.root, "dem1m", (0, 0, 1, 1))

    def test_forged_lidar_vertical(self):
        from types import SimpleNamespace
        tile = m.Tile(Path("test.laz"), (), (), "", "")
        reply = {"metadata": {"srs": {"compoundwkt": m.pyproj.CRS.from_epsg(6347).to_wkt()}, "count": 1}}
        with patch.object(m.subprocess, "run", return_value=SimpleNamespace(stdout=m.encode(reply))), \
                m.writer_lock(self.root) as lock, self.assertRaisesRegex(ValueError, "LAZ CRS"):
            m.reduce_laz(tile, None, Path("pdal"), self.root, None, lock)
