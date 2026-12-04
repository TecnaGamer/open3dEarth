"""REF-1 prototype sites: build reference-line roads for difficult bridges from the region's raw inputs and PC-1 fits,
convert to the release frame, and evaluate them against the delivered M2-c release with the delivered-artifact
validators (compiler/validate: continuity/landing joint samples) and the exact ownership gate (window claims).
Read-only on the release and on raw inputs. Prototype code: not part of the compiler."""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import shapely

from ... import product_formats as pf
from ...ownership_exact import Claim, validate as gate_validate
from ...validate import landing as V_landing
from ...validate.artifacts import artifact_digests, load_scene, resolve_release, scene_from_features
from ...validate.policy import DEFAULT_POLICY
from ..pointcloud import DeckFit
from .build import DATA, Datum, fit_surface, raster_bilinear, runs, width_profile
from .core import RefLine, Road

REPO = Path(__file__).resolve().parents[3]
DECK_CLASSES = ("road", "road_verge", "bridge_structure", "deck_surface")


class ReleaseCtx:
    def __init__(self, release_dir):
        self.rel = resolve_release(release_dir)
        t0 = time.perf_counter()
        self.sc = load_scene(self.rel, artifact_digests(self.rel), check_products=False)
        self.load_s = time.perf_counter() - t0
        self.region_name = self.sc.meta["region"]
        self.frame_record = self.sc.meta["frame_record"]
        self._records = None

    def records(self):
        if self._records is None:
            self._records = pf.read_features(self.rel)
        return self._records

    def union_of(self, fmask, up_only=True):
        sc = self.sc
        k = fmask[sc.S] & ~sc.vertical_mask()
        if up_only:
            k &= sc.normal[:, 2] > 0
        polys, _ = sc.tri_polys()
        return shapely.union_all(polys[np.flatnonzero(k)], grid_size=0.001)

    def top_z(self, exy, fmask):
        sc = self.sc
        tm = fmask[sc.S] & sc.up_mask()
        pi, ti, z = sc.surfaces_at(exy, tm)
        out = np.full(len(exy), np.nan)
        np.fmax.at(out, pi, z)
        return out


def to_src(datum, geom_enu):
    return shapely.transform(geom_enu, lambda c: datum.src_xy(c))


def stats(v):
    v = np.abs(np.asarray(v, float))
    v = v[np.isfinite(v)]
    if not len(v):
        return None
    return {"n": int(len(v)), "p50_mm": round(float(np.percentile(v, 50)) * 1000, 1),
            "p95_mm": round(float(np.percentile(v, 95)) * 1000, 1), "max_mm": round(float(v.max()) * 1000, 1)}


