"""DEMO-4: Rotterdam textured LOD2 building meshes (3drotterdam.nl 3D Tiles) placed in a released build's frame.

PRIVATE LOCAL USE ONLY (decision AB). The licence of the textures is not cleared: nothing this module writes (meshes,
textures, images, index) may enter the repository or be published. Outputs go under <data>/out/demo4/ only.
The 3D Tiles download is UNTRUSTED data: it is only parsed (b3dm/glb/JSON/JPEG), never executed.

Design note (invariant-first; labels per AGENTS.md)
- I1 One frame rule: their vertices go b3dm glTF node matrices -> y-up to z-up (x, y, z) -> (x, -z, y) (3D Tiles 1.0)
  -> + RTC_CENTER -> ECEF metres -> quantize -> LocalFrame.ecef_q_to_local of the RELEASE frame (the same authority
  every product reader uses). No other transform is applied except I2.
- I2 One correction: a single constant ENU translation (dx, dy, dz) for the whole dataset, derived from the
  population of per-building measurements (medians), never per building. Its derivation is written into index.json.
  Why a constant is a valid model: their heights are NAP heights written as ellipsoidal heights (LOCAL-MEASURED:
  roofs at +0.5..+40 m "ellipsoidal" in central Rotterdam); the NLGEO2018 geoid there is 43.603..43.615 m across the
  1 km slice (LOCAL-MEASURED via compiler/real/geodesy.py), so the error is a translation along the local normal
  whose variation (12 mm) and horizontal leak (<= 4 mm at 500 m from the origin) are below what is measured (DEDUCED).
- I3 Identity: their batch id "BAG_<16 digits>" joins our building features on attribute src_bag_pnd. Several of our
  features with one BAG id form one GROUP and are compared with the union of their parts; one glb per group.
- I4 Measurement, not correction: per-group alignment numbers are reported after I2; a group that disagrees is
  flagged unusable (it keeps the flat/CC0 material), it is never moved.
- I5 Texture: per group one atlas cropped from their JPEGs (UV bounding box per source image, shelf-packed), resampled
  only DOWN (cap TEXEL_CAP texels/m, atlas side <= ATLAS_MAX); UVs remapped exactly by the same affine map.
- I6 Determinism: sorted iteration, fixed JPEG settings, no timestamps in products; output built in a temp dir and
  renamed into place (no partial output directory).

Usable rule (fixed before looking at the corrected residuals): textured area >= 90% of their surface area,
IoU of the plan footprints (0.10 m raster, after I2, no per-building shift) >= 0.75, |per-building best-fit
horizontal residual| <= 0.5 m, |median roof height difference| <= 1.0 m on >= 50% of our roof area (a group
always holds all our features with the BAG id, by construction; PARTIAL_GROUP is reserved, never raised now). Anything else: usable = false with reason codes.
Post-hoc TIGHTENING (added after the first comparison render, documented, never a loosening): ROOF_SHAPE = more than
10% of the overlapping roof cells differ by more than 2 m. Reason: a median roof difference let a group pass whose
podium matched while their 72 m tower stood on our 16 m LoD1 flat top (BAG 0599100100020123).
"""
from __future__ import annotations

import gzip
import hashlib
import io
import json
import math
import os
import shutil
import struct
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[3]
if str(REPO) not in sys.path:                      # standalone script use; never shadows an installed package
    sys.path.insert(0, str(REPO))

from compiler import product_formats as pf                    # noqa: E402  (sole decoder of release products)
from compiler.coordinates import LocalFrame, quantize_ecef    # noqa: E402

VERSION = "demo4-appearance-rdam@1"
Y_UP_TO_Z_UP = np.array([[1.0, 0.0, 0.0], [0.0, 0.0, -1.0], [0.0, 1.0, 0.0]])
ENU_TO_GL = np.array([[1.0, 0.0, 0.0], [0.0, 0.0, 1.0], [0.0, -1.0, 0.0]])   # (e, n, u) -> (e, u, -n)
RES_FOOT = 0.10           # m, footprint raster
SUPERSAMPLE = 4           # footprint drawn at RES_FOOT / 4, box-averaged
RES_ROOF = 0.50           # m, roof height raster
SEARCH_M = 3.0            # max |shift| searched by the per-building cross-correlation
TEXEL_CAP = 20.0          # texels per metre, output cap (source median ~19, DEMO-1)
ATLAS_MAX = 4096
PAD_PX = 2
JPEG_QUALITY = 88
USABLE = {"textured_frac": 0.90, "iou": 0.75, "shift_m": 0.5, "dz_roof_m": 1.0, "roof_overlap": 0.5,
          "roof_frac_absdz_gt_2m": 0.10}
CT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
NC = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


class TileFormatError(ValueError):
    pass


# ---------------------------------------------------------------------------------------------------------------
# 3D Tiles parsing (untrusted bytes)
# ---------------------------------------------------------------------------------------------------------------
def gunzip_maybe(b: bytes) -> bytes:
    return gzip.decompress(b) if b[:2] == b"\x1f\x8b" else b


def parse_b3dm(raw: bytes) -> dict:
    b = gunzip_maybe(raw)
    if len(b) < 28 or b[:4] != b"b3dm":
        raise TileFormatError("not a b3dm")
    _, ver, length, ftj, ftb, btj, btb = struct.unpack("<4sIIIIII", b[:28])
    if ver != 1 or length != len(b) or 28 + ftj + ftb + btj + btb > len(b):
        raise TileFormatError("b3dm header inconsistent")
    o = 28
    ft = json.loads(b[o:o + ftj]) if ftj else {}
    o += ftj + ftb
    bt = json.loads(b[o:o + btj]) if btj else {}
    o += btj + btb
    glb = b[o:]
    if glb[:4] != b"glTF" or len(glb) < 20:
        raise TileFormatError("b3dm body is not a glb")
    gver, glen = struct.unpack("<II", glb[4:12])
    if gver != 2 or glen > len(glb):
        raise TileFormatError("glb header inconsistent")
    jl, jt = struct.unpack("<II", glb[12:20])
    if jt != 0x4E4F534A:
        raise TileFormatError("glb first chunk is not JSON")
    gltf = json.loads(glb[20:20 + jl])
    bo = 20 + jl
    binary = b""
    if bo + 8 <= glen:
        bl, bt_ = struct.unpack("<II", glb[bo:bo + 8])
        if bt_ != 0x004E4942 or bo + 8 + bl > glen:
            raise TileFormatError("glb BIN chunk inconsistent")
        binary = glb[bo + 8:bo + 8 + bl]
    n = int(ft.get("BATCH_LENGTH", 0))
    ids = list(bt.get("id", []))
    if len(ids) != n:
        raise TileFormatError(f"batch table id count {len(ids)} != BATCH_LENGTH {n}")
    rtc = np.array(ft.get("RTC_CENTER", [0.0, 0.0, 0.0]), np.float64)
    if rtc.shape != (3,) or not np.isfinite(rtc).all():
        raise TileFormatError("bad RTC_CENTER")
    return {"rtc": rtc, "ids": ids, "batch_table": bt, "gltf": gltf, "bin": binary}


def _accessor(gltf: dict, binary: bytes, i: int) -> np.ndarray:
    a = gltf["accessors"][i]
    bv = gltf["bufferViews"][a["bufferView"]]
    n = NC[a["type"]]
    dt = np.dtype(CT[a["componentType"]]).newbyteorder("<")
    cnt = int(a["count"])
    st = bv.get("byteStride") or n * dt.itemsize
    off = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
    need = st * (cnt - 1) + n * dt.itemsize if cnt else 0
    if a.get("byteOffset", 0) + need > bv["byteLength"] or off + need > len(binary):
        raise TileFormatError("accessor outside its bufferView / buffer")
    if st == n * dt.itemsize:
        out = np.frombuffer(binary, dt, count=cnt * n, offset=off).reshape(cnt, n)
    else:
        raw = np.frombuffer(binary, np.uint8, count=need, offset=off)
        out = np.lib.stride_tricks.as_strided(raw, (cnt, n * dt.itemsize), (st, 1)).copy().view(dt).reshape(cnt, n)
    if a.get("normalized"):
        raise TileFormatError("normalized accessors not supported")
    return out


