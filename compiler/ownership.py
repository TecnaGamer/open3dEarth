"""Physical-surface ownership validation (FIXTURE-SCALE reference implementation).

Rule: each physical surface patch has exactly one owner feature. Two claims from different owners whose XY
interiors overlap significantly (see significant()) AND whose heights coincide (|dz| <= COINCIDE_TOL = 50 mm) or cross
within an overlap piece are a DOUBLE_OWNERSHIP error; steep/vertical surfaces use a facing-aware coplanar predicate.
Overlaps with a consistent vertical separation are STACKED and are kept as distinct surfaces; opposite order in
different pieces of one owner pair is INCONSISTENT_STACK_ORDER. Unsupported geometry is INVALID_CLAIM. A declared crossing (over, under, min clearance) must be stacked in the declared order with at least the
declared separation, otherwise COLLAPSED_STACKED_CROSSING / CLEARANCE_VIOLATION.

Decisions use float64 local-frame coordinates with explicit tolerances, not exact predicates (DN-C/DN-D open).
Python loops over bbox-filtered triangle pairs: adequate for synthetic fixtures only; replace with GEOS/Shapely or
native code behind validate() for real data.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

VALIDATOR_VERSION = "ownership@2"
COINCIDE_TOL = 0.05     # m: surfaces closer than this are the same physical surface (PROVISIONAL; the policy value)
AREA_TOL = 1e-3         # m^2: an overlap is significant if its total area exceeds this ...
REL_AREA_TOL = 0.01     # ... OR is at least this fraction of the smaller claim's area (catches tiny claims)
AREA_FLOOR = 1e-9       # m^2: clipped pieces below this are numerical boundary contact
CONTACT_WIDTH = 0.005   # m: an overlap piece thinner than this (2*area/perimeter) is boundary contact, not overlap
DEGENERATE_AREA = 1e-6  # m^2: a claim triangle with 3D area <= this carries no surface -> INVALID_CLAIM
STEEP_NZ = 0.05         # |n_z| below this (steeper than ~87 deg) -> facing-aware 3D coplanar predicate
PARALLEL_COS = 0.9994   # cos(2 deg): steep triangles are "parallel, same facing" above this normal dot product
XY_EPS = 1e-4           # m: bbox prefilter shrink
GRID_M = 5.0            # m: candidate grid for steep triangles

# Supported geometry domain (M1, fail closed outside it): claims are non-empty (m,3,3) float64 finite triangle sets
# with every triangle's 3D area > DEGENERATE_AREA. Flat-ish triangles (|n_z| >= STEEP_NZ) are compared through their
# XY projection (height separation per connected overlap piece); steep/vertical triangles through a facing-aware 3D
# coplanar-overlap predicate (same-facing coincident = DOUBLE_OWNERSHIP; back-to-back = two sides, allowed).
# Non-coplanar interpenetration of steep surfaces is NOT checked (not an ownership question; residual).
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


def is_contact(area, perimeter) -> bool:
    """True boundary contact: no area, or a strip thinner than CONTACT_WIDTH (mean width ~ 2*area/perimeter)."""
    return area <= AREA_FLOOR or perimeter <= 0 or 2.0 * area / perimeter < CONTACT_WIDTH


def _perimeter(poly):
    if len(poly) < 2:
        return 0.0
    d = np.roll(poly, -1, axis=0) - poly
    return math.fsum(np.sqrt((d * d).sum(axis=1)).tolist())


def _plane_z(t, pts):
    (x0, y0, z0), (x1, y1, z1), (x2, y2, z2) = t
    det = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
    a = ((z1 - z0) * (y2 - y0) - (z2 - z0) * (y1 - y0)) / det
    b = ((x1 - x0) * (z2 - z0) - (x2 - x0) * (z1 - z0)) / det
    return z0 + a * (pts[:, 0] - x0) + b * (pts[:, 1] - y0)


def claim_problems(c) -> list:
    """Shape / numeric / degeneracy validation of one claim (shared by every validator). [] if supported."""
    t = c.tris
    if not isinstance(t, np.ndarray) or t.dtype != np.float64 or t.ndim != 3 or t.shape[1:] != (3, 3):
        return [f"claim must be a (m,3,3) float64 array, got {getattr(t, 'shape', None)} {getattr(t, 'dtype', None)}"]
    if len(t) == 0:
        return ["empty claim (no triangles)"]
    if not np.all(np.isfinite(t)):
        return ["non-finite coordinate"]
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    a = np.sqrt((n * n).sum(axis=1)) / 2.0
    bad = int((a <= DEGENERATE_AREA).sum())
    if bad:
        return [f"{bad} degenerate triangle(s) with area <= {DEGENERATE_AREA} m^2"]
    return []


def normals(t):
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    nn = np.sqrt((n * n).sum(axis=1))
    return n / nn[:, None], nn / 2.0


def split_steep(t):
    """(flat triangles, steep triangles) by |n_z| of the unit normal."""
    n, _ = normals(t)
    steep = np.abs(n[:, 2]) < STEEP_NZ
    return t[~steep], t[steep]


def xy_area(t) -> float:
    if not len(t):
        return 0.0
    a = (t[:, 1, 0] - t[:, 0, 0]) * (t[:, 2, 1] - t[:, 0, 1]) - (t[:, 1, 1] - t[:, 0, 1]) * (t[:, 2, 0] - t[:, 0, 0])
    return math.fsum(np.abs(a).tolist()) / 2.0


def significant(area, area_a, area_b) -> bool:
    return area > AREA_TOL or (area > AREA_FLOOR and area >= REL_AREA_TOL * min(area_a, area_b))


def classify_piece(lo, hi, min_abs):
    """'conflict' (coincident or crossing), 'up' (a above b) or 'down'."""
    if min_abs <= COINCIDE_TOL or (lo < -COINCIDE_TOL and hi > COINCIDE_TOL):
        return "conflict"
    return "up" if lo > 0 else "down"


def _pair(ta, tb, area_a, area_b):
    """XY interior overlap of two flat triangle sets, classified per clipped piece. None if not significant."""
    A, B = ta, tb
    if not len(A) or not len(B):
        return None
    amin, amax = A[:, :, :2].min(axis=1), A[:, :, :2].max(axis=1)
    bmin, bmax = B[:, :, :2].min(axis=1), B[:, :, :2].max(axis=1)
    if np.any(amax.max(0) < bmin.min(0)) or np.any(bmax.max(0) < amin.min(0)):
        return None
    ov = np.all((amin[:, None, :] < bmax[None, :, :] - XY_EPS) & (bmin[None, :, :] < amax[:, None, :] - XY_EPS),
                axis=2)
    pieces = []
    for i, j in zip(*np.nonzero(ov)):
        pa, _ = _ccw(A[i])
        pb, _ = _ccw(B[j])
        poly = _clip(pa[:, :2], pb[:, :2])
        ar = _area(poly)
        if is_contact(ar, _perimeter(poly)):
            continue
        dz = _plane_z(pa, poly) - _plane_z(pb, poly)
        pieces.append((ar, float(dz.min()), float(dz.max()), float(np.abs(dz).min())))
    return aggregate(pieces, area_a, area_b)


def aggregate(pieces, area_a, area_b):
    """pieces: [(area, min_dz, max_dz, min_abs_dz)] for ONE owner pair. Order is classified per piece, so two
    disjoint overlaps in opposite order are not averaged into one stack (INCONSISTENT_STACK_ORDER)."""
    total = math.fsum(p[0] for p in pieces)
    if not pieces or not significant(total, area_a, area_b):
        return None
    agg = {"area": total, "conflict_area": 0.0, "up_area": 0.0, "down_area": 0.0, "min_abs_dz": math.inf,
           "up_sep": math.inf, "down_sep": math.inf, "area_a": area_a, "area_b": area_b}
    for ar, lo, hi, mabs in pieces:
        agg["min_abs_dz"] = min(agg["min_abs_dz"], mabs)
        k = classify_piece(lo, hi, mabs)
        if k == "conflict":
            agg["conflict_area"] += ar
        elif k == "up":
            agg["up_area"] += ar
            agg["up_sep"] = min(agg["up_sep"], lo)
        else:
            agg["down_area"] += ar
            agg["down_sep"] = min(agg["down_sep"], -hi)
    return agg


# ---- steep / vertical geometry: facing-aware coplanar overlap -------------------------------------------------------
def _candidate_pairs(t, owner):
    """Pairs (i<j) of steep triangles from different owners whose XY bboxes (expanded by COINCIDE_TOL) share a grid
    cell. Vectorised grid hash; each pair once."""
    if len(t) < 2:
        return np.zeros((0, 2), np.int64)
    lo = np.floor((t[:, :, :2].min(axis=1) - COINCIDE_TOL) / GRID_M).astype(np.int64)
    hi = np.floor((t[:, :, :2].max(axis=1) + COINCIDE_TOL) / GRID_M).astype(np.int64)
    cells, idx = [], []
    for i in range(len(t)):
        xs = np.arange(lo[i, 0], hi[i, 0] + 1)
        ys = np.arange(lo[i, 1], hi[i, 1] + 1)
        gx, gy = np.meshgrid(xs, ys)
        cells.append(gx.ravel() * 1_000_003 + gy.ravel())
        idx.append(np.full(gx.size, i))
    cells, idx = np.concatenate(cells), np.concatenate(idx)
    o = np.lexsort((idx, cells))
    cells, idx = cells[o], idx[o]
    bounds = np.flatnonzero(np.diff(cells)) + 1
    out = []
    for g in np.split(idx, bounds):
        if len(g) < 2 or len(set(owner[g].tolist())) < 2:
            continue
        a, b = np.triu_indices(len(g), 1)
        out.append(np.stack([g[a], g[b]], axis=1))
    if not out:
        return np.zeros((0, 2), np.int64)
    pairs = np.unique(np.concatenate(out), axis=0)
    return pairs[owner[pairs[:, 0]] != owner[pairs[:, 1]]]


def _plane_basis(n):
    ref = np.array([0.0, 0.0, 1.0]) if abs(n[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    u = np.cross(ref, n)
    u /= np.linalg.norm(u)
    return u, np.cross(n, u)


def steep_conflicts(claims_steep: list) -> dict:
    """claims_steep: [(owner, steep triangles (k,3,3))]. Returns {(owner_a, owner_b): coincident same-facing area}."""
    owners = [o for o, t in claims_steep if len(t)]
    if len(owners) < 2:
        return {}
    t = np.concatenate([t for o, t in claims_steep if len(t)])
    owner = np.concatenate([np.full(len(tt), k) for k, (o, tt) in enumerate((x for x in claims_steep if len(x[1])))])
    n, _ = normals(t)
    pairs = _candidate_pairs(t, owner)
    if not len(pairs):
        return {}
    i, j = pairs[:, 0], pairs[:, 1]
    keep = (n[i] * n[j]).sum(axis=1) >= PARALLEL_COS                       # parallel AND same facing
    d_ji = np.abs(((t[j] - t[i][:, :1, :]) * n[i][:, None, :]).sum(axis=2)).max(axis=1)
    d_ij = np.abs(((t[i] - t[j][:, :1, :]) * n[j][:, None, :]).sum(axis=2)).max(axis=1)
    keep &= (d_ji <= COINCIDE_TOL) & (d_ij <= COINCIDE_TOL)
    out = {}
    for a, b in pairs[keep]:
        u, v = _plane_basis(n[a])
        pa = np.stack([t[a] @ u, t[a] @ v], axis=1)
        pb = np.stack([t[b] @ u, t[b] @ v], axis=1)
        ca, _ = _ccw(np.concatenate([pa, np.zeros((3, 1))], axis=1))
        cb, _ = _ccw(np.concatenate([pb, np.zeros((3, 1))], axis=1))
        poly = _clip(ca[:, :2], cb[:, :2])
        ar = _area(poly)
        if not is_contact(ar, _perimeter(poly)):
            key = tuple(sorted((owners[owner[a]], owners[owner[b]])))
            out[key] = out.get(key, 0.0) + ar
    return out


def _mm(v):
    return int(round(v * 1000.0))


def gate_claims(claims: list):
    """Shared pre-pairing gate: returns (valid claims, errors). Duplicate owners and unsupported geometry are errors;
    invalid claims are excluded from pairing (the report is ERROR anyway)."""
    owners = [c.owner for c in claims]
    errors, valid = [], []
    if len(set(owners)) != len(owners):
        errors.append({"code": "DUPLICATE_CLAIM_RECORD", "owners": sorted({o for o in owners if owners.count(o) > 1})})
    for c in claims:
        pr = claim_problems(c)
        if pr:
            errors.append({"code": "INVALID_CLAIM", "owner": c.owner, "class": c.feature_class, "problems": pr})
        else:
            valid.append(c)
    return valid, errors


def steep_errors(valid: list) -> list:
    st = [(c.owner, split_steep(c.tris)[1]) for c in valid]
    area = {o: float(normals(t)[1].sum()) if len(t) else 0.0 for o, t in st}
    cls = {c.owner: c.feature_class for c in valid}
    errors = []
    for (oa, ob), ar in sorted(steep_conflicts(st).items()):
        if significant(ar, area[oa], area[ob]):
            errors.append({"code": "DOUBLE_OWNERSHIP", "owners": [oa, ob], "classes": [cls[oa], cls[ob]],
                           "geometry": "steep", "overlap_area_mm2": _mm(ar * 1000.0), "min_abs_dz_mm": 0})
    return errors


def _sig(agg, key):
    """A verdict category counts only if ITS total area is significant (noise slivers along shared boundaries are
    neither conflicts nor order evidence; same tolerance rule as pairs)."""
    return significant(agg[key], agg["area_a"], agg["area_b"])


def pair_verdict(ca, cb, agg, errors, stacked, pairs):
    """Shared classification of one significant owner pair (agg from aggregate())."""
    conflict, up, down = _sig(agg, "conflict_area"), _sig(agg, "up_area"), _sig(agg, "down_area")
    if not (conflict or up or down):
        return
    pairs[(ca.owner, cb.owner)] = agg
    if conflict:
        errors.append({"code": "DOUBLE_OWNERSHIP", "owners": [ca.owner, cb.owner],
                       "classes": [ca.feature_class, cb.feature_class],
                       "overlap_area_mm2": _mm(agg["conflict_area"] * 1000.0), "min_abs_dz_mm": _mm(agg["min_abs_dz"])})
    elif up and down:
        errors.append({"code": "INCONSISTENT_STACK_ORDER", "owners": [ca.owner, cb.owner],
                       "classes": [ca.feature_class, cb.feature_class],
                       "up_area_mm2": _mm(agg["up_area"] * 1000.0), "down_area_mm2": _mm(agg["down_area"] * 1000.0)})
    else:
        upper, lower = (ca, cb) if up else (cb, ca)
        sep = agg["up_sep"] if up else agg["down_sep"]
        rec = {"upper": upper.owner, "lower": lower.owner, "classes": [upper.feature_class, lower.feature_class],
               "overlap_area_mm2": _mm(agg["area"] * 1000.0), "min_separation_mm": _mm(sep)}
        if "samples" in agg:
            rec["samples"] = agg["samples"]
        stacked.append(rec)


def crossing_errors(crossings, pairs, errors, stacked):
    declared = set()
    for x in sorted(crossings, key=lambda x: x.relation_id):
        key = tuple(sorted((x.over, x.under)))
        declared.add(key)
        agg = pairs.get(key)
        if agg is None:
            errors.append({"code": "CROSSING_WITHOUT_OVERLAP", "relation": x.relation_id})
            continue
        over_is_a = key[0] == x.over
        wrong = _sig(agg, "down_area" if over_is_a else "up_area")
        right_sep = agg["up_sep"] if over_is_a else agg["down_sep"]
        conflict = _sig(agg, "conflict_area")
        if conflict:
            report = 0.0
        elif wrong:
            report = -(agg["down_sep"] if over_is_a else agg["up_sep"])     # under is above over somewhere
        else:
            report = right_sep
        if conflict or wrong or right_sep <= COINCIDE_TOL:
            errors.append({"code": "COLLAPSED_STACKED_CROSSING", "relation": x.relation_id, "over": x.over,
                           "under": x.under, "min_separation_mm": _mm(report)})
        elif right_sep * 1000.0 < x.min_clearance_mm:
            errors.append({"code": "CLEARANCE_VIOLATION", "relation": x.relation_id, "over": x.over,
                           "under": x.under, "min_separation_mm": _mm(right_sep), "required_mm": x.min_clearance_mm})
    for s in stacked:
        s["declared_crossing"] = tuple(sorted((s["upper"], s["lower"]))) in declared


def tolerances() -> dict:
    return {"coincide_mm": _mm(COINCIDE_TOL), "area_mm2": _mm(AREA_TOL * 1000.0),
            "rel_area_permille": _mm(REL_AREA_TOL), "degenerate_area_mm2": _mm(DEGENERATE_AREA * 1000.0),
            "steep_nz_permille": _mm(STEEP_NZ), "parallel_cos_ppm": int(round(PARALLEL_COS * 1e6)),
            "contact_width_mm": _mm(CONTACT_WIDTH)}


def validate(claims: list, crossings: list) -> dict:
    """Return a canonical (ints/strings only) ownership report. status 'OK' or 'ERROR'."""
    claims = sorted(claims, key=lambda c: c.owner)
    valid, errors = gate_claims(claims)
    stacked, pairs = [], {}
    errors += steep_errors(valid)
    flat = {c.owner: split_steep(c.tris)[0] for c in valid}
    area = {o: xy_area(t) for o, t in flat.items()}
    for ia in range(len(valid)):
        for ib in range(ia + 1, len(valid)):
            ca, cb = valid[ia], valid[ib]
            if ca.owner == cb.owner:
                continue
            agg = _pair(flat[ca.owner], flat[cb.owner], area[ca.owner], area[cb.owner])
            if agg is not None:
                pair_verdict(ca, cb, agg, errors, stacked, pairs)
    crossing_errors(crossings, pairs, errors, stacked)
    return {"schema": "o3e.ownership_report", "schema_version": 1, "validator": VALIDATOR_VERSION,
            "tolerances": tolerances(), "owners": sorted({c.owner for c in claims}), "stacked": stacked,
            "errors": errors, "status": "ERROR" if errors else "OK"}