# ---------------------------------------------------------------------------------------------------------------------
# Rotterdam: NWB carriageway + PC-1 deck fit + AHN4 DTM
# ---------------------------------------------------------------------------------------------------------------------
def rotterdam_road(ctx: ReleaseCtx, wvk_id: str, other_ids=(), fit_group="deckgrp-710e805d5ce2c018", deck_level=3,
                   s_clip=None, lam=(2e3, 2e4, 2e6), ext_m=80.0, robust_iter=8):
    T = {}
    t0 = time.perf_counter()
    region = json.loads((REPO / "compiler/real/regions/rotterdam_slice1.json").read_bytes())
    nwb = json.loads((DATA / region["inputs"]["nwb_wegvakken"]["path"]).read_bytes())
    lines = {}
    for f in nwb["features"]:
        g = shapely.line_merge(shapely.from_geojson(json.dumps(f["geometry"])))
        if g.geom_type == "MultiLineString":           # keep the longest part (recorded by the caller if it matters)
            g = max(shapely.get_parts(g), key=lambda x: x.length)
        lines[str(f["properties"]["wvk_id"])] = shapely.get_coordinates(g)[:, :2]
    xy, chain = chain_nwb(nwb, lines, wvk_id, ext_m)
    ref = RefLine(xy, tol_m=0.10)
    T["refline_s"] = time.perf_counter() - t0
    x0, y0 = xy.min(axis=0) - 60
    x1, y1 = xy.max(axis=0) + 60
    datum = Datum(region, ctx.frame_record, (x0, y0, x1, y1))
    sc = ctx.sc
    # carriageway polygons (BGT wegdeel functie rijbaan*, any level) and the deck footprint of the fit group
    func = np.array([str(a.get("src_functie", "")) for a in sc.attrs], dtype=object)
    grp = np.array([str(a.get("deck_fit_group", "")) for a in sc.attrs], dtype=object)
    rijbaan = (sc.cls == "road") & np.array([f.startswith("rijbaan") for f in func])
    deckf = (sc.level >= 1) & np.isin(sc.cls, DECK_CLASSES) & (grp == fit_group)
    elevated = (sc.level >= 1)
    t1 = time.perf_counter()
    carriage_src = to_src(datum, ctx.union_of(rijbaan))
    deck_src = to_src(datum, ctx.union_of(deckf))
    elev_src = to_src(datum, ctx.union_of(elevated))
    T["footprints_s"] = time.perf_counter() - t1
    others = [shapely.linestrings(lines[o]) for o in other_ids]
    sg = np.arange(0.0, ref.length, 2.0)
    WL, WR, cover = width_profile(ref, carriage_src, sg, others)
    # deck sections: reference line inside the deck footprint
    s_f = np.arange(0.0, ref.length, 0.25)
    inside = shapely.contains_xy(deck_src, *ref.xy(s_f).T)
    sec = [(float(s_f[a]), float(s_f[b])) for a, b in runs(inside) if s_f[b] - s_f[a] > 5.0]
    # observations on an (s, t) grid: PC-1 fit (OBSERVED codes 1/4; interp 2 down-weighted), DTM off any elevated deck
    fits = json.loads((DATA / region["inputs"]["deck_fits"]["path"]).read_bytes())["decks"]
    fit = DeckFit.from_record(next(d for d in fits if d["group_id"] == fit_group))
    so = np.arange(0.0, ref.length, 1.0)
    fr = np.array([-1.0, -0.6, -0.25, 0.0, 0.25, 0.6, 1.0])
    S_ = np.repeat(so, len(fr))
    F_ = np.tile(fr, len(so))
    Tt = np.where(F_ >= 0, F_ * WL(S_), F_ * WR(S_))
    P = ref.point(S_, Tt)
    zf, code = fit.z_at(P[:, 0], P[:, 1], apply_ramps=False)
    sig = np.asarray(fit.seg_sigma_mm, float) / 1000.0
    u = np.clip(np.floor(((shapely.line_locate_point(fit.axis(), shapely.points(P)) - fit.s0_mm / 1000)
                           / (fit.h_mm / 1000))).astype(int), 0, len(sig) - 1)
    sd = np.maximum(sig[u], 0.03)
    w_fit = np.where(np.isin(code, (1, 4)), 1 / sd ** 2, np.where(code == 2, 0.1 / sd ** 2, 0.0))
    in_deck_poly = shapely.contains_xy(deck_src, P[:, 0], P[:, 1])
    w_fit = np.where(in_deck_poly | (code == 4), w_fit, 0.0)       # fit only on the deck polygons it was made for
    zd = raster_bilinear(DATA / region["inputs"]["ahn4_dtm"]["path"], P)
    off_elev = ~shapely.contains_xy(elev_src, P[:, 0], P[:, 1])
    w_dtm = np.where(np.isfinite(zd) & off_elev, 1 / 0.05 ** 2, 0.0)
    obs = {"s": np.r_[S_, S_], "t": np.r_[Tt, Tt], "z": np.r_[np.nan_to_num(zf), np.nan_to_num(zd)],
           "w": np.r_[w_fit, w_dtm], "src": np.r_[np.full(len(S_), 1), np.full(len(S_), 2)], "P": np.r_[P, P],
           "code": np.r_[code, np.zeros(len(S_), int)]}
    k = obs["w"] > 0
    t2 = time.perf_counter()
    info = {}
    a, b, c = fit_surface(obs["s"][k], obs["t"][k], obs["z"][k], obs["w"][k], 0.0, ref.length, h=5.0, lam=lam,
                          robust_iter=robust_iter, info=info)
    rw = np.zeros(len(obs["w"]))
    rw[k] = info["robust_weight"]
    obs["robust_w"] = rw
    obs["rejected"] = {int(src): int(((obs["src"] == src) & k & (rw == 0)).sum()) for src in (1, 2)}
    T["profile_fit_s"] = time.perf_counter() - t2
    sections = []
    s_prev = 0.0
    for sa, sb in sec:
        sections.append((s_prev, sa, "road", 0, "approach"))
        sections.append((sa, sb, "deck", deck_level, "deck"))
        s_prev = sb
    sections.append((s_prev, ref.length, "road", 0, "approach"))
    road = Road(ref, a, b, c, WL, WR, sections=sections,
                prov={"chain": chain, "plan": f"nl.nwb.wegvakken:{wvk_id} (OBSERVED centreline, C2 smoothing <= {ref.max_dev_m:.3f} m)",
                      "elevation": f"nl.ahn4.deckfit:{fit_group} codes 1/4 (OBSERVED) + nl.ahn4.dtm05 off-deck (OBSERVED);"
                                   " joint penalised fit (INFERRED between observations)",
                      "crossfall": "same joint fit b(s) (OBSERVED where lateral observations exist)",
                      "width": f"BGT wegdeel rijbaan ray-cast, capped at half distance to {list(other_ids)} (INFERRED);"
                               f" coverage {cover:.2f}"})
    T["total_build_s"] = time.perf_counter() - t0
    return {"road": road, "datum": datum, "obs": obs, "timing": T, "deck_src": deck_src, "elev_src": elev_src,
            "fit": fit, "carriage_src": carriage_src, "region": region}


