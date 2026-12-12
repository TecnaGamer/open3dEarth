# ACC-8 scores: shell binding by observation identity (level 29d = out/acc8, o3e_fellspoint_29d)

All numbers LOCAL-MEASURED. Design: research/places/acc8/DESIGN.md (implements research/places/acc7/DESIGN.md M2). Region compiler/real/regions/fellspoint_place3_acc8r.json (copy of acc6r, corners OFF). Data: <data>/build/tmp/acc8 (scripts, logs, mut.py), <data>/derived/acc8_2026-12-11, <data>/out/acc8. Rejected tolerance code kept for the record: research/places/acc5/rejected_acc5_acc6_tolerance.patch.

## Tests
compiler/tests/test_acc8.py: 27 OK (includes both Codex counterexamples as MUST-reject fixtures, id reuse, swap, split, merge, edit, 14 malformed variants, tamper, legacy-by-release match and 5 mismatch variants, strict, no opt-out parameter, render single read, forwarding CLI -> build -> apply, pavilion and roof_elements forwarding, default path rejecting a stale file in build, pavilion and roof_elements; nothing written to the working directory). Also OK: test_acc2 (26), test_demo14 (21), test_demo23 (21; its hand-made legacy fixture now has header `release`), test_hgt1, test_lidar1. test_acc5.py is removed (content in the patch).
Mutations (copy of the tree, <data>/build/tmp/acc8/mut.py): 21 of 21 DETECTED: key compare removed, obs compare removed, set compare, skip instead of reject, reject only the record, legacy release check off, strict ignored, non-building unchecked, empty obs accepted, missing fields accepted, binding pass off, default-version leak, identity not written, render unchecked, unknown version accepted, apply drops strict, forwarding off in build / pavilion / roof_elements / run. Caveat: a mutant may also be detected by a crash; the stale-file assertions name the offending id.

## Level 29d chain (producer re-run on the consumed release 88c56ad7, `--ladder --bind`, same other options as 29b)
| step | result |
|---|---|
| compile (incl. ownership gate), shapes, remap (height facts, facade observations, tree evidence; NOT shapes), pav, roof, build, check --obstruction, check --zip | all exit 0; obstruction pass; zip level_identity_ok, problems [] |
| second build | `diff -rq build det` empty |
| release | identical to out/acc6 (same digest 88c56ad7) |
| shapes file | lidar-shapes@5, 1179 records, 685 corrected (same set as 29b), sha256 b77ff03076d65059a03af3f3db58ce4a6258200ecc0a2c9840bb3258627063c2 |
| binding at build | 685 of 685 bound, 0 legacy (build_report.building_shapes.binding) |
| change vs 29b/29c-fixed shells | status and rung identical for all 1179; 662 of 685 shell meshes byte-identical; 23 meshes re-derived (vertex counts differ by 2-36), and exactly these 23 ids are the ones the PIER-1 file fails on below |
| package vs out/acc6 | differences only in: level-name carriers, 13 of 25 tile .dae files (exactly the tiles touched by the 23 re-derived shells), build/check reports (collision triangles +298, all from the shell triangle delta; visual 2212007 -> 2212615), README, facade layouts, zip (190,670,061 bytes). Cornice runs 5,917 -> 5,967 overall (the 30 -> 81 reported earlier was building ...0132 alone); on ...0132 the shell has 326 -> 311 vertices and the wall grids went 30 -> 29 |
| A5 cross-release | PIER-1 producer run with `--ladder --bind` on release 342b8ba8, remapped to 88c56ad7, loaded against 88c56ad7: rejected, 23 shells listed, set equal to the 23 re-derived ids; the regenerated file loads 685 |
Cause of the 23 re-derivations: not explained. The change is confined to the 23 shells whose observation id differs between the PIER-1 and 29b releases (the unsupported earlier explanation about extra edge vertices is withdrawn). Not seen in game; no renders.

## Identity (all MET)
Default producer on PIER-1 reproduces sha 7196a55bcb52760b8110f7fbe229286323fe6bc48ca46b6b1782cb5ed35b991d; Rotterdam demo35 `diff -rq` empty (its pinned @2 file carries header release equal to the consumed release); Fells default-off release (pier1 region) differs from the stored pier1 release only in manifest.json.

## Residuals
Legacy-by-release trusts the producer's header (no per-record proof); the SHA pin is the provenance control. Unpinned files can pair a stale mesh with copied identity lists. Any release change that alters a corrected building's observation forces regeneration (by design; 23 of 685 between PIER-1 and 29b). The producer must be run on the consumed release: not enforced mechanically beyond the loader rejecting stale shells.

## Fix round 1 (REVIEW.md findings 1-3)
height_facts.produce reads the shapes file through `lidar_shapes.load_shapes_doc` (sha pin, frame, observation binding, legacy header rule); a repo-wide grep finds no other direct read of a shapes file in compiler/ or tools/ product code (research/places/acc1/scripts are analysis, marked by a comment). The loader parses with a duplicate-key hook for every version (`spec.parse(..., no_duplicates=True)`), whole-file reject. Tests: test_acc8 30 OK (new: duplicate ids all versions and orders, height_facts with stale @5 / legacy other release / duplicate, no direct read); 4 new mutations (duplicate hook off, spec hook ignored, hook not raising, height_facts direct read) plus key-compare and legacy-release re-checks all DETECTED. test_acc2, test_demo23, test_hgt1, test_demo14 OK. Residual: the identity check covers CORRECTED records only; a stale file's kept (G6) records, which height_facts uses to pick candidates, carry no identity (a kept record is not bound; producer format unchanged to keep 29d bytes).
