"""REF-2: build integrate.Site objects from a scene builder's inputs and its emitted features (source CRS).

Norway (NVDB Bru line + vegnett continuations, NVDB 3D Z, Hoydedata DTM) and the Netherlands (NWB wegvak chain,
PC-1 deck fit, AHN4 DTM, BGT polygons). The observation model and fit are REF-1's (compiler/real/refline/build.py);
here they read the scene's own features instead of a release, and every property carries integer provenance stats."""
from __future__ import annotations

import json
from types import SimpleNamespace

import numpy as np
import shapely

from .build import fit_surface, raster_bilinear, runs, width_profile
from .core import RefLine, Road, Spline1D, const_spline
from .integrate import Site, _tri_normals_z, level_of, mm


def up_union(feats, pred):
    polys = []
    for f in feats:
        if f.lines or not len(f.tris) or not pred(f):
            continue
        P = f.verts[np.asarray(f.tris, np.int64)]
        k = _tri_normals_z(P) > 1e-9
        if k.any():
            polys.append(shapely.union_all(shapely.polygons(P[k][:, :, :2])))
    return shapely.union_all(polys) if polys else shapely.Polygon()


def property_stats(road: Road, obs: dict, k: np.ndarray, h: float) -> dict:
    """Integer provenance stats per property: share of knot intervals with accepted observations (OBSERVED) and with
    lateral spread (crossfall observable), robust rejections by source, plan deviation and curvature."""
    s, t, rw = obs["s"][k], obs["t"][k], obs["robust_w"][k]
    acc = rw > 0
    L = road.ref.length
    nb = max(1, int(np.ceil(L / h)))
    b = np.clip((s[acc] / h).astype(int), 0, nb - 1)
    has = np.zeros(nb, bool)
    has[b] = True
    lat = np.zeros(nb, bool)
    for i in np.unique(b):
        tt = t[acc][b == i]
        lat[i] = len(tt) > 2 and (tt.max() - tt.min()) > 1.0
    sg = np.arange(0.0, L, 0.5)
    kap = np.abs(road.ref.kappa(sg))
    xf = road.xfall(sg)
    return {"elevation_observed_permille": int(round(1000 * has.mean())),
            "crossfall_observed_permille": int(round(1000 * (has & lat).mean())),
            "crossfall_min_permille": int(round(1000 * xf.min())), "crossfall_max_permille": int(round(1000 * xf.max())),
            "superelevation_basis": "OBSERVED where crossfall_observed (lateral observations), else INFERRED (penalty)",
            "rejected_by_source": {str(int(src)): int(((obs["src"][k] == src) & ~acc).sum())
                                   for src in sorted(set(obs["src"][k].tolist()))},
            "observations_used": int(acc.sum()), "plan_max_dev_mm": mm(road.ref.max_dev_m),
            "plan_kappa_max_milli_per_m": int(round(1000 * float(kap.max())))}


# ---------------------------------------------------------------------------------------------------------------------
# Norway
# ---------------------------------------------------------------------------------------------------------------------
def _extend(segs, cur, side, ext_m, chain):
    """Greedy continuation of a polyline over the vegnett (< 35 deg, up to ext_m); appends '+/-<segment key>' to chain."""
    from shapely import ops
    o, ext = cur, 0.0
    while ext < ext_m:
        end, prev = (o[-1], o[-2]) if side > 0 else (o[0], o[1])
        d0 = (end[:2] - prev[:2]) / max(np.hypot(*(end[:2] - prev[:2])), 1e-9)
        best = None
        for sg in segs:
            Ls = shapely.linestrings(sg.line)
            if Ls.distance(shapely.points(end[:2])) > 1.5:
                continue
            pos = Ls.project(shapely.points(end[:2]))
            for a, b in ((pos, Ls.length), (pos, 0.0)):
                if abs(b - a) < 3.0:
                    continue
                c = np.asarray(ops.substring(Ls, a, b).coords)
                if c.shape[1] < 3:
                    continue
                dd = c[min(2, len(c) - 1), :2] - c[0, :2]
                dd = dd / max(np.hypot(*dd), 1e-9)
                ang = float(np.degrees(np.arccos(np.clip(dd @ d0, -1, 1))))
                if ang < 35 and (best is None or (ang, sg.key) < (best[0], best[1])):
                    best = (ang, sg.key, c)
        if best is None:
            break
        _, kk, c = best
        Lc = shapely.linestrings(c)
        if Lc.length > ext_m - ext + 1.0:
            c = np.asarray(ops.substring(Lc, 0.0, ext_m - ext + 1.0).coords)
        chain.append(("+" if side > 0 else "-") + kk)
        ext += float(np.hypot(*np.diff(c[:, :2], axis=0).T).sum())
        o = np.vstack([o, c[1:]]) if side > 0 else np.vstack([c[::-1][:-1], o])
    return o


