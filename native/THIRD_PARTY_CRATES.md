# Third-party crates (native/)

All versions are pinned by `native/Cargo.lock` (checksums from crates.io). Resolved OFFLINE from the local cargo
cache (`cargo generate-lockfile --offline`, RUST-1, 2026-12-04); nothing was downloaded for this task. Licences read
from each crate's own Cargo.toml in the local registry source (LOCAL-MEASURED); all are permissive and compatible with
the project's MIT licence.

| Crate | Version | Licence | Why |
|---|---|---|---|
| sha2 | 0.10.9 | MIT OR Apache-2.0 | SHA-256 for canonical digests (RustCrypto; not reimplemented). Direct dependency of the core and reader. |
| digest | 0.10.7 | MIT OR Apache-2.0 | transitive (sha2) |
| block-buffer | 0.10.4 | MIT OR Apache-2.0 | transitive (sha2) |
| crypto-common | 0.1.7 | MIT OR Apache-2.0 | transitive (sha2) |
| generic-array | 0.14.7 | MIT | transitive (sha2) |
| typenum | 1.20.1 | MIT OR Apache-2.0 | transitive (generic-array) |
| version_check | 0.9.5 | MIT/Apache-2.0 | build-time, transitive (generic-array) |
| cpufeatures | 0.2.17 | MIT OR Apache-2.0 | transitive (sha2): runtime SHA-NI detection (same digest either way) |
| cfg-if | 1.0.5 | MIT OR Apache-2.0 | transitive (sha2) |
| libc | 0.2.191 | MIT OR Apache-2.0 | listed in the lockfile for non-x86 targets of cpufeatures; not compiled on x86_64 Linux |
| libm | 0.2.16 | MIT | deterministic sin/cos/hypot etc. identical on native and wasm32 (o3e-reader fmath.rs; default `arch` feature off); build.rs only reads env vars. Direct dependency of o3e-reader. |

LOCAL-MEASURED — R2-8 host-only registry additions. Versions, declared
licences and crate archive hashes checked locally against the offline lock.
The reader library and wasm dependency graph do not depend on Brotli.

| Crate | Version | Licence as declared | Why |
|---|---|---|---|
| brotli-decompressor | 4.0.3 | BSD-3-Clause/MIT | Direct, strict single-stream instruction decode |
| alloc-no-stdlib | 2.0.4 | BSD-3-Clause | Transitive allocator interface |
| alloc-stdlib | 0.2.4 | BSD-3-Clause | Transitive standard allocator |

Not used, by decision: serde/serde_json (a strict canonical parser is in-crate, ~250 lines, differential-tested),
num-bigint (fixed 512-bit overflow-checked integer in-crate), rayon, pyo3/maturin (C ABI + ctypes chosen).
Build scripts (LOCAL-MEASURED by grep): only generic-array has a build.rs; it calls version_check, which runs
`rustc --verbose --version`. No network or other process use was found in either.
