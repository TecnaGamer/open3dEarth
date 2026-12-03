"""GEOMETRY check: validity of the delivered meshes (VAL-1)."""
from __future__ import annotations

import numpy as np
import shapely

from . import mesh
from .policy import PRISMS, UP_FACING
from .report import FAIL, NOT_CHECKED, PASS, finding, loc, sub

CHECK_ID = "geometry"
CHECK_VERSION = "geometry@1"
EARTH_R_M = 6_371_000.0
POLICY_FIELDS = ("vertical_sin", "tiny_area_m2", "visual_max_error_m", "prism_base_tol_m", "t_junction_tol_m",
                 "self_overlap_floor_m2")


def _per_feature(scene, mask_tri, extra=None):
    """Findings for features owning any triangle in mask_tri (counts per feature)."""
    tm = np.flatnonzero(mask_tri)
    c = np.bincount(scene.S[tm], minlength=len(scene.fids))
    fu, first = np.unique(scene.S[tm], return_index=True)
    out = []
    for i, j in zip(fu, first):
        t = tm[j]
        p = scene.P[t].mean(axis=0) if np.all(np.isfinite(scene.P[t])) else [np.nan] * 3
        out.append(finding(scene.fids[i], cls=scene.cls[i], count=int(c[i]), at=loc(*p), **(extra or {})))
    return out


