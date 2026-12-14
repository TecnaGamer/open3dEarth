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
    if "region_mm" in params:
        from .delta import _poly
        _poly(params["region_mm"], name + " region_mm")


class Ctx:
    """what a law may use: the two decoded releases, the shared frame, and ENU conversion of raw position arrays"""

    def __init__(self, r0, r1):
        from ..coordinates import LocalFrame
        self.r0, self.r1 = r0, r1
        self.frame = LocalFrame.from_record(r0.frame_record)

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
    allowed_params = frozenset({"region_mm", "classes", "tol_um", "attrs"})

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
    allowed_params = frozenset({"classes", "tol_um", "attrs", "base_band_mm"})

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


LAWS = {"L-ZONLY": LZonly(), "L-OWNGEOM-Z": LOwnGeomZ()}
