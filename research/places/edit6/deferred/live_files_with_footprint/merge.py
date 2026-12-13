"""Merge of an ops layer into the scene build (observation boundary; DESIGN.md section 2).

Two-phase and pure until the decision is final (review round 1, finding 1):
  PLAN   every op is bound and checked against the pristine source records; an op with a problem is either fatal
         (on_conflict fail) or dropped from the plan (warn_skip); the plan is re-evaluated until it is stable, so a skipped op
         changes NOTHING and cannot overwrite an earlier edit;
  APPLY  the surviving ops are applied once, to copies, and the builder receives the merged records.
After the scene is built, `collect` compares every feature that no op targets with the LAYER-FREE baseline scene (post-merge
invariant: a clipped neighbour, a changed road or a dropped tree can never pass); a violation is attributed to the ops
whose footprints are near it and, if they are warn_skip, those ops are dropped and the scene is rebuilt (`run_with_ops`).
The unchanged exact ownership gate stays the authority. Nothing here runs unless a region declares an input of kind "ops".
"""
from __future__ import annotations

import copy
import dataclasses
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from .. import canon
from ..observations import Kind
from ..ownership_exact import OwnershipError
from . import OPS_VERSION, bind, certify, exact
from .exact import XPoly
from . import schema as S

STEP_EVIDENCE = {"ops-document": "PRESERVES", "ops-edit-observed": "PRESERVES", "ops-edit-inferred": "INFERS"}
KIND_INPUT = "ops"


def code_digest() -> str:
    d = Path(__file__).resolve().parent
    return canon.digest_obj([[p.name, canon.digest_bytes(p.read_bytes())] for p in sorted(d.glob("*.py"))])


def input_name(region: dict):
    names = sorted(n for n, s in region.get("inputs", {}).items() if s.get("kind") == KIND_INPUT)
    if len(names) > 1:
        raise S.OpsError("OPS_MULTIPLE_LAYERS", f"Milestone A takes one ops input per region, found {names}")
    return names[0] if names else None


def enabled(region: dict) -> bool:
    return input_name(region) is not None


def step_for(conf: str) -> str:
    return "ops-edit-observed@1" if conf == "observed" else "ops-edit-inferred@1"


def _conf(ops: list) -> str:
    return "observed" if all(o.get("confidence", "inferred") == "observed" for o in ops) else "inferred"


def new_key(layer: str, op: dict) -> str:
    """Key of a created tree: a content hash of the author-supplied stable key (`ekey`) or, without one, of its position.
    NEVER the op id: op ids must not reach any shipped product (A9)."""
    payload = {"layer": layer, "k": op["ekey"]} if "ekey" in op else {"layer": layer, "g": op.get("at")}
    if op.get("op") == "building.add":                  # EDIT-6: own namespace, an ekey is required (stable ids wait for item 16b)
        payload["c"] = "building"
    return f"e:{layer}/" + hashlib.sha256(canon.canonical_bytes(payload)).hexdigest()[:16]


class OpsGateError(OwnershipError):
    """The exact gate rejected the merged result; `attribution` names the edit ops that own the offending features."""
    def __init__(self, report, attribution):
        super().__init__(report)
        self.attribution = attribution
        self.code = "OPS_GATE_ATTRIBUTED"
        self.args = (self.args[0] + " | edits involved: " + (", ".join(a["op"] for a in attribution) or "none"),)


same_feature = certify.same_feature          # EXACT equality of every field the release encodes (certify.FIELDS) and the geometry


