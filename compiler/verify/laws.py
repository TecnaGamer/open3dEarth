"""VERIFY-2 V2: the CLOSED law registry (DESIGN.md 3.2). A law is a pure predicate over (decoded record in B0, decoded record in B1, params) plus the
exact set of FIELDS it frees; every field it does not free is compared bit-equal by the engine. v1 laws: L-ZONLY (ground z only inside a region, with the
seam postcondition and declared height-derived attributes) and L-OWNGEOM-Z (one owner's non-base z plus declared attribute names). There is no
free-form law: a new law needs a producer, a registry test and a mutation test.

Units: every integer parameter is exact (mm / um). Positions are compared in the local ENU frame of the (shared) release frame; a z change perturbs
x/y at quantum level (ECEF quanta -> ENU), so horizontal equality of a MOVED vertex is "within tol_um"; an UNMOVED vertex is bit-identical."""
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
DEFAULT_TOL_UM = 500


def _check_params(params, allowed, name, ceil=None):
    if not isinstance(params, dict) or set(params) - allowed:
        raise DeltaError(f"{name}: unknown params {sorted(set(params) - allowed) if isinstance(params, dict) else params}")
    for k in ("tol_um",):
        if k in params and (type(params[k]) is not int or params[k] < 0):
            raise DeltaError(f"{name}: {k} must be a non-negative integer")
    if ceil is not None and params.get("tol_um", DEFAULT_TOL_UM) > ceil["tol_um_max"]:
        raise DeltaError(f"{name}: tol_um {params['tol_um']} exceeds the producer ceiling {ceil['tol_um_max']} um (a tolerance is a quantum-level bound, never a free parameter)")
    if "attrs" in params and (not isinstance(params["attrs"], list) or not all(isinstance(a, str) for a in params["attrs"])):
        raise DeltaError(f"{name}: attrs must be a list of attribute names")
    if "classes" in params and (not isinstance(params["classes"], list) or not all(isinstance(a, str) for a in params["classes"])):
        raise DeltaError(f"{name}: classes must be a list")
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


_OBS_FREE_RE = re.compile(r"^obs\.\d+\.(positions_q|assertions)$")
_OBS_ATTR_RE = re.compile(r"^obs\.\d+\.attr:(.*)$", re.S)


def _freed_fields(product, rec0, rec1, attrs):
    """fields the z-laws free in this product (their digests may differ)"""
    allf = set(rec0.fields) | set(rec1.fields)
    if product == "features.arrow":
        fr = {"positions_q", "observations", "assertions"} | {"attr:" + a for a in attrs}
    elif product == "visual.glb":
        fr = {k for k in allf if k.endswith(".POSITION") or k.endswith(".POSITION.meta")}
    elif product == "collision.o3col":
        fr = {"corners"}
    elif product == "provenance.json":
        # H1: ONLY the geometry-derived parts of an observation: its id (a content hash), the positions digest, the assertion KINDS and the declared
        # height-derived attribute values. Licence, attribution, source, terms, processing, role, external key, other attributes: bit-equal (obs.<i>.rest etc.)
        fr = {k for k in allf if k == "obs.ids" or _OBS_FREE_RE.match(k) or ((m := _OBS_ATTR_RE.match(k)) is not None and m.group(1) in attrs)}
    else:
        fr = set()
    return fr


def _diff_fields(rec0, rec1):
    return sorted(k for k in set(rec0.fields) | set(rec1.fields) if rec0.fields.get(k) != rec1.fields.get(k))


