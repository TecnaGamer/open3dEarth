# RESEARCH REPORT: READER-2, independent review of the READER-1 "instant reader" design, and a revised plan

- Task: READER-2   Workstream: reader   Author model: claude-fable-5-2 (reviewer; READER-1 was another family)   Date: 2026-12-15
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION
- Read-only review. Nothing built, benchmarked, committed, downloaded or installed. Load average was 8 to 13 (other
  lanes), so only greps, file reads and two sub-second scripts (index/material counts) were run.
- "BNE docs" = the owner's BeamNG.Earth checkout next to this repo (MIT, version file 1.11.3-beta), docs only:
  docs/ARCHITECTURE.md, docs/STREAMING_RELIABILITY.md, docs/ARCHITECTURE_FOR_CONTRIBUTORS.md, docs/PLATFORM_STATUS.md and
  the header comment of native/earthfast/src/cdaez.rs. Its numbers are BNE's own in-game measurements. For us they are
  LOCAL-MEASURED BY BNE: real, but taken on BNE's shapes and on game versions of 2026-10/11, not on ours.
- Verdict on READER-1: **CHANGES-REQUIRED**. The direction is accepted (one Rust core, L1 parametric first, no
  SharedArrayBuffer, helper process for BeamNG). The BeamNG section, several budgets and three acceptance tests must
  change before anything is built on them.

## 1. Executive summary
1. READER-1's steady-state streaming arithmetic checks out (section 3.1). Its gaps are elsewhere: the first view, the
   textures, the boot chain and the BeamNG collision model.
2. **BeamNG, the largest miss.** BNE measured that static collision is ONE global tree, rebuilt only by
   `be:reloadCollision()`, blocking, at about 0.15 ms per 1,000 triangles for TSStatic. READER-1's rule (L2-density
   Colmesh ready 300 m ahead) puts about 390 k collidable triangles in the set, so each change costs about 58 ms
   (DEDUCED). Its own acceptance (0 frames > 33 ms) cannot pass. Collision has to be built at level load (or be a
   heightfield), and streamed tiles have to be render-only.
3. BNE docs already answer four of READER-1's eight experiments: DAE import is too slow (131 k triangles: 415 ms), cdae is
   needed from day one, `ffi.load` is denied, and ProceduralMesh cannot be render-only and hangs above about 32 k triangles.
4. Browser: textures are 55 % of the site bytes and are in no budget; the reader's memory budget does not count them.
   The cold first-pixels target (500 ms) and the P0 street-view target (400 ms) contradict the repo's own measurements.
5. Rust in WASM is unlikely to be the decisive browser win. The decisive win is moving per-vertex arithmetic into the
   vertex shader (instanced quads/boxes) and writing packed output directly. Rust is still right, for a different
   reason: one implementation for browser, BeamNG and generator. So the gate should be "WASM not slower than JS", not
   "1.5x faster".
6. `wasm32-unknown-unknown` is installed on stable 1.98.0 today, so READER-1's owner question 2 is moot.
7. Codec v2 should move from second to last: the parametric ports remove most of the bytes it would shrink.
8. READER-1's 1 km range packs with per-chunk brotli reverse an owner decision (one object per tile, native brotli).
   Keep the owner's decision; solve the index size with digests carried in the parent tile.

## 2. Requirements and invariants addressed
Owner goal (requirements/USER_DIRECTIVE_2026-12-14_baltimore_demo.md, 2026-12-15): instant build, LODs you do not
notice, BeamNG feels prebaked, Rust or faster tools where they win, instruction files as the only runtime source, the
generator makes them. Hosting gate: no hosting before instruction files replace 100 % of baked geometry.
READER-1 invariants R1 to R6 are kept. Changes proposed here:
- R1 (one source) must name the material/texture library and the expander rule tables, not only geometry (section 6.5).
- R4 (bounded main-thread work) must cover texture decode, shader compile, shadow passes and first-draw uploads.
- R5 (no pop) must be stated in time, not frames, and must cover the shadow pass.
- New R7: **no runtime collision rebuild while driving** (BeamNG).

## 3. Existing evidence: READER-1's numbers checked against the repo
### 3.1 Arithmetic that holds (re-derived here; DEDUCED from LOCAL-MEASURED inputs)
| Claim | Check |
|---|---|
| 156 KB per L2 tile | 2,709,152 / 25 = 108.4 KB; 1,144,092 / 24 = 47.7 KB. Holds |
| Switch distances 905 m and 113 m | d = err x 1,125 / (24 x 2 x tan 22.5 deg) = err x 56.6; build.py ERR = {0: 16, 1: 2, 2: 0}. Holds |
| 1.41 L2 tiles/s at 30 m/s; 0.22 MB/s | 6 x 30 / 128 = 1.41; x 156 KB = 0.22 MB/s. Holds |
| 0.13 to 0.83 cores at 30 m/s | 1.41 x (0.091 to 0.586 s). Holds as a bound (it adds the three stage maxima) |
| L1 0.31 MB/s at 30 m/s | 2.8 to 3.1 km x 30 m/s x 3.43 MB/km2 = 0.29 to 0.32. Holds |
| L0 0.81 MB/s at 250 m/s | implies an 18 km wide band = the 9,000 m far plane both sides. Holds |
| Prefetch leads 36 / 100 / 300 m | v x 1.2 s. Holds, given the 1.2 s (see 3.2 item 4) |
| facade_expand.mjs: 1,102 lines, 17 sin, 17 cos, 11 hypot | grep today. Holds |
| Crates in the offline cache | brotli-decompressor 5.0.3, ruzstd 0.9.1, sha2 0.10.9, crc32fast 1.5.5, half 2.7.1, bytemuck 1.25.2, libm 0.2.16 present. Holds |

