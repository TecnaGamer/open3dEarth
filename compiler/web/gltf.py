"""WEB-1 tile container: glTF 2.0 binary with KHR_mesh_quantization (three.js r147 GLTFLoader reads it with no decoder).

One node, one mesh, one primitive per material. POSITION: uint16 on a uniform per-tile grid (node scale = step, translation =
the tile's quantisation origin), so a tile carries its own origin and float32 noise stays local. NORMAL: int8 normalised.
TEXCOORD_0: float32 (texture repeat is in metres, values exceed the normalised range). Indices uint16 or uint32.
Materials carry only a name and flat PBR factors: the reader binds the name to the SHARED material library (textures are
fetched once per site, never per tile). No ids, no extras, no source records.

Axes: glTF (x, y, z) = level (east, up, -north) metres, the release convention.
"""
from __future__ import annotations

import json
import struct

import numpy as np

GENERATOR = "open3dearth web tile o3e-web-tile@1"
EXT = "KHR_mesh_quantization"
QMAX = 65535


class TileError(ValueError):
    """the tile is not in the closed WEB-1 subset (fixed text, never data)"""


def _pad4(b: bytes, fill=b"\0") -> bytes:
    return b + fill * (-len(b) % 4)


def write_tile(prims: list, materials: dict) -> bytes:
    """prims: [{"mat": name, "pos": (n,3) glTF metres float64, "nrm": (n,3) or None, "uv": (n,2) or None, "idx": (m*3,)}],
    materials: {name: {"color": [r,g,b] linear, "roughness", "metalness", "double", "alpha_test"}}. Deterministic bytes."""
    prims = [p for p in prims if len(p["idx"])]
    if not prims:
        raise TileError("empty tile")
    allpos = np.concatenate([p["pos"] for p in prims])
    lo, hi = allpos.min(axis=0), allpos.max(axis=0)
    step = float(max((hi - lo).max(), 1e-3)) / QMAX
    bin_parts, views, accs, gl_prims, mats, mat_ix = [], [], [], [], [], {}
    off = 0

    def view(data: bytes, stride=None, target=None):
        nonlocal off
        v = {"buffer": 0, "byteOffset": off, "byteLength": len(data)}
        if stride:
            v["byteStride"] = stride
        if target:
            v["target"] = target
        views.append(v)
        b = _pad4(data)
        bin_parts.append(b)
        off += len(b)
        return len(views) - 1

    for p in sorted(prims, key=lambda p: p["mat"]):
        name = p["mat"]
        if name not in mat_ix:
            m = materials[name]
            g = {"name": name, "pbrMetallicRoughness": {
                "baseColorFactor": [round(float(c), 6) for c in m["color"][:3]] + [1.0],
                "metallicFactor": round(float(m.get("metalness", 0.0)), 6),
                "roughnessFactor": round(float(m.get("roughness", 1.0)), 6)}}
            if m.get("double"):
                g["doubleSided"] = True
            if m.get("alpha_test"):
                g["alphaMode"], g["alphaCutoff"] = "MASK", round(float(m["alpha_test"]), 6)
            mat_ix[name] = len(mats)
            mats.append(g)
        q = np.clip(np.round((p["pos"] - lo) / step), 0, QMAX).astype("<u2")
        n = len(q)
        qp = np.zeros((n, 4), "<u2")
        qp[:, :3] = q
        attrs = {"POSITION": len(accs)}
        accs.append({"bufferView": view(qp.tobytes(), 8, 34962), "componentType": 5123, "count": n, "type": "VEC3",
                     "min": [int(v) for v in q.min(axis=0)], "max": [int(v) for v in q.max(axis=0)]})
        if p.get("nrm") is not None:
            nr = np.asarray(p["nrm"], np.float64)
            ln = np.linalg.norm(nr, axis=1, keepdims=True)
            nr = np.where(ln > 1e-9, nr / np.maximum(ln, 1e-9), [0.0, 1.0, 0.0])
            n8 = np.zeros((n, 4), np.int8)
            n8[:, :3] = np.clip(np.round(nr * 127), -127, 127)
            attrs["NORMAL"] = len(accs)
            accs.append({"bufferView": view(n8.tobytes(), 4, 34962), "componentType": 5120, "normalized": True,
                         "count": n, "type": "VEC3"})
        if p.get("uv") is not None:
            attrs["TEXCOORD_0"] = len(accs)
            accs.append({"bufferView": view(np.asarray(p["uv"], "<f4").tobytes(), None, 34962), "componentType": 5126,
                         "count": n, "type": "VEC2"})
        idx = np.asarray(p["idx"]).ravel()
        if len(idx) % 3 or idx.min() < 0 or idx.max() >= n:
            raise TileError("index list does not match its vertices")
        it, ct = ("<u2", 5123) if n <= QMAX else ("<u4", 5125)
        accs.append({"bufferView": view(idx.astype(it).tobytes(), None, 34963), "componentType": ct,
                     "count": len(idx), "type": "SCALAR"})
        gl_prims.append({"attributes": attrs, "indices": len(accs) - 1, "material": mat_ix[name], "mode": 4})
    binary = b"".join(bin_parts)
    doc = {"asset": {"version": "2.0", "generator": GENERATOR},
           "extensionsUsed": [EXT], "extensionsRequired": [EXT],
           "scene": 0, "scenes": [{"nodes": [0]}],
           "nodes": [{"mesh": 0, "translation": [float(v) for v in lo], "scale": [step, step, step]}],
           "meshes": [{"primitives": gl_prims}], "materials": mats,
           "accessors": accs, "bufferViews": views, "buffers": [{"byteLength": len(binary)}]}
    js = _pad4(json.dumps(doc, separators=(",", ":"), sort_keys=True).encode(), b" ")
    total = 12 + 8 + len(js) + 8 + len(binary)
    return (struct.pack("<4sII", b"glTF", 2, total) + struct.pack("<I4s", len(js), b"JSON") + js
            + struct.pack("<I4s", len(binary), b"BIN\0") + binary)


