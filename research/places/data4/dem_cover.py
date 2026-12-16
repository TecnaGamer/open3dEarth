"""DATA-4: measure how much of the city polygon has valid (non-NoData) 1 m DEM pixels in the downloaded tiles, and record
CRS / pixel size / nodata / dtype per tile. Reads the GeoTIFFs as data only (rasterio), windowed, at 4 m decimation
(every 4th pixel) to keep memory and CPU low. Run: python -I dem_cover.py <coverage.json> <dem_dir> <out.json>"""
import json
import sys
from pathlib import Path

import numpy as np
import rasterio
from rasterio.features import geometry_mask
from shapely import wkt
from shapely.geometry import box, mapping

STEP = 4


def main(covp, ddir, outp):
    cov = json.loads(Path(covp).read_text())
    city = wkt.loads(cov["city_wkt_6347"])
    res = {"step_m": STEP, "tiles": {}}
    valid_m2 = 0.0
    for p in sorted(Path(ddir).glob("*.tif")):
        with rasterio.open(p) as ds:
            info = {"crs": str(ds.crs), "res": ds.res, "size": [ds.width, ds.height], "nodata": ds.nodata,
                    "dtype": ds.dtypes[0], "bounds": list(ds.bounds)}
            part = city.intersection(box(*ds.bounds))
            if part.is_empty:
                info["city_m2_in_tile"] = 0
                res["tiles"][p.name] = info
                continue
            out_shape = (ds.height // STEP, ds.width // STEP)
            a = ds.read(1, out_shape=out_shape, resampling=rasterio.enums.Resampling.nearest)
            t = ds.transform * ds.transform.scale(ds.width / out_shape[1], ds.height / out_shape[0])
            inside = ~geometry_mask([mapping(part)], out_shape, t)
            ok = inside & (a != ds.nodata) & np.isfinite(a) if ds.nodata is not None else inside & np.isfinite(a)
            px = abs(t.a * t.e)
            info.update({"city_m2_in_tile": part.area, "city_px": int(inside.sum()), "valid_px": int(ok.sum()),
                         "valid_m2": float(ok.sum() * px)})
            res["tiles"][p.name] = info
            print(p.name, info, flush=True)
    # tiles overlap by a few metres at the edges; count city cover by the union of valid areas only approximately:
    res["city_m2"] = city.area
    res["sum_valid_m2_approx"] = sum(v.get("valid_m2", 0) for v in res["tiles"].values())
    print("city", city.area, "valid (sum over tiles, edge overlaps double-counted)", res["sum_valid_m2_approx"])
    Path(outp).write_text(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main(*sys.argv[1:4])
