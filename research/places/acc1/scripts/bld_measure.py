# NOTE (ACC-8): analysis script; reads shapes records UNCHECKED (no release binding, no sha pin). Product code must use lidar_shapes.load_shapes_doc.
"""ACC-1b part A: building massing vs lidar. Pre-registered rules: research/places/acc1/PREREG.md (A1-A6)."""
import os
import json, sys
sys.path.insert(0, os.path.expanduser("~/Documents/open3dearth/research/places/acc1/scripts"))
from common import *
import shapely
from collections import deque

GAP, MINCELLS, MINCLUSTER = 1.5, 12, 12


def label4(mask):
    """4-connected labels of a boolean array (no scipy)."""
    lab = np.zeros(mask.shape, np.int32); n = 0
    for i, j in zip(*np.nonzero(mask)):
        if lab[i, j]:
            continue
        n += 1; q = deque([(i, j)]); lab[i, j] = n
        while q:
            a, b = q.popleft()
            for c, d in ((a+1, b), (a-1, b), (a, b+1), (a, b-1)):
                if 0 <= c < mask.shape[0] and 0 <= d < mask.shape[1] and mask[c, d] and not lab[c, d]:
                    lab[c, d] = n; q.append((c, d))
    return lab, n


def levels(Z, own_mask):
    """A3: gap-split levels of the heights in own_mask; each level needs >= 12 cells and a 4-connected cluster >= 12.
    -> list of (median z, cells)."""
    idx = np.argwhere(own_mask & np.isfinite(Z))
    if len(idx) < MINCELLS:
        return []
    z = Z[idx[:, 0], idx[:, 1]]
    o = np.argsort(z); zs = z[o]
    cut = np.nonzero(np.diff(zs) >= GAP)[0] + 1
    out = []
    for grp in np.split(np.arange(len(zs)), cut):
        if len(grp) < MINCELLS:
            continue
        sel = idx[o[grp]]
        m = np.zeros(Z.shape, bool); m[sel[:, 0], sel[:, 1]] = True
        lab, n = label4(m[sel[:, 0].min():sel[:, 0].max()+1, sel[:, 1].min():sel[:, 1].max()+1])
        big = max((int((lab == k).sum()) for k in range(1, n+1)), default=0)
        if big >= MINCLUSTER:
            out.append((float(np.median(zs[grp])), int(len(grp))))
    return out


