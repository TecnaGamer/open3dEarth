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
CHECK_VERSION = "ground_contact@2"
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


def _pier_tops(scene, policy, fu, zmax):
    piers = np.flatnonzero(scene.cls == "bridge_pier")
    if not len(piers):
        return sub("pier_tops", NOT_CHECKED, reason="no bridge_pier features")
    above = (scene.tri_level() >= 1) & ~scene.vertical_mask(policy)
    rows, n, gaps = [], 0, []
    dg = (scene.meta.get("config") or {}).get("params", {}).get("pier_top_gap_mm")
    declared = dg / 1000.0 if isinstance(dg, (int, float)) else None
    for i in piers:
        foot = fu[i]
        if foot.is_empty:
            continue
        pts = np.vstack([shapely.get_coordinates(foot.representative_point()), shapely.get_coordinates(foot.exterior)])
        pi, ti, z = scene.surfaces_at(pts, above)
        top = float(zmax[i])
        z_above = z[z >= top - 1e-3]
        n += 1
        if not len(z_above):
            rows.append(finding(scene.fids[i], problem="no deck above the pier", top_m=top))
            continue
        gap = float(z_above.min() - top)
        gaps.append(gap)
        if gap > policy.pier_top_gap_max_m:
            rows.append(finding(scene.fids[i], gap_to_deck_m=gap, top_m=top,
                                declared_gap_m=declared, over_declared_m=None if declared is None else gap - declared))
    over_decl = [g for g in gaps if declared is not None and g > declared + policy.step_max_m]
    meas = {"piers": n, "failing": len(rows), "declared_construction_gap_m": declared,
            "gap_m": {"min": min(gaps), "p50": float(np.median(gaps)), "max": max(gaps)} if gaps else None,
            "over_declared_plus_step_max": len(over_decl),
            "note": "status = physical policy pier_top_gap_max_m (provisional); the release declares its own "
                    "construction gap (config.params.pier_top_gap_mm), compared here as consistency only"}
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
    per = {}
    for r in rep:
        per.setdefault(str(r.get("bridge")), []).append(r.get("status"))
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
        bridges.append({"bridge": at.get("nvdb_name"), "key": key, "derived_min_supports": derived,
                        "reported": len(st), "placed": placed, "delivered": delivered,
                        "not_placed": {s: st.count(s) for s in set(st) if s != "placed"}})
    meas = {"piers": int(len(piers)), "by_basis": by_basis,
            "observed_count_source": "none: NVDB Bru has no pier geometry or span-count field" if by_basis.get("nvdb_span_rule")
            else None,
            "nvdb_bridges": bridges, "nvdb_supports_derived": sum(b["derived_min_supports"] for b in bridges),
            "nvdb_supports_delivered": sum(b["delivered"] for b in bridges),
            "placed_vs_delivered_mismatch": [b["bridge"] for b in bridges if b["placed"] != b["delivered"]]}
    bad = rows or meas["placed_vs_delivered_mismatch"]
    return sub("pier_evidence", FAIL if bad else PASS, meas, rows)