def chain_nwb(nwb, lines, wvk_id, ext_m):
    """Extend a wegvak through its junctions (jte_id_beg / jte_id_end) by the continuation with the smallest heading
    change (<= 35 deg), until ext_m beyond each end: the approach roads join the SAME reference line."""
    props = {str(f["properties"]["wvk_id"]): f["properties"] for f in nwb["features"]}
    at = {}
    for k, p in props.items():
        at.setdefault(p["jte_id_beg"], []).append(k)
        at.setdefault(p["jte_id_end"], []).append(k)

    def hd(a, b):
        d = b - a
        return np.arctan2(d[1], d[0])
    xy = lines[wvk_id]
    chain = [wvk_id]
    used = {wvk_id}
    for side in ("end", "beg"):
        node = props[wvk_id]["jte_id_end" if side == "end" else "jte_id_beg"]
        cur = xy if side == "end" else xy[::-1]
        ext = 0.0
        while ext < ext_m:
            h0 = hd(cur[-2], cur[-1])
            best = None
            for k in at.get(node, []):
                if k in used:
                    continue
                c = lines[k] if props[k]["jte_id_beg"] == node else lines[k][::-1]
                if np.hypot(*(c[0] - cur[-1])) > 0.5:
                    continue
                dh = abs((hd(c[0], c[min(1, len(c) - 1)]) - h0 + np.pi) % (2 * np.pi) - np.pi)
                if dh < np.radians(35) and (best is None or dh < best[0]):
                    best = (dh, k, c)
            if best is None:
                break
            _, k, c = best
            used.add(k)
            chain.append(("+" if side == "end" else "-") + k)
            cur = np.vstack([cur, c[1:]])
            ext += float(np.hypot(*np.diff(c, axis=0).T).sum())
            node = props[k]["jte_id_end"] if props[k]["jte_id_beg"] == node else props[k]["jte_id_beg"]
        xy = cur if side == "end" else cur[::-1]
    return xy, chain


