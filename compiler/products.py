"""Product builders. Each derives from authoritative feature records only (never from another product), so
visual and collision outputs are independently derivable. Engine conventions live here, not upstream."""
from __future__ import annotations

import json
import struct

import numpy as np

from . import canon
from .coordinates import LocalFrame, PrecisionError

FEATURE_BUILDER_VERSION = "feature@2"
FEATURES_BUILDER_VERSION = "features@1"
VISUAL_BUILDER_VERSION = "visual-glb@1"
COLLISION_BUILDER_VERSION = "collision-o3col@1"
PROVENANCE_BUILDER_VERSION = "provenance@3"

VISUAL_MAX_ERROR_M = 1e-3
COLLISION_MAX_ERROR_M = 1e-6

PALETTE = {"terrain": [115, 140, 89, 255], "road": [64, 64, 69, 255], "junction": [82, 77, 77, 255],
           "bridge_deck": [179, 173, 158, 255], "tunnel_road": [153, 51, 38, 255]}   # sRGB-ish 0..255 RGBA ints
DEFAULT_COLOR = [255, 0, 255, 255]
PHYSICS = {"terrain": "soil", "road": "asphalt", "junction": "asphalt", "tunnel_road": "asphalt",
           "bridge_deck": "concrete"}


# ---- authoritative feature record --------------------------------------------------------------------------------
def feature_record(fid: str, obs, frame_digest: str, supporting=()) -> bytes:
    """obs provides the canonical geometry (single observation or the SELECTed alias); supporting observations are
    listed after it (identity/provenance links only; their geometry is not used)."""
    sup = sorted(supporting, key=lambda o: o.observation_id)
    for o in [obs] + sup:
        o.verify_id()                     # consumption check: stored ID == digest of the body as consumed (review-2 K)
    return canon.canonical_bytes({
        "schema": "o3e.feature", "schema_version": 1, "feature_id": fid, "class": obs.feature_class,
        "kind": obs.kind.value, "frame": frame_digest, "observations": [obs.observation_id] + [o.observation_id for o in sup],
        "external_keys": [list(obs.source_key)] + [list(o.source_key) for o in sup],
        "attributes": [[k, v] for k, v in obs.attributes],
        "assertions": [[n, k.value] for n, k in obs.assertions],
        "positions_q": [int(v) for v in obs.positions_q.ravel()], "triangles": [int(v) for v in obs.triangles.ravel()]})


def parse_feature(data: bytes) -> dict:
    r = canon.migrate(json.loads(data))
    r["positions_q"] = np.array(r["positions_q"], dtype=np.int64).reshape(-1, 3)
    r["triangles"] = np.array(r["triangles"], dtype=np.int64).reshape(-1, 3)
    return r


def features_doc(feature_blobs: list) -> bytes:
    """Authoritative snapshot: all feature records, sorted by feature ID."""
    recs = sorted((json.loads(b) for b in feature_blobs), key=lambda r: r["feature_id"])
    return canon.canonical_bytes({"schema": "o3e.feature", "schema_version": 1, "collection": True,
                                  "features": recs})


# ---- visual: glTF 2.0 binary ---------------------------------------------------------------------------------------
def _pad(b: bytes, fill: bytes) -> bytes:
    return b + fill * ((4 - len(b) % 4) % 4)


