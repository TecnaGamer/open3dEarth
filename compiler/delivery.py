"""Delivery packaging (BIN-1): compression is a transform FROM the authoritative release, never a source of truth.

package(release) writes <product>.zst (zstd, stdlib compression.zstd) for every manifest-bound file plus the manifest
itself, and delivery.json binding each compressed file to the authoritative digest/size it must decompress to.
unpack() decompresses and refuses any file whose bytes do not re-hash to the manifest (a damaged or substituted
delivery file can never become authority). The release directory and its digests are unchanged by packaging.
"""
from __future__ import annotations

import json
from pathlib import Path

from . import canon
from .store import atomic_write_bytes, mkdirs

DELIVERY_SCHEMA = "o3e.delivery"
DELIVERY_VERSION = 1
ZSTD_LEVEL = 19


class DeliveryError(ValueError):
    pass


def _zstd():
    from compression import zstd           # Python >= 3.14 stdlib
    return zstd


def _bound_files(rel: Path, manifest: dict) -> dict:
    files = {n: p for n, p in manifest.get("products", {}).items()}
    led = (manifest.get("identity") or {}).get("ledger")
    if isinstance(led, dict) and (rel / "ledger.json").is_file():
        files["ledger.json"] = led
    return files


def package(rel_dir, out_dir, level: int = ZSTD_LEVEL) -> str:
    """-> digest of delivery.json. Deterministic for a given release, level and zstd library version."""
    zstd = _zstd()
    rel, out = Path(rel_dir), Path(out_dir)
    mbytes = (rel / "manifest.json").read_bytes()
    manifest = json.loads(mbytes)
    mkdirs(out)
    entries = {}
    for name, p in sorted(_bound_files(rel, manifest).items()):
        data = (rel / name).read_bytes()
        if canon.digest_bytes(data) != p["digest"] or len(data) != p["size"]:
            raise DeliveryError(f"{name}: release file does not match the manifest; refusing to package")
        z = zstd.compress(data, level=level)
        atomic_write_bytes(out / f"{name}.zst", z)
        entries[name] = {"authoritative_digest": p["digest"], "authoritative_size": p["size"],
                         "delivery_file": f"{name}.zst", "delivery_digest": canon.digest_bytes(z),
                         "delivery_size": len(z)}
    atomic_write_bytes(out / "manifest.json", mbytes)       # small; kept plain so a client can read the bindings
    doc = canon.canonical_bytes({"schema": DELIVERY_SCHEMA, "schema_version": DELIVERY_VERSION,
                                 "release_manifest": canon.digest_bytes(mbytes), "codec": "zstd", "level": level,
                                 "codec_version": ".".join(map(str, zstd.zstd_version_info)), "files": entries})
    atomic_write_bytes(out / "delivery.json", doc)
    return canon.digest_bytes(doc)


def unpack(pkg_dir, out_dir) -> dict:
    """Decompress a delivery package; every file must re-hash to the authoritative manifest digest."""
    zstd = _zstd()
    pkg, out = Path(pkg_dir), Path(out_dir)
    doc = json.loads((pkg / "delivery.json").read_bytes())
    if doc.get("schema") != DELIVERY_SCHEMA or doc.get("schema_version") != DELIVERY_VERSION or doc.get("codec") != "zstd":
        raise DeliveryError(f"unsupported delivery package {doc.get('schema')!r} v{doc.get('schema_version')!r}")
    mbytes = (pkg / "manifest.json").read_bytes()
    if canon.digest_bytes(mbytes) != doc["release_manifest"]:
        raise DeliveryError("manifest does not match delivery.json")
    manifest = json.loads(mbytes)
    bound = dict(manifest.get("products", {}))
    led = (manifest.get("identity") or {}).get("ledger")
    if isinstance(led, dict):
        bound["ledger.json"] = led
    mkdirs(out)
    for name, e in sorted(doc["files"].items()):
        want = bound.get(name)
        if want is None or want["digest"] != e["authoritative_digest"]:
            raise DeliveryError(f"{name}: not bound by the release manifest")
        try:
            data = zstd.decompress((pkg / e["delivery_file"]).read_bytes())
        except (zstd.ZstdError, OSError) as x:
            raise DeliveryError(f"{name}: delivery file unreadable ({x})") from None
        if canon.digest_bytes(data) != want["digest"] or len(data) != want["size"]:
            raise DeliveryError(f"{name}: decompressed bytes do not match the authoritative digest")
        atomic_write_bytes(out / name, data)
    atomic_write_bytes(out / "manifest.json", mbytes)
    return doc
