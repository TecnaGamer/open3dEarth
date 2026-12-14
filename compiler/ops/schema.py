"""o3e.ops/1: the op document (EDIT-3, research/places/edit3/DESIGN.md sections 3-6).

JSON Lines: line 1 header, lines 2..n ops sorted by id. Canonical bytes = compiler.canon.canonical_bytes per line, LF
separated, trailing LF. Pure functions, no I/O except `read_file` / `write_atomic`. Every failure is an OpsError with a
stable code; `check_static` reports ALL problems of a document (not the first only).
"""
from __future__ import annotations

import json
import os
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path


from .. import canon
from . import sculpt as _sculpt

OPS_SCHEMA = "o3e.ops"
OPS_SCHEMA_VERSION = 1                          # version a NEW layer starts with, and the version of every file that uses /1 ops only
OPS_SCHEMA_VERSIONS = (1, 2, 3)                 # versions a reader accepts: /2 is a strict superset of /1 (EDIT-9, edit7 DESIGN 2.3), /3 of /2 (RULES-1: zone.set, rule.set)
TERMS_REF = "local.ops@1"
SOURCE_PREFIX = "local.ops."
OPS_ADAPTER_STEP = "ops-document@1"

CODES = ("OPS_BAD_JSON", "OPS_BAD_HEADER", "OPS_REGION_MISMATCH", "OPS_UNKNOWN_OP", "OPS_UNKNOWN_FIELD",
         "OPS_BAD_ID", "OPS_DUPLICATE_ID", "OPS_BAD_VALUE", "OPS_BAD_GEOMETRY", "OPS_OUTSIDE_REGION",
         "OPS_NOT_CANONICAL", "OPS_CONFLICT", "OPS_ORPHAN", "OPS_AMBIGUOUS", "OPS_STALE",
         "OPS_NOT_REALISED", "OPS_PROFILE_UNSUPPORTED", "OPS_NOT_ENABLED",
         "OPS_GATE_ATTRIBUTED", "OPS_MULTIPLE_LAYERS", "OPS_NEIGHBOUR_CHANGED", "OPS_UNSUPPORTED_TERRAIN", "OPS_FOOTPRINT_DEFERRED",
         "OPS_NOT_EDITABLE", "OPS_WRITE_UNCERTAIN", "OPS_TERRAIN_REFUSED", "OPS_TERRAIN_NEIGHBOUR_CHANGED", "OPS_NOT_SCOPABLE", "OPS_RULES_REFUSED")


class OpsError(ValueError):
    def __init__(self, code: str, message: str, op_id: str | None = None, problems: list | None = None):
        assert code in CODES, code
        self.code, self.op_id = code, op_id
        self.problems = problems or [{"code": code, "op": op_id, "message": message}]
        super().__init__(f"{code}: {message}" + (f" (op {op_id})" if op_id else ""))


LAYER_RE = re.compile(r"[a-z0-9][a-z0-9_-]{0,31}\Z")
ID_RE = re.compile(r"[a-z0-9][a-z0-9._-]{0,63}\Z")
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}\Z")
COLOUR_RE = re.compile(r"#[0-9a-f]{6}\Z")
HANDLE_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,31}\Z")
KEY_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9:/._#~-]{0,79}\Z")
COORDS = ("region_mm", "wgs84_e7")
CONFIDENCE = ("observed", "inferred")
ON_CONFLICT = ("fail", "warn_skip")
HEADER_FIELDS = {"schema", "schema_version", "layer", "region", "coords", "created", "terms", "authors"}
INTENT = ("correct", "enrich", "style", "revert", "test", "unknown")       # EDIT-4 3.2 set; optional, never read by geometry
AUTHOR_CLASSES = ("owner", "generator_agent")        # ONE combined generator-agent class (owner 2026-12-12); contributor classes
                                                     # are not admitted until the owner approves a hosted layer (item 23c)
COMMON = {"id", "op", "why", "source", "author", "author_class", "date", "confidence", "on_conflict", "intent", "ekey"}
# op -> (extra allowed fields, required fields)
# `ekey` (tree.add): optional author-supplied stable key; the feature key is a content hash of it (or of the
# geometry), never of the op id, so op ids cannot reach a shipped product (merge.new_key)
OPS = {"building.set": ({"target", "set"}, {"target", "set"}),
       "tree.add": ({"at", "set"}, {"at", "set"}),
       "tree.delete": ({"target"}, {"target"}),
       "tree.set": ({"target", "set"}, {"target", "set"}),
       "review-mark": ({"area"}, {"area"}),
       "note": ({"text"}, {"text"})}
V2_OPS = {"material.set": ({"target", "part", "set", "kind"}, {"target", "part", "set"}),      # ops that exist from o3e.ops/2 on
          "tree.move": ({"target", "at"}, {"target", "at"}),                                   # EDIT-11: `at` is the NEW position, target.fp the old one
          # TERRAIN-1 (research/places/edit14/DESIGN.md 1): the ONE ground op; evaluator and limits in compiler/ops/sculpt.py
          "terrain.sculpt": (set(_sculpt.FIELDS), set(_sculpt.REQUIRED))}
# RULES-1 (research/places/rules1/DESIGN.md 3): o3e.ops/3. A zone is a simple polygon (`geom.ring`, the field the sealed-window validator already bounds-checks);
# a rule overrides ONE registered, zone-scopable parameter for the features whose locator lies in the zone. The registry (compiler/rules) is the only declaration of what may be set.
V3_OPS = {"zone.set": ({"geom", "order"}, {"geom"}),
          "rule.set": ({"knob", "index", "value", "scope"}, {"knob", "value", "scope"})}
