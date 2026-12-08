# DEMO-14 checkpoint 3

## First real run (before the fixes; superseded)
- 77 buildings. Datum checks pass: D1 ground offset +0.009 m (240 035 samples); D2 best shift (0, 0), with 93.5 %
  of building points inside the footprints.
- Only 3 were corrected. The causes were my own defects, not the data:
  1. Mesher (G5 failed on about 50 buildings):
     - the footprint union left sub-mm slivers;
     - two precision grids (1e-4 and 1e-6) were mixed;
     - wall sides were found by point location;
     - parts touching at a point (in the footprint, or between levels diagonally) gave 4-wall vertical edges.
  2. Holdout split. Strip parity with a count-balance test still split one tower's roof between AHN5 flight
     blocks, which gave a false G1 coverage of 0.50 on the 190.7 m tower (true class-6 coverage 0.947).

## Fixes (no gate value changed)
- One 1 mm grid.
- Sliver parts and holes under 0.01 m2 are dropped.
- Faces are taken from directed ring edges.
- Levels are grouped by height and un-pinched; pinch occurrences move 3 mm into their own polygon, and any gap
  takes the lowest neighbouring height.
- The CDT is checked to cover its face exactly with no added vertex.
- The split is always index parity.
- Mesh-only check over all 77: 71 of 72 with lidar are closed. 02577 still has a pinch and fails closed at G5.
- Tests: 18 pass, including a new pinch case.

## Observations so far (LOCAL-MEASURED, first run)
- Class 1 (unclassified) points in tower footprints are spread from 5 to 200 m: facade points. Class-6 roofs are
  at 200-230 m and 20-25 m (tower 02673).
- LoD2.2 roofs are correctly rejected by G3. Example: 02352, MAE 0.11 -> 2.76 if flattened.

## Running
Second `run`; then renders, the facade dry run on the real ShapedRelease, and the final handoff.
