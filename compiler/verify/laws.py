"""VERIFY-2 V2: the CLOSED law registry (DESIGN.md 3.2). A law is a pure predicate over (decoded record in B0, decoded record in B1, params) plus the
exact set of FIELDS it frees; every field it does not free is compared bit-equal by the engine. v1 laws: L-ZONLY (ground z only inside a region, with the
seam postcondition and declared height-derived attributes) and L-OWNGEOM-Z (one owner's non-base z plus declared attribute names). There is no
free-form law: a new law needs a producer, a registry test and a mutation test.

Units: every integer parameter is exact (mm / um). Positions are compared in the local ENU frame of the (shared) release frame; a z change perturbs
x/y at quantum level (ECEF quanta -> ENU), so horizontal equality of a MOVED vertex is "within horizontal_allowed_m" (a function of dz and the distance from the frame origin, VERIFY-7 M-B; there is no tolerance parameter); an UNMOVED vertex is bit-identical."""
from __future__ import annotations

import re
from dataclasses import dataclass

import numpy as np

from .. import canon
from .delta import DeltaError


@dataclass(frozen=True)
class Violation:
    code: str
    product: str
    owner: tuple
    field: str
    detail: str

    def key(self):
        return (self.code, self.product, "/".join(str(x) for x in self.owner), self.field, self.detail)

    def to_record(self):
        return {"code": self.code, "product": self.product, "owner": list(self.owner), "field": self.field, "detail": self.detail}


FEATURE_PRODUCTS = frozenset({"features.arrow", "visual.glb", "collision.o3col", "provenance.json"})


def _check_params(params, allowed, name, ceil=None):
    if not isinstance(params, dict) or set(params) - allowed:
        raise DeltaError(f"{name}: unknown params {sorted(set(params) - allowed) if isinstance(params, dict) else params} (there is no tolerance parameter: the horizontal "
                         f"displacement allowed for a vertical move is the function laws.horizontal_allowed_m)")
    if "attrs" in params and (not isinstance(params["attrs"], list) or not all(isinstance(a, str) for a in params["attrs"])):
        raise DeltaError(f"{name}: attrs must be a list of attribute names")
    if "classes" in params and (not isinstance(params["classes"], list) or not all(isinstance(a, str) for a in params["classes"])):
        raise DeltaError(f"{name}: classes must be a list")
    asp = params.get("assertion_aspects", [])
    if not isinstance(asp, list) or not all(isinstance(a, str) for a in asp):
        raise DeltaError(f"{name}: assertion_aspects must be a list of aspect names")
    ca = params.get("class_aspects", {})
    if not isinstance(ca, dict) or not all(isinstance(c, str) and isinstance(a, list) and all(isinstance(x, str) for x in a) for c, a in ca.items()):
        raise DeltaError(f"{name}: class_aspects must map a class name to a list of aspect names")
    if ceil is not None:
        reg = ceil.get("class_aspects", {})
        for c, a in ca.items():
            if not set(a) <= set(reg.get(c, ())):
                raise DeltaError(f"{name}: assertion aspects {sorted(set(a) - set(reg.get(c, ())))} of class {c!r} are not freeable by this producer (registered {sorted(reg.get(c, ()))})")
    if ceil is not None and not set(asp) <= set(ceil.get("aspects", ())):
        raise DeltaError(f"{name}: assertion aspects {sorted(set(asp) - set(ceil.get('aspects', ())))} are not freeable by this producer (registered {sorted(ceil.get('aspects', ()))})")
    attrs = params.get("attrs", [])
    kinds = params.get("attr_kinds", {})
    if not isinstance(kinds, dict) or not all(v in ("share", "max") for v in kinds.values()) or set(kinds) != set(attrs):
        raise DeltaError(f"{name}: attr_kinds must give exactly one bound kind ('share' or 'max') for every name in attrs (an attribute without a bound is never freed)")
    if ceil is not None and attrs:
        reg = ceil["attrs"]() if callable(ceil["attrs"]) else (ceil["attrs"] or {})
        for a in attrs:
            if reg.get(a) != kinds[a]:
                raise DeltaError(f"{name}: attribute {a!r} (kind {kinds[a]!r}) is not freeable by this producer (registered height-derived names: {sorted(reg)})")
    if "region_mm" in params:
        from .delta import _poly
        _poly(params["region_mm"], name + " region_mm")


