"""Scalable physical-surface ownership validation (same rule and report schema as compiler/ownership.py).

Rule (unchanged from M0): two claims from different owners whose XY interiors overlap AND whose heights coincide
(|dz| <= COINCIDE_TOL) or cross inside the overlap are DOUBLE_OWNERSHIP; consistently separated overlaps are STACKED;
declared crossings must be stacked in the declared order with the declared clearance (COLLAPSED_STACKED_CROSSING,
CLEARANCE_VIOLATION, CROSSING_WITHOUT_OVERLAP).

Method (differs from M0, which clips every triangle pair in Python): per-claim XY footprints (GEOS coverage union of the
non-vertical triangles), STRtree candidate pairs, vectorised GEOS intersection areas, then heights of both claims are
evaluated at sample points inside each significant overlap (all surfaces of a claim at that XY, so multi-surface claims
such as a deck slab top+underside are handled). LIMITATION: sampling can miss a conflict narrower than the sample
spacing (spacing = sqrt(overlap_area / n), n in [16, 400]); exact predicates remain open (DN-C/DN-D).
"""
from __future__ import annotations

import numpy as np
import shapely
import shapely.errors

from ..ownership import AREA_TOL, COINCIDE_TOL, Claim, Crossing  # noqa: F401  (same tolerances and records)

VALIDATOR_VERSION = "ownership-scaled@1"
EDGE_SHRINK = 0.02       # m: samples are taken this far inside the overlap to avoid boundary ambiguity


def _mm(v):
    return int(round(v * 1000.0))


def _flat_tris(tris):
    a, b, c = tris[:, 0, :2], tris[:, 1, :2], tris[:, 2, :2]
    cross = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
    return tris[np.abs(cross) > 1e-8]


def footprint(tris):
    t = _flat_tris(tris)
    if not len(t):
        return shapely.Polygon(), t
    polys = shapely.polygons(np.concatenate([t[:, :, :2], t[:, :1, :2]], axis=1))
    polys = shapely.orient_polygons(polys)
    area_sum = float(shapely.area(polys).sum())
    try:
        fp = shapely.coverage_union_all(polys)
    except shapely.errors.GEOSException:        # not a clean coverage (T-junctions, stacked surfaces)
        fp = None
    if fp is None or not fp.is_valid or abs(fp.area - area_sum) > 1e-6 * max(1.0, area_sum):
        fp = shapely.union_all(polys)          # stacked or non-coverage triangles (e.g. slab top + underside)
    return fp, t


def z_at(tris, pts, eps=1e-9):
    """For each point: (min z, max z) over all triangles containing it in XY (NaN where none)."""
    n = len(pts)
    zmin = np.full(n, np.inf)
    zmax = np.full(n, -np.inf)
    if not len(tris) or not n:
        return np.full(n, np.nan), np.full(n, np.nan)
    lo, hi = tris[:, :, :2].min(axis=1), tris[:, :, :2].max(axis=1)
    for k0 in range(0, n, 64):
        p = pts[k0:k0 + 64]
        cand = np.nonzero(np.any((lo[None, :, 0] <= p[:, None, 0]) & (p[:, None, 0] <= hi[None, :, 0]) &
                                 (lo[None, :, 1] <= p[:, None, 1]) & (p[:, None, 1] <= hi[None, :, 1]), axis=0))[0]
        if not len(cand):
            continue
        t = tris[cand]
        x0, y0, z0 = t[:, 0, 0], t[:, 0, 1], t[:, 0, 2]
        x1, y1, z1 = t[:, 1, 0], t[:, 1, 1], t[:, 1, 2]
        x2, y2, z2 = t[:, 2, 0], t[:, 2, 1], t[:, 2, 2]
        det = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        px, py = p[:, None, 0], p[:, None, 1]
        l1 = ((px - x0) * (y2 - y0) - (x2 - x0) * (py - y0)) / det
        l2 = ((x1 - x0) * (py - y0) - (px - x0) * (y1 - y0)) / det
        l0 = 1.0 - l1 - l2
        inside = (l0 >= -eps) & (l1 >= -eps) & (l2 >= -eps)
        z = z0 * l0 + z1 * l1 + z2 * l2
        zmin[k0:k0 + 64] = np.where(inside, z, np.inf).min(axis=1)
        zmax[k0:k0 + 64] = np.where(inside, z, -np.inf).max(axis=1)
    zmin[~np.isfinite(zmin)] = np.nan
    zmax[~np.isfinite(zmax)] = np.nan
    return zmin, zmax


def _samples(inter):
    core = shapely.buffer(inter, -EDGE_SHRINK)
    if core.is_empty:
        return np.zeros((0, 2))
    area = core.area
    n = int(min(400, max(16, area / 4.0)))
    step = max(np.sqrt(area / n), 0.05)
    x0, y0, x1, y1 = core.bounds
    xs = np.arange(x0 + step / 2, x1, step)
    ys = np.arange(y0 + step / 2, y1, step)
    X, Y = np.meshgrid(xs, ys)
    X, Y = X.ravel(), Y.ravel()
    m = shapely.contains_xy(core, X, Y)
    pts = np.column_stack([X[m], Y[m]])
    reps = shapely.get_coordinates(shapely.point_on_surface(shapely.get_parts(core)))
    return np.vstack([pts, reps]) if len(pts) else reps


