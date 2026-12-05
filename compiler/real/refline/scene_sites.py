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
    ext_m = spec.get("ext_mm", 60000) / 1000.0
    tol = spec.get("plan_tol_mm", 100) / 1000.0
    out, skipped = [], []
    for key in keys:
        if key not in bru_all or key not in deck_keys:
            skipped.append({"site": f"bru:{key}", "reason": "no NVDB Bru object / no emitted deck"})
            continue
        bru = bru_all[key]
        core = np.asarray(bru.line, float)
        if core.shape[1] < 3:
            skipped.append({"site": f"bru:{key}", "reason": "NVDB Bru line has no Z"})
            continue
        chain = [f"bru:{key}"]

        def extend(cur, side):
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
        line3 = extend(extend(core, +1), -1)
        ref = RefLine(line3[:, :2], tol_m=tol)
        sb = np.sort(ref.st(core[[0, -1], :2])[0])
        w = (bru.props.get("bredde_mm", 0) or 0) / 1000.0
        wrule = "nvdb_bredde" if w > 0 else "default_deck_width"
        w = w or region["params"]["default_deck_width_mm"] / 1000.0
        WL, WR = const_spline(0, ref.length, w / 2), const_spline(0, ref.length, w / 2)
        mid = shapely.line_interpolate_point(shapely.linestrings(core[:, :2]), 0.5, normalized=True)
        on = [sg for sg in segs if shapely.linestrings(sg.line[:, :2]).distance(mid) <= 1.0]
        felt = sorted({f for sg in on for f in str(sg.props.get("felt", "")).split(",") if f})
        nl = len(felt)
        lanes = list(np.round(np.linspace(-1, 1, nl + 1)[1:-1], 6)) if nl >= 2 else []
        L3 = shapely.linestrings(line3)
        dens = shapely.get_coordinates(shapely.line_interpolate_point(L3, np.arange(0, L3.length, 1.0)), include_z=True)
        s1, t1 = ref.st(dens[:, :2])
        so = np.arange(0.0, ref.length, 1.0)
        fr = np.array([-1.0, -0.5, 0.0, 0.5, 1.0])
        S_ = np.repeat(so, len(fr))
        Tt = np.tile(fr, len(so)) * (w / 2)
        Pp = ref.point(S_, Tt)
        zd = raster_bilinear(data_root / region["inputs"]["dtm"]["path"], Pp)
        off = ~shapely.contains_xy(elev, Pp[:, 0], Pp[:, 1]) & ((S_ < sb[0] - 2) | (S_ > sb[1] + 2))
        w_dtm = np.where(np.isfinite(zd) & off, 1 / 0.15 ** 2, 0.0)
        obs = {"s": np.r_[s1, S_], "t": np.r_[t1, Tt], "z": np.r_[dens[:, 2], np.nan_to_num(zd)],
               "w": np.r_[np.full(len(s1), 1 / 0.05 ** 2), w_dtm], "src": np.r_[np.ones(len(s1), int), np.full(len(S_), 2)]}
        k = obs["w"] > 0
        info = {}
        a, b, c = fit_surface(obs["s"][k], obs["t"][k], obs["z"][k], obs["w"][k], 0.0, ref.length, h=5.0,
                              robust_iter=8, info=info)
        rw = np.zeros(len(obs["w"]))
        rw[k] = info["robust_weight"]
        obs["robust_w"] = rw
        sections = [(0.0, float(sb[0]), "road", 0, "approach"), (float(sb[0]), float(sb[1]), "deck", 1, "deck"),
                    (float(sb[1]), ref.length, "road", 0, "approach")]
        road = Road(ref, a, b, c, WL, WR, sections=sections, lanes=lanes)
        st = property_stats(road, obs, k, 5.0)
        st.update({"width_basis": "OBSERVED (NVDB Bredde)" if wrule == "nvdb_bredde" else "INFERRED (default)",
                   "width_mm": mm(w), "lane_count_basis": "OBSERVED (NVDB feltoversikt)" if nl else "none in source",
                   "chain": chain, "plan_source": "no.nvdb.bru + no.nvdb.vegnett (OBSERVED 3D centrelines)",
                   "plan_tol_mm": mm(tol), "src_codes": {"1": "nvdb_3d_z", "2": "dtm_off_elevated"}})
        lane_tab = [{"s0_mm": 0, "s1_mm": mm(ref.length), "lanes": [
            {"id": (i + 1) if i < nl // 2 else -(i - nl // 2 + 1), "type": "driving", "nvdb_felt": felt[i],
             "width_mm": mm(w / nl), "basis": "count OBSERVED, width INFERRED (equal split of Bredde)"}
            for i in range(nl)]}] if nl else []
        prov = builder.inputs["nvdb_bru"].provenance(steps=())
        from ..scene import combine_prov
        from ..terrain import TERRAIN_VERSION
        prov = combine_prov(prov, [builder.inputs["nvdb_vegnett"].provenance(),
                                    builder.inputs["dtm"].provenance(steps=(TERRAIN_VERSION,))], ())
        replace = {(f.source_id, f.key) for f in feats if f.source_id == "no.nvdb.bru"
                   and f.key in (key, key + "#abutment")}
        piers = {(f.source_id, f.key) for f in feats if f.cls == "bridge_pier" and f.key.startswith(key + "#pier")}
        out.append(Site(site_id=f"bru{key}", road=road, deck_level=1, replace=replace, piers=piers, prov=prov,
                        attrs={"nvdb_name": str(bru.props.get("name", "")), "nvdb_bru": key,
                               "width_rule": wrule, "refline_lane_count": nl},
                        lanes=lane_tab, stats=st))
    return out, skipped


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
