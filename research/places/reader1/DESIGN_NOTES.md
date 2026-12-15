# READER-1 design notes: an "instant" reader over ONE instruction source (browser + BeamNG)

Role: architect. Design and analysis only. Nothing was built, benchmarked, committed, downloaded or installed. An Earth
main HOLD was active (BeamNG timing tests): no builds, pytest, cargo, browser sessions or heavy CPU were used. Load
average was 4.2 to 7.6 from other lanes. Labels per AGENTS.md: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE |
HYPOTHESIS | SPECULATION.
"BNE context" means user-supplied BeamNG.Earth facts recorded in this repo: requirements/source/worldgen-hard-list-1202.md
and research/external/dr2/REG-DR1_*. They are historical internal evidence, not measured by us.
"Game file" means a file read (read only) from the installed BeamNG.drive in the owner's Steam library. These are
LOCAL-MEASURED readings of shipped code, not a run of the game.

Owner goal (requirements/USER_DIRECTIVE_2026-12-14_baltimore_demo.md, 2026-12-15, verbatim intent): build the world as
fast as possible, instantly if possible. LODs should be invisible. In BeamNG it should feel like a prebaked map. Use Rust
or faster libraries where they win. Every reader reads ONE source (the instruction files), and the generator makes them.

## 0. Headline
1. **For driving, "instant" needs a small fraction of a 10 Mbit/s link and of this machine's cores. It is a scheduling
   problem, not a raw-speed problem.**
   - Driving at 30 m/s over Fells-density city needs about 0.2 MB/s of L2 instruction bytes, plus 0.3 MB/s of L1 today,
     and 0.13 to 0.83 of one core of expansion (JS, today's costs) (DEDUCED from LOCAL-MEASURED per-tile numbers,
     section 1).
   - The reader still feels slow because:
     - it starts loading a tile only when that tile is already needed (no prefetch band);
     - it swaps LODs in one frame (pop);
     - it uploads with no per-frame budget;
     - L1 is the heaviest stream (stored GEOM, about 3.4 MB/km2).
   - Phase P0 is cheap and needs no new language: prefetch ring, hysteresis, cross-fade, upload budget and flythrough
     metrics. It removes most of the visible loading (DEDUCED).
2. **The largest byte lever is the L1 and L0 representation, not the codec or the language.**
   - Flying at 250 m/s needs about 2.3 MB/s with today's L1 GEOM, and about 0.27 MB/s with parametric L1 (prisms +
     heightfield, INSTR-1 sizes) (ESTIMATE).
   - L0 needs a "skyline raster" class to keep first pixels and flight under budget.
   - So INSTR-5 should port L1 before the remaining L2 classes.
3. **Reader core: one Rust crate.**
   - Hosts:
     - the browser: WASM, one instance per worker, no SharedArrayBuffer, so no COOP/COEP is needed;
     - BeamNG: a native helper process;
     - later the generator itself (C ABI, as native/o3e-core already does), so generator triangles and reader triangles
       come from one implementation.
   - The core owns: container check, decode, expansion, quantised GPU-ready buffers, LOD selection, the prefetch
     scheduler and memory pools.
   - Each engine owns only upload, materials and draw.
   - Whether WASM beats the existing JS is NOT known. Phase P1 measures it before anything is ported. The honest fallback
     is JS in the browser plus Rust native for BeamNG, differentially tested.
4. **BeamNG: there is a real, game-precedented path.**
   - The game's own Lua bakes multi-LOD + `Colmesh` COLLADA shapes into a cache under `/temp` and places them as
     TSStatic (game file `lua/ge/extensions/editor/toolUtilities/daeExport.lua`). `ProceduralMesh` with `createMesh` also
     exists and cooks collision (game file `meshPart.lua`). BNE already streams generated `.cdae` shapes into the game
     from a native companion process (BNE context).
   - Ranking, most to least feasible:
     - (A) Rust materializer (helper process) writes engine-native LOD shapes into a disposable cache keyed by the
       instruction root digest, and a pure-Lua streamer places them;
     - (B) pure-Lua decode + `ProceduralMesh`;
     - (C) native DLL via `ffi.load`, last: it cannot read the mod zip, a BeamNG developer calls it "inherently not
       secure", and it buys nothing because the engine's mesh API is reachable only from Lua.
   - The DLL path, the in-game costs and the memory behaviour need the BeamNG experiments in section 3.5, run by the
     BeamNG.Earth session.
5. **One source.**
   - For Fells, `--instr-classes all` already ships 0 GLB bytes.
   - Second sources that remain:
     - the GLB path in reader.js and build.py (the flags-off default);
     - the editor, which loads release and compiled GLB;
     - the BeamNG adapter, which reads release products, not instruction files;
     - collision, which is NOT in the instruction files yet. This is a gap the BeamNG reader exposes.
   - End state and removal order: section 4.

