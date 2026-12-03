"""CONNECTIVITY / DRIVABILITY check (VAL-1, stub scope): drivable-surface graph from traversable joints, isolated
and dead-end elevated components, tunnel ends, drivable grade, NWB link topology (when shipped)."""
from __future__ import annotations

from collections import defaultdict

import numpy as np
import shapely

from . import continuity
from .policy import DRIVABLE
from .report import FAIL, NOT_CHECKED, PASS, finding, loc, sub

CHECK_ID = "connectivity"
CHECK_VERSION = "connectivity@1"
POLICY_FIELDS = ("vertical_sin", "joint_eps_m", "step_max_m", "drivable_grade_max", "boundary_m")


class _UF:
    def __init__(self, n):
        self.p = list(range(n))

    def find(self, x):
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b):
        self.p[self.find(a)] = self.find(b)


def run(scene, policy) -> list:
    subs = []
    drv = np.flatnonzero(np.isin(scene.cls, list(DRIVABLE)))
    if not len(drv):
        return [sub("drivable_graph", NOT_CHECKED, reason="no drivable features")]
    J = continuity.joints(scene, policy)
    isd = np.isin(np.arange(len(scene.fids)), drv)
    trav = [(a, b) for (a, b), j in J.items() if isd[a] and isd[b] and j["min_step_m"] <= policy.step_max_m]
    uf = _UF(len(scene.fids))
    nbr = defaultdict(set)
    for a, b in trav:
        uf.union(a, b)
        nbr[a].add(b)
        nbr[b].add(a)
    up = scene.up_mask(policy)
    from .geometry import area_xy
    farea = np.bincount(scene.S[up], weights=area_xy(scene, np.flatnonzero(up)), minlength=len(scene.fids))
    comps = defaultdict(list)
    for i in drv:
        comps[uf.find(i)].append(i)
    rect = scene.extent_rect().exterior
    vfeat = {}

    def edge_dist(members):
        m = np.isin(scene.S, members)
        if not m.any():
            return np.inf
        v = scene.V[np.unique(scene.T[m])][:, :2]
        return float(shapely.distance(rect, shapely.multipoints(v)))
    comp_rows = []
    total = float(farea[drv].sum())
    for root, mem in comps.items():
        lv = scene.level[mem]
        comp_rows.append({"members": len(mem), "area_m2": float(farea[mem].sum()), "levels": sorted(set(lv.tolist())),
                          "has_ground": bool((lv == 0).any()), "elevated": bool((lv >= 1).any()), "root": root,
                          "fids": [scene.fids[i] for i in mem[:10]]})
    comp_rows.sort(key=lambda r: -r["area_m2"])
    iso = [r for r in comp_rows if r["elevated"] and not r["has_ground"]]
    for r in iso:
        mem = comps[r["root"]]
        r["at_region_boundary"] = edge_dist(mem) <= policy.boundary_m
    subs.append(sub("drivable_graph", FAIL if iso else PASS,
                    {"drivable_features": int(len(drv)), "traversable_joints": len(trav), "components": len(comp_rows),
                     "largest_component_area_share": comp_rows[0]["area_m2"] / total if total > 0 else None,
                     "single_feature_components": sum(1 for r in comp_rows if r["members"] == 1),
                     "isolated_elevated_components": len(iso)},
                    [finding(r["fids"], problem="elevated drivable component with no traversable joint to ground "
                             "level", members=r["members"], area_m2=r["area_m2"], levels=r["levels"],
                             at_region_boundary=r["at_region_boundary"]) for r in iso]))
    # dead ends: elevated drivable clusters (step-free elevated joints) with < 2 traversable joints to ground level
    elev = [i for i in drv if scene.level[i] >= 1]
    ufe = _UF(len(scene.fids))
    for a, b in trav:
        if scene.level[a] >= 1 and scene.level[b] >= 1:
            ufe.union(a, b)
    clus = defaultdict(list)
    for i in elev:
        clus[ufe.find(i)].append(i)
    dead = []
    for root, mem in clus.items():
        exits = {(i, j) for i in mem for j in nbr[i] if scene.level[j] < 1}
        if len(exits) < 2:
            dead.append(finding([scene.fids[i] for i in mem][:20], exits=len(exits), members=len(mem),
                                at_region_boundary=edge_dist(mem) <= policy.boundary_m))
    if elev:
        subs.append(sub("elevated_dead_ends", FAIL if any(not d["at_region_boundary"] for d in dead) else PASS,
                        {"elevated_clusters": len(clus), "with_lt2_exits": len(dead),
                         "of_which_at_region_boundary": sum(1 for d in dead if d["at_region_boundary"])}, dead))
    else:
        subs.append(sub("elevated_dead_ends", NOT_CHECKED, reason="no elevated drivable features"))
    # tunnels: each tunnel_road should reach ground-level drivable surfaces at both ends
    tun = np.flatnonzero(scene.cls == "tunnel_road")
    if len(tun):
        rows = []
        for t in tun:
            exits = [j for j in nbr[t] if scene.cls[j] != "tunnel_road"]
            joints = [J[(min(t, j), max(t, j))] for j in nbr[t]]
            all_j = [(k, J[k]) for k in J if t in k]
            rows.append(finding(scene.fids[t], name=scene.attrs[t].get("nvdb_name"), traversable_exits=len(exits),
                                all_joints=len(all_j), max_joint_step_m=max((j["max_step_m"] for _, j in all_j), default=None),
                                at_region_boundary=edge_dist([t]) <= policy.boundary_m,
                                ok=len(exits) >= 2 or (len(exits) >= 1 and edge_dist([t]) <= policy.boundary_m)))
            del joints
        bad = [r for r in rows if not r["ok"]]
        subs.append(sub("tunnel_ends", FAIL if bad else PASS, {"tunnel_roads": len(rows), "failing": len(bad)}, rows))
    else:
        subs.append(sub("tunnel_ends", NOT_CHECKED, reason="no tunnel_road features"))
    # drivable grade per triangle
    a, b, _ = scene.planes()
    t = np.flatnonzero(up & isd[scene.S])
    g = np.hypot(a[t], b[t])
    over = g > policy.drivable_grade_max
    ar = area_xy(scene, t)
    rows = []
    if over.any():
        for i in np.unique(scene.S[t[over]]):
            k = scene.S[t] == i
            j = t[k][np.argmax(g[k])]
            rows.append(finding(scene.fids[i], cls=scene.cls[i], max_grade=float(g[k].max()),
                                area_over_m2=float(ar[k & over].sum()), area_m2=float(ar[k].sum()),
                                at=loc(*scene.P[j].mean(axis=0))))
    rows.sort(key=lambda r: -r["area_over_m2"])
    subs.append(sub("drivable_slope", FAIL if rows else PASS,
                    {"drivable_area_m2": float(ar.sum()), "area_over_limit_m2": float(ar[over].sum()),
                     "max_grade": float(g.max()) if len(g) else None,
                     "p99_grade_area_weighted": _wq(g, ar, 0.99), "features_over_limit": len(rows),
                     "note": "surface slope = |gradient| per triangle (longitudinal grade + cross-fall); "
                             "longitudinal grade needs a travel direction (centreline), not shipped for Bergen"}, rows))
    subs.append(_nwb(scene, policy))
    subs.append(sub("lane_drivability", NOT_CHECKED, reason="no lane geometry or lane topology in the release"))
    return subs


