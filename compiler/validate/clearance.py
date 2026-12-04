"""CLEARANCE check (VAL-1): declared crossings, road headroom, tunnel cover, bridge support and carried road.

Vertical separation between two triangle sets is computed on every positive-area plan overlap piece of every
triangle pair (GEOS float intersection). z of each triangle is affine over a piece, so the minimum of
(z_over - z_under) over a piece is attained at a piece vertex: the result is complete over the overlap, not sampled
(DEDUCED; float accuracy, GEOS construction)."""
from __future__ import annotations

import numpy as np
import shapely

from . import continuity
from .coverage import feature_unions
from .policy import PRISMS, WALKABLE
from .report import FAIL, NOT_CHECKED, PASS, finding, loc, sub

CHECK_ID = "clearance"
CHECK_VERSION = "clearance@3"
POLICY_FIELDS = ("vertical_sin", "road_headroom_min_m", "tunnel_cover_min_m", "carried_road_min_share", "joint_eps_m",
                 "step_max_m", "boundary_m", "pier_top_gap_max_m")


def _tris_of(scene, feats, extra=None):
    m = np.isin(scene.S, np.asarray(list(feats), np.int64)) & ~scene.vertical_mask()
    if extra is not None:
        m &= extra
    return np.flatnonzero(m)


def min_separation(scene, over_t, under_t, tree_key=None):
    """min over plan-overlap pieces of z_over - z_under. Returns (min, (x, y, z_under), pieces) or (None, None, 0)."""
    if not len(over_t) or not len(under_t):
        return None, None, 0
    polys, _ = scene.tri_polys()
    if tree_key is not None and tree_key in scene._cache:
        tree = scene._cache[tree_key]
    else:
        tree = shapely.STRtree(polys[under_t])
        if tree_key is not None:
            scene._cache[tree_key] = tree
    best, where, npieces = np.inf, None, 0
    for c0 in range(0, len(over_t), 50_000):
        ot = over_t[c0:c0 + 50_000]
        pi, pj = tree.query(polys[ot], predicate="intersects")
        if not len(pi):
            continue
        a, b = ot[pi], under_t[pj]
        pieces = shapely.intersection(polys[a], polys[b])
        ar = shapely.area(pieces)
        k = ar > 0
        if not k.any():
            continue
        a, b, pieces = a[k], b[k], pieces[k]
        npieces += int(k.sum())
        xy, idx = shapely.get_coordinates(pieces, return_index=True)
        dz = scene.z_on(a[idx], xy[:, 0], xy[:, 1]) - scene.z_on(b[idx], xy[:, 0], xy[:, 1])
        j = int(np.argmin(dz))
        if dz[j] < best:
            best = float(dz[j])
            where = (xy[j, 0], xy[j, 1], float(scene.z_on(b[idx[j]], xy[j, 0], xy[j, 1])))
    return (best if npieces else None), where, npieces


def run(scene, policy) -> list:
    subs = []
    fidx = {f: i for i, f in enumerate(scene.fids)}
    # declared crossings
    rows, head = [], []
    for r in scene.relations:
        if r.get("kind") != "crossing":
            continue
        o, u = fidx.get(r["over"]), fidx.get(r["under"])
        if o is None or u is None:
            rows.append(finding([r["over"], r["under"]], relation=r["relation_id"], problem="unknown feature id"))
            continue
        m, w, n = min_separation(scene, _tris_of(scene, [o]), _tris_of(scene, [u]))
        decl = r.get("min_clearance_mm", 0) / 1000.0
        rec = finding([scene.fids[o], scene.fids[u]], relation=r["relation_id"], classes=[scene.cls[o], scene.cls[u]],
                      min_clearance_m=m, declared_min_m=decl, pieces=n, at=loc(*w) if w else None)
        if m is None:
            rec["problem"] = "declared crossing without plan overlap"
        rec["ok"] = m is not None and m >= decl
        rows.append(rec)
        if m is not None and scene.cls[u] in ("road", "footway"):    # M3-T3: same population as before
            head.append(dict(rec, ok=m >= policy.road_headroom_min_m))
    if not rows:
        subs.append(sub("declared_crossings", NOT_CHECKED, reason="no declared crossing relations in provenance.json"))
    else:
        bad = [r for r in rows if not r.get("ok")]
        vals = [r["min_clearance_m"] for r in rows if r.get("min_clearance_m") is not None]
        subs.append(sub("declared_crossings", FAIL if bad else PASS,
                        {"relations": len(rows), "failing": len(bad), "min_clearance_m": min(vals) if vals else None},
                        sorted(bad, key=lambda r: r.get("min_clearance_m") or -1e9)))
    if head:
        bad = [r for r in head if not r["ok"]]
        subs.append(sub("road_headroom", FAIL if bad else PASS,
                        {"road_crossings": len(head), "below_headroom": len(bad),
                         "min_clearance_m": min(r["min_clearance_m"] for r in head)},
                        sorted(bad, key=lambda r: r["min_clearance_m"])))
    else:
        subs.append(sub("road_headroom", NOT_CHECKED, reason="no declared crossing over a road feature"))
    subs.append(sub("navigational_clearance", NOT_CHECKED, reason="no declared policy for clearance over water"))
    subs.append(_tunnel_cover(scene, policy))
    subs.extend(_bridges(scene, policy))
    return subs


