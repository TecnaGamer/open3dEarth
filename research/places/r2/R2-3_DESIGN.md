# R2-3 design: tile blob, core worker, reader.js chunk path behind `?core=1`

- Task: R2-3-design   Role: designer (no production code)   Date: 2026-12-15, 10:25 PM EST   Nothing committed.
- Inputs read: research/places/r2/DESIGN.md (all), R2-1_NOTES.md, R2-2_NOTES.md; handoffs/R1-gpu-final.md,
  R1-stream-final.md; research/places/r1/DESIGN.md 1-4, RUN_PLAN.md, tools/sim.cjs (head, fake renderer and worker);
  compiler/web/static/reader.js (all); compiler/instr/js/tile_worker.mjs, geom_decode.mjs `gpuMesh`, facade_quant.mjs
  `quantise`, reader_hook.mjs; native/o3e-reader/src/{abi,lib,error,pack,container}.rs (public surface);
  `<data>/instr5/site/vendor/three.min.js` (r147, read with string searches, see 1.2).
- Labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS. No browser, no GPU, no build was run for this
  note. Every browser number is quoted from the R1 GPU run (single runs, headless Chromium 157, 60 Hz, Fells).
- Companion: R2-3_RUN_PLAN.md (GPU window, measurement M1). DESIGN.md = research/places/r2/DESIGN.md below.

## 0. Three findings that change DESIGN.md 2.5 (read first)
1. **"One geometry with groups per chunk" cannot be built with today's vertex formats** (DEDUCED from reader.js
   `geoMesh`/`facMesh` and three r147). Every draw has its own `lo` and `step` (its own model matrix); a three `Mesh`
   has one matrix; groups change only the material. WebGL2 has no base-vertex draw and r147 has no per-mesh draw range
   on a shared geometry that the shadow pass also honours. Chosen instead (section 1): **one set of GPU buffers per
   chunk, shared by per-draw geometries** (shared `BufferAttribute` objects, chunk-relative indices, `setDrawRange`).
   Buffers and `bufferData` calls become O(chunks); `BufferGeometry`, `Mesh`, vertex array object and first draw stay
   O(meshes). DESIGN.md 1.4's "<= 8 objects per L2 tile" is not met by R2-3; it needs one matrix per tile (layout 1's
   tile lattice, R2-7) or a per-chunk quantisation frame (a format change, section 6 decision 2).
2. **Indices in the blob are chunk-relative** (JS index + `vtx_base`). Vertex bytes are byte-identical to the JS
   worker; index values are identical after subtracting `vtx_base`, widths are identical. "Byte-identical geometry"
   in the acceptance line means exactly this, stated in the test.
3. **`THREE.Float16BufferAttribute` copies its input** (LOCAL-MEASURED in r147 source: `super(new Uint16Array(t),e,i)`),
   so today's reader copies every half-float uv array on the main thread. The chunk path uses a plain
   `BufferAttribute` with `isFloat16BufferAttribute = true` (the only thing `WebGLAttributes` tests).

## 1. Output blob `O3TO` (written only by `out.rs`; invariant C4)
### 1.1 Root invariants for this slice
- B1. One writer of the layout: `out.rs`. Hosts read it; no JS code writes a blob (tests read real blobs).
- B2. A blob is complete or absent (C2). Nothing of a failed tile reaches the main thread from the core.
- B3. The blob is a pure function of (object bytes, pass-through arrays, opts incl. `chunk_limit`); same bytes on
  wasm32 and x86_64 (C3). `chunk_limit` is part of the golden key.
- B4. GPU bytes per tile and per class equal the JS path's `bytes` sums (Fells total 80,507,314), so `mem`, the
  budget, ring rule R3 and eviction behave the same with `?core=1`.
- B5. reader.js stays the only scheduler (issue, priority, cancel, eviction, warm order). Worker and core keep no
  queue that reorders and no state across tiles except the compiled module, the tables and the handle table.

### 1.2 three r147 facts the layout relies on
| Fact | Evidence |
|---|---|
| GL buffers are keyed by the attribute object (`WeakMap`), created by `bufferData(target, attribute.array, usage)`: a view uploads only its own bytes; an attribute shared by many geometries is uploaded once | LOCAL-MEASURED (source, `WebGLAttributes`) |
| One vertex array object per (geometry id, program id, wireframe) | LOCAL-MEASURED (source, `WebGLBindingStates`) |
| `geometry.drawRange` limits the draw; `frustum.intersectsObject` and `Mesh.raycast` call `computeBoundingSphere()` only when `boundingSphere === null` | LOCAL-MEASURED (source) |
| half-float type is chosen by `isFloat16BufferAttribute` on a `Uint16Array` attribute | LOCAL-MEASURED (source) |
| `geometry.dispose()` removes the geometry's attributes and index from `WebGLAttributes` (deletes the GL buffers) even when another geometry still uses them; a later draw of that geometry uploads again | DEDUCED (r147 `WebGLGeometries.onGeometryDispose`, from memory; the minified source was not re-read for this row: test T-R6 must prove it in the simulation and M1 on the GPU) |

