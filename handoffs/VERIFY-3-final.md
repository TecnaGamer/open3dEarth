# VERIFY-3 final (implementer, nothing committed)
See research/places/verify1/IMPLEMENTATION_V3V4.md (methods, numbers, residuals) and sweep_results.txt.
Done: V3 hardening (manifest-derived checks, L-DERIVED-OWN, attr bounds, A1 sweep module with coverage proof, layered mutants) and V4 (admission closure digest + lint, recipe, verification block attach/recheck, cache, report, CLI).
A1: 17 sweeps, 0 survivors, 0 crashes after fixing two sweep-found defects (inputs key crash; action_key uncompared).
Unfinished: see IMPLEMENTATION_V3V4.md section 3 (R1). 10-product cold verify 11.3 s (budget 10 s), cache hit 3.3 s.
Tests: see the final run recorded at the end of this file.
Final pytest (test_verify, test_verify_v3, test_ops, test_terrain1, test_terrain3, test_rules_coverage), after the last edit: 227 passed, 56 subtests passed (329 s).
