# FAC-FP final: rowhouses in the facade generator

Not committed. Design: `compiler/adapters/beamng/DESIGN.md` 15.6. Code: `facade.py`, `facade_tex.py`; tests:
`compiler/tests/test_facfp.py` (new, 17 tests).

## Done
- Style set `midatlantic_rowhouse`: houses 3.8-5.0 m wide inside one footprint, own wall colour (brick and painted
  brick), tall sashes, stone / red sandstone / splayed brick lintels, sills, door transoms, cellar windows.
- Elements `stoop`, `shutter` (louvred or panel), `cornice` (brackets, dentils); record field `walls[].spans`.
- Facts `houses`, `stoop`, `cornice`, `shutters`, `lintels`, `door_transom` (any style set).
- Placement through `_admit`; ground-standing elements: off the road, outside a lane envelope reaching below the floor.

## CLI
No change is needed: `--facades midatlantic_rowhouse` is accepted as is. Only the help text in `run.py` (not mine)
lists "temperate_brick, rendered" and should name the new set.

## Evidence (LOCAL-MEASURED, 2026-12-08)
- `test_demo*.py`, `test_use1.py`, `test_facfp.py` together on the final code: 285 tests OK.
- Fail-first: with the HEAD `facade.py` all three test classes of `test_facfp.py` error in setup (unknown style).
- Byte identity, synthetic fixtures, `temperate_brick` and `rendered`, with and without observations (layouts, mesh
  arrays, report, textures): identical to HEAD.
- Renders looked at (synthetic rows, own software rasteriser, not the game):
  `<data>/build/tmp/facfp_render/*.png`.
- Real Rotterdam release da5521ef (354 buildings): with the demo29 and use1 observation files under
  `temperate_brick`, digests (layouts, mesh, report, textures) identical to HEAD.
- Stress run of `midatlantic_rowhouse` on that release with its route (not a Rowhouse place; robustness only):
  451 stoops, 2068 shutters, 466 house cornices, 0 rejected elements, lane obstruction check passes with 0 hits,
  records rebuild to the same triangle count (2,664,203; ESTIMATE: the demo build of the default style had 1.83 M,
  so expect clearly more triangles with this set), stoops refused near roads 56, shutters 62. Wall area with and
  without the house spans is equal (118 buildings, 277 spans). Wall + opening area differs from triangle area by up
  to 9 m2 on single large buildings; HEAD was not measured for this, spans are not the cause.

## Assumptions and limits
- All proportions and per-house weights are ESTIMATE; FELLS_POINT.md style notes are partly unsourced.
- Not run on Fells Point data (no release exists yet). Not viewed in BeamNG. No full `build.py` package build with
  the new set (the package lane gate was only emulated).
- Houses are equal divisions of a wall, not real party lines; released eave is shared, so houses differ in cornice
  height and drop, not roof height.
- Stoops and rails are visual only (no collision).
- Not done: dormers, chimneys (need roof geometry), Formstone, Flemish bond, window hoods, local shopfronts.
- Noticed, pre-existing and unchanged: the plinth band can vanish on a whole wall when the released bottom edge is
  uneven by micrometres (`Region.band_spans` at exactly the base). Changing it would change existing outputs.
