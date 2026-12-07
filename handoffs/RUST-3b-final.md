# RUST-3b final: fixes for reviews/R-RUST3.md (Opus, implementation; NOT committed)
Python gate still the default and the reference; `ownership_exact.py` and `validate/policy.py` untouched; no kerb/markings files touched.
Release bytes: unchanged in EVERY mode (default `off`: cache entry and action key byte-identical; accel/shadow: the engine keys only the
cache entry, not the manifest `action_key`). Evidence labels: LOCAL-MEASURED unless stated. Raw logs: /home/tecnagamer/open3dearth-data/out/rust3b/.

## Fail-first (old code, before any fix)
- `failfirst_before.log`: new test_rust3b: 15 errors (missing API) + raw-ABI child died with SIGSEGV (-11) on null/misaligned/aliased calls.
- `probe_old.log` (behavioural, old API): an `off` call during a paused shadow call made 3 native calls credited to the shadow lib;
  shadow with a missing library returned a report (native False); "flag every overlapping row + corrupt extrema" passed shadow undetected.

## Finding -> fix (one authoritative mechanism each)
1. Cache bypass: `native_bridge.engine()` = ONE immutable snapshot (mode, check level, library, threads) that both runs the gate
   (`Engine.validate`) and keys it (`Engine.variant()`: mode, check, library sha256/ABI/caps, bridge source digest, threads; None for the
   default). `Builder.run(..., variant=)` keys a separate cache entry `digest({key, variant})`, stores and re-checks `variant` in the entry,
   returns the UNCHANGED action key. pipeline_real: 2 edits only (snapshot before the ownership action; `variant=` passed).
   A shadow-variant entry exists only after a completed comparison (fn raises otherwise) = the comparison evidence for reuse.
2. Shadow with no native: accel/shadow raise `NativeUnavailable` (also in `engine()`, i.e. before any cache lookup); unknown
   `O3E_NATIVE_GATE`/`O3E_NATIVE_GATE_CHECK` values raise ValueError. Symbols bound per capability (`rust2` / `rust3`): a RUST-2-only library
   keeps the RUST-2 observation (tested with a symbol-hiding handle) and is refused for accel/shadow. RUST-2 observation with no library is
   still a recorded skip (observation only; documented).
3. Global patching: removed. `_bound_validate(kernels)` runs `OX.validate` from a private copy of the module's function globals with the
   call's kernels; the module object is never modified; reference passes use the unmodified module functions. rust3_variants.py updated.
4. FFI: Python `_Lib` validates dtype kind, ndim/shape, A/B equal length, index range, box shapes, owner length; inputs made C-contiguous
   + aligned (`np.require`), outputs `np.zeros`, never-null pointers (static dummy for empty). Rust ffi.rs: checked `span` (non-null, aligned,
   checked count*size and end address), `no_alias` for all gate kernels (outputs vs inputs and each other), required non-null `count`
   (also n == 0), `one()` for scalar outputs, RUST-1 functions also go through the checked `sl`/`sl_mut`. Buffer contract documented in
   ffi.rs (caller obligations: liveness, initialized outputs, exclusivity, inputs not mutated). gate.rs: `SendPtr`/`unsafe` removed
   (chunks_mut jobs); sweep/gate/predicates.rs now have no `unsafe` (D.1 corrected in docs).
5. Fallback mask: shadow compares the native exact-reporting mask with `expected_report_mask` (reference orient signs + the
   `_approx_heights` bound rule; also flags rows with no valid candidate, the native rule). Vector format R3V2 (mask added);
   rust3vec.rs checks the mask, exits 1 on any discrepancy, 2 on unsupported (R3V1) files; make_rust3vec.py has `write_vectors()`.
6. Mutations via the public entry (`Engine.validate`, what the pipeline calls): cls, lo, hi, stats_orient, stats_height, flag_over (+corrupt
   extrema), drop_pair, reorder: every kind reached by >= 1 fixture and every reached call raised; flag_under on sliver vectors.
   CI: `O3E_REQUIRE_NATIVE=1` turns a missing library/runner into a failure in test_rust2/3/3b.

## Results (Linux x86_64, nice 19, -j2 / <=2 threads, heavy work under /tmp/o3e-heavy.lock)
- cargo build release: 0 warnings; cargo test --release: 17 passed.
- test_rust3b 18 tests (incl. Rotterdam warm-cache rollback off->shadow->accel->off->shadow: ownership re-executed only on engine change,
  off reuses the off entry, one release digest for all 5 runs; 188 s) OK; test_rust3 13 OK (1 skip = real data), test_rust2 10 OK (1 skip);
  FfiContract incl. new 1-vs-2-thread classify_full byte parity (n = 0,1,2,3,~4k) OK.
- Full RUST-3 vector corpus (848,436 pairs + 9 box sets, converted R3V1->R3V2 with the Python mask, `out/rust3b/v1_to_v2.py`): 0 class /
  0 lo-hi / 0 flag-mask mismatches, stats parity, FNV b62b632b8956ab0b = the RUST-3 value (the unsafe->safe refactor changed no output).
- Bergen ber_int real shadow (O3E_RUST3_REAL=1): report == release ownership.json, 0 mismatches (20 s).
- Regression: test_m0_fix 32 OK, test_crash 3 OK (Builder cache users).

## Not done / residual (honest)
- Windows and macOS re-run of the RUST-3 vectors after the ffi/gate change: NOT run (Linux only; FNV unchanged suggests no drift).
- Rotterdam rot_int/rot_kerbs real shadow not re-run (Bergen only).
- Engine not recorded in release provenance (would change release bytes; user decision: no release-byte changes). S3 also needs a direct
  native entry point (accel still runs the Python flow with two native kernels) - recorded in docs/NATIVE_SWITCHOVER.md section 4.
- Reporting bound remains "reference parity" (R-RUST3 point 5): no rigorous division-roundoff term added (would touch ownership_exact).
- Library identity = sha256 of the file at first load in a process (verified unchanged across dlopen); replacing the file later in the same
  process is not detected (dlopen caches by path).
- Python inputs may still be borrowed (not copied) when already int64 C-contiguous aligned: a concurrent mutator thread would violate the
  contract; gate inputs are call-local temporaries.
- A cached shadow verdict is reused for identical inputs + identical engine (by design); a reviewer may prefer "always re-run shadow".
Files: compiler/{native_bridge,build}.py, compiler/real/pipeline_real.py (2 edits), compiler/tests/{test_rust3b (new), test_rust3,
test_rust2}.py, native/o3e-core/src/{ffi,gate}.rs, native/o3e-core/examples/rust3vec.rs, tools/native/{make_rust3vec,rust3_variants}.py,
docs/NATIVE_SWITCHOVER.md. Reviewer of a different family needed (R-RUST3b).