MAX_ZONES, MAX_RULES, MAX_ZONE_VERTICES, MAX_ZONE_ORDER = 64, 512, 256, 10000
MATERIAL_PARTS = ("walls", "roof", "all")
MATERIAL_SET = {"material", "tint_srgb"}
# EDIT-11: material.set `kind` (default "building"): the class of the compiled feature the op paints. Surface kinds take part "all" only and
# a neutral-palette material from their own list (a road is not painted with foliage); the TINT is free. Geometry is never touched.
SURFACE_MATERIALS = {
    "road": ("o3e.mat.asphalt", "o3e.mat.asphalt_red", "o3e.mat.concrete", "o3e.mat.paving_block", "o3e.mat.open_paving",
             "o3e.mat.ballast_gravel", "o3e.mat.sand", "o3e.mat.soil"),
    "footway": ("o3e.mat.concrete", "o3e.mat.paving_block", "o3e.mat.open_paving", "o3e.mat.asphalt", "o3e.mat.asphalt_red",
                "o3e.mat.ballast_gravel", "o3e.mat.sand", "o3e.mat.masonry"),
    "water": ("o3e.mat.water",),
    "terrain": ("o3e.mat.grass", "o3e.mat.soil", "o3e.mat.sand", "o3e.mat.shrub_ground", "o3e.mat.ballast_gravel", "o3e.mat.open_paving",
                "o3e.mat.concrete", "o3e.mat.asphalt")}
MATERIAL_KINDS = ("building",) + tuple(sorted(SURFACE_MATERIALS))
# what the op model will NOT edit, and why (shown by the editor, returned as OPS_NOT_EDITABLE): geometry of source-driven features
NOT_EDITABLE = {"road": "road geometry (centre line, width, kerb, markings) comes from the source data and the road rules",
                "road_centerline": "road centre lines come from the source data",
                "footway": "footway geometry comes from the source data and the kerb rules",
                "kerb": "kerbs are derived from the road and footway edges",
                "water": "water boundaries come from the coastline and water source data",
                "bank_wall": "bank walls are derived from the water boundary",
                "terrain": "terrain shape is not editable yet (terrain is the last milestone)"}
NOT_EDITABLE_OPS = tuple(k + "." for k in sorted(NOT_EDITABLE))
FOOTPRINT_OPS = ("building.add", "building.replace", "building.delete")      # deferred (OPS_FOOTPRINT_DEFERRED)
BUILDING_SET = {"height_mm": (500, 500000), "levels": (1, 200), "roof_colour": None, "roof": None}
# EDIT-12 (o3e.ops/2): set.roof = {shape, pitch_deg | height_mm, orientation_deg}. The compile writes OSM-style roof tags the ONE roof
# generator (compiler/real/buildings_detail.py) reads; pitch is capped at 60 deg so every roof face has an up-facing share (n_y >= 0.5) well above the painter's wall/roof split (ROOF_UP_NY).
ROOF_SHAPES = ("flat", "shed", "gable", "hip", "pyramidal")
ROOF_FIELDS = {"shape": None, "pitch_deg": (5, 60), "height_mm": (300, 30000), "orientation_deg": (0, 359)}
ROOF_TAG_SHAPE = {"flat": "flat", "shed": "skillion", "gable": "gabled", "hip": "hipped", "pyramidal": "pyramidal"}
TREE_SET = {"height_mm": (1000, 60000), "crown_diameter_mm": (500, 40000)}
MAX_BYTES = 8 << 20                            # an ops file larger than this is refused before it is parsed
SORT = lambda o: str(o.get("id", "")).encode("utf-8", "surrogatepass")
COORD_LIMIT = 1 << 42
DEFAULT_RADIUS_MM, MAX_RADIUS_MM, FP_TOL_MM = 1500, 3000, 3000


@dataclass
class Document:
    header: dict
    ops: list                                   # op dicts, sorted by id
    problems: list = field(default_factory=list)

    @property
    def layer(self) -> str:
        return self.header["layer"]

    @property
    def source_id(self) -> str:
        return SOURCE_PREFIX + self.header["layer"]


def _p(problems, code, msg, op=None):
    problems.append({"code": code, "op": op, "message": msg})


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _pt(v) -> bool:
    return isinstance(v, list) and len(v) == 2 and all(_is_int(c) and abs(c) < COORD_LIMIT for c in v)


def _norm_ring(r):
    """Drop a repeated closing vertex (the canonical ring is open). Pure, idempotent."""
    if isinstance(r, list) and len(r) >= 2 and r[0] == r[-1]:
        return r[:-1]
    return r


