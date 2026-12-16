# R2-3j review: adaptive warm admission for `?sms>0` (learned draw cost and age override), additive `?fix=+14`

- Task: R2-3j-review. Role: reviewer, read-only. Date: 2026-12-16, about 7:56 AM EST. My model family differs from the implementer's (Codex).
- Scope: the uncommitted tree against HEAD d05b6fb. HEAD has no compiler changes since 9a5c0ed (`git diff 9a5c0ed HEAD --stat -- compiler/`
  is empty). Files reviewed: compiler/web/static/reader.js, compiler/tests/test_reader2_chunks.{mjs,py}, compiler/tests/test_reader2_prof.py,
  research/places/r2/R2-3j_NOTES.md and handoffs/R2-3j-1.md. For the motivation I also read handoffs/R2-3h-1.md, handoffs/R2-3i-win-1.md
  and reviews/R2-3gi-review.md.
- Conditions: `nice -n 19 taskset -c 15`, one test process at a time, all in the background. No GPU, browser or network. All scratch
  work stayed under the session scratchpad:
  - sim.mjs: an independent scheduler sim.
  - eqv.mjs: unit-sequence equivalence against HEAD.
  - fixparse.mjs: a parser matrix.
  - mutp.py: parser mutants.
  - compiler/tests/mut.mjs: a copy of the chunk test with my mutant table.
  - fx/: a copy of the test site, made of symlinks plus a copy of the wasm.

  The repo is unchanged apart from this file.

## Verdict: ACCEPT-WITH-RESIDUALS

There are no P1 findings:
- core=0, `fix=off`, sms=0 and an explicit `?warmn` all keep the scheduling HEAD had.
- The fix parser does what the notes say.
- The age override is bounded at max(B, min(2, smsnow)) for warm work only.
- The EMA is clamped and ignores empty and sub-tick samples.

One P2, **F1**, should be fixed or explicitly accepted before the commit. In my independent sim the new default is *worse* than HEAD's
24-cap default under one plausible workload: sustained, urgent load made of small chunks. The cause is an untrained 20 µs draw-cost
prior. The P3 items are test gaps, reporting and a headroom question for the Windows run.

## 1. Reproduced evidence

- LOCAL-MEASURED. I ran the required five-file pytest command exactly as given, with no preload, in the background on CPU 15: **112 passed,
  1 skipped in 144.72 s**, exit 0. This matches the handoff's count. The handoff's `/tmp/r23i/stdio.cjs` preload was not needed here.
- LOCAL-MEASURED. The street82 replay printed by my copy of the chunk test matches the notes:
  - 4 ms/MiB: 756→681 peak meshes, max age 58→41, due 9→7.
  - 1 ms/MiB: 681→374, 44→11, 7→0.
  - With sms off: 128 / 2 / 0.
  - The 13 lists total 33.431 MiB.
- LOCAL-MEASURED. `git diff --check` is clean. The changed paths are only the five allowed files. `compiler/real/regions/fellspoint_place3_ground13r.json`
  is untracked and dated 2026-12-11, so it predates this task and is untouched. The diff, notes and handoff contain no network addresses,
  IPs or usernames. The handoff names a temp path outside the repo (F8).

## 2. Unchanged paths (item 1)

- DEDUCED from the diff. Every new behaviour is gated on `WARM_AUTO` (core=1 and sms>0, with no finite non-empty `warmn`), on `CORE`,
  or on `CORE_REQUESTED&&!OLD`. Under core=0 the warmRun body takes the HEAD branch. `warmRun`'s new third argument is unused. Without
  `WARM_AUTO`, `aged` is false, `uploadMs===d`, and `learnWarmDraw` is never called. `WARM_N` only matters inside `if(CORE)`.
- LOCAL-MEASURED (eqv.mjs). I ran the real `warmRun`/`streamStep` of HEAD and of the working tree on a random mixed workload:
  - chunk and non-chunk meshes;
  - random costs and per-frame priorities;
  - a warmRate trace;
  - 3 seeds each.

  The unit sequences hash **identically** for:
  - `core=0` and `core=0&sms=1.5&smsnow=3`;
  - `core=1` with sms absent or `sms=0` (warmStep path, 96 cap);
  - `core=1&sms=1.5&warmn=24` (with and without smsnow; this is HEAD's sms default);
  - `&warmn=96` and `&warmn=24&warmiso=0`;
  - `core=1&sms=1.5&fix=off`.

  Only the new default `core=1&sms=1.5&smsnow=3` differs, which is intended.
- LOCAL-MEASURED. `test_core_default_off_replay` (raw core-off against 126e41f) and the chunk test's "legacy replay" (explicit warmn=24
  against 282980f) pass.