# ---------------------------------------------------------------------------------------------------------------------
# Bergen: NVDB Bru centreline + NVDB vegnett approaches (3D, NN2000) + Hoydedata DTM
# ---------------------------------------------------------------------------------------------------------------------
def bergen_road(ctx: ReleaseCtx, bru_key: str, ext_m=80.0, lam=(2e3, 2e4, 2e6), lane_w=None, robust_iter=8):
    from types import SimpleNamespace
    from shapely import ops
    from .. import sources_no as SN
    T = {}
    t0 = time.perf_counter()
    region = json.loads((REPO / "compiler/real/regions/bergen_slice1.json").read_bytes())
    bbox = tuple(np.asarray(region["bbox_mm"], float) / 1000.0)
    inp = lambda k: SimpleNamespace(path=DATA / region["inputs"][k]["path"], name=k)
    bru = {b.key: b for b in SN.load_nvdb_objects(inp("nvdb_bru"), bbox)[0]}[bru_key]
    segs = [sg for sg in SN.load_nvdb_segments(inp("nvdb_vegnett"), bbox)[0]
            if sg.props["detaljniva"] != "Vegtrase" and not sg.props["z_sentinel"]]
    core = bru.line
    chain = [f"bru:{bru_key}"]

    def extend(cur, side):
        out, ext = cur, 0.0
        while ext < ext_m:
            end, prev = (out[-1], out[-2]) if side > 0 else (out[0], out[1])
            d0 = (end[:2] - prev[:2]) / max(np.hypot(*(end[:2] - prev[:2])), 1e-9)
            best = None
            for sg in segs:
                L = shapely.linestrings(sg.line)
                if L.distance(shapely.points(end[:2])) > 1.5:
                    continue
                pos = L.project(shapely.points(end[:2]))
                for a, b in ((pos, L.length), (pos, 0.0)):
                    if abs(b - a) < 3.0:
                        continue
                    sub = ops.substring(L, a, b)
                    c = np.asarray(sub.coords)
                    if c.shape[1] < 3:
                        continue
                    dd = c[min(2, len(c) - 1), :2] - c[0, :2]
                    dd = dd / max(np.hypot(*dd), 1e-9)
                    ang = np.degrees(np.arccos(np.clip(dd @ d0, -1, 1)))
                    if ang < 35 and (best is None or ang < best[0]):
                        best = (ang, sg.key, c)
            if best is None:
                break
            _, k, c = best
            Lc = shapely.linestrings(c)
            if Lc.length > ext_m - ext + 1.0:                       # cap the continuation at the extension length
                c = np.asarray(ops.substring(Lc, 0.0, ext_m - ext + 1.0).coords)
            chain.append(("+" if side > 0 else "-") + k)
            ext += float(np.hypot(*np.diff(c[:, :2], axis=0).T).sum())
            out = np.vstack([out, c[1:]]) if side > 0 else np.vstack([c[::-1][:-1], out])
        return out
    line3 = extend(extend(core, +1), -1)
    ref = RefLine(line3[:, :2], tol_m=0.10)
    T["refline_s"] = time.perf_counter() - t0
    x0, y0 = line3[:, :2].min(0) - 60
    x1, y1 = line3[:, :2].max(0) + 60
    datum = Datum(region, ctx.frame_record, (x0, y0, x1, y1))
    sc = ctx.sc
    keym = np.array([any(k[0] == "no.nvdb.bru" and k[1] == bru_key for k in e) for e in sc.ext])
    elev_src = to_src(datum, ctx.union_of(sc.level >= 1))
    sb = np.sort(ref.st(core[[0, -1], :2])[0])
    w = bru.props.get("bredde_mm", 0) / 1000.0 or 7.0
    WL = WR = None
    from .core import const_spline
    WL, WR = const_spline(0, ref.length, w / 2), const_spline(0, ref.length, w / 2)
    # lanes: NVDB feltoversikt of the segments on the deck (count OBSERVED; equal widths INFERRED)
    on = [sg for sg in segs if shapely.linestrings(sg.line[:, :2]).buffer(1.0).contains(
        shapely.line_interpolate_point(shapely.linestrings(core[:, :2]), 0.5, normalized=True))]
    felt = sorted({f for sg in on for f in sg.props["felt"].split(",") if f})
    nl = len(felt)
    lanes = list(np.round(np.linspace(-1, 1, nl + 1)[1:-1], 6)) if nl >= 2 else []
    # observations: NVDB 3D centreline (1 m densified, OBSERVED) + DTM off every elevated footprint (lateral)
    L3 = shapely.linestrings(line3)
    dens = shapely.get_coordinates(shapely.line_interpolate_point(L3, np.arange(0, L3.length, 1.0)), include_z=True)
    s1, t1 = ref.st(dens[:, :2])
    so = np.arange(0.0, ref.length, 1.0)
    fr = np.array([-1.0, -0.5, 0.0, 0.5, 1.0])
    S_ = np.repeat(so, len(fr))
    Tt = np.tile(fr, len(so)) * (w / 2)
    P = ref.point(S_, Tt)
    zd = raster_bilinear(DATA / region["inputs"]["dtm"]["path"], P)
    off = ~shapely.contains_xy(elev_src, P[:, 0], P[:, 1]) & ((S_ < sb[0] - 2) | (S_ > sb[1] + 2))
    w_dtm = np.where(np.isfinite(zd) & off, 1 / 0.15 ** 2, 0.0)
    obs = {"s": np.r_[s1, S_], "t": np.r_[t1, Tt], "z": np.r_[dens[:, 2], np.nan_to_num(zd)],
           "w": np.r_[np.full(len(s1), 1 / 0.05 ** 2), w_dtm], "src": np.r_[np.ones(len(s1), int), np.full(len(S_), 2)],
           "P": np.r_[dens[:, :2], P], "code": np.zeros(len(s1) + len(S_), int)}
    k = obs["w"] > 0
    t2 = time.perf_counter()
    info = {}
    a, b, c = fit_surface(obs["s"][k], obs["t"][k], obs["z"][k], obs["w"][k], 0.0, ref.length, h=5.0, lam=lam,
                          robust_iter=robust_iter, info=info)
    rw = np.zeros(len(obs["w"]))
    rw[k] = info["robust_weight"]
    obs["robust_w"] = rw
    obs["rejected"] = {int(src): int(((obs["src"] == src) & k & (rw == 0)).sum()) for src in (1, 2)}
    T["profile_fit_s"] = time.perf_counter() - t2
    sections = [(0.0, float(sb[0]), "road", 0, "approach"), (float(sb[0]), float(sb[1]), "deck", 1, "deck"),
                (float(sb[1]), ref.length, "road", 0, "approach")]
    road = Road(ref, a, b, c, WL, WR, sections=sections, lanes=lanes,
                prov={"chain": chain, "plan": f"no.nvdb.bru:{bru_key} + no.nvdb.vegnett continuations (OBSERVED;"
                      f" C2 smoothing <= {ref.max_dev_m:.3f} m)",
                      "elevation": "NVDB 3D centreline Z (OBSERVED) + Hoydedata DTM1 off-deck (OBSERVED); joint fit",
                      "crossfall": "DTM-driven on approaches only; extrapolated by the penalty on the deck (INFERRED)",
                      "width": f"NVDB Bredde {w} m (OBSERVED on the deck; continued on approaches: INFERRED)",
                      "lanes": f"NVDB feltoversikt {felt} (count OBSERVED, equal widths INFERRED)"})
    T["total_build_s"] = time.perf_counter() - t0
    return {"road": road, "datum": datum, "obs": obs, "timing": T, "elev_src": elev_src, "group_mask": keym,
            "region": region, "name": bru.props.get("name", ""), "felt": felt}


