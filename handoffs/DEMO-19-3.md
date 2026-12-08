# DEMO-19 checkpoint 3: facts written, code extended, build chain running

## Done
- Observation file `<data>/derived/demo19_facade_obs_2026-12-07/facade_observations.json` (+ .sha256), written by
  `<data>/demo19/scripts/make_obs.py`: DEMO-12 file merged (354 BAG years OPEN, 110 bay_m PRIVATE) + 57 photo facts
  on 12 buildings (02364 02363 02480 02477 02481 02479 02679 02551 02469 02614 02516 02585), each OPEN, CC BY-SA 4.0,
  ids `mapillary:<id>`, creators + capture dates, label "visual reading ... not a measurement", confidence, note.
  Loads open-only: 354 buildings, 411 OPEN facts, 110 PRIVATE dropped.
- Code (uncommitted): facade.py (OBS_FACTS + windows/balconies/course/awning, `_check_fact_value`, `_observe`
  block, `_layout_balcony` observed kind), facade_tex.py (`brick_charcoal`, `render_blue`, `OBSERVED_ONLY`),
  DESIGN.md 15.1 paragraph, compiler/tests/test_demo19.py (9 tests). test_demo10/12/19 pass.
- Left out: 02349 (not identifiable: panoramas hug the facade, neighbour 02673 podium similar), 02673, 02352.

## Running
`scratchpad/demo19_chain.sh` under flock: fail-first test on HEAD, A/B demo17-flag builds HEAD vs HEAD+DEMO-19 files
(`<data>/build/demo19_bytes`), demo19 build from HEAD+DEMO-19 files (isolated from DEMO-18's uncommitted
lidar_shapes.py), package check. Log `<data>/build/demo19_chain.log`.

## Next
Renders `<data>/demo19/scripts/compare.py` (photo | before | after) into `<data>/out/demo19/renders`, honest comparison,
final handoff.