## 1. Budget: what "instant" means in numbers
### 1.1 Inputs (LOCAL-MEASURED unless labelled; Fells Point, 0.375 km2, 25 L2 tiles of 128 m)
| Quantity | Value | Source |
|---|---|---|
| L2 instruction bytes per tile (mean) | 156 KB: GEOM 108 KB (2,709,152 / 25) + facades 48 KB (1,144,092 / 24) | instr4 6.2 |
| L2 instruction bytes per km2 | about 9.5 MB/km2 (Fells is dense; city average 0.3-0.6 of that, ESTIMATE from PLAN) | DEDUCED |
| L1 bytes | 1,286,872 for Fells, about 3.4 MB/km2 (GEOM, stored triangles) | instr4 6.2; per km2 DEDUCED |
| L0 bytes | 67,717 (HGRD 2.4 KB parametric + prisms 65 KB GEOM), about 0.18 MB/km2 | instr4 7 |
| Parametric L1 alternative | BLDG prisms 82,774 + 2 m terrain grid 61,914 for Fells, about 0.39 MB/km2 | instr1 2 (ESTIMATE as an L1 class) |
| GPU bytes per L2 tile (mean) | about 3.0 MB (76.0 MB / 25: quantised facades 62.66 + non-facade 13.35) | instr3 7.3 |
| Triangles per L2 tile (mean) | about 86 k (1.64 M facade + about 0.51 M L2 GEOM, / 25) | instr4 7 (DEDUCED sum) |
| Facade expansion per tile, node | median 81 ms (max 234); quantisation median 98 ms (max 164) | instr3 7.3 |
| Facade expansion per tile, browser worker | 44-323 ms; quantisation 33-195 ms; container check 0.3-3 ms | instr3 7.4 |
| GEOM decode per tile, browser worker | 14-68 ms warm | instr4 6.3 |
| Facade expander, whole Fells | JS 2.08 s against Python 58.5 s (28x) | instr2 |
| Container + zstd + mesh decode, whole v0 file (node) | 61-71 ms for 3.29 MB (478 k triangles) | instr1 5 |
| Brotli-11 decode (node native) | 201-230 MB/s raw; 24 facade objects in 16.8 ms | instr1 2, instr3 7.2 |
| First frame / view complete (localhost, cold) | 72-101 ms / 151-1,270 ms (street views 0.8-1.3 s) | instr4 6.3 |
| Render rate | 143.7 fps at the 144 Hz cap (Street 1) | instr3 7.4 |
| Reader shell (reader, three.js, credits, index) | 1,059,387 B served | instr4 6.2 |
| LOD switch distances (SSE 24 px, 45 deg fov, 1,125 px) | L0 -> L1 at box distance < 905 m (err 16 m); L1 -> L2 at < 113 m (err 2 m) | DEDUCED from reader.js `sse()` and build.py `ERR` |
| Baltimore City buildings | 322,555 (OSM) | DATA-3 handoff |
| BNE in-game costs | new shape about 2 ms; terrain block swap 29-55 ms (90-110 ms estimated at 1 m); colliders needed 480+ m ahead at 82 m/s | BNE context (E5, F5) |

### 1.2 Per-frame budget (targets: ESTIMATE design values, each with an acceptance test in section 6)
| Item | Browser | BeamNG |
|---|---|---|
| Frame | 16.7 ms at 60 fps (minimum target); 6.9 ms at 144 Hz (this machine) | 16.7 ms at 60 fps; Deck 33 ms (BNE: Deck 30 fps goal) |
| Main-thread streaming work per frame (scene-graph changes, buffer creation, upload) | <= 2 ms at 60 fps, <= 1 ms at 144 Hz | <= 3 ms of GE Lua; at most 1 new shape per frame (about 2 ms each, BNE) |
| GPU upload per frame | <= 4 MB (about 1.3 L2 tiles) until W-3 measures the real cost | engine-managed; one TSStatic per frame |
| Expansion | 0 ms on the main thread; all in workers (2-4) | 0 ms in the game process (helper process, option A) |
| Shader compile | 0 during motion: every library material is compiled at start (renderer.compile on a hidden scene) | engine; materials preloaded with the level |
| Terrain block swap | n/a | never while driving (29-55 ms hitch, BNE): no TerrainBlock near the car, ground is mesh (as the adapter does today) |

### 1.3 Streaming rate needed (DEDUCED from 1.1; "now" = today's classes, "target" = codec v2 + parametric L1 + L0 raster)
Loaded ring per level = the SSE switch distance + one tile of prefetch on every side (turning included).
- L2 loaded square about 6 x 6 tiles (768 m).
- L1 square about 6 x 6 L1 tiles (about 2.8 km).
- New tiles per second = 6 v / tile size.

| Case | L2 tiles/s | L2 bytes/s | L1 bytes/s now / target | L0 bytes/s now / target | Expansion cores (JS, 91-586 ms per L2 tile) |
|---|---|---|---|---|---|
| City driving 13.9 m/s (50 km/h) | 0.65 | 0.10 MB/s | 0.14 / 0.02 MB/s | small | 0.06-0.38 |
| Brief: driving 30 m/s | 1.41 | 0.22 MB/s (1.8 Mbit/s) | 0.31 / 0.04 MB/s | small | 0.13-0.83 |
| Fast: 82 m/s (184 mph, BNE ladder) | 3.84 | 0.60 MB/s (4.8 Mbit/s) | 0.85 / 0.10 MB/s | small | 0.35-2.25 |
| Flying 70 m/s at 300 m (no L2: 300 m > 113 m) | 0 | 0 | 0.65 / 0.08 MB/s | 0.23 / 0.03 MB/s | L1 only |
| Flying 250 m/s at 300 m | 0 | 0 | 2.3 / 0.27 MB/s (18 / 2.2 Mbit/s) | 0.81 / 0.1 MB/s | L1 only |

Each row is per second of motion. The L1 now/target column uses 3.4 / 0.39 MB/km2. The L0 target is a 16 m skyline raster
at about 0.02-0.03 MB/km2 (ESTIMATE, section 2.6). Fells density throughout: the city average is lower.
Findings (DEDUCED):
- Driving fits a 10 Mbit/s link and 1 to 3 workers today.
- Fast driving with JS expansion needs 2+ cores; Rust (P1 measures the factor) or parametric simplification gives
  headroom.
- Flight is bounded by L1/L0 bytes. Parametric L1 and the L0 raster are what make flight "instant", not the codec.

### 1.4 Latency, prefetch distance, first pixels
- **Time to ready per tile (JS today)**:
  T_ready = RTT (40-150 ms, ESTIMATE public CDN) + bytes / bandwidth (156 KB at 6 MB/s = 26 ms)
  + queue + expansion (91-586 ms) + upload slot (1-2 frames).
  - p50 about 0.3 s, p99 about 1.2 s (ESTIMATE).
  - Prefetch lead needed = v x T_ready(p99) + margin: 30 m/s -> 36 m; 82 m/s -> 100 m; 250 m/s flight (L1) -> 300 m.
  - So "one tile of prefetch on every side" (128 m L2, 512 m L1) covers all cases. Motion prediction (position +
    velocity x 1.5 s) is added so straight-line driving loads the forward ring first.
- **Collision lead (BeamNG)**: BNE needed colliders 480+ m ahead at 82 m/s, about 5.9 s (BNE context).
  - Rule: collision-bearing tiles are ready within max(300 m, 6 s x v) of the CAR along its path. At 30 m/s that is 300 m
    (3 L2 tiles).
