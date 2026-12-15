"""WEB-2 part B tests: chunk grid, ownership rule, frame map, raster crops (compiler/web/chunks.py;
research/places/web2/DESIGN_NOTES.md). The optional real-run checks read <data root>/web2/chunks and skip when absent."""
import json
import math
import os
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT)]

from compiler.web import chunks as C  # noqa: E402

DATA = Path(os.environ.get("O3E_DATA_ROOT") or Path.home() / "open3dearth-data")
REGION = json.loads((ROOT / "compiler/real/regions/fellspoint_place3_cv9r.json").read_text())


class Grid(unittest.TestCase):
    def test_cores_partition_the_plane_on_the_l2_grid(self):
        for nx, ny in ((1, 1), (2, 2), (3, 3), (2, 3)):
            ch = C.plan_grid(REGION, nx, ny, 128.0)
            self.assertEqual(len(ch), nx * ny)
            for c in ch:
                for v in c["core"]:
                    self.assertTrue(math.isinf(v) or v % C.GRID_M == 0, (nx, ny, c))
            rng = np.random.default_rng(3)
            pts = rng.uniform(-600, 600, (20000, 2))
            pts = np.vstack([pts, [[0, 0], [128, 0], [-128, 256], [0, -0.0]]])        # points ON split lines
            counts = sum(C.in_core(c["core"], pts).astype(int) for c in ch)
            self.assertTrue(np.all(counts == 1), (nx, ny))                             # each point: exactly one owner

    def test_boxes_hold_core_plus_halo_inside_the_region(self):
        import shapely
        A, b = C.utm_affine(REGION)
        rb = np.asarray(REGION["bbox_mm"]) / 1000.0
        rp = shapely.Polygon(np.array([[rb[0], rb[1]], [rb[2], rb[1]], [rb[2], rb[3]], [rb[0], rb[3]]]) @ A.T + b)
        for c in C.plan_grid(REGION, 2, 2, 100.0):
            bx = np.asarray(c["box_mm"]) / 1000.0
            self.assertTrue(np.all(np.asarray(c["box_mm"]) % 1000 == 0))              # whole metres (raster grids)
            self.assertTrue(rb[0] <= bx[0] < bx[2] <= rb[2] and rb[1] <= bx[1] < bx[3] <= rb[3])
            bp = shapely.Polygon(np.array([[bx[0], bx[1]], [bx[2], bx[1]], [bx[2], bx[3]], [bx[0], bx[3]]]) @ A.T + b)
            k = c["core"]
            core = rp.intersection(shapely.box(max(k[0], -1e4), max(k[1], -1e4), min(k[2], 1e4), min(k[3], 1e4)))
            grown = core.buffer(99.0).intersection(rp.buffer(-0.01))          # halo = Euclidean distance
            self.assertLess(grown.difference(bp).area, 1e-6, c["name"])

    def test_single_chunk_box_is_the_region_box(self):
        c, = C.plan_grid(REGION, 1, 1, 0.0)
        self.assertEqual(c["box_mm"], REGION["bbox_mm"])
        r, products = C.chunk_region(REGION, c, DATA, "unused")
        self.assertEqual(products, [])
        self.assertEqual(r["inputs"], REGION["inputs"])

    def test_too_fine_grid_is_refused(self):
        with self.assertRaises(C.ChunkError):
            C.plan_grid(REGION, 8, 1, 0.0)                                             # 500 m wide: < 128 m chunks


class Frames(unittest.TestCase):
    def test_chunk_to_region_map_agrees_with_ecef(self):
        ch = C.plan_grid(REGION, 2, 2, 128.0)
        conv, fr = C.region_frame(REGION)
        cr = json.loads(json.dumps(REGION))
        cr["bbox_mm"] = ch[3]["box_mm"]
        _, fc = C.region_frame(cr)
        M, t = C.frame_map(fc, fr)
        rng = np.random.default_rng(5)
        p = rng.uniform(-300, 300, (50, 3)) * [1, 1, 0.1]
        want = fr.ecef_q_to_local(fc.local_to_ecef_q(p))
        self.assertLess(np.abs(p @ M.T + t - want).max(), 2e-5)                        # within quantisation (7.6 um)
        self.assertGreater(np.abs(t).max(), 50)                                       # the frames really differ


class Crop(unittest.TestCase):
    def make(self, d: Path):
        import rasterio
        from rasterio.transform import from_origin
        a = np.arange(200 * 300, dtype=np.float32).reshape(300, 200)
        p = d / "src.tif"
        with rasterio.open(p, "w", driver="GTiff", width=200, height=300, count=1, dtype="float32", crs="EPSG:6347",
                           transform=from_origin(1000.0, 5300.0, 1.0, 1.0), compress="deflate", nodata=-999999.0) as ds:
            ds.write(a, 1)
        return p, a

    def test_crop_values_and_deterministic_bytes(self):
        import rasterio
        with tempfile.TemporaryDirectory() as t:
            src, a = self.make(Path(t))
            box = [1050000, 5100000, 1150000, 5250000]
            h1 = C.crop_raster(src, box, Path(t) / "a.tif")
            h2 = C.crop_raster(src, box, Path(t) / "b.tif")
            self.assertEqual(h1, h2)
            with rasterio.open(Path(t) / "a.tif") as ds:
                self.assertEqual((ds.transform.c, ds.transform.f), (1050.0, 5250.0))
                np.testing.assert_array_equal(ds.read(1), a[50:200, 50:150])

    def test_off_grid_box_is_refused(self):
        with tempfile.TemporaryDirectory() as t:
            src, _ = self.make(Path(t))
            with self.assertRaises(C.ChunkError):
                C.crop_raster(src, [1050500, 5100000, 1150000, 5250000], Path(t) / "c.tif")


class RealRuns(unittest.TestCase):
    """the measured runs under <data root>/web2/chunks (skipped when absent)"""

    def runs(self, *names):
        ws = [DATA / "web2/chunks" / n for n in names]
        if not all((w / "run.json").is_file() for w in ws):
            self.skipTest("chunk runs not present")
        return ws

    def test_chunked_buildings_match_the_single_build(self):
        a, b = self.runs("g1x1", "g2x2")
        r = C.compare(a, b)["features"]["building"]
        self.assertEqual((r["missing"], r["extra"], r["duplicate_keys"]), (0, 0, 0), r)
        self.assertEqual(r["single"], r["chunked"])

    def test_no_owned_building_clipped(self):
        b, = self.runs("g2x2")
        meta = json.loads((b / "run.json").read_text())
        self.assertEqual(sum(t["owned_buildings_clipped"] for t in meta["timing"].values()), 0)

    def test_rebuild_is_byte_identical(self):
        s1, s2 = DATA / "web2/chunks/site_g2x2", DATA / "web2/chunks/site_g2x2_rebuild"
        if not (s1.is_dir() and s2.is_dir()):
            self.skipTest("stitched sites not present")
        f1 = {p.relative_to(s1).as_posix(): p.read_bytes() for p in s1.rglob("*") if p.is_file()}
        f2 = {p.relative_to(s2).as_posix(): p.read_bytes() for p in s2.rglob("*") if p.is_file()}
        self.assertEqual(sorted(f1), sorted(f2))
        self.assertTrue(all(f1[k] == f2[k] for k in f1))


if __name__ == "__main__":
    unittest.main()
