#!/usr/bin/env python3
"""CAL-1 E2: calibrate kerb default, carriageway width ladder and lane width against lidar kerb edges (training) and score on
held-out ways (lidar truth) and the EoP layer (EVALUATION-ONLY, never a fit input). Pre-registration: research/places/cal1/PREREG.md section 3.
Usage: cal1_streets.py run --data-root DIR"""
import argparse
import copy
import hashlib
import json
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, REPO)
import numpy as np  # noqa: E402
import shapely  # noqa: E402

from compiler.calibration import common as C  # noqa: E402
from compiler.real import geodesy as G  # noqa: E402
from compiler.real.scene_osm import road_width  # noqa: E402

KERB = "derived/fellspoint_2026-12-08/kerb1/kerb_obs.json"
OSM = "raw/osm_fellspoint_2026-12-08/overpass.json"
EOP = "raw/city_gis_fellspoint_2026-12-08/edge_of_pavement.json"
PARAMS = "compiler/real/regions/fellspoint_place3_pier1.json"
MIN_CLASS_N = 4
MIN_STATIONS = 3


def piece_len(geom, pt):
    if geom is None or geom.is_empty:
        return None
    for p in shapely.get_parts(geom):
        if p.distance(pt) < 1e-6:
            return float(p.length)
    return None


def eop_geom(data):
    tr = G.Wgs84ToRegion(6347)
    doc = json.load(open(os.path.join(data, EOP)))
    polys = []
    for f in doc["features"]:
        if f["attributes"].get("SUBTYPE") not in ("RDPVD", "RDINT"):
            continue
        for ring in f["geometry"]["rings"]:
            a = np.array(ring, np.float64)
            x, y = tr(a[:, 0], a[:, 1])
            p = shapely.Polygon(np.c_[x, y])
            ccw = p.exterior.is_ccw
            if not p.is_valid:
                p = shapely.make_valid(p)
            if p.area > 0:
                polys.append((ccw, p))
    outer = [p for ccw, p in polys if not ccw]
    holes = [p for ccw, p in polys if ccw]
    e = shapely.union_all(outer)
    return e.difference(shapely.union_all(holes)) if holes else e


