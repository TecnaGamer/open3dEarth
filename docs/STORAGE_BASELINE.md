# Storage baseline per product (BIN-1, 2026-12-03)

All numbers LOCAL-MEASURED unless labelled. Region slices are 1.000 km x 1.000 km in their projected CRS (RD / UTM32),
so bytes/km2 = bytes (DEDUCED; projection scale factor ignored). Design and decisions: compiler/real/DESIGN_BIN1.md.

- Before = VAL-2 builds `out/val2/{rotterdam,bergen}/build` (releases 318bcf36..., c2cadbe8...; features.json + o3col v1).
- After = BIN-1 builds `out/bin1/{rotterdam,bergen}/build` (releases 0302ead7..., d603cdc1...; features.arrow + o3col v2),
  compiled clean from the same inputs with the same scene code. visual.glb, provenance.json, ownership.json and ledger.json
  are byte-identical before/after (sha256 compared), and features.arrow decodes to the exact per-feature records of
  features.json (bit-exact round trip on all 2945 + 1443 features), so the authority content did not change.
- Reproduce: `PY=/home/tecnagamer/open3dearth-data/envs/py/bin/python; nice -n 19 $PY -I -B tools/eval/bin1_storage_measure.py
  <repo> <release dir> <out.json> --gltfpack /home/tecnagamer/open3dearth-data/envs/node/node_modules/gltfpack`
  (outputs `out/bin1/measure_{rotterdam,bergen}.json`); Draco: `envs/bin1-eval/bin/python -I -B tools/eval/bin1_draco_measure.py
  <visual.glb> <out.json>`; delivery: `python -m compiler package --release <rel> --out <dir>` (+ `--unpack`).

## 1. Release products, before -> after (bytes = bytes/km2)
| product | role | Rotterdam before | Rotterdam after | Bergen before | Bergen after | delivery zstd-19 R / B |
|---|---|---|---|---|---|---|
| features (authoritative geometry + metadata) | authority | 56,717,310 (.json) | 27,976,170 (.arrow) | 32,920,289 | 16,906,602 | 10,913,390 / 6,516,276 |
| - of which geometry columns (int32 xyz + u32 tri) | authority | - | 26,322,210 | - | 15,911,786 | 10,638,225 / 6,355,435 |
| - of which metadata columns (ids, keys, attributes, assertions) | authority | - | 1,654,274 | - | 995,130 | 266,521 / 155,919 |
| collision.o3col | runtime physics | 43,439,792 (v1) | 21,693,644 (v2) | 26,036,608 | 13,921,624 | 10,222,638 / 6,784,710 |
| visual.glb | runtime render | 28,563,056 | 28,563,056 (unchanged) | 17,000,504 | 17,000,504 | 10,756,149 / 6,410,826 |
| provenance.json | metadata/provenance | 7,493,518 | 7,493,518 | 4,053,855 | 4,053,855 | 414,394 / 221,197 |
| manifest.json | binding | 553,614 | 553,646 | 281,109 | 281,141 | plain (bindings readable) |
| ledger.json | identity | 849,734 | 849,734 | 378,193 | 378,193 | 132,678 / 60,047 |
| ownership.json | gate report | 340,262 | 340,262 | 293,808 | 293,808 | 12,115 / 10,749 |
| **release dir** | | **137,957,286** | **87,470,030 (-36.6%)** | **80,964,366** | **52,835,727 (-34.7%)** | **33,005,010 / 20,284,946** |
Delivery package = `compiler/delivery.py` (zstd 1.5.7 level 19; each file re-hashes to the manifest on unpack; package
bytes deterministic in the unit test; not repeated on the real releases). Unpack of both packages reproduced every release file byte for byte.