class Ctx:
    def __init__(self, region: dict, inp, name: str, skip: dict | None = None):
        self.region, self.inp, self.name = region, inp, name
        raw = inp.raw if getattr(inp, "raw", None) is not None else None
        if raw is None:
            raise S.OpsError("OPS_NOT_ENABLED", "the ops input was not read through sources.open_input (no bytes)")
        bb = region["bbox_mm"]
        doc = S.load_bytes(raw, bbox_mm=bb, region_name=region["name"])
        self.doc = bind.to_region_mm(doc, region.get("crs_epsg"))
        if self.doc is not doc:                     # wgs84_e7: the converted geometry must also lie inside the region
            S.raise_if(S.check_static(self.doc, bb, region["name"]))
        if inp.source_id != doc.source_id:
            raise S.OpsError("OPS_BAD_HEADER", f"the region input says source_id {inp.source_id!r}, the layer file says {doc.source_id!r}")
        self.layer = doc.layer
        self.digest = inp.digest
        self.ops = {o["id"]: o for o in self.doc.ops}
        self.skipped = dict(skip or {})             # op id -> problem dict (skip True): dropped from the plan
        self.runtime = []                           # problems found while/after building (collected by `collect`)
        self.entries = {}
        self.touched = {}                           # building feature key -> [ops]
        self.orig_tags = {}
        self.height_edit = {}
        self.height_result = {}
        self.roof_colour = {}
        self.tree_ops = {}
        self.tree_new = set()                       # keys of trees the ops layer CREATES (their source is the ops input)
        self.target_keys = set()                    # feature keys an op targets (exempt from the neighbour invariant)
        self.tree_geom_ops = []
        self.fp_ops = []                            # footprint ops that survived the plan (EDIT-6)
        self.fp_polys = []                          # [((op id, role), polygon metres)] = E
        self.geoms0, self.geoms1 = {}, {}           # S0 / S1 building polygons (source records before / after the merge)
        self.bsrc = ""                              # source_id of the building input (set by apply_buildings)
        self.vsrc = ""                              # source_id of the veg_obs input (set by the builder wrapper)
        self.cands = []                             # [(input kind, key, polygon)] captured from the builder
        self.cert = None                            # certificate report (finalize)
        self.rels, self.base_rels = [], []          # relations of the edited / baseline scene (set by run_with_ops)

    # ---- plan helpers ------------------------------------------------------------------------------------------------
    @staticmethod
    def _split(probs):
        skip = {p["op"]: p for p in probs if p.get("skip")}
        fatal = [p for p in probs if not p.get("skip")]
        return skip, fatal

    def _raise(self, fatal):
        raise S.OpsError(fatal[0]["code"], fatal[0]["message"], fatal[0]["op"], fatal)

    def _dup_keys(self, active):
        seen, probs = {}, []
        for o in active:
            if o["op"] in ("tree.add", "building.add"):
                k = (o["op"].split(".")[0], new_key(self.layer, o))
                if k in seen:
                    probs.append(bind._problem("OPS_CONFLICT", o, f"{o['id']} and {seen[k]} produce the same feature key "
                                                                  "(same geometry or same ekey)"))
                seen[k] = o["id"]
        return probs

    # ---- buildings -------------------------------------------------------------------------------------------------
    def apply_buildings(self, builder):
        recs = builder.osm["building"]
        geoms = {r.key: r.geom for r in recs}
        bops = [o for o in self.doc.ops if o["op"].startswith("building.")]
        skipped = dict(self.skipped)
        P = self.region["params"]
        for _ in range(len(bops) + 2):
            active = [o for o in bops if o["id"] not in skipped]
            entries, probs = bind.bind_buildings(active, geoms, key_of=lambda o: new_key(self.layer, o))
            probs += self._dup_keys([o for o in active if o["op"] == "building.add"])
            probs += self._footprint_problems(active, entries, recs, P)
            new, fatal = self._split(probs)
            if not fatal and not new:
                st = self._simulate(recs, active, entries)
                break
            if fatal:
                self._raise(fatal + list(new.values()))
            skipped.update({k: v for k, v in new.items() if k not in skipped})
        else:
            raise S.OpsError("OPS_CONFLICT", "building plan did not settle")
        self.skipped = skipped
        for k in ("touched", "orig_tags", "height_edit", "roof_colour", "target_keys", "entries"):
            setattr(self, k, st[k])
        self.fp_ops = [o for o in active if o["op"] in S.FOOTPRINT_OPS]
        osm_in = (getattr(builder, "inputs", None) or {}).get("osm")      # plan-only callers (check_region) pass a stub without inputs
        self.bsrc = osm_in.source_id if osm_in is not None else ""       # release identity of a building = (this source_id, key)
        self.geoms0 = geoms
        self.geoms1 = {r.key: r.geom for r in st["final"].values()}
        self.fp_polys = self._edit_polys(self.fp_ops, geoms)
        builder.osm["building"] = [st["final"][k] for k in sorted(st["final"])]

    @staticmethod
    def _edit_polys(ops, geoms) -> list:
        """E: the old polygon (replace, delete) and the new polygon (add, replace) of every footprint op, source metres"""
        out = []
        for o in ops:
            if o["op"] in ("building.replace", "building.delete"):
                out.append(((o["id"], "old"), geoms[o["target"]["key"]]))
            if o["op"] in ("building.add", "building.replace"):
                out.append(((o["id"], "new"), XPoly.from_op(o["geom"])))
        return out

    def _footprint_problems(self, active, entries, recs, P) -> list:
        """Plan-time checks of the footprint ops on the SOURCE records (pure): two ops whose edit polygons come within the
        contact distance (OPS_CONFLICT: order never resolves it), a new polygon below the minimum area (OPS_BAD_GEOMETRY),
        and the overlap of a new polygon with another building's interior (OPS_FOOTPRINT_OVERLAP unless neighbours: allow)."""
        e_by_op = {e["op"]: e for e in entries}
        fp = [o for o in active if o["op"] in S.FOOTPRINT_OPS and e_by_op[o["id"]]["status"] == "APPLIED"]
        if not fp:
            return []
        import shapely
        geoms = {r.key: r.geom for r in recs}
        d_c = certify.contact_distance_mm(P)
        try:
            polys = {o["id"]: [xp for _, g in self._edit_polys([o], geoms) for xp in certify.as_x(g)] for o in fp}
            for r in recs:
                certify.as_x(r.geom)
        except exact.DomainError as e:
            return [bind._problem("OPS_BAD_GEOMETRY", o, f"a polygon outside the numeric domain (finite, at most {exact.DOMAIN_M:g} m): {e}") for o in fp]
        probs = []
        ids = sorted(polys)
        for i, a in enumerate(ids):
            for b in ids[i + 1:]:
                if any(exact.within(p, q, d_c) for p in polys[a] for q in polys[b]):
                    for x, y in ((a, b), (b, a)):
                        probs.append(bind._problem("OPS_CONFLICT", self.ops[x], f"footprint ops {a} and {b} come within the contact "
                                                   f"distance ({d_c} mm) of each other; split them into separate layers or merge them"))
        min_area = int(P.get("min_area_mm2", 0))
        deleted = {o["target"]["key"] for o in fp if o["op"] == "building.delete"}
        replaced = {o["target"]["key"] for o in fp if o["op"] == "building.replace"}
        tree = shapely.STRtree([r.geom for r in recs]) if recs else None
        for o in fp:
            if o["op"] == "building.delete":
                continue
            xp = XPoly.from_op(o["geom"])
            if xp.area2_mm2() < 2 * min_area:                           # exact integer mm2, no float area
                probs.append(bind._problem("OPS_BAD_GEOMETRY", o, f"footprint area {float(xp.area2_mm2() / 2) / 1e6:.3f} m2 is below the region "
                                           f"minimum {min_area / 1e6:.3f} m2 (min_area_mm2)"))
                continue
            if o.get("neighbours", "report") == "allow":
                continue
            own = e_by_op[o["id"]]["key"]
            # EXACT policy: any positive-area overlap of another building's interior is refused, however small (touching is
            # allowed and reported); the float geometry only pre-selects the buildings near the polygon (a superset)
            for i in sorted(int(j) for j in (certify._query_box(tree, xp, 0.01) if tree is not None else [])):
                r = recs[i]
                if r.key == own or r.key in deleted or r.key in replaced:
                    continue
                if any(exact.overlap(xp, q) for q in certify.as_x(r.geom)):
                    probs.append(bind._problem("OPS_FOOTPRINT_OVERLAP", o, f"the footprint overlaps the interior of building {r.key}; "
                                               "give the op neighbours: allow to accept the overlap (the neighbour is then listed)"))
                    break
        return probs

    def _simulate(self, recs, active, entries) -> dict:
        """PURE: the merged building records and the bookkeeping, computed on copies. Nothing of `self` or `recs` changes."""
        from ..real.sources_no import OsmRecord
        by_key = {r.key: r for r in recs}
        st = {"touched": {}, "orig_tags": {}, "height_edit": {}, "roof_colour": {}, "target_keys": set(),
              "entries": {e["op"]: dict(e) for e in entries}}
        for o in active:
            kind, oid = o["op"], o["id"]
            e = st["entries"][oid]
            key = e["key"]
            if kind == "building.add":
                by_key[key] = OsmRecord(key, bind.ring_polygon(o["geom"]), {"building": "yes"})
            else:
                old = by_key[key]
                st["orig_tags"].setdefault(key, dict(old.tags))
                by_key[key] = OsmRecord(key, bind.ring_polygon(o["geom"]) if kind == "building.replace" else old.geom, dict(old.tags))
            st["target_keys"].add(key)
            st["touched"].setdefault(key, []).append(o)
            s = o.get("set") or {}
            tags = by_key[key].tags
            if "height_mm" in s:
                tags["height"] = f"{s['height_mm'] / 1000.0:.3f}"
                st["height_edit"][key] = {"op": oid, "conf": o.get("confidence", "inferred")}
            elif "levels" in s:
                tags["building:levels"] = str(s["levels"])
                tags.pop("height", None)
                st["height_edit"][key] = {"op": oid, "conf": o.get("confidence", "inferred")}
            if "roof_colour" in s:
                st["roof_colour"][key] = s["roof_colour"]
            e["edited"] = {k: v for k, v in sorted(s.items())}
            if kind in ("building.add", "building.replace"):
                e["edited"]["footprint_area_mm2"] = int(round(by_key[key].geom.area * 1e6))
            if kind == "building.delete":
                e["edited"] = {"deleted": True}
                del by_key[key]
            e["feature_key"] = key
        st["final"] = dict(by_key)
        return st

    # ---- trees (called from assets/instances.apply) -------------------------------------------------------------------
    def patch_veg(self, doc: dict) -> dict:
        tops = [o for o in self.doc.ops if o["op"].startswith("tree.")]
        if not tops:
            return doc
        trees = [dict(t) for t in doc["trees"]]
        mods = [o for o in tops if o["op"] != "tree.add"]
        adds = [o for o in tops if o["op"] == "tree.add"]
        skipped = dict(self.skipped)
        for _ in range(len(tops) + 2):
            active = [o for o in mods if o["id"] not in skipped]
            entries, probs = bind.bind_trees(active, trees)
            probs += bind.tree_conflicts(entries, self.ops)
            probs += self._dup_keys([o for o in adds if o["id"] not in skipped])
            new, fatal = self._split(probs)
            if fatal:
                self._raise(fatal + list(new.values()))
            if not new:
                break
            skipped.update({k: v for k, v in new.items() if k not in skipped})
        else:
            raise S.OpsError("OPS_CONFLICT", "tree plan did not settle")
        self.skipped = skipped
        for e in entries:
            self.entries[e["op"]] = dict(e)
        by_key = {t["key"]: t for t in trees}
        removed = set()
        for o in adds:
            oid = o["id"]
            if oid in skipped:
                continue
            k = new_key(self.layer, o)
            x, y = o["at"]
            h, c = o["set"]["height_mm"], o["set"]["crown_diameter_mm"]
            by_key[k] = {"key": k, "class": "tree", "x_mm": x, "y_mm": y, "centroid_mm": [x, y], "height_mm": h,
                         "crown_diameter_mm": c, "crown_area_mm2": int(math.pi * (c / 2.0) ** 2), "rough_mm": 0,
                         "_ops": oid, "_ops_new": 1}
            self.entries[oid] = {"op": oid, "status": "APPLIED", "key": k, "feature_key": "tree:" + k,
                                 "edited": {"x_mm": x, "y_mm": y, "height_mm": h, "crown_diameter_mm": c}}
            self.tree_ops.setdefault("tree:" + k, []).append(o)
            self.target_keys.add("tree:" + k)
            self.tree_new.add("tree:" + k)
        for o in mods:
            oid = o["id"]
            if oid in skipped:
                continue
            e = self.entries[oid]
            k = e["key"]
            t = by_key[k]
            e["feature_key"] = "tree:" + k
            self.target_keys.add("tree:" + k)
            e["generated"] = {"x_mm": t["x_mm"], "y_mm": t["y_mm"], "height_mm": int(t["height_mm"]),
                              "crown_diameter_mm": int(t["crown_diameter_mm"])}
            if o["op"] == "tree.set":                      # only the fields this op edits (a crown edit says nothing of height)
                e["generated"] = {f: v for f, v in e["generated"].items() if f in o["set"]}
            if o["op"] == "tree.delete":
                removed.add(k)
                continue
            t = dict(t, _ops=oid)
            for f, v in sorted(o["set"].items()):
                t[f] = v
            by_key[k] = t
            e["edited"] = dict(sorted(o["set"].items()))
            self.tree_ops.setdefault("tree:" + k, []).append(o)
        out = dict(doc)
        out["trees"] = [by_key[k] for k in sorted(by_key) if k not in removed]
        return out

    def tree_prov(self, t: dict, prov, steps):
        from ..real.scene import combine_prov
        step = step_for(self.ops[t["_ops"]].get("confidence", "inferred"))
        ops_prov = self.inp.provenance(steps=())
        if t.get("_ops_new"):
            return combine_prov(ops_prov, [], tuple(steps) + (step,))
        return combine_prov(prov, [ops_prov], (step,))

    # ---- after the scene is built --------------------------------------------------------------------------------------
    def collect(self, feats, base_feats) -> list:
        """Problems that only the built scene shows: edited feature not realised, and the NEIGHBOUR INVARIANT (every feature
        no op targets is geometrically identical to the layer-free baseline; terrain under a changed footprint is the one
        declared consequence). Each problem names the op(s) responsible; problems of one violation share a `group`."""
        probs = list(self.runtime)
        fmap = {(f.cls, f.key): f for f in feats}
        for k, ops in sorted(self.tree_ops.items()):
            if ("tree", k) not in fmap:
                probs.append(bind._problem("OPS_NOT_REALISED", ops[0], f"tree {k} is not in the scene (the site rules dropped "
                                           "it: see report.instances.dropped)"))
        base = {(f.cls, f.key): f for f in base_feats}
        if self.fp_ops:
            return probs + self._collect_footprint(fmap, base, feats, base_feats)
        geom_ops = sorted({o["id"] for o in self.doc.ops if o["op"].startswith(("tree.", "building.")) and o["id"] not in self.skipped})
        for ck in sorted(set(base) | set(fmap)):
            if ck[1] in self.target_keys:
                continue
            a, b = base.get(ck), fmap.get(ck)
            ref = a or b
            if a is not None and b is not None and same_feature(a, b):
                continue
            why = "missing from the edited scene" if b is None else "absent from the baseline" if a is None else "geometry changed"
            msg = f"feature {ck[1]} ({ck[0]}) is not targeted by any op but is {why} versus the layer-free baseline"
            if ck[0] == "terrain":
                msg += " (Milestone A edits must leave every terrain tile byte-identical; terrain editing is deferred)"
            ids = [i for i in geom_ops if i in self.ops]
            if not ids:
                ids = sorted(i for i in self.ops if self.ops[i]["op"] not in ("review-mark", "note") and i not in self.skipped)
            for i in ids:
                probs.append(bind._problem("OPS_NEIGHBOUR_CHANGED", self.ops[i], msg, group=f"{ck[0]}:{ck[1]}"))
        return probs

    def _target_ids(self) -> set:
        """FULL release identities (source_id, key) of the features the ops own, EXPLICIT: a building target is a building of
        the building input's source (self.bsrc); a tree target is a tree of the veg_obs input's source (self.vsrc). Both
        come from the builder's inputs, never from the scenes; an unknown source id fails closed."""
        out = set()
        for k in self.target_keys:
            if k in self.tree_new:
                out.add((self.inp.source_id, k))                 # created by the layer: provenance is the ops input (tree_prov)
            elif k.startswith("tree:"):
                if not self.vsrc:
                    raise S.OpsError("OPS_NOT_ENABLED", "a tree target needs the veg_obs input's source_id (builder.inputs['veg_obs'])")
                out.add((self.vsrc, k))
            else:
                out.add((self.bsrc, k))
        return out

    def _collect_footprint(self, fmap, base, feats, base_feats) -> list:
        """Footprint ops (EDIT-6, recompute and certify): the edited scene IS the ordinary build of the edited records; what is
        checked is locality (certify.py), plus what only the built scene shows: the created or moved building exists, a deleted
        one is gone, and the new polygon crosses no road or water candidate unless the op says neighbours: allow."""
        import shapely
        probs = []
        for o in self.fp_ops:
            e = self.entries[o["id"]]
            has = any(f.cls == "building" and f.source_id == self.bsrc and f.key == e["key"] for f in feats)
            if o["op"] != "building.delete" and not has:
                probs.append(bind._problem("OPS_NOT_REALISED", o, f"building {e['key']} is not in the scene (the footprint clean-up or "
                                           "the building rules dropped it: see report.dropped)"))
            if o["op"] == "building.delete" and has:
                probs.append(bind._problem("OPS_NOT_REALISED", o, f"building {e['key']} is still in the scene after its delete"))
            if o["op"] != "building.delete" and o.get("neighbours", "report") != "allow":
                xp = XPoly.from_op(o["geom"])
                for inp, key, cg in self.cands:
                    if not ((inp.startswith("road") or inp in ("water", "pier")) and cg is not None and not cg.is_empty):
                        continue
                    try:
                        hit = any(exact.overlap(xp, q) for q in certify.as_x(cg))
                    except exact.DomainError as e:
                        probs.append(bind._problem("OPS_BAD_GEOMETRY", o, f"the {inp} candidate {key} is outside the numeric domain: {e}"))
                        break
                    if hit:
                        probs.append(bind._problem("OPS_OVERLAPS_ROAD", o, f"the footprint overlaps the {inp} candidate {key}; give the "
                                                   "op neighbours: allow to accept it (the road, water or pier is then re-cut and listed)"))
                        break
        if probs:
            return probs
        if not self.bsrc:
            raise S.OpsError("OPS_NOT_ENABLED", "the footprint gate needs the building input's source_id (builder.inputs['osm'])")
        try:
            infl = certify.influence(self.fp_polys, self.geoms0, self.geoms1, self.region["bbox_mm"], self.region["params"], self.cands,
                                     building_source=self.bsrc)
        except exact.DomainError as e:
            return [bind._problem("OPS_BAD_GEOMETRY", o, f"a polygon outside the numeric domain (finite, at most {exact.DOMAIN_M:g} m): {e}")
                    for o in self.fp_ops]
        tids = self._target_ids()
        viol = certify.certify(base_feats, feats, infl, tids, None, self.base_rels, self.rels)
        ids = sorted(o["id"] for o in self.fp_ops)
        for v in viol:
            msg = (f"{v['why']} (check {v['check']}; nearest footprint op {v['op']}, {v['cells']} cells away; "
                   f"influence: {infl.summary()})")
            for i in ids:
                probs.append(bind._problem("OPS_LOCALITY_VIOLATION", self.ops[i], msg, group=f"{v['cls']}:{v['key']}"))
        self.cert = {"status": "FAILED" if viol else "CERTIFIED", "influence": infl.summary(),
                     "neighbours": certify.neighbours(base_feats, feats, infl, tids),
                     "violations": viol}
        return probs

    def finalize(self, feats, report):
        """The side-output report (per op: status, generated vs edited, requested vs realised height, author, class, intent)."""
        from ..real.assets import instances as I
        fmap = {(f.cls, f.key): f for f in feats}
        for k, ops in sorted(self.tree_ops.items()):
            f = fmap[("tree", k)]
            conf = _conf(ops)
            f.assertions = tuple((n, Kind.INFERRED if (conf == "inferred" and n in ("footprint", "height")) else kk)
                                 for n, kk in f.assertions)
            ev = I.parse_evidence(f.attrs.get("evidence", ""))
            new = "OBSERVED" if conf == "observed" else "INFERRED"
            for fld in ("height", "crown_diameter") + (("existence", "position") if ops[0]["op"] == "tree.add" else ()):
                if fld == "position" and int(f.attrs.get("relocated_mm", 0)):
                    continue
                if fld in ev:
                    ev[fld] = new
            f.attrs["evidence"] = I.evidence_str(ev)
        P = self.region["params"]
        out = []
        for o in self.doc.ops:
            oid = o["id"]
            e = dict(self.entries.get(oid, {"op": oid, "status": "APPLIED"}))
            e["verb"] = o["op"]
            e["author"], e["author_class"] = o["author"], o["author_class"]
            if "intent" in o:
                e["intent"] = o["intent"]
            e["confidence"] = o.get("confidence", "inferred")
            if o["op"] == "review-mark":
                bb = o["area"]["bbox"]
                counts = {}
                for f in feats:
                    if f.cls not in ("building", "tree") or not len(f.verts):
                        continue
                    lo, hi = f.verts[:, :2].min(0) * 1000.0, f.verts[:, :2].max(0) * 1000.0
                    if hi[0] >= bb[0] and lo[0] <= bb[2] and hi[1] >= bb[1] and lo[1] <= bb[3]:
                        counts[f.cls] = counts.get(f.cls, 0) + 1
                e["status"], e["area_bbox_mm"], e["features_in_area"] = "REVIEWED", bb, dict(sorted(counts.items()))
            elif o["op"] == "note":
                e["status"] = "NOTE"
            if oid in self.skipped:
                e["status"] = "SKIPPED"
                e["problems"] = [self.skipped[oid]["message"]]
                e["problem_code"] = self.skipped[oid]["code"]
                for k in ("edited", "feature_key"):
                    e.pop(k, None)
            elif o["op"].startswith("building.") and e.get("key") in self.height_result \
                    and ({"height_mm", "levels"} & set(o.get("set") or {})):
                hr = self.height_result[e["key"]]
                e["edited"] = dict(e.get("edited", {}), **hr["edited"])
                if "generated" in hr:
                    e["generated"] = dict(e.get("generated", {}), **hr["generated"])
            if oid not in self.skipped:
                e.update(self._height_report(o, e, fmap, P))
            out.append(e)
        counts = {}
        for e in out:
            counts[e["status"]] = counts.get(e["status"], 0) + 1
        rep = {"version": OPS_VERSION, "layer": self.layer, "source_id": S.SOURCE_PREFIX + self.layer,
               "input_sha256": self.digest, "region": self.region["name"], "counts": dict(sorted(counts.items())),
               "ops": out}
        if self.cert is not None:
            rep["certificate"] = self.cert
        return dict(report, ops_full=json.loads(canon.canonical_bytes(rep)))

    @staticmethod
    def _height_report(o, e, fmap, P) -> dict:
        """Requested vs realised height of every height-touching op and the cause class of the difference."""
        s = o.get("set") or {}
        if "height_mm" in s:
            req = s["height_mm"]
        elif "levels" in s:
            req = s["levels"] * P["storey_height_mm"] + P["roof_allowance_mm"]
        else:
            return {}
        key = e.get("feature_key")
        if o["op"].startswith("tree."):
            f = fmap.get(("tree", key))
            if f is None:
                return {}
            real = int(f.attrs.get("height_mm", req))
            causes = []
        else:
            f = fmap.get(("building", key))
            if f is None:
                return {}
            real = int(f.attrs["roof_mm"]) - int(f.attrs["base_mm"])
            ed = str(f.attrs.get("z_edits", "none"))
            causes = [c for c, tok in (("lattice", "lattice"), ("slope", "slope_raise")) if tok in ed]
            if str(f.attrs.get("base_rule", "")).startswith("water_level"):
                causes.append("shore")
        d = real - req
        if d and not causes:
            causes = ["other"]
        return {"requested_height_mm": req, "realised_height_mm": real, "height_delta_mm": d,
                "height_delta_causes": causes if d else []}


