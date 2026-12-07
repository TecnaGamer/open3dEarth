"""TERR-3-V2 evaluation (read only): INFERRED-width corridor experiment vs a baseline release.

usage: PYTHONPATH=<code> python -I -B tools/eval/terr3v2_compare.py --region <region json> --new <release>
       --base <release> [--new-validate R --base-validate R --reg4-validate R] [--terr3a <terr3a_ber.json>] --out <dir>
Re-plans the stretches with the same code and inputs (corridor_v1.plan is deterministic), then measures on the shipped
meshes (validator scene loader; grade = |gradient| = tan, validator definition; attribution by triangle centroid):
- per evidence class (OBSERVED / INFERRED) and zone part (platform |t| <= hw, ring, whole zone): drivable area, area over
  0.15 and over 1.0, grade / longitudinal / crossfall quantiles, base vs new; all up-facing classes as well (the slope that
  leaves the drivable class is not hidden);
- city-wide drivable and all-class over-limit area;
- clusters: 15 m cells of over-limit drivable triangles in the BASE release (terr3a definition), base vs new over-limit
  area on the same cells, treated metres in the cells, the terr3a taxonomy of the matched cluster;
- provenance audit (R-TERR3V1 blocker 3): features with a vertex inside a zone must carry a corridor z_rule;
- validator subchecks new vs base and new vs reg4.
"""
from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path

import numpy as np
import shapely
import shapely.ops

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))          # repo root (works under python -I)
from terr3v1_compare import EDGES, plan, stats, to_enu, valcmp, zone_eval   # noqa: E402

from compiler.validate import artifacts as A                                 # noqa: E402
from compiler.validate import sources as SRC                                 # noqa: E402
from compiler.validate.geometry import area_xy                               # noqa: E402
from compiler.validate.policy import DEFAULT_POLICY as POL, DRIVABLE         # noqa: E402

CELL = 15.0
LIM = POL.drivable_grade_max if hasattr(POL, "drivable_grade_max") else 0.15


def tri_table(sc):
    a, b, _ = sc.planes()
    up = sc.up_mask(POL)
    t = np.flatnonzero(up)
    return dict(t=t, g=np.hypot(a[t], b[t]), ar=area_xy(sc, t), cen=sc.P[t][:, :, :2].mean(1),
                drv=np.isin(sc.cls[sc.S[t]], list(DRIVABLE)), cls=sc.cls[sc.S[t]])


def area_in(T, polys, mask=None):
    """drivable / all-class area and over-limit area of triangles whose centroid lies in the union of polys."""
    if not polys:
        return {}
    u = shapely.union_all(polys)
    shapely.prepare(u)
    m = shapely.contains_xy(u, T["cen"][:, 0], T["cen"][:, 1])
    if mask is not None:
        m &= mask
    d, g, ar = T["drv"], T["g"], T["ar"]
    r = lambda x: round(float(x), 2)                                         # noqa: E731
    return {"drivable_m2": r(ar[m & d].sum()), "drivable_over_0.15_m2": r(ar[m & d & (g > LIM)].sum()),
            "drivable_over_1_m2": r(ar[m & d & (g > 1.0)].sum()), "all_m2": r(ar[m].sum()),
            "all_over_0.15_m2": r(ar[m & (g > LIM)].sum()), "all_over_1_m2": r(ar[m & (g > 1.0)].sum()),
            "by_class_m2": {str(c): r(ar[m & (T["cls"] == c)].sum()) for c in sorted(set(T["cls"][m].tolist()))}}


def citywide(T):
    d, g, ar = T["drv"], T["g"], T["ar"]
    r = lambda x: round(float(x), 2)                                         # noqa: E731
    return {"drivable_m2": r(ar[d].sum()), "drivable_over_0.15_m2": r(ar[d & (g > LIM)].sum()),
            "drivable_over_1_m2": r(ar[d & (g > 1.0)].sum()), "all_up_m2": r(ar.sum()),
            "all_over_0.15_m2": r(ar[g > LIM].sum()), "all_over_1_m2": r(ar[g > 1.0].sum())}


