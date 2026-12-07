# RUST-5 checkpoint 1 (Opus, implementer, 2026-12-07)
Done: design note handoffs/RUST-5-design.md (I1-I5). compiler/native_bridge.py: `snapshot()` -> `GateInput`
(FrameSnapshot, PolicySnapshot, frozen claim/crossing field tuples; `_freeze`/`_thaw`; InputNotPlain), `Engine.run` snapshots
in every mode and feeds OX.validate(*inp.reference_args()) / `_marshal_input(inp)`; `_native_policy` value admission;
`_call` requires owndata + base None; `_in` requires OWNDATA. compiler/tests/test_rust5.py (11 tests), test_rust4.py
(claim/crossing subclass now admitted -> modes agree; unittest.main moved to the end). tools/native/rust5_snapshot.py.
Evidence: fail-first on HEAD 04dc972: out/rust5/failfirst_head_04dc972.log (9 of 11 fail; the 3 R-RUST4b cases fail
for the reviewed reason: NativeDisagreement in shadow x2, spy reached x1). With the change: test_rust2 3, rust3 10 (1 skip
O3E_RUST3_REAL), rust3b 16 (1 skip pipeline), rust3c 12, rust4 24, rust5 11, ownership_exact 14, ownership 6, crash 3: OK
with O3E_REQUIRE_NATIVE=1 (out/rust5/suites.log).
Running: out/rust5/chain.sh (Bergen + Rotterdam: snapshot cost, off/accel/shadow vs ownership.json, OX direct baseline).
Remaining: chain results; pipeline warm-cache test (O3E_RUST3B_PIPELINE=1) under the lock; optional R-RUST4b nit 1
(in-memory reference vs on-disk digest); docs/NATIVE_SWITCHOVER.md section; final handoff.