def consistency(ctx, owner, attrs=()):
    """In the LAYERED build the artefacts of one owner are derived from the same features record, so they must agree exactly (a change made in one artefact and
    not in the others is an inconsistency no per-product law sees):
      collision corners == features positions_q[triangles] (int64 quanta, bit-exact; line features have no collision)
      visual.glb POSITION == float32 of the local ENU of positions_q in glTF axes (e, u, -n), + the exporter's line lift for line features (bit-exact;
          the writer's own arithmetic; features with shading=crease* are re-welded by the exporter and are NOT checked: listed in ctx.skipped)
      observations: every observation id equals the content hash of its body in provenance.json (so an id changes only with its body), and the declared
          height-derived attribute values in the geometry observation equal the feature's attribute values.
    Not checked (remains, see FIX_NOTES1): owners that no Delta entry covers (equal to the baseline, which is assumed consistent: R2), instances anchors,
    B0 itself, the vertex-wise correspondence of painted/crease GLBs."""
    from ..real.products_real import LINE_VISUAL_OFFSET_M
    r1 = ctx.r1
    v = []
    f = r1.records.get(("features.arrow", owner))
    if f is None:
        return v
    q = f.values["positions_q"].reshape(-1, 3)
    t = f.values["triangles"].reshape(-1, 3)
    c = r1.records.get(("collision.o3col", owner))
    if c is not None:
        got = c.values["corners"].reshape(-1, 3, 3)
        exp = q[t] if len(t) else np.zeros((0, 3, 3), np.int64)
        if exp.shape != got.shape or not (exp == got).all():
            v.append(Violation("CROSS_PRODUCT", "collision.o3col", owner, "corners", "the collision corners are not positions_q[triangles] of features.arrow (the artefacts disagree)"))
    g = r1.records.get(("visual.glb", owner))
    if g is not None and len(q):
        pos = [a for k, a in g.values.items() if k.endswith(".POSITION")]
        fe = r1.feature_by_owner.get(owner) if hasattr(r1, "feature_by_owner") else None
        crease = fe is not None and any(a[0] == "shading" and str(a[1]).startswith("crease") for a in fe["attributes"])
        if crease:
            ctx.skipped.add(owner)
        else:
            e = ctx.enu("features.arrow", q)
            if not len(t):
                e = e + np.array([0.0, 0.0, LINE_VISUAL_OFFSET_M])
            exp = np.stack([e[:, 0], e[:, 2], -e[:, 1]], axis=1).astype("<f4")
            if not pos or any(p.shape != exp.shape or not (np.ascontiguousarray(p).view(np.uint32) == exp.view(np.uint32)).all() for p in pos):
                v.append(Violation("CROSS_PRODUCT", "visual.glb", owner, "POSITION", "the GLB positions are not the float32 local ENU of features.arrow positions_q (the artefacts disagree)"))
    obs = getattr(r1, "prov_obs", {}).get(owner)
    if obs is not None:
        for i, o in enumerate(obs):
            if o["observation_id"] != "obs-" + canon.hex_of(canon.digest_obj(o["body"])):
                v.append(Violation("CROSS_PRODUCT", "provenance.json", owner, f"obs.{i}", "an observation id is not the content hash of its body (the id and the body disagree)"))
        fa = {a[0]: a[1] for a in r1.feature_by_owner[owner]["attributes"]} if hasattr(r1, "feature_by_owner") else {}
        ga = {a[0]: a[1] for a in obs[0]["body"]["attributes"]}
        for name in sorted(attrs):
            if name in fa and name in ga and (type(fa[name]), fa[name]) != (type(ga[name]), ga[name]):
                v.append(Violation("CROSS_PRODUCT", "provenance.json", owner, f"attr:{name}", f"the declared derived attribute {name} differs between features.arrow and the geometry observation"))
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
        freed = _freed_fields(product, rec0, rec1, self.attrs(params))
        for f in _diff_fields(rec0, rec1):
            if f not in freed:
                v.append(Violation("LAW_FIELD", product, owner, f, f"{self.name} does not free field {f}"))
        derived_changed = [f for f in _diff_fields(rec0, rec1) if f in freed and not (f == "positions_q" or f.endswith(".POSITION") or f.endswith(".POSITION.meta") or f == "corners")]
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
        if "assertions" in freed and rec0.fields.get("assertions") != rec1.fields.get("assertions"):
            n0 = [a[0] for a in rec0.values["assertions"]]
            n1 = [a[0] for a in rec1.values["assertions"]]
            if n0 != n1:
                v.append(Violation("LAW_FIELD", product, owner, "assertions", "assertion aspect names differ (only kinds are freed)"))
        if product in ("features.arrow", "visual.glb", "collision.o3col"):
            for slot, (fname, a0) in _position_arrays(product, rec0).items():
                a1 = _position_arrays(product, rec1).get(slot)
                if a1 is None:
                    v.append(Violation("LAW_FIELD", product, owner, fname, "position array missing in the layered build"))
                    continue
                if rec0.fields.get(fname) == rec1.fields.get(fname):
                    continue
                v += self.positions(ctx, owner, product, fname, a0, a1[1], params)
        return v

    def positions(self, ctx, owner, product, fname, a0, a1, params):
        raise NotImplementedError

    def post(self, ctx, covered, params_of):
        return []

    def cross(self, ctx, owner, params):
        """cross-product consistency of ONE covered owner in the layered build (VERIFY-5 M2, advances R4/R5): the artefacts show the SAME geometry"""
        return consistency(ctx, owner, self.attrs(params))


def _rowbits(a):
    a = np.ascontiguousarray(a)
    return a.view(np.uint8).reshape(len(a), -1) if len(a) else np.zeros((0, 1), np.uint8)


def _first(mask):
    return int(np.flatnonzero(mask)[0])


def _tol_m(params):
    return params.get("tol_um", DEFAULT_TOL_UM) / 1e6


def _horizontal_ok(ctx, product, owner, fname, a0, a1, moved, tol_m):
    """moved vertices: |de|, |dn| <= tol (z free). -> (violations, enu0 of moved, enu1 of moved)"""
    e0, e1 = ctx.enu(product, a0[moved]), ctx.enu(product, a1[moved])
    d = np.abs(e1[:, :2] - e0[:, :2]).max(axis=1)
    v = []
    if (d > tol_m).any():
        i = _first(d > tol_m)
        v.append(Violation("LAW_XY", product, owner, fname, f"a moved vertex changes horizontally by {d[i] * 1000:.4f} mm (> {tol_m * 1000:.4f} mm): "
                                                        f"{np.round(e0[i], 6).tolist()} -> {np.round(e1[i], 6).tolist()}"))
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


