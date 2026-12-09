# G6-DESIGN final, round 4 (designer, Claude Opus, 2026-12-09)

Round 4 (after `reviews/G6-REVIEW-codex-r3.md`, CHANGES-REQUIRED, 2 blockers; extra round approved by the user):
- P1: per-component base support now connects triangles through shared EDGES. `comp4.py` (LOCAL-MEASURED): the
  reviewer's one-vertex tetrahedron is refused (new test L5b), the floating prism is refused, two grounded parts are
  admitted, and all 543 Fells + 7 Rotterdam real shells still pass.
- P2: AC8 allows `lane_clearance` on every record newly evaluated by G7 (G7 refusals included); `mesh` only on
  records whose final status is corrected (matches `write_shapes`).
- The brief was rewritten for round 4. Design only; nothing committed.
- Remaining residual (DEDUCED, untested): an edge-connected raised underside needs an overhang, which the mesher does
  not build.

## Round 3 record

- Revised `compiler/adapters/beamng/DESIGN_G6.md` after `reviews/G6-REVIEW-codex-r2.md` (CHANGES-REQUIRED) and
  rewrote `research/g6/REVIEW_BRIEF.md` for round 3.
- Design only: no code, gate value, test or shared document changed. Nothing committed.
- Fixes (DESIGN_G6.md section 10, round-2 table):
  - P1 floating component: base support is now per connected component, with no area floor. `comp.py`: the
    reviewer's prism is refused, grounded multipart shells are admitted, and 543 Fells + 7 Rotterdam real shells pass
    (LOCAL-MEASURED).
  - P2 AC1 across representations: the producer keeps the old area test on unrounded V (b_raw), so new pass implies
    old pass for small buildings. `footprint_change_m2` keeps its meaning.
  - P2 overclaim: the general snap-rounding bound and the GEOS-version claim are WITHDRAWN.
    - The float evaluation is explicit `grid_size=0`.
    - Sweep 2 runs through the real `_poly_of_tris` path: 6 families, 540 above-`w` cases, 0 false passes;
      snapped refuses 10 of 360 cases near `w`.
    - The real-data rerun with explicit float is unchanged (all Fells shells pass; Rotterdam 02534 refused).
  - P2 AC6/AC8: common verdict on shipped geometry with code parameters (the loader ignores file params); AC8 lists
    every normalised field and the sha256-pin updates; per-fixture fail-first table.
- Expected effect unchanged: 6 Fells buildings plus Rotterdam 02523 (subject to G7); F7 stays kept under S1.
- Residuals:
  - (c) not run on the 7 unsaved candidate meshes;
  - the loader not run on the three other legacy files;
  - G7 not run on the candidates;
  - GEOS cross-version not run.
- Measurements: `<data>/build/tmp/g6/` (sweep2, comp, g6r3 scripts and logs).
