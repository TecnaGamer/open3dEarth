import os
import json, sys, collections
sys.path.insert(0, os.path.expanduser("~/Documents/open3dearth/research/places/acc1/scripts"))
import numpy as np
W = os.path.expanduser("~/open3dearth-data/build/tmp/acc1/")
d = json.load(open(W + "bld_rows.json")); R = d["rows"]
sc = [r for r in R if "mae" in r]
def pct(a, q): return float(np.percentile(a, q)) if len(a) else None
out = {}
for tag, sel in (("all", lambda r: True), ("shell", lambda r: r["shell"]), ("box", lambda r: not r["shell"])):
    S_ = [r for r in sc if sel(r)]
    b = np.array([r["bias"] for r in S_]); m = np.array([r["mae"] for r in S_])
    off = [r for r in S_ if r["off"]]
    out[tag] = {"n_scored": len(S_), "n_total": sum(1 for r in R if sel(r)), "bias_median": float(np.median(b)), "bias_p10_p90": [pct(b, 10), pct(b, 90)],
                "mae_median": float(np.median(m)), "mae_p90": pct(m, 90), "off": len(off), "off_share": len(off) / len(S_),
                "off_area_m2": int(sum(r["off_cells"] for r in S_)), "mae_gt1": int((m > 1).sum()), "mae_gt2": int((m > 2).sum())}
# form table
tab = collections.Counter()
for r in R:
    if r.get("form_lidar") and r.get("form_gen"):
        tab[("shell" if r["shell"] else "box", r["form_lidar"], r["form_gen"])] += 1
out["form_table"] = {"|".join(k): v for k, v in sorted(tab.items())}
out["box_with_lidar_pitched"] = sum(1 for r in R if not r["shell"] and r.get("form_lidar") == "pitched")
out["box_with_lidar_form"] = sum(1 for r in R if not r["shell"] and r.get("form_lidar"))
# levels
lv = collections.Counter(); 
for r in R:
    if "lidar_levels" in r:
        lv[("shell" if r["shell"] else "box", min(len(r["lidar_levels"]), 4), min(len(r["gen_levels"]), 4))] += 1
out["level_counts(kind,lidar,gen)"] = {str(k): v for k, v in sorted(lv.items())}
hw = [r for r in R if r.get("hw")]
out["hw_candidates"] = len(hw)
out["hw_stepped_drawn"] = sum(1 for r in R if r.get("hw_stepped_drawn"))
out["missing_clusters"] = len(d["missing_clusters"]); out["missing_cells"] = sum(c["cells"] for c in d["missing_clusters"])
out["phantoms"] = len(d["phantom_footprints"])
json.dump(out, open(W + "bld_summary.json", "w"), indent=1)
print(json.dumps(out, indent=1))
# candidate table
def key(r): return -r["off_cells"]
hwl = sorted(hw, key=key)
print("\nHEAD/WING candidates (fid short, x, y, area, status, off cells, lidar levels[z,cells], gen levels)")
for r in hwl[:40]:
    print(r["fid"][-4:], r["x"], r["y"], r["area_m2"], r["status"], r["off_cells"], [(round(a,1),b) for a,b in r["lidar_levels"]][:4], [(round(a,1),b) for a,b in r["gen_levels"]], (r.get("reasons") or [""])[0][:40])
offb = sorted([r for r in sc if r["off"] and not r.get("hw")], key=key)
print("\nOFF but not head/wing:", len(offb))
for r in offb[:25]:
    print(r["fid"][-4:], r["x"], r["y"], r["area_m2"], "shell" if r["shell"] else "box", r["off_cells"], "bias %.1f"%r["bias"], r.get("form_lidar"), r.get("form_gen"), (r.get("reasons") or [""])[0][:40])
