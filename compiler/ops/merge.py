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

import contextlib
import copy
import dataclasses
import hashlib
import json
import math
import os
from pathlib import Path

import numpy as np

from .. import canon
from ..observations import Kind
from ..ownership_exact import OwnershipError
from . import OPS_VERSION, bind
from . import schema as S

STEP_EVIDENCE = {"ops-document": "PRESERVES", "ops-edit-observed": "PRESERVES", "ops-edit-inferred": "INFERS"}
KIND_INPUT = "ops"


ROOF_EDIT_TAG = "o3e:roof_edit"                   # == buildings_detail.ROOF_EDIT_TAG (marker: this roof was set by an op)


def roof_tags(r: dict) -> dict:
    """set.roof -> the OSM-style tags compiler/real/buildings_detail.py reads. orientation_deg is the RIDGE azimuth (compass, region
    grid north) for gable/hip, the DOWNSLOPE azimuth for shed; roof:direction is the OSM slope direction, 90 deg off a ridge."""
    t = {"roof:shape": S.ROOF_TAG_SHAPE[r["shape"]], ROOF_EDIT_TAG: "1"}
    if "height_mm" in r:
        t["roof:height"] = f"{r['height_mm'] / 1000.0:.3f}"
    if "pitch_deg" in r:
        t["roof:angle"] = str(r["pitch_deg"])
    if "orientation_deg" in r:
        o = r["orientation_deg"]
        t["roof:direction"] = str(o if r["shape"] == "shed" else (o - 90) % 360)
    return t


def tags_new(r: dict) -> set:
    return set(roof_tags(r))


ADMISSION_MODULES = ("isolation.py",)           # rules/*.py outside the registry snapshot that decide admission of a rule hit


def code_digest() -> str:
    """the scene key's ops code identity: this package's sources plus the ONE registry snapshot (registry.json, constants.json, registry.pin, resolve.py).
    Inside `compile_region` the snapshot is the one the whole compile holds (rules.registry.pinned), so the key and the pin / knob validation share their bytes."""
    from ..rules import registry as R
    d = Path(__file__).resolve().parent
    out = [[p.name, canon.digest_bytes(p.read_bytes())] for p in sorted(d.glob("*.py"))]
    for n in ADMISSION_MODULES:                                   # RULES-7: the admission mechanism (which rule-changed buildings may change) is part of the key
        out.append(["rules/" + n, canon.digest_bytes((d.parent / "rules" / n).read_bytes())])
    out.append(["rules/snapshot", R.snapshot().digest])         # RULES-5: constants.json joins the key (it is in the pin); content, not stat
    return canon.digest_obj(out)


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
    return f"e:{layer}/" + hashlib.sha256(canon.canonical_bytes(payload)).hexdigest()[:16]


class OpsGateError(OwnershipError):
    """The exact gate rejected the merged result; `attribution` names the edit ops that own the offending features."""
    def __init__(self, report, attribution):
        super().__init__(report)
        self.attribution = attribution
        self.code = "OPS_GATE_ATTRIBUTED"
        self.args = (self.args[0] + " | edits involved: " + (", ".join(a["op"] for a in attribution) or "none"),)


def _attrs_key(f):
    return canon.canonical_bytes({"a": json.loads(json.dumps(f.attrs, sort_keys=True, default=str)), "k": str(f.kind),
                                  "c": f.cls, "as": [[n, str(k)] for n, k in f.assertions], "l": bool(f.lines)})


def same_feature(a, b) -> bool:
    """EXACT equality of a feature with its layer-free baseline: attributes, kind, assertions and the full geometry (every
    vertex with its height, every triangle), bit for bit. No tolerance, no exemption: Milestone A edits (building height,
    levels and roof colour, tree edits, review marks) cannot change a footprint, so they cannot change any terrain tile
    either (LOCAL-MEASURED: 0 of 9 toy tiles change); a terrain tile that differs at all is a refusal."""
    return (_attrs_key(a) == _attrs_key(b) and a.verts.shape == b.verts.shape and a.tris.shape == b.tris.shape
            and np.array_equal(a.verts, b.verts) and np.array_equal(a.tris, b.tris))



