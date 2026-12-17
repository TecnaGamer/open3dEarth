"""CITY-2 independent PIER-1 check on the 2 km proof. Run with python -I from the repo."""
import json
from pathlib import Path
import resource
import subprocess
import sys
import time

import numpy as np
import rasterio

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from compiler.real import pointcloud
from compiler.real.places import derive, shore_measure as sm
from tools import city_mosaic as m


def reference(data, root):
    region = json.loads((root / m.city.load_config()["region_json"]).read_bytes())
    box = m.PROOFS["square"]
    assert region["bbox_mm"] == [x*1000 for x in box]
    budget = m.diskbudget.DiskBudget(root)
    pdal = data / "envs/pdal/.pixi/envs/default/bin/pdal"
    env = dict(PATH="/usr/bin:/bin", PROJ_NETWORK="OFF", OMP_NUM_THREADS="1", LC_ALL="C", HOME=str(root), TMPDIR=str(root))
    las = root / "reference.las"
    # Direct integer windows, one on each side of the 4350 km DEM boundary.
    with rasterio.open(root / region["inputs"]["dtm"]["path"]) as ds:
        dem = ds.read(1)
    for tile in m.inventory(data, "dem1m", box):
        rect = m.intersect(tile.cell, box)
        tmp = root / "reference.tif"
        budget.check(32 << 20)
        try:
            ref = derive.crop_dem(tile.path, rect, tmp)[0].astype("f4")
            a = dem[box[3]-rect[3]:box[3]-rect[1], rect[0]-box[0]:rect[2]-box[0]]
            assert a.tobytes() == ref.tobytes()
        finally:
            tmp.unlink(missing_ok=True)
    parts = []
    surface = np.full((4000, 4000), np.nan, np.float32)
    for tile in m.inventory(data, "lidar", box):
        print("reference", tile.path.name, flush=True)
        budget.check(2_000_000_000)
        pipe = pointcloud.extract_pipeline(tile.path, las, list(box), (1, 2), offset_mm=region["bbox_mm"][:2])
        try:
            subprocess.run([pdal, "pipeline", "--stdin"], env=env, input=m.encode(pipe), check=True)
            pts = sm.read_points(las, "all")
            # Re-bin each cloud directly on the entire output grid with PLACE-2.
            x, y, z, c = pts
            use = (c == 1) & (x >= box[0]) & (x < box[2]) & (y >= box[1]) & (y < box[3])
            mm = [np.rint(a[use]*1000).astype(np.int64) for a in (x, y, z)]
            ref, _ = derive.surface_raster(pointcloud.Points(*mm, c[use]), box)
            np.fmax(surface, ref.astype("f4"), out=surface)
            del x, y, mm, ref, use
            # Keep all class 2 and every class 1 point in PIER-1's deck height range.
            z, c = pts[2:]
            wl = region["params"]["sea_level_mm"] / 1000
            keep = (c == 2) | ((z > wl + sm.DECK_CLEAR_M) & (z <= wl + sm.DECK_MAX_ABOVE_M))
            parts.append(tuple(a[keep] for a in pts))
            del pts, z, c, keep
        finally:
            las.unlink(missing_ok=True)
    with rasterio.open(root / region["inputs"]["lidar_surface"]["path"]) as ds:
        assert surface.tobytes() == ds.read(1).tobytes()
    print("reference matches", dem.size, "DEM and", surface.size, "surface pixels", flush=True)
    points = tuple(np.concatenate(v) for v in zip(*parts))
    del parts
    print("returns", len(points[0]), flush=True)
    doc = sm.measure(region, root, points, root / region["inputs"]["osm"]["path"])
    m.chunks.atomic_write(root / "reference.json", m.encode(doc), budget=budget)
    result = json.loads((root / region["inputs"]["shore_obs"]["path"]).read_bytes())
    assert doc["grid"] == result["grid"]
    assert doc["band"]["cells"] == result["band"]["cells"]
    assert doc["piers"] == result["piers"]
    print("reference matches", len(doc["band"]["cells"]), "band", len(doc["piers"]), "pier records")


if __name__ == "__main__":
    start = time.monotonic()
    reference(*map(Path, sys.argv[1:]))
    print("elapsed", time.monotonic()-start, "peak KiB", resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
