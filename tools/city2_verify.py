"""CITY-2 offline cross-check of tools.city_mosaic on two small areas. No disk outputs.

Run envs/py/bin/python -IB tools/city2_verify.py DATA fells|square --proof-root ROOT -j1.
Checks the producer's retained reductions, plus uncompressed LAS 1.4 chunk seeds
from the actual sources. Does not run an external decoder or write any data.
"""
from __future__ import annotations

import argparse
from contextlib import ExitStack
import json
from pathlib import Path
import resource
import struct
import sys
import time
from types import SimpleNamespace
from collections import Counter

import laspy
import numpy as np
import rasterio

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compiler.real import crs_evidence as ce, sources_no, shore_surface as ss
from compiler.real.places import shore_measure
from compiler.web import chunks, city
from tools import city_mosaic as m


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def header(h, cell):
    wkts = [v.string for v in [*h.vlrs, *(h.evlrs or [])] if type(v).__name__ == "WktCoordinateSystemVlr"]
    require(len(wkts) == 1 and ce.crs_statements(wkts[0], "LAZ") == dict(h=6347, v=5703, geoid="GEOID18"),
            "wrong LAZ CRS, vertical datum or geoid")
    x, y, r, t = cell
    require(h.point_format.id == 6 and h.point_format.size == 30 and np.all(h.scales == .01)
            and not h.offsets.any() and 0 < h.point_count <= 22_420_216 and
            x <= h.mins[0] <= h.maxs[0] <= r and y <= h.mins[1] <= h.maxs[1] <= t,
            "unexpected LAS footprint, count or grid")


def seeds(path, h):
    """Pinned format 6, LASzip layered v3. Each chunk starts with one literal 30-byte point."""
    vlrs = [v.record_data for v in h.vlrs if type(v).__name__ == "LasZipVlr"]
    require(vlrs == [bytes.fromhex("03000000030404000000000050c30000ffffffffffffffffffffffffffffffff01000a001e000300")],
            "unexpected LASzip layout")
    with path.open("rb") as stream:
        stream.seek(h.offset_to_point_data)
        end, = struct.unpack("<Q", stream.read(8))
        rows, remaining = [], h.point_count
        while remaining:
            x, y, z, cls = struct.unpack("<iii4xB13x", stream.read(30))
            count, *sizes = struct.unpack("<10I", stream.read(40))
            require(count == min(remaining, 50000), "bad point count")
            rows.append((x*10, y*10, z*10, cls))
            remaining -= count
            stream.seek(sum(sizes), 1)
        require(stream.tell() == end, "layer sizes disagree with chunk table")
        return np.asarray(rows, dtype=np.int64).T


def same_pixels(a, b, name):
    require(a.shape == b.shape and a.dtype == b.dtype and a.tobytes() == b.tobytes(),
            f"{name} differs from reference")


def dem(data, box, held, output):
    x, y, r, t = box
    with ExitStack() as stack:
        tiles = m.inventory(data, "dem1m", box)
        opened = [(tile, stack.enter_context(rasterio.open(tile.path))) for tile in tiles]
        full = np.full((t-y, r-x), m.ND, "f4")
        for tile, ds in opened:
            m.check_dem(ds, tile.cell)
            area = m.intersect(box, tile.cell)
            require(area[0] < area[2] and area[1] < area[3], "expected nominal core")
            # Independently read the nominal areas using the affine in the source file.
            w = rasterio.windows.from_bounds(*area, ds.transform)
            ref = ds.read(1, window=rasterio.windows.Window(round(w.col_off), round(w.row_off),
                                                             round(w.width), round(w.height)))
            full[m.window_in(area, box).toslices()] = ref
        for rect in m.blocks(box):
            same_pixels(m.dem_block(rect, opened), full[m.window_in(rect, box).toslices()], "DEM block")
    with rasterio.open(data / held["inputs"]["dtm"]["path"]) as ds:
        same_pixels(full[m.window_in(m.PROOFS["fells"], box).toslices()], ds.read(1), "Fells DEM")
    with rasterio.open(output) as ds:
        same_pixels(full, ds.read(1), "output DEM")
    return int(full.size)