- **Prefetch threshold vs show threshold**: show L2 when SSE > 24 px, LOAD L2 when SSE > 12 px (2x the distance:
  about 226 m). Coarsen at SSE < 16 (hysteresis 1.5x).
- **First pixels**: today 72-101 ms on localhost, with no real network (LOCAL-MEASURED). Targets:
  - warm shell: first pixels <= 150 ms, street view complete <= 400 ms;
  - cold on 50 Mbit/s and 40 ms RTT: first pixels <= 500 ms (shell about 1.06 MB = 170 ms + index + first coarse
    tile), view complete <= 1.0 s.
  - The first coarse tile must be small: a 2,048 m L0 tile at 0.18 MB/km2 is 0.75 MB, too big for "instant" when 4-10
    are in view. The L0 raster target is <= 100 KB per L0 tile (section 2.6).
- **City index**: one JSON index node per tile does not scale. Baltimore at about 238 km2 (ESTIMATE) is about 14.5 k L2
  tiles. The tree must be IMPLICIT: level/x/y plus availability bits per 1 km block, fetched with the block pack header,
  about 11 KB per 173 chunks (instr1 4).

## 2. Reader architecture
### 2.1 Root invariants (invariant-first; one mechanism each)
- R1 **One source.** Every reader's only world input is instruction objects. This covers geometry, collision, materials
  references, credits and stable ids. Anything else a reader holds is a DERIVED CACHE, keyed by (object root digest,
  reader-core version, engine-adapter version), disposable, never distributed, and re-derivable bit-for-bit.
- R2 **One expansion semantics.** One reader core (one codebase) defines records -> triangles.
  - The generator's own output is the oracle: the existing identity checks (facade_check, geom_check) stay as they are.
  - A second implementation (the JS today) is allowed only as a test oracle, or as a fallback that passes the same
    checks.
- R3 **Fail closed.** CRC, sha256 and root digest as INSTR-3/4. A failed tile keeps its parent drawn and never shows
  partial geometry.
- R4 **No main-thread expansion, bounded main-thread work.** Expansion runs off the render thread. The render thread
  receives GPU-ready buffers and spends at most the per-frame budget of 1.2.
- R5 **No hole, no pop.**
  - A coarser tile is drawn until every needed finer child is resident and uploaded.
  - Transitions blend over >= 12 frames (dither) or morph (heightfields).
  - Selection has hysteresis.
- R6 **Deterministic reader arithmetic.** Integers in the stream; fixed operation order; no transcendental function in a
  path that must be bit-identical across hosts (section 2.4).

### 2.2 Layering (what the core does, what stays per engine)
| Layer | Owner | Browser host | BeamNG host |
|---|---|---|---|
| Fetch / byte ranges / cache of compressed objects | host | fetch() + HTTP cache | helper: file or HTTP; local disk cache |
| Container: header, table, CRC, sha256, root, critical chunks | **core** | WASM | native |
| Entropy decode (brotli per chunk, when ranges are used) | **core** (brotli-decompressor crate) | WASM; native Content-Encoding when whole objects | native |
| Record decode (records codec, GEOM, HGRD, FACD/BSHL/FMAT, BLDG, instances) | **core** | WASM | native |
| Expansion (facades, prisms, ribbons, heightfields) to triangles | **core** | WASM | native |
| Quantise + pack to GPU layout (uint16 pos x4, int8 nrm x4, f16 uv, u16/u32 index; interleaved, one buffer per tile x material) | **core** | buffers transferred to main thread | written into engine shapes (DAE/cdae LODs + Colmesh) |
| Collision extraction (physics class per triangle) | **core** | not used | Colmesh nodes |
| LOD selection (SSE, hysteresis, parent-until-children) | **core** (pure function of camera + tree state) | called each frame from JS (about 0.05 ms, ESTIMATE) | helper (camera + car position from Lua over a socket) or Lua (small port) |
| Streaming scheduler (prefetch ring, motion prediction, priorities, in-flight caps, memory budget, eviction) | **core** | same | same |
| Frustum culling | engine | three.js | engine |
| Occlusion | engine (later; not in the core) | none now (draw calls 37-434 measured, fine) | engine |
| Upload, materials, textures, draw, fade shader | engine | three.js (fade via onBeforeCompile) | engine LODs + TSStatic |

Memory pools in the core:
- per worker, one linear memory with a bump arena reset per tile;
- output written straight into the final packed layout (no Float32 intermediate: today quantisation costs MORE than
  expansion, 98 vs 81 ms median, because it re-reads, welds and re-packs Float32 meshes);
- one copy out per tile into a transferable ArrayBuffer (a memcpy of about 3 MB, about 0.3 ms, ESTIMATE).

On the main thread: one BufferGeometry per (tile, material), no per-frame allocation, and GL buffers released on
eviction.

### 2.3 Browser: WASM threading decision
- Threads by SharedArrayBuffer need cross-origin isolation (COOP: same-origin + COEP: require-corp or credentialless).
  - Cloudflare Pages `_headers` can set custom headers on STATIC asset responses: up to 100 rules, 2,000 characters per
    line, not applied to Pages Functions (PUBLISHED: developers.cloudflare.com/pages/configuration/headers, read
    2026-12-15).
  - COEP require-corp would then require `Cross-Origin-Resource-Policy` or CORS on every R2 tile and texture response
    (PUBLISHED: MDN COEP). Whether that is possible on R2 behind a custom domain is HYPOTHESIS (Transform Rules or a
    Worker).
  - wasm threads in Rust also need nightly `-Z build-std` with `+atomics` (DEDUCED from the toolchain; not tried).
- **Decision proposed: no shared-memory threads.** Tiles are independent, so parallelism is N workers x 1 WASM instance
  each (what the JS workers do today), with transferable buffers. No COOP/COEP, no nightly, no isolation risk for
  third-party resources.
- SIMD128 (`-C target-feature=+simd128`) is used for the quantise and pack loops (stable Rust; browser support is broad,
  HYPOTHESIS until checked in P1 on the target browsers).
