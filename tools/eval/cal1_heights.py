#!/usr/bin/env python3
"""CAL-1 E1: calibrate the building-height fallback (storey, roof allowance, type defaults) against lidar / 3D BAG truth.
Pre-registration: research/places/cal1/PREREG.md (section 2). Run with the project env python (-I), repo on sys.path.
Usage: cal1_heights.py prep|run --data-root DIR [--out DIR]"""
import argparse
import hashlib
import json
import math
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, REPO)
import numpy as np  # noqa: E402
import shapely  # noqa: E402

from compiler.calibration import common as C  # noqa: E402

SKIP = {"roof", "bridge", "no", "ruins", "construction"}
S_GRID = range(2500, 4501, 50)
A_GRID = range(-2000, 3001, 100)
MIN_TYPE_N = 10
MIN_AREA = 15.0
REGIONS = ("fells", "rotterdam", "bergen")
PARAMS = {"fells": "compiler/real/regions/fellspoint_place3_pier1.json", "bergen": "compiler/real/regions/bergen_slice1.json",
          "rotterdam": "compiler/real/regions/fellspoint_place3_pier1.json"}
EPSG = {"fells": 6347, "bergen": 25833, "rotterdam": 28992}
OSM = {"fells": "raw/osm_fellspoint_2026-12-08/overpass.json", "bergen": "raw/osm/bergen_slice1/overpass.json",
       "rotterdam": "raw/osm/rotterdam_slice1/overpass.json"}
SURF = {"fells": ("derived/fellspoint_2026-12-08/place3/lidar_surface.tif", "derived/fellspoint_2026-12-08/place3/dem_crop.tif"),
        "bergen": ("raw/hoydedata-dom/bergen_slice1/dom_1m.tif", "raw/hoydedata-dtm/bergen_slice1/dtm_1m.tif")}
BAG = "raw/bag/rotterdam_slice1/pand.geojson"
BAG3D = "raw/3dbag/rotterdam_slice1/pand_pages.jsonl"


def osm_buildings(path, epsg):
    from compiler.real import geodesy as G
    tr = G.Wgs84ToRegion(epsg)
    d = json.load(open(path))
    out, skipped = [], {"relation": 0, "no_geom": 0, "not_closed": 0}
    for e in d["elements"]:
        t = e.get("tags", {})
        if "building" not in t:
            continue
        if e["type"] != "way":
            skipped["relation" if e["type"] == "relation" else "no_geom"] += 1
            continue
        g = e.get("geometry")
        if not g or len(g) < 4 or (g[0]["lat"], g[0]["lon"]) != (g[-1]["lat"], g[-1]["lon"]):
            skipped["not_closed"] += 1
            continue
        x, y = tr(np.array([p["lon"] for p in g]), np.array([p["lat"] for p in g]))
        poly = shapely.Polygon(np.c_[x, y])
        if not poly.is_valid:
            poly = shapely.make_valid(poly)
        if poly.is_empty or poly.geom_type != "Polygon":
            skipped["not_closed"] += 1
            continue
        out.append((e["id"], t, poly))
    return out, skipped


def raster(path):
    import rasterio
    r = rasterio.open(path)
    a = r.read(1).astype(np.float64)
    if r.nodata is not None:
        a[a == r.nodata] = np.nan
    return a, r.bounds, r.res[0]


def lidar_truth(poly, surf, dtm):
    """osm1 3.4 rule. Returns height (m) or None."""
    sa, sb, sres = surf
    da, db, dres = dtm
    g = shapely.buffer(poly, -0.5)
    if g.is_empty or g.geom_type != "Polygon":
        return None

    def cells(arr, b, res, geom):
        x0, y0, x1, y1 = geom.bounds
        c0 = max(int(math.floor((x0 - b.left) / res)), 0)
        c1 = min(int(math.ceil((x1 - b.left) / res)), arr.shape[1])
        r0 = max(int(math.floor((b.top - y1) / res)), 0)
        r1 = min(int(math.ceil((b.top - y0) / res)), arr.shape[0])
        if c1 <= c0 or r1 <= r0:
            return None
        cs, rs = np.meshgrid(np.arange(c0, c1), np.arange(r0, r1))
        X = b.left + (cs.ravel() + 0.5) * res
        Y = b.top - (rs.ravel() + 0.5) * res
        m = shapely.contains_xy(geom, X, Y)
        return arr[rs.ravel()[m], cs.ravel()[m]]
    ring = shapely.difference(shapely.buffer(poly, 1.0), poly)
    gz = cells(da, db, dres, ring)
    z = cells(sa, sb, sres, g)
    if gz is None or z is None or not len(z):
        return None
    gz = gz[np.isfinite(gz)]
    if not len(gz):
        return None
    ground = float(gz.min())
    ok = np.isfinite(z)
    if not ok.any():
        return None
    h = z[ok] - ground
    roof = h[h >= 2.5]
    if len(roof) / len(z) < 0.5:
        return None
    return float(np.percentile(roof, 70))


