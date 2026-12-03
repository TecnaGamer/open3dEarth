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


def _immutable(arr: np.ndarray) -> np.ndarray:
    """int64 array backed by an immutable bytes object: its WRITEABLE flag can never be re-enabled, so content (and
    hence the stored observation_id) cannot be changed after construction."""
    le = np.ascontiguousarray(arr, dtype="<i8")
    return np.frombuffer(le.tobytes(), dtype="<i8").reshape(le.shape)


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

    def __post_init__(self):
        if not isinstance(self.provenance, Provenance):
            raise ProvenanceError("observation without provenance record")
        if not isinstance(self.kind, Kind):
            raise ValueError("kind must be a Kind")
        if not self.external_key or not self.feature_class:
            raise ValueError("external_key and feature_class are required")
        if np.asarray(self.positions_q).dtype.kind == "f":
            raise PrecisionError("positions_q: positions must be quantized int64 ECEF, not float")
        pos = validate_quanta(self.positions_q, "positions_q")          # dtype + domain before narrowing
        _shape(pos, 3, "positions_q")
        t = np.asarray(self.triangles)
        if t.dtype.kind not in "iu":
            raise ValueError(f"triangles: integer indices required, got {t.dtype}")
        _shape(t, 3, "triangles")
        if t.size and not bool(np.all((t >= 0) & (t < len(pos)))):     # checked in the native dtype
            raise ValueError("triangle index out of range")
        pos, tri = _immutable(pos), _immutable(t)
        attrs = tuple(sorted((str(k), v) for k, v in self.attributes))
        for _, v in attrs:
            if isinstance(v, float) or not isinstance(v, (int, str)):
                raise canon.CanonicalError("attribute values must be int or str (explicit units)")
        object.__setattr__(self, "positions_q", pos)
        object.__setattr__(self, "triangles", tri)
        object.__setattr__(self, "attributes", attrs)
        object.__setattr__(self, "observation_id", "obs-" + canon.hex_of(canon.digest_obj(self.body())))

    def body(self) -> dict:
        return {"schema": "o3e.observation", "schema_version": 1, "external_key": self.external_key,
                "source_id": self.provenance.source_id, "feature_class": self.feature_class,
                "kind": self.kind.value, "frame": self.frame_digest,
                "positions_q": canon.array_digest(self.positions_q), "n_positions": int(len(self.positions_q)),
                "triangles": canon.array_digest(self.triangles), "n_triangles": int(len(self.triangles)),
                "attributes": [[k, v] for k, v in self.attributes], "provenance": self.provenance.to_record()}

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

    def __post_init__(self):
        if self.kind != "crossing":
            raise ValueError(f"unsupported relation kind {self.kind!r}")
        if not isinstance(self.provenance, Provenance):
            raise ProvenanceError("relation without provenance")
        if not isinstance(self.min_clearance_mm, int) or self.min_clearance_mm < 0:
            raise ValueError("min_clearance_mm must be a non-negative int")

    def to_record(self) -> dict:
        return {"kind": self.kind, "over": list(self.over), "under": list(self.under),
                "min_clearance_mm": self.min_clearance_mm, "evidence": self.evidence.value,
                "provenance": self.provenance.to_record()}

    @property
    def relation_id(self) -> str:
        return "rel-" + canon.hex_of(canon.digest_obj(self.to_record()))
