# VERIFY-11 fix notes (bounded close-out of REVIEW4; nothing committed)

Labels: LOCAL-MEASURED unless marked DEDUCED.

## Mechanism table
| finding | mechanism | replaces |
|---|---|---|
| M1 width-tagged road refused (kind = meet flips) | `kind` is freed in features.arrow, provenance.json (feature record and geometry observation `obs.0.kind`) and visual.glb (`extras.kind`) ONLY under the recomputed derivation `D_KIND_MEET` (laws.d_kind_meet: kind == meet of the layered assertions, compared in all four places). release.py splits `extras.kind` out of `extras` and `obs.<i>.kind` out of `obs.<i>.rest`, so the rest of both stays bit-equal. | bare LAW_FIELD refusal |
| H1 blind inventory | verify_sites.py: classmethod/staticmethod/property are swapped (a function that cannot be swapped raises, never a silent no-op); setUpClass verdicts are traced and attributed to the class (`<Class>.*`), the switch-off test sets the class up again inside `site_off` (ToyMutations has a `setUpVerdicts` hook). | silent skip of non-plain functions; class-level verdicts unseen |
| H2 untested mechanisms | test_verify_v11 H2Laws/H2Toy/H2Kind: L-DERIVED-OWN (all 10 branches), Law.check non-integer attribute, ceilings "region cannot be recomputed", d_obs_ids id/list mismatch, LAW_ERROR for law check/post/cross, OWNER_SET; StaticValidation: one malformed input per Delta/param guard. | waivers "rule layer" / "verifier defensive" |
| M2 waiver slide | every waiver stores a content key (sha256 of file, function, kind, normalised source of the emission, plus rank among identical twins); `regenerate` carries a waiver only if id AND key match; tests: all keys current, and the REVIEW4 renumbering scenario (a Violation added at the top of Law.check). | id-only waivers |
| (5) waiver honesty | waiver kinds: `unreached` (no test executes the site; "fails closed" is read from code, not shown), `unreached_out_of_scope` (L-OWNGEOM-Z, in no producer ceiling), `reached_unasserted` (executed, no test fails when deleted), `fail_closed_proved` (proof test; none needed). A test checks each kind against the traced registry. | prose "fails closed" |

## Results
- Fells car ways (130): a stroke across each. Only width-tagged ways (3 of 130) flipped `kind` and were refused. LOCAL-MEASURED on the toy through compile_region: a width-tagged road stroke now COMMITS (B0 kind OBSERVED, B1 INFERRED, width stays OBSERVED), the untagged road still commits. DEDUCED for Fells: 130 of 130 pass the kind check (the derivation is the writer's own invariant, independent of the way); NOT run on real Fells (no real run was made; other refusals, e.g. a stroke touching buildings, are unchanged).
- Inventory: 250 sites (245 + 5 new). 148 have a detector that fails when the site is deleted (was 72). 102 waivers: 83 unreached, 3 unreached_out_of_scope, 16 reached_unasserted, 0 fail_closed_proved (was 173 waivers, 26 mislabelled: those and 34 more are now detectors). The switch-off run (10 min) names 16 silent sites exactly equal to the 16 reached_unasserted waivers.
- Fail-first (git archive of 98398c2): test_verify_v11 8 FAIL / 25 pass (M1 positive control, 5 kind mutants, registry, H2Kind fail; the 25 passing are controls and tests of mechanisms that already existed: they matter through the switch-off inventory, not as fail-first).
- Not claimed: weakened predicates (condition mutation pass) are still out of reach by design (REVIEW4); the 83 unreached guards (mostly decoder guards on malformed bytes) have no test; validate "selector kind not in ceiling" and loads "float" guard look unreachable by design (DEDUCED).

Full test totals (coordinator run after the last edit, nice -n 19, single process, in groups): test_verify* 340 passed, 147 subtests; test_ops + terrain1/3 + rules1/3/5/7 + rules_coverage + edit15/19/21/25/27/29/31 + test_ui1 + test_ui_contract 437 passed. 0 failed.
