# R2-core-design: main-thread cost breakdown and the `native/o3e-reader` core crate

- Task: R2-core-design   Role: designer (no production code)   Date: 2026-12-15, 9:25 PM EST   Nothing committed.
- Inputs read: research/places/reader2/REVIEW.md 9-10; research/places/r0/BENCH_NOTES.txt, HITCH_NOTES.md;
  research/places/r1/DESIGN.md, results/analysis_r1_*.json; handoffs/R1-gpu-final.md, R1-stream-final.md;
  compiler/web/static/reader.js; compiler/instr/js/{tile_worker, o3i_read, geo2_decode, geom_decode, geom_l0,
  facade_expand, facade_quant, reader_hook, facade_check}.mjs; native/Cargo.toml, THIRD_PARTY_CRATES.md, o3e-bench.
- Labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS. No browser and no GPU were used for this note;
  every browser/GPU number is quoted from the R1 GPU run (single runs, headless Chromium 157, 60 Hz, Fells only).
- New measurements made here (CPU-light, nice 19, load average 1.3, node v22.23.5, rustc 1.98.0), section 1.2 and 3.3;
  scripts were temporary (scratchpad) and are described well enough to rewrite.
- Scope note: REVIEW 9 puts facades in R5 and INSTR-5a (L1 prisms, heightfield, L0 raster) in R2. This note designs
  the crate so both fit; the slices in section 6 start with what needs no new format. INSTR-5a classes become modules
  (`prism.rs`, `heightfield.rs`) once their two invariant notes exist; they are not designed here.

## 1. Where the main-thread streaming work goes

### 1.1 What is measured (LOCAL-MEASURED, R1 GPU run, street path 940 m, all 33 tile objects)
Per-unit costs exist only for runs with `?sms=1.5` (`S.r1.units` is filled by `streamStep` only). Three runs
(street 13.9 / 30 / 82 m/s) agree within 5 %; street 30 is shown.

| Stage (reader.js) | Units | Mean ms | Max ms | Total ms | Share | Over 1.5 ms |
|---|---|---|---|---|---|---|
| `tex`: `texOne` = `renderer.initTexture` of one decoded ImageBitmap (texImage2D + mipmaps) | 206 | 0.71 | 3.8 (3.4-9.3 across runs) | 146 | 44 % | 14 |
| `build`: `buildOne` = one `BufferGeometry` + 3-4 `BufferAttribute` + `Mesh` + material lookup | 2,284 | 0.025 | 4.5 | 57 | 17 % | 1 |
| `warm`: `warmRun` = one 1 px scissor render that uploads <= 1 MB of whole meshes | 96 | 1.38 | 14.6 | 132 | 39 % | 16 |
| Sum | | | | 335 | | |

- Warm volume: 80,507,314 bytes in 2,251 meshes (`S.r0.warmBytes`, `warmMeshes`). 132 ms / 80.5 MB = 1.64 ms per MB,
  0.059 ms per mesh. (The moving average `warmRate` reads 1.04e6 B/ms; it weights recent units.)
- With the defaults (`sms=0`) no unit is recorded. The 3.4-3.6 ms p99 is `insideP99` 3.5 ms: the frame callback's
  fixed budgets, 4 MB of warm upload per frame (`WARM_MB`) plus up to 3 ms of textures (`TEX_MS`). Mesh building runs
  in the promise continuation (`outsideP99` 0 at 30 m/s, 1.5 ms at 82 m/s). DEDUCED: the p99 line measures the size of
  the largest routine unit, not the total. With `sms=1.5` p99 is 2.2 ms because units are not bounded: 16-24 warm
  units and 13-15 texture units per run exceed the budget (warm up to 15 ms, texture up to 9 ms).
- Steady need is small (DEDUCED from the same counters): 80.5 MB over 940 m = 86 KB per metre = 2.6 MB/s at 30 m/s
  = 43 KB per 60 Hz frame; 7.0 MB/s at 82 m/s = 117 KB per frame. A unit of 256 KB per frame covers 82 m/s twice.
  The problem is burst size and unit granularity, not throughput.

### 1.2 Per tile and per unit type (LOCAL-MEASURED in node here, joined with 1.1)
Script: brotli decode + `decodeTileObject` + `quantise` per object of `<data>/instr5/site` build 5b04c17b6c86582b,
best of 3. The totals reproduce the GPU run exactly: 62,657,926 + 12,795,946 + 4,815,622 + 237,820 = 80,507,314 bytes
and 1,790 + 399 + 36 + 26 = 2,251 meshes.

| Level (tiles) | Meshes per tile, median | GPU bytes per tile, median | Worker ms per tile, median (max) | of which |
|---|---|---|---|---|
| L0 (4) | 7 geometry | 58 KB | 2.9 (4.7) | GEO2/HGRD 2.2 |
| L1 (4) | 10 geometry | 1.17 MB | 45 (51) | GEO2 decode + pack 39.5, brotli 3.9, check 1.9 |
| L2 (25) | 83 facade + 15 geometry | 2.72 MB facade + 0.55 MB geometry | 197 (283) | facade expand 78.5 (123), **weld + quantise 94.4 (142)**, GEO2 11.6, brotli 2.2, check 1.5 |

Main-thread cost of one median tile today (DEDUCED: counts above x unit means of 1.1):

| Tile | Build | Warm upload | Sum | Textures |
|---|---|---|---|---|
| L2 (98 meshes, 3.28 MB) | 98 x 0.025 = 2.5 ms | 3.28 x 1.64 = 5.4 ms | **7.9 ms** | one time per material: 206 x 0.71 = 146 ms for all of Fells |
| L1 (10 meshes, 1.17 MB) | 0.25 ms | 1.9 ms | 2.2 ms | |
| L0 (7 meshes, 58 KB) | 0.2 ms | 0.1 ms | 0.3 ms | |

