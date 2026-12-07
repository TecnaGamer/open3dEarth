# RUST-5 final: ONE plain-data input snapshot feeds every gate engine (Opus, implementer; NOT committed)
Design note first: handoffs/RUST-5-design.md (I1-I5); checkpoint handoffs/RUST-5-1.md. `ownership_exact.py`,
`validate/policy.py`, compiler/real/, compiler/validate/ and native/o3e-core untouched (no rebuild needed). Labels:
LOCAL-MEASURED unless stated. Raw: /home/tecnagamer/open3dearth-data/out/rust5/.

## Root cause (DEDUCED) and the one mechanism
R-RUST4 B1/B2 and R-RUST4b items 1-2 all came from the engines reading the CALLER'S objects separately (marshal once,
reference again; crossings iterated 3x; `frame.origin_q` kept by reference while `frame.basis` was read later; policy
behaviour through overridable code). RUST-4b's exact-type checks patched classes of such objects. Now:
- I1 `Engine.run` (off, accel, shadow) first calls `native_bridge.snapshot()` -> `GateInput`: the ONLY reader of the
  inputs; each container iterated once, each attribute read once, fixed order (frame, policy observables, claims, crossings).
- I2 `_freeze` keeps plain data only: exact str/int/float/bool/complex/bytes/None, numpy bool/int/float scalars, exact
  tuple/list/dict (frozen; thawed back to list/dict for the reference), exact non-object ndarray COPIED (owned, C order,
  same dtype) and made read-only. Anything else -> `InputNotPlain` (subclass of NativeUnsupported) in EVERY mode.
  Claim/Crossing records are read and rebuilt (subclass overrides cannot act after capture); the policy is captured as
  its observables (t_v, ratios, back_to_back, to_record()), so a Policy subclass keeps its reference semantics by default.
- I3 the reference gets `GateInput.reference_args()`, the native gate `_marshal_input(GateInput)`; shadow compares two
  functions of the same value.
- I4 native admission = value rule on the snapshot: leaf domain checks as before; policy admitted iff its capture equals
  (type-strict) the capture of `Policy` with the same fields (replaces `type(policy) is Policy`; record type checks removed).
- I5 (R-RUST4b B3) `_call` requires every buffer to OWN its allocation (`owndata`, `base is None`); `_in` requires OWNDATA
  (copies caller views); `_marshal_input` builds owned buffers (one `np.concatenate(dtype=int64)` instead of per-claim copies).
- R-RUST4b nit 1: `_require_direct` also runs `_reference_drift()`: executes the on-disk ownership_exact source into a
  private module (never in sys.modules) and compares every module-level definition with the imported one (code objects,
  defaults, class members incl. __slots__, dataclass fields, constants type-strictly); any difference or an unloadable
  file -> NativeUnavailable. 9-12 ms per accel/shadow `engine()`; default engine unaffected.
- R-RUST4b nit 2: `unittest.main()` moved to the end of test_rust4.py.

## Evidence
- Fail-first (HEAD 04dc972 tree via `git archive` + the new test file): out/rust5/failfirst_head_04dc972_v2.log: 11 of 13
  test_rust5 tests fail. The three R-RUST4b cases fail for the reviewed reason: stateful crossings and frame getter ->
  NativeDisagreement in shadow (accel OK vs reference ERROR); as_strided undersized view reached the (spy, non-forwarding)
  native call. Imported-reference drift: engine created on HEAD (FAIL). Read-once counter: owner read 3x on HEAD. The two
  passing are regression guards (default bytes unchanged; Policy subclass keeps semantics by default, refused natively).
- With the change (O3E_REQUIRE_NATIVE=1, out/rust5/suites{,2,3}.log): test_rust2 3, rust3 10 (1 skip: O3E_RUST3_REAL),
  rust3b 16 (1 skip: pipeline, run separately below), rust3c 12, rust4 24, rust5 13 OK; test_ownership_exact 14,
  test_ownership 6, test_crash 3 OK.
- Python vs native report bytes: test_rust4 DirectParity (fixtures, 60 random scenes, adversarial, boundary, exact-reporting
  slivers, threads) byte-equal; real releases (out/rust5/raw): Bergen and Rotterdam off / accel x2 / shadow all
  `report == release ownership.json`, shadow 0 mismatches.
- Whole-invariant tests (test_rust5): every caller attribute read exactly once per call in every mode (counting duck
  records, 3 fixtures); hostile records (later reads perturbed + previously handed arrays corrupted in place) give
  identical bytes in all modes = reference on first-read values; a getter corrupting another claim's array; record
  subclasses incl. `__eq__ -> True`; snapshot arrays owned/read-only/no shared memory; non-plain values refused in every
  mode before any engine; default engine report == reference report (dict equality, lists stay lists) on all fixtures x 3
  policies + 20 random scenes, `variant()` None.
- Overhead (nice 19, load 0.9-1.2, one process per measurement): Bergen 767 k tris / 4785 claims / 32 MiB arrays:
  snapshot 15.6-16.3 ms, reference_args 4.4 ms; accel 0.926 / 0.929 s wall (snapshot 17 ms = 1.8 %, marshal 14 ms,
  native 0.89 s; RUST-4 was 0.90-0.94 s); off 9.212 s vs direct ownership_exact.validate 9.218 s. Rotterdam 1.37 M tris:
  snapshot 18-23 ms (0.9 % of accel 2.66-2.68 s); off 29.9 s (direct 33.8 s ran at load 2.3->3.9, not comparable).
  Peak RSS (single samples): off +53 MiB (Bergen 894 vs 841) / +62 MiB (Rotterdam 1905 vs 1843); accel 417-420 MiB
  (RUST-4 394, other session) / 712-715 (RUST-4 682): the snapshot copy of the claim arrays.
- Pipeline warm-cache rollback (Rotterdam slice off/shadow/accel/off/shadow, O3E_RUST3B_PIPELINE=1, heavy lock): OK,
  177 s (out/rust5/warm_cache_pipeline.log); ran on the bridge before the last `_reference_drift` try/except hardening.

## Behaviour changes / caveats
- Default engine: identical bytes and cache keys for plain inputs; NON-plain inputs (MaskedArray/ndarray subclasses,
  object arrays, str/int/list subclasses incl. np.str_, arbitrary objects as values) now raise InputNotPlain instead of
  running the reference on them. Exceptions from caller getters now surface at snapshot time (before any engine), and
  read order is the snapshot's (frame, policy, claims, crossings), not the reference's.
- Accel/shadow now ADMIT Claim/Crossing subclasses and duck-typed records/policies (read once, rebuilt); test_rust4
  blocker2 expectations changed accordingly (modes must agree instead of refusal). Str subclasses / masked arrays still
  refused (InputNotPlain).
- `_reference_drift` executes the on-disk ownership_exact.py (repo code) per accel/shadow `engine()`; a patched/mocked
  ownership_exact makes engine() refuse (test_rust4 no-hook test now builds the engine before patching).
- Bridge digest changed -> non-default engine cache variants change (intended); default variant None.
- Another agent modified compiler/real/*, compiler/tests/test_terr3v{1,2}.py in this tree during RUST-5 (not mine; the
  pipeline test ran against that working tree).
- Not done: Windows/macOS; no review yet (needs a different-family reviewer); `cargo test` not run (native unchanged).
Files: compiler/native_bridge.py, compiler/tests/test_rust5.py (new), compiler/tests/test_rust4.py,
tools/native/rust5_snapshot.py (new), docs/NATIVE_SWITCHOVER.md (section 0b), handoffs/RUST-5-{design,1,final}.md.
