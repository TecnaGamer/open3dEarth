# R0-hitch checkpoint 1 (2026-12-15, ON HOLD by coordinator; no own processes running, no browser tab opened)

## Done (code written, syntax-checked with node --check only; nothing run in a browser, no tests run yet)
- compiler/web/static/fly.js (NEW): named paths `street` (Fells route lane from <data>/web5/build_look/route.json,
  resampled every 4 m, 940 m, eye lane+1.7 m, target 40 m ahead) and `flight` (closed 500 x 2,800 m loop at 300 m,
  target on the ground 400 m ahead); F.pose/at/duration (deterministic, no clock, no randomness); F.pct/stats
  (nearest rank); F.flags (late frames; stall = work >= 35 ms or dt > 2.5 x median and > 33.4 ms); F.analyse (REVIEW 8.4:
  p99 <= oracle p99 + 2, no frame > oracle worst + 16, streaming main work p99 <= 2, late 0 at <= 30 m/s / <= 0.5 % above,
  pop <= 0.5 % px > 24 with fade >= 250 ms). UMD: node require() works (smoke-tested).
- compiler/web/static/reader.js (rewritten; original kept in the session scratchpad as reader.orig.js; `git diff` shows it):
  - always-on bug fixes: (a) index object block renamed n.obj -> n.ob at start (BEFORE: load() overwrote n.obj with the
    three object, so a format-2 tile could not reload after eviction, and evictStep crashed calling .traverse on a
    never-loaded node's descriptor once mem > BUDGET); (b) S.netBytes counts each URL once (again only if transferSize > 0);
    (c) worker gets init {lazy: true} (?lazyfac=0 = old eager behaviour).
  - flags ?fix=<n,..>|all: #1 warm queue (state 'warm', WARM_MB=4/frame via 1 px scissor draw), #2 createImageBitmap +
    texStep (TEX_MS=3), #3 shaderInit/shaderStep (dummy mesh per material in a scene with same lights/fog/env,
    SHADER_MS=8, final shadow pass for depth programs; KHR ext only recorded: r147 getProgram calls getUniforms at once),
    #4 texel-snapped shadow + refresh every SHADOW_K=4 moving frames, #5 select5 (allocation-free), #6 evictStep protects
    wanted/visited tiles, evicts farthest from camera+1.5 s velocity, #7 AbortController + worker cancel after CANCEL_F=20
    unwanted frames, #8 materials + workers at t=0 with the index, first select before materials, 'warmfac',
    #9 NET_MAX=6 network / EXP_MAX=24 total, expansion queue (coarsest then nearest, one job per worker), fetch priority.
    Knobs: ?budget=MB ?warmmb= ?shadowk=.
  - harness ?fly=street|flight&speed=&flymode=oracle|stream&dur=&inject=stall@s,late@s&pop=1 -> window.__flyResult
    (per-frame dt/work/sw/sin/late/calls/s, swaps, pop replay 1/4-scale readback, preload info, env).
- compiler/instr/js/tile_worker.mjs: lazy facade imports (facadeModules(), facadeModulesRequested() exported), lazy
  tables (ensureTables), {type:'cancel'} -> {type:'cancelled'}, {type:'warmfac'}; init without lazy = eager as before.
- compiler/web/build.py: STATIC += "fly.js" (one line).

## Assumptions / open
- three r147 program key does not depend on the texture object (placeholder DataTexture) -> verify in browser:
  S.r0.programsAfterWarm must equal renderer.info.programs.length at the end of a run.
- createImageBitmap(imageOrientation 'flipY', colorSpaceConversion 'default') + flipY=false gives identical pixels -> check
  with the 5-view image diff.

## Remaining steps (exact continuation)
1. Tests (light to write now, run after "clear"): compiler/tests/test_reader0_fly.py: node fake tests on fly.js (paths
   deterministic/continuous, no Math.random in fly.js/reader.js, analyse flags a 40 ms stall and a late frame, clean passes,
   pct), tile_worker lazy test (L0 object decode leaves facadeModulesRequested() false; L2 object decodes with tables),
   optional headless chromium run (compiler/tests/browser/r0_fly_drive.mjs, CDP like edit30_drive.mjs).
2. r0 site: /home/tecnagamer/open3dearth-data/r0/site = symlinks to instr5/site (tiles, materials, vendor, credits*,
   LICENSE.txt, reader.css, index.html) + repo static reader.js/view.js/fly.js + instr/ -> repo compiler/instr/js files
   (site instr files == repo, checked). Server: research/places/r0/tools/r0_serve.py (serve.RangeHandler + POST
   /__sink/<name>, Cache-Control no-cache for js/mjs/html); suite.html runs plans in an iframe and POSTs results.
3. After "clear": check uptime; claude-in-chrome (tabs_context_mcp first, new tab); headline runs base vs all on 5 paths
   (oracle+stream), then single fixes on street 30/82 + flight 250, budget runs for #6; 5 static views shots vs
   <data>/instr5/shots_raw/*_instr5.png (<= 0.06 % px > 24; same window 2226x1125 DPR 1.15 needed, else default-vs-fix).
4. Rerun test_instr5 test_web1 test_web5; docs research/places/r0/HITCH_NOTES.md, handoffs/R0-hitch-final.md.
