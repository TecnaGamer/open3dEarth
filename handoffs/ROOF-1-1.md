# ROOF-1 checkpoint 1 (2026-12-09)

Done: read AGENTS.md, BENCH-1 final + BENCH1.md, LIDAR-1/FELLS-6/PIER-1/FELLS-8/GEN-1 finals, DESIGN.md 15/17,
DESIGN_LIDAR1.md, build.py, lidar_shapes (Cloud, Building, released_buildings, roof_detail, ShapedRelease).
Design note written first: compiler/adapters/beamng/DESIGN_ROOF1.md.

Evidence: roof_detail objects in building_shapes.json have no xy, so a producer is needed (roof_elements.py measure)
reading `<data>/derived/lidar1_2026-12-08/work/frame.npz` (has rn/nr) and for Rotterdam
`<data>/derived/demo14_shapes_2026-12-07/work/ahn5_crop_frame.npz` (class 6).
Fells build = PIER-1 run_pier1.sh build flags (release 342b8ba8..., PIER-1 shapes, FELLS-6 facts) + level
o3e_fellspoint_10 + --roof-elements; out <data>/out/roof1.

Assumptions: visual only (no collision); pediments prior-only; facade layout read-only.
Remaining: roof_elements.py (producer + builder), build.py/run.py hook, tests (test_roof1.py), measure Fells (+Rot),
build, check, eval held-out P/R, renders, identity, handoff final.