def nl_truth(buildings, data):
    bag = json.load(open(os.path.join(data, BAG)))
    attrs = {}
    for line in open(os.path.join(data, BAG3D)):
        for f in json.loads(line)["features"]:
            for k, v in f["CityObjects"].items():
                a = v.get("attributes", {})
                if k.startswith("NL.IMBAG.Pand.") and a.get("b3_h_dak_70p") is not None and a.get("b3_h_maaiveld") is not None:
                    attrs[k.split(".")[-1]] = a["b3_h_dak_70p"] - a["b3_h_maaiveld"]
    polys = []
    for f in bag["features"]:
        pid = f["properties"]["identificatie"]
        if pid not in attrs:
            continue
        g = shapely.from_geojson(json.dumps(f["geometry"]))
        if g.geom_type == "MultiPolygon":
            g = max(g.geoms, key=lambda q: q.area)
        if g.geom_type == "Polygon" and g.area > 0:
            polys.append((pid, g))
    tree = shapely.STRtree([p for _, p in polys])
    cand = []
    for i, (oid, t, poly) in enumerate(buildings):
        for j in tree.query(poly):
            inter = shapely.intersection(poly, polys[j][1]).area
            if inter <= 0:
                continue
            iou = inter / (poly.area + polys[j][1].area - inter)
            if iou >= 0.5:
                cand.append((-iou, polys[j][0], i, j))
    cand.sort()
    used_o, used_b, res = set(), set(), {}
    for _, pid, i, j in cand:
        if i in used_o or j in used_b:
            continue
        used_o.add(i)
        used_b.add(j)
        res[i] = attrs[pid]
    return res


def prep(data, out):
    recs, stats = [], {}
    for reg in REGIONS:
        blds, sk = osm_buildings(os.path.join(data, OSM[reg]), EPSG[reg])
        st = {"osm_buildings_ways": len(blds), "skipped": sk, "no_truth": 0, "tagged_height": 0, "skip_type": 0, "small": 0, "eligible": 0}
        if reg == "rotterdam":
            nl = nl_truth(blds, data)
        else:
            surf, dtm = (raster(os.path.join(data, p)) for p in SURF[reg])
        for i, (oid, t, poly) in enumerate(blds):
            if t["building"] in SKIP:
                st["skip_type"] += 1
                continue
            if "height" in t:
                st["tagged_height"] += 1
                continue
            if poly.area < MIN_AREA:
                st["small"] += 1
                continue
            h = nl.get(i) if reg == "rotterdam" else lidar_truth(poly, surf, dtm)
            if h is None or not math.isfinite(h):
                st["no_truth"] += 1
                continue
            lv = t.get("building:levels", "")
            try:
                L = int(lv) if lv.strip().lstrip("+").isdigit() else None
            except ValueError:
                L = None
            if L is not None and not 1 <= L <= 12:
                L = None
            c = poly.centroid
            recs.append({"region": reg, "id": oid, "type": t["building"], "levels": L, "area_m2": round(poly.area, 1),
                         "truth_mm": int(round(h * 1000)), "heldout": C.is_heldout(reg, c.x, c.y), "x": round(c.x, 1), "y": round(c.y, 1)})
            st["eligible"] += 1
        stats[reg] = st
    os.makedirs(out, exist_ok=True)
    json.dump({"records": recs, "stats": stats}, open(os.path.join(out, "e1_records.json"), "w"), sort_keys=True)
    for reg in REGIONS:
        r = [x for x in recs if x["region"] == reg]
        print(reg, stats[reg], "dev", sum(not x["heldout"] for x in r), "held", sum(x["heldout"] for x in r),
              "levels", sum(x["levels"] is not None for x in r))


