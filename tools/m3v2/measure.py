"""M3-V2 measurement (independent read; run with python -I). Does NOT import compiler/ (own parsers, own matcher).

usage: measure.py <region_slice1> <release dir> <out json> [<baseline release dir> ...]
Reports:
  1. detection precision / recall of the canopy detections (derived vegetation.json, trees and pole candidates) against
     the registry objects on disk (BGT current boom / lichtmast / vlaggenmast; OSM natural=tree / street_lamp /
     flagpole), matched one-to-one by ascending distance (trees 3.0 m treetop-to-trunk, poles 2.0 m), restricted to the
     bbox minus 5 m. 'detectable' = registry objects with reference CHM data within 1.5 m (AHN DTM voids make objects
     undetectable). Precision vs a registry is a LOWER BOUND (private / unregistered trees are not in BGT or OSM).
  2. release instance provenance: per class, evidence labels (existence / position / height) and source mix, read from
     features.arrow attributes; features carrying org.osm terms (ODbL, local-only) from provenance.json.
  3. instance height error vs an independent reference CHM (as tools/m3v/measure.py, now 4 AHN tiles).
  4. product sizes vs baseline releases.
"""
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pyarrow as pa
import rasterio

DATA = Path("/home/tecnagamer/open3dearth-data")
PDAL = DATA / "envs/pdal/.pixi/envs/default/bin/pdal"
TILES = ["cache/tools1/dl-ahn4t-37HN1_08/37HN1_08.LAZ", "cache/pc1/dl-ahn4t-37HN1_03/37HN1_03.LAZ",
         "cache/pc1/dl-ahn4t-37HN1_09/37HN1_09.LAZ", "cache/m3v2/dl-ahn4t-37HN1_04/37HN1_04.LAZ"]
WORK = DATA / "build/tmp/m3v2/measure"
REG = {"rotterdam_slice1": dict(crs="EPSG:28992", bbox=(92300, 435400, 93300, 436400), res=0.5,
                                veg="derived/m3v2/rotterdam_slice1/vegetation.json",
                                bgt="raw/bgt-m3v2/rotterdam_slice1", osm="raw/osm-m3v2/rotterdam_slice1/furniture_nodes.json"),
       "bergen_slice1": dict(crs="EPSG:25833", bbox=(-31670, 6733100, -30670, 6734100), res=1.0,
                             veg="derived/m3v/bergen_slice1/vegetation.json", bgt=None,
                             osm="raw/osm-m3v2/bergen_slice1/furniture_nodes.json")}


def pdal_max(tile, bbox, res, out):
    x0, y0, x1, y1 = bbox
    pipe = {"pipeline": [{"type": "readers.las", "filename": str(DATA / tile)},
                         {"type": "filters.range", "limits": "Classification[1:1]"},
                         {"type": "filters.crop", "bounds": f"([{x0},{x1 - 1e-6}],[{y0},{y1 - 1e-6}])"},
                         {"type": "writers.gdal", "filename": str(out), "resolution": res, "output_type": "max",
                          "origin_x": x0, "origin_y": y0, "width": int(round((x1 - x0) / res)),
                          "height": int(round((y1 - y0) / res)), "nodata": -9999, "data_type": "float32",
                          "window_size": 0}]}
    if not out.exists():
        pj = out.with_suffix(".json")
        pj.write_text(json.dumps(pipe))
        r = subprocess.run(["nice", "-n", "19", str(PDAL), "pipeline", str(pj)], capture_output=True, text=True,
                           env={"PATH": "/usr/bin:/bin", "PROJ_NETWORK": "OFF", "OMP_NUM_THREADS": "3", "LC_ALL": "C",
                                "HOME": str(WORK)})
        if r.returncode:
            raise RuntimeError(r.stderr[-1500:])
    with rasterio.open(out) as d:
        a = d.read(1).astype(np.float64)
    a[a == -9999] = np.nan
    return a


def reference_chm(region, cfg):
    x0, y0, x1, y1 = cfg["bbox"]
    res = cfg["res"]
    ny, nx = int((y1 - y0) / res), int((x1 - x0) / res)
    if region.startswith("rotterdam"):
        with rasterio.open(DATA / "raw/ahn4-dtm/rotterdam_slice1/dtm_05m.tif") as d:
            dtm = d.read(1).astype(np.float64)
        dtm[np.abs(dtm) > 1e5] = np.nan
        dsm = np.full((ny, nx), np.nan)
        for t in TILES:
            dsm = np.fmax(dsm, pdal_max(t, cfg["bbox"], res, WORK / (Path(t).stem + "_max.tif")))
        chm = dsm - dtm
        chm[np.isnan(dsm) & ~np.isnan(dtm)] = 0.0
    else:
        with rasterio.open(DATA / "raw/hoydedata-dtm/bergen_slice1/dtm_1m.tif") as d:
            dtm = d.read(1).astype(np.float64)
        with rasterio.open(DATA / "raw/hoydedata-dom/bergen_slice1/dom_1m.tif") as d:
            dom = d.read(1).astype(np.float64)
        chm = dom - dtm
    return chm


