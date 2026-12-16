# R2-1-review · Adversarial review of slices R2-0 + R2-1 (reader core crate) · Claude (Opus, reviewer; implementer was Codex) · 2026-12-15, 9:27 PM EST

**Verdict: ACCEPT-WITH-RESIDUALS.** The code is correct on every path I checked against o3i_read.mjs. I found no
panic, trap or unchecked path that hostile input can reach. Two conditions apply before commit: P2-1 (the corruption
corpus misses some checks, and 5 of my 11 mutants survive) and P2-2 (native/Cargo.lock and THIRD_PARTY_CRATES.md are
stale; this is the coordinator's job).

Scope: the uncommitted work against HEAD 170384b: native/o3e-reader/ (src, tests, bin), native/Cargo.toml (new
member), compiler/instr/js/r2_{digest,kernels,runner}.mjs, compiler/tests/test_reader_core_r2.py,
research/places/r2/R2-1_NOTES.md and handoffs/R2-1-{1,final}.md. I checked them against DESIGN.md sections 2 and 6,
DECISIONS AE, research/places/instr5/FORMAT_V2.md (the brief's compiler/instr/FORMAT_V2.md does not exist) and
compiler/instr/js/o3i_read.mjs. I worked read-only and wrote only this file. The mirror workspace, mutants and target
directories are in the session scratchpad under /tmp/claude-1000. Everything ran under nice 19. Load average was about
1.0, and there was no HOLD.

## 1. Evidence produced by this review (LOCAL-MEASURED)
- `TMPDIR=/tmp nice -n 19 .../python -B -m pytest -p no:cacheprovider -q -rs compiler/tests/test_reader_core_r2.py`
  gave **2 passed in 8.07 s**. Fells build 5b04c17b6c86582b was present, so nothing was skipped.
  `git status --short` was the same before and after the run. The md5 of native/Cargo.lock did not change
  (5fbe6c0a…). The wrapper leaves nothing in the repo.
- Clippy with `-D warnings` passed in a scratch mirror for `--all-targets` (x86_64) and for `--lib --tests` on
  wasm32-unknown-unknown. The crate-wide denies (`indexing_slicing`, `unwrap_used`, `arithmetic_side_effects`) were
  active.
- I counted the corpus myself. The 1,235 synthetic refusals are: 19 single-byte flips, 5 fills, 2 order cases,
  1 swapped-entry case, 1 swapped-body case, 1 digest case, 1 trailing-byte case, 2 index cases, 203 prefixes and
  1,000 seeded truncations. Add 66 real-object refusals (2 per object × 33) for **1,301**. The total is honest.
  But 1,203 of the 1,235 synthetic refusals are unrepaired truncations, and those reach only codes 100 and 104 (see P2-1).
- Mutants I chose, run through the same differential harness (r2_digest.mjs, wasm + native, JS oracle). Each was
  built in a scratch copy. "+site" means the 33 Fells objects were included.

| Mutation (container.rs / digest.rs) | Caught? |
|---|---|
| padding zero-check removed | YES (pos 195, expected 110) |
| gap limit `>= 8` changed to `> 8` | YES, but only by accident (swapped entries give 110 instead of 109) |
| codec/dict bytes not zeroed in the root | YES (pos 70/71) |
| index-root comparison removed | YES (expected 119, got 0) |
| unknown-critical refusal removed | YES |
| raw-length check removed | YES (expected 116, got 0) |
| chunk digest compared on 8 of 16 bytes | **NO** |
| reserved check reduced to entry byte 9 (bytes 10 and 11 unchecked) | **NO** |
| order key (level, x, y, tag) instead of (level, y, x, tag), +site | **NO** |
| x and y compared as unsigned, +site | **NO** |
| minor > 1 refused (breaks forward compatibility), +site | **NO** |
| one failing assertion in tests/core.rs, wasm32 run via r2_runner.mjs | YES (cargo test fails, node exit 1) |

## 2. What holds (checked, not only claimed)
- **Parity with o3i_read.mjs, line by line.** These all match: magic; major 0; flags 0; length; table bound and
  CRC over [0,20) + [24,64) + table; reserved bytes 9–11; flags ≤ 1; 8-byte alignment; gap < 8 and zero; payload
  within the file; strict (level, y, x, tag) order with signed x/y and byte-order tags; unknown critical refused;
  trailing bytes refused; root = sha256 of the table with bytes 6–7 and 20–39 zeroed, compared first with the header
  (112) and then with the index (119); for known chunks only, after the root: CRC, codec/dict 0, raw == stored, and
  sha256[:16]. An empty table gives sha256(""), as in JS. Error precedence differs in one place only: Rust checks
  padding before the payload-end bound. Both still refuse. JS has no codes, so there is nothing to keep equal.
- **Panic and trap surface.** The only `unsafe` is in abi.rs (`deny(unsafe_code)` at the crate root;
  `forbid` in the bin). Every slice is taken with `get` or `split_at_checked`. Offsets go through `usize::try_from`
  (on wasm32 a value over 4 GiB gives 109), and sums through `checked_add`/`checked_mul`. The header is a
  fixed 64 bytes and the table a multiple of 64, so `ShortStream` cannot happen there, which is why only 1xx appear.
  On native, `catch_unwind` maps a panic to 900 (a test covers it). On wasm a panic traps, and the harness would
  fail on any trap. The varint is bounded at 8 bytes and < 2^53, and it is canonical. No `wrapping_*` is used
  anywhere, which complies with AE.
- **Allocation.** The table must fit in the object (≤ 64 MiB) before `try_reserve_exact`. Metadata is ≤ ~1 M entries ×
  ~72 B, about 1.1× the input. That is bounded, not a bomb. `o3e_alloc` refuses 0 and anything over 64 MiB.
  On a failed check the output buffer is left untouched (the harness fills it with 0xaa and verifies).
- **Determinism.** The container has no floats and no HashMap. The CRC table is built at compile time. sha2 may use
  SHA-NI, which gives the same digest. `js_round`, `js_min` and `js_max` are correct for ties, −0 and NaN
  (I checked by reasoning and the tests cover them). `compile_error!` blocks big-endian and x86.

## 3. Findings

**P2-1: The corruption corpus does not test every check it claims to (DESIGN test 6, "every byte class").**
Five mutants survive (section 1). The code is correct, but nothing would catch a regression in these checks.
Fix: add the following to r2_digest.mjs, all JS-oracled:
(a) flip `good[112+15]` (the last digest byte of entry 0), then `repin`; expect 117.
(b) flip `good[74]` and, separately, `good[75]`, then `seal`; expect 107 for each.
(c) give entry 0 y=1, x=0 and entry 1 y=0, x=5, then `repin`; expect 111. Add one accepted pair with x=−1 before
x=1, and one refused pair with x=1 before x=−1.
(d) set `good[10]=2` and, separately, `0xffff`, then `seal`, and expect acceptance (minor is forward-compatible).
(e) set count = n+1 resealed on `large` (the "bound + 1" case of test 6); expect a 1xx.
(f) flip the level byte (72) and one byte of x (76), then `repin`; expect 111 or acceptance, as JS decides.
(g) for each real object, also flip the last known chunk's final payload byte (expect 114). Also apply (a) to its
last entry.
In the notes, report the count of distinct classes next to the 1,301.

**P2-2: The lock and crate inventory are stale (coordinator's job).**
native/Cargo.lock lacks exactly two packages: `[[package]] name = "libm" version = "0.2.16"`
(checksum `b6d2cec3eae94f9f509c767b45932f1ada8350c4bdb85af2fcab4a3c14807981`) and `[[package]] name = "o3e-reader"
version = "0.1.0" dependencies ["libm", "sha2"]`. That is the full offline `cargo` diff in my mirror. Until it is
refreshed, any cargo build in native/ without `--locked` rewrites the tracked lock, and with `--locked` it fails.
native/THIRD_PARTY_CRATES.md needs a row for libm 0.2.16: MIT, a direct dependency of o3e-reader, software math for
fmath.rs. Two existing passages also need updating: sha2 is no longer the "only direct dependency", and the
"Build scripts" paragraph should note that libm has a build.rs. That build.rs reads only `TARGET`/`CARGO_CFG_*`
environment variables and emits cfgs. I found no `Command`/process use (grep, LOCAL-MEASURED). After the refresh,
add `--locked` to the wrapper's cargo calls (P3-6).

**P3-3: Implementer leftovers inside the repo.** native/o3e-reader/target holds 175 MB: the run.* pytest basetemps
and the final/test/verify logs from the implementer's manual runs (handoff R2-1-1 put its "scratch mirror" there).
It is gitignored (`native/**/target/`), but it goes against the "outside the repo" rule. Coordinator:
`rm -rf native/o3e-reader/target`.
compiler/real/regions/fellspoint_place3_ground13r.json is untracked and has nothing to do with this slice. Keep it
out of the R2-1 commit.

**P3-4: libm's default `arch` feature is on.** On x86_64 and aarch64, sqrt and fma come from hardware. Wasm is not
affected, because `unstable-intrinsics` is off. The results are identical, since these are correctly rounded
operations. Still, DESIGN 2.7 item 3 says "software … never platform intrinsics". Fix: either use
`libm = { version = "=0.2.16", default-features = false }` and confirm that the smoke digest 270c6f2f… does not
change, or amend 2.7.

**P3-5: Harness exports sit in the shipping ABI v1.** `o3e_smoke` (2 M samples) and `o3e_container_check` (the
68-byte fingerprint) are not in DESIGN 2.4's v1 list. Fix: either put them behind a cargo feature `harness`, or list
them in 2.4. Decide the v1 surface before R2-3 adds the tile functions, then bump `abi` or declare v1 provisional
until then. Also, "abi mismatch refused" is shown only by a harness-local `bind()` tautology. Re-verify it against
the real core_glue.mjs in R2-3.

**P3-6: Wrapper robustness.** The skip condition covers only a missing cargo. A missing node or a missing wasm32
target makes the test error instead of skip. Add `shutil.which("node")` to the skipif, plus a check for the
installed target. The mirror copies the stale lock, and cargo updates it silently. Use `--locked` once P2-2 is done.
DESIGN section 5 says `-j2`; the wrapper uses `-j1`, which is fine.

**P3-7: DESIGN.md corrections shown by this slice.**
(a) 2.4: `o3e_tile_decode(…, root: *const [u8; 16], …)` should be `[u8; 32]`. **The design correction is valid.**
index.json `obj.root` has 64 hex characters (checked: 0_-1_-1 → 5883d0e6…16f3), and o3i_read.mjs compares the
full hex. 16 bytes is the width of each chunk's raw digest, not of the object identity.
(b) 2.7 item 6: smoke digest 31402a9a97a99c17 cannot be reproduced, because its scratch source is gone. Replace it
with 270c6f2fde0f6a5399e3240030cd7135f041946a45582d17106850f92dd52b46 and point to `fmath::smoke`. The notes do not
overclaim this.
(c) 2.3: "`#![forbid(unsafe_code)]` everywhere except abi.rs" cannot be built as written, because a crate-level
forbid cannot be relaxed for one module. Write instead: `deny` at the crate root, `allow` only on `abi`, `forbid` in
the bins.
(d) 2.4: record the 12-byte ErrorRec layout (code u16, tag[4], 0 u16, offset u32, LE). Also record that last_error
reports the last *failed* call and is not cleared when a call succeeds.

**P3-8: Unknown ancillary bodies are not authenticated** (this matches JS; DEDUCED). A damaged `IDS ` body passes,
because only its table entry is inside the root. That is acceptable while nothing reads IDS. Before community
editing or stable IDs consume IDS, it must join the known set, so that its CRC and digest are checked. Record this
as an invariant in the R2 or community-editing design.

## 4. Before commit
Coordinator: complete P2-2 and P3-3, and keep the unrelated regions JSON out of the commit. Implementer: complete
P2-1 (test-only, about 30 lines in r2_digest.mjs; no change to the validator is expected). P3-4 to P3-8 can land with
R2-2, or as DESIGN edits whenever convenient.
