# R2-3a-review · M1 GL-call profile (`?prof=1`) and the early JS-control tools · Claude (Opus, reviewer; implementer was Codex) · 2026-12-15, 10:40 PM EST

**Verdict: ACCEPT-WITH-RESIDUALS.** With prof off the reader behaves the same as HEAD. The wrappers keep return values,
`this`, arguments and exceptions. Byte accounting is right for every form that three r147 uses on this path, and
unit/frame attribution is correct. The tools work CPU-only and do not clobber anything. No P1. Fix the two P2 items
before the GPU runner starts (P2-2, P2-3) or record them in the run log. P2-1 is a gap in the test oracle, not a code
defect: 4 of my 15 mutants survive.

Scope: `git diff HEAD -- compiler/web/static/reader.js` (+56 lines), compiler/tests/test_reader2_prof.py,
research/places/r2/tools/{gen_plans_r2.py,make_site_r2.sh,analyse_r2.mjs}, and handoffs/R2-3a-1.md. I checked them
against R2-3_DESIGN.md 4.3/5.2 (T-R8) and R2-3_RUN_PLAN.md 0-3. The working-tree changes in tile_worker.mjs and
native/ belong to R2-3b and are out of scope, except where noted in P2-3. I worked read-only and wrote only this
file. The scratch harnesses are in /tmp/claude-1000/-home-tecnagamer-Documents-open3dearth/8a88a05b-3176-41c7-b985-71d6af2ca9bc/scratchpad/rev.
Everything ran under nice 19. Load average was about 1.0. There was no HOLD, no browser, no GPU and no network.

## 1. Evidence (LOCAL-MEASURED unless labelled)
- **Regression command from the brief**: test_reader2_prof + test_reader0_fly + test_reader1_stream gave **52 passed, 1
  skipped in 25.1 s**. On its own, test_reader2_prof gave 6 passed (test_early_window ran).
- **prof off = HEAD (T-R8)**: I ran the simulation, using the test's own harness, with `git show HEAD:reader.js`
  against the working tree on 5 queries: street 82 sms=1.5; 13.9 defaults; 30 sms=1&smsnow=3&core=1; 30 fix=off;
  30 oracle. With trace=1, the full serialized output (requests, units, trace, result) was **identical** in all 5.
  The only key I dropped was the harness's own `coreOn`.
- **Diff read (prof off)**: the always-on additions are two constants parsed once, one `S.core` object at load, and
  `if(PROF)` at start() and at flyEnd. No per-frame cost, no changed default, no wrapper. `S.core.why` turns
  'unavailable' for `core=1`. That is in design 4.3 and changes no behaviour.
- **Direct wrapper harness** (I extracted installProfile and used a fake GL):
  - Return value, `this` (also with `.call(other)`), argument count and a thrown error all came through unchanged.
  - Bytes: Float32Array(4)=16, ArrayBuffer(10)=10, DataView(7)=7, size-only `bufferData(t,1024,u)`=0, null=0. All
    correct.
  - Counts: method totals include the throwing call (by design, try/finally). The 5-argument
    `bufferSubData(t,off,arr,srcOff,len)` form counts the whole array (206 B instead of 16 B). See P3-1.
- **Attribution**: GL time inside a unit goes to that unit's row. Everything else in the frame (render, late texture
  binds) goes to the frame row. Each stream step and each unit starts a fresh row, and the frame row is renewed
  every frame. Build units carry 0 GL calls, because three uploads lazily. That is correct. GL never runs in
  workers, so async worker or queue boundaries cannot mis-attribute GL work (DEDUCED). In the simulation the warm
  tile from `find` always equals `warmTiles[0]`: 0 differences across 7,614 units at 13.9/30/82, with 16/17/17
  multi-tile units.
- **Timer coarsening**: analyse_r2 fits unit totals `u[4]` (from `unit()`) on bytes in MB, meshes and 1, with
  modified Gram-Schmidt and an explicit singular report. Per-call sums are used only for the share lines. The
  caveat (about 100 us, coarse sums, bufferData returns early, wrapper overhead) is printed. This matches RUN_PLAN 3.
- **Implementer's 3 mutants**: all killed. **My 15 mutants**: 11 killed, 4 survived (see P2-1, P3-3):
  - Killed: wrong return; dropped bufferData; bytes counted twice in rows; no row reset after a unit; frame row not
    renewed; stream step without a fresh row; no try/finally; prof on by default when absent (prof=0 "restore");
    build meshes always 1; wrong data-argument index for bufferSubData; `multi` never set. The last one is killed
    only by test_early_window's `r.prof.multi` assert (DEDUCED from that assert; my scratch run used `check()`).
  - Survived: (a) `drawElements` skipped inside units; (b) method-total bytes counted twice; (c) `this`→`gl`
    (equivalent in practice); (d) warm tile = `warmTiles[0]` (equivalent in the simulation).
  - "Leaks across tests": each simulate() is its own node process, and installProfile runs once per page. No
    shared state.
- **Tools, dry run** (scratch data root with an instr5 symlink):
  - make_site_r2.sh refuses an existing directory (rc 1), a dangling symlink (rc 1), 2 arguments (usage, rc 2) and
    an empty argument. It creates only the new site and `$data/r0/plans`, the shared plans directory, as R0/R1
    do. It cannot overwrite instr5/site or the r1 sites, because `mkdir` is exclusive.
  - gen_plans_r2.py writes r2_smoke (3 runs), r2_failfirst (2) and r2_m1_js (3). All are `core=0`, and the queries
    follow RUN_PLAN step 1/2 adapted for JS only: the m1 runs are street 13.9/30/82 with `sms=1.5&prof=1`.
  - analyse_r2 rejects `r2m1 core` and missing or incomplete `__done` markers.
