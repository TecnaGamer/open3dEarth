"""FELLS-1: evidence files for a BeamNG build of an OSM-based (`generic` profile) release, from data already on disk.

  $PY -I -B tools/beamng/place_evidence.py trees --release <rel dir> --region <region json> --osm <overpass.json>
        --vegetation <vegetation.json> --out <tree_evidence.json> [--within-m 3.0] [--eval-points <esri json>]
  $PY -I -B tools/beamng/place_evidence.py facades --release <rel dir> --region <region json> --osm <overpass.json>
        --out <facade_observations.json> [--baltimore-real-property <esri json>] [--base-observations <obs.json>]
        [--md-cama <dir> ... --exclude <private json> [--cama-apply floors,...] [--cama-validated floors,...]]

trees: kind o3e-tree-evidence@1. A released tree (lidar candidate, existence INFERRED) is CONFIRMED only when an OSM
  natural=tree node lies within --within-m of its lidar position (both in the region CRS; the tree's lidar key is its
  release external key). Everything else is listed as unconfirmed; `run.py build --tree-evidence` leaves those out
  (visual AND collision). --eval-points: a private comparison only (printed, never an input of the file).
facades: kind o3e-facade-observations@1 (facade.py), keyed by release building feature id via its OSM key.
  OPEN facts: OSM building:levels -> floors, building:material / building:colour -> wall (ODbL); Baltimore City Real
  Property parcels (item licence CC BY 3.0 Unported, as stated on the item) -> construction_year (YEAR_BUILD, area
  majority >= 60 %) and houses.width_m (median short side of the whole lots inside a footprint, >= 2 lots).
  FACT-1 (replaces the FELLS-1 PRIVATE md_parcels facts): Maryland iMAP parcel points joined to CAMA building
  records -> floors (BLDG_STORY, else "N Story" style text), wall (DESCCNST / BL_DSCCLSS), shop (use fields); OPEN
  through terms record us.md.imap-cama@1 (user decision 2026-12-09); basement, half_storey and frame/masonry
  wall_class are kept under top-level `unapplied` (no loader name), differing values under `conflicts`. Existing
  OSM / photo facts win. The private --exclude list is required: excluded buildings get no CAMA record of any kind.
  Every fact cites its source key in `ids`.
Inputs are untrusted downloads: JSON is parsed, nothing is executed. Run with `python -I`.
"""
from __future__ import annotations

import argparse
import json
import re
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

# FACT-1: Maryland iMAP CAMA / parcel-point facts (replaces the FELLS-1 PRIVATE md_parcels path). OPEN only through
# the terms record below (compiler/terms/registry.json); the source record names it instead of a free licence text.
CAMA_TERMS = "us.md.imap-cama@1"
CAMA_NS = "md_cama"
CAMA_ATTRIBUTION = "State of Maryland (MD iMAP, SDAT, MDP)"
CAMA_FACTS = ("floors", "wall", "shop")                       # names the facade loader knows
CAMA_UNAPPLIED = ("basement", "half_storey", "wall_class")    # no loader name yet: kept under `unapplied`
CAMA_APPLY_DEFAULT = ()          # FACT-1 photo validation: no class met its bar (handoffs/FACT-1-final.md)
CAMA_MATERIAL = {"CNST Brick": "brick", "CNST Brick Face": "brick", "CNST Stucco": "render",
                 "CNST Concrete": "concrete", "CNST Block": "concrete", "CNST Frame": "frame", "CNST Siding": "frame",
                 "CNST 1/2 Brick Frame": "mixed", "CNST 1/2 Brick Siding": "mixed"}
CAMA_WALL = {"brick", "render", "concrete"}                   # classes the facade palette has; others: wall_class
CAMA_SHOP_WORDS = ("STORE", "RESTAURANT", "Retail", "Bar / Tavern", "Mixed Residential / Retail")
CAMA_STORY_RE = re.compile(r"(\d+(?:\.5)?|\d+ 1/2) Story", re.I)
CAMA_MAX_STOREYS = 60
EXCLUDE_BUFFER_M = 1.0          # parcel points this close to an excluded footprint are dropped before matching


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