Other facts from the same script: facade vertices 3,096,388 for 1,638,235 triangles (1.89 per triangle: almost no
sharing survives the weld); facade index bytes 11.1 MB of 62.7 MB; 874 of 1,790 facade meshes fall back to Float32 uv
because the half-float error exceeds the budget.

### 1.3 Inside a unit: what is not measured
The split of a warm unit into buffer copy, per-mesh GL object work and three.js render overhead has never been
measured. ESTIMATE (model cost = a x MB + b x meshes + c x renders, fitted by reasoning, not by data):
- a = 0.3-0.6 ms/MB (one copy of the array into the GPU process; a plain 3.3 MB typed-array copy is 0.63 ms median
  here under nice 19, LOCAL-MEASURED) -> 24-48 ms of the 132;
- b = 0.03-0.045 ms per mesh (4-5 `createBuffer` + `bufferData`, one vertex array object, program and uniform
  refresh, one draw) -> 68-100 ms; c = 0.05-0.1 ms per scissor render -> 5-10 ms.
- HYPOTHESIS: per-mesh overhead, not bytes, is the larger part. The 13-15 ms warm units are unexplained (a mesh over
  1 MB, or first use of a depth/shadow program).
- Measurement M1 to settle it (next GPU window, about 20 lines behind `?prof=1`, coordinator decides): wrap
  `gl.bufferData`, `gl.texImage2D`, `gl.generateMipmap`, `gl.createVertexArray`, `gl.drawElements` on the context and
  record count, bytes and ms per unit; report a, b, c by least squares over the units of one street run.

### 1.4 What must stay on the main thread, what can move

