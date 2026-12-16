# R0-hitch final hand-off (2026-12-15, 7:10 PM EST). Nothing committed. Detail: research/places/r0/HITCH_NOTES.md section 2.
Code: compiler/web/static/{reader.js (fixes #1-#9 behind ?fix=, harness ?fly=, bug fixes), fly.js (new)},
compiler/instr/js/tile_worker.mjs (lazy facade decoders/tables, cancel, warmfac), compiler/web/build.py (STATIC += fly.js),
compiler/tests/test_reader0_fly.py, compiler/tests/browser/r0_fly_drive.mjs, research/places/r0/tools/*, results/*.json.
Tests: test_instr5 + test_reader0_fly (incl. headless) + test_web1 + test_web5: 75 pass. <data>/instr5/site rebuilt in full
(build 5b04c17b6c86582b; the build id hashes tile_worker.mjs).
Headline (headless Chromium 157 --enable-gpu, 60 Hz; oracle max 16.8 ms everywhere): street 13.9/30/82 m/s no fixes
max 150/133/150 ms (3-4 frames over the limit), ?fix=all max 16.8 ms (0 over); p99 16.8 in all runs; flight never hitches.
Decisive fixes: #2 off-thread texture decode (alone: max 33 ms), #1 warm queue (alone: 50 ms); #6 helps only under a tight
budget; #3/#4/#5/#7/#8/#9 not measurable on Fells. Still failing REVIEW 8.4: late frames (1-9 %), swap pop 0.7-1.6 % (no
fade; oracle 0.63 %), streaming work p99 4-9 ms with fixes. Static views <= 0.0001 % px > 24 vs INSTR-5b (limit 0.06 %).
Method: claude-in-chrome runs are invalid when its window is covered (Wayland, rAF ~1 Hz with visibilityState 'visible').
Processes: own r0_serve.py and headless Chromium stopped; claude-in-chrome tab closed; ~/bnge-tests/open3d-handoff/gpu-job.txt
deleted at 6:59 PM EST (GPU released 21 min before the 7:20 PM EST stop).
