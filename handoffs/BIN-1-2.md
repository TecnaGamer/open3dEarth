# BIN-1 hand-off 2 (final) | implementer Claude Opus 5.5 | 2026-12-03 | nothing committed, nothing staged

## Result
features.json (canonical JSON) -> features.arrow (Arrow IPC, o3e.features v2, uncompressed, int32 offsets from frame
origin); collision.o3col v1 -> v2 (int32 ECEF-quanta offsets, welded, per-surface triangle ranges); visual.glb and the
JSON sidecars unchanged; zstd delivery package bound to manifest digests (compiler/delivery.py, `package` CLI).
Release dir -36.6% Rotterdam (137.96 -> 87.47 MB) / -34.7% Bergen (80.96 -> 52.84 MB); whole build -25.9% / -24.6%;
zstd-19 delivery 33.0 MB / 20.3 MB. Detail: docs/STORAGE_BASELINE.md; design: compiler/real/DESIGN_BIN1.md.

## Evidence (LOCAL-MEASURED)
- Fresh compiles out/bin1/{rotterdam,bergen}/build: releases 0302ead7..., d603cdc1...; 193.9 s / 2.13 GB and 51.8 s /
  1.38 GB (VAL-2: 189.5 s / 2.49 GB, 54.2 s / 1.38 GB; machine shared, noise). visual/provenance/ownership/ledger
  byte-identical to VAL-2; features.arrow sha256 == separate-process encoding of the VAL-2 features.json records.
- Validators (same code, --no-cache) on new and old releases: identical statuses for every check/subcheck; only
  measured diff geometry.index_range.vertices (welding). Old releases reproduce VAL-2 reports exactly.
  Reports out/bin1/reports/{rotterdam,bergen}_{new,old}.json.
- Tests: compiler/tests/test_product_formats.py (13, new: round trip bit-exact incl. +-(2^31-1) offsets and str/int/
  bool/None/unicode attributes, in-process and fresh-process byte determinism, int32 overflow refused, wrong frame /
  record version refused, truncation/garbage/metadata version bumps refused, legacy JSON version refused, real Bergen
  legacy baseline bit-exact migration, o3col v2 exact decode + welding + corrupt/truncated/trailing/index/range/version/
  frame-mismatch refused, delivery round trip + damaged delivery file refused). test_validate: + legacy v1 release reads
  to the identical scene/verdicts, + corrupt/unknown-version products -> IntegrityError. Fixture suites 139 + 93 passed
  (5 xfailed pre-existing). Real-data suites: 49 passed.

## Files touched outside my assigned paths (all serialization/readers; no geometry construction touched)
compiler/build.py (RELEASE_FILES features.json -> features.arrow; tool_versions + pyarrow), compiler/pipeline.py and
compiler/real/pipeline_real.py (features.arrow action, frame digest in its key), compiler/canon.py (CURRENT_SCHEMAS +
o3e.features 2, o3e.collision 2), compiler/cli.py (`package` subcommand), compiler/products.py, real/products_real.py,
compiler/validate/artifacts.py, tests (test_compile, test_validate, test_m0_fix, test_m0_s1, test_planetary, test_real,
test_bergen), tools/visual/o3v.py, tools/eval/pc1_compare_release.py. New: compiler/product_formats.py,
compiler/delivery.py, compiler/tests/test_product_formats.py, tools/eval/bin1_storage_measure.py, bin1_draco_measure.py.
NOT touched: ownership_exact.py, scene*.py, meshing.py, continuity.py.

## Installs (measurement only; compiler venv and requirements.lock unchanged)
- /home/tecnagamer/open3dearth-data/envs/node: npm gltfpack 1.3.0 + meshoptimizer 1.3.0 (MIT, Arseny Kapoulkine,
  github.com/zeux/meshoptimizer), `npm install --ignore-scripts`; package-lock sha256 587bfa55...336e.
- /home/tecnagamer/open3dearth-data/envs/bin1-eval: DracoPy 2.2.0 (Apache-2.0, seung-lab binding of Google Draco) +
  numpy, wheels only. PyPI "meshoptimizer" 0.2.30a0 sdist judged unofficial -> not installed (probe deleted).
- Please add both to the licence register (BACKLOG LIC).

## Caveats / open
- Arrow IPC bytes are fixed per pyarrow version; pyarrow is now in tool_versions (action keys + manifest change on
  upgrade; content round-trips exactly). Cross-version byte stability of Arrow IPC is NOT verified.
- Readers of OTHER agents' code reading features.json directly will break on new releases: grep found none left in
  compiler/ and tools/ except docs/comments (tools/acquire hits are raw-source files, unrelated).
- gltfpack -noq "lossless" is a HYPOTHESIS (no decoder-side value check); quantized visual variants exceed the 1 mm bound.
- Not done (measured): dedupe (release dir copy of CAS 87 MB Rotterdam -> hardlinks in build.py; scene blob and
  per-feature JSON records still hold 2 more copies of the geometry); flat water/terrain simplification is a bigger
  lever than any codec (construction change). Wall-time numbers are single runs on a shared machine.

## Real tests
test_bergen + test_real + test_m2a (real compiles, new formats): 49 passed in 771 s (log out/bin1/realtests.log).
After the last product_formats edit (null checks) test_product_formats/test_compile/test_validate re-run: 47 passed.