- LOCAL-MEASURED (fixparse.mjs). With core=0 the parser output is identical to HEAD for all 27 inputs listed in section 4.

## 3. Learned cost model and age override (item 2)

Code facts (DEDUCED):
- `drawMs` starts at 0.02 ms.
- Each sample is `(ms-0.15)/count`, clamped to [0.002, 0.25]. The EMA weights are 0.7/0.3.
- Samples are taken only from units with `b===0`: chunk continuations, with no upload.
- `count===0` and `ms<=0.02` are skipped. NaN fails `ms>0.02`, and Infinity clamps to 0.25.
- `warmRate` stays finite because `uploadMs>=0.02` and the existing [32768, 8388608] B/ms clamp still applies.
- Admission is `0.15 + (n+1)·drawMs + bytes/warmRate <= left`. Only the forced first draw is exempt from it.

Age override (DEDUCED):
- "Aged" means some queued chunk tile has `frameNo-warmF>=4`.
- An aged frame raises only the warm stage's `left`, to `max(B, min(2, SMS_NOW))` minus the work already done this frame. The later
  tex and build loops still compare against `B`, and since `did>0` they stop.
- The byte ceiling becomes 2 MiB, still inside the joint time test.

So the extra allowance is at most `2-B` ms (0.5 ms at sms=1.5) plus one indivisible draw. It is zero when smsnow is absent (`SMS_NOW==SMS`).
It can never lower sms or smsnow. Evicted tiles are spliced out of warmQ under CORE, so a stale entry cannot keep `aged` true. A reload
re-stamps `warmF`. Tiles in waitT (textures) are outside warmQ, so the texture gate is unaffected.

The independent sim (sim.mjs) runs the real functions with cost models that need not match the scheduler's. It reports max age in frames,
tiles due at the deadline, peak queued meshes, and frames over the modelled allowance (excluding single-draw units). Arrivals are 13 tiles
at the street82 frame offsets. LOCAL-MEASURED / ESTIMATE:

Shape A: 12 chunks × (1 upload of 110–330 KiB + 4 continuations) per tile.

| case | HEAD default (=warmn 24) age / due / peak / over | new default age / due / peak / over |
|---|---|---|
| R1 model, 4 ms/MiB | 59 / 9 / 635 / 0 | 55 / 8 / 580 / 0 |
| R1 model, 1 ms/MiB | 12 / 0 / 245 / 0 | 8 / 0 / 200 / 0 |
| fixed 0.05, draw 0.01, 2 ms/MiB | 30 / 5 / 475 / 0 | 23 / 3 / 395 / 0 |
| fixed 0.3, draw 0.02, 6 ms/MiB | 113 / 11 / 684 / 2 | 122 / 10 / 664 / 2 |
| ±50 % cost noise | 49 / 9 / 630 / **16** | 45 / 8 / 545 / **21** |
| sustained, tile every 4 frames, urgent | **36 / 3 / 485** / 0 | **68 / 4 / 880** / 0 |
| sustained, every 4 frames, not urgent | 547 / 11 / 3460, not drained | 396 / 9 / 2875, drained |

Shape B: 5 chunks × (1 upload of about 530 KiB + 11 continuations). This is closer to the fixture's 190 chunks / 2251 draws.

| case | HEAD | new |
|---|---|---|
| R1 model, 4 ms/MiB | 64 / 8 / 587 | 50 / 8 / 587 |
| sustained, every 4 frames, urgent | 214 / 7 / 2087 | 88 / 5 / 1080 |
| ±50 % noise, over-allowance frames | 6 | 13 |

**Outlier (LOCAL-MEASURED).** I added 60 ms to the first continuation-only unit:
- `drawMs` went 0.02 → 0.089 (the 0.25 clamp holds).
- It decayed back below 0.02 within 6 units and to 0.0045 within 11.
- Age and due were no worse than without the spike.

The estimate is dented briefly but not poisoned.

## 4. Fix parser (item 3)