def cama_source(registry_path=ROOT / "compiler" / "terms" / "registry.json"):
    """FACT-1: the md_cama file-level source record, built from the terms record CAMA_TERMS. Fails closed (ValueError)
    unless exactly one such record exists and it carries the OPEN fact class and the recorded user decision."""
    reg = json.loads(Path(registry_path).read_bytes())
    recs = [r for r in reg.get("records", []) if f"{r.get('terms_id')}@{r.get('version')}" == CAMA_TERMS]
    if len(recs) != 1:
        raise ValueError(f"terms record {CAMA_TERMS} not found exactly once in {registry_path}")
    r = recs[0]
    dec = r.get("decision") or {}
    if r.get("fact_class") != "OPEN" or not dec.get("ref") or not dec.get("text") or not r.get("terms_text"):
        raise ValueError(f"terms record {CAMA_TERMS} does not record an OPEN fact class with a decision and terms text")
    return {"licence_class": "OPEN", "terms": CAMA_TERMS, "terms_text": r["terms_text"],
            "decision": f"{dec['text']} ({dec['ref']})", "attribution": CAMA_ATTRIBUTION,
            "file": "parcel_points*.json, cama_building*.json"}


def load_cama(dirs):
    """Parcel points and CAMA building records from MD iMAP query files in `dirs` (south and north pulls), deduped by
    OBJECTID. Untrusted JSON, parsed only. -> (points [feature], cama building records by ACCTID)."""
    pts, cb = {}, {}
    for d in dirs:
        for stem, out in (("parcel_points", pts), ("cama_building", cb)):
            files = [p for p in sorted(Path(d).glob(stem + "*.json")) if not p.name.endswith(".layer.json")]
            for p in files:
                doc = json.loads(p.read_bytes())
                if doc.get("spatialReference", {}).get("wkid") not in (4326, 4269, None):
                    raise ValueError(f"{p}: expected WGS 84 lon/lat Esri JSON")
                for f in doc["features"]:
                    out.setdefault(f["attributes"]["OBJECTID"], f)
    by_acct = {}
    for oid, f in sorted(cb.items()):
        by_acct.setdefault(str(f["attributes"].get("ACCTID")), []).append(f["attributes"])
    return [pts[k] for k in sorted(pts)], by_acct


def _cama_story(text):
    m = CAMA_STORY_RE.search(text or "")
    if not m:
        return None
    s = m.group(1)
    return float(s.split()[0]) + 0.5 if "1/2" in s else float(s)


def _major(vals):
    """MD_SHARE majority of the non-None values -> (value | 'mixed' | None)."""
    vals = [v for v in vals if v is not None]
    if not vals:
        return None
    m = max(sorted(set(vals), key=str), key=vals.count)
    return m if vals.count(m) >= MD_SHARE * len(vals) else "mixed"


