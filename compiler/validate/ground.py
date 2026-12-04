"""GROUND_CONTACT check (VAL-1): buildings and piers against the adjacent level-0 ground; pier tops vs decks.

Ground is probed ON the footprint outline (every outline vertex + every probe_spacing_m): level-0 ground triangles
within probe_eps_m in plan, z from each triangle's plane at the probe (the ground partition excludes the footprint,
so its boundary runs along the outline; probing outside would bias the result by offset x slope). Sampled: a ground
dip between probes that is not at an outline vertex can be missed (recorded in the result)."""
from __future__ import annotations

import numpy as np
import shapely

from .coverage import feature_unions
from .policy import PRISMS, WALKABLE
from .report import FAIL, NOT_CHECKED, PASS, finding, loc, sub

CHECK_ID = "ground_contact"
CHECK_VERSION = "ground_contact@3"
POLICY_FIELDS = ("vertical_sin", "probe_eps_m", "probe_spacing_m", "float_gap_max_m", "sunk_max_m",
                 "pier_top_gap_max_m", "step_max_m")


def _probes(foot, policy):
    ring = shapely.segmentize(foot.boundary, policy.probe_spacing_m)
    return shapely.get_coordinates(ring)


def run(scene, policy) -> list:
    fu = feature_unions(scene, policy)
    ground_mask = np.isin(scene.tri_class(), list(WALKABLE) + ["water"]) & (scene.tri_level() == 0) & \
        ~scene.vertical_mask(policy)
    zmin = np.full(len(scene.fids), np.inf)
    zmax = np.full(len(scene.fids), -np.inf)
    np.minimum.at(zmin, scene.S, scene.P[:, :, 2].min(axis=1))
    np.maximum.at(zmax, scene.S, scene.P[:, :, 2].max(axis=1))
    subs = []
    for cls_name, sid in (("building", "buildings"), ("bridge_pier", "piers")):
        items = np.flatnonzero(scene.cls == cls_name)
        if not len(items):
            subs.append(sub(f"{sid}_ground", NOT_CHECKED, reason=f"no {cls_name} features"))
            continue
        rows, stats = [], {"checked": 0, "no_ground_probe": 0, "floating": 0, "sunk": 0, "buried": 0}
        embed = []
        for i in items:
            foot = fu[i]
            if foot.is_empty:
                continue
            pr = _probes(foot, policy)
            pi, ti, z = scene.surfaces_near(pr, policy.probe_eps_m, ground_mask)
            if not len(pi):
                stats["no_ground_probe"] += 1
                continue
            g = np.full(len(pr), -np.inf)
            np.maximum.at(g, pi, z)
            have = np.isfinite(g)
            gmin, gmax = float(g[have].min()), float(g[have].max())
            base, roof = float(zmin[i]), float(zmax[i])
            stats["checked"] += 1
            embed.append(gmax - base)
            flags = []
            if base - gmin > policy.float_gap_max_m:
                flags.append("floating")
            if gmin - base > policy.sunk_max_m:
                flags.append("sunk")
            if gmax >= roof:
                flags.append("buried")
            for fl in flags:
                stats[fl] += 1
            if flags:
                j = int(np.argmin(np.where(have, g, np.inf)))
                rows.append(finding(scene.fids[i], flags=flags, base_m=base, roof_m=roof, ground_min_m=gmin,
                                    ground_max_m=gmax, gap_m=base - gmin, sink_m=gmin - base,
                                    probes=int(len(pr)), probes_with_ground=int(have.sum()), at=loc(*pr[j], gmin)))
        if embed:
            e = np.asarray(embed)
            stats["embed_depth_m_info"] = {"p50": float(np.median(e)), "p90": float(np.percentile(e, 90)),
                                           "max": float(e.max())}
        subs.append(sub(f"{sid}_ground", FAIL if rows else PASS, stats,
                        sorted(rows, key=lambda r: -max(abs(r["gap_m"]), abs(r["sink_m"])))))
    subs.append(_pier_tops(scene, policy, fu, zmax))
    subs.append(_pier_evidence(scene, policy))
    return subs


