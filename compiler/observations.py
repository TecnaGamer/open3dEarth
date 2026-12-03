"""Normalized, immutable, content-addressed observation records with provenance."""
from __future__ import annotations

import enum
from dataclasses import dataclass, field

import numpy as np

from . import canon
from .coordinates import PrecisionError, validate_quanta


class Kind(str, enum.Enum):
    OBSERVED = "OBSERVED"
    INFERRED = "INFERRED"
    PROCEDURAL = "PROCEDURAL"
    UNKNOWN = "UNKNOWN"


_STRENGTH = {Kind.OBSERVED: 3, Kind.INFERRED: 2, Kind.PROCEDURAL: 1, Kind.UNKNOWN: 0}


def meet(kinds) -> Kind:
    """Evidence meet (ADR-reassessment 1b): the WEAKEST of all contributions (OBSERVED > INFERRED > PROCEDURAL >
    UNKNOWN). No thresholds, no votes: one inferred contribution makes the result inferred. Empty -> UNKNOWN."""
    ks = [Kind(k) for k in kinds]
    return min(ks, key=lambda k: _STRENGTH[k]) if ks else Kind.UNKNOWN


def _assertions(a, kind: Kind, default_names: tuple, what: str, extended: tuple = ()) -> tuple:
    """Normalize an assertion vector ((name, Kind), ...) -> sorted tuple of (name, Kind). Empty -> explicit legacy
    normalization: every default name carries `kind`. A non-empty vector must name EXACTLY the default names, or exactly
    the default names plus every name of `extended` (M2-a: property-level evidence such as a deck's width separate from
    its horizontal footprint and height). A partial vector (M1-R06: only height=OBSERVED, or default names plus a
    subset of the extension) must not stand for the whole record. The record's kind must equal the meet of ALL its
    assertions (the extension can only lower the kind, never raise it)."""
    if not a:
        a = tuple((n, kind) for n in default_names)
    out = tuple(sorted((str(n), Kind(k)) for n, k in (a.items() if isinstance(a, dict) else a)))
    if len({n for n, _ in out}) != len(out) or not all(n for n, _ in out):
        raise ValueError(f"{what}: assertion names must be distinct and non-empty")
    names = {n for n, _ in out}
    if names != set(default_names) and not (extended and names == set(default_names) | set(extended)):
        raise ProvenanceError(f"INCOMPLETE_ASSERTIONS: {what} names {sorted(n for n, _ in out)} != "
                              f"{sorted(default_names)}" + (f" (or + {sorted(extended)})" if extended else ""))
    if meet(k for _, k in out) != kind:
        raise ProvenanceError(f"MISLABELED_EVIDENCE: {what} kind {kind.value} != meet of assertions "
                              f"{[(n, k.value) for n, k in out]}")
    return out


FEATURE_ASSERTIONS = ("footprint", "height", "surface")
FEATURE_ASSERTIONS_EXT = ("width",)        # optional, all-or-nothing extension (M2-a property-level provenance)
RELATION_ASSERTIONS = ("clearance", "order")


class ProvenanceError(ValueError):
    pass


