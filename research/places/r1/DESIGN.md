# R1-stream: prefetch ring, LOD cross-fade, streaming work budget (browser reader)

- Task: R1-stream   Role: implementer   Date: 2026-12-15   Nothing committed. Written BEFORE the code (section 8 added after).
- Inputs: research/places/r0/HITCH_NOTES.md 2 (measured), handoffs/R0-hitch-final.md, research/places/reader2/REVIEW.md 5, 8.4, 9.
- Labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS.
- Scope: compiler/web/static/reader.js and fly.js only. No format change, no id change, tile_worker.mjs and build.py untouched.

## 1. What fails today (LOCAL-MEASURED, HITCH_NOTES 2.3) and the root invariant behind each
| 8.4 line | Measured with ?fix=all | Root cause (DEDUCED from the code) |
|---|---|---|
| late frames 0 at 30 m/s | 1.5 - 9 % of frames | a tile is requested on the frame it is first wanted; nothing looks ahead |
| swap pop <= 0.5 % px, fade >= 250 ms | 0.7 - 1.6 % (oracle 0.63 %), fade 0 ms | visibility is a boolean written by the selection |
| streaming main-thread work p99 <= 2 ms | 4 - 9 ms | three fixed budgets that add up (4 MB warm + 3 ms textures) plus unbudgeted mesh building |

