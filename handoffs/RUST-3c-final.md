# RUST-3c final: invariants from reviews/R-RUST3b.md (Opus, implementation; NOT committed)
`ownership_exact.py`, `validate/policy.py`, `compiler/real/*.py` untouched. Python gate stays default and reference. Evidence labels:
LOCAL-MEASURED unless stated. Raw logs: /home/tecnagamer/open3dearth-data/out/rust3c/. New library built into a PRIVATE target
(/home/tecnagamer/open3dearth-data/build/rust3c-target, `--locked --offline -j 2`, 0 warnings); the shared default build
(build/rust-target, ABI 1) was NOT replaced: until it is rebuilt from this tree, accel/shadow with the default path fail closed with
"ABI mismatch" -> NativeUnavailable (intended; rebuild with `cargo build --release --locked --lib --examples` in native/).

## Invariants -> one mechanism each (compiler/tests/test_rust3c.py, 14 tests)
- I1 snapshot: `Engine` is a frozen dataclass (mode, check, lib, threads, reason, log, bridge) built only by `engine()`, the only reader of
  O3E_NATIVE_*; `Engine.run` passes its fields to `_observe`/`_accelerate` (the old per-call `_threads()`/`_log()` env reads are gone);
  `variant()` uses the same fields; bridge digest hashed once at import. Public `validate_crosschecked`/`validate_accelerated` are thin
  wrappers over one snapshot. O3E_NATIVE_THREADS must be 1|2 (was: silently clamped/defaulted); the default engine reads nothing more.
  Tests: snapshot threads used by every kernel call in 4 modes after the env changes (1->2 and 2->1); a guarded os.environ raises on any
  O3E_ read during run/variant; frozen fields; pipeline has exactly one `native_bridge.engine()` feeding both key and execution.
- I2 fail closed: `_fail_closed(rec)` is THE rule, applied by `Engine.run` to every non-default call after logging; accel now carries
  `mismatches` (incl. class differences on its Python reporting-fallback rows). Tests: accel with a library that flags a row and lies
  about its class raises (was OK); Builder.run with a disagreeing engine writes NO entry in accel/shadow/decision/full, and the good
  engine of the same variant then executes; negative control: flag-only forcing (correct class) gives the reference report in accel and
  is a `classify_report_mask` disagreement in shadow.
- I3 FFI sizes: ABI v2 for the 6 gate kernels: every buffer is (pointer, element count); Python passes `arr.size` of the array actually
  passed, allocates outputs only from n/m/dim and ONE table (`_ABI`, `_PRED_ROWS`, `_PRED_NEEDS_B`, `_STATS_LEN`); `_Lib.pred` no longer
  takes `rows` (R-RUST3b attack impossible); B must be absent for kinds without B. Rust `sized()` re-derives every count (a/b 9n,
  outputs n/3n/rows(kind)*n, params per kind, stats 4/7 now required, count 1, box out even) and returns BadShape before any slice.
  Tests: mock records the counts for all kernels/kinds; raw child process: each of the 7 classify_full counts +-1, classify/steep/idx
  outputs and stats, pred with another kind's rows / short out / unexpected or short B, box lo/odd out/count -> all BAD_SHAPE, correct
  calls OK; every predicate kind runs with the Python table. tools/native/o3e_native.py (RUST-1 tooling) moved to v2 pred_signs.
- I4 CI: `.github/workflows/tests.yml` job `native` (cargo build --release --locked --lib --examples, cargo test, test_rust2/3/3b/3c with
  O3E_REQUIRE_NATIVE=1 + O3E_NATIVE_LIB/O3E_RUST3VEC); triggers on native/** and tools/native/**. UNRUN (not triggered or verified
  remotely); a static test checks the job. HYPOTHESIS: ubuntu-latest's preinstalled cargo >= rust-version 1.80 and crates fetch works.
- R5 reporting threshold vs exact rationals (cheap, done): 5,954 overlapping sliver rows (5 seeds), 3,287 on the exact path; 610 unflagged
  rows within 4x below and 547 flagged within 4x above `_REPORT_ERR_V`; for 12,671 candidates on unflagged rows actual error <= FE bound
  + |q| 2u (max ratio 0.32); worst unflagged reported extremum 3,839 V < 2^14; flagged rows equal float(exact) bit-for-bit; native mask ==
  threshold rule. DEDUCED: the quotient rounding term missing from the FE bound is <= 2^-7 V (|q| < 2^46), so the guarantee is
  `_REPORT_ERR_V + 2^-7` V; closing that needs an ownership_exact change (frozen here) -> left open as a documented residual.

## Fail-first
`failfirst_old_code.log`: the final test file against HEAD code (git archive) + the ABI-1 library: 11 of 14 fail (threads re-read,
env read after snapshot, mutable engine, threads not validated, accel disagreement returned OK and was cached, no size table/ABI v2, CI
job missing). Passing on old code: pipeline single-snapshot check (already true), the negative control, and R5 (new validation).

## Results (Linux x86_64, nice 19, <= 2 threads, heavy work under /tmp/o3e-heavy.lock, bounded by timeout)
- cargo test --release: 17 passed. test_rust3c 14 OK; test_rust3b 18 OK (1 skip: pipeline, run separately); test_rust3 13 OK (1 skip);
  test_rust2 10 OK (1 skip), all with O3E_REQUIRE_NATIVE=1 and the new library.
- Bergen ber_int real shadow (O3E_RUST3_REAL=1): OK (19.8 s). Rotterdam warm-cache rollback (O3E_RUST3B_PIPELINE=1, off->shadow->
  accel->off->shadow): OK (185 s), one release digest for all 5 runs.
- Regressions: test_m0_fix 32 OK, test_crash 3 OK, test_ownership 6 OK, test_ownership_exact 14 OK.
- Default-mode product bytes: Bergen bergen_slice1_int3 compile from this working tree (native env unset; 160 s wall, 1.79 GB RSS):
  release 3caa2ab6...e2de, all 12 files sha256-IDENTICAL to REG-4 incl. manifest.json (out/rust3c/ber_release_sha256.txt): not even
  the release id moved, because no file in the scene code digest (compiler/real/*.py, ownership_exact.py, ...) changed. Rotterdam
  default compile not run (same reasoning, DEDUCED).
- Final rerun after the last edit (bridge digest at import): test_rust3c/3b/3/2 all OK (out/rust3c/final_*.log).

## Not done / residual
- Vector corpus re-run (rust3vec) not repeated: gate.rs/sweep.rs/predicates.rs unchanged and the runner calls the kernels directly, not
  the FFI (DEDUCED no drift); the R3V2 corpus file was deleted after RUST-3b. Windows/macOS not run.
- RUST-1 coordinate/canon/identity FFI functions keep v1 argument lists (outputs sized from the same n the caller passes; not used by the
  compiler). Library replaced on disk inside one process is still not detected (dlopen cache). Direct native entry point (S3) still open.
- The shared default library must be rebuilt from this tree before anyone uses accel/shadow with the default path.
Files: compiler/native_bridge.py, compiler/tests/{test_rust3c.py (new), test_rust3b.py, test_rust2.py}, native/o3e-core/src/ffi.rs,
tools/native/o3e_native.py, .github/workflows/tests.yml, docs/NATIVE_SWITCHOVER.md. Reviewer of a different family needed (R-RUST3c).
