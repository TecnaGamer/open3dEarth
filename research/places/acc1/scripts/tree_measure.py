"""ACC-1b part B: trees. Generated trees (18 admitted + 786 released candidates) vs lidar leaf-off canopy and the NAIP
2023 leaf-on NDVI canopy (independent of the lidar). Pre-registered in PREREG.md B1-B3. The city register is not used."""
import os
import json, sys
sys.path.insert(0, os.path.expanduser("~/Documents/open3dearth/research/places/acc1/scripts"))
from common import *
import rasterio

NAIP = DATA / "raw/naip_fellspoint_2026-12-11/naip_fells_utm18.tif"


def maxfilt(A, r):
    out = A.copy()
    for di in range(-r, r + 1):
        for dj in range(-r, r + 1):
            out = np.fmax(out, np.roll(np.roll(A, di, 0), dj, 1))
    return out


def main():
    rv = load_release()
    etri, ecls, efid, corrected = expected_tris(rv)
    lo = np.minimum(etri.reshape(-1, 3).min(0)[:2], rv.V[:, :2].min(0)); hi = np.maximum(etri.reshape(-1, 3).max(0)[:2], rv.V[:, :2].max(0))
    g1 = S.Grid.around(lo, hi, S.RES).coarse(); xs, ys = g1.centres()
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    priv = in_private(X, Y)
    fps = rv.footprints(); bf = sorted(fps)
    own1, _, _ = S._footprint_rasters(g1, fps, bf)
    bld = S._zone(own1 >= 0, 1)
    # road mask -> street zone (<= 15 m from released road surface)
    g = S.Grid.around(lo, hi, 1.0)
    RZ, _ = S.zbuffer(g, etri[ecls == "road"]) if (ecls == "road").any() else (np.full((g.nx, g.ny), np.nan), None)
    road = np.isfinite(RZ)
    zone = road.copy()
    for _ in range(15):
        zone = S._zone(zone, 1)
    # lidar
    d = np.load(FRAME); xyz, cls, rn, nr = d["xyz"], d["cls"], d["rn"], d["nr"]
    gnd = cls == 2
    Gm, _ = S.cell_median(g1, xyz[gnd, 0], xyz[gnd, 1], xyz[gnd, 2]); dtm = S.fill_nearest(Gm)
    h = xyz[:, 2] - g1.sample(dtm, xyz[:, 0], xyz[:, 1])
    nz = (cls == 1) & (np.nan_to_num(h, nan=-1) >= 2.0)
    i, j, ok = g1.index(xyz[nz, 0], xyz[nz, 1])
    CHM = np.full(g1.nx * g1.ny, -np.inf)
    np.maximum.at(CHM, (i * g1.ny + j)[ok], h[nz][ok]); CHM = CHM.reshape(g1.nx, g1.ny); CHM[~np.isfinite(CHM)] = np.nan
    cnt = np.bincount((i * g1.ny + j)[ok], minlength=g1.nx * g1.ny).reshape(g1.nx, g1.ny)
    multi = np.bincount((i * g1.ny + j)[ok], weights=(rn[nz] != nr[nz])[ok].astype(float), minlength=g1.nx * g1.ny).reshape(g1.nx, g1.ny)
    lid_can = np.isfinite(CHM) & (CHM >= 2.5) & ~bld & ~priv
    # NAIP NDVI on the 1 m level grid
    with rasterio.open(NAIP) as r:
        a = r.read().astype(np.float32); T = r.transform
    red, nir = a[0], a[3]
    ndvi = (nir - red) / np.maximum(nir + red, 1.0)
    rows, cols = np.mgrid[0:a.shape[1], 0:a.shape[2]]
    ex, ny = T * (cols + 0.5, rows + 0.5)
    ex, ny = np.asarray(ex).ravel(), np.asarray(ny).ravel()
    # region -> level affine from a 5x5 control grid
    cx = np.linspace(ex.min() + 5, ex.max() - 5, 5); cy = np.linspace(ny.min() + 5, ny.max() - 5, 5)
    CX, CY = np.meshgrid(cx, cy); P = np.column_stack([CX.ravel(), CY.ravel(), np.full(25, 5.0)])
    Lc = rv.to_level(P)
    A = np.column_stack([P[:, 0], P[:, 1], np.ones(25)]); M, *_ = np.linalg.lstsq(A, Lc[:, :2], rcond=None)
    res = float(np.abs(A @ M - Lc[:, :2]).max())
    lx = ex * M[0, 0] + ny * M[1, 0] + M[2, 0]; ly = ex * M[0, 1] + ny * M[1, 1] + M[2, 1]
    nd = ndvi.ravel()
    ii, jj, ok = g1.index(lx, ly)
    tot = np.bincount((ii * g1.ny + jj)[ok], minlength=g1.nx * g1.ny).astype(float)
    veg = np.bincount((ii * g1.ny + jj)[ok], weights=(nd[ok] >= 0.25).astype(float), minlength=g1.nx * g1.ny)
    with np.errstate(all="ignore"):
        NV = (veg / tot).reshape(g1.nx, g1.ny)
    # registration: best shift of NDVI share vs lidar canopy (all points, excl. buildings and private zone)
    best = None
    base = (lid_can).astype(float)
    sc = {}
    for dx in np.arange(-4, 4.01, 1.0):
        for dy in np.arange(-4, 4.01, 1.0):
            Nsh = np.roll(np.roll(np.nan_to_num(NV), int(dx), 0), int(dy), 1)
            sc[(dx, dy)] = float(((Nsh >= 0.5) & lid_can).sum() / max(lid_can.sum(), 1))
    (bx, by), bs = max(sc.items(), key=lambda kv: kv[1])
    NVs = np.roll(np.roll(np.nan_to_num(NV), int(bx), 0), int(by), 1)
    canopy = lid_can & (NVs >= 0.5)
    can_lowlid = (NVs >= 0.5) & ~bld & ~priv & ~(np.isfinite(CHM) & (CHM >= 2.5))
    # peaks of CHM inside canopy
    C2 = np.where(canopy, CHM, -9.0)
    pk = canopy & (C2 >= maxfilt(C2, 3) - 1e-9)
    pkxy = np.column_stack([X[pk], Y[pk]]); pkh = CHM[pk]
    # generated trees
    T = [f for f in rv.features.values() if f["class"] == "tree"]
    adm = set(json.load(open(BUILD / "build_report.json"))["tree_policy_admitted"])
    trees = []
    for f in T:
        at = {k: v for k, v in f["attributes"]}
        p = rv.rel.frame.ecef_q_to_local(np.array([[at["anchor_qx"], at["anchor_qy"], at["anchor_qz"]]], np.int64))[0]
        trees.append({"fid": f["feature_id"], "x": float(p[0]), "y": float(p[1]), "h": at["height_mm"] / 1000, "r": at["crown_diameter_mm"] / 2000, "adm": f["feature_id"] in adm})
    trees = [t for t in trees if not in_private(t["x"], t["y"])]
    def disc(sel):
        m = np.zeros((g1.nx, g1.ny), bool)
        for t in sel:
            m |= (X - t["x"]) ** 2 + (Y - t["y"]) ** 2 <= max(t["r"], 0.5) ** 2
        return m
    Z = zone & ~priv
    out = {"naip": {"acq": "2023-05-25", "region_to_level_fit_residual_m": res, "best_shift_cells_dxdy": [float(bx), float(by)], "canopy_overlap_at_best": bs,
                    "overlap_at_zero": sc[(0.0, 0.0)]},
           "cells_valid_m2": int((~priv).sum()),
           "lidar_canopy_cells": int(lid_can.sum()), "canopy_mask_cells": int(canopy.sum()), "ndvi_veg_low_cells": int(can_lowlid.sum()),
           "canopy_mask_street_zone": int((canopy & Z).sum()), "canopy_mask_outside": int((canopy & ~Z).sum()),
           "peaks": int(pk.sum()), "peaks_street_zone": int((pk & Z).sum()), "trees_total": len(trees), "trees_admitted": sum(t["adm"] for t in trees)}
    for name, sel in (("admitted", [t for t in trees if t["adm"]]), ("released_all", trees)):
        D_ = disc(sel)
        out["coverage_" + name] = {"canopy_in_discs": int((canopy & D_).sum()), "share_of_canopy": float((canopy & D_).sum() / canopy.sum()),
                                   "share_street_zone": float((canopy & D_ & Z).sum() / max((canopy & Z).sum(), 1)),
                                   "share_outside_zone": float((canopy & D_ & ~Z).sum() / max((canopy & ~Z).sum(), 1))}
        # peaks matched within 3 m
        if len(sel):
            tp = np.array([[t["x"], t["y"]] for t in sel])
            dm = np.array([np.hypot(*(tp - p).T).min() for p in pkxy])
        else:
            dm = np.full(len(pkxy), 99.0)
        pz = Z[g1.index(pkxy[:, 0], pkxy[:, 1])[0], g1.index(pkxy[:, 0], pkxy[:, 1])[1]]
        out["peaks_matched_" + name] = {"all": int((dm <= 3).sum()), "street_zone": int(((dm <= 3) & pz).sum()), "missed_street_zone": int(((dm > 3) & pz).sum()), "missed_all": int((dm > 3).sum())}
    # per tree support & height
    supp, dh, dist = [], [], []
    for t in trees:
        m = (X - t["x"]) ** 2 + (Y - t["y"]) ** 2 <= max(t["r"], 0.5) ** 2
        t["support"] = float(canopy[m].mean()) if m.any() else 0.0
        t["lidar_max"] = float(np.nanmax(np.where(m, CHM, np.nan))) if np.isfinite(CHM[m]).any() else None
        if len(pkxy):
            dd = np.hypot(*(pkxy - [t["x"], t["y"]]).T); k = int(dd.argmin()); t["peak_dist"] = float(dd[k]); t["peak_dh"] = float(t["h"] - pkh[k])
    def q(a):
        a = np.array(a, float); return {"n": int(len(a)), "median": float(np.median(a)), "p10": float(np.percentile(a, 10)), "p90": float(np.percentile(a, 90))} if len(a) else None
    for name, sel in (("admitted", [t for t in trees if t["adm"]]), ("released_all", trees)):
        out["per_tree_" + name] = {"n": len(sel), "support_ge_0.3": sum(t["support"] >= 0.3 for t in sel), "support_lt_0.1": sum(t["support"] < 0.1 for t in sel),
                                   "peak_dist": q([t["peak_dist"] for t in sel if "peak_dist" in t]), "height_minus_peak": q([t["peak_dh"] for t in sel if "peak_dh" in t]),
                                   "within_3m_of_peak": sum(t.get("peak_dist", 99) <= 3 for t in sel), "height_minus_lidar_max": q([t["h"] - t["lidar_max"] for t in sel if t["lidar_max"] is not None])}
    json.dump(out, open(WORK / "tree_summary.json", "w"), indent=1)
    np.savez_compressed(WORK / "tree_layers.npz", canopy=canopy, lid_can=lid_can, lowveg=can_lowlid, pk=pk, zone=Z, bld=bld, priv=priv, x0=g1.x0, y0=g1.y0)
    json.dump(trees, open(WORK / "tree_rows.json", "w"))
    print(json.dumps(out, indent=1))

main()
