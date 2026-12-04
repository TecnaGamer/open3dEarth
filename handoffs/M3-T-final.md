# M3-T final hand-back (2026-12-03)
Design: compiler/real/DESIGN_M3T.md. Checkpoints: handoffs/M3-T-{1,2,3,4}.md. All numbers LOCAL-MEASURED unless labelled.

## Diagnosis (part a)
M2-c terrain = 2 m nodes, each the MEAN of the DTM cells in a 2 m window, drawn as two planar triangles per cell, and a
visual.glb with NO normals (glTF viewers flat-shade). Both are real: geometric faceting (Bergen terrain dihedral p95 19.5
deg, max error vs raw DTM 4.0 m) and flat-shading amplification. Measured vs the raw DTM read separately
(tools/terrain_eval/m3t_measure.py, python -I, collision product, inverse geodesy pipeline).

## Mechanism (implemented, behind params.terrain_mode = "adaptive"; default/grid unchanged)
compiler/real/terrain_adaptive.py: nodes AT DTM pixel centres = raw observations (void fill INFERRED; road grading as
M2), quadtree refinement inside the 2 m ownership/clearance cells by least-squares-plane residual <= eps/2 (proof: |mesh -
field| <= eps in unsplit cells), finest level = lines through node rows/cols (raw values become vertices), lines noded
into the ONE level-0 arrangement (no T-junction by construction, owners unchanged), rigorous per-cell upper/lower/
cell_max over fine nodes. Water cells skipped; cells within 4 m of elevated outlines keep M2 tessellation (declared
exception after a Rotterdam gate failure, see below). compiler/real/normals.py + products_real: visual-only crease normals
(35 deg) across all draped level-0 features (topology kept: validate requires glb topology == feature topology, so creases
are exact at feature boundaries, smeared over one triangle inside a feature).
Hooks (small, re-read before each edit; EDGE-1 edits these files concurrently): terrain.py (+Field.cell_max, identical to
the M2 formula); scene.py (import, _adaptive_terrain, partition_levels extra_lines, build_ground guard, level0_cell_max ->
field.cell_max, run -> mark_shading); scene_no.py (import, build_ground field, compose refine_lines + extra_lines, run ->
mark_shading); products_real.py (_crease_shading + NORMAL accessor only for features with attribute shading=crease*).
Canonical region files NOT changed. Adaptive variants: out/m3t/regions/ (eps 100 mm) and out/m3t/regions_eps250/ (made by
build/tmp/m3t/mkreg.py). Params: terrain_mode, terrain_fine_cell_mm (= DTM res), terrain_max_error_mm,
terrain_crease_deg, terrain_deck_margin_mm (default 4000).

## Before / after (out/m3t/table_eps100.md; before = M2-c delivered out/m2c/{ber,rot}_head)
| build | terrain err vs raw DTM m: rmse / p95 / p99 / max | terrain tris | draped tris | collision / glb / release MB | wall / RSS |
|---|---|---|---|---|---|
| Bergen M2-c | 0.153 / 0.288 / 0.643 / 4.03 | 391,569 | 563,580 | 13.9 / 17.0 / 52.8 | 43 s / 1.34 GiB |
| Bergen eps100 | 0.013 / 0.016 / 0.028 / 1.22 | 1,767,775 | 2,247,000 | 47.2 / 67.2 / 171.3 | 185 s / 4.16 GiB |
| Bergen eps250 | 0.018 / 0.035 / 0.062 / 1.22 | 1,320,436 | 1,695,747 | 36.3 / 52.2 / 134.0 | 151 s / 2.95 GiB |
| Rotterdam M2-c | 0.068 / 0.114 / 0.271 / 2.00 | 122,518 | 671,579 | 21.7 / 28.6 / 87.5 | 214 s / 2.06 GiB |
| Rotterdam eps100 | 0.017 / 0.027 / 0.041 / 0.94 | 644,551 | 1,478,678 | 38.9 / 59.9 / 154.7 | 827 s / 2.94 GiB |
Max error residuals sit in the deck-margin cells (M2 tessellation kept there). Road class error barely changes in
Rotterdam (graded = intentionally smoothed, INFERRED) and road max 9.7/11.5 m in both = elevated road over DTM ground (same
before/after). Wall times are NOT comparable: load average ~29 from other agents during M3-T compiles.
Gate: exact ownership OK on shipped integers, both regions. Determinism: Bergen compiled twice -> identical release
9aca75ff... . Validator (compiler/validate) verdict categories unchanged vs M2-c except checks that EDGE-1 changed.
Renders: out/m3t/render/{bergen,rotterdam}_{before,after}/ (aerial, low, wire, close). Screens (<= 400 KB):
docs/screens/m3t/{bergen_hill_before_after.png, bergen_hill_wire_before_after.jpg, rotterdam_park_before_after.png,
rotterdam_park_wire_before_after.png}.

## Residuals / honest caveats
1. Size: eps100 = 2-3x release size; terrain triangle count is dominated by raw 1 m / 0.5 m DTM roughness (Bergen 46 % of
   2 m cells reach node resolution). Real reduction needs coarsening ABOVE the 2 m cell (flat roads/water still 2 m grid):
   requires generalising the cell-indexed clearance/shore/at-grade bounds to a quadtree index (not done; LOD note).
2. Rotterdam first build without the deck margin FAILED the exact gate (steep DOUBLE_OWNERSHIP: graded pavement
   G0599.11c2f090... vs deck_fit_blend road G0599.170ade24...). Margin fixes it; root cause in the landing/at-grade deck
   code with a source-resolution ground NOT analysed (EDGE-1 area).
3. Walkable joint steps: Rotterdam max 0.241 m (M2-c 0.010) at terrain/terrain joint (-77.6, 370.9) between BGT
   onbegroeidterreindeel G0599.16fd016a.../G0599.16fd016b...: one side lacks a boundary vertex (T-junction) that the
   other has; HYPOTHESIS: a pre-existing sliver dropped in meshing.weld (cross == 0) leaves the vertex unused; M2-c's
   smoothed field hid it (5 mm), raw relief exposes it. Bergen road_road_steps 2 joints 67-76 mm (M2-c max 45 mm), same
   class. Still under the walkable limit; needs a root-cause fix in meshing (not M3-T's files).
4. No explicit DTM-derived breaklines (ridge/valley polylines); feature boundaries are constrained edges, the error bound is
   met at source resolution instead. Curbs/sidewalks NOT started (joint model needed: kerb height along rijbaan/voetpad).
5. compiler.tests.test_m2c TestValidatorOnSyntheticRelease errors: validate.landing.deck_road_samples now returns 5 values
   (someone else's validator change), not M3-T.
6. research/BNE_REUSE.md: M3-T section re-appended after the REF-1 overwrite; incident block removed per coordinator. An
   M3-B section was also in the file before the overwrite (seen ~21:33) and is gone too.
Tests: compiler/tests/test_m3t.py 13/13 OK (fail-first uniform grid > eps, deliberately dropped lines detected, planar
fixture unrefined, ownership/conformity, rigorous cell bounds, determinism, deck margin, normals).
Repro: build/tmp/m3t/run.sh <region> <name> [region dir] with O3E_REPO=build/tmp/m3t/tree (snapshot of compiler/);
measure: tools/terrain_eval/m3t_measure.py; table: build/tmp/m3t/table.py.
