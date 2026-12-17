# R2-4d-prep review: shipped-path gate preparation (reducer, child site, UV check, Windows recipe, tests)

- TASK: R2-4d-prep-review. Role: reviewer (read-only). Model: Claude Fable 5.2. Date: 2026-12-16, about 5:50 PM EST.
- Object: untracked files on base ef06c9e: `research/places/r2/R2-4d_PREP_NOTES.md`,
  `research/places/r2/tools/{R2-4d_RUN.md, analyse_r24d.mjs, make_r24d.py, r24d_pairs.py, r24d_uv.mjs, r24d-site.sha256,
  r24d-tools.sha256, r24d-uv.json}`, `compiler/tests/test_r24d_reduce.py`, `handoffs/R2-4d-prep-1.md`; installed child
  site `<data root>/r2/r24d`.
- Spec: R2-4_DESIGN.md 4.3 (row 4d), 4.4, section 10 items 7-10; R2-4pre_RUN.md; reviews/R2-4c-2-review.md.
- Scratch: session scratchpad under /tmp only (mutation script, UV variant, pixel replay). Nothing in the tree was
  edited; the only file written is this one.
- Not done by me: any browser run, any Windows or remote step, a WASM rebuild.

## Verdict: CHANGES-REQUIRED (narrow: reducer rule + one local smoke; no design change, no new measurement design)

The speed line itself (treatment L2 charged p50, median of 3 reps, <= 3.0 ms) is correct and non-vacuous, and I found
no way for it to pass when it should fail. Two things should be fixed BEFORE the exclusive window, because fixing
them after seeing the data is a post-hoc rule change: F1 (a side rule that makes the composite disposition FAIL for
reasons the classic control shares) and F2 (the observation reader has never been loaded in a browser and the
reducer has never read a real fly result of it). Everything else is a residual.

## Findings

