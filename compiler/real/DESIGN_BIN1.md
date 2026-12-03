# BIN-1 design note: compact binary products (2026-12-03, implementer Claude Opus 5.5)

Measurements: docs/STORAGE_BASELINE.md (LOCAL-MEASURED on the VAL-2 releases and on fresh BIN-1 compiles).

## Root invariants (unchanged, now enforced by format)
1. Authority = exact int64 ECEF quanta + canonical feature records; ownership gate and validators judge those integers
   (ADR-reassessment s3). No float in an authoritative product.
2. Every release byte is deterministic and digest-bound (manifest); readers fail closed on unknown versions.
3. Compression is a delivery transform from the authority (verified by digest on unpack), never the source of truth.
4. Storage hierarchy (SYNTHESIS s1.5): dedupe/share before codec.

## Candidates and decision
| product | candidates (measured) | decision |
|---|---|---|
| features (geometry + metadata) | canonical JSON (today); Arrow IPC file; Arrow IPC + buffer zstd/lz4; Parquet none/zstd; GeoParquet | **Arrow IPC file, no buffer compression** (`features.arrow`, o3e.features v2). Half the JSON bytes, decode 7-10x faster, zero-copy columnar, spec-stable, readable by DuckDB/pyarrow/arrow-rs. Parquet is smaller uncompressed (encodings) but couples representation to encoder choices/page stats, and Parquet+zstd is larger than Arrow+zstd of the whole file. GeoParquet rejected for authority: WKB is float64, has no indexed-mesh type (TIN = one polygon per triangle), CRS model does not carry our pinned local frame; possible later as an interchange export of footprints. |
| collision | o3col v1 (f64 ENU, unshared, per-triangle surface id); o3col v2 (int32 quanta offsets, welded, surface ranges); glTF float32 | **o3col v2**. Exact (same integers as the authority, decoded by the same LocalFrame function, so collision == features bit for bit); 50% of v1. glTF positions are float32 (<= 1 mm, not exact) so cannot be the exact collision product. |
| visual | plain glTF (today); gltfpack meshopt (EXT_meshopt_compression) lossless positions / KHR_mesh_quantization 14/16 bit; Draco 14/16/20 bit | **Release keeps plain glTF** (validated, <= 1 mm declared). Delivery variants measured only. Meshopt 16-bit and Draco 14/16-bit break the 1 mm bound (largest per-feature mesh ~1 km -> 7-31 mm). Draco 20-bit (0.5 mm) and meshopt without quantization keep it. Next step needs per-tile meshes (<= 65 m for 16-bit at 1 mm) = LOD/tiling work, not a codec. KTX2 not applicable yet (no textures). |
| provenance/manifest/ledger | JSON vs zstd | **Keep canonical JSON** (17-30x zstd ratio; re-encoding into tables buys little and costs an audit format). |
| delivery | zstd (stdlib, Python 3.14), gzip | **zstd level 19 package** bound to manifest digests (`compiler/delivery.py`). |

## Contracts (ONE owner: compiler/product_formats.py; replaces products.features_doc + both o3col writers/readers)
- `features.arrow` = Arrow IPC file, one record batch, rows sorted by feature_id; columns feature_id, class, kind,
  observations, external_keys, attributes (key, value as canonical JSON text), assertions, positions
  list<fixed_size_list<int32,3>> = p - origin_q, triangles list<fixed_size_list<uint32,3>>; schema metadata
  o3e.schema=o3e.features, o3e.schema_version=2, o3e.record_schema=o3e.feature/1, o3e.frame (+ full frame record).
  Lossless: each row re-serializes to the exact canonical o3e.feature v1 record bytes (the per-feature CAS blobs).
  |p - origin_q| < 2^31 is checked at write (frame extent guarantees it; never assumed).
- `collision.o3col` v2: magic O3ECOL\0\2 | u32 len | canonical JSON header (schema o3e.collision v2, frame record,
  surface table) | int32 vertices (welded, first-occurrence order) | u32 triangles | u32 surface_start (s+1).
- Readers: v2 + legacy v1 (features.json o3e.feature collection v1, o3col v1). Unknown magic/schema/version, truncation,
  trailing bytes, out-of-range indices, frame mismatch -> ProductFormatError (validators: IntegrityError).
- Encoder identity: pyarrow version added to build.tool_versions (it determines features.arrow bytes); builder versions
  features-arrow@2, collision-o3col@2, collision-o3col-real@2.

## Migration note
Old releases (features.json + o3col v1) remain readable by validators and tools; a release with BOTH feature files is
refused (ambiguous). New compiles emit only v2. No in-place conversion of old releases (they are digest-bound); to
migrate, recompile (the per-feature records are identical, so features.arrow rows equal the old records byte for byte;
verified on both regions).

## Failure cases covered
partial/truncated file, trailing bytes, flipped magic/version, metadata version bump, wrong frame, offset overflow,
index out of range, duplicate/unsorted IDs, both formats present, damaged delivery file, non-deterministic encoder
(in-process + fresh-process byte equality tests). Residual: Arrow IPC byte layout is fixed per pyarrow version, so a
pyarrow upgrade changes features.arrow digests (tool version is in the action key and manifest; content stays equal).

## Not done (measured follow-ups, out of BIN-1 scope)
- Dedupe (largest remaining win): release dir is a byte copy of CAS products (hardlink, build.py); features.arrow
  duplicates the per-feature CAS records; the scene blob (56 MB Rotterdam, int64 + JSON) is a third copy of geometry.
- Visual meshopt delivery via gltfpack (official, MIT) once per-feature error is verified by a decoder-side check.