### 1.3 Layout (little-endian; every section and every arena starts at a multiple of 8; padding bytes are 0)
```
HEADER 64 bytes
 0 magic "O3TO"        4 abi u16 = 2          6 layout u8 = 0 (classic)   7 level u8 (0..2)
 8 total_len u32      12 flags u32: bit0 GEO2 draws, bit1 HGRD draws, bit2 facade draws,
                                    bit3 facade arrays came from the host (pass-through, R2-3 and R2-4)
16 rules_version u32 (0 while no rule runs in the core)        20 n_chunks u16    22 n_materials u16
24 n_draws u32        28 n_oversize u32 (chunks whose bytes exceed chunk_limit)
32 chunk_limit u32    36 names_off u32   40 names_len u32   44 chunks_off u32   48 draws_off u32
52 data_off u32       56 triangles u32   60 reserved u32 = 0
NAMES   n_materials x (len u16, UTF-8 bytes), first-use order of the draw table, then padding
CHUNKS  n_chunks x 40 bytes
 0 fmt u8: bit0 normal (int8 x4, normalised), bit1 uv, bit2 uv is half-float (u16 x2), else float32 x2
 1 idx_size u8 (2 or 4)   2 n_draws u16   4 first_draw u32   8 vtx_count u32   12 idx_count u32
16 pos_off u32 (u16 x4 per vertex)   20 nrm_off u32 (0 = none)   24 uv_off u32 (0 = none)   28 idx_off u32
32 bytes u32 = 8v + (4v) + (4v | 8v) + idx_size x idx_count (no padding counted)   36 reserved u32 = 0
DRAWS   n_draws x 88 bytes, sorted by (chunk, order inside the chunk)
 0 chunk u16   2 class u8 (0 GEO2, 1 HGRD, 2 facade)   3 reserved u8   4 material u32 (index into NAMES)
 8 src u32 (index of this mesh in the JS worker's list of its class: the oracle mapping)
12 vtx_base u32   16 vtx_count u32   20 idx_start u32   24 idx_count u32   28 reserved u32
32 lo f64 x3   56 step f64            (float64, as `Packed`: the host adds the tile origin in float64 as today)
64 qmin u16 x3   70 qmax u16 x3   76 reserved u32   80 rad2x4 u64
DATA    per chunk in order: pos arena, nrm arena, uv arena, index arena
```
- Vertex formats are exactly today's (`gpuMesh`, facade_quant): no shader change, arrays comparable one to one.
- `qmin`/`qmax`: component-wise min and max of the draw's quantised positions; `rad2x4` = max over its vertices of
  sum((2q - qmin - qmax)^2) (exact integers, <= 3 x 131,070^2 < 2^36). Host: box = (qmin, qmax), sphere centre =
  (qmin+qmax)/2, radius = sqrt(rad2x4)/2 in mesh units: the sphere three would compute, without a pass over the chunk.
  BOUND note for the implementer: plain checked u64 arithmetic; no kernel exemption is needed or asked.
- No checksum in the blob: it never leaves the process (worker to main by transfer). The host validates structure
  only, O(chunks + draws): magic, abi, layout, `total_len == byteLength`, tables inside the blob, arenas aligned and
  inside `[data_off, total_len)`, `vtx_base + vtx_count <= chunk.vtx_count`, `idx_start + idx_count <= chunk.idx_count`,
  `material < n_materials`, draw counts add up. A violation is `S.core.badBlob` and a failed tile (a bug, never a fallback).
- Draw order: class (0, 1, 2), then `fmt`, then `src`. Deviation from DESIGN.md 2.5 (material name order): three sorts
  its render list itself, so material order buys nothing, and `src` order keeps the oracle mapping trivial. Sorting
  by `fmt` is needed because the JS quantiser emits half and float parts alternately (874 of 1,790 facade meshes are
  float uv, LOCAL-MEASURED in DESIGN.md 1.2) and a chunk has one format.

### 1.4 Chunk rules (a chunk = one upload unit = one set of at most 4 GL buffers)
1. Walk the draws in order. Start a new chunk when the class or `fmt` changes, when `chunk.bytes + draw.bytes >
   chunk_limit` (default 524,288), or when `chunk.vtx_count + draw.vtx_count > 65,535`; never leave a chunk empty.
2. A draw that alone exceeds either limit is its own chunk; over the byte limit it counts in `n_oversize`.
3. `idx_size` = 4 only if `vtx_count > 65,535` (possible only for a single-draw chunk), else 2. This is the JS rule
   (`nv <= 65535` -> Uint16) applied to the chunk; a JS Uint32 mesh stays Uint32 with `vtx_base` 0.
4. Limits: `n_chunks <= 65,535`, `n_draws`, counts and `total_len` fit u32, blob <= 256 MB (6xx otherwise).
- ESTIMATE for a median L2 tile (98 draws, 3.28 MB): 7-10 chunks, <= 40 GL buffers (today 98 x 4.4 = about 430).
  Fells acceptance: `n_oversize` = 0 on all 33 objects, or the limit is revisited with the numbers.

