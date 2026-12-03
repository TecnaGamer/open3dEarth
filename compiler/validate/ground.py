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
CHECK_VERSION = "ground_contact@1"
POLICY_FIELDS = ("vertical_sin", "probe_eps_m", "probe_spacing_m", "float_gap_max_m", "sunk_max_m",
                 "pier_top_gap_max_m")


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
    return subs


def _pier_tops(scene, policy, fu, zmax):
    piers = np.flatnonzero(scene.cls == "bridge_pier")
    if not len(piers):
        return sub("pier_tops", NOT_CHECKED, reason="no bridge_pier features")
    above = (scene.tri_level() >= 1) & ~scene.vertical_mask(policy)
    rows, n = [], 0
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
        if gap > policy.pier_top_gap_max_m:
            rows.append(finding(scene.fids[i], gap_to_deck_m=gap, top_m=top))
    return sub("pier_tops", FAIL if rows else PASS, {"piers": n, "failing": len(rows)}, rows)
