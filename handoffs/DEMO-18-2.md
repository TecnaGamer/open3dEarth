# DEMO-18 checkpoint 2: design attempt 1 measured (before the fix round)

## Done
- Design note: handoffs/DEMO-18-1.md. Parameters were fixed before results.
- Code in `lidar_shapes.py` (uncommitted):
  - `tier_splits`, `_fit_edge`, `_fit_ring`, `fit_region`, `tower_levels`;
  - `terrace_mesh` is split into `level_polys` plus the shell part;
  - P gains the `tower_*` and `tier_gap_m` keys; `P_STAIRCASE` sets `tower_gap_m=None`;
  - VERSION is now lidar-shapes@3;
  - `assess` records `rec["tower"]`.
- Scratch scripts (not in the repo): `<scratchpad>/d18/` (crop, eval, viz, floor). Crops are in
  `<data>/build/demo18/crops.npz`; results in `eval.pkl` and `*_diag.png`.

## Evidence (LOCAL-MEASURED, per-building crops, same point parity as the full cloud)
**The 7 shipped shells are unchanged.** With the new code, V (rounded to 4 decimals as written) and T are
array-equal to the demo14b file for 02349, 02353, 02477, 02479, 02551, 02584 and 02615.

**Towers.** "Planes" is A1 (the regularised shell's planes, with the allowed window in brackets).

| Tower | MAE (m): DEMO-14b / DEMO-18 / staircase (A2 limit) | Planes: DEMO-14b / DEMO-18 [window] | Verdict |
|---|---|---|---|
| 02469 | 1.99 / 0.764 / 0.517 (0.667) | 40 / 43 [7, 25] | A1 and A2 fail |
| 02679 | 2.90 / 1.55 / 1.309 (1.571) | 76 / 80 [8, 28] | A2 passes, A1 fails |
| 02673 | 3.85 / 4.35 / 3.249 | 88 / 95 [14, 46] | A1 and A2 fail; G6 0.0556 |

**A1 floor.** A single-level shell on the tower's own footprint already has 8 planes (02469), 24 (02679) and 26
(02673). Every outline edge is a wall, and G6 fixes the footprint.
- 02679: 24 outline planes plus the hand-described tower (about 6 sides, some flush) and 2 podium steps comes to
  more than 28. A1 is infeasible for any terrace shell on this footprint. DEDUCED.
- 02469: 8-9 outline planes, plus about 6 non-flush tower walls, plus 2 lidar rooftop boxes (35 and 32 m2, 4.4 m
  up; 4 planes each), plus a 20.8 m level of 18.5 m2 (at least 3). That is at least about 26, against a limit of 25.
  Borderline infeasible unless real levels of at least 15 m2 are dropped, which is not allowed (parameters fixed).
  DEDUCED.
- 02673: the crown roof has concentric height rings, a stepped or sloped crown (nadir diagnostic). Flat terraces
  misfit it; the staircase itself has MAE 3.25.

**Defect observed in attempt 1.** One physical tower wall is fitted as several lines, because the DP-simplified
coarse outline breaks at cell steps and no-data stretches (02469: the right tower's left and bottom walls are 3-4
pieces each). Of 23 edges, 8 were too short to fit ("coarse"). This costs both planes and A2.

## Remaining steps
1. Fix round (the only one): merge consecutive fitted lines of one wall (angle difference <= tower_angle_deg,
   junction offset <= 0.5 m) and refit them jointly. Re-measure the 3 towers and the 7 shipped buildings.
2. Tests: a synthetic non-orthogonal tower, and an invalid fixture (a shifted wall must fail A2). Run test_demo14.
3. If no tower passes, no shapes file or build. Write DEMO-18-final.md and hand back.