# RULES-7: the attributes a zone rule's height knobs (default_heights_mm, roof_allowance_mm) may change on the rule-hit building, EXACT names (no prefix family:
# appearance fields such as roof_colour, roof_template or facade_kind are not on the list, so a change there is refused). LOCAL-MEASURED on the real Fells hit:
# z_rule, z_source_mm, roof_mm. z_edits / z_displacement_mm are the lattice-step bookkeeping of the same height decision; facade_storey_mm is height // storeys.
DECLARED_FIELDS = frozenset({"z_rule", "z_source_mm", "z_edits", "z_displacement_mm", "roof_mm", "facade_storey_mm"})


def _bits(x) -> bytes:
    """the bytes of an array (so +0.0 and -0.0, and every NaN payload, differ)"""
    return np.ascontiguousarray(x).tobytes()


def own_change_only(a, b) -> bool:
    """RULES-7 (supersedes RULES-5): `b` (the rule-changed building) may differ from its layer-free baseline `a` ONLY in the EXACT attributes of DECLARED_FIELDS and in the HEIGHT
    of its non-base vertices. Chosen sound rule (the simplest): same class, key-level identity (kind, assertion names, every assertion kind but height, line flag), every
    other attribute equal, the same base height, the same vertex and triangle counts, the triangle connectivity bit-identical, the XY of EVERY vertex bit-identical
    (so the footprint and base ring cannot move, and no upper vertex can leave the footprint), the base-level vertices (and which vertices they are) bit-identical in x, y
    and z. +0.0 and -0.0 differ. A change that needs a different roof topology (template eligibility, demotion, roof blocks) is therefore REFUSED, not judged. Bounded
    and cheap; every other feature is still held to bit-identity."""
    if a.cls != b.cls or str(a.kind) != str(b.kind) or bool(a.lines) != bool(b.lines):
        return False
    if [(n, str(k)) for n, k in a.assertions if n != "height"] != [(n, str(k)) for n, k in b.assertions if n != "height"] \
            or [n for n, _ in a.assertions] != [n for n, _ in b.assertions]:        # only the HEIGHT assertion may change its kind
        return False
    ka, kb = dict(a.attrs), dict(b.attrs)
    for k in set(ka) | set(kb):
        if ka.get(k) != kb.get(k) and k not in DECLARED_FIELDS:
            return False
    base = ka.get("base_mm")
    if base is None or base != kb.get("base_mm") or not len(a.verts) or not len(b.verts):
        return False
    if a.verts.shape != b.verts.shape or a.verts.dtype != b.verts.dtype or a.tris.shape != b.tris.shape or _bits(a.tris) != _bits(b.tris):
        return False
    if _bits(a.verts[:, :2]) != _bits(b.verts[:, :2]):
        return False
    ma = np.rint(a.verts[:, 2].astype(np.float64) * 1000.0).astype(np.int64) == int(base)
    mb = np.rint(b.verts[:, 2].astype(np.float64) * 1000.0).astype(np.int64) == int(base)
    if not bool(ma.any()) or not np.array_equal(ma, mb):
        return False
    return _bits(a.verts[ma]) == _bits(b.verts[mb])


class _Scope:
    """EDIT-21 1 (research/places/edit21/DESIGN.md): the SOURCE window of an edit-UI compile job. The job writes it next to the layer
    snapshot (`<layer>.scope.json`: the denied feature keys; its sha256 and the window bbox are in the layer's acquisition sidecar, so the
    scene key and the manifest bind it). Binding sees only records inside the window whose key is not denied; a key that is outside or
    denied is therefore exactly as absent as a key that never existed (no existence oracle, nothing out of window in `generated`)."""

    def __init__(self, bbox, keys):
        self.bbox = [int(v) for v in bbox]
        self.forms = set()
        for k in keys:
            self.forms.add(k)
            self.forms.add(k[5:] if k.startswith("tree:") else "tree:" + k)

    def keep(self, key, x_mm=None, y_mm=None) -> bool:
        if key in self.forms or "tree:" + str(key) in self.forms:
            return False
        if x_mm is not None and y_mm is not None:
            bb = self.bbox
            return bb[0] <= x_mm <= bb[2] and bb[1] <= y_mm <= bb[3]
        return True

    def filter_osm(self, osm: dict) -> dict:
        return {c: ([r for r in v if self.keep(r.key)] if isinstance(v, list) else v) for c, v in osm.items()}


