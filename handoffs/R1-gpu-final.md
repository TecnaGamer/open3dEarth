# R1-gpu-run final hand-off (2026-12-15, 8:37 PM EST). Nothing committed. reader.js and tests NOT edited.

Window: granted 8:03 PM EST (hard stop 9:05 PM EST). GPU used 8:05-8:34 PM EST (plan) and 8:35-8:36 PM EST (two extra
static shots, own gpu-job.txt line written and deleted again). gpu-job.txt deleted, servers, drives, Chromium and the
busy watchdog stopped; pgrep (bracketed) finds none of them. No cross-session message sent (coordinator sends the finish).
Setup: headless Chromium 157 via research/places/r0/tools/r0_suite_drive.mjs (one process, nice 19), 60 Hz.
Busy checks: <data>/tools/gpu_busy.sh said "busy: BeamNG process" on every check; every '[B]eamNG' match was konsole/zsh
(verified by comm each time, scratchpad helper myfree.sh); $D/r0/busy.sh clear; no gpu-hold; no hold message. 60 s
watchdog plus the drive's own 20 s check ran throughout: no real busy signal (log $D/r1/busy_checks.log).
Step 0: pytest (4 files) 87 passed, 1 skipped. All plan steps 1-6 ran complete, 0 retries, 0 errors.
Results (small text/JSON): research/places/r1/results/ (step1..step6 *.txt, analysis_r1_*.json, step6_shots_diff.json,
step4_fade_oracle_cost.txt, extra_street1_bytes.txt). Raw run JSON stays in $D/r1/results and $D/r1/results_r0.

## Headline (all LOCAL-MEASURED, single runs per configuration, as in R0)
| Run (stream) | dt p99 / max ms | late frames | pop % per swap (hard) | work p99 / max ms |
|---|---|---|---|---|
| R0 control 0031753, street 30, fix=all | 16.8 / 16.8 | 61 (3.24 %) | 0.92 | 3.4 / 10.8 |
| R0 control 0031753, street 30, no fix | 16.8 / 150 | 54 (2.89 %) | 0.87 | 0 / 3.3 |
| R0 control 0031753, street 82, fix=all | 16.8 / 16.8 | 64 (9.29 %) | 1.92 | 8.3 / 12.8 |
| R1 defaults, street 13.9 / 30 / 82 | 16.8 / 16.8 each | 0 / 0 / 0 | 0.63 / 0.64 / 0.64 | 0.1 / 3.6 / 7.8 (max 10.7 / 12.1 / 14) |
| R1 defaults, flight 70 / 250 | 16.8 / 16.8 | 0 / 0 | 0.48 | 0.1 |
| R1 + fade=250, street 13.9 / 30 / 82, flight 250 | 16.8 / 16.8 | 0 | per frame 0.056 / 0.152 / 0.153 / 0.028 | 0.1 / 4.1 / 8.0 / 0.1 |
| R1 + sms=1.5, street 13.9 / 30 / 82 | 16.8 / 16.8 | 0 / 0 / 13 (1.89 %) | - | 1.7 / 2.2 (2.1 in step 5) / 2.7 |
Control calibration: dt and late frames reproduce HITCH_NOTES 2.3 (61 vs 72 late, max 16.8 with fix=all, 150 without);
work p99 is lower this session (3.4 vs 8.0 ms), so work is compared within the session only.
Ablation street 30 (step 5): base late 0; fix12 (ring 0) 61; r0all 60; off 56 (max 150); ring3 0; sms 0 (p99 2.1);
sms1 0 (p99 1.8, max 3.6); strict 0 (p99 2.2). Street 82: base 0, fix12 68, strict 9 (p99 2.8).
Budget 40 MB (step 6): base late 70 (3.7 %), fix12 304 (16.2 %, longest 3.8 s), sms 93 (4.9 %).
Static shots: every view <= 0.0002 % px > 24 vs INSTR-5b (limit 0.06 %); `all` (fade compiled in) = INSTR-5b on road
(0 px) but `all` vs `default` road = 5 px > 24 (should be 0; the default shot, not the fade one, differs; within limit).
Shot bytes: street1 default 7.72 MB vs HITCH_NOTES 2.5 7.43 MB; extra same-session shots: R0 reader 8.22 MB, ?ring=0
8.24 MB -> the ring does NOT add bytes at rest (fewer here; netBytes varies run to run with load order).
Ring ahead-of-need bytes: 2.3-2.7 MB on street paths, 1.14 MB flight (plan threshold 4.5 MB).
sms texture gate: texWaits 2, texWaitMs 34-99 ms (small); warmRate about 1.04e6 B/ms (cap 1 MB/unit binds); 12-28 tex
and 16-51 warm units still over budget (warm unit max 13-15 ms), boost frames 56-70.
Fade cost on the oracle: dt p99/max unchanged (16.8/16.8), work p99 +0.1-0.3 ms, work max 19.7-21.6 ms vs 12.3-12.6
(one-off, no long frame), draw calls max +20; shader miss 0, snaps 0.

