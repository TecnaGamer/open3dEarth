"""Visual (.glb) and collision (.o3col) products for real scenes. Both derive from authoritative feature records only
(never from each other). Engine conventions (glTF Y-up, float32, line z-offset) live here, not upstream."""
from __future__ import annotations

import json
import struct

import numpy as np

from .. import product_formats
from ..coordinates import LocalFrame, PrecisionError
from ..products import VISUAL_MAX_ERROR_M, _pad

def code_digest() -> str:
    """REV-1: products.code_digest plus this module and normals.py (the real visual/collision implementation)."""
    from pathlib import Path
    from .. import products
    d = Path(__file__).resolve().parent
    return products.code_digest([d / "products_real.py", d / "normals.py"])


VISUAL_BUILDER_VERSION = "visual-glb-real@1"
COLLISION_BUILDER_VERSION = "collision-o3col-real@2"   # BIN-1: o3col v2 (compiler/product_formats.py)
LINE_VISUAL_OFFSET_M = 0.15      # exporter-only lift of centerlines to avoid z-fighting (not authoritative)

# Reusable flat materials (sRGB 0..255). Colour by class/material; no per-feature textures.
PALETTE = {"asphalt": [62, 62, 68], "bike_path": [158, 72, 62], "pavement": [170, 165, 155], "transit_lane": [120, 95, 85],
           "parking": [92, 92, 98], "rail_bed": [118, 108, 98], "verge": [140, 145, 110], "verge_grass": [104, 144, 74],
           "grass": [96, 142, 70], "vegetation": [62, 112, 56], "paved": [152, 147, 137], "paved_open": [142, 137, 122],
           "sand": [212, 197, 152], "yard": [162, 152, 132], "bare": [152, 137, 112], "water": [52, 96, 146],
           "quay": [118, 112, 106], "building": [208, 198, 182], "concrete": [182, 178, 170], "wall": [132, 126, 120],
           "structure": [150, 150, 156], "ground": [140, 120, 100], "centerline": [255, 216, 0],
           "tunnel_lining": [232, 122, 32],
           "bark": [92, 70, 52], "metal": [150, 154, 158]}      # M3-V instance collision proxies (materials.py)
DEFAULT_COLOR = [255, 0, 255]
PHYSICS = {"asphalt": "asphalt", "bike_path": "asphalt", "transit_lane": "asphalt", "parking": "asphalt",
           "pavement": "paving", "paved": "paving", "paved_open": "paving", "rail_bed": "gravel", "verge": "soil",
           "verge_grass": "grass", "grass": "grass", "vegetation": "grass", "sand": "sand", "yard": "soil", "bare": "soil",
           "ground": "soil", "water": "water_surface", "quay": "concrete", "building": "concrete", "concrete": "concrete",
           "wall": "concrete", "structure": "concrete", "tunnel_lining": "concrete",
           "bark": "wood", "metal": "metal"}


def _attr(f, k, default=""):
    for a, v in f.get("attributes", []):
        if a == k:
            return v
    return default