def chain_units(segs, cores, widths, ext_m, snap_m=1.5, overlap_m2=0.01):
    """BRG-4 S2 (compiler/real/DESIGN_BRG4.md addendum S2). ONE rule, source keys only: two Bru are JOINED iff each
    one's vegnett continuation (the same greedy chain a single-Bru site uses, within ext_m) reaches the other's near
    end line within snap_m and runs on into it (heading within 35 deg), and their strips do not overlap in plan. A
    component of joined Bru is a UNIT iff it is a pure chain (every member joined at most once per end) and NO member
    strip overlaps any other candidate Bru strip (positive area > overlap_m2). Anything else is not a unit: its
    members stay single-Bru sites, as before, and the reason is declared.
    -> (units: [[(key, flip) ...]] in route order, declared: [{unit, reason}])"""
    keys = sorted(cores)
    foot = {k: shapely.buffer(shapely.linestrings(cores[k][:, :2]), widths[k] / 2.0, cap_style="flat") for k in keys}
    entangled = set()
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            if shapely.area(shapely.intersection(foot[a], foot[b])) > overlap_m2:
                entangled |= {a, b}
    reach = {}                                   # (key, end index) -> {(other key, other end index)}
    for k in keys:
        for side, end in ((+1, -1), (-1, 0)):
            ext = _extend(segs, cores[k], side, ext_m, [])
            add = ext[len(cores[k]):] if side > 0 else ext[:len(ext) - len(cores[k])][::-1]
            if not len(add):
                continue
            line = shapely.linestrings(np.vstack([cores[k][end][None], add])[:, :2])        # outward from k's end
            for o in keys:
                if o == k:
                    continue
                for oe in (0, -1):
                    p = shapely.points(cores[o][oe][:2])
                    if shapely.distance(line, p) > snap_m:
                        continue
                    d_in = cores[o][1 if oe == 0 else -2][:2] - cores[o][oe][:2]
                    pos = float(shapely.line_locate_point(line, p))
                    q1 = shapely.get_coordinates(shapely.line_interpolate_point(line, min(pos + 3.0, line.length)))[0]
                    q0 = shapely.get_coordinates(shapely.line_interpolate_point(line, max(pos - 3.0, 0.0)))[0]
                    t = q1 - q0
                    cosang = float((d_in @ t) / max(np.hypot(*d_in) * np.hypot(*t), 1e-9))
                    if cosang > np.cos(np.radians(35)):          # o runs on from its near end in k's travel direction
                        reach.setdefault((k, end), set()).add((o, oe))
    # a join must be mutual: k's end reaches o's end AND o's end reaches k's end
    mutual = {}
    for (k, e), vs in sorted(reach.items()):
        ok = sorted(v for v in vs if (k, e) in reach.get(v, ()))
        if ok:
            mutual[(k, e)] = ok
    parent = {k: k for k in keys}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for (k, e), vs in mutual.items():
        for o, oe in vs:
            parent[find(k)] = find(o)
    comps = {}
    for k in keys:
        comps.setdefault(find(k), []).append(k)
    units, declared = [], []
    for c in sorted(comps.values()):
        if len(c) < 2:
            continue
        name = "+".join(c)
        bad = None
        if any(k in entangled for k in c):
            bad = "member strip overlaps another Bru strip (not a pure chain; multi-route unit, BRG-4 S3)"
        else:
            ends = {(k, e): mutual.get((k, e), []) for k in c for e in (0, -1)}
            if any(len(v) > 1 for v in ends.values()) or sum(1 for v in ends.values() if v) != 2 * (len(c) - 1):
                bad = "not a simple chain (an end joins more than one Bru, or joins are not pairwise)"
        if bad:
            declared.append({"unit": name, "reason": bad})
            continue
        # walk: start at a member with a free end; orientation follows the walk
        start = None
        for k in c:
            for e in (0, -1):
                if not mutual.get((k, e)) and any(mutual.get((k, f)) for f in (0, -1) if f != e):
                    start = (k, e)
                    break
            if start:
                break
        if start is None:
            declared.append({"unit": name, "reason": "closed loop"})
            continue
        route, (k, e_in) = [], start
        while True:
            flip = e_in == -1                                   # entered at the end: the member is traversed reversed
            route.append((k, flip))
            e_out = 0 if flip else -1
            nxt = mutual.get((k, e_out), [])
            if not nxt:
                break
            k, e_in = nxt[0]
        if len(route) != len(c):
            declared.append({"unit": name, "reason": "chain walk did not visit every member"})
            continue
        units.append(route)
    return units, declared


def tunnel_plan_union(feats):
    """Plan footprint (all triangles, vertical ones thickened by 5 cm) of every tunnel feature: bore, road, portal."""
    polys = []
    for f in feats:
        if f.cls in ("tunnel_bore", "tunnel_road", "tunnel_portal") and not f.lines and len(f.tris):
            P = f.verts[np.asarray(f.tris, np.int64)][:, :, :2]
            polys.append(shapely.union_all(shapely.buffer(shapely.polygons(P), 0.05)))
    return shapely.union_all(polys) if polys else shapely.Polygon()


