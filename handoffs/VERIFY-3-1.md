# VERIFY-3 checkpoint 1 (implementer, nothing committed)
Done: release.py speedups (single JSON encoder, vectorised collision canonical form: xweld digest redefined as CSR hash; digests of all other fields unchanged),
manifest derived checks (observations, identity.assignment, relations, scene feature_counts, step_effects) + manifest_violations (config/inputs by-construction set),
laws: attr_kinds bound (share/max, parity with old gate) + LAW_NOMOVE + L-DERIVED-OWN (ownership.json stacked/stats) + report selector in delta.py,
admission.py (ENTRYPOINTS + closure mechanism digest + lint), recipe.py, record.py (verification block, attach, recheck), cache.py, report.py (VOCAB), cli.py (report, --recheck, attach, codes).
Real: Fells flata/flatb ACCEPT, bump15 REJECT only for buildings+terrain xweld (ownership now covered by L-DERIVED-OWN). test_verify.py 24 passed.
Measured: pier1 cold 4.8 s, slice1 6.0 s, rotterdam10 11.3 s (budget 10), cache hit 2.2/2.5/3.3 s; parallel child-process load was SLOWER (removed).
Remaining: sweep.py (A1), A5/L-* mutants (a5 module), A7 determinism, tests test_verify_v3/v4, real mutant runs, docs IMPLEMENTATION_V3V4.md, SCORES, final handoff.
Continuation: scripts in research/places/verify1/{real_run,speed_real,mutate_real}.py; scratch /tmp/claude-1000/v3.
