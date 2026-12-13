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

OPS_SCHEMA = "o3e.ops"
OPS_SCHEMA_VERSION = 1
TERMS_REF = "local.ops@1"
SOURCE_PREFIX = "local.ops."
OPS_ADAPTER_STEP = "ops-document@1"

CODES = ("OPS_BAD_JSON", "OPS_BAD_HEADER", "OPS_REGION_MISMATCH", "OPS_UNKNOWN_OP", "OPS_UNKNOWN_FIELD",
         "OPS_BAD_ID", "OPS_DUPLICATE_ID", "OPS_BAD_VALUE", "OPS_BAD_GEOMETRY", "OPS_OUTSIDE_REGION",
         "OPS_NOT_CANONICAL", "OPS_CONFLICT", "OPS_ORPHAN", "OPS_AMBIGUOUS", "OPS_STALE",
         "OPS_NOT_REALISED", "OPS_PROFILE_UNSUPPORTED", "OPS_NOT_ENABLED",
         "OPS_GATE_ATTRIBUTED", "OPS_MULTIPLE_LAYERS", "OPS_NEIGHBOUR_CHANGED", "OPS_UNSUPPORTED_TERRAIN", "OPS_FOOTPRINT_DEFERRED",
         "OPS_FOOTPRINT_OVERLAP", "OPS_OVERLAPS_ROAD", "OPS_LOCALITY_VIOLATION")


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
       "building.add": ({"geom", "set", "neighbours"}, {"geom", "ekey"}),          # EDIT-6: footprint ops (explicit key only)
       "building.replace": ({"target", "geom", "set", "neighbours"}, {"target", "geom"}),
       "building.delete": ({"target", "neighbours"}, {"target"}),
       "tree.add": ({"at", "set"}, {"at", "set"}),
       "tree.delete": ({"target"}, {"target"}),
       "tree.set": ({"target", "set"}, {"target", "set"}),
       "review-mark": ({"area"}, {"area"}),
       "note": ({"text"}, {"text"})}
FOOTPRINT_OPS = ("building.add", "building.replace", "building.delete")
# EDIT-6: footprint ops are accepted only while this is True. It is set from the outcome of the certify gate (research/places/
# edit6/SCORES.md); when False the schema answers OPS_FOOTPRINT_DEFERRED exactly as Milestone A did.
FOOTPRINT_ENABLED = True
NEIGHBOURS = ("report", "allow")
BUILDING_SET = {"height_mm": (500, 500000), "levels": (1, 200), "roof_colour": None}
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


# ---- footprint geometry (EDIT-6): EXACT integer predicates, no floats, no shapely ---------------------------------------
MAX_RING, MAX_HOLES = 1000, 64


def _orient(a, b, c) -> int:
    """sign of the cross product (b-a) x (c-a) in exact integers: +1 left turn, -1 right, 0 collinear"""
    v = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    return (v > 0) - (v < 0)


def _on_seg(a, b, c) -> bool:
    """c (collinear with a-b) lies on the closed segment a-b"""
    return min(a[0], b[0]) <= c[0] <= max(a[0], b[0]) and min(a[1], b[1]) <= c[1] <= max(a[1], b[1])


def seg_intersect(a, b, c, d) -> bool:
    """closed segments a-b and c-d share at least one point (exact)"""
    o1, o2, o3, o4 = _orient(a, b, c), _orient(a, b, d), _orient(c, d, a), _orient(c, d, b)
    if o1 != o2 and o3 != o4:
        return True
    return ((o1 == 0 and _on_seg(a, b, c)) or (o2 == 0 and _on_seg(a, b, d)) or (o3 == 0 and _on_seg(c, d, a))
            or (o4 == 0 and _on_seg(c, d, b)))


def area2(ring) -> int:
    """twice the signed area (shoelace), exact; positive = counter-clockwise"""
    return sum(ring[i][0] * ring[(i + 1) % len(ring)][1] - ring[(i + 1) % len(ring)][0] * ring[i][1] for i in range(len(ring)))


