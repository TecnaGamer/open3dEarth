# DEMO-14 checkpoint 2

## Done
- `compiler/adapters/beamng/lidar_shapes.py` written. Contents:
  - crop, frame, cloud index and capture dates;
  - Building, cell grid, levels, terrace mesh, closed-mesh check;
  - assess (gates G1-G8);
  - datum checks D1/D2;
  - visibility raycaster;
  - shapes file writer and loader (fails closed);
  - `ShapedRelease` and `apply()`;
  - produce;
  - renderer (PIL);
  - CLI.
- `compiler/tests/test_demo14.py`: 17 tests pass (synthetic DEMO-10 release and synthetic cloud).
- AHN5 crop. Region: RD bbox 92250-93010 x 435650-436530.
  - 11 036 528 points after dropping 594 153 duplicated tile-buffer points.
  - Classes: 2 = 4.77 M, 1 = 3.21 M, 6 = 2.55 M, 26 = 0.43 M, 9 = 0.08 M.
  - Files: `<data>/derived/demo14_shapes_2026-12-07/work/ahn5_crop_{rd,frame}.npz`.
- Capture (DEDUCED from adjusted standard GPS time): 2022-12-18 (median; the 1st percentile is on the same day) to
  2023-02-13 (99th percentile).

## Design change before results (recorded honestly)
- The plan was a holdout split by strip parity. AHN5 point_source_id has 3 values (1145-1147), and in the median
  50 m block a single source holds 100 % of the building points (LOCAL-MEASURED). These are flight blocks, not
  overlapping strips.
- So the split is now chosen per building: strip parity when both halves hold >= 30 % of the building's points,
  else point index parity. This was decided before any shape or error result was seen. No gate value changed.

## Running
`lidar_shapes.py run` into `<data>/derived/demo14_shapes_2026-12-07/` (log: work/run.log).

## Remaining
1. Read the results.
2. Render the views and look at them.
3. Integration diff for build.py and run.py, in the final handoff.
4. A facade dry run on the real ShapedRelease.
5. Final handoff.