### 1.5 Why this layout, against the measured split (DESIGN.md 1.1-1.3)
| Cost today (street 30, 335 ms) | What R2-3 changes | Expected (ESTIMATE; M1 decides) |
|---|---|---|
| Textures 146 ms, 44 %, units to 9.3 ms | nothing (outside the core; DECISIONS AE reopened the texture trial) | unchanged; the 2 ms p99 line still depends on it |
| Warm upload 132 ms, 39 %, 1.64 ms/MB, units to 14.6 ms | `bufferData` calls 430 -> <= 40 per L2 tile; same bytes; a unit is one chunk (<= 512 KB) plus at most `WARM_N` meshes, so a unit is bounded in bytes AND meshes (today only by a rate estimate) | if per-mesh buffer work dominates (hypothesis 1.3): 5.4 -> 1.5-2.5 ms per L2 tile; if bytes dominate: 5.4 -> 4-5 ms; if vertex arrays and draws dominate: little gain (finding 0.1) |
| Mesh build 57 ms, 17 %, 0.025 ms per mesh | no attribute objects per mesh (3-4 fewer of about 7 objects), no half-float copy, no bounding-sphere pass on first cull, one unit per chunk | 2.5 -> 1.0-1.5 ms per L2 tile |
- Per L2 tile: 7.9 ms today; ESTIMATE 2.5-4 ms under hypothesis 1.3, 5-6.5 ms if bytes dominate. **The <= 3 ms line is
  at risk and must not be weakened**; the <= 1 ms unit line is the robust one (512 KB x 0.3-0.6 ms/MB + 24 meshes x
  about 0.02 ms + one scissor render 0.05-0.1 ms = 0.7-0.9 ms, ESTIMATE). If 3 ms fails with units inside 1 ms, R2-3
  reports the M1 split and section 6 decision 2 applies; it does not merge draws by guesswork.

## 2. Core ABI v2 and the worker
### 2.1 Why three calls instead of `o3e_tile_decode`
Pass-through (section 3) needs the host to hand arrays to the builder between the container check and the blob.
```
o3e_abi_version() -> 2
o3e_tile_begin(obj, obj_len, root: *[u8;32], opts: *Opts, info: *mut TileInfo) -> u32   // handle, 0 = error
o3e_tile_add_packed(handle, d: *const PackedDesc) -> i32                                // 0 or error code
o3e_tile_finish(handle) -> i32          o3e_tile_blob(handle) -> ptr    o3e_tile_blob_len(handle) -> u32
o3e_tile_free(handle)                   // always legal, also after an error; frees every byte of the handle
Opts 32 B: abi u16, layout u8 = 0, level u8, flags u16 (bit1 = host supplies no facades), pad u16, chunk_limit u32, 20 zero
TileInfo 40 B: flags u32 (header bits 0-2 as found), n_geo_draws u32, then (off u32, len u32) for FACD, BSHL, FMAT
               relative to obj (0, 0 when absent), 8 zero
PackedDesc 72 B: name ptr, name_len, lo f64 x3, step f64, fmt u8, idx_size u8, pad u16, vtx_count u32, idx_count u32,
                 pos ptr, nrm ptr, uv ptr, idx ptr (pointers u32 on wasm32, usize native; zero when absent)
```
- `begin` does everything the JS worker does before meshes exist: container check against the 32-byte root, then the
  chunk-set rules of tile_worker.mjs (duplicate known chunk; FACD, BSHL, FMAT only together; GEO2 and GMAT only
  together; a v1 GEOM chunk; names count != mesh count; object with neither part) as new 2xx codes 200-205; then GEO2,
  GMAT, HGRD decode and `pack::geometry`. It keeps no pointer into `obj` (C6): `TileInfo` returns offsets, and only
  for codec 0 chunks (the container already refuses other codecs, code 115).
- `add_packed` copies one quantised facade mesh (class 2, `src` = call order) after checking: handle is open and has
  facade chunks, counts > 0 and within the budgets of FORMAT_V2 "Reader limits", `fmt` has bit0 and bit1, every index
  < vtx_count, name is valid UTF-8 of <= 255 bytes, `lo`/`step` finite and `step` > 0 (500 otherwise).
- `finish` refuses (206) a handle whose object has facade chunks but received no facade draw unless opts bit1 is set;
  then sorts, chunks, rebases indices, computes bounds, writes the blob. After `finish` the handle is read-only.
- Handle table: fixed 8 slots, generation counter in the handle value so a stale or double-freed handle is 601.
- Error model: as DESIGN.md 2.10; nothing new except 200-206. `o3e_last_error` gives code, chunk tag, offset.

### 2.2 `core_glue.mjs` (pure ES module, no DOM, runs in node and in a worker)
- `instantiate(module) -> core`: refuses `o3e_abi_version() !== 2` (the R2-1 residual: version refusal at the real glue
  boundary). `core.decode(objU8, rootHex, opts, facadeFn) -> ArrayBuffer`: alloc + copy in, `begin`, optional
  `facadeFn(payloads)` returning the JS quantiser's meshes which are copied in and added one by one, `finish`, then
  (only now: views die on `memory.grow`) one `Uint8Array.slice` of the blob, `o3e_tile_free`, `o3e_free`. Always
  frees in `finally`. Throws `CoreError {code, chunk, offset, stage}`.