| # | Severity | Where | Finding | Fix |
|---|---|---|---|---|
| F1 | MAJOR | analyse_r24d.mjs:411 (`flyPass`), :422 | `flyPass` needs `dtMax <= 16.8` on all 9 stream runs of the arm, including 82 m/s. LOCAL-MEASURED on the prior window (results_r24pre_win4/report-B.json): the classic control P0 at 82 had stream dt max 33.4 / 50 / 50 ms in 3 of 3 reps, P4 and P3 the same, and the ORACLE itself reached 33.3 in 3 of 12 runs. DEDUCED: `eligible` will be false and the disposition `FAIL` (or `REPEAT`) for bake and upload whatever the treatment does. Design row 4d asks only for 0 late frames at 13.9 / 30 / 82; R2-3_RUN_PLAN.md:113 gates dt on 13.9 and 30 only. I have no dt data at 30 for this harness. | Coordinator picks one rule and records it before the window: dt gated at 13.9 / 30 only, or dt relative to the same-rep classic / oracle (`F.analyse(...).worst`), with 0 late at all three kept. Report the classic arm's dtMax beside it. Add a full-report test. Re-pin. |
| F2 | MAJOR (process) | make_r24d.py:18-69; analyse_r24d.mjs:150-153, 196-200, 256 | I found no evidence that `observed.js` was ever executed (no fly result in the prep scratch; notes say no live benchmark; tests are string checks and a synthetic fixture). The hook is near-identical to the probe hook that ran on Windows (make_probe_site.py PROFILE / PARTS / probeShow), which lowers the risk, but these parts are new and untested on real output: `blobDone` wrapper and `prof.completed`; `p.groups` push in the build wrapper; the flag guard; exact 33-loads-once at 13.9 m/s (the probe campaigns ran 30 and 82 only); per-tile chunk / object manifest; `warmEvidence.bytes >= 80,507,314`. A runtime error voids the window; a false reject leaves no report. | One local untimed smoke on the main PC: load `observed.html` for one oracle + stream pair (13.9 or 82; any GL, software is fine) and pass the two results through `reduceRun`. Record which assertions held. This is a schema check, not a GPU verdict. |
| F3 | MEDIUM | analyse_r24d.mjs:396, :363-430 | `report()` is all-or-nothing. A pixel mismatch (`pixels()` asserts exact repeat, bake == perDraw, upload == bake) or any assert in a 13.9 / 82 run throws and the coordinator gets no timing summary at all. Exact pixel equality on the Windows GPU is unmeasured (HYPOTHESIS). The pixel control is independent of the timing gate. | Catch the pixel failure into `visual:{error}` with disposition `HOLD VISUAL`, or split `reduce` into timing and pixel actions. Decide before the window. |
| F4 | MEDIUM | analyse_r24d.mjs:289-293, :301-304; RUN.md:85 | Steady-state over-draw is in no disposition. LOCAL-MEASURED from the prep's saved local captures (`r24d_pixel_{classic,bake}.json`, culled L2 views): draw calls 1,280 -> 1,521 and 119 -> 419, triangles +2% and +17% (chunk-level culling is coarser). `steady()` rejects only UNDER-draw and reports `render` / `outside` deltas and ratios; nothing flags a slower steady frame. Outside the 3.0 ms line, but relevant to accepting bake. | Add a reported flag (steady render delta p50 and call ratio p50 per rep) to the summary; RUN.md tells the coordinator to read it; coordinator sets the tolerance. |
| F5 | LOW-MEDIUM | analyse_r24d.mjs:229, :276, :308 | The line is a median over run-first L2 tiles. LOCAL-MEASURED (mutation E12): 12 of 25 L2 tiles at 40 ms each still give `speedPass: true` (it failed only by the fit cross-check). Same reading as decision 10.7 (p50), so not a defect of this prep. There is no floor on, or cross-arm equality of, the set of shown tiles (`events.length` > 0 suffices); prior windows had 19 shown / 6 early in every run. | Put `charged.max` (already in `runs[*].stats`) and the shown count into the per-arm summary; assert the shown id set is equal across the three arms of a rep. |
| F6 | LOW | analyse_r24d.mjs:327, :421 | For the bake arm `repeat` also fires on the bake-minus-classic show-frame delta spanning 1.0 ms, which is not a bake criterion. Spurious `REPEAT`, never a false pass. `uploadEligible` is printed for bake too. | Use the increase term only for upload. |
| F7 | LOW | analyse_r24d.mjs:393, :413 | `popEqual` is strict float equality; the prior classic control had 0.717 vs 0.7164. Reported only. | Report the difference; coordinator sets a tolerance. |
| F8 | LOW | r24d_uv.mjs:39 | Only class-2 (facade) draws are compared. 195 textured class-0 draws are outside the pinned evidence. LOCAL-MEASURED by me (scratch variant, all classes): 399 class-0 draws with UV, 976,000 components, 0 changed. | Drop the class filter; regenerate and re-pin `r24d-uv.json`. |
| F9 | LOW | R2-4d_RUN.md:7, :5 | The recipe points at a /tmp scratch path for the child, and the two operator files exist only there (lost on reboot). No user name or host in it. LOCAL-MEASURED: the installed `r2/r24d` equals the scratch child (diff -rq); the driver equals `results_r24pre_win2/scratch_r23i_drive.mjs.txt` (c2199e19...); `r0_serve.py` + `scratch_r0_serve.diff` reproduces bb16f94e.... | Point to the data-root copy and state those two derivations. |
| F10 | LOW | R2-4d_RUN.md:79; staged driver | The driver only LOGS `EXCEPTION` (Runtime.exceptionThrown) and does not abort; only the pixel page captures console errors. The recipe calls a console error a void condition but has no mechanical check. | Add `if (Select-String -Path drive.log -Pattern 'EXCEPTION') { throw 'void window' }` after the drive step. |
| F11 | LOW | r24d-tools.sha256; RUN.md:22, :68 | `compiler/web/serve.py` (serves every byte, used by `r0_serve.py`) is not pinned. The "B4 isolation procedure" has no path (it is `results_r24pre_win4/scratch_poll_B4.ps1.txt`). `python` at line 68 relies on PATH while the driver uses an explicit interpreter. | Pin serve.py; name the poll script; use the same interpreter. |
| F12 | LOW | test_r24d_reduce.py:22, :154, :158 | `assert.throws` has no message pattern, so a mutation that breaks the fixture (TypeError) passes as a rejection. No full-report test for a speed fail, the dt rule, `REPEAT` or `REVIEW BOUNDS`. The fixture has no early tiles, no multi-tile warm unit, no tex or compile unit. The recorded red run (2 failed) failed on the missing module, not on behaviour. | Add patterns and the four disposition cases. |
| F13 | INFO | analyse_r24d.mjs:169, :218 | The `main` metric subtracts build ms from frame f, but with sms=0 builds run in the worker-message continuation, outside the frame callback (reader.js:557). DEDUCED: `main` is biased low on such frames. Diagnostic only; inherited from the frozen reducer; not in any decision. | Note it in the report read-out. |

Test count: the file has 10 tests and 10 pass (LOCAL-MEASURED, the command in the task, 1.74 s). The task text
expected 11; the notes and handoff both say 10.

## 1. Decision rule (analyse_r24d.mjs)

