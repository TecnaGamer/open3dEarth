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
from .release_integrity import ReleaseIntegrityError, bound_files, check_release
from .store import atomic_write_bytes, mkdirs

DELIVERY_SCHEMA = "o3e.delivery"
DELIVERY_VERSION = 1
ZSTD_LEVEL = 19


class DeliveryError(ValueError):
    pass


def _zstd():
    from compression import zstd           # Python >= 3.14 stdlib
    return zstd


def _checked(rel: Path):
    """The ONE integrity authority (compiler/release_integrity.py): every manifest-bound file present, hash/size
    exact, no unbound extras. Fails before anything is written."""
    try:
        return check_release(rel)
    except ReleaseIntegrityError as e:
        raise DeliveryError(f"release is not intact, refusing to package: {e}") from None


def package(rel_dir, out_dir, level: int = ZSTD_LEVEL) -> str:
    """-> digest of delivery.json. Deterministic for a given release, level and zstd library version."""
    zstd = _zstd()
    rel, out = Path(rel_dir), Path(out_dir)
    chk = _checked(rel)
    mbytes = (rel / "manifest.json").read_bytes()
    manifest = chk["manifest"]
    mkdirs(out)
    entries = {}
    for name, p in sorted(bound_files(manifest).items()):
        data = (rel / name).read_bytes()
        if canon.digest_bytes(data) != p["digest"] or len(data) != p["size"]:
            raise DeliveryError(f"{name}: release file changed while packaging; refusing")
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
    try:
        manifest = json.loads(mbytes)
        bound = bound_files(manifest)
    except (ValueError, ReleaseIntegrityError) as e:
        raise DeliveryError(f"manifest unusable: {e}") from None
    files = doc.get("files")
    if not isinstance(files, dict):
        raise DeliveryError("delivery.json: files missing")
    missing, unknown = sorted(set(bound) - set(files)), sorted(set(files) - set(bound))
    if missing or unknown:
        raise DeliveryError(f"delivery does not cover the manifest bindings exactly: missing {missing}, unbound {unknown}")
    allowed = {"delivery.json", "manifest.json"} | {f"{n}.zst" for n in bound}
    extra = sorted(q.name for q in pkg.iterdir() if q.name not in allowed)
    if extra:
        raise DeliveryError(f"unknown extra files in delivery package: {extra}")
    # Phase 1: decode and verify EVERYTHING in memory; phase 2 writes. A bad file never leaves a partial recovery.
    recovered = {}
    for name, e in sorted(files.items()):
        want = bound[name]
        if (not isinstance(e, dict) or e.get("delivery_file") != f"{name}.zst" or e.get("authoritative_digest") != want["digest"]
                or e.get("authoritative_size") != want["size"]):
            raise DeliveryError(f"{name}: delivery entry does not match the manifest binding")
        try:
            zb = (pkg / e["delivery_file"]).read_bytes()
            if canon.digest_bytes(zb) != e.get("delivery_digest") or len(zb) != e.get("delivery_size"):
                raise DeliveryError(f"{name}: delivery file does not match delivery.json")
            data = zstd.decompress(zb)
        except (zstd.ZstdError, OSError) as x:
            raise DeliveryError(f"{name}: delivery file unreadable ({x})") from None
        if canon.digest_bytes(data) != want["digest"] or len(data) != want["size"]:
            raise DeliveryError(f"{name}: decompressed bytes do not match the authoritative digest")
        recovered[name] = data
    mkdirs(out)
    for name, data in sorted(recovered.items()):
        atomic_write_bytes(out / name, data)
    atomic_write_bytes(out / "manifest.json", mbytes)
    return doc
