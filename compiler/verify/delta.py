"""VERIFY-2 V2: the Delta (o3e.delta/1): the small DECLARED permission an experimental layer carries (DESIGN.md 3.1-3.2, 3.6).

A Delta is an UPPER BOUND ("may change"), declared by the stage that owns the change from the layer's causal inputs, never from the observed
output. Canonical JSON with integers only (polygon in integer millimetres of the release's local ENU frame, tolerances in micrometres), digest-pinned.
Selectors: {"keys": [[class, source, key], ...]} (explicit owners) or {"classes": [...], "polygon_mm": [[e, n], ...]} (class set + polygon: an owner
is covered when one of its baseline feature vertices lies in the polygon). Unknown keys, unknown laws, unknown producers, overlapping entries and
entries outside the producer's CEILING are refused before any comparison."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .. import canon

SCHEMA = "o3e.delta/1"


class DeltaError(ValueError):
    """the Delta is malformed, names an unknown law/producer, or exceeds the producer's ceiling: the comparison is REFUSED"""


@dataclass(frozen=True)
class Entry:
    selector: dict
    products: tuple
    law: str
    params: dict


def _is_int(v):
    return type(v) is int


def _plain(e) -> bool:
    try:
        canon.canonical_bytes({"selector": e.selector, "products": list(e.products), "law": e.law, "params": e.params})
        return True
    except Exception:                                                          # noqa: BLE001 a malformed entry is refused by validate(), not here
        return False


def _ring_ok(g) -> bool:
    import shapely
    return bool(shapely.is_valid(g)) and g.area > 0.0


def _is_ring(r) -> bool:
    return isinstance(r, list) and len(r) >= 3 and all(isinstance(v, list) and len(v) == 2 and all(_is_int(c) for c in v) for v in r)


def _is_multi(p) -> bool:
    """the multipolygon form: a non-empty list of polygons, a polygon being a non-empty list of rings (the first is the exterior, the others are holes)"""
    return (isinstance(p, list) and len(p) >= 1 and all(isinstance(q, list) and len(q) >= 1 and all(_is_ring(r) for r in q) for q in p))


MAX_PARTS_HARD = 4096                                             # no region has more polygons than this (a malformed-input guard; the producer ceiling is lower)


def geom_mm(p, what="region"):
    """the shapely geometry (integer millimetres as floats) of a region: EITHER one ring (a list of >= 3 integer [e, n]: a simple polygon) OR a multipolygon
    (a list of polygons, each a list of rings, exterior first then holes). Valid and of positive area, or DeltaError (a bow-tie, a hole outside its exterior,
    two parts that overlap, a repeated or collinear ring have no honest area)."""
    import shapely
    if _is_ring(p):
        g = shapely.polygons(np.asarray(p, float))
    elif _is_multi(p):
        if len(p) > MAX_PARTS_HARD:
            raise DeltaError(f"{what}: {len(p)} polygons exceed {MAX_PARTS_HARD}")
        g = shapely.multipolygons([shapely.polygons(np.asarray(q[0], float), [np.asarray(r, float) for r in q[1:]] or None) for q in p])
    else:
        raise DeltaError(f"{what}: a region is one ring of >= 3 integer [e, n] points or a list of polygons (a list of rings: exterior first, then holes)")
    if not _ring_ok(g):
        raise DeltaError(f"{what}: the region must be a simple polygon (valid, with a positive area: a bow-tie, a repeated or collinear ring, a hole outside its exterior or overlapping "
                         f"parts have no honest area): {shapely.is_valid_reason(g)}")
    return g


def geom_m(p, what="region"):
    """geom_mm in metres"""
    import shapely
    return shapely.transform(geom_mm(p, what), lambda a: a / 1000.0)


def n_parts(p) -> int:
    return len(p) if _is_multi(p) else 1


def _poly(p, what):
    geom_mm(p, what)
    return p


def polygon_area_m2(poly) -> float:
    """area of a valid region (shapely, exact on the integer mm vertices; holes subtract); a region that is not valid has no area here (see geom_mm)"""
    return float(geom_mm(poly).area) / 1e6


def _ground_classes():
    from ..ops import sculpt                                  # read-only import: the ONE definition of the z-only ground classes
    return frozenset(sculpt.GROUND_CLASSES)


TEST_ENV = "O3E_VERIFY_TEST_PRODUCER"  # the "test" producer exists only in a process that sets this to "1" (the test modules do); the CLI never does it for you


def test_producer_enabled() -> bool:
    import os
    return os.environ.get(TEST_ENV) == "1"


