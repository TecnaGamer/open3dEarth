"""TERR-3-V1 evaluation (read only): grade / crossfall of the delivered mesh on the treated corridor area, opt-in release
vs a baseline release, plus validator subcheck comparison.

usage: PYTHONPATH=<code> python -I -B tools/eval/terr3v1_compare.py --region <terr3v1 region json> --v1 <release>
       --base <release> [--base-validate <report> --v1-validate <report>] --out <dir>
The treated stretches are re-planned with the same code and inputs (corridor_v1.plan is deterministic and cheap); the
platform (|t| <= hw) and ring polygons are built in EPSG:25833, densified to 0.25 m and mapped into the release ENU frame.
Triangles are attributed by centroid. Grade = |gradient| of the triangle plane (validator definition, tan);
longitudinal / crossfall = gradient projected on the local core tangent / normal.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import shapely

from compiler.validate import artifacts as A
from compiler.validate import sources as SRC
from compiler.validate.geometry import area_xy
from compiler.validate.policy import DEFAULT_POLICY as POL, DRIVABLE

EDGES = [0, 0.02, 0.05, 0.10, 0.15, 0.25, 0.5, 1, 1e9]


def plan(region_path, data_root):
    from compiler.real import scene_no, corridor_v1
    from compiler.real.scene import SceneBuilder
    r = json.loads(Path(region_path).read_bytes())
    b = scene_no.NorwaySceneBuilder(r, data_root)
    b.load(); b.build_ground(); b.build_decks(); b.build_tunnels(); b.build_roads(); b.build_piers()
    cands = b.cut_cands + b.pier_cands + b.building_cands() + b.road_cands + b.water_cands()
    _, cf, rep = corridor_v1.plan(b, cands, lambda x, y: SceneBuilder.ground_z(b, x, y))
    return cf.stretches, rep


def to_enu(to, geom):
    g = shapely.segmentize(geom, 0.25)

    def f(c):
        e = to.enu(c[:, 0], c[:, 1])
        return e[:, :2]
    return shapely.transform(g, f)


def wq(v, w, q):
    if not len(v):
        return None
    o = np.argsort(v)
    c = np.cumsum(w[o]) / w.sum()
    return float(v[o][min(np.searchsorted(c, q), len(v) - 1)])


def stats(g, ar):
    if not len(g):
        return {"area_m2": 0.0}
    h = []
    for lo, hi in zip(EDGES[:-1], EDGES[1:]):
        m = (g >= lo) & (g < hi)
        h.append({"bin": f"{lo:g}-{hi:g}" if hi < 1e8 else f">={lo:g}", "area_m2": round(float(ar[m].sum()), 2),
                  "pct": round(100 * float(ar[m].sum() / ar.sum()), 2)})
    return {"area_m2": round(float(ar.sum()), 2), "triangles": int(len(g)), "p50": wq(g, ar, 0.5), "p95": wq(g, ar, 0.95),
            "max": float(g.max()), "area_over_0.15_m2": round(float(ar[g > 0.15].sum()), 2),
            "area_over_1_m2": round(float(ar[g > 1.0].sum()), 2), "histogram": h}


def zone_eval(sc, polys, cores, classes):
    a, b, _ = sc.planes()
    up = sc.up_mask(POL)
    t = np.flatnonzero(up & np.isin(sc.cls[sc.S], list(classes)))
    cen = sc.P[t][:, :, :2].mean(1)
    out = {"grade": [], "long": [], "cross": [], "area": []}
    for poly, core in zip(polys, cores):
        shapely.prepare(poly)
        m = shapely.contains_xy(poly, cen[:, 0], cen[:, 1])
        k = t[m]
        if not len(k):
            continue
        c = shapely.get_coordinates(core)
        cum = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(c, axis=0).T))])
        s = shapely.line_locate_point(core, shapely.points(cen[m]))
        i = np.clip(np.searchsorted(cum, s, side="right") - 1, 0, len(c) - 2)
        tg = c[i + 1] - c[i]
        tg /= np.hypot(tg[:, 0], tg[:, 1])[:, None]
        ga, gb = a[k], b[k]
        out["grade"].append(np.hypot(ga, gb))
        out["long"].append(np.abs(ga * tg[:, 0] + gb * tg[:, 1]))
        out["cross"].append(np.abs(-ga * tg[:, 1] + gb * tg[:, 0]))
        out["area"].append(area_xy(sc, k))
    if not out["area"]:
        return {}
    ar = np.concatenate(out["area"])
    return {k: stats(np.concatenate(out[k]), ar) for k in ("grade", "long", "cross")}


def leaves(d, p=""):
    if isinstance(d, dict):
        for k, v in d.items():
            yield from leaves(v, f"{p}.{k}" if p else k)
    elif isinstance(d, (int, float)) and not isinstance(d, bool):
        yield p, float(d)


def valcmp(new_p, old_p):
    def load(p):
        r = json.loads(Path(p).read_bytes())
        return {s["id"]: s for ch in r["checks"] for s in ch.get("subchecks", [])}
    n, o = load(new_p), load(old_p)
    rows = []
    for k in sorted(set(n) | set(o)):
        a, b = o.get(k, {}), n.get(k, {})
        d = {"id": k, "status_old": a.get("status"), "status_new": b.get("status"), "n_old": a.get("n_findings"),
             "n_new": b.get("n_findings")}
        lo, ln = dict(leaves(a.get("measured", {}))), dict(leaves(b.get("measured", {})))
        d["measured_changed"] = {m: [lo.get(m), ln.get(m)] for m in sorted(set(lo) | set(ln))
                                 if lo.get(m) is None or ln.get(m) is None or abs(lo[m] - ln[m]) > 1e-9 * max(1.0, abs(lo[m]))}
        rows.append(d)
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--region", required=True)
    ap.add_argument("--v1", required=True)
    ap.add_argument("--base", required=True)
    ap.add_argument("--v1-validate")
    ap.add_argument("--base-validate")
    ap.add_argument("--data-root", default="/home/tecnagamer/open3dearth-data")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    st, rep = plan(a.region, a.data_root)
    R = {"stretches": len(st), "treated_mm": rep["treated_mm"], "rejected_mm": rep["rejected_mm"], "plan": rep}
    for tag, rel in (("base", Path(a.base)), ("v1", Path(a.v1))):
        man = json.loads((rel / "manifest.json").read_bytes())
        to = SRC.ToFrame(man["frame"]["record"], "EPSG:25833")
        sc = A.load_scene(rel, {}, check_products=False)
        plat = [to_enu(to, s.platform()) for s in st]
        ring = [to_enu(to, shapely.difference(s.zone, s.platform())) for s in st]
        cores = [to_enu(to, s.core) for s in st]
        R[tag] = {"platform_drivable": zone_eval(sc, plat, cores, DRIVABLE),
                  "ring_all_up_classes": zone_eval(sc, ring, cores, set(sc.cls.tolist()))}
    if a.v1_validate and a.base_validate:
        R["validators_v1_vs_base"] = valcmp(a.v1_validate, a.base_validate)
    (out / "terr3v1_compare.json").write_text(json.dumps(R, indent=1, sort_keys=True) + "\n")
    print(json.dumps({k: R[k] for k in ("stretches", "treated_mm", "rejected_mm")}))
    for tag in ("base", "v1"):
        for z in ("platform_drivable", "ring_all_up_classes"):
            for comp in ("grade", "long", "cross"):
                s = R[tag][z].get(comp, {})
                print(tag, z, comp, {k: (round(v, 4) if isinstance(v, float) else v) for k, v in s.items() if k != "histogram"})


if __name__ == "__main__":
    sys.exit(main())
