# DEMO-14b checkpoint 2

## Regularisation: what was tried (A1/A2 fixed in DEMO-14b-1.md, not changed)
1. Cells aligned to the footprint's dominant direction, thin-strip cleanup and 1 m simplify.
   - Wall planes fell 2-3x, but A1 failed for all 6 annotated buildings and A2 got worse.
   - Cause: towers do not follow the footprint's direction.
2. Per-level line regularisation: Douglas-Peucker, snap within 20 deg, intersect neighbouring lines.
   - A1 came close on some buildings, but A2 was much worse for the towers.
   - Cause: the "largest level is the remainder" rule assigned leftovers to a tower.
3. Overlay of all regularised levels, each face reassigned by its original cells; least-squares line offsets.
   - Still failed on the towers.
   - This was the second repair round, so AGENTS.md required a root-cause reassessment.
4. After the reassessment:
   - edge directions from +-1.5 m chords on a 0.25 m resampled outline;
   - one direction family per outline (footprint directions, the outline's rectangle, or its own chord mean);
   - runs shorter than 1.5 m absorbed.
   - A synthetic rotated tower now comes out as an exact 4-wall rectangle (error area 5 m2 of 196 m2), with MAE
     below the staircase fit.

## Root cause (why the towers still fail)
- Levels come from 1 m cell medians. At 80-190 m height jumps, mixed edge cells (wall points, roof points of both
  levels) make the true boundary uncertain by 0.5-1 m.
- The staircase follows the scoring grid itself, while any straight line through that uncertainty misplaces whole
  cells at an 80 m height difference.
- No-data fills and rooftop clutter add extra levels, which raises the wall count.

## Scope cut
- Regularised shells are used only where A1, A2 and G1-G8 all pass. Every other building stays as released.
- Proposed redesign (not done): place tower walls from the roof points themselves (boundary points of each height
  cluster, a line fit at sub-cell precision), not from cell unions.

## Result file
`<data>/derived/demo14b_shapes_2026-12-07/building_shapes.json`, sha 4744a5d9...
- 7 corrected: 02551 (rank 2), 02349, 02479, 02477, 02615, 02353, 02584.
- The towers 02469, 02679 and 02673 fail A1 (and A2, except 02673, which also fails G6); 02480 fails A1; 02481 and
  02354 fail A2. These stay as released.

## Integration done
- build.py: `LS.apply` after `Release()`; a conflict check against replacements; `report["building_shapes"]`.
- run.py: `--building-shapes`, `--building-shapes-sha256`.
- DESIGN.md: section 17.
- Tests: test_demo14 (21 tests) pass; test_demo2, 4, 10 and 13 pass.

## Running
- HEAD vs working-tree builds without the flag, demo17 flag set → `<data>/build/demo17_bytes` and diff.
- Then the demo17 build with the flag and the package check.
