# VAL-1 checkpoint 1 | implementer Claude Opus | 2026-12-03 | nothing committed

Done: read ADR-reassessment, M1-fix-2, BASELINE, DESIGN_M1, cli.py, products_real.py (formats), scene.py
(building/pier/bridge mesh construction: no closed solids are claimed). Fresh compiles (current tree, incl. M1-fix + GEO-1):
- /home/tecnagamer/open3dearth-data/out/val1/rotterdam/build release f71562498c17... (186 s, 2.31 GB RSS, 2948 features, 22 relations)
- /home/tecnagamer/open3dearth-data/out/val1/bergen/build release 8edc373a994e... (39 s, 1.22 GB, 1404 features, 175 relations)
(the old out/current releases cdcd38e0/f1cb9125 are pre-M1-fix; kept as a second target).
Design note: compiler/validate/DESIGN_VAL1.md (checks geometry, coverage, continuity, clearance, ground_contact,
connectivity; policy thresholds declared; cache key = check+code+policy+artifact digests).
Assumptions: collision.o3col is the judged geometry after a product-consistency proof against features.json; scipy
is not installed (use shapely STRtree + numpy).
Remaining: implement package, CLI subcommand, synthetic fail-first fixtures, run on both regions, VALIDATION_BASELINE.md.
Continuation: write compiler/validate/{__init__,policy,artifacts,report,geometry,coverage,continuity,clearance,
ground,connectivity,run}.py.
