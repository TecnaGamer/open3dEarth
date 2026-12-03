"""DATA-2 validation (run with python -I). Reads untrusted data only via json/rasterio/shapely."""
import json, glob, os, collections
import numpy as np, rasterio
from shapely.geometry import shape, box
R = "/home/tecnagamer/open3dearth-data/raw"
BB = (92300, 435400, 93300, 436400); bb = box(*BB)
with rasterio.open(f"{R}/ahn4-dtm/rotterdam_slice1/dtm_05m.tif") as r:
    a = r.read(1, masked=True); nd = r.nodata
    print("DTM crs", r.crs, "bounds", tuple(r.bounds), "shape", a.shape, "res", r.res, "nodata", nd, "dtype", r.dtypes[0])
    raw = r.read(1); bad = ~np.isfinite(raw) | (raw == nd) if nd is not None else ~np.isfinite(raw)
    v = raw[~bad]; print("nodata share", bad.mean(), "min/max/mean", v.min(), v.max(), v.mean())
    print("share < -1.0 (water-ish)", (v < -1).mean())
for f in sorted(glob.glob(f"{R}/bgt/rotterdam_slice1/*.geojson") + glob.glob(f"{R}/nwb/rotterdam_slice1/*.geojson") + glob.glob(f"{R}/bag/rotterdam_slice1/*.geojson")):
    d = json.load(open(f)); fe = d["features"]
    gt = collections.Counter(x["geometry"]["type"] if x.get("geometry") else None for x in fe)
    ext = [shape(x["geometry"]).bounds for x in fe if x.get("geometry")]
    e = (min(b[0] for b in ext), min(b[1] for b in ext), max(b[2] for b in ext), max(b[3] for b in ext)) if ext else None
    print(os.path.relpath(f, R), len(fe), dict(gt), "extent", e)
    ids = [x.get("id") for x in fe]; print("   unique ids", len(set(ids)), "of", len(ids), "| props sample", list(fe[0]["properties"].keys())[:14] if fe else "")