LOCAL-MEASURED (fixparse.mjs: the parser and note block extracted from HEAD and from the new tree, 27 inputs).

Additive form, core=1:
- `+14` and `%2B14` → 1,2,10,14.
- `+14,+13` → 1,2,10,13,14. `+14,+15` → 1,2,10,14 (15 is unknown and ignored, as in HEAD).

Absolute lists, core=1:
- `14` → 1,2,14 plus the note. `10,14` → 1,2,10,14.
- `all` → 1–9 plus the note. Empty `fix=` → 1,2 plus the note.

Off and junk:
- `off` → none. `+14,off` → 14 only, as in HEAD.
- `OFF` and `junk` → 1,2 plus the note.

Repeated parameters: the first value wins, as in HEAD.
- `core=1&fix=+14&core=0` → core stays 1, giving 1,2,10,14.
- `fix=8&fix=+14` → absolute 8.

Core=0: `core=0&fix=+14` → 1,2,14, the same as HEAD.

The implied 10 is kept only for the additive form or when `fix` is absent. `fixesEffective` and `p.fixes` reporting is unchanged in code,
and the prof precedence test checks it (bootCompileMs only with 14, a single compile).

Oddities (P3, F7). Two leading pluses (`fix=++14`, decoded as two spaces) or `%20%2014` count as absolute and print the note. `+0x0e` and
`+1e1` are accepted numerically, as they were in HEAD.

## 5. Mutation (item 4)

LOCAL-MEASURED. I wrote the reviewer mutants below myself. Each was applied once (the string matched exactly once). The chunk-test
mutants ran `boundaries()` plus the street82 block. The parser mutants ran the repo's fix-precedence expectations through
`prof.simulate(query, mutated_source)`. Codex's own 22-mutant loop also passes inside the green suite.

| # | mutant | result |
|---|---|---|
| M1 | EMA clamp off | killed (upper clamp) |
| M2 | age ceiling unbounded (1e9) | killed (frame allowance) |
| M3 | draw budget off by one (`sel.length*drawMs`) | killed (learn continuations) |
| M4 | age threshold 3 | killed (aged ceiling) |
| M5 | `warmn` override ignored | killed (fixed override) |
| M6 | default flipped back to `SMS>0?24:96` | killed (mesh cap) |
| M7 | always aged | killed (aged ceiling) |
| M8 | learn on upload units too | killed (backlog reduction) |
| M9 | forced-first exemption removed | killed (drain) |
| M10 | no fixed subtraction in rate sample | killed (street82 age bound) |
| M11 | aged byte ceiling 4× | killed (aged ceiling) |
| M12 | sticky `hasChunk` cap dropped (non-chunk after chunk uncapped) | **SURVIVED** → F3 |
| M13 | drawMs init 0.002 | killed (empty sample) |
| M14 | ceiling from SMS, not SMS_NOW | killed (age boost) |
| M15 | EMA weights swapped | killed (upper clamp) |
| M16 | `warmF` stamped on non-chunk tiles too | **SURVIVED** → F4 |
| M17 | time test `>=` instead of `>` | survived (equivalent boundary, no action) |
| M18 | fixed reserve 0 | killed (lower clamp) |
| M19 | tiny-sample guard removed | killed (empty sample) |
| P1 | additive treated as absolute | killed (`&fix=+14`) |
| P2 | implicit 10 dropped | killed (`''`) |
| P3 | implicit 10 for every list | killed (`&fix=`) |
| P4 | note removed | killed (KeyError notes) |
| P5 | `+` only, decoded space not accepted | killed (`&fix=+14`) |
| P6 | `!OLD` guard removed from implicit 10 | **SURVIVED** → F5 |

Total: 21 of 25 killed, 1 equivalent, 3 real gaps.

## 6. Findings

**F1 (P2). The untrained draw-cost prior makes the new default worse than HEAD under sustained, urgent load made of small chunks.**

What happens:
- `drawMs` learns only from continuation-only units (`b===0`).
- When chunks are small and each has few draws, almost every unit carries an upload. The estimate then stays at the 0.02 ms prior,
  10× R1's 0.002 ms. My sim's shape A ends with `drawMs=0.02` exactly.
- With smsnow=3 and urgent tiles, B=3 is already above the 2 ms age ceiling, so the override adds nothing. Throughput is then simply
  lower than HEAD's 24-cap plus byte limit.

