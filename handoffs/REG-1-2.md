# REG-1 checkpoint 2: labels frozen (before any refined pose is scored against them)

## Done
- Scene: `<data>/reg1/work/scene.npz` from release fb6b5cc0... (1,179 buildings, 157,295 building triangles,
  183,458 terrain/road triangles, tree triangles separate). Script `<data>/reg1/scripts/r0_scene.py`.
- Core: `<data>/reg1/scripts/regcore.py` (numpy only; envs/py has no scipy): silhouette edges of the released meshes
  (wall top edges + non-coplanar roof edges, 104,438 edges), distance-adaptive sampling, per-column skyline render
  (12 ms at 2048 columns), classical top-connected sky mask, staged pose search with priors.
- Labels: `<data>/reg1/labels/corners.json`, **sha256 9005a30b2c47b07bcd568c9bb305db1f13fca81c4d1ab91d8ff19929e21cc7c2**.
  46 eave/cornice corners on 11 panoramas (2018 sequence, one reader, by eye on blind gridded crops; identity by
  building order, footprint widths and height anchors from a text table of the published-pose skyline).
  - dev (Thames, cameras x < 110): 19 corners, 5 buildings (1447, 1448, 1450, 0774, 0773), 5 panoramas.
  - held-out (Thames, cameras x > 125): 26 corners, 7 buildings (0733, 0737, 0738, 0740, 0744, 0748, 0752), 5 panoramas.
  - Broadway: 1 corner only. Four Broadway panoramas were viewed; strong sun glare and a homogeneous row made
    blind identity unreliable, so they were not labelled ("cannot"). **Broadway is NOT EVALUABLE.** The
    pre-registered per-street split (dev street / held-out street) is therefore replaced by a building-disjoint
    split on one street and one sequence. This is weaker than FINAL 8.2 asks (same street, same sequence).
  - 2 of 46 labels flagged roof_ambiguous (0748: dormer roof; released top may be the roof, not the cornice).
  - Private building: excluded; no label touches it.
- Model corner per label: end of the front wall from the released triangles (plane nearest the camera, 1 m
  tolerance), z = top of triangles at that end. Script `r4_freeze.py`.

## Debug-only photo (excluded from all scoring)
- 3686195178153842 was used to debug the renderer with overlays. Observations (LOCAL-MEASURED, debug only):
  rendered north-row skyline 70 px above the photo, pier skyline far below; a roll of about -12 deg aligns the north
  row; the pier's released top stays about 70 px below its photo top (released pier height likely too low).

## Observations made while labelling (DEDUCED, from angular widths of known footprints; not scores)
- Several north-row facades appear narrower in angle than the published camera position predicts: consistent with
  the camera being 13-16 m from the facades rather than the published 7-9 m (published position biased toward the
  north row by several metres). Roll and across-street position are partly degenerate for a skyline-only cost.

## Running
- `r3_batch.py R2` (free 6-dof per panorama, all 140 panoramas) in the background under the heavy lock.

## Next
- r5_score.py: arms R0 (AUTO-1 A pose), R0b (AUTO-1 heading refinement), R1 (terrain height), R2, R3 (per-sequence
  tilt); dev first; acceptance rule fitted on dev; held-out once.
