"""WALL_CLOSURE check (VAL-2): every free vertical edge of a delivered open surface must be closed by a vertical face,
or be a declared open boundary (the delivered region edge).

Edge set: boundary edges (used once within their feature) of the up-facing non-vertical triangles of every non-prism,
non-line feature (prisms are judged by geometry.prism_open_above_base and ground_contact). Each edge is sampled every
closure_spacing_m (sample weight = edge length / samples); z_top is the edge height at the sample (exact: linear on the
edge). Probes: Po = P + closure_probe_m * outward, Pi = P - closure_probe_m * outward (outward = right of the CCW edge).

Per sample (all z from triangle planes at the probe, collision product):
  joined      an up-facing surface at Po within step_max_m of z_top (adjacent surface; steps are continuity's job),
              or (wall_closure@3) a coincident opposite-side boundary edge of another up-facing surface within step_max_m
  solid       a solid occupies z_top at Po: a prism whose base <= z_top + step_max_m under a roof above, or a feature
              with an up-facing surface above and a down-facing surface below z_top at Po (closed slab/bore)
  high edge   the highest up-facing surface at Po below z_top - step_max_m sets z_below; the required closure is
              [z_stop, z_top], z_stop = max(z_below, highest down-facing surface in (z_below, z_top) at Po or Pi: the
              structure's own underside or a ceiling, below which the void is a passage, not a gap)
  low side    nothing at or below z_top at Po and the first surface above is a top: the higher side owns the wall
  overhang    nothing below, the first surface above is an underside/ceiling: [z_top, z_ceiling] must be closed
              (e.g. a tunnel road edge against the bore wall)
  void        nothing at all at Po: an edge into void (a plan gap; also a coverage hole when enclosed)
A high-edge sample is closed if the vertical faces (vertical_mask triangles of ANY feature) whose plan trace passes
within wall_eps_m of P cover [z_stop, z_top] up to closure_tol_m (union of their z-intervals on the vertical line
through P). Samples within boundary_m of the delivered extent are declared open boundaries (counted, never failed).
Kinds: elevated_edge (stop from an underside or a level>=1 surface), portal_cut (a portal z_rule / tunnel class on either
side), tunnel_mouth (stop from a tunnel ceiling), bank (water below), step_edge (other). Sampled, not exact (DEDUCED):
an unclosed stretch shorter than closure_spacing_m can be missed; reported lengths are sample-weighted."""
from __future__ import annotations

import numpy as np
import shapely

from . import mesh
from .policy import INSTANCE_CLASSES, PRISMS

SOLIDS = tuple(PRISMS) + tuple(INSTANCE_CLASSES)   # M3-T3 (wall_closure@4): instance proxies are obstacles (open prism +
                                                   # cap) like buildings: their caps are not floors needing closure
from .report import FAIL, NOT_CHECKED, PASS, finding, loc, sub

CHECK_ID = "wall_closure"
CHECK_VERSION = "wall_closure@4"
POLICY_FIELDS = ("vertical_sin", "step_max_m", "edge_adjacent_m", "closure_probe_m", "closure_spacing_m", "wall_eps_m", "closure_tol_m",
                 "boundary_m", "tunnel_mouth_reach_m", "walk_step_max_m", "passage_clearance_m", "open_surface_classes")
# EDGE-1 semantic classes of unclosed elevated-edge samples (sample-weighted length per class is reported)
SEMANTIC_OK = ("declared_open_over_water", "declared_open_high_clearance")      # physical free edges, reported
SEMANTIC_FAIL = ("missing_structure_solid", "missing_structure_carried", "uncarried_travel_surface",
                 "open_surface_low_edge", "invalid_open_declaration", "undeclared_open_edge")
KINDS = ("elevated_edge", "portal_cut", "tunnel_mouth", "bank", "overhang_edge", "step_edge")
TUNNEL = ("tunnel_bore", "tunnel_road", "tunnel_portal")