- Any exception that is not a `CoreError` (a `WebAssembly.RuntimeError` trap) marks the instance dead; the next call
  instantiates again from the same compiled module. Also re-instantiate when linear memory exceeds 256 MB after a tile
  (memory never shrinks; R2-2 review saw 57 MB on an adversarial object).
- `readBlob(buf) -> {header, names, chunks, draws}`: the reference parser for node tests and the BeamNG note. It is
  NOT loaded by reader.js (classic script); reader.js has its own 30-line parser, and test T-R1 holds both to the
  same answers on real blobs.

### 2.3 `core_worker.mjs` (module worker; replaces tile_worker.mjs as the pool script when `?core=1`)
Protocol = tile_worker.mjs's, plus fields; reader.js's `postJob`, `cancel`, `pump`, `warmfac` code is reused unchanged.
```
in : {type:"init", tablesUrl, tablesSha256, lazy, core:{module: WebAssembly.Module | null, chunkLimit, inject}}
     {type:"tile", id, buf, root, facOrigin, quant, half}     {type:"cancel", id}     {type:"warmfac"}
out: {type:"ready", core: bool, why}        {type:"cancelled", id}        {type:"error", id, error}
     {type:"tile", id, blob: ArrayBuffer (transferred), stats:{ms_total, ms_core, ms_expand, ms_quant, ms_copy,
                   gpu_bytes, chunks, draws, oversize}}
     {type:"tile", id, fac, geo, stats, fallback:{code, chunk, offset, stage}}     // the JS path's message shape
```
- **One instance per worker**, made at `init` from the posted `Module` (compiled once on the main thread with
  `WebAssembly.compileStreaming`, in parallel with index.json). `module: null` (fetch or compile failed, no
  WebAssembly) -> the worker answers every tile through the JS path with `fallback.stage = "no-module"`.
- **Order and cancellation.** Jobs run strictly in arrival order on one promise chain (the core is synchronous; the
  JS worker's interleaving at `await` points disappears). `cancel` is handled at once in `onmessage` (adds the id to a
  set). The job checks the set when it is taken from the chain and after a macrotask yield (a `MessageChannel` ping,
  not `setTimeout`) placed before `begin`, after `begin`, after the facade expansion and before posting; a cancelled
  job frees its handle and answers `cancelled`. The worker never reorders: which worker gets which tile, and when,
  stays reader.js's decision (B5). A running stage is not interruptible (worst stage today: facade expansion, 123 ms).
- **Core error = fallback for that tile** (this slice only; R2-9 decides fail-closed): on `CoreError` or a trap the
  worker runs `tile_worker.mjs`'s own `tile(msg)` on the same bytes (it still holds `msg.buf`; the core got a copy)
  and posts the JS result with `fallback` set. The JS path is itself fail-closed, so a corrupt object still ends as
  a failed tile; a core bug ends as a correct tile plus a log line. reader.js pushes `{id, code, stage}` to
  `S.core.fallbacks`, warns once per code on the console, and builds the tile with the old per-mesh functions.
- Needed edit in tile_worker.mjs: `export { tile }` (one line). core_worker.mjs imports it and assigns
  `self.onmessage` after the import, replacing the handler tile_worker.mjs installs (test T-W5 asserts one handler).
- `quant: false` (`?fq=0`, Float32 comparison mode) and a WebGL1 context are served by the JS path
  (`fallback.stage = "unsupported"`); the blob has no layout for unquantised facades.
- `inject` (`?coreinject=<k>`): the k-th tile of each worker fails with code 901 before `begin`. Test knob for the
  fail-first runs; absent = off.

### 2.4 Memory ownership
| Bytes | Owner | Freed when |
|---|---|---|
| object copy, handle scratch, blob inside linear memory | core instance | `o3e_tile_free` / `o3e_free` in the glue's `finally`; all at once if the instance is dropped |
| blob `ArrayBuffer` on the main thread | the tile node, through the typed-array views of its chunk attributes (no other reference is kept) | `evict(n)`: every mesh's `geometry.dispose()`, `root.remove`; the buffer is collected with the last view |
| GL buffers (one per arena per chunk) and vertex arrays | three, keyed by attribute and geometry | the same `evict`; the first dispose of a chunk deletes its buffers, the rest only their vertex arrays |
- A chunk belongs to one tile and tiles are evicted whole, so a shared buffer is never deleted while a mesh that
  uses it stays in the scene. Rule for later slices: never dispose one mesh of a chunk alone.
- The CPU copy stays alive while the tile is loaded, as today (raycast on double click reads positions). Dropping it
  after upload would halve tile memory; not in R2-3 (section 6 decision 5).
- Accounting: `n.geoBytes` / `n.facBytes` = sum of `chunk.bytes` per class (B4). `S.gpu()` already counts each array once.

### 2.5 Format 1, format 2, mixed cases
| Case | Behaviour with `?core=1` |
|---|---|
| index without `objects` (format 1: GLB, INSTR-3/4 workers) | core not used; `S.core.why = "format-1"`; one console line |
| `objects.worker` is not `instr/tile_worker.mjs` | core not used (`"unknown-worker"`): the core replaces that worker only |
| format 2, `.wasm` missing / compile error / no WebAssembly | all tiles by the JS path inside core_worker.mjs (`"no-module"`) |
| a v1 `GEOM` chunk inside a format-2 object | core 204 -> JS path -> refused there too: failed tile, as today |
| GLB file next to an object (`n.file` or `n.pack`) | unchanged: the GLB scene is the tile group, blob meshes are added to it |
| `?fix=off` | `?core` ignored (D1: the pre-R0 reader stays the pre-R0 reader) |

