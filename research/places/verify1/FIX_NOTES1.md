# VERIFY-5 fix notes (REVIEW1.md findings; implementer, uncommitted)
Scope: compiler/verify, tests, docs only. compiler/real and compiler/ops are untouched. Labels: LOCAL-MEASURED / DEDUCED / ESTIMATE.

## Mechanism per finding (one authoritative rule each)
- H1 provenance. `release._prov_feature_fields` splits a provenance feature record into digests: `obs.n`, `obs.ids`, `obs.<i>.positions_q`, `assertion_names`, `assertions`,
  `attr:<name>`, `attr_order`, `rest` (licence, attribution, source, terms, processing, role, key, kind). L-ZONLY frees ONLY `obs.ids`, `obs.<i>.positions_q`,
  `obs.<i>.assertions` and `obs.<i>.attr:<declared name>`; `rest` is never free. `decode_provenance` proves each observation id is the hash of its body and equals the
  features.arrow observation id (MANIFEST_DERIVED); `laws.consistency` proves the declared attr value in the geometry observation equals the feature's.
- H2 ceilings. `delta.CEILINGS[producer]` carries laws, selectors, `tol_um_max` (500 um) and `attrs` (the registry `terrain.HEIGHT_DERIVED`, kind bound taken from the
  registry). `laws._check_params` refuses a larger tolerance, undeclared or non-height-derived attrs, attr_kinds that differ from the registry. L-ZONLY requires the
  region to lie inside the selector polygon and below the area cap. `ceilings.sculpt_region` RECOMPUTES the allowed region from the layer ops
  (stroke support + `locality_margin_m`, buffered 2 cm) with the layered manifest's config; verify refuses (REFUSE DELTA_INVALID) a Delta polygon that exceeds it. A real producer
  without `--layer-ops` is REFUSED. The `test` producer exists only with `O3E_VERIFY_TEST_PRODUCER=1` (L3). The `rules` ceiling no longer offers L-OWNGEOM-Z (until V6).
- H3 binding. `compare.binding_violations`: Delta.layer must be `sha256:` of the layered manifest's ops input (every form, label or digest, checked); baseline manifest must have
  no experimental switch and no ops input (BASELINE); `baseline_recipe` equals the recipe digest and `producer.closure_digest` equals `admission.producer_closure_digest`
  (DELTA_BINDING); new Delta field `baseline_ops` (digest or "none") is compared to the baseline. `recipe.build_baseline` keys its workspace by the digest of (baseline region +
  recipe), takes the release via `build.current_release`, and runs `check_baseline_release` against its own manifest (`StaleBaseline`).
- M1 order. `release._partition(..., order=...)` validates each sidecar list against the writer sort rule per release (RECORD_ORDER refusal); lists with no writer rule
  (junction_zones, markings.sources, bridges records/sources) get a `<k>#order` digest record compared between releases. Ledger fids differ between builds, so cross-build
  comparison of order is on owner keys only where the writer sorts by them.
