"""SOURCE_FIDELITY check (VAL-2): the delivered release against the RAW sources, read by compiler/validate/sources.py
(independent of the compiler adapters). Plan geometry only.

Per class with source polygons (Rotterdam BGT road / road_verge / building / water / pier; Bergen OSM building /
water): class-level plan IoU (union of expected source polygons clipped to the declared region box vs union of the
delivered features' up-facing plan projection), per-feature matching through features.json external_keys (key before
'#'), missing / spurious / superseded-version features, footprint outside its own source polygon, deficit against the
declared trimmed_mm2, and displacement statistics (symmetric Hausdorff and centroid distance) over untrimmed matches.
domain_coverage is measured in the geodetic plan (mesh.geodetic_plan), where the region box is defined exactly.
Bergen roads have no source polygons (NVDB centrelines + ESTIMATE widths): centreline coverage by delivered travel
surfaces, delivered road area beyond src_road_reach_m of any centreline, and key matching instead of IoU.
Expected source set (declared here, recorded): current records (BGT eind_registratie/termination_date null), area
inside the box >= src_min_area_m2; BGT relatieve_hoogteligging < 0 and OSM building types listed in the release's
skip_building_types are counted as declared-out-of-scope, not as missing."""
from __future__ import annotations

import numpy as np
import shapely

from .coverage import feature_unions
from .mesh import geodetic_plan
from .policy import TRAVEL
from .report import FAIL, NOT_CHECKED, PASS, finding, loc, sub
from . import sources as S

CHECK_ID = "source_fidelity"
CHECK_VERSION = "source_fidelity@3"
POLICY_FIELDS = ("vertical_sin", "src_iou_min", "src_outside_tol_m", "src_outside_max_m2", "src_min_area_m2",
                 "src_centreline_cover_min", "src_road_reach_m", "hole_floor_m2")


def _base(k):
    return str(k).split("#")[0]


def _z_lookup(scene, policy):
    up = scene.up_mask(policy)

    def f(xy):
        pi, ti, z = scene.surfaces_at(xy, up)
        out = np.zeros(len(xy))
        best = np.full(len(xy), -np.inf)
        np.maximum.at(best, pi, z)
        ok = np.isfinite(best)
        out[ok] = best[ok]
        return out
    return f


def _delivered(scene, policy, classes, source_id):
    fu = feature_unions(scene, policy)
    D, trimmed, fids = {}, {}, {}
    for i in np.flatnonzero(np.isin(scene.cls, list(classes))):
        keys = [k[1] for k in scene.ext[i] if k[0] == source_id]
        if not keys:
            continue
        b = _base(keys[0])
        D.setdefault(b, []).append(fu[i])
        tm = scene.attrs[i].get("trimmed_mm2", 0)
        trimmed[b] = trimmed.get(b, 0.0) + (tm / 1e6 if isinstance(tm, (int, float)) else 0.0)
        fids.setdefault(b, []).append(scene.fids[i])
    return {k: shapely.union_all(v) for k, v in D.items()}, trimmed, fids


