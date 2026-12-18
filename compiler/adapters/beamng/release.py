"""Read one released build into a neutral, engine-free model (DESIGN.md sections 2-3).

Only released product files are read; binary products are decoded by compiler/product_formats.py. The ONE axis
conversion of this adapter lives here: glTF (x, y, z) = ENU (e, u, -n)  ->  ENU = (x, -z, y).
"""
from __future__ import annotations

import json
import struct
from pathlib import Path

import numpy as np

from compiler import canon
from compiler import product_formats as pf
from compiler.coordinates import LocalFrame

GLTF_COMPONENT = {5126: ("<f4", 4), 5125: ("<u4", 4), 5123: ("<u2", 2), 5121: ("u1", 1)}
GLTF_WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


class ReleaseError(ValueError):
    pass


def read_glb(path) -> tuple:
    """(json dict, binary chunk) of a GLB 2.0 file; fails closed on a malformed container."""
    d = Path(path).read_bytes()
    if len(d) < 20 or d[:4] != b"glTF":
        raise ReleaseError(f"{path}: not a GLB file")
    magic, ver, total = struct.unpack_from("<4sII", d, 0)
    if ver != 2 or total != len(d):
        raise ReleaseError(f"{path}: GLB version/length mismatch")
    jl, jt = struct.unpack_from("<I4s", d, 12)
    if jt != b"JSON":
        raise ReleaseError(f"{path}: first chunk is not JSON")
    g = json.loads(d[20:20 + jl])
    o = 20 + jl
    binary = b""
    if o < len(d):
        bl, bt = struct.unpack_from("<I4s", d, o)
        if bt != b"BIN\x00":
            raise ReleaseError(f"{path}: second chunk is not BIN")
        binary = d[o + 8:o + 8 + bl]
    return g, binary


def accessor(g, binary, i) -> np.ndarray:
    a = g["accessors"][i]
    v = g["bufferViews"][a["bufferView"]]
    dt, size = GLTF_COMPONENT[a["componentType"]]
    w = GLTF_WIDTH[a["type"]]
    off = v.get("byteOffset", 0) + a.get("byteOffset", 0)
    stride = v.get("byteStride", 0)
    if stride and stride != size * w:
        raise ReleaseError("interleaved glTF buffers are not supported")
    arr = np.frombuffer(binary, dt, a["count"] * w, off).astype(np.float64 if dt == "<f4" else np.int64)
    return arr.reshape(-1, w) if w > 1 else arr


def gl_to_enu(p) -> np.ndarray:
    p = np.asarray(p, np.float64)
    return np.stack([p[:, 0], -p[:, 2], p[:, 1]], axis=1)


def _frame_of(record) -> LocalFrame:
    return LocalFrame.from_record(record)


def _city_absence(directory):
    """A whole omitted M3-V group requires the digest-bound city declaration."""
    path = directory / "manifest.json"
    if not path.is_file():
        return False
    manifest = json.loads(path.read_bytes())
    cfg = manifest.get("config", {})
    params = cfg.get("params", {})
    if "city_m3v_absence" not in params:
        return False
    from compiler import build, city_release
    checked = build.verify_release(directory)
    if checked["status"] != "OK" or checked["manifest"] != manifest:
        raise ReleaseError("unverified city release")
    names = [i["name"] for i in manifest["inputs"]]
    if (manifest["region"] != cfg["region"]
            or not city_release.declared(cfg["region"], cfg["profile"], params, names)
            or set(cfg["declarations"]) != set(names)
            or set(manifest["products"]) != set(build.RELEASE_FILES)):
        raise ReleaseError("invalid or contradictory city M3-V absence")
    return True