def point_in_ring(p, ring) -> bool:
    """p strictly inside the ring (crossing number, exact); the caller guarantees p is not on the boundary"""
    inside = False
    n = len(ring)
    for i in range(n):
        a, b = ring[i], ring[(i + 1) % n]
        if (a[1] > p[1]) != (b[1] > p[1]):
            # x of the edge at y = p.y compared with p.x without division: sign of (b.x-a.x)*(p.y-a.y) - (p.x-a.x)*(b.y-a.y)
            lhs = (b[0] - a[0]) * (p[1] - a[1]) - (p[0] - a[0]) * (b[1] - a[1])
            if (lhs > 0) == (b[1] > a[1]):
                inside = not inside
    return inside


def ring_problem(ring) -> str | None:
    """None when `ring` (an OPEN ring of integer points) is a simple polygon: >= 3 vertices, no repeated vertex, no
    self-intersection or touching, no spike, non-zero area. Exact integer arithmetic."""
    n = len(ring)
    if n < 3:
        return "a ring needs at least 3 vertices"
    if n > MAX_RING:
        return f"a ring has at most {MAX_RING} vertices"
    if len({tuple(p) for p in ring}) != n:
        return "a ring may not repeat a vertex"
    for i in range(n):
        j = (i + 1) % n
        for k in range(i + 1, n):
            l = (k + 1) % n
            if k == j:                                       # adjacent edges: only the shared vertex, no spike back along the edge
                c = ring[l]
                if _orient(ring[i], ring[j], c) == 0 and ((ring[j][0] - ring[i][0]) * (c[0] - ring[j][0])
                                                          + (ring[j][1] - ring[i][1]) * (c[1] - ring[j][1])) < 0:
                    return "a ring may not fold back on itself (spike)"
            elif l == i:
                c = ring[k]
                if _orient(ring[k], ring[i], ring[j]) == 0 and ((ring[i][0] - ring[k][0]) * (ring[j][0] - ring[i][0])
                                                                + (ring[i][1] - ring[k][1]) * (ring[j][1] - ring[i][1])) < 0:
                    return "a ring may not fold back on itself (spike)"
            elif seg_intersect(ring[i], ring[j], ring[k], ring[l]):
                return "a ring may not intersect or touch itself"
    if area2(ring) == 0:
        return "a ring needs a non-zero area"
    return None


def geom_problem(geom) -> str | None:
    """None when {ring, holes?} is a valid polygon with holes (exact): simple rings, every hole strictly inside the shell,
    holes neither touching the shell, nor each other, nor nested"""
    if not isinstance(geom.get("ring"), list) or not isinstance(geom.get("holes", []), list) \
            or not all(isinstance(h, list) for h in geom.get("holes", [])):
        return "geom must be {ring, holes?} with lists of points"
    ring = _norm_ring(geom["ring"])
    holes = [_norm_ring(h) for h in geom.get("holes", [])]
    if len(holes) > MAX_HOLES:
        return f"at most {MAX_HOLES} holes"
    for r in [ring] + holes:
        if not (isinstance(r, list) and all(_pt(p) for p in r)):
            return "ring points must be [x_mm, y_mm] integers"
        m = ring_problem(r)
        if m:
            return m
    rings = [ring] + holes
    for i in range(len(rings)):
        for j in range(i + 1, len(rings)):
            for a in range(len(rings[i])):
                for b in range(len(rings[j])):
                    if seg_intersect(rings[i][a], rings[i][(a + 1) % len(rings[i])], rings[j][b], rings[j][(b + 1) % len(rings[j])]):
                        return "a hole may not touch the shell or another hole"
    for k, h in enumerate(holes):
        if not point_in_ring(h[0], ring):
            return "a hole must lie inside the shell"
        for k2, h2 in enumerate(holes):
            if k2 != k and point_in_ring(h[0], h2):
                return "holes may not be nested"
    return None


def canon_ring(ring, ccw: bool):
    """open ring -> counter-clockwise (shell) or clockwise (hole), starting at the lexicographically smallest vertex"""
    ring = [list(p) for p in _norm_ring(ring)]
    if (area2(ring) > 0) != ccw:
        ring = ring[::-1]
    i = min(range(len(ring)), key=lambda i: tuple(ring[i]))
    return ring[i:] + ring[:i]