def _scope_of(inp):
    ws = (getattr(inp, "sidecar", None) or {}).get("window_scope")
    if ws is None:
        return None
    try:
        raw = (Path(inp.path).with_name(Path(inp.path).name + ".scope.json")).read_bytes()
        if hashlib.sha256(raw).hexdigest() != ws["keys_sha256"]:
            raise ValueError
        return _Scope(ws["bbox_mm"], json.loads(raw)["keys"])
    except (OSError, ValueError, KeyError, TypeError):
        raise S.OpsError("OPS_NOT_ENABLED", "the window scope of this compile cannot be verified") from None


def private_hook(region: dict, data_root):
    """the denied-zone test of a compile / `ops check --region`: `f(x0, y0, x1, y1)` (integer region mm) or None when the data root declares no
    zones (no private/denylist.json). A denylist that exists but cannot be loaded (bad pin, wrong CRS, inside the repo) refuses everything:
    fail closed with the generic text."""
    p = Path(data_root) / "private" / "denylist.json"
    if not os.path.lexists(p):
        return None
    from .ui import privacy
    try:
        deny = privacy.Denylist.load(p, int(region["crs_epsg"]))
    except privacy.PrivacyError:
        return lambda x0, y0, x1, y1: True
    return lambda x0, y0, x1, y1: deny.bbox_denied((x0, y0, x1, y1))


