# VERIFY-2 final (implementer, nothing committed)
Done: compiler/verify/{release,delta,laws,compare,mutations,cli}.py, 3-line glue in compiler/cli.py, compiler/tests/test_verify.py, research/places/verify1/IMPLEMENTATION_V1V2.md + evidence txt + scripts.
Evidence: round trip passes on all products of pier1 (8), Fells window (8), Rotterdam slice1 (5), full Rotterdam (10). Mutants: pier1 51/0 misses, slice1 42/0, Rotterdam sidecars 9/0. Old gate false-accepts 18 mutants (old_gate_vs_new.txt).
Regression: test_verify + test_ops + test_terrain1/3 + test_rules_coverage: 204 passed before the last additions (re-run recommended; final test_verify run was green on the units and negzero test).
Residuals: Rotterdam 10-product verify ~15 s (over 10 s budget), slice1 ~9.7 s; ownership stats not freed by any law (bump15 REJECT); manifest config/inputs free; mechanism digest = package source hash.
Next: V3 full A1/A5/A7 + L-OWNGEOM-Z mutants; V4 recipe, manifest verification block, import-closure digest, cached universes.
