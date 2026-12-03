#!/usr/bin/env python3
"""TOOLS-1: PDAL ground filters (SMRF/PMF/CSF) on the Erasmusbrug deck, AHN4 sub-tile 37HN1_08.

Run with the project venv python under -I. PDAL runs as an external process from the pixi env
(/home/tecnagamer/open3dearth-data/envs/pdal). Reference labels: AHN4's own classification
(2 ground, 6 building, 9 water, 26 'kunstwerk' = civil structure incl. bridge decks, 1 other).
Writes only under /home/tecnagamer/open3dearth-data/build/tools1/pdal/.
Usage: pdal_bridge_eval.py run|analyse
"""
import hashlib, json, os, subprocess, sys
import numpy as np

ROOT = "/home/tecnagamer/open3dearth-data"
LAZ = f"{ROOT}/cache/tools1/dl-ahn4t-37HN1_08/37HN1_08.LAZ"
BGT = f"{ROOT}/raw/bgt/rotterdam_slice1/overbruggingsdeel.geojson"
OUT = f"{ROOT}/build/tools1/pdal"
PIXI = f"{ROOT}/envs/pixi/bin/pixi"
MANIFEST = f"{ROOT}/envs/pdal/pixi.toml"
MEASURE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "measure.py")
WIN = (92400.0, 435650.0, 93020.0, 436270.0)  # inside the sub-tile, covers the north half of the Erasmusbrug
FILTERS = {
    "smrf": {"type": "filters.smrf"},                     # PDAL defaults
    "pmf": {"type": "filters.pmf"},
    "csf": {"type": "filters.csf"},
    "smrf_w40": {"type": "filters.smrf", "window": 40.0},  # larger window: deck span ~ 300 m wide river, a common tweak
}


def pdal(args, tag):
    env = dict(os.environ, PIXI_CACHE_DIR=f"{ROOT}/cache/pixi", RATTLER_CACHE_DIR=f"{ROOT}/cache/pixi",
               PIXI_HOME=f"{ROOT}/envs/pixi/home", PIXI_NO_UPDATE_NOTIFICATION="1", PROJ_NETWORK="OFF")
    cmd = ["nice", "-n", "19", sys.executable, "-I", MEASURE, f"{OUT}/{tag}.measure.json", "--",
           PIXI, "run", "--manifest-path", MANIFEST, "pdal"] + args
    with open(f"{OUT}/{tag}.log", "w") as log:
        r = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, env=env)
    if r.returncode:
        raise SystemExit(f"{tag} failed, see {OUT}/{tag}.log")
    return json.load(open(f"{OUT}/{tag}.measure.json"))


def write_pipe(name, stages):
    p = f"{OUT}/{name}.pipeline.json"
    json.dump({"pipeline": stages}, open(p, "w"), indent=1)
    return p


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def run():
    os.makedirs(OUT, exist_ok=True)
    x0, y0, x1, y1 = WIN
    clip = f"{OUT}/clip.las"
    p = write_pipe("clip", [LAZ, {"type": "filters.crop", "bounds": f"([{x0},{x1}],[{y0},{y1}])"},
                            {"type": "filters.ferry", "dimensions": "Classification=>OrigClass"},
                            {"type": "writers.las", "filename": clip, "extra_dims": "all", "minor_version": 4,
                             "dataformat_id": 6, "forward": "all"}])
    res = {"clip": pdal(["pipeline", p], "clip")}
    for name, st in FILTERS.items():
        for rep in (1, 2):
            o = f"{OUT}/out_{name}_r{rep}.las"
            p = write_pipe(f"gf_{name}", [clip, {"type": "filters.assign", "value": "Classification = 0"}, st,
                                          {"type": "writers.las", "filename": o, "extra_dims": "all",
                                           "minor_version": 4, "dataformat_id": 6, "forward": "all"}])
            m = pdal(["pipeline", p], f"gf_{name}_r{rep}")
            m["sha256"] = sha(o)
            res[f"{name}_r{rep}"] = m
            if name.startswith("smrf_w") or name in ("pmf", "csf"):
                pass
    json.dump(res, open(f"{OUT}/run_results.json", "w"), indent=1)
    print(json.dumps(res, indent=1))


def deck_polys():
    from shapely.geometry import shape, box
    from shapely.ops import unary_union
    d = json.load(open(BGT))
    w = box(*WIN)
    polys = []
    for f in d["features"]:
        p = f["properties"]
        if p.get("eind_registratie") or p.get("type_overbruggingsdeel") != "dek":
            continue
        if int(p.get("relatieve_hoogteligging") or 0) < 1:
            continue
        g = shape(f["geometry"]).intersection(w)
        if not g.is_empty:
            polys.append((p.get("lokaal_id"), int(p["relatieve_hoogteligging"]), g))
    return polys