def zone_private_refusal(private, zones) -> None:
    """THE denied-zone verdict of zone.set ops (RULES-3 finding 1): used by `Ctx.apply_rules` (plan time, `ops check --region`) and by `compile_region` on
    EVERY compile (pipeline_real._zone_private_gate), whether or not the scene came from the cache. Generic refusal text; the zone is never named."""
    if private is None:
        return
    from .sculpt import GENERIC_REFUSAL
    for z in sorted(zones, key=lambda o: str(o["id"])):
        xs, ys = [q[0] for q in z["geom"]["ring"]], [q[1] for q in z["geom"]["ring"]]
        if private(min(xs) - 1, min(ys) - 1, max(xs) + 1, max(ys) + 1):
            raise S.OpsError("OPS_BAD_VALUE", GENERIC_REFUSAL, z["id"])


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
        self.materials = {}                         # building feature key -> {attribute name: value} from material.set (opt-in: empty unless an op uses it)
        self.surfaces = {}                          # (class, source key) -> {attribute: value} from material.set with a surface kind (EDIT-11)
        self.surface_ops = {}                       # (class, source key) -> [ops]
        self.tree_ops = {}
        self.target_keys = set()                    # feature keys an op targets (exempt from the neighbour invariant)
        self.tree_geom_ops = []
        self.sculpt, self.sculpt_stats, self.private = [], None, None       # TERRAIN-1: strokes of this plan; stats of the final field; denied-zone hook
        self.iso = None                             # RULES-5: {id(level-0 piece): block size}, computed once per scene build from builder.L0
        self.block = {}                             # RULES-5: building feature key -> size of the mesher's connected block (1 = isolated); filled by the builder's plan hook
        self.rules = None                           # RULES-1: resolve.RuleSet when the layer holds zone.set / rule.set (apply_rules), else None (old path)
        self.scope = _scope_of(inp)                 # EDIT-21 1: the window a UI compile job may bind against (None for every ordinary compile)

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
            if o["op"] == "tree.add":
                k = new_key(self.layer, o)
                if k in seen:
                    probs.append(bind._problem("OPS_CONFLICT", o, f"{o['id']} and {seen[k]} produce the same feature key "
                                                                  "(same geometry or same ekey)"))
                seen[k] = o["id"]
        return probs

    # ---- buildings -------------------------------------------------------------------------------------------------
    def apply_buildings(self, builder):
        if self.scope is not None:
            builder.osm = self.scope.filter_osm(builder.osm)         # EDIT-21 1: out-of-window / denied source records never reach binding
        recs = builder.osm["building"]
        geoms = {r.key: r.geom for r in recs}
        is_surf = lambda o: o["op"] == "material.set" and o.get("kind", "building") != "building"
        bops = [o for o in self.doc.ops if o["op"].startswith(("building.", "material.")) and not is_surf(o)]
        sops = [o for o in self.doc.ops if is_surf(o)]
        skipped = dict(self.skipped)
        for _ in range(len(bops) + len(sops) + 2):
            active = [o for o in bops if o["id"] not in skipped]
            entries, probs = bind.bind_buildings(active, geoms)
            sact = [o for o in sops if o["id"] not in skipped]
            sentries, sprobs = bind.bind_surfaces(sact, builder.osm)
            new, fatal = self._split(probs + sprobs)
            if not fatal and not new:
                st = self._simulate(recs, active, entries)
                self._simulate_surfaces(sact, sentries, st)
                break
            if fatal:
                self._raise(fatal + list(new.values()))
            skipped.update({k: v for k, v in new.items() if k not in skipped})
        else:
            raise S.OpsError("OPS_CONFLICT", "building plan did not settle")
        self.skipped = skipped
        if any("roof" in (o.get("set") or {}) for o in bops if o["id"] not in skipped) \
                and self.region.get("params", {}).get("roof_shapes") not in ("tags", "ops"):
            raise S.OpsError("OPS_NOT_ENABLED", "roof ops need params.roof_shapes ('ops' or 'tags') in the region")
        if any("roof" in (o.get("set") or {}) for o in bops if o["id"] not in skipped) \
                and self.region.get("params", {}).get("building_detail") == "osm_roof_shape":
            # EDIT-19 8: the legacy detail path meshes whole blocks from every roof:shape tag, so a roof op would remesh touching
            # neighbours it does not target (the neighbour invariant cannot hold). The combination is refused, not approximated.
            raise S.OpsError("OPS_NOT_ENABLED", "roof ops cannot be combined with params.building_detail 'osm_roof_shape' (it remeshes whole blocks)")
        for k in ("touched", "orig_tags", "height_edit", "roof_colour", "materials", "target_keys", "entries", "surfaces", "surface_ops"):
            setattr(self, k, st[k])
        builder.osm["building"] = [st["final"][k] for k in sorted(st["final"])]
        # EDIT-15 9: the roofs an op sets, taken from this plan (a tag of the source data can never mark a roof as edited)
        builder.roof_edit_keys = frozenset(k for k, ops in st["touched"].items() if any("roof" in (o.get("set") or {}) for o in ops))

    # ---- zone rules (RULES-1) -------------------------------------------------------------------------------------------------
    def apply_rules(self, builder, data_root=None):
        """zone.set / rule.set -> builder._rules (the ONE resolver, compiler/rules/resolve.py, read through OsmSceneBuilder.rule). No zone/rule op:
        nothing is installed and the builder reads `self.P` exactly as without an ops layer. Refusals (fail closed): a zone meeting a denied area
        (GENERIC text, data_root/private/denylist.json, outward-rounded integer box). The check_static rules (knob scopable, bounds, ring, zone exists)
        already ran when the layer was loaded against the CURRENT registry."""
        from ..rules import resolve
        zops = [o for o in self.doc.ops if o["op"] in ("zone.set", "rule.set") and o["id"] not in self.skipped]
        self.rules = None
        builder._rules = None
        if not zops:
            return
        bad = S.experimental_exclusive(self.doc.ops, self.skipped)             # RULES-7: a rule layer holds zones, rules, notes and review marks only
        if bad is not None:
            raise S.OpsError(bad[0], bad[2], zops[0]["id"])
        zones = [o for o in zops if o["op"] == "zone.set"]
        private = self.private if self.private is not None else (private_hook(self.region, data_root) if data_root is not None else None)
        zone_private_refusal(private, zones)
        self.rules = resolve.RuleSet.from_ops(zops)
        builder._rules = self.rules

    def rule_ops(self, key) -> list:
        """the rule ops that decided a value of the feature `key` (empty when none): provenance, report, neighbour exemption"""
        return [self.ops[i] for i in sorted(self.rules.hits.get(key, ()))] if self.rules is not None else []

    # ---- terrain (TERRAIN-1) -----------------------------------------------------------------------------------------------
    def apply_terrain(self, builder, data_root=None):
        """terrain.sculpt ops -> builder.sculpt_ops (read by terrain.finish_field, the ONE place a Field becomes final). Refusals are
        fail closed: flag off, terrain_mode != grid, corridor_v1, a MIXED layer (a stroke next to any geometry-changing op: the baseline of the
        released-artefact gate is the layer-free build, so the other ops could not be held fixed; split the layer), a stroke leaving the region
        or over budget, a stroke near a bridge, tunnel, covered way or rail structure (ONE survey, unclipped, with coverage = the region box),
        or near a denied zone (data_root/private/denylist.json, outward-rounded box + margin, generic message). No override. warn_skip drops
        the op."""
        from ..real import terrain as T
        from . import sculpt as SC
        ops = [o for o in self.doc.ops if o["op"] == "terrain.sculpt" and o["id"] not in self.skipped]
        self.sculpt, self.sculpt_stats = [], None
        builder.sculpt_ops = None
        if not ops:
            return
        P = self.region["params"]
        if not T.sculpt_enabled(P):
            raise S.OpsError("OPS_NOT_ENABLED", "terrain.sculpt ops are switched off in this region (params.terrain_sculpt is not 'ops'; remove it to switch sculpting on)", ops[0]["id"])
        if P.get("terrain_mode", "grid") != "grid":
            raise S.OpsError("OPS_NOT_ENABLED", "terrain.sculpt needs terrain_mode 'grid' (adaptive refinement lines depend on z)", ops[0]["id"])
        if self.region.get("params", {}).get("corridor_v1"):
            raise S.OpsError("OPS_NOT_ENABLED", "terrain.sculpt cannot be combined with corridor_v1 zones (the corridor replaces ground_z inside zones)",
                             ops[0]["id"])
        bad = S.experimental_exclusive(self.doc.ops, self.skipped)             # RULES-7: the shared helper (also run by check_static at the writers)
        if bad is not None:
            raise S.OpsError(bad[0], bad[2], ops[0]["id"])
        cell = int(P["drape_cell_mm"])
        probs = []
        geoms, unlocated, inp = [], 0, None
        for n, spec in sorted(self.region.get("inputs", {}).items()):
            if spec.get("kind") == "osm":
                inp = getattr(builder, "inputs", {}).get(n)
        cover, why = (0, 0, 0, 0), "no OSM input"
        if inp is not None:
            from ..real.sources_no import structure_survey
            from . import coverage as COV
            geoms, unlocated = structure_survey(inp, int(self.region["crs_epsg"]))
            c, why = COV.structure_coverage(getattr(inp, "sidecar", None), int(self.region["crs_epsg"]))       # DERIVED from the acquisition record
            cover = (0, 0, 0, 0) if (c is None or unlocated) else c
            if unlocated:
                why = "a structural element has no usable geometry"
        private = self.private if self.private is not None else (private_hook(self.region, data_root) if data_root is not None else None)
        for p in SC.refusals(ops, geoms, T.sculpt_clear_mm(P), private, cell, T.sculpt_reach_mm(P), coverage_mm=cover, coverage_why=why):
            probs.append(bind._problem(p["code"], self.ops[p["op"]], p["message"]))
        bad = {p["op"] for p in probs}
        x0, y0, x1, y1 = self.region["bbox_mm"]
        nx, ny = int(round((x1 - x0) / cell)) + 1, int(round((y1 - y0) / cell)) + 1
        for o in ops:                                   # the real node grid: outside / budget, mapped to ops codes before any build (no array is allocated)
            if o["id"] in bad:
                continue
            try:
                SC.plan_windows([o], x0, y0, cell, nx, ny)
            except ValueError as e:
                code = "OPS_OUTSIDE_REGION" if str(e) == "OUT_OF_REGION" else "OPS_BAD_VALUE"
                probs.append(bind._problem(code, o, "the stroke's support leaves the region's node grid" if code == "OPS_OUTSIDE_REGION" else str(e)))
        skip, fatal = self._split(probs)
        if fatal:
            self._raise(fatal + list(skip.values()))
        self.skipped = dict(self.skipped, **{k: v for k, v in skip.items() if k not in self.skipped})
        self.sculpt = [o for o in ops if o["id"] not in skip]
        try:
            SC.plan_windows(self.sculpt, x0, y0, cell, nx, ny)                  # the whole set must fit the budget too (aggregate, before any evaluation)
        except ValueError as e:
            raise S.OpsError("OPS_BAD_VALUE", str(e)) from None
        builder.sculpt_ops = self.sculpt or None

    def _simulate_surfaces(self, active, entries, st):
        """surface material.set ops (EDIT-11): attributes per (class, key); the geometry is never touched. Mutates `st` and self.surfaces."""
        ent = {e["op"]: dict(e) for e in entries}
        surf, sops = {}, {}
        for o in active:
            e = ent[o["id"]]
            ck = (o["kind"], e["key"])
            s = o.get("set") or {}
            for fld, attr in (("material", "material_surface"), ("tint_srgb", "tint_surface_srgb")):
                if fld in s:
                    surf.setdefault(ck, {})[attr] = s[fld]
            sops.setdefault(ck, []).append(o)
            st["target_keys"].add(e["key"])
            e["edited"] = dict({k: v for k, v in sorted(s.items())}, part="all", kind=o["kind"])
            e["feature_key"] = e["key"]
            st["entries"][o["id"]] = e
        st["surfaces"], st["surface_ops"] = surf, sops

    def _simulate(self, recs, active, entries) -> dict:
        """PURE: the merged building records and the bookkeeping, computed on copies. Nothing of `self` or `recs` changes."""
        from ..real.sources_no import OsmRecord
        by_key = {r.key: r for r in recs}
        st = {"touched": {}, "orig_tags": {}, "height_edit": {}, "roof_colour": {}, "materials": {}, "target_keys": set(),
              "surfaces": {}, "surface_ops": {}, "entries": {e["op"]: dict(e) for e in entries}}
        for o in active:
            kind, oid = o["op"], o["id"]
            e = st["entries"][oid]
            key = e["key"]
            old = by_key[key]
            st["orig_tags"].setdefault(key, dict(old.tags))
            by_key[key] = OsmRecord(key, old.geom, dict(old.tags))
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
            if "roof" in s:                         # EDIT-12: the roof op is OSM-style tags for the ONE roof generator (buildings_detail)
                tags.update(roof_tags(s["roof"]))
                for k in [k for k in tags if k.startswith("roof:") and k not in tags_new(s["roof"])]:
                    del tags[k]
            if kind == "material.set":
                parts = ("walls", "roof") if o["part"] == "all" else (o["part"],)
                for part in parts:
                    for fld, attr in (("material", f"material_{part}"), ("tint_srgb", f"tint_{part}_srgb")):
                        if fld in s:
                            st["materials"].setdefault(key, {})[attr] = s[fld]
                e["edited"] = dict({k: v for k, v in sorted(s.items())}, part=o["part"])
                e["feature_key"] = key
                continue
            e["edited"] = {k: v for k, v in sorted(s.items())}
            e["feature_key"] = key
        st["final"] = dict(by_key)
        return st

    # ---- trees (called from assets/instances.apply) -------------------------------------------------------------------
    def patch_veg(self, doc: dict) -> dict:
        tops = [o for o in self.doc.ops if o["op"].startswith("tree.")]
        if not tops:
            return doc
        trees = [dict(t) for t in doc["trees"]]
        if self.scope is not None:                   # EDIT-21 1: a key outside the window (or denied) is exactly as absent as a key that does not exist
            trees = [t for t in trees if self.scope.keep(t["key"], t.get("x_mm"), t.get("y_mm"))]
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
            if o["op"] == "tree.move":                     # EDIT-11: the key (and so the seed: yaw, asset choice) stays; only the position moves
                e["generated"] = {"x_mm": t["x_mm"], "y_mm": t["y_mm"]}
                x, y = o["at"]
                by_key[k] = dict(t, _ops=oid, x_mm=x, y_mm=y, centroid_mm=[x, y])
                e["edited"] = {"x_mm": x, "y_mm": y}
                self.tree_ops.setdefault("tree:" + k, []).append(o)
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
        for ck, ops in sorted(self.surface_ops.items()):
            if ck not in fmap:
                probs.append(bind._problem("OPS_NOT_REALISED", ops[0], f"{ck[0]} {ck[1]} is not a feature of the built scene "
                                           "(wrong key or kind, or the source no longer has it)"))
        if self.sculpt:                                   # TERRAIN-5: the ONE verdict is the verifier (compiler/verify) on the staged products (compile_region)
            return probs
        base_feats = base_feats() if callable(base_feats) else base_feats
        base = {(f.cls, f.key): f for f in base_feats}
        geom_ops = sorted({o["id"] for o in self.doc.ops if o["op"].startswith(("tree.", "building.", "rule.")) and o["id"] not in self.skipped})
        ruled = set(self.rules.hits) if self.rules is not None else set()          # RULES-5: a rule-hit building is held to the EXACT change below (own height-derived fields only), never skipped
        if self.rules is not None:
            probs += self._isolation_problems()
        for ck in sorted(set(base) | set(fmap)):
            if ck[1] in self.target_keys and self.rules is None:        # RULES-7: no target exemption in a rule layer (it cannot hold feature ops; fail closed if one ever did)
                continue
            a, b = base.get(ck), fmap.get(ck)
            ref = a or b
            if a is not None and b is not None and same_feature(a, b):
                continue
            if ck[0] == "building" and ck[1] in ruled and a is not None and b is not None and own_change_only(a, b):
                continue
            why = "missing from the edited scene" if b is None else "absent from the baseline" if a is None else "geometry changed"
            if ck[1] in ruled:
                why += " beyond the height-derived fields a zone rule may change"
            msg = f"feature {ck[1]} ({ck[0]}) is not targeted by any op but is {why} versus the layer-free baseline"
            if ck[0] == "terrain":
                msg += " (Milestone A edits must leave every terrain tile byte-identical; terrain editing is deferred)"
            ids = [i for i in geom_ops if i in self.ops]
            if not ids:
                ids = sorted(i for i in self.ops if self.ops[i]["op"] not in ("review-mark", "note") and i not in self.skipped)
            for i in ids:
                probs.append(bind._problem("OPS_NEIGHBOUR_CHANGED", self.ops[i], msg, group=f"{ck[0]}:{ck[1]}"))
        return probs

    def _isolation_problems(self) -> list:
        """RULES-5 (root-cause reassessment of RULES-2/4). A rule hit exempts a building only if the permitted output change is EXACTLY that building's own geometry. The
        mesher couples buildings through shared lattice vertices (wall levels; detailed roof blocks), so that holds iff the building is ISOLATED (rules/isolation.py: the
        mesher's own block builder). A rule-changed building that is part of a connected block is REFUSED, named by structure only (never by feature key)."""
        probs = []
        for key in sorted(self.rules.hits):
            n = self.block.get(key, 1)
            if n > 1:
                msg = (f"a zone rule would change a building that belongs to a connected block of {n} footprints that share wall vertices (a terrace or party-wall group): "
                       "only an isolated building can be changed by a zone rule, because the mesher builds a block jointly; narrow the zone to exclude the block or "
                       "edit its buildings one by one with feature ops")
                for o in self.rule_ops(key):
                    probs.append(bind._problem("OPS_NEIGHBOUR_CHANGED", o, msg, group=f"block:{key}"))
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
            moved = any(o["op"] == "tree.move" for o in ops)
            sized = any(o["op"] in ("tree.set", "tree.add") for o in ops)
            for fld in (("height", "crown_diameter") if (sized or not moved) else ()) + (("existence", "position") if ops[0]["op"] == "tree.add" else ()) \
                    + (("position",) if moved and ops[0]["op"] != "tree.add" else ()):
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
            elif o["op"] == "zone.set" and self.rules is not None:
                e["status"] = "ZONE"
                e["rules"] = sorted(r["id"] for r in self.rules.rules if r["scope"]["zone"] == oid)
            elif o["op"] == "rule.set" and self.rules is not None:
                n = sorted(k for k, ids in self.rules.hits.items() if oid in ids)
                e["status"] = "APPLIED" if n else "NO_EFFECT"
                e["applied_to"] = len(n)
                e["feature_keys"] = n[:50]
                e["label"] = "AUTHORED"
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
            if o["op"] == "terrain.sculpt" and oid not in self.skipped and self.sculpt_stats:
                e["terrain"] = dict(self.sculpt_stats["per_op"].get(oid, {}))
            if oid not in self.skipped:
                e.update(self._height_report(o, e, fmap, P, self.rules))
            out.append(e)
        counts = {}
        for e in out:
            counts[e["status"]] = counts.get(e["status"], 0) + 1
        rep = {"version": OPS_VERSION, "layer": self.layer, "source_id": S.SOURCE_PREFIX + self.layer,
               "input_sha256": self.digest, "region": self.region["name"], "counts": dict(sorted(counts.items())),
               "ops": out}
        if self.rules is not None:                        # RULES-3: the zones the compile-time private gate re-tests on EVERY compile (pipeline_real._zone_private_gate)
            rep["zone_ops"] = [dict(o) for o in sorted(self.doc.ops, key=lambda o: o["id"]) if o["op"] == "zone.set" and o["id"] not in self.skipped]
        if self.sculpt:                                   # TERRAIN-3: the strokes the released-artefact gate verifies (region mm, applied only)
            rep["sculpt_ops"] = [dict(o) for o in sorted(self.sculpt, key=lambda o: o["id"])]
        return dict(report, ops_full=json.loads(canon.canonical_bytes(rep)))

    @staticmethod
    def _height_report(o, e, fmap, P, rules=None) -> dict:
        """Requested vs realised height of every height-touching op and the cause class of the difference."""
        s = o.get("set") or {}
        if "height_mm" in s:
            req = s["height_mm"]
        elif "levels" in s:
            allow = P["roof_allowance_mm"] if rules is None else rules.peek("roof_allowance_mm", e.get("feature_key"), P["roof_allowance_mm"])
            req = s["levels"] * P["storey_height_mm"] + allow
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
    base = {}

    def base_feats():                                     # TERRAIN-5: lazy: a sculpt layer never needs it (the baseline is built once, by the gate)
        if "f" not in base:
            base["f"] = make(None).run()[0]
        return base["f"]
    skip = {}
    for _ in range(64):
        bld = make(lambda b, skip=dict(skip): wrap(b, skip))
        feats, rels, report = bld.run()
        ctx = bld._ops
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


