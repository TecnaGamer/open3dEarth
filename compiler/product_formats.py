"""Binary product contracts (BIN-1): authoritative feature table (Apache Arrow IPC file) and collision o3col@2.

Design: compiler/real/DESIGN_BIN1.md. Ownership rule: THIS module is the only encoder/decoder of the release product
bytes `features.arrow` and `collision.o3col` (writers in products*.py call it; every reader calls it). Both carry the
shipped geometry as exact integers: int32 offsets d = p - origin_q of the int64 ECEF quanta p (|d| < 2^31 is
guaranteed by the frame extent, checked here, never assumed), so `origin_q + d` reproduces the authority bit for bit.
No float ever enters an authoritative product. Compression is NOT part of either contract (see compiler/delivery.py).

Versions (readers hard-fail on anything else):
  features.json   o3e.feature collection v1 (canonical JSON, legacy; read-only here, for existing baselines)
  features.arrow  o3e.features v2 (Arrow IPC file, no buffer compression, one record batch, schema below)
  collision.o3col magic O3ECOL\\0\\1 (v1: f64 local ENU, unshared, per-triangle surface index; legacy, read-only)
                  magic O3ECOL\\0\\2 (v2: int32 ECEF-quanta offsets, welded vertices, per-surface triangle ranges)
"""
from __future__ import annotations

import json
import struct

import numpy as np

from . import canon

# ---- features.arrow (o3e.features v2) -------------------------------------------------------------------------------
FEATURES_SCHEMA = "o3e.features"
FEATURES_VERSION = 2
FEATURES_FILE = "features.arrow"
LEGACY_FEATURES_FILE = "features.json"
ARROW_MAGIC = b"ARROW1"
INT32_LIMIT = 2 ** 31
RECORD_KEYS = {"schema", "schema_version", "feature_id", "class", "kind", "frame", "observations", "external_keys",
               "attributes", "assertions", "positions_q", "triangles"}


class ProductFormatError(ValueError):
    """Malformed, truncated, corrupt or unknown-version product bytes."""


# ---- wedge range attributes (GROUND-15/16, design D1c) ---------------------------------------------------------------
WEDGE_KEYS = ("wedge_tri_from", "wedge_tri_count", "wedge_tri_sig")


def wedge_signature(q, tris) -> int:
    """GROUND-16: CRC32 (zlib) of the little-endian int64 bytes of the ECEF-quanta coordinates of the given triangles, in order, 9 values per
    triangle (v0 xyz, v1 xyz, v2 xyz). It depends on the geometry and the ORDER of the block, not on vertex indices (which change when a
    stage re-indexes). Not a security hash: it detects a reordered, shifted or substituted block."""
    import zlib
    q = np.asarray(q, np.int64).reshape(-1, 3)
    t = np.asarray(tris, np.int64).reshape(-1, 3)
    return int(zlib.crc32(np.ascontiguousarray(q[t].astype("<i8")).tobytes()) & 0xFFFFFFFF)


def wedge_attrs(attrs, ntri=None, sig_expected=True):
    """attrs: dict or [[k, v]] -> None (no wedge attribute at all) or (first, count, sig or None).
    Fail-closed: a partial set, non-int values, count <= 0, first < 0 or (when ntri is given) first + count > ntri raise ValueError.
    sig_expected=True (release/build side): from, count and sig must all be present; False (scene encoder): from and count, sig absent."""
    a = dict(attrs or [])
    have = [k for k in WEDGE_KEYS if k in a]
    if not have:
        return None
    need = WEDGE_KEYS if sig_expected else WEDGE_KEYS[:2]
    if sorted(have) != sorted(need):
        raise ValueError(f"wedge attributes {sorted(have)} are not exactly {sorted(need)}")
    for k in have:
        if type(a[k]) is not int:
            raise ValueError(f"wedge attribute {k} is not an int: {a[k]!r}")
    w0, wn = a["wedge_tri_from"], a["wedge_tri_count"]
    if wn <= 0 or w0 < 0 or (ntri is not None and w0 + wn > ntri):
        raise ValueError(f"wedge range ({w0}, {wn}) is invalid for {ntri} triangles")
    sig = a.get("wedge_tri_sig")
    if sig is not None and not 0 <= sig < 2 ** 32:
        raise ValueError(f"wedge_tri_sig {sig} is not a CRC32")
    return w0, wn, sig


