# ACC-1 checkpoint 1 (design done, code next), 2026-12-09

Done: read AGENTS.md, handoffs BENCH-1/PIER-1/KERB-1/LIDAR-1/FELLS-6/7/8/GEN-1/AUTO-1/REG-1/FELLS-6-gametest,
existing scripts (`<data>/bench1/scripts/b1_*.py`, `<data>/build/tmp/pier1/eval_level.py`,
`<data>/build/tmp/gen1/eval_layouts.py`, tools/eval/auto1_facts.py). Design note: tools/eval/DESIGN_SCORECARD.md.

Facts found (LOCAL-MEASURED):
- All four Fells builds share frame sha256:35a8f2...; fells6/fells8 = kerb1 release fc705d18..., pier1/gen1 =
  342b8ba8...; `<data>/derived/lidar1_2026-12-08/work/frame.npz` (4.13 M points, same frame, keys xyz cls src t rn nr
  intensity). Held-out = odd index (lidar_shapes `halves`).
- Package collision = tile DAE nodes `Colmesh-*` with material `o3e_col_<physics>`; tile position from
  items.level.json.
- Release feature assertions carry footprint/height/surface OBSERVED|INFERRED (coverage source).
- EoP layer: `<data>/raw/city_gis_fellspoint_2026-12-08/edge_of_pavement.json` (WGS84 polygons, 155).
- kerb_obs: `<data>/derived/fellspoint_2026-12-08/kerb1/kerb_obs.json` (ways[].rows[] xy in EPSG:6347, t, left/right).
- shore_obs: `<data>/derived/pier1_2026-12-09/shore_obs/shore_obs.json`.
- Facts: `<data>/derived/fells6_2026-12-09/facade_observations.json` (ids valid for kerb1 and pier1 releases).
- demo35: `<data>/out/demo35`, release da5521ef..., frame e4f7e43d...

Remaining: write tools/eval/scorecard.py, config + labels under `<data>/acc1/`, tests compiler/tests/test_acc1.py,
docs/ACCURACY.md, run 5 builds, research/places/ACCURACY_BASELINE.md, ACC-1-final.md.