# ---------------------------------------------------------------- fit and score (integers, mm)
def fit(records):
    lev = [r for r in records if r["levels"] is not None]
    best = None
    L = np.array([r["levels"] for r in lev], np.int64)
    T = np.array([r["truth_mm"] for r in lev], np.int64)
    for s in S_GRID:
        for a in A_GRID:
            sad = int(np.abs(s * L + a - T).sum()) if len(lev) else 0
            if best is None or sad < best[0]:
                best = (sad, s, a)
    typ = [r for r in records if r["levels"] is None]
    by = {}
    for r in typ:
        by.setdefault(r["type"], []).append(r["truth_mm"])
    table = {"*": C.round_to(C.median2([r["truth_mm"] for r in typ]), 10)} if typ else {}
    for k in sorted(by):
        if len(by[k]) >= MIN_TYPE_N:
            table[k] = C.round_to(C.median2(by[k]), 10)
    support = {"levels_rung_n": len(lev), "type_rung_n": len(typ), "types_n": {k: len(by[k]) for k in sorted(by) if len(by[k]) >= MIN_TYPE_N}}
    return {"storey_height_mm": best[1], "roof_allowance_mm": best[2], "default_heights_mm": table}, support


def predict(p, r):
    if r["levels"] is not None:
        return p["storey_height_mm"] * r["levels"] + p["roof_allowance_mm"]
    t = p["default_heights_mm"]
    return t.get(r["type"], t["*"])


def current_params(repo, reg):
    P = json.load(open(os.path.join(repo, PARAMS[reg])))["params"]
    return {"storey_height_mm": P["storey_height_mm"], "roof_allowance_mm": P["roof_allowance_mm"], "default_heights_mm": P["default_heights_mm"]}


def metrics(recs, p):
    if not recs:
        return {"n": 0}
    e = np.array([predict(p, r) - r["truth_mm"] for r in recs], float) / 1000.0
    a = np.abs(e)
    return {"n": len(recs), "mae": float(a.mean()), "median_abs": float(np.median(a)), "p90_abs": float(np.percentile(a, 90)),
            "median_signed": float(np.median(e))}