def parse(raw: bytes) -> Document:
    """bytes -> Document with the parse-level problems collected (shape of lines, header, op names, fields, ids,
    values). Geometry and cross-op checks are `check_static`. Raises OpsError(OPS_BAD_JSON) only if a line is not JSON."""
    if len(raw) > MAX_BYTES:
        raise OpsError("OPS_BAD_JSON", f"file is {len(raw)} bytes, above the {MAX_BYTES} byte limit")
    if raw.startswith(b"\xef\xbb\xbf"):
        raise OpsError("OPS_BAD_JSON", "byte order mark")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as e:
        raise OpsError("OPS_BAD_JSON", f"not UTF-8: {e}") from None
    lines = [ln for ln in text.split("\n")]
    if lines and lines[-1] == "":
        lines.pop()
    if not lines:
        raise OpsError("OPS_BAD_JSON", "empty document")
    objs = []
    for n, ln in enumerate(lines, 1):
        try:
            o = json.loads(ln, parse_float=lambda s, n=n: _float(s, n), object_pairs_hook=lambda kv, n=n: _members(kv, n))
        except OpsError:
            raise
        except (ValueError, RecursionError) as e:
            raise OpsError("OPS_BAD_JSON", f"line {n}: {type(e).__name__}: {str(e)[:120]}") from None
        if not isinstance(o, dict):
            raise OpsError("OPS_BAD_JSON", f"line {n}: not a JSON object")
        if _has_surrogate(o):
            raise OpsError("OPS_BAD_VALUE", f"line {n}: a lone UTF-16 surrogate escape is not a valid character")
        objs.append(o)
    problems = []
    hd = objs[0]
    _check_header(hd, problems)
    ops = []
    for o in objs[1:]:
        try:
            _check_op(o, problems, hd.get("schema_version") if hd.get("schema_version") in OPS_SCHEMA_VERSIONS else 1)
        except (TypeError, ValueError, KeyError, AttributeError, UnicodeError) as e:      # never an uncoded crash
            _p(problems, "OPS_BAD_VALUE", f"malformed op ({type(e).__name__})", o.get("id") if isinstance(o.get("id"), str) and ID_RE.match(o["id"]) else None)
        ops.append(o)
    counts = Counter(o.get("id") for o in ops if isinstance(o.get("id"), str))
    for i in sorted((i for i, n in counts.items() if n > 1), key=lambda i: i.encode("utf-8", "surrogatepass")):
        _p(problems, "OPS_DUPLICATE_ID", f"id {i.encode('ascii', 'backslashreplace').decode()!r} is used by more than one op", i if ID_RE.match(i) else None)
    ops = sorted(ops, key=SORT)
    return Document(hd, ops, problems)


def _members(pairs, n):
    """a JSON object with a repeated member name is ambiguous (json keeps the last silently): refuse it"""
    d = {}
    for k, v in pairs:
        if k in d:
            raise OpsError("OPS_BAD_JSON", f"line {n}: duplicate member")   # EDIT-21 4: the name itself is never quoted (it may be a private key)
        d[k] = v
    return d


def _has_surrogate(o) -> bool:
    """a lone surrogate (from a \\ud800 escape) cannot be encoded as UTF-8: it would crash the canonical encoder later"""
    if isinstance(o, str):
        return any("\ud800" <= c <= "\udfff" for c in o)
    if isinstance(o, dict):
        return any(_has_surrogate(k) or _has_surrogate(v) for k, v in o.items())
    if isinstance(o, list):
        return any(_has_surrogate(v) for v in o)
    return False


def _float(s, n):
    raise OpsError("OPS_BAD_VALUE", f"line {n}: float {s} (all numbers are integers: mm, millidegrees, 1e-7 degrees)")


def _check_header(h, problems):
    for k in sorted(h):
        if k not in HEADER_FIELDS:
            _p(problems, "OPS_UNKNOWN_FIELD", f"header field {k!r}")
    if h.get("schema") != OPS_SCHEMA or isinstance(h.get("schema_version"), bool) or h.get("schema_version") not in OPS_SCHEMA_VERSIONS:
        _p(problems, "OPS_BAD_HEADER", f"schema must be {OPS_SCHEMA} version 1, 2 or 3")
    if not (isinstance(h.get("layer"), str) and LAYER_RE.match(h["layer"])):
        _p(problems, "OPS_BAD_HEADER", "layer must match [a-z0-9][a-z0-9_-]{0,31}")
    if not (isinstance(h.get("region"), str) and h["region"]):
        _p(problems, "OPS_BAD_HEADER", "region must name the region the ops were written for")
    if h.get("coords") not in COORDS:
        _p(problems, "OPS_BAD_HEADER", f"coords must be one of {COORDS}")
    if not (isinstance(h.get("created"), str) and DATE_RE.match(h["created"])):
        _p(problems, "OPS_BAD_HEADER", "created must be YYYY-MM-DD (carried data, never read by a build decision)")
    if h.get("terms") != TERMS_REF:
        _p(problems, "OPS_BAD_HEADER", f"terms must be {TERMS_REF!r}")
    a = h.get("authors", [])
    if not (isinstance(a, list) and all(isinstance(x, str) and HANDLE_RE.match(x) for x in a) and a == sorted(set(a))):
        _p(problems, "OPS_BAD_HEADER", "authors must be a sorted list of unique handles (no real names, no contacts)")


def _check_roof(v, problems, oid):
    if not (isinstance(v, dict) and v):
        _p(problems, "OPS_BAD_VALUE", "roof must be an object {shape, pitch_deg|height_mm, orientation_deg}", oid)
        return
    for k, x in sorted(v.items()):
        if k not in ROOF_FIELDS:
            _p(problems, "OPS_UNKNOWN_FIELD", f"roof field {k!r} is not defined (allowed: {sorted(ROOF_FIELDS)})", oid)
        elif k == "shape":
            if x not in ROOF_SHAPES:
                _p(problems, "OPS_BAD_VALUE", f"roof.shape must be one of {ROOF_SHAPES}", oid)
        elif not (_is_int(x) and ROOF_FIELDS[k][0] <= x <= ROOF_FIELDS[k][1]):
            _p(problems, "OPS_BAD_VALUE", f"roof.{k} must be an integer in {ROOF_FIELDS[k]}", oid)
    if "shape" not in v:
        _p(problems, "OPS_BAD_VALUE", "roof.shape is required", oid)
    if "pitch_deg" in v and "height_mm" in v:
        _p(problems, "OPS_BAD_VALUE", "give roof.pitch_deg or roof.height_mm, not both", oid)
    if v.get("shape") == "flat" and set(v) - {"shape"}:
        _p(problems, "OPS_BAD_VALUE", "a flat roof takes no pitch, height or orientation", oid)
    if v.get("shape") == "pyramidal" and "orientation_deg" in v:
        _p(problems, "OPS_BAD_VALUE", "a pyramidal roof has no orientation", oid)


