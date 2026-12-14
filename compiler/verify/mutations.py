"""VERIFY-2 mutation harness (acceptance criteria A1-A9 subset, DESIGN.md section 8): every mutant is a VALID-LOOKING release (the manifest is
rewritten so product digests match; only the semantic comparison / strict decoders can catch it) derived from a real release. Each Mutation says
what the verifier MUST do: NOT_ACCEPT (REJECT or REFUSE) for planted changes, ACCEPT for the canonicalisation positive controls.
Outcome classes recorded per mutant: caught_by = REFUSE(code) | REJECT(code,...) | ACCEPT. A mutant that is ACCEPTed while expected NOT_ACCEPT is a MISS."""
from __future__ import annotations

import json
import os
import random
import shutil
import struct
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .. import canon, product_formats as pf
from . import compare as C, release as R
from .delta import Delta


@dataclass
class Mutation:
    name: str
    product: str                 # product it needs ("manifest.json"/"release" for structural ones)
    expect: str                  # "NOT_ACCEPT" | "ACCEPT"
    fn: object                   # fn(files: dict name->bytes, man: dict, info) -> bool (applied?) ; may edit files/man in place
    note: str = ""


class Files:
    def __init__(self, src: Path):
        self.src = Path(src)
        self.man = json.loads((self.src / "manifest.json").read_bytes())
        self.data = {}
        self.extra = {}                    # unknown files to add
        self.remove = set()
        self.dirty = set()

    def get(self, n):
        if n not in self.data:
            self.data[n] = (self.src / n).read_bytes()
        return self.data[n]

    def put(self, n, b):
        self.data[n] = b
        self.dirty.add(n)


def write_mutant(f: Files, dest: Path, rehash=True):
    dest.mkdir(parents=True, exist_ok=False)
    man = f.man
    for n in sorted(set(man["products"]) | {"ledger.json"}):
        if n in f.remove or (n in f.extra and n not in f.dirty and not (f.src / n).exists()):
            continue
        if n in f.dirty:
            (dest / n).write_bytes(f.data[n])
            if rehash and n in man["products"]:
                man["products"][n]["digest"] = canon.digest_bytes(f.data[n])
                man["products"][n]["size"] = len(f.data[n])
        else:
            try:
                os.link(f.src / n, dest / n)
            except OSError:
                shutil.copyfile(f.src / n, dest / n)
    for n, b in f.extra.items():
        (dest / n).write_bytes(b)
    (dest / "manifest.json").write_bytes(canon.canonical_bytes(man))


# ---- generic helpers -------------------------------------------------------------------------------------------------------------------
def _features(f: Files):
    fa = pf.read_features_arrow(f.get("features.arrow"))
    blobs = [pf.feature_record_bytes(x) for x in fa["features"]]
    return fa, blobs


def _write_features(f, fa, recs):
    f.put("features.arrow", pf.features_arrow([canon.canonical_bytes(r) for r in recs], fa["frame_record"]))


def _recs(fa):
    return [json.loads(pf.feature_record_bytes(x)) for x in fa["features"]]


def _far_feature(recs, cls=("building",), min_pos=4):
    for i, r in enumerate(recs):
        if r["class"] in cls and len(r["positions_q"]) >= 3 * min_pos:
            return i
    return next(i for i, r in enumerate(recs) if len(r["positions_q"]) >= 9)


def m_feat_pos(f, info):
    fa, _ = _features(f)
    recs = _recs(fa)
    r = recs[_far_feature(recs)]
    r["positions_q"][2] += 1
    _write_features(f, fa, recs)
    return True


def m_feat_attr(f, info):
    fa, _ = _features(f)
    recs = _recs(fa)
    for r in recs:
        for a in r["attributes"]:
            if type(a[1]) is int:
                a[1] += 1
                _write_features(f, fa, recs)
                return True
    return False


def m_feat_obs(f, info):
    fa, _ = _features(f)
    recs = _recs(fa)
    recs[3]["observations"] = recs[3]["observations"][:-1] + [recs[3]["observations"][-1][:-1] + ("0" if recs[3]["observations"][-1][-1] != "0" else "1")]
    _write_features(f, fa, recs)
    return True


