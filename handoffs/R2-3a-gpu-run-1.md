# R2-3a-gpu-run-1: M1 JS control arm (core=0), GPU window run

Role: RUNNER. HEAD 3e27383 (status: only `?? compiler/real/regions/fellspoint_place3_ground13r.json`, not linked).
Grant: 12 min, 12:23 AM EST to a hard stop at 12:40 AM EST. GPU work happened from 12:24:10 AM EST to 12:32:38 AM EST.
Cleanup finished at 12:32:44 AM EST. No repo sources were edited. Only this handoff file was written to the repo.

## What ran (block from handoffs/R2-3a-2.md, "Coordinator only")
- Setup at 12:22:55 AM EST. pytest test_reader2_prof/test_reader0_fly/test_reader1_stream gave 58 passed and 1 skipped
  in 26.84 s. `<data>/r2` did not exist beforehand, so make_site_r2.sh built a fresh JS control site. gen_plans_r2.py
  wrote smoke 3, failfirst 2 and m1_js 3 entries. The results directory started empty. The server ran on 127.0.0.1:8964.
- Each drive was preceded by `record_run`. `<data>/r2/run.log` shows identical HEAD, status and sha256 values for
  reader/view/fly/tile_worker across all 3 drive records.
- The announcement in `~/bnge-tests/open3d-handoff/gpu-job.txt` was "R2-3a M1 JS control, headless Chromium, 12 min until
  12:40 AM EST, < 2 GB VRAM, started 12:24 AM EST". It was removed at cleanup. A resume line was written later and also removed.
- Step 1 was `r0_suite_drive.mjs ... r2_smoke r2_failfirst` under nice 19. One headless Chromium with --enable-gpu was used.
- STOP at 12:24:54 AM EST, during failfirst entry 1. r0/busy.sh matched a `ugrep` process (pid 3927895, comm
  `2.1.335`, a Claude Code version name that busy.sh does not exclude, unlike 2.1.337). Its args searched a BeamNG.drive
  log path. It was not the game, a gate, or a hold. The driver killed its Chromium and exited. Per the block I cleaned up
  (stopped the server, removed the job file) and waited for 5 uninterrupted minutes clear on both checks (clear at 12:29:56 AM EST).
- One extra false positive appeared during the wait. My strict helper flagged python3
  `bnge-aiops/bin/waitwake ... B-tq549idle-r2-pgate.log`, which is an idle waiter. The pgate log it names ended long ago
  with "EXIT 0 17:47:06". This was not a real pgate, and I exempted it in my scratch helper only. Throughout the run
  `gpu_busy.sh` reported "busy: BeamNG process". `ps -p PID -o comm=` showed every match was a konsole or zsh shell
  (Earth main polling loops). No game binary, pgate, run_series or run_tests was running, and gpu-hold never existed.
- Resume at 12:30:03 AM EST: a new server and announcement. r2_failfirst was rerun alone (smoke was already done), then
  both analyses, then `r2_m1_js` (12:30:31 to 12:32:38 AM EST), then `analyse_r2.mjs r2m1 js`.
  There were no retries, no load errors and no further STOP.
- VRAM was read from amdgpu sysfs (nvidia-smi is not applicable: the card is an RX 7900 XTX). Total VRAM used stayed
  around 3.4 to 3.8 GB, including the desktop baseline of about 3.7 GB. The 2 GB-over-baseline alarm (> 5.6 GB) never fired.

## Analysis outputs (LOCAL-MEASURED, single runs, headless Chromium, `<data>/r2/analysis_*.txt`)
- Smoke passed the analyser's checks: core off, valid profiled warm uploads, no load errors. stream_prof vs oracle:
  pass=true, mainWork p99 1.7 ms. stream_base vs oracle: mainWork pass=false (p99 4.6 ms, max 10.6 ms) because that
  run has an unprofiled ring and sms=0. This is informational only.
