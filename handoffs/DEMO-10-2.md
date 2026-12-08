# DEMO-10 checkpoint 2 (implementer, opus)

## Done
- `compiler/adapters/beamng/facade.py` (geometry, plan, F1-F6) and `facade_tex.py` (atlas + wall textures), wired
  into `build.py` (flag `facades=`) and `run.py` (`--facades [STYLE_SET]`, default set `temperate_brick`).
- `compiler/tests/test_demo10.py`: 19 tests pass (synthetic: gable house with steep roof, tall block + low
  neighbour sharing a party wall, roof-step building). Includes the independent edge check (released 3D wall
  triangles) and a fail-first fixture (containment test patched off -> violations detected on gable and step).
- Fixed after first test run: sill could poke into a neighbour below its roof (probes now include the element
  bottom); roof material without a CC0 roof set returns no maps.
- First real build (fully generated, no --replacements) started in background with the code before those fixes:
  `<data>/out/demo10/generated`, log `generated_build.log`.

## Remaining
- DESIGN.md section 15; real builds (generated + mixed), triangle totals, byte identity vs HEAD (git archive),
  renders (copy demo9 render.py), iterate on looks; run test_demo2/4/6/7/9; handoffs/DEMO-10-final.md.