def m_feat_duplicate(f, info):
    fa, _ = _features(f)
    recs = _recs(fa)
    d = json.loads(json.dumps(recs[2]))
    d["feature_id"] = "f-o3e-default-9999999999"
    recs.append(d)
    _write_features(f, fa, recs)
    return True


def m_feat_no_key(f, info):
    fa, _ = _features(f)
    recs = _recs(fa)
    recs[2]["external_keys"] = []
    _write_features(f, fa, recs)
    return True


def _glb(f, name):
    j, vb, arrs, mats = R.parse_glb(f.get(name), name)
    return j, [bytearray(v) for v in vb], arrs


def _put_glb(f, name, j, vb):
    f.put(name, R.glb_assemble(j, [bytes(v) for v in vb]))


def _interior_vertex(j, vb, arrs, prefer="POSITION", need_interior=True):
    """-> (accessor index, row, col) of a float32 value that is strictly inside the accessor's min/max (changing it keeps min/max valid)"""
    for ni, nd in enumerate(j["nodes"]):
        for p in j["meshes"][nd["mesh"]]["primitives"]:
            ai = p["attributes"].get(prefer)
            if ai is None:
                continue
            a = arrs[ai]
            if len(a) >= 3:
                lo, hi = a.min(axis=0), a.max(axis=0)
                for row in range(len(a)):
                    for col in range(3):
                        if lo[col] < a[row, col] < hi[col]:
                            return ni, ai, row, col
    return None


def m_glb_vertex(name):
    def fn(f, info):
        j, vb, arrs = _glb(f, name)
        site = _interior_vertex(j, vb, arrs)
        if site is None:
            return False
        ni, ai, row, col = site
        a = np.frombuffer(vb[j["accessors"][ai]["bufferView"]], "<f4").copy().reshape(-1, 3)
        a[row, col] = np.float32((a[:, col].min() + a[:, col].max()) / 2) if a[row, col] != np.float32((a[:, col].min() + a[:, col].max()) / 2) \
            else np.nextafter(a[row, col], np.float32(np.inf))
        vb[j["accessors"][ai]["bufferView"]][:] = a.tobytes()
        _put_glb(f, name, j, vb)
        return True
    return fn


