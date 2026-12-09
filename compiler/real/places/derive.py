"""PLACE-2 offline derivation for a `generic` region (DESIGN_PLACE2.md section 3.4). The compiler never runs PDAL; it
reads what this tool writes as declared inputs (sha256 sidecars; the lidar surface and vegetation documents are also
pinned in the region JSON).

Outputs in --out (one directory per run, must be empty or absent):
  dem_crop.tif          DEM cropped to the region box (values copied, CRS label kept, origin = box north-west corner)
  lidar_surface.tif     0.5 m max z of class-1 (unclassified) returns, NaN where none; CRS of the point cloud
  vegetation.json       o3e.vegetation_obs v2: canopy.detect on (1 m max of the surface) - DEM, flat crowns rejected
  stats.json            class counts, water-class (9) heights, DEM minus ground-class (2) points, OSM alignment scan
Before anything is written, both raw files must pass compiler/real/crs_evidence.py against the region's
source_declarations (CRS, vertical datum, geoid, survey identity, bound to each file's sha256).
Each payload gets <name>.provenance.json (licence, attribution, sha256, inputs, code digest).

Usage (run from the repository root, untrusted inputs, python -I):
  <venv python> -I -B -m compiler.real.places.derive --region <region.json> --dem <dem.tif> --laz <tile.laz>
      --osm <overpass.json> --out <data>/derived/<region>/place2 [--workdir <tmp>]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from dataclasses import asdict
from pathlib import Path

import numpy as np

from ... import canon

DERIVE_VERSION = "place2-derive@1"
SURFACE_RES_MM = 500
SURFACE_CLASSES = (1,)            # ASPRS 1 = unclassified (buildings, vegetation, cars, poles: no building class)
ALL_CLASSES = tuple(range(0, 32))
USGS = {"licence_id": "LicenseRef-USGS-3DEP-Terms",
        "attribution": "U.S. Geological Survey, 3D Elevation Program (3DEP); modified by open3dearth (see note)"}


def _sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _code_digest() -> str:
    return canon.digest_bytes(Path(__file__).read_bytes())


def _write(out: Path, name: str, payload: bytes | None, side: dict):
    p = out / name
    if payload is not None:
        p.write_bytes(payload)
    side = dict(side, file=name, sha256=_sha(p), bytes=p.stat().st_size, producer=DERIVE_VERSION, task="PLACE-2",
                code_digest=_code_digest())
    (out / (name + ".provenance.json")).write_bytes(json.dumps(side, sort_keys=True, indent=1).encode())
    return side["sha256"]


def _write_tif(path: Path, a: np.ndarray, x0: float, y1: float, res: float, epsg: int, nodata):
    import rasterio
    from rasterio.transform import from_origin
    prof = {"driver": "GTiff", "height": a.shape[0], "width": a.shape[1], "count": 1, "dtype": "float32",
            "crs": f"EPSG:{epsg}", "transform": from_origin(x0, y1, res, res), "nodata": nodata,
            "compress": "deflate", "tiled": False}
    with rasterio.open(path, "w", **prof) as ds:
        ds.write(a.astype(np.float32), 1)


def crop_dem(src: Path, bbox, out: Path):
    """Exact window copy; refuses a box more than 1 mm off the DEM grid. The written origin is the box corner, so a
    sub-millimetre source origin offset (USGS tiles carry ~1e-5 m float noise) is rounded away and reported."""
    import rasterio
    from rasterio.windows import Window
    with rasterio.open(src) as ds:
        t = ds.transform
        c0 = (bbox[0] - t.c) / t.a
        r0 = (t.f - bbox[3]) / -t.e
        w = (bbox[2] - bbox[0]) / t.a
        h = (bbox[3] - bbox[1]) / -t.e
        if any(abs(v - round(v)) > 1e-3 for v in (c0, r0, w, h)):
            raise ValueError("box not aligned to the DEM grid (more than 1 mm)")
        shift_mm = [round((c0 - round(c0)) * t.a * 1000, 4), round((r0 - round(r0)) * -t.e * 1000, 4)]
        a = ds.read(1, window=Window(int(round(c0)), int(round(r0)), int(round(w)), int(round(h))))
        epsg, nd, res = ds.crs.to_epsg(), ds.nodata, t.a
    _write_tif(out, a, bbox[0], bbox[3], res, epsg, nd)
    valid = a != np.float32(nd)
    return a.astype(np.float64), valid, epsg, res, shift_mm


def read_points(laz: Path, bbox, workdir: Path):
    from .. import pointcloud as PC
    out = workdir / (laz.stem + ".box.las")
    b_mm = [int(round(v * 1000)) for v in bbox]
    pipe = PC.extract_pipeline(laz, out, list(bbox), ALL_CLASSES, offset_mm=(b_mm[0], b_mm[1]))
    PC.run_pdal(pipe, workdir)
    pts = PC.read_las_mm(out, core=b_mm)          # half-open box
    out.unlink()
    return pts, PC.pdal_version()


def surface_raster(pts, bbox):
    r = SURFACE_RES_MM
    x0, y1 = int(round(bbox[0] * 1000)), int(round(bbox[3] * 1000))
    nx, ny = int(round((bbox[2] - bbox[0]) * 1000)) // r, int(round((bbox[3] - bbox[1]) * 1000)) // r
    m = np.isin(pts.cls, SURFACE_CLASSES)
    col = (pts.x[m] - x0) // r
    row = (y1 - 1 - pts.y[m]) // r
    z = np.full(nx * ny, np.iinfo(np.int64).min, np.int64)
    np.maximum.at(z, row * nx + col, pts.z[m])
    z = z.reshape(ny, nx)
    return np.where(z == np.iinfo(np.int64).min, np.nan, z / 1000.0), int(m.sum())


def dem_vs_ground(pts, dem, valid, bbox, res):
    g = pts.cls == 2
    c = ((pts.x[g] / 1000.0 - bbox[0]) // res).astype(np.int64)
    r = ((bbox[3] - pts.y[g] / 1000.0) // res).astype(np.int64)
    ok = (c >= 0) & (r >= 0) & (c < dem.shape[1]) & (r < dem.shape[0])
    ok[ok] &= valid[r[ok], c[ok]]
    d = dem[r[ok], c[ok]] - pts.z[g][ok] / 1000.0
    q = np.percentile(d, [5, 50, 95]) if len(d) else [np.nan] * 3
    return {"points": int(len(d)), "dem_minus_ground_p05_mm": int(round(q[0] * 1000)),
            "dem_minus_ground_median_mm": int(round(q[1] * 1000)), "dem_minus_ground_p95_mm": int(round(q[2] * 1000)),
            "note": "DEM cell value minus class-2 point z, nearest cell (vertical agreement; horizontal alignment is "
                    "checked by the OSM scan, not here)"}


def osm_alignment(osm_path: Path, epsg: int, bbox, surf, dem, dem_res):
    """Share of OSM building interior cells (footprint shrunk 1 m) that are elevated (surface - DEM >= 2.5 m), for
    shifts of the OSM footprints of -3..3 m in 0.25 m steps. The peak shows the offset of OSM against the lidar."""
    import shapely
    from ..sources_no import LonLatToRegion, _ring_poly
    doc = json.loads(osm_path.read_bytes())
    conv = LonLatToRegion(epsg)
    box = shapely.box(*bbox)
    polys = []
    for e in doc["elements"]:
        if e["type"] == "way" and "building" in (e.get("tags") or {}) and len(e.get("geometry") or []) >= 4:
            g = _ring_poly(conv(e["geometry"]))
            if g is not None and shapely.within(g, box):
                g = shapely.buffer(g, -1.0)
                if not g.is_empty:
                    polys.append(g)
    res = SURFACE_RES_MM / 1000.0
    xs = bbox[0] + (np.arange(surf.shape[1]) + 0.5) * res
    ys = bbox[3] - (np.arange(surf.shape[0]) + 0.5) * res
    X, Y = np.meshgrid(xs, ys)
    dr = np.minimum(((bbox[3] - Y) // dem_res).astype(np.int64), dem.shape[0] - 1)
    dc = np.minimum(((X - bbox[0]) // dem_res).astype(np.int64), dem.shape[1] - 1)
    elev = np.isfinite(surf) & (surf - dem[dr, dc] >= 2.5)
    union = shapely.union_all(polys)
    shapely.prepare(union)
    steps = np.arange(-12, 13) * 0.25
    best, grid = None, []
    for dx in steps:
        row = []
        for dy in steps:
            m = shapely.contains_xy(union, X.ravel() - dx, Y.ravel() - dy)
            s = float(elev.ravel()[m].mean()) if m.any() else 0.0
            row.append(round(s, 4))
            if best is None or s > best[0]:
                best = (s, float(dx), float(dy))
        grid.append(row)
    i0 = 12
    return {"footprints": len(polys), "score_at_zero": grid[i0][i0], "best_score": round(best[0], 4),
            "best_shift_m": [best[1], best[2]],
            "meaning": "OSM footprints shifted by best_shift_m (east, north) after the recorded WGS 84 -> region "
                       "operation match lidar-elevated cells best; score = elevated share of shrunk footprints"}


def verify_sources(region, dem_p: Path, laz_p: Path, ins: dict):
    """CRS, vertical datum and survey identity of both raw inputs (crs_evidence), from their own metadata or the
    region's source_declarations for exactly these bytes."""
    import laspy
    import rasterio
    from .. import crs_evidence as CE
    want = CE.wanted(region)
    with rasterio.open(dem_p) as ds:
        dem_wkt = ds.crs.to_wkt() if ds.crs else None
    with laspy.open(str(laz_p)) as f:
        h = f.header
        wkts = [v.string for v in list(h.vlrs) + list(h.evlrs or []) if type(v).__name__ == "WktCoordinateSystemVlr"]
        if len(wkts) > 1:
            raise CE.AdapterError(f"{laz_p.name}: several CRS records")
        parsed = None if wkts else h.parse_crs()                  # GeoTIFF keys (LAS < 1.4)
    laz_wkt = wkts[0] if wkts else parsed.to_wkt() if parsed else None
    for role, p, wkt in (("dem", dem_p, dem_wkt), ("laz", laz_p, laz_wkt)):
        CE.establish(f"{role} {p.name}", ins[role]["sha256"], CE.crs_statements(wkt, p.name),
                     region.get("source_declarations", {}).get(role), want)