def trim_at_tunnels(line3, core, plan):
    """A road outward continuation ends where its centreline enters a tunnel (the tunnel's own road continues): keep the
    connected piece of the line (minus the tunnel plan) that contains the member core; the core itself is never cut."""
    if plan is None or plan.is_empty:
        return line3
    L = shapely.linestrings(line3[:, :2])
    rest = shapely.difference(L, plan)
    c = shapely.line_interpolate_point(shapely.linestrings(core[:, :2]), 0.5, normalized=True)
    parts = [g for g in shapely.get_parts(rest) if g.geom_type == "LineString"]
    if not parts:
        return line3
    keep = min(parts, key=lambda g: g.distance(c))
    a, b = (float(L.project(shapely.points(keep.coords[0]))), float(L.project(shapely.points(keep.coords[-1]))))
    lo, hi = min(a, b), max(a, b)
    d = np.r_[0.0, np.cumsum(np.hypot(*np.diff(line3[:, :2], axis=0).T))]
    if lo <= 1e-6 and hi >= L.length - 1e-6:
        return line3
    out = [line3[(d > lo + 1e-9) & (d < hi - 1e-9)]]
    z = lambda x: np.interp(x, d, line3[:, 2])
    pt = lambda x: np.r_[np.asarray(L.interpolate(x).coords)[0][:2], z(x)]
    return np.vstack([pt(lo)[None], out[0], pt(hi)[None]])


