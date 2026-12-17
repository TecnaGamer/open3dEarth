"""CITY-2. Exercise the cross-check independently of a decoder or writable data root."""
import unittest
from pathlib import Path
from types import SimpleNamespace

import laspy
import pyproj
import numpy as np
from rasterio.io import MemoryFile
from rasterio.transform import from_origin

from tools import city2_verify as proof, city_mosaic as writer


class CrossChecks(unittest.TestCase):
    def test_missing_tile(self):
        with self.assertRaisesRegex(ValueError, "missing"):
            writer.check_file(Path(__file__).with_suffix(".missing.laz"), "0" * 64)

    def test_missing_vertical_or_geoid(self):
        # A registered EPSG:6347 horizontal CRS alone lacks the required vertical evidence.
        wkt = pyproj.CRS.from_epsg(6347).to_wkt()
        h = SimpleNamespace(vlrs=[laspy.vlrs.known.WktCoordinateSystemVlr(wkt)], evlrs=[])
        with self.assertRaisesRegex(ValueError, "CRS"):
            proof.header(h, (362000, 4349000, 363000, 4350000))

    def test_wrong_dem_crs(self):
        with MemoryFile() as mem, mem.open(driver="GTiff", width=10012, height=10012, count=1,
                 dtype="float32", tiled=True, SPARSE_OK=True, transform=from_origin(359994, 4350006, 1, 1),
                 crs=26917, nodata=writer.ND) as ds:
            with self.assertRaisesRegex(ValueError, "CRS"):
                writer.check_dem(ds, (360000, 4340000, 370000, 4350000))

    def test_overlap(self):
        a = np.array([1.0, writer.ND], "f4")
        writer.check_overlap(a, np.array([1.00015, 2.0], "f4"))
        with self.assertRaisesRegex(ValueError, "overlap"):
            writer.check_overlap(a, np.array([1.00025, 2.0], "f4"))

    def test_reassemble_closed_edges(self):
        # The point on both internal limits is in the north-east output pixel.
        box = (999, 999, 1001, 1001)
        for order in ((0, 1), (1, 0)):
            a = np.full((4, 4), np.nan, "f4")
            b = a.copy()
            for index in order:
                cell = (0, 0, 1000, 1000) if index == 0 else (1000, 1000, 2000, 2000)
                data = np.full((2001, 2001), np.nan, "f4")
                data[2000*index, 2000*(1-index)] = 21-index
                proof.reassemble(a, box, cell, data)
                writer.merge_surface(b, box, cell, data)
            proof.same_pixels(a, b, "edge cells")
            self.assertEqual(a[1, 2], 21)
            self.assertEqual(np.isfinite(a).sum(), 1)
            b[1, 2] = np.nan
            with self.assertRaisesRegex(ValueError, "edge cells"):
                proof.same_pixels(a, b, "edge cells")