def vegetation_doc(region, surf, dem, dem_valid, bbox):
    from ..assets import canopy
    r = 1000
    f = r // SURFACE_RES_MM
    ny, nx = surf.shape[0] // f, surf.shape[1] // f
    s = np.where(np.isfinite(surf), surf, -np.inf)[:ny * f, :nx * f].reshape(ny, f, nx, f).max(axis=(1, 3))
    has = np.isfinite(s)
    valid = dem_valid[:ny, :nx]
    chm = np.where(has & valid, np.round((s - dem[:ny, :nx]) * 1000), 0).astype(np.int64)
    grid = canopy.Grid(int(round(bbox[0] * 1000)), int(round(bbox[3] * 1000)), r, nx, ny)
    P = canopy.DetectParams()
    det = canopy.detect(chm, valid, grid, P, poles=False, flat_filter=True)
    cg = canopy.chm_grid(chm, valid, grid)
    doc = {"schema": "o3e.vegetation_obs", "schema_version": 2, "producer": canopy.CANOPY_VERSION + "+" + DERIVE_VERSION,
           "region": region["name"],
           "source": "lidar class-1 max z (1 m, from the 0.5 m surface raster) minus DEM 1 m (no building class; "
                     f"{region['source_declarations']['laz']['acquisition']})",
           "grid": asdict(grid), "params": asdict(P), "nodata": {"invalid_cells": int((~valid).sum())},
           "stats": det["stats"],
           "height_datum": "CHM = surface - DTM (relative, mm); absolute z is taken from the scene ground at compile",
           "trees": det["trees"], "chm_grid": cg}
    return canon.canonical_bytes(doc), det["stats"]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--region", required=True)
    ap.add_argument("--dem", required=True)
    ap.add_argument("--laz", required=True)
    ap.add_argument("--osm", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--workdir", default=None)
    a = ap.parse_args(argv)
    region = json.loads(Path(a.region).read_bytes())
    bbox = tuple(v / 1000.0 for v in region["bbox_mm"])
    dem_p, laz_p, osm_p = Path(a.dem), Path(a.laz), Path(a.osm)
    ins = {"dem": {"path": str(dem_p), "sha256": _sha(dem_p)}, "laz": {"path": str(laz_p), "sha256": _sha(laz_p)}}
    decl = region.get("source_declarations", {})
    verify_sources(region, dem_p, laz_p, ins)                  # refuses before anything is written
    out = Path(a.out)
    if out.exists() and any(out.iterdir()):
        sys.exit(f"{out} is not empty")
    out.mkdir(parents=True, exist_ok=True)
    work = Path(a.workdir) if a.workdir else out.parent / (out.name + ".work")

    dem, dvalid, dem_epsg, dres, shift_mm = crop_dem(dem_p, bbox, out / "dem_crop.tif")
    shas = {"dem_crop.tif": _write(out, "dem_crop.tif", None, dict(
        USGS, inputs={"dem": ins["dem"]}, source_version=decl["dem"]["product"],
        note=f"modification: window crop to the region box; values and CRS label unchanged; source origin float "
             f"noise rounded to the integer-metre grid (column/row offset {shift_mm} mm)"))}
    pts, pdal_v = read_points(laz_p, bbox, work)
    surf, n1 = surface_raster(pts, bbox)
    _write_tif(out / "lidar_surface.tif", surf, bbox[0], bbox[3], SURFACE_RES_MM / 1000.0, region["crs_epsg"], None)
    shas["lidar_surface.tif"] = _write(out, "lidar_surface.tif", None, dict(
        USGS, inputs={"laz": ins["laz"]}, pdal=pdal_v, source_version=decl["laz"]["product"],
        note=f"modification: max z of ASPRS classes {list(SURFACE_CLASSES)} per {SURFACE_RES_MM} mm cell; NaN = no "
             f"return; heights EPSG:{region['vertical_epsg']} as in the source (see input declarations)"))
    payload, vstats = vegetation_doc(region, surf, dem, dvalid, bbox)
    shas["vegetation.json"] = _write(out, "vegetation.json", payload, dict(
        USGS, inputs={"laz": ins["laz"], "dem": ins["dem"]},
        note="derived observation document (tree candidates) for compile input kind veg_obs"))

    cls, cnt = np.unique(pts.cls, return_counts=True)
    w = pts.z[pts.cls == 9] / 1000.0
    stats = {"schema": "o3e.place2_stats", "producer": DERIVE_VERSION, "region": region["name"],
             "points_in_box": int(len(pts.x)), "class_counts": {str(int(c)): int(n) for c, n in zip(cls, cnt)},
             "surface_points_class1": n1, "surface_nodata_share_permille":
                 int(round(1000.0 * np.isnan(surf).sum() / surf.size)),
             "water_class9": {"points": int(len(w)), **({"median_mm": int(round(np.median(w) * 1000)),
                                                          "p05_mm": int(round(np.percentile(w, 5) * 1000)),
                                                          "p95_mm": int(round(np.percentile(w, 95) * 1000))}
                                                        if len(w) else {})},
             "dem": {"epsg": dem_epsg, "nodata_cells": int((~dvalid).sum()),
                     "min_mm": int(round(dem[dvalid].min() * 1000)), "max_mm": int(round(dem[dvalid].max() * 1000))},
             "dem_vs_lidar_ground": dem_vs_ground(pts, dem, dvalid, bbox, dres),
             "osm_alignment": osm_alignment(osm_p, region["crs_epsg"], bbox, surf, dem, dres),
             "vegetation": vstats, "sha256": shas}
    (out / "stats.json").write_bytes(json.dumps(stats, sort_keys=True, indent=1).encode())
    print(json.dumps(stats, sort_keys=True))


if __name__ == "__main__":
    main()
