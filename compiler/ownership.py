"""Physical-surface ownership validation (FIXTURE-SCALE reference implementation).

Rule: each physical surface patch has exactly one owner feature. Two claims from different owners whose XY
interiors overlap AND whose heights coincide (|dz| <= COINCIDE_TOL) or cross within the overlap are a
DOUBLE_OWNERSHIP error. Overlaps with a consistent vertical separation are STACKED and are kept as distinct
surfaces. A declared crossing (over, under, min clearance) must be stacked in the declared order with at least the
declared separation, otherwise COLLAPSED_STACKED_CROSSING / CLEARANCE_VIOLATION.

Decisions use float64 local-frame coordinates with explicit tolerances, not exact predicates (DN-C/DN-D open).
Python loops over bbox-filtered triangle pairs: adequate for synthetic fixtures only; replace with GEOS/Shapely or
native code behind validate() for real data.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

VALIDATOR_VERSION = "ownership@1"
COINCIDE_TOL = 0.05     # m: surfaces closer than this are the same physical surface (PROVISIONAL)
AREA_TOL = 1e-3         # m^2: smaller XY intersections are boundary contact, not interior overlap (PROVISIONAL)
XY_EPS = 1e-4           # m: bbox prefilter shrink


@dataclass(frozen=True)
class Claim:
    owner: str                 # feature ID
    feature_class: str
    tris: np.ndarray           # (m,3,3) float64 local ENU metres


@dataclass(frozen=True)
class Crossing:
    over: str
    under: str
    min_clearance_mm: int
    relation_id: str


class OwnershipError(ValueError):
    def __init__(self, report):
        self.report = report
        codes = sorted({e["code"] for e in report["errors"]})
        super().__init__("ownership validation failed: " + ", ".join(codes))


def _ccw(t):
    a = (t[1, 0] - t[0, 0]) * (t[2, 1] - t[0, 1]) - (t[1, 1] - t[0, 1]) * (t[2, 0] - t[0, 0])
    return (t[[0, 2, 1]] if a < 0 else t), abs(a) / 2.0


def _clip(subject, clipper):
    """Sutherland-Hodgman: subject polygon (k,2) clipped by convex CCW triangle (3,2)."""
    out = [tuple(p) for p in subject]
    for i in range(3):
        a, b = clipper[i], clipper[(i + 1) % 3]
        inp, out = out, []
        if not inp:
            break

        def side(p):
            return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
        for j in range(len(inp)):
            p, q = inp[j], inp[(j + 1) % len(inp)]
            sp, sq = side(p), side(q)
            if sp >= 0:
                out.append(p)
            if (sp >= 0) != (sq >= 0):
                t = sp / (sp - sq)
                out.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
    return np.array(out, dtype=np.float64).reshape(-1, 2)


def _area(poly):
    if len(poly) < 3:
        return 0.0
    x, y = poly[:, 0], poly[:, 1]
    terms = x * np.roll(y, -1) - y * np.roll(x, -1)          # elementwise; fsum is correctly rounded (no BLAS order)
    return abs(math.fsum(terms.tolist())) / 2.0


def _plane_z(t, pts):
    (x0, y0, z0), (x1, y1, z1), (x2, y2, z2) = t
    det = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
    a = ((z1 - z0) * (y2 - y0) - (z2 - z0) * (y1 - y0)) / det
    b = ((x1 - x0) * (z2 - z0) - (x2 - x0) * (z1 - z0)) / det
    return z0 + a * (pts[:, 0] - x0) + b * (pts[:, 1] - y0)


def _pair(ca: Claim, cb: Claim):
    """Return aggregate {area, min_dz, max_dz, conflict_area} for XY interior overlap of two claims, or None."""
    A, B = ca.tris, cb.tris
    amin, amax = A[:, :, :2].min(axis=1), A[:, :, :2].max(axis=1)
    bmin, bmax = B[:, :, :2].min(axis=1), B[:, :, :2].max(axis=1)
    if np.any(amax.max(0) < bmin.min(0)) or np.any(bmax.max(0) < amin.min(0)):
        return None
    ov = np.all((amin[:, None, :] < bmax[None, :, :] - XY_EPS) & (bmin[None, :, :] < amax[:, None, :] - XY_EPS),
                axis=2)
    agg = {"area": 0.0, "min_dz": np.inf, "max_dz": -np.inf, "conflict_area": 0.0, "min_abs_dz": np.inf}
    for i, j in zip(*np.nonzero(ov)):
        ta, aa = _ccw(A[i])
        tb, ab = _ccw(B[j])
        if aa <= 0 or ab <= 0:
            continue  # vertical triangle: no XY interior
        poly = _clip(ta[:, :2], tb[:, :2])
        ar = _area(poly)
        if ar <= AREA_TOL:
            continue
        dz = _plane_z(ta, poly) - _plane_z(tb, poly)
        lo, hi = float(dz.min()), float(dz.max())
        agg["area"] += ar
        agg["min_dz"] = min(agg["min_dz"], lo)
        agg["max_dz"] = max(agg["max_dz"], hi)
        agg["min_abs_dz"] = min(agg["min_abs_dz"], float(np.abs(dz).min()))
        if float(np.abs(dz).min()) <= COINCIDE_TOL or (lo < -COINCIDE_TOL and hi > COINCIDE_TOL):
            agg["conflict_area"] += ar
    return agg if agg["area"] > 0 else None


def _mm(v):
    return int(round(v * 1000.0))


def validate(claims: list, crossings: list) -> dict:
    """Return a canonical (ints/strings only) ownership report. status 'OK' or 'ERROR'."""
    claims = sorted(claims, key=lambda c: c.owner)
    owners = [c.owner for c in claims]
    errors, stacked = [], []
    if len(set(owners)) != len(owners):
        errors.append({"code": "DUPLICATE_CLAIM_RECORD", "owners": sorted({o for o in owners if owners.count(o) > 1})})
    pairs = {}
    for ia in range(len(claims)):
        for ib in range(ia + 1, len(claims)):
            ca, cb = claims[ia], claims[ib]
            if ca.owner == cb.owner:
                continue
            agg = _pair(ca, cb)
            if agg is None:
                continue
            pairs[(ca.owner, cb.owner)] = agg
            if agg["conflict_area"] > 0:
                errors.append({"code": "DOUBLE_OWNERSHIP", "owners": [ca.owner, cb.owner],
                               "classes": [ca.feature_class, cb.feature_class],
                               "overlap_area_mm2": _mm(agg["conflict_area"] * 1000.0),
                               "min_abs_dz_mm": _mm(agg["min_abs_dz"])})
            else:
                upper, lower = (ca, cb) if agg["min_dz"] > 0 else (cb, ca)
                sep = agg["min_dz"] if agg["min_dz"] > 0 else -agg["max_dz"]
                stacked.append({"upper": upper.owner, "lower": lower.owner,
                                "classes": [upper.feature_class, lower.feature_class],
                                "overlap_area_mm2": _mm(agg["area"] * 1000.0), "min_separation_mm": _mm(sep)})
    declared = set()
    for x in sorted(crossings, key=lambda x: x.relation_id):
        key = tuple(sorted((x.over, x.under)))
        declared.add(key)
        agg = pairs.get(key)
        if agg is None:
            errors.append({"code": "CROSSING_WITHOUT_OVERLAP", "relation": x.relation_id})
            continue
        sign = 1.0 if key[0] == x.over else -1.0
        lo = agg["min_dz"] if sign > 0 else -agg["max_dz"]      # min (over - under)
        if agg["conflict_area"] > 0 or lo <= COINCIDE_TOL:
            errors.append({"code": "COLLAPSED_STACKED_CROSSING", "relation": x.relation_id,
                           "over": x.over, "under": x.under, "min_separation_mm": _mm(lo)})
        elif lo * 1000.0 < x.min_clearance_mm:
            errors.append({"code": "CLEARANCE_VIOLATION", "relation": x.relation_id, "over": x.over,
                           "under": x.under, "min_separation_mm": _mm(lo), "required_mm": x.min_clearance_mm})
    for s in stacked:
        s["declared_crossing"] = tuple(sorted((s["upper"], s["lower"]))) in declared
    report = {"schema": "o3e.ownership_report", "schema_version": 1, "validator": VALIDATOR_VERSION,
              "tolerances": {"coincide_mm": _mm(COINCIDE_TOL), "area_mm2": _mm(AREA_TOL * 1000.0)},
              "owners": sorted(set(owners)), "stacked": stacked, "errors": errors,
              "status": "ERROR" if errors else "OK"}
    return report
