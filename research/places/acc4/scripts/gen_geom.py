"""ACC-4 step 1: generated marking geometry per record, in UTM 18N (region) metres. Re-runs the pure plan() of us_markings
on the same inputs as the level 28b build (OSM sha 9b3a459e...), no compiler edit. No imagery read here. Run: python -I -B."""
import os, sys, json
sys.path.insert(0, os.path.expanduser("~/Documents/open3dearth/research/places/acc1/scripts"))
from common import *
from beamng import us_markings as UM
OSM = DATA / "raw/osm_fellspoint_north_2026-12-08/overpass.json"
OUT = DATA / "build/tmp/acc4"
rv = load_release()
um = UM.USMarkings(rv.rel, list(rv.features.values()), OSM, log=lambda *a: None)
marks, counts = UM.plan(um.ways, um.ntags, um.offsets, um.R)
gx, gy = np.meshgrid(np.linspace(362200, 362900, 6), np.linspace(4349000, 4349900, 6))
R0 = np.column_stack([gx.ravel(), gy.ravel(), np.full(36, 5.0)]); Lv = rv.to_level(R0)
A = np.column_stack([Lv[:, :2], np.ones(36)]); Ml, *_ = np.linalg.lstsq(A, R0[:, :2], rcond=None)
resid = float(np.abs(A @ Ml - R0[:, :2]).max())
def reg(C):
    C = np.asarray(C, float); return (np.column_stack([C[:, :2], np.ones(len(C))]) @ Ml)
# OSM crossing nodes in region coords (through the same level frame)
nodes = {}
for nid, t in um.ntags.items():
    if t.get("highway") == "crossing" or t.get("crossing") or t.get("railway") == "crossing" and False:
        nodes[nid] = {"tags": t, "xy": [float(v) for v in reg(um.nxy[nid][None, :])[0]]}
recs = []
for m in sorted(marks, key=lambda m: m["rec"]["id"]):
    r = m["rec"]
    recs.append({"id": r["id"], "type": r["type"], "style": r.get("style"), "colour": r.get("colour"), "rejected": bool(r.get("rejected")),
                 "strips": [{"colour": c, "width": float(w), "xy": np.round(reg(C), 3).tolist()} for c, w, C in m["strips"]]})
json.dump({"affine_resid_m": resid, "counts": counts, "records": recs, "crossing_nodes": nodes}, open(OUT / "gen_geom.json", "w"), indent=0, sort_keys=True)
from collections import Counter
print("resid", resid, Counter((r["type"], r["rejected"]) for r in recs), "crossing nodes", len(nodes))
