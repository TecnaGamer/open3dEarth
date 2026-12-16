# R0-hitch: browser reader streaming, harness and hitch fixes

- Task: R0-hitch   Role: implementer   Date: 2026-12-15   Nothing committed.
- Inputs: research/places/reader2/REVIEW.md 5 (hitch sources 1-10), 8.4 (acceptance), 9 (R0..R2);
  research/places/reader1/DESIGN_NOTES.md 6; handoffs/INSTR-5-final.md, INSTR-5b-final.md, research/places/instr5/VERIFY.txt.
- Labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS.

## 1. Design note (written before measuring)
### 1.1 Invariants
- H1. Measurement is relative: every streaming run is judged against an oracle run (every tile on the path loaded and drawn
  once before the run) of the same path, same flags, same session (REVIEW 3.2 item 7).
- H2. A pose is a pure function of (path, arc length). Arc length = speed x seconds since the run started. No randomness, no
  dependence on frame rate: two runs see the same camera at the same time.
- H3. "Late" is defined against the ideal selection: the reader's own selection rule evaluated with every tile ready. A
  frame is late if an ideal tile is neither shown nor covered by a shown descendant (a coarser tile or a hole).
- H4. Default behaviour is unchanged: every hitch fix sits behind `?fix=<n,...>` (`?fix=all`); the old code paths stay.
  Only real bugs are fixed unconditionally (1.4).
- H5. One owner per mechanism: the frame callback owns per-frame budgets (warm uploads, texture uploads, shader warm-up,
  cancellation, eviction); the selection owns visibility; the worker owns decoding; the harness only reads state, except
  for the two injected faults.

