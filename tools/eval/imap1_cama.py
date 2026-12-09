"""IMAP-1: what Maryland iMAP CAMA / parcel attributes are worth for the facade generator (measurement only).

  $PY -I -B tools/eval/imap1_cama.py --release <rel> --region <region json> --osm <overpass.json>
        --md <dir> [--md <dir> ...] --geom <geom.json> --obs <facade_observations.json>
        --exclude <private json {"feature_ids": [...]}> --out <result.json>

Joins MD iMAP parcel points (inside a released footprint) to CAMA building and subarea records by account id and
derives per building: storeys (BLDG_STORY, else the "N Story" style text, else the largest STRY/RESI subarea),
basement, construction class, year built, ground-floor commercial use. Compares them with: facts read by eye from
street photos (Mapillary facts of the FELLS-4 merged file; the file's md_parcels facts are never used as truth), OSM
building:levels, and the released eave height (via facade.fit_floors, the generator's own rule).
Writes aggregate numbers and a per-feature table (feature ids only; no account ids, addresses or names). Buildings
listed in --exclude are dropped before anything is counted. Inputs are untrusted downloads: JSON is parsed only.
"""
from __future__ import annotations

import argparse
import collections
import json
import re
import sys
from pathlib import Path

import numpy as np
import shapely

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "compiler" / "adapters"), str(ROOT / "tools" / "beamng")]

from beamng.facade import fit_floors  # noqa: E402
from compiler.real.geodesy import Wgs84ToRegion  # noqa: E402
from compiler.real.sources_no import load_osm  # noqa: E402
from place_evidence import _Inp, _region, _release_buildings  # noqa: E402
from beamng.release import Release  # noqa: E402

SHARE = 0.6                     # same majority rule as place_evidence (MD_SHARE)
G0, S_T = 3.85, 3.1             # midatlantic_rowhouse mid ground storey and storey target (facade.STYLE_SETS)
MATERIAL = {"CNST Brick": "brick", "CNST Brick Face": "brick", "CNST Stucco": "render", "CNST Concrete": "concrete",
            "CNST Block": "concrete", "CNST Frame": "frame", "CNST Siding": "frame",
            "CNST 1/2 Brick Frame": "mixed", "CNST 1/2 Brick Siding": "mixed"}
SHOP_WORDS = ("STORE", "RESTAURANT", "Retail", "Bar / Tavern", "Mixed Residential / Retail")
STORY_RE = re.compile(r"(\d+(?:\.5)?|\d+ 1/2) Story", re.I)


def _feats(d, stem):
    out = []
    for p in sorted(Path(d).glob(stem + "*.json")):
        if p.name.endswith(".layer.json"):
            continue
        out += json.loads(p.read_bytes())["features"]
    return out


def _story(text):
    m = STORY_RE.search(text or "")
    if not m:
        return None
    s = m.group(1)
    return float(s.split()[0]) + 0.5 if "1/2" in s else float(s)


def _major(vals):
    vals = [v for v in vals if v is not None]
    if not vals:
        return None, 0
    m = max(sorted(set(vals), key=str), key=vals.count)
    return (m, len(vals)) if vals.count(m) >= SHARE * len(vals) else ("mixed", len(vals))