def _wq(v, w, q):
    if not len(v):
        return None
    o = np.argsort(v)
    c = np.cumsum(w[o])
    return float(v[o][min(np.searchsorted(c, q * c[-1]), len(v) - 1)])


def _nwb(scene, policy):
    lines = {fid: L for fid, L in scene.lines.items()}
    fidx = {f: i for i, f in enumerate(scene.fids)}
    ids = [(fid, scene.attrs[fidx[fid]].get("src_jte_id_beg"), scene.attrs[fidx[fid]].get("src_jte_id_end"))
           for fid in lines]
    ids = [x for x in ids if x[1] not in (None, "") and x[2] not in (None, "")]
    if not ids:
        return sub("network_topology", NOT_CHECKED, reason="no source link topology (NWB junction ids) in the release; "
                   "NVDB link topology is not shipped for Bergen")
    nodes = sorted({str(x) for _, a, b in ids for x in (a, b)})
    ni = {n: k for k, n in enumerate(nodes)}
    uf = _UF(len(nodes))
    deg = np.zeros(len(nodes), int)
    end_xy = {}
    for fid, a, b in ids:
        uf.union(ni[str(a)], ni[str(b)])
        deg[ni[str(a)]] += 1
        deg[ni[str(b)]] += 1
        L = lines[fid]
        end_xy.setdefault(ni[str(a)], L[0])
        end_xy.setdefault(ni[str(b)], L[-1])
    comps = defaultdict(int)
    for k in range(len(nodes)):
        comps[uf.find(k)] += 1
    rect = scene.extent_rect().exterior
    dead = [k for k in range(len(nodes)) if deg[k] == 1]
    internal = [k for k in dead if shapely.distance(rect, shapely.Point(end_xy[k][:2])) > policy.boundary_m]
    return sub("network_topology", NOT_CHECKED,
               {"links": len(ids), "junctions": len(nodes), "components": len(comps), "dead_ends": len(dead),
                "internal_dead_ends": len(internal),
                "internal_dead_end_locations": [loc(*end_xy[k]) for k in internal[:50]]},
               reason="measured only: no declared policy for source-network dead ends (cul-de-sacs and region cuts "
                      "are legitimate); links are NWB wegvakken clipped to the region")