def _pa():
    import pyarrow as pa          # imported lazily: only the binary feature product needs it
    return pa


def _arrow_schema(pa, meta: dict):
    tri = pa.list_(pa.list_(pa.uint32(), 3))
    pos = pa.list_(pa.list_(pa.int32(), 3))
    fields = [pa.field("feature_id", pa.string(), False), pa.field("class", pa.string(), False),
              pa.field("kind", pa.string(), False), pa.field("observations", pa.list_(pa.string()), False),
              pa.field("external_keys", pa.list_(pa.list_(pa.string())), False),
              pa.field("attributes", pa.list_(pa.struct([pa.field("key", pa.string(), False),
                                                         pa.field("value_json", pa.string(), False)])), False),
              pa.field("assertions", pa.list_(pa.struct([pa.field("aspect", pa.string(), False),
                                                         pa.field("kind", pa.string(), False)])), False),
              pa.field("positions", pos, False), pa.field("triangles", tri, False)]
    return pa.schema(fields, metadata={k.encode(): v.encode() for k, v in sorted(meta.items())})


def features_arrow(feature_blobs: list, frame_record: dict) -> bytes:
    """Authoritative snapshot (o3e.features v2): every canonical feature record (o3e.feature v1 bytes), sorted by
    feature ID, as one Arrow IPC file. Lossless: read_features_arrow(...)['records'] re-serialize to the input bytes."""
    pa = _pa()
    recs = sorted((json.loads(b) for b in feature_blobs), key=lambda r: r["feature_id"])
    origin = np.array(frame_record["origin_q"], dtype=np.int64)
    frame_digest = canon.digest_obj(frame_record)
    ids = [r["feature_id"] for r in recs]
    if len(set(ids)) != len(ids):
        raise ProductFormatError("duplicate feature_id")
    cols = {k: [] for k in ("feature_id", "class", "kind", "observations", "external_keys", "attributes", "assertions")}
    pos_parts, pos_off, tri_parts, tri_off = [], [0], [], [0]
    for r in recs:
        if set(r) != RECORD_KEYS or r["schema"] != "o3e.feature" or r["schema_version"] != 1:
            raise ProductFormatError(f"{r.get('feature_id')}: not an o3e.feature v1 record")
        if r["frame"] != frame_digest:
            raise ProductFormatError(f"{r['feature_id']}: frame {r['frame']} != {frame_digest}")
        for k in ("feature_id", "class", "kind"):
            cols[k].append(r[k])
        cols["observations"].append(list(r["observations"]))
        for e in r["external_keys"]:
            if not all(isinstance(x, str) for x in e):
                raise ProductFormatError(f"{r['feature_id']}: non-string external key {e!r}")
        cols["external_keys"].append([list(e) for e in r["external_keys"]])
        cols["attributes"].append([{"key": k, "value_json": canon.canonical_bytes(v).decode("utf-8")}
                                   for k, v in r["attributes"]])
        cols["assertions"].append([{"aspect": a, "kind": k} for a, k in r["assertions"]])
        p = np.array(r["positions_q"], dtype=np.int64)
        t = np.array(r["triangles"], dtype=np.int64)
        if p.size % 3 or t.size % 3:
            raise ProductFormatError(f"{r['feature_id']}: positions/triangles not a multiple of 3")
        d = p.reshape(-1, 3) - origin
        if d.size and int(np.abs(d).max()) >= INT32_LIMIT:
            raise ProductFormatError(f"{r['feature_id']}: |p - origin_q| >= 2^31 (outside the frame extent)")
        if t.size and (int(t.min()) < 0 or int(t.max()) >= len(d)):
            raise ProductFormatError(f"{r['feature_id']}: triangle index out of range")
        pos_parts.append(d.astype("<i4").ravel())
        tri_parts.append(t.astype("<u4"))
        pos_off.append(pos_off[-1] + len(d))
        tri_off.append(tri_off[-1] + t.size // 3)
    flat_p = np.concatenate(pos_parts) if pos_parts else np.zeros(0, "<i4")
    flat_t = np.concatenate(tri_parts) if tri_parts else np.zeros(0, "<u4")
    pos = pa.ListArray.from_arrays(pa.array(np.array(pos_off, np.int32)),
                                   pa.FixedSizeListArray.from_arrays(pa.array(flat_p, pa.int32()), 3))
    tri = pa.ListArray.from_arrays(pa.array(np.array(tri_off, np.int32)),
                                   pa.FixedSizeListArray.from_arrays(pa.array(flat_t, pa.uint32()), 3))
    meta = {"o3e.schema": FEATURES_SCHEMA, "o3e.schema_version": str(FEATURES_VERSION),
            "o3e.record_schema": "o3e.feature/1", "o3e.frame": frame_digest,
            "o3e.frame_record": canon.canonical_bytes(frame_record).decode("utf-8"),
            "o3e.positions": "int32 offsets from frame origin_q, ECEF quanta (p = origin_q + d)",
            "o3e.triangles": "uint32 vertex indices local to the feature"}
    schema = _arrow_schema(pa, meta)
    arrays = [pa.array(cols["feature_id"], pa.string()), pa.array(cols["class"], pa.string()),
              pa.array(cols["kind"], pa.string())]
    arrays += [pa.array(cols[k], schema.field(k).type) for k in ("observations", "external_keys", "attributes",
                                                                 "assertions")]
    # ListArray.from_arrays yields nullable-typed fields; cast to the declared non-null child types
    arrays += [pos.cast(schema.field("positions").type), tri.cast(schema.field("triangles").type)]
    batch = pa.RecordBatch.from_arrays(arrays, schema=schema)
    sink = pa.BufferOutputStream()
    opts = pa.ipc.IpcWriteOptions(compression=None, use_threads=False)
    with pa.ipc.new_file(sink, schema, options=opts) as w:
        if len(recs):
            w.write_batch(batch)
    return sink.getvalue().to_pybytes()


def _read_features_arrow(data: bytes) -> dict:
    """-> {"meta", "frame_record", "features": [dict with positions_q (n,3) int64, triangles (m,3) int64]}.
    Fails closed (ProductFormatError) on bad magic, truncation, unknown schema/version or inconsistent layout."""
    pa = _pa()
    if len(data) < 12 or data[:6] != ARROW_MAGIC or data[-6:] != ARROW_MAGIC:
        raise ProductFormatError("features.arrow: not an Arrow IPC file (magic/truncated)")
    try:
        rd = pa.ipc.open_file(pa.py_buffer(data))
        table = rd.read_all()
        table.validate(full=True)
    except (pa.ArrowException, OSError, ValueError) as e:
        raise ProductFormatError(f"features.arrow: unreadable ({type(e).__name__}: {e})") from None
    meta = {k.decode(): v.decode() for k, v in (table.schema.metadata or {}).items()}
    if meta.get("o3e.schema") != FEATURES_SCHEMA or meta.get("o3e.schema_version") != str(FEATURES_VERSION):
        raise ProductFormatError(f"features.arrow: unsupported product {meta.get('o3e.schema')!r} "
                                 f"v{meta.get('o3e.schema_version')!r} (reader knows {FEATURES_SCHEMA} v{FEATURES_VERSION})")
    if meta.get("o3e.record_schema") != "o3e.feature/1":
        raise ProductFormatError(f"features.arrow: unsupported record schema {meta.get('o3e.record_schema')!r}")
    expect = _arrow_schema(pa, meta)
    if not table.schema.equals(expect, check_metadata=False):
        raise ProductFormatError("features.arrow: column layout differs from o3e.features v2")
    frame_record = json.loads(meta["o3e.frame_record"])
    if canon.digest_obj(frame_record) != meta.get("o3e.frame"):
        raise ProductFormatError("features.arrow: frame record does not match its digest")
    origin = np.array(frame_record["origin_q"], dtype=np.int64)
    table = table.combine_chunks()
    n = table.num_rows
    if any(table.column(c).null_count for c in table.column_names):
        raise ProductFormatError("features.arrow: null value in a non-null column")

    def col(name):
        return table.column(name).chunk(0) if table.column(name).num_chunks else None
    feats = []
    if n:
        pc, tc = col("positions"), col("triangles")
        if pc.values.null_count or pc.values.values.null_count or tc.values.null_count or tc.values.values.null_count:
            raise ProductFormatError("features.arrow: null coordinate or index")
        poff = pc.offsets.to_numpy()
        toff = tc.offsets.to_numpy()
        P = pc.values.values.to_numpy(zero_copy_only=False).astype(np.int64).reshape(-1, 3) + origin
        T = tc.values.values.to_numpy(zero_copy_only=False).astype(np.int64).reshape(-1, 3)
        py = {k: table.column(k).to_pylist() for k in ("feature_id", "class", "kind", "observations", "external_keys",
                                                        "attributes", "assertions")}
        for i in range(n):
            p = P[poff[i]:poff[i + 1]]
            t = T[toff[i]:toff[i + 1]]
            if t.size and int(t.max()) >= len(p):
                raise ProductFormatError(f"features.arrow: {py['feature_id'][i]}: triangle index out of range")
            feats.append({"schema": "o3e.feature", "schema_version": 1, "feature_id": py["feature_id"][i],
                          "class": py["class"][i], "kind": py["kind"][i], "frame": meta["o3e.frame"],
                          "observations": py["observations"][i], "external_keys": py["external_keys"][i],
                          "attributes": [[a["key"], json.loads(a["value_json"])] for a in py["attributes"][i]],
                          "assertions": [[a["aspect"], a["kind"]] for a in py["assertions"][i]],
                          "positions_q": p, "triangles": t})
        ids = py["feature_id"]
        if ids != sorted(ids) or len(set(ids)) != len(ids):
            raise ProductFormatError("features.arrow: feature IDs not strictly sorted")
    return {"meta": meta, "frame_record": frame_record, "features": feats}


def _read_features_json(data: bytes) -> dict:
    """Legacy o3e.feature collection v1 (features.json) -> same shape as read_features_arrow (frame_record None)."""
    try:
        doc = json.loads(data)
    except ValueError as e:
        raise ProductFormatError(f"features.json: unreadable ({e})") from None
    if not isinstance(doc, dict) or doc.get("schema") != "o3e.feature" or doc.get("schema_version") != 1 \
            or doc.get("collection") is not True:
        raise ProductFormatError("features.json: not an o3e.feature v1 collection")
    feats = []
    for r in doc["features"]:
        r = dict(r)
        r["positions_q"] = np.array(r["positions_q"], dtype=np.int64).reshape(-1, 3)
        r["triangles"] = np.array(r["triangles"], dtype=np.int64).reshape(-1, 3)
        feats.append(r)
    return {"meta": {"o3e.schema": "o3e.feature", "o3e.schema_version": "1"}, "frame_record": None, "features": feats}


def feature_record_bytes(f: dict) -> bytes:
    """Canonical o3e.feature v1 bytes of a decoded feature (inverse of the table encoding; audit/round trip)."""
    r = dict(f)
    r["positions_q"] = [int(v) for v in np.asarray(f["positions_q"]).ravel()]
    r["triangles"] = [int(v) for v in np.asarray(f["triangles"]).ravel()]
    return canon.canonical_bytes(r)


def find_features(rel_dir):
    """(file name, decoded) of the release's feature product: features.arrow (v2) else legacy features.json (v1).
    A release that carries both is ambiguous and refused."""
    from pathlib import Path
    rel = Path(rel_dir)
    a, j = rel / FEATURES_FILE, rel / LEGACY_FEATURES_FILE
    if a.is_file() and j.is_file():
        raise ProductFormatError(f"{rel}: both {FEATURES_FILE} and {LEGACY_FEATURES_FILE} present")
    if a.is_file():
        return FEATURES_FILE, read_features_arrow(a.read_bytes())
    if j.is_file():
        return LEGACY_FEATURES_FILE, read_features_json(j.read_bytes())
    raise ProductFormatError(f"{rel}: no feature product")


def read_features(rel_dir) -> list:
    return find_features(rel_dir)[1]["features"]


def read_feature_records(rel_dir) -> list:
    """The release's feature records in their canonical JSON shape (flat int lists), whichever product version."""
    return [json.loads(feature_record_bytes(f)) for f in read_features(rel_dir)]


# ---- collision.o3col ------------------------------------------------------------------------------------------------
COLLISION_MAGIC_V1 = b"O3ECOL\x00\x01"
COLLISION_MAGIC_V2 = b"O3ECOL\x00\x02"
COLLISION_SCHEMA = "o3e.collision"
COLLISION_VERSION = 2


def collision_o3col_v2(features: list, frame_record: dict, surface_fields) -> bytes:
    """Layout (little-endian): magic(8) | u32 header_len | canonical JSON header, space-padded so the arrays start
    8-aligned | int32 vertices (n,3) = ECEF quanta - origin_q, welded (identical quanta -> one vertex, first-
    occurrence order over features sorted by ID) | u32 triangles (m,3) | u32 surface_start (s+1): triangles
    [surface_start[i], surface_start[i+1]) belong to surface i. surface_fields(f) -> dict of per-surface fields.
    Decode to local ENU metres exactly as the authority: LocalFrame(frame_record).ecef_q_to_local(origin_q + d)."""
    features = sorted((f for f in features if len(f["triangles"])), key=lambda f: f["feature_id"])
    origin = np.array(frame_record["origin_q"], dtype=np.int64)
    table, Ps, Ts, starts = [], [], [], [0]
    base = 0
    for i, f in enumerate(features):
        p = np.asarray(f["positions_q"], np.int64).reshape(-1, 3)
        Ps.append(p)
        Ts.append(np.asarray(f["triangles"], np.int64).reshape(-1, 3) + base)
        base += len(p)
        starts.append(starts[-1] + len(Ts[-1]))
        table.append(dict(surface_fields(f), index=i, feature_id=f["feature_id"]))
    P = np.concatenate(Ps) if Ps else np.zeros((0, 3), np.int64)
    T = np.concatenate(Ts) if Ts else np.zeros((0, 3), np.int64)
    d = P - origin
    if d.size and int(np.abs(d).max()) >= INT32_LIMIT:
        raise ProductFormatError("collision: |p - origin_q| >= 2^31 (outside the frame extent)")
    if len(d):
        uniq, first, inv = np.unique(d, axis=0, return_index=True, return_inverse=True)
        order = np.argsort(first, kind="stable")            # first-occurrence order: deterministic, locality kept
        rank = np.empty(len(order), np.int64)
        rank[order] = np.arange(len(order))
        V = uniq[order]
        T = rank[inv.ravel()][T]
    else:
        V = d
    header = canon.canonical_bytes({
        "schema": COLLISION_SCHEMA, "schema_version": COLLISION_VERSION, "format": "o3col@2",
        "frame": canon.digest_obj(frame_record), "frame_record": frame_record,
        "vertex_encoding": "int32 ECEF quanta minus frame origin_q; local ENU = LocalFrame.ecef_q_to_local(origin_q+d)",
        "units": "quantum 2^quantum_exp m (frame_record.crs)", "index_dtype": "<u4",
        "n_vertices": int(len(V)), "n_triangles": int(len(T)), "n_surfaces": len(table),
        "notes": "water_surface: fluid boundary, not a solid floor", "surfaces": table})
    header += b" " * ((8 - (len(header) + 12) % 8) % 8)
    return (COLLISION_MAGIC_V2 + struct.pack("<I", len(header)) + header + V.astype("<i4").tobytes()
            + T.astype("<u4").tobytes() + np.array(starts, "<u4").tobytes())


def _read_o3col(data: bytes) -> dict:
    """Both versions -> {"version", "header", "q" (n,3) int64 ECEF quanta or None (v1), "V_enu" (n,3) f64 or None
    (v2: caller decodes q with its frame), "T" (m,3) int64, "S" (m,) int64 surface index per triangle}."""
    if len(data) < 12:
        raise ProductFormatError("collision.o3col: truncated")
    magic = data[:8]
    if magic not in (COLLISION_MAGIC_V1, COLLISION_MAGIC_V2):
        raise ProductFormatError(f"collision.o3col: unknown magic/version {magic!r}")
    (hl,) = struct.unpack_from("<I", data, 8)
    if 12 + hl > len(data):
        raise ProductFormatError("collision.o3col: truncated header")
    try:
        header = json.loads(data[12:12 + hl])
    except ValueError as e:
        raise ProductFormatError(f"collision.o3col: header unreadable ({e})") from None
    o = 12 + hl
    if magic == COLLISION_MAGIC_V1:
        nv, nt = header["n_vertices"], header["n_triangles"]
        need = o + nv * 24 + nt * 16
        if need != len(data):
            raise ProductFormatError("collision.o3col: trailing or missing bytes")
        V = np.frombuffer(data, "<f8", nv * 3, o).reshape(nv, 3)
        T = np.frombuffer(data, "<u4", nt * 3, o + nv * 24).reshape(nt, 3).astype(np.int64)
        S = np.frombuffer(data, "<u4", nt, o + nv * 24 + nt * 12).astype(np.int64)
        if nt and (int(T.max()) >= nv or int(S.max()) >= len(header["surfaces"])):
            raise ProductFormatError("collision.o3col: index out of range")
        return {"version": 1, "header": header, "q": None, "V_enu": V, "T": T, "S": S}
    if header.get("schema") != COLLISION_SCHEMA or header.get("schema_version") != COLLISION_VERSION:
        raise ProductFormatError(f"collision.o3col: unsupported header {header.get('schema')!r} "
                                 f"v{header.get('schema_version')!r}")
    if canon.digest_obj(header["frame_record"]) != header["frame"]:
        raise ProductFormatError("collision.o3col: frame record does not match its digest")
    nv, nt, ns = header["n_vertices"], header["n_triangles"], header["n_surfaces"]
    if ns != len(header["surfaces"]) or o % 8:
        raise ProductFormatError("collision.o3col: inconsistent header")
    need = o + nv * 12 + nt * 12 + (ns + 1) * 4
    if need != len(data):
        raise ProductFormatError(f"collision.o3col: {len(data)} bytes, layout needs {need} (truncated or trailing)")
    d = np.frombuffer(data, "<i4", nv * 3, o).reshape(nv, 3).astype(np.int64)
    T = np.frombuffer(data, "<u4", nt * 3, o + nv * 12).reshape(nt, 3).astype(np.int64)
    st = np.frombuffer(data, "<u4", ns + 1, o + nv * 12 + nt * 12).astype(np.int64)
    if st[0] != 0 or st[-1] != nt or np.any(np.diff(st) < 0):
        raise ProductFormatError("collision.o3col: surface ranges not monotone over all triangles")
    if nt and int(T.max()) >= nv:
        raise ProductFormatError("collision.o3col: triangle index out of range")
    S = np.repeat(np.arange(ns, dtype=np.int64), np.diff(st))
    q = d + np.array(header["frame_record"]["origin_q"], dtype=np.int64)
    return {"version": 2, "header": header, "q": q, "V_enu": None, "T": T, "S": S}


def collision_enu(col: dict, frame) -> np.ndarray:
    """Local ENU metres of a decoded collision product (v2: the authority's own decode of the shipped quanta)."""
    if col["version"] == 1:
        return col["V_enu"]
    if canon.digest_obj(col["header"]["frame_record"]) != frame.digest:
        raise ProductFormatError("collision.o3col: frame differs from the release frame")
    return frame.ecef_q_to_local(col["q"]) if len(col["q"]) else np.zeros((0, 3))


def _fail_closed(fn, label):
    def wrapped(data: bytes):
        try:
            return fn(data)
        except ProductFormatError:
            raise
        except (KeyError, TypeError, IndexError, ValueError, AttributeError) as e:   # malformed structure, not code
            raise ProductFormatError(f"{label}: malformed ({type(e).__name__}: {e})") from None
    wrapped.__doc__ = fn.__doc__
    wrapped.__name__ = fn.__name__.lstrip("_")
    return wrapped


read_features_arrow = _fail_closed(_read_features_arrow, "features.arrow")
read_features_json = _fail_closed(_read_features_json, "features.json")
read_o3col = _fail_closed(_read_o3col, "collision.o3col")


# ---- instances.arrow (o3e.instances v1, M3-V; design compiler/real/DESIGN_M3V.md) -----------------------------------
# DERIVED product (never authority): one row per instance feature, rebuilt from feature records only
# (compiler/real/assets/instances.instance_rows). Anchor = exact int32 offset of the attribute anchor_q (ECEF quanta)
# from frame origin_q; yaw in milli-degrees; per-axis scale in ppm of the asset's nominal size (asset x, y, z).
INSTANCES_SCHEMA = "o3e.instances"
INSTANCES_VERSION = 1
INSTANCES_FILE = "instances.arrow"


def _instances_schema(pa, meta: dict):
    f = [pa.field("feature_id", pa.string(), False), pa.field("class", pa.string(), False),
         pa.field("asset_id", pa.string(), False), pa.field("anchor", pa.list_(pa.int32(), 3), False),
         pa.field("yaw_mdeg", pa.int32(), False), pa.field("scale_ppm", pa.list_(pa.int32(), 3), False),
         pa.field("height_mm", pa.int32(), False), pa.field("crown_diameter_mm", pa.int32(), False),
         pa.field("seed", pa.uint32(), False), pa.field("kind", pa.string(), False),
         pa.field("visual", pa.string(), False), pa.field("collision", pa.string(), False)]
    return pa.schema(f, metadata={k.encode(): v.encode() for k, v in sorted(meta.items())})


def instances_arrow(rows: list, frame_record: dict, asset_index: list) -> bytes:
    pa = _pa()
    rows = sorted(rows, key=lambda r: r["feature_id"])
    ids = [r["feature_id"] for r in rows]
    if len(set(ids)) != len(ids):
        raise ProductFormatError("instances: duplicate feature_id")
    known = {a["asset_id"] for a in asset_index}
    origin = np.array(frame_record["origin_q"], dtype=np.int64)
    anc = np.array([r["anchor_q"] for r in rows], dtype=np.int64).reshape(-1, 3) - origin
    if anc.size and int(np.abs(anc).max()) >= INT32_LIMIT:
        raise ProductFormatError("instances: |anchor - origin_q| >= 2^31")
    for r in rows:
        if r["asset_id"] not in known:
            raise ProductFormatError(f"instances: {r['feature_id']}: unknown asset {r['asset_id']}")
        if not 0 <= r["yaw_mdeg"] < 360000 or not 0 <= r["seed"] < 2 ** 32:
            raise ProductFormatError(f"instances: {r['feature_id']}: yaw/seed out of range")
    meta = {"o3e.schema": INSTANCES_SCHEMA, "o3e.schema_version": str(INSTANCES_VERSION),
            "o3e.frame": canon.digest_obj(frame_record),
            "o3e.frame_record": canon.canonical_bytes(frame_record).decode("utf-8"),
            "o3e.assets": canon.canonical_bytes(asset_index).decode("utf-8"),
            "o3e.anchor": "int32 offsets from frame origin_q, ECEF quanta (ground anchor = asset origin)",
            "o3e.derived_from": "features.arrow attributes (asset_id, anchor_q, yaw_mdeg, height_mm, ...)"}
    schema = _instances_schema(pa, meta)
    fx3 = lambda a: pa.FixedSizeListArray.from_arrays(pa.array(np.asarray(a, "<i4").ravel(), pa.int32()), 3)
    arrays = [pa.array(ids, pa.string()), pa.array([r["class"] for r in rows], pa.string()),
              pa.array([r["asset_id"] for r in rows], pa.string()), fx3(anc),
              pa.array([r["yaw_mdeg"] for r in rows], pa.int32()),
              fx3(np.array([r["scale_ppm"] for r in rows], np.int64).reshape(-1, 3)),
              pa.array([r["height_mm"] for r in rows], pa.int32()),
              pa.array([r["crown_diameter_mm"] for r in rows], pa.int32()),
              pa.array([r["seed"] for r in rows], pa.uint32()), pa.array([r["kind"] for r in rows], pa.string()),
              pa.array([r["visual"] for r in rows], pa.string()), pa.array([r["collision"] for r in rows], pa.string())]
    arrays = [a.cast(schema.field(i).type) for i, a in enumerate(arrays)]
    batch = pa.RecordBatch.from_arrays(arrays, schema=schema)
    sink = pa.BufferOutputStream()
    with pa.ipc.new_file(sink, schema, options=pa.ipc.IpcWriteOptions(compression=None, use_threads=False)) as w:
        w.write_batch(batch)
    return sink.getvalue().to_pybytes()


def _read_instances_arrow(data: bytes) -> dict:
    """-> {"meta", "frame_record", "assets", "rows": [dict with anchor_q absolute ECEF quanta]}; fails closed."""
    pa = _pa()
    if len(data) < 12 or data[:6] != ARROW_MAGIC or data[-6:] != ARROW_MAGIC:
        raise ProductFormatError("instances.arrow: not an Arrow IPC file (magic/truncated)")
    try:
        table = pa.ipc.open_file(pa.py_buffer(data)).read_all()
        table.validate(full=True)
    except (pa.ArrowException, OSError, ValueError) as e:
        raise ProductFormatError(f"instances.arrow: unreadable ({type(e).__name__}: {e})") from None
    meta = {k.decode(): v.decode() for k, v in (table.schema.metadata or {}).items()}
    if meta.get("o3e.schema") != INSTANCES_SCHEMA or meta.get("o3e.schema_version") != str(INSTANCES_VERSION):
        raise ProductFormatError(f"instances.arrow: unsupported product {meta.get('o3e.schema')!r} "
                                 f"v{meta.get('o3e.schema_version')!r}")
    if not table.schema.equals(_instances_schema(pa, meta), check_metadata=False):
        raise ProductFormatError("instances.arrow: column layout differs from o3e.instances v1")
    frame_record = json.loads(meta["o3e.frame_record"])
    if canon.digest_obj(frame_record) != meta.get("o3e.frame"):
        raise ProductFormatError("instances.arrow: frame record does not match its digest")
    origin = np.array(frame_record["origin_q"], dtype=np.int64)
    cols = table.to_pylist()
    rows = []
    for r in cols:
        r = dict(r)
        r["anchor_q"] = [int(a) + int(o) for a, o in zip(r.pop("anchor"), origin)]
        rows.append(r)
    ids = [r["feature_id"] for r in rows]
    if ids != sorted(ids) or len(set(ids)) != len(ids):
        raise ProductFormatError("instances.arrow: feature IDs not strictly sorted")
    return {"meta": meta, "frame_record": frame_record, "assets": json.loads(meta["o3e.assets"]), "rows": rows}


read_instances_arrow = _fail_closed(_read_instances_arrow, "instances.arrow")
