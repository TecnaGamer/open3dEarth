# RUST-4 design note: direct native gate entry point (written BEFORE implementation)

Context: docs/NATIVE_SWITCHOVER.md section 4 "Before S3: a DIRECT native entry point"; reviews/R-RUST3{,b,c}.md (three rounds of
findings on the hook design: shared/module state, cache identity, per-hook stats comparisons, closure introspection);
BACKLOG "RUST native gate PARKED ... do not patch the hook design further".

## Root invariant
R1. ONE native mechanism computes the whole gate report (`validate.rs::validate`, C ABI `o3e_gate_validate`): claims ->
    domain checks -> V transform -> degenerate/flat classes -> candidate sweeps -> F x F classification + aggregation ->
    mixed phase -> verdicts -> crossings/clearance -> report bytes (JSON in the key order and formatting of
    `json.dumps(report, ensure_ascii=False, separators=(",", ":"))`). No Python gate code runs in the native engine.
R2. Python `ownership_exact.validate` stays the reference and the default (mode off). Shadow = native report bytes compared
    BYTE FOR BYTE with the reference report serialised the same way, plus canonical bytes; any difference -> NativeDisagreement.
    There is no per-stage hook comparison any more: the complete report (incl. every stats counter and key presence)
    is the comparison unit, so a stage that drifts cannot hide (fixes R-RUST3c "height counter skipped with no overlaps").
R3. No hook path: `_bound_validate`, `_Accel`, `_Observer` (RUST-2 observation, O3E_NATIVE_GATE_CHECK) are deleted. Setting
    O3E_NATIVE_GATE_CHECK to anything but off is an error that points to shadow (never silently ignored).
R4. Native drift guard: the library pins the reference it implements (VALIDATOR_VERSION + sha256 of ownership_exact.py);
    accel/shadow refuse (NativeUnavailable) when the imported reference differs. Changing the reference therefore forces a
    native review/rebuild instead of a silent mismatch in production.
R5. Domain: the native engine accepts exactly the inputs the production call-site produces (str owner/class/relation ids,
    int64 (n,3) positions, integer (m,3) triangles, int clearances, |M| <= 2^12). Anything else -> NativeUnsupported raised
    BEFORE native execution (fail closed, never a different report). Inputs inside the domain that make the reference
    RAISE (frame origin out of range -> ValueError, duplicate-owner KeyError, non-finite v_to_mm) raise in native too.
R6. Engine snapshot (RUST-3c I1) kept; residuals fixed: variant() returns a deep copy (caller mutation cannot change a later
    key); the library is loaded from a private content-addressed copy (sha256 of the bytes copied = the bytes dlopen'd),
    so rebinding the configured path can never key one digest while executing another file.

## Owners / readers / writers
pipeline_real.run_ownership (reader: Engine.validate; unchanged call), build.Builder.run (cache variant key), native_bridge
(only marshaller), validate.rs (only native implementation), ownership_exact.py (frozen reference), tools/native/rust3_gate.py
(measurement), compiler/tests/test_rust*.py (native suites), .github/workflows/tests.yml job native.

## Parity details that decide report bytes (each must be reproduced exactly)
stable sort by owner (UTF-8 byte order == code point order); stats KEY PRESENCE (a counter exists iff the reference called
`_filtered`/`_piece_signs` for it: class/degenerate/tilt/steep/orient/height); FE filter in numpy operation order;
undecided-row counting per batch row; height counter counts both c = +-T (no early out); `_approx_heights` exact path =
correctly rounded big-rational -> f64 (Python int true division semantics) for rows whose FE bound > 2^14; Python `min()`
semantics with NaN (keep current unless new < current); v_to_mm = round-half-even; idx_of = last index of a name; error
ordering; json string escaping of ensure_ascii=False.

## Failure cases
partial write (output handle freed in finally; Python never sees partial bytes: status != OK -> exception), panic (caught at
FFI edge -> PANIC), overflow (checked arithmetic -> panic -> status), non-UTF-8 strings (BAD_ARGUMENT), stale library
(content-addressed load + reference pin), wrong reference version (pin), threads 1|2 only, concurrent calls (no shared state:
pure function of inputs), empty inputs (no claims, no flat, no steep), duplicate owners.

## Acceptance
A. Fixtures + random scenes (>= 20 seeds) + adversarial scenes: native bytes == reference bytes (shadow), 0 mismatches.
B. Mutation tests through the public engine: a native library mutated per stage (via a test-only env knob compiled in
   `#[cfg(feature)]`? NO: mutations are applied to the native OUTPUT bytes / record by a test double, plus real
   native-side mutation switches would add production code) -> shadow raises, no cache write. Fail-first: new tests
   run against the RUST-3c tree fail.
C. Real releases Bergen ber_int, Rotterdam rot_int/rot_kerbs: native report == release ownership.json byte for byte;
   CPU / wall / RSS measured separately, python vs native, one measurement per process.
D. No release-byte change: default mode untouched; pipeline call unchanged.
