# BIN-1 hand-off 1 (checkpoint, ~25 tool calls) | implementer Claude Opus 5.5 | 2026-12-03 | nothing committed/staged

## Done (reading only)
Read: docs/BASELINE.md, compiler/products.py, real/products_real.py, canon.py, build.py, ADR-reassessment s3 (exact
gate on shipped quanta), SYNTHESIS s1.5 (dedupe before codec), validate/artifacts.py (+ mesh.weld: validators already
weld vertices by exact coordinates, so cross-feature vertex sharing in collision does not change topology checks).

## Facts (LOCAL-MEASURED)
- Latest releases: out/val2/{rotterdam,bergen}/build (318bcf36..., c2cadbe8...). Rotterdam: features.json 56.7 MB,
  collision 43.4 MB, visual 28.6 MB, provenance 7.5 MB. CAS 250.8 MB = scene blob 56.1 + per-feature records 56.7 +
  features doc 56.7 (duplicate of the per-feature records) + collision 43.4 + visual 28.6 + provenance 7.5 + small.
  Release dir (132 MB) is a byte copy of CAS products (dedupe candidate: hardlink; build.py, not in my scope).
- venv: Python 3.14.10 (stdlib compression.zstd, zstd 1.5.7), pyarrow 26.0.1. PyPI "meshoptimizer" is 0.2.30a0 sdist
  (not the official zeux package -> not used). npm meshoptimizer 1.3.0 + gltfpack 1.3.0 (MIT, official zeux) exist;
  node v22 present. DracoPy 2.2.0 on PyPI (Apache-2.0, third-party binding).
- Readers of products: validate/artifacts.py, tests (test_compile, test_validate, test_m0_fix, test_m0_s1, test_real,
  test_bergen, test_planetary), real/viewer.py, tools/visual/{o3v.py,render_baseline.py}, tools/eval/pc1_compare_release.py.

## Plan
features.arrow (Arrow IPC file, uncompressed, int32 offsets from frame origin) replaces features.json; collision.o3col
v2 (int32 ECEF-quanta offsets, cross-feature welded vertices, per-surface triangle ranges); visual.glb unchanged as
release product, meshopt delivery variant measured; provenance stays canonical JSON; delivery = zstd of authority
bound by digest. One reader module handling v1 + v2. Measure first (tools/eval/bin1_storage_measure.py).

## Continuation
Install npm gltfpack/meshoptimizer into /home/tecnagamer/open3dearth-data/envs/node (--ignore-scripts), write the
measurement script, run on both val2 releases, write compiler/real/DESIGN_BIN1.md, then implement.

## Checkpoint 2 (~55 tool calls)
- Implemented: compiler/product_formats.py (features.arrow o3e.features v2 writer/reader, legacy features.json reader,
  o3col v2 writer, v1+v2 reader), compiler/delivery.py (zstd package/unpack bound to manifest digests),
  products.py/products_real.py writers switched (features-arrow@2, collision-o3col@2 / -real@2), build.py
  (RELEASE_FILES features.arrow; tool_versions + pyarrow), pipeline.py + real/pipeline_real.py (features.arrow action,
  frame digest in key), canon.CURRENT_SCHEMAS (+o3e.features 2, o3e.collision 2), validate/artifacts.py (reads both).
- Tests: new compiler/tests/test_product_formats.py (13 pass); updated test_compile, test_validate (+legacy v1 release
  equivalence + corrupt/unknown-version integrity tests), test_m0_fix, test_m0_s1, test_planetary, test_real,
  test_bergen (read via product_formats.read_feature_records). Fixture suites: 139 passed, 5 xfailed.
- Tools updated: tools/visual/o3v.py (o3col v2 decode), tools/eval/pc1_compare_release.py.
- Measurement: out/bin1/measure_{bergen,rotterdam}.json, draco_bergen.json (tools/eval/bin1_*.py).
- Installs: /home/tecnagamer/open3dearth-data/envs/node (npm gltfpack 1.3.0 + meshoptimizer 1.3.0, MIT,
  --ignore-scripts, measurement only); /home/tecnagamer/open3dearth-data/envs/bin1-eval (DracoPy 2.2.0 Apache-2.0,
  measurement only). Compiler venv unchanged (no new packages).
- Next: fresh compiles both regions -> out/bin1/{bergen,rotterdam}; validate new + old releases with the same validator;
  STORAGE_BASELINE.md, DESIGN_BIN1.md, final handoff.
