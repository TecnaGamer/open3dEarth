# R1-gpu-run checkpoint 1 (2026-12-15, 8:07 PM EST): step 1 done, step 2 running

Done
- Window granted by Earth main via coordinator: 8:03 PM EST, hard stop 9:05 PM EST (own stop target 9:00 PM EST).
- ~/bnge-tests/open3d-handoff/gpu-job.txt written 8:03 PM EST. No cross-session messages sent (coordinator does that).
- Step 0: pytest test_reader1_stream + test_reader0_fly + test_instr5 + test_web5: 87 passed, 1 skipped (LOCAL-MEASURED).
  Sites $D/r1/site (this checkout) and $D/r1/site_r0 (reader.js/fly.js from 0031753), plans r1_* generated, servers on
  8962/8963 (pids in $D/r1/serve.pid, serve_r0.pid).
- Busy check: <data>/tools/gpu_busy.sh reports "busy: BeamNG process" but every '[B]eamNG' match is konsole/zsh (false
  positive, verified by comm); $D/r0/busy.sh clear; no gpu-hold file. Helper used before each drive: scratchpad myfree.sh
  (runs gpu_busy.sh, verifies a BeamNG hit by comm, then busy.sh). Log: $D/r1/busy_checks.log.
- Step 1 (r1_smoke, r1_failfirst), LOCAL-MEASURED, research/places/r1/results/step1_smoke_failfirst.txt:
  rsmoke_street30_stream_base: no errors, dt p99/max 16.8/16.8, late 0, work p99 3.8 ms (max 11.4).
  rsmoke_street30_stream_fade: shader miss 0, snaps 0, pop 0.137 per frame vs hard 0.641 (fade 250), work p99 5.8.
  rff_street30_stream_base: late 61 frames (12.7 %) FAIL as expected, stall flagged (worst 33.4 ms). All as the plan expects.

Open / remaining: steps 2-6 per RUN_PLAN.md, decisions, WASM check if time, cleanup, R1-gpu-final.md.
Continuation: rerun only plans without <plan>__done.json in $D/r1/results or results_r0; same commands as RUN_PLAN 2
(call analyse_r1.mjs directly: zsh does not split $A).

## Update 8:20 PM EST (steps 2 and 3 done; steps 4-6 queued in scratchpad runner.sh with a 60 s verified busy watchdog)
- Step 2 control (R0 reader 0031753, LOCAL-MEASURED, results/step2_r0ctl.txt): street30 fix=all dt max 16.8, late 61
  frames (3.24 %), work p99 3.4 ms (HITCH_NOTES 2.3: 72 late, work p99 8.0); street30 no fix max 150 ms, late 54.
  Late and dt reproduce; work p99 is lower this session (compare within session).
- Step 3 (results/step3_head.txt): defaults (ring on) late 0 on street 13.9/30/82 and flight 70/250, dt max 16.8 all;
  ring 2.51 MB requested ahead. Work p99 base 0.1/3.6/7.8 ms (13.9/30/82). sms: 1.7/2.2/2.7 ms, late 0/0/13.