def compare_class(name, src, superseded, scope_out, D, trimmed, fids, box, policy):
    """src: key -> (geom ENU in box, meta). D: key -> delivered footprint. Returns one subcheck."""
    exp = {k: v for k, v in src.items() if v[0].area >= policy.src_min_area_m2}
    small = len(src) - len(exp)
    Us = shapely.union_all([g for g, _ in exp.values()]) if exp else shapely.Polygon()
    Ud = shapely.union_all(list(D.values())) if D else shapely.Polygon()
    inter = Us.intersection(Ud).area
    union = Us.union(Ud).area
    iou = inter / union if union > 0 else None
    missing, spurious, outside, deficit_rows, disp, cdisp, ious = [], [], [], [], [], [], []
    for k, (g, meta) in exp.items():
        if k not in D:
            c = g.representative_point()
            cov = g.intersection(Ud).area / g.area if g.area > 0 else 0.0
            missing.append(finding([], source_key=k, area_m2=g.area, covered_by_other_delivered_share=cov,
                                   at=loc(c.x, c.y), **meta))
    for k, d in D.items():
        if k in src:
            continue
        c = d.representative_point() if not d.is_empty else shapely.Point(0, 0)
        kind = "superseded_source_version" if k in superseded else ("declared_out_of_scope_source" if k in scope_out
                                                                     else "not_in_source")
        spurious.append(finding(fids[k][:4], source_key=k, area_m2=d.area, problem=kind, at=loc(c.x, c.y)))
    for k in sorted(set(exp) & set(D)):
        g, d = exp[k][0], D[k]
        u = g.union(d).area
        iu = g.intersection(d).area / u if u > 0 else 0.0
        ious.append(iu)
        out = d.difference(g.buffer(policy.src_outside_tol_m))
        if out.area > 0:
            xy = shapely.get_coordinates(out)
            dmax = float(shapely.distance(g, shapely.points(xy)).max()) if len(xy) else 0.0
            if out.area > policy.src_outside_max_m2:
                c = out.representative_point()
                outside.append(finding(fids[k][:4], source_key=k, outside_m2=out.area, outside_max_dist_m=dmax,
                                       iou=iu, at=loc(c.x, c.y)))
        defi = g.difference(d).area
        tr = trimmed.get(k, 0.0)
        if defi - tr > policy.src_outside_max_m2:
            c = g.difference(d).representative_point()
            deficit_rows.append(finding(fids[k][:4], source_key=k, deficit_m2=defi, declared_trimmed_m2=tr,
                                        unexplained_m2=defi - tr, iou=iu, at=loc(c.x, c.y)))
        if tr == 0.0 and not d.is_empty:
            disp.append(shapely.hausdorff_distance(g, d))
            cdisp.append(shapely.distance(g.centroid, d.centroid))

    def stats(a):
        if not a:
            return None
        a = np.asarray(a, float)
        return {"n": int(len(a)), "p50": float(np.median(a)), "p95": float(np.percentile(a, 95)), "max": float(a.max())}
    outside.sort(key=lambda r: -r["outside_m2"])
    deficit_rows.sort(key=lambda r: -r["unexplained_m2"])
    missing.sort(key=lambda r: -r["area_m2"])
    spurious.sort(key=lambda r: -r["area_m2"])
    unexplained_spurious = [r for r in spurious if r["problem"] != "declared_out_of_scope_source"]
    # a missing key whose area other delivered features of the class already cover (overlapping source polygons,
    # e.g. an OSM outline around building parts) is reported, not failed; uncovered missing area fails
    missing_uncovered = [r for r in missing if r["covered_by_other_delivered_share"] < 0.99]
    bad = (iou is None or iou < policy.src_iou_min) or missing_uncovered or unexplained_spurious or outside
    meas = {"source_expected": len(exp), "source_below_min_area": small, "source_declared_out_of_scope": len(scope_out),
            "delivered_keys": len(D), "matched": len(set(exp) & set(D)), "missing": len(missing),
            "missing_not_covered_by_other_delivered": len(missing_uncovered),
            "missing_not_covered_m2": sum(r["area_m2"] * (1 - r["covered_by_other_delivered_share"]) for r in missing),
            "missing_m2": sum(r["area_m2"] for r in missing), "spurious": len(spurious),
            "spurious_m2": sum(r["area_m2"] for r in spurious),
            "spurious_by_problem": {p: sum(1 for r in spurious if r["problem"] == p)
                                    for p in ("not_in_source", "superseded_source_version", "declared_out_of_scope_source")},
            "class_iou": iou, "source_area_m2": Us.area, "delivered_area_m2": Ud.area,
            "source_only_m2": Us.area - inter, "delivered_only_m2": Ud.area - inter,
            "features_outside_source": len(outside), "features_unexplained_deficit": len(deficit_rows),
            "unexplained_deficit_m2": sum(r["unexplained_m2"] for r in deficit_rows),
            "feature_iou": stats(ious), "hausdorff_untrimmed_m": stats(disp), "centroid_shift_untrimmed_m": stats(cdisp)}
    rows = missing[:60] + unexplained_spurious[:60] + outside[:60] + deficit_rows[:20]
    return sub(f"{name}_vs_source", FAIL if bad else PASS, meas, rows)