- **Hygiene**: R2-3a touched only the allowed paths. compiler/real/regions/fellspoint_place3_ground13r.json has
  mtime 2026-12-11 9:05 AM EST, so it predates this task and was not touched. The tools and the test have no network
  code. No r0_serve, suite driver or Chromium process is running. `git status --short` was the same before and after
  my review.

## 2. Findings
**P2-1 (test oracle): the fake GL does not prove the original was invoked, or that method totals are right.**
Mutant (a) `if(row!==outside&&name==='drawElements')return;` passes every test. A dropped draw inside warm units
cannot be seen on screen. It would quietly move uploads from warm units to the frame and skew M1. Mutant (b) doubles
`total.bytes` and is not caught, although analyse_r2 prints those totals. Fix in test_reader2_prof.py GL prelude:
`const seen={};` with `seen[name]=(seen[name]||0)+1` in each original, and expose `seen` in `out`. Then in
`check()` assert, for every name, `seen[name]==p.methods[name].calls`. Also assert
`methods.bufferData.bytes+methods.bufferSubData.bytes == sum(u[8] for units+frames)`. Re-run both mutants: they
must fail.

**P2-2 (runner usability): the handoff has no exact early-window command block.** It defers to "RUN_PLAN step 0
with no cargo/wasm and only one site argument". Copied literally, RUN_PLAN step 0 does three wrong things:
- it calls make_site_r2.sh with 2 arguments, which exits with a usage error;
- it runs test_instr5, which currently fails because of R2-3b, and the runner may stop on it;
- it carries the 35-minute gpu-job.txt text.

Fix: add a short block to handoffs/R2-3a-1.md (or an R2-3a section in RUN_PLAN) that has:
1. `uptime`
2. The 3-file pytest
3. `sh make_site_r2.sh $D/r2/site` (one argument)
4. gen_plans
5. `mkdir -p $D/r2/results`
6. Start the server and record its pid file
7. The gpu-job.txt line "R2-3a M1 JS control, headless Chromium, about 8 min, < 2 GB VRAM, started <12-hour EST>",
   plus the one-line message to Earth main
8. The `free()`, DRIVE and A definitions from RUN_PLAN 2
9. `free && $DRIVE r2_smoke r2_failfirst …; $A r2smoke; $A r2ff`, then report to the coordinator
10. `free && $DRIVE r2_m1_js …; $A r2m1 js`, with one manual `gpu_busy.sh` check during it
11. End: kill the server by its pid, `rm -f` gpu-job.txt, and message Earth main

The busy checks themselves are fine, because RUN_PLAN 1-2 has them. The handoff just needs to point to them
explicitly.

**P2-3 (provenance): the site serves the live working tree, and nothing records which code was measured.**
make_site_r2.sh symlinks reader.js, which is uncommitted, and compiler/instr/js/*. Right now tile_worker.mjs carries
R2-3b's uncommitted `export { tile, ensureTables, tables };`. That export leaves the worker's behaviour unchanged
(DEDUCED: one export line). R2-3b may still edit it before the window. Fix: either run the window only after R2-3a
is committed and R2-3b's JS is frozen, or have the command block append to `$D/r2/run.log` before the drive:
`git rev-parse HEAD`, `git status --short`, and `sha256sum compiler/web/static/{reader,view,fly}.js
compiler/instr/js/*.mjs`.

**P3-1: the 5-argument WebGL2 forms over-count bytes.** `bufferSubData(t,off,src,srcOff,len)` and
`bufferData(t,src,usage,srcOff,len)` count `src.byteLength` (206 B instead of 16 B in my harness). Neither
reader.js nor view.js uses `updateRange` (DEDUCED from grep), so three r147 issues only the 3-argument forms on
this path. Fix: if `arguments.length>data+2` and the length argument is non-zero, count
`len*src.BYTES_PER_ELEMENT`. Or document it in the row legend.

**P3-2: `nTex` counts calls, not textures.** In WebGL2, r147 uses texStorage2D plus texSubImage2D per image
(DEDUCED), so a texture shows about 2. compressedTexImage2D, texImage3D, drawArrays, drawElementsInstanced and
vertexAttribIPointer are not wrapped. That matches the RUN_PLAN list. If any of them appears, it shows up only as
unattributed time. Fix: label the column "texture calls" in analyse_r2.

**P3-3: two equivalent mutants leave cases unpinned.**
- The warm tile chosen by `find` versus `warmTiles[0]` differs only when a zero-mesh tile is first in warmQ. The
  simulation never produces that case.
- `this` is always `gl` under three.

Fix (optional): a simulation fixture with an empty tile in warmQ. My direct harness already covers `this`.

**P3-4: make_site_r2.sh is not confined to `<data>/r2`, and leaves a partial directory if a link fails.** It accepts
any new path, and `mkdir -p` creates its parents. A missing source exits halfway, and the next attempt is then
refused. It never overwrites anything. Fix (optional): refuse paths outside `"$data"/r2/`, and add a trap that
removes `$out` on failure.

**P3-5: `S.prof.frames` has no cap**, unlike the 20,000-row cap on units. A frame row is pushed on every frame,
because every render calls drawElements. That is harmless for the planned runs of about 1-2 min. Fix (optional): the
same cap, sharing the `dropped` counter.

## 3. Residuals carried
- No browser or GPU evidence. Wrapper overhead and timer resolution in real Chromium are unmeasured.
- Simulation timings are ESTIMATES.
- Multi-tile warm units bias the per-L2-tile sums toward the first tile. The flag is recorded and printed.
- When nBuf and nVao are collinear with meshes, the fit returns `singular` instead of separate GL costs.
