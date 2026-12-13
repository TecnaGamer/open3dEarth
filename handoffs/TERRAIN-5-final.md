# TERRAIN-5 final (designer + implementer; nothing committed). Labels: LOCAL-MEASURED / DEDUCED as marked in SCORES.md.

Design of record: research/places/terrain1/REDESIGN.md. Evidence: research/places/terrain1/SCORES.md (TERRAIN-5 section). Reviews answered: REVIEW2.md (TERRAIN-4).

## Done
- Reassessment: root cause = the gate certified a policy that models the compiler. New Invariant E: only ground-class vertex z inside reach (+ 4 compiler-declared
  height-derived attrs, rule-bounded, on features owning a moved vertex) may differ; every non-ground feature bit-identical in every artefact or the compile is refused.
- Code: ops/release_diff.py (strict decoders, per-artefact seams, metadata whitelist, instance eligibility, feature_id reconcile), ops/sculpt.py (no non-ground policy,
  wall_pairs removed, relative exactness band), ops/coverage.py NEW (coverage from acquisition sidecar query), ops/merge.py (scene twin removed, lazy baseline, coverage),
  real/pipeline_real.py (`_sculpt_private_gate` on every compile), real/terrain.py (`HEIGHT_DERIVED`), ops/toy.py (declares a covering query),
  tests test_terrain1/test_terrain3 (+16), identity.sh both ways. NOT touched: export_package, schema, ui/static, compile_job, safeio, cli, sources_no, scene_no.
- Tests: 13 files, 349 passed. Flag-off identity green (manifest adapter code digest only). 15 new/changed tests fail at 4d8d4bf.
- Fells: 15 m stroke now REFUSED (two buildings); flat strokes flata/flatb accepted, 2 terrain tiles change, 1057/1059 GLB nodes identical.

## Open / continuation
- Not committed; untracked: ops/coverage.py, REDESIGN.md, handoff. Pre-existing dirty files (EDIT-27) untouched.
- Widening later = compiler-declared dependency registry for buildings/trees/shore with a compiler-run recompute, not more verifier policy.
- Residuals: see SCORES.md (trust in HEIGHT_DERIVED declaration and sidecar query text, Python-only, collision seam synthetic, no kerb-stroke measurement, no cheap pre-check: a refused stroke costs a full ~40 s compile).
- Failed attempts: none abandoned; first Fells candidate (362380000, 4349500000) was accepted but inert (water).
