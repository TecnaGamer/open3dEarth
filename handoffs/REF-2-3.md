# REF-2 hand-off 3 (final) | implementer Claude Opus 5.5 | 2026-12-03 | nothing committed or staged

Verdict: the refline mechanism is integrated behind a region switch and validated on delivered releases. It owns only
1 group (Bergen Nonnekloppen). Every other group is rejected with a declared reason and keeps its M2-c/EDGE-1 geometry.
It is production-capable for isolated decks. It is NOT yet production-capable for junction complexes
(Nygardstangen), for decks above buildings (Erasmusbrug south ramp, R2-05) or for approaches into tunnels.

## Files
New:
- compiler/real/DESIGN_REF2.md (design + results)
- compiler/real/scene_refline.py (switch, wrapper, STEP_EVIDENCE, refline code digest, exact window gate)
- compiler/real/refline/integrate.py (the ONE mechanism)
- compiler/real/refline/scene_sites.py (NVDB / NWB sites, lane tables, property provenance)
- compiler/real/regions/bergen_slice1_refline.json, rotterdam_slice1_refline.json
- compiler/tests/test_ref2.py (8 tests, including fail-first / invalid fixtures)
- docs/screens/ref2/render_bergen_bru703759791_{oblique,low}.png (31 KB and 70 KB). Only 2 renders, not 4: there is
  only one accepted group to show.
- handoffs/REF-2-{1,2,3}.md

Edited:
- compiler/real/pipeline_real.py: minimal hook, active only when params.refline_decks is set. Diff:
  /home/tecnagamer/open3dearth-data/build/tmp/ref2/pipeline_hook.diff.
  - import scene_refline;
  - step_effects adds the refline steps;
  - scene_key_inputs and the manifest config carry refline_code_digest (refline/ is outside code_digest's glob);
  - run_scene wraps the builder.
- docs/VALIDATION_BASELINE.md: "After REF-2" appended.
- research/BNE_REUSE.md: REF-2 section appended with Edit.

NOT edited:
- scene.py and scene_no.py. No hook is needed there: the wrapper post-processes the builder output. EDGE-1 became
  final during the task, but nothing required touching these files, and M3-T2 is editing them.
- ownership_exact.py and compiler/validate/.

## Mechanism (detail in DESIGN_REF2.md)
- One reference line with z(s, t) and one cross-section per group. Deck, approach, slab and abutment walls all sit on
  ONE node grid.
- Contact region C = top cells with no slab under them. Level-0 surfaces are cut by C with exact overlays.
- Road-first conformance on the outer edge and end rows, with canonical corner points and heights shared by all
  features.
- Corner insertion into the refline boundary.
- Declared 2.5 mm joint gaps on diverging edges.
- Piers are re-planned with the EDGE-1 bearing rule (head = floor_mm(min underside) - 51 mm). Banded building parts
  are lowered under the refline.
- Rejection register with these codes:
  - DECK_DECK_OVERLAP
  - CONTACT_OVER_LEVEL0_PRISM
  - FREE_END_AT_FOREIGN_STRUCTURE
  - STRIP_FOLDS_IN_PLAN
  - GATE_WINDOW: the exact gate on the window, used only to reject.
- Provenance per group goes to the manifest report (scene.report.refline):
  - plan deviation and kappa;
  - elevation and crossfall OBSERVED permille;
  - robust rejections by source;
  - width / lane bases;
  - semantic lane table;
  - conformance edits (max, count > 0.5 m);
  - truncations;
  - old vs new footprint.

## Evidence (LOCAL-MEASURED, delivered releases, compiler validate)
- Gate OK in both regions:
  - Bergen dea34006b2b2..., stacked 1221;
  - Rotterdam 28a232547b3b..., stacked 1373.
- Bergen double compile is byte-identical.
- Rotterdam: products and scene digest are identical. The manifest code digest differs because scene.py and
  terrain_adaptive.py were edited by another agent between the two compiles. Recorded in
  out/ref2/mtimes_{before,after}.txt.
- Nonnekloppen landing (validator): 24.8 mm -> 0.0 mm. Refline deck/approach joints: 32 samples, max 0.0 mm.
- Bergen, other validator changes versus the switch off:
  - elevated missing_structure_solid: 411.6 -> 397.0 m;
  - void edges: 0.46 -> 0.12 m;
  - overhang unclosed: 37.6 -> 41.6 m;
  - step-edge unclosed: 9.9 -> 10.7 m;
  - no-surface holes: 6.34 -> 6.38 m2;
  - max grade break: 16 -> 21 (conformed ground at the abutments, conformance edits up to 5.1 m, 22 vertices
    > 0.5 m, reported).
- Rotterdam: validator identical to EDGE-1 "after" in every subcheck (no accepted group).
- Trial (both Nygardstangen V and III accepted): their landing ends were 823 / 1435 mm versus 134 / 531 mm before.
  These ends abut foreign decks, hence the FREE_END rule. This is a failed attempt, kept as evidence.

## Open / residual (honest)
1. Junctions and road links are not built. 6 Nygardstangen groups overlap each other at 0-10 mm separation.
2. R2-05 blocks Rotterdam. Lowering the M2-c banded parts leaves steep DOUBLE_OWNERSHIP between parts, plus one steep
   level-0 sliver. The building lineage/walls under decks need the redesign first.
3. Lateral remnant of the replaced NVDB road beside the Nonnekloppen abutment: 3 m of edge with a step of up to
   1.18 m. Walls/embankments beside contact cells are not built.
4. Crossings for refline slabs are not declared (declare_crossings False). Slab clearance is guaranteed only at
   samples plus vertices.
5. NWB junction kink: plan deviation 0.171 m > 0.10 m tolerance (recorded, Erasmus site only, rejected anyway).
   NWB/NVDB stated accuracy is UNVERIFIED. No tolerance is claimed as evidence-based.
6. The lane table is semantic only. Lane geometry is one cross-section, and widths are INFERRED.
7. R2-01 / R2-02 are absorbed for accepted groups only.
8. EDGE-1 open items are untouched:
   - Rotterdam undeclared crossing at (-52.7, 440.7);
   - Bergen partial caps;
   - 412 m of Bergen bridge sides (now 397 m);
   - pontoons.

## Continuation
1. Road-link / junction model for overlapping decks: shared end rows between roads.
2. R2-05 building redesign, then retry Erasmusbrug.
3. Embankment / wall owner for contact cells beside a different-height remnant.
4. Configure Rotterdam deckgrp-dcd5 with an NWB wegvak.

Full suite: 378 tests OK (skipped 6, expected failures 5), 1033 s (build/tmp/ref2/full_suite.log).
Scratch: /home/tecnagamer/open3dearth-data/build/tmp/ref2 (iter.py, measure.py, cmp.py, run_all.sh, logs).