| Work | Where today | Must stay on main? | Target |
|---|---|---|---|
| brotli, container check, digests | fetch layer + worker | no | worker (core) |
| GEO2/HGRD decode, facade expansion, weld, quantise | worker (JS) | no | worker (core, WASM) |
| Deciding the GPU layout: which arrays, offsets, index type, draw ranges, material order, bounding boxes | split: worker makes arrays, main builds one geometry per mesh | no | worker (core): one tile blob with a draw table |
| three.js objects (`BufferGeometry`, `Mesh`, groups) | main, 0.025 ms x 98 per L2 tile | yes, but O(chunks) instead of O(meshes) | <= 8 objects per L2 tile |
| `gl.bufferData` / `bufferSubData` (copy to the GPU process) | main, inside the warm render | yes while WebGL runs on main | same bytes or fewer, in bounded slices |
| Vertex array objects, first draw | main | yes | O(chunks) |
| Texture decode | worker thread of the browser (`createImageBitmap`, fix #2) | no (done) | unchanged |
| `texImage2D` + `generateMipmap` | main, 0.71 ms mean, up to 9 ms | yes; mipmap generation is avoidable only with mips delivered (GPU-compressed files, REVIEW 10 owner question 3) | outside the core |
| Shader compile | main at boot (fix #3) | yes | unchanged |
| LOD selection, ring, fade, eviction | main | yes | unchanged (R1) |

Alternative not chosen: the whole renderer in a worker on an `OffscreenCanvas` (main-thread streaming work near 0).
It moves input, controls, the harness and three.js r147 into a worker; too large for R2, and BeamNG gains nothing.
Recorded as a candidate for a later phase.

### 1.5 Minimum achievable main-thread cost per tile (ESTIMATE)
| Step | L2 median tile | Reasoning |
|---|---|---|
| Today | 7.9 ms, units up to 15 ms | 1.2 |
| A. One blob, vertex and index arenas, chunks of <= 512 KB cut at draw boundaries, same bytes | 1.4-2.5 ms in 7 units of 0.2-0.35 ms | a x 3.28 MB = 1.0-2.0; 7 chunks x (b about 0.04) = 0.3; build 0.1-0.2 |
| B. A + facade rectangles as 24-32 byte records (option C), instanced | 0.9-1.5 ms | facade bytes 62.7 MB -> 24-30 MB (section 2.6), so 3.28 MB -> about 1.8 MB |
| Floor with WebGL on main | about a x bytes: 0.5-1.1 ms | the copy cannot leave the thread that owns the context |

- With A the streaming work p99 for geometry is the unit size: <= 0.5 ms at one unit per frame, <= 1 ms at two
  (ESTIMATE; holds only if hypothesis 1.3 holds; M1 and one GPU run decide).
- Textures stay: 13-15 units over 1.5 ms per run is already 0.7-0.8 % of the frames at 30 m/s. DEDUCED: the 2 ms p99
  line cannot be guaranteed by the core alone; it also needs textures with delivered mips or a first-view-only waiver.
- Honest attribution: step A is a change of output layout and of reader.js. A JS worker could emit the same blob.
  Rust earns its place elsewhere: worker latency (197 ms per L2 tile, 48 % of it weld + quantise, sizes the prefetch
  ring and the late tiles at speed), one implementation for browser and BeamNG, and bit-exact output.

## 2. Design note: the core crate

### 2.1 Root invariants
- C1. **One source of truth.** A tile's drawable data is a pure function of (instruction object bytes, expander tables
  bytes, options). No clock, no randomness, no thread count, no host state enters. The same function is compiled for
  wasm32 and for native; nothing else in the shipping readers decodes or expands.
- C2. **Fail closed, whole object.** Nothing is returned for an object that fails any check (magic, lengths, CRC, raw
  sha256 per chunk, root digest against the index, chunk-set rules, rules version, numeric bounds). No partial tile.
- C3. **Bit identity across targets.** For every input the output blob has the same bytes on wasm32-unknown-unknown,
  x86_64 and aarch64. Compared by sha256 of the blob. Tolerance: zero.
- C4. **One writer of the GPU layout.** Offsets, strides, index width, draw order and bounds are decided in the core
  and described by the blob's draw table. Hosts upload; they never re-pack, re-order or weld.
- C5. **Rules once.** A facade rule exists in one module of the core. Classic triangles, rectangle records and the
  reduced levels are views of one emitted element stream, not separate rule code.
- C6. **Borrowed output.** The core owns every byte it returns until the host frees the handle; a host copies or
  uploads, then frees. No host pointer is kept by the core after a call returns.

### 2.2 Owners, readers, writers
| Thing | Owner (only writer) | Readers |
|---|---|---|
| Instruction objects, tables, index digests | generator (compiler/instr, compiler/web/build.py) | core |
| Container checks, chunk-set rules, rules version check | core `container.rs`, `tile.rs` | hosts see only Ok or an error code |
| Decoded geometry, expanded facades, packing, draw table | core | browser glue, BeamNG helper |
| Linear memory / heap of an instance | core allocator | host through `o3e_alloc`, `o3e_free`, borrowed views |
| Transport (fetch, brotli, cache, cancel, priority), GPU objects, materials, textures | host | - |
| Golden digests | test fixtures written by the Python and JS oracles | core tests |

### 2.3 Crate layout and module boundaries
New workspace member `native/o3e-reader` (`crate-type = ["rlib", "cdylib"]`), separate from `o3e-core` (the
generator's integer core). A second member `native/o3e-reader-host` (binary) is the BeamNG helper.

| Module | Content | Port of | Depends on |
|---|---|---|---|
| `error.rs` | `Error { code: u16, chunk: [u8; 4], offset: u32 }`, code table | - | - |
| `bytes.rs` | bounded little-endian reader, canonical varint, zigzag; every read returns `Result` | readU, uvarints, svarints | error |
| `digest.rs` | CRC-32 (table, in-crate), SHA-256 (`sha2`), root digest | o3i_read.mjs crc32, sha256 | - |
| `container.rs` | O3I v0.1 header, table, payload slices; all checks of o3i_read.mjs | o3i_read.mjs, container.py | bytes, digest |
| `geo2.rs` | GEO2 v2 decode to integer units | geo2_decode.mjs | bytes |
| `names.rs` | GMAT and HGRD JSON name arrays (FMAT uses the facade record codec) | geom_decode.decodeNames | bytes |
| `hgrd.rs` | L0 height grid meshes | geom_l0.mjs | bytes |
| `fmath.rs` | the only place float library functions live: `sin`, `cos`, `atan2`, `hypot` (crate `libm`), `js_round`, `js_min`, `js_max`, total-order compare | Math.* as used by the JS | libm |
| `tables.rs` | expander tables: strict JSON subset parser, sha256 pin, kind `o3e-facade-tables@1` | setTables | digest |
| `facade/records.rs`, `shell.rs` | FACD, FMAT and BSHL decode | o3i_facade.mjs | bytes |
| `facade/segments.rs`, `layout.rs`, `elements/*.rs` | the rules; one file per element class | facade_expand.mjs (1,102 lines) | fmath, tables |
| `facade/emit.rs` | the element stream: `quad`, `box`, `soup` calls with material, segment frame, level tag | Out.quad, Out.box | - |
| `rect.rs` | element stream -> rectangle records + residual triangles; records -> triangles | new (option C) | emit |
| `pack.rs` | GPU layouts: geometry (gpuMesh), facade classic (weld, uniform uint16 step, int8 normals, half/float uv) | geom_decode.gpuMesh, facade_quant.mjs | - |
| `out.rs` | `TileOut` blob builder (2.5) | tile_worker.mjs `tile()` | - |
| `tile.rs` | `decode_tile(bytes, root, tables, opts) -> Result<TileOut, Error>`; chunk-set rules (FACD+BSHL+FMAT together, GEO2+GMAT together, v1 GEOM refused, empty object refused) | tile_worker.decodeTileObject | all |
| `abi.rs` | C ABI, the only module with `unsafe`; `catch_unwind` on native | - | tile |

Rules for the boundaries: parse modules never allocate from an unchecked count (every count is bounded by the
remaining payload length first); `facade/*` never sees bytes, only decoded records; `pack.rs` and `rect.rs` never see
rules; no module but `fmath.rs` calls a float library function; `#![deny(unsafe_code)]` at the library root,
`#[allow(unsafe_code)]` only on module `abi`, and `#![forbid(unsafe_code)]` in binaries.

Crates (all in the local cargo cache, resolved offline here, section 3.4): `sha2 =0.10.9` (as o3e-core),
`libm =0.2.16`. Host binary only: `brotli-decompressor =5.0.3` (+ alloc-no-stdlib, alloc-stdlib). Change against
REVIEW 9: drop `half` (2.7.1 pulls zerocopy and its derive, which brings proc-macro2, syn and quote as build-time
code; `toHalf` is 15 lines of integer code), drop `bytemuck` (explicit `to_le_bytes` writes), drop `crc32fast`
(table CRC in-crate; revisit only if the check stage shows in a profile: 1.5 ms per L2 tile today in JS). `rayon`
only in the host binary and only later. No wasm-bindgen: raw exports and hand-written glue, as o3e-bench.

### 2.4 ABI (identical on wasm32 and native)
DEDUCED — ABI v1 is provisional until the R2-3 glue and tile functions land. R2-1 exposes version,
allocation, free, errors, the four o3e_{sin,cos,atan2,hypot} f64 math exports and the following two
diagnostic exports. The harness checks the version now. Recheck refusal in core_glue.mjs at R2-3.
```
o3e_abi_version() -> u32                         // 1
o3e_alloc(len: u32) -> ptr      o3e_free(ptr, len: u32)
o3e_smoke(out: *mut [u8; 32]) -> i32            // diagnostic SHA-256, §2.7 item 6
o3e_container_check(ptr, len: u32, root: *const [u8; 32], out: *mut [u8; 68]) -> i32
o3e_last_error(out: *mut ErrorRec) -> i32        // code, chunk tag, byte offset of the last failed call
// Planned table and tile exports
o3e_tables_load(ptr, len, sha256: *const [u8; 32]) -> i32        // 0 or error code; replaces the loaded tables
o3e_tile_decode(obj_ptr, obj_len, root: *const [u8; 32], opts: *const Opts) -> u32    // handle, 0 = error
o3e_tile_blob(handle) -> ptr     o3e_tile_blob_len(handle) -> u32
o3e_tile_free(handle)
Opts (32 bytes, LE): abi u16, layout u8 (0 classic, 1 rect records), level u8 (0..2), flags u16 (bit 0 half-float uv,
                     bit 1 no facades), pad u16, fac_origin [f64; 3]
```
- ErrorRec is 12 bytes LE, code u16 at 0, tag[4] at 2, zero u16 at 6, offset u32 at 8.
  o3e_last_error returns 0 before any failure. Success leaves the last failed call recorded.
- Diagnostic calls return 0 on success or an error code. Container output is the full root, CRC32 LE
  and SHA-256 of the file, written only on success. The index pins all 32 root bytes. Each raw chunk
  digest uses 16 bytes.
- Input copy: the host writes the object into memory from `o3e_alloc` (one copy, 0.46 MB median per L2 object) and
  frees it after the call. The core never keeps `obj_ptr`.
- wasm32: views into linear memory die on `memory.grow`, so the glue takes views only after the decode call returns
  and copies the blob out once (`Uint8Array.slice`, 0.63 ms median for 3.3 MB, LOCAL-MEASURED, in the worker), frees
  the handle, and transfers the copy. The main thread makes typed-array views on the transferred buffer from the draw
  table: no further copy before `bufferData`. No SharedArrayBuffer is needed (3.3).
- Native: the helper reads the blob through the pointer (true zero copy) and frees the handle.
- One instance per worker, single-threaded, no globals except the loaded tables and the handle table.

### 2.5 Output: the `TileOut` blob
One contiguous allocation, little-endian, every section 8-byte aligned, self-describing:
```
header  : magic "O3TO", abi u16, layout u8, level u8, rules_version u32, n_materials, n_draws, n_rect_sets,
          section offsets and lengths, triangle and building counts, bbox (f32 x 6)
names   : material names (length-prefixed UTF-8, the order of the draw table)
draws   : per draw: material u32, class u8 (facade, geometry, hgrd), vertex format u8, index type u8 (u16/u32),
          vtx_off, vtx_count, idx_off, idx_count, lo [f32; 3], step f32, bbox (f32 x 6), chunk u16
vertex arena | index arena | rect arena (layout 1 only)
```
- Vertex formats in v1 are exactly today's: geometry = `gpuMesh` layout, facade classic = facade_quant layout (uint16
  x4 position with one uniform step per draw, int8 x4 normal, half or float uv). So `?core=1` needs no shader change
  and the bytes can be compared with the JS worker's arrays one to one.
- `chunk` groups consecutive draws into upload units of <= 512 KB (vertex + index bytes), cut only at draw
  boundaries; a draw larger than the limit is its own chunk (counted in the header so a test can assert there is
  none on Fells, or the limit is revisited). The host makes one buffer pair and one geometry with groups per chunk.
- Draw order: class, then material name (byte order), then source order. It is part of the contract (C4).
- Floats in the blob (`lo`, `step`, bbox, float uv) are produced only by exact IEEE operations on values that are
  themselves deterministic; NaN and infinity are refused before writing (error, not output).

### 2.6 Facade rules once: element stream, rectangles (option C), expansion levels
- The rules write an **element stream**: `quad(material, frame, 4 corners, normal, uv rule)`, `box(…, faces mask)`,
  `soup(triangles)`, each tagged with (building, element class, level tag). This is `Out.quad` / `Out.box` of the JS
  expander made explicit. Everything after it is mechanical.
- **Layout 0 (classic):** the stream is triangulated in the JS expander's order (fixed implicit indices 0 1 2, 0 2 3
  per quad), then `pack.rs`. Acceptance is byte identity with the JS worker, so the order may not change.
