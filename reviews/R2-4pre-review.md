# R2-4-pre review: count tool, probe patch generator, fake-GL tests, Windows recipe

- Task: R2-4pre-review. Role: reviewer, read-only. Date: 2026-12-16, 9:40 AM EST. Implementer: Codex (uncommitted work).
  This review is from a different model family.
- Scope (untracked files): research/places/r2/tools/{count_draws.mjs, make_probe_site.py, R2-4pre_RUN.md},
  research/places/r2/R2-4pre_NOTES.md, compiler/tests/{test_r2_count.py, test_r2_probe.py}, handoffs/R2-4pre-1.md.
  Spec: R2-4_DESIGN.md sections 0, 1.6, 3.3-3.6, 4.1, 4.3, 4.4 and 10, plus reviews/R2-4-design-review.md.
  Context: reader.js (HEAD sha256 f9124e06..., the same at 093e794 and HEAD 099d389), make_site_r2.sh,
  results_r2_3i_win/{analysis_p.txt, SUMMARY.txt, tools/r23i_drive.mjs, tools/gen_plans_r23i.py, tools/analyse_r23i.mjs},
  and the vendored three r147 build (renderBufferDirect, projectObject and overrideMaterial read in the minified source).
- Conditions: CPU only, `nice -n 19 taskset -c 15`, one run at a time in the background, no GPU, browser or network.
  Scratch: `/tmp/claude-1000/-home-tecnagamer-Documents-open3dearth/8a88a05b-3176-41c7-b985-71d6af2ca9bc/scratchpad/`
  (cnt/ holds the count mutants and mut.out; pm/ holds the probe mutants and pmut.out; pbase/ holds a generated probe site).
  I changed nothing in the repo except this file. reader.js sha256 is f9124e06... before and after all runs.
- Labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION.

## Verdict: CHANGES-REQUIRED

The count tool and the patch mechanics are sound. The count tool reproduces section 0 exactly, its asserts catch real
input faults, the patch applies only to the pinned reader, and P0 replays the unpatched reader exactly in the fake-GL
fixture. Two problems would make the expensive Windows window unable to answer the decision as the coordinator framed it:

- The show-cost accounting lets upload-only warm (P3/P4) hide deferred first-use work. Decision 10.4 forbids exactly that
  (finding 1).
- Program compiles are not recorded per unit, and the cheap shader is not precompiled. This leaves U1 and the falsifier
  "largest non-compile unit > 2 ms" undecidable from the rows (finding 2).

Both need small fixes to the patch and recipe before the window. Neither requires redesign.

## 1. Reproduced evidence (LOCAL-MEASURED)

