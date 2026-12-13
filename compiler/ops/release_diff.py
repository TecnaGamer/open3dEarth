"""TERRAIN-1 (design research/places/edit14/DESIGN.md 2.4, option O2): the locality gate over RELEASED artefacts.

Invariant L: every compiled feature whose geometry is not within the stroke influence of the sculpt is bit-identical, in the released
bytes, to the layer-free release. It is checked by observation, never derived: the decoders read ONLY the released files of two builds
(B0 layer-free, B1 sculpted): features.arrow (positions in absolute ECEF quanta, triangles, attributes), visual.glb (per node POSITION,
indices, attributes, material), collision.o3col (per surface triangle coordinates) and instances.arrow (per row), one canonical record per
feature `(class, key)`. A feature present in one build only is a violation. The allowed set and the verdict are `sculpt.locality_violations`
(shared with the scene-level twin in merge.py). Ground classes must additionally be Z-ONLY (same vertex count and indices, horizontal
move <= 0.1 mm, zero horizontal move where the vertex did not move): a topology edit hidden in a "height" change is caught here.

Fail closed: any decoder failure is a violation (OPS_TERRAIN_NEIGHBOUR_CHANGED naming the artefact); there is no override."""
from __future__ import annotations

import hashlib
import json
import struct
from pathlib import Path

import numpy as np

from .. import canon, product_formats as pf
from . import sculpt as SC
from .schema import OpsError

ARTEFACTS = ("features", "glb", "collision", "instances")


def _glb_nodes(data: bytes) -> dict:
    """{(class, key): (sha256 of POSITION/other attributes/indices/material bytes)}; fails closed on a malformed container"""
    if len(data) < 28 or data[:4] != b"glTF":
        raise ValueError("visual.glb: not a GLB container")
    ln = struct.unpack("<I", data[12:16])[0]
    j = json.loads(data[20:20 + ln])
    off = 20 + ln
    bl = struct.unpack("<I", data[off:off + 4])[0]
    blob = data[off + 8:off + 8 + bl]
    if len(blob) != bl:
        raise ValueError("visual.glb: truncated binary chunk")

    def acc(i):
        a = j["accessors"][i]
        bv = j["bufferViews"][a["bufferView"]]
        dt = {5126: np.float32, 5125: np.uint32, 5123: np.uint16, 5121: np.uint8}[a["componentType"]]
        n = a["count"] * {"VEC3": 3, "SCALAR": 1, "VEC2": 2, "VEC4": 4}[a["type"]]
        return np.frombuffer(blob, dt, n, bv.get("byteOffset", 0) + a.get("byteOffset", 0))

    out = {}
    for nd in j.get("nodes", []):
        if "mesh" not in nd:
            continue
        h = hashlib.sha256()
        for p in j["meshes"][nd["mesh"]]["primitives"]:
            for k, v in sorted(p["attributes"].items()):
                h.update(k.encode())
                h.update(acc(v).tobytes())
            if "indices" in p:
                h.update(acc(p["indices"]).tobytes())
            if p.get("material") is not None and j.get("materials"):
                h.update(json.dumps(j["materials"][p["material"]], sort_keys=True).encode())
        ex = nd.get("extras") or {}
        out[(ex.get("class"), ex.get("key"))] = h.hexdigest()
    return out