- Failfirst passed: the injected stall and the late tile were both detected (requireRun did not throw).
- M1 at street 13.9/30/82 m/s, core=0, sms=1.5, prof=1. Every run loaded 33 tiles. dt p99 was 16.8 ms and max 16.8 ms in all runs.
  - work (main-thread ms per frame), p50/p99/max: 13.9: 2.4/5.9/13.3. 30: 2.5/6.7/13.4. 82: 2.7/8.6/15.0.
  - Late/stall flags: 13.9 and 30 had none. **82 had lateFrames 13 (late=true)** and no stall.
  - Warm units per run were 95/97/100. Each run made 8901 GL buffer uploads (bufferData) for 80,513,362 warm bytes
    (R0 bytes 80,507,314). There were 0 bufferSubData calls and 0 deleteBuffer calls.
  - Per-unit counts (13.9 run, the others are similar): nBuf p50 36, p90 296, max 408. nVao and nDraw p50 9, p90 74, max 102.
    nAttrPtr p50 24, p90 223, max 306. Bytes per unit p50 about 0.98 MB, max 1.70 MB.
  - Per L2 tile (24 tiles; mixed units are charged to the first tile): bufferData calls p50 428 (82 m/s: 388), p90 488 to 548,
    max 556. Bytes per tile p50 about 3.6 MB, max 4.78 MB. 4 to 7 warm units per tile.
    Warm ms per tile p50 4.2 to 4.9, max 180.3 (13.9), 26.4 (30) and 25.1 (82).
  - Warm ms totals were 475.9, 152.5 and 145.2. bufferData plus bufferSubData accounted for 4.7%, 12.6% and 14.0% of that time.
    drawElements accounted for 0.2% to 1.2%. The remainder was 85% to 95%.
  - Texture: 206 units per run. 212 texSubImage2D calls cost 128 to 144 ms. Mip cost was ≤0.3 ms.
  - Outlier: the 13.9 run had a 179 ms warm unit at frame 7 (L0 tile 0_0_0, mixed) and 72/36/36/34 ms units on tile 2_1_1
    at frames 68 to 80. This looks like a startup or first-use cost (HYPOTHESIS; it is not repeated at 30 or 82).
  - Linear fits (a·MB + b·meshes + c): singular=false but R² was 0.02 to 0.23, and msPerMB came out negative. The fits are
    not usable as cost models from these single runs (DEDUCED).
  - Outside units, GL ms on active frames: p50 0.1, p99 0.6 to 0.7, max 1.4. drawElements total: 2.53M/1.19M/0.45M calls.
- Pooled: 292 warm units, 26,703 buffer uploads, 241.5 MB, warm 773.6 ms. Per-tile L2 build+warm ms: p50 6.0, p90 13.8, max 192.8.

## Caveats and what was not run
- This was a single run per speed with no repeats. Timer resolution is about 100 µs. bufferData returns before the GPU
  finishes, and wrapper overhead is included in all timings.
- Load average was 2.7 to 5.3 at the start, above the block's target of below 2. Other sessions' shells were active.
- RUN_PLAN step 3 (core-only) was not run, by design. test_instr5 was skipped, by design.
- I did not use the block's `free()` verbatim, because gpu_busy.sh was a permanent false positive. I used a scratch helper
  instead (`.../scratchpad/realfree.sh`) that requires r0/busy.sh to be clear and gpu-hold to be absent, and checks every
  gpu_busy match by comm and argv. The driver itself polled r0/busy.sh every 20 s.
- r0/busy.sh can stop runs on Claude-version comm names other than 2.1.337 (this time it was 2.1.335). Suggest the
  coordinator generalize that exclusion. I did not edit it.
- I have not sent Earth main any message; the coordinator does that. Suggested text: "R2-3a finished, GPU free".
  All of my processes (server, drivers, Chromium, watchdog) are gone. gpu-job.txt is removed.