def split(glb: bytes):
    """-> (json bytes, doc, binary); fails closed on anything but a two-chunk GLB 2.0"""
    try:
        if len(glb) < 28 or glb[:4] != b"glTF":
            raise ValueError
        ver, total = struct.unpack("<II", glb[4:12])
        jn, jk = struct.unpack("<I4s", glb[12:20])
        if ver != 2 or total != len(glb) or jk != b"JSON":
            raise ValueError
        js = glb[20:20 + jn]
        bn, bk = struct.unpack("<I4s", glb[20 + jn:28 + jn])
        if bk != b"BIN\x00" or 28 + jn + bn != len(glb):
            raise ValueError
        doc = json.loads(js)
    except (ValueError, struct.error):
        raise TileError("not a readable GLB") from None
    return js, doc, glb[28 + jn:]


_COMP = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
_WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3}


def read_tile(glb: bytes) -> list:
    """-> [(material name, positions (n,3) glTF metres float64, triangles (m,3) int64)] of a WEB-1 tile. Closed subset:
    anything else (other node layout, sparse accessors, unknown types, indices out of range) is refused."""
    _, doc, binary = split(glb)
    if set(doc) - {"asset", "extensionsUsed", "extensionsRequired", "scene", "scenes", "nodes", "meshes", "materials",
                   "accessors", "bufferViews", "buffers"}:
        raise TileError("unexpected top-level member")
    nodes, meshes = doc.get("nodes", []), doc.get("meshes", [])
    if len(nodes) != 1 or len(meshes) != 1 or nodes[0].get("mesh") != 0 or set(nodes[0]) - {"mesh", "translation", "scale"}:
        raise TileError("unexpected node layout")
    t = np.asarray(nodes[0].get("translation", [0, 0, 0]), np.float64)
    s = np.asarray(nodes[0].get("scale", [1, 1, 1]), np.float64)
    accs, views, mats = doc["accessors"], doc["bufferViews"], doc.get("materials", [])

    def data(i):
        a = accs[i]
        if "sparse" in a or a.get("componentType") not in _COMP or a.get("type") not in _WIDTH:
            raise TileError("unexpected accessor")
        v = views[a["bufferView"]]
        dt, w = np.dtype(_COMP[a["componentType"]]), _WIDTH[a["type"]]
        stride = v.get("byteStride") or dt.itemsize * w
        start = v.get("byteOffset", 0) + a.get("byteOffset", 0)
        n = a["count"]
        if n < 1 or start + stride * (n - 1) + dt.itemsize * w > len(binary) or start + stride * (n - 1) + dt.itemsize * w \
                > v.get("byteOffset", 0) + v["byteLength"]:
            raise TileError("accessor outside its view")
        raw = np.lib.stride_tricks.as_strided(np.frombuffer(binary, np.uint8, offset=start),
                                              shape=(n, dt.itemsize * w), strides=(stride, 1))
        return np.ascontiguousarray(raw).view(dt).reshape(n, w)

    out = []
    for pr in meshes[0].get("primitives", []):
        if pr.get("mode", 4) != 4 or "indices" not in pr or "POSITION" not in pr.get("attributes", {}):
            raise TileError("unexpected primitive")
        pos = data(pr["attributes"]["POSITION"]).astype(np.float64) * s + t
        ix = data(pr["indices"]).ravel().astype(np.int64)
        if len(ix) % 3 or (len(ix) and (ix.min() < 0 or ix.max() >= len(pos))):
            raise TileError("index list out of range")
        mi = pr.get("material")
        if type(mi) is not int or not 0 <= mi < len(mats):
            raise TileError("primitive without a material")
        out.append((str(mats[mi].get("name", "")), pos, ix.reshape(-1, 3)))
    if not out:
        raise TileError("tile without primitives")
    return out