def _check_set(op, table, problems, required=(), version=1):
    s = op.get("set")
    oid = op.get("id")
    if not isinstance(s, dict) or not s:
        _p(problems, "OPS_BAD_VALUE", "set must be a non-empty object", oid)
        return
    for k, v in sorted(s.items()):
        if k not in table:
            _p(problems, "OPS_UNKNOWN_FIELD", f"set field {k!r} is not realised by {op['op']} (allowed: {sorted(table)})", oid)
        elif k == "roof":
            if version < 2:
                _p(problems, "OPS_UNKNOWN_FIELD", "set.roof needs an o3e.ops/2 header (this file says version 1)", oid)
            else:
                _check_roof(v, problems, oid)
        elif k == "roof_colour":
            if not (isinstance(v, str) and COLOUR_RE.match(v)):
                _p(problems, "OPS_BAD_VALUE", "roof_colour must be #rrggbb (lower case)", oid)
        elif not (_is_int(v) and table[k][0] <= v <= table[k][1]):
            _p(problems, "OPS_BAD_VALUE", f"{k} must be an integer in {table[k]}", oid)
    if "height_mm" in s and "levels" in s:
        _p(problems, "OPS_BAD_VALUE", "give height_mm or levels, not both", oid)
    for k in required:
        if k not in s:
            _p(problems, "OPS_BAD_VALUE", f"set.{k} is required", oid)


_PALETTE = None


def palette() -> dict:
    """the neutral material palette (compiler/ops/palette/materials.json): {id: entry}. Loaded once, read only."""
    global _PALETTE
    if _PALETTE is None:
        raw = (Path(__file__).resolve().parent / "palette" / "materials.json").read_bytes()
        _PALETTE = {m["id"]: m for m in json.loads(raw)["materials"]}
    return _PALETTE


def _check_material(op, problems):
    oid = op.get("id")
    kind = op.get("kind", "building")
    if kind not in MATERIAL_KINDS:
        _p(problems, "OPS_BAD_VALUE", f"kind must be one of {MATERIAL_KINDS}", oid)
        kind = "building"
    if op.get("part") not in MATERIAL_PARTS:
        _p(problems, "OPS_BAD_VALUE", f"part must be one of {MATERIAL_PARTS}", oid)
    elif kind != "building" and op["part"] != "all":
        _p(problems, "OPS_BAD_VALUE", f"a {kind} has one surface: part must be 'all'", oid)
    s = op.get("set")
    if not isinstance(s, dict) or not s:
        _p(problems, "OPS_BAD_VALUE", "set must be a non-empty object", oid)
        return
    for k, v in sorted(s.items()):
        if k not in MATERIAL_SET:
            _p(problems, "OPS_UNKNOWN_FIELD", f"set field {k!r} is not realised by material.set (allowed: {sorted(MATERIAL_SET)})", oid)
        elif k == "material":
            m = palette().get(v) if isinstance(v, str) else None
            if kind != "building":
                if m is None or v not in SURFACE_MATERIALS[kind]:
                    _p(problems, "OPS_BAD_VALUE", f"material for a {kind} must be one of {list(SURFACE_MATERIALS[kind])}", oid)
            elif m is None or not m.get("building_surface"):
                _p(problems, "OPS_BAD_VALUE", "material must be a building-surface id of the neutral palette (o3e.mat.*)", oid)
        elif not (isinstance(v, str) and COLOUR_RE.match(v)):
            _p(problems, "OPS_BAD_VALUE", "tint_srgb must be #rrggbb (lower case)", oid)


def _check_target(op, problems):
    t = op.get("target")
    oid = op.get("id")
    if not (isinstance(t, dict) and set(t) <= {"key", "fp", "radius_mm"} and isinstance(t.get("key"), str)
            and KEY_RE.match(t["key"])):
        _p(problems, "OPS_BAD_VALUE", "target must be {key, fp?, radius_mm?} with a source key", oid)
        return
    if "fp" in t and not _pt(t["fp"]):
        _p(problems, "OPS_BAD_VALUE", "target.fp must be [x_mm, y_mm]", oid)
    if "radius_mm" in t:
        if not op["op"].startswith("tree."):
            _p(problems, "OPS_UNKNOWN_FIELD", "radius_mm applies to tree targets only (buildings never rebind)", oid)
        elif not (_is_int(t["radius_mm"]) and 0 < t["radius_mm"] <= MAX_RADIUS_MM):
            _p(problems, "OPS_BAD_VALUE", f"radius_mm must be 1..{MAX_RADIUS_MM}", oid)


