# BRG-4-S4 final (Sonnet 5.5, 2026-12-07). Markings consumer for chain units. Not committed. Labels LM / D.

## Root cause (LM)
All 5 markings_overlap pairs of the S2b release (88ce3587) are end-to-start overlaps (0.1-0.4 m long, 6-220 cm2) at shared
nodes of consecutive NVDB segments 805617-11..15 on the K_B route: each segment paints in its own reference frame and the
end headings differ by 0.2-3 deg. ref_sup (all route segments carried by the unit features) was correct and is unchanged.

## Mechanism (compiler/real/DESIGN_BRG4.md section 12; compiler/real/markings/release.py)
route_joints + cut_to_cell: for two segments of ONE unit route sharing a node and continuing each other (< 35 deg), the
bisector plane at the node separates their paint cells (margin 0.02 m, exact end station solved and inserted).
Active only for report.refline groups with properties.unit.

## Evidence (LM)
- Fail-first: compiler/tests/test_brg4_s4.py before the code: 5 FAIL + 1 ERROR of 9 (overlaps up to 43038 mm2); after: 9 OK.
- Other tests OK: test_int3 47, test_mark1 18, test_mark2 28, test_brg4_s2 24, test_brg4 15, test_brg3 26, test_ref2 8.
- S2b release, markings re-derived from its stored features + scene report. HEAD code reproduces the stored markings.json
  byte for byte (so the harness is faithful). New code, all markings validator subchecks (VM.run):
  markings_overlap FAIL 5 -> PASS 0; every other subcheck identical in status and count.
- Delta: 20 rows changed on 805617-10..15 only; no marking added/removed, every marking_id unchanged; painted length
  -3.1 m of 31.4 km; largest paint gap at one joint about 0.46 m (0.23 m each side, node 2906761). Two derivations identical.
- Default (units off): REG-3 Bergen release a538dbd8: HEAD and new derivation == stored markings.json, byte identical.

## Not done / residuals
- NO full compile + `validate` of a new release: the heavy lock was held by KERB-2 compiles, so I stopped my own queued
  chain. Evidence above is direct derivation + the markings validator module on the S2b release. Markings are derived
  after the gate (INT-3 A1), so geometry products cannot change (D); no new release digest exists.
- Remaining markings findings, same IDs before and after, not on the unit route: inside_road mk-d396 (756417-1-3,
  2477 mm2); direction + continuity mk-114a (804743-15-10). Not investigated (S2b recorded inside_road 1 as the baseline
  count; whether direction/continuity predate K_B was not checked here).
- Gap is applied to the whole cross-section (a middle lane line is cut as much as the edge). Not bridged.
- A fork with two continuations is cut per pair; the two branches are not partitioned against each other (none in K_B).
- NOT covered: the other S4 consumers (bridges release/records for the second member, refline_groups deck_s). The task
  was scoped to markings. Cluster B (neighbour cliffs) untouched; K_B stays opt-in.
- Rotterdam not run (the change is in the Norway path only, D).
- Working tree also holds another agent's changes (native/o3e-core, compiler/tests/test_rust3b.py): not mine.
Scripts and the two derived documents: /home/tecnagamer/open3dearth-data/out/brg4s4/{derive.py,vm.py,diff.py,mk_old.json,mk_new.json}
(vm.py needs features.arrow copied beside each markings.json).