@dataclass(frozen=True)
class Provenance:
    source_id: str          # stable dataset identifier (not a feature identity)
    source_version: str     # dataset release/version
    vintage: str            # capture/valid date or range of the data (ISO 8601)
    retrieved: str          # retrieval date (ISO 8601) or "synthetic"
    licence_id: str         # SPDX-like identifier or project licence-record id
    attribution: str        # attribution text required by the licence
    processing: tuple = ()  # ordered processing steps "name@version"
    terms: tuple = ()       # resolvable terms records "terms_id@version", one per contributing source (see terms.py)

    def __post_init__(self):
        for name in ("source_id", "source_version", "vintage", "retrieved", "licence_id", "attribution"):
            v = getattr(self, name)
            if not isinstance(v, str) or not v.strip():
                raise ProvenanceError(f"provenance.{name} missing or empty")
        if not isinstance(self.processing, tuple) or not self.processing or \
                not all(isinstance(s, str) and "@" in s for s in self.processing):
            raise ProvenanceError("provenance.processing must be a non-empty tuple of 'step@version'")
        if not isinstance(self.terms, tuple) or not all(isinstance(t, str) and "@" in t for t in self.terms) or \
                len(set(self.terms)) != len(self.terms):
            raise ProvenanceError("provenance.terms must be a tuple of distinct 'terms_id@version' strings")

    def to_record(self) -> dict:
        return {"schema": "o3e.provenance", "schema_version": 1, "source_id": self.source_id,
                "source_version": self.source_version, "vintage": self.vintage, "retrieved": self.retrieved,
                "licence_id": self.licence_id, "attribution": self.attribution, "processing": list(self.processing),
                "terms": sorted(self.terms)}

    def with_step(self, step: str) -> "Provenance":
        return Provenance(self.source_id, self.source_version, self.vintage, self.retrieved, self.licence_id,
                          self.attribution, self.processing + (step,), self.terms)

    @classmethod
    def from_record(cls, r: dict) -> "Provenance":
        return cls(r["source_id"], r["source_version"], r["vintage"], r["retrieved"], r["licence_id"],
                   r["attribution"], tuple(r["processing"]), tuple(r.get("terms", ())))


class _Payload:
    """Immutable int64 payload: the bytes object is the only state. Every access returns a FRESH read-only view, so
    neither content nor shape/strides metadata of the hashed payload can be changed through the returned array."""
    __slots__ = ("_b", "_shape")

    def __init__(self, arr: np.ndarray):
        le = np.ascontiguousarray(arr, dtype="<i8")
        object.__setattr__(self, "_b", le.tobytes())
        object.__setattr__(self, "_shape", tuple(int(v) for v in le.shape))

    def __setattr__(self, k, v):
        raise AttributeError("payload is immutable")

    def view(self) -> np.ndarray:
        return np.frombuffer(self._b, dtype="<i8").reshape(self._shape)


def _payload_property(name):
    slot = "_" + name

    def get(self):
        return self.__dict__[slot].view()

    def set_(self, value):                 # only the dataclass __init__ may set it (once); afterwards frozen
        if slot in self.__dict__:
            raise AttributeError(f"cannot assign to field {name!r}")
        self.__dict__["_raw_" + name] = value
    return property(get, set_)


def _shape(a: np.ndarray, cols: int, what: str):
    if a.ndim != 2 or a.shape[1] != cols:
        raise ValueError(f"{what}: expected (n,{cols}) array, got {a.shape}")