- **Layout 1 (rect records):** every right-angled quad (and every selected box face) becomes one record; the rest is
  residual triangles in the classic layout. LOCAL-MEASURED (BENCH_NOTES): 88.9 % of facade triangles pair into
  rectangles; the stream knows this without the geometric pairing test of rect_count.mjs, so the share can only rise.
  Record, candidate (fixed in the R2-7 invariant note, with the shader): positions on a tile-wide lattice of 1 mm as
  integers (corner i32 x3, two edge vectors i16 x3 in mm, a scale bit for edges over 32.7 m), uv origin and scale,
  material slot, flags; 24-32 bytes. ESTIMATE: a rectangle costs about 76 bytes today (3.78 vertices x 16.6 bytes +
  6 indices x 2.26 bytes, from 1.2), so facades go from 62.7 MB to 0.889 x 62.7 x (24..32)/76 + 0.111 x 62.7
  = 24.6-30.4 MB. REVIEW's R5 target is <= 25 MB: reachable only at the 24-byte end. The lattice gives max error
  0.5 mm per axis (budget 2.0 mm) and identical integers for coincident corners.
- `rect.rs` also turns records back into triangles with integer arithmetic. BeamNG (meshes, collision) and any host
  without the instanced shader use that function; the browser's vertex shader evaluates the same corner formula
  (corner = origin + s x U + t x V, s, t in {0, 1}). Both start from the same integers, so they agree to float32
  rounding of the final transform, and the triangle form is bit-identical on every target.
