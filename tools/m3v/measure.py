"""M3-V measurement (independent read; run with python -I): instance heights vs an independently built CHM.

Independence: does NOT import compiler/. Reads instances.arrow + manifest with pyarrow/json, converts anchors ECEF ->
source CRS with pyproj (EPSG:4978 -> 28992 / 25833; the operation pyproj picks is recorded), and builds the reference
CHM itself:
  rotterdam: PDAL writers.gdal (output_type max) of AHN4 class-1 points at 0.5 m on the region grid, max over tiles,
             minus the raw AHN4 DTM 0.5 m (cells with DTM void are skipped, no fill).
  bergen:    raw DOM 1 m minus raw DTM 1 m (rasterio).
Per tree: reference height = max reference CHM within r = 1.0 m of the converted anchor (tops are at the anchor unless
relocated; relocated trees are reported separately). Also canopy-cover agreement: crown discs (instance crown diameter)
vs reference CHM >= 3 m (IoU, precision, recall over cells with data).
usage: measure.py <region_slice1> <release dir> <out json>
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pyarrow as pa
import rasterio

DATA = Path("/home/tecnagamer/open3dearth-data")
PDAL = DATA / "envs/pdal/.pixi/envs/default/bin/pdal"
TILES = ["cache/tools1/dl-ahn4t-37HN1_08/37HN1_08.LAZ", "cache/pc1/dl-ahn4t-37HN1_03/37HN1_03.LAZ",
         "cache/pc1/dl-ahn4t-37HN1_09/37HN1_09.LAZ"]


def pdal_max(tile, bbox, res, out):
    x0, y0, x1, y1 = bbox
    pipe = {"pipeline": [{"type": "readers.las", "filename": str(DATA / tile)},
                         {"type": "filters.range", "limits": "Classification[1:1]"},
                         {"type": "filters.crop", "bounds": f"([{x0},{x1 - 1e-6}],[{y0},{y1 - 1e-6}])"},
                         {"type": "writers.gdal", "filename": str(out), "resolution": res, "output_type": "max",
                          "origin_x": x0, "origin_y": y0, "width": int(round((x1 - x0) / res)),
                          "height": int(round((y1 - y0) / res)), "nodata": -9999, "data_type": "float32",
                          "window_size": 0}]}
    pj = out.with_suffix(".json")
    pj.write_text(json.dumps(pipe))
    r = subprocess.run(["nice", "-n", "19", str(PDAL), "pipeline", str(pj)], capture_output=True, text=True,
                       env={"PATH": "/usr/bin:/bin", "PROJ_NETWORK": "OFF", "OMP_NUM_THREADS": "3", "LC_ALL": "C",
                            "HOME": "/home/tecnagamer/open3dearth-data/build/tmp/m3v"})
    if r.returncode:
        raise RuntimeError(r.stderr[-1500:])
    with rasterio.open(out) as d:
        a = d.read(1).astype(np.float64)
        t = d.transform
    assert abs(t.c - x0) < 1e-6 and abs(t.f - y1) < 1e-6, t
    a[a == -9999] = np.nan
    return a


def main(region, rel, out):
    rel = Path(rel)
    man = json.loads((rel / "manifest.json").read_bytes())
    tab = pa.ipc.open_file(pa.py_buffer((rel / "instances.arrow").read_bytes())).read_all()
    meta = {k.decode(): v.decode() for k, v in tab.schema.metadata.items()}
    origin = np.array(json.loads(meta["o3e.frame_record"])["origin_q"], np.int64)
    rows = tab.to_pylist()
    anc = np.array([r["anchor"] for r in rows], np.int64) + origin
    xyz_ecef = anc.astype(np.float64) * 2.0 ** -17
    import pyproj
    if region.startswith("rotterdam"):
        crs, bbox, res = "EPSG:28992", (92300, 435400, 93300, 436400), 0.5
    else:
        crs, bbox, res = "EPSG:25833", (-31670, 6733100, -30670, 6734100), 1.0
    tr = pyproj.Transformer.from_crs("EPSG:4978", crs, always_xy=True)
    X, Y, _ = tr.transform(xyz_ecef[:, 0], xyz_ecef[:, 1], xyz_ecef[:, 2])
    ny, nx = int((bbox[3] - bbox[1]) / res), int((bbox[2] - bbox[0]) / res)
    work = DATA / "build/tmp/m3v/measure"
    work.mkdir(parents=True, exist_ok=True)
    if region.startswith("rotterdam"):
        with rasterio.open(DATA / "raw/ahn4-dtm/rotterdam_slice1/dtm_05m.tif") as d:
            dtm = d.read(1).astype(np.float64)
        dtm[np.abs(dtm) > 1e5] = np.nan
        dsm = np.full((ny, nx), np.nan)
        for t in TILES:
            a = pdal_max(t, bbox, res, work / (Path(t).stem + "_max.tif"))
            dsm = np.fmax(dsm, a)
        chm = dsm - dtm
        chm[np.isnan(dsm) & ~np.isnan(dtm)] = 0.0          # data, no class-1 return: open ground
    else:
        with rasterio.open(DATA / "raw/hoydedata-dtm/bergen_slice1/dtm_1m.tif") as d:
            dtm = d.read(1).astype(np.float64)
        with rasterio.open(DATA / "raw/hoydedata-dom/bergen_slice1/dom_1m.tif") as d:
            dom = d.read(1).astype(np.float64)
        chm = dom - dtm
    col = np.floor((X - bbox[0]) / res).astype(int)
    row = np.floor((bbox[3] - Y) / res).astype(int)
    k = int(round(1.0 / res))
    res_by = {}
    for i, r in enumerate(rows):
        if r["class"] != "tree":
            key = r["class"]
        else:
            key = "tree"
        rr, cc = row[i], col[i]
        win = chm[max(rr - k, 0):rr + k + 1, max(cc - k, 0):cc + k + 1]
        ref = np.nanmax(win) if win.size and np.isfinite(win).any() else np.nan
        res_by.setdefault(key, []).append((r["height_mm"] / 1000.0, ref))
    stats = {}
    for key, v in res_by.items():
        a = np.array(v, float)
        ok = np.isfinite(a[:, 1])
        e = a[ok, 0] - a[ok, 1]
        if not len(e):
            continue
        stats[key] = {"n": int(len(a)), "n_ref": int(ok.sum()), "mean_err_m": round(float(e.mean()), 3),
                      "mae_m": round(float(np.abs(e).mean()), 3), "rmse_m": round(float(np.sqrt((e ** 2).mean())), 3),
                      "p95_abs_m": round(float(np.percentile(np.abs(e), 95)), 3),
                      "max_abs_m": round(float(np.abs(e).max()), 3)}
    # canopy cover agreement (trees only)
    datam = np.isfinite(chm)
    ref_c = datam & (np.nan_to_num(chm) >= 3.0)
    disc = np.zeros((ny, nx), bool)
    yy, xx = np.mgrid[0:ny, 0:nx]
    for i, r in enumerate(rows):
        if r["class"] != "tree":
            continue
        rad = r["crown_diameter_mm"] / 2000.0 / res
        r0, r1 = int(max(row[i] - rad - 1, 0)), int(min(row[i] + rad + 2, ny))
        c0, c1 = int(max(col[i] - rad - 1, 0)), int(min(col[i] + rad + 2, nx))
        sub = (yy[r0:r1, c0:c1] - row[i]) ** 2 + (xx[r0:r1, c0:c1] - col[i]) ** 2 <= rad * rad
        disc[r0:r1, c0:c1] |= sub
    inter = int((disc & ref_c).sum())
    cover = {"ref_canopy_cells_ge3m": int(ref_c.sum()), "instance_crown_cells": int((disc & datam).sum()),
             "iou": round(inter / max(int(((disc & datam) | ref_c).sum()), 1), 3),
             "precision": round(inter / max(int((disc & datam).sum()), 1), 3),
             "recall": round(inter / max(int(ref_c.sum()), 1), 3),
             "note": "reference CHM >= 3 m includes non-tree objects (bergen: buildings; rotterdam: class-1 objects)"}
    rep = man["scene"]["report"].get("instances", {})
    doc = {"region": region, "release": rel.name, "transform": tr.description, "height_error": stats,
           "canopy_cover": cover, "counts": {"detected": rep.get("detected"), "emitted": rep.get("emitted"),
                                             "dropped": rep.get("dropped"), "relocated": rep.get("relocated")},
           "products_bytes": {n: p["size"] for n, p in man["products"].items()}}
    Path(out).write_text(json.dumps(doc, indent=1, sort_keys=True))
    print(json.dumps(doc["height_error"]), json.dumps(cover))


if __name__ == "__main__":
    main(*sys.argv[1:4])
