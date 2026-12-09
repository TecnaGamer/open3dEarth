"""FELLS-1: evidence files for a BeamNG build of an OSM-based (`generic` profile) release, from data already on disk.

  $PY -I -B tools/beamng/place_evidence.py trees --release <rel dir> --region <region json> --osm <overpass.json>
        --vegetation <vegetation.json> --out <tree_evidence.json> [--within-m 3.0] [--eval-points <esri json>]
  $PY -I -B tools/beamng/place_evidence.py facades --release <rel dir> --region <region json> --osm <overpass.json>
        --out <facade_observations.json> [--baltimore-real-property <esri json>] [--maryland-parcels <esri json>]

trees: kind o3e-tree-evidence@1. A released tree (lidar candidate, existence INFERRED) is CONFIRMED only when an OSM
  natural=tree node lies within --within-m of its lidar position (both in the region CRS; the tree's lidar key is its
  release external key). Everything else is listed as unconfirmed; `run.py build --tree-evidence` leaves those out
  (visual AND collision). --eval-points: a private comparison only (printed, never an input of the file).
facades: kind o3e-facade-observations@1 (facade.py), keyed by release building feature id via its OSM key.
  OPEN facts: OSM building:levels -> floors, building:material / building:colour -> wall (ODbL); Baltimore City Real
  Property parcels (item licence CC BY 3.0 Unported, as stated on the item) -> construction_year (YEAR_BUILD, area
  majority >= 60 %) and houses.width_m (median short side of the whole lots inside a footprint, >= 2 lots).
  PRIVATE facts: Maryland iMAP parcel points (custom terms, no reviewed terms record) -> wall material from DESCCNST,
  floors from BLDG_STORY (only where OSM has no levels). Every fact cites its source key in `ids`.
Inputs are untrusted downloads: JSON is parsed, nothing is executed. Run with `python -I`.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

import numpy as np
import shapely

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "compiler" / "adapters")]

from beamng.release import Release  # noqa: E402
from compiler.real.geodesy import Wgs84ToRegion  # noqa: E402
from compiler.real.sources_no import load_osm  # noqa: E402

TREE_KIND = "o3e-tree-evidence@1"
OBS_KIND = "o3e-facade-observations@1"
YEAR_SHARE = 0.6               # a year is taken when parcels with that year cover >= 60 % of the footprint
LOT_INSIDE = 0.7               # a lot counts as "inside" a footprint when >= 70 % of its area is covered
GROUP_SHARE = 0.6              # FELLS-4: a footprint belongs to a lot when that lot covers >= 60 % of it; two or more
                               # footprints of one lot get one appearance (fact `group`)


def _pid(at):
    """Parcel record id: PIN when the layer has it, else BLOCKLOT (the north layer), else OBJECTID."""
    for k in ("PIN", "BLOCKLOT", "OBJECTID"):
        v = str(at.get(k) if at.get(k) is not None else "").strip()
        if v:
            return f"{k} {v}"
    return "unknown"
MD_SHARE = 0.6                 # MD parcel point majority for wall material / storeys
CSS = {"white": (255, 255, 255), "burlywood": (222, 184, 135), "seagreen": (46, 139, 87), "red": (255, 0, 0),
       "brown": (165, 42, 42), "grey": (128, 128, 128), "gray": (128, 128, 128), "beige": (245, 245, 220),
       "yellow": (255, 255, 0), "tan": (210, 180, 140), "maroon": (128, 0, 0), "black": (0, 0, 0)}
OSM_MATERIAL = {"brick": "brick", "plaster": "render", "stucco": "render", "concrete": "concrete", "glass": "glass"}
MD_MATERIAL = {"CNST Brick": "brick", "CNST Brick Face": "brick", "CNST Stucco": "render", "CNST Concrete": "concrete"}

OSM_SOURCE = {"licence_class": "OPEN", "licence": "ODbL 1.0",
              "attribution": "(c) OpenStreetMap contributors", "file": "overpass.json"}
BALT_SOURCE = {"licence_class": "OPEN",
               "licence": "CC BY 3.0 Unported (stated in the ArcGIS item licenseInfo of item "
                          "64110b108565433d8da40dd0e422064e, Real Property Information; not a reviewed terms record)",
               "attribution": "City of Baltimore", "file": "real_property.json"}
MD_SOURCE = {"licence_class": "PRIVATE",
             "licence": "Maryland iMAP custom terms (free distribution with unmodified metadata, derived data must "
                        "acknowledge the State of Maryland); no reviewed terms record: NOT cleared",
             "attribution": "State of Maryland", "file": "parcel_points.json"}


class _Inp:                     # load_osm reads .path only
    def __init__(self, p):
        self.path = Path(p)


def _region(path):
    r = json.loads(Path(path).read_bytes())
    return r, tuple(v / 1000.0 for v in r["bbox_mm"]), int(r["crs_epsg"])


def _esri(path):
    d = json.loads(Path(path).read_bytes())
    if d.get("spatialReference", {}).get("wkid") not in (4326, 4269):
        raise SystemExit(f"{path}: expected WGS 84 lon/lat Esri JSON")
    return d["features"]


def _esri_polys(feats, to_reg):
    out = []
    for f in feats:
        rings = (f.get("geometry") or {}).get("rings") or []
        polys = []
        for ring in rings:
            a = np.asarray(ring, np.float64)
            if len(a) < 4:
                continue
            x, y = to_reg(a[:, 0], a[:, 1])
            polys.append(shapely.make_valid(shapely.polygons(np.column_stack([x, y]))))
        if polys:
            g = shapely.union_all(polys)
            if g.area > 0:
                out.append((f["attributes"], g))
    return out


def _release_buildings(rel):
    out = {}
    for f in rel.features()["features"]:
        if f["class"] != "building":
            continue
        k = [k for s, k in f["external_keys"] if s.startswith("org.osm.")]
        if k:
            out[k[0]] = f["feature_id"]
    return out


def _fact(value, src, ids, label="OBSERVED", note=None):
    s = {"osm": OSM_SOURCE, "baltimore_rp": BALT_SOURCE, "md_parcels": MD_SOURCE}[src]
    f = {"value": value, "source": {"osm": "OpenStreetMap building tags",
                                    "baltimore_rp": "Baltimore City Real Property parcels",
                                    "md_parcels": "Maryland iMAP parcel points (SDAT)"}[src],
         "licence_class": s["licence_class"], "licence": s["licence"], "attribution": s["attribution"],
         "label": label, "ids": ids}
    if note:
        f["note"] = note
    return f


def facades(a):
    rel = Release(a.release)
    region, bbox, epsg = _region(a.region)
    w2r = Wgs84ToRegion(epsg)
    osm, _ = load_osm(_Inp(a.osm), bbox, epsg)
    fid_of = _release_buildings(rel)
    bld = {r.key: r for r in osm["building"] if r.key in fid_of}
    keys = sorted(bld)
    geoms = [bld[k].geom for k in keys]
    facts = {k: {} for k in keys}
    stats = {"osm_floors": 0, "osm_wall": 0, "years": 0, "years_mixed_skipped": 0, "houses": 0, "md_wall": 0,
             "md_floors": 0}
    for k in keys:
        t = bld[k].tags
        lv = t.get("building:levels", "").strip()
        if lv.isdigit() and 1 <= int(lv) <= 60:
            facts[k]["floors"] = _fact(int(lv), "osm", [f"osm:{k}"])
            stats["osm_floors"] += 1
        mat = OSM_MATERIAL.get(t.get("building:material", "").strip().lower())
        col = t.get("building:colour", "").strip().lower()
        rgb = CSS.get(col)
        if rgb is None and len(col) == 7 and col.startswith("#"):
            try:
                rgb = tuple(int(col[i:i + 2], 16) for i in (1, 3, 5))
            except ValueError:
                rgb = None
        if mat or rgb:
            w = {}
            if mat:
                w["material"] = mat
            if rgb:
                w["rgb"] = list(rgb)
            facts[k]["wall"] = _fact(w, "osm", [f"osm:{k}"])
            stats["osm_wall"] += 1
    if a.baltimore_real_property:
        parcels = _esri_polys(_esri(a.baltimore_real_property), w2r)
        ptree = shapely.STRtree([g for _, g in parcels])
        owner = {}
        for i, k in enumerate(keys):
            g = geoms[i]
            hits = [(parcels[j][0], parcels[j][1], shapely.intersection(g, parcels[j][1]).area)
                    for j in ptree.query(g, predicate="intersects")]
            hits = [h for h in hits if h[2] > 0.5]
            area = g.area
            by_year = {}
            for at, p, ia in hits:
                y = at.get("YEAR_BUILD")
                if isinstance(y, int) and 1700 <= y <= 2030:
                    by_year[y] = by_year.get(y, 0.0) + ia
            if by_year:
                y, ia = max(by_year.items(), key=lambda kv: (kv[1], -kv[0]))
                if ia >= YEAR_SHARE * area:
                    pins = sorted(_pid(at) for at, p, x in hits if at.get("YEAR_BUILD") == y)
                    note = ("assessor year; 1900 and 1920 are frequent and may be placeholders (HYPOTHESIS)"
                            if y in (1900, 1920) else None)
                    facts[k]["construction_year"] = _fact(y, "baltimore_rp", [f"baltimore_rp:{p}" for p in pins],
                                                          note=note)
                    stats["years"] += 1
                else:
                    stats["years_mixed_skipped"] += 1
            own = max(hits, key=lambda h: h[2], default=None)          # FELLS-4: the lot this footprint is on
            if own is not None and own[2] >= GROUP_SHARE * area:
                owner.setdefault(_pid(own[0]), []).append(k)
            lots = [(at, p) for at, p, ia in hits if ia >= LOT_INSIDE * p.area]
            if len(lots) >= 2:
                sides = []
                for at, p in lots:
                    r = shapely.minimum_rotated_rectangle(p)
                    c = np.asarray(r.exterior.coords)[:4]
                    e = np.hypot(*np.diff(np.vstack([c, c[:1]]), axis=0).T)
                    sides.append(float(min(e)))
                wdt = round(statistics.median(sides), 2)
                if 2.5 <= wdt <= 12.0:
                    facts[k]["houses"] = _fact({"width_m": wdt}, "baltimore_rp",
                                               [f"baltimore_rp:{_pid(at)}" for at, _ in lots],
                                               label="DEDUCED",
                                               note=f"median short side of {len(lots)} whole lots inside the footprint")
                    stats["houses"] += 1
        for pid, ks in sorted(owner.items()):     # one property record over several footprints: one appearance
            ks = [k for k in ks if "houses" not in facts[k]]
            if len(ks) >= 2 and pid != "unknown":
                for k in ks:
                    facts[k]["group"] = _fact({"key": f"baltimore_rp:{pid}"}, "baltimore_rp", [f"baltimore_rp:{pid}"],
                                              label="DEDUCED",
                                              note=f"{len(ks)} released footprints lie mostly on this one lot")
                stats["grouped_buildings"] = stats.get("grouped_buildings", 0) + len(ks)
                stats["groups"] = stats.get("groups", 0) + 1
    if a.maryland_parcels:
        pts = _esri(a.maryland_parcels)
        xy = np.array([[p["geometry"]["x"], p["geometry"]["y"]] for p in pts], np.float64)
        x, y = w2r(xy[:, 0], xy[:, 1])
        P = shapely.points(np.column_stack([x, y]))
        for i, k in enumerate(keys):
            inside = [j for j in np.nonzero(shapely.contains(geoms[i], P))[0]]
            if not inside:
                continue
            oid = [f"md_parcels:OBJECTID {pts[j]['attributes'].get('OBJECTID')}" for j in inside]
            mats = [MD_MATERIAL.get(pts[j]["attributes"].get("DESCCNST")) for j in inside]
            known = [m for m in mats if m]
            if known and "wall" not in facts[k]:
                m = max(set(known), key=known.count)
                if known.count(m) >= MD_SHARE * len(inside):
                    facts[k]["wall"] = _fact({"material": m}, "md_parcels", oid)
                    stats["md_wall"] += 1
            st = [pts[j]["attributes"].get("BLDG_STORY") for j in inside]
            st = [s for s in st if isinstance(s, int) and 1 <= s <= 60]
            if st and "floors" not in facts[k]:
                m = max(set(st), key=st.count)
                if st.count(m) >= MD_SHARE * len(inside):
                    facts[k]["floors"] = _fact(m, "md_parcels", oid)
                    stats["md_floors"] += 1
    sources = {"osm": OSM_SOURCE}
    if a.baltimore_real_property:
        sources["baltimore_rp"] = BALT_SOURCE
    if a.maryland_parcels:
        sources["md_parcels"] = MD_SOURCE
    doc = {"kind": OBS_KIND, "frame": rel.frame_digest, "producer": "tools/beamng/place_evidence.py facades (FELLS-1)",
           "sources": sources,
           "buildings": {fid_of[k]: {"facts": facts[k]} for k in keys if facts[k]}}
    Path(a.out).write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n")
    print(json.dumps({"buildings": len(doc["buildings"]), **stats}))


def trees(a):
    rel = Release(a.release)
    region, bbox, epsg = _region(a.region)
    w2r = Wgs84ToRegion(epsg)
    veg = json.loads(Path(a.vegetation).read_bytes())
    pos = {t["key"]: (t["x_mm"] / 1000.0, t["y_mm"] / 1000.0) for t in veg["trees"]}
    doc = json.loads(Path(a.osm).read_bytes())
    nodes = [e for e in doc["elements"] if e.get("type") == "node" and (e.get("tags") or {}).get("natural") == "tree"]
    nx, ny = w2r(np.array([n["lon"] for n in nodes], np.float64), np.array([n["lat"] for n in nodes], np.float64))
    N = np.column_stack([nx, ny]) if nodes else np.zeros((0, 2))
    keep, drop, rel_xy = {}, [], {}
    for f in rel.features()["features"]:
        if f["class"] != "tree":
            continue
        k = [k for s, k in f["external_keys"] if k.startswith("tree:")]
        if not k or k[0][5:] not in pos:
            drop.append(f["feature_id"])          # no lidar position to compare: not confirmed
            continue
        p = np.array(pos[k[0][5:]])
        rel_xy[f["feature_id"]] = p
        d = np.hypot(*(N - p).T) if len(N) else np.array([])
        j = int(np.argmin(d)) if len(d) else -1
        if j >= 0 and d[j] <= a.within_m:
            keep[f["feature_id"]] = {"osm": f"node/{nodes[j]['id']}", "distance_m": round(float(d[j]), 2)}
        else:
            drop.append(f["feature_id"])
    out = {"kind": TREE_KIND, "frame": rel.frame_digest,
           "producer": "tools/beamng/place_evidence.py trees (FELLS-1)",
           "rule": f"a released lidar tree is CONFIRMED when an OSM natural=tree node lies within {a.within_m} m "
                   "(horizontal, region CRS); unconfirmed trees are left out by --tree-evidence",
           "sources": {"osm": OSM_SOURCE, "lidar": "release tree features (us.usgs.3dep.canopy candidates)"},
           "confirmed": dict(sorted(keep.items())), "unconfirmed": sorted(drop),
           "counts": {"released": len(keep) + len(drop), "confirmed": len(keep), "unconfirmed": len(drop),
                      "osm_tree_nodes": len(nodes)}}
    Path(a.out).write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
    print(json.dumps(out["counts"]))
    if a.eval_points:                              # private comparison only: never written into the file
        f = _esri(a.eval_points)
        xy = np.array([[p["geometry"]["x"], p["geometry"]["y"]] for p in f if p.get("geometry")], np.float64)
        ex, ey = w2r(xy[:, 0], xy[:, 1])
        E = np.column_stack([ex, ey])

        def near(p, r):
            return bool((np.hypot(*(E - p).T) <= r).any())
        allp = list(rel_xy.items())
        kept = [p for fid, p in allp if fid in keep]
        dropped = [p for fid, p in allp if fid not in keep]
        print(json.dumps({"eval_points": len(E),
                          "released_within_3m": sum(near(p, 3.0) for _, p in allp),
                          "confirmed_within_3m": sum(near(p, 3.0) for p in kept),
                          "unconfirmed_within_3m": sum(near(p, 3.0) for p in dropped),
                          "released": len(allp), "confirmed": len(kept)}))


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("trees", "facades"):
        s = sub.add_parser(name)
        s.add_argument("--release", required=True)
        s.add_argument("--region", required=True)
        s.add_argument("--osm", required=True)
        s.add_argument("--out", required=True)
    t = sub.choices["trees"]
    t.add_argument("--vegetation", required=True)
    t.add_argument("--within-m", type=float, default=3.0)
    t.add_argument("--eval-points", default=None)
    f = sub.choices["facades"]
    f.add_argument("--baltimore-real-property", default=None)
    f.add_argument("--maryland-parcels", default=None)
    a = ap.parse_args(argv)
    (trees if a.cmd == "trees" else facades)(a)


if __name__ == "__main__":
    main()
