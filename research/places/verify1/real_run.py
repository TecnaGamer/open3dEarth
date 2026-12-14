"""VERIFY-2 real-data driver (scratch): Fells sculpt releases built earlier by TERRAIN-1/5 (out_b0 = layer-free, out_t5_flat6 = 6 m stroke).
usage: python -B real_run.py <name>   name in {b1, t5_flat6, t5_flata, t5_flatb}. Delta is declared from the STROKE + margin (cause), via the same
helpers the old gate used for the support polygon; the verifier itself never sees the stroke."""
import glob, json, sys, time
from pathlib import Path
import numpy as np
REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO)); sys.path.insert(0, str(REPO / "research/places/terrain1"))
from compiler.verify import compare as C, release as R, delta as D
D_ = Path("/home/tecnagamer/open3dearth-data")
W = D_ / "terrain1fells"
rp = lambda o: glob.glob(str(W / o / "releases" / "*"))[0]
REL = {"bump15": "out_b1", "flat6": "out_t5_flat6", "flata": "out_t5_flata", "flatb": "out_t5_flatb"}


def delta_for(name, margin_m=8.33, tol_um=500):
    from compiler.ops import release_diff as RD, sculpt as SC
    from compiler.real import pipeline_real as PR
    region = json.loads((W / "bump15.region.json").read_text())
    conv = PR.make_converter(region)
    lines = (D_ / "terrain1" / f"{name}.ops.jsonl").read_text().splitlines()[1:]
    ops = [json.loads(l) for l in lines]
    rel0 = R.load_release(rp("out_b0"))
    from compiler.coordinates import LocalFrame
    fr = LocalFrame.from_record(rel0.frame_record)
    poly = RD.support_local(conv, fr, SC.support_polygon(ops), margin_m)
    pts = [[int(round(x * 1000)), int(round(y * 1000))] for x, y in list(poly.exterior.coords)[:-1]]
    from compiler.real import terrain as T
    from compiler.verify import recipe
    ent = D.Entry({"classes": list(SC.GROUND_CLASSES), "polygon_mm": pts}, (), "L-ZONLY",
                  {"region_mm": pts, "classes": list(SC.GROUND_CLASSES), "tol_um": tol_um, "attrs": sorted(T.HEIGHT_DERIVED), "attr_kinds": dict(sorted(T.HEIGHT_DERIVED.items()))})
    der = D.Entry({"report": "ownership.json"}, (), "L-DERIVED-OWN", {})
    m1 = json.loads((Path(rp(REL[name])) / "manifest.json").read_bytes())
    layer = [i["digest"] for i in m1["inputs"] if i["name"] == "ops"][0]          # VERIFY-5 H3: the Delta is bound to the layered build's ops input
    return D.Delta(layer, recipe.digest(), {"name": "test", "version": "1", "closure_digest": "n/a"}, [ent, der], "none")


if __name__ == "__main__":
    name = sys.argv[1]
    dl = delta_for(name)
    t = time.time()
    v = C.verify(rp("out_b0"), rp(REL[name]), dl)
    print(name, v.status, "wall %.1f s (load %.1f)" % (time.time() - t, v.load_s))
    print(json.dumps({k: v.stats[k] for k in ("records", "changed", "covered_changed", "manifest_free_changed")}))
    print(json.dumps({p: s for p, s in v.stats["per_product"].items() if s["changed"]}))
    byc = {}
    for x in v.violations:
        byc.setdefault((x.code, x.product), []).append(x)
    for k, l in sorted(byc.items()):
        print(k, len(l), l[0].owner[1:2], l[0].field[:60], l[0].detail[:200])
