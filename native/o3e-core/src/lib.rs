//! o3e-core: minimal native foundation for the open3dearth compiler (RUST-1; docs/NATIVE_STRATEGY.md).
//!
//! The Python modules in compiler/ are the REFERENCE implementations. Every function here is a batch kernel over
//! typed slices, proven equal to its reference by tools/native/diff_*.py (byte-for-byte, incl. accept/reject).
//! * coords      - int64 ECEF quantization (q = 2^-17 m), local frame transforms, frame matrix (bit-exact)
//!                 + geodetic frame tooling (libm; documented tolerance only)
//! * canon       - canonical JSON encoding, sha256 digests, array_digest (byte-exact)
//! * identity    - authority syntax, fid format, ledger genesis head and hash chain (byte-exact)
//! * predicates  - exact 512-bit integer predicates of the ownership gate: READ-ONLY cross-check, not a gate
//! * gate        - RUST-2: float-filter + exact-fallback pair classification kernels (opt-in cross-check)
//! * sweep       - RUST-3: grid candidate generation equal to the gate's `_box_pairs` (set and order)
//! * validate    - RUST-4: the WHOLE ownership gate (direct entry point; report bytes equal to the Python reference)
//! * ffi         - coarse C ABI (cdylib) used through ctypes by tools/native/o3e_native.py

pub mod canon;
pub mod coords;
pub mod ffi;
pub mod gate;
pub mod identity;
pub mod predicates;
pub mod sweep;
pub mod validate;

/// Status codes shared by the Rust API and the C ABI (0 = OK). Stable: append only.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[repr(i32)]
pub enum Status {
    Ok = 0,
    NonFinite = 1,
    NotRepresentable = 2,
    OutOfDomain = 3,
    OutOfExtent = 4,
    BadShape = 5,
    BadArgument = 6,
    Overflow = 7,
    Parse = 8,
    NonCanonical = 9,
    ChainBroken = 10,
    BufferTooSmall = 11,
    Panic = 12,
}
