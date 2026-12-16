# R2-3b invariant note

DEDUCED (before implementation, DECISIONS AE/AF, R2-3 design §§1–5, R2-1/2 notes and reviews).
The generator owns the object and pinned tables. The existing container and geometry readers
validate bytes. Tile owns chunk combinations and staging. Only out.rs may plan and emit O3TO,
replacing separate worker geometry arrays on success. Sort by total key (class, format, source),
plan exact extents before writing, use checked integer bounds and zero padding. Shared chunks
retain per-draw frames. A single matrix per chunk would change the quantisation contract.
JS owns facade expansion and quantisation until later slices. The diagnostic native host and
wasm glue feed identical arrays. The future reader owns scheduling, GPU upload and eviction.

DEDUCED — Eight thread-local slots, generation retirement before wrap, no retained input views.
Open → sealed or failed → free. A failed add poisons the build. Repeated valid adds supply
successive meshes, even identical ones. Adds after sealing and repeated finish are errors.
Use live o3e_alloc extents for packed data because counts alone cannot identify truncated arrays.
Trap or oversized memory discards the instance. Never post partial bytes. Serial worker jobs
yield for cancellation and reuse the existing pinned JS oracle on logged fallback. Reject stale
ABI versions. Inputs and outputs are little endian. No cross-restart handle validity.

DEDUCED gates — Exercise malformed chunk sets, hostile streams, missing arrays, budgets, stale
handles, exact chunk transitions, worker cancellation and fallback. Compare all 33 objects by
source, bytes, frame, rebased indices, exact bounds, metadata and cross-target SHA-256.
Measure interleaved Node wall times, check linear memory reuse and kill deliberate variants.
Reader integration and GPU measurement are separate assignments.

DEDUCED — Design correction to R2-3_DESIGN §§1.4–1.5 and T-C3, per resumed assignment. Keep the indivisible draw rule in out.rs. The 524,288-byte target bounds packing, and every oversize chunk must contain exactly one draw and count toward n_oversize. This replaces the zero-oversize gate after 36 single draws exceeded the target (largest 1,696,520 bytes, LOCAL-MEASURED in the preceding run). Splitting would break source mapping and the per-draw contract. Report these units separately because the target cannot bound worst-case upload time. All timing gates stand.

## LOCAL-MEASURED — Fells build 5b04c17b6c86582b, ABI 2, layout 0, limit 524288, half enabled

R2-3b_tiles.csv records per-tile GPU bytes, counts and SHA-256. All 33 native and wasm blobs agreed.
The ordered digest map hashes to cceaef73726e0e26f8e37f362135eefdf0d1b2704a5b2213557df160d2dcb333.
The JS oracle matched 461 geometry and 1,790 facade draws, including material, frame, attribute bytes,
index width and values after subtracting the base. Bounds were recomputed from positions. The parser
checks arena extents, alignment, zero padding, ordering, source coverage and singleton exceptions.

| Level | Tiles | Chunks | Range | Median | GPU bytes | Draws | Oversize |
|---|---:|---:|---:|---:|---:|---:|---:|
| L0 | 4 | 8 | 2–2 | 2 | 237820 | 26 | 0 |
| L1 | 4 | 13 | 3–4 | 3 | 4815622 | 36 | 0 |
| L2 | 25 | 169 | 1–9 | 8 | 75453872 | 2189 | 36 |
| Total | 33 | 190 | | | 80507314 | 2251 | 36 |

LOCAL-MEASURED — 17/25 L2 tiles were within the 7–10 estimate, eight below, none above.
Median L2 had 99 draws and 3,258,660 GPU bytes. R2-3b_exceptions.csv identifies all 36 units by
tile, zero-based chunk and class-local source. All were facades on 21 tiles. Together they accounted
for 38,254,912 bytes and 36 of 169 L2 chunks, leaving 133 regular chunks (median six per tile).
The largest was tile 2_1_1, chunk 5, source 2. This is a decomposition of the observed counts,
not a simulation of repacking split draws.

## LOCAL-MEASURED — Node v22.23.5 timings

R2-3b_pairs.csv contains all 580 pairs of performance.now differences in ms. Run r2_blob_dump.mjs
with the harness wasm, native r2_blob, Fells build directory and bench. After corpus parity, iterate
the 29 L1/L2 objects for 20 rounds, JS first in even rounds starting at zero, core first in odd rounds.
Input is already decompressed and tables loaded. JS times tile(msg) including transfer-list creation.
Core times synchronous decode through the detached-from-wasm blob copy, including JS facade expansion,
quantisation and packed inputs. Excludes worker messaging, asynchronous cancellation turns, reader,
GPU and file I/O. Release, offline, nice 19, one local run. No outlier filtering.

| Sample | Pairs | JS median ms | Core median ms | JS mean ms | Core mean ms | Median paired core minus JS ms |
|---|---:|---:|---:|---:|---:|---:|
| L1 | 80 | 42.007 | 24.948 | 43.506 | 25.326 | -17.498 |
| L2 | 500 | 191.390 | 184.844 | 175.882 | 169.544 | -4.961 |

LOCAL-MEASURED — Tile 2_1_1 medians 268.678 JS and 260.550 core. Tile 2_0_0 medians 190.398
and 184.713. Pooled median ratios L1 0.594 and L2 0.966. Both pooled means and medians meet
the CPU thresholds. DEDUCED — No per-frame or per-upload bound follows from these Node measurements.