def cama_facts(keys, geoms, pts, cama_by_acct, to_reg, excluded_geoms, validated=()):
    """FACT-1: per building key -> {fact name: fact record} for the CAMA facts (CAMA_FACTS + CAMA_UNAPPLIED).
    Parcel points inside a footprint (minus parking spaces and minus points within EXCLUDE_BUFFER_M of an excluded
    footprint) are joined to CAMA building records by account. Rules (research/places/IMAP_SURVEY.md 4.1):
    storeys = majority BLDG_STORY, else the majority "N Story" of the style texts (DESCSTYL, BL_DSCSTYL); floors =
    whole storeys, a .5 storey is `half_storey`; basement from "With Basement"; wall from DESCCNST (commercial records:
    BL_DSCCLSS); shop when any use field names retail, a store, restaurant or bar. Label OBSERVED for fact names in
    `validated`, else INFERRED."""
    out = {k: {} for k in keys}
    if not pts:
        return out
    xy = np.array([[p["geometry"]["x"], p["geometry"]["y"]] for p in pts], np.float64)
    x, y = to_reg(xy[:, 0], xy[:, 1])
    P = shapely.points(np.column_stack([x, y]))
    drop = np.zeros(len(pts), bool)
    for g in excluded_geoms:
        drop |= shapely.contains(shapely.buffer(g, EXCLUDE_BUFFER_M), P)

    def fact(name, value, ids, method, vint):
        return {"value": value, "source": "Maryland iMAP CAMA and parcel points (SDAT)", "licence_class": "OPEN",
                "attribution": CAMA_ATTRIBUTION, "label": "OBSERVED" if name in validated else "INFERRED",
                "ids": sorted(set(ids)), "method": method,
                "note": f"assessor record, vintage {vint}; terms {CAMA_TERMS}"}
    for i, k in enumerate(keys):
        inside = [j for j in np.nonzero(shapely.contains(geoms[i], P))[0] if not drop[j]]
        recs = [pts[j]["attributes"] for j in inside if pts[j]["attributes"].get("DESCBLDG") != "DWEL Parking Space"]
        if not recs:
            continue
        pid = [f"{CAMA_NS}:parcel_points OBJECTID {r.get('OBJECTID')}" for r in recs]
        cbs = [c for ac in sorted({str(r.get("ACCTID")) for r in recs}) for c in cama_by_acct.get(ac, [])]
        cid = [f"{CAMA_NS}:cama_building OBJECTID {c.get('OBJECTID')}" for c in cbs]
        vint = "SDAT " + ",".join(sorted({str(r.get("SDATDATE")) for r in recs})) + \
            ("; CAMA " + ",".join(sorted({str(c.get("CAMADATE")) for c in cbs})) if cbs else "")
        st_b = [float(r["BLDG_STORY"]) if isinstance(r.get("BLDG_STORY"), (int, float)) and r["BLDG_STORY"] > 0
                else None for r in recs]
        st, method, ids = _major(st_b), "BLDG_STORY", pid
        if st in (None, "mixed"):
            st = _major([_cama_story(r.get("DESCSTYL")) for r in recs] + [_cama_story(c.get("BL_DSCSTYL")) for c in cbs])
            method, ids = "storeys in style text (DESCSTYL, BL_DSCSTYL)", pid + cid
        if isinstance(st, float) and 1.0 <= st <= CAMA_MAX_STOREYS:
            out[k]["floors"] = fact("floors", int(st), ids, method, vint)
            if st % 1:
                out[k]["half_storey"] = fact("half_storey", True, ids, method, vint)
        bas = _major([("With Bas" in (r.get("DESCSTYL") or "")) if _cama_story(r.get("DESCSTYL")) else None
                      for r in recs])
        if isinstance(bas, bool):
            out[k]["basement"] = fact("basement", bas, pid, "DESCSTYL text 'With Basement'", vint)
        mat, mmethod, mids = _major([CAMA_MATERIAL.get(r.get("DESCCNST")) for r in recs]), "DESCCNST", pid
        if mat is None:                         # commercial records carry no DESCCNST; their CAMA class does
            mat = _major(["masonry" if "Masonry" in (c.get("BL_DSCCLSS") or "") else
                          "frame" if "Wood Frame" in (c.get("BL_DSCCLSS") or "") else None for c in cbs])
            mmethod, mids = "BL_DSCCLSS", cid
        if mat in CAMA_WALL:
            out[k]["wall"] = fact("wall", {"material": mat}, mids, mmethod, vint)
        elif mat in ("frame", "masonry"):
            out[k]["wall_class"] = fact("wall_class", mat, mids, mmethod, vint)
        uses = [" ".join(str(r.get(f) or "") for f in ("DESCCIUSE", "DESCBLDG", "DESCLU")) for r in recs]
        out[k]["shop"] = fact("shop", any(any(w in u for w in CAMA_SHOP_WORDS) for u in uses), pid,
                              "use fields (DESCCIUSE, DESCBLDG, DESCLU)", vint)
    return out


def check_cama_record(name, f):
    """Strict schema of a CAMA fact record (applied or unapplied): fail closed (ValueError)."""
    ok = isinstance(f, dict) and set(f) == {"value", "source", "licence_class", "attribution", "label", "ids", "method",
                                            "note"} \
        and f["licence_class"] == "OPEN" and f["attribution"] == CAMA_ATTRIBUTION \
        and f["label"] in ("OBSERVED", "INFERRED") and isinstance(f["ids"], list) and f["ids"] \
        and all(isinstance(i, str) and i.startswith(CAMA_NS + ":") for i in f["ids"]) \
        and isinstance(f["method"], str) and isinstance(f["note"], str) and CAMA_TERMS in f["note"]
    v = f.get("value") if isinstance(f, dict) else None
    ok = ok and {"floors": isinstance(v, int) and not isinstance(v, bool) and 1 <= v <= CAMA_MAX_STOREYS,
                 "wall": isinstance(v, dict) and set(v) == {"material"} and v["material"] in CAMA_WALL,
                 "shop": isinstance(v, bool), "basement": isinstance(v, bool), "half_storey": v is True,
                 "wall_class": v in ("frame", "masonry")}.get(name, False)
    if not ok:
        raise ValueError(f"bad CAMA fact record {name!r}: {f!r}")