def _ops_prov(ctx, combine_prov, prov, ops):
    """provenance of a feature an ops layer edited: the feature's own provenance combined with the ops source and the step of the ops'
    confidence."""
    step = step_for(_conf(ops))
    ops_prov = ctx.inp.provenance(steps=())
    prov = combine_prov(prov, [ops_prov], (step,))
    # combine_prov (compiler/real/scene.py) treats a licence it has ALREADY combined ("A AND B") as one atom, so adding
    # the ops licence to a building that carries lidar/DTM contributions repeats a part ("A AND ODbL-1.0 AND
    # ODbL-1.0"): terms.check_provenance compares with the DISTINCT set of the terms records and refuses it
    # (TERMS_LICENCE_MISMATCH, EDIT-7 finding). The licence of a feature is a SET: normalise it here.
    lic = " AND ".join(sorted({t for t in prov.licence_id.split(" AND ")}))
    if lic != prov.licence_id:
        prov = dataclasses.replace(prov, licence_id=lic)
    return prov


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
            self._ops.apply_buildings(self)
            self._ops.apply_rules(self, getattr(self, "data_root", None))
            self._ops.apply_terrain(self, getattr(self, "data_root", None))

        def build_ground(self):
            super().build_ground()
            self._ops.sculpt_stats = getattr(self.field, "sculpt", None)

        def _plan_building_no(self, p):
            plan = self._plan_building_ops(p)
            ctx = self._ops
            key = p.rec.key
            if ctx.rules is not None:                                                # RULES-5: the mesher's block size of this building (isolation predicate)
                if ctx.iso is None:
                    from ..rules import isolation
                    ctx.iso = isolation.level0(self.L0)
                ctx.block[key] = ctx.iso.get(id(p), 1)
            return plan

        def _plan_building_ops(self, p):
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
                    with (ctx.rules.silent() if ctx.rules is not None else contextlib.nullcontext()):    # the "generated" shadow plan decides nothing: it records no rule hit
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
            if (cls, key) in ctx.surfaces:                    # EDIT-11: surface material.set (appearance attributes only; geometry untouched)
                from ..real.scene import combine_prov
                prov = _ops_prov(ctx, combine_prov, prov, ctx.surface_ops[(cls, key)])
                attrs.update(ctx.surfaces[(cls, key)])
            rops = ctx.rule_ops(key) if cls == "building" else []
            if cls == "building" and (key in ctx.touched or rops):
                from ..real.scene import combine_prov
                ops = list(ctx.touched.get(key, ())) + rops
                conf = _conf(ops)
                prov = _ops_prov(ctx, combine_prov, prov, ops)
                if rops:                                     # RULES-1: a value decided by a zone rule is AUTHORED: bounded z_rule token + the ops provenance a feature op gets
                    attrs["z_rule"] = str(attrs.get("z_rule", "")) + "+zone_rule"
                if key in ctx.roof_colour:
                    attrs["roof_colour"] = ctx.roof_colour[key]
                if key in ctx.materials:                     # material.set: carried as feature attributes (the neutral appearance record)
                    attrs.update(ctx.materials[key])
                if conf == "inferred":
                    cap = {"height"} if key in ctx.height_edit else set()
                    assertions = tuple((n, Kind.INFERRED if n in cap else kk) for n, kk in assertions)
            return super()._add(source, key, cls, kind, v, t, attrs, prov, lines=lines, fp=fp, assertions=assertions)
    OpsBuilder.__name__ = "Ops" + base_cls.__name__
    return OpsBuilder
