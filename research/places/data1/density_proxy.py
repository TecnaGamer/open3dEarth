"""DATA-1: calibrated building-density proxies from the Open Baltimore footprint layer (OSM city extract not obtained).
The `plan` reference (3,150 buildings per km2) counts generator (OSM) buildings in Fells; the city layer merges row houses
into block footprints, so raw counts read about 7x low in the old city. Two proxies, both written as `plan` density files:
  area_eq:  cell value = footprint area (m2, by centroid cell) x N_osm_fells / A_footprints_fells  (ESTIMATE)
  count_x:  cell value = footprint count x N_osm_fells / N_footprints_fells                       (ESTIMATE, upper bound
            outside row-house areas where one footprint is already one building)
N_osm_fells is re-counted from the held Fells OSM file (centroid inside the Fells region box).
Run: python -I density_proxy.py <download_root> <fells_overpass.json> <out_dir>"""
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, "/home/tecnagamer/Documents/open3dearth")
sys.path.insert(0, "/home/tecnagamer/Documents/open3dearth/research/places/data1")

import numpy as np  # noqa: E402
import shapely  # noqa: E402

import analyze_stage1 as AS  # noqa: E402
from compiler.web import chunks as C  # noqa: E402
from compiler.web import city as CT  # noqa: E402


def main(root, fells_osm, out):
    out = Path(out)
    cfg = CT.load_config()
    A, b = C.utm_affine(CT.frame_region(cfg), tol=0.5)
    _, feats, _ = AS.esri_pages(Path(root) / "buildings")
    gg = [g for g in (AS.esri_geom(f.get("geometry"), None) for f in feats) if g is not None]
    utm_g = [shapely.transform(g, lambda p: np.column_stack(AS.TO_UTM.transform(p[:, 0], p[:, 1]))) for g in gg]
    area = np.array([g.area for g in utm_g])
    cen_utm = np.array([[g.centroid.x, g.centroid.y] for g in utm_g])
    loc = cen_utm @ A.T + b
    fb = AS.in_box(cen_utm, AS.FELLS_BOX_MM)
    n_fp_f, a_fp_f = int(fb.sum()), float(area[fb].sum())
    doc = json.loads(Path(fells_osm).read_bytes())
    pts = []
    for e in doc["elements"]:
        if e["type"] == "way" and "building" in (e.get("tags") or {}) and e.get("geometry"):
            p = np.array([[q["lon"], q["lat"]] for q in e["geometry"]])
            if len(p) >= 4:
                pts.append(shapely.Polygon(p).centroid.coords[0])
    pts = np.array(pts)
    x, y = AS.TO_UTM.transform(pts[:, 0], pts[:, 1])
    n_osm_f = int(AS.in_box(np.column_stack([x, y]), AS.FELLS_BOX_MM).sum())
    k_area = n_osm_f / a_fp_f
    k_count = n_osm_f / n_fp_f
    cx = np.floor(loc[:, 0] / AS.CELL).astype(int)
    cy = np.floor(loc[:, 1] / AS.CELL).astype(int)
    res = {"fells_osm_buildings": n_osm_f, "fells_footprints": n_fp_f, "fells_footprint_area_m2": round(a_fp_f, 0),
           "k_area_per_m2": k_area, "k_count": k_count, "files": {}}
    for name, w in (("area_eq", area * k_area), ("count_x", np.full(len(area), k_count))):
        acc = Counter()
        for i, j, v in zip(cx.tolist(), cy.tolist(), w.tolist()):
            acc[(i, j)] += v
        f = {"cell_m": int(AS.CELL), "counts": [[[i, j], round(v, 2)] for (i, j), v in sorted(acc.items())],
             "note": f"DATA-1 ESTIMATE proxy {name}: OSM-equivalent buildings from Open Baltimore footprints"}
        p = out / f"density_city_{name}.json"
        p.write_text(json.dumps(f))
        res["files"][name] = {"path": str(p), "equivalent_buildings_total": round(float(w.sum()), 0)}
    (out / "density_proxy.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:])