def m_glb_node(kind):
    def fn(f, info):
        j, vb, arrs = _glb(f, "visual.glb")
        n = j["nodes"]
        if kind == "transform":
            n[len(n) // 2]["translation"] = [0.0, 0.001, 0.0]
        elif kind == "scale":
            n[len(n) // 2]["scale"] = [1.0, 1.0, 1.0]
        elif kind == "rename":
            n[len(n) // 2]["name"] = n[len(n) // 2]["name"] + "x"
        elif kind == "swap":
            a, b = len(n) // 2, len(n) // 2 + 1
            n[a]["name"], n[b]["name"] = n[b]["name"], n[a]["name"]
        elif kind == "extras":
            n[len(n) // 2]["extras"]["z_rule"] = str(n[len(n) // 2]["extras"].get("z_rule")) + "!"
        elif kind == "orphan":
            n[len(n) // 2]["extras"]["key"] = "no-such-feature"
        elif kind == "minmax":
            for a in j["accessors"]:
                if "max" in a:
                    a["max"][0] += 1.0
                    break
        elif kind == "extra_mesh":
            j["meshes"].append({"name": "unused", "primitives": []})
        elif kind == "extra_accessor":
            vb.append(bytearray(12))
            j["bufferViews"].append({"buffer": 0, "byteOffset": sum(len(v) + (4 - len(v) % 4) % 4 for v in vb[:-1]), "byteLength": 12, "target": 34962})
            j["accessors"].append({"bufferView": len(j["bufferViews"]) - 1, "componentType": 5126, "type": "VEC3", "count": 1})
            j["buffers"][0]["byteLength"] += 12
        elif kind == "material":
            j["materials"][0]["doubleSided"] = not j["materials"][0].get("doubleSided", False)
        elif kind == "negzero_material":
            for m in j["materials"]:
                pb = m.get("pbrMetallicRoughness", {})
                if pb.get("metallicFactor") == 0.0:
                    pb["metallicFactor"] = -0.0
                    break
            else:
                return False
        _put_glb(f, "visual.glb", j, vb)
        return True
    return fn


def m_glb_negzero(f, info):
    """+0.0 -> -0.0 in one float32 value that is no min/max extreme (so only the record comparison can see it)"""
    j, vb, arrs = _glb(f, "visual.glb")
    for nd in j["nodes"]:
        for p in j["meshes"][nd["mesh"]]["primitives"]:
            for k, ai in p["attributes"].items():
                a = j["accessors"][ai]
                arr = np.frombuffer(vb[a["bufferView"]], "<f4").reshape(-1, 3)
                if len(arr) < 3:
                    continue
                lo, hi = arr.min(axis=0), arr.max(axis=0)
                zs = np.argwhere((arr == 0.0) & ~np.signbit(arr) & (lo < 0.0) & (hi > 0.0))
                if len(zs):
                    row, col = (int(x) for x in zs[0])
                    buf = vb[a["bufferView"]]
                    off = (row * 3 + col) * 4
                    buf[off + 3] |= 0x80
                    _put_glb(f, "visual.glb", j, vb)
                    return True
    return False


def m_glb_trailing(name):
    def fn(f, info):
        f.put(name, f.get(name) + b"\x00\x00\x00\x00")
        return True
    return fn


def m_glb_noncanonical(name):
    def fn(f, info):
        j, vb, arrs = _glb(f, name)
        js = json.dumps(j, sort_keys=True, indent=1).encode()
        js += b" " * ((4 - len(js) % 4) % 4)
        binary = b"".join(bytes(v) + b"\x00" * ((4 - len(v) % 4) % 4) for v in vb)
        f.put(name, struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(js) + 8 + len(binary)) + struct.pack("<I", len(js)) + b"JSON" + js
              + struct.pack("<I", len(binary)) + b"BIN\x00" + binary)
        return True
    return fn


def m_glb_padding(name):
    """a padding byte that is not the writer's padding: a space of the JSON chunk becomes a tab (still valid JSON), else a zero byte of a view's padding becomes 1"""
    def fn(f, info):
        data = bytearray(f.get(name))
        ln = struct.unpack("<I", data[12:16])[0]
        if data[20 + ln - 1:20 + ln] == b" ":
            data[20 + ln - 1] = 9
            f.put(name, bytes(data))
            return True
        j, vb, arrs = _glb(f, name)
        for i, v in enumerate(vb):
            if len(v) % 4:
                off = 20 + ln + 8 + j["bufferViews"][i].get("byteOffset", 0) + len(v)
                data[off] = 1
                f.put(name, bytes(data))
                return True
        return False
    return fn


def _col(f):
    c = pf.read_o3col(f.get("collision.o3col"))
    h = c["header"]
    origin = np.array(h["frame_record"]["origin_q"], np.int64)
    V = (c["q"] - origin).astype(np.int64)
    ns = len(h["surfaces"])
    st = np.concatenate([[0], np.cumsum(np.bincount(c["S"], minlength=ns))])
    return h, V, c["T"].astype(np.int64), st


def _put_col(f, h, V, T, st):
    f.put("collision.o3col", R.o3col_assemble(h, V, T, st))


def m_col_renumber(f, info):
    h, V, T, st = _col(f)
    perm = np.random.default_rng(7).permutation(len(V))
    inv = np.empty(len(V), np.int64)
    inv[perm] = np.arange(len(V))
    _put_col(f, h, V[perm], inv[T], st)
    return True


def m_col_vertex(f, info):
    h, V, T, st = _col(f)
    v = int(T[len(T) // 2, 0])
    V = V.copy()
    V[v, 2] += 1
    _put_col(f, h, V, T, st)
    return True


def m_col_index(f, info):
    h, V, T, st = _col(f)
    T = T.copy()
    t = len(T) // 2
    T[t, 0] = (T[t, 0] + 1) % len(V) if (T[t, 0] + 1) % len(V) not in T[t] else (T[t, 0] + 2) % len(V)
    _put_col(f, h, V, T, st)
    return True


def m_col_weld_split(f, info):
    h, V, T, st = _col(f)
    v = int(T[len(T) // 2, 0])
    V = np.concatenate([V, V[v:v + 1]])
    h["n_vertices"] = len(V)
    T = T.copy()
    T[len(T) // 2, 0] = len(V) - 1
    _put_col(f, h, V, T, st)
    return True


def m_col_meta(f, info):
    h, V, T, st = _col(f)
    s = h["surfaces"][len(h["surfaces"]) // 2]
    k = next(k for k in s if k not in ("index", "feature_id") and isinstance(s[k], str))
    s[k] = s[k] + "x"
    _put_col(f, h, V, T, st)
    return True


def m_col_orphan(f, info):
    h, V, T, st = _col(f)
    h["surfaces"][len(h["surfaces"]) // 2]["feature_id"] = "f-o3e-default-8888888888"
    # keep sorted order irrelevant: the orphan is refused first
    _put_col(f, h, V, T, st)
    return True


def m_col_frame(f, info):
    h, V, T, st = _col(f)
    h["frame_record"]["origin_q"][0] += 1
    h["frame"] = canon.digest_obj(h["frame_record"])
    _put_col(f, h, V, T, st)
    return True


def m_col_trailing(f, info):
    f.put("collision.o3col", f.get("collision.o3col") + b"\x00")
    return True


def m_inst_row(f, info):
    ia = pf.read_instances_arrow(f.get("instances.arrow"))
    rows = ia["rows"]
    rows[len(rows) // 2]["yaw_mdeg"] = (rows[len(rows) // 2]["yaw_mdeg"] + 1) % 360000
    f.put("instances.arrow", pf.instances_arrow(rows, ia["frame_record"], ia["assets"]))
    return True


def m_inst_orphan(f, info):
    ia = pf.read_instances_arrow(f.get("instances.arrow"))
    rows = ia["rows"]
    rows[len(rows) // 2]["feature_id"] = "f-o3e-default-7777777777"
    f.put("instances.arrow", pf.instances_arrow(rows, ia["frame_record"], ia["assets"]))
    return True


def _json_edit(name, edit, enc=canon.canonical_bytes):
    def fn(f, info):
        doc = json.loads(f.get(name))
        if edit(doc) is False:
            return False
        f.put(name, enc(doc))
        return True
    return fn


def _bump(d, k):
    d[k] = d[k] + 1
    return True


def _enc_bridges(doc):
    from ..real.bridges import release as brr
    return brr.dumps(doc)


import re as _re

_FID = _re.compile(r"f-o3e-default-(\d{10})")


def _shift(text, k=1000):
    return _FID.sub(lambda m: "f-o3e-default-%010d" % (int(m.group(1)) + k), text)


def m_reid(f, info):
    """POSITIVE control: every feature id of the release renumbered consistently in EVERY product (a different ledger history, same source keys).
    Identity is the source key, so the verifier must ACCEPT."""
    man = f.man["products"]
    f.man["identity"]["assignment"] = [[o, _shift(fid)] for o, fid in f.man["identity"]["assignment"]]      # the manifest's derived pairs follow
    fa, _ = _features(f)
    recs = _recs(fa)
    for r in recs:
        r["feature_id"] = _shift(r["feature_id"])
    _write_features(f, fa, recs)
    for n in ("visual.glb", "assets.glb"):
        if n in man and n == "visual.glb":
            j, vb, _ = _glb(f, n)
            j = json.loads(_shift(json.dumps(j)))
            _put_glb(f, n, j, vb)
    if "collision.o3col" in man:
        h, V, T, st = _col(f)
        _put_col(f, json.loads(_shift(json.dumps(h))), V, T, st)
    if "instances.arrow" in man:
        ia = pf.read_instances_arrow(f.get("instances.arrow"))
        for r in ia["rows"]:
            r["feature_id"] = _shift(r["feature_id"])
        f.put("instances.arrow", pf.instances_arrow(ia["rows"], ia["frame_record"], ia["assets"]))
    for n, enc in (("provenance.json", canon.canonical_bytes), ("ownership.json", canon.canonical_bytes), ("materials.json", canon.canonical_bytes),
                   ("markings.json", canon.canonical_bytes), ("bridges.json", _enc_bridges)):
        if n in man:
            f.put(n, enc(json.loads(_shift(f.get(n).decode()))))
    return True


MUTATIONS = [
    Mutation("ids.consistent_renumbering", "release", "ACCEPT", m_reid, "ledger-local feature ids differ everywhere; source keys equal"),
    Mutation("features.position", "features.arrow", "NOT_ACCEPT", m_feat_pos),
    Mutation("features.attribute", "features.arrow", "NOT_ACCEPT", m_feat_attr),
    Mutation("features.observation_id", "features.arrow", "NOT_ACCEPT", m_feat_obs),
    Mutation("features.duplicate_owner", "features.arrow", "NOT_ACCEPT", m_feat_duplicate),
    Mutation("features.no_source_key", "features.arrow", "NOT_ACCEPT", m_feat_no_key),
    Mutation("glb.far_vertex", "visual.glb", "NOT_ACCEPT", m_glb_vertex("visual.glb")),
    Mutation("glb.node_transform", "visual.glb", "NOT_ACCEPT", m_glb_node("transform")),
    Mutation("glb.node_scale_added", "visual.glb", "NOT_ACCEPT", m_glb_node("scale")),
    Mutation("glb.node_rename", "visual.glb", "NOT_ACCEPT", m_glb_node("rename")),
    Mutation("glb.node_names_swapped", "visual.glb", "NOT_ACCEPT", m_glb_node("swap")),
    Mutation("glb.node_extras", "visual.glb", "NOT_ACCEPT", m_glb_node("extras")),
    Mutation("glb.orphan_node", "visual.glb", "NOT_ACCEPT", m_glb_node("orphan")),
    Mutation("glb.bogus_minmax", "visual.glb", "NOT_ACCEPT", m_glb_node("minmax")),
    Mutation("glb.extra_mesh", "visual.glb", "NOT_ACCEPT", m_glb_node("extra_mesh")),
    Mutation("glb.extra_accessor_view", "visual.glb", "NOT_ACCEPT", m_glb_node("extra_accessor")),
    Mutation("glb.material_edit", "visual.glb", "NOT_ACCEPT", m_glb_node("material")),
    Mutation("glb.material_negzero", "visual.glb", "NOT_ACCEPT", m_glb_node("negzero_material")),
    Mutation("glb.vertex_negzero", "visual.glb", "NOT_ACCEPT", m_glb_negzero),
    Mutation("glb.trailing_bytes", "visual.glb", "NOT_ACCEPT", m_glb_trailing("visual.glb")),
    Mutation("glb.noncanonical_json", "visual.glb", "NOT_ACCEPT", m_glb_noncanonical("visual.glb")),
    Mutation("glb.padding_byte", "visual.glb", "NOT_ACCEPT", m_glb_padding("visual.glb")),
    Mutation("collision.renumber_vertex_table", "collision.o3col", "ACCEPT", m_col_renumber, "canonically equal: pure table renumbering"),
    Mutation("collision.far_vertex", "collision.o3col", "NOT_ACCEPT", m_col_vertex),
    Mutation("collision.far_triangle_index", "collision.o3col", "NOT_ACCEPT", m_col_index),
    Mutation("collision.weld_split", "collision.o3col", "NOT_ACCEPT", m_col_weld_split),
    Mutation("collision.surface_meta", "collision.o3col", "NOT_ACCEPT", m_col_meta),
    Mutation("collision.orphan_surface", "collision.o3col", "NOT_ACCEPT", m_col_orphan),
    Mutation("collision.header_frame", "collision.o3col", "NOT_ACCEPT", m_col_frame),
    Mutation("collision.trailing_bytes", "collision.o3col", "NOT_ACCEPT", m_col_trailing),
    Mutation("instances.row_field", "instances.arrow", "NOT_ACCEPT", m_inst_row),
    Mutation("instances.orphan_row", "instances.arrow", "NOT_ACCEPT", m_inst_orphan),
    Mutation("assets.vertex", "assets.glb", "NOT_ACCEPT", m_glb_vertex("assets.glb")),
    Mutation("assets.noncanonical_json", "assets.glb", "NOT_ACCEPT", m_glb_noncanonical("assets.glb")),
    Mutation("materials.assignment", "materials.json", "NOT_ACCEPT",
             _json_edit("materials.json", lambda d: d["assignments"][len(d["assignments"]) // 2].__setitem__(1, d["assignments"][len(d["assignments"]) // 2][1] + "x"))),
    Mutation("materials.global", "materials.json", "NOT_ACCEPT", _json_edit("materials.json", lambda d: d["conventions"].__setitem__("uv1", "x"))),
    Mutation("provenance.feature_kind", "provenance.json", "NOT_ACCEPT",
             _json_edit("provenance.json", lambda d: d["features"][len(d["features"]) // 2].__setitem__("kind", "OBSERVED" if d["features"][len(d["features"]) // 2]["kind"] != "OBSERVED" else "INFERRED"))),
    Mutation("provenance.orphan_record", "provenance.json", "NOT_ACCEPT",
             _json_edit("provenance.json", lambda d: d["features"].append({**d["features"][0], "feature_id": "f-o3e-default-6666666666"}))),
    Mutation("provenance.duplicate_record", "provenance.json", "NOT_ACCEPT", _json_edit("provenance.json", lambda d: d["features"].append(dict(d["features"][0])))),
    Mutation("provenance.attribution", "provenance.json", "NOT_ACCEPT",
             _json_edit("provenance.json", lambda d: d["attribution"][0].__setitem__("licence_id", d["attribution"][0]["licence_id"] + "x"))),
    Mutation("ownership.stacked", "ownership.json", "NOT_ACCEPT",
             _json_edit("ownership.json", lambda d: d["stacked"][len(d["stacked"]) // 2].__setitem__("min_separation_mm_approx", d["stacked"][len(d["stacked"]) // 2]["min_separation_mm_approx"] + 1)
                        if d["stacked"] else False)),
    Mutation("ownership.stats", "ownership.json", "NOT_ACCEPT", _json_edit("ownership.json", lambda d: _bump(d["stats"], "triangles"))),
    Mutation("ownership.orphan_owner", "ownership.json", "NOT_ACCEPT", _json_edit("ownership.json", lambda d: d["owners"].append("f-o3e-default-5555555555"))),
    Mutation("markings.record", "markings.json", "NOT_ACCEPT",
             _json_edit("markings.json", lambda d: _bump(d["markings"][len(d["markings"]) // 2], "width_mm"))),
    Mutation("markings.global", "markings.json", "NOT_ACCEPT", _json_edit("markings.json", lambda d: d["report"].__setitem__("zz", 1))),
    Mutation("bridges.record", "bridges.json", "NOT_ACCEPT",
             _json_edit("bridges.json", lambda d: d["records"][0].__setitem__("quality_level", d["records"][0]["quality_level"] + "x"), _enc_bridges)),
    Mutation("bridges.report", "bridges.json", "NOT_ACCEPT", _json_edit("bridges.json", lambda d: _bump(d["report"], "parts"), _enc_bridges)),
]


# ---- structural (manifest / file set) mutants -------------------------------------------------------------------------------------------
def s_frame_digest(f, info):
    d = f.man["frame"]["digest"]
    f.man["frame"]["digest"] = d[:-1] + ("0" if d[-1] != "0" else "1")
    return True


def s_frame_self_consistent(f, info):
    fr = f.man["frame"]["record"]
    fr["origin_q"][0] += 1
    f.man["frame"]["digest"] = canon.digest_obj(fr)
    return True


def s_unknown_file(f, info):
    f.extra["extra.bin"] = b"unknown"
    return True


def s_unknown_manifest_key(f, info):
    f.man["mystery"] = {"x": 1}
    return True


def s_unknown_product(f, info):
    f.man["products"]["mystery.bin"] = {"action_key": "sha256:" + "0" * 64, "digest": canon.digest_bytes(b"x"), "size": 1}
    f.extra["mystery.bin"] = b"x"
    return True


def s_drop_single(f, info):
    if "instances.arrow" not in f.man["products"]:
        return False
    del f.man["products"]["instances.arrow"]
    f.remove.add("instances.arrow")
    return True


def s_drop_group(f, info):
    if "instances.arrow" not in f.man["products"]:
        return False
    for n in ("instances.arrow", "assets.glb", "materials.json"):
        del f.man["products"][n]
        f.remove.add(n)
    return True


def s_stale_digest(f, info):
    """a product byte differs from the manifest digest (stale/half-written product): NOT rehashed"""
    d = bytearray(f.get("features.arrow"))
    d[len(d) // 2] ^= 1
    f.put("features.arrow", bytes(d))
    info["rehash"] = False
    return True


def s_manifest_static(f, info):
    f.man["compiler"] = f.man["compiler"] + "x"
    return True


STRUCTURAL = [
    Mutation("manifest.frame_digest", "release", "NOT_ACCEPT", s_frame_digest),
    Mutation("manifest.frame_record_self_consistent", "release", "NOT_ACCEPT", s_frame_self_consistent),
    Mutation("manifest.compiler_field", "release", "NOT_ACCEPT", s_manifest_static),
    Mutation("release.unknown_file", "release", "NOT_ACCEPT", s_unknown_file),
    Mutation("release.unknown_manifest_key", "release", "NOT_ACCEPT", s_unknown_manifest_key),
    Mutation("release.unknown_product", "release", "NOT_ACCEPT", s_unknown_product),
    Mutation("release.asymmetric_drop_one", "release", "NOT_ACCEPT", s_drop_single),
    Mutation("release.drop_whole_group", "release", "NOT_ACCEPT", s_drop_group),
    Mutation("release.stale_product_digest", "release", "NOT_ACCEPT", s_stale_digest),
]


def run(base_dir, workdir, delta=None, only=None, base_release=None, names=None, keep=False, hook=None):
    """-> list of result dicts. base_release: an already loaded Release of base_dir (loaded once)."""
    base_dir, workdir = Path(base_dir), Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    r0 = base_release or R.load_release(base_dir)
    delta = delta or Delta.empty()
    out = []
    for m in MUTATIONS + STRUCTURAL:
        if names and m.name not in names:
            continue
        if m.product not in ("release",) and m.product not in r0.products:
            out.append({"name": m.name, "product": m.product, "status": "SKIP", "reason": "product absent from this release"})
            continue
        if only and m.product not in only and m.product != "release":
            continue
        f, info = Files(base_dir), {"rehash": True}
        try:
            applied = m.fn(f, info)
        except StopIteration:
            applied = False
        if not applied:
            out.append({"name": m.name, "product": m.product, "status": "SKIP", "reason": "no mutation site in this release"})
            continue
        dest = workdir / ("mutant_" + m.name.replace(".", "_"))
        if dest.exists():
            shutil.rmtree(dest)
        write_mutant(f, dest, info["rehash"])
        v = C.verify(r0, dest, delta)
        codes = sorted({x.code for x in v.violations})
        verdict_ok = (v.status == "ACCEPT") if m.expect == "ACCEPT" else (v.status != "ACCEPT")
        out.append({"name": m.name, "product": m.product, "expect": m.expect, "status": v.status, "codes": codes[:4], "ok": verdict_ok,
                    "first": (v.violations[0].detail[:110] if v.violations else ""), "note": m.note})
        if hook:
            out[-1]["hook"] = hook(m, dest)
        if not keep:
            shutil.rmtree(dest)
    return out


def fuzz(base_dir, workdir, product, n=12, seed=1, base_release=None):
    """A1 sample: flip one random byte of `product` (manifest rehashed): the result must be REFUSE or REJECT. -> list of (offset, status, code)"""
    base_dir, workdir = Path(base_dir), Path(workdir)
    r0 = base_release or R.load_release(base_dir)
    rnd = random.Random(seed)
    size = (base_dir / product).stat().st_size
    out = []
    for i in range(n):
        off = rnd.randrange(size)
        f = Files(base_dir)
        d = bytearray(f.get(product))
        d[off] ^= 1 << rnd.randrange(8)
        f.put(product, bytes(d))
        dest = workdir / f"fuzz_{product.replace('.', '_')}_{i}"
        if dest.exists():
            shutil.rmtree(dest)
        write_mutant(f, dest)
        v = C.verify(r0, dest)
        out.append((off, v.status, sorted({x.code for x in v.violations})[:2]))
        shutil.rmtree(dest)
    return out


# ---- LAYERED mode (VERIFY-3 A5): mutate the LAYERED build B1 and judge (B0, mutant, Delta). Every mutant must be NOT_ACCEPT while the unmutated
# (B0, B1, Delta) is ACCEPT (the test asserts that positive control first). `info["base"]` = the B0 directory.
def _changed_ground(f, info):
    """-> (fa, recs, indices of terrain-class records whose positions differ between B0 and B1 (the covered owners), indices of unchanged ones)"""
    fa, _ = _features(f)
    recs = _recs(fa)
    f0 = Files(info["base"])
    old = {r["feature_id"]: r for r in _recs(pf.read_features_arrow(f0.get("features.arrow")))}
    ch, same = [], []
    for i, r in enumerate(recs):
        if r["class"] in ("terrain", "ground") or r["class"] in info.get("ground", ()):
            o = old.get(r["feature_id"])
            (ch if o is not None and o["positions_q"] != r["positions_q"] else same).append(i)
    return fa, recs, ch, same


def lm_undeclared_attr(f, info):
    fa, recs, ch, same = _changed_ground(f, info)
    for i in ch:
        for a in recs[i]["attributes"]:
            if type(a[1]) is int and a[0] not in info.get("declared_attrs", ()):
                a[1] += 1
                _write_features(f, fa, recs)
                return True
    return False


def lm_xy_drift(f, info):
    fa, recs, ch, same = _changed_ground(f, info)
    if not ch:
        return False
    recs[ch[0]]["positions_q"][0] += 3000                      # ~3 m sideways on a covered owner: beyond any declared tolerance
    _write_features(f, fa, recs)
    return True


def lm_outside_region(f, info):
    fa, recs, ch, same = _changed_ground(f, info)
    if not same:
        return False
    recs[same[0]]["positions_q"][2] += 5                       # a ground owner outside the Delta changes: UNCOVERED
    _write_features(f, fa, recs)
    return True


def lm_covered_topology(f, info):
    fa, recs, ch, same = _changed_ground(f, info)
    if not ch:
        return False
    t = recs[ch[0]]["triangles"]
    if len(t) < 6:
        return False
    t[0], t[1] = t[1], t[0]                                    # a covered owner's triangle order changes (topology): LAW_TOPOLOGY
    _write_features(f, fa, recs)
    return True


def lm_covered_collision_meta(f, info):
    h, V, T, st = _col(f)
    for s in h["surfaces"]:
        if s.get("class") in ("terrain", "ground") or "ground" in str(s.get("name", "")):
            s["material"] = str(s.get("material", "")) + "x"
            _put_col(f, h, V, T, st)
            return True
    return False


def lm_building_vertex(f, info):
    fa, recs, ch, same = _changed_ground(f, info)
    r = recs[_far_feature(recs)]
    r["positions_q"][2] += 1
    _write_features(f, fa, recs)
    return True


LAYERED = [
    Mutation("lay.undeclared_attr", "features.arrow", "NOT_ACCEPT", lm_undeclared_attr, "a non-declared attribute changes on a covered ground owner (LAW_FIELD)"),
    Mutation("lay.xy_drift", "features.arrow", "NOT_ACCEPT", lm_xy_drift, "3 m horizontal drift on a covered owner (LAW_XY / LAW_SEAM)"),
    Mutation("lay.outside_region", "features.arrow", "NOT_ACCEPT", lm_outside_region, "an unchanged ground owner outside the Delta changes (UNCOVERED_CHANGE)"),
    Mutation("lay.covered_topology", "features.arrow", "NOT_ACCEPT", lm_covered_topology, "triangle order of a covered owner (LAW_TOPOLOGY)"),
    Mutation("lay.covered_collision_meta", "collision.o3col", "NOT_ACCEPT", lm_covered_collision_meta, "collision surface metadata of a ground owner (LAW_FIELD)"),
    Mutation("lay.building_vertex", "features.arrow", "NOT_ACCEPT", lm_building_vertex, "a building vertex changes in the layered build (UNCOVERED_CHANGE)"),
]


def run_layered(b0_dir, b1_dir, workdir, delta, r0=None, info_extra=None, names=None):
    """-> list of result dicts; the mutated products are rewritten into a copy of B1 (manifest rehashed) and judged against B0 under `delta`"""
    b1_dir, workdir = Path(b1_dir), Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    r0 = r0 or R.load_release(b0_dir)
    out = []
    for m in LAYERED + list(info_extra or ()):
        if names and m.name not in names:
            continue
        f = Files(b1_dir)
        info = {"rehash": True, "base": Path(b0_dir)}
        try:
            applied = m.fn(f, info)
        except StopIteration:
            applied = False
        if not applied:
            out.append({"name": m.name, "product": m.product, "status": "SKIP", "reason": "no mutation site"})
            continue
        dest = workdir / ("lay_" + m.name.replace(".", "_"))
        if dest.exists():
            shutil.rmtree(dest)
        write_mutant(f, dest, True)
        v = C.verify(r0, dest, delta)
        out.append({"name": m.name, "product": m.product, "expect": m.expect, "status": v.status, "codes": sorted({x.code for x in v.violations})[:4],
                    "ok": v.status != "ACCEPT"})
        shutil.rmtree(dest)
    return out