def pier_bearing(scene, policy):
    """As-built bearing of every bridge_pier (EDGE-1 / M2-R2-07): the flat pier top against the lowest deck surface
    above it, probed at the footprint's representative point and every outline vertex (a planar deck triangle's
    extremes over a convex footprint lie on its outline, DEDUCED; reported as sampled). gap_min = the bearing point
    (lowest deck above the top), gap_max = the widest void over the head. A pier BEARS when gap_min <=
    pier_top_gap_max_m. Basis: 'observed_position' (BGT pijler polygon) or 'inferred_position' (rule). Cached."""
    if "pier_bearing" in scene._cache:
        return scene._cache["pier_bearing"]
    fu = feature_unions(scene, policy)
    zmax = np.full(len(scene.fids), -np.inf)
    np.maximum.at(zmax, scene.S, scene.P[:, :, 2].max(axis=1))
    above = (scene.tri_level() >= 1) & ~scene.vertical_mask(policy)
    out = {}
    for i in np.flatnonzero(scene.cls == "bridge_pier"):
        foot = fu[i]
        if foot.is_empty:
            continue
        geo = foot if foot.geom_type == "Polygon" else max(shapely.get_parts(foot), key=lambda g: g.area)
        pts = np.vstack([shapely.get_coordinates(geo.representative_point()), shapely.get_coordinates(geo.exterior)])
        pi, ti, z = scene.surfaces_at(pts, above)
        top = float(zmax[i])
        a, at = scene.assertions[i], scene.attrs[i]
        src = [k[0] for k in scene.ext[i]] if scene.ext else []
        # position basis = what the SOURCE has (as pier_evidence): a BGT pijler polygon positions the pier even where
        # the release conservatively asserts its footprint INFERRED
        basis = "observed_position" if a.get("position") == "OBSERVED" or (
            "nl.bgt.overbruggingsdeel" in src and at.get("src_type_overbruggingsdeel") == "pijler") else "inferred_position"
        rec = {"top_m": top, "basis": basis, "probes": int(len(pts))}
        k = z >= top - 1e-3
        if not k.any():
            rec.update(gap_min_m=None, gap_max_m=None, bears=False, problem="no deck above the pier")
        else:
            lowest = np.full(len(pts), np.inf)
            np.minimum.at(lowest, pi[k], z[k])
            have = np.isfinite(lowest)
            g = lowest[have] - top
            # bearing point EXACT: every deck triangle above the top, clipped to the footprint; a plane's minimum over
            # the clipped polygon is at one of its vertices (the probes alone can miss an interior deck vertex)
            polys, _ = scene.tri_polys()
            tree, idx = scene.tri_tree()
            cand = idx[tree.query(geo, predicate="intersects")]
            cand = cand[above[cand]]
            gmin = float(g.min())
            if len(cand):
                pieces = shapely.intersection(polys[cand], geo)
                ok = shapely.area(pieces) > 0
                xy, j = shapely.get_coordinates(pieces[ok], return_index=True)
                if len(xy):
                    zz = scene.z_on(cand[ok][j], xy[:, 0], xy[:, 1])
                    zz = zz[zz >= top - 1e-3]
                    if len(zz):
                        gmin = min(gmin, float(zz.min()) - top)
            rec.update(gap_min_m=gmin, gap_max_m=float(g.max()), probes_under_deck=int(have.sum()),
                       gap_max_note="sampled at outline vertices + representative point",
                       bears=bool(gmin <= policy.pier_top_gap_max_m))
        out[int(i)] = rec
    scene._cache["pier_bearing"] = out
    return out


def _pier_tops(scene, policy, fu, zmax):
    piers = np.flatnonzero(scene.cls == "bridge_pier")
    if not len(piers):
        return sub("pier_tops", NOT_CHECKED, reason="no bridge_pier features")
    dg = (scene.meta.get("config") or {}).get("params", {}).get("pier_top_gap_mm")
    declared = dg / 1000.0 if isinstance(dg, (int, float)) else None
    br = pier_bearing(scene, policy)
    rows, gaps, gmax = [], [], []
    for i, r in br.items():
        if r["gap_min_m"] is None:
            rows.append(finding(scene.fids[i], problem=r["problem"], top_m=r["top_m"], basis=r["basis"]))
            continue
        gaps.append(r["gap_min_m"])
        gmax.append(r["gap_max_m"])
        if not r["bears"]:
            rows.append(finding(scene.fids[i], gap_to_deck_m=r["gap_min_m"], gap_max_over_head_m=r["gap_max_m"],
                                top_m=r["top_m"], basis=r["basis"], declared_gap_m=declared,
                                over_declared_m=None if declared is None else r["gap_min_m"] - declared))
    over_decl = [g for g in gaps if declared is not None and g > declared + policy.step_max_m]
    by = {}
    for r in br.values():
        b = by.setdefault(r["basis"], {"piers": 0, "bearing": 0})
        b["piers"] += 1
        b["bearing"] += int(r["bears"])
    meas = {"piers": len(br), "failing": len(rows), "bearing": sum(int(r["bears"]) for r in br.values()),
            "by_basis": by, "declared_construction_gap_m": declared,
            "gap_m": {"min": min(gaps), "p50": float(np.median(gaps)), "max": max(gaps)} if gaps else None,
            "gap_max_over_head_m": {"p50": float(np.median(gmax)), "max": max(gmax)} if gmax else None,
            "over_declared_plus_step_max": len(over_decl),
            "note": "status = as-built bearing: gap at the bearing point <= pier_top_gap_max_m (provisional bearing "
                    "allowance). Physically a support transfers load through contact (bearing / pier head); a void "
                    "between pier top and deck underside is a structural defect of the model, not a construction gap"}
    return sub("pier_tops", FAIL if rows else PASS, meas, rows)


