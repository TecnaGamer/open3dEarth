"""CITY-2 offline Baltimore inputs. See handoffs/CITY-2-design.md. Run with python -I."""
from __future__ import annotations

import argparse
from compression import zstd
from contextlib import contextmanager
from dataclasses import dataclass
import hashlib
import io
import json
import os
from pathlib import Path
import re
import resource
import shutil
import subprocess
import sys
import time
from types import SimpleNamespace
import xml.etree.ElementTree as ET

import laspy
import numpy as np
import pyproj
import rasterio
from rasterio.transform import from_origin
from rasterio.windows import Window
import shapely

REPO = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    sys.path.insert(0, str(REPO))

from compiler.real import crs_evidence as ce, shore_surface as ss, sources, sources_no
from compiler.real.places import derive, shore_measure as sm
from compiler.web import city, chunks, diskbudget

# LOCAL-MEASURED. Pin the complete DATA-4 lists, including the XMLs. An
# omitted file must never be mistaken for water or for a sparse acquisition.
PINS = {"dem1m": "b6f9f6b23debd6382327c01bd3666f2903563f40ad731eecf3c49827e464fb56",
        "lidar": "47d328865ed672a8df72fa78fcb8cef00c136669b38155ba5f15a0de83a5cd20"}
OSM = Path("downloads/city-stage1/osm/city_osm.json")
OSM_SIDE = "ed8bb005f561b848c32640ad5a81d4edda23fe1aefc881a808beab688ddd7041"
SURVEY = "MD_4County_D24"
ND = -999999.0
VERSION = "city-mosaic@1"
TEMPLATE = REPO / "compiler/real/regions/fellspoint_place3_cv9r.json"
PROOFS = {"fells": (362330, 4349100, 362830, 4349850), "square": (361500, 4348500, 363500, 4350500)}
FILES = {"osm": "osm.json", "dtm": "dtm.tif", "lidar_surface": "lidar_surface.tif", "shore_obs": "shore_obs.json"}
sha = chunks.sha256_file


def side(path):
    return path.with_name(path.name + ".provenance.json")


def encode(obj):
    return (json.dumps(obj, sort_keys=True, allow_nan=False, separators=(",", ":")) + "\n").encode()


def frame(cfg, window):
    r = city.frame_region(cfg)
    if (r["crs_epsg"], r["vertical_epsg"], r["profile"]) != (6347, 5703, "generic"):
        raise ValueError("unexpected Baltimore frame CRS or profile")
    if window != "city":
        r["bbox_mm"] = [x * 1000 for x in PROOFS[window]]
        r["name"] += "_" + window
    t = json.loads(TEMPLATE.read_bytes())
    r.update(survey=SURVEY, params=dict(t["params"], instances=False), source_declarations={})
    for key in FILES:
        spec = t["inputs"][key]
        r["inputs"][key] = dict(kind=spec["kind"], source_id=spec["source_id"])
    return r


def check_file(path, digest):
    if not path.is_file():
        raise ValueError(f"missing tile or input {path.name}")
    if sha(path) != digest:
        raise ValueError(f"sha256 mismatch {path.name}")


def intersect(a, b):
    return max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])


def window_in(box, parent, scale=1):
    x, y, r, t = box
    return Window((x-parent[0])*scale, (parent[3]-t)*scale, (r-x)*scale, (t-y)*scale)


@dataclass(frozen=True)
class Tile:
    path: Path
    cell: tuple
    bounds: tuple
    digest: str
    xml: str


def check_xml(path, dem):
    tree = ET.parse(path)
    grid, datum = (("NAD83 / UTM zone 18N", "North_American_Datum_1983") if dem else
                   ("NAD83(2011) / UTM Zone 18N", "NAD83_National_Spatial_Reference_System_2011"))
    title = path.stem.replace("USGS_1M_18_", "USGS 1 Meter 18 ").replace("_MD_", " MD_") if dem else (
        "USGS Lidar Point Cloud MD_4County_D24 " + path.stem.split("_")[-1])
    vert = ("in meters and are referenced to the North American Vertical Datum of 1988" in tree.findtext(".//abstract", "")
            if dem else tree.findtext(".//altdatum") == "North American Vertical Datum 1988"
            and tree.findtext(".//altunits") == "metre")
    if not (vert and tree.findtext(".//title") == title and tree.findtext(".//gridsysn") == grid
            and tree.findtext(".//horizdn") == datum and tree.findtext(".//utmzone") == "18"):
        raise ValueError(f"XML survey or CRS mismatch {path.name}")