| Check | Result |
|---|---|
| Requested pytest (`test_r2_count.py`, `test_r2_probe.py`, `test_reader2_chunks.py`) | **23 passed in 73.47 s**, exit 0 (handoff says 213 s under load 29) |
| count_draws.mjs on build 5b04c17b6c86582b (11 s) | tiles 33, L2 25, draws 2,251 (26/36/2,189), classes 443/18/1,790, groups 1,319, pairs 870, medians [99, 59, 42, 15], max [135, 81], materials 205, total 80,507,314 B, L2 75,453,872 B, promotion 5,339,168 B, **+7.08 %**, large 6, largest 77,051 |
| Extents not asserted (printed only) | L0 GEO2 400.612, L0 HGRD 368.001, L1 GEO2 390.388, L2 GEO2 156.557, L2 fac 160.084 m. Divided by 65,535 these give 6.113 / 5.615 / 5.957 / 2.389 / 2.443 mm, which equals F9 |
| Material flags | used 205: 0/0/6/**9 under/11 double**. Library 208: 0/0/6/11/14. Codex is right: design F9 and 4.3 "11 under" describe the library, not the used set |
| Generated probe site | reader.js is a regular file, mode 0600, **sha256 8b4a47b928f650cb86f3ab7a42ba956f84ada1d485c88e703f5d8fe3d3d24444** (deterministic from f9124e06...). The repo reader is unchanged |
| WASM for the recipe | `<data>/r2win/bin/o3e_reader.wasm` sha256 6c9e5281...cdac1, the R2-3c/3i binary |
| r147 group semantics (vendored min.js) | renderBufferDirect draws `[max(drawRange.start, group.start), min(drawRange end, group end))` and returns when the count is < 0. projectObject pushes one item per group for material arrays. overrideMaterial replaces the material per item but **keeps the group items**. So `x.material = cheap` is needed to collapse the groups, and the patch does it |
| core_glue chunk validation | `d.idxStart === ni` and `d.vtxBase === nv`: draws are contiguous and ordered inside a chunk. P1a's `setDrawRange(ds[0].idxStart, Σ idxCount)` therefore covers every group exactly (DEDUCED) |
| 24-mesh 0-byte 7.1 ms unit (V11 f723, tile 2_0_-1) | Tile 2_0_-1 has **120 draws = 96 + 24**. The unit is exactly the tail after the WARM_N = 96 object cap. With 0 chunks and 0 bytes, every tail mesh is a wb = 0 continuation whose chunk was uploaded in the first unit. This strengthens the note's "continuation" reading (DEDUCED). The 7.1 ms, about 300 us per draw against an estimated 25, stays unexplained |

## 2. Findings

### P1 (block the Windows window until fixed)

1. **P1: show-cost accounting can hide deferred first-use work in P3/P4, against decision 10.4.**
   - RUN.md defines show cost as "first visible main work minus median run-phase main work". NOTES admits that
     prof.main "measures visibility in the selection, not guaranteed first rasterization of every culled mesh".
   - Three channels hide cost:
     - (a) In P3/P4 the real-program VAO and ANGLE input-layout work happens when a mesh is first DRAWN. Meshes of a
       new tile that the frustum culls in its show frame pay this in later frames. Nothing charges those frames. The
       amount at stake is up to 99 x 6-9 us = 0.6-0.9 ms per tile (design 3.3), about the 1 ms show bound itself.
     - (b) The show frame's main work also contains warm, build and texture units of OTHER tiles that run earlier in
       the same frame (warmStep comes before render). At street 30 with cap 96 this coincidence is common. P0's warm
       units are the largest, so P0's show cost is inflated. That makes "show increase vs paired P0" for P3/P4 look
       smaller, and it double-counts warm that the line already contains.
     - (c) Tiles first shown in boot or settle have no run-phase show. The rule for them is unstated.
   - The fake-GL fixture cannot see (a), because it never culls.
   - Exact fix (recipe and reducer; the patch already records the inputs):
     - Show excess per tile = `render_ms(f_show) − median render_ms(f_show+1 .. f_show+5)`. This is prof.main
       column 2, which excludes units. Also report the main-work variant after subtracting the frame's own `p.units`
       rows (same `r[1]`) from column 1.
     - Add a run-level deferred term: for every run-phase frame with outside-unit `prof.frames[*][10]` (nVao) > 0,
       charge `max(0, outsideGL_ms − median outsideGL_ms of frames with nVao = 0)`. Sum these over the run, divide by
       the L2 tiles shown, and add the result to the per-tile line of EVERY arm, P0 included. Report outside nVao
       totals per arm. P0 should show only shadow-pass VAOs.
     - The per-tile p50 is over L2 tiles first shown in the run phase, for all arms alike. Report boot-shown tiles
       separately.
     - Optional and stronger: in probeShow, also push the outside-unit nVao of the frame, so the attribution needs no
       join.
2. **P1: program compiles are invisible in the rows, and P3/P4's cheap ShaderMaterial is compiled inside the first warm
   unit of every run.**
   - Fix 14 precompiles only library materials (bootPrograms 10). `cheap` is linked at its first use, inside a warm
     unit that counts toward that tile's line and toward the unit maximum. R2-3i saw 0.75-0.95 s cold and several ms
     warm for first-use compiles.
   - No wrapped call or column records program creation. "Count actual program changes including the cheap shader's
     first use" (RUN.md) and falsifier 3.6 "largest unit without a program compile > 2 ms" therefore cannot be
     evaluated from the JSON. U1 for P3 could fail on a one-off link that a shipped `?warmup=1` would do at boot.
   - Exact fix in FLAGS/PROFILE:
     - Precompile `cheap` at boot: create it eagerly, and when `shaderQ` empties, or in the first `probeWarm` call
       outside any unit, call `renderer.compile` on a 1-triangle mesh using it.
     - Record `renderer.info.programs.length` before and after every unit. Append it to the unit's `p.parts` entry,
       or keep a parallel `p.programs` array aligned like `createBuffer`.
     - The reducer then classifies compile units exactly and applies 3.6 and U1 to non-compile units.

### P2 (fix before the numbers are used)

3. **P2: cross-arm comparisons are not same-window.**
   - The plan runs arms in blocks: P4 x3, then P1a x3, and so on, each block with its own P0.
   - Decision inputs that compare treatment arms (P1a − P2 ≥ 1 for bind share, P3 vs P1a > 0.5) therefore cross blocks
     tens of minutes apart. Each A also always precedes its B, so the pair has a fixed order bias.
   - Fix: interleave by rep, e.g. for rep in 1..3: `P0, P4, P0, P1a, P0, P1b, P0, P2, P0, P3`, rotating the treatment
     order each rep (Latin square). At 82, keep oracle + stream pairs adjacent.
   - Compute every arm as a delta to its adjacent P0. Compute cross-arm decisions as differences of those deltas, and
     report the raw cross-block difference beside them.
4. **P2: an unpatched or half-made site would pass the recipe's hash check, and stale results would pass the reducer.**
   - If `node --check` or anything after make_site_r2.sh fails, make_probe_site.py leaves the directory with
     reader.js still a symlink to the repo reader. The unpatched reader silently ignores `?probe=`, so "P1a" would
     run P0.
   - RUN.md says "verify both hashes" but gives no expected values.
   - Fix:
     - On any exception after make_site_r2.sh, `shutil.rmtree(args.site)`.
     - Write the expected hashes into RUN.md: reader.js `8b4a47b9...d3d24444` and wasm `6c9e5281...cdac1`.
     - Assert `not islink(reader.js)`.
     - Reducer: reject any result whose `prof.arm` is missing or differs from the query's `probe`.
5. **P2: count tool, F9 class-union steps and the 160.1 m extent are not asserted exactly (acceptance 4.3).**
   - Mutants S5 (extent x0.5) and S11 (extent x0.9995) survive, because the only check is `extents['2/2'] <= 160.1`.
   - Fix: `assert.deepEqual(Object.fromEntries(Object.entries(extents).map(([k,v])=>[k,+v.toFixed(3)])), {'0/0':400.612,'0/1':368.001,'1/0':390.388,'2/0':156.557,'2/2':160.084})`,
     plus the derived steps `[6.113,5.615,5.957,2.389,2.443]` mm (extent / 65,535).
6. **P2: the fake-GL renderer ignores drawRange for group items, unlike r147.**
   - Mutant M2 (P1a drawRange count − 3, which clips the last group on real r147) survives.
   - Fix in the JS fixture: intersect each group with drawRange as r147 does, and skip a non-positive count. My strict
     harness does this, and all six clean arms still pass while M2 is killed.
7. **P2: P1b's byte term and the oversize-alone rule are never exercised.**
   - The fixture's chunk bytes are tiny, so mutant M4 (0.28 → 0.028 ms/MiB) survives.
   - Fix: add a fixture tile with one chunk of about 1.7 MiB (predicted > 0.8 ms alone) and two of about 1 MiB.
     Assert the unit split, assert that the oversize chunk goes alone, and assert `parts` bytes per unit (this also
     kills M11).
8. **P2: no reducer exists.**
   - RUN.md hands the operator about 15 prose rules (attribution bounds, show excess, least-squares fit, coverage
     checks) to implement during the window.
   - Fix: commit `analyse_r24pre.mjs` with fixture tests (invalid fixtures: a missing arm, `prof.arm` mismatch,
     dropped rows, a missing show, a mixed unit), and review it before the numbers feed 4.4. The raw JSON is kept, so
     this need not block starting the window once findings 1, 2 and 4 are fixed.

### P3 (correct; no gate)

9. test_r2_count.py's two "mutants" mutate the summary dict and re-run `assert.deepEqual`. They test node's assert, not
   the tool. Replace them with input mutants as in my kill table (I1-I8: scratch site with a flipped flag, a dropped
   node, a duplicate id, wrong build, an injected duplicate mesh or shared material).
10. Test gaps (code correct by reading):
    - P2 identity: M9 (distinct asphalt instances with the same name) survives. Add
      `new Set(meshes.flatMap(x=>x.material)).size === 1`.
    - Box minimum: M10 survives. Assert `boundingBox.min`.
    - Flag validation: M12 (drop the `!CORE` clause) survives. Add negative runs for `probe=P5`, no `core`, `sms=1`,
      `warmn=24`, `fix=10`, `prof=0` and `fade=1`.
11. Build rows time only `chunkBuild`. The rest of the synchronous load continuation scales with object count and is
    timed by no row: blobDone, `o.updateMatrixWorld(true)`, `freezeTile`, and the warmM traverse. This biases AGAINST
    P1a (it understates the saving) and is the same for all arms. Either time the whole `t2..t3` block as one extra
    row per tile, or state the bias in NOTES.
12. With the probe flag check, `prof=1` is mandatory at 82. GL wrapping adds per-call overhead, so late frames and p99
    are not comparable with R2-3i's prof-off timing runs. Treat it as a conservative bias, and compare 82 m/s only
    within this window.
13. RUN.md and the handoff say "HEAD 093e794". Pin by reader sha256 f9124e06... instead, which is also unchanged at
    HEAD 099d389. Design F9 and 4.3 should state the populations: used 205 has 9 under and 11 double; library 208 has
    11 and 14 (coordinator edit). Design 4.1 names the tool `r2_merge_count.mjs`; it is count_draws.mjs. The window is
    72 runs, not the estimated 27 runs and 45 min; tell the owner the GPU window is about 2x longer.
14. The generated reader.js is mode 0600 (NamedTemporaryFile). chmod it 0644 before the replace, to match the linked
    siblings.
15. Isolation checklist for RUN.md:
    - At start: tasklist shows no BeamNG and no other GPU application.
    - Power plan, driver version and GPU name are logged.
    - The display stays on.
    - Any STOP or busy abort voids the whole plan rather than being trimmed.
    The driver's busy check (BeamNG tasklist every 20 s, STOP file) is kept, and that part is fine.

## 3. Answers to the review questions

- (1) Count tool: reproduces every section 0 number (table above). The exact-summary asserts bite: 8 source mutants and
  8 input mutants were killed. The exceptions are the one-sided extent check (finding 5) and two guards that real data
  cannot trigger (S9, S10), which input mutants I6-I8 show do fire.
- (2) Probe patch:
  - It applies only when the reader sha equals f9124e06..., and each anchor must occur exactly once. It replaces the
    site's symlink by rename and never opens the repo reader for writing: the fixture checks the repo bytes before
    and after, and so did I.
  - **P0:** the fake-GL replay is byte-identical to the unpatched reader in GL trace, warm rows (including mocked
    times, which proves no extra clock calls inside warm units), frames, methods, mesh shapes and stats.
  - **P1a groups:** `addGroup(idxStart, idxCount, k)` with a dense array, one entry per group. There are no degenerate
    groups (glue requires idxCount > 0). Indices are shared u16/u32 per chunk, and u32 chunks are single-draw (glue).
    The drawRange covers the groups (contiguity). Render order is the r147 opaque sort by material.id: sane, with no
    transparent materials (the patch throws on transparent or alphaTest). Picking walks groups but on misplaced
    geometry: probe only.
  - **P2:** one module-level instance (`shared ||=`, and material() caches as well), so one program. The isolated
    share includes program, uniform and texture binds and polygonOffset/cull state, and also changes the sort to z
    order. The NOTES caveat is adequate.
  - **P3/P4:** upload-only warm through `overrideMaterial` plus `x.material = cheap` (collapses the groups) and a
    3-index range. Everything is restored in finally, and that restore path is fixture-tested. The real VAO and
    input-layout cost moves to first draw, recorded in prof.frames and prof.main, but see findings 1 and 2.
  - **Rows:** build rows are added in EVERY probe arm with one definition (per chunkBuild call). Warm rows are
    unchanged. Parts align by ordinal.
  - **Flags:** probe requires core=1, prof=1, sms 0, fade 0, warmn 96, warmmb 4, warmiso off, and fixes exactly
    1,2,10,14. A bad value throws at load, which fails loudly.
- (3) Recipe:
  - Reps 3, streets 30/82 and arms per 4.1 are correct. The thresholds match 4.4 and decision 10 (B, C, D, E, U1, the
    conflict note on the 3.6 saving rule).
  - Recording and coverage checks are good. There is no IP or username in the new files (grep). The driver keeps the
    BeamNG/STOP check.
  - Order and cross-block issues are in finding 3, the hash issue in finding 4, and isolation in finding 15.
- (4) 7.1 ms unit: the note's reading is supported, and strengthened by 120 = 96 + 24. It correctly stays "unexplained,
  needs trace". Step 0.2 is not done (no raw rows on this machine). RUN.md puts it first. Make it an explicit gate: no
  plan starts until the V11/V8 rows over 2 ms are read and recorded with nVao/nDraw/drawMs/nTex/texMs/mipMs and the
  adjacent units.
- (5) Tests: 23 pass. My 33 mutants are tabled below. Survivors map to findings 5, 6, 7 and 10.
- (6) Hygiene:
  - The new files are only in the allowed paths. compiler/real/regions/fellspoint_place3_ground13r.json is untracked
    since 2026-12-11 (mtime), predates this work and was not touched; stage by explicit path, never `git add -A`.
  - No network calls in the new tools.
  - Scratch sites live under TMPDIR or the session scratchpad. make_site_r2 writes run.log under `<data>/r2` (outside
    the repo).

## 4. Kill table (LOCAL-MEASURED; one substitution each)

Count tool (real data, scratch copy with absolute imports; inputs via scratch sites linking the real objects):

| # | Mutant | Result |
|---|---|---|
| S1 | median index 12 → 11 | killed (summary) |
| S2 | L2 bytes from L1+L2 | killed |
| S3 | pairs not counted | killed |
| S4 | promotion bytes x4 | killed |
| S5 | extent scale x0.5 | **survived** (finding 5) |
| S6 | HGRD merged into GEO2 | killed |
| S7 | median facade/geo swapped | killed |
| S8 | u32 check expects u16 | killed |
| S9 | duplicate-format guard removed | survived on real data (guard; see I6, I8) |
| S10 | shared-material guard removed | survived on real data (guard; see I7) |
| S11 | extent x0.9995 | **survived** (finding 5) |
| I1 | used material asphalt double = true | killed (usedFlags) |
| I2 | unused material under flipped | killed (libraryFlags) |
| I3 | last index node dropped | killed |
| I4 | duplicate node id | killed |
| I5 | wrong build in index | killed |
| I6 | duplicate facade mesh injected | killed ("duplicate") |
| I7 | geo material = facade material | killed ("shared") |
| I8 | float part flagged half | killed ("duplicate") |

Probe (existing fixture / strict fixture with r147 drawRange intersection, P2 identity and box-minimum asserts):

| # | Arm | Mutant | Existing | Strict |
|---|---|---|---|---|
| M1 | P1a | materialIndex always 0 | killed | killed |
| M2 | P1a | drawRange count − 3 | **survived** | killed |
| M3 | P1a | uv2 not set for aoMap | killed | killed |
| M4 | P1b | byte term 0.28 → 0.028 | **survived** | **survived** (finding 7) |
| M5 | P1a | group cap WARM_N + 50 | killed | killed |
| M6 | P0 | build rows only in grouped arms | killed (TypeError crash) | killed (crash) |
| M7 | P4 | overrideMaterial not set | killed | killed |
| M8 | P1a | main time = render time | killed | killed |
| M9 | P2 | distinct asphalt instance per group | **survived** | killed |
| M10 | P1a | bounds from qmax only | **survived** | killed |
| M11 | P1a | parts bytes always 0 | **survived** | **survived** (finding 7) |
| M12 | P0 | `!CORE` dropped from flag check | **survived** | **survived** (finding 10) |
| M13 | P3 | first-show memo keyed by node | killed | killed |
| M14 | P3 | wb on every sub-chunk | killed | killed |

The strict harness passes all six clean arms, so its extra asserts are not false positives.

## 5. Limits

- No GPU, browser or Windows run. Real r147 rendering was read from the minified source, not run. The fake GL cannot
  show culling, ANGLE input-layout cost or compile time.
- The deferred first-use magnitude in finding 1 is an ESTIMATE from design 3.3.
- The V11/V8 raw rows are not on this machine, so the 7.1 ms cause remains unknown.