def _check_op(op, problems, version=1):
    oid = op.get("id")
    if not (isinstance(oid, str) and ID_RE.match(oid)):
        _p(problems, "OPS_BAD_ID", f"id {oid!r} must match [a-z0-9][a-z0-9._-]{{0,63}}", oid if isinstance(oid, str) else None)
        oid = None
    name = op.get("op")
    if name in FOOTPRINT_OPS:
        _p(problems, "OPS_FOOTPRINT_DEFERRED", f"{name} changes a building footprint, which changes the terrain tiles under it; "
           "footprint edits are deferred to a later milestone with a redesigned terrain gate (Milestone A: building.set, "
           "tree ops, review-mark, note)", oid)
        return
    if isinstance(name, str) and name not in OPS and name not in V2_OPS and (name.startswith("terrain") or name.startswith("ground")):
        _p(problems, "OPS_UNSUPPORTED_TERRAIN", "terrain editing is not part of Milestone A (buildings, trees and notes only); "
           "terrain changes only as the build's own footprint cut", oid)
        return
    if isinstance(name, str) and name not in OPS and name not in V2_OPS and name.startswith(NOT_EDITABLE_OPS):
        _p(problems, "OPS_NOT_EDITABLE", f"{name}: {NOT_EDITABLE[name.split('.')[0]]}; only the appearance of a "
           "road, footway, water body or ground tile can be edited (material.set with kind), never its geometry", oid)
        return
    if isinstance(name, str) and name in V3_OPS and version < 3:
        _p(problems, "OPS_UNKNOWN_OP", f"op {name!r} needs an o3e.ops/3 header (this file says version {version})", oid)
        return
    if isinstance(name, str) and name in V2_OPS and version < 2:
        _p(problems, "OPS_UNKNOWN_OP", f"op {name!r} needs an o3e.ops/2 header (this file says version {version})", oid)
        return
    if not isinstance(name, str) or (name not in OPS and name not in V2_OPS and name not in V3_OPS):
        _p(problems, "OPS_UNKNOWN_OP", f"op {str(name)[:40]!r} is not defined in o3e.ops (known: {sorted(OPS) + sorted(V2_OPS) + sorted(V3_OPS)})", oid)
        return
    allowed, required = OPS.get(name) or V2_OPS.get(name) or V3_OPS[name]
    for k in sorted(op):
        if k not in COMMON and k not in allowed:
            _p(problems, "OPS_UNKNOWN_FIELD", f"field {k!r} is not defined for {name}", oid)
    for k in sorted(required):
        if k not in op:
            _p(problems, "OPS_BAD_VALUE", f"{name} requires {k}", oid)
    if op.get("confidence", "inferred") not in CONFIDENCE:
        _p(problems, "OPS_BAD_VALUE", f"confidence must be one of {CONFIDENCE}", oid)
    if op.get("on_conflict", "fail") not in ON_CONFLICT:
        _p(problems, "OPS_BAD_VALUE", f"on_conflict must be one of {ON_CONFLICT}", oid)
    for k in ("why", "source", "text"):
        if k in op and not (isinstance(op[k], str) and 0 < len(op[k]) <= 500):
            _p(problems, "OPS_BAD_VALUE", f"{k} must be text of 1..500 characters", oid)
    if not (isinstance(op.get("author"), str) and HANDLE_RE.match(op["author"])):
        _p(problems, "OPS_BAD_VALUE", "author (a handle) is mandatory on every op", oid)
    if op.get("author_class") not in AUTHOR_CLASSES:
        _p(problems, "OPS_BAD_VALUE", f"author_class is mandatory on every op, one of {AUTHOR_CLASSES}", oid)
    if "intent" in op and op["intent"] not in INTENT:
        _p(problems, "OPS_BAD_VALUE", f"intent must be one of {INTENT} (optional, self-declared, never affects geometry)", oid)
    if name == "review-mark":
        a = op.get("area")
        bb = a.get("bbox") if isinstance(a, dict) else None
        if not (isinstance(a, dict) and set(a) == {"bbox"} and isinstance(bb, list) and len(bb) == 4
                and all(_is_int(c) and abs(c) < COORD_LIMIT for c in bb) and bb[0] < bb[2] and bb[1] < bb[3]):
            _p(problems, "OPS_BAD_VALUE", "area must be {bbox:[x0,y0,x1,y1]} integers with x0<x1, y0<y1", oid)
    if "ekey" in op:
        if name != "tree.add":
            _p(problems, "OPS_UNKNOWN_FIELD", "ekey applies to tree.add only", oid)
        elif not (isinstance(op["ekey"], str) and KEY_RE.match(op["ekey"])):
            _p(problems, "OPS_BAD_VALUE", "ekey must be a key of 1..80 characters [A-Za-z0-9:/._#~-]", oid)
    if "date" in op and not (isinstance(op["date"], str) and DATE_RE.match(op["date"])):
        _p(problems, "OPS_BAD_VALUE", "date must be YYYY-MM-DD", oid)
    if "target" in op:
        _check_target(op, problems)
    if name.startswith("building") and "set" in op:
        _check_set(op, BUILDING_SET, problems, version=version)
    if name == "material.set":
        _check_material(op, problems)
    if name.startswith("tree") and "set" in op:
        _check_set(op, TREE_SET, problems, required=("height_mm", "crown_diameter_mm") if name == "tree.add" else ())
    if name in ("tree.add", "tree.move") and not _pt(op.get("at")):
        _p(problems, "OPS_BAD_VALUE", "at must be [x_mm, y_mm]", oid)
    if name == "terrain.sculpt":
        for code, msg in _sculpt.check_op(op):
            _p(problems, code, msg, oid)
    if name == "zone.set":
        _check_zone(op, problems, oid)
    if name == "rule.set":
        _check_rule(op, problems, oid)


_KNOBS = None                                      # (content digest of the registry snapshot, {id: knob}); tests may replace it with None


