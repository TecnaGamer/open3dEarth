# ACC-3 checkpoint 1 (2026-12-11)
Done: design note research/places/acc3/DESIGN.md; code in compiler/adapters/beamng/lidar_shapes.py (A3 off-cell gate, caps in LADDER_KEYS, ladder_select(extra) with G7+cap per rung, _staircase_params, roof_force, unrounded G3F, loader version/rung validation); compiler/tests/test_acc2.py rewritten (26 tests OK); golden default-off sha for the synthetic fixture computed from HEAD source (4a7f0ffe...).
In progress: fail-first mutation run (script <data>/build/tmp/acc3/s/mut.py, backs up/restores the source file via lidar_shapes.py.acc3bak; if that .acc3bak file exists after an interruption, copy it back over lidar_shapes.py).
Remaining: related suites (test_demo14/lidar1/hgt1), producer run on PIER-1 release with --ladder, remap chain as level 29b (TAG acc3), identity checks, audit metrics, SCORES.md, ACC-3-final.md, check_public_text.
Open: none blocked.