# ---------------------------------------------------------------------------------------------------------------------
# meshing into release-frame features
# ---------------------------------------------------------------------------------------------------------------------
def mesh_road(road: Road, datum: Datum, tag: str, slab_m=1.0, joint_variant=None, ground=None, gap_m=0.20):
    """Features (validator form + gate form). joint_variant='independent' re-evaluates the deck section with a
    deck-only profile and the approaches with a ground-only profile on the SAME nodes (negative control)."""
    t0 = time.perf_counter()
    must = sorted({x for s in road.sections for x in s[:2]})
    st = road.stations(0.0, road.ref.length, must=must)
    fr = road.lateral_fracs()
    G, Tt = road.grid(st, fr)
    feats = []
    for (sa, sb, kind, level, name) in road.sections:
        i0 = int(np.argmin(np.abs(st - sa)))
        i1 = int(np.argmin(np.abs(st - sb)))
        if i1 <= i0:
            continue
        Gs = G
        if joint_variant is not None and kind in joint_variant:
            Gs = G.copy()
            Gs[..., 2] = joint_variant[kind](np.repeat(st[:, None], len(fr), 1), Tt)
        V, T = Road.strip(Gs, i0, i1)
        cls = "road"
        feats.append({"feature_id": f"refline-{tag}-{name}-{i0}", "class": cls,
                      "attrs": {"bgt_level": str(level), "refline_kind": kind, "s_range": f"{sa:.2f}-{sb:.2f}"},
                      "src": V, "T": T})
        if kind == "deck" and slab_m:
            # structural slab: thickness(s) = clip(clearance(s) - gap, 0, slab_m), clearance = min over the row of
            # (top - ground below); rows with < 0.05 m are not slab (deck at grade: road on fill / abutment)
            th = np.full(len(st), slab_m)
            if ground is not None:
                # clearance over the whole slab cell, not only at nodes: rows + mid-rows, 4x lateral density, and
                # each row takes the minimum of its two neighbouring cells (the underside triangles span them)
                sq = np.unique(np.r_[st[i0:i1 + 1], 0.5 * (st[i0:i1] + st[i0 + 1:i1 + 1])])
                fq = np.interp(np.linspace(0, len(fr) - 1, 4 * (len(fr) - 1) + 1), np.arange(len(fr)), fr)
                Gq, _ = road.grid(sq, fq)
                gz = ground(Gq.reshape(-1, 3)).reshape(len(sq), -1)
                cq = np.nanmin(np.where(np.isfinite(gz), Gq[..., 2] - gz, np.inf), axis=1)
                ri = np.searchsorted(sq, st[i0:i1 + 1])
                lo_ = np.minimum.reduceat(cq, np.r_[0, ri[1:-1]]) if len(ri) > 2 else np.array([cq.min()])
                cell = np.array([cq[ri[k]:ri[k + 1] + 1].min() for k in range(len(ri) - 1)])
                clr = np.minimum(np.r_[cell, np.inf], np.r_[np.inf, cell])
                th[i0:i1 + 1] = np.clip(clr - gap_m, 0.0, slab_m)
            ok = th >= 0.05
            ok[:i0] = ok[i1 + 1:] = False
            for a_, b_ in runs(ok):
                if b_ - a_ < 1:
                    continue
                for j, (Vs, Ts) in enumerate(road.slab(Gs, a_, b_, th[a_:b_ + 1])):
                    feats.append({"feature_id": f"refline-{tag}-slab{j}-{a_}", "class": "bridge_structure",
                                  "attrs": {"bgt_level": str(level), "refline_kind": "slab"}, "src": Vs, "T": Ts})
    for f in feats:
        q = datum.q(f["src"])
        f["positions_q"] = q
        f["V"] = datum.frame.ecef_q_to_local(q)
    return feats, {"stations": int(len(st)), "lateral_nodes": int(len(fr)), "mesh_s": time.perf_counter() - t0,
                   "triangles": int(sum(len(f["T"]) for f in feats)),
                   "top_triangles": int(sum(len(f["T"]) for f in feats if f["class"] == "road")),
                   "station_spacing_m": [float(np.diff(st).min()), float(np.median(np.diff(st))), float(np.diff(st).max())]}