def no_sites(builder, feats, spec: dict, data_root):
    from .. import sources_no as SN
    from shapely import ops
    region = builder.region
    bbox = tuple(np.asarray(region["bbox_mm"], float) / 1000.0)
    inp = lambda k: SimpleNamespace(path=data_root / region["inputs"][k]["path"], name=k)
    bru_all = {b.key: b for b in SN.load_nvdb_objects(inp("nvdb_bru"), bbox)[0]}
    segs = sorted((sg for sg in SN.load_nvdb_segments(inp("nvdb_vegnett"), bbox)[0]
                   if sg.props["detaljniva"] != "Vegtrase" and not sg.props["z_sentinel"]), key=lambda s: s.key)
    deck_keys = sorted(f.key for f in feats if f.cls == "bridge_structure" and f.source_id == "no.nvdb.bru")
    keys = deck_keys if spec.get("sites") == "auto" else [str(k) for k in spec["sites"]]
    elev = up_union(feats, lambda f: level_of(f) >= 1)
    tunnel_plan = tunnel_plan_union(feats) if spec.get("trim_at_tunnels") else None
    ext_m = spec.get("ext_mm", 60000) / 1000.0
    tol = spec.get("plan_tol_mm", 100) / 1000.0
    out, skipped = [], []
    todo = []                                    # (member keys in route order, flips)
    usable = []
    for key in keys:
        if key not in bru_all or key not in deck_keys:
            skipped.append({"site": f"bru:{key}", "reason": "no NVDB Bru object / no emitted deck"})
            continue
        core = np.asarray(bru_all[key].line, float)
        if core.shape[1] < 3:
            skipped.append({"site": f"bru:{key}", "reason": "NVDB Bru line has no Z"})
            continue
        usable.append(key)
    unit_of = {}
    if spec.get("units") == "chains":
        cores = {k: np.asarray(bru_all[k].line, float) for k in usable}
        wd = {k: ((bru_all[k].props.get("bredde_mm", 0) or 0) / 1000.0
                  or region["params"]["default_deck_width_mm"] / 1000.0) for k in usable}
        units, declared = chain_units(segs, cores, wd, ext_m)
        for d in declared:
            skipped.append({"site": f"unit:{d['unit']}", "reason": "not a chain unit: " + d["reason"]})
        for route in units:
            unit_of[min(k for k, _ in route)] = route
    in_unit = {k for r in unit_of.values() for k, _ in r}
    for key in usable:
        if key in in_unit and key not in unit_of:
            continue                             # a non-lowest member: built with its unit
        route = unit_of.get(key, [(key, False)])
        mem = [k for k, _ in route]
        chain = [f"bru:{mem[0]}"]
        parts = []
        for i, (k, flip) in enumerate(route):
            core = np.asarray(bru_all[k].line, float)
            core = core[::-1] if flip else core
            if i:
                # connector: the vegnett path from the previous member's end to this member's near end (route order)
                prev = parts[-1]
                tmp = []
                add = _extend(segs, prev, +1, ext_m, tmp)[len(prev):]
                if len(add) > 1:
                    full = shapely.linestrings(np.vstack([prev[-1][None], add]))
                    pos = float(shapely.linestrings(np.asarray(full.coords)[:, :2])
                                .project(shapely.points(core[0][:2])))
                    if pos > 0.05:
                        con = np.asarray(ops.substring(full, 0.0, pos).coords)
                        parts[-1] = np.vstack([prev, con[1:-1]])
                        zone = shapely.buffer(shapely.linestrings(con[:, :2]), 1.0)
                        chain += [x for x in tmp if shapely.length(shapely.intersection(
                            shapely.linestrings(next(sg.line[:, :2] for sg in segs if sg.key == x[1:])), zone)) > 3.0]
                chain.append(f"bru:{k}")
            parts.append(core)
        # unit line: members joined by their connectors (a connector's last point is within snap of the next member)
        core = parts[0]
        for q in parts[1:]:
            core = np.vstack([core, q])
        line3 = _extend(segs, _extend(segs, core, +1, ext_m, chain), -1, ext_m, chain)
        if spec.get("trim_at_tunnels"):
            line3 = trim_at_tunnels(line3, core, tunnel_plan)
        ref = RefLine(line3[:, :2], tol_m=tol)
        mcore = [np.asarray(bru_all[k].line, float) for k in mem]
        sb_all = [np.sort(ref.st(c[[0, -1], :2])[0]) for c in mcore]
        sb = (sb_all[0][0], sb_all[-1][1])
        bws, wrules = [], []
        for k in mem:
            w_ = (bru_all[k].props.get("bredde_mm", 0) or 0) / 1000.0
            wrules.append("nvdb_bredde" if w_ > 0 else "default_deck_width")
            bws.append(w_ or region["params"]["default_deck_width_mm"] / 1000.0)
        wrule = wrules[0] if len(set(wrules)) == 1 else "mixed"
        w = bws[0]
        if len(mem) == 1:
            WL, WR = const_spline(0, ref.length, w / 2), const_spline(0, ref.length, w / 2)
            wdev = 0
        else:
            WL, WR, wdev = _unit_width(ref.length, sb_all, bws)
        mid = shapely.line_interpolate_point(shapely.linestrings(mcore[0][:, :2]), 0.5, normalized=True)
        feltm = []
        for c in mcore:
            midm = shapely.line_interpolate_point(shapely.linestrings(c[:, :2]), 0.5, normalized=True)
            on_ = [sg for sg in segs if shapely.linestrings(sg.line[:, :2]).distance(midm) <= 1.0]
            feltm.append(sorted({f for sg in on_ for f in str(sg.props.get("felt", "")).split(",") if f}))
        felt = feltm[0]
        nl = len(felt)
        lanes = list(np.round(np.linspace(-1, 1, nl + 1)[1:-1], 6)) if nl >= 2 else []
        if len(mem) > 1:
            lanes = sorted({x for f_ in feltm if len(f_) >= 2 for x in np.round(np.linspace(-1, 1, len(f_) + 1)[1:-1], 6)})
        L3 = shapely.linestrings(line3)
        dens = shapely.get_coordinates(shapely.line_interpolate_point(L3, np.arange(0, L3.length, 1.0)), include_z=True)
        s1, t1 = ref.st(dens[:, :2])
        so = np.arange(0.0, ref.length, 1.0)
        fr = np.array([-1.0, -0.5, 0.0, 0.5, 1.0])
        S_ = np.repeat(so, len(fr))
        Tt = np.tile(fr, len(so)) * (WL(S_) if len(mem) > 1 else w / 2)
        Pp = ref.point(S_, Tt)
        zd = raster_bilinear(data_root / region["inputs"]["dtm"]["path"], Pp)
        off = ~shapely.contains_xy(elev, Pp[:, 0], Pp[:, 1])
        inside = np.zeros(len(S_), bool)
        for a_, b_ in sb_all:
            inside |= ~((S_ < a_ - 2) | (S_ > b_ + 2))
        off &= ~inside
        w_dtm = np.where(np.isfinite(zd) & off, 1 / 0.15 ** 2, 0.0)
        obs = {"s": np.r_[s1, S_], "t": np.r_[t1, Tt], "z": np.r_[dens[:, 2], np.nan_to_num(zd)],
               "w": np.r_[np.full(len(s1), 1 / 0.05 ** 2), w_dtm], "src": np.r_[np.ones(len(s1), int), np.full(len(S_), 2)]}
        k_ = obs["w"] > 0
        info = {}
        a, b, c = fit_surface(obs["s"][k_], obs["t"][k_], obs["z"][k_], obs["w"][k_], 0.0, ref.length, h=5.0,
                              robust_iter=8, info=info)
        rw = np.zeros(len(obs["w"]))
        rw[k_] = info["robust_weight"]
        obs["robust_w"] = rw
        sections = [(0.0, float(sb_all[0][0]), "road", 0, "approach")]
        for i, (a_, b_) in enumerate(sb_all):
            if i:
                sections.append((float(sb_all[i - 1][1]), float(a_), "road", 0, "connector"))
            sections.append((float(a_), float(b_), "deck", 1, "deck"))
        sections.append((float(sb_all[-1][1]), ref.length, "road", 0, "approach"))
        road = Road(ref, a, b, c, WL, WR, sections=sections, lanes=lanes)
        st = property_stats(road, obs, k_, 5.0)
        st.update({"width_basis": "OBSERVED (NVDB Bredde)" if wrule == "nvdb_bredde" else "INFERRED (default)",
                   "width_mm": mm(w), "lane_count_basis": "OBSERVED (NVDB feltoversikt)" if nl else "none in source",
                   "chain": chain, "plan_source": "no.nvdb.bru + no.nvdb.vegnett (OBSERVED 3D centrelines)",
                   "plan_tol_mm": mm(tol), "src_codes": {"1": "nvdb_3d_z", "2": "dtm_off_elevated"}})
        if len(mem) > 1:
            st["unit"] = {"members": mem, "member_s_mm": [[mm(a_), mm(b_)] for a_, b_ in sb_all],
                          "connector_width_basis": "INFERRED (smoothstep between adjacent member Bredde)",
                          "member_width_mm": [mm(x) for x in bws], "width_fit_max_err_mm": wdev,
                          "connector_lane_basis": "INFERRED (previous member's feltoversikt)",
                          "rule": "BRG-4 S2 chain unit (one route, one Road)"}
        lane_tab = []
        for i, f_ in enumerate(feltm):
            s0_ = 0.0 if i == 0 else sb_all[i][0]
            s1_ = ref.length if i == len(feltm) - 1 else sb_all[i + 1][0]
            n_ = len(f_)
            if n_:
                lane_tab.append({"s0_mm": mm(s0_), "s1_mm": mm(s1_), "lanes": [
                    {"id": (j + 1) if j < n_ // 2 else -(j - n_ // 2 + 1), "type": "driving", "nvdb_felt": f_[j],
                     "width_mm": mm(bws[i] / n_),
                     "basis": "count OBSERVED, width INFERRED (equal split of Bredde)"} for j in range(n_)]})
        prov = builder.inputs["nvdb_bru"].provenance(steps=())
        from ..scene import combine_prov
        from ..terrain import TERRAIN_VERSION
        prov = combine_prov(prov, [builder.inputs["nvdb_vegnett"].provenance(),
                                    builder.inputs["dtm"].provenance(steps=(TERRAIN_VERSION,))], ())
        key = mem[0]
        replace = {(f.source_id, f.key) for f in feats if f.source_id == "no.nvdb.bru"
                   and any(f.key in (m_, m_ + "#abutment") for m_ in mem)}
        piers = {(f.source_id, f.key) for f in feats if f.cls == "bridge_pier"
                 and any(f.key.startswith(m_ + "#pier") for m_ in mem)}
        attrs = {"nvdb_name": str(bru_all[key].props.get("name", "")), "nvdb_bru": key,
                 "width_rule": wrule, "refline_lane_count": nl}
        if len(mem) > 1:
            attrs["nvdb_bru_members"] = ",".join(mem)
        out.append(Site(site_id=f"bru{key}", road=road, deck_level=1, replace=replace, piers=piers, prov=prov,
                        attrs=attrs, lanes=lane_tab, stats=st))
    return out, skipped


