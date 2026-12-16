# R2-2 geometry invariant note

LOCAL-MEASURED — HEAD 8025a6d includes the refreshed reader lock. The spec and vectors live
under research/places/instr5. The indexed o/ directory is relative to
~/open3dearth-data/instr5/site/tiles/fellspoint/5b04c17b6c86582b. Reviewed R2-1 notes,
review residuals, DESIGN §§2,5,6, AE, the Python encoders and JS decoders before edits.

DEDUCED — Writers geom2.py and geom_l0.py/grid.py own the wire format. Rust geo2 replaces
decodeGeo2, names replaces decodeNames (also for future FMAT), hgrd replaces hgrdDecode,
pack replaces gpuMesh for future tile.rs and blob consumers. Keep JS unchanged as oracle.
The writer owns tuple welding. Preserve MRU order, separate position and attribute identities,
ordered FIFO edge discovery including duplicates, seam prediction, JS intermediate operation
order, signed zeros in bounds, uniform scale, zero padding, index width through 65535.
Use ordered incident lists with bounded scan work instead of unordered edge iteration.
Group grid cells once in raster order per material, retaining four distinct vertices per cell.
Use a restricted JSON string-array reader instead of a new dependency.

DEDUCED — Fixed stream tables borrow bounded slices. Require exact counts and exhaustion,
canonical varints, safe reconstructed values and checked products before allocation.
Cap aggregate decoded work even for well-framed inputs. Reject malformed masks, stale versions,
invalid references, absent data, bad names and out-of-range normals. No wrapping kernels.
Each call owns its scratch and result. No shared IDs, retained views or partial publication
across failure, restart or memory growth. R2-3 owns chunk combinations and handles.
Feature-only diagnostics isolate direct body tests and full verified object tests from ABI v1.

DEDUCED gates — First fail identity on a deliberately wrong output. Compare four golden
vectors, all raw and GPU arrays plus metadata on 33 worker results against both targets.
Require typed 3xx and no output for field corruptions and cuts, recovery after failure,
and assertion failures on compiled single-fault variants. Time four L1 objects in Node
with at least 20 alternating pairs each, including container checks, excluding shared Brotli,
dumping and hashing test output. Target median ratio <= 0.65 or characterize the gap.

## Design corrections and limits

LOCAL-MEASURED — facade_file.py writes FMAT through encode_records and o3i_facade.mjs
calls decodeRecords on it. The initial FMAT assumption above was wrong. names.rs serves GMAT
and HGRD, and the future facade record decoder owns FMAT. The intermediate-rounding fixture
makes the worker add (2^52 − 1) and (2^52 + 2) before subtracting 2^52. Its fourth vertex
has x = 2^52. Exact integer intermediates would yield one more unit. DESIGN §2.7 updated.

DEDUCED — Reversible stream budgets, independent of the container cap, are 65,536 names or
mesh descriptors, 2^20 GEO2 vertices and triangles each, 2^18 HGRD corners, at most 256
incidence probes per triangle corner averaged within a mesh. Field lengths and counts must
fit u32 on both targets. Checked products, actual stream extents and aggregate counts precede
mesh allocation. Memory scales with actual encoded values up to these caps. A pathological
valid high-valence mesh can hit code 312. This is a deliberate limit on quadratic work.
HGRD is stricter than JS on metadata counts, nonpositive dimensions/step, internal zero runs,
name type/length and unsafe reconstructed coordinates. The JSON subset rejects unpaired
surrogates. These rules may refuse non-writer inputs. Integrity of in-range data mutations
remains the container's job. The decoder cannot identify a different valid residual as corrupt.

DEDUCED — harness feature only. Native frames have a LE u32 byte count and four-byte selector
followed by body, or TILE + 32-byte root + object. Success returns LE i32 length and framed
fields in r2_geo_dump.mjs order, failure returns negative code. WASM uses the same record
with a caller buffer, or null output to benchmark. The harness accepts only trusted framing,
caps the diagnostic dump at 64 MiB and omits production chunk-set policy. R2-3 must enforce
that policy before publishing a tile. No facade arrays, worker changes, release ABI change,
new dependency or arithmetic exemptions.

## Verification and adversarial review

LOCAL-MEASURED — Before implementation the comparison rejected empty welded_quad output
(SHA e3b0c442… vs 2c199cb8…). In the first harness trial synchronous pipes stalled.
Stopped that session and used simultaneous stdin and stdout. A final cell byte of 255
is a truncated continuation (300). A complete out-of-range material id gets 311.
The second JS container read also needs the worker's full known set to verify critical chunks.