## 2. Invariants
- R1. **Need** is a pure function of this frame: need(frame) = wanted-now tiles (the selection's own list) + the tiles the
  ideal selection visits at K predicted poses up to T seconds ahead. Nothing persists between frames except in-flight
  requests, so there is no stale queue entry by construction.
- R2. **One issuer.** Only `ringStep` starts tile requests (the selection only reports what it wants). Order = one
  priority key per tile; wanted-now always beats prefetch; 2 of the 6 request slots are never given to prefetch.
- R3. **Prefetch never causes eviction.** A prefetch request is issued only if mem + in-flight estimate + its estimate
  <= 0.8 x budget; eviction starts above 1.0 x budget and stops at 0.8 x. Wanted-now loads ignore the budget (as before).
- R4. **A request nobody needs is cancelled** after 300 ms without a need stamp (at once on a teleport frame). A
  cancelled tile returns to state null and is an ordinary candidate again.
- F1. **One owner of visibility and alpha** when the fade is on: `applyShow` (targets) and `fadeStep` (alpha, by time).
  The selection only names the show set.
- F2. **Coverage.** A tile with alpha < 1 is on screen only while a related tile (ancestor or descendant) at alpha 1
  covers it: (a) a new tile fades in only if such a cover exists, else it appears at alpha 1; (b) a tile that is no
  longer selected keeps its alpha until every related selected tile has reached alpha 1, then fades out. No hole can
  show the sky, and no frame flips more than dt / FADE of the pixels that differ between the two tile sets.
- F3. **Alpha is continuous in time.** |d alpha| <= dt / FADE per frame, except on a teleport frame (cut) and when no
  fade slot is free (counted).
- F4. **No new shader variant.** With the fade on, every tile material carries the dither test from its first compile
  (threshold uniform 2.0 = never discards), so fading compiles nothing. Fading tiles use pooled clones with their own
  uniform; the clones share the program (same `customProgramCacheKey`).
- B1. **One streaming budget per frame, in ms.** Texture uploads, mesh building and warm uploads draw from one
  `sms` budget (1.5 ms); at least one unit of work per frame; the stage that goes first rotates so none starves.
- B2. **Ready means drawable without work**: buffers uploaded (warm, R0 #1) and, if the tile replaces something on
  screen, its textures uploaded (at most 2 s wait).
- B1 and B2 hold only with `?sms` > 0 (default off, section 9) and only for format-2 objects: the format-1 paths
  (`loadFacades`, `loadGeoms`, GLB) still build in the promise continuation.
- D1. `?fix=off` is the pre-R0 reader: no fix, no ring, old budgets, no fade. The R0 code paths stay.

## 3. Owners, readers, writers
| State | Owner (only writer) | Readers |
|---|---|---|
| `n.state` null/loading/warm/ready/failed | `load`, `evict`, `warmFinish`/`waitStep` (harness: `held`) | selection, ring, eviction, harness |
| `n.needF`, `n.pri`, `n.needMs` (need stamp, priority, time) | `ringStep` (`stamp`) | `cancelStep`, `evictRing` |
| request queue `RQ[0..RQN)` (fixed array, binary heap) | `ringStep`, rebuilt every frame | - |
| in-flight list `loadingL`, `n.ac`, `n.job` | `load`, `cancel` | `cancelStep` |
| `camVel`, `camW` (angular velocity), teleport frame | `motionStep` | ring, eviction, fade (snap) |
| `mem`, `memPend`, `n.memE` | `load`, `evict` | ring (R3), eviction |
| `n.obj.visible`, `n.fa` (alpha), `n.ft` (target), `n.fs` (slot) | fade on: `applyShow`, `fadeStep`, `hideAll`; fade off: selection (as before) | renderer, warm step, late metric, eviction |
| `texQ`, `buildQ`, `warmQ`, `waitT` | producers: `tex`, `load`; consumer: `streamStep` | `flyQuiet` |

## 4. Mechanisms (ONE each) and what they replace
### 4.1 Prefetch ring (`?ring=<seconds>`, default 2; 0 = off)
- Motion: `motionStep` before the selection: velocity (smoothed 0.2 per frame, as R0) and angular velocity from the
  quaternion delta. Speed over 1,000 m/s in one frame, or `setView`, is a **teleport**: both reset to 0.
- Samples k = 0..4 at tau = k x T / 4: position + velocity x tau, orientation rotated by the angular velocity x tau
  (at most 90 degrees), frustum widened by `ringpad` 1.25 (tangent). Camera at rest: sample 0 only.
- For each sample the ideal selection rule runs with every tile assumed ready, with 15 m slack on the distance
  (`ringslack`; covers a start from rest and velocity error). Priority key (smaller first):
  class x 1e8 + k x 1e7 + level x 1e6 + distance. Class 0 = wanted now (key = level, distance: the old order);
  class 1 = leaf of the predicted selection inside the predicted frustum; class 2 = its ancestors (the fallback when
  a child is missing); class 3 = only while the camera moved in the last 3 s, the same selection without the frustum
  test (omnidirectional: turns).
- At rest only the padded frustum with the slack is prefetched: a visitor who never moves downloads little more than
  before. Bytes requested by the ring are counted (`S.r1.ringBytes`).
- Replaces: the issue loop at the end of `select`/`select5`; #7's frame-count cancel rule (now 300 ms without need);
  LRU eviction and #6 (now: not needed first, farthest from the predicted position; then class 3; never class 0-2,
  never visible; one tile per frame unless 25 % over). `viewCompleteMs` no longer waits for prefetch requests.
- No allocation per frame: fixed `RQ` array, scratch vectors/matrices, stamps on the nodes (DEDUCED from the code).
### 4.2 Cross-fade (`?fade=<ms>`, default 0 = off until measured on a GPU; target 250)
- Screen-door dither (interleaved gradient noise, PUBLISHED: Jimenez, SIGGRAPH 2014 course "Next Generation Post
  Processing in Call of Duty: Advanced Warfare"): fragment kept if noise(gl_FragCoord) < alpha. Opaque, depth-correct,
  no sorting. Sequential: the new tiles dither in over the old (old at alpha 1), then the old dithers out. Each phase
  lasts `fade` ms, so a swap takes 2 x fade.
- Shadows: fading meshes get a pooled `customDepthMaterial` with the same test, so the shadow map dithers and PCF turns
  it into a fading shadow (HYPOTHESIS until seen). Alpha-tested materials keep the default depth material.
- Cost: both tile sets are drawn during a swap (unavoidable for any cross-fade); nothing is compiled, uploaded or
  allocated per frame; clones are pooled per slot (16 slots, reused last-in first-out); the shadow pass runs every
  frame while a fade is active.
- Replaces: the visibility writes in `select`/`select5` (kept for fade = 0).
### 4.3 Streaming budget (`?sms=<ms>`, default 0 = R0 budgets since the repair round, section 9; candidate 1.5)
- `streamStep`: stages texture upload (unit = one texture), mesh build (unit = one mesh; worker results now queue in
  `buildQ` instead of being built in the promise continuation), warm upload (unit = one scissor draw of as many whole
  meshes as bytes = remaining ms x measured upload rate, EWMA, start 0.25 MB/ms ESTIMATE from HITCH_NOTES 2.4).
- Per-unit cost is recorded per stage (count, sum, max, units over the budget) so a GPU run shows which unit breaks 2 ms.
- Replaces: `WARM_MB` (4 MB/frame), `TEX_MS` (3 ms), building in `load()`. Shader warm-up (#3, flagged) keeps its own.

## 5. Failure cases
| Case | Behaviour |
|---|---|
| Tile reload after eviction | `evict` returns the node to state null with no three object; `load` builds it again (R0 bug fix `n.ob`); counted in `refetches`. Its fade state and slot are released by `evict`. |
| Stale tile after revert (A to B, back to A) | Alpha continues from its current value in the other direction (F3). A load that completes for a tile no longer needed stays loaded and invisible; eviction takes it first (not needed). |
| Cancelled request | fetch aborted or worker job dropped (R0 #7 code); state null; no entry anywhere else (R1). A cancel that arrives after the worker answered is ignored: the tile finishes loading. Needed again: new request. |
| Eviction of a prefetched tile | Allowed only for not-needed and class 3 tiles; it cannot loop because of R3. Counted (`ringEvictedUnshown`). |
| Tile evicted mid-fade | Cannot happen: a fading tile is visible and visible tiles are never evicted. `evict` still releases a slot defensively. |
| Camera teleport | velocities 0, sample 0 only, in-flight requests not needed on that frame cancelled at once, fades end on that frame, new tiles appear at alpha 1. |
| Texture never arrives | marked done on error; the wait is bounded (2 s) and skipped when nothing is on screen there. |
| No free fade slot | hard swap for that tile, counted (`fadeSnaps`). |
| Shader text without `void main() {` | fade disabled for that material, counted (`fadeShaderMiss`). |
| Hidden tab / long frame | fade dt is capped at 50 ms; speed is distance / real dt, so a long frame is not a teleport. |
| Mesh build throws (unknown material) | the job is removed, the tile fails as before; the frame loop goes on. |
| Budget smaller than the wanted-now set | as before: wanted tiles load and stay; prefetch stops (R3). |

## 6. Acceptance (set before running; amended in section 9: acceptance of the budget, B1/B2, is GPU-ONLY - the
## simulation cannot show that it is needed or that it works, see 9.1)
CPU (node, real reader.js + three r147 math, simulated GPU/network clock; research/places/r1/tools/sim.cjs):
- A1 street 30 m/s, default flags: 0 late frames, streaming work p99 <= 2 ms, no frame over the oracle's worst + 16 ms
  (fly.js `analyse`). Fail-first: the committed R0 reader (0031753) with ?fix=all, and the new reader with ring=0 or
  sms=0, must FAIL the matching line under the same simulation.
- A2 no thrash at budget 12 MB: refetches bounded, no errors, mem returns to the sum of loaded tiles.
- A3 teleport: cancels > 0, nothing in flight afterwards that is not needed, tiles load again.
- A4 fade 250: F2 holds on every frame of a street run (checked from outside the reader), max alpha step <= dt/250,
  every material restored after the run, per-frame replay pop << hard pop. Fail-first: fade = 0 gives step 1.
GPU (RUN_PLAN.md, not run here): REVIEW 8.4 on Fells at 13.9 and 30 m/s (82 m/s and flight reported); static views
unchanged with the defaults; fade pop <= 0.5 % per frame; then the fade default is decided.

## 7. Not done / assumptions
- The simulation's costs are ESTIMATES (upload 4 ms/MB, texture 0.8 ms, decode at first draw 25 ms, fetch 30 ms,
  expansion 5/25/80 ms per level). It proves the logic, not the timing.
- One texture upload or one large mesh is a single unit; if a GPU run shows units over 2 ms, they need splitting
  (texSubImage2D strips / bufferSubData), which bypasses three.js: a separate design.
- The L1 to L2 content change itself (REVIEW 5, design gaps) is not addressed: a fade hides the swap frame only.

## 8. After implementation (added 2026-12-15; sections 1-7 are the note written before the code, except the class 2/3 wording in 4.1 and 5)
### 8.1 Changes the first simulations forced (each is one rule, not a patch on a symptom)
- **Class 3.** Ancestors of predicted tiles (fallback) and the omnidirectional tiles shared class 2; under a small budget
  the evictor then removed the L0/L1 ancestors, which the selection wants again as soon as one child is missing (82 loads
  of one L1 tile in 64 s). Now class 2 = ancestors (never evicted), class 3 = omnidirectional (evictable).
- **Urgency order in the build and warm queues.** FIFO let prefetched tiles upload before a tile the view was waiting
  for. The entry with the smallest fresh priority key goes first (`urgent`).
- **Budget while a wanted tile waits: `smsnow` = 4 ms** (B1 amended). A tile of class 0 in the build or warm queue means
  something coarser is on screen now; the frame budget is then 4 ms instead of 1.5. Simulation, street 82 m/s: late
  frames 8.3 % -> 2.9 %, streaming work p99 1.5 -> 3.9 ms. `?smsnow=1.5` gives the strict budget. Which of the two 8.4
  lines to give up at 82 m/s is an owner-level trade (82 m/s is reported, not gated).
- **Acceptance A2** said "budget 12 MB"; the street view alone needs about 41 MB, so no policy can avoid reloads there.
  Tested instead: budget 24 MB (reloads bounded: 26 against 176 with LRU and 100 with #6), 36 MB (R3: 15 reloads; 829
  with the 0.8 x rule removed), 48 MB (no eviction at all).
- Fade stays **default OFF** (`?fade=250`): its shader text, the shadow path and the pop measurement need a GPU.

### 8.2 Simulation results. NOTE: "defaults" in this table = ring + sms=1.5 + smsnow=4, the defaults BEFORE the repair
### round (now `&sms=1.5&smsnow=4`); current defaults: 9.2. The frame-time and work columns are MODEL-ONLY (9.1).
### (LOCAL-MEASURED in research/places/r1/tools/sim.cjs; the costs inside it are ESTIMATES, so these
### are statements about the logic, not about the GPU; fly.js analyse(), streaming run against its oracle)
| Run | 8.4 lines 1-4 | dt p99/max ms | frames over limit | stream work p99 / max ms | late frames, episodes, longest | requests wanted + ring, wire MB | evictions / reloads |
|---|---|---|---|---|---|---|---|
| street 13.9, defaults | PASS | 16.67/16.67 | 0 | 1.47 / 1.58 | 0 | 12 + 20, 1.8 + 2.7 | 0 / 0 |
| street 30, defaults | PASS | 16.67/16.67 | 0 | 1.49 / 1.58 | 0 | 12 + 20, 1.8 + 2.7 | 0 / 0 |
| street 82, defaults | FAIL | 16.67/16.67 | 0 | 3.92 / 4.01 | 20 (2.9 %), 1 ep, 333 ms | 12 + 20 | 0 / 0 |
| street 82, smsnow=1.5 | FAIL | 16.67/16.67 | 0 | 1.50 / 1.63 | 57 (8.3 %), 1 ep, 950 ms | 10 + 22 | 0 / 0 |
| flight 70 / 250, defaults | PASS | 16.67/16.67 | 0 | 1.33-1.41 / 2.23 | 0 | 2 + 6, 0.0 + 1.1 | 0 / 0 |
| street 30, fade=250 | PASS | 16.67/16.67 | 0 | 1.49 / 1.57 | 0 | 12 + 20 | 0 / 0 |
| street 30, slow network (150 ms + 160 ms/MB) | PASS | 16.67/16.67 | 0 | 1.50 / 1.57 | 0 | 12 + 20 | 0 / 0 |
| street 30, upload cost x 3 (12 ms/MB) | FAIL | 16.67/16.67 | 0 | 3.90 / 3.98 | 91 (4.8 %), 2 ep, 1,150 ms | 10 + 22 | 0 / 0 |
| street 30, **R0 reader 0031753, fix=all** | FAIL | 16.67/33.33 | 14 | 0 / 20.91 | 28 (1.5 %), 2 ep, 383 ms | - | 0 / 0 |
| street 30, R0 reader, no fix | FAIL | 16.67/83.33 | 5 | 0 / 4.32 | 32 (1.7 %), 2 ep, 417 ms | - | 0 / 0 |
| street 30, ring=0 | FAIL | 16.67/16.67 | 0 | 3.95 / 4.09 | 77 (4.1 %), 2 ep, 784 ms | 0 + 0 | 0 / 0 |
| street 30, sms=0 | FAIL | 16.67/33.33 | 12 | 0 / 20.66 | 0 | 10 + 22 | 0 / 0 |
| street 30, fix=off | FAIL | 16.67/83.33 | 5 | 0 / 4.32 | 32 (1.7 %) | 0 + 0 | 0 / 0 |
| street 30, budget 40 MB, defaults | FAIL | 16.67/16.67 | 0 | 3.90 / 4.02 | 79 (4.2 %), 4 ep | 31 + 5 | 17 / 4 |
| street 30, budget 40 MB, ring=0 | FAIL | 16.67/16.67 | 0 | 4.01 / 4.13 | 332 (17.6 %), 5 ep | - | 130 / 114 |
| street 30, budget 40 MB, R0 fix=all | FAIL | 33.33/33.33 | 57 | 19.71 / 20.87 | 243 (13.3 %), 6 ep | - | 95 / 80 |
Reading it:
- CORRECTED (review P2-1): the simulation does NOT reproduce the R0 GPU data on frame time or work. R0 reader, fix=all,
  street 30: simulation 14 frames over the limit, dt max 33.3 ms, work p99 0; GPU (HITCH_NOTES 2.3) 0 frames over, dt max
  16.8 ms, work p99 8.0 ms. It is too pessimistic on the worst frame, blind to the p99, and about 2.5 x low on lateness
  (28 late frames against 72). Only for the no-fix reader does it show long frames as the GPU did (83 ms against
  133-150 ms). Consequence: the streaming budget has NO valid fail-first evidence; that it lowers work p99 on a GPU, and
  that this is needed once #1 and #2 are on, is a HYPOTHESIS. The rows "R0 reader ... FAIL" and "sms=0 FAIL" are valid
  for the late-tile column only.
- The street path downloads the same 32 tiles either way (4.5 MB wire); the ring moves 20 of them ahead of need. With
  the camera at rest the start view requests the same 14 tiles and bytes with and without the ring.
- 82 m/s fails lateness in one episode: after the 90 degree corner 12 L2 tiles (35 MB) are wanted within 1 s; the limit
  is upload throughput inside the budget, not look-ahead (ring=3 changes nothing). DEDUCED: a path-aware host (BeamNG:
  the road ahead) can prefetch across a corner; a free camera cannot.
- If real uploads cost 12 ms/MB instead of 4, 30 m/s also turns late at that corner: the GPU run's `warmRate` and
  `units` decide whether sms 1.5 ms is enough (RUN_PLAN step 2).
- Fade, street 30 m/s (simulated picture): coverage violations (F2) 0 on 2,007 frames, largest alpha step 0.0667
  (= 16.67/250), 67 fades, 0 slot shortages, every material restored; replayed swaps change 6.67 % of what a hard swap
  changes per frame. 7 swaps stay hard (46 without the fade): a tile whose box enters or leaves the frustum with
  nothing of its branch fully on screen (screen-edge cases; how visible they are needs the GPU run).

### 8.3 Faults injected into the new code (each detected by compiler/tests/test_reader1_stream.py)
| Mutation of reader.js | Symptom in the simulation | Test that fails |
|---|---|---|
| `fadeBlocked` always false (old tile fades out at once) | 418 F2 violations | test_fade_invariants_on_a_street_run_and_per_frame_pop |
| `covered` always true (fade in over nothing) | 215 (street), 566 (jitter) F2 violations | same, test_fade_reverted_mid_way_stays_continuous |
| materials not restored after a fade | 17,455 leaked-material frames | every fade test (`swLeak`) |
| R3 removed (prefetch ignores the budget) | 829 reloads, 815 prefetched tiles evicted unseen at 36 MB | test_prefetch_under_a_tight_budget_does_not_loop |
| `cancelStep` disabled | 0 cancels after a teleport | test_teleport_cancels_requests_and_recovers |
| teleport detection disabled | 0 teleports, velocity never reset | same |
| heap replaced by arrival order | first requests are L1 before L0 | test_camera_at_rest_downloads_no_more_than_without_the_ring |
Plus the fail-first runs of 8.2 (R0 reader, ring=0, sms=0, fix=off) and the injected stall and late tile.

### 8.4 Not verified (needs RUN_PLAN.md) and known limits
- HYPOTHESIS until run on a GPU: the dither patch compiles on every material (three r147 `void main() {` anchor is
  present 43 times in the vendored build: LOCAL-MEASURED by text search), base materials and clones share programs,
  the dithered depth material fades shadows through PCF, static views are pixel-identical with the test compiled in,
  `discard` in every tile shader costs nothing measurable, the upload-rate estimate keeps warm units under 2 ms.
- "No allocation per frame" in the ring is DEDUCED from the code (fixed arrays, scratch objects), not measured. The
  default selection (`select`, not #5) still allocates per frame, as before.
- The texture gate (B2) holds a tile back only when something of its branch is on screen; the simulation counts 5-6
  frames at boot where a shown tile's texture was not uploaded yet (hole filling, by design).
- With the ring on, `viewCompleteMs` means "the view has what it wants"; prefetch may still be in flight.
- Behaviour with ring=0 changed in one point: sms and the boost still apply (ring=0&sms=0 or fix=off is the old code).
- City scale: ringStep visits every root 5 times per frame and evictRing scans all nodes when over budget; both are
  linear in the node count and need the implicit tree of REVIEW 9 R3 before 14.5 k tiles.

## 9. Repair round after reviews/R1-stream-review.md (ACCEPT-WITH-RESIDUALS), 2026-12-15
### 9.1 What changed
- **Defaults**: #1, #2 and ring=2 stay ON (ring: provisional). `sms` and `smsnow` default **0** (off), and the texture
  gate B2 exists only with `sms` > 0: all three wait for the GPU run, like the fade. Same rule as for the fade: a
  mechanism whose only purpose is a GPU timing property is not default ON on simulation evidence.
- **Evidence labels**: every test about frame time or main-thread work is named `test_sim_only_*` and says in the
  module docstring that it checks the budget logic against the model and is no GPU evidence (P2-1). Budget claim:
  HYPOTHESIS. Ring claim (late frames): LOCAL-MEASURED in the simulation, consistent in direction with the GPU data
  (R0 reader late in both), size unknown until the run.
- **Warm unit cap** (P2-3): a warm unit is at most 1 MB (`WARM_UNIT`) whatever the measured rate says (the estimate is
  clamped at 8 MB/ms, so 1.5 ms could have meant 12 MB if uploads look free because the GPU process does them later).
- **Texture gate** (P2-2): with `sms` on, `texUrgent` moves a texture of the most urgent waiting tile to the head of
  the texture queue, and a wanted-now tile waiting for textures raises the budget to `smsnow` like one in the build or
  warm queue. Wait time is reported (`r1.texWaitMs`). Residual: no simulated scenario shows the ordering to matter
  (removing it changes nothing measurable), so it is NOT mutation-covered; and the gate delays the first view when
  textures are slow (simulation, 208 materials x 3 maps, textures 400 ms: view complete 1,619 ms with the gate, 654 ms
  without). Both are reasons it stays off.
- **All-around cap** (P2-5): class 3 tiles (requested only by the frustum-free class, not needed by a nearer class and
  not shown since) may hold at most min(0.8 x budget, `ring3mb` = 64 MB); counted in `mem3`, reported as `c3Issued`,
  `c3Bytes`. On Fells the cap is never reached (largest 8.8 MB in a slow-upload run).
- Counters (P3-2): `cancels` includes requests cancelled after the worker answered (the tile still loads).

### 9.2 Simulation with the CURRENT defaults (ring on, R0 budgets) - late-tile column only is evidence
| Run | late frames | note |
|---|---|---|
| street 13.9 / 30 / 82, flight 70 / 250 | 0 / 0 / 0 / 0 / 0 | 82 m/s: 0 late because 4 MB per frame of uploads keeps up after the corner (28 with ring=0) |
| street 30, ring=0 | 28 | = the R0 warm path without prefetch |
| street 30, slow network | 0 | |
| street 30, `&sms=1.5&smsnow=4` | 0 | model work p99 1.49 ms, max 1.59 |
| street 82, `&sms=1.5&smsnow=4` / `&sms=1.5` | 20 / 57 | the budget costs lateness at 82 m/s in the model |
| budget 24 / 36 / 48 MB back and forth | reloads 26 / 15 / 0 | LRU at 24 MB: 342 |
Model-only observation: with the R0 budgets the model shows 12-13 frames over the limit on the street (one 4 MB upload
= 16 ms in the model). The GPU run of R0 with fix=all showed none; step 3 of RUN_PLAN.md settles it.

### 9.3 Mutations added in this round (all caught now)
| Mutation | Symptom | Test |
|---|---|---|
| texture gate removed | 178 untextured shown frames instead of 41 (gate-off reference 96) | test_sim_only_texture_gate_with_the_real_library_size |
| urgency order removed | far view complete 7.9 s after a teleport instead of 2.6 s | test_wanted_tile_uploads_before_prefetched_ones |
| reserved request slots removed | 6 prefetch requests in flight instead of 4 | test_prefetch_keeps_two_request_slots_for_wanted_tiles |
| 300 ms cancel rule removed (teleport cancel kept) | 0 cancels after a reversal instead of 3 | test_request_nobody_needs_is_cancelled_after_300_ms_without_a_teleport |
| all-around cap removed | 8.8 MB of class 3 tiles at a 3 MB cap | test_all_around_prefetch_is_capped |
| warm unit cap removed | 8.9 MB in one unit | test_sim_only_warm_unit_is_capped_whatever_the_measured_rate |
Not mutation-covered: `texUrgent` ordering (9.1).