def run(scene, policy) -> list:
    subs = []
    n_f = len(scene.fids)
    m = len(scene.T)
    # finite + index range
    bad_v = ~np.all(np.isfinite(scene.V), axis=1) if len(scene.V) else np.zeros(0, bool)
    bad_idx = (scene.T < 0) | (scene.T >= len(scene.V))
    bad_s = scene.S < 0
    if bad_idx.any() or bad_s.any():
        subs.append(sub("index_range", FAIL, {"bad_index_triangles": int(bad_idx.any(axis=1).sum()),
                                              "unknown_surface_triangles": int(bad_s.sum())}))
        return subs                                        # nothing else is meaningful
    subs.append(sub("index_range", PASS, {"triangles": m, "vertices": len(scene.V)}))
    bad_t = bad_v[scene.T].any(axis=1) if m else np.zeros(0, bool)
    subs.append(sub("finite", FAIL if bad_v.any() else PASS, {"nonfinite_vertices": int(bad_v.sum())},
                    _per_feature(scene, bad_t) if bad_t.any() else []))
    ok = ~bad_t
    area = scene.area
    zero = ok & (area == 0)
    tiny = ok & (area > 0) & (area < policy.tiny_area_m2)
    subs.append(sub("degenerate", FAIL if zero.any() else PASS,
                    {"zero_area_triangles": int(zero.sum()), "tiny_area_triangles_info": int(tiny.sum())},
                    _per_feature(scene, zero)))
    # duplicates, manifoldness, orientation (welded by exact coordinates, per feature)
    cid, _ = mesh.weld(scene)
    tri_ok = np.flatnonzero(ok & ~zero)
    C = np.sort(cid[scene.T[tri_ok]], axis=1)
    key = np.column_stack([scene.S[tri_ok], C])
    _, first, cnt = np.unique(key, axis=0, return_index=True, return_counts=True)
    dup = np.zeros(m, bool)
    dup_rows = np.setdiff1d(np.arange(len(tri_ok)), first)
    dup[tri_ok[dup_rows]] = True
    subs.append(sub("duplicate_triangles", FAIL if dup.any() else PASS, {"duplicates": int(dup.sum())},
                    _per_feature(scene, dup)))
    e = mesh.edges(scene, tri_ok)
    nonman = e["count"] > 2
    flip = (e["count"] == 2) & (e["signsum"] != 0)

    def edge_findings(sel, what):
        es = np.flatnonzero(sel)
        c = np.bincount(e["f"][es], minlength=n_f)
        fu, first = np.unique(e["f"][es], return_index=True)
        out = []
        for i, j in zip(fu, es[first]):
            p = scene.P[e["tri"][j]].mean(axis=0)
            out.append(finding(scene.fids[i], cls=scene.cls[i], **{what: int(c[i])}, at=loc(*p)))
        return out
    subs.append(sub("manifold_edges", FAIL if nonman.any() else PASS, {"nonmanifold_edges": int(nonman.sum())},
                    edge_findings(nonman, "nonmanifold_edges")))
    subs.append(sub("orientation_consistency", FAIL if flip.any() else PASS,
                    {"inconsistent_edges": int(flip.sum())}, edge_findings(flip, "inconsistent_edges")))
    # inverted normals
    vert = scene.vertical_mask(policy)
    nz = scene.normal[:, 2]
    tcls = scene.tri_class()
    upcls = np.isin(tcls, list(UP_FACING))
    prism_t = np.isin(tcls, list(PRISMS))
    inv_open = ok & ~vert & upcls & (nz < 0)
    inv_roof = ok & ~vert & prism_t & (nz < 0)
    inv_find = _per_feature(scene, inv_open | inv_roof)
    # prisms: signed volume with an implicit cap at the feature base (base contributes 0): sum (zbar - z0) * A_xy
    vol_bad = []
    zbar = scene.P[:, :, 2].mean(axis=1)
    okt = np.flatnonzero(ok)
    so = okt[np.argsort(scene.S[okt], kind="stable")]
    sb = np.searchsorted(scene.S[so], np.arange(n_f + 1))
    for i in np.flatnonzero(np.isin(scene.cls, list(PRISMS))):
        t = so[sb[i]:sb[i + 1]]
        if not len(t):
            continue
        z0 = scene.P[t, :, 2].min()
        vol = float(np.sum((zbar[t] - z0) * 0.5 * nz[t]))
        if not vol > 0:
            vol_bad.append(finding(scene.fids[i], cls=scene.cls[i], signed_volume_m3=vol,
                                   at=loc(*scene.P[t].reshape(-1, 3).mean(axis=0))))
    subs.append(sub("inverted_normals", FAIL if (inv_find or vol_bad) else PASS,
                    {"down_facing_open_surface_tris": int(inv_open.sum()), "down_facing_roof_tris": int(inv_roof.sum()),
                     "prisms_nonpositive_volume": len(vol_bad)}, inv_find + vol_bad))
    # prisms open only at the base
    bnd = e["count"] == 1
    pb = bnd & np.isin(scene.cls[e["f"]], list(PRISMS))
    # heights for the base test: ENU z + spherical curvature correction r^2 / 2R (a level base in the working CRS
    # drops ~r*dr/R across a footprint in ENU: ~7 mm over 100 m at 470 m from the origin; LOCAL-MEASURED on Bergen)
    hz = scene.V[:, 2] + (scene.V[:, 0] ** 2 + scene.V[:, 1] ** 2) / (2.0 * EARTH_R_M)
    zmin_f = np.full(n_f, np.inf)
    np.minimum.at(zmin_f, scene.S[tri_ok], hz[scene.T[tri_ok]].min(axis=1))
    # e["u"]/e["v"] are canonical ids; map back to a representative vertex for z
    zu = zv = np.zeros(0)
    rep = np.zeros(int(cid.max()) + 1 if len(cid) else 0, np.int64)
    if len(cid):
        rep[cid] = np.arange(len(cid))
        zu, zv = hz[rep[e["u"]]], hz[rep[e["v"]]]
    above = pb & ((np.maximum(zu, zv) - zmin_f[e["f"]]) > policy.prism_base_tol_m)
    # T-junctions: a boundary edge lying on another boundary edge of the same feature (3D, <= t_junction_tol_m) is a
    # topological crack without a geometric gap; only the rest is an open hole
    tj = np.zeros(len(above), bool)
    ai = np.flatnonzero(above)
    if len(ai):
        A3, B3 = scene.V[rep[e["u"][ai]]], scene.V[rep[e["v"][ai]]]
        M3 = 0.5 * (A3 + B3)
        fe = e["f"][ai]
        order = np.argsort(fe, kind="stable")
        bnds = np.searchsorted(fe[order], np.unique(fe))
        bnds = np.r_[bnds, len(order)]
        for b0, b1 in zip(bnds[:-1], bnds[1:]):
            k = order[b0:b1]
            if len(k) < 2:
                continue
            a, b, mpt = A3[k], B3[k], M3[k]
            d = b - a
            L2 = np.maximum((d ** 2).sum(axis=1), 1e-30)
            t = np.clip(((mpt[:, None, :] - a[None]) * d[None]).sum(axis=2) / L2[None], 0.0, 1.0)
            dist = np.linalg.norm(mpt[:, None, :] - (a[None] + t[..., None] * d[None]), axis=2)
            np.fill_diagonal(dist, np.inf)
            tj[ai[k]] = (dist <= policy.t_junction_tol_m).any(axis=1)
    hole = above & ~tj
    subs.append(sub("prism_open_above_base", FAIL if hole.any() else PASS,
                    {"prism_boundary_edges": int(pb.sum()), "boundary_edges_above_base": int(above.sum()),
                     "t_junction_edges": int((above & tj).sum()), "open_edges_above_base": int(hole.sum())},
                    edge_findings(hole, "open_edges_above_base")))
    # 2.5D self-overlap of up-facing surfaces (open surfaces + prism roofs)
    polys, _ = scene.tri_polys()
    sel = ok & ~vert & (nz > 0) & (upcls | prism_t)
    over = []
    tot_checked = 0
    order = np.argsort(scene.S[sel], kind="stable")
    tsel = np.flatnonzero(sel)[order]
    fs = scene.S[tsel]
    bounds = np.searchsorted(fs, np.arange(n_f + 1))
    for i in range(n_f):
        t = tsel[bounds[i]:bounds[i + 1]]
        if len(t) < 2:
            continue
        tot_checked += 1
        s = float(area_xy(scene, t).sum())
        u = shapely.union_all(polys[t])
        ov = s - u.area
        if ov > policy.self_overlap_floor_m2 + 1e-9 * s:
            c = u.centroid
            over.append(finding(scene.fids[i], cls=scene.cls[i], overlap_m2=ov, at=loc(c.x, c.y)))
    subs.append(sub("self_overlap_2p5d", FAIL if over else PASS,
                    {"features_checked": tot_checked, "features_overlapping": len(over)}, over))
    subs.append(sub("watertight", NOT_CHECKED, reason="the release declares no closed solids: buildings and piers are "
                    "open at the base and bridge tops are partial by construction (scene.py); prisms are checked by "
                    "prism_open_above_base instead"))
    subs.append(sub("solid_self_intersection", NOT_CHECKED, reason="non-2.5D self-intersection needs closed manifolds "
                    "(trimesh/manifold3d); vertical prisms reduce to roof self-overlap (checked)"))
    c = scene.meta.get("consistency")
    if not c:
        subs.append(sub("product_consistency", NOT_CHECKED, reason="synthetic scene: no products"))
    else:
        bad = (c["surface_table_unknown_ids"] or c["surface_class_mismatch"] or c["collision_max_abs_err_m"] > c.get("collision_err_bound_m", 0.0) or
               c["collision_triangle_count_mismatch"] or c.get("visual_missing_features", 0) or
               c.get("visual_topology_mismatch", 0) or c.get("visual_max_abs_err_m", 0) > policy.visual_max_error_m)
        subs.append(sub("product_consistency", FAIL if bad else PASS, c))
    return subs


def area_xy(scene, t):
    P = scene.P[t]
    return 0.5 * np.abs((P[:, 1, 0] - P[:, 0, 0]) * (P[:, 2, 1] - P[:, 0, 1]) -
                        (P[:, 2, 0] - P[:, 0, 0]) * (P[:, 1, 1] - P[:, 0, 1]))