### 3.2 Errors, unlabelled estimates and claims that need a measurement
1. **"wasm32-unknown-unknown is NOT installed" is wrong today.** `rustup target list --installed` lists it on stable
   1.98.0, and a nightly toolchain with rust-src is also present (LOCAL-MEASURED 2026-12-15). No download is needed for
   the Rust/WASM work. Also, the directive of 2026-12-14 ("after INSTR-1") already authorises tool downloads with source,
   size and licence stated. READER-1 owner question 2 should be dropped.
2. **Mixed area bases.** L2 "9.5 MB/km2" is per tile area (156 KB x 61 tiles). L1 "3.4 MB/km2" is per region area
   (0.375 km2). On the region basis L2 is 10.3 MB/km2, so every L2 rate is about 8 % low (DEDUCED). Small, but it should
   be one basis.
3. **The budget table covers only steady motion. The first view is missing.** Street 1 needs 8.45 MB over the network
   (LOCAL-MEASURED, instr4 6.3). At 50 Mbit/s that is 1.35 s of transfer alone, so "view complete <= 1.0 s cold" cannot
   pass (DEDUCED). At 10 Mbit/s it is 6.8 s.
4. **T_ready p50 0.3 s / p99 1.2 s** is an ESTIMATE with no distribution behind it. The only data are noisy single loads
   (street views complete in 0.8 to 1.3 s on localhost with 4 workers). It needs the harness.
5. **Cold first pixels <= 500 ms is unsupported.** reader.js fetches serially: HTML, scripts, latest.json, index.json,
   materials.json, then the worker module and its imports, then the first tile. That is about 10 to 12 round trips
   including connection setup, so 400 to 480 ms of latency at 40 ms RTT, plus 170 ms to transfer the 1.06 MB shell, plus
   script compile and WebGL start (DEDUCED from the code; ESTIMATE 0.6 to 0.8 s). The target needs the chain collapsed
   first (section 6.2).
6. **P0 acceptance "street view complete <= 400 ms warm" contradicts instr3 7.4.** Expansion dominates view-complete
   (0.58 to 0.87 s with four workers for one view), and P0 only changes scheduling. An acceptance that cannot pass will
   be weakened later, which AGENTS.md forbids. Fix the target or move it to the phase that cuts expansion.
7. **Absolute frame criteria on a shared machine.** "0 frames > 33 ms" on a PC at load 8 to 13 measures the other
   lanes. Criteria must be relative to the preloaded oracle run on the same path in the same session.
8. **"Fits 1 to 3 workers" holds on this machine only** (Ryzen 7 5800XT, 16 threads; LOCAL-MEASURED). The reader starts
   min(4, threads / 2) workers, split into fixed facade and geometry pools. A 4-thread laptop gets 1 + 1. At 82 m/s the
   two facade workers need 0.30 to 1.99 worker-seconds per second: saturated at the upper bound while geometry workers
   idle (DEDUCED from reader.js `facN`/`geoN`).
9. **Budgets assume a 1,125 px-high window.** SSE distance scales with window height. At 2,160 px the L2 load ring is
   about 9 x 9 tiles (246 MB of L2 GPU data) against 6 x 6 (109 MB) (DEDUCED).
10. **A full L1 tile was never measured.** Fells fills 36 % of its four L1 tiles (4 L0, 4 L1, 25 L2 nodes;
    LOCAL-MEASURED from index.json; largest L1 object 356 KB). A fully covered L1 tile at Fells density is about 0.9 MB
    and about 285 k triangles (DEDUCED). That is the largest single streaming unit, and one BufferGeometry cannot be
    split across READER-1's 4 MB-per-frame upload budget.
11. **Parametric L1 at 0.39 MB/km2 is understated.** Today's L1 carries road, pavement, kerb, quay and water material
    classes. Prisms plus a bare 2 m height grid drop them. A per-cell material raster must be added and measured
    (HYPOTHESIS: small, since HGRD already carries per-cell material on L0). Also a regular 2 m grid is 131 k triangles
    per 512 m tile, more than twice today's L1 density, unless the reader simplifies or draws it as a clipmap.
12. **"About 2 ms per new shape (BNE)" is applied to the wrong size.** BNE's 1.9 ms (3.6 to 4.7 ms textured) is for an
    8,704-triangle, 348 KB cdae. READER-1 applies it to one shape per 86 k-triangle L2 tile. If import cost is linear
    that is 19 to 45 ms per shape (HYPOTHESIS; linearity unmeasured). Shapes must be about 8 to 10 k triangles each.
13. **"Cross-fade over >= 12 frames"** is 83 ms at 144 Hz and 200 ms at 60 Hz. State it in time.
14. **The index does not scale, and the proposed fix misses the digests.** index.json is 21,181 B for 33 nodes, 642 B per
    node (LOCAL-MEASURED). About 14.5 k L2 tiles gives about 10 MB (DEDUCED). READER-1's "availability bits" fix the
    tree but not the 32-byte root digest per tile (464 KB for 14.5 k tiles) that fail-closed needs.