def way_records(data):
    ko = json.load(open(os.path.join(data, KERB)))
    osm = {e["id"]: e.get("tags", {}) for e in json.load(open(os.path.join(data, OSM)))["elements"] if e["type"] == "way"}
    eop = eop_geom(data)
    recs = []
    for w in ko["ways"]:
        tags = osm.get(int(w["key"].split("/")[1]), {})
        rows = w["rows"]
        both = [r for r in rows if r.get("left") and r.get("right")]
        sides = [s["h"] for r in rows for s in (r.get("left"), r.get("right")) if s]
        mid = rows[len(rows) // 2]["xy"]
        rec = {"key": w["key"], "highway": w["highway"], "tags": tags, "heldout": C.is_heldout("fells", mid[0], mid[1]),
               "width_mm": None, "kerb_mm": None, "eop_mm": None, "n_both": len(both), "n_sides": len(sides)}
        if len(both) >= MIN_STATIONS:
            rec["width_mm"] = int(round(float(np.median([r["left"]["e"] + r["right"]["e"] for r in both])) * 1000))
        if len(sides) >= MIN_STATIONS:
            rec["kerb_mm"] = int(round(float(np.median(sides)) * 1000))
        ws = []
        for r in rows:
            t = np.array(r["t"], float)
            n = np.array([-t[1], t[0]])
            c = np.array(r["xy"], float)
            line = shapely.LineString([c - 15 * n, c + 15 * n])
            wr = piece_len(shapely.intersection(line, eop), shapely.Point(c))
            if wr is not None:
                ws.append(wr)
        if len(ws) >= MIN_STATIONS:
            rec["eop_mm"] = int(round(float(np.median(ws)) * 1000))
        recs.append(rec)
    return recs


def fit(recs, P0):
    P = copy.deepcopy(P0)
    sup = {}
    kd = [r["kerb_mm"] for r in recs if r["kerb_mm"] is not None]
    if kd:
        P["kerb_default_mm"] = C.round_to(C.median2(kd), 5)
    sup["kerb_ways_n"] = len(kd)
    by = {}
    for r in recs:
        if r["width_mm"] is not None and "width" not in r["tags"]:
            by.setdefault(r["highway"], []).append(r["width_mm"])
    sup["class_n"] = {k: len(v) for k, v in sorted(by.items())}
    P["highway_widths_mm"] = dict(P0["highway_widths_mm"])
    sup["class_fitted"] = []
    for k, v in sorted(by.items()):
        if len(v) >= MIN_CLASS_N:
            P["highway_widths_mm"][k] = C.round_to(C.median2(v), 50)
            sup["class_fitted"].append(k)
    lw = []
    for r in recs:
        t = r["tags"]
        try:
            L = int(t.get("lanes", ""))
        except ValueError:
            continue
        if r["width_mm"] is not None and L >= 1 and "width" not in t and not any(k.startswith("parking") for k in t):
            lw.append(r["width_mm"] / L)
    sup["lane_ways_n"] = len(lw)
    if len(lw) >= MIN_CLASS_N:
        P["lane_width_mm"] = C.round_to(C.median2([int(round(v)) for v in lw]), 50)
    return P, sup


def pred_mm(tags, P):
    return int(round(road_width(tags, P)[0] * 1000))


def score(recs, P, truth):
    e = [(r["highway"], pred_mm(r["tags"], P) - r[truth]) for r in recs if r[truth] is not None and "width" not in r["tags"]]
    if not e:
        return {"n": 0}
    a = np.array([abs(x[1]) for x in e], float) / 1000.0
    s = np.array([x[1] for x in e], float) / 1000.0
    out = {"n": len(e), "mae": float(a.mean()), "median_signed": float(np.median(s)), "median_abs": float(np.median(a)), "classes": {}}
    for k in sorted({x[0] for x in e}):
        ak = np.array([abs(x[1]) for x in e if x[0] == k], float) / 1000.0
        out["classes"][k] = {"n": len(ak), "mae": float(ak.mean())}
    return out


def ladder_rung(r):
    """True iff the build ladder reaches the class default for this way (no width tag, no valid integer lanes tag)."""
    t = r["tags"]
    if "width" in t:
        return False
    try:
        return not int(t.get("lanes", "")) >= 1
    except ValueError:
        return True


def posthoc(recs, cur):
    """E2b: POST-HOC amendment (written after the pre-registered held-out numbers were seen; exploratory, cannot satisfy a bar).
    Fit the class ladder on dev ways that actually use the ladder rung, score on held-out ladder-rung ways."""
    dev = [r for r in recs if not r["heldout"] and ladder_rung(r)]
    held = [r for r in recs if r["heldout"] and ladder_rung(r)]
    Pb, sup = fit(dev, cur)
    out = {"dev_ladder_ways": len(dev), "held_ladder_ways": len(held), "support": sup, "fit": {k: Pb[k] for k in ("highway_widths_mm", "lane_width_mm")}}
    for truth in ("width_mm", "eop_mm"):
        sc, sk = score(held, cur, truth), score(held, Pb, truth)
        out[truth] = {"cur": sc, "cal": sk, "delta_mae_m": (sc["mae"] - sk["mae"]) if sc["n"] else None,
                      "class_worse": sorted(k for k, v in sk["classes"].items() if v["n"] >= 3 and v["mae"] > sc["classes"][k]["mae"] + 1e-12)}
    return out


def run(data, out):
    recs = way_records(data)
    P0 = json.load(open(os.path.join(REPO, PARAMS)))["params"]
    cur = {k: P0[k] for k in ("kerb_default_mm", "highway_widths_mm", "lane_width_mm", "parking_lane_width_mm")}
    dev = [r for r in recs if not r["heldout"]]
    held = [r for r in recs if r["heldout"]]
    Pc, sup = fit(dev, cur)
    Pc2, _ = fit(dev, cur)
    res = {"ways": {"all": len(recs), "dev": len(dev), "held": len(held),
                    "width_measured_held": sum(r["width_mm"] is not None for r in held),
                    "width_measured_dev": sum(r["width_mm"] is not None for r in dev),
                    "eop_held": sum(r["eop_mm"] is not None for r in held), "kerb_measured_held": sum(r["kerb_mm"] is not None for r in held),
                    "kerb_measured_dev": sum(r["kerb_mm"] is not None for r in dev)},
           "fit": Pc, "current": cur, "support": sup}
    kh = [r["kerb_mm"] for r in held if r["kerb_mm"] is not None]
    kmed = C.median2(kh) / 2.0
    res["K1"] = {"heldout_median_kerb_mm": kmed, "cal_mm": Pc["kerb_default_mm"], "cur_mm": cur["kerb_default_mm"],
                 "abs_gap_cal_mm": abs(Pc["kerb_default_mm"] - kmed), "abs_gap_cur_mm": abs(cur["kerb_default_mm"] - kmed), "n_held": len(kh),
                 "dev_median_mm": C.median2([r["kerb_mm"] for r in dev if r["kerb_mm"] is not None]) / 2.0}
    for truth, name in (("width_mm", "lidar"), ("eop_mm", "eop")):
        sc, sk = score(held, cur, truth), score(held, Pc, truth)
        res["W_" + name] = {"cur": sc, "cal": sk, "delta_mae_m": (sc["mae"] - sk["mae"]) if sc["n"] else None,
                            "class_worse": sorted(k for k, v in sk["classes"].items() if v["n"] >= 3 and v["mae"] > sc["classes"][k]["mae"] + 1e-12),
                            "class_ge3": sorted(k for k, v in sk["classes"].items() if v["n"] >= 3)}
        # in-sample context (dev ways), not a bar
        res["W_" + name]["dev_context"] = {"cur": score(dev, cur, truth), "cal": score(dev, Pc, truth)}
    res["E2b_posthoc"] = posthoc(recs, cur)
    facts = {"schema": "o3e-cal-facts@1", "id": "cal1_streets", "kind": "street_fallback", "label": "INFERRED",
             "params": {k: Pc[k] for k in ("kerb_default_mm", "highway_widths_mm", "lane_width_mm")}, "support": sup,
             "unchanged_no_support": sorted(set(cur["highway_widths_mm"]) - set(sup["class_fitted"])),
             "footway_default": None, "footway_default_note": "INSUFFICIENT: no held measured source (PREREG section 3)",
             "method": {"kerb": "median per-way kerb step of dev ways, 5 mm", "width": "median per-way (e_left+e_right) per class, n>=%d, 50 mm" % MIN_CLASS_N,
                        "lane": "median width/lanes of dev ways with lanes tag, no width, no parking tags, n>=%d, 50 mm" % MIN_CLASS_N},
             "split": {"block_m": C.BLOCK_M, "held_mod": C.HELD_MOD, "region": "fells"}, "prereg": "research/places/cal1/PREREG.md",
             "inputs_sha256": {"kerb_obs": C.sha256_file(os.path.join(data, KERB)), "osm": C.sha256_file(os.path.join(data, OSM))},
             "eop_used_as_fit_input": False}
    facts2 = dict(facts, params={k: Pc2[k] for k in ("kerb_default_mm", "highway_widths_mm", "lane_width_mm")})
    b1, b2 = C.canonical_bytes(facts), C.canonical_bytes(facts2)
    res["W3"] = {"byte_equal": b1 == b2, "facts_sha256": hashlib.sha256(b1).hexdigest()}
    with open(os.path.join(REPO, "compiler/calibration/facts/cal1_streets.json"), "wb") as f:
        f.write(b1)
    os.makedirs(out, exist_ok=True)
    json.dump(res, open(os.path.join(out, "e2_results.json"), "w"), sort_keys=True, indent=1)
    print(json.dumps(res, sort_keys=True, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("run",))
    ap.add_argument("--data-root", required=True)
    a = ap.parse_args()
    run(a.data_root, os.path.join(a.data_root, "derived/cal1_2026-12-10"))