## 3. Facade pass-through in R2-3
- Worker: `begin` returns the FACD, BSHL, FMAT ranges; the glue slices them from its own copy of the object and calls
  `facadeMeshes` (reader_hook.mjs) and `quantise` (facade_quant.mjs) exactly as tile_worker.mjs does (lazy module
  load, pinned tables, `facOrigin`, `half`); each quantised mesh is copied into linear memory and passed to
  `o3e_tile_add_packed`. Cost ESTIMATE: 2.72 MB in + out per median L2 tile, about 1 ms in the worker (DEDUCED from
  0.63 ms per 3.3 MB copy, LOCAL-MEASURED in DESIGN.md 2.4); against 197 ms of expansion it does not matter.
- The JS container check (`readO3I`) is not run on this path: the core's check is the one check (one implementation
  per stage). The chunk-set rules run in `begin`.
- Main thread: facades and geometry arrive in ONE blob with one draw table, so upload units are the same for both.
- R2-4 replaces `add_packed` for facades by `o3e_tile_add_raw` (float arrays into `pack.rs`); R2-6 removes host
  input. The blob, the worker protocol and reader.js do not change at either step (header bit3 turns 0 at R2-6).

## 4. Who implements what
### 4.1 Codex: Rust (`native/o3e-reader`)
`out.rs` (blob builder, chunking, rebase, bounds), `tile.rs` (`begin`/`add`/`finish` state, chunk-set rules), `abi.rs`
(the six exports, handle table, structs), `error.rs` (200-206), `hgrd.rs`/`pack.rs` only as callers need. Diagnostic
exports of R2-1/R2-2 stay behind `harness`. No new crate. Kernels: none claimed (all checked arithmetic).
### 4.2 Codex: JS
`compiler/instr/js/core_glue.mjs`, `core_worker.mjs`, the one-line export in tile_worker.mjs, node harness
`compiler/instr/js/r2_tile_dump.mjs` (33 objects -> blobs, compare with `tile()` output, dump `<id>.o3to` for the
simulation), pytest additions in compiler/tests/test_reader_core_r2.py. Not in R2-3: compiler/web/build.py (the built
site does not ship the `.wasm` until R2-9; the test site links it, RUN_PLAN 0).
### 4.3 reader.js integration (Fable designs and reviews; diff plan, about 90 lines added, no line of the JS path changed)
| Place | Change |
|---|---|
| knobs | `CORE=!OLD&&Q.get('core')==='1'`, `CORE_URL='instr/core_worker.mjs'`, `CORE_WASM='instr/o3e_reader.wasm'`, `WARM_N=CORE?qn('warmn',24):Infinity`, `PROF=Q.get('prof')==='1'`; `S.core={on,why,tiles,chunks,draws,oversize,fallbacks:[],badBlob,compileMs}` |
| `start()` | with `CORE`: `coreP=WebAssembly.compileStreaming(fetch(CORE_WASM)).catch(()=>null)` beside the index fetch; `PRE_URL` workers are spawned from `CORE_URL` |
| `objInit()` | pool script = `CORE_URL` when the 2.5 conditions hold; `init` waits for `coreP` and carries `core:{module, chunkLimit, inject}`; `ready.core` sets `S.core.on` |
| `loadObject()` | `m.fallback` -> log; `m.blob` -> `m.core=blobParse(m.blob)`; the "parts the index names" check reads header bits 0-2 |
| `blobParse(buf)` (new) | `DataView` over header, names, chunk and draw tables; the 1.3 validation; no array views yet |
| `chunkBuild(o,n,C,k,ctx)` (new) | below |
| `addBlob(o,n,C)` (new) | all chunks at once (path with `sms=0`), then `geoDone`/`facDone` with the per-class byte sums |
| `buildOne()` | job with `m.core`: one chunk per unit |
| `load()` | `if(m.core)` branch beside the `m.fac`/`m.geo` branch |
| `warmRun()` | stop a unit at `sel.length>=WARM_N`; nothing else (it already uses `x.userData.wb` when set) |
| `unit()` + GL wrappers | measurement M1 behind `PROF` (RUN_PLAN 3) |
| unchanged | `evict`, `S.gpu`, fade (`fadeSet` needs one material per mesh: kept), `texNeed`, selection, ring, cancel, eviction |
`chunkBuild`, exact three calls (per chunk: at most 4 typed-array views, 4 attributes; per draw: 1 geometry, 1 mesh):
```js
const pos=new THREE.BufferAttribute(new Uint16Array(buf,c.posOff,4*c.nv),4);
const nrm=c.fmt&1?new THREE.BufferAttribute(new Int8Array(buf,c.nrmOff,4*c.nv),4,true):null;
let uv=null;if(c.fmt&2){uv=c.fmt&4?new THREE.BufferAttribute(new Uint16Array(buf,c.uvOff,2*c.nv),2)
  :new THREE.BufferAttribute(new Float32Array(buf,c.uvOff,2*c.nv),2);if(c.fmt&4)uv.isFloat16BufferAttribute=true;}
const idx=new THREE.BufferAttribute(c.is===4?new Uint32Array(buf,c.idxOff,c.ni):new Uint16Array(buf,c.idxOff,c.ni),1);
// per draw d of the chunk:
const g=new THREE.BufferGeometry();g.setAttribute('position',pos);if(nrm)g.setAttribute('normal',nrm);
if(uv)g.setAttribute('uv',uv);g.setIndex(idx);g.setDrawRange(d.idxStart,d.idxCount);
g.boundingBox=new THREE.Box3(qminV,qmaxV);g.boundingSphere=new THREE.Sphere(centreV,Math.sqrt(d.rad2x4)/2);
const x=new THREE.Mesh(g,material(names[d.material]));if(x.material.aoMap&&uv)g.setAttribute('uv2',uv);
x.position.set(og.x+d.lo[0],og.y+d.lo[1],og.z+d.lo[2]);x.scale.setScalar(d.step);   // og: geo or fac origin by class
x.userData.fac|geo=true;x.userData.wb=(first draw of the chunk)?c.bytes:0;
x.castShadow=x.receiveShadow=true;x.matrixAutoUpdate=false;x.updateMatrix();parent.add(x);   // parent: o, or facGroup(o,n)
```
- Never `Float16BufferAttribute`, never `array.slice`, never `computeBoundingSphere`; `rad2x4` is read as two u32
  (it is < 2^36: `hi*4294967296+lo` is exact in a double).