- **No wasm-bindgen.** The core exports a C-like ABI (`alloc`, `decode_tile(ptr, len) -> handle`, `out_ptr/out_len`) with
  about 80 lines of hand-written JS glue. It needs only the `wasm32-unknown-unknown` std (not installed; section 5). Fewer
  downloads, no CLI version lock.

### 2.4 Cross-host determinism (R6)
- facade_expand.mjs calls Math.sin/cos 17 times each, hypot 11 times and atan2 once (LOCAL-MEASURED grep).
  - V8, glibc and the Rust `libm` crate may differ in the last ulp (DEDUCED). The INSTR-2/3 identity checks use a
    tolerance (detail geometry <= 1e-3 m; JS vs generator max 1.3e-5 mm), so a Rust port is checkable today.
  - For bit-identity: use the `libm` crate (MIT, in the local cache) on every host, and move angle -> direction into the
    WRITER (store integer direction vectors / unit steps). The reader then has no transcendental in any path.
  - This is a format rule for codec v2 and new parametric classes.
- Rust never contracts a*b+c into FMA implicitly (docs/NATIVE_STRATEGY 4). The same operation order gives the same
  doubles as JS (DEDUCED).

### 2.5 GPU-side expansion (alternatives, ranked)
1. **Instanced facade elements** (WebGL2 today, no new API).
   - Windows, frames, sills and lintels are repeated templates.
   - Per instance: int16 x3 position + int8 yaw/pitch + uint8 x2 scale + template id (about 12 bytes), against an 80-byte
     quantised quad (instr3 4) times several quads per element.
   - The vertex shader applies the transform: exact up to float rounding, equal to CPU expansion within the 2 mm budget.
   - Cuts both expansion CPU and GPU memory (62.7 MB of facades for Fells). Needs a three.js shader patch (instanced
     attributes + the existing uint16 position scale). Unmeasured: P5.
2. **Vertex pulling for ribbons** (roads, kerbs, markings).
   - `gl_VertexID` + texelFetch of a polyline/profile texture builds the ribbon in the vertex shader.
   - Applicable after the road parametric port (INSTR-5); identity is checked by reading back with transform feedback in
     the test harness only.
3. **WebGPU compute**.
   - Shipped in Chrome/Edge 113+, Safari 26, Firefox 141 on Windows; Linux Firefox still pending (PUBLISHED: web.dev
     2025-11 + gpuweb implementation status, read 2026-12-15).
   - The reader is three.js r147 on WebGL2, so a WebGPU path is a renderer change, not a reader change.
   - Facade layout is branchy and record-driven, a poor compute fit (DEDUCED). Not recommended before 1 and 2.
4. **WebGL2 transform feedback as an expansion step**: fixed output count per input vertex, no variable-length
   emission. Rejected for expansion; kept as a test readback tool.

### 2.6 LOD-native instruction files
- Chunk classes per LOD in the O3I table: (level, x, y, type) already exists (instr1 4). Add LOD classes:
  - **L0 "skyline raster"** (new, parametric): per 16 m cell the max(ground, roof) height in integer cm plus a material
    or colour index, 2-D predicted (the HGRD codec).
    - L0's own error is 16 m (build.py ERR), so a 2.5-D raster at the error scale is faithful by construction.
    - Target <= 100 KB per 2,048 m tile, about 0.02-0.03 MB/km2 (ESTIMATE: HGRD for Fells ground is 2.4 KB).
    - Replaces the L0 prisms GEOM (65 KB per Fells).
  - **L1** = BLDG prisms (rings + base + height) + 2 m ground heightfield (parametric, INSTR-1 sizes).
  - **L2** = today's classes, split into L2a "structure" (ground, roads, kerbs, walls, roofs, collision) and L2b
    "near detail" (facade elements, furniture, markings, pavilions). L2b loads at a closer SSE.
    - Optional L3 split for very close inspection (not now).
- Delivery for a city:
  - One PACK per 1 km block and level band. The header + table come in one range (11 KB for 173 chunks), then chunks by
    byte range.
  - Ranges conflict with whole-object `Content-Encoding: br` (a range of an encoded object is ill-defined, instr3 3), so
    packs carry per-chunk brotli (codec 3; +0.5 % against whole-object, LOCAL-MEASURED instr3 7.2), decoded in the core
    (brotli-decompressor crate in WASM).
  - Chrome 157 has no brotli DecompressionStream (LOCAL-MEASURED instr3), so a JS-only reader cannot do this without
    shipping a decoder.
  - CDN range caching is untested (R-028), so it is an X-test before hosting.
- **Progressive refinement at t = first frame**: the shell boots with the L0 raster of the view (1-4 objects of <= 100
  KB), draws, then requests by priority = (level, predicted distance).
  - Texture pop: each material first shows its LookMean colour (already in materials.json) and cross-fades to the WebP
    when decoded. Basis/KTX2 GPU textures are a later option (`basis-universal` 0.3.1 is in the cargo cache; not
    evaluated).
- **Transitions**:
  - Dithered cross-fade: parent and child are both drawn for 12-20 frames with complementary screen-door masks. That is
    a three.js onBeforeCompile patch on the material set, with temporary double cost on the transitioning tiles only.
  - Geomorph for the heightfield classes: the vertex shader lerps the child heights from the parent surface over the
    blend.
  - Hysteresis: refine at SSE > 24, coarsen at < 16.
  - Parent-until-children as today.

## 3. The BeamNG question
### 3.1 What the game offers (evidence)
- **Static shapes from files** (LOCAL-MEASURED, game files):
  - `editor/toolUtilities/daeExport.lua` serialises Lua mesh parts to COLLADA "that BeamNG's Torque loader reads as a
    plain static shape, so the instanced path can place it as a TSStatic". It supports multi-LOD nodes (`<gid>_p<i>_L<S>`,
    S = pixel size), `Colmesh-1` collision and `nulldetail` (vanish when small).
  - The nodes must sit under `start01 -> base00`. Coordinates are local to the TSStatic origin, "well under the engine's
    2048 m range".
  - The exporter writes files with `writeFile` and clears a mirror under `CACHE_ROOT = '/temp'`. HYPOTHESIS: that mirror
    is where the engine keeps its converted shape cache. The adapter DESIGN notes that the game writes `.cdae` on first
    load.