def run(data, out):
    d = json.load(open(os.path.join(out, "e1_records.json")))
    recs = d["records"]
    R = lambda reg=None, held=None: [r for r in recs if (reg is None or r["region"] == reg) and (held is None or r["heldout"] == held)]  # noqa: E731
    res = {"counts": {reg: {"dev": len(R(reg, False)), "held": len(R(reg, True)), "levels": sum(r["levels"] is not None for r in R(reg))} for reg in REGIONS}}
    cur = {reg: current_params(REPO, reg) for reg in REGIONS}
    fells_params = cur["fells"]
    # A: within Fells
    pA, sA = fit(R("fells", False))
    res["A"] = {"fit": pA, "support": sA, "cur": metrics(R("fells", True), cur["fells"]), "cal": metrics(R("fells", True), pA)}
    # B: leave-region-out
    res["B"] = {}
    for reg in REGIONS:
        pB, sB = fit([r for r in recs if r["region"] != reg and not r["heldout"]])
        res["B"][reg] = {"fit": pB, "support": sB, "cur": metrics(R(reg), cur[reg]), "fells_params": metrics(R(reg), fells_params), "cal": metrics(R(reg), pB),
                         "cal_heldout_blocks_only": metrics(R(reg, True), pB), "cur_heldout_blocks_only": metrics(R(reg, True), cur[reg])}
        for k in ("levels", "type"):
            sub = [r for r in R(reg) if (r["levels"] is not None) == (k == "levels")]
            res["B"][reg]["by_rung_" + k] = {"cur": metrics(sub, cur[reg]), "cal": metrics(sub, pB)}
    deltas = {reg: res["B"][reg]["cur"]["mae"] - res["B"][reg]["cal"]["mae"] for reg in REGIONS}
    res["B1"] = {"per_region_delta_m": deltas, "macro_mean_delta_m": float(np.mean(list(deltas.values())))}
    # bootstrap over blocks
    rng = np.random.default_rng(20261210)
    boots = []
    perreg = {}
    for reg in REGIONS:
        blocks = {}
        for r in R(reg):
            blocks.setdefault(C.block_of(r["x"], r["y"]), []).append(r)
        keys = sorted(blocks)
        pB = res["B"][reg]["fit"]
        perreg[reg] = (keys, [(sum(abs(predict(cur[reg], r) - r["truth_mm"]) for r in blocks[k]) / 1000.0,
                               sum(abs(predict(pB, r) - r["truth_mm"]) for r in blocks[k]) / 1000.0, len(blocks[k])) for k in keys])
    for _ in range(2000):
        ds = []
        for reg in REGIONS:
            keys, v = perreg[reg]
            idx = rng.integers(0, len(keys), len(keys))
            c = sum(v[i][0] for i in idx); k = sum(v[i][1] for i in idx); n = sum(v[i][2] for i in idx)
            ds.append((c - k) / n)
        boots.append(float(np.mean(ds)))
    res["B1"]["bootstrap_ci95_macro_delta_m"] = [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))]
    res["B2"] = {reg: res["B"][reg]["cal"]["mae"] - res["B"][reg]["cur"]["mae"] for reg in REGIONS}
    # C: pooled fit on dev, scored on held-out
    pC, sC = fit(R(None, False))
    res["C"] = {"fit": pC, "support": sC, "heldout_all": {"cal": metrics(R(None, True), pC)}, "groups": {}}
    for reg in REGIONS:
        res["C"]["heldout_all"][reg] = {"cal": metrics(R(reg, True), pC), "cur": metrics(R(reg, True), cur[reg])}
    held = R(None, True)
    groups = {}
    for r in held:
        key = ("levels:%d" % r["levels"]) if r["levels"] is not None else "type:" + r["type"]
        groups.setdefault(key, []).append(r)
    for key in sorted(groups):
        if len(groups[key]) >= 20:
            res["C"]["groups"][key] = {"cal": metrics(groups[key], pC), "cur_by_region_mixed": None,
                                       "cur_fells_params": metrics(groups[key], fells_params)}
    # D (EXPLORATORY, not pre-registered as a bar): per-region fit on its own dev blocks, scored on its held-out blocks
    res["D_exploratory"] = {}
    for reg in REGIONS:
        pD, sD = fit(R(reg, False))
        res["D_exploratory"][reg] = {"fit": pD, "support": sD, "cur": metrics(R(reg, True), cur[reg]), "cal": metrics(R(reg, True), pD)}
    # determinism: fit twice
    pC2, _ = fit(R(None, False))
    facts = {"schema": "o3e-cal-facts@1", "id": "cal1_heights", "kind": "height_fallback", "label": "INFERRED",
             "params": pC, "support": sC,
             "method": {"levels_rung": "grid argmin of integer MAE; h = s*L + a", "type_rung": "median per type, n>=%d, else '*'" % MIN_TYPE_N,
                        "s_grid_mm": [2500, 4500, 50], "a_grid_mm": [-2000, 3000, 100], "quantum_mm": 10},
             "split": {"block_m": C.BLOCK_M, "held_mod": C.HELD_MOD}, "prereg": "research/places/cal1/PREREG.md",
             "regions": ["fells", "rotterdam", "bergen"],
             "inputs_sha256": {k: C.sha256_file(os.path.join(data, v)) for k, v in sorted({**{r + "_osm": OSM[r] for r in REGIONS},
                               "fells_surface": SURF["fells"][0], "fells_dem": SURF["fells"][1], "bergen_dom": SURF["bergen"][0],
                               "bergen_dtm": SURF["bergen"][1], "bag": BAG, "bag3d": BAG3D}.items())}}
    b1, b2 = C.canonical_bytes(facts), C.canonical_bytes({**facts, "params": pC2})
    res["B5"] = {"byte_equal": b1 == b2, "facts_sha256": hashlib.sha256(b1).hexdigest()}
    os.makedirs(os.path.join(REPO, "compiler/calibration/facts"), exist_ok=True)
    with open(os.path.join(REPO, "compiler/calibration/facts/cal1_heights.json"), "wb") as f:
        f.write(b1)
    json.dump(res, open(os.path.join(out, "e1_results.json"), "w"), sort_keys=True, indent=1)
    print(json.dumps(res, sort_keys=True, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("prep", "run"))
    ap.add_argument("--data-root", required=True)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    out = a.out or os.path.join(a.data_root, "derived/cal1_2026-12-10")
    (prep if a.cmd == "prep" else run)(a.data_root, out)
