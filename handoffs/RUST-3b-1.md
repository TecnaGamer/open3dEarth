# RUST-3b checkpoint 1 (Opus, implementation; not committed)
Done: fail-first evidence (out/rust3b/failfirst_before.log: 15 errors + raw-ABI child SIGSEGV; probe_old.log: off call credited 3
native calls to a paused shadow; shadow with missing lib returned; flag_over mutation undetected).
Code: compiler/native_bridge.py rewritten (Engine snapshot + variant(), _bound_validate per-call kernels, caps rust2/rust3,
NativeUnavailable, FFI validation, expected_report_mask); compiler/build.py Builder.run(variant=); pipeline_real run_ownership uses
one engine snapshot; native ffi.rs checked span/no_alias/one; gate.rs no unsafe (chunks_mut jobs); rust3vec.rs R3V2 + exit codes;
make_rust3vec.py write_vectors(); rust3_variants.py no patching; test_rust3b.py (new), test_rust3/test_rust2 updated.
Open: cargo build waiting on /tmp/o3e-heavy.lock (other agents' queue); then: run test_rust3b raw ABI + VectorRunner, cargo test,
pipeline warm-cache test (O3E_RUST3B_PIPELINE=1 under flock), docs/NATIVE_SWITCHOVER.md, final handoff.
