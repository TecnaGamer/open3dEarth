# RUST-3 checkpoint 1 (Sonnet 5.5). Not committed.
Done: native/o3e-core/src/sweep.rs (grid box sweep == _box_pairs set+order; cargo tests vs brute force), gate.rs classify_full (class+lo/hi bit-identical
except +-0.0, + Python stats parity counters; flagged ill-conditioned rows recomputed by Python exact path), ffi o3e_box_pairs / o3e_gate_classify_full,
compiler/native_bridge.py: _Accel + validate_accelerated(mode accel|shadow) (env O3E_NATIVE_GATE=accel|shadow not yet wired in pipeline_real),
tools/native/rust3_bench.py, rust3_gate.py. Bergen shadow: 0 mismatches, report==ownership.json, 348 signed-zero-only lo/hi diffs (accepted, counted).
box sweep Bergen: flat 3.3 s -> 0.21 s (16x), mixed 0.36 -> 0.02 s, set+order equal. Data: out/rust3/.
Remaining: timing python vs accel (repeat, user/sys/wall/RSS), Rotterdam shadow, adversarial vectors (python tests), docs/NATIVE_SWITCHOVER.md, NATIVE_STRATEGY section, pipeline wiring, final handoff.
