# RUST-4 final: DIRECT native gate entry point; hook path removed (Opus, implementation; NOT committed)
Design note first: handoffs/RUST-4-design.md (invariants R1-R6). `ownership_exact.py` (sha256 d6d2b5a3...) and
`validate/policy.py` untouched; no compiler/real edits. Python stays the reference and the default (mode off unchanged;
native_bridge.py is not in the scene code digest -> DEDUCED default release bytes unchanged). Labels: LOCAL-MEASURED
unless stated. Raw: /home/tecnagamer/open3dearth-data/out/rust4/.

## What changed
- native/o3e-core/src/validate.rs (new): the whole `ownership_exact.validate` in Rust -> report bytes equal to
  `json.dumps(report, ensure_ascii=False, separators=(",",":"))` (insertion order). Mirrors: FE filter op order +
  exact 512-bit fallback, undecided-row counting and stats KEY PRESENCE, both +-T height evaluations, exact reporting rows
  via correctly rounded big-rational -> f64 (`div_round`, Python int true division), Python min/round semantics, stable
  owner sort, last-index `idx_of`, error order, JSON escaping. Reference raises -> error status (origin -> ValueError).
- gate.rs: `classify_pair_out` / `validity` shared by classify_full and the direct gate (no behaviour change; kernel
  suites pass). ffi.rs: `o3e_gate_validate` (ABI v2 sized buffers, offsets/UTF-8 checked, library-owned output +
  `o3e_buffer_free`), `o3e_gate_reference` (pinned reference digest).
- compiler/native_bridge.py: accel = ONE native call (no Python gate code runs: test patches every ownership_exact
  function to raise); shadow = native bytes == reference bytes BYTE FOR BYTE + canonical bytes, else NativeDisagreement
  (no report -> no cache entry). REMOVED: `_bound_validate`, `_Accel`, `_Observer`, `validate_crosschecked`,
  O3E_NATIVE_GATE_CHECK (set value -> ValueError pointing to shadow), tools/native/rust3_variants.py; rust2_gate.py is
  python-only. Kernels kept for tools/vector tests only. R4: engine requires library reference == imported
  ownership_exact digest (else NativeUnavailable). R5: non-str ids / non-int64 positions / non-int clearances / surrogates
  -> NativeUnsupported before execution. R6 (R-RUST3c residuals): `variant()` deep copy (schema_version 2, entry direct);
  library dlopen'ed from a private content-addressed copy (digest == executing bytes; rebinding the path gives a new handle).
- Tests: compiler/tests/test_rust4.py (16): fixtures, 60 random scenes (every stats key + verdict code reached),
  adversarial (empty, duplicates, out-of-range/uint64/int32 indices, domain limits, degenerate, control/unicode names,
  bad/self/huge crossings, 4 policies incl. back_to_back ERROR and theta<=alpha), targeted boundary cases, exact reporting
  path reached, threads 1==2 bytes, origin error parity, unsupported inputs, 8 report-byte mutations x 4 fixtures through
  Engine + Builder (all raise, no cache entry), no-hook checks, reference pin, deep-copy variant, content-addressed load.
  test_rust2 reduced to kernel tests; test_rust3/3b/3c adapted (hook doubles replaced by direct-gate doubles); CI job
  `native` runs test_rust4 too (.github/workflows/tests.yml; UNRUN remotely).

## Evidence
- Suites with the shared build (build/rust-target, lib+examples, 0 warnings; `cargo test` 20 passed): test_rust2 3 OK,
  test_rust3 10 OK (1 skip), test_rust3b 16 OK (1 skip = pipeline, run separately: OK 159 s, one release digest across
  off/shadow/accel/off/shadow), test_rust3c 12 OK, test_rust4 16 OK (out/rust4/suites_shared_lib.log). Regressions:
  test_ownership_exact 14, test_ownership 6, test_crash 3 OK.
- Fail-first: out/rust4/failfirst_residual_probe.log: HEAD tree: caller mutation of variant() changes the cache key;
  height-counter mutation without overlaps ACCEPTED; this tree: stable key, fails closed. test_rust4 on the HEAD tree:
  all skipped (no direct entry) / import error under O3E_REQUIRE_NATIVE=1 (out/rust4/failfirst_old_code.log).
- Rust mutants (tools/native/rust4_mutants.py, out/rust4/mutants.json): 20/23 DETECTED (2 only by cargo unit tests:
  v_to_mm ties, quotient ties). Survivors: `orient_key_presence` and `pair_steep_order` EQUIVALENT (DEDUCED: flat => N_h != 0
  so `_ccw` never drops an F x F pair; pair-steep predicate symmetric); `tilt_counts_x_only` = CORPUS GAP (no row where
  the tilt X sign is certified but X^2 - P1P2|N|^4 is not; Y = 0 has no integer solution, near-zero needs a constructed
  approximation) -> residual. Round 1 (out/rust4/mutants_round1.*) had 9 survivors; targeted tests + unit tests added.
- Real claims: docs/NATIVE_SWITCHOVER.md section 0 table. Bergen 9.2 s -> 0.91 s (10.1x), RSS 840 -> 394 MiB; Rotterdam
  30.4-32.4 s -> 2.64-2.70 s (11.6x), RSS 1847 -> 682 MiB; report == release ownership.json in every run; shadow 0
  mismatches; 2 threads 0.71 / 2.08 s. (int1 replication chain STOPPED by me after 2 int1 runs: the shared lock was saturated by other agents; partial
  ber_int accel 0.90 s vs python 9.1 s, equal bytes; rot_kerbs / old int1 rot_int not re-measured; rerun
  out/rust4/chain.sh when the lock is free.)

## Residuals / not done
- tilt Y-only undecided rows not in the corpus (mutant survives). Quotient-rounding term of the reporting bound: still
  `_REPORT_ERR_V + 2^-7` V (ownership_exact frozen; native mirrors it).
- Native domain is narrower than the reference (R5): wrong-typed claims raise NativeUnsupported instead of an
  INVALID_CLAIM report; |M| > 2^12 frames refused. Production inputs are inside the domain.
- Windows/macOS not run; no review yet (needs a different-family reviewer). Engine provenance in the release: not taken
  (release-byte change). S1 not declared. The shared default library build/rust-target was rebuilt from this tree.
Files: native/o3e-core/src/{validate.rs (new), ffi.rs, gate.rs, predicates.rs, lib.rs}, compiler/native_bridge.py,
compiler/tests/{test_rust4.py (new), test_rust2.py, test_rust3.py, test_rust3b.py, test_rust3c.py},
tools/native/{rust4_mutants.py (new), rust2_gate.py, rust3_gate.py, rust3_variants.py (deleted)},
.github/workflows/tests.yml, docs/NATIVE_SWITCHOVER.md, handoffs/RUST-4-{design,1,2,final}.md.