def _unit_width(L, sb_all, bws):
    """Width splines of a chain unit: each member's Bredde on its own span, the first/last Bredde on the outer
    approaches, a smoothstep (C1) over each connector. Fitted on a dense sample; returns (WL, WR, max error mm on
    the member spans, which are OBSERVED widths)."""
    s = np.arange(0.0, L + 1e-9, 0.5)
    t = np.full(len(s), bws[0])
    for i, (a_, b_) in enumerate(sb_all):
        t[(s >= a_) & (s <= b_)] = bws[i]
        if i + 1 < len(sb_all):
            c0, c1 = b_, sb_all[i + 1][0]
            m = (s > c0) & (s < c1)
            u = (s[m] - c0) / max(c1 - c0, 1e-9)
            t[m] = bws[i] + (bws[i + 1] - bws[i]) * u * u * (3 - 2 * u)
    t[s > sb_all[-1][1]] = bws[-1]
    sp = Spline1D.fit(s, t / 2.0, np.ones(len(s)), 0.0, L, 1.0, 1e-9)
    err = 0.0
    for i, (a_, b_) in enumerate(sb_all):
        m = (s >= a_) & (s <= b_)
        err = max(err, float(np.abs(sp(s[m]) - bws[i] / 2.0).max()) * 2.0)
    return sp, sp, mm(err)


# ---------------------------------------------------------------------------------------------------------------------
# Netherlands
# ---------------------------------------------------------------------------------------------------------------------
def chain_nwb(nwb, lines, wvk_id, ext_m):
    from .sites import chain_nwb as _c
    return _c(nwb, lines, wvk_id, ext_m)