class Release:
    """Decoded products of one release directory. All coordinates are release-frame ENU metres (float64)."""

    def __init__(self, rel_dir):
        self.dir = Path(rel_dir)
        absent = _city_absence(self.dir)
        required = ("visual.glb", "collision.o3col")
        if not absent:
            required += ("materials.json", "instances.arrow", "assets.glb")
        for f in required:
            if not (self.dir / f).is_file():
                raise ReleaseError(f"{self.dir}: missing released product {f}")
        self.collision = pf.read_o3col((self.dir / "collision.o3col").read_bytes())
        if self.collision["version"] != 2:
            raise ReleaseError("collision.o3col v1 is not supported by this adapter")
        self.frame = _frame_of(self.collision["header"]["frame_record"])
        self.frame_digest = self.frame.digest
        self.glb, self.glb_bin = read_glb(self.dir / "visual.glb")
        vf = self.glb["asset"].get("extras", {}).get("o3e_frame")
        if vf is None or canon.digest_obj(vf) != self.frame_digest:
            raise ReleaseError("visual.glb frame differs from collision.o3col frame")
        if absent:
            from compiler.real.materials import materials_doc
            features = pf.read_features(self.dir)
            if any("asset_id" in dict(f["attributes"]) for f in features):
                raise ReleaseError("city release references an absent asset")
            self.materials = json.loads(materials_doc(features))
            self.instances = {"rows": [], "assets": [], "frame_record": vf}
            self.assets_glb, self.assets_bin = {"meshes": []}, b""
        else:
            self.materials = json.loads((self.dir / "materials.json").read_text())
            self.instances = pf.read_instances_arrow((self.dir / "instances.arrow").read_bytes())
            if canon.digest_obj(self.instances["frame_record"]) != self.frame_digest:
                raise ReleaseError("instances.arrow frame differs from collision.o3col frame")
            self.assets_glb, self.assets_bin = read_glb(self.dir / "assets.glb")
        mk = self.dir / "markings.json"
        self.markings = json.loads(mk.read_text()) if mk.is_file() else None
        if self.markings is not None and self.markings.get("frame") != self.frame_digest:
            raise ReleaseError("markings.json frame differs from collision.o3col frame")
        self.material_of = {r[0]: r[1] for r in self.materials["assignments"]}
        self.material_defs = {m["id"]: m for m in self.materials["materials"]}

    # ---- collision (authority for every collidable triangle, invariant I1) ------------------------------------------
    def collision_soup(self):
        """(V (n,3) ENU, T (m,3), physics (m,) str, feature_id (m,) str) of the released collision product."""
        col = self.collision
        V = pf.collision_enu(col, self.frame)
        surf = col["header"]["surfaces"]
        phys = np.array([s["physics_material"] for s in surf])
        fid = np.array([s["feature_id"] for s in surf])
        return V, col["T"], phys[col["S"]], fid[col["S"]]

    # ---- visual features --------------------------------------------------------------------------------------------
    def visual_meshes(self, skip_feature_ids=()):
        """Yield dict(feature_id, class, material (o3e material id), glb_material, P (n,3) ENU, T (m,3), N or None)
        for every TRIANGLE node of visual.glb (line nodes are not rendered by this adapter)."""
        g, b = self.glb, self.glb_bin
        skip = set(skip_feature_ids)
        for node in g["nodes"]:
            ex = node.get("extras", {})
            fid = ex.get("feature_id")
            if fid in skip:
                continue
            for prim in g["meshes"][node["mesh"]]["primitives"]:
                if prim.get("mode", 4) != 4:
                    continue
                P = gl_to_enu(accessor(g, b, prim["attributes"]["POSITION"]))
                T = accessor(g, b, prim["indices"]).reshape(-1, 3)
                N = gl_to_enu(accessor(g, b, prim["attributes"]["NORMAL"])) if "NORMAL" in prim["attributes"] else None
                glb_mat = g["materials"][prim["material"]]["name"] if "material" in prim else ""
                yield {"feature_id": fid, "class": ex.get("class", ""),
                       "material": self.material_of.get(fid, "o3e.glb." + glb_mat), "glb_material": glb_mat,
                       "P": P, "T": T, "N": N}

    # ---- instances (assets.glb x instances.arrow) -------------------------------------------------------------------
    def asset_meshes(self):
        """{asset_id: [(material name, P (n,3) asset-local ENU, T, N)]}"""
        g, b = self.assets_glb, self.assets_bin
        out = {}
        for mesh in g["meshes"]:
            parts = []
            for prim in mesh["primitives"]:
                P = gl_to_enu(accessor(g, b, prim["attributes"]["POSITION"]))
                T = accessor(g, b, prim["indices"]).reshape(-1, 3)
                N = gl_to_enu(accessor(g, b, prim["attributes"]["NORMAL"])) if "NORMAL" in prim["attributes"] else None
                parts.append((g["materials"][prim["material"]]["name"], P, T, N))
            out[mesh["name"]] = parts
        return out

    def instance_meshes(self):
        """Yield dict(feature_id, class, material, P, T, N) per instance part, placed in ENU: asset-local scaled per
        axis (scale_ppm on asset x, y, z), rotated by yaw about up, translated to the anchor."""
        assets = self.asset_meshes()
        rows = self.instances["rows"]
        if not rows:
            return
        anchors = self.frame.ecef_q_to_local(np.array([r["anchor_q"] for r in rows], np.int64))
        for r, a in zip(rows, anchors):
            if r["asset_id"] not in assets:
                raise ReleaseError(f"instance {r['feature_id']}: asset {r['asset_id']} not in assets.glb")
            s = np.array(r["scale_ppm"], np.float64) / 1e6
            # yaw convention: compiler/real/assets/instances.py rotates asset +x towards +y by yaw (counter-clockwise
            # seen from above), milli-degrees (DEDUCED from the product schema; not re-derived here)
            th = np.deg2rad(r["yaw_mdeg"] / 1000.0)
            c, sn = np.cos(th), np.sin(th)
            for mat, P, T, N in assets[r["asset_id"]]:
                Q = P * s
                Q = np.stack([c * Q[:, 0] - sn * Q[:, 1], sn * Q[:, 0] + c * Q[:, 1], Q[:, 2]], axis=1) + a
                NN = None
                if N is not None:
                    M = N / np.where(s == 0, 1, s)           # normals transform by inverse scale
                    M = np.stack([c * M[:, 0] - sn * M[:, 1], sn * M[:, 0] + c * M[:, 1], M[:, 2]], axis=1)
                    NN = M / np.maximum(np.linalg.norm(M, axis=1)[:, None], 1e-12)
                yield {"feature_id": r["feature_id"], "class": r["class"], "material": mat, "P": Q, "T": T, "N": NN}

    def instance_feature_ids(self):
        return {r["feature_id"] for r in self.instances["rows"]}

    # ---- markings (visual only) -------------------------------------------------------------------------------------
    def marking_runs(self):
        """Yield (marking_id, colour_class, width_m, run (n,3) ENU) for every delivered marking piece run."""
        if not self.markings:
            return
        origin = np.array(self.markings["frame_record"]["origin_q"], np.int64)
        for m in self.markings["markings"]:
            w = m.get("width_mm")
            if not w or m.get("geometry_kind") != "line":
                continue
            for piece in m.get("pieces", []):
                for run in piece.get("runs_q", []):
                    q = np.asarray(run, np.int64).reshape(-1, 3) + origin
                    if len(q) >= 2:
                        yield m["marking_id"], m.get("colour_class", "white"), w / 1000.0, self.frame.ecef_q_to_local(q)

    def marking_symbols(self):
        """Yield (marking_id, colour_class, outline (n,3) ENU) for every delivered closed symbol outline (lane arrows;
        geometry_kind "symbol"). Used only by `--road-look` (ROAD-1); marking_runs is unchanged."""
        if not self.markings:
            return
        origin = np.array(self.markings["frame_record"]["origin_q"], np.int64)
        for m in self.markings["markings"]:
            if m.get("geometry_kind") != "symbol":
                continue
            for piece in m.get("pieces", []):
                for run in piece.get("runs_q", []):
                    q = np.asarray(run, np.int64).reshape(-1, 3) + origin
                    yield m["marking_id"], m.get("colour_class", "white"), self.frame.ecef_q_to_local(q)

    def features(self):
        return pf.find_features(self.dir)[1]