class Ctx:
    """what a law may use: the two decoded releases, the shared frame, and ENU conversion of raw position arrays"""

    def __init__(self, r0, r1):
        from ..coordinates import LocalFrame
        self.r0, self.r1 = r0, r1
        self.frame = LocalFrame.from_record(r0.frame_record)
        self._moved = {}
        self._budget = 0
        self.skipped = set()                 # owners whose GLB the cross-product check could not compare exactly (crease-shaded)
        self.pending = {}                    # owner -> {derivation names} of freed fields that CHANGED (S1)
        self.ran = set()                     # (owner, derivation) that were performed

    def moved(self, owner):
        """features.arrow positions of `owner` between the builds -> dict(topology=bool, m=moved vertices, n=vertices, dmax_mm=largest 3-D move,
        dz_mm=largest vertical move) or None when the owner has no features.arrow record in both builds. Cached (laws ask per record)."""
        c = self._moved.get(owner, 0)
        if c != 0:
            return c
        a, b = self.r0.records.get(("features.arrow", owner)), self.r1.records.get(("features.arrow", owner))
        out = None
        if a is not None and b is not None:
            q0, q1 = a.values["positions_q"].reshape(-1, 3), b.values["positions_q"].reshape(-1, 3)
            same_topo = q0.shape == q1.shape and a.fields["triangles"] == b.fields["triangles"]
            if not same_topo:
                out = {"topology": True, "m": 0, "n": len(q0), "dmax_mm": None, "dz_mm": None}
            else:
                mv = (_rowbits(q0) != _rowbits(q1)).any(axis=1) if len(q0) else np.zeros(0, bool)
                if mv.any():
                    e0, e1 = self.enu("features.arrow", q0[mv]), self.enu("features.arrow", q1[mv])
                    d = e1 - e0
                    out = {"topology": False, "m": int(mv.sum()), "n": len(q0), "dmax_mm": float(np.sqrt((d * d).sum(axis=1)).max() * 1000.0),
                           "dz_mm": float(np.abs(d[:, 2]).max() * 1000.0)}
                else:
                    out = {"topology": False, "m": 0, "n": len(q0), "dmax_mm": 0.0, "dz_mm": 0.0}
        self._moved[owner] = out
        return out

    def moved_by_str(self, owner_s):
        """moved() for an owner given as its owner_str ("F/<class>/<source>\x1f<key>")"""
        parts = owner_s.split("/", 2)
        return self.moved((parts[0], parts[1], parts[2])) if len(parts) == 3 else None

    def piece_budget(self):
        """cap for one statistic counter of ownership.json (see LOwnDerived); None when no owner moved or a moved owner changed topology"""
        if self._budget != 0:
            return self._budget
        moved = {}
        for (p, o) in self.r0.records:
            if p == "features.arrow":
                mv = self.moved(o)
                if mv is not None and (mv["m"] > 0 or mv["topology"]):
                    moved[o] = mv
        out = None
        if moved and not any(m["topology"] for m in moved.values()):
            ntri = sum(len(self.r0.records[("features.arrow", o)].values["triangles"].reshape(-1, 3)) for o in moved)
            ms = {"/".join(str(x) for x in o) for o in moved}
            pieces = 0
            for (p, o), r in self.r0.records.items():
                if p == "ownership.json" and o[:2] == ("R", "stacked") and (o[2] in ms or o[3] in ms):
                    r1 = self.r1.records.get((p, o))
                    pieces += max(int(r.values["tree"].get("pieces", 0)), int(r1.values["tree"].get("pieces", 0)) if r1 else 0)
            out = 2 * ntri + pieces
        self._budget = out
        return out

    def enu(self, product, arr):
        """raw position array -> (n, 3) local ENU metres float64. features/collision: int64 ECEF quanta; glb: float32 (x, y, z) = ENU (e, u, -n)"""
        a = np.asarray(arr)
        if product == "visual.glb":
            a = a.astype(np.float64)
            return np.column_stack([a[:, 0], -a[:, 2], a[:, 1]]) if len(a) else np.zeros((0, 3))
        return self.frame.ecef_q_to_local(a.astype(np.int64)) if len(a) else np.zeros((0, 3))


def _position_arrays(product, rec):
    """-> {slot name: (field name, raw array (n, 3))}"""
    out = {}
    if product == "features.arrow":
        out["positions_q"] = ("positions_q", rec.values["positions_q"].reshape(-1, 3))
    elif product == "collision.o3col":
        out["corners"] = ("corners", rec.values["corners"].reshape(-1, 3))
    elif product == "visual.glb":
        for k, v in rec.values.items():
            if k.endswith(".POSITION"):
                out[k] = (k, v)
    return out


# ---- the FREED-FIELD REGISTRY (VERIFY-7 S1) ----------------------------------------------------------------------------------------------
# A law may free a field ONLY by listing it here, and every entry NAMES the derivation that fixes the freed value: a function recomputed from the layered
# release's own features.arrow record (or from the layered release) and compared with the freed artefact ("recomputed"), or a check of the freed value against
# the baseline inside the law itself ("law": region/tolerance for positions, the bound formula for a derived attribute). `freed_match` is the ONE path by which
# a field becomes free; `registry_problems` (run by every verify and by a test) refuses an entry without a derivation; the engine refuses a covered owner whose
# freed field changed and whose derivation did not run (FREED_NOT_DERIVED). A new freed field is therefore impossible without a derivation.
@dataclass(frozen=True)
class FreedField:
    product: str
    pattern: str                 # fullmatch regex over the record's field names; "{attr}" = one of the declared attribute names
    derivation: str
    kind: str = "recomputed"     # "recomputed" (derivations run by cross()) | "law" (performed inside Law.check against the baseline)
    owner_prefix: tuple = ()     # restricts to owners whose key starts with this (ownership.json records)


FREED = (
    FreedField("features.arrow", r"positions_q", "D_FEAT_POSITIONS", "law"),
    FreedField("features.arrow", r"observations", "D_OBS_IDS"),
    FreedField("features.arrow", r"kind", "D_KIND_MEET"),                                  # VERIFY-11 M1: the feature kind is the meet of its assertions (the writer's invariant)
    FreedField("visual.glb", r"extras\.kind", "D_KIND_MEET"),
    FreedField("provenance.json", r"kind", "D_KIND_MEET"),
    FreedField("provenance.json", r"obs\.0\.kind", "D_KIND_MEET"),
    FreedField("features.arrow", r"assertions", "D_ASSERTIONS_AGREE"),
    FreedField("features.arrow", r"attr:{attr}", "D_FEAT_ATTR_BOUND", "law"),
    FreedField("visual.glb", r".*\.POSITION", "D_GLB_FROM_FEATURES"),
    FreedField("visual.glb", r".*\.POSITION\.meta", "D_GLB_FROM_FEATURES"),
    FreedField("collision.o3col", r"corners", "D_COLLISION_FROM_FEATURES"),
    FreedField("provenance.json", r"obs\.ids", "D_OBS_IDS"),
    FreedField("provenance.json", r"obs\.0\.positions_q", "D_PROV_POSITIONS"),        # ONLY the geometry observation (index 0); supporting observations are bit-equal
    FreedField("provenance.json", r"obs\.0\.assertions", "D_ASSERTIONS_AGREE"),
    FreedField("provenance.json", r"obs\.0\.attr:{attr}", "D_PROV_ATTR"),
    FreedField("ownership.json", r"min_separation_mm_approx", "D_OWN_SEPARATION", "law", ("R", "stacked")),
    FreedField("ownership.json", r"pieces", "D_OWN_PIECES", "law", ("R", "stacked")),
    FreedField("ownership.json", r"v", "D_OWN_STAT", "law", ("R", "stats")),
)
LAW_DERIVATIONS = frozenset({"D_FEAT_POSITIONS", "D_FEAT_ATTR_BOUND", "D_OWN_SEPARATION", "D_OWN_PIECES", "D_OWN_STAT"})     # performed inside the law's own check


def freed_match(product, owner, field, attrs=()):
    """-> the FreedField that frees `field` of this record, or None (not free). The ONE freeing path."""
    for ff in FREED:
        if ff.product != product or (ff.owner_prefix and tuple(owner[:len(ff.owner_prefix)]) != ff.owner_prefix):
            continue
        pat = ff.pattern
        if "{attr}" in pat:
            if not attrs:
                continue
            pat = pat.replace("{attr}", "(?:" + "|".join(re.escape(a) for a in sorted(attrs)) + ")")
        if re.fullmatch(pat, field, re.S):
            return ff
    return None