## Decisions (RUN_PLAN section 4)
- ring=2: KEEP ON (already the default; no edit). 0 late frames vs 61 (control fix=all) and 61/68 (fix12); no new long
  frame; 2.3-2.7 MB ahead of need (< 4.5). Also wins at 40 MB budget (70 vs 304 late).
- sms / smsnow / texture gate: STAY OFF (no edit). Street 30 work p99 2.1-2.2 ms (> 2 ms) and street 82 adds 13 late
  frames vs base 0; at 40 MB sms adds late frames (93 vs 70). Row "lowers work p99 but adds late frames": the gate is
  not the cause (texWaitMs <= 99 ms). Candidate for a later run: sms1 (1 ms) passed street 30 (1.8 ms, 0 late) but was
  run on street 30 only. Units over budget show the rate estimate does not bound warm units (max 13-15 ms).
- fade: STAY OFF (no edit) although every MEASURED line passes (pop per frame 0.03-0.15 <= 0.5, no oracle dt cost,
  `all` shots = INSTR-5b): the table also requires a by-eye look in a normal browser window (shadows fade, no sparkle,
  no holes), which was out of scope here (headless only; claude-in-chrome not allowed). Turn ON
  (`qn('fade',0)` -> `qn('fade',OLD?0:250)` + the two tests) after that look.
- REVIEW 8.4 still FAILS on street 30/82 for work p99 (3.6 / 7.8 ms with defaults) even with fade; late and dt pass.

## WASM browser confirmation (BENCH_NOTES residuals): NOT run
The harness is Node-only (compiler/instr/js/bench_run.mjs: node:worker_threads, node:crypto, node:fs checkHold,
getPriority; wasm builds made by test_r0bench.py via cargo into a pytest tmp dir). Needed: (1) build the 4 wasm variants to a
fixed dir (test_r0bench.py build step, offline cargo); (2) a browser module twin of bench_kernels.mjs without node:fs
(HOLD via a served flag file); (3) a page whose cold path spawns a fresh module Web Worker per sample and loads BOTH
sides the same way (JS kernel via dynamic import of a fetched blob/URL, WASM via WebAssembly.compile of fetched bytes),
hashing with crypto.subtle; (4) a whole-first-tile cold sample K1+K2+K3 in one worker; (5) a driver that restarts
headless Chromium >= 5 times (fresh profile each), collects JSON via CDP, and a Firefox run (headless) the same way.
Estimate 30-60 min to write plus review: above the 10-minute bar. CPU-only; does not need the GPU window.

## Open / for the coordinator
- By-eye fade check (?fade=250 in a normal window) -> then the fade default.
- Owner-level: the work-p99 line (2 ms) is not met by any default; sms trades late tiles at 82 m/s for it.
- Residual: road default shot 5 px > 24 vs `all` (expected 0); single runs only; 60 Hz, Chromium, Fells only.
- Untracked files left for the coordinator: handoffs/R1-gpu-1.md, handoffs/R1-gpu-final.md, research/places/r1/results/.
  Extra plans r1x_ring0.json, r1x_r0ctl.json written to $D/r0/plans (data dir, not repo).
