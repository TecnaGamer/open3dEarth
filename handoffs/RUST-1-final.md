# RUST-1 final hand-off (2026-12-04), implementer Opus 5.5

Not committed. Reference Python files untouched (compiler/ownership_exact.py mtime 2026-12-03). Nothing downloaded:
the one direct crate (sha2 0.10.9) and its 8 transitive crates came from the local cargo cache (`--offline`).

## Deliverables
- docs/NATIVE_STRATEGY.md: strategy, contracts, FFI comparison, determinism contract, crate policy, adoption gate.
- native/ (workspace) + native/o3e-core (lib + cdylib), native/Cargo.lock, native/THIRD_PARTY_CRATES.md.
  Modules: coords (quantize/dequantize, local<->ECEF, frame_matrix, mm_to_v, geodetic tooling), canon (canonical JSON
  encoder + strict parser, digest_bytes, digest_obj, array_digest), identity (authority syntax, fid, genesis head,
  ledger hash chain), predicates (512-bit exact integer predicates + F x F classify; READ-ONLY cross-check), ffi (C ABI).
  Release profile: overflow-checks on, codegen-units 1, no target-cpu flags.
- tools/native/o3e_native.py (ctypes wrapper), _common.py, diff_coords.py, diff_canon.py, diff_predicates.py,
  bench_native.py.

## How to run
```
export CARGO_TARGET_DIR=/home/tecnagamer/open3dearth-data/build/rust-target
cd native && nice -n 19 cargo test -j2 --release --offline && nice -n 19 cargo build -j2 --release --offline && cd ..
PY=/home/tecnagamer/open3dearth-data/envs/py/bin/python
PYTHONPATH=. nice -n 19 $PY -B tools/native/diff_coords.py      # also diff_canon.py, diff_predicates.py --n=40000
PYTHONPATH=. nice -n 19 $PY -B tools/native/diff_coords.py --mutate   # self-test: mutants must be detected
PYTHONPATH=. nice -n 19 $PY -B tools/native/bench_native.py
```

## What matches exactly (LOCAL-MEASURED, x86_64 Linux, Python 3.14.10, numpy 2.5.5)
0 mismatches in every suite, seeds 20261204 (default), 7, 11, 13; outputs and accept/reject decisions compared byte
for byte (accept/reject categories: NON_FINITE, NOT_REPRESENTABLE, OUT_OF_DOMAIN, OUT_OF_EXTENT).
- coords (2,930,563 comparisons/run): quantize_ecef incl. 1.5e5 exact ties and their nextafter neighbours,
  +-0, subnormals, +-2^23 m domain edges (tie at 2^23 - q/2 rejected in both), inf/nan, poisoned batches,
  int64 ingress (+-2^53 representability), planetary fixtures (extremes.json: poles, antimeridian, LEO; 10,000 km
  altitude rejected by both); dequantize; local_to_ecef_q / ecef_q_to_local on 33 frames (Bergen, antimeridian
  +-180, antipode, +-89 deg, Everest, Challenger Deep, 1 mm extent, 20 random, axis-aligned frame with 3
  origin-parity variants giving exact ties on the absolute grid) incl. extent edges; frame_matrix; mm_to_v (40,006).
- canon+identity (38,707/run): 10,000 random records x 3 non-canonical spellings (key shuffles, ASCII escaping,
  indentation) incl. controls, U+2028, U+FEFF, astral chars, U+FFFF vs U+10000 key order, ints up to 4300 digits;
  54 adversarial texts (floats, NaN/Infinity, -0, lone/paired surrogates, CESU bytes, invalid UTF-8, 4300/4301
  digits, duplicate keys, syntax errors); frame record digests; digest_bytes at every SHA-256 padding boundary;
  array_digest for 11 dtypes incl. big-endian, 1-byte ('|i1'), 0-d, empty, Fortran and strided arrays;
  authority_valid (5,015), format_fid (3,000), genesis_head (300), 40 random ledgers (0-120 ops) as canonical and
  re-spelled bytes: every chain head equal; tampered ledgers rejected by both.
- predicates (1,301,054 at --n=40000): nonzero, orient, 18 orients, flat and pair_steep at 5 ratios each, 15
  heights at 5 c values, tilt exclusion. Rust exact signs == the gate's filtered path (`_filtered`) AND its pure
  Python-int path, on random, small-far-offset, near-degenerate and adversarial sets (coincident, rotated,
  reflected, exactly +-T apart, shared edge/vertex, degenerate, +-(2^45-1) extremes). The Python filter needed
  exact fallback on up to 4,402 rows per case, so its fallback path was exercised. Decision level: CCW mask and
  _classify class equal for T in {0, 1, 50 mm, 1 km}.
- Determinism: two runs per suite gave identical native output digests (coords 963963d9..., canon 6c8091a6...,
  predicates d9274163...); predicate kernels also called twice in-process (identical).
