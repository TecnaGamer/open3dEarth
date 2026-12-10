# GEN-4 checkpoint 1 (2026-12-09, Claude Opus, designer+implementer)

## Done
- Read AGENTS.md, BENCH1.md (incl. 2026-12-09 addendum), DESIGN.md 15-15.9/22-24, DESIGN_GEN1/GEN3 s6/ROOF1,
  handoffs GEN-1/TEX-1 final, facade.py structure (plan, scale plan, layout, bay grid, element layout, builder).
- Benchmark record in the TEX-1 build (`<data>/out/tex1/facade_layouts.json`, LOCAL-MEASURED): civic, profile
  7.19 + 5.76 m, north front = 5 released facets: outer W 7.2 m, pavilion W 4.9 m (+0.9 m proud), centre 19.0 m
  (5 bays of 3.8 m), pavilion E 5.7 m (+1.3 m proud), outer E 7.0 m; observed arches on storey 1; 31,850 tris.
- Design note written and pre-registered: compiler/adapters/beamng/DESIGN_GEN4.md sections 1-4.
  sha256 of sections 1-4 (text up to "## 5. Results"): fbdb7392e25e99a3b2866d1649b2135e5a3215def39b2ad593988b4048193f6c
  (`<data>/build/tmp/gen4/prereg_s1-4.txt`, hashed 2026-12-10T04:10:52Z UTC, before any code or render).

## Assumptions
- No observation fact is added for the benchmark (priors only); owner reference views used only as a description.
- Identity reference for domestic layouts: the TEX-1 build records (`<data>/out/tex1`).

## Remaining steps
1. Implement in facade.py (fact `order`, `_order_plan`, portal/column/balconette/console types, surround/key
   fields, builder, check_layout), flag in build.py/run.py; test_gen4.py (fail-first on HEAD snapshot).
2. Build o3e_fellspoint_13 into `<data>/out/gen4` (TEX-1 flags + `--facade-order`), check --obstruction, zip check.
3. Rotterdam identity (HEAD tree vs working tree), domestic identity, triangles per building/tile, collision.
4. Render benchmark views (TEX-1 render_tex.py), look, one fix round at most; results into DESIGN_GEN4.md s5.
5. handoffs/GEN-4-final.md with exact commands; hand back <= 8 lines.