- Warm units: the first mesh of a chunk carries the chunk's bytes, the others 0, so `warmRun`'s byte limit counts
  each chunk once and `WARM_N` bounds the vertex arrays and draws of one unit. `S.r0.warmBytes` stays the true total.
- Dispose rule: only `evict` (whole tile). `hideMesh`/`showMesh`, `frustumCulled` toggles and fade material swaps are
  per mesh and stay valid. `renderer.info.memory.geometries` keeps today's count (one per draw).
- Known difference to the JS path: none in pixels expected (same arrays, same matrices, same materials, the same
  sphere up to float rounding of `sqrt`); render-list order may differ (geometry ids), which three re-sorts.

## 5. Tests and acceptance
### 5.1 Core and glue (node, CPU; pytest wrapper as R2-2: offline, nice 19, `-j1`)
| Id | Test | Pass |
|---|---|---|
| T-C1 | 33 Fells objects (build 5b04c17b6c86582b): blob from wasm32 and native against `tile()` of tile_worker.mjs with pinned tables, `half: true`: per draw found through (class, `src`): material name, `lo`, `step` (float64 bits), pos, nrm, uv bytes, index values minus `vtx_base`, index width; draw and mesh counts 461 geometry + 1,790 facade | all equal; GPU bytes 80,507,314; zero unmatched |
| T-C2 | sha256 of each blob, native = wasm32; digest list checked in, keyed (build id, abi, chunk_limit) | 33/33 |
| T-C3 | layout: every blob passes `readBlob` validation; `n_oversize` = 0; every chunk <= 524,288 B and <= 65,535 vertices or single-draw; padding all zero; draws sorted (class, fmt, src) | all |
| T-C4 | boundary fixtures (synthetic `add_packed` input): chunk exactly at the limit and 1 byte over; 65,535 and 65,536 vertices in a chunk; one draw of 65,536 vertices (u32); one draw over the byte limit (`n_oversize` 1); fmt change; empty names | expected chunk tables |
| T-C5 | chunk-set and state errors: each of 200-206 from a resealed object or call sequence (add after finish, finish twice, stale handle, ninth handle, add on a geometry-only object) | exact code, no blob, handle reusable |
| T-C6 | fault corpus of R2-1/R2-2 (1,548 + 1,279 cases) through `begin` | same codes as before, 0 traps, 0 9xx |
| T-C7 | 10,000 begin/add/finish/free cycles, and 1,000 cycles ending in an error at each stage | linear memory size stable after warm-up; handle table empty |
| T-W1 | glue refuses abi 1 and 3 (module built with a patched constant) | `CoreError`, no decode |
| T-W2 | views after growth: a first tile small, then the largest L2 tile (memory grows inside `begin`) | blob correct (catches a view taken before `finish`) |
| T-W3 | worker protocol in node (`worker_threads` shim as bench_run.mjs): order of answers = order of posts; `cancel` of a queued job answers `cancelled` and runs no core call; `cancel` of the running job stops at the next check point | all |
| T-W4 | fallback: `inject` k = 2, a trap (harness-only export that panics), `module: null`, `quant: false` | JS-shaped answer with `fallback.stage`, next tile served by a fresh instance |
| T-W5 | exactly one `onmessage` handler after import; `tile` export of tile_worker.mjs unchanged in behaviour (`test_instr5` still passes) | all |
| T-W6 | timing, 25 L2 + 4 L1 objects, 20 alternating pairs: worker ms per tile, core path against `tile()` | reported; L1 <= 0.65 x JS (R2-2 held 0.513); L2 not slower than JS + 2 ms (pass-through adds copies only) |
### 5.2 reader.js in the simulation (research/places/r1/tools/sim.cjs extended; real reader.js + three r147)
Extension: option `blobDir` (blobs dumped by r2_tile_dump.mjs; the fake worker answers `{blob}` for a node whose file
exists, else as before); the fake renderer counts an upload per attribute OBJECT on first draw (as three does), a
vertex array per (geometry, pass) and records per render: buffers created, bytes, meshes drawn, triangles per mesh
from `drawRange`; new cost terms `perBuffer`, `perVao` (ESTIMATES; the simulation proves logic, not time).
| Id | Test | Pass |
|---|---|---|
| T-R1 | reader.js `blobParse` = `readBlob` on the 33 blobs (field by field) | equal |
| T-R2 | every attribute array of a core tile is a view on the blob (`array.buffer === blob`), none copied; per tile: buffers created = sum over chunks of arenas; `computeBoundingSphere` never called | all |
| T-R3 | per mesh: triangles drawn = `idx_count / 3`; index range inside its chunk; matrix = JS path's matrix (same floats) | all |
| T-R4 | fly street 13.9 / 30 / 82, flight 70 / 250, `core=1`: 0 late frames, same show sets per frame as `core=0` under equal worker and upload costs; `mem` and `S.gpu().total` equal to the JS path at the end | all |
| T-R5 | with `sms=1`: every build unit is one chunk; every warm unit <= 1 chunk of bytes beyond the first and <= `WARM_N` meshes | all |
| T-R6 | evict and reload 100 times: buffers and vertex arrays created = deleted; a chunk's buffers are deleted once; nothing uploaded for a tile after its eviction | all |
| T-R7 | `core=1` on a format-1 index, with `fix=off`, with the `.wasm` missing, with `coreinject=2` | JS path, `S.core.why` or `fallbacks` set, 0 errors, same tiles shown |
| T-R8 | `core=0`: byte-for-byte the same request, unit and show sequence as the reader before the edit (old reader.js from git as the control) | equal |
### 5.3 Fail-first and mutations
- Fail-first (before code): T-C1 on an empty blob; T-R2 with a `chunkBuild` that copies per mesh (written first as
  the naive port of `geoMesh`); T-R6 with dispose skipped; T-W4 with the fallback removed (tile must fail).
