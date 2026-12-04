# M3-B2 final hand-off | implementer Claude Opus 5.5 | 2026-12-04 | nothing committed/staged by me

Labels: LOCAL-MEASURED (LM) unless marked. Tree for every measurement: build/tmp/m3b2/head2 (git archive 261d930 +
the final compiler/real/buildings_detail.py). Baseline b1: the same tree with the M3-B module from 73b7dfe.
Region configs: build/tmp/m3b2/{rot,ber}_cfg.json (shipped region files + params.building_detail).

## Files (commit together)
- Modified: compiler/real/buildings_detail.py, compiler/real/DESIGN_M3B2.md, compiler/tests/test_m3b2.py.
- New: docs/screens/m3b2/*.png (4), handoffs/M3-B2-6.md, M3-B2-7.md, M3-B2-final.md.
- Already in HEAD from the WIP commits: tools/eval/m3b2_report.py, test_m3b.py edit, BNE_REUSE.md section,
  M3-B2-1..5.
- NOT mine: compiler/real/scene.py (modified in the live tree by another agent).

## Design (compiler/real/DESIGN_M3B2.md)
- Root cause (DEDUCED from the validator code): owner = feature, and self_overlap / prism closure are checked per
  feature. Parts as separate features would need coincident opposite-facing walls (R2-05) or open shells. So the
  pand stays ONE feature, carrying part lineage (roof_part_ids = 3D BAG face ids, part_lineage, replacement reasons).
- Mechanism: one height per (building, vertex), so no vertical step exists inside a feature. Each step or large
  raise becomes a steep ramp band on shared nodes.
- Construction rules, all in one raise-only fixed point:
  - foot-point slope rule;
  - steep party-edge pairs equalized instead of lifted (fix for the 4 gate DOUBLE_OWNERSHIP pairs in n1);
  - band-curve snapping (5 mm) and needle merging (2 mm); footprint rings never move.
- Fail-closed checks, per building unless noted: needle (< 20 um plan altitude); tilt-flip; `steep_conflicts`
  (float copy of the gate's steep rule, per block); flood guard; per-block ladder (constructed-height bands ->
  M3-B bands -> LoD1).

## Results
- Rotterdam n6 (out/m3b2/rotterdam/build = n6):
  - Exact gate OK. Double compile byte-identical (8f338a7e...).
  - LoD2.2: 310/345 detail candidates (89.9 %; 87.6 % of all 354 buildings). Target was >= 90 %: missed by one
    building. M3-B: 104.
  - Per-building reasons: out/m3b2/rotterdam/reports/cmp_b1_n6.json, key new.non_lod22.
    - 14 slope-rule flood (demoted);
    - 13 needle roof triangle (demoted);
    - 1 internal step;
    - 1 near-vertical edit;
    - 6 no 3D BAG match;
    - 9 LoD1 path (deck / protected blocks).
- Validators vs b1: no status change.
  - inverted_normals PASS, self_overlap PASS, prism_open PASS.
  - manifold / orientation FAIL 1 (same as b1).
  - ground_holes 494 -> 493 holes; area without surface 11.64 -> 10.70 m2.
  - sunk 1 and building_vs_source missing 1, both as in b1.
- Bergen n6: gate OK. 0 building geometries changed vs b1 (the M3-B rung is kept; there are 0 OSM building:part
  elements locally). Double compile identical (64bbdf35...). Only the new semantics attributes differ.
- Roof error vs AHN4 class 6 (out/m3b2/roof_error_rot_n6.json). 3D BAG is derived from AHN, so this check is not
  independent.
  - 298 LoD2.2 buildings: MAE p50 0.813 -> 0.456 m; RMSE p50 1.554 -> 1.241 m; points within 0.5 m 47.0 -> 64.8 %.
  - All 330 buildings: within 0.5 m 38.8 -> 49.8 %; RMSE p90 8.12 -> 4.94 m.
  - 26 buildings are worse by > 5 cm. The worst rises from 0.8 to 4.3 m RMSE.
- Cost:
  - Building triangles 124 k -> 357 k. Release 85.9 -> 98.8 MB.
  - Compile 238.7 s -> 459.7 s (load average 2-4 from other agents; offline planner 25 s -> ~215 s).
- Renders: out/m3b2/render_rot_{b1,n5,n6}; docs/screens/m3b2/ (4 side-by-side M3-B | M3-B2 images, 57-288 KB).

## Residuals (honest)
1. KNOWN DEFECT: the slope rule on the plan CDT chains raises through slivers and obtuse band triangles. Visible
   as spiky, shattered roof faces in the renders (e.g. m3b_12 back tower). Gross floods are demoted; smaller ones
   ship as LoD2.2 with height_prov/roof_shape_prov = inferred. The root fix is not built: a sliver-free ramp
   triangulation (Steiner points across bands) or ramp heights as a distance field from the step line. This is
   the next task; do not patch it further.
2. Coverage 89.9 % (target >= 90 %). The n5 variant without the flood guard had 93.0 % but shipped gross floods
   (one roof RMSE 12 -> 35 m). It was rejected on accuracy.
3. Suspected validator limitation (not edited): self_overlap_2p5d projects along the frame's up axis. A physically
   plumb step of rise dz is then flagged once tilt x dz x length > 1e-6 m2. Within one feature this rules out
   plumb steps entirely, which is why the mechanism uses ramps.
4. Usage, roof material: UNKNOWN (no source). The pand-to-3D-BAG-part relation is 1:1 in this data (parts = roof
   faces).

## Repro
build/tmp/m3b2/run.sh <cfg> <region> <name> <repo>; offline: diag3.py with DUMP_ONLY=1, plus needles.py;
tools/eval/m3b2_report.py; tools/eval/m3b_roof_error.py --work out/m3b/work; tools/visual/render_baseline.py
--views out/m3b/views/rot2.json.
