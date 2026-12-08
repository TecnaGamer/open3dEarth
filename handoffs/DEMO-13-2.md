# DEMO-13 checkpoint 2 (implementer, opus)

## Done since checkpoint 1
- `compiler/adapters/beamng/furniture.py` (new): table-driven OSM/BGT -> kinds, paint (zebras, manholes), point
  objects, fences/walls, collision proxies, lane gate, README lines. DESIGN.md section 16 appended.
- Small edits: build.py (import, `furniture=None` kwarg, construct `fu`, `fu.build(col, col_mats)` after the street
  block, obstruction flag, README hook); run.py (`--furniture SPEC_JSON`).
- `compiler/tests/test_demo13.py` (14 tests) passes; test_demo2/4/6/7/9/10 pass.
- Spec: `<data>/derived/demo13_street_2026-12-07/furniture.json` (OSM all-tags + BGT bak/kast/put/scheiding_lijn/
  straatmeubilair).
- Full build started into `<data>/out/demo13` (log build.log).

## Remaining
- Check build report (counts, lane clearance, route pass); renders vs Mapillary; byte identity vs HEAD (no facades,
  since DEMO-12 has uncommitted facade edits); final handoff.
