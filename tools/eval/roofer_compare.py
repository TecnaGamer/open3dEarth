#!/usr/bin/env python3
"""TOOLS-1: compare Roofer CityJSONSeq runs (determinism) and against 3D BAG (raw/3dbag pand pages).
Run with venv python -I.  Usage: roofer_compare.py <roofer_out_root> <json_out>"""
import glob, hashlib, json, sys
import numpy as np

root, out = sys.argv[1], sys.argv[2]
RUNS = ["b2_j6_a", "b2_j6_b", "b2_j2", "v100_j6_a", "v100_j6_b"]
TIME_KEYS = ("t_run", "time", "_t_")


def load(run):
    f = glob.glob(f"{root}/{run}/*.city.jsonl")[0]
    lines = open(f).read().splitlines()
    hdr = json.loads(lines[0]); sc = hdr["transform"]["scale"]; tr = hdr["transform"]["translate"]
    blds = {}
    for ln in lines[1:]:
        o = json.loads(ln); V = np.array(o["vertices"], dtype=np.int64)
        for oid, co in o["CityObjects"].items():
            if co["type"] != "Building": continue
            attrs = co.get("attributes", {})
            parts = [o["CityObjects"][c] for c in co.get("children", [])]
            geoms = {}
            for p in parts:
                for g in p.get("geometry", []):
                    geoms[str(g.get("lod"))] = g
            def coords(g):
                idx = []
                def walk(x):
                    if isinstance(x, int): idx.append(x)
                    else:
                        for y in x: walk(y)
                walk(g["boundaries"]); return (V[idx] * sc + tr) if idx else np.zeros((0, 3))
            blds[oid] = {"attrs": attrs, "geoms": geoms, "coords": {k: coords(g) for k, g in geoms.items()}, "raw": json.dumps(o, sort_keys=True)}
    return blds, f


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


rep = {"runs": {}}
data = {}
for r in RUNS:
    b, f = load(r); data[r] = b
    lods = {}
    for v in b.values():
        for k in v["geoms"]: lods[k] = lods.get(k, 0) + 1
    rep["runs"][r] = {"file": f, "sha256": sha(f), "buildings": len(b), "geometries_per_lod": lods,
                      "attribute_keys": sorted(next(iter(b.values()))["attrs"].keys())}


def diff(a, b):
    A, B = data[a], data[b]
    common = sorted(set(A) & set(B))
    geo_diff = [k for k in common if json.dumps({l: g["boundaries"] for l, g in A[k]["geoms"].items()}, sort_keys=True) !=
                json.dumps({l: g["boundaries"] for l, g in B[k]["geoms"].items()}, sort_keys=True) or
                any(A[k]["coords"].get(l, np.zeros(0)).shape != B[k]["coords"].get(l, np.zeros(0)).shape or
                    not np.allclose(A[k]["coords"][l], B[k]["coords"][l], atol=1e-6) for l in A[k]["coords"])]
    attr_diff = {}
    for k in common:
        for key in set(A[k]["attrs"]) | set(B[k]["attrs"]):
            if A[k]["attrs"].get(key) != B[k]["attrs"].get(key):
                attr_diff[key] = attr_diff.get(key, 0) + 1
    lod_change = sum(1 for k in common if A[k]["attrs"].get("rf_extrusion_mode") != B[k]["attrs"].get("rf_extrusion_mode"))
    return {"only_a": len(set(A) - set(B)), "only_b": len(set(B) - set(A)), "geometry_differs": len(geo_diff),
            "geometry_differs_ids": geo_diff[:10], "attribute_diff_counts": attr_diff, "extrusion_mode_changed": lod_change,
            "byte_identical": rep["runs"][a]["sha256"] == rep["runs"][b]["sha256"]}


rep["b2_j6_a_vs_b2_j6_b"] = diff("b2_j6_a", "b2_j6_b")
rep["b2_j6_a_vs_b2_j2"] = diff("b2_j6_a", "b2_j2")
rep["v100_a_vs_v100_b"] = diff("v100_j6_a", "v100_j6_b")
rep["v100_a_vs_b2_a"] = diff("v100_j6_a", "b2_j6_a")

