# ACC-8 final (2026-12-11)
M2 implemented: lidar-shapes@5 stores external_keys + observations per corrected shell; loader requires exact string equality with the consumed release, rejects the whole file listing stale ids; legacy @1-@3 only if header release == consumed release; binding not switchable, strict (--require-bound-shapes) added to run.py, pavilion.py, roof_elements.py; render goes through load_shapes_doc (one read). Tolerance code reverted (patch: research/places/acc5/rejected_acc5_acc6_tolerance.patch).
Tests: compiler/tests/test_acc8.py 27 OK (replaces test_acc5.py), 21/21 mutations detected; test_demo23 fixture got header release; old o.build_timing.json artefact deleted.
Level 29d (out/acc8, o3e_fellspoint_29d): chain all exit 0, second build identical, 685/685 bound; 23 shells re-derived (exactly those PIER-1 @5 fails on), others identical. Identity: sha 7196a55b, demo35 diff empty, Fells default-off release manifest-only.
Docs: research/places/acc8/DESIGN.md, SCORES.md. Code uncommitted. Scratch: <data>/build/tmp/acc8.

## Addendum, fix round 1 (review research/places/acc8/REVIEW.md)
height_facts.produce now uses LS.load_shapes_doc; duplicate building ids reject the file (spec.parse no_duplicates, all versions); SCORES.md corrected (13 of 25 tiles, +298 collision tris, cornice 5,917 -> 5,967, cause unexplained but confined to the 23 shells). test_acc8 30 OK, mutations incl. 4 new all detected. Residual: kept records unbound. 29d not rebuilt (producer and builder output unchanged; official file still loads 685).
