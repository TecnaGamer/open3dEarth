# NOTE (ACC-8): analysis script; reads shapes records UNCHECKED (no release binding, no sha pin). Product code must use lidar_shapes.load_shapes_doc.
import os
import json, re, collections
import numpy as np
W = os.path.expanduser("~/open3dearth-data/build/tmp/acc1/")
rows = {r["fid"]: r for r in json.load(open(W + "bld_rows.json"))["rows"]}
sh = json.load(open(os.path.expanduser("~/open3dearth-data/derived/ground16_2026-12-11/ids/building_shapes.json")))["buildings"]
cat = collections.defaultdict(list)
for f, r in rows.items():
    s = sh[f]
    if s["status"] != "kept": continue
    gates = sorted({re.match(r"[AG]\d", x).group(0) for x in (s.get("reasons") or [])})
    cat["+".join(gates)].append(f)
print("kept (not in private zone):", sum(len(v) for v in cat.values()))
for k, v in sorted(cat.items(), key=lambda kv: -len(kv[1])):
    mb = [sh[f]["error_before"]["mae_m"] for f in v if sh[f].get("error_before")]
    ma = [sh[f]["error_after"]["mae_m"] for f in v if sh[f].get("error_after")]
    pit = sum(1 for f in v if rows[f].get("form_lidar") == "pitched")
    off = sum(1 for f in v if rows[f].get("off"))
    print("%-10s n=%3d  pitched(lidar)=%3d off=%2d  MAEbefore med %.2f  MAEafter(shell, odd-half) med %.2f" % (k, len(v), pit, off, np.median(mb) if mb else -1, np.median(ma) if ma else -1))
# G3-only subset: pitched; ratio and gain distribution
g3 = [f for f in cat["G3"]]
pit = [f for f in g3 if rows[f].get("form_lidar") == "pitched" and rows[f].get("form_gen") == "flat"]
gain = np.array([sh[f]["error_before"]["mae_m"] - sh[f]["error_after"]["mae_m"] for f in pit])
ratio = np.array([sh[f]["error_after"]["mae_m"] / max(sh[f]["error_before"]["mae_m"], 1e-6) for f in pit])
print("G3-only & lidar pitched & box flat:", len(pit), "gain median %.2f p10 %.2f p90 %.2f; ratio after/before median %.2f" % (np.median(gain), np.percentile(gain, 10), np.percentile(gain, 90), np.median(ratio)))
print("  of these with ratio <= 0.5:", int((ratio <= .5).sum()), " ratio<=0.6", int((ratio<=.6).sum()), " gain>=0.2:", int((gain>=.2).sum()))
print("  total box area %.0f m2" % sum(rows[f]["area_m2"] for f in pit))
# G6-only
g6 = cat["G6"]
print("G6-only:", len(g6), [(f[-4:], round(rows[f]["area_m2"]), sh[f]["footprint_change_m2"], rows[f].get("off_cells")) for f in g6])
allg6 = [f for f in rows if sh[f]["status"] == "kept" and any(x.startswith("G6") for x in (sh[f].get("reasons") or []))]
print("any G6:", len(allg6), "off cells in G6 set", sum(rows[f].get("off_cells", 0) for f in allg6), "of all-off cells", sum(r.get("off_cells", 0) for r in rows.values() if r.get("off")))
print("ratio change/perimeter-mm:", [(f[-4:], round(sh[f]["footprint_change_m2"]/ (sh[f]["footprint_m2"]**.5*4)*1000, 3)) for f in allg6][:12])
print("\noff cells (|err|>2 m, 1 m cells) by refusal gate group, only buildings flagged off")
tot = sum(r["off_cells"] for r in rows.values() if r.get("off"))
for k, v in sorted(cat.items(), key=lambda kv: -sum(rows[f].get("off_cells", 0) for f in kv[1] if rows[f].get("off"))):
    oc = sum(rows[f].get("off_cells", 0) for f in v if rows[f].get("off"))
    if oc: print("%-10s %5d cells (%.0f%%)  off buildings %d" % (k, oc, 100*oc/tot, sum(1 for f in v if rows[f].get("off"))))
print("total off cells (flagged)", tot, "buildings", sum(1 for r in rows.values() if r.get("off")))
# hw candidates by gate group
hwc = collections.Counter()
for f, r in rows.items():
    if r.get("hw"): hwc["+".join(sorted({re.match(r"[AG]\d", x).group(0) for x in (sh[f].get("reasons") or [])}))] += 1
print("head/wing candidates by gate group:", dict(hwc))