def release_ground(ctx: ReleaseCtx, datum: Datum, exclude_mask=None):
    """Ground below a point = highest level-0 up-facing release surface (minus the replaced ones), native height."""
    sc = ctx.sc
    m = (sc.level == 0) & ~np.isin(sc.cls, ("road_centerline",))
    if exclude_mask is not None:
        m &= ~exclude_mask

    def f(src_xyz):
        E = datum.enu(src_xyz)
        return datum.H_from_enu(src_xyz[:, :2], ctx.top_z(E[:, :2], m))
    return f


def joint_steps(feats):
    """Deck/road joint steps measured by the delivered-artifact validator code (landing.deck_road_samples =
    continuity joint samples restricted to deck (level >= 1) vs road (level 0) joints)."""
    sc = scene_from_features(feats)
    r = V_landing.deck_road_samples(sc, DEFAULT_POLICY)
    P, dz = r[0], r[1]
    return {"joint_samples": int(len(dz)), "max_abs_step_mm": round(float(np.abs(dz).max()) * 1000, 3) if len(dz) else None}


def gate_window(ctx: ReleaseCtx, feats, pad_m=30.0, cut_m=0.01, replace=None):
    """Exact ownership gate on: prototype features + every release feature in the window whose triangles do not
    intersect the prototype footprint (buffered cut_m). The removed area that the prototype does not replace is
    reported as a hole (the gate itself does not check coverage)."""
    sc = ctx.sc
    tops = [f for f in feats if f["class"] == "road"]
    fp = shapely.union_all([shapely.union_all(shapely.polygons(f["V"][f["T"]][:, :, :2]), grid_size=0.0005)
                            for f in tops])
    allV = np.concatenate([f["V"] for f in feats])
    lo, hi = allV[:, :2].min(0) - pad_m, allV[:, :2].max(0) + pad_m
    box = shapely.box(*lo, *hi)
    cut = shapely.buffer(fp, cut_m)
    shapely.prepare(cut)
    recs = ctx.records()
    fidx = {f["feature_id"]: i for i, f in enumerate(recs)}
    frame = ctx.sc.meta["frame_record"]
    from ...coordinates import LocalFrame
    lf = LocalFrame.from_record(frame)
    claims, removed_area, kept_feats = [], 0.0, 0
    for i, fid in enumerate(sc.fids):
        r = recs[fidx[fid]]
        tri = np.asarray(r["triangles"], np.int64).reshape(-1, 3)
        if not len(tri) or sc.cls[i] in ("road_centerline",):
            continue
        q = np.asarray(r["positions_q"], np.int64).reshape(-1, 3)
        enu = lf.ecef_q_to_local(q)
        P = enu[tri]
        if P[:, :, 0].max() < lo[0] or P[:, :, 0].min() > hi[0] or P[:, :, 1].max() < lo[1] or P[:, :, 1].min() > hi[1]:
            continue
        polys = shapely.polygons(P[:, :, :2])
        bad = shapely.intersects(polys, cut)
        if replace is not None and not replace[i]:
            bad[:] = False                 # only the surfaces the prototype replaces are cut; the rest stays judged
        keep = ~bad
        removed_area += float(shapely.area(polys[bad & shapely.is_valid(polys)]).sum())
        if keep.any():
            claims.append(Claim(fid, str(sc.cls[i]), q, tri[keep]))
            kept_feats += 1
    for f in feats:
        claims.append(Claim(f["feature_id"], f["class"], np.asarray(f["positions_q"], np.int64),
                            np.asarray(f["T"], np.int64)))
    t0 = time.perf_counter()
    rep = gate_validate(claims, [], lf)
    dt = time.perf_counter() - t0
    errs = rep.get("errors", [])
    codes = {}
    proto_errs = 0
    for e in errs:
        codes[e["code"]] = codes.get(e["code"], 0) + 1
        if any(str(x).startswith("refline-") for x in (e.get("owners") or e.get("a"), e.get("b")) if x):
            proto_errs += 1
    return {"status": rep.get("status"), "claims": len(claims), "release_features_in_window": kept_feats,
            "error_codes": codes, "errors_sample": errs[:6], "gate_s": round(dt, 2),
            "removed_release_area_m2": round(removed_area, 1), "prototype_top_area_m2": round(fp.area, 1)}