15. **Reader memory budget counts no textures.** 208 materials reference 163 colour (1,024 px), 161 normal (512 px), 162
    roughness (256 px) and 10 AO maps, 206 unique WebP files, 7.52 MB (LOCAL-MEASURED). A 1,024 px RGBA8 texture with
    mips is 5.6 MB on the GPU. All resident is about 0.5 GB (ESTIMATE from the unique-file count; 1.2 GB if no file were
    shared). `BUDGET` is 400 MB desktop and 150 MB mobile and counts geometry only.
16. Street 1 texture share: 8.45 MB net minus the 1.06 MB shell minus all 5.21 MB of site geometry leaves at least
    2.2 MB of textures in the first street view (DEDUCED lower bound). No READER-1 rate includes textures.

## 4. Candidate approaches

### 4.1 Browser expansion: where the arithmetic runs (task item d)
| Option | What changes | Evidence | Verdict |
|---|---|---|---|
| A. Optimised JS, direct packed output | Emit uint16/int8/f16 straight into the final buffers; no Float32 intermediate, no weld | Quantisation costs more than expansion today (98 vs 81 ms median, instr3 7.3), so about half the facade cost is removable in any language (DEDUCED). facade_expand.mjs has 89 allocation sites (`push`, `map`, `slice`, `new Float..`; grep) | Do first; language-independent |
| B. Rust in WASM, same algorithm | Port, SIMD128 for pack loops | PUBLISHED: a 2021 study of 30 PolyBench kernels found WASM faster on small inputs and slower than JS on more than half the programs at large inputs, and found JIT tier strongly affects JS but not WASM. No source found that measures this workload. HYPOTHESIS: 1 to 2x warm; larger gain cold, because the first tiles run before V8 has optimised the JS | Not the decisive win; adopt for one-implementation reasons if it is not slower |
| C. Instanced quads and boxes, vertex shader does the arithmetic | CPU emits one small record per quad or box; `drawElementsInstanced` builds corners | The expander emits "small per-element components (quads, boxes)" (instr3 4). A quantised quad is 80 B; a quad record (origin, two edge vectors, uv rectangle) is about 28 B; a box in the wall frame about 16 B for 10 triangles (ESTIMATE). Cuts GPU memory and CPU expansion together | Decisive if most facade triangles are rectangles (needs the count in 8.1) |
| D. WebGL2 transform feedback | GPU expands, CPU reads nothing back | Fixed output count per input vertex; layout is record-driven | Reject (agrees with READER-1) |
| E. WebGPU compute | Renderer change (three r147 is WebGL2) | Layout is branchy | Not before C |

READER-1 proposed template instancing (window templates, about 12 B per instance). That depends on how often identical
elements repeat, which nobody has counted. Option C here is primitive instancing: it does not need repetition, only
rectangles. INSTR-3 rejected instancing because a three.js instance costs a 64-byte matrix; that is true of
`InstancedMesh`, not of custom integer instance attributes.

**Recommendation (d).** Rust-in-WASM will probably not beat optimised JS by enough to matter in the browser for facade,
road and roof expansion on small tiles (HYPOTHESIS). Build the core in Rust anyway, because BeamNG needs it native and
the generator should call it, and ship it as WASM in the browser if it is at least 0.9x the speed of the JS on the
micro-benchmark. Do A and C regardless of language. The browser then mostly decodes records and fills instance
buffers, and the language question stops mattering for the largest class.

### 4.2 BeamNG host (task item c)
Facts from BNE docs (LOCAL-MEASURED BY BNE, in game, 2026-10-09 to 2026-11-14):
| Fact | Number | Effect on READER-1 |
|---|---|---|
| Static collision is one global tree, rebuilt only by `be:reloadCollision()`; the rebuild blocks the frame and scales with ALL collidable triangles; "there is no cheaper path" | ProceduralMesh 0.31 ms per 1 k triangles; TSStatic visible mesh about 0.15 ms per 1 k. Steam Deck: frame Lua 3 ms + 4 to 5 ms per MB of unique collision mesh, physics thread 2 ms + 0.2 ms per 1 k. BNE budget: about 100 k collidable triangles | Kills "Colmesh per L2 tile, ready 300 m ahead" |
| TSStatic from runtime DAE | 8,192 triangles 51 ms; 131 k triangles 415 ms, main thread; its collision appears only after a reload in a later frame | Kills "DAE now, cdae later"; E-2 and E-6 are answered |
| Server-written cdae | far tile import 1.9 ms (Collada 22 ms); textured 3.6 to 4.7 ms; 348 KB for 8,704 triangles; zstd-framed cdae loads (a road or building tile shrinks to 25 to 28 %) | cdae from day one; BNE has the writer |
| ProceduralMesh | 8,192 triangles 8.9 ms plus the same again for the Lua tables; a 32,768-triangle mesh hangs the game; `disableCollision()` does not remove it from physics; no render-only mode | Option B is not viable for L2 render tiles; E-4 is answered |
| Sandbox | `ffi.load` denied; `ffi.cast` is a stub; GE Lua reaches only localhost/LAN/beamng.com; localhost TCP about 700 MB/s | Option C is dead, not "last"; E-7 is answered. Any online stream needs a helper process |
| TerrainBlock | only ONE block collides; `setHeight` edits reach physics within 0.5 s with no collision reload; collision is exactly bilinear per cell; render can be disabled; re-import 1,024 px about 38 to 49 ms | A heightfield is the only hitch-free runtime collision path |
| BNE's own streaming | terrain-follow commit 45 to 49 ms, worst frame 59 to 63 ms; rebase 50 ms; burst deletes froze 200 to 625 ms until limited to 5 per second; rendering 850 textured tiles costs about 0.6 ms | Hosting inside BNE inherits these hitches |
| Scene positions are float32; BNE rebases at about 8 km | at 8 to 16 km from the origin a float32 step is 0.98 mm (DEDUCED) | A static Baltimore level (half-extent about 10 km, ESTIMATE) is borderline but plausible without rebasing |

