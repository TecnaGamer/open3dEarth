# RUST-5 design note: ONE plain-data input snapshot per gate call (Opus, implementer, 2026-12-07)

## Root cause (DEDUCED from reviews/R-RUST4.md, reviews/R-RUST4b.md)
Every R-RUST4/4b verdict divergence has one shape: the engines READ THE CALLER'S OBJECTS SEPARATELY. `_marshal` reads
claims/crossings/frame/policy once for native; `ownership_exact.validate` reads them again (crossings 3x, `c.owner` many
times, `frame.origin_q` kept BY REFERENCE while `frame.basis` is read later, `policy.t_v`/`to_record()` via overridable
code). Any object whose reads are not pure (stateful iterables, getters, subclasses overriding methods, masked arrays,
aliased arrays mutated by a getter) gives the engines different inputs. RUST-4b patched classes of such objects by exact
type checks; the iteration/getter cases show the patching cannot be complete (R-RUST4b items 1-2).

## Invariant (ONE mechanism)
I1. `Engine.run` (every mode: off, accel, shadow) first builds `GateInput = snapshot(claims, crossings, frame, policy)`.
    snapshot is the ONLY code that reads the caller's objects: each container is iterated exactly once, each attribute
    is read exactly once, in a fixed order (frame.origin_q, frame.basis, policy.t_v, .theta_f_cos2, .alpha_sin2,
    .back_to_back, .to_record(), then per claim owner/feature_class/positions_q/triangles, then per crossing
    over/under/min_clearance_mm/relation_id).
I2. Every value kept in the snapshot is PLAIN DATA: exact str/int/float/bool/None/bytes/complex, numpy bool/int/float
    scalars, exact tuple/list/dict of plain data (frozen), or an exact np.ndarray of non-object dtype, COPIED (owned) and
    made read-only. Anything else (ndarray subclasses incl. MaskedArray, str/int/list subclasses, arbitrary objects) ->
    `InputNotPlain` (a NativeUnsupported) in EVERY mode, before any engine runs. Records (Claim/Crossing/frame/policy) are
    never kept: their attributes are read and rebuilt, so record subclasses, properties and __eq__ overrides cannot act
    after capture. The policy is kept as its OBSERVABLES (t_v, ratios, back_to_back, record), i.e. exactly what the
    reference reads, so a non-hostile Policy subclass keeps its reference semantics in the default engine.
I3. Engines are fed ONLY from the snapshot: the Python engine (default and shadow) gets `GateInput.reference_args()`
    (fresh containers, thawed lists/dicts, the same read-only arrays); the native engine gets `_marshal_input(GateInput)`.
    Nothing reads caller objects after I1, so for ANY input all engines validate identical values; shadow compares two
    functions of one value.
I4. Native admission is a VALUE rule on the snapshot (no record type checks): leaves must be in the native domain
    (str ids, exact int clearance, native int64 positions, integer triangles, native float64 (3,3) basis, origin ints);
    the policy snapshot must equal (type-strict) the snapshot of the canonical `Policy` built from its own fields (this
    replaces `type(policy) is Policy`: an overridden t_v/to_record shows up as a different captured value).
I5. FFI provenance (R-RUST4b B3): every buffer handed to `_call` must OWN its allocation (`flags.owndata`, exact
    ndarray, dtype/order/contiguity/alignment as before). An owned array's allocation is >= nbytes by numpy
    construction; views (as_strided, frombuffer, slices) are refused, so a header can no longer claim more memory than
    exists. `_in`/`_marshal` produce owned arrays.

What it replaces: the per-class admission checks on records (`type(c) is Claim`, `type(x) is Crossing`,
`type(policy) is Policy`) and the "read twice" structure of `_direct` (marshal from caller objects + reference on caller
objects). Kept: leaf domain checks of the native ABI (they are now evaluated on the same values Python sees).

## Default engine (Python stays default + reference)
`ownership_exact.py`, `validate/policy.py`, compiler/real untouched. Default `variant()` stays None (cache keys
unchanged). For plain inputs the reference on the snapshot equals the reference on the caller's objects (same values,
same types, list stays list); release bytes unchanged (to be checked: fixtures, random scenes, real Bergen/Rotterdam
releases vs ownership.json). Behaviour change ONLY for non-plain inputs: the default engine now raises InputNotPlain where
it used to run the reference on objects it could not pin (documented; direct `ownership_exact.validate` callers are
unaffected).

## Failure cases considered
stateful iterables (read once), getters with side effects on other inputs (values copied at first read), aliasing between
inputs (copies), the reference mutating an input in place (read-only arrays raise instead of silently diverging the
second engine), exceptions in getters (propagate before any engine; no report, no cache entry), generators as claims
(iterated once: fine), huge inputs (one extra copy of positions/triangles: overhead to be measured), thread races on
caller arrays during the copy (out of scope: caller must not mutate concurrently; after the copy nothing is shared).

## Acceptance
- Each R-RUST4b case (stateful crossings, frame getter mutating origin, as_strided undersized buffer) has a test failing on
  HEAD 04dc972 and passing after; plus whole-invariant tests: read-once counting proxy (every attribute exactly once per
  call, every mode), engines byte-equal on adversarial mutating proxies, snapshot arrays read-only/owned.
- Report bytes identical Python vs native on existing vectors (test_rust4 parity suites); default engine bytes ==
  reference bytes on every fixture/random scene and on real releases; test_rust2/3/3b/3c/4 pass with O3E_REQUIRE_NATIVE=1.
- Snapshot overhead measured (default + accel) on Bergen and Rotterdam claims.