## 2. Content store and whole build
| item | Rotterdam before | Rotterdam after | Bergen before | Bergen after |
|---|---|---|---|---|
| CAS: scene blob (int64 quanta + JSON header) | 56,097,710 | 56,097,710 | 33,867,175 | 33,867,175 |
| CAS: per-feature records (canonical JSON, incremental cache) | 56,714,291 | 56,714,291 | 32,918,772 | 32,918,772 |
| CAS: features product | 56,717,310 | 27,976,170 | 32,920,289 | 16,906,602 |
| CAS: collision / visual / provenance / ownership | 79,836,628 | 58,090,480 | 47,384,775 | 35,269,791 |
| CAS total (incl. ledger/manifest copies) | 250,769,736 | 200,282,480 (-20.1%) | 147,750,762 | 119,622,123 (-19.0%) |
| release dir (byte copy of CAS products) | 137,957,286 | 87,470,030 | 80,964,366 | 52,835,727 |
| whole build dir | 389,373,227 | 288,398,715 (-25.9%) | 229,033,408 | 172,776,131 (-24.6%) |
Remaining duplication (DEDUCED from the table, not changed by BIN-1): geometry is stored 4-5 times per build (scene blob,
per-feature records, features product, release copy; collision/visual are derived images). Hardlinking release files to
CAS blobs would remove the release copy (87 MB Rotterdam) with no format change; it is in build.py (outside BIN-1).

## 3. Per-class authoritative geometry bytes (12 B/vertex int32 + 12 B/triangle u32; equals the visual BIN chunk)
| class (Rotterdam) | features | vertices | triangles | bytes | share |
|---|---|---|---|---|---|
| road | 1167 | 449,978 | 513,476 | 11,561,448 | 44.0% |
| water | 16 | 150,702 | 291,067 | 5,301,228 | 20.2% |
| building | 345 | 190,789 | 118,529 | 3,711,816 | 14.1% |
| terrain | 912 | 103,952 | 122,518 | 2,717,640 | 10.3% |
| bridge_structure | 1 | 40,028 | 31,940 | 863,616 | 3.3% |
| road_verge / structure / bank_wall / bridge_pier / centerline / other | 504 | 99,476 | 79,000 | 2,141,712 | 8.1% |

| class (Bergen) | features | vertices | triangles | bytes | share |
|---|---|---|---|---|---|
| terrain | 96 | 241,181 | 391,569 | 7,593,000 | 47.8% |
| road | 694 | 126,396 | 172,011 | 3,580,884 | 22.5% |
| building | 585 | 149,983 | 90,289 | 2,883,264 | 18.1% |
| water | 2 | 22,448 | 43,475 | 791,076 | 5.0% |
| bridge_structure | 11 | 20,451 | 23,260 | 524,532 | 3.3% |
| tunnel_* / bank_wall / bridge_* | 55 | 22,846 | 21,012 | 526,296 | 3.3% |
Flat water (Rotterdam 20%) and terrain (Bergen 48%) dominate: simplification/LOD of flat regions (VIS-1 problem 5) is a
larger lever than any codec, but it is a geometry-construction change (ADR-reassessment s3 rule 4), not a format change.

