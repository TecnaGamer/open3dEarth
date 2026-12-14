"""VERIFY-2 V2: the CLOSED law registry (DESIGN.md 3.2). A law is a pure predicate over (decoded record in B0, decoded record in B1, params) plus the
exact set of FIELDS it frees; every field it does not free is compared bit-equal by the engine. v1 laws: L-ZONLY (ground z only inside a region, with the
seam postcondition and declared height-derived attributes) and L-OWNGEOM-Z (one owner's non-base z plus declared attribute names). There is no
free-form law: a new law needs a producer, a registry test and a mutation test.

Units: every integer parameter is exact (mm / um). Positions are compared in the local ENU frame of the (shared) release frame; a z change perturbs
x/y at quantum level (ECEF quanta -> ENU), so horizontal equality of a MOVED vertex is "within tol_um"; an UNMOVED vertex is bit-identical."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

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


def _check_params(params, allowed, name):
    if not isinstance(params, dict) or set(params) - allowed:
        raise DeltaError(f"{name}: unknown params {sorted(set(params) - allowed) if isinstance(params, dict) else params}")
    for k in ("tol_um", "base_band_mm"):
        if k in params and (type(params[k]) is not int or params[k] < 0):
            raise DeltaError(f"{name}: {k} must be a non-negative integer")
    if "attrs" in params and (not isinstance(params["attrs"], list) or not all(isinstance(a, str) for a in params["attrs"])):
        raise DeltaError(f"{name}: attrs must be a list of attribute names")
    if "classes" in params and (not isinstance(params["classes"], list) or not all(isinstance(a, str) for a in params["classes"])):
        raise DeltaError(f"{name}: classes must be a list")
    if "attr_kinds" in params:
        k = params["attr_kinds"]
        if not isinstance(k, dict) or not all(v in ("share", "max") for v in k.values()) or not set(k) <= set(params.get("attrs", [])):
            raise DeltaError(f"{name}: attr_kinds must map names listed in attrs to 'share' or 'max'")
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


def _freed_fields(product, rec0, rec1, attrs):
    """fields the z-laws free in this product (their digests may differ)"""
    if product == "features.arrow":
        fr = {"positions_q", "observations", "assertions"} | {"attr:" + a for a in attrs}
    elif product == "visual.glb":
        fr = {k for k in set(rec0.fields) | set(rec1.fields) if k.endswith(".POSITION") or k.endswith(".POSITION.meta")}
    elif product == "collision.o3col":
        fr = {"corners"}
    elif product == "provenance.json":
        fr = {"observations"}
    else:
        fr = set()
    return fr


def _diff_fields(rec0, rec1):
    return sorted(k for k in set(rec0.fields) | set(rec1.fields) if rec0.fields.get(k) != rec1.fields.get(k))


class Law:
    name = ""
    free_products = FEATURE_PRODUCTS
    allowed_params = frozenset()

    def validate_params(self, params):
        _check_params(params, self.allowed_params, self.name)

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


class LZonly(Law):
    name = "L-ZONLY"
    allowed_params = frozenset({"region_mm", "classes", "tol_um", "attrs", "attr_kinds"})

    def validate_params(self, params):
        super().validate_params(params)
        if "region_mm" not in params or "classes" not in params:
            raise DeltaError("L-ZONLY needs region_mm and classes")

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
        """seam postcondition (per artefact): vertices coincident in B0 across the covered owners stay coincident in B1"""
        out = []
        for product in ("features.arrow", "visual.glb", "collision.o3col"):
            A0, A1, own = [], [], []
            for owner, entry_i in covered:
                r0, r1 = ctx.r0.records.get((product, owner)), ctx.r1.records.get((product, owner))
                if r0 is None or r1 is None:
                    continue
                for slot, (fname, a0) in _position_arrays(product, r0).items():
                    a1 = _position_arrays(product, r1).get(slot)
                    if a1 is not None and a1[1].shape == a0.shape and len(a0):
                        A0.append(np.ascontiguousarray(a0))
                        A1.append(np.ascontiguousarray(a1[1]))
                        own += [owner] * len(a0)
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
    name = "L-OWNGEOM-Z"
    allowed_params = frozenset({"classes", "tol_um", "attrs", "base_band_mm", "attr_kinds"})

    def validate_params(self, params):
        super().validate_params(params)
        if "classes" not in params:
            raise DeltaError("L-OWNGEOM-Z needs classes")

    def check(self, ctx, owner, product, rec0, rec1, params):
        if owner[0] != "F" or owner[1] not in params["classes"]:
            return [Violation("LAW_CLASS", product, owner, "-", f"owner class is not one of the law's classes {params['classes']}")]
        return super().check(ctx, owner, product, rec0, rec1, params)

    def positions(self, ctx, owner, product, fname, a0, a1, params):
        if a0.shape != a1.shape:
            return [Violation("LAW_TOPOLOGY", product, owner, fname, f"vertex count {len(a0)} -> {len(a1)}")]
        moved = (_rowbits(a0) != _rowbits(a1)).any(axis=1)
        if not moved.any():
            return []
        e_all = ctx.enu(product, a0)
        base = e_all[:, 2] <= e_all[:, 2].min() + params.get("base_band_mm", 0) / 1000.0
        v = []
        if (moved & base).any():
            i = _first(moved & base)
            v.append(Violation("LAW_BASE", product, owner, fname, f"a base-level vertex moved (vertex {i}, z {e_all[i, 2]:.4f} m): the base is frozen"))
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
            elif "min_separation_mm_approx" in changed:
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
