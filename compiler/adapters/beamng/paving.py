"""PAV-1 (DESIGN_PAV1.md 3.3): plaza paving EVIDENCE, opt-in `--plaza-paving SPEC` (needs --road-look).

ONE owner of which look a walk surface or a pedestrian area gets from facts, area tags and tag learning. It never
draws: it hands road.RoadLook the same override structure the FELLS-5 waterfront file uses ({"features": {fid:
decision}, "ground": [(polygon, decision)]}), merged AFTER an existing override set (an existing decision is never
replaced; conflicts are counted). road.py stays the owner of the drawn surface (material swap, exact polygon cuts).

Evidence order (earlier wins): E1 OBSERVED facts of the spec (way -> that walk feature; area -> ground inside it and
walk features with >= half their drawn area inside it); E2 OBSERVED surface tag of a pedestrian area (place=square,
highway=pedestrian + area=yes, area:highway=*); E3 INFERRED tag learning: surface=paving_stones does not say the
material, so a paving_stones walk takes the look OBSERVED decisions give to >= 3 paving_stones walks within 150 m when
>= 80 % agree; OFF unless the spec sets rules.tag_learning true (owner decision 2026-12-10: not shipped until aerial
imagery confirms it). No random draws; sorted iteration.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np

from . import road as RL

KIND = "o3e-paving-spec@1"
STYLE_VERSION = "o3e-plaza-paving@1"
LOOKS = ("brick", "sett", "sidewalk", "boards")
OBS_LABELS = ("OBSERVED", "PUBLISHED")
AREA_MEMBER_SHARE = 0.5          # a walk feature belongs to an area when this share of its drawn area is inside it
LEARN_R_M = 150.0                # E3 (ESTIMATES, DESIGN_PAV1.md 3.3)
LEARN_MIN_N = 3
LEARN_AGREE = 0.8
AMBIGUOUS = ("paving_stones",)   # OSM surface values that do not name the material
MAX_SOURCE_BYTES = 200_000_000


class PavingError(ValueError):
    pass


def _is_area(tags) -> bool:
    if tags.get("place") == "square":
        return True
    if tags.get("highway") == "pedestrian" and tags.get("area") == "yes":
        return True
    return "area:highway" in tags


def load_spec(path) -> dict:
    p = Path(path)
    raw = p.read_bytes()
    try:
        doc = json.loads(raw)
    except ValueError as e:
        raise PavingError(f"{p.name}: not JSON ({e})")
    if not isinstance(doc, dict) or doc.get("kind") != KIND:
        raise PavingError(f"{p.name}: kind {doc.get('kind') if isinstance(doc, dict) else None!r}, want {KIND}")
    rules = doc.get("rules", {})
    if not isinstance(rules, dict) or any(k not in ("area_tags", "tag_learning") or not isinstance(v, bool)
                                          for k, v in rules.items()):
        raise PavingError(f"{p.name}: rules must be {{area_tags: bool, tag_learning: bool}}")
    data = {}
    for name, src in sorted(doc.get("sources", {}).items()):
        if src.get("format") != "osm-overpass-json":
            raise PavingError(f"source {name}: unknown format {src.get('format')!r}")
        f = Path(src["path"])
        f = f if f.is_absolute() else p.parent / f
        if not f.is_file():
            raise PavingError(f"source {name}: {f.name} missing")
        b = f.read_bytes()
        if len(b) > MAX_SOURCE_BYTES or hashlib.sha256(b).hexdigest() != src.get("sha256"):
            raise PavingError(f"source {name}: sha256 mismatch")
        data[name] = json.loads(b)
    for k, it in enumerate(doc.get("facts", [])):
        lab = it.get("label")
        if not isinstance(lab, str) or lab.split(" ")[0] not in OBS_LABELS:
            raise PavingError(f"facts[{k}]: label must start with one of {OBS_LABELS}")
        if not isinstance(it.get("source"), str) or not it["source"]:
            raise PavingError(f"facts[{k}]: source required")
        if it.get("look") not in LOOKS:
            raise PavingError(f"facts[{k}]: look {it.get('look')!r} not in {LOOKS}")
        if sum(x in it for x in ("osm", "osm_area", "polygon_lonlat")) != 1:
            raise PavingError(f"facts[{k}]: exactly one of osm, osm_area, polygon_lonlat")
        if "polygon_lonlat" in it and (not isinstance(it["polygon_lonlat"], list) or len(it["polygon_lonlat"]) < 3):
            raise PavingError(f"facts[{k}]: polygon needs 3 or more vertices")
        if "osm_area" in it and not data:
            raise PavingError(f"facts[{k}]: osm_area needs an OSM source")
    doc["_data"] = data
    doc["_digest"] = hashlib.sha256(raw).hexdigest()
    return doc


class Paving:
    def __init__(self, rel, spec_path, log=print):
        from . import furniture as FU
        import shapely
        self.log = log
        self.spec = load_spec(spec_path)
        _, self.wgs, _, georef = FU.georef(rel)
        rules = self.spec.get("rules", {})
        # owner decision 2026-12-10: E3 tag learning is OFF unless the spec turns it on (aerial confirmation first)
        self.rules = {"area_tags": rules.get("area_tags", True), "tag_learning": rules.get("tag_learning", False)}
        self.report = {"style": STYLE_VERSION, "spec_sha256": self.spec["_digest"], "georef": georef,
                       "rules": dict(self.rules), "counts": {}, "facts": [], "learned": []}
        # OSM ways of the sources (closed rings for areas), "way/1" -> (tags, xy (n,2))
        self.ways = {}
        for name in sorted(self.spec["_data"]):
            els = self.spec["_data"][name].get("elements", [])
            nodes = {e["id"]: (e["lon"], e["lat"]) for e in els if e.get("type") == "node" and "lon" in e}
            for e in sorted(els, key=lambda e: (e.get("type", ""), int(e.get("id", 0)))):
                if e.get("type") != "way":
                    continue
                if e.get("geometry"):
                    ll = [(q["lon"], q["lat"]) for q in e["geometry"] if q]
                else:
                    ll = [nodes[n] for n in e.get("nodes", []) if n in nodes]
                if len(ll) >= 2:
                    a = np.asarray(ll, np.float64)
                    self.ways[f"way/{e['id']}"] = (e.get("tags", {}), self.wgs(a[:, 0], a[:, 1]))
        # released walk features: osm keys, surface tag, drawn plan triangles
        feats = rel.features()["features"]
        self.by_key, self.attrs, self.cls = {}, {}, {}
        for f in feats:
            if f["class"] not in RL.CARRIAGEWAY_CLASSES + ("footway",):
                continue
            a = dict(f.get("attributes", []))
            if not RL.walk_feature(f["class"], a):
                continue
            self.attrs[f["feature_id"]], self.cls[f["feature_id"]] = a, f["class"]
            for src, key in f.get("external_keys", []) or []:
                if src == "org.osm.overpass":
                    self.by_key.setdefault(key, []).append(f["feature_id"])
        tris = {}
        for vm in rel.visual_meshes():
            if vm["feature_id"] in self.attrs and len(vm["T"]):
                C = vm["P"][vm["T"]]
                n = np.cross(C[:, 1] - C[:, 0], C[:, 2] - C[:, 0])
                tris.setdefault(vm["feature_id"], []).append(C[n[:, 2] > 0])
        self.cen, self.area, self.hull = {}, {}, {}
        for fid in sorted(tris):
            C = np.concatenate(tris[fid])
            if not len(C):
                continue
            e1, e2 = C[:, 1, :2] - C[:, 0, :2], C[:, 2, :2] - C[:, 0, :2]
            self.area[fid] = 0.5 * np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0])
            self.cen[fid] = C.mean(axis=1)[:, :2]
            self.hull[fid] = shapely.multipoints(C.reshape(-1, 3)[:, :2]).convex_hull

    def _cnt(self, what, n=1):
        self.report["counts"][what] = self.report["counts"].get(what, 0) + n

    def _members(self, poly):
        """Walk features with >= AREA_MEMBER_SHARE of their drawn area inside the plan polygon."""
        import shapely
        g = shapely.Polygon(np.asarray(poly, np.float64)[:, :2])
        g = g if g.is_valid else shapely.make_valid(g)
        out = []
        for fid in sorted(self.cen):
            a = self.area[fid]
            if a.sum() <= 0:
                continue
            ins = shapely.contains_xy(g, self.cen[fid][:, 0], self.cen[fid][:, 1])
            if float(a[ins].sum() / a.sum()) >= AREA_MEMBER_SHARE:
                out.append(fid)
        return out

    def overrides(self, base=None) -> dict:
        """-> merged overrides for road.RoadLook: `base` (e.g. the waterfront file's) first, never replaced."""
        base = base or {"features": {}, "ground": [], "colours": {}}
        feats = dict(base.get("features", {}))
        ground = list(base.get("ground", []))
        taken = set(feats)

        def put(fid, d, why):
            if fid in feats:
                old = feats[fid]
                self._cnt(f"{why}: already decided ({'same' if old[1] == d[1] else 'other'} look), kept")
                return False
            feats[fid] = d
            self._cnt(f"{why}: features")
            return True

        # E1 OBSERVED facts
        for k, it in enumerate(self.spec.get("facts", [])):
            d = ("look", it["look"], f"{it['label']}; {it['source']}", f"plaza-paving fact[{k}]: {it.get('note', '')}"
                 .rstrip(": "))
            rec = {"fact": k, "look": it["look"], "label": it["label"], "features": []}
            if "osm" in it:
                hits = self.by_key.get(it["osm"], [])
                if not hits:
                    self._cnt("E1 fact way absent in the release (or not a walk feature)")
                for fid in sorted(hits):
                    if put(fid, d, "E1 fact way") or feats[fid][1] == it["look"]:
                        rec["features"].append(fid)
                rec["key"] = it["osm"]
            else:
                if "osm_area" in it:
                    w = self.ways.get(it["osm_area"])
                    if w is None:
                        self._cnt("E1 fact area absent in the source")
                        continue
                    poly, rec["key"] = w[1], it["osm_area"]
                else:
                    a = np.asarray(it["polygon_lonlat"], np.float64)
                    poly, rec["key"] = self.wgs(a[:, 0], a[:, 1]), "polygon"
                ground.append((poly, d))
                self._cnt("E1 fact area: ground polygons")
                for fid in self._members(poly):
                    if put(fid, d, "E1 fact area member") or feats[fid][1] == it["look"]:
                        rec["features"].append(fid)
            self.report["facts"].append(rec)
        # E2 OBSERVED surface tags of pedestrian areas
        if self.rules["area_tags"]:
            for key in sorted(self.ways):
                tags, xy = self.ways[key]
                if not _is_area(tags) or len(xy) < 4 or np.linalg.norm(xy[0] - xy[-1]) > 1e-6:
                    continue
                look = RL.SURFACE_LOOKS.get(tags.get("surface"))
                if look is None:
                    continue
                d = ("look", look, "OBSERVED surface tag (pedestrian area)", f"plaza-paving area tag {key} "
                     f"surface={tags.get('surface')}")
                ground.append((xy, d))
                self._cnt("E2 area tag: ground polygons")
                for fid in self._members(xy):
                    put(fid, d, "E2 area tag member")
        # E3 INFERRED tag learning for walks whose surface tag does not name the material
        if self.rules["tag_learning"]:
            obs = [f for f in sorted(feats) if f in self.attrs and str(feats[f][2]).split(" ")[0] in OBS_LABELS
                   and self.attrs[f].get(RL.SURFACE_ATTR) in AMBIGUOUS and f in self.hull]
            import shapely
            for fid in sorted(self.attrs):
                s = self.attrs[fid].get(RL.SURFACE_ATTR)
                if fid in feats or s not in AMBIGUOUS or fid not in self.hull:
                    continue
                near = [o for o in obs if shapely.distance(self.hull[fid], self.hull[o]) <= LEARN_R_M]
                if len(near) < LEARN_MIN_N:
                    continue
                looks = {}
                for o in near:
                    looks[feats[o][1]] = looks.get(feats[o][1], 0) + 1
                top, n = sorted(looks.items(), key=lambda kv: (-kv[1], kv[0]))[0]
                if n / len(near) < LEARN_AGREE:
                    self._cnt("E3 tag learning: no agreement")
                    continue
                d = ("look", top, f"INFERRED (surface={s} names no material; {n} of {len(near)} OBSERVED {s} walks "
                     f"within {LEARN_R_M:.0f} m are {top})", "plaza-paving tag learning")
                put(fid, d, "E3 tag learning")
                self.report["learned"].append({"feature": fid, "look": top, "observed_near": len(near), "agree": n})
        self.report["counts"] = dict(sorted(self.report["counts"].items()))
        self.report["features_decided"] = len(set(feats) - taken)
        self.log(f"plaza paving: {self.report['counts']}")
        return {"features": feats, "ground": ground, "colours": dict(base.get("colours", {}))}