LOCAL-MEASURED — Offline locked reader builds, Linux x86_64 and wasm32-unknown-unknown
with the Node runner, release overflow checks, nice 19, one Cargo job. Both Clippy runs
passed with --features harness --all-targets --release -- -D warnings. Full reader pytest
3 passed in 16.22 s, including prior 1,548 container refusals, K1–3 and smoke. Reproduce
with TMPDIR under /tmp/claude-1000 and the following from repo root.

```sh
nice -n 19 ~/open3dearth-data/envs/py/bin/python -B -m pytest -p no:cacheprovider -qs compiler/tests/test_reader_core_r2.py
export CARGO_TARGET_DIR=/tmp/claude-1000/r22-target
(cd native && nice -n 19 cargo build --offline --locked -j1 --release -p o3e-reader --features harness --bin r2_geo)
(cd native && nice -n 19 cargo build --offline --locked -j1 --release -p o3e-reader --features harness --lib --target wasm32-unknown-unknown)
nice -n 19 node compiler/instr/js/r2_geo_dump.mjs "$CARGO_TARGET_DIR/wasm32-unknown-unknown/release/o3e_reader.wasm" "$CARGO_TARGET_DIR/release/r2_geo" ~/open3dearth-data/instr5/site/tiles/fellspoint/5b04c17b6c86582b bench
```

LOCAL-MEASURED — Four exact Python GEO2 vectors and a Python geom_l0.encode masked fixture.
Both targets matched byte for byte on 33/33 original indexed objects including all four HGRDs.
The actual decodeTileObject with pinned tables supplied GPU arrays. The same JS codecs supplied
raw integer-unit arrays. Per target, 461 meshes, 461 each of P/T/pos/index, 399 each of
N/UV/nrm/uv, 3,440 arrays total. Also compared UTF-8 material order, lo, step and error.
R2_DUMP pointing at an empty scratch directory wrote 4,362 fields totaling 67,801,810 bytes.
Re-read and verified each length and SHA-256 with Python. Manifest compact JSON digest
4bbdf9c630471fffb6824c2d3ff1c5607895e47ac42d3ee79ab8cee8e226b7fb pinned in harness.

LOCAL-MEASURED — Per target 1,279/1,279 typed refusals across codes 300–312, zero panics,
traps or partial WASM writes. GEO2 668 plus two raw-only probes, HGRD 601, GMAT 8.
Includes every prefix of two small fixtures, 1,000 seeded cuts with replacement, count
and extent attacks, invalid varints, per-stream extra values, MRU and reference faults,
reconstruction overflow, invalid grid runs and material ids. The positive and negative
incidence controls use 256 and 257 duplicate triangles. Also tested 65,535 and 65,536
vertices, escaped Unicode and post-error reuse. 10,000 further welded-quad decodes kept
WASM linear memory size stable after warmup. This does not measure live heap or peak RSS.

LOCAL-MEASURED — Rebuilt each single substitution in a disposable source mirror, then
tested each mutant against the clean opposite target on synthetic fixtures. The original
normal mutant survived both runs because pack also rejects 128. Direct RAW2 parser probes
closed that hole. All 26 final builds succeeded and all 26 failed comparison assertions.

| Single change | First failing fixture on rerun |
|---|---|
| MRU rotate by zero | welded_quad |
| Add opposite point instead of subtract | welded_quad |
| Disable UV seam copy | cube_corner_flat |
| Permit normal magnitude 128 | RAW2 +128 |
| Permit 2^53 | position residual overflow |
| Omit position count | refs 0,0,1 |
| Ignore expected stream count | native huge mesh count, WASM flags/count mismatch |
| Permit 200 UTF-16 units | 100 emoji |
| Omit mask coverage | final run 6 |
| Add diagonal height | masked |
| Change second triangle diagonal | masked |
| Truncate GPU coordinates | uv_seam_smooth |
| Switch to u32 at 65,535 | width 65535 |

## L1 timing

LOCAL-MEASURED — Node v22.23.5 on this shared host. Six warmup pairs then 20 alternating
pairs per tile. Each pair below is [JS, WASM] in ms rounded to 0.001. Both verify the
container against the index and decode and pack geometry. WASM includes input allocation,
copy and free, consumes packed results with black_box and drops them. JS returns meshes.
Excludes Brotli, diagnostic serialization, transfers and GPU upload. This measures the
R2-2 decode boundary only. First pooled ratio 0.516, final 21.347 / 41.646 = 0.513,
median paired ratio 0.511. All four tile ratios below 0.65. Raw final measurements follow.