Collision arithmetic for READER-1's rule (DEDUCED). Fells drivable and kerb classes: roads_surface 222,395 + kerbs
145,096 + soil 5,557 + waterfront 16,600 = 389,648 triangles, 15.6 k per L2 tile. "Collision within 300 m" is about
5 x 5 tiles, about 390 k triangles. One rebuild is about 58 ms at the TSStatic rate (121 ms at the ProceduralMesh rate),
on every ring change: every 4.3 s at 30 m/s, every 1.6 s at 82 m/s.

Options:
| Option | Runtime collision rebuilds | Fit to "prebaked feel" | Cost and risk |
|---|---|---|---|
| H1. Static Baltimore level, own thin helper + Lua streamer. The helper builds ALL collision from the instruction files before the level loads (decimated collision shapes, or one render-disabled TerrainBlock for ground plus building prisms). Streamed tiles are render-only cdae (`collisionType='None'`) of about 8 to 10 k triangles | none while driving (HYPOTHESIS until B-1) | best: the only runtime work is shape import, measured at 2 to 5 ms | a first-run build step (a loading screen); RAM of a city-size collision tree unmeasured (BNE: 37 M triangles build in 1.5 s); float32 at 10 km; a new streamer, but without collision scheduler, rebase or terrain follow |
| H2. Core inside BeamNG.Earth's companion (READER-1 default) | BNE's scheduler: about 20 to 30 ms per rebuild at 100 k triangles, plus terrain commits of 45 to 63 ms | proven and broad, but its measured hitches exceed the 33 ms goal | BNE's companion is Python with Rust kernels through pyo3 (earthfast links libpython) and is mid-port; protocol 4 is JSON frames; coupling to its release cycle and open stability items; it is the only existing answer for Maryland scale (floating origin) |
| H3. Region pre-expanded into a normal level and shipped | none | exactly prebaked | a second baked format is distributed: violates the owner's one-source rule unless built on the player's PC, which is H1 |
| H4. Pure Lua + ProceduralMesh | every mesh joins the rebuild | fails | BNE probes above |
| H5. Native DLL via `ffi.load` | n/a | n/a | denied by the sandbox |

**Recommendation (c).** Default H1 for the Baltimore demo, reusing BNE's code and rules rather than its process: the
cdae writer (server/cdae.py, earthfast cdaez.rs), the slot-name pool, DDS-only textures, deletes limited per second,
versioned file names. Keep the reader core a plain library crate so BNE can link it later; H2 becomes the Maryland
phase, where a floating origin is unavoidable. The decision should hinge on one experiment (B-1 in 8.3): if render-only
streaming over load-time collision holds the frame budget, BNE's collision scheduler, rebase and terrain follow are not
needed for a bounded city, and that is most of what hosting inside BNE would buy. If B-1 fails, switch to H2.
Counter-argument, stated fairly: BNE has already paid for many edge cases (reconnect leases, slot reuse, texture cooker
deadlock, delete bursts). A new streamer must use its docs and tests as a checklist, or it will rediscover them.

### 4.3 Delivery and index
| Option | Requests | Integrity | Owner decision | Verdict |
|---|---|---|---|---|
| D1. One immutable object per tile, whole-object brotli-11, native `Content-Encoding: br`; merge f/ and g/ into one; each parent object carries its children's root digests and an availability mask; the index holds only L0 roots | 1 per tile | chain of digests from the index down; zero extra requests | matches "one object per chunk with native brotli" | Recommend |
| D2. READER-1: 1 km range packs, per-chunk brotli, decoder shipped in WASM | 1 range per chunk plus 1 header range per pack | per-chunk digests in the pack table | reverses the owner decision; +0.5 % bytes (instr3 7.2) | Only if a CDN test shows per-object overhead hurts |

Notes. PUBLISHED: a single simple `Range` value is CORS-safelisted (Chromium 2021, Firefox 117); R2 range caching is
still untested here (R-028). PUBLISHED: brotli in `DecompressionStream` landed in Firefox 147; Chrome 157 lacks it
(LOCAL-MEASURED, instr3). So D2 needs a shipped decoder and D1 needs none.