def height_derived() -> dict:
    """the producer-declared height-derived attribute names and their bound kind (terrain.HEIGHT_DERIVED; ONE definition)"""
    from ..real import terrain
    return dict(terrain.HEIGHT_DERIVED)


# producer -> ceiling. `attrs`: the attribute names (and bound kinds) the producer may free at all; `aspects`: the assertion aspects whose kind it may change.
# There is no tolerance ceiling: the horizontal displacement of a vertical move is the model laws.horizontal_allowed_m (VERIFY-7 M-B).
# The law parameters of an entry are bounded here AND, for a producer whose causal inputs the verifier can read (ceilings.py), against the region recomputed from the layer.
MAX_PARTS = 512        # VERIFY-9 H2/M1: separate polygons (stroke areas) of ONE multipolygon entry the terrain.sculpt producer may declare; beyond it the compile is refused (typed)
CEILINGS = {
    "none": {"laws": frozenset(), "classes": frozenset(), "selector": (), "max_entries": 0, "max_area_m2": 0.0, "attrs": None, "aspects": frozenset()},
    "terrain.sculpt": {"laws": frozenset({"L-ZONLY", "L-DERIVED-OWN"}), "classes": "GROUND", "selector": ("polygon", "report"), "max_entries": 8, "max_area_m2": 4.0e6,
                       "max_parts": MAX_PARTS, "attrs": height_derived, "aspects": frozenset({"height"}),
                       # H1 (VERIFY-9): the writer scene_osm.py gives an OSM car-road centreline footprint/height/surface the SAME kind (z_kind of its draped z), so a
                       # stroke that makes the z inferred flips all three; laws.TIED_ASPECTS binds them by a recomputed rule. No other class may change any other aspect.
                       "class_aspects": {"road_centerline": frozenset({"footprint", "height", "surface"})}},
    # rules: L-OWNGEOM-Z is NOT registered here until V6 ports the rule layer (its base-vertex parameter needs a producer-recomputed ceiling, REVIEW1 M3)
    "rules": {"laws": frozenset({"L-DERIVED-OWN"}), "classes": frozenset({"building"}), "selector": ("report",), "max_entries": 4096, "max_area_m2": 0.0,
              "attrs": dict, "aspects": frozenset()},
    # test producer: both laws, every selector, small bounds (mutation harness and unit tests only; needs TEST_ENV)
    "test": {"laws": frozenset({"L-ZONLY", "L-OWNGEOM-Z", "L-DERIVED-OWN"}), "classes": "GROUND+building", "selector": ("keys", "polygon", "report"), "max_entries": 64,
             "max_area_m2": 4.0e6, "attrs": height_derived, "aspects": frozenset({"height"})},
}


def _ceiling_classes(c):
    if c == "GROUND":
        return _ground_classes()
    if c == "GROUND+building":
        return _ground_classes() | {"building"}
    return c


def _norm_ring(pts, ccw=True):
    pts = [list(v) for v in pts]
    x = sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts)))
    if (x < 0) == ccw:
        pts.reverse()
    k = min(range(len(pts)), key=lambda i: pts[i])
    return pts[k:] + pts[:k]


def normalise_polygon(poly):
    """unique encoding of a region: a ring is counter-clockwise from its lexicographically smallest vertex; a multipolygon has every exterior so, every hole
    clockwise from its smallest vertex, the holes of a polygon sorted, the polygons sorted (same area, same permission, one digest)"""
    if _is_ring(poly):
        return _norm_ring(poly)
    if _is_multi(poly):
        return sorted([_norm_ring(q[0])] + sorted(_norm_ring(r, ccw=False) for r in q[1:]) for q in poly)
    return poly


def _norm_params(p):
    if not isinstance(p, dict):
        return p
    q = dict(p)
    for k in ("classes", "attrs", "assertion_aspects"):
        if isinstance(q.get(k), list) and all(isinstance(a, str) for a in q[k]):
            q[k] = sorted(set(q[k]))
    if isinstance(q.get("class_aspects"), dict):
        q["class_aspects"] = {c: (sorted(set(a)) if isinstance(a, list) and all(isinstance(x, str) for x in a) else a) for c, a in sorted(q["class_aspects"].items())}
    if "region_mm" in q:
        q["region_mm"] = normalise_polygon(q["region_mm"])
    return q