What it compares (DEDUCED from the code, checked by mutation):
- Speed: `summary.<arm>.classic.treatment.charged.p50 <= 3`, where charged per run is the nearest-rank p50 over
  run-first L2 tiles of build + warm (group share) + positive show excess / simultaneous shows + deferred VAO, and
  the campaign value is the median of the three street-30 reps. Absolute on the treatment, independent of the
  saving. Treatment minus classic is paired within rep (`paired`, b - a) and reported, not gated. Upload is also
  paired directly against bake for the strict `< 1` show-frame increase.
- Unique tiles: `unique()` plus reduceRun:150-153 force 33 distinct ids, each loaded exactly once, layout stable,
  equal to the pinned corpus, with per-tile draws / bytes / chunks / objects from both worker decodes. A reload,
  a 208 refusal, a demotion or a silent classic path throws.
- Paired oracle: each stream must be immediately preceded in plan order by its own oracle (same rep, speed, arm);
  enforced at :391. The oracle supplies `F.analyse` and pop only; late frames come from the stream.
- Bounds: `uncertain` = low and high p50 on opposite sides of 3; `repeat` = inclusive rep span of charged across 3,
  show frame across 1, increase across 1. Precedence REPEAT > REVIEW BOUNDS > REVIEW VISUAL > FAIL. The reducer
  never prints a pass; the best label is `REVIEW VISUAL`. Sound, except F1 and F6.

LOCAL-MEASURED, my mutation run on the synthetic campaign (scratch `mut.mjs`, 25 cases):

| Mutation | Result |
|---|---|
| bake build 2 ms per unit, all reps | speedPass false, FAIL |
| same in 1 of 3 reps / 2 of 3 reps | REPEAT (speedPass true / false) |
| bake slow only at 82 and 13.9 | no effect on the 30 m/s line (by design) |
| classic slow only | bake unaffected (absolute line) |
| +2 ms on bake show frames | speedPass false and showPass false, FAIL |
| +3 ms outside-GL on VAO frames | deferred rises, charged 5.55, FAIL |
| upload show frame 0.99 / exactly 1.0 | pass / REPEAT |
| one dt of 16.9 ms, one late frame at 13.9 | FAIL (see F1 for dt) |
| first view +51 ms / +50 ms | FAIL / pass (inclusive, as the design words it) |
| reload, changed UA, stale site hash, bake run with classic core, hidden oracle | throws |
| 50 texture units of 8 ms | not charged, no flag (texture is separate by decision) |
| pop differs at 82 plus a 9 ms warm unit | reported only (U1 not claimed, decision 10.7) |

Real-corpus check of the 3.5 fit (LOCAL-MEASURED): with the 25 L2 tiles' pinned chunks / draws / bytes the bake
design matrix has full rank; classic is rank-deficient as the notes say (affects only the classic summary).

Not charged to a tile (DEDUCED): texture upload units, `readBlob` validation and `blobDone` on the main thread.
The last two are inside the reader's `SW` timer and reach the report through `F.analyse(...).mainWork`.

## 2. Does the child run the shipped reader, and is the hook timing-only?

LOCAL-MEASURED:
- `analyse_r24d.mjs verify` passes on the installed child (273 files, 0 symlinks); all 8 tool pins match.
- `r24d/reader.js` is byte-identical to `compiler/web/static/reader.js` at HEAD ef06c9e (214f3773...), unmodified
  in the working tree. All 11 `instr/*.mjs` equal `compiler/instr/js`. The child differs from its source site
  `instr5/site_r24c2` only by added files (core glue, core worker, WASM, observed, pixel, suite, empty plans).
- First-view entries load the pristine `index.html` + `reader.js`. Fly entries load `observed.js`; pixel entries
  load `pixel.js` and are never timed.
- I did not rebuild the WASM (8bd99c27...); "a fresh build reproduces the pins" is the implementer's claim.

`observed.js` against `reader.js` (full diff read): 4 inserted blocks, 1 inserted pair of lines, and one changed
line. No shipped function body is altered. It adds:
1. `observeShow`: after `renderer.render`, takes one timestamp, then lists nodes whose object is visible for the
   first time, and pushes `[frame, main ms, render ms, first shows, phase, calls, triangles]`. The list walk is after
   the timestamp, so it is outside both timers.
2. Wrappers installed with the shipped profiler: `chunkBuild` (a `performance.now` pair around the shipped call, then
   a row with tile id, load number, meshes, groups, bytes and program counts), `blobDone` (records id, load, header
   layout), `texStep` (routes GL time to a `tex` row and calls the shipped `unit`).
3. In the shipped profiler's `unit`: program counts and per-tile parts of each warm unit.
4. A guard that throws unless `core`, sms=0, fly and fade=0.
5. `beforeWarm` assignment inside the shipped profiler's warm wrapper (the one changed line).