def merge_cama(facts, cf, fids, apply, stats):
    """FACT-1 precedence (one rule): existing facts (OSM levels, photo facts, city parcels) win. A CAMA fact whose name
    is in `apply` (and the loader knows) is written only where the building has no fact of that name; every other
    CAMA record goes to `unapplied`; a CAMA value that differs from the kept one is also listed in `conflicts`
    (painted brick is brick). facts: {key: {name: record}} (changed in place); cf: cama_facts output; fids: {key: fid}
    of the non-excluded buildings. -> (unapplied {fid: {name: record}}, conflicts [..])."""
    unapplied, conflicts = {}, []
    for k, fid in sorted(fids.items()):
        for n, f in sorted(cf.get(k, {}).items()):
            check_cama_record(n, f)
            have = facts.setdefault(k, {}).get(n)
            if n in CAMA_FACTS and n in apply and have is None:
                facts[k][n] = f
                stats[f"cama_{n}"] = stats.get(f"cama_{n}", 0) + 1
                continue
            if have is not None and have.get("value") != f["value"] and \
                    not (n == "wall" and isinstance(have.get("value"), dict) and
                         have["value"].get("material") in (f["value"]["material"], "painted")):
                conflicts.append({"feature_id": fid, "fact": n, "cama": f["value"], "kept": have.get("value"),
                                  "kept_source": have.get("source"), "kept_ids": list(have.get("ids") or [])[:3]})
                stats[f"cama_{n}_conflicts"] = stats.get(f"cama_{n}_conflicts", 0) + 1
            unapplied.setdefault(fid, {})[n] = f
    return unapplied, conflicts


def _cites(f, ns):
    return any(str(i).startswith(ns + ":") for i in f.get("ids") or ())


def _exclusion(path, fid_of, osm):
    """Private exclusion list (never in the repo): {"feature_ids": [...]} of this release and/or {"osm_keys": [...]}.
    Every entry must name a released building (a stale list fails closed). -> set of feature ids."""
    if not path:
        raise SystemExit("--md-cama needs --exclude (the private exclusion list; an empty list is explicit)")
    d = json.loads(Path(path).read_bytes())
    fids, okeys = set(d.get("feature_ids", [])), set(d.get("osm_keys", []))
    if not set(d) <= {"note", "feature_ids", "osm_keys"} or not fids <= set(fid_of.values()) or \
            not okeys <= set(fid_of):
        raise SystemExit(f"{path}: exclusion entries that are not buildings of this release (stale list?)")
    return fids | {fid_of[k] for k in okeys}


def _check_exclusion(doc, excl):
    """FACT-1 invariant, checked on the written document: no excluded building has a CAMA fact, an unapplied record
    or a conflict entry, and no CAMA fact anywhere names an excluded building."""
    bad = [fid for fid in excl if any(_cites(f, CAMA_NS) for f in doc["buildings"].get(fid, {}).get("facts", {}).values())
           or fid in doc.get("unapplied", {}) or any(c["feature_id"] == fid for c in doc.get("conflicts", []))]
    if bad:
        raise SystemExit(f"FACT-1 exclusion violated for {len(bad)} buildings")


