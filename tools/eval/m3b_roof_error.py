"""M3-B roof error of delivered releases against AHN4 class 6 (building) points: an independent read.

Reads the SHIPPED features.arrow (int32 quanta offsets + manifest frame), never the compiler's scene objects. AHN4
points (CC0) are extracted once with PDAL (class 6, region box, GeoTiles core) and moved into the release frame with
the region's ONE pinned conversion (geodesy) -> ECEF quanta -> frame local metres, exactly as the compiler moves
its own vertices. Per building (BGT key): AHN points inside the delivered roof footprint shrunk by `inset` m (wall and
eave points excluded); residual = AHN z - delivered top surface z (top-most up-facing triangle containing the point).
Also reports, per building, the 3D BAG self-reported b3_rmse_lod22 carried as an attribute (not recomputed).

Caveat (DEDUCED): 3D BAG reconstructs from AHN (b3_pw_bron: AHN3/4/5), so AHN4 is independent of this code path and
of the LoD1 rule, not of the 3D BAG source data's own input.

usage: python -I -B tools/eval/m3b_roof_error.py --region <cfg.json> --release <dir> [--release <dir> ...]
       --work <dir> --out <json> [--every 4] [--inset 0.5]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import shapely

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

TILES = ["/home/tecnagamer/open3dearth-data/cache/pc1/dl-ahn4t-37HN1_03/37HN1_03.LAZ",
         "/home/tecnagamer/open3dearth-data/cache/pc1/dl-ahn4t-37HN1_09/37HN1_09.LAZ",
         "/home/tecnagamer/open3dearth-data/cache/tools1/dl-ahn4t-37HN1_08/37HN1_08.LAZ"]


def ahn_points(region, work: Path, every: int):
    import laspy
    from compiler.real import pointcloud as pc
    b = [v / 1000.0 for v in region["bbox_rd_mm"]]
    parts = []
    for t in TILES:
        with laspy.open(t) as r:
            h = r.header
            core = pc.geotiles_core_mm(h.mins[:2], h.maxs[:2])
        cb = [max(b[0], core[0] / 1000), max(b[1], core[1] / 1000), min(b[2], core[2] / 1000), min(b[3], core[3] / 1000)]
        if cb[0] >= cb[2] or cb[1] >= cb[3]:
            continue
        out = work / (Path(t).stem + ".bld6.las")
        if not out.exists():
            pipe = pc.extract_pipeline(Path(t), out, cb, [6], offset_mm=(int(cb[0]) * 1000, int(cb[1]) * 1000))
            pc.run_pdal(pipe, work)
        p = pc.read_las_mm(out, core=core)
        parts.append(np.column_stack([p.x, p.y, p.z]) if hasattr(p, "x") else np.asarray(p.xyz_mm))
    P = np.concatenate(parts)
    P = P[np.lexsort((P[:, 2], P[:, 1], P[:, 0]))][::every]
    return P.astype(np.float64) / 1000.0


def release_buildings(rel: Path):
    import pyarrow.ipc as ipc
    from compiler.coordinates import LocalFrame
    man = json.loads((rel / "manifest.json").read_bytes())
    frame = LocalFrame.from_record(man["frame"]["record"])
    t = ipc.open_file(str(rel / "features.arrow")).read_all()
    cls = t.column("class").to_pylist()
    out = {}
    for i in [k for k, c in enumerate(cls) if c == "building"]:
        row = t.slice(i, 1).to_pylist()[0]
        key = next((k[1] for k in row["external_keys"] if k[0] == "nl.bgt.pand"), row["feature_id"])
        q = np.asarray(row["positions"], np.int64) + np.asarray(frame.origin_q, np.int64)
        V = frame.ecef_q_to_local(q)
        T = np.asarray(row["triangles"], np.int64)
        attrs = {a["key"]: json.loads(a["value_json"]) for a in row["attributes"]}
        out[key] = (V, T, attrs)
    return frame, out


def top_surface(V, T):
    a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    n = np.cross(b - a, c - a)
    up = n[:, 2] > 1e-9 * np.linalg.norm(n, axis=1)
    return a[up], b[up], c[up]


def z_at(a, b, c, px, py):
    """Top-most z of the triangles (a,b,c) containing each point (NaN where none)."""
    polys = shapely.polygons(np.stack([a[:, :2], b[:, :2], c[:, :2], a[:, :2]], axis=1))
    tree = shapely.STRtree(polys)
    pi, ti = tree.query(shapely.points(px, py), predicate="intersects")
    z = np.full(len(px), np.nan)
    if not len(pi):
        return z
    A, B, C = a[ti], b[ti], c[ti]
    x, y = px[pi], py[pi]
    det = (B[:, 1] - C[:, 1]) * (A[:, 0] - C[:, 0]) + (C[:, 0] - B[:, 0]) * (A[:, 1] - C[:, 1])
    l1 = ((B[:, 1] - C[:, 1]) * (x - C[:, 0]) + (C[:, 0] - B[:, 0]) * (y - C[:, 1])) / det
    l2 = ((C[:, 1] - A[:, 1]) * (x - C[:, 0]) + (A[:, 0] - C[:, 0]) * (y - C[:, 1])) / det
    zz = l1 * A[:, 2] + l2 * B[:, 2] + (1 - l1 - l2) * C[:, 2]
    np.fmax.at(z, pi, zz)
    return z


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--region", required=True)
    ap.add_argument("--release", action="append", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--every", type=int, default=4)
    ap.add_argument("--inset", type=float, default=0.5)
    a = ap.parse_args(argv)
    from compiler.real.pipeline_real import make_converter
    region = json.loads(Path(a.region).read_text())
    work = Path(a.work)
    work.mkdir(parents=True, exist_ok=True)
    P = ahn_points(region, work, a.every)
    conv = make_converter(region)
    rels = [(Path(r), *release_buildings(Path(r))) for r in a.release]
    frame0 = rels[0][1]
    L = frame0.ecef_q_to_local(conv.to_ecef_q(P))
    common = sorted(set.intersection(*[set(r[2]) for r in rels]))
    res = {"ahn_points_used": int(len(L)), "every": a.every, "inset_m": a.inset, "buildings_common": len(common),
           "releases": {}}
    per = {}
    for rel, frame, B in rels:
        if frame.digest != frame0.digest:
            raise SystemExit("releases use different frames")
        rows = {}
        for key in common:
            V, T, at = B[key]
            ta, tb, tc = top_surface(V, T)
            if not len(ta):
                continue
            foot = shapely.union_all(shapely.polygons(np.stack([ta[:, :2], tb[:, :2], tc[:, :2], ta[:, :2]], 1)))
            inner = foot.buffer(-a.inset)
            if inner.is_empty:
                continue
            x0, y0, x1, y1 = inner.bounds
            m = (L[:, 0] >= x0) & (L[:, 0] <= x1) & (L[:, 1] >= y0) & (L[:, 1] <= y1)
            idx = np.flatnonzero(m)
            idx = idx[shapely.contains_xy(inner, L[idx, 0], L[idx, 1])]
            if len(idx) < 10:
                continue
            z = z_at(ta, tb, tc, L[idx, 0], L[idx, 1])
            ok = np.isfinite(z)
            r = L[idx[ok], 2] - z[ok]
            rows[key] = {"n": int(ok.sum()), "rmse_m": float(np.sqrt(np.mean(r ** 2))), "mae_m": float(np.mean(np.abs(r))),
                         "within_0p5m": int((np.abs(r) <= 0.5).sum()),
                         "med_m": float(np.median(r)), "p90_abs_m": float(np.percentile(np.abs(r), 90)),
                         "z_rule": at.get("z_rule"), "bag3d_rmse_lod22_mm": at.get("bag3d_rmse_lod22_mm"),
                         "tris": int(len(T))}
        per[str(rel)] = rows
    keys = sorted(set.intersection(*[set(v) for v in per.values()]))
    for rel, rows in per.items():
        rm = np.array([rows[k]["rmse_m"] for k in keys])
        ma = np.array([rows[k]["mae_m"] for k in keys])
        res["releases"][rel] = {"buildings": len(keys),
                                "rmse_m": {"p50": float(np.median(rm)), "p90": float(np.percentile(rm, 90)),
                                           "mean": float(rm.mean())},
                                "mae_m": {"p50": float(np.median(ma)), "mean": float(ma.mean())},
                                "pooled_within_0p5m_share": float(sum(rows[k]["within_0p5m"] for k in keys) /
                                                                  sum(rows[k]["n"] for k in keys)),
                                "pooled_mae_m": float(sum(rows[k]["mae_m"] * rows[k]["n"] for k in keys) /
                                                      sum(rows[k]["n"] for k in keys)),
                                "pooled_rmse_m": float(np.sqrt(sum(rows[k]["rmse_m"] ** 2 * rows[k]["n"] for k in keys) /
                                                               sum(rows[k]["n"] for k in keys)))}
    if len(per) == 2:
        (r0, a0), (r1, a1) = list(per.items())
        better = sum(1 for k in keys if a1[k]["rmse_m"] < a0[k]["rmse_m"])
        worse = [(k, a0[k]["rmse_m"], a1[k]["rmse_m"], a1[k]["z_rule"]) for k in keys if a1[k]["rmse_m"] > a0[k]["rmse_m"] + 0.05]
        res["paired"] = {"second_better": better, "of": len(keys),
                         "second_worse_by_gt_5cm": len(worse), "worst": sorted(worse, key=lambda w: w[1] - w[2])[:15]}
    if len(per) == 2:                              # per z_rule class of the second release
        (r0, a0), (r1, a1) = list(per.items())
        cats = {}
        for k in keys:
            zr = str(a1[k]["z_rule"])
            c = "lod22" if zr.startswith("3dbag_lod22") else ("demoted" if "demoted" in zr else "other")
            cats.setdefault(c, []).append(k)
        res["by_class"] = {c: {"buildings": len(ks),
                               "rmse_p50_m": [float(np.median([a0[k]["rmse_m"] for k in ks])),
                                              float(np.median([a1[k]["rmse_m"] for k in ks]))],
                               "mae_p50_m": [float(np.median([a0[k]["mae_m"] for k in ks])),
                                             float(np.median([a1[k]["mae_m"] for k in ks]))],
                               "within_0p5m_share": [sum(a0[k]["within_0p5m"] for k in ks) / sum(a0[k]["n"] for k in ks),
                                                     sum(a1[k]["within_0p5m"] for k in ks) / sum(a1[k]["n"] for k in ks)],
                               "tris": [sum(a0[k]["tris"] for k in ks), sum(a1[k]["tris"] for k in ks)]}
                           for c, ks in sorted(cats.items())}
    res["per_building"] = per
    Path(a.out).write_text(json.dumps(res, indent=1, sort_keys=True))
    print(json.dumps({k: v for k, v in res.items() if k != "per_building"}, indent=1))


if __name__ == "__main__":
    main()