def edge_samples(scene, policy):
    up = scene.up_mask(policy)
    feat_ok = ~np.isin(scene.cls, list(SOLIDS) + ["road_centerline"])
    sel = np.flatnonzero(up & feat_ok[scene.S])
    f, tri, A, B = mesh.boundary_segments(scene, sel)
    L = np.hypot(*(B[:, :2] - A[:, :2]).T)
    keep = L > 0
    f, tri, A, B, L = f[keep], tri[keep], A[keep], B[keep], L[keep]
    n = np.maximum(1, np.ceil(L / policy.closure_spacing_m).astype(np.int64))
    seg = np.repeat(np.arange(len(L)), n)
    k = np.arange(len(seg)) - np.repeat(np.cumsum(n) - n, n)
    t = (k + 0.5) / n[seg]
    P = A[seg] + t[:, None] * (B[seg] - A[seg])
    d = (B - A)[:, :2] / L[:, None]
    out = np.column_stack([d[:, 1], -d[:, 0]])[seg]
    return {"f": f[seg], "seg": seg, "P": P, "w": (L / n)[seg], "out": out, "n_segments": int(len(L)),
            "length_m": float(L.sum()), "A": A, "B": B, "fseg": f}


def _adjacent_joined(es, policy):
    """M3-T3 (wall_closure@3): sample joined to a coincident boundary edge of ANOTHER up-facing surface (plan distance
    <= edge_adjacent_m, opposite side) whose height at the projection is within step_max_m. Exact adjacency: the 5 cm
    probe alone overshoots a neighbour narrower than the probe (a 2.3 cm road wedge beside a portal cut read as an
    uncovered 3.46 m tunnel mouth, Bergen TIN, LOCAL-MEASURED). The neighbour's own far edge is sampled and judged."""
    P, f, out, A, B, fs = es["P"], es["f"], es["out"], es["A"], es["B"], es["fseg"]
    m = len(P)
    joined = np.zeros(m, bool)
    if not m or not len(A):
        return joined
    tree = shapely.STRtree(shapely.linestrings(np.stack([A[:, :2], B[:, :2]], axis=1)))
    a, b = tree.query(shapely.points(P[:, :2]), predicate="dwithin", distance=policy.edge_adjacent_m)
    k = fs[b] != f[a]
    a, b = a[k], b[k]
    d = B[b, :2] - A[b, :2]
    L = np.maximum(np.hypot(d[:, 0], d[:, 1]), 1e-12)
    ob = np.column_stack([d[:, 1], -d[:, 0]]) / L[:, None]
    k = (out[a] * ob).sum(axis=1) < -0.5
    a, b, d, L = a[k], b[k], d[k], L[k]
    t = np.clip(((P[a, :2] - A[b, :2]) * d).sum(axis=1) / (L * L), 0.0, 1.0)
    zq = A[b, 2] + t * (B[b, 2] - A[b, 2])
    joined[a[np.abs(zq - P[a, 2]) <= policy.step_max_m]] = True
    return joined


def _vertical_intervals(scene, P, tri):
    """z-interval of each vertical triangle tri[k] on the vertical line through plan point P[k] (NaN if none)."""
    V = scene.P[tri]                                                   # (k,3,3)
    xy = V[:, :, :2]
    dd = np.linalg.norm(xy[:, :, None, :] - xy[:, None, :, :], axis=3)  # pairwise plan distances
    flat = dd.reshape(len(V), 9).argmax(axis=1)
    i0, i1 = flat // 3, flat % 3
    r = np.arange(len(V))
    h = xy[r, i1] - xy[r, i0]
    hl = np.maximum(np.hypot(h[:, 0], h[:, 1]), 1e-12)
    h /= hl[:, None]
    s = ((xy - xy[r, i0][:, None, :]) * h[:, None, :]).sum(axis=2)    # (k,3)
    sp = ((P[:, :2] - xy[r, i0]) * h).sum(axis=1)
    sp = np.clip(sp, s.min(axis=1), s.max(axis=1))                     # P is within wall_eps of the trace
    lo = np.full(len(V), np.inf)
    hi = np.full(len(V), -np.inf)
    z = V[:, :, 2]
    for a, b in ((0, 1), (1, 2), (2, 0)):
        sa, sb, za, zb = s[:, a], s[:, b], z[:, a], z[:, b]
        ds = sb - sa
        par = np.abs(ds) < 1e-9
        with np.errstate(invalid="ignore", divide="ignore"):
            u = np.where(par, 0.0, (sp - sa) / np.where(par, 1.0, ds))
        hit = (~par) & (u >= -1e-9) & (u <= 1 + 1e-9)
        zz = za + np.clip(u, 0, 1) * (zb - za)
        lo = np.where(hit, np.minimum(lo, zz), lo)
        hi = np.where(hit, np.maximum(hi, zz), hi)
        on = par & (np.abs(sa - sp) < 1e-6)                            # edge itself vertical at P
        lo = np.where(on, np.minimum(lo, np.minimum(za, zb)), lo)
        hi = np.where(on, np.maximum(hi, np.maximum(za, zb)), hi)
    bad = ~np.isfinite(lo)
    lo[bad] = np.nan
    hi[bad] = np.nan
    return lo, hi