def registry_problems(registry=None) -> list:
    """every freed field names a derivation that exists (a function in DERIVATIONS, or a law-performed one in LAW_DERIVATIONS) and its kind agrees"""
    out = []
    for ff in (FREED if registry is None else registry):
        try:
            re.compile(ff.pattern.replace("{attr}", "x"))
        except re.error as e:
            out.append(f"{ff.product}:{ff.pattern}: invalid pattern ({e})")
        if ff.kind == "recomputed" and ff.derivation not in DERIVATIONS:
            out.append(f"{ff.product}:{ff.pattern} frees a field with no derivation ({ff.derivation!r} is not registered)")
        elif ff.kind == "law" and ff.derivation not in LAW_DERIVATIONS:
            out.append(f"{ff.product}:{ff.pattern}: law-checked derivation {ff.derivation!r} is not declared in LAW_DERIVATIONS")
        elif ff.kind not in ("recomputed", "law"):
            out.append(f"{ff.product}:{ff.pattern}: unknown derivation kind {ff.kind!r}")
    return out


def _freed_changed(product, owner, rec0, rec1, attrs):
    """-> (freed field names that differ, other differing field names)"""
    fr, other = [], []
    for f in _diff_fields(rec0, rec1):
        (fr if freed_match(product, owner, f, attrs) is not None else other).append(f)
    return fr, other


def _diff_fields(rec0, rec1):
    return sorted(k for k in set(rec0.fields) | set(rec1.fields) if rec0.fields.get(k) != rec1.fields.get(k))


# ---- derivations: recomputed from the layered release and compared --------------------------------------------------------------------------
def _feature(ctx, owner):
    f = ctx.r1.records.get(("features.arrow", owner))
    if f is None:
        return None, None, None
    return f, f.values["positions_q"].reshape(-1, 3), f.values["triangles"].reshape(-1, 3)


def d_collision_from_features(ctx, owner, params):
    """collision corners == features positions_q[triangles] (int64 quanta, bit-exact; line features have no collision)"""
    f, q, t = _feature(ctx, owner)
    c = ctx.r1.records.get(("collision.o3col", owner))
    if f is None or c is None:
        return []
    got = c.values["corners"].reshape(-1, 3, 3)
    exp = q[t] if len(t) else np.zeros((0, 3, 3), np.int64)
    if exp.shape != got.shape or not (exp == got).all():
        return [Violation("CROSS_PRODUCT", "collision.o3col", owner, "corners", "the collision corners are not positions_q[triangles] of features.arrow (the artefacts disagree)")]
    return []


def d_glb_from_features(ctx, owner, params):
    """visual.glb POSITION == the float32 local ENU of features positions_q in glTF axes (e, u, -n), + the exporter's line lift for line features (bit-exact; the
    writer's own arithmetic); features with shading=crease* are re-welded by the exporter and are not checked (listed in ctx.skipped)"""
    from ..real.products_real import LINE_VISUAL_OFFSET_M
    f, q, t = _feature(ctx, owner)
    g = ctx.r1.records.get(("visual.glb", owner))
    if f is None or g is None or not len(q):
        return []
    pos = [a for k, a in g.values.items() if k.endswith(".POSITION")]
    fe = ctx.r1.feature_by_owner.get(owner) if hasattr(ctx.r1, "feature_by_owner") else None
    if fe is not None and any(a[0] == "shading" and str(a[1]).startswith("crease") for a in fe["attributes"]):
        ctx.skipped.add(owner)
        return []
    e = ctx.enu("features.arrow", q)
    if not len(t):
        e = e + np.array([0.0, 0.0, LINE_VISUAL_OFFSET_M])
    exp = np.stack([e[:, 0], e[:, 2], -e[:, 1]], axis=1).astype("<f4")
    if not pos or any(p.shape != exp.shape or not (np.ascontiguousarray(p).view(np.uint32) == exp.view(np.uint32)).all() for p in pos):
        return [Violation("CROSS_PRODUCT", "visual.glb", owner, "POSITION", "the GLB positions are not the float32 local ENU of features.arrow positions_q (the artefacts disagree)")]
    return []


def _geom_obs(ctx, owner):
    obs = getattr(ctx.r1, "prov_obs", {}).get(owner)
    return obs, (obs[0] if obs else None)


def d_obs_ids(ctx, owner, params):
    """every observation id is the content hash of its body (so an id changes only with its body) and the features.arrow observation list names exactly them"""
    v = []
    obs, _ = _geom_obs(ctx, owner)
    if obs is None:
        return v
    for i, o in enumerate(obs):
        if o["observation_id"] != "obs-" + canon.hex_of(canon.digest_obj(o["body"])):
            v.append(Violation("CROSS_PRODUCT", "provenance.json", owner, f"obs.{i}", "an observation id is not the content hash of its body (the id and the body disagree)"))
    fe = ctx.r1.feature_by_owner.get(owner)
    if fe is not None and [o["observation_id"] for o in obs] != list(fe["observations"]):
        v.append(Violation("CROSS_PRODUCT", "provenance.json", owner, "obs.ids", "the observation ids of provenance.json differ from the features.arrow observation list"))
    return v


def d_prov_positions(ctx, owner, params):
    """VERIFY-7 M-A: the geometry observation's positions_q digest equals the array digest of the feature's positions (the writer's own definition, observations.body)"""
    f, q, _ = _feature(ctx, owner)
    _, g = _geom_obs(ctx, owner)
    if f is None or g is None:
        return []
    want = canon.array_digest(np.ascontiguousarray(f.values["positions_q"].reshape(-1, 3).astype(np.int64)))
    if g["body"].get("positions_q") != want:
        return [Violation("CROSS_PRODUCT", "provenance.json", owner, "obs.0.positions_q", "the geometry observation's positions_q digest is not the digest of the feature's positions_q")]
    return []


