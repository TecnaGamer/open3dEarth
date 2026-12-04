"""CONTINUITY check (VAL-1): steps and grade breaks where walkable surfaces meet in plan, bridge ends, tunnel
portals, free-edge gaps of elevated surfaces, and the NWB centreline profile.

Joint = boundary segments of two different walkable features coincident in plan (distance <= joint_eps_m). Both
sides are sampled at every boundary vertex and at every boundary-edge midpoint. Along two plan-coincident boundary
edges z is linear on each, so the maximum |dz| of a joint is attained at a vertex of one side: the vertex samples of
both sides make the reported max step exact (up to float), not sampled (DEDUCED)."""
from __future__ import annotations

import numpy as np
import shapely

from . import mesh
from .policy import DRIVABLE, LINE_CLASSES, TRAVEL, WALKABLE
from .report import FAIL, NOT_CHECKED, PASS, finding, loc, sub

CHECK_ID = "continuity"
CHECK_VERSION = "continuity@3"            # @2 (M3-T3): same-level occlusion; kerb joint kind
POLICY_FIELDS = ("vertical_sin", "passage_clearance_m", "joint_eps_m", "joint_occlusion_m", "gap_radius_m", "gap_dz_m", "step_max_m", "walk_step_max_m",
                 "grade_break_max", "centreline_offset_max_m", "drivable_grade_max")


def _boundary(scene, policy):
    if "bnd" not in scene._cache:
        walk = np.isin(scene.tri_class(), list(WALKABLE)) & scene.up_mask(policy)
        f, tri, A, B = mesh.boundary_segments(scene, np.flatnonzero(walk))
        scene._cache["bnd"] = (f, tri, A, B)
    return scene._cache["bnd"]