def _check_geom(op, problems):
    oid = op.get("id")
    g = op.get("geom")
    if not (isinstance(g, dict) and set(g) <= {"ring", "holes"} and isinstance(g.get("ring"), list)
            and isinstance(g.get("holes", []), list) and all(isinstance(h, list) for h in g.get("holes", []))):
        _p(problems, "OPS_BAD_GEOMETRY", "geom must be {ring:[[x_mm,y_mm],...], holes?:[ring,...]} (open rings of integers)", oid)
        return
    if op["op"] == "building.delete":
        return
    m = geom_problem(g)
    if m:
        _p(problems, "OPS_BAD_GEOMETRY", m, oid)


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
            _check_op(o, problems)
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
            raise OpsError("OPS_BAD_JSON", f"line {n}: duplicate member {k.encode('ascii', 'backslashreplace').decode()!r}")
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
    if h.get("schema") != OPS_SCHEMA or h.get("schema_version") != OPS_SCHEMA_VERSION:
        _p(problems, "OPS_BAD_HEADER", f"schema must be {OPS_SCHEMA} version {OPS_SCHEMA_VERSION}")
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


def _check_set(op, table, problems, required=()):
    s = op.get("set")
    oid = op.get("id")
    if not isinstance(s, dict) or not s:
        _p(problems, "OPS_BAD_VALUE", "set must be a non-empty object", oid)
        return
    for k, v in sorted(s.items()):
        if k not in table:
            _p(problems, "OPS_UNKNOWN_FIELD", f"set field {k!r} is not realised by {op['op']} (allowed: {sorted(table)})", oid)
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


def _check_op(op, problems):
    oid = op.get("id")
    if not (isinstance(oid, str) and ID_RE.match(oid)):
        _p(problems, "OPS_BAD_ID", f"id {oid!r} must match [a-z0-9][a-z0-9._-]{{0,63}}", oid if isinstance(oid, str) else None)
        oid = None
    name = op.get("op")
    if name in FOOTPRINT_OPS and not FOOTPRINT_ENABLED:
        _p(problems, "OPS_FOOTPRINT_DEFERRED", f"{name} changes a building footprint, which changes the terrain tiles under it; "
           "footprint edits are deferred to a later milestone with a redesigned terrain gate (Milestone A: building.set, "
           "tree ops, review-mark, note)", oid)
        return
    if isinstance(name, str) and name not in OPS and (name.startswith("terrain") or name.startswith("ground")):
        _p(problems, "OPS_UNSUPPORTED_TERRAIN", "terrain editing is not part of Milestone A (buildings, trees and notes only); "
           "terrain changes only as the build's own footprint cut", oid)
        return
    if not isinstance(name, str) or name not in OPS:
        _p(problems, "OPS_UNKNOWN_OP", f"op {str(name)[:40]!r} is not defined in o3e.ops/1 Milestone A (known: {sorted(OPS)})", oid)
        return
    allowed, required = OPS[name]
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
        if name not in ("tree.add", "building.add"):
            _p(problems, "OPS_UNKNOWN_FIELD", "ekey applies to tree.add and building.add only", oid)
        elif not (isinstance(op["ekey"], str) and KEY_RE.match(op["ekey"])):
            _p(problems, "OPS_BAD_VALUE", "ekey must be a key of 1..80 characters [A-Za-z0-9:/._#~-]", oid)
    if "date" in op and not (isinstance(op["date"], str) and DATE_RE.match(op["date"])):
        _p(problems, "OPS_BAD_VALUE", "date must be YYYY-MM-DD", oid)
    if "target" in op:
        _check_target(op, problems)
    if name.startswith("building") and "set" in op:
        _check_set(op, BUILDING_SET, problems)
    if "neighbours" in op and op["neighbours"] not in NEIGHBOURS:
        _p(problems, "OPS_BAD_VALUE", f"neighbours must be one of {NEIGHBOURS} (report: touching neighbours are listed, an overlap of a "
           "building interior, road or water is refused; allow: the overlap is allowed and listed)", oid)
    if "geom" in op:
        _check_geom(op, problems)
    if name.startswith("tree") and "set" in op:
        _check_set(op, TREE_SET, problems, required=("height_mm", "crown_diameter_mm") if name == "tree.add" else ())
    if name == "tree.add" and not _pt(op.get("at")):
        _p(problems, "OPS_BAD_VALUE", "at must be [x_mm, y_mm]", oid)