def run(scene, policy) -> list:
    region = scene.meta.get("region")
    try:
        files = S.bind_inputs(region, scene.meta.get("inputs"))
    except S.SourceUnavailable as e:
        return [sub("sources_bound", NOT_CHECKED, reason=str(e))]
    spec = S.REGIONS[region]
    to = S.ToFrame(scene.meta["frame_record"], spec["crs"])
    cfg = scene.meta.get("config", {})
    box, bb = S.bbox_polygon_enu(to, cfg[spec["bbox_key"]])
    zl = _z_lookup(scene, policy)
    subs = [sub("sources_bound", PASS, {"files": {k: str(v) for k, v in files.items()}, "crs": to.op,
                                        "box_m2": box.area, "frame_origin_h_m": to.h0})]
    if region == "rotterdam_slice1":
        conv = lambda a, h: to.enu(a[:, 0], a[:, 1], h)[:, :2]          # noqa: E731
        for name, classes, inp, sid, pred in (
                ("road", ["road", "bridge_abutment", "footway"], "bgt_wegdeel", "nl.bgt.wegdeel", None),
                ("road_verge", ["road_verge"], "bgt_ondersteunendwegdeel", "nl.bgt.ondersteunendwegdeel", None),
                ("building", ["building"], "bgt_pand", "nl.bgt.pand", None),
                ("water", ["water"], "bgt_waterdeel", "nl.bgt.waterdeel", None),
                ("pier", ["bridge_pier"], "bgt_overbruggingsdeel", "nl.bgt.overbruggingsdeel",
                 lambda p: p.get("type_overbruggingsdeel") == "pijler")):
            recs = [r for r in S.read_bgt(files[inp]) if pred is None or pred(r["props"])]
            cur = [r for r in recs if r["current"]]
            superseded = {r["key"] for r in recs if not r["current"]} - {r["key"] for r in cur}
            scope_out = {r["key"] for r in cur if (r["level"] or 0) < 0}
            keep = [r for r in cur if (r["level"] or 0) >= 0]
            geoms = S.transform_geoms([S.bgt_polygon_src(r) for r in keep], conv, zl)
            src = {}
            for r, g in zip(keep, geoms):
                gi = g.intersection(box)
                if not gi.is_empty:
                    prev = src.get(r["key"])
                    src[r["key"]] = (gi if prev is None else prev[0].union(gi), {"level": r["level"]})
            D, tr, fids = _delivered(scene, policy, classes, sid)
            if name == "road":                         # abutment features carry the wegdeel key + '#abutment'
                D2, tr2, f2 = _delivered(scene, policy, ["road", "footway"], sid)
                D, tr, fids = D2, tr2, f2
            subs.append(compare_class(name, src, superseded, scope_out, D, tr, fids, box, policy))
        subs.append(sub("road_centreline_vs_source", NOT_CHECKED,
                        reason="Rotterdam road coverage is judged against BGT wegdeel polygons (road_vs_source)"))
    elif region == "bergen_slice1":
        conv = lambda a, h: to.enu_from_lonlat(a[:, 0], a[:, 1], h)[:, :2]   # noqa: E731
        els = S.read_osm(files["osm"])
        skip = set(cfg.get("params", {}).get("skip_building_types", []))
        bsrc, bscope = {}, set()
        bl = [el for el in els if "building" in el.get("tags", {})]
        geoms = S.transform_geoms([S.osm_area_lonlat(el) or shapely.Polygon() for el in bl], conv, zl)
        for el, g in zip(bl, geoms):
            k = f"{el['type']}/{el['id']}"
            if el["tags"]["building"] in skip:
                bscope.add(k)
                continue
            gi = g.intersection(box)
            if not gi.is_empty:
                bsrc[k] = (gi, {"building": el["tags"]["building"]})
        D, tr, fids = _delivered(scene, policy, ["building"], "org.osm.overpass")
        subs.append(compare_class("building", bsrc, set(), bscope, D, tr, fids, box, policy))
        subs.append(_bergen_water(scene, policy, els, conv, box))
        subs.append(_bergen_roads(scene, policy, files, to, box))
        subs.append(sub("pier_vs_source", NOT_CHECKED,
                        reason="NVDB Bru (vegobjekttype 60) carries no pier geometry and no span count (fields: " +
                               ", ".join(sorted({n for o in S.read_nvdb(files['nvdb_bru']) for n in S.nvdb_props(o)})) +
                               "); delivered piers can only be INFERRED (see ground_contact.pier_evidence)"))
    subs.append(_domain(scene, policy, box))
    return subs


