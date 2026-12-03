# M0-fix checkpoint 2 | implementer Claude Opus | 2026-12-03

## Done (code, uncommitted)
- compiler/identity.py: IdentityLedger replaces Registry (decisions-only hash-chained log; serial IDs
  f-<authority>-<serial>; aliases, SELECT, SPLIT/MERGE fresh IDs, RETIRE releases aliases; validate-then-mutate;
  replay uses the same transition function). compiler/workspace.py: CURRENT commit record (release, manifest digest,
  ledger digest), workspace marker, fail-closed load_ledger, explicit recover.
- build.commit_generation: ledger snapshot in CAS + release dir (ledger.json) + manifest identity.ledger; one CURRENT
  write; corrupt same-hex dirs republished as <hex>~n and quarantined only after CURRENT moved. verify_release: shape,
  exact file set, never raises. Builder cache entries shape-checked. store: fail closed without fcntl; dir fsync errors
  propagate; mkdirs fsyncs new dirs; run log written inside the lock.
- ownership.py v2 (shared by scaled validator): INVALID_CLAIM gate (shape/empty/non-finite/degenerate <=1e-6 m^2);
  steep/vertical (|n_z|<0.05) facing-aware coplanar predicate; per-piece/per-part order; category significance
  (area > 1e-3 m^2 or >= 1% of smaller claim); contact width 5 mm (2A/P) = boundary contact.
- coordinates.py: range checks before casts (no abs), uint/int64-min safe, absolute half-even tie policy for both
  routes, inverse validates dtype/shape/domain/extent, CRS contract table, no int() truncation, error budget doc.
- observations.py: bytes-backed immutable arrays; Provenance.terms; terms.py + terms/registry.json gate
  (UNKNOWN_TERMS, TERMS_LICENCE_MISMATCH, TERMS_SOURCE_MISMATCH, MISLABELED_EVIDENCE, UNKNOWN_PROCESSING_STEP);
  provenance.json carries rehashable observation bodies + selection links.
- M1: sources/scene carry terms; STEP_EVIDENCE table; relation provenance = source record (not inferred deck chain);
  encode_scene drops degenerate triangles after quantization (step drop-degenerate-tris@1, 7455 dropped).
- Tests adapted (assertion-level, same invariants): test_identity_obs Identity (ledger API; UPDATE events no longer
  exist -> asserts no new decision), test_compile._fid + release file list (+ledger.json), test_crash (CURRENT via
  current_release; "registry" kill point removed -> covered by test_m0_fix R05 no-window test).

## Evidence so far (LOCAL-MEASURED)
M0 36 + fix 32 tests OK. Rotterdam after-fix clean compile: 51.1 s, RSS 576,988 KiB, release 100,194,507 B
(provenance 6,820,617 [+bodies], ledger 850,905), stacked 367 (was 346), 2949 features, status OK.
Pre-fix gate on Rotterdam would have FAILED twice before final policy: per-part sampling found a real sliver where
an inferred deck ramp crosses a clamped roof (old validator skipped it: no samples in sub-2cm parts); resolved by the
explicit 5 mm contact-width rule (documented tolerance), not by weakening tests.

## Remaining
Full suite run (bg), ADR-identity.md, DESIGN_M0/M1 notes (tolerance 50 mm, ledger, terms), final metrics, handback.