def registry(region, cfg):
    """Own parse of the registry files -> {'tree': [(x, y, src)], 'pole': [...]} (BGT current; OSM nodes)."""
    out = {"tree": [], "pole": []}
    if cfg["bgt"]:
        for coll, want in (("vegetatieobject_punt", {"boom": "tree"}), ("paal", {"lichtmast": "pole", "vlaggenmast": "pole"})):
            d = json.loads((DATA / cfg["bgt"] / f"{coll}.geojson").read_bytes())
            seen = set()
            for f in d["features"]:
                p = f["properties"]
                if p.get("eind_registratie") is None and p.get("status") == "bestaand" and p.get("plus_type") in want \
                        and p["lokaal_id"] not in seen:
                    seen.add(p["lokaal_id"])
                    x, y = f["geometry"]["coordinates"][:2]
                    out[want[p["plus_type"]]].append((float(x), float(y), "bgt"))
    import pyproj
    tr = pyproj.Transformer.from_crs("EPSG:4326", cfg["crs"], always_xy=True)
    d = json.loads((DATA / cfg["osm"]).read_bytes())
    osm = {"tree": [], "pole": []}
    for e in d["elements"]:
        t = e.get("tags", {})
        k = "tree" if t.get("natural") == "tree" else (
            "pole" if t.get("highway") == "street_lamp" or t.get("man_made") == "flagpole" else None)
        if k:
            x, y = tr.transform(e["lon"], e["lat"])
            osm[k].append((x, y, "osm"))
    for k in out:   # union: an OSM object within 2 m of a BGT object is the same object
        b = np.array([(x, y) for x, y, _ in out[k]]).reshape(-1, 2)
        for x, y, s in osm[k]:
            if not len(b) or np.hypot(b[:, 0] - x, b[:, 1] - y).min() > 2.0:
                out[k].append((x, y, s))
    return out


def match(a, b, r):
    """One-to-one by ascending distance (own implementation)."""
    if not len(a) or not len(b):
        return []
    A, B = np.asarray(a)[:, :2].astype(float), np.asarray(b)[:, :2].astype(float)
    d = np.hypot(A[:, None, 0] - B[None, :, 0], A[:, None, 1] - B[None, :, 1])
    ii, jj = np.nonzero(d <= r)
    order = np.argsort(d[ii, jj], kind="stable")
    ua, ub, out = set(), set(), []
    for k in order:
        i, j = int(ii[k]), int(jj[k])
        if i not in ua and j not in ub:
            ua.add(i)
            ub.add(j)
            out.append((i, j, float(d[i, j])))
    return out


def detection_pr(region, cfg, chm):
    veg = json.loads((DATA / cfg["veg"]).read_bytes())
    x0, y0, x1, y1 = cfg["bbox"]
    res = cfg["res"]
    inner = lambda x, y: x0 + 5 <= x <= x1 - 5 and y0 + 5 <= y <= y1 - 5
    regs = registry(region, cfg)
    k = int(round(1.5 / res))

    def has_data(x, y):
        r, c = int((y1 - y) / res), int((x - x0) / res)
        w = chm[max(r - k, 0):r + k + 1, max(c - k, 0):c + k + 1]
        return bool(np.isfinite(w).any())
    out = {}
    for cls, rad in (("tree", 3.0), ("pole", 2.0)):
        det = [(t["x_mm"] / 1000, t["y_mm"] / 1000) for t in veg["trees"] if t["class"] == cls]
        det = [p for p in det if inner(*p)]
        reg = [p for p in regs[cls] if inner(p[0], p[1])]
        if not det and not reg:
            continue
        m = match(reg, det, rad)
        detectable = [i for i, p in enumerate(reg) if has_data(p[0], p[1])]
        md = {i for i, _, _ in m}
        by_src = Counter(p[2] for p in reg)
        rec_src = {s: round(sum(1 for i, _, _ in m if reg[i][2] == s) / max(n, 1), 3) for s, n in by_src.items()}
        out[cls] = {"registry": len(reg), "registry_by_source": dict(by_src), "detections": len(det),
                    "matched": len(m), "match_radius_m": rad,
                    "recall": round(len(m) / max(len(reg), 1), 3),
                    "recall_detectable": round(len(md & set(detectable)) / max(len(detectable), 1), 3),
                    "detectable": len(detectable), "recall_by_source": rec_src,
                    "precision_lower_bound": round(len(m) / max(len(det), 1), 3),
                    "median_match_dist_m": round(float(np.median([d for _, _, d in m])), 2) if m else None}
    return out


