# RUST-1 checkpoint 1 (2026-12-04)

Done
- docs/NATIVE_STRATEGY.md (strategy, contracts, FFI comparison -> C ABI + ctypes, determinism contract, crate policy, gate).
- native/ workspace: o3e-core crate (coords, canon, identity, predicates, ffi). Only dependency sha2 =0.10.9 (offline
  from local cargo cache; Cargo.lock generated). Target dir /home/tecnagamer/open3dearth-data/build/rust-target.
- `cargo test --release --offline -j2`: 11 unit tests pass (LOCAL-MEASURED).

Assumptions
- Frame orientation/orthonormality validation stays in Python; Rust Frame checks domain/finiteness/extent only.
- Canonical ints kept as decimal strings (CPython 4300-digit limit mirrored).

Open questions / findings so far (to verify in harness)
- identity.AUTHORITY_RE uses re.match with `$`: Python accepts a trailing "\n" in authority (Rust strict).
- json.loads(bytes) accepts UTF-8 BOM / UTF-16/32 (ledger from_bytes); Rust ingress is UTF-8 only.
- Lone surrogates: Python raises UnicodeEncodeError (not CanonicalError) from canonical_bytes.

Failed attempts
- Write tool decoded `\uXXXX` escapes inside Rust raw byte strings; tests now spell backslash as \x5c.

Remaining
1. tools/native/o3e_native.py (ctypes wrapper), diff_coords.py, diff_canon.py, diff_identity.py, diff_predicates.py,
   bench.py; mutation fixtures; run twice; 1e6-point throughput/RSS.
2. native/THIRD_PARTY_CRATES.md, handoffs/RUST-1-final.md.

Continuation: build cdylib (`cargo build --release --offline -j2`), lib at
/home/tecnagamer/open3dearth-data/build/rust-target/release/libo3e_core.so; write the Python harness.
