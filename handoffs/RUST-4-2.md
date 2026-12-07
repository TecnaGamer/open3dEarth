# RUST-4 checkpoint 2 (NOT committed)
Done since -1: direct gate builds (private target build/rust4-target); native_bridge rewritten (direct engine, hook path
removed, content-addressed library copy, deep-copied variant, reference pin, NativeUnsupported domain); test_rust4.py
15 tests OK against the new library; test_rust2 (3, kernels only) / test_rust3 (10, 1 skip) / test_rust3c (12) OK,
test_rust3b OK except VectorRunner (needs the examples build); fail-first: out/rust4/failfirst_residual_probe.log (old
tree: variant key mutable + height-counter mutation accepted; new: stable + fails closed); default-path regressions
test_ownership_exact 14 / test_ownership 6 / test_crash 3 OK.
Queued under /tmp/o3e-heavy.lock (other agents hold it for long compiles): shared build build/rust-target (lib+examples +
cargo test) -> build/tmp/rust4_build.log; Rust mutants tools/native/rust4_mutants.py -> out/rust4/mutants.{log,json};
then measurement chain out/rust4/chain.sh (reg4 ber/rot + int1 ber_int/rot_int/rot_kerbs; python/accel/shadow, 1 measurement
per process) -> out/rust4/raw/*.json.
Remaining: run chain after the build; fill docs/NATIVE_SWITCHOVER.md "RUST4-MEASUREMENTS"; test_rust3b VectorRunner with
the shared build; handoffs/RUST-4-final.md.