def validate(claims: list, crossings: list) -> dict:
    claims = sorted(claims, key=lambda c: c.owner)
    owners = [c.owner for c in claims]
    errors, stacked = [], []
    if len(set(owners)) != len(owners):
        dup = sorted({o for o in owners if owners.count(o) > 1})
        errors.append({"code": "DUPLICATE_CLAIM_RECORD", "owners": dup})
    fps, flat = [], []
    for c in claims:
        fp, t = footprint(np.asarray(c.tris, dtype=np.float64))
        fps.append(fp)
        flat.append(t)
    fps = np.array(fps, dtype=object)
    pairs = {}
    nonempty = np.array([not g.is_empty for g in fps])
    idx = np.nonzero(nonempty)[0]
    if len(idx):
        tree = shapely.STRtree(fps[idx])
        a, b = tree.query(fps[idx], predicate="intersects")
        m = a < b
        ia, ib = idx[a[m]], idx[b[m]]
        inter = shapely.intersection(fps[ia], fps[ib]) if len(ia) else np.zeros(0, dtype=object)
        areas = shapely.area(inter) if len(ia) else np.zeros(0)
        for k in np.nonzero(areas > AREA_TOL)[0]:
            i, j = int(ia[k]), int(ib[k])
            ca, cb = claims[i], claims[j]
            if ca.owner == cb.owner:
                continue
            pts = _samples(inter[k])
            if not len(pts):
                continue
            amin, amax = z_at(flat[i], pts)
            bmin, bmax = z_at(flat[j], pts)
            ok = np.isfinite(amin) & np.isfinite(bmin)
            if not ok.any():
                continue
            d = np.stack([amin - bmin, amin - bmax, amax - bmin, amax - bmax], axis=1)[ok]
            lo, hi = float(d.min()), float(d.max())
            min_abs = float(np.abs(d).min())
            agg = {"area": float(areas[k]), "min_dz": lo, "max_dz": hi, "min_abs_dz": min_abs,
                   "samples": int(ok.sum())}
            pairs[(ca.owner, cb.owner)] = agg
            if min_abs <= COINCIDE_TOL or (lo < -COINCIDE_TOL and hi > COINCIDE_TOL):
                errors.append({"code": "DOUBLE_OWNERSHIP", "owners": [ca.owner, cb.owner],
                               "classes": [ca.feature_class, cb.feature_class],
                               "overlap_area_mm2": _mm(agg["area"] * 1000.0), "min_abs_dz_mm": _mm(min_abs)})
            else:
                upper, lower = (ca, cb) if lo > 0 else (cb, ca)
                sep = lo if lo > 0 else -hi
                stacked.append({"upper": upper.owner, "lower": lower.owner,
                                "classes": [upper.feature_class, lower.feature_class],
                                "overlap_area_mm2": _mm(agg["area"] * 1000.0), "min_separation_mm": _mm(sep),
                                "samples": agg["samples"]})
    declared = set()
    conflict_pairs = {tuple(e["owners"]) for e in errors if e["code"] == "DOUBLE_OWNERSHIP"}
    for x in sorted(crossings, key=lambda x: x.relation_id):
        key = tuple(sorted((x.over, x.under)))
        declared.add(key)
        agg = pairs.get(key)
        if agg is None:
            errors.append({"code": "CROSSING_WITHOUT_OVERLAP", "relation": x.relation_id})
            continue
        lo = agg["min_dz"] if key[0] == x.over else -agg["max_dz"]
        if key in conflict_pairs or lo <= COINCIDE_TOL:
            errors.append({"code": "COLLAPSED_STACKED_CROSSING", "relation": x.relation_id, "over": x.over,
                           "under": x.under, "min_separation_mm": _mm(lo)})
        elif lo * 1000.0 < x.min_clearance_mm:
            errors.append({"code": "CLEARANCE_VIOLATION", "relation": x.relation_id, "over": x.over,
                           "under": x.under, "min_separation_mm": _mm(lo), "required_mm": x.min_clearance_mm})
    for s in stacked:
        s["declared_crossing"] = tuple(sorted((s["upper"], s["lower"]))) in declared
    return {"schema": "o3e.ownership_report", "schema_version": 1, "validator": VALIDATOR_VERSION,
            "method": "footprint STRtree + sampled heights (see module doc)",
            "tolerances": {"coincide_mm": _mm(COINCIDE_TOL), "area_mm2": _mm(AREA_TOL * 1000.0)},
            "owners": sorted(set(owners)), "stacked": stacked, "errors": errors,
            "status": "ERROR" if errors else "OK"}
