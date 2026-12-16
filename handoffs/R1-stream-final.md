# R1-stream final hand-off, revised after the review (2026-12-15, about 7:58 PM EST). Nothing committed. No GPU, no browser used.
Review: reviews/R1-stream-review.md (ACCEPT-WITH-RESIDUALS). This file replaces the first version; repair round = DESIGN 9.
Detail: research/places/r1/DESIGN.md (1-7 design note written first; 8 first results, corrected; 9 repair round),
research/places/r1/RUN_PLAN.md (GPU window: protocol, exact commands, 6 steps, about 44 min, keep/revert table).

Defaults now (reader.js):
- ON: #1 warm uploads, #2 off-thread texture decode (GPU-measured in R0), prefetch ring ?ring=2 (PROVISIONAL:
  simulation evidence, targets the GPU-measured late frames).
- OFF until the GPU run: streaming budget ?sms (candidate 1.5) with boost ?smsnow (candidate 4) and the texture-ready
  gate (exists only with sms > 0); cross-fade ?fade (candidate 250).
- ?fix=off = pre-R0 reader; #3-#9 flagged as before. New knob ?ring3mb (64): cap of the all-around prefetch.

Files written: compiler/web/static/reader.js, fly.js; compiler/tests/test_reader1_stream.py (32 tests);
research/places/r1/{DESIGN.md, RUN_PLAN.md, tools/sim.cjs, tools/gen_plans_r1.py, tools/analyse_r1.mjs}.
NOT touched: tile_worker.mjs, build.py, instruction format/ids, compiler/real/regions/* (stage paths explicitly at commit).

Evidence and its limits:
- Ring, LOCAL-MEASURED in the node simulation (real reader.js + three r147; network/worker/GPU clock simulated, costs
  ESTIMATE): 0 late frames on street 13.9/30/82 and flight 70/250 with the defaults; the R0 reader 0031753 (with and
  without fix=all), ring=0 and fix=off are late in the same simulation, as R0 was on the GPU. Size on a GPU: unknown.
- Budget (sms/smsnow/gate): HYPOTHESIS. The simulation does NOT reproduce the R0 GPU data on frame time or work (R0
  reader, fix=all, street 30: simulation 14 long frames and work p99 0; GPU 0 long frames and work p99 8 ms), so there
  is no valid fail-first evidence that the budget is needed or works. Tests about it are named test_sim_only_* and
  check the logic against the model only.
- Fade: logic invariants (coverage, continuity, slots, material restore) hold in the simulation; GLSL, shadows, pop
  metric and static look are unverified.
- Mutations: 13 injected faults are caught (DESIGN 8.3 and 9.3), including the 4 the review found uncaught (texture
  gate, urgency order, reserved slots, 300 ms cancel) and the two new caps. Not covered: texture-queue urgency order.
- Review items done: defaults (section 2), P2-1 wording and test names, P2-2 gate boost/priority + off by default,
  P2-3 warm unit cap 1 MB, P2-4 RUN_PLAN (busy checks before Chromium, 5-minute all-clear, Earth-main messages,
  gpu-job.txt, revert rows, true R0 control site from git), P2-5 class-3 cap with test, P3-2/3/4/5 documented.
- Tests: see the last line of this file.

Owner-level points to surface after the run: budget boost (late tile vs 4 ms of work), bytes fetched ahead of need
while moving (hosting egress; none at rest in the simulation), two-phase fade (2 x 250 ms per swap).
`<data>/instr5/site` still serves the OLD reader.js; the RUN_PLAN test sites use this checkout / commit 0031753.

Continuation: coordinator runs RUN_PLAN.md in a granted window and applies section 4 (keep/revert per default).
Tests (test_reader1_stream + test_reader0_fly + test_instr5 + test_web5, nice 19): 87 passed, 1 skipped (headless browser test, as before) in 147 s.
