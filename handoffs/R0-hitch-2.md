# R0-hitch checkpoint 2 (2026-12-15 15:30): BLOCKED on the GPU and the visible window; all own pids stopped, tab closed

## Done since checkpoint 1
- Tests: compiler/tests/test_reader0_fly.py 15/15 pass, including the headless Chromium (SwiftShader) fail-first run
  (O3E_R0_BROWSER=1): the injected stall is flagged on its frame with >= 40 ms of work, the forced late tile gives late
  frames, the clean oracle has 0 late frames (<data>/r0/headless_failfirst.json). test_instr5 + test_web1 + test_web5:
  59 pass; RealBuild5::test_format2_deterministic FAILS BY DESIGN: the build id hashes the site JS files
  (objects5.site_files -> sha256 of tile_worker.mjs) and tile_worker.mjs changed, so a rebuild differs from the stored
  <data>/instr5/site build 540246d32cfcee29. The site needs a rebuild after review (<data>/instr5/site.sh), not a code fix.
- r0 site <data>/r0/site (symlinks, make_site.sh), plans <data>/r0/plans (gen_plans.py), server r0_serve.py (stopped).
- Chrome smoke (claude-in-chrome, window 2226 x 1125, canvas 2559 x 1293 = INSTR-5b size): street 30 m/s 6 s, streaming:
  dt p50/p99/max 7.0/7.1/20.9 ms at 145 Hz, work p99 2.8 ms, late 0, 390-600 draw calls. The oracle of that pair and the
  fail-first runs were throttled to 1 fps (dt 1,007 ms) -> invalid.

## Blockers
1. Window throttling: the session is Wayland; a Chrome window that is covered gets no frame callbacks, rAF falls to
   about 1 Hz while document.visibilityState stays 'visible'. Runs are only valid while the extension's window is
   uncovered. reader.js now records hiddenDuringRun; suite.html reruns a run with a hidden phase or a frame > 400 ms (3x).
2. GPU sharing protocol (memory gpu-sharing-protocol): <data>/tools/gpu_busy.sh says busy. It matches "BeamNG" in the
   konsole windows' --workdir (always present: the check can never clear) and the BeamNG.Earth test series
   `run_tests.py --par 3` (tq1545-b) that was running at 15:25. Busy means stop, so I stopped.
- Alternative found: headless Chromium with `--enable-gpu` uses the real RX 7900 XTX (ANGLE OpenGL ES 3.2, rAF 60 Hz,
  KHR_parallel_shader_compile present) and is not throttled by the desktop (probe script in the session scratchpad).

## Exact continuation (after the coordinator OKs a GPU window)
1. Write ~/bnge-tests/open3d-handoff/gpu-job.txt (job R0-hitch browser runs, about 60 min, VRAM < 2 GB); start
   `nice -n 19 python3 -I -B research/places/r0/tools/r0_serve.py --dir <data>/r0/site --out <data>/r0/results --port 8961`.
2. Either claude-in-chrome (window must stay uncovered) or headless GPU Chromium (2226 x 1125, --force-device-scale-factor=1.15)
   on suite.html?plan= failfirst, head, single, budget, shots; check gpu_busy every few minutes.
3. node research/places/r0/tools/analyse.mjs <data>/r0/results <tag>; shots diff vs <data>/instr5/shots_raw/*_instr5.png.
4. Results into research/places/r0/HITCH_NOTES.md section 2; handoffs/R0-hitch-final.md; delete gpu-job.txt.
