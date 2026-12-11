# ACC-2 final (2026-12-11)
Shape fallback ladder + form-aware G3, producer-only, opt-in `lidar_shapes.py run --ladder` (lidar-shapes@3). Details: research/places/acc2/SCORES.md, DESIGN.md. Code uncommitted: compiler/adapters/beamng/lidar_shapes.py, compiler/tests/test_acc2.py (12 OK), compiler/real/regions/fellspoint_place3_acc2r.json.
Level 29 (out/acc2, o3e_fellspoint_29): off buildings 37 -> 15, head/wing 22 -> 6, corrected shells 542 -> 693, shell MAE median 0.16; all chain gates pass, second build identical, Rotterdam/Fells default-off identity holds.
Missed: C7 shell triangles +23.8 % (bar +10 %; level visual -0.9 %, collision +3.0 %); C4 literal off-cells bar: 1 building (MAE 1.29 -> 0.11, off cells 0 -> 6). Pendry-type 0043 not helped (G6 0.110 m2 on both rungs).
Renders: out/acc2/render/{before,after}, out/acc2/render_pairs (data root); scripts in <data>/build/tmp/acc2.