- Mutation self-tests (`--mutate`) all PASS: wrong round-half-away quantizer (9,932 rows caught), ASCII-escaping
  canonical encoder (16,680 caught), gate with its exact fallback disabled via the in-memory test hook
  `_EXACT_FALLBACK=False` (wrong signs caught in 14 predicate/set combinations), corrupted fixtures caught.
- Geodetic tooling (libm): bit-identical on this machine (20,006 rows each way). The contract stays a TOLERANCE
  (1e-6 m), because libm/numpy SIMD paths differ between platforms.

## Discrepancies / findings (none hidden)
1. FINDING (Python reference): identity.AUTHORITY_RE is applied with `re.match(...$)`, and `$` also matches before
   ONE trailing newline. `IdentityLedger("o3e\n")` is accepted and produces fid "f-o3e\n-0000000001". Rust rejects it.
   Suggested fix (not applied, outside scope): use `re.fullmatch` or `\Z`.
2. Documented divergence (Rust stricter on ingress): json.loads(bytes) in `IdentityLedger.from_bytes` accepts
   UTF-8 BOM, UTF-16 and UTF-32 input; Rust accepts UTF-8 only. Nesting depth > 256 is rejected by Rust, while
   Python accepts it (up to its recursion limit). The tests check these and report both behaviours.
3. Python raises UnicodeEncodeError, not CanonicalError, for strings with lone surrogates. Both reject; the error
   class differs.
4. Contract note: canonical integers are unbounded in Python (CPython's 4300-digit str limit). Rust matches this
   with decimal-string ints. Recommend pinning canonical ints to int64 (NATIVE_STRATEGY section 2).
5. Not ported, by design: LocalFrame orientation and orthonormality validation (frame tooling, uses libm), ledger
   semantic validation (CREATE/SPLIT/...), the ownership gate itself (the Rust predicates are a cross-check only).

## Measured speed and RSS (LOCAL-MEASURED; shared machine, load avg ~5 on 16 cores; nice 19; single thread; best of 3)
| op (1e6 points / 1e6 triangles unless noted) | Python s | Rust s | speedup | extra peak RSS MiB Py / Rust |
|---|---|---|---|---|
| quantize_ecef | 0.063-0.078 | 0.021 | 3.0-3.7x | 46 / 23 |
| dequantize_ecef | 0.025 | 0.003-0.004 | 6-8x | 46 / 23 |
| local_to_ecef_q | 0.12-0.17 | 0.037 | 3.2-4.7x | 92 / 23 |
| ecef_q_to_local | 0.14-0.17 | 0.0065 | 20-26x | ~0 / 0 (setup peak dominates) |
| array_digest (1e6x3 int64) | 0.034 | 0.012 | 2.9x | 46 / 0.2 |
| digest_obj, 100k ledger-like dicts | 0.80 | 0.71 | 1.1x | 12 / 172 |
| orient signs (gate filter vs Rust exact) | 0.21-0.40 | 0.065 | 3-6x | 77 / 1 |
| classify 100k pairs (gate filter vs Rust exact-only) | 0.25-0.32 | 0.35-0.37 | 0.7-0.9x | 83 / 0 |
Rust RSS is the output array only. digest_obj gains nothing while records are Python dicts: json.dumps at the
boundary dominates and the text copies cost RSS, so port it only together with the stage that produces the records.
The exact-only Rust classify is slower than Python's filter: a Rust gate would need the same filter plus exact
fallback design. RSS method: growth of ru_maxrss during the op, so it is a lower bound.

## FFI recommendation
Use a C ABI cdylib with ctypes now: no Python dependencies, zero-copy numpy pointers, one call per batch, integer
status codes, and panics caught at the boundary. Use standalone executables for whole stages that exchange files.
Revisit PyO3 only if the binding surface grows past ~10 production functions. Today 19 symbols are exported,
most of them test-only.

## Proposed next 2 components (final ranking belongs to PERF-1)
1. The frame-transform and quantization path in observation ingest/product writing (`local_to_ecef_q`,
   `ecef_q_to_local`, `quantize_ecef`, array_digest). Already bit-exact, 3-26x faster here. The adoption gate
   still needs a cross-platform run and PERF-1 evidence that these are hot.
2. Ownership-gate candidate and predicate kernels: a Rust port of the float filter with exact 512-bit fallback,
   used as the gate's backend only after the gate (sect. 7) passes, including identical full `validate` reports
   on all compiler/tests fixtures. Keep the Python gate authoritative until then.
Not recommended yet: canonical/identity (no gain while records are Python objects).

## Caveats / open
- One platform only (x86_64 Linux, glibc). Cross-platform determinism is untested; it is a gate requirement.
- The strict JSON parser and the 512-bit integer are written in-crate. Differential tests and unit tests cover
  them. They have not been fuzzed with a coverage-guided fuzzer.
- No `cargo test` runs the Python harness; CI wiring is left to the coordinator.
- Checkpoint 1: handoffs/RUST-1-1.md.