def canonicalise(doc: Document) -> Document:
    """Normal form: rings open; ops sorted by id. Pure and idempotent."""
    ops = []
    for o in doc.ops:
        o = dict(o)
        if isinstance(o.get("geom"), dict) and isinstance(o["geom"].get("ring"), list):
            g = dict(o["geom"])
            if geom_problem(g) is None:                      # a valid polygon gets THE canonical form (CCW shell, CW holes,
                g["ring"] = canon_ring(g["ring"], True)      # smallest vertex first, holes sorted); an invalid one is left as is
                if g.get("holes"):
                    g["holes"] = sorted((canon_ring(h, False) for h in g["holes"]), key=lambda h: tuple(h[0]))
                else:
                    g.pop("holes", None)
            else:
                g["ring"] = _norm_ring(g["ring"])
                if isinstance(g.get("holes"), list):
                    g["holes"] = [_norm_ring(h) for h in g["holes"]]
            o["geom"] = g
        ops.append(o)
    return Document(doc.header, sorted(ops, key=SORT), doc.problems)


def canonical_bytes(doc: Document) -> bytes:
    doc = canonicalise(doc)
    return b"".join(canon.canonical_bytes(o) + b"\n" for o in [doc.header] + doc.ops)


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
        if op.get("op") in ("building.add", "building.replace") and bbox_mm is not None and mm and isinstance(op.get("geom"), dict) \
                and isinstance(op["geom"].get("ring"), list) and all(_pt(p) for p in op["geom"]["ring"]):
            if any(not (bbox_mm[0] <= x <= bbox_mm[2] and bbox_mm[1] <= y <= bbox_mm[3]) for x, y in op["geom"]["ring"]):
                _p(problems, "OPS_OUTSIDE_REGION", "footprint leaves the region bbox (never clipped silently)", oid)
        if op.get("op") == "tree.add" and bbox_mm is not None and mm and _pt(op.get("at")):
            x, y = op["at"]
            if not (bbox_mm[0] <= x <= bbox_mm[2] and bbox_mm[1] <= y <= bbox_mm[3]):
                _p(problems, "OPS_OUTSIDE_REGION", "tree leaves the region bbox", oid)
    # conflicts: per (kind, key) target; two ops on one target must be sets on disjoint fields
    by_target = {}
    for op in doc.ops:
        t = op.get("target")
        if isinstance(t, dict) and isinstance(t.get("key"), str) and isinstance(op.get("op"), str) \
                and op.get("op") in OPS:
            by_target.setdefault((op["op"].split(".")[0], t["key"]), []).append(op)
    for (kind, key), ops in sorted(by_target.items()):
        if len(ops) < 2:
            continue
        names = sorted(o["op"] for o in ops)
        if all(o["op"] == f"{kind}.set" for o in ops):
            seen = {}
            for o in ops:
                for f in (o.get("set") or {}):
                    f = "height" if f in ("height_mm", "levels") else f      # levels and height_mm set the same property
                    if f in seen:
                        _p(problems, "OPS_CONFLICT", f"{kind} {key}: field {f!r} is set by {seen[f]} and {o['id']}", o["id"])
                    seen[f] = o["id"]
        else:
            _p(problems, "OPS_CONFLICT", f"{kind} {key}: ops {[o['id'] for o in ops]} ({names}) cannot be combined on one target",
               ops[0]["id"])
    ek = {}
    for op in doc.ops:                                       # two created buildings with one ekey are one key twice
        if op.get("op") == "building.add" and isinstance(op.get("ekey"), str):
            if op["ekey"] in ek:
                _p(problems, "OPS_CONFLICT", f"building.add ops {ek[op['ekey']]} and {op.get('id')} use the same ekey", op.get("id"))
            ek.setdefault(op["ekey"], op.get("id"))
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
    except OSError as e:
        raise OpsError("OPS_BAD_VALUE", f"cannot write {os.fspath(path)}: {e.strerror or e}") from None


def write_atomic_under(base, below, name: str, data: bytes):
    from . import safeio
    try:
        safeio.write_atomic_under(base, below, name, data)
    except OSError as e:
        raise OpsError("OPS_BAD_VALUE", f"cannot write {name} under {os.fspath(base)}/{'/'.join(below)}: {e.strerror or e}") from None