def _tunnel_cover(scene, policy):
    bores = np.flatnonzero(scene.cls == "tunnel_bore")
    if not len(bores):
        return sub("tunnel_cover", NOT_CHECKED, reason="no tunnel_bore features")
    ground = np.flatnonzero((scene.level == 0) & ~np.isin(scene.cls, list(PRISMS) + ["road_centerline"]))
    gt = _tris_of(scene, ground)
    fu = feature_unions(scene, policy)
    polys, _ = scene.tri_polys()
    G = shapely.union_all(fu[ground]) if len(ground) else shapely.Polygon()
    rows = []
    for b in bores:
        bt = _tris_of(scene, [b])
        m, w, n = min_separation(scene, gt, bt)
        foot = shapely.union_all(polys[bt]) if len(bt) else shapely.Polygon()
        share = foot.intersection(G).area / foot.area if foot.area > 0 else 0.0
        rows.append(finding(scene.fids[b], name=scene.attrs[b].get("nvdb_name"), min_cover_m=m, pieces=n,
                            plan_share_with_ground_above=share, at=loc(*w) if w else None,
                            ok=m is not None and m >= policy.tunnel_cover_min_m))
    bad = [r for r in rows if not r["ok"]]
    return sub("tunnel_cover", FAIL if bad else PASS,
               {"bores": len(rows), "failing": len(bad),
                "min_cover_m": min((r["min_cover_m"] for r in rows if r["min_cover_m"] is not None), default=None)},
               sorted(rows, key=lambda r: r["min_cover_m"] if r["min_cover_m"] is not None else -1e9))