def osm(data, region, box, held, output):
    path = data / m.OSM
    m.check_file(m.side(path), m.OSM_SIDE)
    m.check_file(path, json.loads(m.side(path).read_bytes())["sha256"])
    w, s, e, n = chunks._lonlat_box(region, region["bbox_mm"], city.load_config()["osm_margin_m"])
    selected = []
    for element in json.loads(path.read_bytes())["elements"]:
        bounds = chunks._elem_bounds(element)
        if not bounds or not (bounds[2] < w or bounds[0] > e or bounds[3] < s or bounds[1] > n):
            selected.append(element)
    require(json.loads(output.read_bytes())["elements"] == selected, "OSM crop mismatch")
    del selected
    cut = output
    gold = data / held["inputs"]["osm"]["path"]
    fells = m.PROOFS["fells"]
    a, b = [sources_no.load_osm(SimpleNamespace(path=p, name="osm"), fells, 6347)[0] for p in (gold, cut)]
    for typ in ("building", "highway", "water"):
        require(len(a[typ]) == len(b[typ]) and all(
            u.key == v.key and u.tags == v.tags and u.geom.equals_exact(v.geom, 0)
            for u, v in zip(a[typ], b[typ])), f"Fells {typ} mismatch")
    sea, _, keys = sources_no.sea_polygon_ways(a["coastline"], fells)
    other, _, ways = sources_no.sea_polygon_ways(b["coastline"], fells)
    require(keys == ways and sea.equals(other), "Fells contributing sea mismatch")
    return m.Shore(cut, box), {k: len(a[k]) for k in ("building", "highway", "water")} | {"sea_ways": len(keys)}


def reassemble(output, box, tile, reduced):
    # North-up tile rows flipped here. The first south-up row owns y in [south,south+.5).
    # This also covers a tile whose sole contribution is its last row or column.
    x, y, u, v = tile
    w, s, e, n = box
    left, bottom = max(w, x), max(s, y)
    nx, ny = min(e*2, u*2+1)-2*left, min(n*2, v*2+1)-2*bottom
    if nx > 0 and ny > 0:
        dest = output[::-1][2*(bottom-s):2*(bottom-s)+ny, 2*(left-w):2*(left-w)+nx]
        values = reduced[::-1][2*(bottom-y):2*(bottom-y)+ny, 2*(left-x):2*(left-x)+nx]
        np.fmax(dest, values, out=dest)


def check_shore(obs, box, shore, records):
    w, s, e, n = box
    grid = (w, n, 1, e-w, n-s)
    col, row, z, cls = records.T
    pts = (w+col+.5, n-row-.5, z*.001, cls)
    piers = [shore_measure.measure_pier(key, geom, tags, rule, pts, grid, shore.buildings,
                                         obs["water_level_mm"]/1000, shore.bridges)
             for key, geom, tags, rule in shore.piers]
    require(piers == obs["piers"], "pier record mismatch")
    import shapely
    pu = shapely.union_all([g for (_, g, _, _), p in zip(shore.piers, piers) if p["accepted"]])
    water = ss.water_geometry(shore.water, [], pu)
    band = shore_measure.measure_band(water, pu, pts, grid)
    require(band["cells"] == obs["band"]["cells"], "quay rows differ from PIER-1")