def d_assertions_agree(ctx, owner, params):
    """VERIFY-7 L-A: the feature's assertions (aspect, kind) equal the geometry observation's"""
    fe = getattr(ctx.r1, "feature_by_owner", {}).get(owner)
    _, g = _geom_obs(ctx, owner)
    if fe is None or g is None:
        return []
    fa = [[a[0], getattr(a[1], "value", a[1])] for a in fe["assertions"]]
    ga = [[a[0], a[1]] for a in g["body"]["assertions"]]
    if canon.digest_obj(fa) != canon.digest_obj(ga):
        return [Violation("CROSS_PRODUCT", "provenance.json", owner, "obs.0.assertions", "the feature's assertions differ from the geometry observation's")]
    return []


def d_prov_attr(ctx, owner, params):
    """the declared height-derived attribute values of the geometry observation equal the feature's (presence included)"""
    fe = getattr(ctx.r1, "feature_by_owner", {}).get(owner)
    _, g = _geom_obs(ctx, owner)
    if fe is None or g is None:
        return []
    fa = {a[0]: a[1] for a in fe["attributes"]}
    ga = {a[0]: a[1] for a in g["body"]["attributes"]}
    v = []
    for name in sorted(set(params.get("attrs", []))):
        if (name in fa) != (name in ga) or (name in fa and (type(fa[name]), fa[name]) != (type(ga[name]), ga[name])):
            v.append(Violation("CROSS_PRODUCT", "provenance.json", owner, f"attr:{name}", f"the declared derived attribute {name} differs between features.arrow and the geometry observation"))
    return v


def d_kind_meet(ctx, owner, params):
    """VERIFY-11 M1 (REVIEW4): recomputed from the layered release, never a bare permission: the evidence kind of a feature is the MEET of its assertion kinds (the
    writer's own invariant, SceneFeature._add / observations._assertions). The kind carried by features.arrow, by the provenance.json feature record, by its geometry
    observation (obs.0 body) and by the visual.glb node extras must all equal that meet."""
    from ..observations import meet
    fe = getattr(ctx.r1, "feature_by_owner", {}).get(owner)
    if fe is None:
        return []
    try:
        want = meet(_kind(a) for a in fe["assertions"]).value
    except (ValueError, KeyError):
        return [Violation("CROSS_PRODUCT", "features.arrow", owner, "kind", "the feature's assertions do not name evidence kinds, so its kind cannot be recomputed")]
    v = []
    if fe["kind"] != want:
        v.append(Violation("CROSS_PRODUCT", "features.arrow", owner, "kind", f"the feature kind {fe['kind']!r} is not the meet {want!r} of its assertions"))
    _, g = _geom_obs(ctx, owner)
    pk = getattr(ctx.r1, "prov_kind", {}).get(owner)
    if pk is not None and pk != want:
        v.append(Violation("CROSS_PRODUCT", "provenance.json", owner, "kind", f"the provenance feature kind {pk!r} is not the meet {want!r} of the feature's assertions"))
    if g is not None and g["body"].get("kind") != want:
        v.append(Violation("CROSS_PRODUCT", "provenance.json", owner, "obs.0.kind", f"the geometry observation's kind {g['body'].get('kind')!r} is not the meet {want!r} of the feature's assertions"))
    gk = getattr(ctx.r1, "glb_kind", {}).get(owner)
    if gk is not None and gk != want:
        v.append(Violation("CROSS_PRODUCT", "visual.glb", owner, "extras.kind", f"the GLB node kind {gk!r} is not the meet {want!r} of the feature's assertions"))
    return v


DERIVATIONS = {"D_KIND_MEET": d_kind_meet, "D_COLLISION_FROM_FEATURES": d_collision_from_features, "D_GLB_FROM_FEATURES": d_glb_from_features, "D_OBS_IDS": d_obs_ids,
               "D_PROV_POSITIONS": d_prov_positions, "D_ASSERTIONS_AGREE": d_assertions_agree, "D_PROV_ATTR": d_prov_attr}
assert not registry_problems(), registry_problems()


def run_derivations(ctx, owner, params):
    """run EVERY recomputed derivation for a covered owner (a change in ONE artefact must be visible against the others whether or not they changed) and record
    that it ran; the freed-and-changed fields' derivations (ctx.pending) are a subset, and unrun_derivations() refuses any that did not run"""
    v = []
    for name in sorted(DERIVATIONS):
        v += DERIVATIONS[name](ctx, owner, params)
        ctx.ran.add((owner, name))
    return v


def unrun_derivations(ctx) -> list:
    """freed-and-changed fields whose derivation never ran (law-performed ones mark themselves in Law.check)"""
    return [Violation("FREED_NOT_DERIVED", "-", o, n, f"a freed field changed and its derivation {n} was not performed") for o, names in sorted(ctx.pending.items())
            for n in sorted(names) if (o, n) not in ctx.ran]


# the writer's rule for a line feature that is draped on the field (scene_osm.py, OSM car-road centreline): footprint, height and surface carry ONE kind, the
# z kind of the draped vertices (`zk`); width has its own. A producer that declares class_aspects for the class may change them only TOGETHER, and only to INFERRED.
TIED_ASPECTS = {"road_centerline": ("footprint", "height", "surface")}


def _kind(a):
    return getattr(a[1], "value", a[1])


def _aspect_violations(owner, product, rec0, rec1, params):
    """L-A: only the aspect KINDS the producer declares (sculpt: height; per class, class_aspects) may change; the aspect names never. L3: a changed kind may only
    become INFERRED (a sculpt never adds evidence). H1: aspects the writer ties to one kind (TIED_ASPECTS) are recomputed: after a change they all carry the
    same kind in the layered build, as the writer makes them"""
    n0 = [a[0] for a in rec0.values["assertions"]]
    n1 = [a[0] for a in rec1.values["assertions"]]
    if n0 != n1:
        return [Violation("LAW_FIELD", product, owner, "assertions", "assertion aspect names differ (only kinds are freed)")]
    changed = sorted({a[0] for a, b in zip(rec0.values["assertions"], rec1.values["assertions"]) if canon.digest_obj(list(a)) != canon.digest_obj(list(b))})
    allowed = set(params.get("assertion_aspects", [])) | set(params.get("class_aspects", {}).get(owner[1], []))
    extra = sorted(set(changed) - allowed)
    if extra:
        return [Violation("LAW_FIELD", product, owner, "assertions", f"the assertion kind of aspect {extra} changed, but the producer declares only {sorted(allowed)}")]
    v = []
    kinds1 = {a[0]: _kind(a) for a in rec1.values["assertions"]}
    for asp in changed:
        if kinds1[asp] != "INFERRED":
            v.append(Violation("LAW_FIELD", product, owner, "assertions", f"the assertion kind of aspect {asp} became {kinds1[asp]}: a sculpt may only make it INFERRED"))
    tied = TIED_ASPECTS.get(owner[1])
    if tied and set(changed) & set(tied):
        ks = {a: kinds1.get(a) for a in tied}
        if len(set(ks.values())) != 1:
            v.append(Violation("LAW_FIELD", product, owner, "assertions", f"the aspects {list(tied)} of a {owner[1]} carry one kind in the writer (the z kind of the draped line); the layered kinds {ks} disagree"))
    return v