def _bridges(scene, policy):
    bridges = np.flatnonzero(scene.cls == "bridge_structure")
    if not len(bridges):
        return [sub("bridge_support", NOT_CHECKED, reason="no bridge_structure features"),
                sub("bridge_support_observation_gap", NOT_CHECKED, reason="no bridge_structure features"),
                sub("bridge_carried_road", NOT_CHECKED, reason="no bridge_structure features")]
    polys, _ = scene.tri_polys()
    fu = feature_unions(scene, policy)
    piers = np.flatnonzero(scene.cls == "bridge_pier")
    pier_fp = fu[piers] if len(piers) else np.zeros(0, object)
    ptree = shapely.STRtree(pier_fp) if len(piers) else None
    J = continuity.joints(scene, policy)
    kinds = {k: continuity.joint_kind(scene, *k) for k in J}
    cl = continuity._clusters(scene, J, policy)
    s = continuity.samples(scene, policy)
    carriers = np.flatnonzero((scene.level >= 1) & np.isin(scene.cls, ["road", "road_verge", "deck_surface", "structure",
                                                                       "footway"]))
    C = shapely.union_all(fu[carriers]) if len(carriers) else shapely.Polygon()
    rect = scene.extent_rect().exterior
    ground_t = _tris_of(scene, np.flatnonzero((scene.level == 0) & np.isin(scene.cls, list(WALKABLE) + ["water"])))
    from .ground import pier_bearing
    bear = pier_bearing(scene, policy)
    per = {}
    for r in (scene.meta.get("scene_report") or {}).get("piers") or []:
        if r.get("status") != "count_basis":
            per.setdefault(str(r.get("bridge")), []).append(r.get("status"))
    sup, car = [], []
    for b in bridges:
        bt = _tris_of(scene, [b])
        foot = shapely.union_all(polys[bt]) if len(bt) else shapely.Polygon()
        mrr = shapely.minimum_rotated_rectangle(foot)
        xy = np.asarray(mrr.exterior.coords)[:4]
        e1, e2 = xy[1] - xy[0], xy[2] - xy[1]
        axis = e1 if np.hypot(*e1) >= np.hypot(*e2) else e2
        L = float(np.hypot(*axis))
        axis = axis / L if L > 0 else np.array([1.0, 0.0])
        proj = lambda p: float(np.dot(np.asarray(p)[:2] - xy[0], axis))      # noqa: E731
        lo = min(proj(p) for p in xy)
        pos = []
        my_piers = [int(piers[j]) for j in ptree.query(foot, predicate="intersects")] if ptree is not None else []
        bearing = [p for p in my_piers if bear.get(p, {}).get("bears")]    # only bearing piers support (EDGE-1)
        for p in bearing:
            c = fu[p].centroid
            pos.append(proj((c.x, c.y)) - lo)
        # abutments: end joints of this bridge's elevated cluster with step <= step_max (exact joint samples)
        abut = 0
        for k, j in J.items():
            if kinds[k] == "bridge_end" and (cl[k[0]] == cl[b] or cl[k[1]] == cl[b]) and j["min_step_m"] <= policy.step_max_m:
                abut += 1
                a_, b_ = k
                sel = (np.minimum(s["f"][s["seg"][s["si"]]], s["f"][s["sj"]]) == a_) & \
                      (np.maximum(s["f"][s["seg"][s["si"]]], s["f"][s["sj"]]) == b_) & (np.abs(s["dz"]) <= policy.step_max_m)
                for P in s["P"][s["si"][sel]][:: max(1, int(sel.sum() // 8))]:
                    if shapely.distance(foot, shapely.Point(P[:2])) <= 1.0:
                        pos.append(proj(P) - lo)
        pos = sorted(min(max(p, 0.0), L) for p in pos)
        span = L if not pos else max([pos[0]] + [b2 - a2 for a2, b2 in zip(pos[:-1], pos[1:])] + [L - pos[-1]])
        declared = scene.attrs[b].get("nvdb_lengste_spenn_mm")
        declared = declared / 1000.0 if isinstance(declared, (int, float)) and declared > 0 else None
        edge_d = float(shapely.distance(rect, foot)) if not foot.is_empty else np.inf
        # underside height above level-0 ground below it
        hmin, _, _ = min_separation(scene, bt, ground_t, tree_key="ground_walk_tree")
        over = declared is not None and span > declared
        key = next((k[1] for k in scene.ext[b] if k[0] == "no.nvdb.bru"), None)
        st_ = per.get(str(key), [])
        not_placed = {x: st_.count(x) for x in set(st_) if x != "placed"}
        evidence = "observed_positions" if any(bear.get(p, {}).get("basis") == "observed_position" for p in my_piers) \
            else ("derived_count_inferred_positions" if any(p in bear for p in my_piers) or st_ else "none")
        # EDGE-1 / M2-R2-07 cause split: a delivered pier that does not bear, or a span over the observed limit with no
        # unplaced candidate to explain it, or no support at all = measured structural defect of the model; a span over
        # the observed limit while the source has no support positions and inferred candidates were not placed =
        # observation gap (never filled with fabricated piers)
        nonbearing = len(my_piers) - len(bearing)
        if nonbearing or (not bearing and abut == 0):          # a non-bearing pier, or nothing carries the deck
            cause = "measured_structural_defect"
        elif over and not_placed and evidence != "observed_positions":
            cause = "observation_unavailable"
        elif over:
            cause = "measured_structural_defect"
        else:
            cause = None
        st = FAIL if cause else PASS
        sup.append(finding(scene.fids[b], name=scene.attrs[b].get("nvdb_name"), length_m=L, piers=len(my_piers),
                           piers_bearing=len(bearing), piers_not_bearing=nonbearing, support_evidence=evidence,
                           candidates_not_placed=not_placed, cause=cause,
                           abutment_joints=abut, unsupported_span_m=span, declared_longest_span_m=declared,
                           span_check="vs declared" if declared is not None else "NOT_CHECKED (no declared span)",
                           min_height_above_ground_m=hmin, at_region_boundary=bool(edge_d <= policy.boundary_m),
                           at=loc(foot.centroid.x, foot.centroid.y) if not foot.is_empty else None, status=st))
        share = foot.intersection(C).area / foot.area if foot.area > 0 else 0.0
        car.append(finding(scene.fids[b], name=scene.attrs[b].get("nvdb_name"), carried_road_share=share,
                           footprint_m2=foot.area, status=PASS if share >= policy.carried_road_min_share else FAIL))
    bs = [r for r in sup if r["cause"] == "measured_structural_defect"]
    bo = [r for r in sup if r["cause"] == "observation_unavailable"]
    bc = [r for r in car if r["status"] == FAIL]
    common = {"bridges": len(sup), "without_piers": sum(1 for r in sup if not r["piers"]),
              "piers_not_bearing": sum(r["piers_not_bearing"] for r in sup),
              "without_support": sum(1 for r in sup if not r["piers_bearing"] and not r["abutment_joints"]),
              "max_unsupported_span_m": max(r["unsupported_span_m"] for r in sup),
              "by_evidence": {e: sum(1 for r in sup if r["support_evidence"] == e) for e in
                              ("observed_positions", "derived_count_inferred_positions", "none")},
              "rule": "spans are measured between BEARING piers (ground_contact pier_bearing) and abutment joints"}
    return [sub("bridge_support", FAIL if bs else PASS, dict(common, failing=len(bs)),
                sorted(bs, key=lambda r: -r["unsupported_span_m"]) +
                sorted([r for r in sup if r["cause"] != "measured_structural_defect"], key=lambda r: -r["unsupported_span_m"])),
            sub("bridge_support_observation_gap", FAIL if bo else PASS,
                {"bridges_over_observed_span_limit_without_positions": len(bo),
                 "rule": "span over the observed longest span (NVDB Lengste spenn) where the source has no support "
                         "positions and the inferred candidates could not be placed (report.piers reasons); the "
                         "geometry is reported as incomplete, never completed with fabricated supports"},
                sorted(bo, key=lambda r: -r["unsupported_span_m"])),
            sub("bridge_carried_road", FAIL if bc else PASS,
                {"bridges": len(car), "failing": len(bc)}, sorted(car, key=lambda r: r["carried_road_share"]))]