def _covered(sample, lo, hi, stop, top):
    """Union length of [lo, hi] ∩ [stop, top] per sample (grouped sweep with a per-group offset)."""
    lo = np.maximum(lo, stop[sample])
    hi = np.minimum(hi, top[sample])
    k = np.isfinite(lo) & (hi > lo)
    sample, lo, hi = sample[k], lo[k], hi[k]
    out = np.zeros(len(stop))
    if not len(sample):
        return out
    order = np.lexsort((lo, sample))
    sample, lo, hi = sample[order], lo[order], hi[order]
    base = (np.unique(sample, return_inverse=True)[1]).astype(np.float64) * 1e4    # z spans << 1e4 m
    lo2, hi2 = lo - stop[sample] + base, hi - stop[sample] + base
    cm = np.maximum.accumulate(hi2)
    prev = np.r_[-np.inf, cm[:-1]]
    first = np.r_[True, sample[1:] != sample[:-1]]
    prev[first] = -np.inf
    seg = np.maximum(0.0, hi2 - np.maximum(lo2, prev))
    np.add.at(out, sample, seg)
    return out


def classify(scene, policy, es):
    P, out, f = es["P"], es["out"], es["f"]
    m = len(P)
    ztop = P[:, 2]
    po = P[:, :2] + policy.closure_probe_m * out
    pin = P[:, :2] - policy.closure_probe_m * out
    lines = np.isin(scene.tri_class(), ["road_centerline"])
    upm, dnm = scene.up_mask(policy) & ~lines, scene.down_mask(policy) & ~lines
    nonv = ~scene.vertical_mask(policy) & ~lines
    pi, ti, _ = scene.surfaces_at(po, nonv)
    z = scene.z_on(ti, P[pi, 0], P[pi, 1])          # neighbour plane AT the edge point (a probe offset x slope
    up_t, dn_t = upm[ti], dnm[ti]                   # would otherwise read as a step on steep ground)
    tol = policy.step_max_m
    dz = z - ztop[pi]
    joined = _adjacent_joined(es, policy)
    joined[pi[up_t & (np.abs(dz) <= tol)]] = True
    anything = np.zeros(m, bool)
    anything[pi] = True
    zbelow = np.full(m, -np.inf)
    sel = up_t & (dz < -tol)
    np.maximum.at(zbelow, pi[sel], z[sel])
    below_cls = np.full(m, "", dtype=object)
    if sel.any():                                                       # class of the surface that sets z_below
        o = np.lexsort((z[sel], pi[sel]))
        ps, ts = pi[sel][o], ti[sel][o]
        last = np.r_[ps[1:] != ps[:-1], True]
        below_cls[ps[last]] = scene.cls[scene.S[ts[last]]]
    # first surface above z_top at Po: an underside/ceiling (overhang) or another top (this is the low side)
    zabove = np.full(m, np.inf)
    above_down = np.zeros(m, bool)
    sa = dz > tol
    if sa.any():
        o = np.lexsort((z[sa], pi[sa]))
        ps, ts, zs = pi[sa][o], ti[sa][o], z[sa][o]
        first = np.r_[True, ps[1:] != ps[:-1]]
        zabove[ps[first]] = zs[first]
        above_down[ps[first]] = dnm[ts[first]]
    # solids at Po containing z_top: prisms (base <= z_top + tol, roof above) or slab-like features (up above and
    # down below z_top at Po, same feature)
    zmin = np.full(len(scene.fids), np.inf)
    np.minimum.at(zmin, scene.S, scene.P[:, :, 2].min(axis=1))
    fo = scene.S[ti]
    prism = np.isin(scene.cls[fo], list(SOLIDS))
    solid = np.zeros(m, bool)
    s1 = prism & up_t & (dz > tol) & (zmin[fo] <= ztop[pi] + tol)
    solid[pi[s1]] = True
    ab = up_t & (dz > tol)
    bl = dn_t & (dz < -tol)
    if ab.any() and bl.any():
        ka = set(zip(pi[ab].tolist(), fo[ab].tolist()))
        for p_, f_ in zip(pi[bl].tolist(), fo[bl].tolist()):
            if (p_, f_) in ka:
                solid[p_] = True
    # undersides / ceilings between z_below and z_top at Po or Pi
    pj, tj, _ = scene.surfaces_at(pin, nonv)
    zj = scene.z_on(tj, P[pj, 0], P[pj, 1])
    # inward probe: the lowest ceiling above z_top, and whether the first top above at Po continues over Pi
    ceil_in = np.full(m, np.inf)
    sc_ = dnm[tj] & (zj > ztop[pj] + tol)
    np.minimum.at(ceil_in, pj[sc_], zj[sc_])
    cont = np.zeros(m, bool)
    su = upm[tj] & np.isfinite(zabove[pj]) & (np.abs(zj - zabove[pj]) <= tol)
    cont[pj[su]] = True
    dn_in = dnm[tj]
    pj, tj, zj = pj[dn_in], tj[dn_in], zj[dn_in]
    zstop = zbelow.copy()
    stop_cls = np.full(m, "", dtype=object)
    stop_lvl = np.zeros(m, np.int64)
    for pp, tt, zz in ((pi[dn_t], ti[dn_t], z[dn_t]), (pj, tj, zj)):
        ok = (zz < ztop[pp] - tol) & (zz > zbelow[pp])
        pp, tt, zz = pp[ok], tt[ok], zz[ok]
        if not len(pp):
            continue
        o = np.lexsort((zz, pp))
        pp, tt, zz = pp[o], tt[o], zz[o]
        last = np.r_[pp[1:] != pp[:-1], True]
        upd = zz[last] > zstop[pp[last]]
        q = pp[last][upd]
        zstop[q] = zz[last][upd]
        stop_cls[q] = scene.cls[scene.S[tt[last][upd]]]
        stop_lvl[q] = scene.level[scene.S[tt[last][upd]]]
    free = ~joined & ~solid
    high = free & np.isfinite(zstop) & (ztop - zstop > tol)
    overhang = free & ~np.isfinite(zbelow) & above_down          # nothing below, an underside/ceiling above
    low_side = free & ~np.isfinite(zbelow) & np.isfinite(zabove) & ~above_down
    enclosed = low_side & cont                   # the top above continues over this surface: an enclosed edge
    overhang = overhang | enclosed
    low_side = low_side & ~enclosed
    void = free & ~anything
    need = high | overhang
    lo_req = np.where(overhang, ztop, zstop)
    hi_req = np.where(overhang, np.minimum(zabove, ceil_in), ztop)
    # vertical faces near P
    vt = np.flatnonzero(scene.vertical_mask(policy) & ~lines)
    covered = np.zeros(m)
    if len(vt) and need.any():
        Pv = scene.P[vt][:, :, :2]
        traces = shapely.linestrings(np.concatenate([Pv, Pv[:, :1]], axis=1))
        tree = shapely.STRtree(traces)
        q = np.flatnonzero(need)
        for c0 in range(0, len(q), 100_000):
            qq = q[c0:c0 + 100_000]
            a, b = tree.query(shapely.points(P[qq, :2]), predicate="dwithin", distance=policy.wall_eps_m)
            if not len(a):
                continue
            lo, hi = _vertical_intervals(scene, P[qq[a]], vt[b])
            cv = _covered(np.arange(len(qq))[a], lo, hi, lo_req[qq], hi_req[qq])
            covered[qq] = cv
    uncovered = np.where(need, (hi_req - lo_req) - covered, 0.0)
    unclosed = need & (uncovered > policy.closure_tol_m)
    # kinds
    portal = np.array(["portal" in str(a.get("z_rule", "")) for a in scene.attrs] + [False], bool)
    own_cls = scene.cls[f]
    kind = np.full(m, "step_edge", dtype=object)
    kind[below_cls == "water"] = "bank"
    elev = (scene.level[f] >= 1) | (stop_cls != "") & (stop_lvl >= 1) | np.isin(own_cls, ["bridge_structure", "deck_surface"])
    kind[elev] = "elevated_edge"
    pc = portal[f] | np.isin(own_cls, list(TUNNEL)) | np.isin(below_cls, list(TUNNEL))
    kind[pc] = "portal_cut"
    portals = np.flatnonzero(scene.cls == "tunnel_portal")
    if len(portals):                                     # tunnel mouth: a tunnel ceiling below, near a portal feature
        from .coverage import feature_unions
        tp = shapely.union_all([g.buffer(0) for g in feature_unions(scene, policy)[portals]] +
                               [shapely.convex_hull(shapely.multipoints(scene.V[np.unique(scene.T[scene.S == i])][:, :2]))
                                for i in portals])
        nearp = shapely.distance(tp, shapely.points(P[:, :2])) <= policy.tunnel_mouth_reach_m
        kind[np.isin(stop_cls, list(TUNNEL)) & nearp] = "tunnel_mouth"
    kind[overhang] = "overhang_edge"
    rect = scene.extent_rect().exterior
    near_edge = shapely.distance(rect, shapely.points(P[:, :2])) <= policy.boundary_m
    return {"joined": joined, "solid": solid, "void": void, "need": need, "unclosed": unclosed, "uncovered": uncovered,
            "zstop": lo_req, "ztop_req": hi_req, "kind": kind, "open_boundary": near_edge, "low_side": low_side,
            "overhang": overhang, "below_cls": below_cls}


