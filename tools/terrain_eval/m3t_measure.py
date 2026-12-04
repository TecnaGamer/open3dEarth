"""M3-T terrain quality measurement on a DELIVERED release (read-only). Run with `python -I -B`.

Independent check: the raw DTM GeoTIFF is read here separately (rasterio), never through the compiler's terrain field.
Release geometry comes from collision.o3col (the physics product). ENU -> national CRS uses the compiler's pinned geodesy
pipeline in the INVERSE direction (the forward direction made the release), so horizontal registration is exact to
the transform round trip; vertical = the national height (NAP / NN2000) of the same pipeline.

Metrics (per draped class): |mesh - DTM| at every valid raw DTM pixel centre covered by exactly one draped level-0
triangle; horizontal edge length; triangle density; dihedral angle across interior edges (shading discontinuity under
flat shading = the geometric facet angle); glb NORMAL presence; product sizes.
Usage: m3t_measure.py --release <build dir> --region <region json> --data-root <open3dearth-data> --out <json>
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve()
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO / "tools" / "visual"))
sys.path.insert(0, str(REPO))
import o3v  # noqa: E402

DRAPED = ("terrain", "road", "road_verge", "ground_unclassified")


def enu_to_national(header, v, region):
    from compiler.real.geodesy import converter_for_region
    fr = header["frame_record"]
    b = np.array([float.fromhex(x) for x in fr["basis_hex"]]).reshape(3, 3)
    q = 2.0 ** fr["crs"]["quantum_exp"]
    origin = np.array(fr["origin_q"], np.float64) * q
    ecef = origin + v @ b                                  # v[:, r] = d . b[r]  ->  d = v @ b (orthonormal rows)
    conv = converter_for_region(region, None)
    lon, lat, h = conv._g.transform(ecef[:, 0], ecef[:, 1], ecef[:, 2], direction="INVERSE")
    x, y, H = conv._t.transform(np.asarray(lon), np.asarray(lat), np.asarray(h), direction="INVERSE")
    return np.column_stack([x, y, H])


def read_dtm(path, bbox):
    import rasterio
    with rasterio.open(path) as ds:
        a = ds.read(1).astype(np.float64)
        nod = ds.nodata
        tr = ds.transform
    if nod is not None:
        a[a == nod] = np.nan
    a[~np.isfinite(a)] = np.nan
    a[np.abs(a) > 1e5] = np.nan
    res = tr.a
    xs = tr.c + (np.arange(a.shape[1]) + 0.5) * res
    ys = tr.f + (np.arange(a.shape[0]) + 0.5) * tr.e
    cx = (xs >= bbox[0]) & (xs <= bbox[2])
    cy = (ys >= bbox[1]) & (ys <= bbox[3])
    return a[np.ix_(cy, cx)], xs[cx], ys[cy], res


def raster_hits(P, T, xs, ys):
    """For every pixel centre (xs x ys grid): number of triangles covering it and the interpolated z of the last."""
    res_x = xs[1] - xs[0]
    res_y = ys[1] - ys[0]                                      # negative (north-up)
    cnt = np.zeros((len(ys), len(xs)), np.int32)
    zz = np.full((len(ys), len(xs)), np.nan)
    tid = np.full((len(ys), len(xs)), -1, np.int64)
    A, B, C = P[T[:, 0]], P[T[:, 1]], P[T[:, 2]]
    mnx = np.minimum(np.minimum(A[:, 0], B[:, 0]), C[:, 0])
    mxx = np.maximum(np.maximum(A[:, 0], B[:, 0]), C[:, 0])
    mny = np.minimum(np.minimum(A[:, 1], B[:, 1]), C[:, 1])
    mxy = np.maximum(np.maximum(A[:, 1], B[:, 1]), C[:, 1])
    i0 = np.clip(np.ceil((mnx - xs[0]) / res_x - 1e-9), 0, len(xs)).astype(np.int64)
    i1 = np.clip(np.floor((mxx - xs[0]) / res_x + 1e-9), -1, len(xs) - 1).astype(np.int64)
    j0 = np.clip(np.ceil((mxy - ys[0]) / res_y - 1e-9), 0, len(ys)).astype(np.int64)
    j1 = np.clip(np.floor((mny - ys[0]) / res_y + 1e-9), -1, len(ys) - 1).astype(np.int64)
    ni, nj = np.maximum(i1 - i0 + 1, 0), np.maximum(j1 - j0 + 1, 0)
    n = ni * nj
    order = np.flatnonzero(n > 0)
    chunk = 200000
    for s in range(0, len(order), chunk):
        idx = order[s:s + chunk]
        rep = np.repeat(idx, n[idx])
        start = np.repeat(np.cumsum(n[idx]) - n[idx], n[idx])
        k = np.arange(len(rep)) - start
        ii = i0[rep] + k % ni[rep]
        jj = j0[rep] + k // ni[rep]
        px, py = xs[ii], ys[jj]
        a, b, c = A[rep], B[rep], C[rep]
        d = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
        ok = np.abs(d) > 1e-12
        w1 = ((px - a[:, 0]) * (c[:, 1] - a[:, 1]) - (py - a[:, 1]) * (c[:, 0] - a[:, 0])) / np.where(ok, d, 1)
        w2 = ((b[:, 0] - a[:, 0]) * (py - a[:, 1]) - (b[:, 1] - a[:, 1]) * (px - a[:, 0])) / np.where(ok, d, 1)
        w0 = 1 - w1 - w2
        e = -1e-9
        inside = ok & (w0 >= e) & (w1 >= e) & (w2 >= e)
        ii, jj, rep = ii[inside], jj[inside], rep[inside]
        z = w0[inside] * a[inside, 2] + w1[inside] * b[inside, 2] + w2[inside] * c[inside, 2]
        np.add.at(cnt, (jj, ii), 1)
        zz[jj, ii] = z
        tid[jj, ii] = rep
    return cnt, zz, tid


def stats(x):
    x = np.asarray(x, np.float64)
    x = x[np.isfinite(x)]
    if not len(x):
        return {"n": 0}
    a = np.abs(x)
    return {"n": int(len(x)), "mean": round(float(x.mean()), 4), "rmse": round(float(np.sqrt((x * x).mean())), 4),
            "p50_abs": round(float(np.percentile(a, 50)), 4), "p95_abs": round(float(np.percentile(a, 95)), 4),
            "p99_abs": round(float(np.percentile(a, 99)), 4), "max_abs": round(float(a.max()), 4)}


def dihedral(P, T):
    """Angle (deg) between upward normals of triangle pairs sharing an edge (welded vertices), plus edge lengths."""
    a, b, c = P[T[:, 0]], P[T[:, 1]], P[T[:, 2]]
    nrm = np.cross(b - a, c - a)
    ln = np.linalg.norm(nrm, axis=1)
    good = ln > 1e-12
    nrm = nrm / np.where(good, ln, 1)[:, None]
    nrm[nrm[:, 2] < 0] *= -1
    e = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
    tri = np.tile(np.arange(len(T)), 3)
    e.sort(axis=1)
    key = e[:, 0].astype(np.int64) * (1 << 32) + e[:, 1]
    o = np.argsort(key, kind="stable")
    key, tri = key[o], tri[o]
    same = key[1:] == key[:-1]
    single = np.ones(len(key), bool)
    single[1:] &= ~same
    single[:-1] &= ~same
    first = np.flatnonzero(same)
    # only edges with exactly two triangles
    two = same.copy()
    two[1:] &= ~same[:-1]
    two[:-1] &= ~same[1:]
    i = np.flatnonzero(two)
    t0, t1 = tri[i], tri[i + 1]
    ok = good[t0] & good[t1]
    cosv = np.clip(np.einsum("ij,ij->i", nrm[t0[ok]], nrm[t1[ok]]), -1, 1)
    ang = np.degrees(np.arccos(cosv))
    hl = np.hypot(*(P[e[:, 0], :2] - P[e[:, 1], :2]).T)
    return ang, hl, int(len(first))


def glb_info(path):
    data = Path(path).read_bytes()
    jl = struct.unpack_from("<I", data, 12)[0]
    js = json.loads(data[20:20 + jl])
    n_norm = sum(1 for m in js["meshes"] for p in m["primitives"] if "NORMAL" in p["attributes"])
    return {"meshes": len(js["meshes"]), "primitives_with_NORMAL": n_norm}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--release", required=True)
    ap.add_argument("--region", required=True)
    ap.add_argument("--data-root", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    region = json.loads(Path(a.region).read_text())
    rel, commit = o3v.find_release(Path(a.release))
    header, v, t, s = o3v.read_collision(rel / "collision.o3col")
    cls_names = [x["class"] for x in header["surfaces"]]
    tri_cls = np.array(cls_names, dtype=object)[s]
    bb = region.get("bbox_rd_mm") or region.get("bbox_mm")
    bbox = [x / 1000.0 for x in bb]
    P = enu_to_national(header, v, region)
    dtm_inp = region["inputs"].get("ahn4_dtm") or region["inputs"]["dtm"]
    dtm, xs, ys, res = read_dtm(Path(a.data_root) / dtm_inp["path"], bbox)
    out = {"release": str(rel), "commit": commit, "dtm_res_m": res, "dtm_valid_px": int(np.isfinite(dtm).sum()),
           "classes": {}, "files": {p.name: p.stat().st_size for p in sorted(rel.iterdir())}, "glb": glb_info(rel / "visual.glb")}
    area_km2 = (bbox[2] - bbox[0]) * (bbox[3] - bbox[1]) / 1e6
    dmask = np.isin(tri_cls, DRAPED)
    Td = t[dmask].astype(np.int64)
    cnt, zz, tid = raster_hits(P, Td, xs, ys)
    one = (cnt == 1) & np.isfinite(dtm)
    err = zz - dtm
    tcls = tri_cls[dmask]
    for c in DRAPED + ("ALL_DRAPED",):
        m = np.isin(tri_cls, DRAPED) if c == "ALL_DRAPED" else (tri_cls == c)
        T = t[m].astype(np.int64)
        if not len(T):
            continue
        sel = one & (np.isin(tcls[np.maximum(tid, 0)], DRAPED) if c == "ALL_DRAPED" else (tcls[np.maximum(tid, 0)] == c))
        ang, hl, nshared = dihedral(P, T)
        u, w = P[T[:, 1], :2] - P[T[:, 0], :2], P[T[:, 2], :2] - P[T[:, 0], :2]
        area = 0.5 * np.abs(u[:, 0] * w[:, 1] - u[:, 1] * w[:, 0])
        out["classes"][c] = {
            "triangles": int(len(T)), "tri_per_km2_of_own_area": round(float(len(T) / max(area.sum() / 1e6, 1e-9))),
            "own_area_km2": round(float(area.sum() / 1e6), 4), "region_km2": area_km2,
            "edge_len_m": {"p05": round(float(np.percentile(hl, 5)), 3), "p50": round(float(np.percentile(hl, 50)), 3),
                           "p95": round(float(np.percentile(hl, 95)), 3), "max": round(float(hl.max()), 3)},
            "dihedral_deg": {"n_edges": int(len(ang)), "p50": round(float(np.percentile(ang, 50)), 3),
                             "p95": round(float(np.percentile(ang, 95)), 3), "p99": round(float(np.percentile(ang, 99)), 3),
                             "gt5": round(float((ang > 5).mean()), 4), "gt10": round(float((ang > 10).mean()), 4),
                             "gt20": round(float((ang > 20).mean()), 4)},
            "err_vs_raw_dtm_m": stats(err[sel]),
        }
    out["coverage"] = {"px_one_hit": int(one.sum()), "px_multi_hit": int((cnt > 1).sum()), "px_no_hit": int((cnt == 0).sum())}
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(out, indent=1, sort_keys=True))
    print(json.dumps({k: out["classes"][k]["err_vs_raw_dtm_m"] for k in out["classes"]}, indent=None))


if __name__ == "__main__":
    main()
