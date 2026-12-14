"""VERIFY-2 V1: the release model. ONE strict, exhaustive decoding of every released product into OWNED RECORDS with canonical digests.

Contract (research/places/verify1/DESIGN.md 3.4, IMPLEMENTATION_V1V2.md):
  * every product is decoded strictly and RE-ENCODED from the decoded model; the bytes must be equal (round-trip exactness), so no byte is unread;
  * every decoded record has exactly ONE owner: ("F", class, key) feature owner, ("R", ...) relation owner, ("A", asset_id) asset owner,
    ("G", name) global owner. A product (or part of one) that cannot be mapped record by record is a declared GLOBAL partition, never skipped;
  * record digests are typed and bit-exact: floats by repr (shortest round trip == bit equality, -0.0 != +0.0, NaN/inf refused), numpy arrays by
    dtype + shape + raw little-endian bytes (float arrays: bit patterns);
  * feature ids are ledger-local: a string equal to a feature id of THIS release is replaced by its owner key before digesting;
  * unknown products, unknown files, unknown manifest keys, extra bytes => ReleaseRefusal (there is no skip path).
Writers are imported, not copied (compiler.product_formats, canon, build, products_real._pad, markings.product, bridges.release)."""
from __future__ import annotations

import hashlib
import json
import re
import struct
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .. import canon, product_formats as pf


class ReleaseRefusal(Exception):
    """The release cannot be decoded strictly / is inconsistent. Never skipped: the verifier turns it into a REFUSE verdict."""

    def __init__(self, product: str, detail: str, code: str = "RELEASE_INVALID"):
        super().__init__(f"{product}: {detail}")
        self.product, self.detail, self.code = product, detail, code


def refuse(product, detail, code="RELEASE_INVALID"):
    raise ReleaseRefusal(product, detail, code)