def _pier_evidence(scene, policy):
    """Provenance of pier existence/count/position: features.json assertions + attributes vs what the source can
    support. A pier asserting an OBSERVED footprint must carry a source key of a source that has pier geometry
    (BGT overbruggingsdeel 'pijler'); NVDB Bru has no pier geometry or span count, so NVDB-derived piers must be
    INFERRED and their count is a derived lower bound ceil(Lengde / Lengste spenn) - 1 (DEDUCED)."""
    piers = np.flatnonzero(scene.cls == "bridge_pier")
    if not len(piers):
        return sub("pier_evidence", NOT_CHECKED, reason="no bridge_pier features")
    rows, by_basis = [], {}
    for i in piers:
        a, at = scene.assertions[i], scene.attrs[i]
        src = [k[0] for k in scene.ext[i]]
        basis = "bgt_pijler_polygon" if "nl.bgt.overbruggingsdeel" in src and at.get("src_type_overbruggingsdeel") == "pijler" \
            else ("nvdb_span_rule" if "nvdb_lengste_spenn" in str(at.get("support_rule", "")) else "other")
        by_basis[basis] = by_basis.get(basis, 0) + 1
        obs = [k for k, v in a.items() if v == "OBSERVED"]
        if basis != "bgt_pijler_polygon" and ("footprint" in obs or "position" in obs):
            rows.append(finding(scene.fids[i], problem="OBSERVED footprint/position without a source that has pier "
                                                         "geometry", basis=basis, assertions=a))
    # NVDB rule: derived count per bridge vs placed + reported-not-placed (manifest scene.report.piers)
    rep = (scene.meta.get("scene_report") or {}).get("piers") or []
    per, basis_rec = {}, {}
    for r in rep:
        if r.get("status") == "count_basis":
            basis_rec[str(r.get("bridge"))] = r
            continue
        per.setdefault(str(r.get("bridge")), []).append(r.get("status"))
    bear = pier_bearing(scene, policy)
    bridges = []
    for i in np.flatnonzero(scene.cls == "bridge_structure"):
        at = scene.attrs[i]
        L, sp = at.get("nvdb_lengde_mm"), at.get("nvdb_lengste_spenn_mm")
        if not isinstance(L, (int, float)) or not isinstance(sp, (int, float)) or sp <= 0:
            continue
        key = next((k[1] for k in scene.ext[i] if k[0] == "no.nvdb.bru"), None)
        derived = max(0, int(np.ceil(L / sp)) - 1)
        st = per.get(str(key), [])
        placed = sum(1 for s in st if s == "placed")
        delivered = sum(1 for j in piers if scene.attrs[j].get("nvdb_bridge") == key)
        mine = [j for j in piers if scene.attrs[j].get("nvdb_bridge") == key]
        cb = basis_rec.get(str(key), {})
        lc = cb.get("centreline_length_mm")
        sp_ = cb.get("lengste_spenn_mm", sp)
        bridges.append({"bridge": at.get("nvdb_name"), "key": key,
                        "count_label": "DERIVED lower bound (not observed): ceil(length / Lengste spenn) - 1",
                        "derived_min_supports": derived, "derived_from": "nvdb Lengde field",
                        "derived_min_supports_centreline": (max(0, int(np.ceil(lc / sp_ - 1e-9)) - 1)
                                                            if isinstance(lc, (int, float)) and sp_ else None),
                        "centreline_length_mm": lc, "nvdb_lengde_mm": L,
                        "construction_count_applies_to": "centreline geometry length" if lc else "undeclared",
                        "candidates": cb.get("candidates"), "reported": len(st), "placed": placed,
                        "delivered": delivered, "bearing": sum(1 for j in mine if bear.get(int(j), {}).get("bears")),
                        "not_placed": {s: st.count(s) for s in set(st) if s != "placed"}})
    meas = {"piers": int(len(piers)), "by_basis": by_basis,
            "observed_count_source": "none: NVDB Bru has no pier geometry or span-count field" if by_basis.get("nvdb_span_rule")
            else None,
            "nvdb_bridges": bridges, "nvdb_supports_derived": sum(b["derived_min_supports"] for b in bridges),
            "nvdb_supports_delivered": sum(b["delivered"] for b in bridges),
            "placed_vs_delivered_mismatch": [b["bridge"] for b in bridges if b["placed"] != b["delivered"]],
            "candidates_unaccounted": [b["bridge"] for b in bridges if b["candidates"] is not None and
                                       b["candidates"] != b["reported"]],
            "nvdb_supports_bearing": sum(b["bearing"] for b in bridges)}
    bad = rows or meas["placed_vs_delivered_mismatch"] or meas["candidates_unaccounted"]
    return sub("pier_evidence", FAIL if bad else PASS, meas, rows)
