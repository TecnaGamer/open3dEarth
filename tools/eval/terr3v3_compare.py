"""TERR-3-V3 evaluation (read only): corridor release vs a baseline release, ALL-CLASS headline (R-TERR3V2 finding 6).

usage: PYTHONPATH=<code> python -I -B tools/eval/terr3v3_compare.py --region <region json> --new <release> --base <release>
       [--new-validate R --base-validate R] [--terr3a <terr3a_ber.json>] --out <dir>
Re-plans the stretches through the scene's own level-0 setup and judged planner (deterministic), then measures on the
shipped meshes (validator scene loader; grade = |gradient|, validator definition; attribution by triangle centroid).
Headline = up-facing area over grade 0.15 across ALL classes (city-wide and inside the treated zones): narrowing can
move steep area from the drivable class to terrain/footway without removing it, so drivable-only over-limit area is
secondary, and the drivable reduction not matched by an all-class reduction is reported as reclassification.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import shapely
import shapely.ops

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))          # repo root (works under python -I)

LIM = 0.15


def _r(x):
    return round(float(x), 2)


def headline(base: dict, new: dict) -> dict:
    """base / new: {"ar": triangle xy area, "g": grade, "drv": drivable mask} over the same domain (city or zones)."""
    def s(T, m):
        return float(T["ar"][m].sum())
    ab, an = s(base, base["g"] > LIM), s(new, new["g"] > LIM)
    db, dn = s(base, base["drv"] & (base["g"] > LIM)), s(new, new["drv"] & (new["g"] > LIM))
    return {"metric": "all_class_over_0.15_m2", "base": _r(ab), "new": _r(an), "delta": _r(an - ab),
            "secondary": {"drivable_over_0.15_m2": {"base": _r(db), "new": _r(dn), "delta": _r(dn - db)},
                          "drivable_m2": {"base": _r(s(base, base["drv"])), "new": _r(s(new, new["drv"])),
                                          "delta": _r(s(new, new["drv"]) - s(base, base["drv"]))},
                          "reclassified_out_of_drivable_over_0.15_m2": _r(max(0.0, (db - dn) - (ab - an)))}}


def plan(region_path, data_root):
    from compiler.real import scene_no, corridor_v1
    from compiler.real.scene import SceneBuilder
    r = json.loads(Path(region_path).read_bytes())
    b = scene_no.NorwaySceneBuilder(r, data_root)
    b.load(); b.build_ground(); b.build_decks(); b.build_tunnels(); b.build_roads(); b.build_piers()   # noqa: E702
    cands = b.level0_setup()
    _, cf, rep = corridor_v1.plan(b, cands, lambda x, y: SceneBuilder.ground_z(b, x, y))
    return cf, rep


def main():
    from terr3v1_compare import to_enu, valcmp, zone_eval
    from terr3v2_compare import tri_table, area_in, citywide, prov_audit
    from compiler.validate import artifacts as A
    from compiler.validate import sources as SRC
    from compiler.validate.policy import DRIVABLE
    ap = argparse.ArgumentParser()
    ap.add_argument("--region", required=True)
    ap.add_argument("--new", required=True)
    ap.add_argument("--base", required=True)
    ap.add_argument("--new-validate")
    ap.add_argument("--base-validate")
    ap.add_argument("--also", nargs="*", default=[], help="tag=release: further releases, city-wide headline vs base")
    ap.add_argument("--data-root", default="/home/tecnagamer/open3dearth-data")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    cf, rep = plan(a.region, a.data_root)
    st = cf.stretches
    R = {"plan": {k: rep.get(k) for k in ("treated_mm", "inferred_treated_mm", "rejected_mm", "inferred_part_mm",
                                          "car_part_mm", "inferred_width_segments", "inferred_applied_segments",
                                          "eligible_width_segments", "v2", "judge")},
         "dg_register": rep.get("dg_register", []), "stretches": rep["stretches"]}
    ev = {s.key: s.info.get("width_evidence", "OBSERVED") for s in st}
    scenes, T, geo = {}, {}, {}
    for tag, rel in (("base", Path(a.base)), ("new", Path(a.new))):
        man = json.loads((rel / "manifest.json").read_bytes())
        to = SRC.ToFrame(man["frame"]["record"], "EPSG:25833")
        sc = A.load_scene(rel, {}, check_products=False)
        scenes[tag], T[tag] = sc, tri_table(sc)
        if tag == "new":
            geo = {s.key: dict(zone=to_enu(to, s.zone), plat=to_enu(to, s.platform()), core=to_enu(to, s.core)) for s in st}
    R["headline_citywide"] = headline(T["base"], T["new"])
    R["citywide"] = {tag: citywide(T[tag]) for tag in ("base", "new")}
    for spec in a.also:                         # e.g. before=<release compiled by the previous code>
        tag, rel = spec.split("=", 1)
        Ta = tri_table(A.load_scene(Path(rel), {}, check_products=False))
        R.setdefault("headline_citywide_also", {})[tag] = headline(T["base"], Ta)
    R["treated"] = {}
    for e in ("ALL", "OBSERVED", "INFERRED"):
        ks = [k for k in sorted(geo) if e == "ALL" or ev[k] == e]
        if not ks:
            continue
        u = shapely.union_all([geo[k]["zone"] for k in ks])
        shapely.prepare(u)
        sub = {}
        for tag in ("base", "new"):
            m = shapely.contains_xy(u, T[tag]["cen"][:, 0], T[tag]["cen"][:, 1])
            sub[tag] = {x: T[tag][x][m] for x in ("ar", "g", "drv")}
        R["treated"][e] = {"stretches": len(ks), "metres": round(sum(geo[k]["core"].length for k in ks), 1),
                           "headline_zone": headline(sub["base"], sub["new"])}
        if e != "ALL":
            z = [geo[k]["zone"] for k in ks]
            p = [geo[k]["plat"] for k in ks]
            c = [geo[k]["core"] for k in ks]
            for tag in ("base", "new"):
                R["treated"][e][tag] = {"zone": area_in(T[tag], z),
                                        "platform_drivable": zone_eval(scenes[tag], p, c, DRIVABLE)}
    R["provenance_audit_vertex_in_zone"] = prov_audit(scenes["new"], [geo[k]["zone"] for k in sorted(geo)])
    if a.new_validate and a.base_validate:
        R["validators_new_vs_base"] = [r for r in valcmp(a.new_validate, a.base_validate)
                                       if r["status_old"] != r["status_new"] or r["n_old"] != r["n_new"] or r["measured_changed"]]
    (out / "terr3v3_compare.json").write_text(json.dumps(R, indent=1, sort_keys=True, ensure_ascii=False) + "\n")
    print(json.dumps({"plan": R["plan"], "headline_citywide": R["headline_citywide"],
                      "headline_citywide_also": R.get("headline_citywide_also"),
                      "treated": {e: {k: v for k, v in d.items() if k in ("stretches", "metres", "headline_zone")}
                                  for e, d in R["treated"].items()}}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