def _domain(scene, policy, box):
    scene = geodetic_plan(scene)                           # the box is at the origin height: the geodetic plan's datum
    fu = feature_unions(scene, policy)
    lines = np.isin(scene.cls, ["road_centerline"])
    U = shapely.union_all(fu[~lines])
    inner = box.buffer(-policy.src_outside_tol_m)          # the outermost tol strip is the declared cut tolerance
    unc = inner.difference(U)
    # interior rings are judged by coverage.ground_holes; here only the border-connected uncovered area
    parts = [p for p in shapely.get_parts(unc) if p.area > 0 and p.distance(inner.exterior) < 1e-6]
    border = shapely.union_all(parts) if parts else shapely.Polygon()
    spill = U.difference(box.buffer(policy.src_outside_tol_m))
    parts.sort(key=lambda p: -p.area)
    big = [p for p in parts if p.area >= policy.hole_floor_m2]
    return sub("domain_coverage", FAIL if big else PASS,
               {"box_m2": box.area, "border_uncovered_m2": border.area, "pieces": len(big),
                "delivered_outside_box_m2": spill.area,
                "rule": "declared region box (source CRS) transformed into the frame, minus a src_outside_tol_m edge strip; "
                        "border-connected area with no owned surface (interior holes: coverage.ground_holes)"},
               [finding([], area_m2=p.area, at=loc(p.representative_point().x, p.representative_point().y),
                        width_est_m=2 * p.area / max(p.length, 1e-9)) for p in big[:30]])


def _bergen_water(scene, policy, els, conv, box):
    coast = [el for el in els if el["type"] == "way" and el.get("tags", {}).get("natural") == "coastline"]
    lines = [shapely.LineString(conv(S._ll(el["geometry"]), 0.0)) for el in coast if len(el.get("geometry", [])) >= 2]
    src_parts = []
    if lines:
        # full (unclipped) coastlines noded with the box outline; faces inside the box (clipped endpoints would not
        # lie exactly on the outline and would not node)
        noded = shapely.union_all(lines + [box.exterior])
        faces = [f for f in shapely.get_parts(shapely.polygonize(list(shapely.get_parts(noded))))
                 if box.contains(f.representative_point())]
        votes = np.zeros((len(faces), 2))
        ftree = shapely.STRtree(faces) if faces else None
        for l_ in lines:                               # OSM coastline: land on the left, water on the right
            c = np.asarray(l_.coords)
            m = 0.5 * (c[1:] + c[:-1])
            d = c[1:] - c[:-1]
            ln = np.maximum(np.hypot(d[:, 0], d[:, 1]), 1e-12)
            rn = np.column_stack([d[:, 1], -d[:, 0]]) / ln[:, None]
            for side, pts in ((0, m + 0.5 * rn), (1, m - 0.5 * rn)):
                pi, fj = ftree.query(shapely.points(pts), predicate="within")
                np.add.at(votes[:, side], fj, 1)
        src_parts += [f for f, v in zip(faces, votes) if v[0] > v[1]]
    areas = [el for el in els if el.get("tags", {}).get("natural") == "water"]
    for el in areas:
        g = S.osm_area_lonlat(el)
        if g is not None:
            src_parts.append(shapely.transform(g, lambda a: conv(a, 0.0)).intersection(box))
    Us = shapely.union_all(src_parts) if src_parts else shapely.Polygon()
    fu = feature_unions(scene, policy)
    Ud = shapely.union_all(fu[scene.cls == "water"]) if (scene.cls == "water").any() else shapely.Polygon()
    inter, union = Us.intersection(Ud).area, Us.union(Ud).area
    iou = inter / union if union > 0 else None
    so, do = Us.difference(Ud), Ud.difference(Us)
    rows = [finding([], side=s, area_m2=p.area, at=loc(p.representative_point().x, p.representative_point().y))
            for s, g in (("source_only", so), ("delivered_only", do))
            for p in sorted(shapely.get_parts(g), key=lambda p: -p.area)[:15] if p.area >= policy.src_outside_max_m2]
    return sub("water_vs_source", FAIL if iou is None or iou < policy.src_iou_min else PASS,
               {"class_iou": iou, "source_area_m2": Us.area, "delivered_area_m2": Ud.area,
                "source_only_m2": so.area, "delivered_only_m2": do.area, "coastline_ways": len(coast),
                "water_areas": len(areas), "sea_rule": "faces of (coastline ∪ box) with more right-side (water) votes"},
               rows)


