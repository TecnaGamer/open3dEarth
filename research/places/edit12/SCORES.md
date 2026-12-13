# EDIT-12 scores (all LOCAL-MEASURED unless marked)

Window: Fells public window, 424 buildings, `$D/edit12fells`. Raw numbers: `fells_report.json`; script `fells_measure.py`. Screenshots: `shots_fells/` (way/336304712: release, gable, gable turned 90, hip, steep hip, shed, pyramidal, editor-compiled result 8_compiled_after.png; 3_hip.png was taken before the preview refreshed, a driver race, the API returns a hip for it).

## Flag-off identity
`git archive HEAD` copy vs working tree, flag off: features.arrow, visual.glb, collision.o3col, ownership.json, provenance.json, materials.json byte-identical (cmp). Also identical on the toy with roof tags present.

## All 424 buildings given one shape through ops (region roof_shapes "ops")
| shape | roofed | flat (fail closed) | fallback reasons | independent shell check failures | compile wall |
|---|---|---|---|---|---|
| gable | 383 | 41 | 36 not rectangular (area/box < 0.8), 4 other demotions, 1 rise < 0.3 m | 0 | 33.7 s |
| hip | 368 | 56 | 35 not rectangular, 20 demoted, 1 rise | 0 | 36.9 s |
| pyramidal | 167 | 257 | 33 not rect, 223 demoted, 1 rise | 0 | 56.5 s |
| shed | 330 | 94 | 33 not rect, 60 demoted, 1 rise | 0 | 39.6 s |
Compile overhead: flag off 19.0 s vs 18.85 s old code (+0.9 %, noise); flag on with no roof ops 17.3 s; roofs 34 to 57 s for the whole window with every building roofed (pyramidal is slowest: most blocks fail the ladder and are retried). Shell check (roof_check.check_shell, on the exact collision quanta): manifold edges, closure on the base plane, outward volume between footprint*eave and footprint*ridge, zmax = ridge. Zero-area triangles (a roof edge through a footprint vertex leaves a zero-width wall strip) are counted as slivers and only pair edges; real holes, duplicates, flipped and shifted faces are still detected by the mutant tests.
Defects found and fixed during measurement: preview route overwrote status with "OK" (UI drew nothing; test pinned the bug); the checker flagged slivers (177 false hip failures); hips with ridge < 0.5 m now become pyramids.
Rectangularity (area/oriented box): >= 0.8 for 385 of 424 (90.8 %), >= 0.9 for 252, >= 0.95 for 185. Only 3 buildings carry roof:shape, none roof:height, roof:angle or roof:direction.

## Preview fidelity (server route = compile functions on one building, flat ground, no neighbours), n per shape
gable 383/383 previewed as roof; eave and ridge exactly equal to the compile for 322 of 383 (84 %); median 0 mm, p90 1 mm, p95 0.45 m eave / 0.64 m ridge, max 2.1 / 3.1 m. Cause (DEDUCED): lidar_top_ridge uses the neighbour-aware lidar top; the preview uses the feature's recorded top. Volume difference vs compile max 30 %.
hip 283 of 368 previewed as roof (the lone-building mesher demotes 85 that the compile roofs inside a block: the preview is more conservative than the compile for those). pyramidal 164 of 167. shed 330 of 330 (max ridge deviation 6.4 m on lidar-top cases).
The compile route (editor "Compile edits") shows the real result: 40 s on the Fells window, shown in 8_compiled_after.png.

## Tests
compiler/tests/test_edit12.py 22 pass (schema, v1 parse refusal, conflicts, toy compile with 4 shapes + shell checks, orientation, preview=compile, fail closed incl. L shape, OPS_NOT_ENABLED, route, 5 mutants detected). Regression: edit12+editor3d+ui1+m3b/m3b2/m3b3+edit9/10/11 124 passed, 2 skipped.
