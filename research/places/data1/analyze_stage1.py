"""DATA-1: validate the stage 1 downloads and compute the per-superblock building density for `plan`.
Run with python -I (downloads are untrusted data, parsed as JSON only):
  python -I analyze_stage1.py <download_root> <out_dir> [osm_json]
Writes <out_dir>/validation.json, density_osm.json (if osm given), density_city_footprints.json, superblocks.json.
Density file format (compiler/web/city/__init__.py plan): {"cell_m": 128, "counts": [[[cx, cy], n], ...]} with cells of the
region-local frame of the city config (cx = floor(x_local / 128)); a building counts in the cell of its centroid."""
import json
import sys
from collections import Counter
from pathlib import Path

REPO = Path("/home/tecnagamer/Documents/open3dearth")
sys.path.insert(0, str(REPO))

import numpy as np  # noqa: E402
import shapely  # noqa: E402
from pyproj import Transformer  # noqa: E402

from compiler.web import chunks as C  # noqa: E402
from compiler.web import city as CT  # noqa: E402

CELL = 128.0
FELLS_BOX_MM = [362330000, 4349100000, 362830000, 4349850000]       # fellspoint_place3_cv9r region (0.375 km2)
TO_UTM = Transformer.from_crs(4326, 6347, always_xy=True)


def esri_pages(d):
    feats, wk, notes = [], Counter(), []
    man = json.loads((d / "MANIFEST.json").read_text())
    for name in sorted(man["files"]):
        if not name.startswith("page_"):
            continue
        p = json.loads((d / name).read_bytes())
        sr = p.get("spatialReference", {})
        wk[sr.get("latestWkid", sr.get("wkid"))] += 1
        feats.extend(p["features"])
    return man, feats, wk


def esri_geom(g, gtype):
    if not g:
        return None
    if "rings" in g:
        polys = []
        for r in g["rings"]:                                         # outer rings clockwise; holes ccw (Esri)
            if len(r) >= 4:
                polys.append(shapely.Polygon(np.asarray(r)[:, :2]))
        if not polys:
            return None
        return shapely.union_all([p.buffer(0) if not p.is_valid else p for p in polys]) if len(polys) > 1 else polys[0]
    if "paths" in g:
        return shapely.multilinestrings([np.asarray(p)[:, :2] for p in g["paths"] if len(p) >= 2])
    if "x" in g:
        return shapely.Point(g["x"], g["y"])
    return None


def frame_wgs84(cfg):
    b = np.asarray(cfg["frame_box_mm"], float) / 1000
    t = Transformer.from_crs(6347, 4326, always_xy=True)
    xs = np.r_[np.linspace(b[0], b[2], 50), np.full(50, b[2]), np.linspace(b[0], b[2], 50), np.full(50, b[0])]
    ys = np.r_[np.full(50, b[1]), np.linspace(b[1], b[3], 50), np.full(50, b[3]), np.linspace(b[1], b[3], 50)]
    lo, la = t.transform(xs, ys)
    return [float(lo.min()), float(la.min()), float(lo.max()), float(la.max())]


def to_local(lonlat, A, b):
    x, y = TO_UTM.transform(lonlat[:, 0], lonlat[:, 1])
    return np.column_stack([x, y]) @ A.T + b, np.column_stack([x, y])


def counts_file(loc):
    c = Counter(zip(np.floor(loc[:, 0] / CELL).astype(int).tolist(), np.floor(loc[:, 1] / CELL).astype(int).tolist()))
    return {"cell_m": int(CELL), "counts": [[[int(k[0]), int(k[1])], int(v)] for k, v in sorted(c.items())]}


def in_box(utm, box_mm):
    b = np.asarray(box_mm, float) / 1000
    return (utm[:, 0] >= b[0]) & (utm[:, 0] < b[2]) & (utm[:, 1] >= b[1]) & (utm[:, 1] < b[3])