def run_with_ops(region: dict, make, profile_name: str):
    """The scene build of a region with an ops layer. `make(wrapper_or_None)` returns a builder instance (pipeline_real
    builds the usual wrapper chain around it). -> (feats, rels, report) with report["ops_full"] attached."""
    if profile_name != "generic":
        raise S.OpsError("OPS_PROFILE_UNSUPPORTED", "ops layers need the generic profile (Milestone A)")
    base_feats, base_rels = make(None).run()[:2]
    skip = {}
    for _ in range(64):
        bld = make(lambda b, skip=dict(skip): wrap(b, skip))
        feats, rels, report = bld.run()
        ctx = bld._ops
        ctx.rels, ctx.base_rels = list(rels), list(base_rels)
        probs = ctx.collect(feats, base_feats)
        if not probs:
            return feats, rels, ctx.finalize(feats, report)
        groups = {}
        for p in probs:
            groups.setdefault(p.get("group") or id(p), []).append(p)
        fatal, new = [], {}
        for g in groups.values():
            sk = [p for p in g if p.get("skip")]
            if sk:
                new.update({p["op"]: p for p in sk})
            else:
                fatal.append(g[0])
        if fatal:
            raise S.OpsError(fatal[0]["code"], fatal[0]["message"], fatal[0]["op"], fatal)
        skip.update({k: v for k, v in new.items() if k not in skip})
    raise S.OpsError("OPS_CONFLICT", "skip/rebuild did not settle")