def _node_matrices(gltf: dict) -> dict:
    """{node index: world 4x4} for nodes reachable from the default scene (column-major glTF matrices)."""
    out = {}

    def local(nd):
        if "matrix" in nd:
            return np.array(nd["matrix"], np.float64).reshape(4, 4).T
        m = np.eye(4)
        if "translation" in nd or "rotation" in nd or "scale" in nd:
            x, y, z, w = nd.get("rotation", [0, 0, 0, 1])
            r = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                          [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                          [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
            m[:3, :3] = r * np.array(nd.get("scale", [1, 1, 1]))[None, :]
            m[:3, 3] = nd.get("translation", [0, 0, 0])
        return m

    def walk(i, parent, depth):
        if depth > 64 or i in out:
            raise TileFormatError("node graph too deep or not a tree")
        out[i] = parent @ local(gltf["nodes"][i])
        for c in gltf["nodes"][i].get("children", []):
            walk(c, out[i], depth + 1)
    scene = gltf["scenes"][gltf.get("scene", 0)]
    for r in scene["nodes"]:
        walk(r, np.eye(4), 0)
    return out


def tile_primitives(tile: dict) -> list:
    """Triangle primitives of a parsed b3dm in ECEF metres. Each: pos (n,3) f64 ECEF, nrm (n,3) f64 ECEF directions or
    None, uv (n,2) f64 or None, batch (n,) int64, tri (m,3) int64, image (glTF image index or None)."""
    g, b = tile["gltf"], tile["bin"]
    out = []
    for ni, m in sorted(_node_matrices(g).items()):
        nd = g["nodes"][ni]
        if "mesh" not in nd:
            continue
        lin = Y_UP_TO_Z_UP @ m[:3, :3]
        tr = Y_UP_TO_Z_UP @ m[:3, 3]
        for pr in g["meshes"][nd["mesh"]]["primitives"]:
            if pr.get("mode", 4) != 4:
                raise TileFormatError("only triangle lists are supported")
            at = pr["attributes"]
            p = _accessor(g, b, at["POSITION"]).astype(np.float64)
            pos = p @ lin.T + tr + tile["rtc"]
            nrm = None
            if "NORMAL" in at:
                nn = _accessor(g, b, at["NORMAL"]).astype(np.float64) @ np.linalg.inv(lin).T
                nrm = nn / np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-12)
            uv = _accessor(g, b, at["TEXCOORD_0"]).astype(np.float64) if "TEXCOORD_0" in at else None
            bid = _accessor(g, b, at["_BATCHID"]).reshape(-1).astype(np.int64) if "_BATCHID" in at else \
                np.zeros(len(p), np.int64)
            if "indices" in pr:
                tri = _accessor(g, b, pr["indices"]).reshape(-1).astype(np.int64)
            else:
                tri = np.arange(len(p), dtype=np.int64)
            if tri.size % 3 or (tri.size and (tri.min() < 0 or tri.max() >= len(p))):
                raise TileFormatError("bad index buffer")
            tri = tri.reshape(-1, 3)
            image = None
            mat = g.get("materials", [])[pr["material"]] if "material" in pr else {}
            bct = mat.get("pbrMetallicRoughness", {}).get("baseColorTexture")
            if bct is not None and uv is not None:
                if bct.get("texCoord", 0) != 0:
                    raise TileFormatError("texCoord != 0 not supported")
                image = g["textures"][bct["index"]]["source"]
            out.append({"pos": pos, "nrm": nrm, "uv": uv, "batch": bid, "tri": tri, "image": image})
    return out


def tile_image(tile: dict, image_index: int) -> bytes:
    im = tile["gltf"]["images"][image_index]
    bv = tile["gltf"]["bufferViews"][im["bufferView"]]
    o = bv.get("byteOffset", 0)
    data = tile["bin"][o:o + bv["byteLength"]]
    if im.get("mimeType") not in ("image/jpeg", "image/png"):
        raise TileFormatError(f"unsupported image type {im.get('mimeType')}")
    return data


def bag_of(batch_id: str):
    if isinstance(batch_id, str) and batch_id.startswith("BAG_") and batch_id[4:].isdigit() and len(batch_id) == 20:
        return batch_id[4:]
    return None


# ---------------------------------------------------------------------------------------------------------------
# frames and our buildings
# ---------------------------------------------------------------------------------------------------------------
def ecef_to_local(frame: LocalFrame, ecef: np.ndarray) -> np.ndarray:
    return frame.ecef_q_to_local(quantize_ecef(np.asarray(ecef, np.float64).reshape(-1, 3)))


def our_buildings(features: list, frame: LocalFrame) -> dict:
    """{bag_id: [{feature_id, xyz (n,3) local, tri (m,3)}]}; features without src_bag_pnd under key None."""
    out = {}
    for f in features:
        if f["class"] != "building" or not len(f["triangles"]):
            continue
        a = dict((k, v) for k, v in f["attributes"])
        bag = a.get("src_bag_pnd")
        bag = str(bag) if bag else None
        xyz = frame.ecef_q_to_local(np.asarray(f["positions_q"], np.int64).reshape(-1, 3))
        out.setdefault(bag, []).append({"feature_id": f["feature_id"], "xyz": xyz,
                                        "trimmed_mm2": int(a.get("trimmed_mm2") or 0),
                                        "tri": np.asarray(f["triangles"], np.int64).reshape(-1, 3)})
    return out


# ---------------------------------------------------------------------------------------------------------------
# measurement
# ---------------------------------------------------------------------------------------------------------------
def tri_geom(xyz, tri):
    a, b, c = xyz[tri[:, 0]], xyz[tri[:, 1]], xyz[tri[:, 2]]
    cr = np.cross(b - a, c - a)
    area = 0.5 * np.linalg.norm(cr, axis=1)
    nz = np.divide(cr[:, 2], 2 * area, out=np.zeros_like(area), where=area > 0)
    return a, b, c, area, nz


def footprint_raster(meshes, x0, y0, w, h, res=RES_FOOT, shift=(0.0, 0.0), ss=SUPERSAMPLE):
    """Coverage (0..1, (h, w) float32; row = (y - y0) / res) of the plan projection of non-vertical triangles,
    drawn at res / ss and box-averaged (anti-aliased, so the cross-correlation resolves shifts below res)."""
    from PIL import Image, ImageDraw
    img = Image.new("1", (w * ss, h * ss), 0)
    d = ImageDraw.Draw(img)
    r = res / ss
    for xyz, tri in meshes:
        a, b, c, area, nz = tri_geom(xyz, tri)
        keep = (np.abs(nz) > 0.1) & (area > 1e-4)
        for t in np.stack([a, b, c], 1)[keep]:
            d.polygon([((p[0] + shift[0] - x0) / r - 0.5, (p[1] + shift[1] - y0) / r - 0.5) for p in t], fill=1)
    m = np.array(img, dtype=np.float32)
    return m.reshape(h, ss, w, ss).mean(axis=(1, 3))


def xcorr_shift(a: np.ndarray, b: np.ndarray, res=RES_FOOT, search=SEARCH_M):
    """Shift s (metres, x then y) that moves raster b onto raster a (b(x - s) ~ a(x)); subpixel by parabola."""
    fa, fb = np.fft.rfft2(np.asarray(a, np.float64)), np.fft.rfft2(np.asarray(b, np.float64))
    c = np.fft.irfft2(fa * np.conj(fb), s=a.shape)
    h, w = a.shape
    r = int(search / res)
    iy = np.r_[0:r + 1, h - r:h] if h > 2 * r + 1 else np.arange(h)
    ix = np.r_[0:r + 1, w - r:w] if w > 2 * r + 1 else np.arange(w)
    sub = c[np.ix_(iy, ix)]
    k = np.unravel_index(int(np.argmax(sub)), sub.shape)
    py, px = int(iy[k[0]]), int(ix[k[1]])

    def para(fm, f0, fp):
        den = fm - 2 * f0 + fp
        return 0.0 if den >= 0 else 0.5 * (fm - fp) / den
    dy = para(c[(py - 1) % h, px], c[py, px], c[(py + 1) % h, px])
    dx = para(c[py, (px - 1) % w], c[py, px], c[py, (px + 1) % w])
    sy = (py if py <= h // 2 else py - h) + dy
    sx = (px if px <= w // 2 else px - w) + dx
    return sx * res, sy * res


def roof_raster(meshes, x0, y0, w, h, res=RES_ROOF, shift=(0.0, 0.0, 0.0)):
    """Max z of up-facing triangles sampled at pixel centres -> (h, w) float, NaN where none."""
    z = np.full((h, w), -np.inf)
    for xyz, tri in meshes:
        p = xyz + np.asarray(shift)[None, :]
        a, b, c, area, nz = tri_geom(p, tri)
        for i in np.nonzero((nz > 0.2) & (area > 1e-4))[0]:
            A, B, C = a[i], b[i], c[i]
            lo = np.floor((np.minimum(np.minimum(A, B), C)[:2] - (x0, y0)) / res - 0.5).astype(int)
            hi = np.ceil((np.maximum(np.maximum(A, B), C)[:2] - (x0, y0)) / res - 0.5).astype(int)
            lo = np.maximum(lo, 0)
            hi = np.minimum(hi, (w - 1, h - 1))
            if (hi < lo).any():
                continue
            xs = x0 + (np.arange(lo[0], hi[0] + 1) + 0.5) * res
            ys = y0 + (np.arange(lo[1], hi[1] + 1) + 0.5) * res
            X, Y = np.meshgrid(xs, ys)
            det = (B[1] - C[1]) * (A[0] - C[0]) + (C[0] - B[0]) * (A[1] - C[1])
            if abs(det) < 1e-12:
                continue
            l1 = ((B[1] - C[1]) * (X - C[0]) + (C[0] - B[0]) * (Y - C[1])) / det
            l2 = ((C[1] - A[1]) * (X - C[0]) + (A[0] - C[0]) * (Y - C[1])) / det
            l3 = 1 - l1 - l2
            ins = (l1 >= -1e-9) & (l2 >= -1e-9) & (l3 >= -1e-9)
            zz = l1 * A[2] + l2 * B[2] + l3 * C[2]
            blk = z[lo[1]:hi[1] + 1, lo[0]:hi[0] + 1]
            np.maximum(blk, np.where(ins, zz, -np.inf), out=blk)
    z[~np.isfinite(z)] = np.nan
    return z


def measure_group(theirs, ours, corr=(0.0, 0.0, 0.0)):
    """Alignment of their mesh pieces (after the constant correction corr) against our features of one BAG id."""
    tm = [(x + np.asarray(corr)[None, :], t) for x, t in theirs]
    om = [(x, t) for x, t in ours]
    allx = np.concatenate([x for x, _ in tm + om])
    x0, y0 = allx[:, 0].min() - SEARCH_M - 1, allx[:, 1].min() - SEARCH_M - 1
    w = int(math.ceil((allx[:, 0].max() + SEARCH_M + 1 - x0) / RES_FOOT))
    h = int(math.ceil((allx[:, 1].max() + SEARCH_M + 1 - y0) / RES_FOOT))
    A = footprint_raster(om, x0, y0, w, h)
    B = footprint_raster(tm, x0, y0, w, h)
    union = np.maximum(A, B).sum()
    iou0 = float(np.minimum(A, B).sum() / union) if union else 0.0
    sx, sy = xcorr_shift(A, B)
    B2 = footprint_raster(tm, x0, y0, w, h, shift=(sx, sy))
    iou1 = float(np.minimum(A, B2).sum() / max(np.maximum(A, B2).sum(), 1e-9))
    gy, gx = np.mgrid[0:h, 0:w]

    def centroid(M):
        s_ = M.sum()
        return ((gx * M).sum() / s_, (gy * M).sum() / s_) if s_ else (np.nan, np.nan)
    cA, cB = centroid(A), centroid(B)
    wr, hr = int(math.ceil(w * RES_FOOT / RES_ROOF)), int(math.ceil(h * RES_FOOT / RES_ROOF))
    zo = roof_raster(om, x0, y0, wr, hr)
    zt = roof_raster(tm, x0, y0, wr, hr)
    both = np.isfinite(zo) & np.isfinite(zt)
    nours = int(np.isfinite(zo).sum())
    dz = (zt - zo)[both]
    zmin_t = min(float(x[:, 2].min()) for x, _ in tm)
    zmin_o = min(float(x[:, 2].min()) for x, _ in om)
    return {
        "foot_area_ours_m2": round(float(A.sum()) * RES_FOOT ** 2, 2),
        "foot_area_theirs_m2": round(float(B.sum()) * RES_FOOT ** 2, 2),
        "iou": round(iou0, 4), "iou_after_best_shift": round(iou1, 4),
        "best_shift_m": [round(float(-sx), 3), round(float(-sy), 3)],      # theirs minus ours (offset of theirs)
        "best_shift_abs_m": round(float(math.hypot(sx, sy)), 3),
        "centroid_offset_m": [round(float((cB[0] - cA[0]) * RES_FOOT), 3), round(float((cB[1] - cA[1]) * RES_FOOT), 3)],
        "roof_overlap_frac": round(float(both.sum() / nours), 4) if nours else 0.0,
        "dz_roof_median_m": round(float(np.median(dz)), 3) if dz.size else None,
        "dz_roof_p10_m": round(float(np.percentile(dz, 10)), 3) if dz.size else None,
        "dz_roof_p90_m": round(float(np.percentile(dz, 90)), 3) if dz.size else None,
        "dz_roof_max_m": round(float(np.nanmax(zt) - np.nanmax(zo)), 3) if dz.size else None,
        "dz_base_m": round(zmin_t - zmin_o, 3),
        "roof_frac_absdz_gt_2m": round(float((np.abs(dz) > 2.0).mean()), 4) if dz.size else None,
    }


def summary(vals):
    v = np.asarray([x for x in vals if x is not None and np.isfinite(x)], np.float64)
    if not v.size:
        return {"n": 0}
    p = np.percentile(v, [5, 10, 25, 50, 75, 90, 95])
    return {"n": int(v.size), "p5": round(float(p[0]), 3), "p10": round(float(p[1]), 3), "p25": round(float(p[2]), 3),
            "p50": round(float(p[3]), 3), "p75": round(float(p[4]), 3), "p90": round(float(p[5]), 3),
            "p95": round(float(p[6]), 3), "mean": round(float(v.mean()), 3)}


def boot_ci(v, n=2000, seed=4):
    v = np.asarray(v, np.float64)
    rng = np.random.default_rng(seed)
    meds = np.median(v[rng.integers(0, len(v), (n, len(v)))], axis=1)
    return [round(float(np.percentile(meds, 2.5)), 3), round(float(np.percentile(meds, 97.5)), 3)]


def derive_correction(raw: dict, geoid_n_m: float | None):
    """The single constant ENU correction (I2) from raw (uncorrected) measurements of all groups.

    Horizontal: median of per-group best-fit shifts over groups whose footprint shape agrees (IoU after best shift
    >= 0.8; shape disagreement makes a best-fit shift meaningless). Applied only if its bootstrap 95% interval
    excludes 0 (else 0: no evidence of a horizontal datum offset).
    Vertical: median of per-group median roof differences (roofs: the best-defined surface in both LOD2 models).
    The NLGEO2018 geoid height N is reported next to it as the expected value (-N) of the DEDUCED cause."""
    good = [m for m in raw.values() if m["iou_after_best_shift"] >= 0.8 and m["dz_roof_median_m"] is not None]
    sx = np.array([m["best_shift_m"][0] for m in good])
    sy = np.array([m["best_shift_m"][1] for m in good])
    dz = np.array([m["dz_roof_median_m"] for m in good])
    if len(good) < 10:
        raise ValueError(f"only {len(good)} groups qualify for deriving the datum offset (need >= 10)")
    cix, ciy, ciz = boot_ci(sx), boot_ci(sy), boot_ci(dz)
    hx = float(np.median(sx)) if not (cix[0] <= 0 <= cix[1]) else 0.0
    hy = float(np.median(sy)) if not (ciy[0] <= 0 <= ciy[1]) else 0.0
    vz = float(np.median(dz))
    return {
        "correction_enu_m": [round(-hx, 3), round(-hy, 3), round(-vz, 3)],
        "method": "constant ENU translation = -(median offset of theirs vs ours) over groups with "
                  "iou_after_best_shift >= 0.8; horizontal component applied only if its bootstrap 95% CI of the "
                  "median excludes 0; vertical from per-group median roof height difference (0.5 m raster)",
        "n_groups_used": len(good),
        "median_offset_theirs_minus_ours_m": [round(float(np.median(sx)), 3), round(float(np.median(sy)), 3),
                                              round(vz, 3)],
        "ci95_median_m": {"x": cix, "y": ciy, "z": ciz},
        "spread_of_offsets_m": {"x": summary(sx), "y": summary(sy), "z": summary(dz)},
        "geoid_N_m_at_slice_centre": geoid_n_m,
        "vertical_vs_minus_geoid_m": round(vz + geoid_n_m, 3) if geoid_n_m is not None else None,
        "label": "LOCAL-MEASURED offsets; cause (NAP heights stored as ellipsoidal heights) DEDUCED",
    }


def usable_verdict(m: dict, textured_frac: float, partial: bool):
    r = []
    if textured_frac < USABLE["textured_frac"]:
        r.append("TEXTURE_COVERAGE")
    if m["iou"] < USABLE["iou"]:
        r.append("FOOTPRINT_IOU")
    if m["best_shift_abs_m"] > USABLE["shift_m"]:
        r.append("HORIZONTAL_RESIDUAL")
    if m["dz_roof_median_m"] is None or m["roof_overlap_frac"] < USABLE["roof_overlap"]:
        r.append("ROOF_NOT_COMPARABLE")
    else:
        if abs(m["dz_roof_median_m"]) > USABLE["dz_roof_m"]:
            r.append("ROOF_HEIGHT")
        if m["roof_frac_absdz_gt_2m"] > USABLE["roof_frac_absdz_gt_2m"]:
            r.append("ROOF_SHAPE")
    if partial:
        r.append("PARTIAL_GROUP")
    return not r, r


# ---------------------------------------------------------------------------------------------------------------
# texture atlas + glb writer
# ---------------------------------------------------------------------------------------------------------------
def shelf_pack(sizes, max_side=ATLAS_MAX):
    """sizes [(w, h)] -> (positions [(x, y)], W, H); rows ordered by height (deterministic, stable)."""
    if not sizes:
        return [], 0, 0
    total = sum(w * h for w, h in sizes)
    W = max(max(w for w, _ in sizes), int(math.ceil(math.sqrt(total) * 1.15)))
    W = min(((W + 3) // 4) * 4, max_side)
    order = sorted(range(len(sizes)), key=lambda i: (-sizes[i][1], -sizes[i][0], i))
    pos = [None] * len(sizes)
    x = y = rh = 0
    for i in order:
        w, h = sizes[i]
        if w > W:
            raise ValueError("crop wider than atlas")
        if x + w > W:
            x, y, rh = 0, y + rh, 0
        pos[i] = (x, y)
        x += w
        rh = max(rh, h)
    H = ((y + rh + 3) // 4) * 4
    return pos, W, H


def texel_density(xyz, uv_px, tri):
    """Area-weighted median of sqrt(texture pixel area / world area) per triangle (texels per metre)."""
    a, b, c, area, _ = tri_geom(xyz, tri)
    u = uv_px
    pa = 0.5 * np.abs((u[tri[:, 1], 0] - u[tri[:, 0], 0]) * (u[tri[:, 2], 1] - u[tri[:, 0], 1])
                      - (u[tri[:, 2], 0] - u[tri[:, 0], 0]) * (u[tri[:, 1], 1] - u[tri[:, 0], 1]))
    keep = area > 0.05
    if not keep.any():
        return None
    d = np.sqrt(pa[keep] / area[keep])
    wts = area[keep]
    o = np.argsort(d)
    cw = np.cumsum(wts[o])
    return float(d[o][np.searchsorted(cw, 0.5 * cw[-1])])


def _pad4(b: bytes, fill=b"\x00"):
    return b + fill * ((4 - len(b) % 4) % 4)


def write_glb(pieces_tex, pieces_flat, atlas_jpeg: bytes | None, translation, extras: dict) -> bytes:
    """pieces_*: list of (xyz local ENU (n,3), nrm ENU (n,3) or None, uv (n,2) or None, tri (m,3)). One mesh with up to
    two primitives (atlas-textured; flat grey). Positions are glTF y-up relative to `translation` (ENU, metres)."""
    bufs = []
    views, accs = [], []

    def add(arr, target=None, kind="VEC3", ctype=5126, minmax=False):
        data = np.ascontiguousarray(arr).tobytes()
        off = sum(len(x) for x in bufs)
        bufs.append(_pad4(data))
        v = {"buffer": 0, "byteOffset": off, "byteLength": len(data)}
        if target:
            v["target"] = target
        views.append(v)
        a = {"bufferView": len(views) - 1, "componentType": ctype, "count": int(arr.shape[0]), "type": kind}
        if minmax:
            a["min"] = [float(x) for x in arr.min(0)]
            a["max"] = [float(x) for x in arr.max(0)]
        accs.append(a)
        return len(accs) - 1

    def merge(pieces):
        xs, ns, us, ts, base = [], [], [], [], 0
        for xyz, nrm, uv, tri in pieces:
            xs.append(xyz)
            ns.append(nrm if nrm is not None else np.zeros_like(xyz))
            us.append(uv if uv is not None else np.zeros((len(xyz), 2)))
            ts.append(tri + base)
            base += len(xyz)
        return np.concatenate(xs), np.concatenate(ns), np.concatenate(us), np.concatenate(ts)

    prims, materials = [], []
    t = np.asarray(translation, np.float64)
    for pieces, textured in ((pieces_tex, True), (pieces_flat, False)):
        if not pieces:
            continue
        xyz, nrm, uv, tri = merge(pieces)
        P = ((xyz - t) @ ENU_TO_GL.T).astype(np.float32)
        N = (nrm @ ENU_TO_GL.T).astype(np.float32)
        at = {"POSITION": add(P, 34962, minmax=True)}
        if np.abs(N).sum(1).min() > 0.5:
            at["NORMAL"] = add(N, 34962)
        if textured:
            at["TEXCOORD_0"] = add(uv.astype(np.float32), 34962, "VEC2")
        it = add(tri.reshape(-1).astype(np.uint32), 34963, "SCALAR", 5125)
        if textured:
            materials.append({"name": "rdam_atlas", "pbrMetallicRoughness": {
                "baseColorTexture": {"index": 0}, "metallicFactor": 0.0, "roughnessFactor": 0.85}})
        else:
            materials.append({"name": "rdam_untextured", "pbrMetallicRoughness": {
                "baseColorFactor": [0.6, 0.6, 0.6, 1.0], "metallicFactor": 0.0, "roughnessFactor": 0.85}})
        prims.append({"attributes": at, "indices": it, "material": len(materials) - 1, "mode": 4})
    gl = {"asset": {"version": "2.0", "generator": VERSION, "extras": extras},
          "scene": 0, "scenes": [{"nodes": [0]}],
          "nodes": [{"mesh": 0, "translation": [float(x) for x in (t @ ENU_TO_GL.T)]}],
          "meshes": [{"primitives": prims}], "materials": materials, "accessors": accs, "bufferViews": views}
    if atlas_jpeg is not None and pieces_tex:
        off = sum(len(x) for x in bufs)
        bufs.append(_pad4(atlas_jpeg))
        views.append({"buffer": 0, "byteOffset": off, "byteLength": len(atlas_jpeg)})
        gl["images"] = [{"bufferView": len(views) - 1, "mimeType": "image/jpeg"}]
        gl["samplers"] = [{"magFilter": 9729, "minFilter": 9987, "wrapS": 33071, "wrapT": 33071}]
        gl["textures"] = [{"sampler": 0, "source": 0}]
    binary = b"".join(bufs)
    gl["buffers"] = [{"byteLength": len(binary)}]
    js = _pad4(json.dumps(gl, sort_keys=True, separators=(",", ":")).encode(), b" ")
    total = 12 + 8 + len(js) + 8 + len(binary)
    return b"".join([struct.pack("<4sII", b"glTF", 2, total), struct.pack("<II", len(js), 0x4E4F534A), js,
                     struct.pack("<II", len(binary), 0x004E4942), binary])


def read_glb(data: bytes) -> dict:
    """Minimal reader for glbs written by write_glb (tests, render): -> {gltf, bin}."""
    if data[:4] != b"glTF":
        raise TileFormatError("not glb")
    jl, = struct.unpack("<I", data[12:16])
    g = json.loads(data[20:20 + jl])
    o = 20 + jl
    bl, = struct.unpack("<I", data[o:o + 4])
    return {"gltf": g, "bin": data[o + 8:o + 8 + bl]}


# ---------------------------------------------------------------------------------------------------------------
# group extraction (pass 1 geometry, pass 2 textures)
# ---------------------------------------------------------------------------------------------------------------
def select_batch(prims, k):
    """Triangles of batch k: list of (prim index, xyz-free sub-mesh dict with pos/nrm/uv/tri reindexed)."""
    out = []
    for pi, p in enumerate(prims):
        tb = p["batch"][p["tri"][:, 0]]
        sel = p["tri"][tb == k]
        if not len(sel):
            continue
        used, inv = np.unique(sel.reshape(-1), return_inverse=True)
        out.append((pi, {"pos": p["pos"][used], "nrm": None if p["nrm"] is None else p["nrm"][used],
                         "uv": None if p["uv"] is None else p["uv"][used], "tri": inv.reshape(-1, 3),
                         "image": p["image"]}))
    return out


def leaf_tiles(raw_dir: Path, layer: str):
    man = json.loads((raw_dir / "MANIFEST.json").read_bytes())
    files = sorted(m["file"] for m in man if m["file"].startswith(layer + "/") and m["file"].endswith(".b3dm")
                   and m.get("leaf"))
    sha = {m["file"]: m["sha256"] for m in man}
    return files, sha


def release_dir(root: Path) -> Path:
    ref = json.loads((root / "CURRENT").read_bytes())
    cands = sorted(p for p in (root / "releases").iterdir() if p.is_dir())
    if len(cands) != 1:
        raise ValueError(f"expected exactly one release under {root}/releases, found {len(cands)} (ref {ref})")
    return cands[0]


def run(raw_dir: Path, rel_root: Path, out_dir: Path, layer="buildings_tex_actueel", limit=None, log=print,
        texel_cap=TEXEL_CAP):
    import time
    from PIL import Image
    t0 = time.time()
    rel = release_dir(rel_root)
    man = json.loads((rel / "manifest.json").read_bytes())
    frame = LocalFrame.from_record(man["frame"]["record"])
    features = pf.read_features(rel)
    ours = our_buildings(features, frame)
    try:
        from compiler.real.geodesy import Converter
        bb = man["config"]["bbox_rd_mm"]
        cx, cy = (bb[0] + bb[2]) / 2000.0, (bb[1] + bb[3]) / 2000.0
        geoid_n = round(float(Converter("nl-rdnap2018").ellipsoidal_height([cx], [cy], [0.0])[0]), 4)
    except Exception as e:                                         # reported, never silently assumed
        geoid_n = None
        log(f"geoid unavailable: {e}")
    files, sha = leaf_tiles(raw_dir, layer)
    if limit:
        files = files[:limit]
    # pass 1: geometry of every batch whose BAG id we have
    theirs, where, foreign = {}, {}, []
    for f in files:
        tile = parse_b3dm((raw_dir / f).read_bytes())
        prims = tile_primitives(tile)
        for k, bid in enumerate(tile["ids"]):
            bag = bag_of(bid)
            if bag is None or bag not in ours:
                foreign.append(bid)
                continue
            for pi, sm in select_batch(prims, k):
                xyz = ecef_to_local(frame, sm["pos"])
                theirs.setdefault(bag, []).append({"xyz": xyz, "tri": sm["tri"], "uv": sm["uv"], "image": sm["image"],
                                                   "file": f, "prim": pi})
                where.setdefault(bag, set()).add(f)
    log(f"pass1 {len(files)} tiles, {len(theirs)} matched groups, {time.time() - t0:.0f}s")
    raw = {bag: measure_group([(p["xyz"], p["tri"]) for p in theirs[bag]],
                              [(o["xyz"], o["tri"]) for o in ours[bag]]) for bag in sorted(theirs)}
    log(f"raw measured {time.time() - t0:.0f}s")
    corr = derive_correction(raw, geoid_n)
    C = np.array(corr["correction_enu_m"])
    fin = {bag: measure_group([(p["xyz"], p["tri"]) for p in theirs[bag]],
                              [(o["xyz"], o["tri"]) for o in ours[bag]], C) for bag in sorted(theirs)}
    log(f"corrected measured {time.time() - t0:.0f}s; correction {C.tolist()}")
    # pass 2: textures, per tile; a group is written when its last tile has been read
    tmp = out_dir.parent / (out_dir.name + ".tmp")
    if tmp.exists():
        shutil.rmtree(tmp)
    (tmp / "buildings").mkdir(parents=True)
    pending = {bag: set(v) for bag, v in where.items()}
    crops = {bag: [] for bag in theirs}               # (piece index, PIL crop, x0, y0, iw, ih, vertex mask)
    entries = {}
    for f in files:
        need = [bag for bag in sorted(pending) if f in pending[bag]]
        if not need:
            continue
        tile = parse_b3dm((raw_dir / f).read_bytes())
        images = {}
        for bag in need:
            for i, p in enumerate(theirs[bag]):
                if p["file"] != f or p["image"] is None:
                    continue
                if p["image"] not in images:
                    im = Image.open(io.BytesIO(tile_image(tile, p["image"])))
                    if im.width > 8192 or im.height > 8192:
                        raise TileFormatError("texture too large")
                    images[p["image"]] = im.convert("RGB")
                im = images[p["image"]]
                for (x0, y0, x1, y1), vm in uv_rects(p["uv"] * (im.width, im.height), p["tri"], im.width, im.height):
                    crops[bag].append((i, im.crop((x0, y0, x1, y1)), x0, y0, im.width, im.height, vm))
            pending[bag].discard(f)
        for bag in need:
            if not pending[bag]:
                entries[bag] = finish_group(bag, theirs.pop(bag), crops.pop(bag), ours[bag], fin[bag], raw[bag], C,
                                            tmp / "buildings", texel_cap)
                del pending[bag]
    log(f"pass2 written {len(entries)} groups {time.time() - t0:.0f}s")
    index = build_index(entries, ours, corr, raw_dir, rel, files, sha, foreign, geoid_n, texel_cap)
    (tmp / "index.json").write_text(json.dumps(index, indent=1, sort_keys=True) + "\n")
    (tmp / "README.txt").write_text(README)
    if out_dir.exists():
        old = out_dir.parent / (out_dir.name + ".old")
        if old.exists():
            shutil.rmtree(old)
        out_dir.rename(old)
        tmp.rename(out_dir)
        shutil.rmtree(old)
    else:
        tmp.rename(out_dir)
    log(f"done {time.time() - t0:.0f}s")
    return index


README = """DEMO-4 output: Rotterdam textured LOD2 building meshes in the release frame (PRIVATE, decision AB).
Source: 3drotterdam.nl 3D Tiles (licence NOT cleared). Never commit, publish, package for others or screenshot
publicly. index.json: per BAG id the glb file, our feature ids, bounds (release local ENU metres), alignment numbers,
usable flag and reasons. glb: glTF 2.0, y-up (x = east, y = up, z = -north), node translation = local ENU position.
"""


def uv_rects(px: np.ndarray, tri: np.ndarray, iw: int, ih: int, pad=PAD_PX):
    """Texture rectangles for one sub-mesh: vertex-connected UV islands, each a padded pixel bounding box; boxes that
    overlap are merged until disjoint. -> [((x0, y0, x1, y1), vertex mask)], every vertex in exactly one box."""
    n = len(px)
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for a, b, c in tri.tolist():
        for u in (b, c):
            ra, ru = find(a), find(u)
            if ra != ru:
                parent[max(ra, ru)] = min(ra, ru)
    roots = np.array([find(v) for v in range(n)])
    boxes = []
    for r in sorted(set(roots.tolist())):
        m = roots == r
        q = px[m]
        boxes.append([max(int(math.floor(q[:, 0].min())) - pad, 0), max(int(math.floor(q[:, 1].min())) - pad, 0),
                      min(int(math.ceil(q[:, 0].max())) + pad, iw), min(int(math.ceil(q[:, 1].max())) + pad, ih), m])
    merged = True
    while merged:
        merged = False
        for i in range(len(boxes)):
            for j in range(i + 1, len(boxes)):
                A, B = boxes[i], boxes[j]
                if A[0] < B[2] and B[0] < A[2] and A[1] < B[3] and B[1] < A[3]:
                    boxes[i] = [min(A[0], B[0]), min(A[1], B[1]), max(A[2], B[2]), max(A[3], B[3]), A[4] | B[4]]
                    del boxes[j]
                    merged = True
                    break
            if merged:
                break
    return [((b[0], b[1], max(b[2], b[0] + 1), max(b[3], b[1] + 1)), b[4]) for b in boxes]


def finish_group(bag, pieces, crops, our_feats, m, m_raw, C, out_dir: Path, texel_cap=TEXEL_CAP):
    from PIL import Image
    tex_area = flat_area = 0.0
    src_d = []
    for p in pieces:
        _, _, _, area, _ = tri_geom(p["xyz"], p["tri"])
        if p["image"] is not None:
            tex_area += float(area.sum())
        else:
            flat_area += float(area.sum())
    tf = tex_area / max(tex_area + flat_area, 1e-9)
    textured = sorted({c[0] for c in crops})
    for i in textured:
        iw, ih = next((c[4], c[5]) for c in crops if c[0] == i)
        d = texel_density(pieces[i]["xyz"], pieces[i]["uv"] * (iw, ih), pieces[i]["tri"])
        if d:
            src_d.append((d, float(tri_geom(pieces[i]["xyz"], pieces[i]["tri"])[3].sum())))
    src_med = None
    if src_d:
        ds = sorted(src_d)
        cw = np.cumsum([w for _, w in ds])
        src_med = ds[int(np.searchsorted(cw, 0.5 * cw[-1]))][0]
    scale = min(1.0, texel_cap / src_med) if src_med else 1.0
    sizes, pos, W, H = [], [], 0, 0
    while crops:
        sizes = [(max(1, int(round(c[1].width * scale))), max(1, int(round(c[1].height * scale)))) for c in crops]
        try:
            pos, W, H = shelf_pack(sizes)
        except ValueError:
            pos, W, H = None, 0, ATLAS_MAX + 1
        if H <= ATLAS_MAX:
            break
        scale *= 0.85
    atlas = Image.new("RGB", (max(W, 4), max(H, 4)), (128, 128, 128)) if crops else None
    tex_pieces, flat_pieces, out_d = [], [], []
    ax = {i: np.full((len(pieces[i]["uv"]), 2), np.nan) for i in textured}
    for j, (i, im, x0, y0, iw, ih, vm) in enumerate(crops):
        w, h = sizes[j]
        sx, sy = w / im.width, h / im.height
        atlas.paste(im.resize((w, h), Image.LANCZOS) if (w, h) != im.size else im, pos[j])
        px = pieces[i]["uv"][vm] * (iw, ih)
        ax[i][vm, 0] = (px[:, 0] - x0) * sx + pos[j][0]
        ax[i][vm, 1] = (px[:, 1] - y0) * sy + pos[j][1]
    for i in textured:
        p = pieces[i]
        if np.isnan(ax[i]).any():
            raise AssertionError(f"BAG {bag}: vertex without an atlas rectangle")
        xyz = p["xyz"] + C[None, :]
        tex_pieces.append((xyz, None, ax[i] / (atlas.width, atlas.height), p["tri"]))
        d = texel_density(xyz, ax[i], p["tri"])
        if d:
            out_d.append((d, float(tri_geom(xyz, p["tri"])[3].sum())))
    for i, p in enumerate(pieces):
        if i not in ax:
            flat_pieces.append((p["xyz"] + C[None, :], None, None, p["tri"]))
    jpeg = None
    if atlas is not None:
        bio = io.BytesIO()
        atlas.save(bio, "JPEG", quality=JPEG_QUALITY, optimize=True)
        jpeg = bio.getvalue()
    allx = np.concatenate([p["xyz"] for p in pieces]) + C[None, :]
    lo, hi = allx.min(0), allx.max(0)
    trans = np.round((lo + hi) / 2.0)
    trans[2] = math.floor(lo[2])
    usable, reasons = usable_verdict(m, tf, partial=False)
    fids = sorted(o["feature_id"] for o in our_feats)
    trimmed = int(sum(o.get("trimmed_mm2", 0) for o in our_feats))
    extras = {"bag_id": bag, "feature_ids": fids, "private_licence_not_cleared": True, "usable": usable}
    data = write_glb(tex_pieces, flat_pieces, jpeg, trans, extras)
    name = f"BAG_{bag}.glb"
    (out_dir / name).write_bytes(data)
    out_med = None
    if out_d:
        ds = sorted(out_d)
        cw = np.cumsum([w for _, w in ds])
        out_med = ds[int(np.searchsorted(cw, 0.5 * cw[-1]))][0]
    return {"bag_id": bag, "feature_ids": fids, "file": f"buildings/{name}", "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
            "bounds_local_enu_m": {"min": [round(float(x), 3) for x in lo], "max": [round(float(x), 3) for x in hi]},
            "translation_enu_m": [float(x) for x in trans],
            "triangles": int(sum(len(p["tri"]) for p in pieces)), "textured_area_frac": round(tf, 4),
            "texture": {"atlas_px": [atlas.width, atlas.height] if atlas else None, "jpeg_bytes": len(jpeg or b""),
                        "source_texels_per_m_p50": round(src_med, 2) if src_med else None,
                        "output_texels_per_m_p50": round(out_med, 2) if out_med else None,
                        "downscale": round(scale, 4)},
            "alignment": m, "alignment_uncorrected": m_raw, "ours_trimmed_mm2": trimmed, "usable": usable, "reasons": reasons}


def build_index(entries, ours, corr, raw_dir, rel, files, sha, foreign, geoid_n, texel_cap=TEXEL_CAP):
    groups = [entries[k] for k in sorted(entries)]
    unmatched = []
    for bag, feats in sorted(ours.items(), key=lambda kv: (kv[0] is None, kv[0] or "")):
        if bag not in entries:
            for o in feats:
                unmatched.append({"feature_id": o["feature_id"], "bag_id": bag, "reason": "NO_BAG_ID" if bag is None
                                  else "NOT_IN_TEXTURED_TILES"})
        elif not entries[bag]["usable"]:
            for o in feats:
                unmatched.append({"feature_id": o["feature_id"], "bag_id": bag,
                                  "reason": "UNUSABLE:" + ",".join(entries[bag]["reasons"])})
    unmatched.sort(key=lambda r: r["feature_id"])
    feat_map = sorted([{"feature_id": fid, "bag_id": g["bag_id"], "file": g["file"], "usable": g["usable"]}
                       for g in groups for fid in g["feature_ids"]], key=lambda r: r["feature_id"])
    al = [g["alignment"] for g in groups]
    ok = [g for g in groups if g["usable"]]

    def dists(rows):
        return {"horizontal_best_shift_abs_m": summary([a["best_shift_abs_m"] for a in rows]),
                "best_shift_x_m": summary([a["best_shift_m"][0] for a in rows]),
                "best_shift_y_m": summary([a["best_shift_m"][1] for a in rows]),
                "centroid_offset_abs_m": summary([math.hypot(*a["centroid_offset_m"]) for a in rows]),
                "iou": summary([a["iou"] for a in rows]),
                "iou_after_best_shift": summary([a["iou_after_best_shift"] for a in rows]),
                "dz_roof_median_m": summary([a["dz_roof_median_m"] for a in rows]),
                "dz_roof_abs_median_m": summary([abs(a["dz_roof_median_m"]) for a in rows
                                                 if a["dz_roof_median_m"] is not None]),
                "dz_roof_max_m": summary([a["dz_roof_max_m"] for a in rows]),
                "dz_base_m": summary([a["dz_base_m"] for a in rows]),
                "roof_overlap_frac": summary([a["roof_overlap_frac"] for a in rows]),
                "roof_frac_absdz_gt_2m": summary([a["roof_frac_absdz_gt_2m"] for a in rows])}
    reasons = {}
    for g in groups:
        for r in g["reasons"]:
            reasons[r] = reasons.get(r, 0) + 1
    n_feat = sum(len(v) for v in ours.values())
    return {
        "schema": "o3e.demo4.index", "schema_version": 1, "tool": VERSION,
        "PRIVATE": "decision AB: local private demo only; licence of the textures NOT cleared; never commit/publish",
        "release": str(rel), "frame_digest": json.loads((rel / "manifest.json").read_bytes())["frame"]["digest"],
        "source": {"dir": str(raw_dir), "layer_tiles": [{"file": f, "sha256": sha.get(f)} for f in files]},
        "frame_conversion": "b3dm node matrices -> y-up to z-up -> + RTC_CENTER (ECEF m) -> quantize -> "
                            "release LocalFrame.ecef_q_to_local; then the constant correction below",
        "correction": corr, "usable_rule": USABLE,
        "counts": {"our_building_features": n_feat, "our_bag_groups": len([k for k in ours if k]),
                   "our_features_without_bag": len(ours.get(None, [])), "matched_groups": len(groups),
                   "matched_features": len(feat_map), "usable_groups": len(ok),
                   "usable_features": sum(len(g["feature_ids"]) for g in ok),
                   "features_without_textured_match": len(unmatched),
                   "their_batches_not_ours": len(foreign), "unusable_reasons": reasons},
        "bytes": {"glb_total": sum(g["bytes"] for g in groups), "glb_usable": sum(g["bytes"] for g in ok),
                  "jpeg_total": sum(g["texture"]["jpeg_bytes"] for g in groups),
                  "atlas_megapixels_total": round(sum(g["texture"]["atlas_px"][0] * g["texture"]["atlas_px"][1]
                                                      for g in groups if g["texture"]["atlas_px"]) / 1e6, 2),
                  "atlas_megapixels_usable": round(sum(g["texture"]["atlas_px"][0] * g["texture"]["atlas_px"][1]
                                                       for g in ok if g["texture"]["atlas_px"]) / 1e6, 2)},
        "texel_cap_per_m": texel_cap, "texels_per_m_output_p50_over_groups": summary([g["texture"]["output_texels_per_m_p50"] for g in groups]),
        "distributions_corrected_all": dists(al), "distributions_corrected_usable": dists([g["alignment"] for g in ok]),
        "distributions_uncorrected_all": dists([g["alignment_uncorrected"] for g in groups]),
        "features": feat_map, "groups": groups, "no_textured_match": unmatched,
    }


# ---------------------------------------------------------------------------------------------------------------
# comparison renders (software z-buffer, numpy + PIL only; private local images, never published)
# ---------------------------------------------------------------------------------------------------------------
SUN = np.array([0.45, -0.35, 0.82]) / np.linalg.norm([0.45, -0.35, 0.82])


def _clip_near(v, uv, near):
    """Clip one triangle (3 view-space vertices, z forward) against z >= near -> list of (3,3), (3,2) triangles."""
    poly = list(zip(v, uv))
    out = []
    for i in range(len(poly)):
        (a, ua), (b, ub) = poly[i], poly[(i + 1) % len(poly)]
        ina, inb = a[2] >= near, b[2] >= near
        if ina:
            out.append((a, ua))
        if ina != inb:
            t = (near - a[2]) / (b[2] - a[2])
            out.append((a + t * (b - a), ua + t * (ub - ua)))
    return [(np.array([out[0][0], out[k][0], out[k + 1][0]]), np.array([out[0][1], out[k][1], out[k + 1][1]]))
            for k in range(1, len(out) - 1)]


class Renderer:
    def __init__(self, w, h, cam, target, fov_deg=60.0, near=0.3, sky=(178, 198, 220)):
        self.w, self.h, self.near = w, h, near
        f = np.asarray(target, float) - np.asarray(cam, float)
        f /= np.linalg.norm(f)
        r = np.cross(f, [0, 0, 1.0])
        r /= np.linalg.norm(r)
        u = np.cross(r, f)
        self.R = np.stack([r, u, f])                     # view x right, y up, z forward
        self.c = np.asarray(cam, float)
        self.fpx = 0.5 * w / math.tan(math.radians(fov_deg) / 2)
        self.z = np.full((h, w), np.inf)
        self.img = np.empty((h, w, 3), np.float32)
        self.img[:] = sky

    def draw(self, xyz, tri, color=None, uv=None, tex=None):
        """xyz (n,3) world ENU; tri (m,3); flat colour (3,) 0..255 or uv (n,2) + tex (H,W,3) uint8."""
        V = (xyz - self.c) @ self.R.T
        P = xyz[tri]
        nrm = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
        ln = np.linalg.norm(nrm, axis=1)
        ok = ln > 1e-12
        shade = np.where(ok, 0.55 + 0.45 * np.abs(nrm @ SUN) / np.where(ok, ln, 1), 1.0)
        zs = V[tri][:, :, 2]
        keep = (zs.max(1) > self.near) & ok
        for i in np.nonzero(keep)[0]:
            tv = V[tri[i]]
            tu = uv[tri[i]] if uv is not None else np.zeros((3, 2))
            parts = [(tv, tu)] if tv[:, 2].min() >= self.near else _clip_near(tv, tu, self.near)
            for pv, pu in parts:
                self._raster(pv, pu, color, tex, float(shade[i]))

    def _raster(self, v, uv, color, tex, shade):
        iz = 1.0 / v[:, 2]
        sx = self.w / 2 + self.fpx * v[:, 0] * iz
        sy = self.h / 2 - self.fpx * v[:, 1] * iz
        x0, x1 = max(int(math.floor(sx.min())), 0), min(int(math.ceil(sx.max())), self.w - 1)
        y0, y1 = max(int(math.floor(sy.min())), 0), min(int(math.ceil(sy.max())), self.h - 1)
        if x1 < x0 or y1 < y0:
            return
        X, Y = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        d = (sy[1] - sy[2]) * (sx[0] - sx[2]) + (sx[2] - sx[1]) * (sy[0] - sy[2])
        if abs(d) < 1e-9:
            return
        l0 = ((sy[1] - sy[2]) * (X - sx[2]) + (sx[2] - sx[1]) * (Y - sy[2])) / d
        l1 = ((sy[2] - sy[0]) * (X - sx[2]) + (sx[0] - sx[2]) * (Y - sy[2])) / d
        l2 = 1 - l0 - l1
        m = (l0 >= 0) & (l1 >= 0) & (l2 >= 0)
        if not m.any():
            return
        w_ = l0 * iz[0] + l1 * iz[1] + l2 * iz[2]
        depth = 1.0 / w_
        zb = self.z[y0:y1 + 1, x0:x1 + 1]
        m &= depth < zb
        if not m.any():
            return
        zb[m] = depth[m]
        ib = self.img[y0:y1 + 1, x0:x1 + 1]
        if tex is not None:
            u = (l0 * uv[0, 0] * iz[0] + l1 * uv[1, 0] * iz[1] + l2 * uv[2, 0] * iz[2]) * depth
            vv = (l0 * uv[0, 1] * iz[0] + l1 * uv[1, 1] * iz[1] + l2 * uv[2, 1] * iz[2]) * depth
            th, tw = tex.shape[:2]
            px = np.clip((u[m] * tw).astype(np.int64), 0, tw - 1)
            py = np.clip((vv[m] * th).astype(np.int64), 0, th - 1)
            ib[m] = tex[py, px] * (0.8 + 0.2 * shade)
        else:
            ib[m] = np.asarray(color, np.float32) * shade

    def image(self):
        from PIL import Image
        return Image.fromarray(np.clip(self.img, 0, 255).astype(np.uint8))


def load_out_glb(path: Path):
    """glb written by write_glb -> list of (xyz ENU world, tri, uv or None, tex array or None)."""
    from PIL import Image
    d = read_glb(path.read_bytes())
    g, b = d["gltf"], d["bin"]
    t = np.array(g["nodes"][0]["translation"], np.float64) @ ENU_TO_GL       # gl -> ENU (inverse = transpose)
    tex = None
    if g.get("images"):
        bv = g["bufferViews"][g["images"][0]["bufferView"]]
        tex = np.asarray(Image.open(io.BytesIO(b[bv["byteOffset"]:bv["byteOffset"] + bv["byteLength"]])).convert("RGB"))
    out = []
    for pr in g["meshes"][0]["primitives"]:
        P = _accessor(g, b, pr["attributes"]["POSITION"]).astype(np.float64) @ ENU_TO_GL + t
        tri = _accessor(g, b, pr["indices"]).reshape(-1, 3).astype(np.int64)
        uv = _accessor(g, b, pr["attributes"]["TEXCOORD_0"]).astype(np.float64) \
            if "TEXCOORD_0" in pr["attributes"] else None
        out.append((P, tri, uv, tex if uv is not None else None))
    return out


GROUND_COLOURS = {"terrain": (120, 135, 95), "road": (95, 95, 100), "footway": (165, 160, 150),
                  "road_verge": (110, 140, 90), "water": (70, 100, 130), "deck_surface": (110, 110, 110),
                  "bank_wall": (130, 125, 120), "structure": (150, 150, 155), "bridge_structure": (140, 140, 140)}
BUILDING_FLAT = (200, 190, 175)


def render_compare(out_dir: Path, rel_root: Path, views=None, size=(960, 540), radius=260.0, log=print):
    """Same camera, two images: A = our release (flat buildings), B = same scene with usable textured groups replacing
    our building features. Cameras are chosen from the index (street-level points on road triangles with the most
    usable building area nearby) unless given."""
    from PIL import Image
    idx = json.loads((out_dir / "index.json").read_bytes())
    rel = release_dir(rel_root)
    frame = LocalFrame.from_record(json.loads((rel / "manifest.json").read_bytes())["frame"]["record"])
    feats = pf.read_features(rel)
    usable = {g["bag_id"]: g for g in idx["groups"] if g["usable"]}
    replaced = {fid for g in usable.values() for fid in g["feature_ids"]}
    scene = []
    roads = []
    for f in feats:
        if not len(f["triangles"]):
            continue
        cls = f["class"]
        if cls == "building":
            col = BUILDING_FLAT
        elif cls in GROUND_COLOURS:
            col = GROUND_COLOURS[cls]
        else:
            continue
        xyz = frame.ecef_q_to_local(np.asarray(f["positions_q"], np.int64).reshape(-1, 3))
        tri = np.asarray(f["triangles"], np.int64).reshape(-1, 3)
        scene.append((f["feature_id"], cls, xyz, tri, col))
        if cls == "road":
            roads.append(xyz[tri].mean(1))
    if views is None:
        cents = np.array([[(g["bounds_local_enu_m"]["min"][k] + g["bounds_local_enu_m"]["max"][k]) / 2 for k in (0, 1)]
                          for g in usable.values()])
        area = np.array([g["alignment"]["foot_area_ours_m2"] for g in usable.values()])
        rc = np.concatenate(roads)
        rc = rc[np.abs(rc[:, :2]).max(1) < 420]
        score = np.array([area[np.hypot(*(cents - p[:2]).T) < 70].sum() for p in rc[::25]])
        order = np.argsort(-score, kind="stable")
        picks = []
        for k in order:
            p = rc[::25][k]
            if all(np.hypot(*(p[:2] - q[:2])) > 250 for q in picks):
                picks.append(p)
            if len(picks) == 2:
                break
        views = []
        for p in picks:                     # look along the road (principal direction of nearby road points)
            q = rc[np.hypot(*(rc[:, :2] - p[:2]).T) < 40][:, :2] - p[:2]
            ev = np.linalg.eigh(q.T @ q)[1][:, -1] if len(q) > 3 else np.array([1.0, 0.0])
            views.append({"cam": [float(p[0]), float(p[1]), float(p[2]) + 1.7],
                          "target": [float(p[0] + 60 * ev[0]), float(p[1] + 60 * ev[1]), float(p[2]) + 6.0],
                          "fov": 75.0})
        c = picks[0]
        views.append({"cam": [float(c[0]) - 140.0, float(c[1]) - 140.0, float(c[2]) + 90.0],
                      "target": [float(c[0]), float(c[1]), float(c[2])], "fov": 55.0})
    rdir = out_dir / "renders"
    rdir.mkdir(exist_ok=True)
    meta = []
    for vi, v in enumerate(views):
        cam = np.array(v["cam"])
        imgs = []
        for variant in ("ours", "textured"):
            r = Renderer(size[0], size[1], cam, v["target"], v.get("fov", 60.0))
            for fid, cls, xyz, tri, col in scene:
                if np.hypot(*((xyz[:, :2].min(0) + xyz[:, :2].max(0)) / 2 - cam[:2])) > radius:
                    continue
                if variant == "textured" and fid in replaced:
                    continue
                r.draw(xyz, tri, color=col)
            if variant == "textured":
                for bag, g in sorted(usable.items()):
                    b = g["bounds_local_enu_m"]
                    if np.hypot((b["min"][0] + b["max"][0]) / 2 - cam[0], (b["min"][1] + b["max"][1]) / 2 - cam[1]) \
                            > radius:
                        continue
                    for P, tri, uv, tex in load_out_glb(out_dir / g["file"]):
                        r.draw(P, tri, color=(150, 150, 150) if tex is None else None, uv=uv, tex=tex)
            im = r.image()
            im.save(rdir / f"view{vi}_{variant}.png")
            imgs.append(im)
        sbs = Image.new("RGB", (size[0] * 2 + 8, size[1]), (255, 255, 255))
        sbs.paste(imgs[0], (0, 0))
        sbs.paste(imgs[1], (size[0] + 8, 0))
        sbs.save(rdir / f"view{vi}_side_by_side.png")
        meta.append({"view": vi, **v, "files": [f"renders/view{vi}_ours.png", f"renders/view{vi}_textured.png",
                                                 f"renders/view{vi}_side_by_side.png"]})
        log(f"rendered view {vi}")
    (rdir / "views.json").write_text(json.dumps({"PRIVATE": "decision AB: never publish these images",
                                                 "left": "release as is (flat building colour)",
                                                 "right": "usable textured groups replace our building features",
                                                 "views": meta}, indent=1) + "\n")
    return meta


def check_out_dir(out: Path) -> Path:
    """Decision AB guard, independent of where this module lives: refuse any output path inside a git work tree
    (a `.git` entry in the path or any ancestor) or inside this module's repository."""
    o = Path(out).resolve()
    for d in (o, *o.parents):
        if (d / ".git").exists() or d == REPO.resolve():
            raise SystemExit(f"refusing to write derived textures inside a repository ({d}); decision AB")
    return o


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--raw", default=os.path.expanduser("~/open3dearth-data/raw/demo1-rotterdam-3d_2026-12-07"))
    ap.add_argument("--release-root", default=os.path.expanduser("~/open3dearth-data/out/reg4/rot"))
    ap.add_argument("--out", default=os.path.expanduser("~/open3dearth-data/out/demo4"))
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--texel-cap", type=float, default=TEXEL_CAP)
    ap.add_argument("--render-only", action="store_true", help="only (re)render comparison images from --out")
    a = ap.parse_args(argv)
    out = check_out_dir(Path(a.out))
    if a.render_only:
        render_compare(out, Path(a.release_root))
        return
    idx = run(Path(a.raw), Path(a.release_root), out, limit=a.limit, texel_cap=a.texel_cap)
    print(json.dumps({"counts": idx["counts"], "correction": idx["correction"]["correction_enu_m"],
                      "bytes": idx["bytes"]}))


if __name__ == "__main__":
    main()