## 4. Candidate representations (same content; bytes Rotterdam / Bergen)
| product | candidate | raw | zstd-3 | zstd-19 | exact? | note |
|---|---|---|---|---|---|---|
| features | canonical JSON (before) | 56.72 M / 32.92 M | 17.20 M / 10.19 M | 10.17 M / 6.32 M | yes | parse 1.30 s / 0.27 s |
| features | **Arrow IPC, uncompressed (chosen)** | 27.98 M / 16.91 M | 13.31 M / 7.61 M | 10.91 M / 6.52 M | yes | read 0.11-0.14 s / 0.04 s |
| features | Arrow IPC buffer-zstd / lz4 | 14.97 M / 8.41 M ; 19.13 M / 10.84 M | - | - | yes | compression inside the authority (rejected) |
| features | Parquet none / zstd (pyarrow 26 defaults) | 22.34 M / 12.82 M ; 15.84 M / 9.53 M | - | - | yes | encodings+stats coupled to writer options |
| features | GeoParquet | not built | | | no (float64 WKB, no mesh type) | rejected for authority (DEDUCED) |
| collision | o3col v1 f64 unshared (before) | 43.44 M / 26.04 M | 22.90 M / 13.74 M | 18.33 M / 11.41 M | yes | 1,025,704 / 583,305 vertices |
| collision | **o3col v2 int32 welded + ranges (chosen)** | 21.69 M / 13.92 M | 11.96 M / 7.65 M | 10.22 M / 6.78 M | yes (== features, bitwise) | 623,780 / 403,692 vertices |
| visual | plain glTF float32 (kept) | 28.56 M / 17.00 M | 13.17 M / 7.54 M | 10.76 M / 6.41 M | <= 1 mm | JSON chunk 2.27 M / 1.10 M |
| visual | gltfpack meshopt, no quantization (-noq -c) | 9.01 M / 5.40 M | 5.94 M / 3.89 M | 5.43 M / 3.69 M | float32 kept (HYPOTHESIS: values preserved; not decoder-verified) | 2.2 s / 0.35 s |
| visual | gltfpack meshopt + KHR_mesh_quantization 16 bit (-vp 16 -c) | 5.35 M / 3.45 M | 2.06 M / 1.72 M | 1.84 M / 1.60 M | no: bound 7.7 / 6.8 mm | per-mesh scale |
| visual | gltfpack meshopt 14 bit (default -c) | 4.90 M / 3.15 M | 1.64 M / 1.41 M | 1.46 M / 1.29 M | no: bound 31 / 27 mm | |
| visual | Draco 14 / 16 / 20 bit (mesh payload only, + JSON chunk) | 2.89 / 3.45 / 4.54 M + 2.27 M ; 1.66 / 1.98 / 2.63 M + 1.10 M | | | 20 bit only: bound 0.48 / 0.42 mm | DracoPy 2.2.0, measurement venv |
Quantization error bounds = largest per-feature mesh extent (1004 m / 885 m) / (2^bits - 1) / 2 (DEDUCED). Meeting the declared
1 mm visual bound with 16-bit meshopt needs meshes <= ~65 m, i.e. tiling/LOD of large features (future work).
Determinism: features.arrow, o3col v2, Parquet (in-process) and zstd outputs were byte-identical on repeat; features.arrow of the
fresh compile has the same sha256 as the separate measurement-process encoding of the VAL-2 records (d9393fb0... / a3929243...).

## 5. Compile cost (clean compile, same machine, shared with other agents' jobs: load average 4-28 during runs)
| | Rotterdam before (VAL-2) | Rotterdam after | Bergen before | Bergen after |
|---|---|---|---|---|
| wall time | 189.5 s | 193.9 s | 54.2 s | 51.8 s |
| peak RSS (self) | 2.49 GB | 2.13 GB (2,132,824 KiB) | 1.38 GB (1,380,280 KiB) | 1.38 GB (1,381,704 KiB) |
Writer-only cost (isolated, min of 3): features JSON 2.25 s -> Arrow 0.78 s (Rotterdam), 1.36 -> 0.46 s (Bergen); collision v1
layout 0.14 s -> v2 0.55 s (Rotterdam, np.unique weld), 0.08 -> 0.31 s (Bergen). Net product encode change <= -1 s; the wall-time
deltas above are within machine-load noise (ESTIMATE; one run each).

## 6. Validator verdicts (same validator code for old and new releases, `--no-cache`)
Both regions: overall status, integrity and every check/subcheck status identical old vs new; the only measured difference is
`geometry.index_range.vertices` (Rotterdam 1,025,704 -> 623,780; Bergen 583,305 -> 403,692) because o3col v2 welds identical
quanta (validators already weld by exact coordinates, so all topology results are unchanged). The old releases with the current
validator reproduce the VAL-2 reports exactly (0 differences). Reports: `out/bin1/reports/{rotterdam,bergen}_{new,old}.json`.