## 5. Comparative evaluation: what "you do not notice it loading" needs that READER-1 missed (task item b)
Hitch sources found by reading compiler/web/static/reader.js (LOCAL-MEASURED as code facts; costs are ESTIMATE):
| # | Source | Where | Fix |
|---|---|---|---|
| 1 | GPU buffers upload on FIRST DRAW, not at "ready". A prefetched tile still hitches on the frame it becomes visible | three.js uploads lazily; `load()` adds meshes with `visible=false` | a "warm" queue that draws N MB of new meshes per frame into a 1 px scissor before they are needed |
| 2 | Texture decode and mip generation on the main thread at first use | `THREE.TextureLoader` (image element) | decode with `createImageBitmap` off-thread; `renderer.initTexture` at most one per frame; later GPU-compressed textures |
| 3 | Shader programs compile synchronously on first use of each material variant | three r147; the fade patch adds variants | warm every variant under the first L0 frame. PUBLISHED: `compileAsync` was merged into three.js on 2023-10-14, after r147, and `KHR_parallel_shader_compile` is Chrome/Edge only. Needs a three.js upgrade decision |
| 4 | The shadow map is re-rendered whenever the camera moves, so every moving frame draws the scene twice | `ctl 'change'` sets `shadowDirty`; all meshes cast | stable texel-snapped shadow, updated every k frames or on a draw budget |
| 5 | `select()` allocates arrays and closures every frame and scans all nodes on every visibility change and eviction | lines 167 to 187 | allocation-free traversal; implicit tree; needed anyway at 14.5 k tiles |
| 6 | Eviction removes prefetched tiles first: it sorts invisible tiles by `used`, and a never-shown tile has its load time | lines 154, 186 | protect tiles inside the load ring; evict by distance from the predicted path |
| 7 | No request cancellation: a tile requested and then left behind still downloads and expands | `load()` | `AbortController`; drop queued worker jobs; matters most in flight |
| 8 | Workers start lazily at the first tile, and each fetches the tables; pools are fixed per class | `facInit`/`geoInit` inside the first load | start workers and fetch tables at t = 0, in parallel with the index; one shared pool |
| 9 | `MAX_INFLIGHT = 6` counts a tile until it is expanded, and was sized for HTTP/1.1 | line 9 | separate network and expansion concurrency; fetch priority hints |
| 10 | Up to 208 materials x tiles gives about 90 meshes per L2 tile (1,790 facade meshes over 24 tiles, 461 geometry meshes over 33 objects) | draw calls 434 on Street 1 | texture arrays with a per-vertex layer, or fewer material classes at distance; pairs with option C |

Design gaps beyond the code:
- **The L1 to L2 step is a content change, not only a geometry change.** At 113 m, flat mean-colour walls become walls
  with windows. A dither fade hides the frame of the swap, not the change. Because facades are records, the same FACD
  record can be expanded at reduced detail (windows as flat quads, no sills or frames) for a mid ring, or drawn as a
  procedural wall pattern on the prism. This is what "LOD-native" should mean for parametric classes: one record set,
  several expansion levels. READER-1 only splits chunk classes (L2a/L2b). HYPOTHESIS: a reduced expansion has about
  5 to 10x fewer triangles; needs a count.
- **Heightfield pyramid.** Store L1 heights as residuals against the upsampled L0 grid. That gives fewer bytes, exact
  morph targets and one draw call as a clipmap (HYPOTHESIS; not measured). L2 ground stays a TIN with kerb breaklines
  (instr4 0), so L1 to L2 ground is a fade, not a morph.
- **Persistent cache.** Agree with READER-1's default (none beyond the HTTP cache), with a reason: an expanded tile is
  about 3 MB, so reading it from OPFS is not clearly faster than re-expanding once expansion is under 20 ms, and it adds
  quota, eviction and a storage statement to a reader that promises none. Use immutable build-id paths with long
  `Cache-Control`. The expanded-shape cache belongs to BeamNG only.
- **Texture budget.** Needs its own stream: low mips first, then full; a VRAM budget; and an owner decision on
  GPU-compressed textures (question 3).
- **Collision in BeamNG:** section 4.2. Collision is one-sided (BNE probe), so the generator must check winding of every
  drivable triangle.