def visual_glb(features: list, frame: LocalFrame) -> bytes:
    """One node per feature; one material per palette entry. POSITION float32 relative to the frame origin,
    glTF (x, y, z) = ENU (e, u, -n). Line features -> LINE_STRIP primitives."""
    features = sorted(features, key=lambda f: f["feature_id"])
    mats = sorted({_attr(f, "material", f["class"]) for f in features})
    materials = [{"name": m, "pbrMetallicRoughness": {"baseColorFactor": [v / 255.0 for v in PALETTE.get(m, DEFAULT_COLOR)] + [1.0],
                                                      "metallicFactor": 0.0, "roughnessFactor": 0.92},
                  "doubleSided": True} for m in mats]
    bins, views, accessors, meshes, nodes = [], [], [], [], []
    offset = 0
    shaded = _crease_shading(features, frame)          # M3-T: visual-only normals for features flagged shading=crease*
    for f in features:
        enu = frame.ecef_q_to_local(f["positions_q"])
        is_line = len(f["triangles"]) == 0
        tris = f["triangles"]
        nrm = None
        if f["feature_id"] in shaded:
            enu, nrm, tris = shaded[f["feature_id"]]
        if not len(enu):
            continue
        if is_line:
            enu = enu + np.array([0.0, 0.0, LINE_VISUAL_OFFSET_M])
        gl = np.stack([enu[:, 0], enu[:, 2], -enu[:, 1]], axis=1)
        g32 = gl.astype("<f4")
        err = float(np.max(np.abs(g32.astype(np.float64) - gl)))
        if err > VISUAL_MAX_ERROR_M:
            raise PrecisionError(f"visual float32 error {err} m exceeds {VISUAL_MAX_ERROR_M} m")
        arrs = [(g32, 34962, 5126, "VEC3")]
        if nrm is not None:
            arrs.append((np.stack([nrm[:, 0], nrm[:, 2], -nrm[:, 1]], axis=1).astype("<f4"), 34962, 5126, "VEC3N"))
        if not is_line:
            arrs.append((np.asarray(tris).astype("<u4"), 34963, 5125, "SCALAR"))
        for arr, target, comp, typ in arrs:
            raw = arr.tobytes()
            views.append({"buffer": 0, "byteOffset": offset, "byteLength": len(raw), "target": target})
            acc = {"bufferView": len(views) - 1, "componentType": comp,
                   "type": "VEC3" if typ.startswith("VEC3") else typ,
                   "count": int(arr.shape[0] if typ.startswith("VEC3") else arr.size)}
            if typ == "VEC3":
                acc["min"] = [float(v) for v in g32.min(axis=0)]
                acc["max"] = [float(v) for v in g32.max(axis=0)]
            accessors.append(acc)
            raw = _pad(raw, b"\x00")
            bins.append(raw)
            offset += len(raw)
        mat = _attr(f, "material", f["class"])
        prim = {"attributes": {"POSITION": len(accessors) - (1 if is_line else 2) - (nrm is not None)},
                "material": mats.index(mat), "mode": 3 if is_line else 4}
        if nrm is not None:
            prim["attributes"]["NORMAL"] = len(accessors) - 2
        if not is_line:
            prim["indices"] = len(accessors) - 1
        meshes.append({"name": f["feature_id"], "primitives": [prim]})
        ext = f["external_keys"][0]
        nodes.append({"name": f["feature_id"], "mesh": len(meshes) - 1,
                      "extras": {"feature_id": f["feature_id"], "class": f["class"], "kind": f["kind"], "material": mat,
                                 "source": ext[0], "key": ext[1], "z_rule": str(_attr(f, "z_rule"))}})
    binary = b"".join(bins)
    gltf = {"asset": {"version": "2.0", "generator": "open3dearth " + VISUAL_BUILDER_VERSION,
                      "extras": {"o3e_frame": frame.to_record(), "o3e_axes": "glTF(x,y,z)=ENU(e,u,-n), metres",
                                 "o3e_max_error_mm": 1, "o3e_line_offset_mm": int(LINE_VISUAL_OFFSET_M * 1000)}},
            "scene": 0, "scenes": [{"nodes": list(range(len(nodes)))}], "nodes": nodes, "meshes": meshes,
            "materials": materials, "accessors": accessors, "bufferViews": views, "buffers": [{"byteLength": len(binary)}]}
    js = _pad(json.dumps(gltf, sort_keys=True, separators=(",", ":")).encode("utf-8"), b" ")
    total = 12 + 8 + len(js) + 8 + len(binary)
    return (struct.pack("<4sII", b"glTF", 2, total) + struct.pack("<I4s", len(js), b"JSON") + js
            + struct.pack("<I4s", len(binary), b"BIN\x00") + binary)


def _crease_shading(features, frame):
    """{feature_id: (enu, normals, tris)} for triangle features whose attribute shading = 'crease<deg>' (M3-T,
    compiler/real/normals.py): one weld over ALL flagged features with the same crease, by exact ECEF quanta."""
    groups = {}
    for f in features:
        tag = str(_attr(f, "shading", ""))
        if tag.startswith("crease") and len(f["triangles"]):
            groups.setdefault(tag, []).append(f)
    out = {}
    if not groups:
        return out
    from .normals import crease_normals
    for tag in sorted(groups):
        fs = groups[tag]
        res = crease_normals([(np.asarray(f["positions_q"], np.int64), frame.ecef_q_to_local(f["positions_q"]),
                               np.asarray(f["triangles"], np.int64)) for f in fs], float(tag[6:]))
        out.update({f["feature_id"]: r for f, r in zip(fs, res)})
    return out


def collision_o3col(features: list, frame: LocalFrame) -> bytes:
    """o3col v2 (compiler/product_formats.py): exact int32 ECEF-quanta offsets, welded vertices, per-surface triangle
    ranges, a physics material per surface. Line features carry no collision geometry."""
    def fields(f):
        mat = _attr(f, "material", f["class"])
        return {"class": f["class"], "physics_material": PHYSICS.get(mat, "unknown"), "kind": f["kind"]}
    return product_formats.collision_o3col_v2(features, frame.to_record(), fields)