```text
1_-1_-1 [[41.795,21.652],[42.602,21.355],[41.905,21.311],[42.495,21.579],[41.975,21.255],[41.846,21.077],[41.431,21.812],[42.215,21.541],[41.556,21.232],[41.492,21.288],[41.566,21.287],[41.959,21.461],[41.926,21.525],[42.618,21.211],[41.729,21.36],[41.714,21.191],[41.619,21.308],[41.548,21.146],[41.47,21.248],[41.531,21.126]]
median 41.76182649999964 21.29776400000037 0.5099816216132346
1_-1_0 [[40.809,21.274],[40.874,21.01],[40.99,21.191],[41.465,20.984],[40.854,21.308],[40.913,21.389],[40.782,21.186],[40.841,21.028],[41.32,21.272],[40.873,21.075],[40.794,21.571],[41.041,21.209],[40.835,21.306],[41.332,21.016],[40.834,21.312],[41.987,21.24],[41.395,21.514],[41.256,21.175],[41.554,21.629],[41.672,21.368]]
median 40.951514000000316 21.256054999999833 0.519054191744893
1_0_-1 [[41.516,21.278],[41.314,21.155],[41.377,21.424],[41.411,21.168],[41.603,21.554],[41.892,21.833],[41.862,21.333],[41.295,21.115],[42.725,21.499],[42.571,21.333],[42.075,21.339],[41.408,21.178],[43.149,21.274],[41.272,21.156],[41.617,21.607],[41.538,21.445],[41.348,21.358],[41.146,21.176],[41.336,21.292],[41.544,21.18]]
median 41.52698200000032 21.312454500000058 0.5132194412779598
1_0_0 [[48.752,24.405],[48.009,24.114],[48.003,24.338],[48.321,24.156],[48.201,24.563],[47.924,24.164],[48.547,24.353],[48.094,24.095],[48.081,24.277],[48.241,24.227],[48.169,24.428],[48.529,24.299],[48.18,24.323],[49.368,24.2],[48.412,24.666],[48.524,24.28],[48.311,24.316],[48.918,24.195],[47.926,24.308],[48.59,24.228]]
median 48.27558950000093 24.289474999999584 0.5031419657754591
pooled 41.64576699999998 21.347149000000172 0.5125886863843854 median pair ratio 0.5110483021490528
```

## R2-2b writer invariant and repair plan

DEDUCED — Reject unrepresentable payloads with InstrError before returning bytes. Check chunk
totals after tuple welding and charge each non-loop directed edge its source position's full
corner multiplicity before BFS. Counting distinct neighbours or input tuples would disagree
with geo2.rs. Bound each P component by 2^51 so the parallelogram stays exact. Retain the
existing varint bounds. Check HGRD emitted cells and reconstructed heights including nodata,
with grid.py owning mask runs and geom_l0.py owning stream counts and names. No shared
counters or cached results across calls, retries, failures or concurrent builds. geoms.py
owns separate GMAT serialization outside this assignment. encode_tile receives no names.
Keep permissive historical decoder probes separate from the new writer contract.
Acceptance requires fail-first refusals, inclusive boundaries, unchanged golden bytes and
build identifiers, plus native, WASM and JS checks for all three surviving review mutations.

LOCAL-MEASURED (reviewer, [R2-2 review §1](../../../reviews/R2-2-review.md)) — A 3.19 MB
GEO2 body with 4,096 triangles each repeated 256 times reaches 2^20 triangles and the
incidence limit. WASM took 1.15–1.21 s and grew linear memory to 57 MB. JS took 2.3 s.
This accepted case can occupy a worker for about 1.2 s and leave memory reserved.
257 repeats exceeded the triangle limit and returned 312 in 0.3 ms. These measurements
describe the tested fixture, not a guaranteed latency bound. For comparison, 300 decodes
of Fells L1 1_0_0 held at 128 pages (8 MiB) after the first call. In Node the geometry
stage took about 0.45× JS time, WASM container checks added about 1.7 ms relative to JS,
and GPU byte copy-out took about 0.1 ms. Browser timing remains for R2-3.

### R2-2b verification

LOCAL-MEASURED — The writer regression suite first exposed 16 failures, including raw
UnicodeEncodeError. Additional fail-first cases detected rounding at the height and
coordinate bounds and an unsafe UV beyond the dominant-axis precision threshold.
For k = 2^30, vectors (1,k,k+1) and (1,k−1,k) have cross product (1,1,−1) in integers
and (0,1,−1) in binary64. JS refused the old writer's payload with UV out of range.
The writer now compares the predictions for large spans, retaining the existing
residual bytes on agreement. All 11 boundary tests and 12 subtests passed. A separate
512 × 512 corner grid with 65,536 names passed at both inclusive limits.

LOCAL-MEASURED — Re-encoded 33 GEO2 and 4 HGRD bodies in all 33 objects of Fells
5b04c17b6c86582b. Every body matched its original bytes. Shared fixtures in
native/o3e-reader/tests/fixtures passed in JS, native and WASM. In three separate
native scratch builds the MRU mutant returned [1,1,1] instead of [1,0,0], the UV
mutant returned 1677.7215576171875 instead of 1677.7216796875, and the BOM mutant
returned 311. Each build failed only its intended test.
