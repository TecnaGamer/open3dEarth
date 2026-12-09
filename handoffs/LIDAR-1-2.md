# LIDAR-1 checkpoint 2 (2026-12-09 00:05)

## Done since checkpoint 1
- Crop through PDAL: 4,129,334 points (class 1: 2.86 M, 2: 1.17 M, 7: 40 k, 9: 51 k, 18: 4.6 k, 20: 1.4 k),
  `<data>/derived/lidar1_2026-12-08/work/{crop,frame}.npz`. Capture 2024-12-23 (GPS time, DEDUCED).
- Rotterdam identity: HEAD (`git archive HEAD`) and the working tree give the same shapes file
  (sha 28d90039...). The 2026-12-07 DEMO-14b file (4744a5d9...) differs from BOTH in one field only
  (02479 lane_clearance candidates 3 vs 4): check.py changed after DEMO-14b (DEMO-30-FIX commits). Re-run with the
  final code still to do.
- Fixes found on real data (mechanism, no gate value changed):
  1. HAG ground fill: nearest-cell fill needed 11.8 GiB; replaced by ring-by-ring 8-neighbour mean fill.
  2. `_snap_ridges` coverage check compared to the footprint; levels need not cover it exactly before grouping
     (gap faces exist by design). Now compares before/after.
  3. Planes merged late could be steeper than max_slope_deg (one at 78 deg); now re-checked after merges.
  4. A regularised plane level ring touching itself on the outline gave a doubled wall column (open mesh); the
     unregularised outline is tried once (6 buildings).
  5. A1/A2 compared the plane shell with the FLAT staircase (DEMO-14 terrace): roof steps counted as ribs, 463
     rejections. Now like with like: the same roof model without regularisation. Run 2 (strict, as first written)
     kept: `<data>/build/tmp/lidar1/shapes_run2_strictA1.json` (332 corrected).
- Run 3 (final): 541 of 1,179 corrected (410 plane shells; 321 with a roof face >= 10 deg, 153 >= 25 deg),
  held-out MAE 1.65 -> 0.23 m (median 1.46 -> 0.17). sha c90f7f6c...
- Part B first run: `<data>/derived/lidar1_2026-12-08/uses/uses.json` (release-ground lookups were wrong: fixed,
  re-run queued).

## Running
- builds after/before (`run_lidar1.sh after before`), renders, uses re-run.

## Remaining
- LIDAR_USES.md, final ident re-run, A3-style facade check, final handoff.
