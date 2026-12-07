"""COVERAGE check (VAL-1; VAL-2: decision O ground-hole semantics, ground under elevated surfaces). Plan = geodetic plan
(mesh.geodetic_plan): coverage along plumb lines, so the lean of plumb walls in the tangent frame is not a hole."""
from __future__ import annotations

import numpy as np
import shapely

from .mesh import geodetic_plan
from .policy import INSTANCE_CLASSES, PRISMS
from .report import FAIL, NOT_CHECKED, PASS, finding, loc, sub

CHECK_ID = "coverage"
CHECK_VERSION = "coverage@5"
POLICY_FIELDS = ("vertical_sin", "hole_floor_m2", "probe_eps_m", "probe_spacing_m", "passage_clearance_m")
ROADLIKE = ("road", "road_verge", "tunnel_road", "bridge_structure", "deck_surface", "footway")


def feature_unions(scene, policy):
    """Plan union of each feature's up-facing non-vertical triangles (cached; shared with other checks)."""
    if "funion" not in scene._cache:
        polys, _ = scene.tri_polys()
        sel = np.flatnonzero(scene.up_mask(policy))
        order = sel[np.argsort(scene.S[sel], kind="stable")]
        b = np.searchsorted(scene.S[order], np.arange(len(scene.fids) + 1))
        out = np.empty(len(scene.fids), dtype=object)
        for i in range(len(scene.fids)):
            t = order[b[i]:b[i + 1]]
            out[i] = shapely.union_all(polys[t]) if len(t) else shapely.Polygon()
        scene._cache["funion"] = out
    return scene._cache["funion"]


def _interiors(g):
    out = []
    for p in shapely.get_parts(g):
        if isinstance(p, shapely.Polygon):
            out.extend(shapely.Polygon(r) for r in p.interiors)
    return out


def _neighbour_classes(scene, U_parts, tree, hole, limit=6):
    idx = tree.query(hole.buffer(0.05), predicate="intersects")
    return sorted({str(scene.cls[U_parts[j]]) for j in idx})[:limit]


def _hole_cover(scene, policy, h, A, atree, a_idx, gmask):
    """Decision O split of one ground hole h: no owned surface / covered at grade / covered only by an elevated surface.
    Rim ground z = level-0 surfaces at the hole outline (probes every probe_spacing_m + vertices); a covering piece is at
    grade if every piece vertex lies < passage_clearance_m above the nearest rim probe (cuts below the rim are at grade:
    the surface is the ground there; their side walls are judged by wall_closure)."""
    cov = h.intersection(A) if not A.is_empty else shapely.Polygon()
    rec = {"no_surface_m2": h.area - cov.area, "covered_m2": cov.area, "at_grade_m2": 0.0, "elevated_m2": 0.0,
           "elevated_max_height_m": None}
    if cov.area < policy.hole_floor_m2:
        rec["no_surface_m2"] = h.area
        rec["covered_m2"] = 0.0
        return rec, shapely.Polygon()
    rim = shapely.get_coordinates(shapely.segmentize(h.exterior, policy.probe_spacing_m))
    pi, ti, z = scene.surfaces_near(rim, policy.probe_eps_m, gmask)
    zg = np.full(len(rim), -np.inf)
    np.maximum.at(zg, pi, z)
    ok = np.isfinite(zg)
    if not ok.any():
        rec["at_grade_m2"] = None
        rec["rim_ground"] = "none"
        return rec, shapely.Polygon()
    rim, zg = rim[ok], zg[ok]
    polys, _ = scene.tri_polys()
    cand = a_idx[atree.query(h, predicate="intersects")]
    pieces = shapely.intersection(polys[cand], h)
    ar = shapely.area(pieces)
    k = ar > 0
    cand, pieces = cand[k], pieces[k]
    if not len(cand):
        return rec, shapely.Polygon()
    xy, idx = shapely.get_coordinates(pieces, return_index=True)
    zs = scene.z_on(cand[idx], xy[:, 0], xy[:, 1])
    d2 = (xy[:, None, 0] - rim[None, :, 0]) ** 2 + (xy[:, None, 1] - rim[None, :, 1]) ** 2 if len(rim) * len(xy) < 4e7 \
        else None
    if d2 is not None:
        zref = zg[np.argmin(d2, axis=1)]
    else:                                                    # large hole: nearest rim probe via an STRtree
        t = shapely.STRtree(shapely.points(rim))
        zref = zg[t.nearest(shapely.points(xy))]
    hgt = np.full(len(cand), -np.inf)
    np.maximum.at(hgt, idx, zs - zref)
    at = hgt < policy.passage_clearance_m
    AG = shapely.union_all(pieces[at]) if at.any() else shapely.Polygon()
    EL = cov.difference(AG) if not AG.is_empty else cov
    rec.update(at_grade_m2=cov.area - EL.area, elevated_m2=EL.area,
               elevated_max_height_m=float(hgt[~at].max()) if (~at).any() else None)
    return rec, EL


