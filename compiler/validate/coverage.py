"""COVERAGE check (VAL-1, incremental scope v1: ground holes + road-surface holes)."""
from __future__ import annotations

import numpy as np
import shapely

from .report import FAIL, NOT_CHECKED, PASS, finding, loc, sub

CHECK_ID = "coverage"
CHECK_VERSION = "coverage@1"
POLICY_FIELDS = ("vertical_sin", "hole_floor_m2")
ROADLIKE = ("road", "road_verge", "tunnel_road", "bridge_structure", "deck_surface")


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


def run(scene, policy) -> list:
    subs = []
    fu = feature_unions(scene, policy)
    lines = np.isin(scene.cls, ["road_centerline"])
    ground = np.flatnonzero((scene.level == 0) & ~lines)
    elevated = np.flatnonzero(scene.level >= 1)
    if not len(ground):
        return [sub("ground_holes", NOT_CHECKED, reason="no level-0 surfaces")]
    G = shapely.union_all(fu[ground])
    gtree = shapely.STRtree(fu[ground])
    E = shapely.union_all(fu[elevated]) if len(elevated) else shapely.Polygon()
    holes = _interiors(G)
    big, small = [], []
    for h in holes:
        a = h.area
        rec = finding([], area_m2=a, at=loc(h.centroid.x, h.centroid.y),
                      under_elevated_share=(h.intersection(E).area / a) if a > 0 and not E.is_empty else 0.0,
                      perimeter_m=h.length)
        if a >= policy.hole_floor_m2:
            rec["neighbour_classes"] = _neighbour_classes(scene, ground, gtree, h)
            rec["feature_ids"] = [scene.fids[ground[j]] for j in gtree.query(h.buffer(0.05), predicate="intersects")][:12]
            big.append(rec)
        else:
            small.append(rec)
    big.sort(key=lambda r: -r["area_m2"])
    subs.append(sub("ground_holes", FAIL if big else PASS,
                    {"holes": len(big), "holes_total_m2": sum(r["area_m2"] for r in big),
                     "largest_m2": big[0]["area_m2"] if big else 0.0,
                     "holes_below_floor": len(small), "below_floor_total_m2": sum(r["area_m2"] for r in small),
                     "under_elevated_holes": sum(1 for r in big if r["under_elevated_share"] > 0.5),
                     "ground_area_m2": G.area}, big))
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
