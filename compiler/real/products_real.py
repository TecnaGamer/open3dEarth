"""Visual (.glb) and collision (.o3col) products for real scenes. Both derive from authoritative feature records only
(never from each other). Engine conventions (glTF Y-up, float32, line z-offset) live here, not upstream."""
from __future__ import annotations

import json
import struct

import numpy as np

from .. import canon
from ..coordinates import LocalFrame, PrecisionError
from ..products import COLLISION_MAGIC, VISUAL_MAX_ERROR_M, _pad

VISUAL_BUILDER_VERSION = "visual-glb-real@1"
COLLISION_BUILDER_VERSION = "collision-o3col-real@1"
LINE_VISUAL_OFFSET_M = 0.15      # exporter-only lift of centerlines to avoid z-fighting (not authoritative)

# Reusable flat materials (sRGB 0..255). Colour by class/material; no per-feature textures.
PALETTE = {"asphalt": [62, 62, 68], "bike_path": [158, 72, 62], "pavement": [170, 165, 155], "transit_lane": [120, 95, 85],
           "parking": [92, 92, 98], "rail_bed": [118, 108, 98], "verge": [140, 145, 110], "verge_grass": [104, 144, 74],
           "grass": [96, 142, 70], "vegetation": [62, 112, 56], "paved": [152, 147, 137], "paved_open": [142, 137, 122],
           "sand": [212, 197, 152], "yard": [162, 152, 132], "bare": [152, 137, 112], "water": [52, 96, 146],
           "quay": [118, 112, 106], "building": [208, 198, 182], "concrete": [182, 178, 170], "wall": [132, 126, 120],
           "structure": [150, 150, 156], "ground": [140, 120, 100], "centerline": [255, 216, 0],
           "tunnel_lining": [232, 122, 32]}
DEFAULT_COLOR = [255, 0, 255]
PHYSICS = {"asphalt": "asphalt", "bike_path": "asphalt", "transit_lane": "asphalt", "parking": "asphalt",
           "pavement": "paving", "paved": "paving", "paved_open": "paving", "rail_bed": "gravel", "verge": "soil",
           "verge_grass": "grass", "grass": "grass", "vegetation": "grass", "sand": "sand", "yard": "soil", "bare": "soil",
           "ground": "soil", "water": "water_surface", "quay": "concrete", "building": "concrete", "concrete": "concrete",
           "wall": "concrete", "structure": "concrete", "tunnel_lining": "concrete"}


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
    for f in features:
        enu = frame.ecef_q_to_local(f["positions_q"])
        is_line = len(f["triangles"]) == 0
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
        if not is_line:
            arrs.append((f["triangles"].astype("<u4"), 34963, 5125, "SCALAR"))
        for arr, target, comp, typ in arrs:
            raw = arr.tobytes()
            views.append({"buffer": 0, "byteOffset": offset, "byteLength": len(raw), "target": target})
            acc = {"bufferView": len(views) - 1, "componentType": comp, "type": typ,
                   "count": int(arr.shape[0] if typ == "VEC3" else arr.size)}
            if typ == "VEC3":
                acc["min"] = [float(v) for v in g32.min(axis=0)]
                acc["max"] = [float(v) for v in g32.max(axis=0)]
            accessors.append(acc)
            raw = _pad(raw, b"\x00")
            bins.append(raw)
            offset += len(raw)
        mat = _attr(f, "material", f["class"])
        prim = {"attributes": {"POSITION": len(accessors) - (1 if is_line else 2)}, "material": mats.index(mat),
                "mode": 3 if is_line else 4}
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


def collision_o3col(features: list, frame: LocalFrame) -> bytes:
    """Same documented layout as compiler.products.collision_o3col (f64 local ENU vertices, u32 triangles, u32 surface
    index per triangle) with a physics material per surface. Line features carry no collision geometry."""
    features = sorted((f for f in features if len(f["triangles"])), key=lambda f: f["feature_id"])
    verts, tris, surf, table = [], [], [], []
    base = 0
    for i, f in enumerate(features):
        enu = frame.ecef_q_to_local(f["positions_q"])
        verts.append(enu)
        tris.append(f["triangles"] + base)
        surf.append(np.full(len(f["triangles"]), i, dtype=np.int64))
        mat = _attr(f, "material", f["class"])
        table.append({"index": i, "feature_id": f["feature_id"], "class": f["class"],
                      "physics_material": PHYSICS.get(mat, "unknown"), "kind": f["kind"]})
        base += len(enu)
    v = np.concatenate(verts).astype("<f8") if verts else np.zeros((0, 3), "<f8")
    t = np.concatenate(tris).astype("<u4") if tris else np.zeros((0, 3), "<u4")
    s = np.concatenate(surf).astype("<u4") if surf else np.zeros((0,), "<u4")
    header = canon.canonical_bytes({"format": COLLISION_BUILDER_VERSION, "frame": frame.digest, "units": "m",
                                    "axes": "ENU, Z up, relative to frame origin", "vertex_dtype": "<f8",
                                    "index_dtype": "<u4", "n_vertices": int(len(v)), "n_triangles": int(len(t)),
                                    "notes": "water_surface: fluid boundary, not a solid floor", "surfaces": table})
    header += b" " * ((8 - (len(header) + 12) % 8) % 8)
    return COLLISION_MAGIC + struct.pack("<I", len(header)) + header + v.tobytes() + t.tobytes() + s.tobytes()