def main(a):
    excl = set(json.loads(Path(a.exclude).read_bytes()).get("feature_ids", [])) if a.exclude else set()
    rel = Release(a.release)
    region, bbox, epsg = _region(a.region)
    w2r = Wgs84ToRegion(epsg)
    osm, _ = load_osm(_Inp(a.osm), bbox, epsg)
    fid_of = _release_buildings(rel)
    bld = {fid_of[r.key]: r for r in osm["building"] if r.key in fid_of and fid_of[r.key] not in excl}
    fids = sorted(bld)
    geoms = [bld[f].geom for f in fids]
    geom_tab = json.loads(Path(a.geom).read_bytes())["buildings"]
    obs = json.loads(Path(a.obs).read_bytes())["buildings"]

    pts, camab, sub = [], collections.defaultdict(list), collections.defaultdict(list)
    seen = set()
    for d in a.md:
        for p in _feats(d, "parcel_points"):
            at = p["attributes"]
            if at.get("OBJECTID") in seen:
                continue
            seen.add(at.get("OBJECTID"))
            pts.append(p)
        for c in _feats(d, "cama_building"):
            camab[c["attributes"]["ACCTID"]].append(c["attributes"])
        for s in _feats(d, "cama_subarea"):
            sub[s["attributes"]["ACCTID"]].append(s["attributes"])
    for k in camab:                             # dedupe records fetched twice at the strip boundary
        camab[k] = list({c["OBJECTID"]: c for c in camab[k]}.values())
    for k in sub:
        sub[k] = list({s["OBJECTID"]: s for s in sub[k]}.values())
    xy = np.array([[p["geometry"]["x"], p["geometry"]["y"]] for p in pts], np.float64)
    x, y = w2r(xy[:, 0], xy[:, 1])
    P = shapely.points(np.column_stack([x, y]))
    excl_geoms = [r.geom for r in osm["building"] if r.key in fid_of and fid_of[r.key] in excl]
    drop = np.zeros(len(pts), bool)
    for g in excl_geoms:                        # parcel points of an excluded building are never counted
        drop |= shapely.contains(shapely.buffer(g, 1.0), P)

    rows = {}
    for i, f in enumerate(fids):
        inside = [j for j in np.nonzero(shapely.contains(geoms[i], P))[0] if not drop[j]]
        recs = [pts[j]["attributes"] for j in inside]
        recs = [r for r in recs if r.get("DESCBLDG") != "DWEL Parking Space"]
        row = {"n_points": len(recs)}
        if recs:
            accts = sorted({r["ACCTID"] for r in recs})
            st_b = [r.get("BLDG_STORY") if isinstance(r.get("BLDG_STORY"), int) and r["BLDG_STORY"] > 0 else None
                    for r in recs]
            st_s = [_story(r.get("DESCSTYL")) for r in recs]
            st_c = [_story(c.get("BL_DSCSTYL")) for ac in accts for c in camab.get(ac, [])]
            st_sub = []
            for ac in accts:
                v = [_story(s.get("SA_DSCSUBA")) for s in sub.get(ac, [])
                     if str(s.get("SA_DSCSUBA", "")).startswith(("STRY", "RESI"))]
                v = [t for t in v if t]
                st_sub.append(max(v) if v else None)
            for name, vals in (("st_bldg", st_b), ("st_style", st_s + st_c), ("st_sub", st_sub)):
                row[name] = _major(vals)[0]
            row["storeys"] = next((row[k] for k in ("st_bldg", "st_style", "st_sub")
                                   if row[k] not in (None, "mixed")), None)
            row["storeys_src"] = next((k for k in ("st_bldg", "st_style", "st_sub")
                                       if row[k] not in (None, "mixed")), None)
            row["basement"] = _major([("With Bas" in (r.get("DESCSTYL") or "")) if _story(r.get("DESCSTYL"))
                                      else None for r in recs])[0]
            row["material"] = _major([MATERIAL.get(r.get("DESCCNST")) for r in recs])[0]
            if row["material"] is None:             # commercial records carry no DESCCNST; their CAMA class does
                cls = [c.get("BL_DSCCLSS") or "" for ac in accts for c in camab.get(ac, [])]
                row["material"] = _major(["masonry" if "Masonry" in c else "frame" if "Wood Frame" in c else None
                                          for c in cls])[0]
                row["material_src"] = "cama_class" if row["material"] is not None else None
            yrs = [int(r["YEARBLT"]) for r in recs if str(r.get("YEARBLT") or "").isdigit() and int(r["YEARBLT"]) > 0]
            row["year"] = _major(yrs)[0]
            uses = [" ".join(str(r.get(k) or "") for k in ("DESCCIUSE", "DESCBLDG", "DESCLU")) for r in recs]
            row["shop"] = any(any(w in u for w in SHOP_WORDS) for u in uses)
            row["shop_known"] = True
        g = geom_tab.get(f)
        if g:
            row["h"] = round(g["z"][1] - g["z"][0], 2)
        lv = bld[f].tags.get("building:levels", "").strip()
        row["osm_levels"] = int(lv) if lv.isdigit() else None
        facts = obs.get(f, {}).get("facts", {})
        for k in ("floors", "wall", "shop"):
            fa = facts.get(k)
            if fa and any(str(i).startswith("mapillary:") for i in fa.get("ids", [])):
                row["photo_" + k] = fa["value"]["material"] if k == "wall" else fa["value"]
        rp = facts.get("construction_year")
        if rp and any(str(i).startswith("baltimore_rp:") for i in rp.get("ids", [])):
            row["rp_year"] = rp["value"]
        rows[f] = row

    def cmp(pairs, eq):
        pairs = [(p, q) for p, q in pairs if p is not None and q is not None and p != "mixed"]
        n = len(pairs)
        return {"n": n, "agree": sum(eq(p, q) for p, q in pairs), "rate": round(sum(eq(p, q) for p, q in pairs) / n, 3)
                if n else None}

    R = list(rows.values())
    wall_floor = lambda s: int(s)                       # 2.5 storeys -> 2 full wall storeys + half storey under roof
    res = {"buildings": len(R), "excluded": len(excl),
           "coverage": {k: sum(1 for r in R if r.get(k) not in (None, "mixed")) for k in
                        ("storeys", "st_bldg", "st_style", "st_sub", "material", "year", "basement", "h",
                         "osm_levels", "photo_floors", "photo_wall", "photo_shop", "rp_year")},
           "with_points": sum(1 for r in R if r["n_points"]),
           "storeys_src": dict(collections.Counter(str(r.get("storeys_src")) for r in R if r["n_points"])),
           "storeys_values": dict(collections.Counter(str(r.get("storeys")) for r in R if r["n_points"])),
           "material_values": dict(collections.Counter(str(r.get("material")) for r in R if r["n_points"])),
           "shop_rate": round(np.mean([r["shop"] for r in R if r["n_points"]]), 3)}
    half = [r for r in R if isinstance(r.get("storeys"), float) and r["storeys"] % 1]
    res["half_storey_buildings"] = len(half)
    res["photo_floors_vs_cama"] = {
        "floor(storeys)": cmp([(r.get("storeys") and wall_floor(r["storeys"]), r.get("photo_floors")) for r in R],
                              lambda p, q: p == q),
        "ceil(storeys)": cmp([(r.get("storeys") and int(-(-r["storeys"] // 1)), r.get("photo_floors")) for r in R],
                             lambda p, q: p == q),
        "within_1": cmp([(r.get("storeys"), r.get("photo_floors")) for r in R], lambda p, q: abs(p - q) <= 1)}
    res["photo_floors_vs_osm"] = cmp([(r.get("osm_levels"), r.get("photo_floors")) for r in R], lambda p, q: p == q)
    res["osm_vs_cama_floor"] = cmp([(r.get("storeys") and wall_floor(r["storeys"]), r.get("osm_levels")) for r in R],
                                   lambda p, q: p == q)
    # the generator's own rule: does the eave height accept the CAMA count; what does height alone give
    acc, prior_ok, prior_n, cama_ok, cama_n = [], 0, 0, 0, 0
    for r in R:
        if r.get("h") is None:
            continue
        g, s, n_up, src = fit_floors(r["h"], G0, S_T, None, True)
        r["geom_floors"] = 1 + n_up
        if r.get("storeys") is not None:
            n = wall_floor(r["storeys"])
            g2, s2, n2, src2 = fit_floors(r["h"], G0, S_T, n, True)
            acc.append(src2 == "release attribute floors" or n == 1 + n_up)
            r["fit_accepts_cama"] = acc[-1]
        if r.get("photo_floors") is not None:
            prior_n += 1
            prior_ok += r["geom_floors"] == r["photo_floors"]
    res["fit_floors_accepts_cama"] = {"n": len(acc), "accepted": int(sum(acc)),
                                      "rate": round(float(np.mean(acc)), 3) if acc else None}
    res["photo_floors_vs_geometry_prior"] = {"n": prior_n, "agree": prior_ok,
                                             "rate": round(prior_ok / prior_n, 3) if prior_n else None}
    res["cama_vs_geometry_prior"] = cmp([(r.get("storeys") and wall_floor(r["storeys"]), r.get("geom_floors"))
                                         for r in R], lambda p, q: p == q)
    hs = collections.defaultdict(list)
    for r in R:
        if r.get("storeys") is not None and r.get("h"):
            hs[wall_floor(r["storeys"])].append(r["h"])
    res["height_by_cama_storeys"] = {str(k): {"n": len(v), "median_h": round(float(np.median(v)), 2),
                                              "p10": round(float(np.percentile(v, 10)), 2),
                                              "p90": round(float(np.percentile(v, 90)), 2)} for k, v in sorted(hs.items())}
    brickish = {"brick": {"brick", "painted"}, "masonry": {"brick", "painted", "render", "stone", "concrete"},
                "render": {"render"}, "concrete": {"concrete"}, "frame": {"siding", "wood"}}
    res["photo_wall_vs_cama"] = {
        "exact": cmp([(r.get("material"), r.get("photo_wall")) for r in R], lambda p, q: p == q),
        "brick_includes_painted": cmp([(r.get("material"), r.get("photo_wall")) for r in R],
                                      lambda p, q: q in brickish.get(p, {p})),
        "pairs": dict(collections.Counter(f"{r.get('material')}->{r.get('photo_wall')}" for r in R
                                          if r.get("photo_wall") and r.get("material") is not None))}
    res["photo_shop_vs_cama"] = cmp([(r.get("shop") if r["n_points"] else None, r.get("photo_shop")) for r in R],
                                    lambda p, q: p == q)
    res["photo_shop_majority_baseline"] = None
    ps = [r["photo_shop"] for r in R if r.get("photo_shop") is not None]
    if ps:
        res["photo_shop_majority_baseline"] = round(max(ps.count(True), ps.count(False)) / len(ps), 3)
    res["rp_year_vs_cama"] = cmp([(r.get("year"), r.get("rp_year")) for r in R], lambda p, q: p == q)
    res["year_values_decade"] = dict(collections.Counter(str(r["year"] // 10 * 10) if isinstance(r.get("year"), int)
                                                         else str(r.get("year")) for r in R if r["n_points"]))
    Path(a.out).write_text(json.dumps({"result": res, "rows": rows}, indent=1, sort_keys=True))
    print(json.dumps(res, indent=1, sort_keys=True))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    for k in ("--release", "--region", "--osm", "--geom", "--obs", "--out"):
        ap.add_argument(k, required=True)
    ap.add_argument("--md", action="append", required=True)
    ap.add_argument("--exclude", default=None)
    main(ap.parse_args())
