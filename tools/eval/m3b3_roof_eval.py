"""M3-B3 roof error against RAW AHN4 class-6 (building) points through the validator's independent reader path.

Independent of the compiler: no compiler/real or compiler.coordinates code is used to move points or vertices.
  * AHN points: the class-6 LAS crops of the AHN4 GeoTiles (CC0) read with laspy, exact duplicates (tile overlaps)
    dropped, region bbox only, every `--every`-th point after a lexicographic sort (deterministic subsample).
  * CRS: pyproj EPSG:7415 (RD New + NAP) -> EPSG:4937 (ETRS89 3D) with the verified grid directories of
    compiler/validate/sources.py on the PROJ path (network disabled), then sources.geodetic_to_ecef (GRS80) and the
    release frame record (origin_q x Q, basis rows E, N, U), as the validators do for plan positions.
  * Release: features.arrow int32 position offsets + manifest frame origin_q -> ECEF metres -> the same ENU.
Per building (BGT key): AHN points inside its delivered top surface shrunk by --inset m; residual = AHN z - top-most
up-facing triangle z there. Caveat (DEDUCED): 3D BAG is reconstructed from AHN, so AHN is independent of this code
path, not of the 3D BAG input itself.

usage: python -I -B tools/eval/m3b3_roof_eval.py --region <cfg.json> --release <dir> --release <dir> --out <json>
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
from compiler.validate import sources as S  # noqa: E402

LAS = ["/home/tecnagamer/open3dearth-data/out/m3b/work/37HN1_03.bld6.las",
       "/home/tecnagamer/open3dearth-data/out/m3b/work/37HN1_08.bld6.las",
       "/home/tecnagamer/open3dearth-data/out/m3b/work/37HN1_09.bld6.las"]


def ahn_rd(bbox_mm, every):
    import laspy
    P = []
    for f in LAS:
        las = laspy.read(f)
        c = np.asarray(las.classification)
        x, y, z = np.asarray(las.x), np.asarray(las.y), np.asarray(las.z)
        m = (c == 6) & (x >= bbox_mm[0] / 1000) & (x <= bbox_mm[2] / 1000) & (y >= bbox_mm[1] / 1000) & (y <= bbox_mm[3] / 1000)
        P.append(np.column_stack([x[m], y[m], z[m]]))
    P = np.unique(np.round(np.concatenate(P), 3), axis=0)          # sorted, overlap duplicates dropped
    return P[::every]


def to_enu(P_rd, frame_record):
    import pyproj
    pyproj.network.set_network_enabled(False)
    root = S.data_root()
    for d in S.GRID_DIRS:
        if (root / d).is_dir():
            pyproj.datadir.append_data_dir(str(root / d))
    t = pyproj.Transformer.from_crs("EPSG:7415", "EPSG:4937", always_xy=True)
    lon, lat, h = t.transform(P_rd[:, 0], P_rd[:, 1], P_rd[:, 2], errcheck=True)
    origin = np.asarray(frame_record["origin_q"], np.float64) * S.Q
    basis = np.array([float.fromhex(v) for v in frame_record["basis_hex"]], np.float64).reshape(3, 3)
    e = S.geodetic_to_ecef(np.asarray(lon), np.asarray(lat), np.asarray(h))
    return (e - origin) @ basis.T, t.definition


def release(rel: Path):
    import pyarrow.ipc as ipc
    man = json.loads((rel / "manifest.json").read_bytes())
    fr = man["frame"]["record"]
    origin_q = np.asarray(fr["origin_q"], np.int64)
    basis = np.array([float.fromhex(v) for v in fr["basis_hex"]], np.float64).reshape(3, 3)
    t = ipc.open_file(str(rel / "features.arrow")).read_all()
    cls = t.column("class").to_pylist()
    out = {}
    for i in [k for k, c in enumerate(cls) if c == "building"]:
        row = t.slice(i, 1).to_pylist()[0]
        key = next((k[1] for k in row["external_keys"] if k[0] == "nl.bgt.pand"), row["feature_id"])
        q = np.asarray(row["positions"], np.int64)
        V = (q * S.Q) @ basis.T                       # offsets from origin_q: ECEF delta -> ENU (basis rows E, N, U)
        attrs = {a["key"]: json.loads(a["value_json"]) for a in row["attributes"]}
        out[key] = (V, np.asarray(row["triangles"], np.int64), attrs)
    return fr, out


def z_top(V, T, px, py):
    a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    n = np.cross(b - a, c - a)
    up = n[:, 2] > 1e-9 * np.linalg.norm(n, axis=1)
    a, b, c = a[up], b[up], c[up]
    polys = shapely.polygons(np.stack([a[:, :2], b[:, :2], c[:, :2], a[:, :2]], 1))
    foot = shapely.union_all(polys)
    pi, ti = shapely.STRtree(polys).query(shapely.points(px, py), predicate="intersects")
    z = np.full(len(px), np.nan)
    if len(pi):
        A, B, C = a[ti], b[ti], c[ti]
        x, y = px[pi], py[pi]
        det = (B[:, 1] - C[:, 1]) * (A[:, 0] - C[:, 0]) + (C[:, 0] - B[:, 0]) * (A[:, 1] - C[:, 1])
        l1 = ((B[:, 1] - C[:, 1]) * (x - C[:, 0]) + (C[:, 0] - B[:, 0]) * (y - C[:, 1])) / det
        l2 = ((C[:, 1] - A[:, 1]) * (x - C[:, 0]) + (A[:, 0] - C[:, 0]) * (y - C[:, 1])) / det
        np.fmax.at(z, pi, l1 * A[:, 2] + l2 * B[:, 2] + (1 - l1 - l2) * C[:, 2])
    return z, foot


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--region", required=True)
    ap.add_argument("--release", action="append", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--every", type=int, default=4)
    ap.add_argument("--inset", type=float, default=0.5)
    a = ap.parse_args(argv)
    region = json.loads(Path(a.region).read_text())
    rels = [(r, *release(Path(r))) for r in a.release]
    fr0 = rels[0][1]
    if any(r[1] != fr0 for r in rels):
        raise SystemExit("releases use different frames")
    P = ahn_rd(region["bbox_rd_mm"], a.every)
    L, op = to_enu(P, fr0)
    common = sorted(set.intersection(*[set(r[2]) for r in rels]))
    per = {}
    for name, _fr, B in rels:
        rows = {}
        for key in common:
            V, T, at = B[key]
            z0 = None
            # inner footprint from the top surface
            a_, b_, c_ = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
            n = np.cross(b_ - a_, c_ - a_)
            if not np.any(n[:, 2] > 0):
                continue
            _z, foot = z_top(V, T, np.zeros(0), np.zeros(0))
            inner = foot.buffer(-a.inset)
            if inner.is_empty:
                continue
            x0, y0, x1, y1 = inner.bounds
            idx = np.flatnonzero((L[:, 0] >= x0) & (L[:, 0] <= x1) & (L[:, 1] >= y0) & (L[:, 1] <= y1))
            idx = idx[shapely.contains_xy(inner, L[idx, 0], L[idx, 1])]
            if len(idx) < 10:
                continue
            z0, _f = z_top(V, T, L[idx, 0], L[idx, 1])
            ok = np.isfinite(z0)
            r = L[idx[ok], 2] - z0[ok]
            rows[key] = {"n": int(ok.sum()), "mae_m": float(np.mean(np.abs(r))), "rmse_m": float(np.sqrt(np.mean(r ** 2))),
                         "within_0p5m": int((np.abs(r) <= 0.5).sum()), "med_m": float(np.median(r)),
                         "z_rule": at.get("z_rule"), "tris": int(len(T))}
        per[name] = rows
    keys = sorted(set.intersection(*[set(v) for v in per.values()]))
    res = {"ahn_points_used": int(len(L)), "every": a.every, "inset_m": a.inset, "crs_operation": op,
           "buildings": len(keys), "releases": {}}
    for name, rows in per.items():
        lod = [k for k in keys if str(rows[k]["z_rule"]).startswith("3dbag_lod22")]
        def agg(ks):
            if not ks:
                return {}
            ma = np.array([rows[k]["mae_m"] for k in ks])
            rm = np.array([rows[k]["rmse_m"] for k in ks])
            return {"buildings": len(ks), "mae_p50_m": float(np.median(ma)), "rmse_p50_m": float(np.median(rm)),
                    "rmse_p90_m": float(np.percentile(rm, 90)),
                    "within_0p5m_share": sum(rows[k]["within_0p5m"] for k in ks) / sum(rows[k]["n"] for k in ks)}
        res["releases"][name] = {"all": agg(keys), "lod22_in_this_release": agg(lod)}
    if len(per) == 2:
        (n0, a0), (n1, a1) = list(per.items())
        both = [k for k in keys if str(a0[k]["z_rule"]).startswith("3dbag_lod22") and str(a1[k]["z_rule"]).startswith("3dbag_lod22")]
        res["paired_lod22_in_both"] = {
            "buildings": len(both),
            "mae_p50_m": [float(np.median([a0[k]["mae_m"] for k in both])), float(np.median([a1[k]["mae_m"] for k in both]))]
            if both else None,
            "within_0p5m_share": [sum(a0[k]["within_0p5m"] for k in both) / max(1, sum(a0[k]["n"] for k in both)),
                                  sum(a1[k]["within_0p5m"] for k in both) / max(1, sum(a1[k]["n"] for k in both))]}
        worse = sorted([(k, a0[k]["rmse_m"], a1[k]["rmse_m"], a1[k]["z_rule"]) for k in keys
                        if a1[k]["rmse_m"] > a0[k]["rmse_m"] + 0.05], key=lambda w: w[1] - w[2])
        res["paired_all"] = {"second_better": sum(1 for k in keys if a1[k]["rmse_m"] < a0[k]["rmse_m"]), "of": len(keys),
                             "second_worse_by_gt_5cm": len(worse), "worst": worse[:15]}
    res["per_building"] = per
    Path(a.out).write_text(json.dumps(res, indent=1, sort_keys=True))
    print(json.dumps({k: v for k, v in res.items() if k != "per_building"}, indent=1))


if __name__ == "__main__":
    main()
