# DEMO-14b checkpoint 3 (21:30 quiet window)

## State
- The coordinator's window is 21:30-22:32 EST: no builds, tests or heavy jobs.
- The chain `scratchpad/builds17.sh` ran under the heavy lock:
  - the HEAD no-flag build finished: `<data>/build/demo17_bytes/head`, exit 0;
  - the working-tree no-flag build (`.../new`) started at 21:20, before the window, and is allowed to finish
    (RSS 4.0 GB, 3 threads).
  - A watcher stops my chain as soon as that build exits, so the demo17 build does NOT start inside the window and
    the lock is released.

## Exact continuation after 22:32
1. Identity (light): `diff -rq <data>/build/demo17_bytes/head <data>/build/demo17_bytes/new`.
2. Under the heavy lock: the demo17 build with
   `--building-shapes <data>/derived/demo14b_shapes_2026-12-07/building_shapes.json`
   and `--building-shapes-sha256 4744a5d9c323e162244c95ca8c3039b90411cebd1521f426c4d8e7a9e1f01118`.
   - Same flags as `builds17.sh`; out `<data>/out/demo17`, level o3e_rotterdam_demo17.
   - Then `run.py check --obstruction`.
3. A3: `scratchpad/a3.py <data>/build/demo17_bytes/new/build_report.json <data>/out/demo17/build_report.json`.
4. Renders: `scratchpad/facrender.py` on the 7 corrected buildings into `<data>/out/demo17/renders` (heavy: run
   under the lock); look at them.
5. Fill BUILDS_PLACEHOLDER in DEMO-14b-final.md; hand back.

## Update 21:28
- A5 passes (LOCAL-MEASURED). With the full demo17 flag set and without `--building-shapes`, HEAD and the working
  tree are byte-identical: 177 files, `diff -rq` empty (`<data>/build/demo17_bytes/`).
- Steps 2-4 are scheduled as `scratchpad/after1032.sh`.
  - It waits until 22:33, then runs under `flock /tmp/o3e-heavy.lock`.
  - Logs: `<data>/out/demo17_build.log`, `demo17_check.log`, `demo17_a3.txt`, `demo17_renders.log`.