def clusters(T):
    over = T["drv"] & (T["g"] > LIM)
    oi = np.flatnonzero(over)
    cx = np.floor(T["cen"][oi, 0] / CELL).astype(int)
    cy = np.floor(T["cen"][oi, 1] / CELL).astype(int)
    cells = collections.defaultdict(list)
    for k, c in enumerate(zip(cx.tolist(), cy.tolist())):
        cells[c].append(k)
    par = {c: c for c in cells}

    def find(c):
        while par[c] != c:
            par[c] = par[par[c]]
            c = par[c]
        return c
    for (x, y) in sorted(cells):
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                n = (x + dx, y + dy)
                if n in cells:
                    ra, rb = find((x, y)), find(n)
                    if ra != rb:
                        par[max(ra, rb)] = min(ra, rb)
    comp = collections.defaultdict(list)
    for c in cells:
        comp[find(c)].append(c)
    out = []
    for cs in comp.values():
        ks = [k for c in cs for k in cells[c]]
        area = float(T["ar"][oi[ks]].sum())
        cen = (T["cen"][oi[ks]] * T["ar"][oi[ks], None]).sum(0) / area
        out.append(dict(cells=sorted(cs), area=area, cx=float(cen[0]), cy=float(cen[1])))
    out.sort(key=lambda c: (-c["area"], c["cells"][0]))
    return out


def cells_mask(T, cells):
    cs = set(map(tuple, cells))
    cx = np.floor(T["cen"][:, 0] / CELL).astype(int)
    cy = np.floor(T["cen"][:, 1] / CELL).astype(int)
    return np.array([(a, b) in cs for a, b in zip(cx.tolist(), cy.tolist())], bool)


def cells_poly(cells):
    return shapely.union_all([shapely.box(x * CELL, y * CELL, (x + 1) * CELL, (y + 1) * CELL) for x, y in cells])


