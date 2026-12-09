"""LIDAR-1 part B: quick measurements of what an airborne point cloud without a building class can give besides
building shapes. Evaluation only (nothing here feeds a build). Paths are arguments; nothing place-specific in code.

Inputs: a release (for footprints, roads, water, trees, the coordinate record), the release-frame points npz written
by `lidar_shapes.py crop-pdal` + `frame` (with rn, nr, intensity), OSM Overpass JSON files, optionally ArcGIS point
layers (WGS 84) used only as private reference data for scoring (`--ref name=path`).

Run (repository root): <venv python> -I -B tools/eval/lidar1_uses.py --release R --points frame.npz --osm a.json
    [--osm b.json] [--ref trees=trees.json] [--ref signals=traffic_signals.json] --out OUT_DIR
Writes OUT_DIR/uses.json and a few PNG rasters. Labels: every number is LOCAL-MEASURED unless marked.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "compiler" / "adapters")]


def attrs(f):
    a = f.get("attributes", [])
    return dict(a) if isinstance(a, list) else {}


def keys(f):
    return [k[1] for k in f.get("external_keys", []) if isinstance(k, (list, tuple))]


def grid_index(xy, cell):
    k = np.floor(xy / cell).astype(np.int64)
    return k


def components(cells):
    """cells: set of (i, j) -> list of lists (8-connected), deterministic."""
    seen, out = set(), []
    for c in sorted(cells):
        if c in seen:
            continue
        st, comp = [c], []
        seen.add(c)
        while st:
            q = st.pop()
            comp.append(q)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    n = (q[0] + dx, q[1] + dy)
                    if n in cells and n not in seen:
                        seen.add(n)
                        st.append(n)
        out.append(comp)
    return out


def match(det, ref, r):
    """Greedy nearest matching within r: -> (matched pairs list (i_det, j_ref, d))."""
    if not len(det) or not len(ref):
        return []
    d = np.linalg.norm(det[:, None, :] - ref[None, :, :], axis=2)
    pairs = []
    used_d, used_r = set(), set()
    for flat in np.argsort(d, axis=None):
        i, j = divmod(int(flat), d.shape[1])
        if d[i, j] > r:
            break
        if i in used_d or j in used_r:
            continue
        used_d.add(i)
        used_r.add(j)
        pairs.append((i, j, float(d[i, j])))
    return pairs


def prf(det, ref, r, inside=None):
    """precision / recall at radius r; `inside`: optional mask of detections inside the reference's coverage."""
    dd = det if inside is None else det[inside]
    p = match(dd, ref, r)
    return {"detections": int(len(dd)), "reference": int(len(ref)), "matched": len(p),
            "precision": round(len(p) / max(len(dd), 1), 3), "recall": round(len(p) / max(len(ref), 1), 3),
            "median_offset_m": round(float(np.median([q[2] for q in p])), 2) if p else None}, p


def save_png(path, a, lo, hi):
    from PIL import Image
    v = np.clip((a - lo) / max(hi - lo, 1e-9), 0, 1)
    v = np.where(np.isfinite(a), v, 0)
    Image.fromarray((np.flipud(v.T) * 255).astype(np.uint8)).save(path)