- **ProceduralMesh** (LOCAL-MEASURED, game files `meshPart.lua`, `heroRoadEditor/mesh.lua`):
  - `createObject('ProceduralMesh')`, `registerObject`, `setField('collisionType', ...)`, `m:createMesh({ parts })`.
  - Comments: "with collision on, this is where the engine cooks the hull" and "bounded [chunk], so a long road can't
    spike".
  - A part is Lua tables `{verts, normals, uvs, faces{v,n,u}}`, 0-based. The game's tools cap a mesh at 60,000 corners
    (MESH_CORNER_CAP).
  - "The engine copies a mesh's data as it is created". `canSave = false` means it is transient.
  - A BeamNG team member says one procedural mesh can hold several LODs and submeshes (PUBLISHED: beamng.com/posts/962342,
    forum).
- **Terrain** (LOCAL-MEASURED, game file `editor/terraform/terraform.lua`): `tb:setHeight(x, y, z)` + `tb:updateGrid(...)`
  edit a TerrainBlock from Lua.
  - BNE context: block swap hitch 29-55 ms; collision only about +-512 m around a block; one-sided; hole SW-corner rule.
- **Runtime TSStatic creation**: `createObject('TSStatic')` is used by shipped game Lua (core/trafficSignals.lua,
  groundMarkerArrows.lua) (LOCAL-MEASURED).
  - BNE streams generated `slot_<n>.cdae` shapes, reusing slot names (pool), about 2 ms per new shape (BNE context F3,
    F5). DEDUCED: the engine caches shapes by path, so a pool avoids unbounded resource growth.
- **Lua**:
  - LuaJIT (Lua 5.1) (game NOTE_FOR_MODDERS.md).
  - The `ffi` global is present in shipped Lua (`lua/common/cdefGpuMesh.lua` guards `if ffi then` and declares C mesh
    structs for vehicle GPU meshes, marked "not needed anymore").
  - `writeFile` / `io.open` exist (`lua/common/utils.lua`). GE Lua runs inside the game frame (HYPOTHESIS: on the main
    thread; E-1 checks).
- **Native libraries**:
  - A BeamNG forum participant (2025-05-20/22, forum.beamng.tech, BeamNG.tech forum) says `ffi.load` takes a native OS
    path, "does not have access to the virtual filesystem and therefore cannot access .zip contents", and is "inherently
    not secure" (PUBLISHED, forum; their role is not confirmed by the page).
  - A third-party listing mentions a launch flag `-c-allow-loadlib` (UNVERIFIED). The string `allow-loadlib` is absent
    from the installed Windows binaries (0 matches); "loadlib" appears once in the Linux binary (LOCAL-MEASURED grep;
    inconclusive).
  - BNE context F8: "Windows engine patches (texkeep etc., AV risk)".
- **Distribution rule**: the game's NOTE_FOR_MODDERS.md says "Your mod must work just by dropping the zip into `mods/`,
  with no extra steps" (LOCAL-MEASURED). An external helper program therefore cannot be a drop-in repository mod. It would
  ship like BNE's companion (outside the BeamNG repository).

### 3.2 Options and honest ranking
| Rank | Option | How | Speed ceiling | One source? | Risks |
|---|---|---|---|---|---|
| **1 (A)** | **Rust materializer + Lua streamer** | Helper process (the reader core, native) expands instruction objects into engine shapes per tile: DAE now, cdae later if the format is stable. Each shape holds LOD0 = L2, LOD1 = L1-equivalent, nulldetail, plus Colmesh from the collision class. Files go to a per-user cache keyed by root digest. A pure-Lua streamer creates and deletes TSStatics around the car (pool of slot names, 1 per frame) and uses Forest for tree/furniture instances. | Expansion off-process (Rust, multi-core); in-game cost = shape load + collision cook per tile (UNMEASURED: E-2/E-3) | **Yes**: the cache is a disposable, digest-keyed derivation, like the game's own `/temp` cdae cache | Engine DAE import cost per tile; shape-cache growth on delete (BNE used slots); cdae is undocumented and game-version-coupled (BNE F9); not a drop-in repository mod (helper exe) |
| 2 (A-pre) | **Pre-expand a region before play** (same materializer, run once over a region, no streamer; the game loads a normal level) | Same as A, written as a level | Exactly "prebaked" | Yes (derived cache) | Memory: Fells L2 is about 76 MB of GPU data on 0.375 km2 (about 200 MB/km2), so a whole city cannot be resident (DEDUCED). OK for a district demo (1-4 km2); the city needs A |
| 3 (B) | **Pure Lua (LuaJIT) decode + ProceduralMesh** | Lua port of the decode/expansion (or of a reduced "materialised GEOM" path); `createMesh` per <= 60 k-corner chunk spread over frames | Lua tables per vertex: UNMEASURED (E-4); ESTIMATE 0.5-2 us per corner -> 86 k triangles (about 260 k corners) about 130-520 ms per L2 tile, in the frame thread unless sliced | Yes | A THIRD implementation of the expander (violates R2 unless held to the identity check); collision cook in the frame; a drop-in mod (no binary) is its advantage |
| 4 (C) | **Native DLL via `ffi.load`** | Rust cdylib, copied out of the zip to a native path, loaded with ffi.load | Fast decode, but the engine's mesh/shape API is not a C ABI: the data still crosses as Lua tables or files, so no gain over A | Yes | "inherently not secure" (BeamNG forum); cannot load from zip; possible launch flag; AV false positives (BNE F8); repository acceptance unknown; per-OS builds |
| 5 | **TerrainBlock heightmap for ground** | HGRD/L1 heightfield -> setHeight/updateGrid or prebuilt .ter | Edits cheap; swaps 29-55 ms hitch | Yes | +-512 m collision, holes rule, kerb breaklines not representable (instr1: p99 142 mm at 1 m). Far scenery only, never near the car |
| (A-BNE) | **BNE as the BeamNG host**: the reader core becomes a library inside BNE's Rust companion, replacing runtime generation for covered areas | BNE already has the socket, Lua streamer, slot pool, collision look-ahead and cdae writer (MIT, the owner's own) | Proven pipeline (BNE context) | Yes | Coupling to BNE's release cycle and its open issues (E1/E5); needs the BNE session's agreement. Recommended to evaluate FIRST with the owner (Q1) |

