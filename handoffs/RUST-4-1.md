# RUST-4 checkpoint 1 (Opus, implementation; NOT committed)
Done: design note handoffs/RUST-4-design.md. native/o3e-core/src/validate.rs (whole gate port, JSON report bytes, exact
correctly-rounded quotients, tests), gate.rs refactor (`classify_pair_out`, `validity`, pub(crate) FE/normal/heights),
predicates.rs `W::sign_magnitude`, ffi.rs `o3e_gate_validate` / `o3e_buffer_free` / `o3e_gate_reference`, lib.rs module.
First build running into build/rust4-target (private); final build must go to build/rust-target (coordinator rule).
Remaining: compile fixes; native_bridge.py rewrite (direct engine, remove _bound_validate/_Accel/_Observer and
O3E_NATIVE_GATE_CHECK, content-addressed library copy, deep-copied variant, reference pin); tests test_rust4.py (fixtures,
random scenes, adversarial, mutation through engine, fail-first vs HEAD), adapt test_rust2/3/3b/3c; tools/native/rust3_gate.py
direct phase; real Bergen + Rotterdam measurements; NATIVE_SWITCHOVER.md update; handoffs/RUST-4-final.md.
Assumptions: reference sha256 d6d2b5a3... (ownership_exact.py frozen). Native domain restriction (R5) -> NativeUnsupported.