def verify(data, name, root):
    cfg = city.load_config()
    folder = (root / cfg["region_json"]).parent
    receipt = json.loads((folder / "receipt.json").read_bytes())
    m.check_file(folder / "plan.json", receipt["plan"])
    m.check_file(folder / "region.json", receipt["region"])
    region = json.loads((folder / "region.json").read_bytes())
    for key, filename in m.FILES.items():
        require(region["inputs"][key]["path"] == str((folder / filename).relative_to(root)), "unexpected product")
        m.check_file(m.side(folder / filename), receipt["sidecars"][filename])
    m.verify(region, root)
    require(region["bbox_mm"] == m.frame(cfg, name)["bbox_mm"], "wrong proof window")
    box = m.PROOFS[name]
    x, y, r, t = box
    fells = m.PROOFS["fells"]
    require((r-x)*(t-y) <= 4_000_000 and m.intersect(box, fells) == fells, "proof window only")
    held = json.loads(m.TEMPLATE.read_bytes())
    result = {"window": box, "receipt": receipt["region"]}
    for spec in held["inputs"].values():
        if spec["kind"] in ("dem", "lidar_surface", "shore_obs"):
            m.check_file(data / spec["path"], spec["declaration"]["sha256"])
    result["dem_pixels"] = dem(data, box, held, folder / m.FILES["dtm"])
    shore, result["fells_osm"] = osm(data, region, box, held, folder / m.FILES["osm"])
    tiles = m.inventory(data, "lidar", box)
    result["laz_files"] = len(tiles)
    counts = 0
    reference = np.full(((t-y)*2, (r-x)*2), np.nan, "f4")
    candidates = [np.empty((0, 4), np.int32)]
    seed_pixels = 0
    for tile in tiles:
        def no_recompute():
            raise ValueError(f"missing, stale or corrupt cache {tile.path.name}")

        reduced, points = m.cached(folder, tile, receipt["plan"], None, no_recompute)
        require(reduced.dtype == np.float32 and reduced.shape == (2001, 2001), "wrong cache grid")
        with laspy.open(tile.path) as reader:
            header(reader.header, tile.cell)
            px, py, pz, cls = seeds(tile.path, reader.header)
            counts += len(px)
            c = cls == 1
            # Compare actual first points against the corresponding maxima in each reduction.
            maxima = reduced[::-1][(py[c]-tile.cell[1]*1000)//500, (px[c]-tile.cell[0]*1000)//500]
            require(np.all(maxima >= (pz[c]/1000).astype("f4")), "seed exceeds cached maximum")
            seed_pixels += len(maxima)
        reassemble(reference, box, tile.cell, reduced)
        candidates.append(points)
    result.update(literal_points=counts, class1_seeds=seed_pixels, measured_pixels=int(np.isfinite(reference).sum()))
    with rasterio.open(folder / m.FILES["lidar_surface"]) as ds:
        same_pixels(ds.read(1), reference, "whole surface vs reductions")
    with rasterio.open(data / held["inputs"]["lidar_surface"]["path"]) as ds:
        same_pixels(reference[m.window_in(fells, box, 2).toslices()], ds.read(1), "Fells lidar surface")
    obs = json.loads((folder / m.FILES["shore_obs"]).read_bytes())
    records = np.concatenate(candidates)
    check_shore(obs, box, shore, records)
    result.update(piers=sum(p["accepted"] for p in obs["piers"]), band=len(obs["band"]["cells"]))
    gold = json.loads((data / held["inputs"]["shore_obs"]["path"]).read_bytes())
    dx, dy = fells[0]-x, t-fells[3]

    width, height = fells[2]-fells[0], fells[3]-fells[1]

    def crop(doc, dc=0, dr=0):
        def cells(rows):
            return Counter((i-dc, j-dr, z, k) for i, j, z, k in rows
                           if dc <= i < dc+width and dr <= j < dr+height)
        piers = {p["key"]: cells(p["cells"]) for p in doc["piers"] if p["accepted"]}
        return {k: v for k, v in piers.items() if v}, cells(doc["band"]["cells"])

    expected, band = crop(gold)
    actual, observed = crop(obs, dx, dy)
    result["pier_rows_removed"] = sum((expected[k]-actual.get(k, Counter())).total() for k in expected)
    result["pier_rows_added"] = sum((actual[k]-expected.get(k, Counter())).total() for k in actual)
    result["band_removed"] = (band-observed).total()
    result["band_added"] = (observed-band).total()
    result["exact_shore_crop"] = (actual, observed) == (expected, band)
    if name == "square":
        # Diagnostic only. Keep the pure-crop acceptance criterion even if the replay succeeds.
        # Change only the measurement extent, with the SAME retained returns and parent OSM.
        col, row = records[:, :2].T
        within = (col >= dx) & (col < dx+width) & (row >= dy) & (row < dy+height)
        subset = records[within]
        subset[:, :2] -= (dx, dy)
        local = m.Shore(folder / m.FILES["osm"], fells)
        replay = local.document(m.frame(cfg, "fells"), subset)
        result["exact_shore_remeasurement"] = crop(replay) == (expected, band)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("window", choices=("fells", "square"))
    parser.add_argument("--proof-root", type=Path, required=True)
    parser.add_argument("-j", choices=[1], type=int, required=True)
    args = parser.parse_args()
    if not sys.flags.isolated:
        parser.error("use python -I for staged data")
    start = time.monotonic()
    with rasterio.Env(GDAL_CACHEMAX=128 << 20, GDAL_NUM_THREADS="1", PROJ_NETWORK="OFF"):
        report = verify(args.data, args.window, args.proof_root)
    report.update(seconds=round(time.monotonic()-start, 3), peak_rss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    print(json.dumps(report, sort_keys=True))
    if not report["exact_shore_crop"]:
        sys.exit("Fells shore crop differs from the held window")