def prov_audit(sc, zones_enu):
    u_in = shapely.union_all([shapely.buffer(z, -0.05) for z in zones_enu]) if zones_enu else shapely.Polygon()
    u_out = shapely.union_all([shapely.buffer(z, 0.05) for z in zones_enu]) if zones_enu else shapely.Polygon()
    shapely.prepare(u_in)
    shapely.prepare(u_out)
    missing, labelled, ok, stray = [], 0, 0, []
    for i in range(len(sc.fids)):
        zr = str(sc.attrs[i].get("z_rule") or "")
        lab = "corridor" in zr
        labelled += lab
        k = np.flatnonzero(sc.S == i)
        if not len(k):
            continue
        v = sc.P[k].reshape(-1, 3)
        inside = bool(shapely.contains_xy(u_in, v[:, 0], v[:, 1]).any())
        near = bool(shapely.contains_xy(u_out, v[:, 0], v[:, 1]).any())
        if inside and not lab:
            missing.append([sc.fids[i], str(sc.cls[i]), zr])
        elif inside:
            ok += 1
        if lab and not near:
            stray.append([sc.fids[i], str(sc.cls[i]), zr])
    return {"features_in_zone_labelled": ok, "features_in_zone_unlabelled": missing, "labelled_total": labelled,
            "labelled_without_vertex_in_zone": stray}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--region", required=True)
    ap.add_argument("--new", required=True)
    ap.add_argument("--base", required=True)
    ap.add_argument("--new-validate")
    ap.add_argument("--base-validate")
    ap.add_argument("--reg4-validate")
    ap.add_argument("--terr3a")
    ap.add_argument("--top", type=int, default=15)
    ap.add_argument("--data-root", default="/home/tecnagamer/open3dearth-data")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    st, rep = plan(a.region, a.data_root)
    R = {"plan": {k: rep.get(k) for k in ("treated_mm", "inferred_treated_mm", "rejected_mm", "inferred_part_mm",
                                          "car_part_mm", "inferred_width_segments", "inferred_applied_segments",
                                          "eligible_width_segments", "v2")},
         "dg_register": rep.get("dg_register", []), "stretches": rep["stretches"],
         "inferred_rejected_by_street_mm": rep.get("inferred_rejected_by_street_mm", {})}
    ev = {s.key: s.info.get("width_evidence", "OBSERVED") for s in st}
    scenes, T, geo = {}, {}, {}
    for tag, rel in (("base", Path(a.base)), ("new", Path(a.new))):
        man = json.loads((rel / "manifest.json").read_bytes())
        to = SRC.ToFrame(man["frame"]["record"], "EPSG:25833")
        sc = A.load_scene(rel, {}, check_products=False)
        scenes[tag], T[tag] = sc, tri_table(sc)
        if tag == "new":
            geo = {s.key: dict(zone=to_enu(to, s.zone), plat=to_enu(to, s.platform()), core=to_enu(to, s.core),
                               inner=to_enu(to, shapely.buffer(shapely.ops.substring(s.core, s.taper, s.core.length - s.taper),
                                                               s.hw + s.rw, cap_style="flat", join_style="mitre")))
                   for s in st}
    R["treated"] = {}
    for e in ("OBSERVED", "INFERRED"):
        ks = [k for k in sorted(geo) if ev[k] == e]
        if not ks:
            continue
        z = [geo[k]["zone"] for k in ks]
        p = [geo[k]["plat"] for k in ks]
        c = [geo[k]["core"] for k in ks]
        R["treated"][e] = {"stretches": len(ks), "metres": round(sum(g.length for g in c), 1)}
        for tag in ("base", "new"):
            sc = scenes[tag]
            R["treated"][e][tag] = {"zone": area_in(T[tag], z), "full_weight_zone": area_in(T[tag], [geo[k]["inner"] for k in ks]),
                                    "platform_drivable": zone_eval(sc, p, c, DRIVABLE),
                                    "ring_all_up_classes": zone_eval(sc, [shapely.difference(zz, pp) for zz, pp in zip(z, p)],
                                                                     c, set(sc.cls.tolist()))}
    R["citywide"] = {tag: citywide(T[tag]) for tag in ("base", "new")}
    cl = clusters(T["base"])
    t3 = json.loads(Path(a.terr3a).read_bytes())["clusters"] if a.terr3a else []
    rows = []
    for rank, c in enumerate(cl[:a.top], 1):
        poly = cells_poly(c["cells"])
        mb, mn = cells_mask(T["base"], c["cells"]), cells_mask(T["new"], c["cells"])
        row = {"rank": rank, "cx": round(c["cx"], 1), "cy": round(c["cy"], 1), "base_over_m2": round(c["area"], 1),
               "new_over_m2": round(float(T["new"]["ar"][mn & T["new"]["drv"] & (T["new"]["g"] > LIM)].sum()), 1),
               "base_drivable_m2": round(float(T["base"]["ar"][mb & T["base"]["drv"]].sum()), 1),
               "new_drivable_m2": round(float(T["new"]["ar"][mn & T["new"]["drv"]].sum()), 1),
               "new_all_over_m2": round(float(T["new"]["ar"][mn & (T["new"]["g"] > LIM)].sum()), 1),
               "base_all_over_m2": round(float(T["base"]["ar"][mb & (T["base"]["g"] > LIM)].sum()), 1)}
        for e in ("OBSERVED", "INFERRED"):
            row[f"treated_m_{e}"] = round(sum(shapely.intersection(geo[k]["core"], poly).length
                                              for k in geo if ev[k] == e), 1)
        if t3:
            m = min(t3, key=lambda q: (q["cx"] - c["cx"]) ** 2 + (q["cy"] - c["cy"]) ** 2)
            if abs(m["over_area"] - c["area"]) < 0.02 * c["area"] + 1:
                row["terr3a"] = {"rank": m["rank"], "streets": m["streets"], "tax": {k: round(v, 1) for k, v in m["tax"].items()}}
        rows.append(row)
    R["clusters"] = rows
    R["provenance_audit"] = prov_audit(scenes["new"], [geo[k]["zone"] for k in sorted(geo)])
    if a.new_validate and a.base_validate:
        R["validators_new_vs_base"] = [r for r in valcmp(a.new_validate, a.base_validate)
                                       if r["status_old"] != r["status_new"] or r["n_old"] != r["n_new"] or r["measured_changed"]]
    if a.new_validate and a.reg4_validate:
        R["validators_new_vs_reg4"] = [r for r in valcmp(a.new_validate, a.reg4_validate)
                                       if r["status_old"] != r["status_new"] or r["n_old"] != r["n_new"] or r["measured_changed"]]
    (out / "terr3v2_compare.json").write_text(json.dumps(R, indent=1, sort_keys=True, ensure_ascii=False) + "\n")
    print(json.dumps({"plan": R["plan"], "treated": {e: {k: v for k, v in d.items() if k in ("stretches", "metres")}
                                                     for e, d in R["treated"].items()},
                      "citywide": R["citywide"]}, ensure_ascii=False))


if __name__ == "__main__":
    sys.exit(main())
