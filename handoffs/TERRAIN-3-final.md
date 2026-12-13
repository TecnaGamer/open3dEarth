# TERRAIN-3 final hand-back (implementer; nothing committed)
Done: all 7 REVIEW.md findings via one mechanism (see research/places/terrain1/FIX_NOTES.md; scores in SCORES.md).
Files: compiler/ops/{sculpt,release_diff,merge,check_region}.py, compiler/ops/ui/privacy.py, compiler/real/{pipeline_real,sources_no}.py, tests test_terrain1.py (updated) and test_terrain3.py (new), research/places/terrain1/fells_measure.py.
Evidence: 334 tests pass across the named suites; identity.sh: only manifest.json differs (code digest); Fells 15 m stroke ok.
Residuals: shore/kerb attrs untested on toy; Fells not recompiled through the new gate; mixed layers refused; non-ground policy not proof; Python-only.
Continuation: if the owner wants mixed layers, add a baseline that holds other ops fixed (needs a second plan/skip fixpoint).