### 1.2 Harness (compiler/web/static/fly.js + reader.js section "fly")
- `?fly=street|flight&speed=<m/s>&flymode=oracle|stream[&dur=s][&inject=stall@s,late@s][&pop=1]`.
- Paths: `street` = the Fells route lane (Eastern Avenue -> Broadway -> Thames Street; route.json of the web5 build, the
  same route as the index's Street 1..10 cameras), resampled every 4 m, 940 m; eye 1.7 m above the lane, looking at the
  lane 40 m ahead. `flight` = closed 500 x 2,800 m loop at 300 m over the site, looking at the ground 400 m ahead; runs
  `dur` seconds (default 40).
- Phases: boot (start pose until the start view is complete: no wanted tile, nothing in flight, textures, warm queue and
  shader warm-up idle) -> oracle only: prep (load every tile the ideal selection visits at 1 m (street) / 5 m (flight) steps
  along the path, then draw them all once with frustum culling off and a shadow pass, wait for textures, draw again) ->
  settle (1 s) -> run -> end (optional pop replay) -> `window.__flyResult`.
- Per frame: `dt` (rAF interval), `work` (frame callback main-thread time, harness time subtracted), `sw` (streaming work
  outside the frame callback: building meshes from worker results), `sin` (streaming work inside it), `late`, draw calls.
- Pop: every recorded LOD swap (up to 60) is replayed after the run at its camera: old tile set, then new tile set, each
  with its own shadow pass; share of pixels whose largest channel change exceeds 24/255 on a 1/4-scale readback.
- Fail-first: `inject=stall@t` busy-waits 40 ms inside the frame callback once; `inject=late@t` holds the finest nearest
  shown tile back for 1 s. fly.js `flags()` must flag both; `analyse()` must fail them (tests: test_reader0_fly.py).
- Tooling: research/places/r0/tools/{make_site.sh, r0_serve.py (serve.py + result sink), suite.html (one reader page per
  run in a same-origin iframe), gen_plans.py}.

### 1.3 Fixes (REVIEW 5 numbering; order of expected benefit)
| # | Flag | Mechanism | What it replaces |
|---|---|---|---|
| 6 | fix=6 | evict only tiles not wanted and not visited this frame, farthest first from camera + 1.5 s x velocity | least-recently-shown first (a prefetched or waiting child goes first) |
| 1 | fix=1 | loaded tile -> state `warm`; each frame up to 4 MB of its meshes are drawn through a 1 px scissor (uploads buffers, textures, programs); `ready` only when all are drawn | upload on the first visible frame |
| 4 | fix=4 | shadow box snapped to whole texels (size to quarter octaves); refreshed at most every 4 moving frames, at once when still | shadow pass on every moving frame |
| 5 | fix=5 | `select5`: reused arrays, child links resolved once, no closures, change found from the previous shown list, status text only on change | arrays/closures per frame, scan of all nodes on change |
| 7 | fix=7 | AbortController per request; a request unwanted for 20 frames is aborted, a queued/running worker job cancelled (`{type:"cancel"}`) | every request runs to the end |
| 8 | fix=8 | materials.json and the tile workers start with index.json; first tile requests before the materials arrive; `warmfac` when the first view needs facades | serial chain, workers at the first tile |
| 9 | fix=9 | network limit 6, total 24; fetched objects queue for a free worker, coarsest then nearest first; fetch priority high for the first 2 per frame | one limit of 6 counted until expanded, jobs FIFO per worker |
| 3 | fix=3 | dummy mesh per material compiled against a scene with the same lights/fog/environment, 8 ms per frame from boot; one shadow pass for depth programs | compile on first use |
| 2 | fix=2 | fetch -> blob -> createImageBitmap (flipY in the decoder), at most 3 ms of `initTexture` per frame | image element decode at first draw |
| 10 | none | measured only (draw calls per frame); plan in section 5 | |

### 1.4 Bug fixes (always on)
- Eviction/reload of format-2 tiles: `load()` stored the loaded three object in `n.obj`, which is also the name of the
  index's object block. After eviction a tile could not load again (took the format-1 path), and as soon as memory passed
  the budget, `select()` tried `evict()` on a never-loaded node (`n.obj` = the index block, `.visible` undefined) and threw
  on `.traverse` (DEDUCED from the code; never hit on Fells because the 400 MB budget is not reached). Now `n.ob` is the
  index block, `n.obj` only the three object.
- `S.netBytes` counted every worker's module imports once per worker (INSTR-5b). Now each URL counts once, again only if
  it came over the wire (transferSize > 0).
- tile_worker.mjs loads the facade decoders and tables on the first facade chunk (INSTR-5b: about 97 KB and 5 requests
  on L0/L1-only views). `?lazyfac=0` restores eager loading.

### 1.5 Failure cases considered
Cancelled job answering later (ignored: its wait entry is gone; busy count decremented at cancel); cancel during fetch,
during worker wait, during queue wait; evicted tile in the warm queue (skipped by state); held tile during eviction
(protected under #6); texture decode failure (error shown, counter released); worker module URL differing from the
speculative one under #8 (pre-spawned workers terminated, the index's URL used); materials path differing (refetched);
oracle preload missing a tile between samples (shows as oracle late frames, reported); machine noise (oracle runs
alternate with streaming runs; load average recorded).

## 2. Results (LOCAL-MEASURED 2026-12-15, 6:18-6:59 PM EST GPU window; raw per-frame data <data>/r0/results_h, compact
## analyses research/places/r0/results/)
### 2.1 Setup and method change
- claude-in-chrome was tried first (3:10-3:30 PM EST): valid only while its window is uncovered. On this Wayland desktop a
  covered Chrome window gets no frame callbacks; rAF falls to about 1 Hz (dt 1,007 ms) while visibilityState stays
  'visible', so oracle and fail-first runs were invalid. One valid extension run (street 30 m/s, 6 s, 145 Hz monitor):
  streaming dt p50/p99/max 7.0/7.1/20.9 ms.
- All numbers below: ONE headless Chromium 157, `--enable-gpu` (ANGLE GLES 3.2 on the RX 7900 XTX, KHR_parallel_shader_compile
  exposed), nice 19, rAF 60 Hz (BeginFrame-paced, so a long frame shows as dt 33.3/50/.../166.7 ms), fly viewport 2229 x 984
  CSS at DPR 1.15 (canvas 2563 x 1131); shots in a 2226 x 1125 CSS iframe (canvas 2559 x 1293 = INSTR-5b). Data: a private
  copy of the INSTR-5 site (build 5b04c17b6c86582b, see 2.7) with this checkout's reader files. Load average 2 to 5; a site rebuild
  (nice 19) overlapped the first 2 min; oracle and streaming runs alternate, so both see the same load. No run needed a
  hidden-phase rerun.
- GPU rule: busy check every 20 s; it stopped the drive once (6:37 PM EST) on a false positive (a `pgrep` command whose
  arguments named run_series; no series ran); resumed after a manual check, remaining plan entries only.

### 2.2 Fail-first (street 30 m/s, 8 s, oracle) - the harness flags both injected faults
| Run | dt p99 / max ms | work max ms | flags |
|---|---|---|---|
| clean | 16.8 / 16.8 | 14.4 | none, 0 late frames |
| inject stall@3 s | 16.8 / 33.3 | 42.0 | stall at frame 181 (dt 33.3 > oracle worst 16.8 + 16) |
| inject late@3 s | 16.8 / 16.8 | 13.7 | 61 late frames (tile 2_1_1 held 1 s) |
| streaming, both | 16.8 / 66.5 | 64.6 | stall frames 181, 301, 302; 78 late frames |
Headless SwiftShader test (compiler/tests/test_reader0_fly.py HeadlessFly) checks the same in CI form.

### 2.3 Headline: no fixes vs ?fix=all (oracle dt p50/p99/max = 16.7/16.8/16.8 ms on every path, 0 oracle late frames)
| Path | Fixes | stream dt p50/p99/max | frames > oracle worst + 16 | work p99/max | late frames (share) | swap pop max % (oracle) |
|---|---|---|---|---|---|---|
| street 13.9 m/s (68 s) | none | 16.7/16.8/**150.0** | 4 | 5.2/152.4 | 53 (1.3 %) | 0.73 (0.63) |
| | all | 16.7/16.8/**16.8** | 0 | 5.3/18.9 | 62 (1.5 %) | 0.73 |
| street 30 m/s (31 s) | none | 16.7/16.8/**133.3** | 3 | 5.0/141.8 | 57 (3.1 %) | 0.92 (0.64) |
| | all | 16.7/16.8/**16.8** | 0 | 8.0/19.2 | 72 (3.8 %) | 0.94 |
| street 82 m/s (11.5 s) | none | 16.7/16.8/**150.0** | 3 | 5.2/151.1 | 52 (7.7 %) | 1.47 (0.64) |
| | all | 16.7/16.8/**16.8** | 0 | 8.1/17.4 | 62 (9.0 %) | 1.63 |
| flight 70 m/s (40 s) | none | 16.7/16.8/16.8 | 0 | 0.4/3.3 | 18 (0.75 %) | 0.47 (0.48) |
| | all | 16.7/16.8/16.8 | 0 | 0.4/3.0 | 17 (0.71 %) | 0.50 |
| flight 250 m/s (40 s) | none | 16.7/16.8/16.8 | 0 | 0.4/3.1 | 16 (0.67 %) | 0.51 (0.48) |
| | all | 16.7/16.8/16.8 | 0 | 0.4/2.9 | 17 (0.71 %) | 0.51 |
REVIEW 8.4 verdict: p99 <= oracle + 2 ms PASSES everywhere (also without fixes: the hitches are 3-4 frames per run, under
1 %); "no frame > oracle worst + 16 ms" FAILS without fixes on every street path and PASSES with all fixes; main-thread
streaming work p99 <= 2 ms FAILS with all fixes on the street (sw + in-frame streaming work p99 4.1 ms at 30 m/s, 7.3 at
82: the warm uploads and texture uploads are now counted as streaming work, which before were hidden inside render);
late frames FAIL on every path with and without fixes (no prefetch ring yet; the warm queue adds about 10 late frames
because a tile is usable only after its upload); swap pop FAILS on the street (0.73-1.63 % > 0.5 %; the oracle alone
0.63 %: no fade exists, fade = 0 ms).

### 2.4 One fix at a time (stream dt max ms / frames over the limit; oracle 16.8 ms everywhere)
| Fix | street 30 | street 82 | flight 250 | other evidence |
|---|---|---|---|---|
| none | 166.7 / 3 | 133.3 / 3 | 16.8 / 0 | |
| #6 eviction | 133.3 / 3 | 133.3 / 3 | 16.8 / 0 | budget 40 MB (path needs 77 MB): street 30 evictions 126 -> 102, refetches 110 -> 87, late 285 -> 273; street 82 dt max 150 -> 116.7, late 145 -> 121 |
| #1 warm queue | **49.9 / 4** | **50.0 / 4** | 16.8 / 0 | 2,251 meshes warmed; street 82 work p99 24.4 ms (4 MB/frame is too much at 82 m/s) |
| #4 shadows | 166.7 / 4 | 133.4 / 3 | 16.8 / 0 | work p99 4.5 vs 4.8 (street 30); no frame-time change at 60 Hz |
| #5 select | 150.0 / 3 | 133.3 / 3 | 16.8 / 0 | not measurable on 33 nodes |
| #7 cancel | 133.3 / 3 | 133.3 / 3 | 16.8 / 0 | 0 cancels on every path: Fells is too small for a request to stay unwanted 20 frames |
| #8 boot | 150.0 / 4 | 150.0 / 3 | 16.8 / 0 | boot effect not in fly runs; first view default vs all: no gain on localhost (2.5) |
| #9 queues | 166.7 / 2 | 116.7 / 3 | 16.8 / 0 | |
| #3 shaders | 133.3 / 4 | 149.9 / 3 | 16.8 / 0 | warm-up 40-46 ms at boot; programsAfterWarm = final count (10): no compile during runs; first-use compiles were NOT the hitch source here |
| #2 textures | **33.3 / 1** | **33.4 / 1** | 16.8 / 0 | 206 uploads, at most 3 ms per frame |
| all | **16.8 / 0** | **16.8 / 0** | 16.8 / 0 | |
Which fixes mattered (DEDUCED from 2.4): the 117-182 ms frames are first draws of new street tiles, dominated by main-thread
WebP decode at texImage2D (#2 alone removes most: 33 ms left) plus buffer upload (#1 alone: 50 ms left); together (with the
rest) the hitches go away. #6 matters only when memory is short (budget runs). #4, #5, #7, #8, #9, #3 show no measurable
effect on Fells at 60 Hz (expected to matter at city scale: more nodes (#5), in flight (#7), slower networks (#8, #9)).
Flight (L0/L1 only, 11-37 draw calls) has no hitch with or without fixes.

### 2.5 Static views (look unchanged), pixels > 24/255 vs INSTR-5b raw shots (acceptance <= 0.06 %)
| View | default | ?fix=all | all vs default: px changed (max level) | view complete ms default / all | GPU bytes, calls |
|---|---|---|---|---|---|
| Pendry front | 0.0000 % | 0.0000 % | 26,955 (17) | 571 / 583 | 13,869,450, 99 = INSTR-5b |
| Overview | 0.0000 % | 0.0000 % | 0 | 163 / 170 | 5,053,442, 37 = |
| Street 1 | 0.0001 % | 0.0000 % | 198,421 (40; 0.0001 % > 24) | 834 / 888 | 28,719,614, 433 = |
| Terrain-heavy | 0.0000 % | 0.0000 % | 18 (24) | 181 / 172 | 5,053,442, 37 = |
| Road-heavy | 0.0000 % | 0.0000 % | 35,011 (16) | 745 / 837 | 24,982,914, 174 = |
The all-fixes differences are the texel-snapped shadow (#4): sub-threshold shifts of shadow edges. S.netBytes (fixed
counter): overview 1.48 MB, Street 1 7.43 MB (INSTR-5b wire: 2.21 / 8.15 MB; the old counter said 2.57 / 8.51) - this is the
lazy facade import plus the corrected count; a wire-only comparison was not repeated.

### 2.6 Draw calls (#10, measured only)
Street: p50 about 300, max 1,046 per frame (shadow pass included); flight 11-37. Plan (R1/R5, not done here): one material
atlas or texture array per class with a per-vertex layer so a tile draws per class, not per material (about 90 meshes per
L2 tile today -> under 10); merge facade meshes per tile and material in the worker; at distance, fewer material classes.
Expected effect at 60 Hz on this PC: none measured (render work p99 about 5 ms); matters for weaker GPUs/CPUs.

### 2.7 Residuals and what is not measured
- Late tiles (all paths) and LOD pop (street) fail REVIEW 8.4: need a prefetch ring along the predicted path, hysteresis
  and a time-based dithered fade (R1, Fable design). Main-thread streaming work p99 4-9 ms with fixes on the street:
  lower WARM_MB (4 -> 1-2 MB/frame) and TEX_MS, or split facade meshes.
- 144 Hz vsync behaviour, first view under throttled network (50 Mbit/s, 40 ms RTT), Firefox, weaker hardware, city scale
  (#5, #7, #9) are unmeasured. Single runs per configuration (no repeats); the hitch pattern was identical across the 3
  repeated base runs per path (133-167 ms, 3-4 frames).
- The instr5 site was rebuilt in full with the new tile_worker.mjs (build 5b04c17b6c86582b, 120.8 s). The runs used a copy
  taken at 6:18 PM EST that is byte-identical to that complete rebuild (index, 33 objects, materials: diff -r clean), so
  the static views still match the INSTR-5b shots of the old build 540246d32cfcee29 (2.5).