class LZonly(Law):
    name = "L-ZONLY"
    allowed_params = frozenset({"region_mm", "classes", "tol_um", "attrs", "attr_kinds"})

    def validate_params(self, params, ceil=None, selector=None):
        super().validate_params(params, ceil, selector)
        if "region_mm" not in params or "classes" not in params:
            raise DeltaError("L-ZONLY needs region_mm and classes")
        from .delta import polygon_area_m2
        import shapely
        reg = shapely.polygons(np.asarray(params["region_mm"], float))
        if ceil is not None and polygon_area_m2(params["region_mm"]) > ceil["max_area_m2"]:
            raise DeltaError(f"L-ZONLY: region of {polygon_area_m2(params['region_mm']):.0f} m2 exceeds the producer ceiling {ceil['max_area_m2']:.0f} m2")
        if selector is not None and "polygon_mm" in selector:
            sel = shapely.polygons(np.asarray(selector["polygon_mm"], float))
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
        v, e0, e1 = _horizontal_ok(ctx, product, owner, fname, a0, a1, moved, _tol_m(params))
        import shapely
        poly = shapely.polygons(np.asarray(params["region_mm"], float) / 1000.0)
        for tag, e in (("baseline", e0), ("layered", e1)):
            outside = ~shapely.intersects_xy(poly, e[:, 0], e[:, 1])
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
    move: the ceiling of tol_um is TOL_UM_MAX), the BASE vertices bit-identical in x, y and z, z of the other vertices free. The base set is a DECLARED
    producer parameter (`base`: owner string -> sorted vertex indices of the baseline feature), never inferred from heights (a sloped footprint defeats a
    z band); the verifier only checks that the declared set contains the lowest vertex of the baseline."""
    name = "L-OWNGEOM-Z"
    allowed_params = frozenset({"classes", "tol_um", "attrs", "attr_kinds", "base"})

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
        hv, _, _ = _horizontal_ok(ctx, product, owner, fname, a0, a1, moved & ~base, _tol_m(params))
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
            bad = [f for f in changed if f not in ("min_separation_mm_approx", "pieces")]
            if bad:
                v.append(Violation("LAW_FIELD", product, owner, ",".join(bad), "L-DERIVED-OWN frees only min_separation_mm_approx and pieces of a stacked record"))
            mvs = [ctx.moved_by_str(x) for x in (owner[2], owner[3])]
            moved = [m for m in mvs if m is not None and m["m"] > 0]
            if any(m is not None and m["topology"] for m in mvs) or not moved:
                v.append(Violation("LAW_DERIVED", product, owner, "stacked", "a stacked record changed but neither owner has a moved vertex with unchanged topology"))
                return v
            if "pieces" in changed:                                          # L4: the piece count is bounded like the statistics (the budget is a cap, not a prediction)
                budget = ctx.piece_budget()
                p0, p1 = rec0.values["tree"].get("pieces"), rec1.values["tree"].get("pieces")
                if budget is None or type(p0) is not int or type(p1) is not int or abs(p1 - p0) > budget:
                    v.append(Violation("LAW_DERIVED", product, owner, "pieces", f"pieces changed {p0} -> {p1}, more than the piece budget {budget} of the moved owners allows"))
            if "min_separation_mm_approx" in changed:
                t0, t1 = rec0.values["tree"], rec1.values["tree"]
                d = abs(int(t1["min_separation_mm_approx"]) - int(t0["min_separation_mm_approx"]))
                bound = int(np.ceil(max(m["dmax_mm"] for m in moved))) + 2
                if d > bound:
                    v.append(Violation("LAW_DERIVED", product, owner, "min_separation_mm_approx",
                                       f"separation changed by {d} mm, more than the largest vertex move {bound - 2} mm (+2) of the owners allows"))
            return v
        if owner[:2] == ("R", "stats"):
            if owner[2] == "triangles":
                return [Violation("LAW_DERIVED", product, owner, "stats", "the triangle count is topology and may never change")]
            budget = ctx.piece_budget()
            if budget is None:
                return [Violation("LAW_DERIVED", product, owner, "stats", "a statistic changed but no owner moved (or a moved owner changed topology)")]
            t0, t1 = rec0.values["tree"], rec1.values["tree"]
            if type(t0) is not int or type(t1) is not int:
                return [Violation("LAW_DERIVED", product, owner, "stats", "a statistic must be an integer in both builds")]
            if abs(t1 - t0) > budget:
                v.append(Violation("LAW_DERIVED", product, owner, "stats", f"{owner[2]} changed by {abs(t1 - t0)}, more than the piece budget {budget} of the moved owners"))
            return v
        return [Violation("LAW_FIELD", product, owner, "-", "L-DERIVED-OWN covers stacked and stats records only")]


LAWS = {"L-ZONLY": LZonly(), "L-OWNGEOM-Z": LOwnGeomZ(), "L-DERIVED-OWN": LOwnDerived()}
