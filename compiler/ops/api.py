"""The ONE op-writing library (UI-1, research/places/ui1/DESIGN.md I1): every byte of an o3e.ops/1 layer file is written
here. The CLI (`compiler ops`), the local UI server and generator agents all call these functions.

Failure model: every function raises `schema.OpsError` (stable code, op id). `InvalidOps` is the subclass raised when a
document or an op failed validation (it carries the full problem list, like the CLI's {"status": "ERROR", "problems": [...]}
output); other OpsErrors are I/O, parse or staleness failures.

Concurrency: a write is read-modify-write under an exclusive flock on the layer's parent directory (cooperating processes:
CLI, server, agents). `expected_sha` makes the write compare-and-set against the bytes the caller last saw.
"""
from __future__ import annotations

import contextlib
import fcntl
import hashlib
import json
import os
import re
from pathlib import Path

from .. import canon
from . import safeio
from . import schema as S


class InvalidOps(S.OpsError):
    """validation problems (not an I/O failure); .problems is the complete list"""


def _invalid(problems):
    first = problems[0]
    return InvalidOps(first.get("code", "OPS_BAD_VALUE"), first.get("message", ""), first.get("op"), problems)


def sha256_hex(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


SHA_RE = re.compile(r"[0-9a-f]{64}\Z")


def valid_sha(v) -> bool:
    """THE validator of a layer sha the caller says it last read: exactly 64 lower-case hex digits (EDIT-19 9)"""
    return isinstance(v, str) and SHA_RE.match(v) is not None


@contextlib.contextmanager
def layer_lock(path):
    """exclusive advisory lock on the layer's directory (not on the layer file: that is replaced by rename)"""
    try:
        fd = safeio.open_dir(os.path.abspath(Path(path).parent))
    except OSError as e:
        raise S.OpsError("OPS_BAD_VALUE", f"cannot open the directory of {os.fspath(path)}: {e.strerror or e}") from None
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield fd                                       # EDIT-15 18: every read and write of the locked operation is made RELATIVE to this fd
    finally:
        os.close(fd)                                   # closing releases the lock


def _read_locked(dfd: int, path) -> bytes:
    """THE reader inside a locked operation: the layer is opened by name relative to the locked directory descriptor (no pathname
    is resolved again), under the same rules as S.read_file"""
    name = Path(path).name
    try:
        fd = os.open(name, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=dfd)
        try:
            return safeio.read_regular_fd(fd, S.MAX_BYTES, True)
        except safeio.SafeIOError as e:
            raise S.OpsError("OPS_BAD_JSON", f"{os.fspath(path)}: {e}") from None
    except OSError as e:
        raise S.OpsError("OPS_BAD_JSON", f"cannot read {os.fspath(path)}: {e.strerror or e}") from None


def _write_locked(dfd: int, path, out: bytes):
    """THE writer inside a locked operation (relative to the locked descriptor). A failure BEFORE the rename is a plain error and
    the old bytes stay; a failure AFTER it is OPS_WRITE_UNCERTAIN carrying the sha of the bytes now in place (clients reconcile)."""
    try:
        safeio.write_in_dir(dfd, Path(path).name, out)
    except safeio.CommittedWriteError as e:
        err = S.OpsError("OPS_WRITE_UNCERTAIN", f"the layer was replaced but its durability is uncertain: {e.strerror or e}")
        err.intended_sha = sha256_hex(out)
        raise err from None
    except OSError as e:
        raise S.OpsError("OPS_BAD_VALUE", f"cannot write {os.fspath(path)}: {e.strerror or e}") from None


def _load_valid(raw: bytes, region=None) -> S.Document:
    """the EXISTING document, validated like a reader would before anything is appended to it (EDIT-15 17): a layer with a bad
    header, a parse or static problem, or non-canonical bytes is never silently repaired by the next write"""
    doc = S.parse(raw)
    bbox = region["bbox_mm"] if region and doc.header.get("coords") == "region_mm" else None
    probs = S.check_static(doc, bbox, region["name"] if region else None)
    if not probs and S.canonical_bytes(doc) != raw:
        probs.append({"code": "OPS_NOT_CANONICAL", "op": None, "message": "the existing layer is not canonical; run `ops fmt`"})
    if probs:
        raise _invalid(probs)
    return doc


def _shape(ops) -> None:
    """a gesture's ops are plain JSON objects with hashable scalar discriminators BEFORE anything groups or indexes them (EDIT-15 17)"""
    for o in ops:
        if not isinstance(o, dict) or not isinstance(o.get("op", ""), str) or not isinstance(o.get("id", ""), str):
            raise _invalid([{"code": "OPS_BAD_VALUE", "op": None, "message": "every op is an object with a text id and a text op"}])


# ---- reading -----------------------------------------------------------------------------------------------------------
def _editor_channel(ops, gate) -> None:
    """RULES-3 finding 6: zone.set / rule.set are written through the CLI / API only. A write that carries a window `gate` (the sealed editor channel) may not ADD one:
    the editor's request allowlist (ops/ui/server.py REQ_KEYS) cannot express a rule (no knob / index / scope / value / order), so a half-expressible zone must not reach the
    writer either. RULES-5: nor may it REMOVE one (`_editor_removal`, remove_op and removal-only batches included): the editor cannot see a rule's scope or effect, so deleting a rule
    or a zone with its rules is a CLI / API action too. A layer that already holds them still loads and its other ops can be edited."""
    if gate is not None and any(isinstance(o, dict) and o.get("op") in S.V3_OPS for o in ops):
        raise S.OpsError("OPS_NOT_EDITABLE", "zone and rule ops cannot be added through the editor yet (use `ops append` / the API)", next(
            (o.get("id") for o in ops if isinstance(o, dict) and o.get("op") in S.V3_OPS and isinstance(o.get("id"), str) and S.ID_RE.match(o["id"])), None))


def _editor_removal(doc, remove_ids, gate) -> None:
    """RULES-5: a write carrying the window gate may not remove a zone.set / rule.set op (also as a removal-only batch)"""
    if gate is None:
        return
    ids = set(remove_ids)
    for o in doc.ops:
        if o.get("id") in ids and o.get("op") in S.V3_OPS:
            raise S.OpsError("OPS_NOT_EDITABLE", "zone and rule ops cannot be removed through the editor yet (use `ops remove` / the API)",
                             o["id"] if isinstance(o.get("id"), str) and S.ID_RE.match(o["id"]) else None)


def read_doc(path, region=None, canonical=False):
    """-> (raw bytes, Document, problems). problems = static check (with the region's bbox/name when given)."""
    raw = S.read_file(path)
    doc = S.parse(raw)
    bbox = region["bbox_mm"] if region else None
    probs = S.check_static(doc, bbox if doc.header.get("coords") == "region_mm" else None,
                           region["name"] if region else None)
    if canonical and not probs and S.canonical_bytes(doc) != raw:
        probs.append({"code": "OPS_NOT_CANONICAL", "op": None, "message": "run `ops fmt`"})
    return raw, doc, probs


def load_layer(path, region=None) -> dict:
    """snapshot for a reader: {"sha256", "header", "ops", "problems"} (never raises for validation problems)"""
    raw, doc, probs = read_doc(path, region, canonical=True)
    return {"sha256": sha256_hex(raw), "header": doc.header, "ops": doc.ops, "problems": probs}


# ---- writing -----------------------------------------------------------------------------------------------------------
def new_layer(file, layer, region_name, created, authors=(), coords="region_mm", gate=None) -> str:
    h = {"schema": S.OPS_SCHEMA, "schema_version": S.OPS_SCHEMA_VERSION, "layer": layer, "region": region_name,
         "coords": coords, "created": created, "terms": S.TERMS_REF, "authors": sorted(set(authors))}
    doc = S.Document(h, [])
    probs = S.check_static(doc)
    if probs:
        raise _invalid(probs)
    if gate:
        gate(doc.header, doc.ops)                      # EDIT-21 4: the header is gated like every other postimage, BEFORE anything is written
    with layer_lock(file) as dfd:
        if Path(file).exists():
            raise _invalid([{"code": "OPS_BAD_VALUE", "message": "file exists"}])
        _write_locked(dfd, file, S.canonical_bytes(doc))
    return canon.digest_bytes(S.canonical_bytes(doc))


def fmt_layer(file, check=False) -> dict:
    """canonicalise in place -> {"changed", "sha256", "canonical"}; with check=True nothing is written"""
    with layer_lock(file) as dfd:
        raw = _read_locked(dfd, file)
        doc = S.parse(raw)
        probs = S.check_static(doc)
        if probs:
            raise _invalid(probs)
        new = S.canonical_bytes(doc)
        changed = new != raw
        if changed and not check:
            _write_locked(dfd, file, new)
    return {"changed": changed, "sha256": canon.digest_bytes(new), "canonical": not (changed and check)}


def _finalize(header, ops, region=None, gate=None) -> bytes:
    """canonical bytes of header+ops, validated THE WAY A READER WILL SEE THEM: the bytes are parsed back (per-op field,
    value and id checks live in parse) and statically checked, so an op that was never parsed (a dict from a browser or an
    agent) cannot reach the file unvalidated. Raises InvalidOps."""
    # o3e.ops/3 (RULES-1) is a strict superset of /2: written as version 3 only when it uses zone.set / rule.set.
    # o3e.ops/2 is a strict superset of /1: a file is written as version 2 only when it uses a /2 op (so old readers still read
    # every file that does not), and as version 1 otherwise (EDIT-9, edit7 DESIGN 2.3)
    if not isinstance(ops, list):
        raise _invalid([{"code": "OPS_BAD_VALUE", "op": None, "message": "ops must be a list"}])
    _shape(ops)
    header = dict(header, schema_version=3 if any(isinstance(o, dict) and o.get("op") in S.V3_OPS for o in ops) else 2 if any(
        isinstance(o, dict) and (o.get("op") in S.V2_OPS or (isinstance(o.get("set"), dict) and "roof" in o["set"])) for o in ops) else 1)
    try:
        out = S.canonical_bytes(S.Document(header, ops))
        doc = S.parse(out)
    except S.OpsError as e:
        raise _invalid(e.problems) from None
    except (TypeError, ValueError, OverflowError, RecursionError, UnicodeError, KeyError, AttributeError) as e:
        raise _invalid([{"code": "OPS_BAD_VALUE", "op": None, "message": f"the op cannot be encoded ({type(e).__name__})"}]) from None
    bbox = region["bbox_mm"] if region and header.get("coords") == "region_mm" else None
    probs = S.check_static(doc, bbox, region["name"] if region else None)
    if probs:
        raise _invalid(probs)
    if gate is not None:                      # EDIT-19: the gate sees the complete, validated POSTIMAGE (never only the incoming op)
        gate(doc.header, doc.ops)
    return out


def validate_op(op: dict, header: dict | None = None, existing_ops=(), region=None, gate=None) -> list:
    """problems the op would cause if appended to a layer with this header (default: a neutral header) and these ops"""
    h = header or {"schema": S.OPS_SCHEMA, "schema_version": S.OPS_SCHEMA_VERSION, "layer": "validate", "region": "x",
                   "coords": "region_mm", "created": "2000-01-01", "terms": S.TERMS_REF, "authors": []}
    try:
        _editor_channel([op], gate)
        _finalize(h, list(existing_ops) + [op], region, gate)
    except InvalidOps as e:
        return e.problems
    except S.OpsError as e:
        return e.problems
    return []


def append_op(path, op: dict, expected_sha: str | None = None, gate=None, region=None) -> dict:
    """append ONE op; returns {"sha256", "ops"}. Nothing is written on any failure. `gate(header, ops)` sees the whole postimage and
    may raise OpsError (EDIT-19)."""
    with layer_lock(path) as dfd:
        raw = _read_locked(dfd, path)
        _expect(raw, expected_sha)
        doc = _load_valid(raw, region)
        _shape([op])
        _editor_channel([op], gate)
        ops = list(doc.ops) + [op]
        out = _finalize(doc.header, ops, region, gate)
        _write_locked(dfd, path, out)
    return {"sha256": sha256_hex(out), "ops": len(ops)}


def append_ops(path, ops: list, expected_sha: str | None = None, gate=None, region=None, remove_ids=()) -> dict:
    """apply ONE gesture atomically: remove `remove_ids` (ops the gesture supersedes) and append `ops`; all or none, one lock,
    one stale check (EDIT-7 E6). A batch has something to add or something to remove."""
    remove_ids = list(remove_ids)
    if not isinstance(ops, list) or not all(isinstance(i, str) for i in remove_ids) or (not ops and not remove_ids) \
            or len(set(remove_ids)) != len(remove_ids):
        raise S.OpsError("OPS_BAD_VALUE", "a batch adds ops or removes distinct op ids")
    _shape(ops)
    _editor_channel(ops, gate)
    with layer_lock(path) as dfd:
        raw = _read_locked(dfd, path)
        _expect(raw, expected_sha)
        doc = _load_valid(raw, region)
        _editor_removal(doc, remove_ids, gate)
        have = {o.get("id") for o in doc.ops}
        for i in remove_ids:
            if i not in have:
                raise S.OpsError("OPS_ORPHAN", f"no op with id {i!r} in the layer", i if S.ID_RE.match(str(i)) else None)
        allops = [o for o in doc.ops if o.get("id") not in set(remove_ids)] + list(ops)
        out = _finalize(doc.header, allops, region, gate)
        _write_locked(dfd, path, out)
    return {"sha256": sha256_hex(out), "ops": len(allops), "added": len(ops), "removed": len(remove_ids)}


def remove_op(path, op_id: str, expected_sha: str | None = None, region=None, gate=None) -> dict:
    if not isinstance(op_id, str):
        raise S.OpsError("OPS_BAD_VALUE", "the op id is text")
    with layer_lock(path) as dfd:
        raw = _read_locked(dfd, path)
        _expect(raw, expected_sha)
        doc = _load_valid(raw, region)
        _editor_removal(doc, [op_id], gate)
        ops = [o for o in doc.ops if o.get("id") != op_id]
        if len(ops) == len(doc.ops):
            raise S.OpsError("OPS_ORPHAN", f"no op with id {op_id!r} in the layer", op_id if S.ID_RE.match(str(op_id)) else None)
        out = _finalize(doc.header, ops, region, gate)
        _write_locked(dfd, path, out)
    return {"sha256": sha256_hex(out), "ops": len(ops)}


def review_mark(path, op_id, bbox, author, author_class, intent=None, expected_sha=None, gate=None, region=None) -> dict:
    op = {"id": op_id, "op": "review-mark", "area": {"bbox": [int(v) for v in bbox]}, "author": author,
          "author_class": author_class}
    if intent:
        op["intent"] = intent
    return append_op(path, op, expected_sha, gate, region)


def _expect(raw: bytes, expected_sha):
    if expected_sha is not None and not valid_sha(expected_sha):
        raise S.OpsError("OPS_BAD_VALUE", "base_sha must be the 64 lower-case hex digits of the layer the page last read")
    if expected_sha is not None and sha256_hex(raw) != expected_sha:
        raise S.OpsError("OPS_STALE", "the layer changed since this snapshot was read (reload and retry); nothing was written")


# ---- checking and comparing ---------------------------------------------------------------------------------------------
def check_layer(path, region=None, data_root=None, keep=None) -> dict:
    """the `ops check` result dict; raises InvalidOps / OpsError on failure"""
    raw, doc, probs = read_doc(path, region, canonical=True)
    if probs:
        raise _invalid(probs)
    res = {"status": "OK", "layer": doc.layer, "ops": len(doc.ops), "sha256": canon.digest_bytes(raw)}
    if region is None:
        return res
    from . import check_region
    return dict(res, binding=check_region.run(doc, raw, region, Path(data_root), keep))


def diff_docs(da: S.Document, db: S.Document) -> dict:
    A, B = {o["id"]: o for o in da.ops}, {o["id"]: o for o in db.ops}
    return {"status": "OK", "added": sorted(set(B) - set(A)), "removed": sorted(set(A) - set(B)),
            "changed": sorted(i for i in set(A) & set(B) if A[i] != B[i]), "header_changed": da.header != db.header}


def diff_files(a, b) -> dict:
    _, da, _ = read_doc(a)
    _, db, _ = read_doc(b)
    return diff_docs(da, db)


# ---- features of a release (read only) ----------------------------------------------------------------------------------
def list_features(release_dir, region: dict, data_root, _arrow: bytes | None = None) -> dict:
    """Editable features (buildings, trees, and the surface classes of S.SURFACE_MATERIALS: appearance only) of a release joined to the SOURCE records the ops bind against, in region
    millimetres. Only keys the release contains are listed. -> {"release", "features": [...], "classes": {class: n}}.
    feature = {id, class, key, attributes{k: v}, geom: {ring, fp, bbox} (building) | at (tree), tags / source fields}."""
    from .. import product_formats as pf
    from ..real import sources
    from ..real.sources_no import load_osm
    rel = Path(release_dir)
    manifest = json.loads((rel / "manifest.json").read_bytes())
    recs = pf.read_features_arrow(_arrow if _arrow is not None else (rel / "features.arrow").read_bytes())["features"]
    spec = region["inputs"]
    bbox_m = tuple(v / 1000.0 for v in region["bbox_mm"])
    osm_name = next((n for n, s in sorted(spec.items()) if s.get("kind") == "osm"), None)
    geoms, tags = {}, {}
    if osm_name:
        osm, _ = load_osm(sources.open_input(osm_name, spec[osm_name], Path(data_root)), bbox_m, int(region["crs_epsg"]))
        for r in osm["building"]:
            geoms[r.key] = r.geom
            tags[r.key] = dict(r.tags)
    veg_name = next((n for n, s in sorted(spec.items()) if s.get("kind") == "veg_obs"), None)
    trees = {}
    if veg_name:
        vdoc = json.loads(sources.open_input(veg_name, spec[veg_name], Path(data_root)).path.read_bytes())
        trees = {t["key"]: t for t in vdoc.get("trees", [])}
    out, classes = [], {}
    for r in recs:
        classes[r["class"]] = classes.get(r["class"], 0) + 1
        if r["class"] not in ("building", "tree") + tuple(S.SURFACE_MATERIALS) or not r["external_keys"]:
            continue
        src, key = r["external_keys"][0]
        f = {"id": r["feature_id"], "class": r["class"], "kind": r["kind"], "source": src, "key": key,
             "attributes": {k: v for k, v in r["attributes"]}}
        if r["class"] == "building":
            g = geoms.get(key)
            if g is not None and g.geom_type in ("Polygon", "MultiPolygon"):
                poly = g if g.geom_type == "Polygon" else max(g.geoms, key=lambda p: p.area)
                fp = poly.representative_point()
                f["geom"] = {"ring": [[int(round(x * 1000)), int(round(y * 1000))] for x, y in list(poly.exterior.coords)[:-1]],
                             "fp": [int(round(fp.x * 1000)), int(round(fp.y * 1000))],
                             "bbox": [int(round(v * 1000)) for v in poly.bounds]}
            f["tags"] = {k: v for k, v in sorted(tags.get(key, {}).items())}
        elif r["class"] in S.SURFACE_MATERIALS:          # EDIT-11: road, footway, water, terrain tile: appearance only, listed by key
            f["surface"] = True
        else:
            vk = key[5:] if key.startswith("tree:") else key
            t = trees.get(vk)
            f["veg_key"] = vk
            if t is not None:
                f["at"] = [int(t["x_mm"]), int(t["y_mm"])]
                f["tree"] = {k: t[k] for k in ("height_mm", "crown_diameter_mm") if k in t}
        f["attributes"] = {k: v for k, v in f["attributes"].items() if len(json.dumps(v)) < 200}
        out.append(f)
    out.sort(key=lambda f: f["id"])
    return {"release": rel.name, "region": manifest.get("region"), "features": out, "classes": dict(sorted(classes.items()))}