Evidence (LOCAL-MEASURED, shape A, tile every 4 frames, urgent):
- Max age 68 against HEAD's 36, peak 880 against 485, due 4 against 3.
- With the prior set to 0.002 (scratch variant) the new code beats HEAD: age 33, peak 440.
- Shape B and the street82 lists do train (drawMs about 0.002) and improve.

Why it matters: R2-3j's goal is that the backlog cannot build. That holds for the measured Fells shape but not universally. The default
for `sms>0` changes silently.

Exact fix, either of:
- (a) Start `S.core.drawMs` at 0.005 and make the 'learn continuations' and 'draw budget' expectations follow it.
- (b) Also learn from upload units using the residual
  `s=(d-WARM_FIXED_MS-b/S.r1.warmRate)/warmSel.length`, with the same clamps and a lower weight (0.1). Keep the continuation-only
  sample at 0.3.

Then add a sustained small-chunk fixture to `boundaries()`: 13+ tiles of 12×(1 upload + 4 zero), one every 4 frames, urgent. Assert
that the new default's max age and peak are no worse than `&warmn=24` on the same arrivals. Fail-first: the current code gives 68
against 36.

**F2 (P3). The adaptive packing leaves no headroom.**

Under ±50 % cost noise there are more over-allowance frames than HEAD: 21 against 16 (shape A) and 13 against 6 (shape B). The worst
overshoot is similar (about 1.8 ms). This is expected, because admission fills to the predicted edge. Don't change it blind. Record
over-allowance warm units on Windows. If late frames appear, admit to `0.85*left`.

**F3 (P3, test gap, M12).** No test pins the 96 cap for non-chunk meshes that follow a chunk in the same adaptive selection. Add
`batch('&sms=10', 1, ...Array(100).fill(0))` where every mesh after the first has `chunk=false`, and expect `[96, 5]`.

**F4 (P3, test gap, M16).** The replay fixture sets `warmF` itself, so the `load()` stamp is untested. In the boot part of the chunk
test, under `core=1&sms=1.5`, assert two things:
- A loaded chunk tile has `warmF===frame` at load.
- A JS-fallback tile (for example the `bad blob` or `parts` fault path) has `warmF===undefined` and so never triggers `aged`.

**F5 (P3, test gap, P6).** Add `("&fix=+14,off", [14])` to `test_core_fix_precedence`. Without the `!OLD` guard, 10
(matrixAutoUpdate off) would switch on in the old path.

**F6 (P3, reporting).** The result cannot show whether adaptive mode or the override was active. Add the following counters, so the
Windows run can check the mechanism and not just the outcome:
- `S.core.warmAuto` (boolean).
- `S.r1.agedFrames`: frames where `aged` raised `left`.
- `S.r1.warmAgeMax`: the frame age at service.
- The final `drawMs` (already present).

**F7 (P3, parser and docs).** `fix=++14` and `%20%2014` are absolute (only one leading `+` or space counts). The note covers it.
Document this in the comment, or accept `/^[+ ]+\d/`.

**F8 (P3, hygiene and shared state).**
- (a) The handoff relies on an out-of-repo temp preload. My run passed without it, so simply drop that mention.
- (b) In adaptive mode `S.r1.warmRate` excludes the 0.15 ms fixed cost. In shape A at 1 ms/MiB it reached 1,048,572 B/ms, against
  HEAD's 863,448. JS-fallback units in the same core=1 session use that rate with no fixed term, so they can overshoot by about
  0.15 ms. Fix: keep a separate `S.core.uploadRate` for adaptive admission and leave `S.r1.warmRate` with HEAD's semantics.

## 7. Residuals (not blocking)

- DEDUCED, from Codex's arithmetic, which I reproduced. The 4 ms/MiB street82 stress case still leaves 7 tiles due. 33.4 MiB needs
  about 134 ms of upload against at most 90 ms before the deadline, so no warm scheduler can meet it at that rate.
- Windows late frames, shader reuse, pop and tail latency for `core=1&sms=1.5&smsnow=3`, with and without `warmn=24`, are unmeasured.
  So are real draw and fixed costs, and timer resolution. The admission test is an estimate, not a wall-clock guarantee.
- The age threshold counts frames, not ms, so at 144 Hz it fires after about 28 ms and at 60 Hz after about 67 ms.
