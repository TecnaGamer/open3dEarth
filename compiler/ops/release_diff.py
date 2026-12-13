"""TERRAIN-1/3/5 (research/places/terrain1/REDESIGN.md, Invariant E): the exactness gate over RELEASED artefacts.

Invariant E: the released bytes differ from the layer-free release only in the z of ground-class vertices inside the stroke reach (and the
compiler-declared height-derived metadata of features that own such a vertex); EVERY non-ground feature is bit-identical (no allowed set, no hop).
(TERRAIN-3 wording kept below where still true.)

Original L text: every compiled feature whose geometry is not within the stroke influence of the sculpt is bit-identical, in the released
bytes, to the layer-free release. It is checked by observation, never derived: the decoders read ONLY the released files of two builds
(B0 layer-free, B1 sculpted) and map EVERY record of every product to exactly one feature `(class, key)`:

  features.arrow     one row per feature; (class, key) and feature_id unique, else refused
  visual.glb         one node per drawn feature; ONLY the supported structure (one scene, flat root nodes, name/mesh/extras + the four
                     transform fields, one mesh per node, no sparse accessors, no extensions); node extras identify (class, key); every node
                     must name a feature (orphans refused) and be unique; node transforms, extras, materials, primitive modes, attribute
                     arrays and indices are all compared
  collision.o3col    one surface per feature with triangles (presence rule checked in each build); surface metadata (physics_material, kind,
                     class) and per-triangle vertex coordinates compared; header (frame, schema) compared
  instances.arrow    one row per instanced feature; asset index, frame, every row field compared (the anchor separately, for localisation)
  manifest           the frame record of the release; every product's own frame must equal it

The feature_id is NOT part of any comparison (a build's ids come from its ledger; the baseline has its own ledger history): identity is the
source key, and each product is mapped to features through its OWN build's id table.

Localisation is per artefact and uses BOTH endpoints of every moved vertex (position in B0 and in B1), so a near change in one artefact can
never mask a far change in another. Non-localisable differences (metadata, topology, transform, an index buffer, a header) make the whole
feature "changed everywhere": a ground class must then lie wholly in the allowed set; any other class is simply a violation (sculpt.locality_violations).
Ground classes must additionally be Z-ONLY in every artefact; terrain tiles must not open a crack along a seam that was closed in B0.

The allowed set is `sculpt.locality_violations` (shared with the scene-level twin in merge.py). The verdict is computed by `verify`, which
the compile calls on the STAGED products before CURRENT advances. Fail closed: any decoder failure or unsupported structure is a violation
(OPS_TERRAIN_NEIGHBOUR_CHANGED naming the artefact); there is no override."""
from __future__ import annotations

import hashlib
import json
import struct
from pathlib import Path

import numpy as np

from .. import canon, product_formats as pf
from . import sculpt as SC
from ..real import terrain as T
from .schema import OpsError

ARTEFACTS = ("features", "glb", "collision", "instances")
CODE = "OPS_TERRAIN_NEIGHBOUR_CHANGED"
GLB_TOL_M = 5e-4                       # float32 positions in the viewer file: a ground vertex may differ in the horizontal by float rounding only
BOUNDARY_SLACK_M = 0.01                # the allowed set is shrunk by this much (converter float error + tessellation): a vertex ON the boundary is refused
_GLB_TOP = {"asset", "scene", "scenes", "nodes", "meshes", "materials", "accessors", "bufferViews", "buffers"}
_NODE_KEYS = {"name", "mesh", "extras", "translation", "rotation", "scale", "matrix"}
_PRIM_KEYS = {"attributes", "indices", "material", "mode"}
_VIEW_KEYS = {"buffer", "byteOffset", "byteLength", "target"}
_ACC_KEYS = {"bufferView", "byteOffset", "componentType", "type", "count", "min", "max"}
_DT = {5126: np.float32, 5125: np.uint32, 5123: np.uint16, 5121: np.uint8}
_NC = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def _fail(rel: Path, what: str):
    raise OpsError(CODE, f"{rel.name[:12]}: {what}", None) from None


def _digest(o) -> str:
    return canon.digest_obj(o)


