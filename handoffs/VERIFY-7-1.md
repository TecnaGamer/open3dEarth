# VERIFY-7 checkpoint 1 (implementer, uncommitted)
Done (code, compiler/verify only): S1 freed-field registry (laws.FREED, freed_match, registry_problems, DERIVATIONS, run_derivations, unrun_derivations; compare.verify refuses FREED_REGISTRY / reports FREED_NOT_DERIVED);
M-A (obs.0 only; D_PROV_POSITIONS), L-A (assertion_aspects param + D_ASSERTIONS_AGREE), M-B (laws.horizontal_allowed_m, tol_um param REMOVED), L-B (delta._poly validity via shapely),
L-C (#tied-order record in release._partition), L-F (ceilings.check requires layer bytes for every non-empty non-test Delta), L-E (sculpt_region empty without terrain_sculpt=ops), L-D/L6 (cache.load + _resolve + cross loop honour the deadline).
Existing suites test_verify, _v3, _v5: 104 pass after test helper updates (test_verify.sculpt_delta: no tol_um, assertion_aspects ["height"]).
Remaining: tests (test_verify_v7.py), mechanism-off harness (S2), M-C test fixes, then PART B (sculpt DeltaProducer, compile_region wiring, retire release_diff/locality_violations, re-express test_terrain3), docs.
Scratch scripts live in /tmp/o3e_v7 (scratchpad has a stray inspect.py: never run python from it).

## Checkpoint 2 (Part A code + tests done)
- All S2 seams added (compare._same, laws._outside_region/_aspect_violations, delta._ring_ok, ceilings._switch_on, cache._expired, release.check_order/tied_runs/_schema_ok/_duplicate_names).
- compiler/tests/test_verify_v7.py written: class V7 (S1/M-A/L-A/M-B/M-C/L-B/L-C/L-D/L-E/L-F tests) + MechanismOff (29 mechanisms). 95 pass.
- test_verify_v5.py: V5Base split from V5 (helpers shared).
- Remaining: real Fells test with terrain.sculpt producer (needs Part B producer), Part B wiring/retirements, fail-first accounting on git archive, docs, full pytest.

## Checkpoint 3 (Part B wiring in place)
- ops/sculpt.py: SculptProducer (DeltaProducer), support_local + BOUNDARY_SLACK_M moved in; FeatureDelta/locality_violations deleted.
- ops/release_diff.py DELETED (whole module; test-side locator `Loc` + `rehash_release` + `run_verify` now live in tests/test_terrain1.py, imported by test_terrain3).
- build.py: stage_ledger_identity (idempotent; commit_generation uses it). recipe.build_baseline: +namespace, +layer_text.
- real/pipeline_real.py: _sculpt_gate rewritten (baseline in <out>.verify/baseline, verifier, block into manifest["verification"] before commit_generation; OPS_TERRAIN_NEIGHBOUR_CHANGED on any non-ACCEPT).
- tests: test_terrain1/3 ported to run_verify (re-hash + verifier); retired tests listed by comments in those files (replacements in test_verify_v7.V7 retired_gate_* / t5_*).
- Real Fells flata run started: /tmp/o3e_v7/run_fells.py flata -> /tmp/o3e_v7/flata.log (out: open3dearth-data/verify7fells/out_flata).
- Remaining: confirm test_terrain1/3 green (/tmp/o3e_v7/t13.log), Fells flata/flatb ACCEPT + bump15 REJECT, real-Fells test in test_verify_v7 (producer), flags-off byte-identity vs git archive HEAD (pier1, rotterdam_slice1), fail-first accounting, MechanismOff for Part B?, docs (IMPLEMENTATION_V5.md, FIX_NOTES2.md, VERIFY-7-final.md), full pytest.