def _bergen_roads(scene, policy, files, to, box):
    segs = S.read_nvdb(files["nvdb_vegnett"])
    exp, excl = [], {}
    for o in segs:
        g = o.get("geometri", {}).get("wkt")
        if not g:
            continue
        lvl = o.get("detaljnivå")
        if lvl == "Vegtrase":                      # alignment-only centreline between separate carriageways
            excl["Vegtrase"] = excl.get("Vegtrase", 0) + 1
            continue
        geom = shapely.from_wkt(g)
        xyz = shapely.get_coordinates(geom, include_z=True)
        # the "height unknown" placeholder is not a height: passed through, it moves the vertex tens of metres in plan
        z = np.where(xyz[:, 2] == S.NVDB_Z_UNKNOWN, np.nan, xyz[:, 2])
        e = to.enu(xyz[:, 0], xyz[:, 1], np.nan_to_num(z))
        ln = shapely.LineString(e[:, :2]).intersection(box)
        if ln.length <= 0:
            continue
        exp.append((o.get("referanse"), ln, o.get("typeVeg"), o.get("type")))
    fu = feature_unions(scene, policy)
    trav = np.isin(scene.cls, list(TRAVEL))
    U = shapely.union_all(fu[trav]) if trav.any() else shapely.Polygon()
    shapely.prepare(U)
    rows, cov_len, tot = [], 0.0, 0.0
    by_type = {}
    for key, ln, tv, ty in exp:
        c = ln.intersection(U).length
        share = c / ln.length
        tot += ln.length
        cov_len += c
        bt = by_type.setdefault(tv or "?", [0.0, 0.0])
        bt[0] += ln.length
        bt[1] += c
        if share < policy.src_centreline_cover_min:
            m = ln.difference(U)
            p = m.representative_point() if not m.is_empty else ln.representative_point()
            rows.append(finding([], source_key=key, type_veg=tv, length_m=ln.length, covered_share=share,
                                uncovered_m=ln.length - c, at=loc(p.x, p.y)))
    rows.sort(key=lambda r: -r["uncovered_m"])
    D, tr, fids = _delivered(scene, policy, ["road", "footway"], "no.nvdb.vegnett")
    keys = {k for k, *_ in exp}
    spurious_keys = [finding(fids[k][:4], source_key=k, area_m2=d.area) for k, d in D.items() if k not in keys]
    reach = shapely.union_all([ln.buffer(policy.src_road_reach_m) for _, ln, *_ in exp]) if exp else shapely.Polygon()
    Ud = shapely.union_all(list(D.values())) if D else shapely.Polygon()
    far = Ud.difference(reach)
    far_parts = [p for p in shapely.get_parts(far) if p.area >= policy.src_outside_max_m2]
    for p in sorted(far_parts, key=lambda p: -p.area)[:20]:
        c = p.representative_point()
        rows.append(finding([], problem="road_area_beyond_reach", area_m2=p.area, at=loc(c.x, c.y)))
    bad = (tot > 0 and cov_len / tot < policy.src_centreline_cover_min) or spurious_keys or far_parts or \
        any(r.get("covered_share", 1.0) < policy.src_centreline_cover_min for r in rows)
    return sub("road_vs_source", FAIL if bad else PASS,
               {"segments_expected": len(exp), "segments_excluded": excl, "centreline_m": tot,
                "covered_share_total": cov_len / tot if tot else None,
                "segments_below_cover_min": sum(1 for r in rows if "covered_share" in r),
                "uncovered_centreline_m": tot - cov_len,
                "by_type_veg": {k: {"length_m": v[0], "covered_share": v[1] / v[0] if v[0] else None}
                                for k, v in by_type.items()},
                "delivered_road_keys": len(D), "spurious_keys": len(spurious_keys),
                "road_area_beyond_reach_m2": far.area,
                "iou": "NOT_CHECKED: NVDB has centrelines only; delivered widths are ESTIMATE (lane_width_mm)"},
               rows[:80] + spurious_keys[:40])