def attribute_gate(report: dict, by_fid: dict, ops_report: dict) -> list:
    """Owner ids of the gate verdicts -> edit op ids (through the feature keys the ops produced)."""
    fk = {e["feature_key"]: e["op"] for e in ops_report.get("ops", []) if e.get("feature_key")}
    out = []
    for err in report.get("errors", []):
        for fid in err.get("owners", []) + [err.get(k) for k in ("over", "under") if err.get(k)]:
            o = by_fid.get(fid)
            if o is None:
                continue
            key = getattr(o, "external_key", None)
            if key in fk:
                out.append({"op": fk[key], "feature": fid, "key": key, "verdict": err["code"]})
    seen, uniq = set(), []
    for a in out:
        t = (a["op"], a["feature"], a["verdict"])
        if t not in seen:
            seen.add(t)
            uniq.append(a)
    return sorted(uniq, key=lambda a: (a["op"], a["feature"], a["verdict"]))


def wrap(base_cls, skip: dict | None = None):
    class OpsBuilder(base_cls):
        _ops_skip = dict(skip or {})

        def load(self):
            super().load()
            name = input_name(self.region)
            self._ops = Ctx(self.region, self.inputs[name], name, skip=self._ops_skip)
            if any(o["op"].startswith("tree.") for o in self._ops.doc.ops) \
                    and not (self.region["params"].get("instances") and "veg_obs" in self.inputs):
                raise S.OpsError("OPS_NOT_ENABLED", "tree ops need params.instances and a veg_obs input in the region")
            veg = self.inputs.get("veg_obs")
            self._ops.vsrc = veg.source_id if veg is not None else ""
            self._ops.apply_buildings(self)

        def level0_setup(self):
            cands = super().level0_setup()
            self._ops.cands = [(c[1], c[2].key, c[3]) for c in cands]       # inputs only (EDIT-6: roads/water the footprint may meet)
            return cands

        def _plan_building_no(self, p):
            ctx = self._ops
            key = p.rec.key
            if key not in ctx.height_edit:
                return super()._plan_building_no(p)
            rec = p.rec.data
            gen = None
            if key in ctx.orig_tags:
                saved_tags = rec.tags
                snap = (copy.deepcopy(self.report.get("height_rungs")), copy.deepcopy(self.report.get("displacement")),
                        dict(self.report["dropped"]))
                rec.tags = ctx.orig_tags[key]
                try:
                    g = super()._plan_building_no(p)
                finally:
                    rec.tags = saved_tags
                    self.report["height_rungs"] = snap[0]
                    if snap[1] is None:
                        self.report.pop("displacement", None)
                    else:
                        self.report["displacement"] = snap[1]
                    self.report["dropped"] = snap[2]
                if g is not None:
                    gen = {"rule": g["rule"], "height_mm": int(round((g["roof"] - g["base"]) * 1000))}
            surf, self.surface = self.surface, None           # edit wins over measured lidar (EDIT-1 owner question 4)
            try:
                plan = super()._plan_building_no(p)
            finally:
                self.surface = surf
            if plan is None:
                return None
            conf = ctx.height_edit[key]["conf"]
            step = step_for(conf)
            rule = plan["rule"]
            for a, b in (("osm_height_tag", "ops_height"), ("osm_levels_x_storey", "ops_levels_x_storey")):
                if rule.startswith(a):
                    rule = b + rule[len(a):]
            steps = [step if s == "osm-height-tag@1" else s for s in plan["steps"]]
            if step not in steps:
                steps.append(step)
            kind = plan["kind"] if conf == "observed" else Kind.INFERRED
            plan = dict(plan, rule=rule, steps=steps, kind=kind)
            res = {"edited": {"height_mm": int(round((plan["roof"] - plan["base"]) * 1000)), "rule": rule}}
            if gen is not None:
                res["generated"] = gen
            ctx.height_result[key] = res
            return plan

        def _add(self, source, key, cls, kind, v, t, attrs, prov, lines=False, fp=None, assertions=()):
            ctx = self._ops
            if cls == "building" and key in ctx.touched:
                from ..real.scene import combine_prov
                ops = ctx.touched[key]
                conf = _conf(ops)
                step = step_for(conf)
                ops_prov = ctx.inp.provenance(steps=())
                prov = combine_prov(prov, [ops_prov], (step,))
                # combine_prov (compiler/real/scene.py) treats a licence it has ALREADY combined ("A AND B") as one atom, so adding
                # the ops licence to a building that carries lidar/DTM contributions repeats a part ("A AND ODbL-1.0 AND
                # ODbL-1.0"): terms.check_provenance compares with the DISTINCT set of the terms records and refuses it
                # (TERMS_LICENCE_MISMATCH, EDIT-7 finding). The licence of a feature is a SET: normalise it here.
                lic = " AND ".join(sorted({t for t in prov.licence_id.split(" AND ")}))
                if lic != prov.licence_id:
                    prov = dataclasses.replace(prov, licence_id=lic)
                if key in ctx.roof_colour:
                    attrs["roof_colour"] = ctx.roof_colour[key]
                if conf == "inferred":
                    cap = {"height"} if key in ctx.height_edit else set()
                    assertions = tuple((n, Kind.INFERRED if n in cap else kk) for n, kk in assertions)
            return super()._add(source, key, cls, kind, v, t, attrs, prov, lines=lines, fp=fp, assertions=assertions)
    OpsBuilder.__name__ = "Ops" + base_cls.__name__
    return OpsBuilder
