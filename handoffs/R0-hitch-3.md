# R0-hitch checkpoint 3 (2026-12-15 6:20 PM EST): GPU window 6:18-7:20 PM EST granted by Earth main via coordinator

Running (own pids, files in <data>/r0): r0_serve.py (serve.pid, port 8961, results -> <data>/r0/results_h), headless GPU
Chromium via research/places/r0/tools/r0_suite_drive.mjs (chrome.pid; plans head, shots, budget, single; log
drive_main.log; stops itself when <data>/r0/busy.sh reports busy), site rebuild `sh <data>/instr5/site.sh <data>/instr5/site`
(rebuild.pid, rebuild.log). GPU note: ~/bnge-tests/open3d-handoff/gpu-job.txt (delete at the end).
r0 site now serves a private copy of the old site data (<data>/r0/src) so the rebuild cannot disturb runs.

Method change (LOCAL-MEASURED reason): claude-in-chrome runs are invalid when the Chrome window is covered (Wayland: rAF
~1 Hz while visibilityState stays 'visible'). Measurements use ONE headless Chromium 157 with --enable-gpu (ANGLE on the
RX 7900 XTX, rAF 60 Hz, BeginFrame-paced, no vsync), viewport 2229 x 984 CSS at DPR 1.15 (canvas 2563 x 1131) for fly
runs; shots use a 2226 x 1125 CSS iframe (INSTR-5b canvas 2559 x 1293).

Results so far (<data>/r0/results_h):
- smoke street 30 m/s 6 s: oracle dt p50/p99/max 16.7/16.8/16.8; stream 16.7/16.8/83.4 ms, work max 84.1 ms, 27 late frames.
- fail-first (street 30 m/s, 8 s, oracle): clean 0 late, no stall flag; inject stall@3 -> frame 181 flagged (work 42 ms,
  dt 33.3 > limit 32.8); inject late@3 -> 61 late frames (node 2_1_1 held 1 s); stream with both -> both flagged.
Continuation if stopped: rerun the drive for the plans whose <plan>__done.json is missing (results already written stay;
a plan restarts from its first entry), then node research/places/r0/tools/analyse.mjs <data>/r0/results_h <tag> and
python -I -B research/places/r0/tools/shots_diff.py <data>/r0/results_h <data>/instr5/shots_raw.