def nl_sites(builder, feats, spec: dict, data_root):
    from ..pointcloud import DeckFit
    from ..scene import combine_prov
    region = builder.region
    nwb = json.loads((data_root / region["inputs"]["nwb_wegvakken"]["path"]).read_bytes())
    lines = {}
    for f in nwb["features"]:
        g = shapely.line_merge(shapely.from_geojson(json.dumps(f["geometry"])))
        if g.geom_type == "MultiLineString":
            g = max(shapely.get_parts(g), key=lambda x: (x.length, x.wkb))
        lines[str(f["properties"]["wvk_id"])] = shapely.get_coordinates(g)[:, :2]
    fits = {d["group_id"]: d for d in json.loads((data_root / region["inputs"]["deck_fits"]["path"]).read_bytes())["decks"]}
    elev = up_union(feats, lambda f: level_of(f) >= 1)
    out, skipped = [], []
    tol = spec.get("plan_tol_mm", 100) / 1000.0
    for s in spec["sites"]:
        wvk, grp = str(s.get("wvk", "") or ""), s["group"]
        wvk_basis = "region config"
        ax = str(fits.get(grp, {}).get("axis_source", ""))
        if not wvk and ax.startswith("nwb:"):
            # BRG-3: no wegvak configured -> the deck fit's own NWB axis (the PC-1 fit already chose it for this
            # group); recorded, never guessed from geometry
            wvk, wvk_basis = ax[4:], "deck fit axis_source"
        sid = s.get("id", f"nwb{wvk}")
        if wvk not in lines or grp not in fits:
            skipped.append({"site": sid, "reason": "NWB wegvak or deck fit group missing"})
            continue
        xy, chain = chain_nwb(nwb, lines, wvk, s.get("ext_mm", 80000) / 1000.0)
        ref = RefLine(xy, tol_m=s.get("plan_tol_mm", spec.get("plan_tol_mm", 100)) / 1000.0)
        members = [f for f in feats if level_of(f) >= 1 and f.attrs.get("deck_fit_group") == grp and not f.lines]
        deck = up_union(members, lambda f: True)
        func = lambda f: str(f.attrs.get("src_functie", ""))
        carriage = up_union(feats, lambda f: f.cls == "road" and func(f).startswith(("rijbaan", "ov-baan")))
        transport = up_union(feats, lambda f: f.cls in ("road", "road_verge", "deck_surface", "bridge_structure")
                             and (level_of(f) == 0 or f.attrs.get("deck_fit_group") == grp))
        others = [shapely.linestrings(lines[o]) for o in s.get("others", []) if o in lines]
        sg = np.arange(0.0, ref.length, 2.0)
        s_f = np.arange(0.0, ref.length, 0.25)
        inside = shapely.contains_xy(deck, *ref.xy(s_f).T)
        sec = [(float(s_f[a]), float(s_f[b])) for a, b in runs(inside) if s_f[b] - s_f[a] > 5.0]
        if s.get("width") == "transport" and sec:          # the whole deck width is ONE cross-section
            WL, WR, cover = deck_width(ref, deck, transport, sg, sec, s.get("wmax_mm", 30000) / 1000.0)
        else:
            WL, WR, cover = width_profile(ref, carriage, sg, others)
        capped = 0
        if not sec:
            skipped.append({"site": sid, "reason": "reference line not on the deck group"})
            continue
        fit = DeckFit.from_record(fits[grp])
        so = np.arange(0.0, ref.length, 1.0)
        fr = np.array([-1.0, -0.6, -0.25, 0.0, 0.25, 0.6, 1.0])
        S_ = np.repeat(so, len(fr))
        F_ = np.tile(fr, len(so))
        Tt = np.where(F_ >= 0, F_ * WL(S_), F_ * WR(S_))
        Pp = ref.point(S_, Tt)
        zf, code = fit.z_at(Pp[:, 0], Pp[:, 1], apply_ramps=False)
        sig = np.asarray(fit.seg_sigma_mm, float) / 1000.0
        u = np.clip(np.floor(((shapely.line_locate_point(fit.axis(), shapely.points(Pp)) - fit.s0_mm / 1000)
                              / (fit.h_mm / 1000))).astype(int), 0, len(sig) - 1)
        sd = np.maximum(sig[u], 0.03)
        w_fit = np.where(np.isin(code, (1, 4)), 1 / sd ** 2, np.where(code == 2, 0.1 / sd ** 2, 0.0))
        w_fit = np.where(shapely.contains_xy(deck, Pp[:, 0], Pp[:, 1]) | (code == 4), w_fit, 0.0)
        zd = raster_bilinear(data_root / region["inputs"]["ahn4_dtm"]["path"], Pp)
        w_dtm = np.where(np.isfinite(zd) & ~shapely.contains_xy(elev, Pp[:, 0], Pp[:, 1]), 1 / 0.05 ** 2, 0.0)
        obs = {"s": np.r_[S_, S_], "t": np.r_[Tt, Tt], "z": np.r_[np.nan_to_num(zf), np.nan_to_num(zd)],
               "w": np.r_[w_fit, w_dtm], "src": np.r_[np.full(len(S_), 1), np.full(len(S_), 2)]}
        k = obs["w"] > 0
        info = {}
        a, b, c = fit_surface(obs["s"][k], obs["t"][k], obs["z"][k], obs["w"][k], 0.0, ref.length, h=5.0,
                              robust_iter=8, info=info)
        rw = np.zeros(len(obs["w"]))
        rw[k] = info["robust_weight"]
        obs["robust_w"] = rw
        sections, prev = [], 0.0
        lvl = int(max(level_of(f) for f in members))
        for sa, sb in sec:
            sections += [(prev, sa, "road", 0, "approach"), (sa, sb, "deck", lvl, "deck")]
            prev = sb
        sections.append((prev, ref.length, "road", 0, "approach"))
        sections = [x for x in sections if x[1] - x[0] > 0.5]
        # an approach ends before the first station where its inner-curve offset would reach 0.85 of the radius (the
        # strip would fold at NWB junction kinks): truncation recorded, never a silent width edit
        sk = np.arange(0.0, ref.length, 0.5)
        kk = ref.kappa(sk)
        risk = ((kk > 0) & (WL(sk) * kk > 0.85)) | ((kk < 0) & (WR(sk) * -kk > 0.85)) | (WL(sk) < 1.0) | (WR(sk) < 1.0)
        d0, d1 = sec[0][0], sec[-1][1]
        lo = sk[(sk < d0) & risk]
        hi = sk[(sk > d1) & risk]
        s_lo = float(lo.max()) + 0.5 if len(lo) else 0.0
        s_hi = float(hi.min()) - 0.5 if len(hi) else ref.length
        if risk[(sk >= d0) & (sk <= d1)].any():
            rr = risk & (sk >= d0) & (sk <= d1)
            skipped.append({"site": sid, "reason": "deck section offset exceeds half the curve radius (strip folds)"
                            " or the width collapses", "stations": int(rr.sum()),
                            "s_mm": [mm(x) for x in sk[rr][:5]], "wl_mm": [mm(x) for x in WL(sk[rr][:5])],
                            "wr_mm": [mm(x) for x in WR(sk[rr][:5])],
                            "kappa_milli": [int(round(1000 * x)) for x in kk[rr][:5]]})
            continue
        sections = [(max(a, s_lo), min(b, s_hi), k_, l_, n_) for a, b, k_, l_, n_ in sections
                    if min(b, s_hi) - max(a, s_lo) > 0.5]
        capped = {"approach_start_mm": mm(s_lo), "approach_end_mm": mm(s_hi)}
        road = Road(ref, a, b, c, WL, WR, sections=sections)
        st = property_stats(road, obs, k, 5.0)
        # lane table (semantic): BGT functie of the polygons crossed by the cross-section every 10 m
        lane_tab = nl_lane_table(road, feats, grp)
        st.update({"width_basis": f"INFERRED (BGT {'transport' if s.get('width') == 'transport' else 'rijbaan'} polygon"
                                  f" ray-cast, coverage {int(round(cover * 1000))} permille)",
                   "lane_count_basis": "none in NWB/BGT (types from BGT functie: OBSERVED; widths INFERRED)",
                   "chain": chain, "plan_source": "nl.nwb.wegvakken (OBSERVED centreline)", "wvk_basis": wvk_basis,
                   "fold_truncation": capped,
                   "plan_tol_mm": mm(ref.max_dev_m if ref.max_dev_m > tol else tol),
                   "src_codes": {"1": "pc1_deck_fit", "2": "ahn4_dtm_off_elevated"}})
        prov = builder.inputs["nwb_wegvakken"].provenance(steps=())
        prov = combine_prov(prov, [builder.inputs["deck_fits"].provenance(), builder.inputs["bgt_wegdeel"].provenance(),
                                   builder.inputs["ahn4_dtm"].provenance()], ())
        replace = {(f.source_id, f.key) for f in members}
        replace |= {(f.source_id, f.key) for f in feats if f.cls == "bridge_abutment"
                    and any(f.key == m.key + "#abutment" for m in members)}
        shapely.prepare(deck)
        piers = set()
        for f in feats:
            if f.cls == "bridge_pier" and len(f.verts):
                c0 = f.verts[:, :2].mean(0)
                if shapely.contains_xy(deck, c0[0], c0[1]):
                    piers.add((f.source_id, f.key))
        out.append(Site(site_id=sid, road=road, deck_level=lvl, replace=replace, piers=piers, prov=prov,
                        attrs={"nwb_wvk": wvk, "deck_fit_group": grp,
                               "width_rule": f"bgt_{s.get('width', 'rijbaan')}_raycast"},
                        lanes=lane_tab, stats=st))
    return out, skipped


