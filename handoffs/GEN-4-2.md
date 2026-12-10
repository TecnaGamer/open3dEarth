# GEN-4 checkpoint 2 (2026-12-09, Claude Opus)

## Done since checkpoint 1
- Implemented (uncommitted): facade.py (fact `order`, `_order_plan`, `_order_geom`, `_order_bay_plan`,
  `_layout_portal`, `_layout_columns`, `_layout_balconettes`, `_layout_consoles`; builders `_portal_infill`,
  `_voussoirs`, `_keystone`, `_surround`, `_column`, `_balconette`; console in `_emit`; schema in `_check_element`;
  sill band in `_layout_bands`), run.py/build.py `--facade-order` (needs `--facade-scale`), roof_elements.py `_front`
  counts a portal as an entrance, DESIGN.md section 25, compiler/tests/test_gen4.py (16 tests).
- Tests (LOCAL-MEASURED, `<data>/build/tmp/gen4/tests_related.txt`): gen4 16 OK, gen1, tex1, demo29, demo10, fells6,
  roof1 OK. Fail-first on the HEAD snapshot: 4 setUpClass errors (`Facades.__init__() got an unexpected keyword
  argument 'order'`, `failfirst_head.txt`).
- Synthetic fixture (pavilion hall): portal over 3 of 5 bays, 6 columns, 5 balconettes, 2 aedicules, 2 consoles;
  +2,636 triangles.

## Running / remaining
- `<data>/build/tmp/gen4/run_gen4.sh build check zipcheck` (Fells o3e_fellspoint_13 into `<data>/out/gen4`).
- Then `eval_gen4.py <data>/out/tex1 <data>/out/gen4 <data>/build/tmp/gen4/eval.json`; renders (TEX-1 render_tex.py,
  views `<data>/build/tmp/gen4/views.json`), pairs; Rotterdam identity `run_gen4.sh ident_rot`; results into
  DESIGN_GEN4.md section 5; final handoff.
