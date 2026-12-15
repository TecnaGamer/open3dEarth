# INSTR-4 checkpoint 1 (2026-12-15)
Done: inventory (compiler/instr/inventory4.py -> <data>/instr4/inventory_instr3.json); design note research/places/instr4/DESIGN_NOTES.md
(sections 0-5); GEOM codec compiler/instr/geom.py + js/geom_decode.mjs (predictive: parallelogram positions, face-normal int8
residuals, barycentric uv); HGRD L0 heightfield compiler/instr/geom_l0.py + js/geom_l0.mjs; js/geom_worker.mjs, js/geom_check.mjs;
compiler/web/geoms.py (Plan, objects g/<lvl>_<x>_<y>.o3i.br, identity check); build.py wiring (instr_classes, ground_grid split
into ground_grid_raw, object-only nodes); scan.py scan_geoms + object-only nodes; __main__ --instr-classes; reader.js geometry
worker pool (fac+geo workers <= 4).
Evidence: <data>/instr4/site_all (build 1232a65527d6716b, --instr-classes all): 0 GLB tiles, 33 geometry objects 4,063,741 B
(L0 67,717 / L1 1,286,872 / L2 2,709,152), facades 1,144,092; site 13.78 MB vs INSTR-3 20.62 MB. Identity: 929,250 triangles,
max dP 0.5 mm, 0 normal diffs, uv exact, GPU dP max 3.51 mm (L1 budget = baked quantum).
Remaining: browser verification + shots + timings; flags-off identity; tests test_instr4*.py; regression suites; per-class
coverage table; final hand-off. Continuation: run <data>/instr4/site.sh <out> --instr-classes all.