Verdict: A, or A-BNE, is the path to "feels like a prebaked map" (DEDUCED). B only if the owner wants a drop-in
repository mod without a helper. C is not recommended.

### 3.3 Why the cache is still "one source"
The cache is a pure function of (instruction object root digest, reader-core version, adapter version). It is:
- validated by those keys at load;
- never edited and never shipped;
- deleted and rebuilt on any key change.

This is the same class of object as the game's own `/temp` cdae cache or a shader cache. The instruction files stay the
only authored input (R1).
Failure cases:
- partial write: write to a temp name, rename after a whole-shape checksum;
- crash mid-region: per-tile marker files;
- game update changes cdae: adapter version bump invalidates;
- disk full: LRU budget, default 5 GB (ESTIMATE; Baltimore at Fells density would be about 12-25 GB of shapes, ESTIMATE);
- two game instances: lock file;
- a stale shape name held by the engine: slot pool, as BNE.

### 3.4 BeamNG in-game frame rules (design; to be confirmed by E-1..E-8)
- At most 1 TSStatic creation and 1 deletion per frame.
- Collision tiles ready 6 s x v ahead of the car (>= 300 m).
- No TerrainBlock swap near the car.
- Shapes at most 2,048 m from their origin (128 m tiles: fine).
- At most 60 k corners per mesh node (adapter already splits at 60,000).
- Textures as DDS (BNE F3: runtime PNG deadlocks the TextureCooker).

### 3.5 Experiments that must run in the real game (owner coordinates; the BeamNG.Earth session owns game tests)
Each experiment:
- records the game version (0.40.6 build 0.40.6.0.312033 today), OS (Linux native BinLinux vs Proton) and GPU;
- measures frame time with the game's own frame-time readout;
- has a fail-first control: a deliberately oversized shape must show the hitch, so the method can detect one.

| Id | Question | Method | Pass/decision |
|---|---|---|---|
| E-1 | Is GE Lua on the render thread, and how much Lua per frame is free? | busy-loop N ms in onUpdate for N = 1, 2, 4, 8; record frame time | gives the Lua budget (1.2) |
| E-2 | Cost of creating a TSStatic from a NEW DAE tile shape (86 k triangles, 3 LODs + Colmesh), first time and from cache | 20 shapes created 1 per second | p99 frame <= 16.7 ms? Else cdae direct (BNE writer) or a smaller shape granularity |
| E-3 | Collision cook cost and readiness: how long until a car can drive on a new Colmesh | spawn the shape ahead of a car at 30 and 82 m/s | defines the collision lead |
| E-4 | ProceduralMesh throughput from Lua | createMesh with 10 k / 60 k corners, with and without collision, Lua tables built from an ffi buffer | ms per k corners; decides whether B is viable |
| E-5 | Memory on delete: does deleting a TSStatic free the shape (same path vs new paths)? | create/delete 500 distinct tiles; watch process RSS / VRAM | if it grows: a slot pool (BNE pattern) is mandatory |
| E-6 | DAE vs cdae: first-load conversion time and the cache location | time the first vs second load of the same DAE; inspect where `/temp` writes | is a cdae writer needed |
| E-7 | `ffi` and `ffi.load` availability in BeamNG.drive 0.40.6 (not .tech), with and without the claimed flag | load a trivial own cdylib from the user folder (owner approval first: native code in the game process) | evidence for C only; no decision depends on it |
| E-8 | Streaming drive: Fells pre-expanded, A-streamer at 30 and 82 m/s | the hitch-free acceptance of section 6 | go/no-go for A |

### 3.6 Legal and safety
- A helper exe and a DLL are native code on players' machines, so they need signed or reproducible builds and a source
  link.
- The BeamNG modding guidelines read (PUBLISHED: beamng.com policies) forbid overwriting game files and using others'
  content. They do not mention binaries in the text found. The full ruleset must be read before any repository
  submission (INSUFFICIENT EVIDENCE on binaries).
- Engine patching (BNE "texkeep") is out of scope: no patching of game binaries.
- The game's Lua is bCDDL-licensed (file headers). Reading it as documentation is what BeamNG asks for. Copying it into
  this MIT repo is not allowed without checking bCDDL terms. Nothing was copied here.

## 4. Removing every second source (consumers today -> end state)
| # | Consumer | Reads today | Second source? | End state |
|---|---|---|---|---|
| 1 | Browser reader `compiler/web/static/reader.js` | GLB tiles (GLTFLoader, packs, deflate) unless the index names objects; objects for `--instr-classes all` | yes (GLB path is the flags-off default) | GLB path deleted; index requires `o3e-geom-o3i`; reader core (WASM or JS) only |
| 2 | Web build `compiler/web/build.py` (+ gltf.write_tile, packs) | writes GLB tiles by default; `--instr-classes all` writes 0 GLB | yes | instruction objects by default; GLB writer kept only as a test oracle until the flags-off identity tests (test_instr3/4) are retired by decision, then deleted |
| 3 | City pipeline `compiler/web/city`, chunks.stitch | facades/geoms not wired (instr3 7.7, instr4 continuation 5) | yes (city tiles are GLB) | stitch passes instruction chunks; packs per 1 km block (2.6) |
| 4 | Editor `compiler/ops/ui/static/editor3d.js` (+ app.js) | release GLB ("init: called once the GLB is in the scene") and `/api/compiled-glb` per job | yes | the editor embeds the web reader core over locally compiled instruction objects; picking via the IDS chunk (stable ids) |
| 5 | BeamNG adapter `compiler/adapters/beamng` | release products (visual.glb, collision.o3col, features/instances.arrow) -> DAE level | yes (a second reader of a different source) | its look logic stays in the GENERATOR (it makes the instructions); the BeamNG READER is the materializer + streamer (3.2 A) over instruction objects only |
| 6 | Collision | collision.o3col (release), used only by the adapter | gap: NOT in the instruction files | new critical chunk class COLL (GEOM-coded triangles at 1 mm + physics class / groundType per material), or a rule "collision = triangles of classes X". Collision authority I1 kept: never derived from visual triangles unless the generator says they are the same |
| 7 | Trees / furniture | GEOM meshes (browser); stock assets + Forest (BeamNG adapter) | partial | instance tables + asset library in the instructions (INSTR-1: 17.7 KB); each engine maps assets |
| 8 | Old builds on disk (WEB-1..5 sites, INSTR-3 site, out_unused/) | GLB tiles | stale copies | reviewed delete list for the owner (DATA disk process); nothing deleted without approval |
| 9 | Release products (visual.glb etc.) | generator-internal stage | no, as long as no reader reads them | stay generator-internal; the publish scan refuses any GLB in a public site |