def analyse():
    import laspy
    from shapely import contains_xy
    base = laspy.read(f"{OUT}/clip.las")
    X, Y, Z = np.asarray(base.x), np.asarray(base.y), np.asarray(base.z)
    C = np.asarray(base["OrigClass"]).astype(int)
    rep = {"window": WIN, "points": int(len(X)), "ahn_class_counts": {int(k): int(v) for k, v in zip(*np.unique(C, return_counts=True))}}
    decks = deck_polys()
    main = [d for d in decks if d[0].endswith("b2198ab1ce7e49a88b975e911f4af626")]
    rep["decks_in_window"] = [(i, lv, round(g.area)) for i, lv, g in decks]
    from shapely.ops import unary_union
    allg = unary_union([g for _, _, g in decks])
    indeck = contains_xy(allg, X, Y)
    inmain = contains_xy(main[0][2], X, Y) if main else np.zeros_like(indeck)
    rep["points_in_decks"] = int(indeck.sum())
    rep["ahn_class_in_decks"] = {int(k): int(v) for k, v in zip(*np.unique(C[indeck], return_counts=True))}
    # deck elevation from AHN class 26 inside the main Erasmusbrug deck polygon
    zd = Z[inmain & (C == 26)]
    if len(zd):
        rep["erasmusbrug_deck_z_class26"] = {"n": int(len(zd)), **{f"p{q}": round(float(np.percentile(zd, q)), 2) for q in (1, 5, 25, 50, 75, 95, 99)}}
        # 10 m cells: median Z per cell -> profile range (deck is ramped, pylon/cables are outliers)
        cx = ((X[inmain & (C == 26)] - WIN[0]) // 10).astype(int); cy = ((Y[inmain & (C == 26)] - WIN[1]) // 10).astype(int)
        key = cx * 1000 + cy
        meds = [float(np.median(zd[key == k])) for k in np.unique(key) if (key == k).sum() >= 20]
        rep["erasmusbrug_deck_cell10m_median_z"] = {"cells": len(meds), "min": round(min(meds), 2), "p50": round(float(np.median(meds)), 2), "max": round(max(meds), 2)}
    rep["our_compiler_deck_plateau_m"] = 15.321  # features.json bridge_structure G0599.b2198ab1... deck_plateau_mm
    # ground under/near: AHN ground points within 30 m outside the deck (bank level)
    for name in FILTERS:
        o = laspy.read(f"{OUT}/out_{name}_r1.las")
        G = np.asarray(o.classification).astype(int) == 2
        oc = np.asarray(o["OrigClass"]).astype(int)
        assert len(oc) == len(C) and np.array_equal(oc, C), "point order changed"
        ref_g = C == 2
        tp = int((G & ref_g).sum()); fp = int((G & ~ref_g).sum()); fn = int((~G & ref_g).sum())
        r = {"ground_labelled": int(G.sum()), "recall_vs_ahn_ground": round(tp / max(1, tp + fn), 4),
             "precision_vs_ahn_ground": round(tp / max(1, tp + fp), 4),
             "deck_class26_points_labelled_ground": int((G & indeck & (C == 26)).sum()),
             "deck_class26_points": int((indeck & (C == 26)).sum()),
             "false_ground_by_ahn_class": {int(k): int(v) for k, v in zip(*np.unique(C[G & ~ref_g], return_counts=True))}}
        r["deck_leak_fraction"] = round(r["deck_class26_points_labelled_ground"] / max(1, r["deck_class26_points"]), 4)
        if r["deck_class26_points_labelled_ground"]:
            zz = Z[G & indeck & (C == 26)]
            r["leaked_deck_z_p5_p50_p95"] = [round(float(np.percentile(zz, q)), 2) for q in (5, 50, 95)]
        rep[name] = r
    res = json.load(open(f"{OUT}/run_results.json"))
    rep["determinism_same_sha_r1_r2"] = {n: res[f"{n}_r1"]["sha256"] == res[f"{n}_r2"]["sha256"] for n in FILTERS}
    rep["timing"] = {k: {kk: v[kk] for kk in ("wall_s", "user_s", "peak_rss_mb_max_child")} for k, v in res.items()}
    json.dump(rep, open(f"{OUT}/analysis.json", "w"), indent=1)
    print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    {"run": run, "analyse": analyse}[sys.argv[1]]()