def release_provenance(rel):
    t = pa.ipc.open_file(pa.py_buffer((rel / "features.arrow").read_bytes())).read_all()
    cls_l, kind_l, attrs_l = t.column("class").to_pylist(), t.column("kind").to_pylist(), t.column("attributes").to_pylist()
    res = {}
    for c, k, at in zip(cls_l, kind_l, attrs_l):
        a = {x["key"]: json.loads(x["value_json"]) for x in at}
        if "asset_id" not in a:
            continue
        ev = dict(p.split("=", 1) for p in a.get("evidence", "").split(";") if p)
        r = res.setdefault(c, {"n": 0, "kind": Counter(), "existence": Counter(), "position": Counter(),
                               "height": Counter(), "species_class": Counter(), "sources": Counter(),
                               "content_class": Counter()})
        r["n"] += 1
        r["kind"][k] += 1
        for p in ("existence", "position", "height", "species_class"):
            if p in ev:
                r[p][ev[p]] += 1
        srcs = sorted({s.split(":")[0].rsplit(".", 1)[0] if s.startswith("nl.bgt.") else s.split(":")[0]
                       for s in str(a.get("sources", "")).split("|") if s}) or ["detection_only" if a.get("rule") is None else "procedural_rule"]
        r["sources"]["+".join(srcs)] += 1
        r["content_class"][a.get("content_class")] += 1
    prov = json.loads((rel / "provenance.json").read_bytes())
    osm = Counter()
    for f in prov.get("features", []):
        if f["class"] not in res:
            continue
        terms = {t for o in f["observations"] for t in o["body"]["provenance"].get("terms", [])}
        if any(t.startswith("org.osm@") for t in terms):
            osm[f["class"]] += 1
    osm = dict(osm)
    return {c: {k: (dict(v) if isinstance(v, Counter) else v) for k, v in r.items()} for c, r in sorted(res.items())}, osm


def heights(rel, cfg, chm):
    import pyproj
    tab = pa.ipc.open_file(pa.py_buffer((rel / "instances.arrow").read_bytes())).read_all()
    meta = {k.decode(): v.decode() for k, v in tab.schema.metadata.items()}
    origin = np.array(json.loads(meta["o3e.frame_record"])["origin_q"], np.int64)
    rows = tab.to_pylist()
    anc = (np.array([r["anchor"] for r in rows], np.int64) + origin).astype(np.float64) * 2.0 ** -17
    tr = pyproj.Transformer.from_crs("EPSG:4978", cfg["crs"], always_xy=True)
    X, Y, _ = tr.transform(anc[:, 0], anc[:, 1], anc[:, 2])
    x0, y0, x1, y1 = cfg["bbox"]
    res = cfg["res"]
    col, row = np.floor((X - x0) / res).astype(int), np.floor((y1 - Y) / res).astype(int)
    k = int(round(1.0 / res))
    by = {}
    for i, r in enumerate(rows):
        key = f"{r['class']}:{r['kind']}"
        w = chm[max(row[i] - k, 0):row[i] + k + 1, max(col[i] - k, 0):col[i] + k + 1]
        ref = np.nanmax(w) if w.size and np.isfinite(w).any() else np.nan
        by.setdefault(key, []).append((r["height_mm"] / 1000.0, ref))
    st = {}
    for key, v in sorted(by.items()):
        a = np.array(v, float)
        ok = np.isfinite(a[:, 1])
        e = a[ok, 0] - a[ok, 1]
        if len(e):
            st[key] = {"n": int(len(a)), "n_ref": int(ok.sum()), "mean_err_m": round(float(e.mean()), 3),
                       "mae_m": round(float(np.abs(e).mean()), 3), "rmse_m": round(float(np.sqrt((e ** 2).mean())), 3),
                       "p95_abs_m": round(float(np.percentile(np.abs(e), 95)), 3)}
    return st, tr.description


def main(region, rel, out, *baselines):
    rel = Path(rel)
    cfg = REG[region]
    WORK.mkdir(parents=True, exist_ok=True)
    chm = reference_chm(region, cfg)
    man = json.loads((rel / "manifest.json").read_bytes())
    prov, osm_feats = release_provenance(rel)
    hs, trd = heights(rel, cfg, chm)
    sizes = {"this": {n: p["size"] for n, p in man["products"].items()}}
    for b in baselines:
        bm = json.loads((Path(b) / "manifest.json").read_bytes())
        sizes[Path(b).name[:12]] = {n: p["size"] for n, p in bm["products"].items()}
    rep = man["scene"]["report"].get("instances", {})
    doc = {"region": region, "release": rel.name, "transform": trd, "detection_vs_registry": detection_pr(region, cfg, chm),
           "instance_provenance": prov, "features_with_osm_terms": osm_feats, "height_error": hs,
           "counts": {k: rep.get(k) for k in ("detected", "emitted", "dropped", "relocated", "furniture",
                                              "procedural_lamps")},
           "products_bytes": sizes}
    Path(out).write_text(json.dumps(doc, indent=1, sort_keys=True))
    print(json.dumps({"detection": doc["detection_vs_registry"], "height": hs}, sort_keys=True))


if __name__ == "__main__":
    main(*sys.argv[1:])