def _project(P, A, B):
    d = B[:, :2] - A[:, :2]
    L2 = (d ** 2).sum(axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        t = np.where(L2 > 0, ((P[:, :2] - A[:, :2]) * d).sum(axis=1) / L2, 0.0)
    t = np.clip(t, 0.0, 1.0)
    Q = A + t[:, None] * (B - A)
    return Q, np.hypot(*(P[:, :2] - Q[:, :2]).T)


def _outward(A, B):
    d = B[:, :2] - A[:, :2]
    ln = np.maximum(np.hypot(d[:, 0], d[:, 1]), 1e-12)
    return np.column_stack([d[:, 1], -d[:, 0]]) / ln[:, None]


def _gradient(scene, tri):
    a, b, _ = scene.planes()
    return np.column_stack([a[tri], b[tri]])


def samples(scene, policy):
    """Boundary samples (vertex + midpoint of each boundary edge) and their best partner on each other feature."""
    if "joint_samples" in scene._cache:
        return scene._cache["joint_samples"]
    f, tri, A, B = _boundary(scene, policy)
    k = len(f)
    P = np.concatenate([A, 0.5 * (A + B)])
    seg = np.concatenate([np.arange(k), np.arange(k)])
    is_mid = np.r_[np.zeros(k, bool), np.ones(k, bool)]
    lines = shapely.linestrings(np.stack([A[:, :2], B[:, :2]], axis=1)) if k else np.zeros(0, object)
    tree = shapely.STRtree(lines)
    si, sj = tree.query(shapely.points(P[:, :2]), predicate="dwithin", distance=policy.joint_eps_m) if k else \
        (np.zeros(0, int), np.zeros(0, int))
    keep = f[seg[si]] != f[sj]
    si, sj = si[keep], sj[keep]
    # a joint needs the two surfaces on OPPOSITE sides of the shared boundary (outward normals antiparallel);
    # same-side coincidence is a stacked edge (e.g. a bore below a terrain boundary), not adjacency
    oa, ob = _outward(A[seg[si]], B[seg[si]]), _outward(A[sj], B[sj])
    keep = (oa * ob).sum(axis=1) < -0.5
    # underground features meet only drivable surfaces (portals); never terrain/buildings at grade
    lv, cl = scene.level, scene.cls
    fa_, fb_ = f[seg[si]], f[sj]
    under = (lv[fa_] < 0) | (lv[fb_] < 0)
    # ... and only through a declared portal approach (z_rule names the portal) or another underground surface
    portal = np.array(["portal" in str(a.get("z_rule", "")) for a in scene.attrs] + [False], bool)
    drv = (np.minimum(lv[fa_], lv[fb_]) < 0) & ((lv[fa_] < 0) & (lv[fb_] < 0) | portal[fa_] | portal[fb_])
    drv &= np.isin(cl[fa_], list(DRIVABLE)) & np.isin(cl[fb_], list(DRIVABLE))
    excluded = {"same_side": int((~keep).sum()), "underground_not_portal": int((keep & under & ~drv).sum())}
    keep &= ~under | drv
    si, sj = si[keep], sj[keep]
    Q, d = _project(P[si], A[sj], B[sj])
    # one partner per (sample, partner feature): the nearest segment
    key = si.astype(np.int64) * (len(scene.fids) + 1) + f[sj]
    order = np.lexsort((d, key))
    first = np.r_[True, key[order][1:] != key[order][:-1]] if len(order) else np.zeros(0, bool)
    o = order[first]
    si, sj, Q, d = si[o], sj[o], Q[o], d[o]
    # M3-T3 adjacency (continuity@2): a partner boundary lying more than joint_occlusion_m beyond the NEAREST partner
    # boundary of the SAME level is not adjacent: the nearer same-level feature's face lies between them (one level is
    # a planar partition, so the nearer feature cannot overlap the farther one in plan). Without this, two boundaries
    # 1-20 mm apart across a conforming sliver were paired and dz = slope x plan offset read as a step (M3-T2 suspicion,
    # LOCAL-MEASURED 0.104 m Rotterdam walkable / 0.071 m Bergen road_road; true seams were <= 0.015 m). The sliver's
    # own joints with both sides (d ~ 0) are kept and judged; stacked features of other levels never occlude.
    if len(si):
        lvp = scene.level[f[sj]]
        _, li = np.unique(lvp, return_inverse=True)
        lk = si.astype(np.int64) * (int(li.max()) + 1) + li
        dmin = np.full(int(lk.max()) + 1, np.inf)
        np.minimum.at(dmin, lk, d)
        vis = d <= dmin[lk] + policy.joint_occlusion_m
        excluded["occluded_same_level"] = int((~vis).sum())
        si, sj, Q, d = si[vis], sj[vis], Q[vis], d[vis]
    else:
        excluded["occluded_same_level"] = 0
    res = {"P": P, "seg": seg, "is_mid": is_mid, "f": f, "tri": tri, "A": A, "B": B, "tree": tree,
           "si": si, "sj": sj, "dz": P[si, 2] - Q[:, 2], "d": d, "Q": Q, "excluded": excluded}
    scene._cache["joint_samples"] = res
    return res


def joints(scene, policy):
    """Per unordered feature pair: max |dz| (+ location), joint length, max grade break (midpoints)."""
    if "joints" in scene._cache:
        return scene._cache["joints"]
    s = samples(scene, policy)
    f, seg, si, sj = s["f"], s["seg"], s["si"], s["sj"]
    fa, fb = f[seg[si]], f[sj]
    lo, hi = np.minimum(fa, fb), np.maximum(fa, fb)
    adz = np.abs(s["dz"])
    A, B = s["A"], s["B"]
    seglen = np.hypot(*(B[:, :2] - A[:, :2]).T)
    # grade break at midpoint samples: outward normal of the sample's own edge (up-facing CCW: interior on the left)
    mid = s["is_mid"][si]
    ea = seg[si]
    dvec = B[ea, :2] - A[ea, :2]
    with np.errstate(invalid="ignore", divide="ignore"):
        out = np.column_stack([dvec[:, 1], -dvec[:, 0]]) / np.maximum(seglen[ea], 1e-12)[:, None]
    ga = (_gradient(scene, s["tri"][ea]) * out).sum(axis=1)
    gb = (_gradient(scene, s["tri"][sj]) * out).sum(axis=1)
    gbreak = np.where(mid, np.abs(gb - ga), np.nan)
    J = {}
    order = np.lexsort((hi, lo))
    keys = np.column_stack([lo, hi])[order]
    bounds = np.flatnonzero(np.r_[True, np.any(keys[1:] != keys[:-1], axis=1), True]) if len(order) else [0]
    for b0, b1 in zip(bounds[:-1], bounds[1:]):
        idx = order[b0:b1]
        a, b = int(lo[idx[0]]), int(hi[idx[0]])
        if not mid[idx].any():                  # vertex-only contact (boundaries cross or touch): not a joint
            continue
        j = idx[np.argmax(adz[idx])]
        P = s["P"][si[j]]
        mids = idx[mid[idx]]
        la = seglen[ea[mids][fa[mids] == a]].sum()
        lb = seglen[ea[mids][fa[mids] == b]].sum()
        small = mids[adz[mids] <= policy.step_max_m]
        J[(a, b)] = {"max_step_m": float(adz[j]), "at": loc(*P), "length_m": float(max(la, lb)),
                     "min_step_m": float(adz[idx].min()),
                     "max_grade_break": float(np.nanmax(gbreak[small])) if len(small) else None,
                     "n_samples": int(len(idx))}
    scene._cache["joints"] = J
    return J


def joint_kind(scene, a, b):
    la, lb = scene.level[a], scene.level[b]
    ca, cb = scene.cls[a], scene.cls[b]
    if "tunnel_road" in (ca, cb) or min(la, lb) < 0:
        return "portal"
    if any("portal" in str(scene.attrs[i].get("z_rule", "")) for i in (a, b)):
        return "portal_cut_edge"
    travel = ca in TRAVEL and cb in TRAVEL
    if (la >= 1) != (lb >= 1):
        return "bridge_end" if travel else "elevated_edge"
    if la >= 1 and lb >= 1:
        return "elevated_internal" if travel else "elevated_edge"
    if ca in DRIVABLE and cb in DRIVABLE:
        return "road_road"
    if (ca in DRIVABLE) != (cb in DRIVABLE):
        return "kerb"           # M3-T3 / decision P: drivable | walkable-only at grade: flush or an explicit kerb
    return "walkable"


def _clusters(scene, J, policy):
    """Elevated features joined by joints with step <= step_max (one deck structure per cluster)."""
    n = len(scene.fids)
    parent = np.arange(n)

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for (a, b), j in J.items():
        if scene.level[a] >= 1 and scene.level[b] >= 1 and j["min_step_m"] <= policy.step_max_m and \
                scene.cls[a] in TRAVEL and scene.cls[b] in TRAVEL:
            parent[find(a)] = find(b)
    return np.array([find(i) for i in range(n)])


def run(scene, policy) -> list:
    subs = []
    J = joints(scene, policy)
    kinds = {k: joint_kind(scene, *k) for k in J}
    cat = {"bridge_end": [], "portal": [], "road_road": [], "walkable": [], "kerb": [], "elevated_internal": [],
           "portal_cut_edge": [], "elevated_edge": []}
    for k, j in J.items():
        a, b = k
        cat[kinds[k]].append(finding([scene.fids[a], scene.fids[b]], classes=[scene.cls[a], scene.cls[b]],
                                     levels=[int(scene.level[a]), int(scene.level[b])], **j))
    limits = {"bridge_end": policy.step_max_m, "portal": policy.step_max_m, "road_road": policy.step_max_m,
              "elevated_internal": policy.step_max_m, "walkable": policy.walk_step_max_m, "kerb": policy.walk_step_max_m}
    # kerb joints (drivable | walkable): a step <= walk_step_max_m is a kerb; whether it is closed by a vertical face is
    # wall_closure's job (step_edge); grade breaks are not judged across a kerb (as for walkable joints)
    for name in ("bridge_end", "portal", "road_road", "elevated_internal", "walkable", "kerb"):
        rows = sorted(cat[name], key=lambda r: -r["max_step_m"])
        passage = []
        if name in ("bridge_end", "elevated_internal"):
            # min step >= passage clearance: overpass edge or floating end, decided per cluster (bridge_ends)
            passage = [r for r in rows if r["min_step_m"] >= policy.passage_clearance_m]
            rows = [r for r in rows if r["min_step_m"] < policy.passage_clearance_m]
        bad = [r for r in rows if r["max_step_m"] > limits[name]]
        gb = [r for r in rows if r["max_grade_break"] is not None and r["max_grade_break"] > policy.grade_break_max
              and name not in ("walkable", "kerb")]
        meas = {"joints": len(rows), "joints_over_step": len(bad), "max_step_m": rows[0]["max_step_m"] if rows else None,
                "step_limit_m": limits[name], "joints_over_grade_break": len(gb),
                "max_grade_break": max((r["max_grade_break"] for r in rows if r["max_grade_break"] is not None),
                                       default=None)}
        if name in ("bridge_end", "elevated_internal"):
            meas["joints_ge_passage_clearance"] = len(passage)
        if not rows:
            subs.append(sub(f"{name}_steps", NOT_CHECKED, meas, reason=f"no {name} joints in this release"))
        else:
            subs.append(sub(f"{name}_steps", FAIL if (bad or gb) else PASS, meas, bad + [r for r in gb if r not in bad]))
    subs.append(sub("joint_census", PASS, {"joints": len(J), "by_kind": {k: len(v) for k, v in cat.items()},
                                          "excluded_matches": samples(scene, policy)["excluded"]}))
    rows = sorted(cat["elevated_edge"], key=lambda r: -r["max_step_m"])
    subs.append(sub("elevated_edge_steps", NOT_CHECKED,
                    {"joints": len(rows), "max_step_m": rows[0]["max_step_m"] if rows else None}, rows[:50],
                    reason="measured only: an elevated surface abutting a non-travel surface in plan (terrain, "
                           "structure) is an overpass side, a wall or an open edge; needs a wall-closure test"))
    rows = sorted(cat["portal_cut_edge"], key=lambda r: -r["max_step_m"])
    subs.append(sub("portal_cut_edge_steps", NOT_CHECKED,
                    {"joints": len(rows), "max_step_m": rows[0]["max_step_m"] if rows else None}, rows,
                    reason="measured only: steps along the sides of a portal cut are walls or open gaps; deciding needs "
                           "a wall-closure test (planned increment)"))
    # per elevated cluster ("bridge"): end steps and free-edge gaps
    subs.append(_bridge_ends(scene, policy, J, kinds))
    subs.append(_centrelines(scene, policy))
    return subs


def _bridge_ends(scene, policy, J, kinds):
    elev = np.flatnonzero((scene.level >= 1) & np.isin(scene.cls, list(TRAVEL)))
    if not len(elev):
        return sub("bridge_ends", NOT_CHECKED, reason="no elevated travel surfaces")
    cl = _clusters(scene, J, policy)
    s = samples(scene, policy)
    f, seg = s["f"], s["seg"]
    matched = np.zeros(len(s["P"]), bool)
    matched[s["si"]] = True
    free = np.flatnonzero(~matched & (scene.level[f[seg]] >= 1))
    gaps = {}
    if len(free):
        P = s["P"][free]
        gi, gj = s["tree"].query(shapely.points(P[:, :2]), predicate="dwithin", distance=policy.gap_radius_m)
        other = f[gj] != f[seg[free[gi]]]
        gi, gj = gi[other], gj[other]
        Q, d = _project(P[gi], s["A"][gj], s["B"][gj])
        dz = P[gi, 2] - Q[:, 2]
        ok = (d > policy.joint_eps_m) & (np.abs(dz) < policy.gap_dz_m) & (cl[f[gj]] != cl[f[seg[free[gi]]]])
        touching = {}                       # a gap is a near miss to a feature the cluster does NOT touch
        for (a, b) in J:
            touching.setdefault(cl[a], set()).add(b)
            touching.setdefault(cl[b], set()).add(a)
        for g, j, dd, z in zip(gi[ok], gj[ok], d[ok], dz[ok]):
            c = cl[f[seg[free[g]]]]
            if int(f[j]) in touching.get(c, ()):
                continue
            r = gaps.setdefault(c, {"n": 0, "max_gap_m": 0.0, "min_gap_m": np.inf, "at": None, "partners": set()})
            r["n"] += 1
            r["partners"].add(int(f[j]))
            if dd < r["min_gap_m"]:
                r["min_gap_m"], r["at"], r["dz_m"] = float(dd), loc(*P[g]), float(z)
            r["max_gap_m"] = max(r["max_gap_m"], float(dd))
    rect = scene.extent_rect().exterior
    rows = []
    for c in sorted(set(cl[elev].tolist())):
        members = elev[cl[elev] == c]
        ends = [(k, J[k]) for k in J if kinds[k] == "bridge_end" and (cl[k[0]] == c or cl[k[1]] == c)]
        steps = [j["max_step_m"] for _, j in ends]
        mins = [j["min_step_m"] for _, j in ends]
        traversable = sum(1 for m_ in mins if m_ <= policy.step_max_m)
        landing = [j["max_step_m"] for _, j in ends
                   if j["min_step_m"] < policy.passage_clearance_m and j["max_step_m"] > policy.step_max_m]
        floating = traversable == 0
        vmask = np.isin(scene.S, members)
        verts = scene.V[np.unique(scene.T[vmask])] if vmask.any() else np.zeros((0, 3))
        edge_d = float(shapely.distance(rect, shapely.multipoints(verts[:, :2]))) if len(verts) else np.inf
        g = gaps.get(c)
        r = finding([scene.fids[i] for i in members][:20], classes=sorted({str(scene.cls[i]) for i in members}),
                    n_features=int(len(members)), end_joints=len(ends),
                    min_end_step_m=min(mins) if mins else None, traversable_end_joints=traversable,
                    landing_steps_m=sorted(landing, reverse=True)[:12], floating=floating,
                    end_steps_m=sorted(steps, reverse=True)[:12], max_end_step_m=max(steps) if steps else None,
                    gap=None if g is None else {"samples": g["n"], "min_gap_m": g["min_gap_m"], "max_gap_m": g["max_gap_m"],
                                                "dz_m": g["dz_m"], "at": g["at"],
                                                "partners": [scene.fids[p] for p in sorted(g["partners"])][:8]},
                    at_region_boundary=bool(edge_d <= policy.boundary_m),
                    status=FAIL if (landing or g is not None or floating) else PASS)
        rows.append(r)
    bad = [r for r in rows if r["status"] == FAIL]
    meas = {"elevated_clusters": len(rows), "clusters_failing": len(bad),
            "clusters_with_landing_step": sum(1 for r in rows if r["landing_steps_m"]),
            "floating_clusters": sum(1 for r in rows if r["floating"]),
            "floating_min_end_step_m": sorted((round(r["min_end_step_m"], 3) for r in rows
                                              if r["floating"] and r["min_end_step_m"] is not None), reverse=True)[:20],
            "clusters_with_gap": sum(1 for r in rows if r["gap"] is not None),
            "clusters_without_end_joint": sum(1 for r in rows if not r["end_joints"]),
            "max_end_step_m": max((r["max_end_step_m"] for r in rows if r["max_end_step_m"] is not None), default=None)}
    return sub("bridge_ends", FAIL if bad else PASS, meas, sorted(rows, key=lambda r: -(r["max_end_step_m"] or 0)))


def _centrelines(scene, policy):
    # M3-T3 (continuity@3): centrelines are selected by semantic class (policy LINE_CLASSES), not by "zero triangles"
    # (M3-V2 ships benches / signs as VISUAL-ONLY 2-vertex line features)
    cls_of = dict(zip(scene.fids, scene.cls))
    cl_lines = {k: v for k, v in scene.lines.items() if cls_of.get(k) in LINE_CLASSES}
    if not cl_lines:
        return sub("centreline_profile", NOT_CHECKED, reason="no centreline geometry in the release (Bergen ships "
                   "NVDB-derived road polygons only)", measured={"line_features_other_classes": len(scene.lines)})
    walk = np.isin(scene.tri_class(), list(WALKABLE)) & scene.up_mask(policy)
    rows, n_off, n_none, worst_g, worst_b = [], 0, 0, 0.0, 0.0
    for fid, L in sorted(cl_lines.items()):
        if len(L) < 2:
            continue
        P = np.concatenate([L, 0.5 * (L[1:] + L[:-1])])
        pi, ti, z = scene.surfaces_at(P[:, :2], walk)
        off = np.full(len(P), np.inf)
        if len(pi):
            np.minimum.at(off, pi, np.abs(P[pi, 2] - z))
        none = ~np.isfinite(off)
        dxy = np.hypot(*(L[1:, :2] - L[:-1, :2]).T)
        with np.errstate(invalid="ignore", divide="ignore"):
            g = np.where(dxy > 0, (L[1:, 2] - L[:-1, 2]) / dxy, 0.0)
        br = np.abs(np.diff(g)) if len(g) > 1 else np.zeros(0)
        mo = float(off[~none].max()) if (~none).any() else None
        worst_g, worst_b = max(worst_g, float(np.abs(g).max())), max(worst_b, float(br.max()) if len(br) else 0.0)
        bad_off = mo is not None and mo > policy.centreline_offset_max_m
        n_off += int(bad_off)
        n_none += int(none.any())
        if bad_off or none.any() or np.abs(g).max() > policy.drivable_grade_max or (len(br) and br.max() > policy.grade_break_max):
            j = int(np.argmax(np.where(none, np.inf, off))) if len(off) else 0
            rows.append(finding(fid, max_offset_m=mo, samples_without_surface=int(none.sum()), samples=int(len(P)),
                                max_grade=float(np.abs(g).max()), max_grade_break=float(br.max()) if len(br) else 0.0,
                                at=loc(*P[j])))
    meas = {"centrelines": len(cl_lines), "line_features_other_classes": len(scene.lines) - len(cl_lines),
            "lines_failing": len(rows), "lines_offset_over_limit": n_off,
            "lines_with_samples_off_surface": n_none, "max_grade": worst_g, "max_grade_break": worst_b}
    return sub("centreline_profile", FAIL if rows else PASS, meas, sorted(rows, key=lambda r: -(r["max_offset_m"] or 1e9)))