- Mutants, one substitution each, rebuilt in a scratch mirror; every one must fail a named test:
  Rust: no rebase (T-C1); `>=` for `>` at the byte limit (T-C4); cut at 65,536 (T-C4); padding dropped (T-C3); no
  sort by fmt (T-C3); `idx_start` not accumulated (T-C1); `qmax = qmin` (T-C1 extension: bounds recomputed in JS);
  `rad2x4` from `q - qmin` (same); each of the six chunk-set rules removed (T-C5); finish without facades accepted
  (T-C5); handle generation ignored (T-C5); free skipped on error (T-C7).
  Glue/worker: abi check removed (T-W1); view before `finish` (T-W2); cancel set ignored (T-W3); jobs not serialised
  (T-W3); instance kept after a trap (T-W4); `fallback` field dropped (T-R7).
  reader.js: `Float16BufferAttribute` constructor (T-R2); `setDrawRange` omitted (T-R3); `wb` = chunk bytes on every
  mesh (T-R4 memory, T-R5); `WARM_N` unused (T-R5); bounds not set (T-R2); core used on format 1 (T-R7);
  per-class byte sums swapped (T-R4).
### 5.4 Acceptance (GPU window, R2-3_RUN_PLAN.md; all in one session against `core=0`)
| Line | Measured as | Limit |
|---|---|---|
| Static shots | 5 INSTR-5b views, `core=1`, pixels over 24/255 | <= 0.06 % each; `core=1` against `core=0` reported (0 expected) |
| Fly suite | street 13.9 / 30 / 82 stream against oracle, defaults + `core=1` | 0 late frames, dt max 16.8 ms |
| Unit size | `core=1&sms=1`: `S.r1.units.build.max`, `.warm.max` | <= 1.0 ms (texture units are reported, not gated) |
| Per L2 tile | formula of DESIGN.md 1.2 in both arms: 98 x build ms per mesh + 3.28 MB x warm ms per MB; cross-check from the M1 per-tile sums | <= 3.0 ms with `core=1` (control expected near 7.9) |
| First view | `firstFrameMs`, `viewCompleteMs` on 5 views, 3 fresh loads each, medians | `core=1` <= `core=0` + 5 % or + 50 ms |
| Fallbacks | `S.core.fallbacks.length`, `badBlob` | 0 on every run without `coreinject` |
Default stays `core` off whatever the result; R2-9 turns it on.

## 6. Risks and decisions needed
Risks:
- R1. Finding 0.1: vertex arrays and draws stay per mesh. If M1 attributes most of a warm unit to them, R2-3 delivers
  bounded units but not 3 ms per tile.
- R2. `performance.now()` in Chromium is coarsened to 100 us without cross-origin isolation (PUBLISHED, quoted from
  memory, not verified here). Per-call GL times are below that; M1 therefore fits unit totals against counts.
