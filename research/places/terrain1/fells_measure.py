# HISTORICAL (VERIFY-7): compiler/ops/release_diff.py was deleted; this script needs git revision fbdfce9 and no longer runs on HEAD. Kept as the record of the old differ.
"""TERRAIN-1 Fells public-window measurement. usage: python -B fells_measure.py prep|verify   (compile commands are printed by prep; run them
one at a time under nice). Bump: offset +2 m, R 15 m, hardness 300, centred 95 m east / 375 m north of the window origin."""
import json, os, sys, time
from pathlib import Path
import numpy as np
REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO)); sys.path.insert(0, str(Path(__file__).parent))
D = Path(os.environ.get("O3E_DATA_ROOT") or Path.home() / "open3dearth-data")
W = D / "terrain1fells"
WR = D / "terrain1"      # drive.make writes the layer and region here
SRC = D / "ui1fells" / "fellspoint_ui1_window.region.json"
def strokes(R=15000, at=(95000, 375000), dz=2000):
    """default = the TERRAIN-1 15 m stroke (REFUSED by the TERRAIN-5 gate: it reaches two buildings); TERRAIN-5 flat-ground stroke:
    strokes(6000, (50000, 400000), 500) = (362380000, 4349500000) region mm, 25.7 m from the nearest non-ground vertex"""
    r = json.loads(SRC.read_text()); x0, y0 = r["bbox_mm"][:2]
    return [{"mode": "offset", "path": [[x0 + at[0], y0 + at[1]]], "radius_mm": R, "hardness_permille": 300, "dz_mm": dz}]
def prep():
    import drive
    W.mkdir(parents=True, exist_ok=True)
    rp = drive.make(D, SRC, "bump15", strokes())
    print(rp)
def verify():
    from compiler.ops import release_diff as RD, sculpt as SC
    from compiler.real import pipeline_real as PR
    r = lambda o: sorted((W / o / "releases").iterdir())[0]
    region = json.loads((WR / "bump15.region.json").read_text())
    conv = PR.make_converter(region)
    ops = [dict(o, id=f"t{i:04d}", op="terrain.sculpt") for i, o in enumerate(strokes())]
    t = time.time()
    res = RD.verify(r("out_b0"), r("out_b1"), conv, ops, region["params"])      # TERRAIN-3: cell and reach come from the pinned params
    print("verify wall %.1f s" % (time.time() - t))
    a, b = RD.Release(r("out_b0")), RD.Release(r("out_b1"))
    deltas = RD.diff(a, b)
    sup = RD.support_local(conv, b.frame, SC.support_polygon(ops), 0.0)      # (slack-shrunk by 0: only for the distance printout)
    import shapely
    rows = []
    for d in deltas:
        pts = d.moved_xy if len(d.moved_xy) else d.all_xy
        dist = float(shapely.distance(sup, shapely.points(pts)).max()) if len(pts) else -1
        rows.append((d.cls, d.key[:24], round(dist, 1), bool(d.topo), list(d.artefacts)))
    cen = None
    out = {"ok": res["ok"], "features": res["features"], "changed": res["changed"], "by_class": res["by_class"], "violations": res["violations"][:5],
           "farthest_moved_vertex_from_support_m": max(x[2] for x in rows), "topology_changes": [x[:2] for x in rows if x[3]],
           "unchanged_but_within_support": None}
    # features that touch the support but did not change
    ch = {(d.cls, d.key) for d in deltas}
    un = [k for k, f in b.feats.items() if k not in ch and len(f["enu"]) and shapely.intersects(sup, shapely.multipoints(f["enu"][:, :2]))]
    out["unchanged_with_a_vertex_inside_support"] = len(un)
    out["glb_nodes_identical"] = sum(1 for k in b.glb if k in a.glb and not RD._glb_diff(a.glb[k], b.glb[k])[0]); out["glb_nodes"] = len(b.glb)
    print(json.dumps(out, indent=1, default=str)); print(json.dumps(sorted(rows, key=lambda x: -x[2])[:8]))
if __name__ == "__main__":
    {"prep": prep, "verify": verify}[sys.argv[1]]()