def inventory(data, kind, box):
    folder = data / "downloads/city-stage2" / kind
    manifest = folder / "MANIFEST.sha256"
    check_file(manifest, PINS[kind])
    dem = kind == "dem1m"
    entries = {}
    for line in manifest.read_text().splitlines():
        digest, name = line.split()
        if name in entries or Path(name).name != name:
            raise ValueError(f"duplicate or unsafe tile {name}")
        entries[name] = digest
    tiles = []
    for name, digest in sorted(entries.items()):
        if name.endswith(".xml"):
            continue
        path = folder / name
        if dem:
            match = re.fullmatch(r"USGS_1M_18_x(\d+)y(\d+)_MD_4County_D24\.tif", name)
            x, t = (int(v)*10000 for v in match.groups())
            cell = x, t-10000, x+10000, t
            bounds = x-6, t-10006, x+10006, t+6
        else:
            match = re.fullmatch(r"USGS_LPC_MD_4County_D24_18suj(\d{3})(\d{3})\.laz", name)
            x, y = (int(v)*100 + off for v, off in zip(match.groups(), (300000, 4300000)))
            bounds = cell = x, y, x+1000, y+1000
        a, b, c, d = intersect(bounds, box)
        if a > c or b > d or (dem and (a == c or b == d)):
            continue
        xml = path.with_suffix(".xml")
        check_file(xml, entries[xml.name])
        check_xml(xml, dem)
        check_file(path, digest)  # opaque byte hash only, PDAL alone interprets LAZ
        tiles.append(Tile(path, cell, bounds, digest, entries[xml.name]))
    if not tiles or len({t.cell for t in tiles}) != len(tiles):
        raise ValueError(f"missing or duplicate cells in {kind}")
    return tiles


def check_dem(ds, cell):
    if not ds.crs or ce.crs_statements(ds.crs.to_wkt(), ds.name)["h"] != 26918:
        raise ValueError(f"DEM CRS mismatch {ds.name}")
    t = ds.transform
    if (ds.shape != (10012, 10012) or ds.dtypes != ("float32",) or ds.nodata != ND
            or (t.a, t.b, t.d, t.e) != (1, 0, 0, -1)
            or max(abs(t.c-cell[0]+6), abs(t.f-cell[3]-6)) > .001):
        raise ValueError(f"DEM grid mismatch {ds.name}")


def check_overlap(a, b):
    valid = (a != ND) & (b != ND)
    if np.any(np.abs(a[valid] - b[valid]) > .0002):
        raise ValueError("DEM overlap mismatch exceeds 0.2 mm")


def blocks(box):
    for y in range(box[1], box[3], 1000):
        for x in range(box[0], box[2], 1000):
            yield x, y, min(x+1000, box[2]), min(y+1000, box[3])


def dem_block(box, datasets):
    out = np.full((box[3]-box[1], box[2]-box[0]), ND, np.float32)
    parts = []
    for tile, ds in datasets:
        rect = intersect(box, tile.bounds)
        if rect[0] >= rect[2] or rect[1] >= rect[3]:
            continue
        a = ds.read(1, window=window_in(rect, tile.bounds))
        if not np.isfinite(a).all():
            raise ValueError("unexpected non-finite DEM value")
        for old, b in parts:
            common = intersect(old, rect)
            if common[2] > common[0] and common[3] > common[1]:
                check_overlap(a[window_in(common, rect).toslices()], b[window_in(common, old).toslices()])
        parts.append((rect, a))
        dst = out[window_in(rect, box).toslices()]
        take = (dst == ND)
        core = intersect(rect, tile.cell)
        if core[2] > core[0] and core[3] > core[1]:
            take[window_in(core, rect).toslices()] = True
        np.copyto(dst, a, where=take & (a != ND))
    return out