class Release:
    """one build's released artefacts decoded to canonical per-feature records"""
    def __init__(self, rel_dir, artefacts=ARTEFACTS):
        rel = Path(rel_dir)
        self.dir = rel
        self.errors = []
        self.feats, self.glb, self.col, self.inst, self.id_to_key = {}, {}, {}, {}, {}
        self.frame_digest = None
        self.frame = None
        try:
            fa = pf.read_features_arrow((rel / "features.arrow").read_bytes())
        except Exception as e:                                      # noqa: BLE001 fail closed: any decoder failure is a verdict
            raise OpsError("OPS_TERRAIN_NEIGHBOUR_CHANGED", f"{rel.name[:12]}: features.arrow cannot be decoded ({type(e).__name__})") from None
        from ..coordinates import LocalFrame
        self.frame_digest = fa["meta"]["o3e.frame"]
        self.frame = LocalFrame.from_record(fa["frame_record"])
        for f in fa["features"]:
            key = f["external_keys"][0][1] if f["external_keys"] else f["feature_id"]
            enu = self.frame.ecef_q_to_local(f["positions_q"]) if len(f["positions_q"]) else np.zeros((0, 3))
            self.feats[(f["class"], key)] = {"id": f["feature_id"], "rec": canon.digest_bytes(pf.feature_record_bytes(f)),
                                             "q": f["positions_q"], "tris": f["triangles"], "enu": enu}
            self.id_to_key[f["feature_id"]] = (f["class"], key)
        if "glb" in artefacts:
            try:
                self.glb = _glb_nodes((rel / "visual.glb").read_bytes())
            except Exception as e:                                  # noqa: BLE001
                raise OpsError("OPS_TERRAIN_NEIGHBOUR_CHANGED", f"{rel.name[:12]}: visual.glb cannot be decoded ({type(e).__name__})") from None
        if "collision" in artefacts:
            try:
                c = pf.read_o3col((rel / "collision.o3col").read_bytes())
                q = c["q"] if c["version"] == 2 else np.rint(c["V_enu"] * 1e6).astype(np.int64)
                for i, s in enumerate(c["header"]["surfaces"]):
                    t = c["T"][c["S"] == i]
                    self.col[s["feature_id"]] = hashlib.sha256(np.ascontiguousarray(q[t].astype(np.int64)).tobytes()).hexdigest()
            except Exception as e:                                  # noqa: BLE001
                raise OpsError("OPS_TERRAIN_NEIGHBOUR_CHANGED", f"{rel.name[:12]}: collision.o3col cannot be decoded ({type(e).__name__})") from None
        if "instances" in artefacts:
            try:
                for r in pf.read_instances_arrow((rel / "instances.arrow").read_bytes())["rows"]:
                    self.inst[r["feature_id"]] = canon.digest_bytes(canon.canonical_bytes(r))
            except Exception as e:                                  # noqa: BLE001
                raise OpsError("OPS_TERRAIN_NEIGHBOUR_CHANGED", f"{rel.name[:12]}: instances.arrow cannot be decoded ({type(e).__name__})") from None


def diff(a: Release, b: Release, artefacts=ARTEFACTS) -> list:
    """-> [sculpt.FeatureDelta] for every feature that is present in one build only or differs in any compared artefact"""
    if a.frame_digest != b.frame_digest:
        raise OpsError("OPS_TERRAIN_NEIGHBOUR_CHANGED", "the two builds use different local frames (the sculpt must not move the frame)")
    out = []
    for key in sorted(set(a.feats) | set(b.feats), key=lambda k: (str(k[0]), str(k[1]))):
        fa, fb = a.feats.get(key), b.feats.get(key)
        if fa is None or fb is None:
            xy = (fa or fb)["enu"][:, :2]
            out.append(SC.FeatureDelta(key[0], key[1], fa is not None, fb is not None, True, True, xy, xy, ("features",)))
            continue
        arts = []
        if "features" in artefacts and (fa["rec"] != fb["rec"] or fa["id"] != fb["id"]):
            arts.append("features")
        if "glb" in artefacts and a.glb.get(key) != b.glb.get(key):
            arts.append("glb")
        if "collision" in artefacts and a.col.get(fa["id"]) != b.col.get(fb["id"]):
            arts.append("collision")
        if "instances" in artefacts and a.inst.get(fa["id"]) != b.inst.get(fb["id"]):
            arts.append("instances")
        if not arts:
            continue
        topo = fa["q"].shape != fb["q"].shape or not np.array_equal(fa["tris"], fb["tris"])
        allxy = np.concatenate([fa["enu"][:, :2], fb["enu"][:, :2]])
        if topo:
            moved = allxy
        else:
            m = (fa["q"] != fb["q"]).any(axis=1)
            moved = fa["enu"][m, :2]
        out.append(SC.FeatureDelta(key[0], key[1], True, True, True, topo, moved, allxy, arts))
    return out