def raycast(ref, poly, s_arr, wmax):
    P, Nn = ref.xy(s_arr), ref.normal(s_arr)
    wl, wr = np.full(len(s_arr), np.nan), np.full(len(s_arr), np.nan)
    for k, (p, n) in enumerate(zip(P, Nn)):
        g = shapely.intersection(shapely.linestrings([p - wmax * n, p + wmax * n]), poly)
        for part in sorted(shapely.get_parts(g), key=lambda x: x.distance(shapely.points(p))):
            if part.geom_type == "LineString" and part.length >= 0.5 and part.distance(shapely.points(p)) <= 1.5:
                tt = (shapely.get_coordinates(part) - p) @ n
                wl[k], wr[k] = max(tt.max(), 0.0), max(-tt.min(), 0.0)
                break
    return wl, wr


def deck_width(ref, deck, transport, sg, sec, wmax, wmin=1.5):
    """Deck sections: ray-cast to the group's deck outline (all its BGT pieces: carriageways, tram, cycle, foot).
    Approaches: ray-cast to the contiguous level-0 transport polygons, capped at the width of the nearest deck end
    (an approach never widens beyond the deck it lands). INFERRED (BGT polygon geometry)."""
    on = np.zeros(len(sg), bool)
    for a, b in sec:
        on |= (sg >= a) & (sg <= b)
    wl_d, wr_d = raycast(ref, deck, sg, wmax)
    wl_t, wr_t = raycast(ref, transport, sg, wmax)
    wl, wr = np.where(on, wl_d, wl_t), np.where(on, wr_d, wr_t)
    ends = [(a, np.flatnonzero(on & (sg >= a))[:3]) for a, _ in sec] + [(b, np.flatnonzero(on & (sg <= b))[-3:]) for _, b in sec]
    for k in np.flatnonzero(~on):
        e = min(ends, key=lambda x: abs(x[0] - sg[k]))[1]
        if len(e):
            wl[k] = min(wl[k], np.nanmax(wl_d[e]) if np.isfinite(wl_d[e]).any() else wl[k])
            wr[k] = min(wr[k], np.nanmax(wr_d[e]) if np.isfinite(wr_d[e]).any() else wr[k])
    ok = np.isfinite(wl) & np.isfinite(wr)
    wl, wr = np.clip(wl, wmin, wmax), np.clip(wr, wmin, wmax)
    L = ref.length
    WL = Spline1D.fit(sg[ok], wl[ok], np.ones(ok.sum()), 0.0, L, 10.0, 1e3, order=2, prior=(float(np.median(wl[ok])), 1e-3))
    WR = Spline1D.fit(sg[ok], wr[ok], np.ones(ok.sum()), 0.0, L, 10.0, 1e3, order=2, prior=(float(np.median(wr[ok])), 1e-3))
    return WL, WR, float(ok.mean())


