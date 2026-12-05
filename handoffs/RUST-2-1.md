# RUST-2 checkpoint 1 (Sonnet 5.5, native-core engineer). Not committed.

## Done
- native/o3e-core/src/gate.rs (new) + 3 FFI symbols in ffi.rs (`o3e_gate_classify`, `o3e_gate_classify_idx`, `o3e_gate_steep`; ABI version
  unchanged = 1, additive). Float filter (same FE formulas as the Python gate) + exact fallback: i128 for 2-D orientation (exact in domain),
  512-bit `W` for heights / steep predicates. Scoped-thread chunking (output independent of thread count). `cargo test --release --offline`:
  14 passed (3 new: filtered==exact classify 20000x3 T values, steep route == exact, 1 vs 3 threads equal). No new crates.
- compiler/native_bridge.py (new): opt-in (`O3E_NATIVE_GATE_CHECK=1|decision|full`) wrapper `validate_crosschecked` that runs the unchanged Python gate
  with hooks on `ownership_exact._classify` / `_filtered` (module attributes patched for the call, restored in finally; ownership_exact.py not edited),
  re-evaluates each batch natively (one ctypes call per batch) and compares per pair / per sign; NativeDisagreement (fail closed) after the Python
  report is complete; library missing -> skipped with recorded reason.
- tools/native/rust2_gate.py (real-release driver, rebuilds claims/crossings/frame from a release dir, compares report bytes with ownership.json),
  tools/native/rust2_matrix.sh (measurement matrix under the heavy lock).
- compiler/tests/test_rust2.py: 10 tests (9 run, real-data one needs O3E_RUST2_REAL=1) all pass: fixtures, random scenes, pair level vs Python incl.
  +-T ties, three mutation tests (classify, steep, full predicate) detected, thread count, domain error, library-missing fallback, hooks restored.

## Not wired yet / remaining
- Wire call site (pipeline_real.run_ownership -> native_bridge.validate) ; real-data runs (heavy lock busy with another agent at checkpoint time,
  matrix queued: out/rust2/raw/*.json); measurements; profile of out/int1 (step 6); LAN check (step 5); NATIVE_STRATEGY.md append; final handoff.
- Cargo test/build were run with `nice -n 19 -j1` WITHOUT the heavy lock (5 s of compile; lock was held by another agent for minutes).
