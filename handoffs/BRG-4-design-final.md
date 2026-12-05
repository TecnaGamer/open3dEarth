# BRG-4-DESIGN final (Opus 5.5, 2026-12-05): junction-complex design note
Design only. Nothing committed. No source edits, compiles or benchmarks. The only process run was a short
read-only Python pass (`python -I`, nice) over the Bergen NVDB JSON.

## Done
- Wrote compiler/real/DESIGN_BRG4.md (invariant-first, sections 0-9).
- Read:
  - handoffs/BRG-3-final.md;
  - DESIGN_BRG3/REF2/INT3;
  - refline/integrate.py and scene_sites.py;
  - the bridges/markings refline consumers;
  - the gate policy (coincide T = 50 mm) and validate/policy.py (step 0.05, landing interim 50 mm);
  - out/brg3/diag/*.json.

## Key findings (labels as in the note)
- (M register + NVDB) The 9 Nygardstangen Bru form TWO physical joint components:
  - K_A = {214, 374, 379, 381, 383, 386, 420};
  - K_B = {376, 377}.
  K_B is a pure chain on veglenkesekvens 805617, with a 22 m gap that is exactly segment 805617-12-14.
- (M) Source topology inside K_A:
  - 420 and 383 overlap about 14 m on the SAME sequence 805616;
  - 379 to 374 abut exactly;
  - the ramp 804830 (386) diverges at node 820647, which lies inside 420 and 383;
  - the ramp 804832 (214) merges at node 820498, which lies inside 379;
  - 381|386 is a geometric-only side-by-side link.
  No kjorefelt is in any Bru stedfesting, so the lane-to-Bru assignment is UNKNOWN.
- (M) Rotterdam dcd5 and Erasmus each carry 3 NWB lines, so the multi-route unit model also applies to the NL decks
  later.

## Decision
- ONE ownership unit per physical joint component, whole-unit accept/reject.
- ONE shared-vertex top surface per unit (single sheet).
- Heights from ONE coupled multi-route fit: REF-2 z_r(s,t) per route, with exact equality at interface vertices.
- Identity attribution by nearest route centreline and Bru line, independent of geometry.
- Ownership-aware conformance (INV-6), and pier exact footprint/contact (INV-7).
- Alternatives rejected with evidence: source-priority dropping, per-Bru lines with precedence patches, a global
  Z(x,y) field, tolerance changes.
- Single-route units keep the existing grid path, so Nonnekloppen is byte-identical by construction.

## Plan (ESTIMATE; total 3-4 rounds, more than BRG-3's 2-3)
- S0: discovery/report only (about 0.3 round).
- S1: INV-6, then INV-7, fail-first (about 0.5-1 round).
- S2: K_B as one chained Road (about 0.5-1 round).
- S3: multi-route junction.py with a CDT core for K_A (about 1.5-2 rounds).
- S4: bridge records and markings consumers (about 0.5 round).

## Caveats / open
- (H) K_B acceptance depends on where the 804742 coincidence sits (S0 locates it).
- K_A may stay rejected because 374's end meets tunnel 82299002, which needs a tunnel-road link (not scoped).
- Stacking inside K_A, and NVDB node z agreement, are unmeasured (S0).
- INV-6 declares defects a and b; it does not geometrically repair them.
- The CDT core is a second meshing path (reversible; convergence decision after S3).
- The edge rule is physical only, because a 60 m node-distance rule would split or merge K_A/K_B on about 1 m
  (377 to node 820769 is about 61 m, D).

## Continuation
Implement S0 in compiler/real/refline/scene_sites.py (`units()`), report-only. Verify byte-identical products on
Bergen (re-run with out/brg3/scripts/chain.sh style configs, `params.refline_junctions` in NEW region files only).
Then S1 fail-first fixtures in compiler/tests/test_brg4.py.
