# VERIFY-11 checkpoint 1 (implementer; nothing committed). PAUSED by coordinator; killed my own pid 4146198 (verify_sites regenerate). Nothing else running.

## Done (code written; only partly run)
- M1: compiler/verify/release.py: `extras.kind` split out of GLB node extras, `obs.<i>.kind` split out of obs.<i>.rest, rel.glb_kind / rel.prov_kind recorded.
  laws.py: FREED entries for kind (features.arrow kind, visual.glb extras.kind, provenance.json kind, obs.0.kind) -> derivation D_KIND_MEET (d_kind_meet, recomputed meet of
  layered assertions, compared with all four places). compiler/tests/test_verify_v11.py: GateWidth (compile_region, width-tagged toy road COMMITS), KindMeet (6 negative mutants,
  registry test), H2Laws (L-DERIVED-OWN 8 sites, Law.check non-int attr, ceilings problem:2, d_obs_ids ids), H2Toy (LAW_ERROR check/post/cross, OWNER_SET). Run once: 27 pass (nice, 19 s + 10 s).
- H1/M2 infra in compiler/tests/verify_sites.py: classmethod/staticmethod/property swap + `swapped` check (site_off raises if function not swapped), class-level trace
  (setUpClass hits -> "<mod>.<Class>.*" detector entries; run_class_level re-runs `setUpVerdicts` hook or setUpClass inside site_off), content keys (site_keys/all_keys/carry_waivers),
  TEST_FILES += test_verify_v11. test_verify.py ToyMutations got a `setUpVerdicts` classmethod. Registry json was migrated to waiver dicts {reason, kind:"migrated", key}
  (old copy: scratchpad/verify_sites.old.json); regenerate had NOT finished (registry still the migrated, pre-trace one).
- test_verify_v9.Inventory rewritten (not yet run): KINDS, waiver dict checks, content-key tests (+ renumber scenario), kind-vs-trace agreement, class-level aware switch-off test, test_each_fail_closed_proof_holds.

## Remaining
1. After 'clear': `cd repo; TMPDIR=/tmp nice -n 19 python -m compiler.tests.verify_sites regenerate` (single process, ~10 min).
2. Reclassify the "migrated" waivers into kinds unreached / unreached_out_of_scope (LOwnGeomZ sites) / reached_unasserted / fail_closed_proved (+ "proof" test id), rewording honestly; delete waivers of sites that became detectors; add a script-free pass (python one-off) that writes them.
3. Table-driven static-validation tests (Delta.from_record/loads/validate, _check_params, LZonly/LOwnGeomZ.validate_params) so those become detectors; proofs for compare.py DECODER_ERROR/DELTA_INVALID/TIME_CAP if cheap.
4. Run Inventory (test_verify_v9 -k Inventory), fix silent sites; fail-first check of new tests on /tmp/o3e_base (git archive 98398c2); real Fells 130 car ways report (toy-level ok); FIX_NOTES4.md; handoffs/VERIFY-11-final.md; groups A/B/C. No compiler/real or ops touched so far (byte identity not needed).