def _norm_entry(e):
    """one canonical form per permission: products explicit and sorted, classes/attrs sorted, polygons ccw from the smallest vertex, keys sorted"""
    from .laws import LAWS
    s = e.selector
    if isinstance(s, dict):
        s = dict(s)
        if isinstance(s.get("classes"), list) and all(isinstance(c, str) for c in s["classes"]):
            s["classes"] = sorted(set(s["classes"]))
        if "polygon_mm" in s:
            s["polygon_mm"] = normalise_polygon(s["polygon_mm"])
        if isinstance(s.get("keys"), list) and all(isinstance(k, list) and all(isinstance(x, str) for x in k) for k in s["keys"]):
            s["keys"] = sorted(s["keys"])
    prods = tuple(e.products)
    if all(isinstance(p, str) for p in prods):
        if not prods and e.law in LAWS:
            prods = tuple(LAWS[e.law].free_products)
        prods = tuple(sorted(prods)) if len(set(prods)) == len(prods) else prods
    return Entry(s, prods, e.law, _norm_params(e.params))


class Delta:
    def __init__(self, layer: str, baseline_recipe: str, producer: dict, entries: list, baseline_ops: str = "none"):
        self.layer, self.baseline_recipe, self.baseline_ops, self.producer = layer, baseline_recipe, baseline_ops, dict(producer)
        ents = [_norm_entry(e) if isinstance(e, Entry) else e for e in entries]
        if all(isinstance(e, Entry) and isinstance(e.selector, dict) for e in ents):
            ents.sort(key=lambda e: canon.canonical_bytes({"selector": e.selector, "products": list(e.products), "law": e.law, "params": e.params})
                      if _plain(e) else b"")
        self.entries = ents
        self.validate()

    # ---- construction / serialisation -------------------------------------------------------------------------------------------
    @classmethod
    def empty(cls, layer="none", baseline_recipe="none"):
        return cls(layer, baseline_recipe, {"name": "none", "version": "1", "closure_digest": "none"}, [])

    def to_record(self) -> dict:
        return {"schema": SCHEMA, "layer": self.layer, "baseline_recipe": self.baseline_recipe, "baseline_ops": self.baseline_ops, "producer": self.producer,
                "entries": [{"selector": e.selector, "products": list(e.products), "law": e.law, "params": e.params} for e in self.entries]}

    def canonical_bytes(self) -> bytes:
        return canon.canonical_bytes(self.to_record())

    def digest(self) -> str:
        return canon.digest_obj(self.to_record())

    @classmethod
    def from_record(cls, r) -> "Delta":
        if not isinstance(r, dict) or set(r) != {"schema", "layer", "baseline_recipe", "baseline_ops", "producer", "entries"} or r["schema"] != SCHEMA:
            raise DeltaError(f"not an {SCHEMA} record (exact key set required)")
        ents = []
        for i, e in enumerate(r["entries"] if isinstance(r["entries"], list) else [None]):
            if not isinstance(e, dict) or set(e) != {"selector", "products", "law", "params"}:
                raise DeltaError(f"entry {i}: exact keys selector/products/law/params required")
            if not isinstance(e["products"], list) or not all(isinstance(p, str) for p in e["products"]):
                raise DeltaError(f"entry {i}: products must be a list of names")
            ents.append(Entry(e["selector"], tuple(e["products"]), e["law"], e["params"]))
        if not isinstance(r["producer"], dict) or set(r["producer"]) != {"name", "version", "closure_digest"}:
            raise DeltaError("producer must be {name, version, closure_digest}")
        return cls(r["layer"], r["baseline_recipe"], r["producer"], ents, r["baseline_ops"])

    @classmethod
    def loads(cls, data: bytes) -> "Delta":
        import json
        try:
            doc = json.loads(data.decode("utf-8"), object_pairs_hook=_nodup)
        except (ValueError, UnicodeDecodeError) as e:
            raise DeltaError(f"unreadable delta ({e})") from None
        d = cls.from_record(doc)
        try:
            if canon.canonical_bytes(doc) != canon.canonical_bytes(d.to_record()):
                raise DeltaError("delta does not round trip")
        except canon.CanonicalError as e:
            raise DeltaError(f"delta is not canonical JSON (integers only): {e}") from None
        return d

    # ---- validation (ceilings) ---------------------------------------------------------------------------------------------------
    def validate(self):
        from .laws import LAWS
        for k in ("layer", "baseline_recipe", "baseline_ops"):
            if not isinstance(getattr(self, k), str):
                raise DeltaError(f"{k} must be a string")
        pr = self.producer
        if not all(isinstance(pr.get(k), str) for k in ("name", "version", "closure_digest")):
            raise DeltaError("producer must be {name, version, closure_digest} strings")
        ceil = CEILINGS.get(pr["name"])
        if pr["name"] == "test" and not test_producer_enabled():
            raise DeltaError(f"producer 'test' is registered only when {TEST_ENV}=1 (unit tests); no ceiling is registered for it in this process")
        if ceil is None:
            raise DeltaError(f"unknown producer {pr['name']!r}: no ceiling registered")
        if len(self.entries) > ceil["max_entries"]:
            raise DeltaError(f"producer {pr['name']}: {len(self.entries)} entries exceed the ceiling {ceil['max_entries']}")
        classes_ok = _ceiling_classes(ceil["classes"])
        seen_keys = set()
        for i, e in enumerate(self.entries):
            if e.law not in LAWS:
                raise DeltaError(f"entry {i}: unknown law {e.law!r} (closed registry {sorted(LAWS)})")
            if e.law not in ceil["laws"]:
                raise DeltaError(f"entry {i}: producer {pr['name']} may not declare law {e.law}")
            law = LAWS[e.law]
            bad = [p for p in e.products if p not in law.free_products]
            if bad or len(set(e.products)) != len(e.products):
                raise DeltaError(f"entry {i}: products {bad or list(e.products)} are not freeable by {e.law} {sorted(law.free_products)}")
            law.validate_params(e.params, ceil, e.selector)
            s = e.selector
            if not isinstance(s, dict):
                raise DeltaError(f"entry {i}: selector must be an object")
            if set(s) == {"keys"}:
                kind = "keys"
                if not isinstance(s["keys"], list) or not all(isinstance(k, list) and len(k) == 3 and all(isinstance(x, str) for x in k) for k in s["keys"]):
                    raise DeltaError(f"entry {i}: keys must be [class, source, key] triples")
                for k in s["keys"]:
                    if k[0] not in classes_ok:
                        raise DeltaError(f"entry {i}: class {k[0]!r} is outside the {pr['name']} ceiling")
                    if tuple(k) in seen_keys:
                        raise DeltaError(f"entry {i}: owner {k} is declared by two entries (overlap)")
                    seen_keys.add(tuple(k))
            elif set(s) == {"report"}:
                kind = "report"
                if s["report"] not in law.free_products or getattr(law, "selector_kind", None) != "report":
                    raise DeltaError(f"entry {i}: the report selector names a derived report a derived-report law frees (got law {e.law}, report {s['report']!r})")
            elif set(s) == {"classes", "polygon_mm"}:
                kind = "polygon"
                if not isinstance(s["classes"], list) or not s["classes"] or not all(isinstance(c, str) for c in s["classes"]):
                    raise DeltaError(f"entry {i}: classes must be a non-empty list of names")
                out = sorted(set(s["classes"]) - set(classes_ok))
                if out:
                    raise DeltaError(f"entry {i}: classes {out} are outside the {pr['name']} ceiling")
                _poly(s["polygon_mm"], f"entry {i}")
                if n_parts(s["polygon_mm"]) > ceil.get("max_parts", 1):
                    raise DeltaError(f"entry {i}: {n_parts(s['polygon_mm'])} polygons exceed the producer ceiling {ceil.get('max_parts', 1)}")
                if polygon_area_m2(s["polygon_mm"]) > ceil["max_area_m2"]:
                    raise DeltaError(f"entry {i}: region of {polygon_area_m2(s['polygon_mm']):.0f} m2 exceeds the ceiling {ceil['max_area_m2']:.0f} m2")
            else:
                raise DeltaError(f"entry {i}: selector must be exactly {{keys}}, {{classes, polygon_mm}} or {{report}}")
            if kind != "report" and getattr(law, "selector_kind", None) == "report":
                raise DeltaError(f"entry {i}: law {e.law} takes the report selector only")
            if kind not in ceil["selector"]:
                raise DeltaError(f"entry {i}: producer {pr['name']} may not use a {kind} selector")
        # two polygon entries over the same class and overlapping region are caught at resolution (owner covered twice)


class DeltaProducer:
    """Base class of every producer (V5/V6 port terrain.sculpt and the rule layer onto it). The stage that OWNS a change declares its Delta from the layer's
    causal inputs ONLY: `declare` has no release argument and a producer module may not import the verifier's release/compare machinery (admission.lint).
    Registering a producer = a CEILINGS entry + a PRODUCER_MODULES entry (admission.py) + a registry law + a mutation test."""
    name = ""

    def declare(self, layer_ops, resolved, params) -> "Delta":
        raise NotImplementedError


def _nodup(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            raise ValueError(f"duplicate key {k!r}")
        d[k] = v
    return d