- **Expansion levels** are filters on the element stream by level tag, written once in `emit.rs`:
  E2 = everything (today's L2 facade); E1 = openings as flat rectangles on the wall plane, boxes reduced to their
  front face, no reveals, sills, mouldings; E0 = the wall shell with one material per wall. Tags are assigned by
  element class in the rule file, never by size at run time (a size test would make the level depend on float
  rounding). ESTIMATE for E1 (DEDUCED from BENCH_NOTES: boxes are 36.9 % of facade triangles, 5 faces each): at least
  0.369 x 4/5 = 29.5 % fewer triangles before any other class is dropped. The visual choice of what E1 keeps is a
  Fable design task (mid ring, REVIEW R5); the core only guarantees E0 <= E1 <= E2 as sets of elements and that the
  wall shell is identical in all three (no cracks at a level change).
- Float32 uv fallback on 874 of 1,790 meshes is a property of the classic layout; the record layout carries uv origin
  and scale per rectangle and should remove most of it (HYPOTHESIS; measured in R2-7).

### 2.7 Determinism rules
1. Targets: wasm32-unknown-unknown, x86_64, aarch64, all little-endian. Big-endian and 32-bit x86 (x87 return
   registers) are refused with `compile_error!`.
2. **Integer paths (must equal the JS and Python oracles byte for byte):** container, CRC, SHA-256, varints, GEO2,
   HGRD, names, index and half-float conversion (bit operations), the weld (hash of the exact float32 bit patterns,
   first-use order), rectangle records and their triangulation. DEDUCED (R2-2) — GEO2 and HGRD read signed
   residuals as `i64` and reconstruct integral values in `f64` in JS operation order. The GEO2 range check
   applies to reconstructed values. A parallelogram's intermediate sum can exceed 2^53 even when its final
   value passes, so an exact integer sum can change the worker result. See R2-2_NOTES.md for reader limits.
3. **Float paths (facade rules, quantisation scale):** `f64` (and `f32` where the JS uses `Math.fround`) with only
   `+ - * /`, `sqrt`, `floor`, `ceil`, `trunc`, `abs` (IEEE-exact, the same on every target) and the four functions
   of `fmath.rs` (software, from the pinned `libm` source compiled into both targets). Never `mul_add`, never `powi`
   / `powf` (the JS `x ** 2` becomes `x * x` on both sides: the oracle is edited with the `setMath` hook of 2.8,
   and equality of the old and new JS output on the corpus is part of R2-5), never platform intrinsics, never `-C target-cpu`,
   never `f64::max` / `min` / `round` directly (`js_max`, `js_min`, `js_round` define NaN, -0 and tie behaviour as
   ECMAScript does). Operation order is the JS source order; reassociation is a review finding.
4. Sorting: stable sorts with the JS comparators (`cmpTuple`, numeric) as total orders; a NaN in a sort key is an
   error. No `HashMap` iteration reaches output (use `BTreeMap` or insertion-ordered vectors).
5. NaN and infinity never reach the blob (checked at `pack` and `rect`); so NaN payload differences between engines
   cannot show.
6. LOCAL-MEASURED smoke evidence from `native/o3e-reader/src/fmath.rs` (`fmath::smoke`) with
   `libm` 0.2.16, default features disabled. SHA-256 of 2,000,000 samples each of sin, cos, atan2,
   hypot and a mixed `+ - * / sqrt floor` chain on native x86_64 and wasm32 under Node was
   `270c6f2fde0f6a5399e3240030cd7135f041946a45582d17106850f92dd52b46`. This tests parity on that sequence only.
7. **Tolerance.** WASM against native: zero. Core against the JS oracle on integer paths: zero. Core against the JS
   oracle on float paths: zero **when the oracle is run with the core's math** (2.8); with the engine's own `Math`
   the comparison is INSTR-2's (counts and indices equal, dP <= 1e-3 mm, dN and dUV <= 1e-6) and is informative only.
   Core against the Python generator: INSTR-2/INSTR-3 tolerances, unchanged.

### 2.8 Why the JS oracle needs injected math (LOCAL-MEASURED here)
Node's `Math` against `libm` 0.2.16 over 2,000,000 samples: sin differs in 18,089 results, cos in 18,865 (1 ulp),
hypot in 760,728 (38 %; and from `sqrt(x*x + y*y)` in 230,733), atan2 in 0. At the expander's fixed angles
(pi x i / n, n <= 64) 63 of 8,448 sin/cos values differ. So "byte for byte against the JS expander" is impossible
with the engine's `Math`, and engines are not required to agree with each other either (PUBLISHED: ECMAScript leaves
these functions implementation-approximated).
Mechanism (one, test-side): facade_expand.mjs and facade_quant.mjs get their float functions from one object
(`setMath({sin, cos, atan2, hypot})`, default the engine's `Math`). The identity test instantiates the core's own
WASM and passes `fmath`'s exports. With that, every remaining operation in the JS is IEEE-exact and the Rust port can
match it bit for bit; any mismatch is a port bug (order, rounding helper, sort), never noise. Shipping behaviour of
the JS reader is unchanged by the hook.

### 2.9 Arithmetic and bounds policy (the WASM near tie)
LOCAL-MEASURED (BENCH_NOTES): checked K3 is 1.06-1.09 x JS, unchecked 2.5 x; overflow checks cost 129 % there and
5-9 % on K1/K2. native/Cargo.toml's contract: `overflow-checks = true` in every profile, "an overflow is a bug, never
a wrap". Policy proposed (needs a DECISIONS.md entry, it refines that contract; coordinator/owner decision 1):
1. The profile keeps `overflow-checks = true`. No profile switch, no per-crate override.
2. Parse, container, tables, rules and anything that touches untrusted lengths: plain operators, checked.
3. A **kernel** (an inner loop over validated arrays: delta accumulation, packing, record triangulation) may use
   explicit `wrapping_*` operations or a wider type when (a) its inputs passed a range guard at kernel entry, (b) a
   `// BOUND:` comment derives from the guard that no intermediate leaves the type, (c) feature `paranoid` compiles
   the same kernel with checked operators, and (d) tests show equal digests for `paranoid` and default builds on the
   golden corpus and on a boundary fixture at the exact guard limits, plus a fixture one past the limit that the
   guard refuses. Explicit wrapping under a proven bound is not an overflow; it is the checked result, cheaper.
4. Never `unchecked_*`, never `get_unchecked`; slices are walked with `chunks_exact` / iterators so bounds checks
   hoist. If a kernel is still within 1.2 x of JS after this, it stays checked and simple (no SIMD: BENCH_NOTES shows
   no K3 gain from v128).
5. A kernel is added to the list only with a benchmark line in its slice's report.

### 2.10 Error model
- One enum, stable numeric codes grouped by hundreds: 1xx container (magic, version, length, CRC, digest, root
  mismatch, padding, order, unknown critical chunk), 2xx chunk set (missing partner, duplicate, v1 chunk, empty),
  3xx stream (truncated, non-canonical varint, count over bound, value out of range), 4xx tables (digest, kind,
  missing cell or material), 5xx rules (unsupported rules version, non-finite value, sort key), 6xx limits (output
  over the configured maximum, allocation refused), 9xx internal (caught panic).
- DEDUCED — Geometry stream codes are 303 Streams (layout, version or trailing bytes),
  304 Count (counts or units), 305 Mesh (descriptor), 306 Vertex (index or vertex count),
  307 Position (reference or position count), 308 Normal (component range), 309 Grid
  (shape, step or metadata), 310 Mask (run or coverage), 311 Material (names or cell index)
  and 312 Budget (mesh, vertex, corner, name, incidence work or grid corner cap).
  These fixed [format limits](../../../compiler/instr/FORMAT_V2.md) use 312.
  Configurable output and allocation limits remain in 6xx.
- `Result` everywhere; no panic is reachable from input bytes (lint `clippy::indexing_slicing`, `unwrap_used`,
  `arithmetic_side_effects` denied in parse modules; fault-injection tests must see codes, never 9xx).
- Native: `catch_unwind` at the ABI edge returns 900 and the instance stays usable. wasm32 has no unwinding: a panic
  is a trap; the glue treats any trap as "instance dead", answers the tile with an error, and makes a new instance
  from the cached compiled module. A trap is a test failure, not a handled case.
- Limits are explicit and configurable at build time: object <= 64 MB, blob <= 256 MB, vertices per draw < 2^32,
  counts bounded by remaining payload bytes before allocation.
- The host's behaviour on error is unchanged from today: the tile is `failed`, shown as an error, nothing partial.

### 2.11 Versioning
| Number | Changes when | Checked by |
|---|---|---|
| `abi` (u16) | a function signature, `Opts` or the blob layout changes | glue and helper refuse a mismatch at start |
| container and chunk versions (O3I 0.x, GEO2 v2, ...) | the generator's formats change | core, per chunk (unknown critical = refuse) |
| `rules_version` (u32) + tables kind and sha256 | any facade rule or table changes output | the index names the version it was built for; the core refuses another |
| crate semver | releases | humans |
Golden digests are keyed by (corpus build id, rules_version, layout, level). A rule change is a new rules_version
with new goldens, reviewed as a diff of counts and bounds, never an edit of old goldens.

### 2.12 Failure cases considered
DEDUCED residual for community editing — Unknown ancillary payloads, including `IDS `, are skipped.
The root authenticates their table entries only. Before stable IDs or community editing consume
`IDS `, add it to the known set and require stored CRC and raw digest verification for its body.

| Case | Outcome |
|---|---|
| Truncated or partially written object; host re-encoding; wrong object for the id | 1xx; root digest against the index catches all three |
| Stale index against new objects or the reverse; reused tile id across builds | root mismatch (1xx); build id is in the URL as today |
| Tables missing, stale or swapped | 4xx at `o3e_tables_load`; facade tiles fail, geometry-only tiles still load |
| Old core with new rules, or new core with an old site | 5xx unsupported rules version (no silent different look) |
| Cached compiled module from an older deployment | module URL carries the build hash; `abi` check at start |
| Worker terminated or trap mid-tile | handle dies with the instance; nothing was posted; tile retried once by the host, then failed |
| Cancel while decoding | host drops the result; the core call is not interruptible (bounded: 283 ms worst today, target <= 50 ms) |
| `memory.grow` while views exist | forbidden by the glue order in 2.4 |
| Memory growth over a long drive | the arena of a handle is freed as one block; test: 10,000 decode/free cycles end at the starting heap size |
| Two hosts, different thread counts, different CPUs | no effect by C1 and 2.7 |
| Browser without WebAssembly | after R2-9: refused with a message (fail closed; decision 3) |

## 3. Risks

### 3.1 WASM near tie
K3 (integer boxes) is a near tie when checked; the real expander is float-heavy and allocation-heavy JS, a different
regime that K3 does not predict (BENCH_NOTES review). Mitigations: policy 2.9; the largest single cost, weld +
quantise (94 of 197 ms), resembles K2 (2.94 x) and disappears mostly when quads are welded at emit time instead of by
hashing; each slice reports JS against WASM on real tiles and a slice that does not reach 1.2 x keeps the JS path
until the next one. Open residual from R0: Chrome and Firefox worker runs with >= 5 restarts (gate in R2-0).

### 3.2 Cold start
- The module is compiled once on the main thread at t = 0 (`WebAssembly.compileStreaming`, in parallel with
  index.json) and the compiled `Module` is posted to each worker (HYPOTHESIS until tested in R2-0: REVIEW 11 lists
  it as stated from memory); instantiation per worker is then cheap. Size ESTIMATE 150-400 KB before brotli (the
  smoke module with four libm functions is 31 KB unoptimised by wasm-opt, which is not installed).
- Tables: parsed once per instance (as today's JSON.parse per worker).
- LOCAL-MEASURED cold ratios in node (BENCH_NOTES, single samples): 1.07-2.2 x in favour of WASM including compile.
- Acceptance in R2-3: time to first tile on screen is not worse than the JS reader on the five static views.

### 3.3 SharedArrayBuffer and cross-origin isolation
The design does not use shared memory: one copy per tile in the worker (0.63 ms for 3.3 MB) replaces it. So no
COOP/COEP headers are required. If a later phase wants threads or zero-copy from workers: both headers must be sent
on the document and every subresource must be same-origin or carry CORP/CORS (PUBLISHED, platform rule); whether
Cloudflare Pages/R2 as planned can send them on every response is UNVERIFIED (not checked: no web access used).

### 3.4 Toolchain offline (LOCAL-MEASURED here)
- `rustc 1.98.0 (88d9e12ae 2026-08-18)`, `cargo 1.98.0`; installed targets include wasm32-unknown-unknown,
  x86_64-unknown-linux-gnu, x86_64-pc-windows-gnu (BeamNG on Windows; needs a mingw linker, not checked),
  aarch64-apple-darwin. Not installed: wasm-bindgen CLI, wasm-pack, wasm-opt, wasmtime (none needed; node runs WASM).
- `cargo generate-lockfile --offline` resolved sha2 0.10.9, crc32fast 1.5.5, libm 0.2.16, half 2.7.1, bytemuck
  1.25.2, brotli-decompressor 5.0.3 and all transitive crates (24 packages) from `~/.cargo/registry`. A libm-only
  crate built offline for native and wasm32 in about 1 s each.
- Risk: crates are in the user cache, not vendored in the repo; a cache clean breaks offline builds. Option for the
  coordinator: `cargo vendor --offline` into `native/vendor` (public MIT repo: licences are MIT/Apache, sizes small
  for sha2 + libm + brotli-decompressor). Not done here.
- No Windows build or BeamNG run was attempted.

### 3.5 Other
- Port size: facade_expand.mjs is 1,102 lines of rules; the port is the long pole (slices R2-5, R2-6) and the
  triple-implementation risk of REVIEW 10 stays until R7 (generator calls the core).
- three.js r147: chunked geometries with groups are standard; the instanced rectangle shader (R2-7) patches
  materials as the fade does and must share the fade's program-cache rule (R1 invariant F4).
- Evidence limits: every main-thread number is one machine, one GPU, headless Chromium, single runs.

## 4. What replaces what
| Today | Replaced by | When |
|---|---|---|
| o3i_read.mjs (worker) | `container.rs` + `digest.rs` | R2-1 |
| geo2_decode.mjs, geom_decode.mjs (decodeNames, gpuMesh), geom_l0.mjs | `geo2.rs`, `names.rs`, `pack.rs`, `hgrd.rs` | R2-2 |
| tile_worker.mjs `tile()` (per-mesh arrays and transfer lists) | `out.rs` blob + core_worker.mjs | R2-3 |
| reader.js `addGeoms`, `addFacades`, `geoMesh`, `facMesh`, `buildOne` (one geometry per mesh) | one geometry per chunk from the draw table | R2-3 |
| reader.js `warmRun` byte accounting per mesh | one chunk per unit | R2-3 |
| facade_quant.mjs `quantise` in the worker | `pack.rs` (fed by the JS expander until R2-6) | R2-4 |
| o3i_facade.mjs, facade_expand.mjs, reader_hook.mjs | `facade/*`, `tables.rs` | R2-5, R2-6 |
| nothing (no mid-detail facade, no instancing) | `rect.rs`, levels | R2-7 |
| BeamNG: nothing yet | `o3e-reader-host` | R2-8 |
| JS decoders in the shipped site | removed from the site; kept in the repo as test oracles | R2-9 |
Not replaced: fetch, brotli in the browser (HTTP layer), ring, fade, selection, textures, materials, the harness.
At every step exactly one implementation is on the shipping path for each stage (`?core=1` selects the core for all
stages it has; no per-stage mixing flags except the documented hybrid of R2-4).

## 5. Test strategy
1. **Golden vectors.** research/places/instr5/test_vectors.json (written by compiler/instr/geo2_vectors.py): each
   GEO2 payload must decode to the listed arrays exactly. New small vectors written by the Python encoders for O3I,
   HGRD, FACD/BSHL/FMAT (one building per element class).
2. **Cross-check against the JS worker, byte for byte.** A node test runs tile_worker.mjs and the WASM core on all
   33 Fells objects (build 5b04c17b6c86582b) and compares every array (position, normal, uv, index, lo, step,
   material order) after mapping the blob's draw table to the JS mesh list. Facade stages use injected math (2.8).
3. **Native against WASM.** sha256 of every blob from the native test binary and from node must match; run for both
   layouts and all levels. Digest list checked in as text.
4. **Python oracle.** Existing checks keep their tolerances (facade_check exact/format, geom_check, quant budget).
5. **Fail-first.** Before each port slice lands, the identity test is shown to fail on a deliberately wrong build:
   wrong rounding (`trunc` for `js_round`), swapped quad diagonal, `f64::max` instead of `js_max`, engine math instead
   of `fmath` (must flip at least the 63 known fixed-angle values' consumers), index width off by one at 65,535.
6. **Fault injection (fail closed).** For every byte class of a valid object: flip, truncate at every section
   boundary and at 1,000 random offsets, extend, swap two chunks, zero the root, change one table byte, set each
   count to its bound + 1, non-canonical varint, NaN in a float field. Expected: a specific code family, no blob,
   no trap, no 9xx, heap back to baseline. The corpus of INSTR-3/INSTR-4 fail-closed tests is reused.
7. **Bound tests** for each kernel under policy 2.9 (at the limit, one past it, `paranoid` digest equality).
8. **Leak and reuse.** 10,000 decode/free cycles; decode after an error; decode after `o3e_tables_load` replaces
   tables.
9. **Browser acceptance** (GPU window, coordinator-run): static shots against INSTR-5b (<= 0.06 % px > 24), the R1
   fly suite (0 late frames at 13.9 / 30 / 82 m/s must hold), streaming work p99, first-view time.
Pytest runs serial Cargo builds in a temporary directory with `--offline`, `nice -n 19` and `-j1`.

## 6. Migration slices
Implementer: Codex (Rust, glue). Reviewer: Opus or Fable (different family, read-only). Each slice: design note
first, fail-first evidence, hand-off; a second repair round on related findings stops the slice for reassessment.

| Slice | Content | Acceptance (all measurable) | Design / review |
|---|---|---|---|
| R2-0 | Crate skeleton, `abi.rs`, `error.rs`, `bytes.rs`, `fmath.rs`, pytest wrapper, node and native digest harness; browser benchmark page closing the R0 residual (Chrome + Firefox workers, >= 5 restarts, whole first tile cold); `Module` posted to a worker | native = wasm digest on the 2.7 item 6 smoke and on K1-K3; `abi` mismatch refused; browser table recorded; DECISIONS entry for policy 2.9 drafted | Opus reviews |
| R2-1 | `digest.rs`, `container.rs` | 33 Fells objects accepted with the index roots; test 6 for the container classes: 100 % refused with 1xx, 0 traps; CRC and digests equal to o3i_read.mjs | Opus reviews |
| R2-2 | `geo2.rs`, `names.rs`, `hgrd.rs`, geometry half of `pack.rs` | test_vectors.json exact; all geometry arrays of the 33 objects byte-identical to the JS worker; L1 tile decode <= 0.65 x JS median (K1 measured 1.55 x) or the gap explained | Opus reviews |
| R2-3 | `out.rs`, `tile.rs` (geometry + pass-through of JS-expanded facades), core_glue.mjs, core_worker.mjs, reader.js chunk path behind `?core=1`; measurement M1 | shots within INSTR-5b limits; fly suite: 0 late frames; **no streaming unit over 1 ms for geometry and facade upload; build + warm per L2 tile <= 3 ms (from 7.9)**; first view not slower; default stays off until the GPU run | Fable designs the reader.js chunk path (three.js internals) and reviews; Codex implements |
| R2-4 | facade half of `pack.rs` (weld, quantise, half) fed by the JS expander's float arrays (hybrid, documented) | byte-identical to facade_quant.mjs on 25 L2 tiles (1,790 meshes, incl. the 874 float-uv ones); quantise stage <= 0.4 x JS (K2 measured 2.94 x); budget check unchanged | Opus reviews |
| R2-5 | `tables.rs`, `facade/records.rs`, `shell.rs`, `segments.rs`, `layout.rs`, `emit.rs`, wall elements; `setMath` hook in the JS oracle | per-building element stream for walls identical to the JS oracle with injected math (bit-exact float64); fail-first list of test 5 shown | Opus writes the invariant note (operation-order rules, helper semantics); Fable reviews |
| R2-6 | `facade/elements/*` class by class (openings, frames, arches, oriels, cornices, roofs' steep parts) | each class: bit-exact with injected math on all 1,177 buildings; whole L2 tile blob = JS worker bytes; worker time per L2 tile p95 <= 50 ms (REVIEW R5; today median 197) or reported with a profile | Codex ports; Opus reviews each class |
| R2-7 | `rect.rs`, layout 1, levels E0-E2, instanced shader in the reader | records -> triangles equals layout 0 positions within the 1 mm lattice (<= 0.5 mm per axis) and equal triangle counts; facade GPU bytes for Fells reported against <= 25 MB; E1/E0 shell identical; shots: Fable by-eye + pixel limits | Fable designs record, shader, level tags; Opus reviews the invariant note |
| R2-8 | `o3e-reader-host`: object file or stdin -> blob file/stdout, brotli decode, batch mode | blobs sha256-equal to WASM for the corpus, both layouts, all levels; Linux x86_64 now, Windows build when a linker is confirmed | Opus reviews; BeamNG use is R6 |
| R2-9 | Default `?core` on; JS decoders leave the built site; fallback policy | one decision run in a GPU window (keep/revert table as R1 RUN_PLAN); site bytes and request count reported | coordinator + owner |
Order rationale: R2-1..R2-3 give the main-thread result and the whole pipeline end to end with the smallest port;
R2-4 removes the largest worker cost with a kernel the benchmark already favours; the rule port follows with its
oracle ready. R2-7 and R2-8 depend only on R2-6 and can run in parallel. INSTR-5a modules can start after R2-2.

## 7. Adversarial self-review
- The per-tile minimum (1.5) rests on an unmeasured split (1.3). If bytes dominate instead of meshes, step A gives
  about 5.4 -> 4-5 ms per L2 tile, not 1.4-2.5; units are still bounded, so the p99 result should survive, the total
  would not. M1 is cheap and should run before R2-3 is sized.
- Bit-exact parity with the JS oracle under injected math is DEDUCED from IEEE semantics; subtle spots are
  `Math.hypot` with more than two arguments, `**`, `Math.round` on negative halves, `Array.prototype.sort` with
  inconsistent comparators, and string-keyed maps (key order). R2-5's invariant note must enumerate every one in the
  1,102 lines before code.
- Layout 1's 24-32 byte record is a candidate, not a design; the <= 25 MB target may be missed.
- E1/E0 content is a visual decision not made here.
- The WASM speed claims for the real expander are extrapolated from three proxies in node.
- The 2 ms p99 line also depends on textures, which this design does not touch.

## 8. Decisions needed
1. **Arithmetic policy 2.9** (explicit wrapping in guarded kernels, `paranoid` twin) as a refinement of the
   overflow contract in native/Cargo.toml: accept, or keep everything checked and accept near-tie kernels.
2. **Order and scope of R2:** this slice plan (pipeline + blob first, facade port R2-5/6 inside R2) against REVIEW 9
   (INSTR-5a in R2, facades in R5); and whether the 2 ms line is waived for first-use texture uploads or the texture
   question (REVIEW 10, owner question 3: GPU-compressed files with mips) is reopened now.
3. **No JS fallback after R2-9** (a browser without WebAssembly gets a message), plus the test-side `setMath` hook in
   the JS oracle; coordinator-level: vendoring crates into `native/vendor`.