def zone_knobs() -> dict:
    """the registry's core parameters a rule may name: {id: knob}. Keyed on the CONTENT of one snapshot read (registry.json, constants.json, registry.pin, resolve.py; RULES-5:
    never a stat signature, and the snapshot a compile pinned when one is active, so the scene key and this validation come from the same bytes) and its hash PIN is
    verified on every (re)load: a registry that does not match its pin is refused (fail closed)."""
    global _KNOBS
    from ..rules import registry as R
    snap = R.snapshot()
    if _KNOBS is None or _KNOBS[0] != snap.digest:
        d = snap.parsed()
        if d["pin"] != R.digest(d["registry"], d["constants"]):
            raise OpsError("OPS_BAD_VALUE", "the knob registry does not match its pin (compiler/rules/registry.pin): zone rules are refused until `registry check` passes")
        _KNOBS = (snap.digest, {k["id"]: k for k in d["registry"].get("core", []) if k.get("kind") == "param"})
    return _KNOBS[1]


def zone_scopable(k: dict) -> bool:
    """registered AND declared settable by a zone rule with a usable value schema (the registry check guarantees the same shape; this is the runtime fail-closed twin)"""
    z = k.get("zone")
    if "zone" not in k.get("scope", ()) or k.get("type") not in ("int", "dict"):
        return False
    if k["type"] == "int":
        return isinstance(k.get("bounds"), dict)
    return isinstance(z, dict) and isinstance(z.get("item_bounds"), dict) and isinstance(z.get("index"), dict)


def knob_value_problem(k: dict, index, value, has_index: bool = False) -> str | None:
    """None when `value` (and `index`) fit the registry's value schema of a zone-scopable knob, else the reason"""
    if k["type"] == "dict":
        z = k["zone"]
        if not (isinstance(index, str) and index in z["index"]["keys"]):
            return f"index must be one of {z['index']['keys']}"
        b = z["item_bounds"]
    else:
        if index is not None or has_index:
            return "this knob is a single value: no index"
        b = k["bounds"]
    if not _is_int(value):
        return "value must be an integer"
    if not b["min"] <= value <= b["max"]:
        return f"value must be in {b['min']}..{b['max']}"
    return None


def _check_zone(op, problems, oid):
    g = op.get("geom")
    ring = _norm_ring(g.get("ring")) if isinstance(g, dict) else None
    if not (isinstance(g, dict) and set(g) == {"ring"} and isinstance(ring, list) and 3 <= len(ring) <= MAX_ZONE_VERTICES and all(_pt(q) for q in ring)):
        _p(problems, "OPS_BAD_VALUE", f"geom must be {{ring: [[x_mm, y_mm], ...]}} with 3..{MAX_ZONE_VERTICES} integer vertices", oid)
    else:
        from ..rules import resolve
        why = resolve.ring_problem(ring)
        if why:
            _p(problems, "OPS_BAD_GEOMETRY", f"zone ring is not a simple polygon: {why}", oid)
    if "order" in op and not (_is_int(op["order"]) and 0 <= op["order"] <= MAX_ZONE_ORDER):
        _p(problems, "OPS_BAD_VALUE", f"order must be an integer in 0..{MAX_ZONE_ORDER}", oid)


def _check_rule(op, problems, oid):
    sc = op.get("scope")
    if not (isinstance(sc, dict) and set(sc) == {"kind", "zone"} and sc.get("kind") == "zone" and isinstance(sc.get("zone"), str) and ID_RE.match(sc["zone"])):
        _p(problems, "OPS_BAD_VALUE", 'scope must be {"kind": "zone", "zone": <id of a zone.set>} (R1 has zone scope only)', oid)
    kn = op.get("knob")
    k = zone_knobs().get(kn) if isinstance(kn, str) else None
    if k is None:
        _p(problems, "OPS_UNKNOWN_FIELD", "knob is not in the registry (python -m compiler registry list)", oid)
    elif not zone_scopable(k):
        _p(problems, "OPS_NOT_SCOPABLE", f"knob {kn!r} is registered but cannot be set by a zone rule (its registry scope is {k['scope']})", oid)
    else:
        why = knob_value_problem(k, op.get("index"), op.get("value"), "index" in op)
        if why:
            _p(problems, "OPS_BAD_VALUE", f"{kn}: {why}", oid)


def canonicalise(doc: Document) -> Document:
    """Normal form: rings open; ops sorted by id. Pure and idempotent."""
    ops = []
    for o in doc.ops:
        o = dict(o)
        if isinstance(o.get("geom"), dict) and isinstance(o["geom"].get("ring"), list):
            g = dict(o["geom"])
            g["ring"] = _norm_ring(g["ring"])
            if isinstance(g.get("holes"), list):
                g["holes"] = [_norm_ring(h) for h in g["holes"]]
            o["geom"] = g
        ops.append(o)
    return Document(doc.header, sorted(ops, key=SORT), doc.problems)


def canonical_bytes(doc: Document) -> bytes:
    doc = canonicalise(doc)
    return b"".join(canon.canonical_bytes(o) + b"\n" for o in [doc.header] + doc.ops)


def _composable_shape(op) -> bool:
    """conflict analysis runs only on structurally valid ops (EDIT-19 6): parse already reported the others, and nothing below may
    iterate or hash a value whose type was not checked. Ops that carry a `set` need a dict of text keys (and material.set a text part)."""
    if op.get("op") in ("building.set", "tree.set", "material.set"):
        if not (isinstance(op.get("set"), dict) and all(isinstance(k, str) for k in op["set"])):
            return False
        if op["op"] == "material.set" and not isinstance(op.get("part"), str):
            return False
    return True


# RULES-7 (research/places/rules1/FIX_NOTES3.md): terrain.sculpt and zone/rule layers are EXPERIMENTAL until the general released-product verifier (VERIFY-1)
# exists. Each family is EXCLUSIVE: its layer may hold only its own ops plus notes and review marks, so the layer-free baseline of its gate can hold every
# other edit fixed by construction (there are none). ONE table, ONE helper; used by check_static (writers, validate) and by merge.Ctx.apply_terrain.
NEUTRAL_OPS = ("note", "review-mark")
EXPERIMENTAL_FAMILIES = (("terrain", "OPS_TERRAIN_REFUSED", ("terrain.sculpt",), "strokes"),
                         ("rules", "OPS_RULES_REFUSED", ("zone.set", "rule.set"), "zones and rules"))