# ---- typed canonical digests ---------------------------------------------------------------------------------------------------------------
def _no_dups(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            raise ValueError(f"duplicate JSON key {k!r}")
        d[k] = v
    return d


def _bad_const(c):
    raise ValueError(f"non-finite JSON constant {c}")


def loads(data: bytes, what: str):
    """strict JSON: UTF-8, no duplicate keys, no NaN/Infinity"""
    try:
        return json.loads(data.decode("utf-8"), object_pairs_hook=_no_dups, parse_constant=_bad_const)
    except (ValueError, UnicodeDecodeError) as e:
        refuse(what, f"unreadable JSON ({e})")


def tree_text(o) -> str:
    """canonical typed text of a JSON-native tree: sorted keys, repr floats (bit-exact; -0.0 != 0.0), ints exact, NaN refused"""
    return json.dumps(o, sort_keys=True, separators=(",", ":"), allow_nan=False, ensure_ascii=True)


class Idmap:
    """this release's feature_id -> owner key marker; replaces whole-string occurrences of a feature id in any tree before digesting"""
    def __init__(self, fid_to_owner=None):
        self.m = {} if fid_to_owner is None else fid_to_owner
        self._re = re.compile(r'"(f-[A-Za-z0-9_.-]+-[0-9]+)"')

    def text(self, o) -> str:
        t = tree_text(o)
        if not self.m:
            return t

        def sub(mt):
            v = self.m.get(mt.group(1))
            return mt.group(0) if v is None else json.dumps("@fid:" + v[1] + "\x1f" + v[2], ensure_ascii=True)
        return self._re.sub(sub, t)

    def digest(self, o) -> str:
        return hashlib.sha256(self.text(o).encode()).hexdigest()


def adigest(a) -> str:
    """bit-exact digest of a numpy array: dtype, shape, raw little-endian bytes (float -0.0 / NaN payloads differ)"""
    a = np.asarray(a)
    dt = a.dtype.newbyteorder("<") if a.dtype.byteorder == ">" else a.dtype
    a = np.ascontiguousarray(a, dtype=dt)
    h = hashlib.sha256(f"{a.dtype.str}|{a.shape}|".encode())
    h.update(a.tobytes())
    return h.hexdigest()


@dataclass
class Record:
    """one owned record of one product: named FIELD digests (laws free fields by name) and the decoded values the laws need"""
    owner: tuple
    product: str
    fields: dict = field(default_factory=dict)       # field name -> hex digest
    values: dict = field(default_factory=dict)       # field name -> decoded value (arrays, trees); optional

    def digest(self) -> str:
        h = hashlib.sha256()
        for k in sorted(self.fields):
            h.update(k.encode() + b"=" + self.fields[k].encode() + b";")
        return h.hexdigest()


def owner_str(o) -> str:
    return "/".join(str(x) for x in o)


# ---- the loaded release -----------------------------------------------------------------------------------------------------------------
class Release:
    """strictly decoded release: .records[(product, owner)] -> Record; .frame_record; .manifest view; .stats; every decoder round trip passed"""

    def __init__(self, path):
        self.dir = Path(path)
        self.records: dict = {}
        self.products: set = set()
        self.frame_record = None
        self.frame_digest = None
        self.manifest_static = None
        self.manifest_free = None
        self.roundtrip: dict = {}          # product -> True (every product that reached here round-trips; a failure raises)
        self.counts: dict = {}
        self.fid_owner: dict = {}          # feature_id -> ("F", class, key)
        self.idmap = Idmap()
        self.self_digests: dict = {}       # sha256 digest string of a sibling product -> "@ref:<product>"
        self.keep_bytes: dict = {}

    def add(self, product, owner, fields, values=None):
        k = (product, owner)
        if k in self.records:
            refuse(product, f"owner {owner_str(owner)} owns two records (duplicate)", "DUPLICATE_RECORD")
        self.records[k] = Record(owner, product, fields, values or {})

    def owners(self, product):
        return {o for (p, o) in self.records if p == product}


KNOWN_MANIFEST_KEYS = {"adapter", "builders", "compiler", "config", "frame", "identity", "inputs", "observations", "products", "region",
                       "relations", "scene", "schema", "schema_version", "terms", "tools"}
# compared bit-equal between two builds; the rest of the manifest is build-specific (config pins the ops, scene/observations/identity/relations
# follow the compiled content) and is covered by the per-product comparison; its digests are re-hashed here and reported in the verdict.
MANIFEST_STATIC = ("schema", "schema_version", "compiler", "tools", "builders", "adapter", "terms", "region", "frame")
SIDE_FILES = ("manifest.json", "ledger.json")
RELEASE_NAME_RE = re.compile(r"^[0-9a-f]{64}(~\d+)?$")


def _sha(data: bytes) -> str:
    return canon.digest_bytes(data)


# ---- manifest ----------------------------------------------------------------------------------------------------------------------
def load_manifest(rel: Release) -> dict:
    from ..build import admissible_product_sets
    d = rel.dir
    try:
        mb = (d / "manifest.json").read_bytes()
    except OSError as e:
        refuse("manifest.json", f"unreadable ({e})")
    m = loads(mb, "manifest.json")
    if not isinstance(m, dict) or set(m) - KNOWN_MANIFEST_KEYS or KNOWN_MANIFEST_KEYS - set(m):
        refuse("manifest.json", f"unknown or missing manifest keys {sorted(set(m) ^ KNOWN_MANIFEST_KEYS)}" if isinstance(m, dict) else "not an object")
    try:
        if canon.canonical_bytes(m) != mb:
            refuse("manifest.json", "manifest bytes are not the canonical encoding of the decoded manifest (round trip)")
    except canon.CanonicalError as e:
        refuse("manifest.json", f"not canonical JSON ({e})")
    if m["schema"] != "o3e.manifest" or m["schema_version"] != 1:
        refuse("manifest.json", "unsupported manifest schema")
    fr = m["frame"]
    if not isinstance(fr, dict) or set(fr) != {"digest", "record"} or canon.digest_obj(fr["record"]) != fr["digest"]:
        refuse("manifest.json", "frame record does not match its digest", "FRAME")
    rel.frame_record, rel.frame_digest = fr["record"], fr["digest"]
    prods = m["products"]
    if not isinstance(prods, dict) or frozenset(prods) not in admissible_product_sets():
        refuse("manifest.json", f"product set {sorted(prods) if isinstance(prods, dict) else prods} is not an admissible set", "PRODUCT_SET")
    for n, p in prods.items():
        if not isinstance(p, dict) or set(p) != {"action_key", "digest", "size"}:
            refuse("manifest.json", f"{n}: malformed product entry")
    led = m["identity"].get("ledger") if isinstance(m["identity"], dict) else None
    if not isinstance(led, dict) or not isinstance(led.get("digest"), str) or type(led.get("size")) is not int:
        refuse("manifest.json", "identity.ledger entry missing or malformed")
    present = sorted(p.name for p in d.iterdir())
    want = sorted(set(prods) | set(SIDE_FILES))
    if present != want:
        refuse("release", f"file set {present} != manifest {want} (unknown or missing file)", "UNKNOWN_FILE")
    rm = RELEASE_NAME_RE.match(d.name)
    if rm and canon.hex_of(_sha(mb)) != d.name[:64]:
        refuse("manifest.json", "manifest digest does not match the release directory name")
    for n, p in sorted({**prods, "ledger.json": led}.items()):
        data = (d / n).read_bytes()
        if _sha(data) != p["digest"] or len(data) != p["size"]:
            refuse(n, "digest/size differs from the manifest", "MANIFEST_DIGEST")
        if n != "ledger.json":
            rel.keep_bytes[n] = data
            rel.self_digests[p["digest"]] = "@ref:" + n
    rel.products = set(prods)
    rel.manifest_static = {k: m[k] for k in MANIFEST_STATIC}
    # build-specific by construction: the code digest of the adapter and the terms' step effects cover the layer's own steps (pinned, reported)
    ad, tm = rel.manifest_static["adapter"], rel.manifest_static["terms"]
    rel.manifest_static["adapter"] = {**ad, "version": {k: v for k, v in (ad.get("version") or {}).items() if k != "code"}} if isinstance(ad, dict) else ad
    rel.manifest_static["terms"] = {k: v for k, v in tm.items() if k != "step_effects"} if isinstance(tm, dict) else tm
    rel.manifest_free = {k: canon.digest_obj(m[k]) for k in sorted(set(m) - set(MANIFEST_STATIC) - {"products"})}
    rel.manifest_free["products"] = canon.digest_obj({n: p["digest"] for n, p in sorted(prods.items())})
    rel.manifest_free["adapter.code"] = canon.digest_obj((ad.get("version") or {}).get("code")) if isinstance(ad, dict) else ""
    rel.manifest_free["terms.step_effects"] = canon.digest_obj(tm.get("step_effects")) if isinstance(tm, dict) else ""
    rel.ledger_bytes = (d / "ledger.json").read_bytes()
    rel.manifest = m
    return m


def _norm_selfref(rel, o):
    """a string equal to the digest of a sibling product of THIS release is a derived input reference, not content: replaced by @ref:<product>"""
    if isinstance(o, str):
        return rel.self_digests.get(o, o)
    if isinstance(o, dict):
        return {k: _norm_selfref(rel, v) for k, v in o.items()}
    if isinstance(o, list):
        return [_norm_selfref(rel, v) for v in o]
    return o


# ---- features.arrow ----------------------------------------------------------------------------------------------------------------
def owner_key(f) -> tuple:
    if not f["external_keys"]:
        refuse("features.arrow", f"a {f['class']} feature has no source key (identity is the source key)", "NO_IDENTITY")
    src, key = f["external_keys"][0][0], f["external_keys"][0][1]
    return ("F", f["class"], f"{src}\x1f{key}")


def decode_features(rel: Release):
    data = rel.keep_bytes["features.arrow"]
    try:
        fa = pf.read_features_arrow(data)
    except Exception as e:                                                   # noqa: BLE001 fail closed
        refuse("features.arrow", f"cannot be decoded ({type(e).__name__}: {e})")
    if fa["frame_record"] != rel.frame_record:
        refuse("features.arrow", "its frame record differs from the manifest frame", "FRAME")
    try:
        # same record bytes as pf.feature_record_bytes minus its per-node canonical type walk (decoded values are ints/strings by construction);
        # features_arrow (the WRITER) json-parses them again, so only the content matters
        blobs = [json.dumps({**f, "positions_q": f["positions_q"].ravel().tolist(), "triangles": f["triangles"].ravel().tolist()},
                            sort_keys=True, separators=(",", ":")).encode() for f in fa["features"]]
        again = pf.features_arrow(blobs, fa["frame_record"])
    except Exception as e:                                                   # noqa: BLE001
        refuse("features.arrow", f"re-encoding failed ({type(e).__name__}: {e})")
    if again != data:
        refuse("features.arrow", "round trip: re-encoding the decoded model does not reproduce the bytes", "ROUNDTRIP")
    rel.roundtrip["features.arrow"] = True
    rel.feature_list = fa["features"]
    for f in fa["features"]:
        o = owner_key(f)
        if f["feature_id"] in rel.fid_owner or any(o == v for v in ()):
            refuse("features.arrow", f"duplicate feature_id {f['feature_id']}", "DUPLICATE_RECORD")
        rel.fid_owner[f["feature_id"]] = o
    if len(set(rel.fid_owner.values())) != len(rel.fid_owner):
        refuse("features.arrow", "two features share one owner key (class, source key)", "DUPLICATE_RECORD")
    rel.idmap = Idmap(rel.fid_owner)
    for f in fa["features"]:
        o = rel.fid_owner[f["feature_id"]]
        flds, vals = {}, {}
        for k in ("class", "kind", "frame", "observations", "external_keys", "assertions"):
            flds[k] = rel.idmap.digest(f[k])
        vals["assertions"] = f["assertions"]
        vals["observations"] = f["observations"]
        flds["positions_q"] = adigest(f["positions_q"])
        flds["triangles"] = adigest(f["triangles"])
        vals["positions_q"], vals["triangles"] = f["positions_q"], f["triangles"]
        names = [a[0] for a in f["attributes"]]
        if len(set(names)) != len(names):
            flds["attributes"] = rel.idmap.digest(f["attributes"])             # duplicate attribute keys: one undivided field
        else:
            flds["attr_order"] = rel.idmap.digest(names)
            for k, v in f["attributes"]:
                flds["attr:" + k] = rel.idmap.digest(v)
        rel.add("features.arrow", o, flds, vals)
    rel.counts["features.arrow"] = len(fa["features"])
    rel.feature_by_owner = {rel.fid_owner[f["feature_id"]]: f for f in fa["features"]}


# ---- GLB (visual.glb, assets.glb) --------------------------------------------------------------------------------------------------
_GLB_TOP = {"asset", "scene", "scenes", "nodes", "meshes", "materials", "accessors", "bufferViews", "buffers"}
_NODE_KEYS = {"name", "mesh", "extras", "translation", "rotation", "scale", "matrix"}
_PRIM_KEYS = {"attributes", "indices", "material", "mode"}
_VIEW_KEYS = {"buffer", "byteOffset", "byteLength", "target"}
_ACC_KEYS = {"bufferView", "byteOffset", "componentType", "type", "count", "min", "max"}
_MESH_KEYS = {"name", "primitives"}
_DT = {5126: "<f4", 5125: "<u4", 5123: "<u2", 5121: "u1"}
_NC = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def glb_assemble(j: dict, views: list) -> bytes:
    """the container writer for the shape both of our GLB writers produce: canonical JSON (sorted keys, no whitespace, space padded to 4)
    + the buffer views concatenated, each zero padded to 4 (padding rule imported from products_real). Used for the ROUND TRIP of a decoded GLB."""
    from ..real.products_real import _pad
    js = _pad(json.dumps(j, sort_keys=True, separators=(",", ":")).encode("utf-8"), b" ")
    binary = b"".join(_pad(v, b"\x00") for v in views)
    total = 12 + 8 + len(js) + 8 + len(binary)
    return (struct.pack("<4sII", b"glTF", 2, total) + struct.pack("<I", len(js)) + b"JSON" + js
            + struct.pack("<I", len(binary)) + b"BIN\x00" + binary)


def parse_glb(data: bytes, what: str):
    """-> (json tree, [view bytes], {accessor index: ndarray}, material list); strict structure, round-trip exact, no unused element."""
    if len(data) < 28 or data[:4] != b"glTF" or struct.unpack("<I", data[4:8])[0] != 2:
        refuse(what, "not a GLB 2 container")
    if struct.unpack("<I", data[8:12])[0] != len(data):
        refuse(what, "GLB length field does not match the file")
    ln, typ = struct.unpack("<I4s", data[12:20])
    if typ != b"JSON" or 20 + ln + 8 > len(data):
        refuse(what, "GLB JSON chunk")
    j = loads(data[20:20 + ln], what)
    off = 20 + ln
    bl, typ2 = struct.unpack("<I4s", data[off:off + 8])
    blob = data[off + 8:off + 8 + bl]
    if typ2 != b"BIN\x00" or len(blob) != bl or off + 8 + bl != len(data):
        refuse(what, "GLB binary chunk (truncated, wrong type or trailing bytes)")
    if not isinstance(j, dict) or set(j) - _GLB_TOP:
        refuse(what, f"unsupported GLB top-level keys {sorted(set(j) - _GLB_TOP) if isinstance(j, dict) else 'not an object'}")
    nodes, meshes = j.get("nodes", []), j.get("meshes", [])
    accessors, views, mats = j.get("accessors", []), j.get("bufferViews", []), j.get("materials", [])
    scenes = j.get("scenes", [])
    if j.get("scene", 0) != 0 or len(scenes) != 1 or set(scenes[0]) - {"nodes"} or scenes[0].get("nodes") != list(range(len(nodes))):
        refuse(what, "the GLB must have one scene that lists every node exactly once in order (flat structure)")
    if len(j.get("buffers", [])) != 1 or j["buffers"][0] != {"byteLength": bl}:
        refuse(what, "the GLB must have exactly one buffer of the binary chunk's size (no uri, no extras)")
    # views tile the binary chunk exactly (each padded to 4), in order
    vb, pos = [], 0
    for i, bv in enumerate(views):
        if set(bv) - _VIEW_KEYS or bv.get("buffer", 0) != 0 or "byteLength" not in bv or "byteStride" in bv:
            refuse(what, f"bufferView {i}: unsupported (stride / other buffer / unknown key)")
        if bv.get("byteOffset", 0) != pos:
            refuse(what, f"bufferView {i}: not contiguous (byteOffset {bv.get('byteOffset', 0)} != {pos})")
        n = bv["byteLength"]
        if n < 0 or pos + n > bl:
            refuse(what, f"bufferView {i}: leaves the buffer")
        vb.append(blob[pos:pos + n])
        pos += n + (4 - n % 4) % 4
    if pos != bl:
        refuse(what, "binary chunk bytes not covered by any bufferView")
    if glb_assemble(j, vb) != data:
        refuse(what, "round trip: re-assembling the decoded container does not reproduce the bytes (padding, JSON encoding or layout)", "ROUNDTRIP")
    # accessors: each exactly one view, each view used once, tight, min/max recomputed
    used_view, arrs = set(), {}
    for i, a in enumerate(accessors):
        if set(a) - _ACC_KEYS or "sparse" in a or a.get("componentType") not in _DT or a.get("type") not in _NC:
            refuse(what, f"accessor {i}: unsupported")
        if a.get("byteOffset", 0) != 0 or a["bufferView"] in used_view or not 0 <= a["bufferView"] < len(views):
            refuse(what, f"accessor {i}: byteOffset / shared or missing bufferView")
        used_view.add(a["bufferView"])
        dt = np.dtype(_DT[a["componentType"]])
        n = a["count"] * _NC[a["type"]]
        if type(a["count"]) is not int or n * dt.itemsize != views[a["bufferView"]]["byteLength"]:
            refuse(what, f"accessor {i}: does not exactly cover its bufferView")
        arr = np.frombuffer(vb[a["bufferView"]], dt, n).reshape(a["count"], _NC[a["type"]])
        if ("min" in a) != ("max" in a):
            refuse(what, f"accessor {i}: min without max")
        if "min" in a:
            if a["componentType"] != 5126 or not len(arr):
                refuse(what, f"accessor {i}: min/max on a non-float or empty accessor")
            if a["min"] != [float(v) for v in arr.min(axis=0)] or a["max"] != [float(v) for v in arr.max(axis=0)] \
                    or any(np.signbit(np.asarray(a["min"])) != np.signbit(arr.min(axis=0))) \
                    or any(np.signbit(np.asarray(a["max"])) != np.signbit(arr.max(axis=0))):
                refuse(what, f"accessor {i}: stored min/max disagree with the data", "GLB_MINMAX")
        arrs[i] = arr
    if used_view != set(range(len(views))):
        refuse(what, "bufferView not used by any accessor (extra element)")
    if len(arrs) != len(accessors):
        refuse(what, "accessor accounting")
    # mesh/primitive/accessor accounting
    used_acc, used_mesh = [], set()
    for nd in nodes:
        if set(nd) - _NODE_KEYS or "mesh" not in nd:
            refuse(what, "unsupported node (children, skin, camera, extension or no mesh)")
        if nd["mesh"] in used_mesh or not 0 <= nd["mesh"] < len(meshes):
            refuse(what, "two nodes share one mesh or mesh index out of range")
        used_mesh.add(nd["mesh"])
    if used_mesh != set(range(len(meshes))):
        refuse(what, "a mesh is used by no node (extra element)")
    for ms in meshes:
        if set(ms) - _MESH_KEYS:
            refuse(what, "unsupported mesh keys")
        for p in ms["primitives"]:
            if set(p) - _PRIM_KEYS:
                refuse(what, "unsupported primitive keys (targets / extensions)")
            used_acc += list(p["attributes"].values()) + ([p["indices"]] if "indices" in p else [])
            if p.get("material") is not None and not 0 <= p["material"] < len(mats):
                refuse(what, "material index out of range")
    if sorted(used_acc) != list(range(len(accessors))):
        refuse(what, "accessor not used exactly once by the primitives (unused, shared or out of range)")
    return j, vb, arrs, mats


def _decode_glb_product(rel: Release, product: str, ident):
    """ident(node) -> (owner, check_info). visual.glb: feature owner; assets.glb: asset owner."""
    data = rel.keep_bytes[product]
    j, vb, arrs, mats = parse_glb(data, product)
    nodes, meshes, accessors = j.get("nodes", []), j.get("meshes", []), j.get("accessors", [])
    views = j.get("bufferViews", [])
    idm = rel.idmap
    prev = None
    for nd in nodes:
        owner, sortkey = ident(nd)
        if prev is not None and sortkey <= prev:
            refuse(product, "GLB nodes are not strictly sorted by identifier (writer order)")
        prev = sortkey
        ms = meshes[nd["mesh"]]
        flds, vals = {"name": idm.digest(nd.get("name")), "mesh_name": idm.digest(ms.get("name")),
                      "xf": idm.digest({k: nd[k] for k in ("translation", "rotation", "scale", "matrix") if k in nd}),
                      "extras": idm.digest(nd.get("extras")), "nprim": idm.digest(len(ms["primitives"]))}, {}
        for pi, p in enumerate(ms["primitives"]):
            pre = f"p{pi}."
            mat = mats[p["material"]] if p.get("material") is not None else None
            flds[pre + "mode"] = idm.digest(p.get("mode", 4))
            flds[pre + "material"] = idm.digest(mat)
            flds[pre + "attrs"] = idm.digest(sorted(p["attributes"]))
            flds[pre + "has_indices"] = idm.digest("indices" in p)
            names = [(k, p["attributes"][k]) for k in sorted(p["attributes"])] + ([("INDICES", p["indices"])] if "indices" in p else [])
            for k, ai in names:
                a = accessors[ai]
                flds[pre + k] = adigest(arrs[ai])
                flds[pre + k + ".meta"] = idm.digest({kk: a[kk] for kk in ("componentType", "type", "count", "min", "max") if kk in a})
                flds[pre + k + ".view"] = idm.digest(views[a["bufferView"]].get("target"))
                vals[pre + k] = arrs[ai]
        rel.add(product, owner, flds, vals)
    rel.add(product, ("G", "asset"), {"v": idm.digest(j.get("asset"))})
    rel.add(product, ("G", "materials"), {"v": idm.digest(sorted(idm.digest(m) for m in mats))})
    rel.roundtrip[product] = True
    rel.counts[product] = len(nodes)
    return j


def decode_visual(rel: Release):
    def ident(nd):
        ex = nd.get("extras")
        if not isinstance(ex, dict) or not isinstance(ex.get("class"), str) or not isinstance(ex.get("key"), str) \
                or not isinstance(ex.get("source"), str) or not isinstance(ex.get("feature_id"), str):
            refuse("visual.glb", "a node does not name its feature (extras class/source/key/feature_id)")
        o = ("F", ex["class"], f"{ex['source']}\x1f{ex['key']}")
        if o not in rel.feature_by_owner:
            refuse("visual.glb", f"a node for {ex['class']} {ex['key']} that is no feature (orphan)", "ORPHAN_RECORD")
        f = rel.feature_by_owner[o]
        if ex["feature_id"] != f["feature_id"] or nd.get("name") != f["feature_id"]:
            refuse("visual.glb", f"the node of {ex['class']} {ex['key']} carries another feature_id/name than features.arrow", "ORPHAN_RECORD")
        return o, ex["feature_id"]
    j = _decode_glb_product(rel, "visual.glb", ident)
    have = {o for (p, o) in rel.records if p == "visual.glb" and o[0] == "F"}
    want = {o for o, f in rel.feature_by_owner.items() if len(f["positions_q"])}
    if have != want:
        refuse("visual.glb", f"nodes are not exactly the features that have vertices ({len(have ^ want)} differ)", "OWNER_SET")
    fr = (j.get("asset", {}).get("extras") or {}).get("o3e_frame")
    if fr != rel.frame_record:
        refuse("visual.glb", "its o3e_frame differs from the manifest frame", "FRAME")


def decode_assets(rel: Release):
    def ident(nd):
        ex = nd.get("extras")
        if not isinstance(ex, dict) or not isinstance(ex.get("asset_id"), str):
            refuse("assets.glb", "an asset node has no asset_id")
        return ("A", ex["asset_id"]), str(ex.get("name"))      # the writer sorts assets by library NAME
    _decode_glb_product(rel, "assets.glb", ident)


# ---- collision.o3col -------------------------------------------------------------------------------------------------------------------
def o3col_assemble(header: dict, V, T, starts) -> bytes:
    """container writer of o3col@2 (the layout pf.collision_o3col_v2 documents): used for the round trip of a decoded model"""
    hb = canon.canonical_bytes(header)
    hb += b" " * ((8 - (len(hb) + 12) % 8) % 8)
    return (pf.COLLISION_MAGIC_V2 + struct.pack("<I", len(hb)) + hb + np.asarray(V, "<i4").tobytes() + np.asarray(T, "<u4").tobytes()
            + np.asarray(starts, "<u4").tobytes())


def decode_collision(rel: Release):
    data = rel.keep_bytes["collision.o3col"]
    try:
        c = pf.read_o3col(data)
    except Exception as e:                                                   # noqa: BLE001
        refuse("collision.o3col", f"cannot be decoded ({type(e).__name__}: {e})")
    if c["version"] != 2:
        refuse("collision.o3col", "only o3col@2 is supported")
    h = c["header"]
    if h["frame_record"] != rel.frame_record:
        refuse("collision.o3col", "its frame differs from the manifest frame", "FRAME")
    origin = np.array(h["frame_record"]["origin_q"], np.int64)
    q, T, S = c["q"], c["T"], c["S"]
    V = (q - origin)
    ns = len(h["surfaces"])
    st = np.concatenate([[0], np.cumsum(np.bincount(S, minlength=ns))]) if len(S) else np.zeros(ns + 1, np.int64)
    if o3col_assemble(h, V, T, st) != data:
        refuse("collision.o3col", "round trip: re-assembling the decoded model does not reproduce the bytes", "ROUNDTRIP")
    rel.roundtrip["collision.o3col"] = True
    if len(np.unique(V, axis=0)) != len(V):
        refuse("collision.o3col", "vertex table not welded (two rows with identical quanta)", "COLLISION_WELD")
    # owners
    fid_prev = None
    surf_owner = []
    for i, s in enumerate(h["surfaces"]):
        fid = s.get("feature_id")
        if s.get("index") != i or fid not in rel.fid_owner:
            refuse("collision.o3col", "a surface belongs to no feature (orphan) or has a wrong index", "ORPHAN_RECORD")
        if fid_prev is not None and fid <= fid_prev:
            refuse("collision.o3col", "surfaces are not strictly sorted by feature_id (writer order / duplicate surface)", "DUPLICATE_RECORD")
        fid_prev = fid
        surf_owner.append(rel.fid_owner[fid])
    want = {o for o, f in rel.feature_by_owner.items() if len(f["triangles"])}
    if set(surf_owner) != want:
        refuse("collision.o3col", "surfaces are not exactly the features that have triangles", "OWNER_SET")
    # canonical per-surface form: expanded corners + local weld pattern + cross-surface weld classes in owner terms
    ranges = [(int(st[i]), int(st[i + 1])) for i in range(ns)]
    used = np.zeros(len(q), bool)
    local, shared = [], {}
    for i, (a, b) in enumerate(ranges):
        t = T[a:b].ravel()
        used[t] = True
        if not len(t):
            local.append((t, np.zeros(0, np.int64)))
            continue
        u, first, inv = np.unique(t, return_index=True, return_inverse=True)
        order = np.argsort(first, kind="stable")
        rank = np.empty(len(order), np.int64)
        rank[order] = np.arange(len(order))
        pat = rank[inv.ravel()]
        local.append((u[order], pat))                  # first-use ordered vertex ids, per-corner local index
        for lv, v in enumerate(u[order]):
            shared.setdefault(int(v), []).append((i, lv))
    so = [owner_str(o) for o in surf_owner]
    xweld = {i: [] for i in range(ns)}
    for v, lst in shared.items():
        if len(lst) > 1:
            for (i, lv) in lst:
                xweld[i].append((lv, sorted((so[j], lj) for (j, lj) in lst if j != i)))
    for i, (a, b) in enumerate(ranges):
        o = surf_owner[i]
        s = h["surfaces"][i]
        corners = q[T[a:b]] if b > a else np.zeros((0, 3, 3), np.int64)
        meta = {k: v for k, v in s.items() if k not in ("feature_id", "index")}
        rel.add("collision.o3col", o,
                {"meta": rel.idmap.digest(meta), "corners": adigest(corners), "weld": adigest(local[i][1]),
                 "xweld": rel.idmap.digest(sorted(xweld[i]))},
                {"corners": corners})
    unused = np.sort(q[~used], axis=0) if (~used).any() else np.zeros((0, 3), np.int64)
    if len(unused):
        unused = unused[np.lexsort(unused.T[::-1])]
    rel.add("collision.o3col", ("G", "unused_vertices"), {"v": adigest(unused)})
    hdr = {k: v for k, v in h.items() if k not in ("surfaces", "n_vertices", "n_triangles", "n_surfaces")}
    rel.add("collision.o3col", ("G", "header"), {"v": rel.idmap.digest(hdr)})
    rel.counts["collision.o3col"] = ns


# ---- instances.arrow ---------------------------------------------------------------------------------------------------------------
def decode_instances(rel: Release):
    data = rel.keep_bytes["instances.arrow"]
    try:
        ia = pf.read_instances_arrow(data)
    except Exception as e:                                                   # noqa: BLE001
        refuse("instances.arrow", f"cannot be decoded ({type(e).__name__}: {e})")
    if ia["frame_record"] != rel.frame_record:
        refuse("instances.arrow", "its frame differs from the manifest frame", "FRAME")
    try:
        again = pf.instances_arrow(ia["rows"], ia["frame_record"], ia["assets"])
    except Exception as e:                                                   # noqa: BLE001
        refuse("instances.arrow", f"re-encoding failed ({type(e).__name__}: {e})")
    if again != data:
        refuse("instances.arrow", "round trip: re-encoding the decoded model does not reproduce the bytes", "ROUNDTRIP")
    rel.roundtrip["instances.arrow"] = True
    seen = set()
    for r in ia["rows"]:
        fid = r["feature_id"]
        if fid not in rel.fid_owner:
            refuse("instances.arrow", "a row belongs to no feature (orphan)", "ORPHAN_RECORD")
        o = rel.fid_owner[fid]
        if o in seen:
            refuse("instances.arrow", "duplicate row for one feature", "DUPLICATE_RECORD")
        seen.add(o)
        at = dict((a[0], a[1]) for a in rel.feature_by_owner[o]["attributes"])
        if r["class"] != o[1] or at.get("asset_id") != r["asset_id"] \
                or [at.get("anchor_qx"), at.get("anchor_qy"), at.get("anchor_qz")] != [int(v) for v in r["anchor_q"]]:
            refuse("instances.arrow", f"the row of {o[1]} does not match its feature (class / asset_id / anchor)", "OWNER_SET")
        rel.add("instances.arrow", o, {k: rel.idmap.digest(v) for k, v in r.items() if k != "feature_id"}, {"anchor_q": np.asarray(r["anchor_q"], np.int64)})
    want = {o for o, f in rel.feature_by_owner.items() if any(a[0] == "asset_id" for a in f["attributes"])}
    if seen != want:
        refuse("instances.arrow", "the rows are not exactly the features that carry an asset_id", "OWNER_SET")
    rel.add("instances.arrow", ("G", "assets"), {"v": rel.idmap.digest(ia["assets"])})
    rel.add("instances.arrow", ("G", "meta"), {"v": rel.idmap.digest(ia["meta"])})
    rel.counts["instances.arrow"] = len(ia["rows"])


# ---- JSON sidecars: canonical re-encode + record partition ---------------------------------------------------------------------------------
def _sidecar(rel: Release, product: str, enc):
    data = rel.keep_bytes[product]
    doc = loads(data, product)
    if not isinstance(doc, dict):
        refuse(product, "top level is not an object")
    try:
        again = enc(doc)
    except Exception as e:                                                   # noqa: BLE001
        refuse(product, f"re-encoding failed ({type(e).__name__}: {e})")
    if again != data:
        refuse(product, "round trip: re-encoding the decoded document does not reproduce the bytes (non-canonical, float, ordering or extra bytes)", "ROUNDTRIP")
    rel.roundtrip[product] = True
    return _norm_selfref(rel, doc)


def _partition(rel, product, doc, lists: dict, dicts=(), stats_keys=()):
    """lists: top-level key -> function(record) -> owner key tuple (or None = refuse); dicts: top-level keys whose entries are owned per dict key.
    Every other top-level key is ONE global owner ("G", product-part). Returns nothing; counts every record."""
    idm = rel.idmap
    n = 0
    for k, v in doc.items():
        if k in lists:
            fn = lists[k]
            if not isinstance(v, list):
                refuse(product, f"{k} is not a list")
            seen = set()
            for i, r in enumerate(v):
                o = fn(r)
                if o is None:
                    refuse(product, f"a {k} record cannot be mapped to an owner", "UNMAPPED_RECORD")
                if o in seen:
                    refuse(product, f"two {k} records share owner {owner_str(o)} (duplicate)", "DUPLICATE_RECORD")
                seen.add(o)
                if isinstance(r, dict):
                    rel.add(product, o, {fk: idm.digest(fv) for fk, fv in r.items()})
                else:
                    rel.add(product, o, {"v": idm.digest(r)})
                n += 1
            rel.add(product, ("G", f"{k}#set"), {"v": idm.digest(sorted(owner_str(o) for o in seen))})
        elif k in dicts:
            if not isinstance(v, dict):
                refuse(product, f"{k} is not an object")
            for dk, dv in v.items():
                rel.add(product, ("R", k, dk), {"v": idm.digest(dv)})
                n += 1
        else:
            rel.add(product, ("G", k), {"v": idm.digest(v)})
    rel.counts[product] = n


def _fid_owner(rel, product, fid):
    o = rel.fid_owner.get(fid)
    if o is None:
        refuse(product, f"a record names feature {fid!r} that is not in features.arrow (orphan)", "ORPHAN_RECORD")
    return o


def decode_provenance(rel: Release):
    doc = _sidecar(rel, "provenance.json", canon.canonical_bytes)
    # note: _sidecar normalises self-digest references only; fids are normalised by the Idmap during digesting
    raw = loads(rel.keep_bytes["provenance.json"], "provenance.json")
    if doc.get("schema") != "o3e.provenance" or doc.get("schema_version") != 1:
        refuse("provenance.json", "unsupported schema")
    feats = {_fid_owner(rel, "provenance.json", r["feature_id"]) for r in raw.get("features", [])}
    if feats != set(rel.feature_by_owner):
        refuse("provenance.json", "feature records are not exactly the features of features.arrow", "OWNER_SET")
    lists = {"features": lambda r: _fid_owner(rel, "provenance.json", r["feature_id"]),
             "relations": lambda r: ("R", "relation", r["kind"], owner_str(_fid_owner(rel, "provenance.json", r["over"])),
                                     owner_str(_fid_owner(rel, "provenance.json", r["under"])), str(r["relation_id"])),
             "attribution": lambda r: ("R", "attribution", canon.digest_obj(r))}
    _partition(rel, "provenance.json", doc, lists)


def decode_ownership(rel: Release):
    doc = _sidecar(rel, "ownership.json", canon.canonical_bytes)
    if doc.get("schema") != "o3e.ownership_report" or doc.get("schema_version") != 2:
        refuse("ownership.json", "unsupported schema")
    owners = {_fid_owner(rel, "ownership.json", f) for f in doc["owners"]}
    if len(owners) != len(doc["owners"]):
        refuse("ownership.json", "an owner is listed twice", "DUPLICATE_RECORD")
    d2 = dict(doc)
    d2.pop("owners")
    for o in sorted(owners):
        rel.add("ownership.json", o, {"member": rel.idmap.digest(True)})
    cnt = {}

    def st(r):
        k = (owner_str(_fid_owner(rel, "ownership.json", r["upper"])), owner_str(_fid_owner(rel, "ownership.json", r["lower"])))
        cnt[k] = cnt.get(k, 0)
        cnt[k] += 1
        return ("R", "stacked", k[0], k[1], cnt[k] - 1)
    _partition(rel, "ownership.json", d2, {"stacked": st})
    rel.counts["ownership.json"] += len(owners)


def decode_markings(rel: Release):
    from ..real.markings import product as mkp
    doc = _sidecar(rel, "markings.json", canon.canonical_bytes)
    try:
        mkp.decode(rel.keep_bytes["markings.json"])
    except Exception as e:                                                   # noqa: BLE001
        refuse("markings.json", f"its own decoder refuses ({type(e).__name__}: {e})")
    lists = {"markings": lambda r: ("R", "marking", r["marking_id"]), "lane_tables": lambda r: ("R", "lane_table", r["road_key"]),
             "junction_zones": lambda r: ("R", "junction_zone", r["zone_id"], r["road_key"]), "sources": lambda r: ("R", "source", r["source_id"], r["name"])}
    _partition(rel, "markings.json", doc, lists, dicts=("reference_lines",))


def decode_bridges(rel: Release):
    from ..real.bridges import release as brr
    doc = _sidecar(rel, "bridges.json", brr.dumps)
    lists = {"records": lambda r: ("R", "bridge", r["record_id"]), "sources": lambda r: ("R", "source", r["source_id"], r["name"])}
    _partition(rel, "bridges.json", doc, lists)


def decode_materials(rel: Release):
    doc = _sidecar(rel, "materials.json", canon.canonical_bytes)
    if doc.get("schema") != "o3e.materials":
        refuse("materials.json", "unsupported schema")
    asg = {_fid_owner(rel, "materials.json", r[0]) for r in doc["assignments"]}
    if asg != set(rel.feature_by_owner) or len(asg) != len(doc["assignments"]):
        refuse("materials.json", "assignments are not exactly one row per feature", "OWNER_SET")
    lists = {"assignments": lambda r: _fid_owner(rel, "materials.json", r[0]), "materials": lambda r: ("R", "material", r["id"])}
    _partition(rel, "materials.json", doc, lists)


DECODERS = {"features.arrow": decode_features, "visual.glb": decode_visual, "collision.o3col": decode_collision,
            "instances.arrow": decode_instances, "assets.glb": decode_assets, "materials.json": decode_materials,
            "provenance.json": decode_provenance, "ownership.json": decode_ownership, "markings.json": decode_markings,
            "bridges.json": decode_bridges}
ORDER = ("features.arrow", "visual.glb", "collision.o3col", "instances.arrow", "assets.glb", "materials.json", "provenance.json",
         "ownership.json", "markings.json", "bridges.json")


def check_decoder_coverage():
    """a product the build can emit without a decoder must fail loudly (design 3.4 b)"""
    from ..build import admissible_product_sets
    names = set().union(*admissible_product_sets())
    missing = sorted(names - set(DECODERS))
    if missing or set(DECODERS) != set(ORDER):
        raise AssertionError(f"products without a strict decoder: {missing}")


def load_release(path) -> Release:
    """strict decode of every product; raises ReleaseRefusal"""
    rel = Release(path)
    if not rel.dir.is_dir():
        refuse("release", f"{path} is not a directory")
    load_manifest(rel)
    for n in rel.products:
        if n not in DECODERS:
            refuse(n, "a product without a strict decoder", "PRODUCT_SET")
    for n in ORDER:
        if n in rel.products:
            DECODERS[n](rel)
    del rel.keep_bytes
    return rel