# 3D BAG comparison (3D BAG = roofer-family output on AHN3/4/5; attribute b3_pw_bron says which)
bag = {}
for ln in open("/home/tecnagamer/open3dearth-data/raw/3dbag/rotterdam_slice1/pand_pages.jsonl"):
    pg = json.loads(ln)
    for feat in pg.get("features", []):
        for oid, co in feat["CityObjects"].items():
            if co["type"] == "Building":
                bag[oid.replace("NL.IMBAG.Pand.", "")] = co.get("attributes", {})
R = data["b2_j6_a"]
ex = list(R.values())[0]["attrs"]
hkeys = [k for k in ex if "h_" in k or "rmse" in k or "extrusion" in k or "roof_type" in k or "val3dity" in k]
rep["roofer_height_like_attrs"] = hkeys
pairs = []
for oid, v in R.items():
    bid = oid.replace("NL.IMBAG.Pand.", "")
    if bid in bag:
        pairs.append((bid, v["attrs"], bag[bid]))
rep["matched_with_3dbag"] = len(pairs)


def num(x):
    try: return float(x)
    except (TypeError, ValueError): return None


cmp = {}
for rk, bk in (("rf_h_roof_max", "b3_h_dak_max"), ("rf_h_roof_50p", "b3_h_dak_50p"), ("rf_h_ground", "b3_h_maaiveld"), ("rf_h_roof_70p", "b3_h_dak_70p")):
    d = [num(a.get(rk)) - num(b.get(bk)) for _, a, b in pairs if num(a.get(rk)) is not None and num(b.get(bk)) is not None]
    if d:
        d = np.array(d); cmp[f"{rk}-{bk}"] = {"n": len(d), "median": round(float(np.median(d)), 3), "p95_abs": round(float(np.percentile(np.abs(d), 95)), 3), "max_abs": round(float(np.abs(d).max()), 3)}
rep["roofer_minus_3dbag"] = cmp
rep["3dbag_pw_bron_of_matched"] = {}
for _, a, b in pairs:
    k = str(b.get("b3_pw_bron")); rep["3dbag_pw_bron_of_matched"][k] = rep["3dbag_pw_bron_of_matched"].get(k, 0) + 1
for key in ("rf_extrusion_mode", "rf_roof_type", "rf_success", "rf_pc_select", "rf_pointcloud_unusable"):
    vals = {}
    for v in R.values():
        x = str(v["attrs"].get(key)); vals[x] = vals.get(x, 0) + 1
    rep[f"dist_{key}"] = vals
rm = [num(v["attrs"].get("rf_rmse_lod22")) for v in R.values() if num(v["attrs"].get("rf_rmse_lod22")) is not None]
if rm: rep["rf_rmse_lod22"] = {"n": len(rm), "median": round(float(np.median(rm)), 3), "p95": round(float(np.percentile(rm, 95)), 3)}
b3 = [num(b.get("b3_rmse_lod22")) for _, a, b in pairs if num(b.get("b3_rmse_lod22")) is not None]
if b3: rep["3dbag_rmse_lod22_matched"] = {"n": len(b3), "median": round(float(np.median(b3)), 3), "p95": round(float(np.percentile(b3, 95)), 3)}
vd = {}
for v in R.values():
    for k, x in v["attrs"].items():
        if "val3dity" in k:
            s = "ok" if x in ("[]", [], None, "") else "errors"
            vd.setdefault(k, {}).setdefault(s, 0); vd[k][s] += 1
rep["rf_val3dity_attrs"] = vd
json.dump(rep, open(out, "w"), indent=1, default=str)
print(json.dumps({k: v for k, v in rep.items() if k != "runs"}, indent=1, default=str))
print({r: (v["buildings"], v["geometries_per_lod"], v["sha256"][:12]) for r, v in rep["runs"].items()})