def experimental_exclusive(ops, skipped=(), static=False):
    """None, or (code, offending op, message): the first op (document order) that shares a layer with an experimental family it does not belong to.
    `skipped` = op ids dropped from the plan (warn_skip), which do not count. `static=True` (check_static, the writers): the terrain family is judged there only against zone/rule
    ops (the pre-RULES-7 writer behaviour; terrain + feature ops stay a plan-time refusal of Ctx.apply_terrain, unchanged)."""
    live = [o for o in ops if isinstance(o, dict) and o.get("id") not in skipped]
    for fam, code, own, what in EXPERIMENTAL_FAMILIES:
        if not any(o.get("op") in own for o in live):
            continue
        if static and fam == "terrain":
            o = next((o for o in live if o.get("op") in EXPERIMENTAL_FAMILIES[1][2]), None)
            if o is not None:
                return (code, o, f"a layer with terrain ops (strokes) may hold only strokes, notes and review marks: {o.get('id')} ({o.get('op')}) is another kind of edit, "
                                 "so the layer-free baseline of the release check could not hold it fixed (put the strokes in their own layer)")
            continue
        for o in live:
            if o.get("op") not in own and o.get("op") not in NEUTRAL_OPS:
                return (code, o, f"a layer with {fam} ops ({what}) may hold only {what}, notes and review marks: {o.get('id')} ({o.get('op')}) is another kind of edit, "
                                 f"so the layer-free baseline of the release check could not hold it fixed (put the {what} in their own layer)")
    return None



def _check_rules(doc, bbox_mm, mm, problems):
    """RULES-1 cross-op checks: header version matches content, counts, zones inside the region, rules name an existing zone, one rule per (zone, knob, index)."""
    zones = [o for o in doc.ops if o.get("op") == "zone.set"]
    rules = [o for o in doc.ops if o.get("op") == "rule.set"]
    if doc.header.get("schema_version") == 3 and not zones and not rules:
        _p(problems, "OPS_BAD_HEADER", "an o3e.ops/3 header needs a zone.set or rule.set op (writers pick the version from the content)")
    if len(zones) > MAX_ZONES:
        _p(problems, "OPS_BAD_VALUE", f"{len(zones)} zones in one layer, above the limit {MAX_ZONES}")
    if len(rules) > MAX_RULES:
        _p(problems, "OPS_BAD_VALUE", f"{len(rules)} rules in one layer, above the limit {MAX_RULES}")
    ids = {z["id"] for z in zones if isinstance(z.get("id"), str)}
    for z in zones:
        g = z.get("geom")
        ring = _norm_ring(g.get("ring")) if isinstance(g, dict) else None
        if bbox_mm is not None and mm and isinstance(ring, list) and all(_pt(q) for q in ring):
            if any(not (bbox_mm[0] <= x <= bbox_mm[2] and bbox_mm[1] <= y <= bbox_mm[3]) for x, y in ring):
                _p(problems, "OPS_OUTSIDE_REGION", "zone leaves the region bbox", z.get("id"))
    bad = experimental_exclusive(doc.ops, static=True)                  # RULES-7: ONE helper for terrain.sculpt and zone/rule layers (same refusal at the writers and at the plan)
    if bad is not None:
        _p(problems, bad[0], bad[2], bad[1].get("id"))
    seen = {}
    for r in rules:
        sc = r.get("scope")
        zid = sc.get("zone") if isinstance(sc, dict) else None
        if isinstance(zid, str) and ID_RE.match(zid) and zid not in ids:
            _p(problems, "OPS_ORPHAN", "rule names a zone that is not a zone.set of this layer", r.get("id"))
        if isinstance(zid, str) and isinstance(r.get("knob"), str):
            key = (zid, r["knob"], r.get("index") if isinstance(r.get("index"), str) else None)
            if key in seen:
                _p(problems, "OPS_CONFLICT", f"rules {seen[key]} and {r.get('id')} set the same knob in the same zone", r.get("id"))
            seen[key] = r.get("id")