## LOCAL-MEASURED — Faults and ownership

- r2_digest.mjs and r2_geo_dump.mjs replayed 1,548 container and 1,279 geometry negatives through
  wasm begin with exact original codes. RAW2 bodies were wrapped as GEO2. All 2,827 refused, no
  trap or 9xx. These runs also retain the older native and wasm differential checks.
- r2_tile_test.mjs exercised 200–206, ABI 1/3 stubs, byte and vertex thresholds, 32-bit indices,
  mixed formats, empty names, invalid numbers, truncated arrays (including direct descriptor calls),
  handle exhaustion, stale generation, finish before begin, repeated finish and repeated add after
  failure or sealing. Two open-state valid adds are two draws by design. An illegal add on a sealed
  handle cannot modify the already completed blob. The 3,080 expected refusals include warm-up and
  repeated cycles. No unexpected panic or trap. Declared u32-max counts caused no wasm growth.
- After 100 warm-up cycles, 10,000 successful builds interspersed with 1,000 failures each at
  begin/add/finish held linear memory at 4,456,448 bytes. Seventeen batches of 65,536 vertices
  reached cumulative budget error 312 with 19,267,584 bytes of memory and successful reuse.
- r2_worker_test.mjs used worker_threads and a local pinned-table response. Verified FIFO replies,
  queued cancellation without begin, running checkpoints including after expansion, ID reuse,
  transfer detachment, small then large with growth inside begin, 2_1_1 digest, injection 901,
  no module, unquantised fallback, bad root failure and a deliberate harness trap followed by
  a fresh instance. The intentional trap is separate from hostile inputs. A single onmessage
  property replaces the imported worker handler. The one-line export exposes tile and the live
  tables binding. Both paths use the original table verifier and facade modules.
- DEDUCED — The ABI still requires readable descriptor, root, options and object memory and writable
  output memory as documented in abi.rs. Packed array extents are checked against live allocations.
  The tests do not establish safety for arbitrary invalid native pointers or all possible inputs.
  Fallback repeats JS validation and logs the reason. The reader must supply WebGL capability
  (webgl2 false at init or on the job) or select the JS path itself. Worker ms_core is residual
  wall time including checkpoint waits. No reader integration, browser or GPU claim.

## LOCAL-MEASURED — Mutation kill table

One substitution per scratch variant, offline wasm release rebuild for Rust, unmodified synthetic
Node tests as controls. Each listed variant built and then failed a test. First pass exposed a
symmetric radius fixture and an incorrectly targeted ABI substitution (changed the UV comparison).
Changed the fixture to put maxima on separate vertices and targeted the ABI call explicitly.
Second pass killed 24/24. Original sources rebuilt afterward.

| Variants | Killed | Detecting check |
|---|---:|---|
| Ignore ABI, copy through stale memory view | 2/2 | T-W1 wrong version, T-W2 growth |
| Skip free on error, ignore generation | 2/2 | T-C7 slot exhaustion, T-C5 stale finish |
| Keep trapped instance, ignore cancellation, bypass serial chain | 3/3 | T-W4 instance count, T-W3 response order and begin count |
| Omit fallback metadata, remove JS call | 2/2 | T-W4 injected reply |
| Remove rebase, zero index start | 2/2 | T-C1 synthetic indices, T-C3 draw ranges |
| Split at equality, permit 65536 combined | 2/2 | T-C4 exact boundaries |
| Drop alignment, omit format sort | 2/2 | T-C3 parser and format order |
| Emit minimum as maximum, radius from minimum | 2/2 | T-C1 independent expected bounds |
| Disable duplicate, facade set, geometry set, name count, legacy, empty or missing facade check individually | 7/7 | T-C5 exact codes 200–206 |

## LOCAL-MEASURED — Verification and outstanding integration gate

- Background test_reader_core_r2.py on the final tree passed 7/7 in 22.51 s. Cargo release
  Clippy with harness, all targets, locked offline -j1 and -D warnings passed native and
  wasm32-unknown-unknown. CARGO_TARGET_DIR=/tmp/claude-1000/r23b/target. No native/**/target left.
- INSTR-5 passed 28/29 in 128.16 s including worker refusal checks. Only RealBuild5.test_format2_deterministic
  failed at test_instr5.py:449. Its local scratch build directory was redirected to /tmp because the
  data root is read-only. The assertion expects the pinned site ID 5b04c17b6c86582b, while the
  fresh build returned ee48fd8e8a4d0761. T-W5 therefore has an outstanding build-identity failure.
- Reproduced both IDs independently with the build.py:1149–1170 formula. Hash pinned compressed
  object file names and digests in numeric (level,x,y) order, then JSON of ordered objects.files
  items, sorted material library, and sorted [views, build_report daylight, attribution, disclaimer].
  Pinned inputs give 5b04c17b6c86582b. Substituting only instr/tile_worker.mjs SHA-256
  e54b30fe203d0a22b5351b6ddf23f3497dd109461177402d49da73a25794ce5d for
  1ef15ce59b3f31f6585ca279a121297451363bb9fc49d2b89d326d0d19b6c380 gives ee48fd8e8a4d0761.
  The pinned worker matches HEAD. All other pinned instrument modules match the working tree.
  DEDUCED — The required one-line export changes the content-addressed identity. Keep the original
  oracle, build hash and assertion intact. A refreshed integration fixture is coordinator work.
