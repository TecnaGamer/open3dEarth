"""INSTR-1 measurement driver (read-only on inputs; writes only under --out, default <data>/instr1/).

    nice -n 19 <data>/envs/py/bin/python -I -B -m compiler.instr.measure

Inputs: the cv9 Fells Point release, the WEB-1 site (L2 baked tiles, credits.json) and the WEB-1 adapter build's
facade_layouts.json. Outputs: measure.json (every number in research/places/instr1/DESIGN.md), fells_v0.o3i (the v0
instruction file), chunks_l2.bin + chunks_l2.json (raw chunk payloads for the node brotli/decode measurement).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
import zlib
from collections import defaultdict
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
if str(REPO / "compiler" / "adapters") not in sys.path:
    sys.path.append(str(REPO / "compiler" / "adapters"))

from . import codec as C, container as K, grid as G, mesh as M, records as R   # noqa: E402

DATA = Path("/home/tecnagamer/open3dearth-data")
REL = DATA / "out/cv9/compile/releases/88c56ad732c99d16fadd500e36601c9681cfa1363e0708349d91499450df3525"
SITE = DATA / "web1/site"
BUILD_ID = "68b6ef0260d1c82a"
LAYOUTS = DATA / "web1/build/facade_layouts.json"
AREA_KM2 = 0.375                    # region bbox 500 m x 750 m (compiler/real/regions/fellspoint_place3_cv9r.json)
TILE = 128.0

GROUPS = ("facade", "roof", "road", "ground", "marking", "base_bld", "base", "tree", "furniture", "pavilion", "water")
MESH_TYPES = frozenset((b"MROF", b"MRDL", b"MGRD", b"MMRK", b"MBSB", b"MBAS", b"MTRE", b"MFUR", b"MPAV", b"MWAT", b"MFAC"))
TYPE_OF = {"roof": b"MROF", "road": b"MRDL", "ground": b"MGRD", "marking": b"MMRK", "base_bld": b"MBSB",
           "base": b"MBAS", "tree": b"MTRE", "furniture": b"MFUR", "pavilion": b"MPAV", "water": b"MWAT",
           "facade": b"MFAC"}


def group_of(name: str) -> str:
    n = re.sub(r"~e\d+$", "", name)
    n = re.sub(r"^o3e_(v|web)_", "", n)
    if n.startswith(("lib_roof", "roof_", "facade_generic_roof", "gen_roof")):
        return "roof"
    if n.startswith(("lib_", "gen_")):
        return "facade"
    if n.startswith("road_"):
        return "road"
    if n.startswith(("asphalt", "concrete", "paving", "soil")):
        return "ground"
    if n.startswith("marking"):
        return "marking"
    if n == "base_building" or n.startswith("base_massing"):
        return "base_bld"
    if n.startswith("base_"):
        return "base"
    if n.startswith(("tree", "bark")):
        return "tree"
    if n.startswith("ofu_"):
        return "furniture"
    if n.startswith("pav_"):
        return "pavilion"
    if n.startswith("water"):
        return "water"
    raise ValueError(f"unclassified material {name}")


# ---- inputs -------------------------------------------------------------------------------------------------------
_CT = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
_W = {"SCALAR": 1, "VEC2": 2, "VEC3": 3}


def _acc(doc, binary, i):
    a = doc["accessors"][i]
    v = doc["bufferViews"][a["bufferView"]]
    dt, w = np.dtype(_CT[a["componentType"]]), _W[a["type"]]
    stride = v.get("byteStride") or dt.itemsize * w
    start = v.get("byteOffset", 0) + a.get("byteOffset", 0)
    raw = np.lib.stride_tricks.as_strided(np.frombuffer(binary, np.uint8, offset=start),
                                          shape=(a["count"], dt.itemsize * w), strides=(stride, 1))
    return np.ascontiguousarray(raw).view(dt).reshape(a["count"], w)


def read_l2(path: Path):
    """-> [(material, P (n,3) ENU metres, T (m,3), UV (n,2) float or None)] of a WEB-1 tile (trusted local file)."""
    from compiler.web import gltf
    _, doc, binary = gltf.split(zlib.decompress(path.read_bytes()))
    node = doc["nodes"][0]
    t, s = np.asarray(node["translation"], float), np.asarray(node["scale"], float)
    out = []
    for pr in doc["meshes"][0]["primitives"]:
        g = _acc(doc, binary, pr["attributes"]["POSITION"]).astype(float) * s + t
        P = np.stack([g[:, 0], -g[:, 2], g[:, 1]], axis=1)                    # glTF (e, up, -n) -> ENU
        uv = _acc(doc, binary, pr["attributes"]["TEXCOORD_0"]).astype(float) if "TEXCOORD_0" in pr["attributes"] else None
        T = _acc(doc, binary, pr["indices"]).ravel().astype(np.int64).reshape(-1, 3)
        out.append((doc["materials"][pr["material"]]["name"], P, T, uv))
    return out


def tri_area_normal(P, T):
    c = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
    a = np.linalg.norm(c, axis=1)
    return 0.5 * a, c / np.maximum(a, 1e-30)[:, None]


# ---- entropy helpers ----------------------------------------------------------------------------------------------
def sizes(raw: bytes) -> dict:
    return {"raw": len(raw), "deflate9": len(C.compress(raw, C.DEFLATE, 9)), "zstd19": len(C.compress(raw, C.ZSTD, 19)),
            "zstd3": len(C.compress(raw, C.ZSTD, 3))}


def add(acc: dict, s: dict):
    for k, v in s.items():
        acc[k] = acc.get(k, 0) + v


def train_eval(chunks: dict, dict_size=16384):
    """chunks {key: raw}: train a zstd dictionary on even-keyed chunks, report odd-keyed chunks with and without it."""
    from compression import zstd
    keys = sorted(chunks)
    train = [chunks[k] for i, k in enumerate(keys) if i % 2 == 0 and len(chunks[k]) > 64]
    test = [chunks[k] for i, k in enumerate(keys) if i % 2 == 1]
    if len(train) < 4 or not test:
        return None
    try:
        zd = zstd.train_dict(train, dict_size)
    except Exception as e:                       # too few/small samples
        return {"error": type(e).__name__}
    plain = sum(len(C.compress(b, C.ZSTD, 19)) for b in test)
    withd = sum(len(C.compress(b, C.ZSTD, 19, zd)) for b in test)
    return {"test_chunks": len(test), "test_raw": sum(map(len, test)), "zstd19": plain, "zstd19_dict": withd,
            "dict_bytes": len(zd.dict_content), "gain": round(1 - withd / plain, 4)}


# ---- layers -------------------------------------------------------------------------------------------------------
def mesh_payload(parts) -> bytes:
    """parts: [(material id, mesh bytes)] -> one chunk payload"""
    head = [len(parts)] + [x for mid, b in parts for x in (mid, len(b))]
    return C.uvarint_encode(head) + b"".join(b for _, b in parts)


def l2_layer(out_dir: Path, rep: dict):
    tdir = SITE / "tiles/fellspoint" / BUILD_ID / "t"
    files = sorted(tdir.glob("2_*.glbz"))
    rep["web"] = {"l2_tiles": len(files), "l2_stored": sum(f.stat().st_size for f in files),
                  "l1_stored": sum(f.stat().st_size for f in tdir.glob("1_*.glbz")),
                  "l0_stored": sum(f.stat().st_size for f in tdir.glob("0_*.glbz")),
                  "materials_dir": sum(f.stat().st_size for f in (SITE / "materials").iterdir())}
    rep["web"]["l2_raw"] = sum(len(zlib.decompress(f.read_bytes())) for f in files)
    mats, chunks, chunks_uv, fid = {}, {}, {}, defaultdict(lambda: defaultdict(float))
    deg, ntri = 0, 0
    t_enc = 0.0
    for f in files:
        prims = read_l2(f)
        allP = np.concatenate([p for _, p, _, _ in prims])
        org = np.floor(allP[:, :2].mean(axis=0) / TILE) * TILE
        tx, ty = int(org[0] // TILE), int(org[1] // TILE)
        org_mm = np.array([org[0] * 1000, org[1] * 1000, 0], np.int64)
        per = defaultdict(list)
        per_uv = defaultdict(list)
        for name, P, T, uv in prims:
            g = group_of(name)
            mid = mats.setdefault(name, len(mats))
            q = np.round(P * 1000).astype(np.int64) - org_mm
            t0 = time.perf_counter()
            V, T2, _ = M.canon(q, T)
            b = M.encode(V, T2)
            uvq = np.round(uv * M.UV_Q).astype(np.int64) if uv is not None else None
            Vu, Tu, UVu = M.canon(q, T, uvq) if uvq is not None else (V, T2, None)
            bu = M.encode(Vu, Tu, UVu)
            t_enc += time.perf_counter() - t0
            V2, T3, _ = M.decode(b)                  # bit-exact round trip of the canonical form
            if not (np.array_equal(V2, V) and np.array_equal(T3, T2)):
                raise AssertionError("mesh round trip failed")
            # fidelity checks on the decoded mesh vs the source tile mesh (metres)
            Pd = (V2 + org_mm) / 1000.0
            dev = np.abs(q + org_mm - P * 1000).max() if len(P) else 0.0
            a0, n0 = tri_area_normal(P, T)
            a1, n1 = tri_area_normal(Pd, T3)
            keep = a0 > 1e-6                          # source triangles with area > 1 mm2
            fid[g]["max_dev_mm"] = max(fid[g]["max_dev_mm"], float(dev))
            fid[g]["area_src_m2"] += float(a0.sum())
            fid[g]["area_dec_m2"] += float(a1.sum())
            fid[g]["tris_src"] += len(T)
            fid[g]["tris_dec"] += len(T3)
            # normal agreement: decoded triangles matched to source by vertex positions (canon keeps order of the
            # non-degenerate triangles), so compare the kept source triangles in order
            qT = (q[T][:, 0] != q[T][:, 1]).any(1) & (q[T][:, 1] != q[T][:, 2]).any(1) & (q[T][:, 0] != q[T][:, 2]).any(1)
            n0k, keepk = n0[qT], keep[qT]
            if len(n0k) == len(n1):
                cosang = np.einsum("ij,ij->i", n0k[keepk], n1[keepk])
                fid[g]["tris_normal_over_1deg"] += int((cosang < np.cos(np.radians(1.0))).sum())
                fid[g]["tris_normal_checked"] += int(keepk.sum())
            deg += len(T) - len(T3)
            ntri += len(T)
            per[g].append((mid, b))
            per_uv[g].append((mid, bu))
        for g in per:
            chunks[(g, tx, ty)] = mesh_payload(per[g])
            chunks_uv[(g, tx, ty)] = mesh_payload(per_uv[g])
    rep["l2_mesh_encode_s"] = round(t_enc, 2)
    rep["l2_degenerate_dropped"] = {"tris": ntri, "dropped_after_mm_weld": deg}
    rep["l2_fidelity"] = {g: {k: (round(v, 4) if isinstance(v, float) else v) for k, v in d.items()} for g, d in fid.items()}
    by = {}
    for variant, ch in (("geom", chunks), ("geom_uv", chunks_uv)):
        for (g, tx, ty), raw in ch.items():
            add(by.setdefault(variant, {}).setdefault(g, {}), sizes(raw))
    rep["l2_groups"] = by
    # web baseline per group: L2 raw attribute bytes are not separable after zlib; give triangle counts instead
    rep["l2_dict"] = {g: train_eval({k: v for k, v in chunks.items() if k[0] == g}) for g in GROUPS}
    # chunk dump for node (brotli + JS decode timing)
    idx, off, blobs = [], 0, []
    for (g, tx, ty), raw in sorted(chunks.items()):
        idx.append({"group": g, "x": tx, "y": ty, "off": off, "len": len(raw)})
        blobs.append(raw)
        off += len(raw)
    (out_dir / "chunks_l2.bin").write_bytes(b"".join(blobs))
    (out_dir / "chunks_l2.json").write_text(json.dumps({"materials": sorted(mats, key=mats.get), "chunks": idx}))
    return chunks, chunks_uv, mats


def release_layers(rep: dict):
    from beamng.release import Release
    from beamng.check import Ground
    import shapely
    rel = Release(REL)
    by = defaultdict(list)
    for vm in rel.visual_meshes():
        by[vm["class"]].append(vm)
    out = {}
    # stored mesh per release class (mm, per-tile origin by triangle centroid)
    for cls, vms in sorted(by.items()):
        tiles = defaultdict(list)
        for vm in vms:
            P, T = vm["P"], vm["T"]
            if not len(T):
                continue
            cen = P[T].mean(axis=1)[:, :2]
            key = np.floor(cen / TILE).astype(np.int64)
            for k in np.unique(key, axis=0):
                m = (key == k).all(axis=1)
                tiles[(int(k[0]), int(k[1]))].append((P, T[m]))
        acc = {}
        for (tx, ty), parts in tiles.items():
            org = np.array([tx * TILE * 1000, ty * TILE * 1000, 0], np.int64)
            q = np.concatenate([np.round(P * 1000).astype(np.int64) - org for P, _ in parts])
            offs = np.cumsum([0] + [len(P) for P, _ in parts])[:-1]
            T = np.concatenate([T + o for (_, T), o in zip(parts, offs)])
            V, T2, _ = M.canon(q, T)
            add(acc, sizes(M.encode(V, T2)))
        acc["verts_src"] = sum(len(vm["P"]) for vm in vms)
        acc["tris_src"] = sum(len(vm["T"]) for vm in vms)
        out[cls] = acc
    rep["release_stored"] = out

    # terrain height grid vs the terrain TIN
    # sample the ground union (terrain + road + footway, top-most surface); judge at the terrain TIN vertices
    tris = np.concatenate([vm["P"][vm["T"]] for c in ("terrain", "road", "footway") for vm in by[c] if len(vm["T"])])
    Vt = np.concatenate([vm["P"] for vm in by["terrain"]])
    gnd = Ground(tris)
    lo = np.floor(Vt[:, :2].min(axis=0) / TILE) * TILE
    hi = np.ceil(Vt[:, :2].max(axis=0) / TILE) * TILE
    grids = {}
    for step in (0.5, 1.0, 2.0):
        xs = np.arange(lo[0], hi[0] + step / 2, step)
        ys = np.arange(lo[1], hi[1] + step / 2, step)
        X, Y = np.meshgrid(xs, ys)
        xy = np.stack([X.ravel(), Y.ravel()], axis=1)
        rows, z, _ = gnd.heights(xy)
        H = np.full(len(xy), -np.inf)
        np.maximum.at(H, rows, z)
        valid = np.isfinite(H).reshape(X.shape)
        Hmm = np.round(np.where(np.isfinite(H), H, 0) * 1000).astype(np.int64).reshape(X.shape)
        # deviation at TIN vertices (two-triangle cell split, all four corners valid)
        fx, fy = (Vt[:, 0] - lo[0]) / step, (Vt[:, 1] - lo[1]) / step
        i, j = np.floor(fy).astype(int), np.floor(fx).astype(int)
        ok = (i >= 0) & (j >= 0) & (i < len(ys) - 1) & (j < len(xs) - 1)
        i, j, fx, fy = i[ok], j[ok], fx[ok] - j[ok], fy[ok] - i[ok]
        v4 = valid[i, j] & valid[i, j + 1] & valid[i + 1, j] & valid[i + 1, j + 1]
        h00, h10, h01, h11 = (Hmm[i, j], Hmm[i, j + 1], Hmm[i + 1, j], Hmm[i + 1, j + 1])
        zi = np.where(fx >= fy, h00 + fx * (h10 - h00) + fy * (h11 - h10), h00 + fy * (h01 - h00) + fx * (h11 - h01))
        dz = np.abs(zi - Vt[ok, 2] * 1000)[v4]
        # per-tile chunks
        n = int(round(TILE / step))
        acc = {}
        rt_ok = True
        for ti in range(0, len(ys) - 1, n):
            for tj in range(0, len(xs) - 1, n):
                sub, msk = Hmm[ti:ti + n + 1, tj:tj + n + 1], valid[ti:ti + n + 1, tj:tj + n + 1]
                if not msk.any():
                    continue
                b = G.encode(sub, msk, int(step * 1000))
                h2, m2, _ = G.decode(b)
                rt_ok &= bool(np.array_equal(m2, msk) and np.array_equal(h2[msk], sub[msk]))
                add(acc, sizes(b))
        grids[str(step)] = {"sizes": acc, "roundtrip_exact": rt_ok, "nodes": int(valid.size),
                            "valid": int(valid.sum()), "tin_vertices_covered": round(float(v4.mean()), 4),
                            "dz_mm_p50": round(float(np.percentile(dz, 50)), 1),
                            "dz_mm_p99": round(float(np.percentile(dz, 99)), 1), "dz_mm_max": round(float(dz.max()), 1)}
    rep["terrain_grid"] = grids

    # buildings as parameters: footprint rings + base + top (mm)
    bt = defaultdict(list)
    devs, nonprism, nring, npts = [], 0, 0, 0
    feats_tile = {}
    for vm in by["building"]:
        P, T = vm["P"], vm["T"]
        _, nrm = tri_area_normal(P, T)
        up = nrm[:, 2] > 0.9
        polys = shapely.polygons(P[T[up]][:, :, :2])
        fp = shapely.union_all(polys[shapely.area(polys) > 0], grid_size=0.001)
        fp = shapely.simplify(fp, 0.0005)
        base = float(P[:, 2].min())
        top = float(np.median(P[T[up]][:, :, 2]))
        pts = shapely.points(P[:, :2])
        dxy = shapely.distance(fp.boundary, pts)
        inside = shapely.contains_xy(fp, P[:, 0], P[:, 1])
        d_wall = np.hypot(dxy, np.maximum(0.0, np.maximum(base - P[:, 2], P[:, 2] - top)))   # on a wall face
        d_top = np.where(inside, np.abs(P[:, 2] - top), np.hypot(dxy, np.abs(P[:, 2] - top)))  # on the roof face
        d = np.minimum(d_wall, d_top) * 1000
        devs.append(float(d.max()))
        nonprism += d.max() > 50
        rp = shapely.point_on_surface(fp)
        k = (int(np.floor(rp.x / TILE)), int(np.floor(rp.y / TILE)))
        feats_tile[vm["feature_id"]] = k
        geoms = list(fp.geoms) if fp.geom_type == "MultiPolygon" else [fp]
        rings = []
        for g in geoms:
            g = shapely.orient_polygons(g) if hasattr(shapely, "orient_polygons") else g
            for ring in [g.exterior] + list(g.interiors):
                c = np.round(np.asarray(ring.coords)[:-1] * 1000).astype(np.int64)
                rings.append(c)
        nring += len(rings)
        npts += sum(len(r) for r in rings)
        bt[k].append((rings, int(round(base * 1000)), int(round(top * 1000))))
    acc, bchunks = {}, {}
    for (tx, ty), blds in bt.items():
        org = np.array([tx * TILE * 1000, ty * TILE * 1000], np.int64)
        nr, rs, xs, ys, zb, hz = [], [], [], [], [], []
        prev = np.zeros(2, np.int64)
        for rings, b, t in blds:
            nr.append(len(rings))
            zb.append(b)
            hz.append(t - b)
            for r in rings:
                rs.append(len(r))
                r = r - org
                d = np.diff(np.concatenate([[prev], r]), axis=0)
                prev = r[0]
                xs.append(d[:, 0])
                ys.append(d[:, 1])
        zb = np.diff(np.concatenate([[0], zb]))
        b = C.pack_streams([(1, len(nr), C.uvarint_encode(nr)), (2, len(rs), C.uvarint_encode(rs)),
                            (3, sum(map(len, xs)), C.svarint_encode(np.concatenate(xs))),
                            (4, sum(map(len, ys)), C.svarint_encode(np.concatenate(ys))),
                            (5, len(zb), C.svarint_encode(zb)), (6, len(hz), C.uvarint_encode(np.maximum(hz, 0)))])
        bchunks[(tx, ty)] = b
        add(acc, sizes(b))
    rep["buildings_param"] = {"sizes": acc, "buildings": len(by["building"]), "rings": nring, "ring_points": npts,
                              "dev_mm_p50": round(float(np.percentile(devs, 50)), 2),
                              "dev_mm_p99": round(float(np.percentile(devs, 99)), 2),
                              "dev_mm_max": round(float(max(devs)), 2), "buildings_dev_over_50mm": int(nonprism)}

    # trees as an instance table
    rows = rel.instances["rows"]
    anchors = rel.frame.ecef_q_to_local(np.asarray([r["anchor_q"] for r in rows], np.int64))
    assets = sorted({r["asset_id"] for r in rows})
    aid = np.array([assets.index(r["asset_id"]) for r in rows])
    q = np.round(np.asarray(anchors) * 1000).astype(np.int64)
    order = np.lexsort((q[:, 0], np.floor(q[:, 1] / 128000), np.floor(q[:, 0] / 128000)))
    q, aid = q[order], aid[order]
    cols = {k: np.asarray([rows[i][k] for i in order], np.int64) for k in ("yaw_mdeg", "height_mm", "crown_diameter_mm")}
    sc = np.asarray([rows[i]["scale_ppm"] for i in order], np.int64)
    seed = np.asarray([rows[i]["seed"] for i in order], "<u4")
    dq = np.diff(np.concatenate([[[0, 0, 0]], q]), axis=0)
    b = C.pack_streams([(1, len(aid), C.uvarint_encode(aid)), (2, len(q), C.svarint_encode(dq[:, 0])),
                        (3, len(q), C.svarint_encode(dq[:, 1])), (4, len(q), C.svarint_encode(dq[:, 2])),
                        (5, len(q), C.uvarint_encode(cols["yaw_mdeg"] % 360000)),
                        (6, len(q), C.svarint_encode(sc[:, 0] - 1000000)),
                        (7, len(q), C.svarint_encode(sc[:, 1] - sc[:, 0])), (8, len(q), C.svarint_encode(sc[:, 2] - 1000000)),
                        (9, len(q), C.uvarint_encode(cols["height_mm"])), (10, len(q), C.uvarint_encode(cols["crown_diameter_mm"])),
                        (11, len(q), seed.tobytes())])
    rep["trees_instances"] = {"rows": len(rows), "assets": len(assets), "sizes": sizes(b),
                              "assets_glb_bytes": (REL / "assets.glb").stat().st_size,
                              "instances_arrow_bytes": (REL / "instances.arrow").stat().st_size}

    # stable ids: (class, source, key) per feature
    from compiler import product_formats as pf
    feats = pf.read_features(REL)
    keyrows = [[f["class"], *(f["external_keys"][0] if f["external_keys"] else ["", ""])] for f in feats]
    ids = b"".join(hashlib.sha256("|".join(k).encode()).digest()[:8] for k in keyrows)
    rep["ids"] = {"features": len(feats), "hash64_table": sizes(ids), "key_records": sizes(R.encode_records(keyrows)),
                  "distinct_hash64": len({ids[i:i + 8] for i in range(0, len(ids), 8)})}
    return feats_tile, bchunks


def facade_layer(rep: dict, feats_tile: dict):
    raw = LAYOUTS.read_bytes()
    doc = json.loads(raw)
    t0 = time.perf_counter()
    b = R.encode_records(doc)
    te = time.perf_counter() - t0
    t0 = time.perf_counter()
    d = R.decode_records(b)
    td = time.perf_counter() - t0
    exact = (json.dumps(d, separators=(",", ":")) + "\n").encode() == raw
    per = defaultdict(list)
    for L in doc["layouts"]:
        per[feats_tile.get(L["feature_id"], (0, 0))].append(L)
    chunks = {k: R.encode_records({"layouts": v}) for k, v in per.items()}
    acc = {}
    for c in chunks.values():
        add(acc, sizes(c))
    rep["facade_records"] = {"layouts": len(doc["layouts"]), "json": sizes(raw), "records_whole": sizes(b),
                             "records_per_tile": acc, "tiles": len(chunks), "dict": train_eval(chunks),
                             "roundtrip_json_bytes_equal": exact, "encode_s": round(te, 2), "decode_s": round(td, 2)}
    return chunks


def release_baseline(rep: dict):
    out = {}
    for f in sorted(REL.iterdir()):
        if f.is_file():
            raw = f.read_bytes()
            out[f.name] = {"raw": len(raw), "zstd19": len(C.compress(raw, C.ZSTD, 19))}
    rep["release_files"] = out


def build_v0(out_dir: Path, rep: dict, l2_chunks: dict, fac_chunks: dict, bld_chunks: dict):
    """The v0 instruction file: META + ATTR + per L2 tile: facade records + stored non-facade groups (zstd-19)."""
    meta = {"schema": "o3e.instr", "version": [K.MAJOR, K.MINOR], "area": "fellspoint", "tile_m": TILE,
            "units": "positions: integer mm from the tile's SW corner in the release frame (ENU)",
            "release": REL.name, "web_build": BUILD_ID,
            "facade_layouts_sha256": hashlib.sha256(LAYOUTS.read_bytes()).hexdigest()}
    chunks = [{"type": b"META", "payload": json.dumps(meta, sort_keys=True, separators=(",", ":")).encode(),
               "codec": C.ZSTD, "level": 0},
              {"type": b"ATTR", "payload": (SITE / "credits.json").read_bytes(), "codec": C.ZSTD, "level": 0}]
    for (g, tx, ty), raw in sorted(l2_chunks.items()):
        if g == "facade":
            continue
        chunks.append({"type": TYPE_OF[g], "payload": raw, "codec": C.ZSTD, "level": 2, "x": tx, "y": ty})
    for (tx, ty), raw in sorted(fac_chunks.items()):
        chunks.append({"type": b"FACD", "payload": raw, "codec": C.ZSTD, "level": 2, "x": tx, "y": ty})
    for (tx, ty), raw in sorted(bld_chunks.items()):
        chunks.append({"type": b"BLDG", "payload": raw, "codec": C.ZSTD, "level": 2, "x": tx, "y": ty})
    buf = K.write(chunks)
    buf2 = K.write(chunks)
    (out_dir / "fells_v0.o3i").write_bytes(buf)
    known = frozenset(c["type"] for c in chunks)
    t0 = time.perf_counter()
    f = K.read(buf, known)
    t_ent = time.perf_counter() - t0
    t0 = time.perf_counter()
    nverts = 0
    for e in f["chunks"]:
        if e["type"] in MESH_TYPES:
            p = e["payload"]
            n, i = C.read_uvarint(p, 0)
            head = []
            for _ in range(2 * n):
                v, i = C.read_uvarint(p, i)
                head.append(v)
            for k in range(n):
                ln = head[2 * k + 1]
                V, T, _ = M.decode(p[i:i + ln])
                nverts += len(V)
                i += ln
    t_mesh = time.perf_counter() - t0
    t0 = time.perf_counter()
    for e in f["chunks"]:
        if e["type"] == b"FACD":
            R.decode_records(e["payload"])
    t_rec = time.perf_counter() - t0
    by_type = defaultdict(lambda: [0, 0])
    for e in f["chunks"]:
        by_type[e["type"].decode()][0] += e["stored"]
        by_type[e["type"].decode()][1] += e["raw"]
    rep["v0"] = {"bytes": len(buf), "sha256": hashlib.sha256(buf).hexdigest(), "deterministic_in_process": buf == buf2,
                 "chunks": len(f["chunks"]), "raw_payload": sum(e["raw"] for e in f["chunks"]),
                 "by_type_stored_raw": dict(sorted(by_type.items())),
                 "py_read_verify_decompress_s": round(t_ent, 3), "py_mesh_decode_s": round(t_mesh, 3),
                 "py_records_decode_s": round(t_rec, 3), "decoded_vertices": nverts}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(DATA / "instr1"))
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rep = {"area_km2": AREA_KM2, "zstd_version": ".".join(map(str, C._zstd().zstd_version_info))}
    t0 = time.perf_counter()
    l2, l2uv, mats = l2_layer(out, rep)
    feats_tile, bld = release_layers(rep)
    fac = facade_layer(rep, feats_tile)
    release_baseline(rep)
    build_v0(out, rep, l2uv, fac, bld)          # stored groups WITH uv (look parity); geometry-only in l2_groups
    rep["wall_s"] = round(time.perf_counter() - t0, 1)
    (out / "measure.json").write_text(json.dumps(rep, indent=1, sort_keys=True, default=str) + "\n")
    print(json.dumps({"v0": rep["v0"]["bytes"], "sha256": rep["v0"]["sha256"][:16], "wall_s": rep["wall_s"]}))


if __name__ == "__main__":
    main()
