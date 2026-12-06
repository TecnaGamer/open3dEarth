#!/usr/bin/env python3
"""TERR-3-W: how much of the Bergen slice road network carries an OBSERVED NVDB carriageway width.

Run:  nice -n 19 $PY -I -B tools/eval/nvdb_width_coverage.py --width-dir <dir from tools/acquire/nvdb_width.py>
        --release <release dir (reg3/ber/releases/a538dbd8...)> --terr3a <out/terr3a/terr3a_ber.json> --out <scratch dir>
Deterministic, read-only on all inputs, writes only <out>/nvdb_width_coverage.{json,md}. One thread, no network.

Linking (the only mechanism): NVDB linear referencing. A road feature of the release owns one NVDB road segment
(external key no.nvdb.vegnett = segment `referanse`, with veglenkesekvensid and positions [s0, s1] in the raw segment file
that is digest-bound to the release). A width object (types 838 / 583) has `lokasjon.stedfestinger` = intervals
[a0, a1] on veglenkesekvenser. Overlap on the same veglenkesekvensid gives a covered interval of the segment. Positions are
normalised 0..1 along the whole veglenkesekvens; the covered LENGTH of a segment is taken as proportional to position
overlap (linear interpolation, DEDUCED: the error is bounded by the within-segment non-uniformity of the normalisation, none
if the segment is fully covered). Several objects covering the same position are averaged (equal weight) per elementary
piece; the segment value is the length-weighted mean over covered pieces (min / max kept).
Direction and lane (`kjorefelt`) of the stedfesting are not used: all width objects in the slice are registered for the
whole road (checked: see `stedfesting_lane_lists`).
Quantities (attribute ids verified from datakatalog_vegobjekttype_*.json in the acquisition directory):
  838: Kjorebanebredde 9800, Dekkebredde 9537, Vegbredde 9797      583: Kjorebanebredde 5556, Dekkebredde 5555, Vegbredde totalt 5264
Evidence labels in the markdown: LOCAL-MEASURED (computed here from the files named), DEDUCED, PUBLISHED (NVDB definitions).
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import shapely

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from compiler.validate import artifacts as A   # noqa: E402

BBOX = (-31670.0, 6733100.0, -30670.0, 6734100.0)
DEFAULT_W = 6.5
Q = {  # name -> (type, attribute id)
    "838_kjorebane": (838, 9800), "838_dekke": (838, 9537), "838_veg": (838, 9797),
    "583_kjorebane": (583, 5556), "583_dekke": (583, 5555), "583_veg": (583, 5264),
}
CARRIAGEWAY = ("838_kjorebane", "583_kjorebane")
CAT_NAME = {"E": "state (Europaveg)", "R": "state (Riksveg)", "F": "county (Fylkesveg)", "K": "municipal (Kommunal veg)",
            "P": "private", "S": "forest/other"}


def md(rows, head):
    out = ["| " + " | ".join(head) + " |", "|" + "|".join("---" for _ in head) + "|"]
    out += ["| " + " | ".join(str(x) for x in r) + " |" for r in rows]
    return "\n".join(out)


def wq(vals, w, q):
    """weighted quantile (step definition); vals, w numpy arrays"""
    o = np.argsort(vals, kind="stable")
    v, ww = vals[o], w[o]
    c = np.cumsum(ww) / ww.sum()
    return float(v[min(np.searchsorted(c, q, side="left"), len(v) - 1)])


def sha256(p):
    h = hashlib.sha256()
    h.update(Path(p).read_bytes())
    return h.hexdigest()


def load_objects(wdir):
    objs = {}
    for ty in (583, 838):
        d = json.loads((wdir / f"vegobjekter_{ty}.json").read_bytes())
        lst = []
        for o in d["objekter"]:
            if (o.get("metadata") or {}).get("sluttdato"):
                continue
            eg = {e["id"]: e.get("verdi") for e in o.get("egenskaper", [])}
            loc = o.get("lokasjon", {})
            vs = loc.get("vegsystemreferanser") or [{}]
            cat = ((vs[0].get("vegsystem") or {}).get("vegkategori")) or "?"
            lst.append({"id": o["id"], "start": (o.get("metadata") or {}).get("startdato", ""), "eg": eg, "cat": cat,
                        "short": (vs[0].get("kortform") or ""), "len": loc.get("lengde", 0.0),
                        "sted": [(int(s["veglenkesekvensid"]), float(s["startposisjon"]), float(s["sluttposisjon"]), tuple(s.get("kjørefelt") or []))
                                 for s in loc.get("stedfestinger", [])]})
        objs[ty] = lst
    return objs


def seg_cover(seg, intervals):
    """seg=(vlsid, s0, s1, length_m); intervals list of (a0, a1, val) on the same vlsid -> (covered_len, mean, min, max)."""
    _, s0, s1, L = seg
    pts = sorted({s0, s1} | {min(max(x, s0), s1) for a0, a1, _ in intervals for x in (a0, a1)})
    cl = tot = 0.0
    lo, hi = np.inf, -np.inf
    for b0, b1 in zip(pts[:-1], pts[1:]):
        if b1 - b0 <= 1e-12:
            continue
        vs = [v for a0, a1, v in intervals if a0 <= b0 + 1e-12 and a1 >= b1 - 1e-12]
        if not vs:
            continue
        pl = (b1 - b0) / (s1 - s0) * L
        m = float(np.mean(vs))
        cl += pl
        tot += pl * m
        lo, hi = min(lo, m), max(hi, m)
    return (cl, tot / cl, lo, hi) if cl > 0 else (0.0, None, None, None)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--width-dir", required=True)
    ap.add_argument("--release", required=True)
    ap.add_argument("--terr3a", required=True)
    ap.add_argument("--segments", default=None, help="raw veglenkesekvenser_segmentert.json (default: data root raw/nvdb/bergen_slice1)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    wdir, rel, out = Path(a.width_dir), Path(a.release), Path(a.out)
    seg_p = Path(a.segments) if a.segments else Path("/home/tecnagamer/open3dearth-data/raw/nvdb/bergen_slice1/veglenkesekvenser_segmentert.json")
    out.mkdir(parents=True, exist_ok=True)
    R = {"inputs": {}}

    man = json.loads((rel / "manifest.json").read_bytes())
    dig = {i["name"]: i["digest"] for i in man["inputs"]}
    R["inputs"]["segments_sha256"] = sha256(seg_p)
    R["inputs"]["segments_match_release_digest"] = ("sha256:" + R["inputs"]["segments_sha256"]) == dig.get("nvdb_vegnett")
    prov = json.loads((wdir / "provenance.json").read_bytes())
    R["inputs"]["width_files"] = {f["file"]: f["sha256"][:16] for f in prov["files"] if f["file"].startswith("vegobjekter_")}
    R["inputs"]["retrieved_utc"] = prov["files"][-1]["requests"][0]["retrieved_utc"]

    objs = load_objects(wdir)
    # ---- Q1 inventory in the slice (all objects whose bbox intersects the slice; not yet linked) -----------------------
    inv = []
    for ty, nm in ((838, "Vegbredde, beregnet"), (583, "Vegbredde, historisk")):
        by = collections.defaultdict(list)
        for o in objs[ty]:
            by[o["cat"]].append(o)
        for cat in sorted(by):
            L = by[cat]
            row = [f"{ty} {nm}", cat, len(L), round(sum(o["len"] for o in L) / 1000, 1)]
            for qn, (t, aid) in Q.items():
                if t == ty:
                    row.append(sum(1 for o in L if o["eg"].get(aid) is not None))
            inv.append((ty, row))
    R["inventory_rows"] = inv
    lane_lists = collections.Counter(s[3] for ty in objs for o in objs[ty] for s in o["sted"])
    R["stedfesting_lane_lists"] = {str(k): v for k, v in lane_lists.items()}

    # ---- road features and their segments -------------------------------------------------------------------------------
    sc = A.load_scene(rel, {}, check_products=False)
    segdoc = {o["referanse"]: o for o in json.loads(seg_p.read_bytes())["objekter"]}
    box = shapely.box(*BBOX)
    terr = json.loads(Path(a.terr3a).read_bytes())
    over = {x["fid"]: x["over"] for x in terr["features_over"]}
    feats = []
    for i, fid in enumerate(sc.fids):
        if sc.cls[i] != "road":
            continue
        ks = [k for s_, k in sc.ext[i] if s_ == "no.nvdb.vegnett"]
        if not ks or ks[0] not in segdoc:
            continue
        o = segdoc[ks[0]]
        at = sc.attrs[i]
        g = shapely.from_wkt(o["geometri"]["wkt"])
        lm = float(shapely.intersection(shapely.force_2d(g), box).length)
        cat = (o["vegsystemreferanse"].get("vegsystem") or {}).get("vegkategori") or "?"
        feats.append({"fid": fid, "ref": ks[0], "vls": int(o["veglenkesekvensid"]), "s0": float(o["startposisjon"]), "s1": float(o["sluttposisjon"]),
                      "len": lm, "seglen": float(o["lengde"]), "cat": cat, "tv": at.get("src_type_veg"), "dn": at.get("src_detaljniva"),
                      "lanes": at.get("src_lanes"), "w": (at.get("width_mm") or 6500) / 1000.0, "wrule": at.get("width_rule"),
                      "street": at.get("src_adresse") or "(no name)", "vsr": at.get("src_vegsystemreferanse"), "over": over.get(fid, 0.0)})
    R["n_road_features"] = len(sc.fids) and sum(1 for c in sc.cls if c == "road")
    R["n_road_features_with_segment"] = len(feats)

    idx = {ty: collections.defaultdict(list) for ty in (583, 838)}
    for ty in (583, 838):
        for o in objs[ty]:
            for v, a0, a1, _ in o["sted"]:
                idx[ty][v].append((a0, a1, o))
    for f in feats:
        f["q"] = {}
        for qn, (ty, aid) in Q.items():
            iv = [(max(a0, 0.0), a1, o["eg"][aid]) for a0, a1, o in idx[ty].get(f["vls"], [])
                  if o["eg"].get(aid) is not None and min(a1, f["s1"]) - max(a0, f["s0"]) > 1e-9]
            cl, m, lo, hi = seg_cover((f["vls"], f["s0"], f["s1"], f["seglen"]), iv)
            f["q"][qn] = {"cov": min(cl / f["seglen"], 1.0) if f["seglen"] else 0.0, "mean": m, "min": lo, "max": hi}
        # which source object ids/dates (carriageway) overlap
        f["objs838"] = sorted({o["id"] for a0, a1, o in idx[838].get(f["vls"], []) if min(a1, f["s1"]) - max(a0, f["s0"]) > 1e-9})
        f["objs583"] = sorted({o["id"] for a0, a1, o in idx[583].get(f["vls"], []) if min(a1, f["s1"]) - max(a0, f["s0"]) > 1e-9})

    def covl(f, qn):
        return f["len"] * f["q"][qn]["cov"]

    def obs_cov(f):          # observed carriageway: 838 first, 583 fills the rest (fallback order, per segment)
        c8, c5 = f["q"]["838_kjorebane"]["cov"], f["q"]["583_kjorebane"]["cov"]
        return min(c8 + (1 - c8) * c5, 1.0)

    def obs_any(f):
        c = 0.0
        for qn in Q:
            c = max(c, f["q"][qn]["cov"])
        return c

    def tab(keyf, title_key, sel=lambda f: True):
        g = collections.defaultdict(list)
        for f in feats:
            if sel(f):
                g[keyf(f)].append(f)
        rows = []
        for k in sorted(g, key=lambda k: -sum(f["len"] for f in g[k])) + []:
            L = g[k]
            tl = sum(f["len"] for f in L)
            pct = lambda fn: f"{100 * sum(fn(f) * f['len'] for f in L) / tl:.1f}"
            ov = sum(f["over"] for f in L)
            ovc = sum(f["over"] for f in L if obs_cov(f) >= 0.5)
            rows.append((k, len(L), f"{tl / 1000:.2f}", pct(lambda f: f["q"]["838_kjorebane"]["cov"]), pct(lambda f: f["q"]["838_dekke"]["cov"]),
                         pct(lambda f: f["q"]["583_kjorebane"]["cov"]), pct(lambda f: f["q"]["583_dekke"]["cov"]),
                         pct(obs_cov), pct(obs_any), f"{ov:.0f}", f"{ovc:.0f}"))
        return rows

    H = ["group", "features", "length km", "% 838 Kjorebane", "% 838 Dekke", "% 583 Kjorebane", "% 583 Dekke", "% observed carriageway (838 else 583)",
         "% any width attr", "over-limit m2", "over-limit m2 on features >=50 % observed carriageway"]
    totrow = tab(lambda f: "ALL road features", "")
    R["tables"] = {
        "all": totrow, "by_category": tab(lambda f: f"{f['cat']} {CAT_NAME.get(f['cat'], '?')}", ""),
        "by_type_veg": tab(lambda f: f["tv"], ""), "by_detaljniva": tab(lambda f: f["dn"], ""),
        "by_category_x_type": tab(lambda f: f"{f['cat']} / {f['tv']}", ""),
    }

    # ---- distributions ------------------------------------------------------------------------------------------------
    def dist(qn, sel=lambda f: True, min_cov=0.5):
        L = [f for f in feats if sel(f) and f["q"][qn]["cov"] >= min_cov]
        if not L:
            return None
        v = np.array([f["q"][qn]["mean"] for f in L])
        w = np.array([f["len"] * f["q"][qn]["cov"] for f in L])
        dw = np.array([f["w"] for f in L])
        return {"features": len(L), "length_km": round(float(w.sum()) / 1000, 2), "median": round(wq(v, w, .5), 2), "p5": round(wq(v, w, .05), 2),
                "p95": round(wq(v, w, .95), 2), "min": round(float(v.min()), 2), "max": round(float(v.max()), 2),
                "n_lt_4": int((v < 4).sum()), "n_gt_6.5": int((v > DEFAULT_W).sum()), "n_lt_default_feature_width": int((v < dw).sum()),
                "median_default_width": round(wq(dw, w, .5), 2), "median_ratio_obs_over_default": round(float(np.median(v / dw)), 2),
                "len_km_lt_4": round(float(w[v < 4].sum()) / 1000, 2), "len_km_gt_6.5": round(float(w[v > DEFAULT_W].sum()) / 1000, 2)}
    isK = lambda f: f["cat"] == "K"
    R["distributions"] = {}
    for qn in Q:
        for lab, sel in (("all", lambda f: True), ("municipal(K)", isK), ("non-municipal", lambda f: f["cat"] != "K")):
            d = dist(qn, sel)
            if d:
                R["distributions"][f"{qn} | {lab}"] = d

    # ---- over-limit weighting -----------------------------------------------------------------------------------------
    tot_over = sum(f["over"] for f in feats)
    R["over"] = {"total_over_m2_on_linked_features": round(tot_over, 1), "total_over_m2_terr3a_features_over": round(sum(over.values()), 1),
                 "over_on_features_obs_carriageway_ge50": round(sum(f["over"] for f in feats if obs_cov(f) >= 0.5), 1),
                 "over_on_features_838_kjorebane_ge50": round(sum(f["over"] for f in feats if f["q"]["838_kjorebane"]["cov"] >= 0.5), 1),
                 "over_on_features_any_width_ge50": round(sum(f["over"] for f in feats if obs_any(f) >= 0.5), 1),
                 "over_on_municipal_K": round(sum(f["over"] for f in feats if f["cat"] == "K"), 1)}

    # ---- clusters (by named streets in the TERR-3a cluster table) -----------------------------------------------------
    crow = []
    for c in terr["clusters"][:15]:
        names = [s[0] for s in c["streets"]]
        L = [f for f in feats if f["street"] in names and f["over"] > 0]
        ov = sum(f["over"] for f in L)
        ovc = sum(f["over"] for f in L if obs_cov(f) >= 0.5)
        crow.append((c["rank"], f"({c['cx']:.0f}, {c['cy']:.0f})", round(c["over_area"]), "; ".join(f"{s[0]} {s[1]:.0f}" for s in c["streets"]), len(L),
                     f"{ov:.0f}", f"{ovc:.0f}", sorted({f["cat"] for f in L})))
    R["clusters"] = crow

    # street-level detail for the worst streets
    worst = ["Forskjønnelsen", "Fjellveien", "Øvre Kalfarlien", "Byfjellene", "Kalfarveien", "Ole Irgens' vei"]
    det = []
    for f in sorted([f for f in feats if f["street"] in worst], key=lambda f: (worst.index(f["street"]), f["ref"])):
        q = f["q"]
        fm = lambda qn: "-" if q[qn]["mean"] is None else f"{q[qn]['mean']:.1f}@{100 * q[qn]['cov']:.0f}%"
        det.append((f["street"], f["fid"][-5:], f["ref"], f["vsr"], f"{f['len']:.0f}", f"{f['w']:.2f}", f"{f['over']:.0f}", fm("838_kjorebane"), fm("838_dekke"),
                    fm("838_veg"), fm("583_kjorebane"), fm("583_dekke"), len(f["objs838"]), len(f["objs583"])))
    R["worst_detail"] = det

    # ---- data quality of the linked width objects ---------------------------------------------------------------------
    link8 = {oid for f in feats if f["q"]["838_kjorebane"]["cov"] > 0 for oid in f["objs838"]}
    link5 = {oid for f in feats if f["q"]["583_kjorebane"]["cov"] > 0 for oid in f["objs583"]}
    o8 = {o["id"]: o for o in objs[838]}
    o5 = {o["id"]: o for o in objs[583]}
    dq = {}
    egn = {}
    for ty, ids, om in ((838, link8, o8), (583, link5, o5)):
        egn[ty] = {}
    ids838_all = {oid for f in feats for oid in f["objs838"]}
    ids583_all = {oid for f in feats for oid in f["objs583"]}
    # textual attributes by object type, over all objects linked to any slice road feature
    names = {838: {9534: "Grunnlag", 9535: "Datafangstmetode FKB", 13098: "Dato grunnlagsdata nyeste", 9539: "Nøyaktighet grunnlagsdata cm"},
             583: {5262: "Målemetode", 5261: "Dataopprinnelse", 5260: "Dato registrert"}}
    for ty, ids, om in ((838, ids838_all, o8), (583, ids583_all, o5)):
        for aid, nm in names[ty].items():
            c = collections.Counter()
            for oid in ids:
                v = om[oid]["eg"].get(aid)
                if aid in (13098, 5260):
                    v = (str(v) or "None")[:4] if v is not None else "None"
                c[str(v)] += 1
            dq[f"{ty} {nm}"] = dict(sorted(c.items()))
        c = collections.Counter(om[oid]["start"][:4] for oid in ids)
        dq[f"{ty} registrering startdato (year)"] = dict(sorted(c.items()))
        dq[f"{ty} linked objects"] = len(ids)
    R["data_quality"] = dq

    # ---- is the 838 value attached to the right road? sanity: object length vs summed linked segment length ---------------
    R["sanity"] = {
        "838_objects_in_bbox": len(objs[838]), "583_objects_in_bbox": len(objs[583]),
        "838_objects_linked_to_a_road_feature": len(ids838_all), "583_objects_linked_to_a_road_feature": len(ids583_all),
        "road_features_with_multiple_838_objects": sum(1 for f in feats if len(f["objs838"]) > 1),
    }

    probes = {}
    for pf in sorted(wdir.glob("probe_*.json")):
        probes[pf.stem] = len(json.loads(pf.read_bytes()).get("objekter", []))
    R["probes_objects_on_worst_street_veglenkesekvenser"] = probes

    (out / "nvdb_width_coverage.json").write_text(json.dumps(R, indent=1, ensure_ascii=False, sort_keys=True, default=str))
    lines = ["# generated by tools/eval/nvdb_width_coverage.py (all numbers LOCAL-MEASURED)\n"]
    lines.append("## inputs\n```\n" + json.dumps(R["inputs"], indent=1) + "\n```\n")
    ih = ["type", "vegkategori", "objects", "length km (whole objects)"]
    for ty in (838, 583):
        lines.append(f"### inventory {ty}\n")
        hh = ih + [f"{qn} populated" for qn, (t, _) in Q.items() if t == ty]
        lines.append(md([r for t, r in inv if t == ty], hh) + "\n")
    for k, rows in R["tables"].items():
        lines.append(f"### coverage {k} (length-weighted, % of road-feature length in slice; features = release class road with an NVDB segment)\n")
        lines.append(md(rows, H) + "\n")
    lines.append("### distributions (features with >= 50 % coverage; value = per-feature mean; quantiles length-weighted)\n")
    dk = ["features", "length_km", "median", "p5", "p95", "min", "max", "n_lt_4", "n_gt_6.5", "n_lt_default_feature_width", "median_default_width", "median_ratio_obs_over_default"]
    lines.append(md([[k] + [v[x] for x in dk] for k, v in R["distributions"].items()], ["quantity | group"] + dk) + "\n")
    lines.append("### over-limit weighting\n```\n" + json.dumps(R["over"], indent=1) + "\n```\n")
    lines.append("### clusters\n" + md(crow, ["#", "centroid E,N", "over m2", "streets (m2)", "over features in those streets", "over m2 there", "over m2 with >=50% observed carriageway", "categories"]) + "\n")
    lines.append("### worst streets, per feature (value@coverage; m)\n" + md(det, ["street", "fid", "segment", "vegsystemreferanse", "len m", "default w", "over m2", "838 KB", "838 Dekke", "838 Veg", "583 KB", "583 Dekke", "#838 obj", "#583 obj"]) + "\n")
    lines.append("### data quality of linked objects\n```\n" + json.dumps(R["data_quality"], indent=1, ensure_ascii=False) + "\n```\n")
    lines.append("### verification probes (objects stedfestet on the worst streets' veglenkesekvenser, bbox-independent; control_* must be > 0)\n```\n" + json.dumps(probes, indent=1) + "\n```\n")
    lines.append("### sanity / lane lists\n```\n" + json.dumps({"sanity": R["sanity"], "stedfesting_lane_lists": R["stedfesting_lane_lists"], "n_road_features": R["n_road_features"], "n_with_segment": R["n_road_features_with_segment"]}, indent=1) + "\n```\n")
    (out / "nvdb_width_coverage.md").write_text("\n".join(lines))
    print("wrote", out)


if __name__ == "__main__":
    main()