@dataclass(frozen=True)
class Observation:
    """One source statement about a physical thing. Immutable; observation_id = digest of the canonical body.
    Lifecycle fields (feature ID, status) are deliberately NOT part of the body (R-016d contract #5)."""
    external_key: str              # source-scoped key, e.g. "way/123"; a mapping, never an identity
    feature_class: str             # e.g. terrain, road, bridge_deck, junction, tunnel_road
    kind: Kind
    frame_digest: str
    positions_q: np.ndarray        # (n,3) int64 ECEF quanta
    triangles: np.ndarray          # (m,3) int64 vertex indices
    provenance: Provenance
    attributes: tuple = ()         # sorted ((key, int|str), ...)
    observation_id: str = field(default="", compare=False)
    assertions: tuple = ()         # ((name, Kind), ...): per-assertion evidence; kind == meet(assertions)

    def __post_init__(self):
        if not isinstance(self.provenance, Provenance):
            raise ProvenanceError("observation without provenance record")
        if not isinstance(self.kind, Kind):
            raise ValueError("kind must be a Kind")
        if not self.external_key or not self.feature_class:
            raise ValueError("external_key and feature_class are required")
        raw_p, raw_t = self.__dict__.pop("_raw_positions_q"), self.__dict__.pop("_raw_triangles")
        if np.asarray(raw_p).dtype.kind == "f":
            raise PrecisionError("positions_q: positions must be quantized int64 ECEF, not float")
        pos = validate_quanta(raw_p, "positions_q")          # dtype + domain before narrowing
        _shape(pos, 3, "positions_q")
        t = np.asarray(raw_t)
        if t.dtype.kind not in "iu":
            raise ValueError(f"triangles: integer indices required, got {t.dtype}")
        _shape(t, 3, "triangles")
        if t.size and not bool(np.all((t >= 0) & (t < len(pos)))):     # checked in the native dtype
            raise ValueError("triangle index out of range")
        attrs = tuple(sorted((str(k), v) for k, v in self.attributes))
        for _, v in attrs:
            if isinstance(v, float) or not isinstance(v, (int, str)):
                raise canon.CanonicalError("attribute values must be int or str (explicit units)")
        self.__dict__["_positions_q"] = _Payload(pos)
        self.__dict__["_triangles"] = _Payload(t)
        object.__setattr__(self, "attributes", attrs)
        object.__setattr__(self, "assertions", _assertions(self.assertions, self.kind, FEATURE_ASSERTIONS,
                                                           f"observation {self.external_key}",
                                                           FEATURE_ASSERTIONS_EXT))
        object.__setattr__(self, "observation_id", self.recompute_id())

    def recompute_id(self) -> str:
        return "obs-" + canon.hex_of(canon.digest_obj(self.body()))

    def verify_id(self):
        """Consumption check (review-2 K): the stored ID must equal the digest of the body as it is now."""
        if self.recompute_id() != self.observation_id:
            raise ProvenanceError(f"OBSERVATION_ID_MISMATCH: {self.external_key} body no longer matches "
                                  f"{self.observation_id}")

    def body(self) -> dict:
        return {"schema": "o3e.observation", "schema_version": 1, "external_key": self.external_key,
                "source_id": self.provenance.source_id, "feature_class": self.feature_class,
                "kind": self.kind.value, "frame": self.frame_digest,
                "positions_q": canon.array_digest(self.positions_q), "n_positions": int(len(self.positions_q)),
                "triangles": canon.array_digest(self.triangles), "n_triangles": int(len(self.triangles)),
                "attributes": [[k, v] for k, v in self.attributes], "provenance": self.provenance.to_record(),
                "assertions": [[n, k.value] for n, k in self.assertions]}

    @property
    def source_key(self) -> tuple:
        return (self.provenance.source_id, self.external_key)

    @property
    def geometry_digest(self) -> str:
        return canon.digest_obj([canon.array_digest(self.positions_q), canon.array_digest(self.triangles),
                                 self.frame_digest])


@dataclass(frozen=True)
class Relation:
    """Declared relationship between features, referenced by source keys (resolved to feature IDs later).
    kind 'crossing': `over` passes above `under` with at least min_clearance_mm vertical separation."""
    kind: str
    over: tuple            # (source_id, external_key)
    under: tuple
    min_clearance_mm: int
    evidence: Kind
    provenance: Provenance
    assertions: tuple = ()         # ((name, Kind), ...) e.g. order OBSERVED, clearance INFERRED; evidence = meet

    def __post_init__(self):
        if self.kind != "crossing":
            raise ValueError(f"unsupported relation kind {self.kind!r}")
        if not isinstance(self.provenance, Provenance):
            raise ProvenanceError("relation without provenance")
        if not isinstance(self.min_clearance_mm, int) or self.min_clearance_mm < 0:
            raise ValueError("min_clearance_mm must be a non-negative int")
        object.__setattr__(self, "assertions", _assertions(self.assertions, Kind(self.evidence), RELATION_ASSERTIONS,
                                                           f"relation {self.over}->{self.under}"))

    def to_record(self) -> dict:
        return {"kind": self.kind, "over": list(self.over), "under": list(self.under),
                "min_clearance_mm": self.min_clearance_mm, "evidence": self.evidence.value,
                "provenance": self.provenance.to_record(), "assertions": [[n, k.value] for n, k in self.assertions]}

    @property
    def relation_id(self) -> str:
        return "rel-" + canon.hex_of(canon.digest_obj(self.to_record()))


Observation.positions_q = _payload_property("positions_q")
Observation.triangles = _payload_property("triangles")