Effect on results (DEDUCED): none on scheduling, queues, selection or GL calls. Effect on timings: small and not
zero. Per frame one 7-element row and one array; per warm unit an O(tiles x selected x meshes) membership scan,
larger in the classic arm (more meshes), which sits inside the frame but after the unit's own timer; `unit(U.tex)`
updates `S.r1.units.tex` counters only. The larger overhead is the SHIPPED `prof=1` wrapper (two clock reads per
wrapped GL call, 2,251 draws per frame classic against fewer baked). So the fly arm measures the shipped reader
under `prof=1` plus these hooks, not an unprofiled reader; the notes say so. The overhead direction on the absolute
line is upward (conservative) for build and warm; the show excess subtracts the next five frames, so steady
overhead cancels there.

## 3. UV check (r24d_uv.mjs)

What it bounds (LOCAL-MEASURED, I re-ran it on the installed child: output byte-identical to `r24d-uv.json`, 12 s):
for all 1,790 class-2 draws, with material name, vertex count, format and rebased index sequence asserted equal, the
decoded per-vertex U and V (binary16 and float32 decoded to numbers) are identical between layout 0 and layout 2:
6,192,776 components, 0 changed, max 0. It uses the child's own worker handler, glue, WASM and tables with the
reader's options (`quant`, `half`, per-tile layout). With F8's extension the same holds for every draw that has UVs.

So the design 10(c) residual, as far as it concerns the stored texture-coordinate ATTRIBUTE, is bounded at zero.

What it does not bound (DEDUCED):
- Where the texture lands on screen. Positions differ between layouts by up to e0 + e2 (5.9 mm worst L1 tile,
  2.2 mm worst L2, from the c-2 review), so the interpolated coordinate at a given pixel moves with the geometry.
- Sampling: filtering, anisotropy, mip level (derivative-based, so it follows the moved geometry), the half-float
  attribute path on the Windows GPU, and the `uv2` alias that a grouped chunk sets when any of its materials has an
  AO map.
- Occlusion and depth ties between near-coplanar surfaces.
These stay with the three fixed visual pairs and the exact same-layout controls; the recipe says so (RUN.md:87).

## 4. Windows recipe (R2-4d_RUN.md)

Identifier grep over the 11 new files (IPv4, user names, home paths, host names, drive paths, ssh, tokens):
LOCAL-MEASURED, no IP, no user name, no host name, no home path. Two literals: a /tmp scratch path with a numeric
uid (line 7, F9) and port 8874 on loopback. The staged driver builds the interpreter path from the OS account at
run time and holds no literal name; it is already in the repo as a scratch text file.

Complete and safe, with the gaps listed as F9-F11:
- Exclusive window: required from the coordinator; two quiet samples, 3-minute polls, stop on contention, never stop
  foreign processes. Mechanical busy check covers only BeamNG and the STOP file (every 20 s); the rest is operator
  discipline.
- Fresh-folder guard, empty plans guard, exclusive plan creation, pins checked before and after, plan hash checked
  after, raw hashes written before reduction.
- Void conditions are listed; mechanical for retry, timeout, run error, core or worker failure, hidden run, load
  errors, incomplete inventory; not mechanical for console exceptions (F10).
- Abort: STOP file, driver cleanup in `finally`, Ctrl+C handler. Cleanup kills only the two child PIDs it spawned
  and removes only its own `mkdtemp` profile. No step deletes, installs, downloads or changes system settings.
  Chrome runs with `--no-sandbox` against loopback only. Server binds 127.0.0.1.
- Return list excludes machine identifiers, paths, account details and raw process lists.

## 5. Tests

- 10 tests, 10 pass. Deliberately invalid fixtures: 17 single-fault mutations of a fly result, 3 pixel faults,
  4 bad load sequences, 1 bad refusal, an incomplete plan, under-draw at the 1% boundary, speed-line boundaries
  (3 / 3.00001, increase 1, show 1.1, late 1). I confirmed the reducer also kills the mutations in section 1.
- Pixel reducer on REAL captures (LOCAL-MEASURED, saved local classic / bake results replayed by me): 526 / 1,594 /
  13,903 changed pixels, as in design 10.10(c); a one-byte change in the per-draw control is caught; an all-classic
  set is rejected.
- Weak points: F12. Fail-first is the greenfield form only.

## Residual questions for the coordinator

1. Which dt rule is the 4d rule (F1)?
2. May a pixel mismatch block the timing summary (F3)?
3. Is a steady-frame slowdown from coarser culling an acceptance item for bake, and at what tolerance (F4)?
4. `compiler/real/regions/fellspoint_place3_ground13r.json` is untracked and unrelated to this task; not reviewed.