# ---------------------------------------------------------------------------------------------------------------------
# side-by-side with the delivered release (same points, same observations)
# ---------------------------------------------------------------------------------------------------------------------
def _profile_metrics(z, ds):
    """Grade breaks and vertical curvature along a sampled line (z every ds metres)."""
    z = np.asarray(z, float)
    ok = np.isfinite(z)
    g = np.diff(z) / ds
    gb = np.abs(np.diff(g))
    gb = gb[np.isfinite(gb)]
    return {"grade_break_max_pct": round(float(gb.max()) * 100, 2) if len(gb) else None,
            "grade_break_p99_pct": round(float(np.percentile(gb, 99)) * 100, 2) if len(gb) else None,
            "breaks_over_1pct": int((gb > 0.01).sum()), "samples": int(ok.sum())}


def compare_release(ctx: ReleaseCtx, out: dict, feats, group_mask, ds=0.5, labels=("pc1_fit", "dtm")):
    road, datum, obs = out["road"], out["datum"], out["obs"]
    sc = ctx.sc
    lvl0 = (sc.level == 0)
    res = {}
    # 1. fidelity at the observation points (refline vs release, both against the same observations)
    k = (obs["w"] > 0) & (obs.get("robust_w", np.ones(len(obs["w"]))) > 0)
    res["rejected_observations"] = obs.get("rejected")
    P = obs["P"][k]
    zr = road.z(obs["s"][k], obs["t"][k])
    E = datum.enu(np.c_[P, zr])
    in_deck = np.zeros(len(P), bool)
    for (sa, sb, kind, *_r) in road.sections:
        if kind == "deck":
            in_deck |= (obs["s"][k] >= sa) & (obs["s"][k] <= sb)
    zt = np.where(in_deck, ctx.top_z(E[:, :2], group_mask), ctx.top_z(E[:, :2], lvl0))
    zrel = datum.H_from_enu(P, zt)
    for src, nm in ((1, labels[0]), (2, labels[1])):
        m = obs["src"][k] == src
        res[f"vs_{nm}"] = {"refline": stats(obs["z"][k][m] - zr[m]), "release": stats(obs["z"][k][m] - zrel[m]),
                           "release_missing_surface": int(np.isnan(zrel[m]).sum())}
    # 2. smoothness along the centre and both edges (0.9 of the width), deck + approaches
    s = np.arange(0.0, road.ref.length, ds)
    sm = {}
    for nm, f in (("centre", 0.0), ("left", 0.9), ("right", -0.9)):
        t = f * (road.wl(s) if f >= 0 else road.wr(s))
        Pl = road.ref.point(s, t)
        zr = road.z(s, t)
        El = datum.enu(np.c_[Pl, zr])
        dk = np.zeros(len(s), bool)
        for (sa, sb, kind, *_r) in road.sections:
            if kind == "deck":
                dk |= (s >= sa) & (s <= sb)
        zt = np.where(dk, ctx.top_z(El[:, :2], group_mask), ctx.top_z(El[:, :2], lvl0))
        sm[nm] = {"refline": _profile_metrics(El[:, 2], ds), "release": _profile_metrics(zt, ds),
                  "release_vs_refline": stats(zt - El[:, 2])}
    res["smoothness"] = sm
    # 3. lateral conformance on the approaches: refline edge vs the release level-0 surface 0.10 m outside it
    lat = []
    for (sa, sb, kind, *_r) in road.sections:
        if kind != "road":
            continue
        ss = np.arange(sa, sb, ds)
        for sgn, W in ((1, road.wl), (-1, road.wr)):
            t_in = sgn * W(ss)
            Pe = road.ref.point(ss, t_in)
            Po = road.ref.point(ss, t_in + sgn * 0.10)
            Ee = datum.enu(np.c_[Pe, road.z(ss, t_in)])
            Eo = datum.enu(np.c_[Po, road.z(ss, t_in)])
            zo = ctx.top_z(Eo[:, :2], lvl0 & (sc.cls != "road") | lvl0)
            lat.append(zo - Ee[:, 2])
    res["approach_edge_vs_release_level0"] = stats(np.concatenate(lat)) if lat else None
    # 4. triangle counts in the same plan footprint
    tops = [f for f in feats if f["class"] == "road"]
    fp = shapely.union_all([shapely.union_all(shapely.polygons(f["V"][f["T"]][:, :, :2]), grid_size=0.0005)
                            for f in tops])
    cen = sc.P.mean(axis=1)[:, :2]
    inside = shapely.contains_xy(fp, cen[:, 0], cen[:, 1])
    up = sc.up_mask()
    res["triangles"] = {"refline_top": int(sum(len(f["T"]) for f in tops)),
                        "release_up_in_footprint": int((inside & up & (group_mask[sc.S] | lvl0[sc.S])).sum()),
                        "footprint_m2": round(fp.area, 1)}
    return res


def release_joint_steps_near(ctx: ReleaseCtx, feats, radius=1.0):
    """The release's own deck/road joint samples (validator code) inside this prototype's top footprint + radius."""
    if "jr" not in ctx.__dict__:
        r = V_landing.deck_road_samples(ctx.sc, DEFAULT_POLICY)
        ctx.jr = (r[0], r[1])
    P, dz = ctx.jr
    tops = [f for f in feats if f["class"] == "road"]
    fp = shapely.buffer(shapely.union_all([shapely.union_all(shapely.polygons(f["V"][f["T"]][:, :, :2]),
                                                             grid_size=0.0005) for f in tops]), radius)
    m = shapely.contains_xy(fp, P[:, 0], P[:, 1])
    return {"joint_samples": int(m.sum()), "max_abs_step_mm": round(float(np.abs(dz[m]).max()) * 1000, 1) if m.any()
            else None, "p95_abs_step_mm": round(float(np.percentile(np.abs(dz[m]), 95)) * 1000, 1) if m.any() else None,
            "over_50mm": int((np.abs(dz[m]) > 0.05).sum())}