def main(root, out, osm_path=None):
    root, out = Path(root), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    cfg = CT.load_config()
    region = CT.frame_region(cfg)
    A, b = C.utm_affine(region, tol=0.5)
    fw = frame_wgs84(cfg)
    val = {"frame_box_mm": cfg["frame_box_mm"], "frame_wgs84_w_s_e_n": [round(v, 5) for v in fw], "sources": {}}
    centroids = {}
    for src in ("buildings", "edge_of_pavement", "street_centerline", "water"):
        d = root / src
        man, feats, wk = esri_pages(d)
        geoms = [esri_geom(f.get("geometry"), None) for f in feats]
        nullg = sum(g is None for g in geoms)
        gg = [g for g in geoms if g is not None]
        bb = shapely.total_bounds(np.array(gg, dtype=object)).tolist()
        oids = [f["attributes"].get(man.get("oid_field", "")) for f in feats]
        lay = json.loads((d / "layer.json").read_bytes())
        oidf = next(f["name"] for f in lay["fields"] if f["type"] == "esriFieldTypeOID")
        uniq = len({f["attributes"][oidf] for f in feats})
        fields = [f["name"] for f in lay["fields"]]
        nonnull = {k: sum(1 for f in feats if f["attributes"].get(k) not in (None, "", " ")) for k in fields}
        covers = bb[0] <= fw[0] and bb[1] <= fw[1] and bb[2] >= fw[2] and bb[3] >= fw[3]
        rec = {"features": len(feats), "expected": man.get("expected_features"), "unique_oid": uniq, "null_geometry": nullg,
               "invalid_geometry": int(sum(not g.is_valid for g in gg)),
               "page_wkids": dict(wk), "layer_geometry_type": lay.get("geometryType"),
               "bbox_wgs84": [round(v, 5) for v in bb], "bbox_covers_frame": covers,
               "frame_side_gaps_deg_w_s_e_n": [round(bb[0] - fw[0], 4), round(bb[1] - fw[1], 4), round(fw[2] - bb[2], 4),
                                               round(fw[3] - bb[3], 4)],
               "data_bytes": man.get("data_bytes"), "fields_nonnull": nonnull}
        for k in ("SUBTYPE", "TYPE", "subtype", "SYMBOL"):
            if k in fields:
                rec[f"values_{k}"] = dict(Counter(str(f["attributes"].get(k)) for f in feats).most_common(15))
        if "SRCDATE" in fields:
            ds = [f["attributes"]["SRCDATE"] for f in feats if f["attributes"].get("SRCDATE") is not None]
            if ds:
                import datetime as dt
                rec["SRCDATE_range"] = [dt.datetime.fromtimestamp(min(ds) / 1000, dt.timezone.utc).date().isoformat(),
                                        dt.datetime.fromtimestamp(max(ds) / 1000, dt.timezone.utc).date().isoformat()]
                rec["SRCDATE_years"] = dict(Counter(dt.datetime.fromtimestamp(x / 1000, dt.timezone.utc).year for x in ds).most_common(10))
        if src == "buildings":
            cen = np.array([[g.centroid.x, g.centroid.y] for g in gg])
            loc, utm = to_local(cen, A, b)
            centroids["city_footprints"] = (loc, utm)
            area = np.array([shapely.area(shapely.transform(g, lambda p: np.column_stack(TO_UTM.transform(p[:, 0], p[:, 1]))))
                             for g in gg])
            rec["footprint_area_m2_quantiles_5_25_50_75_95"] = [round(float(q), 1) for q in np.quantile(area, [.05, .25, .5, .75, .95])]
            rec["footprint_area_total_km2"] = round(float(area.sum()) / 1e6, 2)
            rec["multipart"] = int(sum(g.geom_type == "MultiPolygon" for g in gg))
        val["sources"][src] = rec
        print(src, {k: v for k, v in rec.items() if k != "fields_nonnull"}, flush=True)
    if osm_path:
        doc = json.loads(Path(osm_path).read_bytes())
        el = doc["elements"]
        types = Counter(e["type"] for e in el)
        bl, tagc = [], Counter()
        unclosed = 0
        for e in el:
            t = e.get("tags") or {}
            if "building" not in t:
                continue
            for k in ("height", "building:levels", "start_date", "roof:levels", "min_height", "building:min_level",
                      "roof:shape", "roof:height", "building:material", "roof:colour", "building:colour"):
                if k in t:
                    tagc[k] += 1
            if e["type"] == "way" and e.get("geometry"):
                p = np.array([[q["lon"], q["lat"]] for q in e["geometry"]])
                if len(p) < 4 or not np.allclose(p[0], p[-1]):
                    unclosed += 1
                    continue
                g = shapely.Polygon(p)
                bl.append([g.centroid.x, g.centroid.y] if g.is_valid and g.area > 0 else p[:-1].mean(axis=0).tolist())
            elif e["type"] == "relation":
                pts = [[q["lon"], q["lat"]] for m in e.get("members") or [] if m.get("role") == "outer"
                       for q in (m.get("geometry") or [])]
                if pts:
                    bl.append(np.mean(np.array(pts), axis=0).tolist())
            elif e["type"] == "node":
                bl.append([e["lon"], e["lat"]])
        lons = [e["lon"] for e in el if e["type"] == "node" and "lon" in e]
        lats = [e["lat"] for e in el if e["type"] == "node" and "lat" in e]
        loc, utm = to_local(np.array(bl), A, b)
        centroids["osm"] = (loc, utm)
        val["sources"]["osm"] = {"elements": len(el), "by_type": dict(types), "buildings": len(bl),
                                 "building_ways_unclosed": unclosed, "building_tags": dict(tagc),
                                 "highway_ways": sum(1 for e in el if e["type"] == "way" and "highway" in (e.get("tags") or {})),
                                 "node_bbox_wgs84": [min(lons), min(lats), max(lons), max(lats)] if lons else None,
                                 "osm3s": doc.get("osm3s"), "generator": doc.get("generator")}
        print("osm", val["sources"]["osm"], flush=True)
    # density per superblock
    S = float(cfg["superblock_m"])
    ref = cfg["density_reference_buildings_per_km2"]
    fells_km2 = (FELLS_BOX_MM[2] - FELLS_BOX_MM[0]) * (FELLS_BOX_MM[3] - FELLS_BOX_MM[1]) / 1e12
    sbs = {}
    for k, (loc, utm) in centroids.items():
        f = counts_file(loc)
        (out / f"density_{k}.json").write_text(json.dumps(f))
        n_f = int(in_box(utm, FELLS_BOX_MM).sum())
        inside = in_box(utm, cfg["frame_box_mm"])
        val[f"density_{k}"] = {"buildings_total": int(len(loc)), "in_frame": int(inside.sum()),
                               "fells_region_count": n_f, "fells_region_per_km2": round(n_f / fells_km2, 0),
                               "fells_rho": round(n_f / fells_km2 / ref, 3)}
        sx = np.floor(loc[:, 0] / S).astype(int)
        sy = np.floor(loc[:, 1] / S).astype(int)
        for (i, j), n in Counter(zip(sx.tolist(), sy.tolist())).items():
            sbs.setdefault(f"{i},{j}", {})[k] = {"n": int(n), "per_km2": round(n / (S * S / 1e6), 1),
                                                 "rho": round(n / (S * S / 1e6) / ref, 3)}
    (out / "superblocks.json").write_text(json.dumps(dict(sorted(sbs.items())), indent=1))
    (out / "validation.json").write_text(json.dumps(val, indent=1))
    for k in centroids:
        print(k, val[f"density_{k}"])


if __name__ == "__main__":
    main(*sys.argv[1:])