@contextmanager
def staged(path, budget, size):
    budget.check(size, path=path.parent)
    tmp = path.with_name("." + path.name + ".part")
    tmp.unlink(missing_ok=True)
    try:
        yield tmp
        with tmp.open("rb") as f:
            os.fsync(f.fileno())
        os.replace(tmp, path)
        fd = os.open(path.parent, os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    finally:
        tmp.unlink(missing_ok=True)


@contextmanager
def raster(path, box, scale, budget):
    w, h = (box[2]-box[0])*scale, (box[3]-box[1])*scale
    with staged(path, budget, (w+256)*(h+256)*5) as tmp:
        with rasterio.open(tmp, "w", driver="GTiff", width=w, height=h, count=1, dtype="float32",
                           tiled=True, blockxsize=256, blockysize=256, compress="deflate", BIGTIFF="IF_SAFER",
                           transform=from_origin(box[0], box[3], 1/scale, 1/scale),
                           crs="EPSG:26918" if scale == 1 else "EPSG:6347", nodata=ND if scale == 1 else None) as ds:
            yield ds


def write_dem(path, box, tiles, budget):
    from contextlib import ExitStack
    voids = []
    missing = 0
    with ExitStack() as stack:
        datasets = [(t, stack.enter_context(rasterio.open(t.path))) for t in tiles]
        for tile, ds in datasets:
            check_dem(ds, tile.cell)
        with raster(path, box, 1, budget) as out:
            for rect in blocks(box):
                a = dem_block(rect, datasets)
                missing += int((a == ND).sum())
                if (a == ND).all():
                    voids.append(rect)
                budget.check(16 << 20)
                out.write(a, 1, window=window_in(rect, box))
    return dict(missing=missing, empty_blocks=voids)


def make_osm(data, folder, region, cfg, metadata, budget, proof):
    path = folder / FILES["osm"]
    src = data / OSM
    if proof:
        # Source.json in osm_precrop authenticates the request, not the compressed output.
        (folder / "precrop/source.json").unlink(missing_ok=True)
        cut = chunks.osm_precrop({"crs_epsg": 6347, "inputs": {"osm": {"path": str(OSM)}}},
                                 [{"name": "cut", "box_mm": region["bbox_mm"]}],
                                 data, folder / "precrop", cfg["osm_margin_m"], budget=budget)
        doc = chunks.load_osm_doc(cut["cut"])
        chunks.atomic_write(path, encode(doc), budget=budget)
        metadata = dict(metadata, parent_sha256=metadata["sha256"], note="CITY-2 proof window plus OSM margin",
                        elements_in_cut=len(doc["elements"]))
    else:
        with staged(path, budget, src.stat().st_size) as tmp:
            shutil.copyfile(src, tmp)
        check_file(path, metadata["sha256"])
    meta = dict(metadata, file=path.name, sha256=sha(path), bytes=path.stat().st_size,
                licence_id="ODbL-1.0", source_version="..".join(metadata["osm_base_min_max"]))
    chunks.atomic_write(side(path), encode(meta), budget=budget)
    return meta


def ring(water):
    # Same open ring as shore_surface.band_mask. Prepare once for all source tiles.
    g = shapely.difference(shapely.buffer(water, sm.BAND_MAX_M), water)
    shapely.prepare(g)
    return g


class Shore:
    def __init__(self, osm_path, box):
        self.box = box
        self.piers = ss.osm_piers(osm_path, box, 6347)
        self.bridges = ss.osm_bridges(osm_path, 6347, sm.BRIDGE_CLEAR_M)
        osm, _ = sources_no.load_osm(SimpleNamespace(path=osm_path, name="osm"), box, 6347)
        sea, _ = sources_no.sea_polygon(osm["coastline"], box)
        self.water = ss.water_geometry(sea, [r.geom for r in osm["water"]], None)
        self.band = ring(self.water)
        piers = shapely.union_all([g for _, g, _, _ in self.piers if g is not None])
        shapely.prepare(piers)
        self.buildings = shapely.union_all([b.geom for b in osm["building"] if piers.intersects(b.geom)])

    def mask(self, cell):
        # One extra row/column for points on a source boundary. A change in
        # water after pier acceptance can only affect a cell near that pier.
        x, y, r, t = cell
        xs = np.arange(x, r+1) + .5
        ys = np.arange(t, y-1, -1) - .5
        mask = np.zeros((len(ys), len(xs)), np.uint8)
        if self.band.intersects(shapely.box(x, y-1, r+1, t)):
            mask[:] = shapely.contains_xy(self.band, xs[None, :], ys[:, None])
        for _, g, _, _ in self.piers:
            if g is None:
                continue
            a, b, c, d = g.bounds
            pad = sm.BAND_MAX_M + 1
            mask[np.ix_((ys >= b-pad) & (ys <= d+pad), (xs >= a-pad) & (xs <= c+pad))] = 2
        return mask

    def document(self, region, records):
        x, y, r, t = self.box
        grid = x, t, 1, r-x, t-y
        col, row, z, cls = records.T
        # measure_pier uses x/y only to compute integer cell indices.
        pts = (x+col+.5, t-row-.5, z.astype(float)*.001, cls)
        wl = region["params"]["sea_level_mm"]
        piers = [sm.measure_pier(k, g, tg, rule, pts, grid, self.buildings, wl/1000, self.bridges)
                 for k, g, tg, rule in self.piers]
        pu = shapely.union_all([p[1] for p, rec in zip(self.piers, piers) if rec["accepted"]])
        water = ss.water_geometry(self.water, [], pu)
        band = ring(water)
        shapely.prepare(water)
        shapely.prepare(pu)
        # Only sparse ground samples are needed. The unobserved cells
        # remain absent from the document, as in shore_measure.measure_band.
        gx, gy, gz = (a[cls == 2] for a in pts[:3])
        keep = (shapely.contains_xy(band, gx, gy) & ~shapely.contains_xy(water, gx, gy)
                & ~shapely.contains_xy(pu, gx, gy))
        keys = (row[cls == 2]*grid[3] + col[cls == 2])[keep]
        gz = gz[keep]
        order = np.lexsort((gz, keys))
        ids, first, n = np.unique(keys[order], return_index=True, return_counts=True)
        zz = gz[order]
        mm = np.rint((zz[first+(n-1)//2] + zz[first+n//2])*500).astype(np.int64)
        cells = np.column_stack((ids % grid[3], ids // grid[3], mm, n)).tolist()
        return dict(schema="o3e.shore_obs", schema_version=1, producer=VERSION, region=region["name"],
                    grid=dict(x0_mm=x*1000, y1_mm=t*1000, res_mm=1000, cols=r-x, rows=t-y),
                    water_level_mm=wl, params=sm.params_record(), subset="all", piers=piers,
                    band={"band_max_mm": int(sm.BAND_MAX_M*1000), "cells": cells})


def accumulate(surface, candidates, mask, cell, box, x, y, z, cls):
    """Integer mm. Source boundaries are closed. Pixel ownership differs for PLACE-2 and PIER-1."""
    dx, dy = x-cell[0]*1000, cell[3]*1000-y
    if np.any((dx < 0) | (dx > 1000000) | (dy < 0) | (dy > 1000000)):
        raise ValueError("LAS point outside named cell")
    use = cls == 1
    np.maximum.at(surface, ((dy[use]+499)//500, dx[use]//500), z[use])
    if not mask.any():
        return
    kind = mask[dy//1000, dx//1000]
    col = dx//1000 + cell[0]-box[0]
    row = dy//1000 + box[3]-cell[3]
    use = (((kind > 0) & (cls == 2)) | ((kind == 2) & (cls == 1))) & (
        (col >= 0) & (col < box[2]-box[0]) & (row >= 0) & (row < box[3]-box[1]))
    candidates.append(np.column_stack((col[use], row[use], z[use], cls[use])).astype(np.int32))


def reduce_laz(tile, shore, pdal, folder, budget, lock):
    env = dict(PATH="/usr/bin:/bin", PROJ_NETWORK="OFF", OMP_NUM_THREADS="1", LC_ALL="C", HOME=str(folder), TMPDIR=str(folder))

    def invoke(*args):
        return subprocess.run([pdal, *args], env=env, check=True, capture_output=True,
                              timeout=1800, pass_fds=(lock.fileno(),)).stdout

    meta = json.loads(invoke("info", "--metadata", tile.path))["metadata"]
    stated = ce.crs_statements(meta["srs"]["compoundwkt"], tile.path.name)
    if stated != dict(h=6347, v=5703, geoid="GEOID18") or meta["count"] <= 0:
        raise ValueError(f"LAZ CRS or count mismatch {tile.path.name}")
    budget.check(128*meta["count"] + (32 << 20))
    las = folder / "decode.las"
    las.unlink(missing_ok=True)
    empty = np.iinfo(np.int32).min
    surface = np.full((2001, 2001), empty, np.int32)
    records = [np.empty((0, 4), np.int32)]
    mask = shore.mask(tile.cell)
    try:
        invoke("translate", tile.path, las, "--writers.las.forward=all")
        with laspy.open(las) as src:
            h = src.header
            if h.point_count != meta["count"] or (h.scales != .01).any() or h.offsets.any():
                raise ValueError(f"unexpected LAS grid or incomplete decode {tile.path.name}")
            count = 0
            for part in src.chunk_iterator(500000):
                count += len(part)
                xyz = [a.astype(np.int64)*10 for a in (part.X, part.Y, part.Z)]
                accumulate(surface, records, mask, tile.cell, shore.box, *xyz, np.asarray(part.classification))
            if count != meta["count"]:
                raise ValueError(f"truncated LAS {tile.path.name}")
    finally:
        las.unlink(missing_ok=True)
    values = np.where(surface == empty, np.nan, surface / 1000).astype(np.float32)
    return values, np.concatenate(records)


def cached(folder, tile, plan, budget, compute):
    path = folder / (tile.path.stem + ".zst")
    stamp = path.with_suffix(".done")
    identity = dict(plan=plan, tile=tile.path.name, sha256=tile.digest)
    if path.is_file() and stamp.is_file() and stamp.read_bytes() == encode(dict(identity, cache=sha(path))):
        with np.load(io.BytesIO(zstd.decompress(path.read_bytes())), allow_pickle=False) as data:
            return data["surface"], data["shore"]
    surface, points = compute()
    buf = io.BytesIO()
    np.savez(buf, surface=surface, shore=points)
    chunks.atomic_write(path, zstd.compress(buf.getvalue(), 3), budget=budget)
    chunks.atomic_write(stamp, encode(dict(identity, cache=sha(path))), budget=budget)
    return surface, points


def merge_surface(out, box, cell, values):
    # Output row zero of a source reduction starts just NORTH of its north edge.
    col, row = 2*(cell[0]-box[0]), 2*(box[3]-cell[3])-1
    x, y = max(0, col), max(0, row)
    w, h = min(col+2001, out.shape[1])-x, min(row+2001, out.shape[0])-y
    if w > 0 and h > 0:
        block = out[y:y+h, x:x+w]
        a = values[y-row:y-row+h, x-col:x-col+w]
        np.fmax(block, a, out=block)


def lidar(folder, tiles, box, region, plan, pdal, budget, lock):
    shore = Shore(folder / FILES["osm"], box)
    records = []
    for i, tile in enumerate(tiles):
        print(f"{i+1}/{len(tiles)} {tile.path.name}", flush=True)
        _, points = cached(folder, tile, plan, budget, lambda: reduce_laz(tile, shore, pdal, folder, budget, lock))
        records.append(points)

    # One write per output block, avoiding repeated recompression of a full BigTIFF.
    from functools import lru_cache

    @lru_cache(maxsize=6)
    def surface(tile):
        return cached(folder, tile, plan, budget, lambda: reduce_laz(tile, shore, pdal, folder, budget, lock))[0]

    with raster(folder / FILES["lidar_surface"], box, 2, budget) as out:
        for rect in blocks(box):
            win = window_in(rect, box, 2)
            a = np.full((win.height, win.width), np.nan, np.float32)
            for tile in tiles:
                x, y, r, t = intersect(rect, tile.cell)
                if x <= r and y <= t and x < rect[2] and y < rect[3]:
                    merge_surface(a, rect, tile.cell, surface(tile))
            budget.check(32 << 20)
            out.write(a, 1, window=win)
    surface.cache_clear()
    return shore.document(region, np.concatenate(records))


def declare(region, folder, root, data, groups, plan, budget):
    notes = {
        "dtm": "1 m DEM mosaic, nominal cores and valid halo fallback. File EPSG:26918. "
               "DEDUCED NAD83(2011) and GEOID18 from same-project lidar, NAVD88 metres per DEM XML.",
        "lidar_surface": "Maximum class 1 height per 0.5 m cell, NaN absent. LPC XML and header, Geoid18 per header.",
        "shore_obs": "PIER-1 class 1/2 deck and class 2 quay heights selected by OSM. LPC XML and header, Geoid18 per header."}
    for key, filename in FILES.items():
        spec = region["inputs"][key]
        path = folder / filename
        spec.update(path=str(path.relative_to(root)), sha256=sha(path))
        if key == "osm":
            continue
        tiles = groups["dem1m" if key == "dtm" else "lidar"]
        inputs = {}
        decl = dict(ce.wanted(region), basis=notes[key])
        if key == "dtm":
            decl.update(file_crs_epsg=26918)
        for tile in tiles:
            name = tile.path.stem
            inputs[name] = dict(path=str(tile.path.relative_to(data)), sha256=tile.digest, xml_sha256=tile.xml)
            region["source_declarations"][name] = dict(decl, product=name, sha256=tile.digest,
                basis="PUBLISHED survey and NAVD88 metres in paired XML. " +
                      ("DEDUCED 2011 realization and GEOID18 from LPC." if key == "dtm" else "GEOID18 per LAS header."))
        spec["declaration"] = dict(decl, sha256=spec["sha256"], derived_from={k: v["sha256"] for k, v in inputs.items()})
        meta = dict(derive.USGS, inputs=inputs, producer=VERSION, task="CITY-2", code_digest="sha256:"+sha(Path(__file__)),
                    plan_sha256=plan, file=filename, bytes=path.stat().st_size, sha256=spec["sha256"],
                    source_version=SURVEY, note=notes[key])
        if key == "shore_obs":
            meta["axes"] = {"osm": {k: region["inputs"]["osm"][k] for k in ("path", "sha256")}}
        chunks.atomic_write(side(path), encode(meta), budget=budget)


def verify(region, root):
    """Verify the builder's artifacts. Product registration is a separate compiler gate."""
    for name, spec in region["inputs"].items():
        p = root / spec["path"]
        meta = json.loads(side(p).read_bytes())
        check_file(p, spec["sha256"])
        if spec["sha256"] != meta["sha256"] or p.stat().st_size != meta["bytes"] or not meta["attribution"]:
            raise ValueError(f"stale sidecar {p.name}")
        sources.check_sidecar_licence(name, spec["source_id"], meta["licence_id"])
        if name != "osm":
            ce.verify_input(region, name, SimpleNamespace(path=p, digest=meta["sha256"], sidecar=meta))
    box = tuple(v//1000 for v in region["bbox_mm"])
    for name, scale in (("dtm", 1), ("lidar_surface", 2)):
        with rasterio.open(root / region["inputs"][name]["path"]) as ds:
            if (ds.dtypes != ("float32",) or ds.transform != from_origin(box[0], box[3], 1/scale, 1/scale)
                    or tuple(ds.bounds) != box or ds.nodata != (ND if scale == 1 else None)):
                raise ValueError(f"invalid output grid {name}")
    obs = ss.load_obs(SimpleNamespace(name="shore_obs", path=root / region["inputs"]["shore_obs"]["path"]))
    if obs["region"] != region["name"] or obs["grid"] != dict(x0_mm=box[0]*1000, y1_mm=box[3]*1000, res_mm=1000,
                                                              cols=box[2]-box[0], rows=box[3]-box[1]):
        raise ValueError("shore region or grid mismatch")


def identity(region, pdal, cfg):
    modules = (city, chunks, diskbudget, ce, ss, sm, sources, sources_no, derive)
    return dict(region=region, manifests=PINS, osm=OSM_SIDE, margin=cfg["osm_margin_m"],
                code={m.__name__: sha(Path(m.__file__)) for m in modules} | {"writer": sha(Path(__file__))},
                versions=[sys.version, sys.platform, np.__version__, laspy.__version__, rasterio.__version__,
                          rasterio.__gdal_version__, shapely.__version__, shapely.geos_version_string,
                          pyproj.__version__, pyproj.proj_version_str, sha(pdal)])


def bind(folder, identity_bytes, budget):
    path = folder / "plan.json"
    if path.exists():
        if path.read_bytes() != identity_bytes:
            raise ValueError("stale plan, use a fresh derived directory")
    elif any(p.name != "city.lock" and not re.fullmatch(r"\.plan\.json\.\d+\.tmp", p.name) for p in folder.iterdir()):
        raise ValueError("unrecognized output directory")
    else:
        chunks.atomic_write(path, identity_bytes, budget=budget)
    return hashlib.sha256(identity_bytes).hexdigest()


@contextmanager
def writer_lock(folder):
    """The decoder inherits this descriptor, including across parent death."""
    import fcntl
    with (folder / "city.lock").open("a+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield lock


def build(data, root, window):
    cfg = city.load_config()
    region = frame(cfg, window)
    box = tuple(v//1000 for v in region["bbox_mm"])
    pdal = data / "envs/pdal/.pixi/envs/default/bin/pdal"
    dest = root / cfg["region_json"]
    folder = dest.parent
    budget = diskbudget.DiskBudget(root, guard_bytes=256 << 20)
    budget.check(1 << 20)
    folder.mkdir(parents=True, exist_ok=True)
    with writer_lock(folder) as lock, rasterio.Env(GDAL_CACHEMAX=192 << 20, GDAL_NUM_THREADS="1"):
        plan = bind(folder, encode(identity(region, pdal, cfg)), budget)
        receipt = folder / "receipt.json"
        if dest.exists():
            record = json.loads(receipt.read_bytes())
            if record["plan"] != plan:
                raise ValueError("completed plan mismatch")
            check_file(dest, record["region"])
            for filename in FILES.values():
                check_file(side(folder / filename), record["sidecars"][filename])
            verify(json.loads(dest.read_bytes()), root)
            return record
        groups = {k: inventory(data, k, box) for k in PINS}
        check_file(side(data / OSM), OSM_SIDE)
        metadata = json.loads(side(data / OSM).read_bytes())
        check_file(data / OSM, metadata["sha256"])
        osm = make_osm(data, folder, region, cfg, metadata, budget, window != "city")
        dem = write_dem(folder / FILES["dtm"], box, groups["dem1m"], budget)
        obs = lidar(folder, groups["lidar"], box, region, plan, pdal, budget, lock)
        obs["inputs"] = dict(osm_sha256=osm["sha256"], laz_manifest_sha256=PINS["lidar"])
        chunks.atomic_write(folder / FILES["shore_obs"], encode(obs), budget=budget)
        declare(region, folder, root, data, groups, plan, budget)
        verify(region, root)
        payload = encode(region)
        record = dict(plan=plan, region=hashlib.sha256(payload).hexdigest(), dem=dem,
                      sources={k: len(v) for k, v in groups.items()},
                      products={k: spec["sha256"] for k, spec in region["inputs"].items()},
                      sidecars={fn: sha(side(folder / fn)) for fn in FILES.values()},
                      band=len(obs["band"]["cells"]), accepted=sum(p["accepted"] for p in obs["piers"]))
        chunks.atomic_write(receipt, encode(record), budget=budget)
        chunks.atomic_write(dest, payload, budget=budget)
        return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", required=True, type=Path)
    parser.add_argument("--window", required=True, choices=["city", *PROOFS])
    parser.add_argument("--proof-root", type=Path, help="separate writable data root for each proof")
    parser.add_argument("-j", type=int, choices=[1], required=True)
    args = parser.parse_args()
    if not sys.flags.isolated or (args.window == "city") != (args.proof_root is None):
        parser.error("use python -I and supply --proof-root only for the proof windows")
    start = time.monotonic()
    try:
        record = build(args.data_root.resolve(), (args.proof_root or args.data_root).resolve(), args.window)
    except (OSError, diskbudget.DiskFloor) as exc:
        if not diskbudget.disk_error(exc):
            raise
        sys.exit("disk floor, restore space and repeat the command: " + str(exc))
    print(json.dumps(dict(record, wall_s=round(time.monotonic()-start, 2),
                          self_peak_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                          decoder_peak_KiB=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)))


if __name__ == "__main__":
    main()