def main():
    rv = load_release()
    etri, ecls, efid, corrected = expected_tris(rv)
    shapes = json.load(open(SHAPES))["buildings"]
    lo = np.minimum(etri.reshape(-1, 3).min(0)[:2], rv.V[:, :2].min(0)); hi = np.maximum(etri.reshape(-1, 3).max(0)[:2], rv.V[:, :2].max(0))
    g = S.Grid.around(lo, hi, S.RES); g1 = g.coarse()
    bt = etri[ecls == "building"]
    PZ, _ = S.zbuffer(g, bt)
    P1 = S.coarse_median(PZ)
    fps = rv.footprints(); bfids = sorted(fps)
    own1, interior1, edge1 = S._footprint_rasters(g1, fps, bfids)
    d = np.load(FRAME)
    xyz, cls, rn, nr = d["xyz"], d["cls"], d["rn"], d["nr"]
    odd = (np.arange(len(xyz)) % 2) == 1
    gnd = cls == 2
    Gall, _ = S.cell_median(g1, xyz[gnd, 0], xyz[gnd, 1], xyz[gnd, 2]); dtm = S.fill_nearest(Gall)
    cand = (cls == 1) & (rn == nr)
    hz = xyz[cand, 2] - g1.sample(dtm, xyz[cand, 0], xyz[cand, 1])
    b = np.nonzero(cand)[0][np.nan_to_num(hz, nan=-1) >= 2.0]
    Ball, Nall = S.cell_median(g1, xyz[b, 0], xyz[b, 1], xyz[b, 2])
    Bodd, Nodd = S.cell_median(g1, xyz[b[odd[b]], 0], xyz[b[odd[b]], 1], xyz[b[odd[b]], 2])
    # all returns incl. multi-return for the missing-building test
    anyh = xyz[:, 2] - g1.sample(dtm, xyz[:, 0], xyz[:, 1])
    st = np.nonzero((cls != 2) & (np.nan_to_num(anyh, nan=-1) >= 3.0))[0]
    i, j, ok = g1.index(xyz[st, 0], xyz[st, 1]); st = st[ok]; i, j = i[ok], j[ok]
    flat = i * g1.ny + j
    ncell = np.bincount(flat, minlength=g1.nx * g1.ny).astype(float)
    nmulti = np.bincount(flat, weights=(rn[st] != nr[st]).astype(float), minlength=g1.nx * g1.ny)
    sz = np.bincount(flat, weights=xyz[st, 2], minlength=g1.nx * g1.ny); sz2 = np.bincount(flat, weights=xyz[st, 2] ** 2, minlength=g1.nx * g1.ny)
    with np.errstate(all="ignore"):
        mean = sz / ncell; sd = np.sqrt(np.maximum(sz2 / ncell - mean ** 2, 0)); mshare = nmulti / ncell
    # solid structure cell: >= 4 returns >= 3 m up, < 20 % multi-return, z spread < 0.35 m (rooftops; trees are rough)
    Nst = np.where((ncell >= 4) & (mshare < 0.2) & (sd < 0.35), ncell, 0).reshape(g1.nx, g1.ny)
    xs, ys = g1.centres()
    rows = []
    for bi, f in enumerate(bfids):
        c = fps[f].centroid
        if in_private(c.x, c.y) or in_private(*fps[f].bounds[:2]) or in_private(*fps[f].bounds[2:]):
            continue
        sh = shapes.get(f, {})
        m = (own1 == bi) & interior1
        mo = m & (Nodd >= 2) & np.isfinite(P1) & np.isfinite(Bodd)
        ma = m & (Nall >= 2) & np.isfinite(P1) & np.isfinite(Ball)
        row = {"fid": f, "x": round(c.x, 1), "y": round(c.y, 1), "area_m2": round(fps[f].area, 1),
               "shell": f in corrected, "status": sh.get("status"), "reasons": sh.get("reasons"),
               "osm": [k for k in rv.features[f].get("external_keys", [])][:1] if "external_keys" in rv.features[f] else None}
        row["lidar_cells"] = int(ma.sum())
        if mo.sum() >= 10:
            e = P1[mo] - Bodd[mo]
            row.update(cells=int(mo.sum()), bias=float(np.median(e)), mae=float(np.mean(np.abs(e))),
                       off_cells=int((np.abs(e) > 2.0).sum()), off_frac=float((np.abs(e) > 2.0).mean()))
            row["off"] = bool(row["off_cells"] >= 30 and row["off_frac"] >= 0.15)
            row["big_neg_cells"] = int((e < -2.0).sum()); row["big_pos_cells"] = int((e > 2.0).sum())
        if ma.sum() >= 12:
            Ll = levels(Ball, ma); Gl = levels(P1, ma)
            row["lidar_levels"] = Ll; row["gen_levels"] = Gl
            big = sorted(Ll, key=lambda t: -t[1])[:2]
            row["hw"] = bool(len(Ll) >= 2 and len(Gl) <= 1 and len(big) == 2 and all(t[1] >= 15 and t[1] >= 0.1 * ma.sum() for t in big)
                             and abs(big[0][0] - big[1][0]) >= 2.0 and row.get("off", False))
            row["hw_stepped_drawn"] = bool(len(Ll) >= 2 and len(Gl) >= len(Ll))
            sl, ns = S.slope_share(Ball, np.where(ma, 1, 0), 1); sp, nsp = S.slope_share(P1, np.where(ma, 1, 0), 1)
            row["form_lidar"] = None if sl is None or ns < 10 else ("pitched" if sl > .3 else "flat")
            row["form_gen"] = None if sp is None or nsp < 10 else ("pitched" if sp > .3 else "flat")
        if sh.get("error_before"):
            row["shapes_mae_before"] = sh["error_before"]["mae_m"]
        rows.append(row)
    # A6 completeness: lidar structure cells with no released footprint within 1 m
    R = _dil(own1 >= 0, 1)
    miss = (Nst >= 2) & ~R
    lab, n = label4(miss)
    clusters = []
    for k in range(1, n + 1):
        ij = np.argwhere(lab == k)
        if len(ij) >= 25:
            cx, cy = xs[ij[:, 0]].mean(), ys[ij[:, 1]].mean()
            if not in_private(cx, cy):
                clusters.append({"x": round(float(cx), 1), "y": round(float(cy), 1), "cells": int(len(ij))})
    phantoms = [r["fid"] for r in rows if r["lidar_cells"] < 0.2 * (own1 == bfids.index(r["fid"])).sum()]
    json.dump({"rows": rows, "missing_clusters": clusters, "phantom_footprints": phantoms,
               "grid": {"res_m": 1.0}}, open(WORK / "bld_rows.json", "w"))
    print("buildings", len(rows), "missing clusters", len(clusters), "phantoms", len(phantoms))


def _dil(m, r):
    return S._zone(m, r)

main()
