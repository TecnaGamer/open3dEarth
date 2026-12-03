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

from ..ownership import (AREA_FLOOR, AREA_TOL, COINCIDE_TOL, Claim, Crossing, aggregate,  # noqa: F401
                         crossing_errors, gate_claims, is_contact, pair_verdict, split_steep, steep_errors,
                         tolerances, xy_area)

VALIDATOR_VERSION = "ownership-scaled@2"
EDGE_SHRINK = 0.02       # m: samples are taken this far inside the overlap to avoid boundary ambiguity


def _mm(v):
    return int(round(v * 1000.0))


def _flat_tris(tris):
    return split_steep(tris)[0]          # steep/vertical triangles go to the shared coplanar predicate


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
    if core.is_empty:                     # overlap narrower than the shrink: interior representative point(s)
        return shapely.get_coordinates(shapely.point_on_surface(shapely.get_parts(inter)))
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


def _pieces(inter, fa, fb):
    """Classify each connected part of one footprint intersection separately (order per connected overlap)."""
    out, nsamp = [], 0
    for part in shapely.get_parts(inter):
        ar = float(part.area)
        if is_contact(ar, float(part.length)):
            continue
        pts = _samples(part)
        if not len(pts):
            continue
        amin, amax = z_at(fa, pts)
        bmin, bmax = z_at(fb, pts)
        ok = np.isfinite(amin) & np.isfinite(bmin)
        if not ok.any():
            continue
        d = np.stack([amin - bmin, amin - bmax, amax - bmin, amax - bmax], axis=1)[ok]
        out.append((ar, float(d.min()), float(d.max()), float(np.abs(d).min())))
        nsamp += int(ok.sum())
    return out, nsamp


def validate(claims: list, crossings: list) -> dict:
    claims = sorted(claims, key=lambda c: c.owner)
    valid, errors = gate_claims(claims)
    errors += steep_errors(valid)
    stacked, pairs = [], {}
    fps, flat, areas = [], [], []
    for c in valid:
        fp, t = footprint(c.tris)
        fps.append(fp)
        flat.append(t)
        areas.append(xy_area(t))
    fps = np.array(fps, dtype=object)
    nonempty = np.array([not g.is_empty for g in fps], dtype=bool)
    idx = np.nonzero(nonempty)[0]
    if len(idx):
        tree = shapely.STRtree(fps[idx])
        a, b = tree.query(fps[idx], predicate="intersects")
        m = a < b
        ia, ib = idx[a[m]], idx[b[m]]
        inter = shapely.intersection(fps[ia], fps[ib]) if len(ia) else np.zeros(0, dtype=object)
        ar = shapely.area(inter) if len(ia) else np.zeros(0)
        for k in np.nonzero(ar > AREA_FLOOR)[0]:
            i, j = int(ia[k]), int(ib[k])
            ca, cb = valid[i], valid[j]
            if ca.owner == cb.owner:
                continue
            pieces, nsamp = _pieces(inter[k], flat[i], flat[j])
            agg = aggregate(pieces, areas[i], areas[j])
            if agg is None:
                continue
            agg["samples"] = nsamp
            pair_verdict(ca, cb, agg, errors, stacked, pairs)
    crossing_errors(crossings, pairs, errors, stacked)
    return {"schema": "o3e.ownership_report", "schema_version": 1, "validator": VALIDATOR_VERSION,
            "method": "footprint STRtree + sampled heights per connected overlap part (see module doc); "
                      "steep/vertical: shared facing-aware coplanar predicate",
            "tolerances": tolerances(), "owners": sorted({c.owner for c in claims}), "stacked": stacked,
            "errors": errors, "status": "ERROR" if errors else "OK"}