- M2 cross product. `laws.consistency` (run for every covered feature owner by the law's `cross`): collision corners equal `features.positions_q[triangles]` exactly; GLB POSITION
  equals the float32 local ENU in glTF axes (line features carry the +0.15 m lift; crease-shaded features are skipped and counted in `stats.cross_product_skipped`);
  observation ids equal the body hash. Code CROSS_PRODUCT.
- M3 L-OWNGEOM-Z rewritten per design: params `classes, tol_um, attrs, attr_kinds, base`; `base` lists the frozen foot vertices per owner; keys must match; lowest vertex must be in
  the base (LAW_BASE); base vertices frozen; other vertices xy within tolerance (LAW_XY); only features.arrow is law-checked, other artefacts via `consistency`.
- M4 types. `load_manifest`: `type(schema_version) is int`; inputs are named dicts; duplicate input names refused; manifest static compare is by canonical digest (so true != 1, 1.0 != 1) and the input order is checked.

## L-items
- L1 GLB defaulted keys: `nkeys`, `mkeys` and per-primitive `keys` are compared fields (removing `mode` is now a change). Fixed.
- L2 seam: `_seam_arrays` / `LZonly.post` include every F owner, covered or not. Fixed (fake-ctx test).
- L3 test producer guarded by env var. Fixed.
- L4 stacked pieces: `LOwnDerived` stacked branch has a `pieces` budget bound. Fixed.
- L5 `record.attach` asserts `layered_core_digest`, stages in `.tmp-*` and renames, cleans up on failure. Fixed.
- L6 time cap: `load_release(deadline)` checks between products, `verify` checks every 10000 records and after post. Fixed (`time_cap_s=0` refuses TIME_CAP).
- L7 Delta encoding unique: products explicit and sorted, polygon CCW from the smallest vertex, classes/attrs/keys sorted, entries sorted by canonical bytes. Fixed.
- L8 tests: `test_undeclared_height_derived_attribute_rejected` was vacuous; its non-vacuous replacement plants a height-derived attribute (`test_l8_*` in test_verify_v5.py); the `unittest.main()` guard moved to the end of test_verify_v3.py. Fixed.
- L9 the 1356 FREE flips in the toy manifest sweep are ACCEPTs (bytes that do not change any compared record), not catches; a single-bit flip cannot find reorderings, key removal or type swaps. Those
  classes are covered by the M1/M4/L1 tests, not by the sweep. Justified (documentation).
- L10 `Verdict.bound` is part of the verdict record, so the verdict digest binds what was compared. Fixed.

## Fail-first evidence (LOCAL-MEASURED)
`compiler/tests/test_verify_v5.py` (57 tests incl. subtests grouped) on `git archive HEAD` (pre-fix) with the helper-tolerant test_verify.py: 51 failed (pytest counts subtests), 20 passed,
4 skipped (NEW API tests skip). 34 distinct tests fail by test id: every probe P1-P7 (P1/P1', P2d, P2f, P3a-d, P4, P5, P6, P7, stale workspace) plus L1, L2, L4-L7, L10, M1, M3 negatives, H3 bindings.
Controls that pass on both trees (not counted as fail-first): the genuine sculpt ACCEPT, P2a (default tolerance sideways = LAW_XY), the b0-vs-b0 ACCEPT, M2 controls.
P2b/b' (huge tolerance), P2c (region), P2e (attrs) and the P2 tolerance/region/attrs ceiling tests PASS on HEAD (not in its failure list): in these the test helper or HEAD already refuses at Delta construction, so they are NOT fail-first evidence here and are reported as controls; the H2 evidence is P2d, P2f, attr_kinds, the env guard and the layer-region tests. I did not re-derive why HEAD passes them beyond this.
After the fix: 57 passed.

## Limitations R1-R6 (R6 now defined)
- R1 unfinished mutants: L-OWNGEOM-Z is tightened with positive and negative unit tests and removed from the `rules` ceiling until V6; GLB extra keys fixed (L1); kerb mutants and
  seam-drift-within-tolerance remain unfinished.
- R2 pier1 is swept by sampling (every region, lane, bit class), not exhaustively.
- R3 speed: the 10-product Rotterdam cold verify exceeded 10 s before; see SCORES for the new numbers.
- R4 the pickle cache is a trusted local path (opt-in `--cache`).
- R5 cross-product consistency: partly closed (M2). Remains: owners not covered by a Delta entry, instances anchors, B0 self-consistency, crease-shaded and painted GLB features,
  NORMAL/UV attributes.
- R6 (defined here): kerb "consistent fabrication inside the declared cap": a producer wrong AND declaring consistently within the ceiling is accepted (DESIGN 12.1).
- New residual R7: provenance per-index fields (`obs.<i>.*`): reordering supporting observations within a feature is treated as a change (conservative, possible false REJECT, not a false ACCEPT).
- New residual R8: tolerance ceiling 500 um is a chosen value (the review suggested a smaller figure; not measured against real sculpt noise).

## SWEEP_V5 and speed (LOCAL-MEASURED 2026-12-14, nice, single process, load avg 6-8 from other work)
Sampled sweep (cap 16, min-samples 16) on toy (8 products + manifest) and pier1 (7 products): 0 survivors, 0 crashes, 0 uncovered regions in every row; raw rows in sweep_results_v5.txt.
Toy manifest: 6825 flips = 3888 REFUSE, 2136 CHANGED, 801 FREE (accepted unchanged; see L9). New refusal codes (RECORD_ORDER, MANIFEST_DERIVED) fire in the sweep. The real pier1 release decodes
under the new ordering rules and H1 field split with no false refusal (M1/H1 real-data check; Fells flata sculpt test also passes).
Speed (verify B vs copy, empty Delta): pier1 cold 6.7 s, cache miss 9.7 s, hit 2.5 s; Rotterdam 10-product cold 13.6 s (was 11.3 s; load 8 vs the earlier run, the added checks are not separated),
cache hit 3.6 s (was 3.3 s). R3 stays MISSED cold for the 10-product set (budget 10 s); pier1 within budget.