class Law:
    name = ""
    free_products = FEATURE_PRODUCTS
    allowed_params = frozenset()

    def validate_params(self, params, ceil=None, selector=None):
        _check_params(params, self.allowed_params, self.name, ceil)

    def attrs(self, params):
        return set(params.get("attrs", []))

    def check(self, ctx, owner, product, rec0, rec1, params):
        v = []
        freed, other = _freed_changed(product, owner, rec0, rec1, self.attrs(params))
        for f in other:
            v.append(Violation("LAW_FIELD", product, owner, f, f"{self.name} does not free field {f}"))
        for f in freed:
            ctx.pending.setdefault(owner, set()).add(freed_match(product, owner, f, self.attrs(params)).derivation)
        derived_changed = [f for f in freed if f not in ("positions_q", "corners") and not f.endswith(".POSITION") and not f.endswith(".POSITION.meta")]
        if derived_changed:
            mv = ctx.moved(owner)
            if mv is None or mv["topology"] or mv["m"] == 0:
                v.append(Violation("LAW_NOMOVE", product, owner, ",".join(derived_changed[:4]),
                                   "assertions / observations / derived attributes changed on an owner that has no moved vertex (or changed topology): they are consequences of a move"))
            elif product == "features.arrow":
                kinds = params.get("attr_kinds", {})
                for f in derived_changed:
                    if not f.startswith("attr:") or f[5:] not in kinds:
                        continue
                    name, rule = f[5:], kinds[f[5:]]
                    x0, x1 = rec0.values["attr_values"].get(name), rec1.values["attr_values"].get(name)
                    if type(x0) is not int or type(x1) is not int:
                        v.append(Violation("LAW_DERIVED", product, owner, f, f"{name}: a derived {rule} attribute must be an integer in both builds"))
                        continue
                    bound = -(-1000 * mv["m"] // mv["n"]) + 1 if rule == "share" else int(np.ceil(mv["dz_mm"])) + 1
                    if abs(x1 - x0) > bound:
                        v.append(Violation("LAW_DERIVED", product, owner, f, f"{name} changed by {abs(x1 - x0)}, more than the {rule} bound {bound} that {mv['m']} moved vertices "
                                                                              f"of {mv['n']} (largest vertical move {mv['dz_mm']:.1f} mm) allow"))
                kr1 = rec1.values["attr_values"].get("kerb_raised_vertex_permille")
                mx1 = rec1.values["attr_values"].get("kerb_raise_max_mm")
                if kr1 == 0 and type(mx1) is int and mx1 > 0:
                    v.append(Violation("LAW_DERIVED", product, owner, "attr:kerb_raise_max_mm",
                                       "kerb_raised_vertex_permille is 0 (no vertex above the field) but kerb_raise_max_mm is positive: inconsistent derived pair"))
        if product == "features.arrow" and any(f.startswith("attr:") for f in freed):      # the bound loop above (or the LAW_NOMOVE refusal) decided them
            ctx.ran.add((owner, "D_FEAT_ATTR_BOUND"))
        if "assertions" in freed:
            v += _aspect_violations(owner, product, rec0, rec1, params)
        if product in ("features.arrow", "visual.glb", "collision.o3col"):
            for slot, (fname, a0) in _position_arrays(product, rec0).items():
                a1 = _position_arrays(product, rec1).get(slot)
                if a1 is None:
                    v.append(Violation("LAW_FIELD", product, owner, fname, "position array missing in the layered build"))
                    continue
                if rec0.fields.get(fname) == rec1.fields.get(fname):
                    continue
                v += self.positions(ctx, owner, product, fname, a0, a1[1], params)
                if product == "features.arrow":
                    ctx.ran.add((owner, "D_FEAT_POSITIONS"))
        return v

    def positions(self, ctx, owner, product, fname, a0, a1, params):
        raise NotImplementedError

    def post(self, ctx, covered, params_of):
        return []

    def cross(self, ctx, owner, params):
        """cross-product consistency of ONE covered owner in the layered build (VERIFY-5 M2; VERIFY-7 S1): every derivation a changed freed field depends on is
        recomputed from the layered release and compared. Which derivations run is a function of the registry and the observed change, never of the Delta."""
        return run_derivations(ctx, owner, params)


def _rowbits(a):
    a = np.ascontiguousarray(a)
    return a.view(np.uint8).reshape(len(a), -1) if len(a) else np.zeros((0, 1), np.uint8)


def _first(mask):
    return int(np.flatnonzero(mask)[0])


# ---- the horizontal displacement model (VERIFY-7 M-B) --------------------------------------------------------------------------------------
# A z-only move is a move along the vertical of the region's reference system (the ellipsoid normal at the vertex). The release frame is a tangent plane at its
# origin, so at distance r from the origin the vertex normal is tilted by about r/R from the frame's up axis: a vertical move of dz shifts the vertex by about
# dz * r / R in the frame's horizontal plane (LOCAL-MEASURED against pyproj, REVIEW2 M-B: 21 um for dz 1 m at 100 m; the table of REVIEW2 inspect6.py).
# The model is a FUNCTION of the vertex, never a chosen constant:
#     allowed per-axis horizontal change = 2 quanta (ECEF rounding of both endpoints seen through the ENU rotation, <= sqrt(3) quanta)
#                                          + |dz| * (hypot(e0, n0) / R_MIN * (1 + 1e-3) + ENU_TOL)   (ENU_TOL: the frame basis is the ENU basis only to that tolerance)         (R_MIN = 6.335e6 m: the smallest radius of curvature of the Earth)
#                                          + for visual.glb: the float32 spacing of both endpoint coordinates (the GLB stores float32).
R_MIN_M = 6.335e6
MODEL_MARGIN = 1.0 + 1e-3


def horizontal_allowed_m(product, e0, e1):
    """per moved vertex: the largest |de|, |dn| the model above allows (metres), given the baseline and layered local ENU (n, 3)"""
    from ..coordinates import Q, ENU_TOL
    dz = np.abs(e1[:, 2] - e0[:, 2])
    r = np.hypot(e0[:, 0], e0[:, 1])
    tol = 2.0 * Q + dz * (r / R_MIN_M * MODEL_MARGIN + ENU_TOL)
    if product == "visual.glb":
        m = np.maximum(np.abs(e0[:, :2]).max(axis=1), np.abs(e1[:, :2]).max(axis=1)).astype(np.float32)
        tol = tol + 2.0 * np.spacing(m).astype(np.float64)
    return tol


DIRECTION_SPREAD = 0.02          # the ellipsoid's radius of curvature (6.335e6 .. 6.399e6 m) and its anisotropy move the tilt of the vertical by < 1% of dz * r / R; 2% is the allowance


def horizontal_expected_m(e0, e1):
    """VERIFY-9 L2: a move along the vertical of the reference system shifts a vertex, in the frame's horizontal plane, by dz * (e0, n0) / R (the vertical at a
    point r from the frame origin is tilted by r / R, radially outwards). R is the mid radius of curvature; the spread is allowed in `_horizontal_ok`"""
    return (e1[:, 2] - e0[:, 2])[:, None] * e0[:, :2] / (0.5 * (R_MIN_M + 6.399e6))


def _horizontal_ok(ctx, product, owner, fname, a0, a1, moved, directional=False):
    """moved vertices: |de|, |dn| <= horizontal_allowed_m (z free). `directional` (a sculpt: its z moves along the vertical of the reference system): the horizontal
    shift must also be the one that vertical move causes, horizontal_expected_m, to within DIRECTION_SPREAD of it (+ the quantum terms), so a sideways move of a
    vertex that also moves vertically is refused in ANY direction. -> (violations, enu0 of moved, enu1 of moved)"""
    e0, e1 = ctx.enu(product, a0[moved]), ctx.enu(product, a1[moved])
    d = np.abs(e1[:, :2] - e0[:, :2]).max(axis=1)
    tol = horizontal_allowed_m(product, e0, e1)
    v = []
    if (d > tol).any():
        i = _first(d > tol)
        v.append(Violation("LAW_XY", product, owner, fname, f"a moved vertex changes horizontally by {d[i] * 1000:.4f} mm (> {tol[i] * 1000:.4f} mm, the displacement a "
                                                        f"vertical move of {abs(e1[i, 2] - e0[i, 2]) * 1000:.1f} mm at {np.hypot(*e0[i, :2]):.0f} m from the frame origin can cause): "
                                                        f"{np.round(e0[i], 6).tolist()} -> {np.round(e1[i], 6).tolist()}"))
    elif directional and len(e0):
        from ..coordinates import Q, ENU_TOL
        dz = np.abs(e1[:, 2] - e0[:, 2])
        r = np.hypot(e0[:, 0], e0[:, 1])
        dd = np.abs(e1[:, :2] - e0[:, :2] - horizontal_expected_m(e0, e1)).max(axis=1)
        tol2 = 2.0 * Q + dz * (r / R_MIN_M * DIRECTION_SPREAD + ENU_TOL)
        if product == "visual.glb":
            tol2 = tol2 + 2.0 * np.spacing(np.maximum(np.abs(e0[:, :2]).max(axis=1), np.abs(e1[:, :2]).max(axis=1)).astype(np.float32)).astype(np.float64)
        if (dd > tol2).any():
            i = _first(dd > tol2)
            v.append(Violation("LAW_XY", product, owner, fname, f"a moved vertex does not move along the vertical: its horizontal shift differs by {dd[i] * 1000:.4f} mm from the "
                                                            f"{np.round(horizontal_expected_m(e0, e1)[i] * 1000, 4).tolist()} mm that a vertical move of {dz[i] * 1000:.1f} mm at "
                                                            f"{r[i]:.0f} m from the frame origin causes (> {tol2[i] * 1000:.4f} mm)"))
    return v, e0, e1


def _seam_arrays(ctx, product, covered_owners):
    """(arrays in B0, arrays in B1, owner of every vertex) of EVERY owner of the product that exists in both builds (L2: an uncovered owner's vertex that
    coincides with a covered one belongs to the coincidence group; covered owners come first so that a violation names one of them)"""
    A0, A1, own = [], [], []
    done = set()
    cov = set(covered_owners)
    order = list(covered_owners) + sorted((o for (p, o) in ctx.r0.records if p == product and o[0] == "F" and o not in cov), key=lambda o: o)
    for owner in order:
        if owner in done:
            continue
        done.add(owner)
        r0, r1 = ctx.r0.records.get((product, owner)), ctx.r1.records.get((product, owner))
        if r0 is None or r1 is None:
            continue
        for slot, (fname, a0) in _position_arrays(product, r0).items():
            a1 = _position_arrays(product, r1).get(slot)
            if a1 is not None and a1[1].shape == a0.shape and len(a0):
                A0.append(np.ascontiguousarray(a0))
                A1.append(np.ascontiguousarray(a1[1]))
                own += [owner] * len(a0)
    return A0, A1, own


def _outside_region(poly, e):
    """moved-vertex endpoints (n, 3 local ENU) not inside the region polygon"""
    import shapely
    return ~shapely.intersects_xy(poly, e[:, 0], e[:, 1])


class LZonly(Law):
    name = "L-ZONLY"
    allowed_params = frozenset({"region_mm", "classes", "attrs", "attr_kinds", "assertion_aspects", "class_aspects"})

    def validate_params(self, params, ceil=None, selector=None):
        super().validate_params(params, ceil, selector)
        if "region_mm" not in params or "classes" not in params:
            raise DeltaError("L-ZONLY needs region_mm and classes")
        from .delta import polygon_area_m2, geom_mm, n_parts
        import shapely
        reg = geom_mm(params["region_mm"], "L-ZONLY region_mm")
        if ceil is not None and n_parts(params["region_mm"]) > ceil.get("max_parts", 1):
            raise DeltaError(f"L-ZONLY: {n_parts(params['region_mm'])} polygons exceed the producer ceiling {ceil.get('max_parts', 1)}")
        if ceil is not None and polygon_area_m2(params["region_mm"]) > ceil["max_area_m2"]:
            raise DeltaError(f"L-ZONLY: region of {polygon_area_m2(params['region_mm']):.0f} m2 exceeds the producer ceiling {ceil['max_area_m2']:.0f} m2")
        if selector is not None and "polygon_mm" in selector:
            sel = geom_mm(selector["polygon_mm"], "L-ZONLY selector polygon")
            if not shapely.covers(sel, reg):
                raise DeltaError("L-ZONLY: region_mm is not inside the selector polygon (the law's region may be the selector's, never larger)")
            if not set(params["classes"]) <= set(selector["classes"]):
                raise DeltaError("L-ZONLY: the law's classes are not a subset of the selector's classes")
        elif selector is not None:
            raise DeltaError("L-ZONLY needs a polygon selector (its region is bound to the selector polygon)")

    def check(self, ctx, owner, product, rec0, rec1, params):
        v = []
        if owner[0] != "F" or owner[1] not in params["classes"]:
            return [Violation("LAW_CLASS", product, owner, "-", f"owner class is not one of the law's classes {params['classes']}")]
        return v + super().check(ctx, owner, product, rec0, rec1, params)

    def positions(self, ctx, owner, product, fname, a0, a1, params):
        if a0.shape != a1.shape:
            return [Violation("LAW_TOPOLOGY", product, owner, fname, f"vertex count {len(a0)} -> {len(a1)}")]
        moved = (_rowbits(a0) != _rowbits(a1)).any(axis=1)
        if not moved.any():
            return []
        v, e0, e1 = _horizontal_ok(ctx, product, owner, fname, a0, a1, moved, directional=True)
        import shapely
        from .delta import geom_m
        poly = geom_m(params["region_mm"])
        shapely.prepare(poly)
        for tag, e in (("baseline", e0), ("layered", e1)):
            outside = _outside_region(poly, e)
            if outside.any():
                i = _first(outside)
                v.append(Violation("LAW_REGION", product, owner, fname, f"a moved vertex lies outside the declared region at its {tag} endpoint "
                                                                         f"({np.round(e[i], 4).tolist()}); {int(outside.sum())} of {len(e)} moved vertices"))
        return v

    def post(self, ctx, covered, params_of):
        """seam postcondition (per artefact): vertices coincident in B0 across ALL owners of the artefact stay coincident in B1 (an uncovered owner's vertex
        that touched a covered one is part of the group: moving the covered vertex away from it opens a seam)"""
        out = []
        for product in ("features.arrow", "visual.glb", "collision.o3col"):
            A0, A1, own = _seam_arrays(ctx, product, [o for o, _ in covered])
            if not A0:
                continue
            B0, B1 = np.concatenate(A0), np.concatenate(A1)
            row0, row1 = _rowbits(B0), _rowbits(B1)
            moved = (row0 != row1).any(axis=1)
            if not moved.any():
                continue
            dt = np.dtype((np.void, row0.shape[1]))
            k0 = np.ascontiguousarray(row0).view(dt).ravel()
            hit = np.isin(k0, np.unique(k0[moved]))
            idx = np.flatnonzero(hit)
            u, inv = np.unique(k0[idx], return_inverse=True)
            k1 = np.ascontiguousarray(row1[idx]).view(dt).ravel()
            order = np.argsort(inv, kind="stable")
            first = np.zeros(len(u), np.int64)
            first[inv[order][::-1]] = order[::-1]               # first member of each group
            bad = k1 != k1[first[inv]]
            if bad.any():
                i = idx[_first(bad)]
                out.append(Violation("LAW_SEAM", product, own[i], "positions", f"{int(bad.sum())} vertices coincident in the baseline are no longer coincident "
                                                                                 f"in the layered build (seam opened)"))
        return out


class LOwnGeomZ(Law):
    """L-OWNGEOM-Z (tightened by VERIFY-5 M3, DESIGN 3.2): one owner's geometry. x,y of EVERY vertex equal within the quantum tolerance (no sideways
    move beyond horizontal_allowed_m), the BASE vertices bit-identical in x, y and z, z of the other vertices free. The base set is a DECLARED
    producer parameter (`base`: owner string -> sorted vertex indices of the baseline feature), never inferred from heights (a sloped footprint defeats a
    z band); the verifier only checks that the declared set contains the lowest vertex of the baseline."""
    name = "L-OWNGEOM-Z"
    allowed_params = frozenset({"classes", "attrs", "attr_kinds", "base", "assertion_aspects"})

    def validate_params(self, params, ceil=None, selector=None):
        super().validate_params(params, ceil, selector)
        if "classes" not in params or "base" not in params:
            raise DeltaError("L-OWNGEOM-Z needs classes and base")
        b = params["base"]
        if not isinstance(b, dict) or not b or not all(isinstance(k, str) and isinstance(v, list) and v and all(type(i) is int and i >= 0 for i in v)
                                                      and v == sorted(set(v)) for k, v in b.items()):
            raise DeltaError("L-OWNGEOM-Z: base must map owner strings to non-empty sorted lists of distinct vertex indices")
        if selector is not None:
            if set(selector) != {"keys"}:
                raise DeltaError("L-OWNGEOM-Z takes a keys selector")
            want = {"/".join(("F", c, f"{src}\x1f{k}")) for c, src, k in selector["keys"]}
            if set(b) != want:
                raise DeltaError("L-OWNGEOM-Z: base must be declared for exactly the selected owners")

    def check(self, ctx, owner, product, rec0, rec1, params):
        if owner[0] != "F" or owner[1] not in params["classes"]:
            return [Violation("LAW_CLASS", product, owner, "-", f"owner class is not one of the law's classes {params['classes']}")]
        if "/".join(str(x) for x in owner) not in params["base"]:
            return [Violation("LAW_BASE", product, owner, "-", "no base vertex set is declared for this owner")]
        return super().check(ctx, owner, product, rec0, rec1, params)

    def positions(self, ctx, owner, product, fname, a0, a1, params):
        if a0.shape != a1.shape:
            return [Violation("LAW_TOPOLOGY", product, owner, fname, f"vertex count {len(a0)} -> {len(a1)}")]
        moved = (_rowbits(a0) != _rowbits(a1)).any(axis=1)
        if not moved.any():
            return []
        # the base set is declared for the FEATURE's vertex order (features.arrow); other artefacts are bound to it by the cross-product check (same vertices)
        if product != "features.arrow":
            return []
        base_idx = params["base"]["/".join(str(x) for x in owner)]
        if base_idx[-1] >= len(a0):
            return [Violation("LAW_BASE", product, owner, fname, f"declared base vertex {base_idx[-1]} is out of range ({len(a0)} vertices)")]
        base = np.zeros(len(a0), bool)
        base[base_idx] = True
        e_all = ctx.enu(product, a0)
        v = []
        if not base[e_all[:, 2] <= e_all[:, 2].min() + 1e-6].any():
            v.append(Violation("LAW_BASE", product, owner, fname, "the declared base does not contain the lowest baseline vertex"))
        if (moved & base).any():
            i = _first(moved & base)
            v.append(Violation("LAW_BASE", product, owner, fname, f"a base vertex moved (vertex {i}, z {e_all[i, 2]:.4f} m): the base is frozen"))
        hv, _, _ = _horizontal_ok(ctx, product, owner, fname, a0, a1, moved & ~base)
        return v + hv


class LOwnDerived(Law):
    """L-DERIVED-OWN (V3): ownership.json is a REPORT derived from the released geometry by ownership-exact (stacked pairs, piece counts, separation,
    statistics). It is the ONE declared derived-attribute law. A stacked record may differ only in `min_separation_mm_approx` and `pieces`, and only when one
    of its two owners has a moved vertex (same topology) in features.arrow; the separation of two surfaces changes by at most the largest 3-D vertex move of
    either owner (+ 2 mm rounding). A statistic counter may differ only when some owner moved; `triangles` never; each counter by at most
    B = 2 * (triangles of the moved owners) + sum(max(pieces0, pieces1)) over the stacked records that touch a moved owner (premise, HYPOTHESIS: every
    counter counts pieces or triangles, and only pieces of moved owners' triangles can change status; the bound is a cap, not a prediction).
    Record sets, matrix, policy, status, validator, coverage and the owner membership stay bit-equal (they are not freed by this law)."""
    name = "L-DERIVED-OWN"
    free_products = frozenset({"ownership.json"})
    allowed_params = frozenset()
    selector_kind = "report"

    def cross(self, ctx, owner, params):
        return []

    def check(self, ctx, owner, product, rec0, rec1, params):
        v = []
        if product != "ownership.json":
            return [Violation("LAW_CLASS", product, owner, "-", "L-DERIVED-OWN frees only ownership.json")]
        if owner[:2] == ("R", "stacked"):
            changed = _diff_fields(rec0, rec1)
            bad = [f for f in changed if freed_match(product, owner, f) is None]
            marks = []
            for f in changed:
                ff = freed_match(product, owner, f)
                if ff is not None:
                    ctx.pending.setdefault(owner, set()).add(ff.derivation)
                    marks.append(ff.derivation)                               # L1: marked "ran" only AFTER the check below has been performed
            if bad:
                v.append(Violation("LAW_FIELD", product, owner, ",".join(bad), "L-DERIVED-OWN frees only min_separation_mm_approx and pieces of a stacked record"))
            mvs = [ctx.moved_by_str(x) for x in (owner[2], owner[3])]
            moved = [m for m in mvs if m is not None and m["m"] > 0]
            if any(m is not None and m["topology"] for m in mvs) or not moved:
                v.append(Violation("LAW_DERIVED", product, owner, "stacked", "a stacked record changed but neither owner has a moved vertex with unchanged topology"))
                ctx.ran.update((owner, d) for d in marks)                    # decided (refused)
                return v
            if "pieces" in changed:                                          # L4: the piece count is bounded like the statistics (the budget is a cap, not a prediction)
                budget = ctx.piece_budget()
                p0, p1 = rec0.values["tree"].get("pieces"), rec1.values["tree"].get("pieces")
                if budget is None or type(p0) is not int or type(p1) is not int or abs(p1 - p0) > budget:
                    v.append(Violation("LAW_DERIVED", product, owner, "pieces", f"pieces changed {p0} -> {p1}, more than the piece budget {budget} of the moved owners allows"))
                ctx.ran.add((owner, "D_OWN_PIECES"))
            if "min_separation_mm_approx" in changed:
                t0, t1 = rec0.values["tree"], rec1.values["tree"]
                d = abs(int(t1["min_separation_mm_approx"]) - int(t0["min_separation_mm_approx"]))
                bound = int(np.ceil(max(m["dmax_mm"] for m in moved))) + 2
                if d > bound:
                    v.append(Violation("LAW_DERIVED", product, owner, "min_separation_mm_approx",
                                       f"separation changed by {d} mm, more than the largest vertex move {bound - 2} mm (+2) of the owners allows"))
                ctx.ran.add((owner, "D_OWN_SEPARATION"))
            return v
        if owner[:2] == ("R", "stats"):
            if owner[2] == "triangles":
                return [Violation("LAW_DERIVED", product, owner, "stats", "the triangle count is topology and may never change")]
            ctx.pending.setdefault(owner, set()).add("D_OWN_STAT")
            budget = ctx.piece_budget()
            if budget is None:
                ctx.ran.add((owner, "D_OWN_STAT"))                            # decided (refused)
                return [Violation("LAW_DERIVED", product, owner, "stats", "a statistic changed but no owner moved (or a moved owner changed topology)")]
            t0, t1 = rec0.values["tree"], rec1.values["tree"]
            if type(t0) is not int or type(t1) is not int:
                ctx.ran.add((owner, "D_OWN_STAT"))
                return [Violation("LAW_DERIVED", product, owner, "stats", "a statistic must be an integer in both builds")]
            if abs(t1 - t0) > budget:
                v.append(Violation("LAW_DERIVED", product, owner, "stats", f"{owner[2]} changed by {abs(t1 - t0)}, more than the piece budget {budget} of the moved owners"))
            ctx.ran.add((owner, "D_OWN_STAT"))                                # L1: marked after the bound was checked
            return v
        return [Violation("LAW_FIELD", product, owner, "-", "L-DERIVED-OWN covers stacked and stats records only")]


LAWS = {"L-ZONLY": LZonly(), "L-OWNGEOM-Z": LOwnGeomZ(), "L-DERIVED-OWN": LOwnDerived()}