def surface_models(scene, policy):
    """Per feature: declared surface_model ('solid' | 'open_surface' | 'carried_surface' | '' undeclared) and whether
    its own geometry has undersides / vertical faces (the declaration is checked against the geometry)."""
    own_dn = np.zeros(len(scene.fids), bool)
    own_dn[np.unique(scene.S[scene.down_mask(policy) | scene.vertical_mask(policy)])] = True
    model = np.array([str(a.get("surface_model") or "") for a in scene.attrs] + [""], dtype=object)
    return model, own_dn


def semantic_classes(scene, policy, es, c):
    """EDGE-1: classify each unclosed elevated_edge sample by what the free edge MEANS (DEDUCED rules, policy-backed):
      declared_open_over_water / _high_clearance: the feature declares surface_model=open_surface (a thin top-only
          deck: jetty, pontoon), its class may declare it (policy.open_surface_classes), its own geometry has no
          underside or wall (else invalid_open_declaration), and below the edge is water or at least the passage
          clearance of free space (else open_surface_low_edge: a step, not a free deck edge);
      missing_structure_solid: the feature is a solid (has its own underside / walls, or class bridge_structure) and its
          side is not closed;
      missing_structure_carried / uncarried_travel_surface: a travel surface at level >= 1 whose edge is open, inside /
          outside every bridge_structure footprint (the carrying structure's side is missing / no carrying structure
          is delivered at all);
      undeclared_open_edge: any other unclosed elevated edge.
    Region-clip samples (open_boundary) are not classified here (reported as open boundary)."""
    from .coverage import feature_unions
    from .policy import TRAVEL
    f, P, out = es["f"], es["P"], es["out"]
    model, own_dn = surface_models(scene, policy)
    sel = np.flatnonzero(c["unclosed"] & ~c["open_boundary"] & (c["kind"] == "elevated_edge"))
    sem = np.full(len(P), "", dtype=object)
    if not len(sel):
        return sem
    fs = f[sel]
    cls = scene.cls[fs]
    unc = c["uncovered"][sel]
    water = c["below_cls"][sel] == "water"
    bridges = np.flatnonzero(scene.cls == "bridge_structure")
    inside = np.zeros(len(sel), bool)
    if len(bridges):
        fu = feature_unions(scene, policy)
        bu = shapely.union_all([g for g in fu[bridges] if not g.is_empty])
        pin = P[sel, :2] - policy.closure_probe_m * out[sel]
        inside = shapely.intersects_xy(bu.buffer(policy.wall_eps_m), pin[:, 0], pin[:, 1])
    m = model[fs]
    is_open = m == "open_surface"
    ok_cls = np.isin(cls, list(policy.open_surface_classes))
    solid = (m == "solid") | (cls == "bridge_structure") | (~is_open & own_dn[fs])
    travel = np.isin(cls, list(TRAVEL)) & (scene.level[fs] >= 1)
    r = np.full(len(sel), "undeclared_open_edge", dtype=object)
    r[travel & inside] = "missing_structure_carried"
    r[travel & ~inside] = "uncarried_travel_surface"
    r[solid] = "missing_structure_solid"
    op = is_open & ok_cls & ~own_dn[fs]
    r[is_open & ~op] = "invalid_open_declaration"
    r[op] = np.where(water[op], "declared_open_over_water",
                     np.where(unc[op] >= policy.passage_clearance_m, "declared_open_high_clearance",
                              "open_surface_low_edge"))
    sem[sel] = r
    return sem