def _jdigest(o) -> str:
    """digest of a JSON value that may hold floats (glTF): sorted keys, fixed separators, shortest-repr floats (the writer's own encoding)"""
    return hashlib.sha256(json.dumps(o, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")).hexdigest()


# ---- visual.glb ----------------------------------------------------------------------------------------------------------------
def decode_glb(data: bytes) -> dict:
    """-> {"global": digest of asset + materials, "frame": digest of asset.extras.o3e_frame, "nodes": {(class, key): record}}; raises ValueError on
    anything outside the supported structure (the writer's own: products_real.visual_glb)"""
    if len(data) < 28 or data[:4] != b"glTF" or struct.unpack("<I", data[4:8])[0] != 2:
        raise ValueError("not a GLB 2 container")
    if struct.unpack("<I", data[8:12])[0] != len(data):
        raise ValueError("GLB length field does not match the file")
    ln, typ = struct.unpack("<I4s", data[12:20])
    if typ != b"JSON" or 20 + ln + 8 > len(data):
        raise ValueError("GLB JSON chunk")
    j = json.loads(data[20:20 + ln])
    off = 20 + ln
    bl, typ2 = struct.unpack("<I4s", data[off:off + 8])
    blob = data[off + 8:off + 8 + bl]
    if typ2 != b"BIN\x00" or len(blob) != bl or off + 8 + bl != len(data):
        raise ValueError("GLB binary chunk (truncated, wrong type or trailing bytes)")
    if not isinstance(j, dict) or set(j) - _GLB_TOP:
        raise ValueError(f"unsupported GLB top-level keys {sorted(set(j) - _GLB_TOP)}")
    nodes, meshes = j.get("nodes", []), j.get("meshes", [])
    scenes = j.get("scenes", [])
    if j.get("scene", 0) != 0 or len(scenes) != 1 or set(scenes[0]) - {"nodes"} or sorted(scenes[0].get("nodes", [])) != list(range(len(nodes))):
        raise ValueError("the GLB must have one scene that lists every node exactly once (flat structure)")
    accessors, views = j.get("accessors", []), j.get("bufferViews", [])
    if len(j.get("buffers", [])) != 1 or j["buffers"][0].get("byteLength") != bl:
        raise ValueError("the GLB must have exactly one buffer of the binary chunk's size")

    def acc(i):
        a = accessors[i]
        if set(a) - _ACC_KEYS or "sparse" in a or a["componentType"] not in _DT or a["type"] not in _NC:
            raise ValueError("unsupported accessor")
        bv = views[a["bufferView"]]
        if set(bv) - _VIEW_KEYS or bv.get("buffer", 0) != 0 or "byteLength" not in bv:
            raise ValueError("unsupported bufferView (byteStride / other buffer / unknown key: only tightly packed views of buffer 0)")
        dt = np.dtype(_DT[a["componentType"]]).newbyteorder("<")
        n = a["count"] * _NC[a["type"]]
        start = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
        if start < 0 or start + n * dt.itemsize > bl or start + n * dt.itemsize > bv.get("byteOffset", 0) + bv["byteLength"]:
            raise ValueError("accessor leaves its buffer view")
        arr = np.frombuffer(blob, dt, n, start).reshape(a["count"], _NC[a["type"]])
        meta = {k: a[k] for k in ("componentType", "type", "count", "min", "max") if k in a}
        return arr, meta

    used_mesh = set()
    out = {}
    for nd in nodes:
        if set(nd) - _NODE_KEYS or "mesh" not in nd:
            raise ValueError("unsupported node (children, skin, camera, extension or no mesh)")
        ex = nd.get("extras")
        if not isinstance(ex, dict) or not isinstance(ex.get("class"), str) or not isinstance(ex.get("key"), str):
            raise ValueError("a GLB node does not name its feature (extras.class / extras.key)")
        if nd["mesh"] in used_mesh:
            raise ValueError("two nodes share one mesh")
        used_mesh.add(nd["mesh"])
        ms = meshes[nd["mesh"]]
        if set(ms) - {"name", "primitives"}:
            raise ValueError("unsupported mesh keys")
        prims = []
        for p in ms["primitives"]:
            if set(p) - _PRIM_KEYS:
                raise ValueError("unsupported primitive keys (targets / extensions)")
            attrs = {}
            for k in sorted(p["attributes"]):
                arr, meta = acc(p["attributes"][k])
                attrs[k] = (arr, meta)
            idx = acc(p["indices"]) if "indices" in p else None
            mat = j["materials"][p["material"]] if p.get("material") is not None else None
            prims.append({"mode": p.get("mode", 4), "material": _jdigest(mat), "attrs": attrs, "idx": idx})
        key = (ex["class"], ex["key"])
        if key in out:
            raise ValueError(f"duplicate GLB node for {key[0]} {key[1]}")
        out[key] = {"xf": _jdigest({k: nd[k] for k in ("translation", "rotation", "scale", "matrix") if k in nd}),
                    "extras": _jdigest({k: v for k, v in ex.items() if k != "feature_id"}), "feature_id": ex.get("feature_id"),
                    "prims": prims}
    asset = j.get("asset", {})
    return {"global": _jdigest({"asset": {k: v for k, v in asset.items() if k != "generator"}, "materials": j.get("materials", [])}),
            "frame": _digest((asset.get("extras") or {}).get("o3e_frame")), "nodes": out}


def _glb_xy(prim) -> np.ndarray:
    """horizontal (east, north) metres of a primitive's POSITION accessor (glTF (x, y, z) = ENU (e, u, -n))"""
    if "POSITION" not in prim["attrs"]:
        return np.zeros((0, 2))
    p = prim["attrs"]["POSITION"][0].astype(np.float64)
    return np.column_stack([p[:, 0], -p[:, 2]]) if len(p) else np.zeros((0, 2))


def _glb_diff(na, nb):
    """-> (differs, moved_xy, all_xy, horizontal_move_m or None). Per-vertex localisation (both endpoints) when the two nodes have one
    structure (same transform, extras, primitives, modes, materials, attribute sets, counts, indices); any other difference is not
    localisable: the whole node (every vertex of both builds) is the changed set and the horizontal move is None."""
    xa = np.concatenate([_glb_xy(p) for p in na["prims"]]) if na["prims"] else np.zeros((0, 2))
    xb = np.concatenate([_glb_xy(p) for p in nb["prims"]]) if nb["prims"] else np.zeros((0, 2))
    allxy = np.concatenate([xa, xb])
    whole = (True, allxy, allxy, None)
    if na["xf"] != nb["xf"] or na["extras"] != nb["extras"] or len(na["prims"]) != len(nb["prims"]):
        return whole
    moved, hmove, differs = [], 0.0, False
    for pa, pb in zip(na["prims"], nb["prims"]):
        if pa["mode"] != pb["mode"] or pa["material"] != pb["material"] or set(pa["attrs"]) != set(pb["attrs"]) \
                or (pa["idx"] is None) != (pb["idx"] is None):
            return whole
        if pa["idx"] is not None and (pa["idx"][0].shape != pb["idx"][0].shape or pa["idx"][1] != pb["idx"][1]
                                      or not np.array_equal(pa["idx"][0], pb["idx"][0])):
            return whole
        if any(pa["attrs"][k][0].shape != pb["attrs"][k][0].shape for k in pa["attrs"]):
            return whole
        n = len(pa["attrs"]["POSITION"][0]) if "POSITION" in pa["attrs"] else 0
        vdiff = np.zeros(n, bool)
        for k in pa["attrs"]:
            x, y = pa["attrs"][k][0], pb["attrs"][k][0]
            if len(x) != n:
                return whole                                      # an attribute that is not per vertex: not supported for localisation
            if not np.array_equal(x, y):
                vdiff |= (x.view(np.uint8).reshape(n, -1) != y.view(np.uint8).reshape(n, -1)).any(axis=1)
        meta_diff = any(pa["attrs"][k][1] != pb["attrs"][k][1] for k in pa["attrs"])
        if meta_diff and not vdiff.any():
            return whole                                          # accessor bounds changed with no vertex change
        if vdiff.any():
            differs = True
            xa_, xb_ = _glb_xy(pa), _glb_xy(pb)
            moved += [xa_[vdiff], xb_[vdiff]]
            hmove = max(hmove, float(np.abs(xb_[vdiff] - xa_[vdiff]).max()))
    return differs, (np.concatenate(moved) if moved else np.zeros((0, 2))), allxy, hmove


# ---- one release ----------------------------------------------------------------------------------------------------------------


class Release:
    """one build's released artefacts decoded to canonical per-feature records; every record of every product has been mapped to exactly
    one feature through this build's own id table (duplicates and orphans are refused here)"""

    def __init__(self, rel_dir, artefacts=ARTEFACTS):
        rel = Path(rel_dir)
        self.dir = rel
        self.artefacts = tuple(artefacts)
        self.feats, self.glb, self.col, self.inst = {}, {}, {}, {}
        self.id_to_key = {}
        self.frames = {}
        self.col_meta = self.inst_meta = self.glb_meta = None
        try:
            man = json.loads((rel / "manifest.json").read_bytes())
            self.products = frozenset(man["products"])
            self.frames["manifest"] = _digest(man["frame"]["record"])
        except Exception as e:                                       # noqa: BLE001 fail closed
            _fail(rel, f"manifest.json cannot be read ({type(e).__name__})")
        try:
            fa = pf.read_features_arrow((rel / "features.arrow").read_bytes())
        except Exception as e:                                       # noqa: BLE001
            _fail(rel, f"features.arrow cannot be decoded ({type(e).__name__})")
        from ..coordinates import LocalFrame
        self.frame_digest = fa["meta"]["o3e.frame"]
        self.frame = LocalFrame.from_record(fa["frame_record"])
        self.frames["features"] = _digest(fa["frame_record"])
        for f in fa["features"]:
            if not f["external_keys"]:
                _fail(rel, f"a {f['class']} feature has no source key (identity is the source key)")
            key = (f["class"], f["external_keys"][0][1])
            if key in self.feats or f["feature_id"] in self.id_to_key:
                _fail(rel, f"features.arrow: duplicate feature {key[0]} {key[1]}")
            q = f["positions_q"]
            enu = self.frame.ecef_q_to_local(q) if len(q) else np.zeros((0, 3))
            # Invariant E: a NON-ground feature is compared whole (every field, attributes, assertions, observation ids). A GROUND feature
            # additionally splits out the fields that legitimately follow its moved vertices: observation ids (a digest of the geometry),
            # assertion KINDS (names stay in meta) and the compiler-declared height-derived attributes (terrain.HEIGHT_DERIVED, integer valued).
            ground = key[0] in SC.GROUND_CLASSES
            hd, attrs = {}, []
            for a in f["attributes"]:
                v = a[1]
                if ground and a[0] in T.HEIGHT_DERIVED and isinstance(v, int) and not isinstance(v, bool):
                    hd[a[0]] = v
                else:
                    attrs.append(a)
            skip = ("feature_id", "positions_q", "triangles") + (("observations", "assertions", "attributes") if ground else ())
            meta = {k: v for k, v in f.items() if k not in skip}
            meta["attributes"] = attrs
            if ground:
                meta["assertion_names"] = [a[0] for a in f["assertions"]]
                meta["n_observations"] = len(f["observations"])
            self.feats[key] = {"id": f["feature_id"], "meta": _digest(meta), "assert": _digest(f["assertions"]) if ground else "",
                               "obs": _digest(f["observations"]) if ground else "", "hd": hd, "q": q, "tris": f["triangles"], "enu": enu,
                               "attrs": dict((a[0], a[1]) for a in f["attributes"])}
            self.id_to_key[f["feature_id"]] = key
        if "glb" in artefacts:
            try:
                g = decode_glb((rel / "visual.glb").read_bytes())
            except Exception as e:                                   # noqa: BLE001
                _fail(rel, f"visual.glb cannot be decoded ({type(e).__name__}: {e})")
            orphans = sorted(set(g["nodes"]) - set(self.feats))
            if orphans:
                _fail(rel, f"visual.glb has a node for {orphans[0][0]} {orphans[0][1]} that is no feature (orphan)")
            for k, nd in g["nodes"].items():
                if nd["feature_id"] != self.feats[k]["id"]:
                    _fail(rel, f"visual.glb: the node of {k[0]} {k[1]} carries feature_id {nd['feature_id']!r}, features.arrow says {self.feats[k]['id']!r}")
            self.glb, self.glb_meta = g["nodes"], g["global"]
            self.frames["glb"] = g["frame"]
        if "collision" in artefacts:
            try:
                c = pf.read_o3col((rel / "collision.o3col").read_bytes())
            except Exception as e:                                   # noqa: BLE001
                _fail(rel, f"collision.o3col cannot be decoded ({type(e).__name__})")
            h = c["header"]
            if c["version"] != 2:
                _fail(rel, "collision.o3col: only o3col@2 is supported")
            self.frames["collision"] = _digest(h["frame_record"])
            self.col_meta = _digest({k: v for k, v in h.items() if k not in ("surfaces", "n_vertices", "n_triangles", "n_surfaces")})
            seen = set()
            for i, s in enumerate(h["surfaces"]):
                fid = s["feature_id"]
                if fid in seen or fid not in self.id_to_key:
                    _fail(rel, "collision.o3col: " + ("duplicate surface" if fid in seen else "a surface belongs to no feature (orphan)"))
                seen.add(fid)
                key = self.id_to_key[fid]
                t = c["T"][c["S"] == i]
                tri_q = c["q"][t] if len(t) else np.zeros((0, 3, 3), np.int64)
                self.col[key] = {"meta": _digest({k: v for k, v in s.items() if k not in ("feature_id", "index")}), "tri_q": tri_q}
            want = {k for k, f in self.feats.items() if len(f["tris"])}
            if set(self.col) != want:
                _fail(rel, "collision.o3col: the surfaces are not exactly the features that have triangles")
        if "instances" in artefacts:
            try:
                ia = pf.read_instances_arrow((rel / "instances.arrow").read_bytes())
            except Exception as e:                                   # noqa: BLE001
                _fail(rel, f"instances.arrow cannot be decoded ({type(e).__name__})")
            self.frames["instances"] = _digest(ia["frame_record"])
            self.inst_meta = _digest({"assets": ia["assets"], "frame": ia["frame_record"]})
            for r in ia["rows"]:
                fid = r["feature_id"]
                if fid not in self.id_to_key:
                    _fail(rel, "instances.arrow: a row belongs to no feature (orphan)")
                key = self.id_to_key[fid]
                if key in self.inst:
                    _fail(rel, "instances.arrow: duplicate row for one feature")
                fe = self.feats[key]
                known = {a.get("asset_id") for a in ia["assets"]}
                at = fe["attrs"]
                if r["class"] != key[0] or r["asset_id"] not in known or at.get("asset_id") != r["asset_id"]:
                    _fail(rel, f"instances.arrow: the row of {key[0]} {key[1]} does not match its feature (class / asset_id eligibility)")
                if [at.get("anchor_qx"), at.get("anchor_qy"), at.get("anchor_qz")] != [int(v) for v in r["anchor_q"]]:
                    _fail(rel, f"instances.arrow: the anchor of {key[0]} {key[1]} is not the feature's anchor attribute")
                self.inst[key] = {"meta": _digest({k: v for k, v in r.items() if k not in ("feature_id", "anchor_q")}),
                                  "anchor": np.asarray(r["anchor_q"], np.int64), "xyz": self.frame.ecef_q_to_local(np.asarray([r["anchor_q"]], np.int64))}
            want = {k for k, f in self.feats.items() if "asset_id" in f["attrs"]}
            if set(self.inst) != want:
                _fail(rel, "instances.arrow: the rows are not exactly the features that carry an asset_id")


# ---- diff ------------------------------------------------------------------------------------------------------------------------
def _col_diff(ca, cb, fa, fb):
    """-> (differs, moved_xy, hmove)"""
    differs = ca["meta"] != cb["meta"]
    ta, tb = ca["tri_q"], cb["tri_q"]
    if ta.shape != tb.shape:
        return True, np.concatenate([fa.frame_enu(ta), fb.frame_enu(tb)]), None
    bad = (ta != tb).any(axis=(1, 2))
    if differs and not bad.any():
        return True, np.concatenate([fa.frame_enu(ta), fb.frame_enu(tb)]), 0.0
    if not bad.any():
        return False, np.zeros((0, 2)), 0.0
    ea, eb = fa.frame_enu(ta[bad]), fb.frame_enu(tb[bad])
    moved = np.concatenate([ea, eb]) if not differs else np.concatenate([fa.frame_enu(ta), fb.frame_enu(tb)])
    return True, moved, float(np.abs(ea - eb).max()) if len(ea) == len(eb) and len(ea) else None


def _frame_enu_z(self, q):
    return float(self.frame.ecef_q_to_local(np.asarray(q, np.int64).reshape(1, 3))[0, 2])


Release.frame_enu_z = _frame_enu_z


def _frame_enu(self, tri_q):
    q = np.asarray(tri_q, np.int64).reshape(-1, 3)
    return self.frame.ecef_q_to_local(q)[:, :2] if len(q) else np.zeros((0, 2))


Release.frame_enu = _frame_enu


def diff(a: Release, b: Release, artefacts=ARTEFACTS) -> list:
    """-> [sculpt.FeatureDelta] for every feature that is present in one build only or differs in any compared artefact. Also records, on
    each delta, `hmove` (largest horizontal move per artefact, metres) for the z-only rule."""
    out = []
    for key in sorted(set(a.feats) | set(b.feats), key=lambda k: (str(k[0]), str(k[1]))):
        fa, fb = a.feats.get(key), b.feats.get(key)
        if fa is None or fb is None:
            xy = (fa or fb)["enu"][:, :2]
            out.append(SC.FeatureDelta(key[0], key[1], fa is not None, fb is not None, True, True, xy, xy, ("features",)))
            continue
        arts, moved = [], []
        allxy = np.concatenate([fa["enu"][:, :2], fb["enu"][:, :2]])
        h = {}
        topo = fa["q"].shape != fb["q"].shape or not np.array_equal(fa["tris"], fb["tris"])
        if "features" in artefacts:
            vmoved = (not topo) and bool((fa["q"] != fb["q"]).any())
            kdiff = fa["assert"] != fb["assert"] or fa["obs"] != fb["obs"] or fa["hd"] != fb["hd"]
            if fa["meta"] != fb["meta"] or kdiff or topo or vmoved:
                arts.append("features")
                # the fields of a GROUND feature that follow its moved vertices (assertion kinds, observation ids, declared height-derived
                # attributes: see metadata_violations) are only localisable through a moved vertex; every other field difference is not
                # localisable: the whole feature is then the changed set
                if topo or fa["meta"] != fb["meta"] or (kdiff and not vmoved):
                    moved.append(allxy)
                    h["features"] = None if topo else 0.0
                else:
                    m = (fa["q"] != fb["q"]).any(axis=1)                       # both endpoints of every moved vertex
                    moved += [fa["enu"][m, :2], fb["enu"][m, :2]]
                    h["features"] = float(np.abs(fb["enu"][m, :2] - fa["enu"][m, :2]).max()) if m.any() else 0.0
        if "glb" in artefacts:
            ga, gb = a.glb.get(key), b.glb.get(key)
            if (ga is None) != (gb is None):
                arts.append("glb")
                moved.append(allxy)
                h["glb"] = None
            elif ga is not None:
                d, mxy, axy, hm = _glb_diff(ga, gb)
                if d:
                    arts.append("glb")
                    moved.append(mxy)
                    h["glb"] = hm
        if "collision" in artefacts:
            ca, cb = a.col.get(key), b.col.get(key)
            if (ca is None) != (cb is None):
                arts.append("collision")
                moved.append(allxy)
                h["collision"] = None
            elif ca is not None:
                d, mxy, hm = _col_diff(ca, cb, a, b)
                if d:
                    arts.append("collision")
                    moved.append(mxy)
                    h["collision"] = hm
        if "instances" in artefacts:
            ia, ib = a.inst.get(key), b.inst.get(key)
            if (ia is None) != (ib is None):
                arts.append("instances")
                moved.append(allxy)
                h["instances"] = None
            elif ia is not None and (ia["meta"] != ib["meta"] or not np.array_equal(ia["anchor"], ib["anchor"])):
                arts.append("instances")
                if ia["meta"] != ib["meta"]:
                    moved.append(allxy)
                    h["instances"] = None
                else:
                    moved += [ia["xyz"][:, :2], ib["xyz"][:, :2]]
                    h["instances"] = float(np.abs(ib["xyz"][:, :2] - ia["xyz"][:, :2]).max())
        if not arts:
            continue
        mv = np.concatenate(moved) if moved else np.zeros((0, 2))
        d = SC.FeatureDelta(key[0], key[1], True, True, True, topo, mv, allxy, arts)
        d.hmove = h
        out.append(d)
    return out


def z_only_violations(a: Release, b: Release, deltas=None, ground=SC.GROUND_CLASSES) -> list:
    """ground classes: same vertex count and indices, every moved vertex's horizontal move <= 0.1 mm (ENU) in the features, collision AND
    visual artefacts (the viewer file is float32: GLB_TOL_M), unmoved vertices unchanged"""
    out = []
    for key in sorted(set(a.feats) & set(b.feats), key=lambda k: (str(k[0]), str(k[1]))):
        if key[0] not in ground:
            continue
        fa, fb = a.feats[key], b.feats[key]
        if fa["q"].shape != fb["q"].shape or not np.array_equal(fa["tris"], fb["tris"]):
            out.append({"code": CODE, "feature": key,
                        "message": f"{key[0]} {key[1]} changed its vertex count or triangles (a ground class may only move in height)"})
            continue
        if len(fa["q"]):
            d = np.abs(fb["enu"][:, :2] - fa["enu"][:, :2]).max(axis=1)
            moved = (fa["q"] != fb["q"]).any(axis=1)
            if (d[moved] > SC.Z_ONLY_TOL_M).any():
                out.append({"code": CODE, "feature": key,
                            "message": f"{key[0]} {key[1]} moved horizontally by {float(d.max()) * 1000:.3f} mm (> {SC.Z_ONLY_TOL_M * 1000:.1f} mm; ground classes are z-only)"})
        for art, tol in (("glb", GLB_TOL_M), ("collision", SC.Z_ONLY_TOL_M)):
            if art not in a.artefacts or art not in b.artefacts:
                continue
            ga = (a.glb if art == "glb" else a.col).get(key)
            gb = (b.glb if art == "glb" else b.col).get(key)
            if (ga is None) != (gb is None):
                out.append({"code": CODE, "feature": key, "message": f"{key[0]} {key[1]} exists in the {art} of one build only"})
                continue
            if ga is None:
                continue
            if art == "glb":
                _, _, _, hm = _glb_diff(ga, gb)
            else:
                _, _, hm = _col_diff(ga, gb, a, b)
            if hm is None and (art == "glb" or ga["tri_q"].shape != gb["tri_q"].shape):
                out.append({"code": CODE, "feature": key, "message": f"{key[0]} {key[1]} changed its {art} structure (a ground class may only move in height)"})
            elif hm is not None and hm > tol:
                out.append({"code": CODE, "feature": key,
                            "message": f"{key[0]} {key[1]} moved horizontally by {hm * 1000:.3f} mm in {art} (> {tol * 1000:.1f} mm; ground classes are z-only)"})
    return out


def metadata_violations(a: Release, b: Release) -> list:
    """the closed whitelist of Invariant E for GROUND features: assertion kinds, observation ids and the compiler-declared height-derived
    attributes may differ only on a feature that owns a moved vertex (same vertex count / indices), the declared attribute names must be the same set
    in both builds, and each change must obey the bound its declared rule implies (terrain.HEIGHT_DERIVED): share -> ceil(1000*m/n) + 1,
    max -> D + 1 mm (m moved vertices, n vertices, D the largest vertical move of the feature's vertices in mm)."""
    out = []
    for key in sorted(set(a.feats) & set(b.feats), key=lambda k: (str(k[0]), str(k[1]))):
        if key[0] not in SC.GROUND_CLASSES:
            continue
        fa, fb = a.feats[key], b.feats[key]
        if fa["assert"] == fb["assert"] and fa["obs"] == fb["obs"] and fa["hd"] == fb["hd"]:
            continue
        same_shape = fa["q"].shape == fb["q"].shape and np.array_equal(fa["tris"], fb["tris"])
        moved = (fa["q"] != fb["q"]).any(axis=1) if same_shape and len(fa["q"]) else np.zeros(0, bool)
        if not moved.any():
            out.append({"code": CODE, "feature": key,
                        "message": f"{key[0]} {key[1]} changed its assertions / observations / height-derived attributes without a moved vertex"})
            continue
        if set(fa["hd"]) != set(fb["hd"]):
            out.append({"code": CODE, "feature": key, "message": f"{key[0]} {key[1]}: the set of height-derived attributes differs between the builds"})
            continue
        n, m = len(fa["q"]), int(moved.sum())
        dz_mm = int(np.ceil(np.abs(fb["enu"][moved, 2] - fa["enu"][moved, 2]).max() * 1000.0))
        for name in sorted(fa["hd"]):
            d = abs(fb["hd"][name] - fa["hd"][name])
            rule = T.HEIGHT_DERIVED[name]
            bound = -(-1000 * m // n) + 1 if rule == "share" else dz_mm + 1
            if d > bound:
                out.append({"code": CODE, "feature": key,
                            "message": f"{key[0]} {key[1]}: {name} changed by {d}, more than the {rule} bound {bound} that {m} moved vertices of {n} allow"})
    return out


def _seam_groups(rel: Release, art: str, classes) -> dict:
    """{(x, y) lattice key (micrometres): [(feature key, vertex slot), ...]} of the BASELINE: vertices of seam-class features that coincide in the
    horizontal. Slots index the artefact's own vertex array (features: vertex; glb: (primitive, vertex); collision: (triangle, corner)) so the
    sculpted build, whose ground topology is identical, is read at the same slots."""
    g = {}
    for k in sorted(rel.feats):
        if k[0] not in classes:
            continue
        if art == "features":
            xy = rel.feats[k]["enu"][:, :2]
            slots = [(i,) for i in range(len(xy))]
        elif art == "glb":
            nd = rel.glb.get(k)
            if nd is None:
                continue
            xy, slots = [], []
            for pi, p in enumerate(nd["prims"]):
                e = _glb_xy(p)
                xy.append(e)
                slots += [(pi, i) for i in range(len(e))]
            xy = np.concatenate(xy) if xy else np.zeros((0, 2))
        else:
            c = rel.col.get(k)
            if c is None or not len(c["tri_q"]):
                continue
            xy = rel.frame_enu(c["tri_q"])
            slots = [(t, j) for t in range(len(c["tri_q"])) for j in range(3)]
        for (u, v), sl in zip(np.round(np.asarray(xy) * 1e6).astype(np.int64).tolist(), slots):
            g.setdefault((u, v), []).append((k, sl))
    return g


def _z_at(rel: Release, art: str, k, sl):
    if art == "features":
        f = rel.feats[k]["enu"]
        return float(f[sl[0], 2]) if sl[0] < len(f) else None
    if art == "glb":
        nd = rel.glb.get(k)
        if nd is None or sl[0] >= len(nd["prims"]):
            return None
        p = nd["prims"][sl[0]]["attrs"].get("POSITION")
        return float(p[0][sl[1], 1]) if p is not None and sl[1] < len(p[0]) else None
    c = rel.col.get(k)
    if c is None or sl[0] >= len(c["tri_q"]):
        return None
    return float(rel.frame_enu_z(c["tri_q"][sl[0], sl[1]]))


def seam_violations(a: Release, b: Release, classes=("terrain",)) -> list:
    """tile seams, PER ARTEFACT (features, GLB, collision each): vertices of DIFFERENT seam-class features that coincide in the horizontal in the
    baseline and have ONE height there must still have one height in the sculpted build, in the same artefact (a sculpt may not open a crack in
    any of them). Ground topology is identical by the z-only rule, so the sculpted build is read at the baseline's vertex slots."""
    out = []
    for art in ("features", "glb", "collision"):
        if art not in a.artefacts or art not in b.artefacts:
            continue
        for xy, mem in sorted(_seam_groups(a, art, classes).items()):
            if len({k for k, _ in mem}) < 2:
                continue
            za = {_z_at(a, art, k, sl) for k, sl in mem}
            if len(za) > 1:
                continue                                              # not closed in the baseline: nothing to preserve
            zb = {_z_at(b, art, k, sl) for k, sl in mem}
            if len(zb) > 1:
                out.append({"code": CODE, "feature": sorted(mem)[0][0],
                            "message": f"a tile seam opened a crack in the {art} ({len({k for k, _ in mem})} tiles disagree on its height after the sculpt)"})
                break
    return out


def support_local(conv, frame, support, margin_m: float):
    """the sculpt support buffered by the margin MINUS the boundary slack, region metres -> the release's local ENU frame (every ring vertex
    through the build's own converter and frame; no rotation/convergence is assumed). The polygon is inscribed (never larger than the
    ideal buffer): a vertex on the boundary is refused."""
    import shapely
    poly = shapely.segmentize(shapely.buffer(support, max(margin_m - BOUNDARY_SLACK_M, 0.0), quad_segs=SC.QUAD_SEGS), 5.0)

    def tr(coords):
        c = np.asarray(coords, np.float64)
        q = conv.to_ecef_q(np.column_stack([c[:, 0], c[:, 1], np.zeros(len(c))]))
        return frame.ecef_q_to_local(q)[:, :2]

    parts = []
    for g in shapely.get_parts(poly):
        parts.append(shapely.Polygon(tr(g.exterior.coords), [tr(r.coords) for r in g.interiors]))
    return shapely.union_all(parts) if parts else shapely.Polygon()


def required_artefacts(a: Release, b: Release) -> tuple:
    """the artefacts a build pair must have, derived from BOTH builds' manifests: the three always-present products, plus instances iff either
    build produced instances.arrow (an asymmetric pair is a violation reported by `verify`)"""
    arts = ["features", "glb", "collision"]
    if "instances.arrow" in a.products | b.products:
        arts.append("instances")
    return tuple(arts)


def verify(rel_b0, rel_b1, conv, sculpt_ops: list, params: dict, artefacts=None) -> dict:
    """THE locality gate. rel_b0 / rel_b1: release directories (the baseline's and the STAGED products of the sculpted build, each with its
    manifest.json). `params`: the compile's pinned region params; the cell, and the reach of ground readers come from them, never from the caller.
    -> {"ok": bool, "violations": [...], "changed": n, "by_class": {...}, "margin_m": float}. Decoder failures raise OpsError."""
    from ..real import terrain as T
    cell_mm = int(params["drape_cell_mm"])
    extra_mm = T.sculpt_reach_mm(params)
    ma = json.loads((Path(rel_b0) / "manifest.json").read_bytes())
    mb = json.loads((Path(rel_b1) / "manifest.json").read_bytes())
    arts = tuple(artefacts) if artefacts is not None else \
        (("features", "glb", "collision") + (("instances",) if "instances.arrow" in set(ma["products"]) | set(mb["products"]) else ()))
    a, b = Release(rel_b0, arts), Release(rel_b1, arts)
    viol = []
    if set(ma["products"]) != set(mb["products"]):
        viol.append({"code": CODE, "feature": ("*", "products"),
                     "message": "the sculpted and the layer-free build do not produce the same product set"})
    for rel, r in ((a, "baseline"), (b, "sculpted")):
        if len(set(rel.frames.values())) > 1:
            viol.append({"code": CODE, "feature": ("*", "frame"), "message": f"the {r} release's products do not share one local frame"})
    if a.frames.get("manifest") != b.frames.get("manifest") or a.frame_digest != b.frame_digest:
        viol.append({"code": CODE, "feature": ("*", "frame"), "message": "the two builds use different local frames (the sculpt must not move the frame)"})
    for what, x, y in (("visual.glb header and materials", a.glb_meta, b.glb_meta), ("collision.o3col header", a.col_meta, b.col_meta),
                       ("instances.arrow asset index", a.inst_meta, b.inst_meta)):
        if x != y:
            viol.append({"code": CODE, "feature": ("*", what), "message": f"the {what} differ between the builds"})
    deltas = diff(a, b, arts)
    margin = SC.locality_margin_m(cell_mm, extra_mm)
    sup = support_local(conv, b.frame, SC.support_polygon(sculpt_ops, cell_mm), margin)
    viol += SC.locality_violations(deltas, sup, 0.0, shown_m=margin) + metadata_violations(a, b) + z_only_violations(a, b) + seam_violations(a, b)
    by = {}
    for d in deltas:
        by[d.cls] = by.get(d.cls, 0) + 1
    return {"ok": not viol, "violations": viol, "changed": len(deltas), "by_class": dict(sorted(by.items())),
            "features": len(set(a.feats) | set(b.feats)), "artefacts": list(arts), "margin_m": margin}


def raise_if_violated(res: dict):
    if not res["ok"]:
        v = res["violations"][0]
        raise OpsError(CODE, f"{v['message']} ({len(res['violations'])} violation(s); fail closed, no override)",
                       None, [{"code": x["code"], "op": None, "message": x["message"]} for x in res["violations"]])