The one-source end state is reached when:
- rows 1-6 are switched;
- a scan proves no reader opens a non-instruction geometry file. Concretely, scan_site refuses `.glb`, and the BeamNG
  cache loader refuses shapes without a valid key.

## 5. Tools and libraries (offline availability checked in ~/.cargo/registry/cache; nothing downloaded)
Toolchain:
- rustc/cargo 1.98.0 stable.
- Installed targets: x86_64 linux gnu/musl, i686 linux, aarch64 darwin/android, x86_64-pc-windows-gnu (LOCAL-MEASURED).
- The Windows target has no mingw linker (`x86_64-w64-mingw32-gcc` not found).
- clang and lld present; node at /usr/bin/node.
- wasm32-unknown-unknown, wasm-pack, wasm-bindgen CLI and wasm-opt are NOT installed.

Existing native crate: native/o3e-core (C ABI + ctypes, sha2 only; determinism profile with overflow checks).

| Crate (cached version) | Licence | .crate size | Use in the reader core | Verdict |
|---|---|---|---|---|
| brotli-decompressor 5.0.3 | BSD-3-Clause/MIT | 197 KB | per-chunk brotli in packs (2.6), WASM + native | use |
| ruzstd 0.9.1 | MIT | 107 KB | pure-Rust zstd decode (if packs choose zstd: 8 % larger, faster decode) | candidate |
| zstd 0.13.5 / zstd-sys 2.1.3 | BSD-3 (+BSD-2) | 35 KB / 786 KB (C build) | generator side only | not in WASM |
| sha2 0.10.9 | MIT/Apache-2.0 | 29 KB | chunk + root digests (already in o3e-core) | use |
| crc32fast 1.5.5 | MIT/Apache-2.0 | 57 KB | container CRC | use |
| half 2.7.1 | MIT/Apache-2.0 | 61 KB | f16 uv packing | use |
| bytemuck 1.25.2 | Zlib/Apache/MIT | 54 KB | safe casts of packed buffers | use |
| libm 0.2.16 | MIT | (cached) | portable sin/cos/atan2/hypot (2.4) | use |
| glam 0.30.10 | MIT/Apache-2.0 | 774 KB | vector math (optional; scalar f64 code is enough) | optional |
| rayon 1.12.0 | MIT/Apache-2.0 | 183 KB | native helper only (tiles in parallel) | native only |
| libloading 0.9.0 | ISC | 34 KB | not needed (no DLL plan) | no |
| wasm-bindgen 0.2.129 / js-sys / web-sys 0.3.106 | MIT/Apache-2.0 | 71 / 114 / 683 KB | not needed with the raw C-like ABI (2.3) | no |
| wgpu 25.0.2 (+ wgpu-core/hal, naga 25.0.1) | MIT/Apache-2.0 | 190 + 292 + 371 + 718 KB | a standalone native viewer or test renderer only; not part of the core | later, optional |
| basis-universal 0.3.1 | (C++ sys crate; licence not read) | cached | GPU texture transcoding (later) | not evaluated |
| meshopt / meshoptimizer | - | NOT cached | not needed (own GEOM codec measured; codec v2 planned) | no |

Downloads needed for the owner to approve. Sizes are ESTIMATES; rustup and the package manager print exact sizes first:
1. `rustup target add wasm32-unknown-unknown` for 1.98.0: the rust-std component, about 20-40 MB download (ESTIMATE).
   **Required for P1.**
2. binaryen (`wasm-opt`): optional size and speed pass, about 10-50 MB (ESTIMATE). Not required.
3. mingw-w64 cross toolchain: only if a Windows helper build is made on this Linux machine (or build on a Windows
   machine), about 100-300 MB installed (ESTIMATE). Needed only at P4 for Windows players.
4. Nothing else. No wasm-bindgen, wasm-pack, nightly or rust-src: no threads (2.3).

## 6. Phased build plan with acceptance tests (effort = ESTIMATE in agent-days)
Measurement harness first, so every phase is judged on the same numbers.
- `?fly=<path>` scripted camera paths (street drive at 13.9 / 30 / 82 m/s along a recorded polyline; flight at 300 m,
  70 / 250 m/s).
- Per-frame log: frame ms, main-thread streaming ms, tiles late, uploads, long tasks (PerformanceObserver).
- An "oracle" run with every tile preloaded.
- Frame-difference: same path, streaming vs oracle, per frame, pixels > 24/255.
- Fail-first: an artificial 40 ms main-thread stall and a forced late tile must be flagged by the harness.