def curvature_cap(ref, WL, WR, frac=0.5, step=1.0):
    """Offsets on the inner side of a curve are limited to frac / |kappa| (the strip must not fold); the capped
    widths are refitted (INFERRED) and the capped share is reported."""
    sg = np.r_[np.arange(0.0, ref.length, step), ref.length]
    k = ref.kappa(sg)
    wl, wr = WL(sg), WR(sg)
    with np.errstate(divide="ignore"):
        cap = frac / np.maximum(np.abs(k), 1e-9)
    wl2 = np.where(k > 0, np.minimum(wl, cap), wl)
    wr2 = np.where(k < 0, np.minimum(wr, cap), wr)
    hit = (wl2 < wl - 1e-6) | (wr2 < wr - 1e-6)
    if not hit.any():
        return WL, WR, 0
    lo = np.minimum.accumulate                       # keep the refit below the cap: fit, then clip by a 2nd pass
    W1 = Spline1D.fit(sg, wl2, np.ones(len(sg)), 0.0, ref.length, 2.0, 10.0, order=2)
    W2 = Spline1D.fit(sg, wr2, np.ones(len(sg)), 0.0, ref.length, 2.0, 10.0, order=2)
    return W1, W2, int(round(1000 * hit.mean()))


def nl_lane_table(road: Road, feats, grp, step=10.0):
    """Every `step` m: ordered BGT functie runs along the cross-section from right (-wr) to left (+wl)."""
    cand = [f for f in feats if not f.lines and len(f.tris) and f.cls in ("road", "road_verge", "deck_surface")
            and (level_of(f) == 0 or f.attrs.get("deck_fit_group") == grp)]
    polys, names = [], []
    for f in cand:
        P = f.verts[np.asarray(f.tris, np.int64)]
        k = _tri_normals_z(P) > 1e-9
        if k.any():
            polys.append(shapely.union_all(shapely.polygons(P[k][:, :, :2])))
            names.append(str(f.attrs.get("src_functie", f.cls)) + ("@deck" if level_of(f) >= 1 else ""))
    if not polys:
        return []
    tree = shapely.STRtree(polys)
    tab = []
    for s in np.arange(step / 2, road.ref.length, step):
        t = np.linspace(-float(road.wr([s])[0]), float(road.wl([s])[0]), 41)
        pts = road.ref.point(np.full(len(t), s), t)
        pi, gi = tree.query(shapely.points(pts), predicate="intersects")
        lab = np.full(len(t), "", dtype=object)
        for p_, g_ in sorted(zip(pi.tolist(), gi.tolist())):
            if not lab[p_] or level_of(cand[g_]) >= 1:
                lab[p_] = names[g_]
        lanes, j = [], 0
        while j < len(t):
            e = j
            while e + 1 < len(t) and lab[e + 1] == lab[j]:
                e += 1
            lanes.append({"type": lab[j] or "none", "t0_mm": mm(t[j]), "t1_mm": mm(t[e]),
                          "basis": "type OBSERVED (BGT functie), width INFERRED"})
            j = e + 1
        tab.append({"s_mm": mm(s), "lanes": lanes})
    return tab