def z_only_violations(a: Release, b: Release, ground=SC.GROUND_CLASSES) -> list:
    """ground classes: same vertex count and indices, every moved vertex's horizontal move <= 0.1 mm (ENU), unmoved vertices unchanged"""
    out = []
    for key in sorted(set(a.feats) & set(b.feats), key=lambda k: (str(k[0]), str(k[1]))):
        if key[0] not in ground:
            continue
        fa, fb = a.feats[key], b.feats[key]
        if fa["q"].shape != fb["q"].shape or not np.array_equal(fa["tris"], fb["tris"]):
            out.append({"code": "OPS_TERRAIN_NEIGHBOUR_CHANGED", "feature": key,
                        "message": f"{key[0]} {key[1]} changed its vertex count or triangles (a ground class may only move in height)"})
            continue
        if not len(fa["q"]):
            continue
        d = np.abs(fb["enu"][:, :2] - fa["enu"][:, :2]).max(axis=1)
        moved = (fa["q"] != fb["q"]).any(axis=1)
        if (d[moved] > SC.Z_ONLY_TOL_M).any():
            out.append({"code": "OPS_TERRAIN_NEIGHBOUR_CHANGED", "feature": key,
                        "message": f"{key[0]} {key[1]} moved horizontally by {float(d.max()) * 1000:.3f} mm (> {SC.Z_ONLY_TOL_M * 1000:.1f} mm; ground classes are z-only)"})
    return out


def support_local(conv, frame, support, margin_m: float):
    """the sculpt support buffered by the margin, region metres -> the release's local ENU frame (every ring vertex through the build's
    own converter and frame; no rotation/convergence is assumed)"""
    import shapely
    poly = shapely.segmentize(shapely.buffer(support, margin_m), 5.0)

    def tr(coords):
        c = np.asarray(coords, np.float64)
        q = conv.to_ecef_q(np.column_stack([c[:, 0], c[:, 1], np.zeros(len(c))]))
        return frame.ecef_q_to_local(q)[:, :2]

    parts = []
    for g in shapely.get_parts(poly):
        parts.append(shapely.Polygon(tr(g.exterior.coords), [tr(r.coords) for r in g.interiors]))
    return shapely.union_all(parts) if parts else shapely.Polygon()


def verify(rel_b0, rel_b1, conv, sculpt_ops: list, cell_mm: int = SC.DEFAULT_CELL_MM, artefacts=ARTEFACTS, extra_mm: int = 0) -> dict:
    """THE locality gate. -> {"ok": bool, "violations": [...], "changed": n, "by_class": {...}, "farthest_m": float}. Raises nothing for a
    violation (the caller raises OpsError OPS_TERRAIN_NEIGHBOUR_CHANGED naming the first features); decoder failures raise."""
    a, b = Release(rel_b0, artefacts), Release(rel_b1, artefacts)
    deltas = diff(a, b, artefacts)
    margin = SC.locality_margin_m(cell_mm, extra_mm)
    sup = support_local(conv, b.frame, SC.support_polygon(sculpt_ops, cell_mm), margin)
    viol = SC.locality_violations(deltas, sup, 0.0) + z_only_violations(a, b)
    by = {}
    for d in deltas:
        by[d.cls] = by.get(d.cls, 0) + 1
    return {"ok": not viol, "violations": viol, "changed": len(deltas), "by_class": dict(sorted(by.items())),
            "features": len(set(a.feats) | set(b.feats)), "artefacts": list(artefacts), "margin_m": margin}


def raise_if_violated(res: dict):
    if not res["ok"]:
        v = res["violations"][0]
        raise OpsError("OPS_TERRAIN_NEIGHBOUR_CHANGED", f"{v['message']} ({len(res['violations'])} violation(s); fail closed, no override)",
                       None, [{"code": x["code"], "op": None, "message": x["message"]} for x in res["violations"]])