- R3. `bufferData` returns before the GPU process has consumed the bytes; M1 sees main-thread cost only (the line
  we gate), not GPU-process time. A frame-time (dt) regression is the only signal for the rest.
- R4. Serial jobs per worker change latency under load against the interleaved JS worker (better for the first job,
  same or worse for the last). Covered by late frames in the fly suite; watch `S.obj.ms`.
- R5. Waiting for the module before `init` adds compile time to the first tile (decision 4).
- R6. The dispose fact in 1.2 is from memory; T-R6 and the GPU counters (`gl.deleteBuffer` in M1) must confirm it.
- R7. Two parsers of the draw table (glue and reader.js): held together only by T-R1.
- R8. Evidence limits as R1: one machine, one GPU, headless Chromium, single runs; node timings for the worker.
Decisions:
1. **Accept the chunk path of finding 0.1** (shared buffers, per-draw geometry) for R2-3, and the rebased-index
   meaning of "byte-identical". Alternative rejected: one mesh per chunk with a sparse material array and groups
   (breaks `Mesh.raycast`, the fade's one-material assumption and `texNeed`).
2. **If 3 ms fails on vertex arrays and draws:** (a) carry the line to R2-7 (tile lattice: one matrix per tile, true
   merging), or (b) open a format note for a per-chunk quantisation frame now (a 130 m tile on u16 is a 2 mm step,
   1 mm max error against the 2.0 mm budget, DEDUCED; breaks byte identity with the JS worker). Recommended: (a).
3. **ABI 2 with `begin`/`add`/`finish`** instead of DESIGN.md 2.4's single `o3e_tile_decode`; DESIGN.md 2.4, 2.5
   and DECISIONS need the edit (coordinator-owned files).
4. **Module timing:** wait for the compiled module before worker `init` (clean measurement; recommended) or start on
   the JS path and attach the module when ready (first view can never be slower, but mixes paths).
5. **CPU copy after upload:** keep (recommended for R2-3) or drop with `onUpload` and give up double-click raycast
   on core tiles.
6. **M1 before or with the implementation:** RUN_PLAN step 2 (control arm, about 8 min) needs only the 20-line
   profile patch and can run in an earlier short window; it would settle risk R1 before Codex starts on reader.js.
7. **tile_worker.mjs gets a one-line export**; core_worker.mjs hosts the JS fallback (one pool, no second set of
   workers). Alternative: a second pool of JS workers for fallbacks (more memory, another scheduler path).

## 7. Adversarial self-review
- The chosen path keeps 98 geometries per L2 tile; the headline reduction in DESIGN.md 1.5 assumed 7. Stated in 0.1
  and 1.5; the acceptance numbers were not lowered to fit.
- Nothing here was run: the blob sizes, chunk counts (7-10) and all per-tile times are estimates until T-C3 and M1.
- The per-tile formula in 5.4 inherits DESIGN.md's assumption that build cost scales with meshes and warm cost with
  bytes; under the chunk path warm cost has a per-mesh part, so the formula can flatter `core=1`. The M1 per-tile
  sums are the cross-check and the hand-off must show both.
- Fallback hides core bugs from a casual tester: every run in the plan gates on `fallbacks = 0`.
- `add_packed` trusts host arrays except for the listed checks; it is a transition entry (gone at R2-6) and must not
  ship in the BeamNG helper.
- Not designed here: texture units (44 % of the work), INSTR-5a classes, layout 1.

## Addendum 2026-12-16 (R2-3f..R2-3i): reader.js knobs after the Windows measurements
The R2-3 knobs row above (`WARM_N=CORE?qn('warmn',24):Infinity`) is superseded. Current behaviour (reader.js; flags off = core=0 unchanged):
| Flag | Effect |
|---|---|
| `?fix=10` | freeze static transforms (matrixAutoUpdate=false); removes the matrix cascade (warm per L2 tile 7.4 -> 5.5 ms, LOCAL-MEASURED Windows PC). Implicit under `?core=1` unless an explicit `?fix=` list is given (explicit wins; `fix=off` disables) |
| `?fix=11` | merge draws per chunk+material (no merges on Fells until R2-4 transform baking) |
| `?fix=12` | precomputed bounds (core=0; net worse on measurement; not default) |
| `?fix=13` | warm-only render list (within noise; not default) |
| `?fix=14` | boot-time shader precompile (renderer.compile on a dummy scene of all material variants); boot cost and program count recorded under `?prof=1`; a compile throw is caught and logged, not fatal |
| `?fix=15` | reserved; ideas only in R2-3g_NOTES.md |
| `?warmn=<n>` | core=1 warm cap in meshes per frame. Default 96 (24 when `?sms>0`); with the byte/ms budget and oversize chunks sharing a frame while the budget allows. Legacy: `?warmn=24` |
| `?warmiso=0\|1` | oversize-chunk isolation (one oversize chunk alone per frame); default on only when warmn==24 (legacy), off otherwise |
Why: R2-3h diagnosed the 82 m/s core=1 late-frame episode as a warm-queue backlog (WARM_N=24 + oversize 1 mesh/frame + ring burst); `?warmn=96` removed it on the 3060 (0 late, pop = oracle). The new defaults are pending a Windows re-run (R2-3i-win-run).