def run(scene, policy) -> list:
    subs = []
    scene = geodetic_plan(scene)
    fu = feature_unions(scene, policy)
    # M3-T3 (coverage@4): instance proxies (M3-V2) are obstacles standing on the ground, not ground surfaces
    lines = np.isin(scene.cls, ["road_centerline"] + list(INSTANCE_CLASSES))
    ground = np.flatnonzero((scene.level == 0) & ~lines)
    elevated = np.flatnonzero(scene.level >= 1)
    if not len(ground):
        return [sub("ground_holes", NOT_CHECKED, reason="no level-0 surfaces")]
    G = shapely.union_all(fu[ground])
    gtree = shapely.STRtree(fu[ground])
    E = shapely.union_all(fu[elevated]) if len(elevated) else shapely.Polygon()
    # decision O: owned surfaces of every other level (up-facing plan projection) can fill a level-0 hole
    other = np.flatnonzero((scene.level != 0) & ~lines)
    A = shapely.union_all(fu[other]) if len(other) else shapely.Polygon()
    up = scene.up_mask(policy)
    a_idx = np.flatnonzero(up & np.isin(scene.S, other))
    polys, _ = scene.tri_polys()
    atree = shapely.STRtree(polys[a_idx]) if len(a_idx) else None
    gmask = up & (scene.tri_level() == 0) & ~np.isin(scene.tri_class(), ["road_centerline"] + list(PRISMS) +
                                                      list(INSTANCE_CLASSES))
    holes = _interiors(G)
    big, small, under = [], [], []
    for h in holes:
        a = h.area
        rec = finding([], area_m2=a, at=loc(h.centroid.x, h.centroid.y),
                      under_elevated_share=(h.intersection(E).area / a) if a > 0 and not E.is_empty else 0.0,
                      perimeter_m=h.length)
        if atree is not None and a >= policy.hole_floor_m2:
            hc, EL = _hole_cover(scene, policy, h, A, atree, a_idx, gmask)
        else:
            hc, EL = {"no_surface_m2": a, "covered_m2": 0.0, "at_grade_m2": 0.0, "elevated_m2": 0.0,
                      "elevated_max_height_m": None}, shapely.Polygon()
        rec.update(hc)
        if a >= policy.hole_floor_m2:
            rec["neighbour_classes"] = _neighbour_classes(scene, ground, gtree, h)
            rec["feature_ids"] = [scene.fids[ground[j]] for j in gtree.query(h.buffer(0.05), predicate="intersects")][:12]
        if rec["no_surface_m2"] >= policy.hole_floor_m2:
            big.append(rec)
        else:
            small.append(rec)
        if rec["elevated_m2"] >= policy.hole_floor_m2:
            c = EL.representative_point()
            under.append(dict(rec, elevated_at=loc(c.x, c.y)))
    big.sort(key=lambda r: -r["no_surface_m2"])
    covered = [r for r in big + small if r["covered_m2"] > 0]
    subs.append(sub("ground_holes", FAIL if big else PASS,
                    {"holes": len(big), "holes_no_surface_m2": sum(r["no_surface_m2"] for r in big),
                     "largest_no_surface_m2": big[0]["no_surface_m2"] if big else 0.0,
                     "holes_below_floor": len(small), "below_floor_no_surface_m2": sum(r["no_surface_m2"] for r in small),
                     "level0_interior_rings": len(holes), "level0_rings_total_m2": sum(r["area_m2"] for r in big + small),
                     "rings_covered_by_other_level": len(covered),
                     "covered_at_grade_m2": sum(r["at_grade_m2"] or 0.0 for r in covered),
                     "covered_elevated_only_m2": sum(r["elevated_m2"] for r in covered),
                     "under_elevated_holes": sum(1 for r in big if r["under_elevated_share"] > 0.5),
                     "ground_area_m2": G.area,
                     "semantics": "decision O: a hole is level-0 ring area with NO owned surface at any level"}, big))
    under.sort(key=lambda r: -r["elevated_m2"])
    subs.append(sub("ground_under_elevated", FAIL if under else PASS,
                    {"rings": len(under), "elevated_only_m2": sum(r["elevated_m2"] for r in under),
                     "largest_m2": under[0]["elevated_m2"] if under else 0.0,
                     "max_height_m": max((r["elevated_max_height_m"] for r in under), default=None),
                     "rule": "level-0 ring area covered only by surfaces >= passage_clearance_m above the rim ground "
                             "(ground missing under an overpass; provisional)"}, under))
    rect = scene.extent_rect()
    border = rect.difference(G)
    border = shapely.difference(border, shapely.union_all(holes)) if holes else border
    parts = sorted((p for p in shapely.get_parts(border) if p.area > 0), key=lambda p: -p.area)
    subs.append(sub("border_coverage", NOT_CHECKED,
                    {"extent_area_m2": rect.area, "border_uncovered_m2": border.area, "pieces": len(parts),
                     "largest": [{"area_m2": p.area, "at": loc(p.centroid.x, p.centroid.y)} for p in parts[:10]]},
                    reason="informational: the region domain is estimated as the minimum rotated rectangle of the "
                           "delivered vertices (the declared bbox is in the source CRS, not in the release frame)"))
    # road-like surfaces: internal holes of the owner's own surface, and the part no other same-level surface covers
    rl = np.flatnonzero(np.isin(scene.cls, list(ROADLIKE)))
    by_level = {}
    for lv in sorted(set(scene.level[rl].tolist())):
        same = np.flatnonzero((scene.level == lv) & ~lines)
        by_level[lv] = (same, shapely.STRtree(fu[same]))
    uncovered, filled = [], 0
    for i in rl:
        for h in _interiors(fu[i]):
            same, tree = by_level[scene.level[i]]
            others = [fu[same[j]] for j in tree.query(h, predicate="intersects") if same[j] != i]
            rest = h.difference(shapely.union_all(others)) if others else h
            if rest.area >= policy.hole_floor_m2:
                c = rest.centroid
                uncovered.append(finding(scene.fids[i], cls=scene.cls[i], level=int(scene.level[i]),
                                         hole_m2=h.area, uncovered_m2=rest.area, at=loc(c.x, c.y)))
            else:
                filled += 1
    uncovered.sort(key=lambda r: -r["uncovered_m2"])
    subs.append(sub("road_surface_holes", FAIL if uncovered else PASS,
                    {"roadlike_features": len(rl), "holes_uncovered": len(uncovered),
                     "uncovered_total_m2": sum(r["uncovered_m2"] for r in uncovered),
                     "holes_filled_by_other_owner": filled}, uncovered))
    subs.append(sub("road_source_coverage", NOT_CHECKED,
                    reason="source road polygons (BGT wegdeel / NVDB-derived) are not part of the release; an "
                           "independent source reader is needed (planned increment)"))
    return subs
