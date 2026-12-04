"""Product builders. Each derives from authoritative feature records only (never from another product), so
visual and collision outputs are independently derivable. Engine conventions live here, not upstream."""
from __future__ import annotations

import json
import struct

import numpy as np

from . import canon, product_formats
from .coordinates import LocalFrame, PrecisionError

def code_digest(extra=()) -> str:
    """REV-1: implementation identity of every product action (feature/features/visual/collision/provenance): this
    module plus the modules it calls. Part of each action key, so an edit invalidates cached outputs even when the
    *_BUILDER_VERSION label was not bumped (cache correctness must not depend on discipline)."""
    from pathlib import Path
    d = Path(__file__).resolve().parent
    names = [d / n for n in ("products.py", "product_formats.py", "canon.py", "coordinates.py")] + [Path(x) for x in extra]
    return canon.digest_obj([[p.name, canon.digest_bytes(p.read_bytes())] for p in names])


FEATURE_BUILDER_VERSION = "feature@2"
FEATURES_BUILDER_VERSION = "features-arrow@2"       # BIN-1: o3e.features v2 (Arrow IPC); v1 was canonical JSON
VISUAL_BUILDER_VERSION = "visual-glb@1"
COLLISION_BUILDER_VERSION = "collision-o3col@2"     # BIN-1: o3col v2 (int32 quanta offsets, welded, ranges)
FEATURES_FILE = product_formats.FEATURES_FILE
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


def features_product(feature_blobs: list, frame: LocalFrame) -> bytes:
    """Authoritative snapshot (release product features.arrow, o3e.features v2): every feature record, sorted by
    feature ID, as one Arrow IPC table of exact integers (compiler/product_formats.py)."""
    return product_formats.features_arrow(feature_blobs, frame.to_record())


def features_doc(feature_blobs: list) -> bytes:
    """LEGACY o3e.feature collection v1 (features.json). No longer a release product (BIN-1); kept for tests and
    for measuring against the old representation."""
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


# ---- collision: o3col (compiler/product_formats.py owns the byte layout) -------------------------------------------
COLLISION_MAGIC = product_formats.COLLISION_MAGIC_V2


def collision_o3col(features: list, frame: LocalFrame) -> bytes:
    """o3col v2: int32 ECEF-quanta offsets from the frame origin (exact authority integers, welded across
    features), u32 triangles, per-surface triangle ranges; header carries the frame record for the ENU decode."""
    return product_formats.collision_o3col_v2(
        features, frame.to_record(),
        lambda f: {"class": f["class"], "physics_material": PHYSICS.get(f["class"], "unknown")})


def read_o3col(data: bytes):
    """-> (header, local ENU float64 vertices, triangles, surface index per triangle) for o3col v1 or v2. v2 is
    decoded with the frame record it carries (the same LocalFrame decode as the authority)."""
    col = product_formats.read_o3col(data)
    if col["version"] == 1:
        V = col["V_enu"]
    else:
        V = LocalFrame.from_record(col["header"]["frame_record"]).ecef_q_to_local(col["q"]) if len(col["q"]) \
            else np.zeros((0, 3))
    return col["header"], V, col["T"], col["S"]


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
