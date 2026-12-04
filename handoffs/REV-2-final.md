# REV-2 final (implementer, Sonnet 5.5). Not committed. Labels: LOCAL-MEASURED unless noted.

## Verified / refuted
| Finding | Verdict | Evidence (pre-fix, current branch) |
|---|---|---|
| M3-R-01 validate product set hard-coded | VERIFIED | compiler/validate/artifacts.py:21 PRODUCT_FILES = collision/features.arrow/features.json/provenance/visual only; loop at :57 never touched instances.arrow, assets.glb, materials.json, ownership.json, ledger.json; their absence/corruption left integrity PASS and the digest map (cache key input, run.py:60-76) unchanged |
| M3-R-02a unpack never checks completeness | VERIFIED | compiler/delivery.py:74-90 iterated doc["files"] only; zero-entry index + matching manifest wrote just manifest.json |
| M3-R-02b pack drops ledger if absent | VERIFIED | delivery.py:30-35 `(rel/"ledger.json").is_file()` guard |
| M3-R-04 kerb height labelled OBSERVED | VERIFIED | kerbs.py emit(): hk = OBSERVED when group-level gkerb; height = max(gate_min, median of d) (setup ~l.431) applied to edges without local support (walls ~l.557) |
Also found: unpack trusted delivery_file path text and did not check delivery_digest/size; fixed (entry must be `<name>.zst`, digests re-checked).

## Changes (one authority)
- NEW compiler/release_integrity.py: bound_files(manifest) (products + identity.ledger -> ledger.json; malformed binding/name, empty products, ledger-bound release with non-admissible product set = problem) and check_release(rel) (every bound file is a regular, non-symlink file with exact sha256+size; any file/dir not bound and not manifest.json = unknown extra; collects all problems; raises ReleaseIntegrityError).
- compiler/validate/artifacts.py: artifact_digests() delegates to check_release (PRODUCT_FILES removed); digest map now includes every bound file incl. ledger.json, so cache keys cover them. Integrity failure -> report integrity FAIL, no checks run, nothing cached, CLI exit 4 (unchanged path).
- compiler/delivery.py: package() runs check_release first (fails before writing anything; absent ledger/product/extra = DeliveryError). unpack(): delivery.json files must equal manifest bindings exactly (missing/unbound -> error), no extra files in package, entry delivery_file/digests must match, ALL files decoded+verified in memory first, then written (all-or-nothing; failure leaves out dir empty/uncreated).
- compiler/real/kerbs.py + DESIGN_M3T3.md (K4 superseded note): height assertion always INFERRED. Split evidence attrs per kerb feature: kerb_observed_length_mm (existing, both end vertices observed kerb votes), NEW kerb_observed_support_permille, kerb_group_has_observed_steps (replaces kerb_height_observed), NEW kerb_height_floored; report counter features_height_observed -> features_group_observed_steps. Feature meet kind was already INFERRED (footprint). Thresholds/gate/geometry untouched; kerbs stay opt-in. (Release digests of kerb-enabled builds will change: attrs/names changed; ESTIMATE none exist in saved baseline releases other than k3.)
- tests: compiler/tests/test_rev2.py (11): per declared kind (8 products + ledger) x missing/corrupt/truncated/directory, plus extra file/dir, unbound product, unbound ledger, malformed/non-admissible manifest -> artifact_digests, check_release, validate_release (integrity FAIL, no checks, cache empty); package refuses all and writes nothing; unpack: zero entries (the review reproduction), each omitted kind, unbound entry, missing/corrupt/extra delivery file leave no partial recovery, manifest substitution; kerb evidence unit test; positive control on real Rotterdam M3-V2 release (read-only; check_release + validate digests + pack level 1/unpack byte-identical, 10 files). Fail-first: old code is not retained (no VCS); the mutation fixtures reproduce the review's measured failure modes (old logic accepted missing/corrupt unlisted files and zero-entry index) - DEDUCED, not re-run against old code.
- test_validate.py _synthetic_release fixture: manifest entries gained "size" (real manifests always carry it; sizes are now mandatory). .github/workflows/tests.yml: test_rev2 added.

## Tests
test_rev2 11 OK; test_rev1 7 OK; test_m3k 14 OK; test_validate 25, test_validate2 23, test_product_formats 13, test_m2c OK. Full suite: see bottom.

## Residuals
- compiler/build.py verify_release (workspace commit integrity) is a second, older checker with the same semantics (plus name==digest and exact generation file set); not unified to avoid touching the commit path. DEDUCED consistent; unifying is a follow-up.
- Validation does not require a particular core set (e.g. collision present) beyond manifest-declared; a ledger-less legacy manifest may declare any set. load_scene fails if it needs an undeclared product.
- Real kerb-enabled compile was not re-run; the kerb change is attribute/label-only (unit-tested via emit, existing kerb tests pass).
- M3-R-04 roof 5% uncovered mixed-coverage note and M3-R-03/05/06 not addressed (out of scope).

## Full suite (nice 19, one thread, after all changes)
Ran 552 tests in 1228 s, OK (skipped=6, expected failures=17).
