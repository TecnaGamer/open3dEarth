"""Canonical encoding, digests and schema-version handling.

Canonical JSON (PROVISIONAL): UTF-8, sorted keys, no whitespace, only dict/list/str/int/bool/None.
Floats are rejected so authoritative records carry explicit integer units (mm, quanta) and encode identically
in any language. Digests are tagged ("sha256:<hex>") so the algorithm can be migrated.
"""
from __future__ import annotations

import hashlib
import json

import numpy as np

DIGEST_ALGO = "sha256"


class CanonicalError(ValueError):
    pass


def _check(obj, path="$"):
    if obj is None or isinstance(obj, (bool, str)):
        return
    if isinstance(obj, int):
        return
    if isinstance(obj, float):
        raise CanonicalError(f"float not allowed in canonical record at {path}: {obj!r}")
    if isinstance(obj, dict):
        for k, v in obj.items():
            if not isinstance(k, str):
                raise CanonicalError(f"non-string key at {path}: {k!r}")
            _check(v, f"{path}.{k}")
        return
    if isinstance(obj, (list, tuple)):
        for i, v in enumerate(obj):
            _check(v, f"{path}[{i}]")
        return
    raise CanonicalError(f"type {type(obj).__name__} not allowed in canonical record at {path}")


def canonical_bytes(obj) -> bytes:
    _check(obj)
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode("utf-8")


def digest_bytes(data: bytes) -> str:
    return f"{DIGEST_ALGO}:" + hashlib.sha256(data).hexdigest()


def digest_obj(obj) -> str:
    return digest_bytes(canonical_bytes(obj))


def hex_of(digest: str) -> str:
    algo, _, hexpart = digest.partition(":")
    if algo != DIGEST_ALGO or len(hexpart) != 64:
        raise CanonicalError(f"unsupported digest {digest!r}")
    return hexpart


def array_digest(arr: np.ndarray) -> str:
    """Digest of an integer array in explicit little-endian layout, including dtype and shape."""
    if arr.dtype.kind not in "iu":
        raise CanonicalError(f"array_digest only for integer arrays, got {arr.dtype}")
    le = np.ascontiguousarray(arr, dtype=arr.dtype.newbyteorder("<"))
    head = canonical_bytes({"dtype": le.dtype.str, "shape": list(le.shape)})
    return digest_bytes(head + b"\x00" + le.tobytes())


# ---- schema versions -------------------------------------------------------------------------------------------
CURRENT_SCHEMAS = {
    "o3e.observation": 1,
    "o3e.provenance": 1,
    "o3e.frame": 1,
    "o3e.registry": 1,          # legacy (pre-ledger); detected and refused by workspace.load_ledger
    "o3e.identity_ledger": 1,
    "o3e.current": 1,
    "o3e.workspace": 1,
    "o3e.terms_registry": 1,
    "o3e.manifest": 1,
    "o3e.feature": 1,              # per-feature record; also the legacy features.json collection (read-only)
    "o3e.features": 2,             # features.arrow product (compiler/product_formats.py); v1 = features.json
    "o3e.collision": 2,            # collision.o3col header (product_formats); v1 = magic O3ECOL\0\1, legacy
    "o3e.ownership_report": 2,     # v2: exact gate (ownership-exact@1); v1 reports are not read by any path
    "o3e.fixture": 1,
    "o3e.action": 1,
}


class SchemaError(ValueError):
    pass


def migrate(record: dict) -> dict:
    """Migration hook (STUB). Returns records already at the current version; rejects unknown or future versions.
    Real migrations register here when a schema_version is bumped."""
    schema = record.get("schema")
    version = record.get("schema_version")
    if schema not in CURRENT_SCHEMAS:
        raise SchemaError(f"unknown schema {schema!r}")
    if version == CURRENT_SCHEMAS[schema]:
        return record
    raise SchemaError(f"no migration path for {schema} v{version} (current v{CURRENT_SCHEMAS[schema]})")
