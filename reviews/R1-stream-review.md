# R1-stream · Adversarial review · Claude (Opus, reviewer; implementer was Fable) · 2026-12-15, 7:50 PM EST

**Verdict: ACCEPT-WITH-RESIDUALS.** The code is accepted. Two conditions apply before commit: the defaults in section 2,
and P2-1 to P2-4.

Scope: the uncommitted diff against HEAD 0031753 in compiler/web/static/{reader.js,fly.js}, plus the new
compiler/tests/test_reader1_stream.py, research/places/r1/{DESIGN.md,RUN_PLAN.md,tools/*} and handoffs/R1-stream-*.md.
I checked them against REVIEW 8.4 and the R0 GPU data (HITCH_NOTES 2). I worked read-only and wrote only this file.
Mutants and logs stayed in the session scratchpad. I used no browser and no GPU. Everything ran under nice 19, at load
average about 1.3.

## 1. Evidence produced by this review (LOCAL-MEASURED)
- `pytest test_reader1_stream.py test_reader0_fly.py test_instr5.py test_web5.py` gave 79 passed, 1 skipped (the
  headless browser test) in 140 s. That matches the hand-off (24 + 38 + 1 skip, plus web5).
- Mutations I chose myself. I edited copies of reader.js and ran each through sim.cjs with `reader=`. The real file was
  not touched.

| Mutation | Effect | Caught by the suite? |
|---|---|---|
| evictRing may evict class 1/2 | budget 24 gives 266 refetches and 54 loads of one tile; budget 36 gives 75 | YES (refetch and loads bounds) |
| warm stage unbudgeted (`warmRun(1e12)`) | street 30: work max 24.4 ms, 13 frames over | YES (test_street_30) |
| B2 texture gate removed (`warmFinish` always ready) | street 30 still passes; untextured shown frames 5 -> 8 | **NO** |
| `urgent()` reordering removed | street 30 and 82 identical to base (82: 20 late) | **NO** (DESIGN 8.1 says the sim forced it; not reproduced now) |
| RING_RESERVE removed | identical to base | **NO** |
| 300 ms no-need cancel removed (teleport cancel kept) | no scenario cancels outside a teleport, even base with 600 ms network | **NO** (rule never exercised) |

- Real site data (INSTR-5 index and materials.json): 208 materials, 496 texture references, 206 texture files
  (163 map, 162 roughness, 161 normal, 10 ao). The sim models 40 materials and 20 textures, all `map` only.

## 2. Recommendation: what may be ON in the commit
| Default | Commit ON now? | Basis |
|---|---|---|
| #1 warm uploads, #2 off-thread texture decode | **YES** | GPU-measured: HITCH_NOTES 2.4 shows these two remove the 117-182 ms first-draw hitches. The pair alone was never run; RUN_PLAN should add `&ring=0&sms=0` as a variant. |
| ring=2 (prefetch, evictRing, 300 ms cancel) | **YES, provisional** | It targets a GPU-measured failure: late frames 1.3-9 % on every path. Its effect is request timing, which the sim models from network and worker clocks, and every eviction/teleport/budget invariant held under test (DEDUCED + LOCAL-MEASURED in the sim). Worst case on Fells is bytes fetched early, bounded by R3. |
| sms=1.5 / smsnow=4 and the B2 texture gate | **NO: after the GPU run** | The only purpose is a GPU timing property (work p99 <= 2 ms) that the sim cannot reproduce (P2-1). The main risk is lateness from 10x more real textures than the sim (P2-2). Stated principle: the implementer kept the fade off because it needs a GPU; the same rule applies here. For the commit, set `qn('sms',0)` and make B2 follow `SMS>0` or its own flag. Ring + R0 budgets is the configuration closest to measured behaviour. |
| fade | NO (already off) | As designed. |

If the coordinator keeps sms ON anyway, label it PROVISIONAL (simulation only) in the commit message and in DESIGN,
and add a revert row to RUN_PLAN section 3 (P2-4).

## 3. Findings
**P1:** none. I found no correctness bug that breaks the default path, the format, ids or hygiene.

**P2-1. The simulation contradicts the GPU data on the R0 reader, and a test enshrines the contradiction.**
- HITCH_NOTES 2.3 (GPU) for street 30 with fix=all: dt max 16.8 ms, **0 frames over**, work p99 **8.0** ms,
  72 late (3.8 %).
- sim.cjs for the same R0 reader with fix=all: dt max 33.3 ms, **14 frames over**, work p99 **0**, 28 late (1.5 %).
- So the sim is wrong in both directions: too pessimistic on the worst frame, blind to the p99, and about 2.5x low on
  lateness.
- Yet `test_fail_first_committed_r0_reader_fails_late_and_worst_frame` asserts `worst.pass == False` for fix=all, and
  `test_fail_first_each_mechanism_switched_off` asserts the same for sms=0. These are the budget's only fail-first
  evidence, and both are sim artefacts that the GPU data falsifies.
- DESIGN 8.2 says the sim reproduces R0's long frames "in kind". That holds only for no-fix (133-150 ms); fix=all had
  none.
- Required:
  - Correct the DESIGN 8.2 and hand-off wording.
  - Relabel the two assertions as model-only (keep them as logic checks).
  - State in DESIGN 6 that budget acceptance is GPU-only.

**P2-2. The B2 texture gate is default ON, untested, and can create late frames that the sim cannot show.**
- `warmFinish` holds a tile that replaces something on screen until all its textures are uploaded, for at most 2 s.
- The texture stage is plain FIFO (`texOne` shifts `texQ`). It is not urgency-ordered like buildQ/warmQ.
- The `smsnow` boost only checks buildQ and warmQ (`streamStep`). A wanted-now tile waiting in `waitT` gets no boost
  and can queue behind prefetched tiles' textures.
- Real Fells has 206 texture files with 3 maps per material; the sim has 20 with one. A real upload unit (1024² +
  mipmaps) may also exceed 1.5 ms by itself.
- My mutation that removes B2 changes no test result.
- Required before B2 is ON:
  - urgency order and boost for texQ/waitT;
  - a sim test where B2 matters (realistic texture count);
  - count `texWaits` time in the GPU run.

**P2-3. The warm-rate EWMA has a loose cap.**
- `warmRate` is clamped to [32 KB, 8 MB] per ms. With 1.5 ms left, a unit may be sized at 12 MB.
- The rate is learned from main-thread time of the scissor draw. If Chrome defers part of the upload to the GPU process,
  the measured rate inflates. The cost then lands in a later frame's render and is not counted as streaming work: the
  R0 hitch pattern.
- Required: cap bytes per unit, for example at 1 MB (or `WARM_MB/4`), until the GPU run shows the measured rate. Record
  the rate in the result (it already is: `r1.warmRate`).

**P2-4. RUN_PLAN gaps against the GPU sharing protocol and the decision rules.**
- (a) `r0_suite_drive.mjs` spawns Chromium before its first busy check. Run `<data>/tools/gpu_busy.sh` (or `$D/r0/busy.sh`)
  before each `$DRIVE` line and abort if it exits 0.
- (b) Protocol items are missing: "do not resume until all signals clear for 5 minutes" after a stop, and "message Earth
  main in one line" at the end. Add both.
- (c) The decision table has a revert row only for the fade. Add rows for ring and sms. For example: sms default 0 if
  street 13.9/30 `late > 0` with base but 0 with sms0. Ring default 0 if `rabl base` shows more late frames or bytes than
  `ring0`.
- (d) Add a true R0 control: the committed 0031753 reader through `git show` on the test site, or `r0all` plus a note
  that it is not identical (see P3-3). This calibrates the session against HITCH_NOTES and against the sim.
- Satisfied already: one headless Chromium per drive, sequential; nice 19 on node and Chromium; busy check every 20 s;
  restartable plans; localhost only; kill of own PID; Fells VRAM well under 8 GB (DEDUCED; nothing monitors it).

**P2-5 (scale, not blocking for Fells). Class-3 omnidirectional prefetch is bounded only by 0.8 x memory budget.**
- While moving, and for 3 s after, the ring stamps the whole SSE-refined tree with no frustum at 5 poses.
- At Maryland scale and a 400 MB desktop budget this could fetch up to about 320 MB of surrounding tiles. That is
  relevant to the hosting gate and egress (DEDUCED).
- The Fells claim of "same 32 tiles either way" holds only because Fells has 33 tiles.
- Required before any larger site: a radius or byte cap for class 3, and per-frame `ringBytes` reporting.

**P3-1. Untested mechanisms:** the 300 ms cancel rule, RING_RESERVE and `urgent()` are each untested (section 1). Each
needs a scenario where it matters, for example a free-camera yaw sweep with a slow network.

**P3-2. A cancel after the worker answered is not a cancel.** A tile cancelled while in `buildQ` still builds and loads.
That is by design (DESIGN 5), but `S.r0.cancels` and `ringCancels` count it, so GPU-run cancel numbers overstate the
waste avoided.

**P3-3. The sms=0 warm path is not R0's #1.** `warmRun` now stops before exceeding the limit; R0 overshot by one mesh. It
also reorders by urgency. So `sms=0` and `r0all` are close to R0 (sim: 12 vs 14 frames over) but not identical. Say so
in RUN_PLAN.

**P3-4. Format-1 paths are outside the budget.** The `loadFacades`/`loadGeoms`/GLB paths still build in the promise
continuation, so invariant B1 holds only for format-2 objects. Add a one-line note in DESIGN.

**P3-5. Semantic changes that break comparisons with R0 numbers.**
- `viewCompleteMs` no longer waits for in-flight prefetch.
- Plan id "default" now means fixes [1,2] + ring + sms.
- Shot tag "all" now means fade=250, not fix=all.
- Keep R0 and R1 tables apart.

**P3-6. Linear scans.** ringStep (5 x tree), evictRing (nodes x up to 64 per frame) and visAnc/visDesc per waiting tile
are linear. This is fine on 33 nodes; it needs the implicit tree before city scale (acknowledged in DESIGN 8.4).

**P3-7. Fade (default off).**
- Fade logic checked; no defect found:
  - slot pool return;
  - restore in `evict`/`hideAll`;
  - shared program key (three r147 calls `onBeforeCompile` per material before `acquireProgram`, so each clone gets
    its own uniform);
  - hiding faded tiles during the scissor warm draw.
- Not checkable without a GPU:
  - alpha-tested materials keep a hard shadow pop;
  - during fades the shadow map redraws every frame, which costs nothing extra while moving (already dirty);
  - up to 16 x 208 material clones;
  - the two-phase swap doubles draw calls for 500 ms.
- RUN_PLAN step 3 measures this.

## 4. Invariant audit (DESIGN 2-5): what holds (DEDUCED from the code, plus sim where noted)
- **R1/R2:**
  - Need is rebuilt every frame (`RQN=0`), and `stamp` keeps the minimum class.
  - The selection's issue loops are skipped when `RING_T>0`, and `load(n)` occurs exactly 4 times.
  - Wanted-now (class 0) always sorts before prefetch (>= 1e8).
  - Fixed RQ array and heap; no per-frame allocation in ring, motion, stream or fade steps. The default `select()`
    still allocates, as before.
- **R3/eviction:**
  - Visible tiles and class 0-2 tiles are never evicted, so a fading tile, which is visible, cannot be evicted mid-fade.
  - Reload after eviction works (`n.ob` kept, state null).
  - The eviction class rule is mutation-verified (above).
- **R4/cancel:**
  - The abort reaches fetch, the worker job and expQ.
  - State returns to null; memPend is balanced in `finally`.
  - Teleport (setView or more than 1,000 m/s) zeroes velocities, uses sample 0 only and cancels at once
    (sim test passes).
- **Stale entries:**
  - A tile evicted while in warmQ/waitT is dropped by the state checks.
  - A duplicate warmQ entry after a quick reload is harmless (no draw, `warmDone`).
  - A tile evicted and reloaded while still in waitT keeps its old `warmAt`, so the 2 s bound can end early. Harmless.
- **Starvation:**
  - The stage order rotates per frame and each frame does at least one unit, so no stage starves.
  - Stale queue entries sort last but still drain.
  - The B2 wait is bounded at 2 s.
  - No loop where loading can starve forever was found.
- **`?fix=off`:** reproduces the R0 no-fix reader in the sim (identical numbers to `git show 0031753`, no fix). The
  remaining differences (motionStep runs before select, and frame order) only touch flagged paths.

## 5. Hygiene
- Only reader.js and fly.js are modified. tile_worker.mjs, build.py, the instruction format and ids are untouched (git
  diff).
- No network in the sim (fake fetch) or in the tools; gen_plans writes into `<data>/r0/plans` only.
- `compiler/real/regions/fellspoint_place3_ground13r.json` is untracked and outside R1. I did not open it. The R1 commit
  must stage paths explicitly (never `git add -A`) so that file stays out.