def visual_glb(features: list, frame: LocalFrame) -> bytes:
    """One node + mesh per feature. POSITION float32 relative to the frame origin, glTF Y-up:
    glTF (x, y, z) = ENU (e, u, -n). Raises PrecisionError if float32 error would exceed 1 mm."""
    features = sorted(features, key=lambda f: f["feature_id"])
    classes = sorted({f["class"] for f in features})
    materials = [{"name": c, "pbrMetallicRoughness": {"baseColorFactor": [v / 255.0 for v in PALETTE.get(c, DEFAULT_COLOR)],
                                                     "metallicFactor": 0.0, "roughnessFactor": 0.9},
                  "doubleSided": True} for c in classes]
    bin_parts, views, accessors, meshes, nodes = [], [], [], [], []
    offset = 0
    for f in features:
        enu = frame.ecef_q_to_local(f["positions_q"])
        gl = np.stack([enu[:, 0], enu[:, 2], -enu[:, 1]], axis=1)
        g32 = gl.astype("<f4")
        err = float(np.max(np.abs(g32.astype(np.float64) - gl))) if len(gl) else 0.0
        if err > VISUAL_MAX_ERROR_M:
            raise PrecisionError(f"visual float32 error {err} m exceeds {VISUAL_MAX_ERROR_M} m")
        idx = f["triangles"].astype("<u4")
        for arr, target, comp, typ in ((g32, 34962, 5126, "VEC3"), (idx, 34963, 5125, "SCALAR")):
            raw = arr.tobytes()
            views.append({"buffer": 0, "byteOffset": offset, "byteLength": len(raw), "target": target})
            acc = {"bufferView": len(views) - 1, "componentType": comp, "count": int(arr.size // (3 if typ == "VEC3" else 1)),
                   "type": typ}
            if typ == "VEC3":
                acc["min"] = [float(v) for v in g32.min(axis=0)]
                acc["max"] = [float(v) for v in g32.max(axis=0)]
            accessors.append(acc)
            raw = _pad(raw, b"\x00")
            bin_parts.append(raw)
            offset += len(raw)
        meshes.append({"name": f["feature_id"], "primitives": [{
            "attributes": {"POSITION": len(accessors) - 2}, "indices": len(accessors) - 1,
            "material": classes.index(f["class"]), "mode": 4}]})
        nodes.append({"name": f["feature_id"], "mesh": len(meshes) - 1,
                      "extras": {"feature_id": f["feature_id"], "class": f["class"], "kind": f["kind"]}})
    binary = b"".join(bin_parts)
    gltf = {"asset": {"version": "2.0", "generator": "open3dearth-m0 " + VISUAL_BUILDER_VERSION,
                      "extras": {"o3e_frame": frame.to_record(), "o3e_axes": "glTF(x,y,z)=ENU(e,u,-n), metres",
                                 "o3e_max_error_mm": 1}},
            "scene": 0, "scenes": [{"nodes": list(range(len(nodes)))}], "nodes": nodes, "meshes": meshes,
            "materials": materials, "accessors": accessors, "bufferViews": views,
            "buffers": [{"byteLength": len(binary)}]}
    js = _pad(json.dumps(gltf, sort_keys=True, separators=(",", ":")).encode("utf-8"), b" ")
    total = 12 + 8 + len(js) + 8 + len(binary)
    return (struct.pack("<4sII", b"glTF", 2, total) + struct.pack("<I4s", len(js), b"JSON") + js
            + struct.pack("<I4s", len(binary), b"BIN\x00") + binary)


# ---- collision: simple documented binary ---------------------------------------------------------------------------
COLLISION_MAGIC = b"O3ECOL\x00\x01"


def collision_o3col(features: list, frame: LocalFrame) -> bytes:
    """Layout: magic(8) | u32 header_len | header JSON (canonical, padded to 8) | f64 vertices (n,3) local ENU Z-up |
    u32 triangles (m,3) | u32 surface index per triangle. All little-endian."""
    features = sorted(features, key=lambda f: f["feature_id"])
    verts, tris, surf, table = [], [], [], []
    base = 0
    for i, f in enumerate(features):
        enu = frame.ecef_q_to_local(f["positions_q"])
        verts.append(enu)
        tris.append(f["triangles"] + base)
        surf.append(np.full(len(f["triangles"]), i, dtype=np.int64))
        table.append({"index": i, "feature_id": f["feature_id"], "class": f["class"],
                      "physics_material": PHYSICS.get(f["class"], "unknown")})
        base += len(enu)
    v = np.concatenate(verts).astype("<f8") if verts else np.zeros((0, 3), "<f8")
    t = np.concatenate(tris).astype("<u4") if tris else np.zeros((0, 3), "<u4")
    s = np.concatenate(surf).astype("<u4") if surf else np.zeros((0,), "<u4")
    header = canon.canonical_bytes({"format": COLLISION_BUILDER_VERSION, "frame": frame.digest, "units": "m",
                                    "axes": "ENU, Z up, relative to frame origin", "vertex_dtype": "<f8",
                                    "index_dtype": "<u4", "n_vertices": int(len(v)), "n_triangles": int(len(t)),
                                    "surfaces": table})
    header += b" " * ((8 - (len(header) + 12) % 8) % 8)
    return COLLISION_MAGIC + struct.pack("<I", len(header)) + header + v.tobytes() + t.tobytes() + s.tobytes()


def read_o3col(data: bytes):
    if data[:8] != COLLISION_MAGIC:
        raise ValueError("not an o3col file")
    (hl,) = struct.unpack_from("<I", data, 8)
    header = json.loads(data[12:12 + hl])
    off = 12 + hl
    n, m = header["n_vertices"], header["n_triangles"]
    v = np.frombuffer(data, "<f8", n * 3, off).reshape(n, 3)
    off += n * 24
    t = np.frombuffer(data, "<u4", m * 3, off).reshape(m, 3)
    off += m * 12
    s = np.frombuffer(data, "<u4", m, off)
    return header, v, t, s


# ---- provenance sidecar ---------------------------------------------------------------------------------------------
def _obs_entry(o, role):
    """Rehashable observation record: digest(body) == observation_id; body carries the payload array digests, so
    the geometry observation can be checked against features.json (audit/replay)."""
    o.verify_id()
    return {"observation_id": o.observation_id, "role": role, "external_key": list(o.source_key),
            "provenance": o.provenance.to_record(), "body": o.body()}


def provenance_doc(assignment: list, relations: list, supporting=None, selection=None) -> bytes:
    """assignment: [(fid, geometry Observation)], relations: [(Relation, over_fid, under_fid)],
    supporting: {fid: [Observation]}, selection: {fid: {"alias", "seq"}} (ledger SELECT decision link)."""
    supporting, selection = supporting or {}, selection or {}
    feats, attrib = [], {}
    for fid, o in sorted(assignment, key=lambda x: x[0]):
        sup = sorted(supporting.get(fid, []), key=lambda x: x.observation_id)
        feats.append({"feature_id": fid, "class": o.feature_class, "kind": o.kind.value,
                      "selection": selection.get(fid),
                      "observations": [_obs_entry(o, "geometry")] + [_obs_entry(x, "supporting") for x in sup]})
        for x in [o] + sup:
            p = x.provenance
            attrib.setdefault((p.licence_id, p.attribution), set()).add(p.source_id)
    rels = [{"relation_id": r.relation_id, "kind": r.kind, "over": of, "under": uf,
             "min_clearance_mm": r.min_clearance_mm, "evidence": r.evidence.value, "provenance": r.provenance.to_record(),
             "assertions": [[n, k.value] for n, k in r.assertions]}
            for r, of, uf in sorted(relations, key=lambda x: x[0].relation_id)]
    for r, _, _ in relations:
        attrib.setdefault((r.provenance.licence_id, r.provenance.attribution), set()).add(r.provenance.source_id)
    summary = [{"licence_id": l, "attribution": a, "sources": sorted(s)} for (l, a), s in sorted(attrib.items())]
    return canon.canonical_bytes({"schema": "o3e.provenance", "schema_version": 1, "collection": True,
                                  "features": feats, "relations": rels, "attribution": summary})