| Phase | Content | Acceptance (measurable, not weakened later) | Effort | Order / dependency |
|---|---|---|---|---|
| P0 | JS reader scheduling: prefetch at SSE > 12, hysteresis 24/16, motion-predicted ring, upload budget per frame, precompiled materials, LookMean-first textures, dithered cross-fade + heightfield morph, the harness above | Street 30 m/s and 82 m/s on Fells over 120 s: 0 frames > 33 ms; <= 0.1 % frames > 16.7 ms at 60 fps (on this machine); 0 long tasks > 50 ms; late-tile frames = 0 at 30 m/s, <= 0.5 % at 82 m/s; single-frame change at an LOD swap (fixed camera) <= 0.5 % pixels > 24 (fade spreads it over >= 12 frames); first pixels <= 150 ms warm; view complete <= 400 ms warm | 3-4 | now (no format change); needs the HOLD cleared for browser runs |
| P1 | Rust core skeleton: container + GEOM v1 decode + direct-to-GPU quantise/pack, native + WASM (raw ABI, SIMD), JS glue in the existing worker | Byte-identical decoded meshes to geom_decode.mjs on all 33 Fells objects (0 differences); identity check passes; LOCAL-MEASURED per-tile time WASM vs JS (go if >= 1.5x faster or equal speed with less code; else keep JS in the browser and Rust native for BeamNG); WASM size <= 300 KB brotli | 3-4 | needs download 1 |
| P2 | Codec v2 written once: Python encoder + Rust decoder (position-topology context + strip index code); integer direction vectors, no transcendentals in the reader | GEOM -30 % or better (instr4 estimate -30 to -45 %); identity as INSTR-4; cross-host bit-identity Rust native = WASM | 3-5 | after P1; replaces a JS v2 decoder that would otherwise be written and thrown away |
| P3 | INSTR-5 in budget order: **L1 parametric first** (BLDG prisms + heightfield), then the L0 skyline raster, then roads/ground looks, kerbs, roofs, markings | flight 250 m/s at 300 m: <= 0.4 MB/s L1+L0 (from 3.1 MB/s); first pixels cold <= 500 ms on a throttled 50 Mbit/s / 40 ms profile; identity per class as INSTR-3/4 | L1 4-6; L0 raster 2-3; others per instr4 7.1 | expanders written in Rust if P1 says go, else JS |
| P4 | LOD-native packs: L2a/L2b classes, per-chunk brotli, 1 km block packs, implicit tree + availability bits, COLL collision class | city index O(blocks), not O(tiles); one range per header; requests per street view <= today's; collision triangles equal to collision.o3col for Fells (count, area, max 1 mm) | 4-6 | before hosting (the owner gate); X-test CDN range caching |
| P5 | Facade port to Rust (1,102 JS lines) + instanced facade elements | facade identity as INSTR-3 (0 decision differences, detail <= 1e-3 m); GPU facades for Fells <= 40 MB (from 62.7); expansion per tile p95 <= 50 ms in WASM | 5-8 | after P1 go |
| P6 | BeamNG: experiments E-1..E-8 (BNE session), then the materializer (DAE LOD + Colmesh shapes, cache by root digest), the Lua streamer (or A-BNE integration) | E-8: Fells drive at 30 m/s and 82 m/s in game, 0 frames > 33 ms, p99 <= 16.7 ms at 60 fps; collision ready >= 6 s ahead; RSS flat after 500 tile create/delete cycles; package/cache check (I5) passes | experiments 1-2 game days; materializer 4-6; streamer 3-5 | after P4 (needs COLL); owner Q1 decides A vs A-BNE vs B |
| P7 | Generator calls the Rust expander (C ABI, existing ctypes pattern) so generator and reader triangles are one implementation | the generator's facade triangles via Rust == Python adapter output within the INSTR-2 tolerance; then the Python emitter is the oracle only | 4-6 | optional, after P5 |

Order relative to the current queue:
- P0 can run as soon as browser sessions are allowed.
- P1 needs download 1.
- Codec v2 moves into P2 (Rust), so no JS v2 decoder is written.
- INSTR-5 starts with L1 parametric (P3), not roads, because L1 dominates the driving AND flying budget (1.3).
- The hosting gate (100 % instruction files) needs P4's COLL only for BeamNG, not for the browser demo.

## 7. Owner questions (at most 3; default first)
1. **BeamNG host**:
   - (a) build the BeamNG reader as the reader core inside BeamNG.Earth's companion process (BNE streams our instruction
     files where they exist) (default; reuses the proven socket, streamer and collision look-ahead; needs the BNE
     session's agreement);
   - (b) our own Rust helper + Lua streamer (3.2 A);
   - (c) pure-Lua drop-in mod, no native code (slower, a third implementation of the expander).
2. **Download approval** for P1:
   - `rustup target add wasm32-unknown-unknown` (about 20-40 MB, ESTIMATE). Optional: binaryen wasm-opt (10-50 MB).
   - (a) approve the target only (default);
   - (b) approve both;
   - (c) not now: P0 and P3 continue in JS.
3. **Browser cache of expanded tiles**: the reader stores nothing today ("no storage").
   - (a) keep it that way and rely on the HTTP cache of the compressed objects (default);
   - (b) allow an origin-private (OPFS/IndexedDB) cache of expanded tiles for instant revisits (no personal data, but it
     is storage).

## 8. Residuals and limits
- No new measurement was taken. Every rate in section 1 is DEDUCED from LOCAL-MEASURED per-tile numbers taken on
  localhost under load 2-17, so they are not benchmarks. City density is assumed to be 0.3-0.6 of Fells.
- The WASM speed-up over V8 is unknown (P1 decides). The 2-4x figures anywhere here are ESTIMATE.
- BeamNG facts:
  - Game files read: daeExport.lua, meshPart.lua, heroRoadEditor/mesh.lua, terraform.lua, cdefGpuMesh.lua,
    NOTE_FOR_MODDERS.md (read only, nothing copied).
  - All in-game costs are BNE context or UNMEASURED.
  - The ProceduralMesh API is DEDUCED from shipped tool code, not from documentation.
- Cloudflare: the `_headers` capability is PUBLISHED. R2 header and range behaviour is HYPOTHESIS (instr3 6; R-028).
- The COLL class and the L0 skyline raster are new format proposals. They need their own invariant notes before
  implementation.

Sources read on the web (2026-12-15):
- https://developers.cloudflare.com/pages/configuration/headers/
- https://forum.beamng.tech/t/packing-shared-object-in-mod-for-ffi/190
- https://beamng.com/posts/962342/
- https://web.dev/blog/webgpu-supported-major-browsers
- https://github.com/gpuweb/gpuweb/wiki/Implementation-Status (via search summary)
- https://github.com/BeamNG/BeamNGpy (procedural.py: its ProceduralMesh classes are primitive shapes over the BeamNGpy
  socket, not arbitrary meshes)
- MDN COEP (via search summary)
