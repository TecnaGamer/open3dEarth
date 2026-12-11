#!/usr/bin/env python3
"""CV-8 bar F (fixtures) and V (privacy/no-pixel) and invalid-document detection. Run with <data>/envs/py/bin/python."""
import json, os, sys
import numpy as np, shapely
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "tools")); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import colour_facts as CF
import score as S

res = {}
# synthetic raster 0.4 m cells, 100 x 100 m: roof colour (150,90,70) over a 20x20 m footprint at (20..40, 20..40) in local metres
ny = nx = 250; rgb = np.full((ny, nx, 3), (120, 120, 120), np.float32); cell = 0.4
def box(x0, x1, y0, y1, col):   # local metres, y up from the bottom
    c0, c1 = int(x0 / cell), int(x1 / cell); r0, r1 = int((100 - y1) / cell), int((100 - y0) / cell); rgb[r0:r1, c0:c1] = col
box(20, 40, 20, 40, (150, 90, 70))
box(22, 26, 22, 40, (40, 140, 40))                 # green patch (vegetation)
box(30, 40, 22, 25, (20, 15, 12))                  # deep shadow strip
box(27, 29, 30, 34, (200, 30, 30))                 # saturated "car" blob (red; same hue family as the roof but chroma over 45 only for roads)
R = CF.Raster(rgb, 0.0, 100.0, cell, "fixture")
poly = shapely.box(20, 20, 40, 40)
f = CF.sample(R, shapely.buffer(poly, -1.0), "roof")
ok_colour = f is not None and max(abs(a - b) for a, b in zip(f[0], (150, 90, 70))) <= 1
# the red blob lowers neither gi nor Y enough to be rejected as roof (it is roof-like); it must not move the MEDIAN by more than 1: area share < 0.5
res["F1_roof_median_exact"] = {"got": f[0] if f else None, "pass": bool(ok_colour)}
# road fixture: asphalt (100,100,100) with a white marking stripe, shadow, car blob, green patch
rgb[:] = (100, 100, 102)
box(10, 90, 48, 52, (230, 230, 230)); box(10, 30, 10, 40, (45, 45, 48)); box(60, 64, 20, 30, (190, 20, 20)); box(70, 80, 10, 20, (60, 130, 60))
m = shapely.box(5, 5, 95, 95)
g = CF.sample(R, m, "road")
res["F2_road_contaminants_excluded"] = {"got": g[0] if g else None, "pass": bool(g and max(abs(a - b) for a, b in zip(g[0], (100, 100, 102))) <= 1)}
res["F3_too_little_clean_area_gives_no_fact"] = {"pass": CF.sample(R, shapely.box(10, 10, 12, 12), "road") is None}
# F4: halves are independent pixel sets and cover the polygon
cx, cy, c = R.cells(m); pa = CF.parity(cx, cy)
res["F4_halves_partition"] = {"pass": bool(pa.sum() + (~pa).sum() == len(cx) and 0.4 < pa.mean() < 0.6)}
# F5: permuted document fails identification (gate detects invalid facts)
rng = np.random.default_rng(8); n = 300
base = rng.integers(60, 200, (n, 3)).astype(float); A = base + rng.normal(0, 2, (n, 3)); B = base + rng.normal(0, 2, (n, 3))
res["F5_identification_valid_vs_permuted"] = {"auc_valid": S.ident(A, B), "auc_permuted": S.ident(A, B[rng.permutation(n)]), "pass": bool(S.ident(A, B) > 0.9 and S.ident(A, B[rng.permutation(n)]) < 0.6)}
# F6: quantisation round trip within half a step (2.55 levels)
qs = [CF.dequant(CF.quant([r, g_, b])) for r, g_, b in [(150, 90, 70), (3, 250, 128)]]
res["F6_quant_roundtrip"] = {"got": qs, "pass": bool(all(abs(a - b) <= 3 for q, o in zip(qs, [(150, 90, 70), (3, 250, 128)]) for a, b in zip(q, o)))}
# V: a facts document has only ints and short lists
def check_doc(path):
    d = json.load(open(path)); bad = 0
    for kind in ("roof", "road", "sidewalk"):
        for k, v in d[kind].items():
            if not (isinstance(v, list) and len(v) == 4 and all(isinstance(x, int) for x in v)): bad += 1
    return {"features": sum(len(d[k]) for k in ("roof", "road", "sidewalk")), "bad_entries": bad}
res["V_docs"] = {p: check_doc(p) for p in sys.argv[1:]}
# V2: no fact within the exclusion zone (Fells document): geometry re-derived
if sys.argv[1:]:
    excl = CF.load_exclusion(f"{CF.DATA}/build/tmp/cv2/private_mask_utm.wkt", 20.0); g = CF.fells_geometry()
    for p in sys.argv[1:]:
        d = json.load(open(p))
        if d["place"] != "fells": continue
        n = 0
        for k in d["roof"]:
            n += int(g.buildings[k].intersects(excl))
        for k in d["road"]:
            n += int(g.carr[k]["line"].intersects(excl))
        for k in d["sidewalk"]:
            n += int(g.walks[k]["line"].intersects(excl))
        res["V_zone_intersections_" + p.split("/")[-1]] = {"n": n, "pass": n == 0}
res["pass_all"] = all(v.get("pass", True) for v in res.values() if isinstance(v, dict)) and all(
    v["bad_entries"] == 0 for v in res["V_docs"].values())
print(json.dumps(res, indent=1, sort_keys=True, default=str))