- **Scheduler ownership.** READER-1 puts the scheduler and LOD selection in the core. Keep only the pure selection
  function there. I/O policy differs per host (HTTP and frustum in the browser; disk and the car's path in BeamNG).

## 6. Failure modes and limitations
1. Three implementations of facade expansion will exist during the transition (Python adapter, JS, Rust). Each rule
   change costs three edits. The plan must retire them in a fixed order (JS when WASM ships, Python at phase R7).
2. The workspace release profile has `overflow-checks = true` (native/Cargo.toml, determinism contract). That slows
   integer decode loops and can block vectorisation (HYPOTHESIS). The benchmark must use this profile.
3. A static BeamNG level with load-time collision moves cost into a first-run build and a loading screen. A prebaked
   map has a loading screen too, but the build time and disk size are unmeasured.
4. Kerbs in a heightfield become ramps (instr1: p99 142 mm at 1 m). If kerb feel matters, kerbs need decimated collision
   ribbons in the static set.
5. Everything from BNE docs is version-coupled (BNE's own list: "undocumented engine behaviour that may change with game
   updates"). The game is 0.40.6 today; BNE's probes date from 2026-10/11.
6. This review measured nothing new in a browser or in the game.

### 6.5 One-source end state: critique (task item e)
- **The material library is a second runtime source by bytes** (7.52 of 13.78 MB). R1 says only "materials
  references". State it: the library is a content-addressed part of the instruction set, pinned by digest; a BeamNG DDS
  copy is a derived cache.
- **The expander tables and rule versions are runtime inputs too** (facade_tables.json, sha256-pinned in the index).
  Old instruction sets need old rules. Either the reader keeps every rule version, or the instruction set names the
  digest of the core that expands it. Decide before the first public set.
- **The generator's authority is still the baked chain.** Instruction objects are made by wrapping the adapter and
  checked against its DAE output. That is correct today, but the end state needs READER-1's P7 (the generator calls the
  core). P7 is marked optional; it is required, or two rule implementations stay in lockstep for ever.
- **READER-1's COLL class is stored triangles next to visual triangles of the same road.** Two representations can
  disagree. Prefer "collision = class X expanded at collision detail" where the class is parametric, and add a build
  check: max distance between visual and collision surface on drivable classes <= 20 mm (ESTIMATE; set before measuring).
- **Bit-for-bit re-derivable caches are stronger than needed.** A cache that never leaves the machine needs a valid key,
  not cross-OS bit identity. Keep bit identity as a test property of the core.
- **H3 temptation.** A pre-materialised BeamNG cache offered for download would be a second baked format. Write the rule
  down now.
- Agreed: GLB path removal order, `scan_site` refusing `.glb`, and the INSTR-4 owner question (does GEOM count toward the
  gate) staying open.

## 7. Cross-system dependencies
- INSTR-5 owns the class formats. This plan changes its order (L1 and L0 first, as READER-1 said) and asks that new
  expanders be written once, in the core.
- Codec v2 depends on which classes remain stored after INSTR-5 (section 9).
- BeamNG experiments belong to the BeamNG.Earth session and need the game: they do not depend on browser work and can
  start now.
- Hosting stays gated by the owner; D1 against D2 must be settled before any CDN test.
- compiler/web/city (chunks.stitch) must pass instruction objects before any city-scale number is real.

## 8. Recommended experiments and acceptance criteria (set before running)
### 8.1 Rectangle and repetition count (decides option C; offline, under 5 s)
One node script over the 24 published facade objects, using the existing expander. Count per tile: triangles that pair
into planar rectangles; triangles that belong to axis-aligned boxes in the wall frame; distinct (width, height, depth)
element shapes. Decision: C goes ahead if at least 80 % of facade triangles are rectangle pairs. Template instancing is
worth adding only if the 20 most frequent shapes cover at least 50 % of elements.

### 8.2 Micro-benchmark: Rust-in-WASM against JS (decides the gate in 4.1; spec only, not run)
- Kernels, each with JS (typed arrays, no allocation in the loop) and Rust (`#![no_std]`-style loops, raw C ABI):
  - K1 stream decode: uvarint, zigzag, delta, 2-D prefix sum over one tile's integers;
  - K2 pack: f64 positions, normals and uvs to uint16 x4, int8 x4, f16 x2 interleaved;
  - K3 box emitter: N integer records (origin, size, integer direction vector, material) to 10 triangles each in the
    packed layout. This is the proxy for facade, kerb and roof-element expansion.
- Input: fixed LCG seed, sized to one L2 tile (86 k triangles, about 3 MB out). Output hash must be equal in all
  variants, or the run is void.
- Variants: JS; WASM scalar; WASM `+simd128`; each WASM with the workspace profile (overflow checks on) and with checks off.
- Timing: cold = first call in a fresh worker or process, including module compile and instantiate; warm = median of 30,
  with JS and WASM runs interleaved in pairs so machine load cancels in the ratio. Report ratios, not milliseconds.
- Where: node first (proxy; its V8 is older than Chrome 157's), then Chrome and Firefox when browser runs are allowed.
  Whole run under 5 s, under `nice`, one process.
- Fail-first: a deliberately wrong rounding in one variant must change the hash.
- Decision: ship WASM in the browser if the warm ratio on K3 is >= 0.9 and the cold first-tile time is not worse.
  Otherwise keep JS in the browser, differentially tested against the native core. Report the cost of overflow checks.
- Files: native/o3e-bench/ (Cargo.toml, src/lib.rs), compiler/instr/js/bench_kernels.mjs, compiler/instr/js/bench_run.mjs.
  No crates. A good Codex task.

### 8.3 BeamNG experiments (BeamNG.Earth session; replace READER-1 E-1 to E-8)
Already answered by BNE docs, re-probe only after a game update: E-4, E-6, E-7, most of E-2.
| Id | Question | Method | Decision |
|---|---|---|---|
| B-1 | Does adding or deleting a render-only cdae TSStatic (`collisionType='None'`, 8 to 10 k triangles, our materials) ever trigger a collision rebuild or a frame over budget? | static level, collision loaded once; 500 create/delete cycles at one per frame; oracle run with no streaming on the same path | H1 if added frame time p99 <= 3 ms and no frame over 33 ms beyond the oracle; else H2 |
| B-2 | Load-time cost and RAM of the static collision set | load 1, 4, 16 and 64 M collision triangles as shapes of 1 km blocks | sets the collision triangle budget per km2 and whether the whole city or a district loads |
| B-3 | cdae import cost against triangle count and material count | 2, 8, 32, 86 k triangles; 1, 10, 90 materials | sets shape granularity (checks the linearity assumed in 3.2 item 12) |
| B-4 | One large render-disabled TerrainBlock as city ground collision | 8,192 px at 2 m: load time, RAM, collision across the full extent | heightfield ground or triangle ground |
| B-5 | Float32 precision 10 km from the origin with no rebase | park and drive at the level edge; camera and wheel jitter | static level for all of Baltimore, or a district |
| B-6 | Kerb feel: heightfield ramp against decimated kerb ribbon | same street, both, one driver | COLL design for kerbs |
Each records game version, OS and GPU, and includes a control that must show a hitch (a 131 k-triangle DAE).

### 8.4 Browser acceptance, restated (relative to the preloaded oracle run on the same path, same session)
- Streaming run against oracle run, per path (13.9, 30, 82 m/s street; 70 and 250 m/s flight at 300 m): p99 frame time
  no more than 2 ms above the oracle's; no frame more than 16 ms above the oracle's worst; main-thread streaming work
  p99 <= 2 ms; frames showing a tile coarser than the oracle: 0 at 30 m/s, <= 0.5 % at 82 m/s.
- LOD swap: no single frame changes more than 0.5 % of pixels by more than 24/255; fade lasts >= 250 ms; shadows fade too.
- First view, throttled 50 Mbit/s and 40 ms RTT, cold: first pixels and view-complete are MEASURED first, then the
  target is set at the measured value after the boot-chain fix, never below what the byte count allows (3.2 items 3, 5).
- Fail-first: a 40 ms stall and a forced late tile must be flagged (as READER-1).

## 9. Recommendations: revised phased plan (task item f)
Order changes against READER-1: measure before porting; INSTR-5 classes are written once in the core; codec v2 goes
last; BeamNG experiments start now; the generator-on-core phase is required.
| Phase | Content | Acceptance | Who |
|---|---|---|---|
| R0 | Harness (`?fly=`, oracle-relative metrics, fail-first); experiments 8.1 and 8.2; BeamNG B-1 to B-6 in parallel | harness flags both injected faults; both decisions recorded | Codex implements harness and benchmark from 8.2 and 8.4; BNE session runs B-x; Opus or Fable reviews |
| R1 | JS reader, no format change: section 5 table items 1 to 9; boot chain collapsed (preload, one bundled worker module, workers at t = 0); time-based fade | 8.4 on Fells at 13.9 and 30 m/s; 82 m/s reported, not gated | Fable designs the fade and warm queue (three.js internals, visual); Codex can implement items 5 to 9 |
| R2 | Core crate skeleton + **INSTR-5a: L1 parametric (prisms, heightfield residual pyramid, material raster) and L0 skyline raster**, expanders written once in Rust (or JS if 8.2 says no) | identity against the generator per class as INSTR-4; flight 250 m/s: L1 + L0 <= 0.4 MB/s; full L1 tile measured (3.2 item 10); native = WASM bit-identical | Opus or Fable writes the two invariant notes (formats, top triangulation rule); Codex implements the crate |
| R3 | Delivery D1: one object per tile, parent-carried digests, implicit tree, f/ + g/ merged; texture stream and VRAM budget | index size independent of tile count; 1 request per tile; fail-closed tests as INSTR-3/4; texture VRAM within a stated budget | Opus or Fable designs (format, integrity chain); Codex implements writer and reader |
| R4 | INSTR-5b in byte order: road look rules (uv and normals from rules), kerbs as ribbons, markings, roofs; output as instance records where 8.1 allows | per-class identity; L2 non-facade bytes down as instr4 7.1 predicts; hosting gate re-evaluated with the owner | Opus or Fable per-class design notes; Codex ports (road.py, us_markings rules) against the identity checks |
| R5 | Facades: direct packed output, then Rust port, then instanced quads/boxes and the reduced-detail mid ring | identity as INSTR-3; facade GPU for Fells <= 25 MB (from 62.7) if 8.1 passes; expansion p95 per tile <= 50 ms | Codex ports the 1,102 lines against the oracle; Fable designs the shader and mid ring |
| R6 | BeamNG per B-1: collision design note (R7 invariant), materializer (cdae, DDS), Lua streamer or H2 integration | B-1 thresholds on a Fells drive at 30 and 82 m/s; collision/visual distance check; cache key and refusal tests | Opus or Fable design; Codex for the cdae writer port and helper; BNE session for game runs |
| R7 | Generator calls the core (C ABI, ctypes as o3e-core) | generator output through the core equals the Python emitter within INSTR-2 tolerance; Python emitter retired to oracle | Codex, class by class |
| R8 | Codec v2, only for classes still stored after R4 (ground TIN, roofs until ported) | -30 % on those streams; identity as INSTR-4 | Codex |

Why codec v2 is last (DEDUCED from instr4 6.2 and 7.1): GEOM is 4.06 MB for Fells. INSTR-5 removes L1 (1.29 MB), kerbs
(0.85), markings (0.13) and the uv and normal streams of roads and ground (about half of 1.02 MB). What remains stored
is about 0.5 MB of ground TIN plus roofs (0.54 MB) until they are ported. A 30 to 45 % gain on that is 0.3 to 0.5 MB,
against 0.9 to 1.6 MB if it ran first on streams that are about to disappear.

Rust core, exact proposal (R2; a Codex task once the invariant notes exist):
- New workspace member `native/o3e-reader`, `crate-type = ["rlib", "cdylib"]`, added to `members` in native/Cargo.toml.
- Crates, all in the offline cache, pinned with `=`: sha2 0.10.9 (as o3e-core), crc32fast 1.5.5, libm 0.2.16,
  half 2.7.1, bytemuck 1.25.2. Native helper binary only: brotli-decompressor 5.0.3, rayon 1.12.0. Not used:
  wasm-bindgen, glam, ruzstd, wgpu.
- Files: src/lib.rs; src/container.rs (port of js/o3i_read.mjs); src/streams.rs (varint, zigzag, stream sets);
  src/hgrd.rs (port of js/geom_l0.mjs); src/prism.rs; src/heightfield.rs; src/pack.rs (the js/facade_quant.mjs layout,
  written directly); src/abi.rs (`alloc`, `free`, `decode_tile`, `out_ptr`, `out_len`; panics caught at the edge);
  tests/identity.rs (vectors written by the Python encoders); compiler/instr/js/core_glue.mjs and core_worker.mjs.
- The WASM module is compiled once and handed to each worker.

## 10. Unresolved questions, top risks and owner questions (task item g)
Top 3 risks:
1. **BeamNG collision.** If streamed colliders are required, measured rebuild costs (20 to 60 ms and more) rule out a
   prebaked feel. The plan depends on B-1 and B-2, which are unmeasured for our shapes and for game 0.40.6.
2. **Triple implementation and the hosting gate.** Facade rules live in Python, JS and soon Rust; every INSTR-5 class
   adds a port; the owner's hosting gate waits on all of it. Schedule and identity drift are the exposure.
3. **Unbudgeted first view.** Textures (55 % of bytes, about 0.5 GB of VRAM if all resident), the serial boot chain and
   synchronous shader compiles can make the reader feel slow on a real network and a normal PC even when steady
   streaming is perfect. Nothing here has been measured off localhost.

Owner questions (recommended default first):
1. **BeamNG first target.** (a) A static Baltimore level: our helper builds all collision from the instruction files
   before the level loads (a loading step), then only visuals stream; reuses BeamNG.Earth code, not its process
   (default, subject to experiment B-1). (b) Put the core inside BeamNG.Earth now: gets the floating origin needed for
   Maryland, inherits its measured 45 to 63 ms terrain hitches. (c) Pure-Lua drop-in mod: not viable at this detail per
   BeamNG.Earth's own probes.
2. **Delivery format.** (a) Keep your earlier decision: one object per tile with native brotli, digests carried by the
   parent tile (default). (b) READER-1's 1 km range packs with per-chunk brotli and a shipped decoder.
3. **Textures.** (a) Allow re-encoding the texture library to GPU-compressed files after a measured trial on Fells:
   about a quarter of the video memory and no decode hitches, slightly different pixels, one encoder tool download with
   source, size and licence shown first (default). (b) Keep WebP and only move decoding off the main thread.
Not asked, because settled: the wasm32 target (installed); the browser cache of expanded tiles (keep none).

Other open points: Chrome's status for brotli in `DecompressionStream` (not found today); linearity of cdae import cost;
real city density against the assumed 0.3 to 0.6 of Fells; whether three.js is upgraded past r147.

## 11. Primary-source references
Repo (read 2026-12-15): research/places/reader1/DESIGN_NOTES.md; handoffs/READER-1-final.md;
research/places/instr1/DESIGN.md; research/places/instr3/DESIGN_NOTES.md; research/places/instr4/DESIGN_NOTES.md;
handoffs/INSTR-4-final.md; compiler/web/static/reader.js; compiler/web/build.py (ERR, tile sizes, map sizes);
compiler/instr/js/*; native/Cargo.toml; requirements/source/worldgen-hard-list-1202.md;
requirements/USER_DIRECTIVE_2026-12-14_baltimore_demo.md; `<data>/instr4/site_all` index.json and materials.json.
BeamNG.Earth checkout (MIT, the owner's; docs only, nothing copied or edited): files listed in the header.
Web (read 2026-12-15 through search summaries, not the full pages; treat as PUBLISHED with that limit):
- https://bugzilla.mozilla.org/show_bug.cgi?id=1921583 and
  https://caniuse.com/mdn-api_decompressionstream_decompressionstream_brotli (brotli in DecompressionStream, Firefox 147)
- https://github.com/mrdoob/three.js/pull/19752 (compileAsync, merged 2023-10-14);
  https://developer.mozilla.org/docs/Web/API/KHR_parallel_shader_compile (limited availability)
- https://par.nsf.gov/servlets/purl/10312863 (WASM against JS on PolyBenchC, input-size and JIT findings)
- https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Range and https://bugzilla.mozilla.org/show_bug.cgi?id=1733981
  (single-range `Range` is CORS-safelisted; Firefox 117); https://groups.google.com/a/chromium.org/g/blink-dev/c/0f1zQ4hjoyQ
Stated from memory and NOT re-read today (HYPOTHESIS until checked): WebGL2 instanced drawing is core; fetch priority
hints and `createImageBitmap` in workers are available in current Chrome, Firefox and Safari; a compiled
`WebAssembly.Module` can be posted to workers.