def _fact(value, src, ids, label="OBSERVED", note=None):
    s = {"osm": OSM_SOURCE, "baltimore_rp": BALT_SOURCE}[src]
    f = {"value": value, "source": {"osm": "OpenStreetMap building tags",
                                    "baltimore_rp": "Baltimore City Real Property parcels"}[src],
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
    stats = {"osm_floors": 0, "osm_wall": 0, "years": 0, "years_mixed_skipped": 0, "houses": 0}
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
    sources = {"osm": OSM_SOURCE}
    if a.baltimore_real_property:
        sources["baltimore_rp"] = BALT_SOURCE
    if a.base_observations:               # FACT-1: start from an existing file (photo merges); drop old MD facts
        base = json.loads(Path(a.base_observations).read_bytes())
        if base.get("kind") != OBS_KIND or base.get("frame") != rel.frame_digest:
            raise SystemExit(f"{a.base_observations}: not an {OBS_KIND} file of release frame {rel.frame_digest}")
        key_of = {fid: k for k, fid in fid_of.items()}
        if not set(base.get("buildings", {})) <= set(key_of):
            raise SystemExit(f"{a.base_observations}: buildings that are not in this release")
        facts = {k: {} for k in keys}
        for fid, b in base["buildings"].items():
            for n, f in b.get("facts", {}).items():
                if _cites(f, "md_parcels") or _cites(f, CAMA_NS):
                    stats["base_md_facts_dropped"] = stats.get("base_md_facts_dropped", 0) + 1
                    continue
                facts.setdefault(key_of[fid], {})[n] = f
        sources = {k: v for k, v in base.get("sources", {}).items() if k not in ("md_parcels", CAMA_NS)}
    unapplied, conflicts = {}, []
    if a.md_cama:
        excl = _exclusion(a.exclude, fid_of, osm)
        src = cama_source()
        pts, by_acct = load_cama(a.md_cama)
        egeoms = [r.geom for r in osm["building"] if r.key in fid_of and fid_of[r.key] in excl]
        if len(egeoms) != len(excl):
            raise SystemExit("exclusion list names buildings without an OSM footprint in this release")
        live = [k for k in keys if fid_of[k] not in excl]
        cf = cama_facts(live, [bld[k].geom for k in live], pts, by_acct, w2r, egeoms, tuple(a.cama_validated))
        apply = set(a.cama_apply)
        unapplied, conflicts = merge_cama(facts, cf, {k: fid_of[k] for k in live}, apply, stats)
        sources[CAMA_NS] = src
        stats["excluded_buildings"] = len(excl)
        stats["cama_buildings"] = sum(1 for k in live if cf[k])
    doc = {"kind": OBS_KIND, "frame": rel.frame_digest,
           "producer": "tools/beamng/place_evidence.py facades (FELLS-1; FACT-1 CAMA facts)", "sources": sources,
           "buildings": {fid_of[k]: {"facts": facts[k]} for k in keys if facts.get(k)}}
    if a.md_cama:
        doc["unapplied"] = unapplied
        doc["conflicts"] = conflicts
        doc["cama"] = {"apply": sorted(apply), "validated": sorted(a.cama_validated),
                       "rule": "OSM levels and photo facts win; CAMA fills gaps; a differing value is a conflict, "
                               "not applied; names the facade loader lacks stay unapplied"}
        _check_exclusion(doc, excl)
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
    f.add_argument("--maryland-parcels", default=None, help="REPLACED by --md-cama (FACT-1); refused")
    f.add_argument("--md-cama", action="append", default=[], help="dir of MD iMAP parcel_points*/cama_building* files")
    f.add_argument("--exclude", default=None, help="private exclusion list (required with --md-cama)")
    f.add_argument("--base-observations", default=None, help="start from this observations file (drops MD facts)")
    f.add_argument("--cama-apply", default=",".join(CAMA_APPLY_DEFAULT),
                   type=lambda v: [x for x in v.split(",") if x], help="CAMA fact names written as applied facts")
    f.add_argument("--cama-validated", default="", type=lambda v: [x for x in v.split(",") if x],
                   help="CAMA fact names that passed the photo validation (label OBSERVED, else INFERRED)")
    a = ap.parse_args(argv)
    if a.cmd == "facades":
        if a.maryland_parcels:
            raise SystemExit("--maryland-parcels (PRIVATE md_parcels facts) was replaced by --md-cama (FACT-1)")
        if a.base_observations and a.baltimore_real_property:
            raise SystemExit("--base-observations already holds the city parcel facts; do not pass both")
        if not set(a.cama_apply) <= set(CAMA_FACTS) or not set(a.cama_validated) <= set(CAMA_FACTS + CAMA_UNAPPLIED):
            raise SystemExit(f"--cama-apply names must be in {CAMA_FACTS}")
    (trees if a.cmd == "trees" else facades)(a)


if __name__ == "__main__":
    main()
