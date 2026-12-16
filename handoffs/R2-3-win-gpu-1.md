# R2-3-win-gpu-1: R2-3 GPU run (RUN_PLAN steps 1-5) on the Windows PC

Role: RUNNER/SETUP. HEAD c8fc9e0 (status: only `?? compiler/real/regions/fellspoint_place3_ground13r.json`). No repo
sources edited. Repo writes: this file and `research/places/r2/results_r2_3_win/` (analysis txts, drive logs, 3 scratch
tools). Times 2:03 AM to 2:26 AM EST, 2026-12-16. Platform: "the Windows PC" (Windows 11, Ryzen 5 3600, RTX 3060,
60 Hz). It is NOT the RX 7900 XTX control. Both arms below come from this one machine and session. Single runs.

## Setup
- Checked first, read-only: no BeamNG process. The driver re-checked every 20 s via `tasklist`, plus a STOP file. Never busy.
- Downloads (owner-approved), each into its own empty dir under one project folder in the user profile; nothing else touched:
  - `node-v22.24.0-win-x64.zip`, 35,732,120 B, from nodejs.org/dist/latest-v22.x. The sha256 4263b6f7...3366 matches the
    published SHASUMS256.txt.
  - Chrome for Testing 159.0.8154.107 `chrome-win64.zip`, 218,158,043 B, larger than the ~150 MB estimate. The URL was
    taken from the official last-known-good-versions-with-downloads.json (Stable). No sha256 is published. The computed
    sha256 is 7eac7362...3b99. Only node.exe, chrome.exe and the existing Python 3.12 (server) were run. No installs, no admin.
- Site: `make_site_r2.sh <data>/r2/sitewin <data>/r2win/bin/o3e_reader.wasm`. The script only accepts direct children of
  `<data>/r2`, so the site could not go under `<data>/r2win`. The wasm sha256 is 6c9e5281...cdac1, the same binary R2-3c
  verified (copied from /tmp/claude-1000/r23c/target, native unchanged since 3e27383). It was not rebuilt, to keep this PC light.
  The site was copied dereferenced (18 MB) with plans `<data>/r2win/plans`, r0_serve.py and compiler/web/serve.py.
- Plans: repo `gen_plans_r2.py` covers only the core=0 plans r2_smoke, r2_failfirst and r2_m1_js. The repo
  `analyse_r2.mjs` also only accepts JS. For the core arms I wrote a scratch `gen_plans_r2w.py` (r2w_smoke, r2w_failfirst,
  r2w_m1_core, r2w_head, r2w_units, following the RUN_PLAN table) and `analyse_r2w.mjs`. Copies are in results_r2_3_win/tools.
- Driver: `win_drive.mjs` is a Windows port of r0_suite_drive.mjs. It uses the same CDP flow and Chromium flags, plus
  `--no-first-run`. It runs at BelowNormal priority, which children inherit (in place of nice 19). It starts and stops the
  127.0.0.1 server itself and kills only its own pids with taskkill /T. Before any plan it prints the WebGL renderer and
  rejects software renderers.
- Renderer: `ANGLE (NVIDIA, NVIDIA GeForce RTX 3060 Direct3D11 vs_5_0 ps_5_0, D3D11)`. This is hardware, not SwiftShader.
- Cleanup: no chrome, node or python processes are left on the Windows PC. The folder is kept (app, dl, site, results, logs).

## Results (LOCAL-MEASURED, Windows PC/RTX 3060, headless Chrome 159, single runs; no retries, no load errors)
- Step 1 passes. core=1 is on, with 4/4 workers, 20 tiles, 0 fallbacks and badBlob 0. With coreinject=2 there were
  4 fallbacks (code 901), 0 load errors and all 20 tiles loaded. The injected stall (frame 180) and the late tile (frame 298)
  were both detected. The core=0 smoke and failfirst also pass the repo analyser.
- M1 (steps 2 and 3, sms=1.5, prof=1). warm bytes are 80,513,362 on both arms, so invariant B4 holds.
  - bufferData per run: 8901 on JS against 739 on core. Per L2 tile (24 tiles), p50/max: JS 404/552 (13.9 m/s) and
    388/548 (30 and 82), against core 28/40 at all speeds. That is about 1/14.
  - VAOs per tile are unchanged (p50 about 98). There are 2251 draws on both arms.
  - Warm ms per L2 tile, p50: JS 6.9/5.9/6.9 against core 7.3/6.1/6.5. Fewer uploads did not make tiles faster here.
  - Warm unit max: JS 290/24.5/20.6 ms against core 35.1/32.5/34.8 ms. The top units are first-use costs on tile 2_1_1
    (HYPOTHESIS, as in R2-3a). The JS fit coefficients are again unusable (negative a).
- Head (step 4, no prof, each arm against its own oracle). Main-thread work p50/p99/max (ms):
  - 13.9 m/s: core0 3.1/5.8/17.8, core1 2.9/6.6/11.2
  - 30 m/s: core0 3.2/6.9/20.7, core1 3.0/7.0/9.6
  - 82 m/s: core0 3.1/9.6/18.1, core1 3.0/7.7/11.6
  - Late frames: 0 on both arms at 13.9 and 30. At 82: core0 0, core1 18 (1 episode, 300 ms).
  - dt max is 50 ms at 13.9 and 30 on both arms. The oracle is 33.4. The RUN_PLAN line "dt max 16.8" is not met on either arm.
  - pop maxPct is about 0.72 on both arms, the same as their oracles.
- Units (step 5, sms=1&smsnow=3):
  - Build max: core0 3.8/16.7/12.5 against core1 3.4/8.4/3.7 ms. Warm max: core0 26/21/20.1 against core1 32.1/29.9/32.1 ms.
  - Over-budget warm units: core0 77/101/59 against core1 61/56/82.
  - Build units: 2284 on JS against 190 on core.
  - The <= 1.0 ms line fails on BOTH arms.
  - Late frames at 82: core0 28 (483 ms) against core1 52 (883 ms). They are 0 at 13.9 and 30.
- Reading (DEDUCED from single runs): core=1 cuts uploads about 14x and lowers the work max (about 18-21 to 10-12 ms). It does
  not meet "units <= 1 ms" or "0 late frames at 82". Per RUN_PLAN §5 ("a unit over 1 ms with core=1"), the next check is the
  top-unit rows: tile 2_1_1 first-use units of 30-37 ms with 1-24 meshes.

## Caveats / not done
- This is a different platform from the 7900 XTX runs. Do not mix its numbers with R2-3a. The canvas is 2541x1055 CSS*dpr
  here against 2563x1131 on Linux, so the headless window differs slightly.
- Single runs; the 82 m/s late counts swing between runs (core1: 18 in head, 51 in M1, 52 in units).
- Step 6 (shots/first) was not run.
- The core plans and analysis are scratch tools, not reviewed. The coordinator should decide whether to commit them as
  gen_plans_r2.py and analyse_r2.mjs extensions.
- Raw results are in `<data>/r2win/results` (43 files).
