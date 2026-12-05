# RUST-X final (2026-12-04): cross-platform determinism of o3e-core. Engineer Sonnet 5.5. Not committed.

## Result: IDENTICAL on all three platforms (LOCAL-MEASURED). 27,876 vectors, 0 mismatches everywhere.
Output digest of all Rust results (sha256 of the concatenated result lines) is
`sha256:fe0faa45de24eb8fe2bacefa2d926950a5cfa61af1a0f1c64074de14b9f110a6` in all 9 + 3 runs below.

| host | triple | rustc / cargo | runs (all PASS, same digest) | runtime |
|---|---|---|---|---|
| this machine (AMD Ryzen 7 5800XT, FMA/AVX2) | x86_64-unknown-linux-gnu | 1.98.0 | release, debug (overflow checks), release + target-cpu=native | 2-3 s each incl. build |
| mac-arm64 (Apple M1 Pro, macOS 27.3) | aarch64-apple-darwin | 1.100.0 (pre-installed) AND 1.98.0 (pre-installed toolchain) | release, debug, target-cpu=native, for both versions | 2-5 s each incl. build |
| win-x86_64 (Windows 11 Home) | x86_64-pc-windows-gnu | 1.100.1 | release, debug, target-cpu=native | 6-8 s each incl. build |
`cargo test` (11 unit tests) passed in every run. target-cpu=native (FMA on x86; aarch64 already fuses only if asked) changed no byte.

## Method
- tools/native/make_xvec.py (Python reference = authoritative; expected column from compiler/*) writes xvec.tsv (4.7 MB,
  27,876 cases, seed 20261204, sha256 1fa5ae1a...f9d... see file; kept in out/rustx/, not in git). Ops: Q 9074 (ties, nextafter
  neighbours, +-0, subnormals, +-2^23 m domain edges, NaN/inf, planetary extremes), QI 512, DQ 3008, L2E 2585 / E2L 1625 / FM 25
  (25 frames: poles 89, antimeridian +-180, antipode, Everest, Challenger, 1 mm extent, random, absolute-grid tie frames),
  MM 6005, CANON 1660 (random records x3 spellings, adversarial JSON, rejects), ARR 80 (8 int dtypes x 10 shapes), AUTH 104,
  LEDGER 72 (valid in 2 spellings + tampered rejects), PRED 3126 (orient/nonzero/18 orients/15 heights/classify, T in {policy,0,1};
  near-degenerate, far-offset, coincident, +-T, extreme 2^45-1). Accept/reject category must match too.
- native/o3e-core/examples/xvec.rs (the only native/ addition) recomputes and compares; prints per-op mismatches, first mismatch,
  outputs_digest. Fail-first check: corrupting one expected value gave FAIL with the exact line reported.
- Runners: tools/native/rustx_run.sh (POSIX), rustx_run.cmd (Windows). Crates: `cargo vendor --offline` from the local cache
  (sha2 0.10.9 + 8 transitive, per native/Cargo.lock), shipped in rustx_pkg.tgz (sha256 42c99ebd...85) together with native/ and
  xvec.tsv; remotes needed no crates.io access.
- Package: /home/tecnagamer/open3dearth-data/out/rustx/{xvec.tsv,rustx_pkg.tgz,*.log}.

## What was installed on remotes
- mac-arm64: NOTHING installed. rustup/stable 1.100.0 and 1.98.0 already existed (~/.cargo, ~/.rustup, dated Nov 2026).
  Created only ~/o3e-rustx (105 MB). Cleanup: `rm -rf ~/o3e-rustx`. Do not remove ~/.cargo/~/.rustup (pre-existing).
- win-x86_64: rustup-init.exe (x86_64-pc-windows-gnu, sha256 f6289656ce42e1099f3cbc6f10ef6321dfde54773faf599dd36fd3b1f07d9103,
  matched static.rust-lang.org .sha256 file) run with `-y --no-modify-path --profile minimal --default-toolchain stable`
  (rustc 1.100.1, gnu host). Installed in %USERPROFILE%\.cargo and %USERPROFILE%\.rustup; PATH/profile untouched; work in
  %USERPROFILE%\o3e-rustx (~160 MB). No MSVC/Visual Studio exists on that PC; the gnu toolchain linked using Rust's bundled
  self-contained mingw pieces without installing anything system-wide (so no need to try gnullvm). Uninstall (cmd):
  `%USERPROFILE%\.cargo\bin\rustup self uninstall -y & rmdir /s /q %USERPROFILE%\o3e-rustx`
  (if rustup self uninstall is unavailable: `rmdir /s /q %USERPROFILE%\.cargo %USERPROFILE%\.rustup`).
- No background processes left on either host (checked). No SSH material read or modified. Megatron and Steam Deck untouched.
- Note: the mac pre-existing install means mac used a different rustc (1.100) than Linux (1.98) and still matched; 1.98.0 also run.

## Caveats / findings
1. Windows result is for the GNU ABI target (x86_64-pc-windows-gnu), not -msvc (no MSVC linker present; not installed per rules).
   Arithmetic kernels are target-independent LLVM IR so msvc is expected identical (HYPOTHESIS, untested).
2. Python array_digest of a 0-d array uses np.ascontiguousarray, which promotes to shape (1,), so the reference digests 0-d as
   shape [1]; the Rust array_digest takes the shape verbatim (a 0-d caller must pass [1]). Vectors use the reference shape.
   Worth a line in NATIVE_STRATEGY (the RUST-1 harness had matched it; this is not a platform issue).
3. Excluded from vectors by design (documented RUST-1 divergences): UTF-16/BOM JSON, nesting > 256, authority with trailing newline.
4. Geodetic (libm) tooling is NOT covered: it stays tolerance-only by contract.
5. Coverage is x86_64 (Zen 3), aarch64 (M1), x86_64 Windows; all little-endian 64-bit. Big-endian/32-bit not tested.
6. Local CPU: only ~10 s total of niced -j2 builds (coordinator asked to keep local load light mid-run; all else remote).