def run(scene, policy) -> list:
    es = edge_samples(scene, policy)
    if not len(es["P"]):
        return [sub("free_edges", NOT_CHECKED, reason="no open-surface boundary edges")]
    c = classify(scene, policy, es)
    w, f = es["w"], es["f"]
    ob = c["open_boundary"]
    meas = {"segments": es["n_segments"], "samples": int(len(w)), "edge_length_m": es["length_m"],
            "joined_m": float(w[c["joined"]].sum()), "solid_m": float(w[c["solid"]].sum()),
            "low_side_m": float(w[c["low_side"]].sum()), "overhang_m": float(w[c["overhang"]].sum()),
            "needs_closure_m": float(w[c["need"]].sum()), "open_boundary_m": float(w[ob & (c["need"] | c["void"])].sum()),
            "unclosed_m": float(w[c["unclosed"] & ~ob].sum()), "void_m": float(w[c["void"] & ~ob].sum())}
    subs = [sub("edge_census", PASS, meas)]
    sem = semantic_classes(scene, policy, es, c)
    declared_ok = np.isin(sem, list(SEMANTIC_OK))
    for kd in KINDS:
        bad = c["unclosed"] & ~ob & (c["kind"] == kd) & ~declared_ok
        need = c["need"] & (c["kind"] == kd)
        rows = []
        for i in np.unique(f[bad]):
            k = bad & (f == i)
            j = np.flatnonzero(k)[np.argmax(c["uncovered"][k])]
            sv, sc_ = np.unique(sem[k], return_counts=True)
            rows.append(finding(scene.fids[i], cls=scene.cls[i], level=int(scene.level[i]),
                                semantic=str(sv[np.argmax(sc_)]) if kd == "elevated_edge" else None,
                                surface_model=scene.attrs[i].get("surface_model"),
                                unclosed_length_m=float(w[k].sum()), max_uncovered_m=float(c["uncovered"][j]),
                                edge_needing_closure_m=float(w[need & (f == i)].sum()),
                                clipped_by_region=bool(scene.attrs[i].get("clipped_by_region")),
                                at=loc(*es["P"][j]), z_stop_m=float(c["zstop"][j])))
        rows.sort(key=lambda r: -r["unclosed_length_m"])
        u = c["uncovered"]
        m2 = {"needs_closure_m": float(w[need].sum()), "unclosed_m": float(w[bad].sum()), "features": len(rows),
              "unclosed_m_by_uncovered_height": {
                  "le_walk_step": float(w[bad & (u <= policy.walk_step_max_m)].sum()),
                  "walk_step_to_passage": float(w[bad & (u > policy.walk_step_max_m) & (u < policy.passage_clearance_m)].sum()),
                  "ge_passage": float(w[bad & (u >= policy.passage_clearance_m)].sum())},
              "max_uncovered_m": max((r["max_uncovered_m"] for r in rows), default=0.0),
              "open_boundary_m": float(w[need & ob].sum())}
        if kd == "elevated_edge":
            allu = c["unclosed"] & ~ob & (c["kind"] == kd)
            m2["unclosed_all_m"] = float(w[allu].sum())
            m2["semantic_classes_m"] = {s_: float(w[allu & (sem == s_)].sum()) for s_ in SEMANTIC_OK + SEMANTIC_FAIL}
            m2["semantic_classes_m"]["region_clip"] = float(w[c["unclosed"] & ob & (c["kind"] == kd)].sum())
            m2["declared_open_m"] = float(w[allu & declared_ok].sum())
            m2["semantic_rule"] = ("unclosed_m counts only failing classes; declared_open_* are physical free edges of "
                                   "declared thin top-only surfaces over water or >= passage clearance (reported)")
        if not need.any():
            subs.append(sub(f"{kd}_closure", NOT_CHECKED, m2, reason=f"no {kd} samples needing closure"))
        else:
            subs.append(sub(f"{kd}_closure", FAIL if rows else PASS, m2, rows))
    bad = c["void"] & ~ob
    rows = []
    for i in np.unique(f[bad]):
        k = bad & (f == i)
        j = np.flatnonzero(k)[0]
        rows.append(finding(scene.fids[i], cls=scene.cls[i], level=int(scene.level[i]), void_length_m=float(w[k].sum()),
                            at=loc(*es["P"][j])))
    rows.sort(key=lambda r: -r["void_length_m"])
    subs.append(sub("void_edges", FAIL if rows else PASS,
                    {"void_m": float(w[bad].sum()), "features": len(rows),
                     "rule": "edge with nothing at or below its height just outside it (an open edge into void; the "
                             "plan gap is also a coverage hole when it is enclosed)"}, rows))
    return subs