def check_static(doc: Document, bbox_mm=None, region_name: str | None = None) -> list:
    """All problems that need no source data: parse-level problems, geometry, region name, conflicts between ops.
    `bbox_mm` (region CRS mm) is only meaningful for coords == region_mm."""
    problems = list(doc.problems)
    if region_name is not None and doc.header.get("region") != region_name:
        _p(problems, "OPS_REGION_MISMATCH", f"layer is for region {doc.header.get('region')!r}, not {region_name!r}")
    mm = doc.header.get("coords") == "region_mm"
    for op in doc.ops:
        oid = op.get("id")
        if op.get("op") == "review-mark" and bbox_mm is not None and mm and isinstance(op.get("area"), dict) \
                and isinstance(op["area"].get("bbox"), list) and len(op["area"]["bbox"]) == 4 \
                and all(_is_int(c) for c in op["area"]["bbox"]):
            a = op["area"]["bbox"]
            if a[0] < bbox_mm[0] or a[1] < bbox_mm[1] or a[2] > bbox_mm[2] or a[3] > bbox_mm[3]:
                _p(problems, "OPS_OUTSIDE_REGION", "reviewed area leaves the region bbox", oid)
        if op.get("op") in ("tree.add", "tree.move") and bbox_mm is not None and mm and _pt(op.get("at")):
            x, y = op["at"]
            if not (bbox_mm[0] <= x <= bbox_mm[2] and bbox_mm[1] <= y <= bbox_mm[3]):
                _p(problems, "OPS_OUTSIDE_REGION", "tree leaves the region bbox", oid)
    _check_rules(doc, bbox_mm, mm, problems)
    sculpts = [o for o in doc.ops if o.get("op") == "terrain.sculpt"]
    if len(sculpts) > _sculpt.MAX_STROKES:
        _p(problems, "OPS_BAD_VALUE", f"{len(sculpts)} terrain.sculpt strokes in one layer, above the limit {_sculpt.MAX_STROKES}")
    for op in sculpts:                                  # support must lie inside the region (design 1.2); structurally valid strokes only
        if bbox_mm is not None and mm and not _sculpt.check_op(op) and _sculpt.outside_region(op, bbox_mm):
            _p(problems, "OPS_OUTSIDE_REGION", "the stroke's support (path, radius and a two-cell margin) leaves the region bbox", op.get("id"))
    # conflicts: per (kind, key) target; two ops on one target must be sets on disjoint fields
    by_target = {}
    for op in doc.ops:
        t = op.get("target")
        if isinstance(t, dict) and isinstance(t.get("key"), str) and isinstance(op.get("op"), str) \
                and (op.get("op") in OPS or op.get("op") in V2_OPS) and _composable_shape(op):
            by_target.setdefault((op["op"].split(".")[0], t["key"]), []).append(op)
    for (kind, key), ops in sorted(by_target.items()):
        if len(ops) < 2:
            continue
        names = sorted(o["op"] for o in ops)
        composable = {f"{kind}.set"} | ({"tree.move"} if kind == "tree" else set())     # a move is a "position" field of a tree
        if all(o["op"] in composable for o in ops):
            seen = {}
            for o in ops:
                for f in (o.get("set") or {}) if o["op"] != "tree.move" else ("position",):
                    f = "height" if f in ("height_mm", "levels") else f      # levels and height_mm set the same property
                    # material.set: a field is set per part; "all" is both parts
                    for g in ([f"{q}.{f}" for q in (("walls", "roof") if o.get("part") == "all" else (o.get("part"),))]
                              if kind == "material" else [f]):
                        if g in seen:
                            _p(problems, "OPS_CONFLICT", f"{kind} {key}: field {g!r} is set by {seen[g]} and {o['id']}", o["id"])
                        seen[g] = o["id"]
        else:
            _p(problems, "OPS_CONFLICT", f"{kind} {key}: ops {[o['id'] for o in ops]} ({names}) cannot be combined on one target",
               ops[0]["id"])
    return problems


def raise_if(problems: list):
    if problems:
        first = problems[0]
        raise OpsError(first["code"], first["message"], first.get("op"), problems)


def load_bytes(raw: bytes, bbox_mm=None, region_name=None, require_canonical=True) -> Document:
    doc = parse(raw)
    probs = check_static(doc, bbox_mm, region_name)
    if require_canonical and not probs and canonical_bytes(doc) != raw:
        probs.append({"code": "OPS_NOT_CANONICAL", "op": None,
                      "message": "file is not in canonical form; run `ops fmt` and pin the result"})
    raise_if(probs)
    return doc


def read_file(path) -> bytes:
    """THE reader of a layer file (the only read_file): O_NOFOLLOW|O_NONBLOCK open (a FIFO cannot block, a symlink at the
    last component is refused), then fstat on the descriptor: regular file, exactly one hard link, size within the cap
    BEFORE any byte is read (safeio.read_regular_fd, shared with the compiler's contained reads)"""
    from . import safeio
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
        try:
            return safeio.read_regular_fd(fd, MAX_BYTES, True)
        except safeio.SafeIOError as e:
            raise OpsError("OPS_BAD_JSON", f"{os.fspath(path)}: {e}") from None
    except OSError as e:
        raise OpsError("OPS_BAD_JSON", f"cannot read {os.fspath(path)}: {e.strerror or e}") from None


def raise_if(problems: list):
    if problems:
        first = problems[0]
        raise OpsError(first["code"], first["message"], first.get("op"), problems)


def load_bytes(raw: bytes, bbox_mm=None, region_name=None, require_canonical=True) -> Document:
    doc = parse(raw)
    probs = check_static(doc, bbox_mm, region_name)
    if require_canonical and not probs and canonical_bytes(doc) != raw:
        probs.append({"code": "OPS_NOT_CANONICAL", "op": None,
                      "message": "file is not in canonical form; run `ops fmt` and pin the result"})
    raise_if(probs)
    return doc


def write_atomic(path, data: bytes, forbid=None):
    """descriptor-based atomic write (safeio): destination directory opened once without following symlinks; `forbid`
    ({label: path} of inputs) is checked on the OPENED directory by device+inode, never by pathname"""
    from . import safeio
    try:
        safeio.write_atomic(path, data, forbid)
    except safeio.CommittedWriteError as e:
        raise OpsError("OPS_WRITE_UNCERTAIN", f"{os.fspath(path)} was replaced but its durability is uncertain: {e.strerror or e}") from None
    except OSError as e:
        raise OpsError("OPS_BAD_VALUE", f"cannot write {os.fspath(path)}: {e.strerror or e}") from None


def write_atomic_under(base, below, name: str, data: bytes):
    from . import safeio
    try:
        safeio.write_atomic_under(base, below, name, data)
    except OSError as e:
        raise OpsError("OPS_BAD_VALUE", f"cannot write {name} under {os.fspath(base)}/{'/'.join(below)}: {e.strerror or e}") from None