def main(argv=None):
    import shapely
    from beamng import furniture as FU
    from beamng import lidar_shapes as LS
    from beamng import check as CK
    from beamng.release import Release
    ap = argparse.ArgumentParser()
    ap.add_argument("--release", required=True)
    ap.add_argument("--points", required=True)
    ap.add_argument("--osm", action="append", default=[])
    ap.add_argument("--ref", action="append", default=[])
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rel = Release(a.release)
    cloud = LS.Cloud.load(a.points, rel.frame_digest)
    sel = cloud.select_building(dict(LS.PLANE_KEYS))
    xyz, cls, hag = cloud.xyz, cloud.cls, cloud.hag
    rn, nr, inten = cloud.extra["rn"], cloud.extra["nr"], cloud.extra.get("intensity")
    region, wgs, epsg, label = FU.georef(rel)
    R = {"points": int(len(xyz)), "classes": {int(c): int(n) for c, n in zip(*np.unique(cls, return_counts=True))},
         "building_point_rule": sel, "georef": label}
    lo, hi = xyz[:, :2].min(axis=0), xyz[:, :2].max(axis=0)
    R["area_m2"] = round(float(np.prod(hi - lo)), 0)
    R["density_all_per_m2"] = round(len(xyz) / float(np.prod(hi - lo)), 2)
    R["density_ground_per_m2"] = round(int((cls == 2).sum()) / float(np.prod(hi - lo)), 2)
    R["multi_return_fraction"] = round(float((nr > 1).mean()), 3)
    R["capture"] = LS.capture_dates(cloud.t)

    feats = rel.features()["features"]

    def local(f):
        return rel.frame.ecef_q_to_local(np.asarray(f["positions_q"], np.int64))

    def polys_of(f):
        P = local(f)
        T = np.asarray(f["triangles"], np.int64)
        if not len(T):
            return shapely.Polygon()
        return shapely.union_all(shapely.polygons(P[T][:, :, :2]), grid_size=1e-3)
    blds = [polys_of(f) for f in feats if f["class"] == "building"]
    fps = shapely.union_all(blds)
    roads = [(f, polys_of(f)) for f in feats if f["class"] == "road"]
    car = shapely.union_all([g for f, g in roads if attrs(f).get("osm_highway") in
                             ("primary", "secondary", "tertiary", "residential", "unclassified", "service",
                              "tertiary_link", "living_street")])
    water = shapely.union_all([polys_of(f) for f in feats if f["class"] == "water"])
    in_fp = shapely.contains_xy(fps.buffer(0.5), xyz[:, 0], xyz[:, 1])
    # OSM
    osm_nodes, osm_ways = [], []
    for p in a.osm:
        d = json.loads(Path(p).read_text())
        nodes = {e["id"]: e for e in d["elements"] if e["type"] == "node"}
        for e in d["elements"]:
            if e["type"] == "node" and e.get("tags"):
                osm_nodes.append(e)
            elif e["type"] == "way" and e.get("tags"):
                c = [(nodes[n]["lon"], nodes[n]["lat"]) for n in e.get("nodes", []) if n in nodes]
                if len(c) >= 2:
                    osm_ways.append((e, c))

    def osm_pts(pred):
        sel_ = [e for e in osm_nodes if pred(e["tags"])]
        if not sel_:
            return np.zeros((0, 2))
        P = wgs(np.array([e["lon"] for e in sel_]), np.array([e["lat"] for e in sel_]))
        m = (P[:, 0] >= lo[0]) & (P[:, 0] < hi[0]) & (P[:, 1] >= lo[1]) & (P[:, 1] < hi[1])
        return P[m]

    def osm_lines(pred):
        out_ = []
        for e, c in osm_ways:
            if pred(e["tags"]):
                c = np.asarray(c)
                out_.append((e, shapely.LineString(wgs(c[:, 0], c[:, 1]))))
        return out_
    refs = {}
    for r in a.ref:
        name, path = r.split("=", 1)
        d = json.loads(Path(path).read_text())
        g = np.array([[q["geometry"]["x"], q["geometry"]["y"]] for q in d["features"] if q.get("geometry")])
        at = [q["attributes"] for q in d["features"] if q.get("geometry")]
        P = wgs(g[:, 0], g[:, 1])
        refs[name] = (P, at)

    # ---------------------------------------------------------------------------------------------------------------
    # 1. trees: crowns from multi-return non-building points (leaf-off capture)
    veg = (cls == 1) & ~in_fp & (hag >= 2.5)
    c1 = 1.0
    k = grid_index(xyz[veg, :2], c1)
    multi = (nr[veg] > 1)
    stat = {}
    for (i, j), m_, h in zip(map(tuple, k), multi, hag[veg]):
        s = stat.setdefault((i, j), [0, 0, 0.0])
        s[0] += 1
        s[1] += int(m_)
        s[2] = max(s[2], h)
    tree_cells = {c for c, s in stat.items() if s[0] >= 2 and s[1] / s[0] >= 0.3}
    crowns = []
    for comp in components(tree_cells):
        if len(comp) < 3:
            continue
        hs = np.array([stat[c][2] for c in comp])
        top = comp[int(np.argmax(hs))]
        crowns.append({"x": (top[0] + 0.5) * c1, "y": (top[1] + 0.5) * c1, "height_m": round(float(hs.max()), 1),
                       "crown_area_m2": len(comp) * c1 * c1,
                       "crown_diameter_m": round(2 * math.sqrt(len(comp) / math.pi) * c1, 1)})
    det = np.array([[c["x"], c["y"]] for c in crowns]) if crowns else np.zeros((0, 2))
    T = {"rule": "class 1, >= 2.5 m above ground, outside footprints + 0.5 m, 1 m cells with >= 2 points and >= 30 % "
                 "of them from multi-return pulses, 8-connected crowns of >= 3 cells; top = highest cell",
         "crowns": len(crowns)}
    rel_trees = np.array([local(f)[:, :2].mean(axis=0) for f in feats if f["class"] == "tree"])
    T["release_trees"] = int(len(rel_trees))
    if "trees" in refs:
        P, at = refs["trees"]
        cov = shapely.convex_hull(shapely.multipoints(P)).buffer(5.0)
        ins = lambda q: shapely.contains_xy(cov, q[:, 0], q[:, 1]) if len(q) else np.zeros(0, bool)
        # street-tree register only: unmatched detections may still be yard trees (precision is a LOWER bound)
        for name, q in (("lidar_crowns", det), ("release_trees", rel_trees)):
            for r in (3.0, 5.0):
                T[f"{name}_vs_ref_r{int(r)}"], pairs = prf(q, P, r, ins(q))
        # street zone (within 6 m of a car carriageway): the register should be near complete there
        zone = car.buffer(6.0).intersection(cov)
        zin = lambda q: shapely.contains_xy(zone, q[:, 0], q[:, 1]) if len(q) else np.zeros(0, bool)
        Pz = P[zin(P)]
        for name, q in (("lidar_crowns", det), ("release_trees", rel_trees)):
            T[f"{name}_street_zone_r3"], _ = prf(q[zin(q)] if len(q) else q, Pz, 3.0)
        # stricter crown rule (height >= 5 m, crown >= 8 m2), same scoring
        strict = np.array([c_["height_m"] >= 5.0 and c_["crown_area_m2"] >= 8 for c_ in crowns], bool)
        if strict.any():
            T["lidar_crowns_strict_street_zone_r3"], _ = prf(det[strict][zin(det[strict])], Pz, 3.0)
        _, pairs = prf(det, P, 3.0, None)
        hh = [(crowns[i]["height_m"], at[j].get("TREE_HT")) for i, j, _ in pairs if at[j].get("TREE_HT")]
        if hh:
            e = np.array([h - float(r_) * 0.3048 for h, r_ in hh if float(r_) > 0])
            T["height_vs_register"] = {"pairs": int(len(e)), "median_diff_m": round(float(np.median(e)), 2),
                                       "mae_m": round(float(np.abs(e).mean()), 2),
                                       "note": "register heights are field estimates in feet (ESTIMATE quality)"}
        T["reference_note"] = "city street-tree register, evaluation only (licence: owner only)"
    R["trees"] = T

    # ---------------------------------------------------------------------------------------------------------------
    # 2. poles, signals, lamps, wires
    ref_poles = {"osm_street_lamp": osm_pts(lambda t: t.get("highway") == "street_lamp"),
                 "osm_traffic_signals": osm_pts(lambda t: t.get("highway") == "traffic_signals"),
                 "osm_bollard": osm_pts(lambda t: t.get("barrier") == "bollard")}
    if "signals" in refs:
        ref_poles["city_traffic_signals"] = refs["signals"][0]
    nb = (cls == 1) & ~in_fp
    pole = {}
    for name, P in ref_poles.items():
        if not len(P):
            continue
        n_hits = []
        for p in P:
            d = np.hypot(xyz[nb, 0] - p[0], xyz[nb, 1] - p[1])
            m = d <= 1.5
            hz = hag[nb][m]
            band = (hz >= 1.0) & (hz <= 12.0)
            n_hits.append(int(band.sum()))
        n_hits = np.array(n_hits)
        pole[name] = {"objects": int(len(P)), "with_any_point_1_12m_within_1.5m": int((n_hits > 0).sum()),
                      "with_3_or_more": int((n_hits >= 3).sum()), "median_points": float(np.median(n_hits))}
    # detector: 0.5 m cells outside footprints and tree crowns, points spanning >= 2.5 m of height, few points
    c5 = 0.5
    kk = grid_index(xyz[nb, :2], c5)
    cells = {}
    for (i, j), h in zip(map(tuple, kk), hag[nb]):
        cells.setdefault((i, j), []).append(h)
    tc = {(int(math.floor((i + 0.5) * c5 / c1)), int(math.floor((j + 0.5) * c5 / c1))) for i, j in cells}
    cand = []
    for (i, j), hs in cells.items():
        hs = np.array(hs)
        if (int(math.floor((i + 0.5) * c5)), int(math.floor((j + 0.5) * c5))) in tree_cells:
            continue
        if len(hs) >= 2 and hs.max() >= 3.0 and (hs.max() - hs.min()) >= 2.5 and len(hs) <= 25:
            cand.append(((i + 0.5) * c5, (j + 0.5) * c5))
    cand = np.array(cand) if cand else np.zeros((0, 2))
    allref = np.concatenate([q for q in ref_poles.values() if len(q)]) if any(len(q) for q in ref_poles.values()) else np.zeros((0, 2))
    pole["detector"] = {"rule": "0.5 m cells outside footprints and crowns, 2-25 class-1 points spanning >= 2.5 m, top "
                                ">= 3 m above ground", "candidates": int(len(cand))}
    if len(allref):
        pole["detector"]["vs_osm_and_city_r2"], _ = prf(cand, allref, 2.0)
    # wires: isolated high points over the carriageway
    over = nb & (hag >= 5.0) & (hag <= 15.0) & shapely.contains_xy(car, xyz[:, 0], xyz[:, 1])
    oi = np.nonzero(over)[0]
    k2 = grid_index(xyz[oi, :2], 1.0)
    occ = {}
    for q, ii in zip(map(tuple, k2), oi):
        occ.setdefault(q, []).append(ii)
    iso = {q for q, v in occ.items() if len(v) <= 2 and q not in tree_cells}
    lin = []
    for comp in components(iso):
        if len(comp) < 6:
            continue
        P = np.array(comp, np.float64)
        ev = np.linalg.eigvalsh(np.cov(P.T))
        if ev[1] > 0 and ev[0] / ev[1] < 0.05:
            lin.append(len(comp))
    pole["wires"] = {"rule": "class-1 points 5-15 m above ground over car carriageways, <= 2 per 1 m cell, not in crowns; "
                             "8-connected runs >= 6 cells with linear shape (eigen ratio < 0.05)",
                     "points_over_carriageway": int(over.sum()), "isolated_cells": len(iso), "linear_runs": len(lin),
                     "linear_run_cells_total": int(sum(lin))}
    R["poles_wires"] = pole

    # ---------------------------------------------------------------------------------------------------------------
    # 3. water edge, bulkhead and pier heights
    wtr = cls == 9
    W = {"water_points": int(wtr.sum())}
    if wtr.any():
        wz = xyz[wtr, 2]
        W["water_level_median_m"] = round(float(np.median(wz)), 3)
        W["water_level_iqr_m"] = round(float(np.subtract(*np.percentile(wz, [75, 25]))), 3)
        wk = {tuple(q) for q in grid_index(xyz[wtr, :2], 1.0)}
        gi = np.nonzero(cls == 2)[0]
        gk = grid_index(xyz[gi, :2], 1.0)
        near = np.array([any((q[0] + dx, q[1] + dy) in wk for dx in (-1, 0, 1) for dy in (-1, 0, 1)) for q in map(tuple, gk)])
        edge = gi[near]
        if len(edge):
            ez = xyz[edge, 2]
            W["edge_ground_points"] = int(len(edge))
            W["edge_top_median_m"] = round(float(np.median(ez)), 3)
            W["edge_top_p10_p90_m"] = [round(float(v), 3) for v in np.percentile(ez, [10, 90])]
            W["freeboard_median_m"] = round(float(np.median(ez) - np.median(wz)), 3)
            bank = [f for f in feats if f["class"] == "bank_wall"]
            if bank:
                bz = local(bank[0])[:, 2]
                W["release_bank_wall_top_median_m"] = round(float(np.percentile(bz, 90)), 3)
    piers = osm_lines(lambda t: t.get("man_made") == "pier")
    pr = []
    V_, T_, phys, fid = rel.collision_soup()
    tris = V_[T_]
    nz = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])[:, 2]
    G = CK.Ground(tris[(nz > 0) & ~np.isin(phys, ["water_surface"])])
    Gw = CK.Ground(tris[nz > 0])                       # with the water surface (what a pier point lands on)
    for e, ln in piers:
        poly = shapely.Polygon(ln.coords) if ln.is_closed and len(ln.coords) >= 4 else ln.buffer(1.0)
        if poly.area < 20:
            continue
        m = shapely.contains_xy(poly, xyz[:, 0], xyz[:, 1]) & np.isin(cls, [1, 2]) & (hag < 1.0)
        if m.sum() < 20:
            pr.append({"area_m2": round(poly.area, 0), "points": int(m.sum())})
            continue
        z = xyz[m, 2]
        zr, _, _ = G.floor(xyz[m, :2], z)
        zw, _, _ = Gw.floor(xyz[m, :2], z)
        ok = np.isfinite(zr)
        okw = np.isfinite(zw) & ~ok
        pr.append({"area_m2": round(poly.area, 0), "points": int(m.sum()),
                   "deck_median_m": round(float(np.median(z)), 3), "deck_iqr_m": round(float(np.subtract(*np.percentile(z, [75, 25]))), 3),
                   "release_minus_lidar_median_m": round(float(np.median(zr[ok] - z[ok])), 3) if ok.any() else None,
                   "ground_class_share": round(float((cls[m] == 2).mean()), 2),
                   "release_share_ground": round(float(ok.mean()), 2), "release_share_water_only": round(float(okw.mean()), 2),
                   "release_water_minus_lidar_median_m": round(float(np.median(zw[okw] - z[okw])), 3) if okw.any() else None})
    W["piers_osm"] = pr
    R["water_edge"] = W

    # ---------------------------------------------------------------------------------------------------------------
    # 4. fences and walls: low linear non-ground runs outside footprints and crowns
    low = (cls == 1) & ~in_fp & (hag >= 0.8) & (hag <= 3.0) & ~shapely.contains_xy(car, xyz[:, 0], xyz[:, 1])
    lk = {tuple(q) for q in grid_index(xyz[low, :2], 0.5)}
    lk = {q for q in lk if (int(math.floor((q[0] + 0.5) * 0.5)), int(math.floor((q[1] + 0.5) * 0.5))) not in tree_cells}
    runs = []
    for comp in components(lk):
        if len(comp) < 8:
            continue
        P = np.array(comp, np.float64) * 0.5
        ev, evec = np.linalg.eigh(np.cov(P.T))
        if ev[1] > 0 and ev[0] / ev[1] < 0.03:
            L = float(np.ptp(P @ evec[:, 1])) + 0.5
            runs.append(shapely.LineString([P.mean(0) - evec[:, 1] * L / 2, P.mean(0) + evec[:, 1] * L / 2]))
    F = {"rule": "class-1 points 0.8-3 m above ground, outside footprints, carriageways and crowns; 0.5 m cells; "
                 "runs >= 8 cells with eigen ratio < 0.03", "runs": len(runs),
         "length_m": round(float(sum(r_.length for r_ in runs)), 0)}
    bar = osm_lines(lambda t: t.get("barrier") in ("fence", "wall", "guard_rail", "retaining_wall"))
    if bar and runs:
        U = shapely.union_all(runs).buffer(1.5)
        tl = sum(ln.length for _, ln in bar)
        F["osm_barrier_length_m"] = round(tl, 0)
        F["osm_barrier_length_within_1.5m_of_a_run_m"] = round(sum(ln.intersection(U).length for _, ln in bar), 0)
    R["fences_walls"] = F

    # ---------------------------------------------------------------------------------------------------------------
    # 5. stoops / steps: low compact clusters right in front of facades
    band = fps.buffer(3.0).difference(fps.buffer(0.3))
    st_ = (cls == 1) & (hag >= 0.25) & (hag <= 1.6) & shapely.contains_xy(band, xyz[:, 0], xyz[:, 1])
    sk = {tuple(q) for q in grid_index(xyz[st_, :2], 0.5)}
    comps = [c for c in components(sk) if 3 <= len(c) <= 16]
    S = {"rule": "class-1 points 0.25-1.6 m above ground within 0.3-3 m of a footprint; 0.5 m cells; clusters 0.75-4 m2",
         "clusters": len(comps), "frontage_m": round(float(fps.boundary.length), 0),
         "note": "candidates include parked cars' edges, planters, bins and people; no reference to score against"}
    R["stoops_steps"] = S

    # ---------------------------------------------------------------------------------------------------------------
    # 6. parked vehicles on carriageways and whether they leak into the released ground
    veh = (cls == 1) & (hag >= 0.4) & (hag <= 2.6) & shapely.contains_xy(car.buffer(1.0), xyz[:, 0], xyz[:, 1])
    vk = {tuple(q) for q in grid_index(xyz[veh, :2], 0.5)}
    vc = []
    for comp in components(vk):
        P = np.array(comp, np.float64) * 0.5
        if len(comp) < 6:
            continue
        ev, evec = np.linalg.eigh(np.cov(P.T)) if len(comp) > 2 else (np.zeros(2), np.eye(2))
        Lm = float(np.ptp(P @ evec[:, 1])) + 0.5
        Wm = float(np.ptp(P @ evec[:, 0])) + 0.5
        if 3.0 <= Lm <= 8.0 and 1.2 <= Wm <= 3.0:
            vc.append(P.mean(0))
    V = {"rule": "class-1 points 0.4-2.6 m above ground on carriageways (+1 m); 0.5 m cells; clusters 3-8 m by 1.2-3 m",
         "vehicles": len(vc)}
    if vc:
        P = np.array(vc)
        gi = np.nonzero(cls == 2)[0]
        d = []
        for p in P:                                   # lidar ground near them (class 2 within 3 m) vs the release
            m = np.hypot(xyz[gi, 0] - p[0], xyz[gi, 1] - p[1]) <= 3.0
            if m.any():
                zl = float(np.median(xyz[gi[m], 2]))
                z_, _, _ = G.floor(p[None, :], np.array([zl]))
                if np.isfinite(z_[0]):
                    d.append(float(z_[0]) - zl)
        if d:
            V["release_ground_minus_lidar_ground_at_vehicles_m"] = {"n": len(d), "median": round(float(np.median(d)), 3),
                                                                    "max": round(float(np.max(d)), 3)}
        V["ground_points_under_vehicle_cells_share"] = None
    R["vehicles"] = V

    # ---------------------------------------------------------------------------------------------------------------
    # 7. intensity by surface (ground-class points)
    I = {}
    if inten is not None:
        g = cls == 2
        gx = xyz[g]
        gi_ = inten[g].astype(np.float64)
        I["ground_intensity_p5_p50_p95"] = [float(v) for v in np.percentile(gi_, [5, 50, 95])]
        by = {}
        for f, poly in roads:
            s = attrs(f).get("osm_surface") or "untagged"
            hw = attrs(f).get("osm_highway")
            key_ = f"{'car' if hw in ('primary', 'secondary', 'tertiary', 'residential', 'unclassified', 'service', 'tertiary_link') else 'walk'}:{s}"
            m = shapely.contains_xy(poly, gx[:, 0], gx[:, 1])
            if m.sum():
                by.setdefault(key_, []).append(gi_[m])
        I["by_osm_surface"] = {k_: {"points": int(sum(len(v) for v in vs)),
                                    "median": float(np.median(np.concatenate(vs))),
                                    "iqr": float(np.subtract(*np.percentile(np.concatenate(vs), [75, 25])))}
                               for k_, vs in sorted(by.items()) if sum(len(v) for v in vs) >= 200}
        # raster for a look at markings
        c = 0.25
        k = grid_index(gx[:, :2] - lo, c)
        nx_, ny_ = int(np.ceil((hi[0] - lo[0]) / c)), int(np.ceil((hi[1] - lo[1]) / c))
        k[:, 0] = np.clip(k[:, 0], 0, nx_ - 1)
        k[:, 1] = np.clip(k[:, 1], 0, ny_ - 1)
        s_ = np.zeros((nx_, ny_))
        n_ = np.zeros((nx_, ny_))
        np.add.at(s_, (k[:, 0], k[:, 1]), gi_)
        np.add.at(n_, (k[:, 0], k[:, 1]), 1)
        img = np.where(n_ > 0, s_ / np.maximum(n_, 1), np.nan)
        p5, p95 = np.percentile(gi_, [2, 98])
        save_png(out / "ground_intensity_0.25m.png", img, p5, p95)
        I["raster"] = "ground_intensity_0.25m.png (north up, 0.25 m)"
        I["cells_with_a_point_at_0.25m"] = round(float((n_ > 0).mean()), 3)
        # markings: bright cells on car carriageways relative to the local median
        cm = shapely.contains_xy(car, gx[:, 0], gx[:, 1])
        if cm.any():
            v = gi_[cm]
            I["carriageway_bright_share_over_2x_median"] = round(float((v > 2 * np.median(v)).mean()), 4)
    R["intensity"] = I

    # ---------------------------------------------------------------------------------------------------------------
    # 8. cross-slope: lidar ground vs the released ground on car centrelines
    cls_ = []
    for f in feats:
        if f["class"] != "road_centerline" or attrs(f).get("osm_highway") not in \
                ("primary", "secondary", "tertiary", "residential", "unclassified"):
            continue
        P = local(f)[:, :2]
        ln = shapely.LineString(P)
        w = attrs(f).get("width_mm", 6000) / 1000.0
        for s in np.arange(5.0, ln.length - 5.0, 10.0):
            p = np.array(ln.interpolate(s).coords[0])
            q = np.array(ln.interpolate(s + 1.0).coords[0])
            t = (q - p) / max(np.linalg.norm(q - p), 1e-9)
            nrm = np.array([-t[1], t[0]])
            gi = np.nonzero(cls == 2)[0]
            dd = xyz[gi, :2] - p
            along, across = dd @ t, dd @ nrm
            m = (np.abs(along) <= 1.0) & (np.abs(across) <= 0.45 * w)
            if m.sum() < 15:
                continue
            A = np.c_[across[m], np.ones(m.sum())]
            sl, ic = np.linalg.lstsq(A, xyz[gi[m], 2], rcond=None)[0]
            acr = np.linspace(-0.45 * w, 0.45 * w, 9)
            pts = p + acr[:, None] * nrm
            zr, _, _ = G.floor(pts, ic + sl * acr)
            if np.isfinite(zr).sum() < 5:
                continue
            ok = np.isfinite(zr)
            slr = np.polyfit(acr[ok], zr[ok], 1)[0]
            cls_.append((sl, slr))
    if cls_:
        c_ = np.array(cls_)
        R["cross_slope"] = {"samples": int(len(c_)), "lidar_abs_median_pct": round(float(np.median(np.abs(c_[:, 0]))) * 100, 2),
                            "release_abs_median_pct": round(float(np.median(np.abs(c_[:, 1]))) * 100, 2),
                            "diff_abs_median_pct": round(float(np.median(np.abs(c_[:, 0] - c_[:, 1]))) * 100, 2),
                            "diff_p90_pct": round(float(np.percentile(np.abs(c_[:, 0] - c_[:, 1]), 90)) * 100, 2),
                            "rule": "every 10 m on car centrelines: least-squares slope of class-2 points within +-1 m "
                                    "along and 0.45 x width across, vs the released collision ground at 9 points"}
    (out / "uses.json").write_text(json.dumps(R, indent=1, sort_keys=True) + "\n")
    (out / "crowns.json").write_text(json.dumps(crowns) + "\n")
    print(json.dumps({k_: R[k_] for k_ in ("points", "density_all_per_m2")}))


if __name__ == "__main__":
    main()
