# R2-0 and R2-1 invariant note

LOCAL-MEASURED before implementation — AE already adopts §2.9. R0 browser evidence is in
research/places/r0/wasm_browser/NOTES.txt. The actual spec is research/places/instr5/FORMAT_V2.md.
Node Brotli + readO3I accepted 33 indexed objects under instr5/site/tiles/fellspoint/5b04c17b6c86582b.
Only 24 contain FACD. container.py and JS use 32 bytes for the root and 16 for each raw digest.
§2.4's root pointer width would lose half the identity. The scratch smoke source/sequence is absent.

DEDUCED design — Keep the generator's o3e-core separate. The generator owns bytes and index.
The host owns transport and brotli. One pure Rust validator replaces readO3I for future core consumers,
leaving the shipping worker unchanged and JS as oracle. Require the full index digest. Stream normalized
entries into SHA instead of copying the table. Bound the table before reserving metadata, borrow payloads
only through a completed result, skip unknown ancillary bodies exactly like JS (including IDS), reject
unknown critical. Defer chunk-set and semantic checks to tile.rs. Keep every arithmetic check, no kernels.
Use cached sha2 and libm (=0.2.16, MIT, build.rs per local manifest). No new host dependency.
Use a scratch workspace mirror because the tracked native/Cargo.lock and crate inventory are outside scope.

DEDUCED failure model — Partial writes, bad padding, stale or reused IDs, major versions, malicious counts,
u64 offsets and truncations must fail before publication. Higher minor versions remain compatible.
C callers own valid pointer extents and exclusive calls, free once with original length, and refresh views
after growth. One worker per instance, thread-local diagnostics, no retained input or result on failure.
Restart loses all state. Native panic maps to 900, wasm traps fail tests. Expose version, allocation, error,
math and container check now. Tables and tile handles await their owners. Refuse ABI mismatch in glue.
Use little endian and software math for target parity.

DEDUCED gates — Compare both targets with JS on all 33 roots, header and known payload CRC/SHA,
require only 1xx for container faults including repaired checksums, boundary and 1,000 seeded truncations,
no traps or partial output, reuse after failure. Check malformed varints, rounding and signed zeros.
Compare checked o3e-bench K1–3 on original fixtures and a reproducible replacement smoke hashing
2,000,000 sets of five f64 results across native and wasm. No claim to reproduce the undocumented seed.

## Verification and adversarial review

LOCAL-MEASURED — Offline release builds and Cargo tests, Linux x86_64 (5 tests) and wasm32-unknown-unknown
(4 shared tests via r2_runner.mjs). Clippy --all-targets -D warnings passed for both. Pytest 2 passed in 7.95 s.
Reproduce from the repository root with
`nice -n 19 ~/open3dearth-data/envs/py/bin/python -B -m pytest -p no:cacheprovider -qs compiler/tests/test_reader_core_r2.py`.
The wrapper uses one Cargo job, mirrors manifests and sources under pytest scratch, runs Node, and uses
the Linux .so for the existing bounded benchmark fixtures. A missing corpus is reported as a skip.

LOCAL-MEASURED — The initial truncating js_round failed at 1.5. A deliberately false assertion in a disposable
WASM test copy also made Cargo fail. The first stored-length mutation exposed different error precedence.
The final validator completes structural checks and both root comparisons before known payload checks.
The async Node harness drains stdout while writing stdin (the initial synchronous batch stalled).
All 33 objects and 3 synthetic positives passed. JS agreed with both targets on 1,301 rejections
(1,235 synthetic and 66 real-object mutations), 100% 1xx, zero traps, untouched WASM output.
Checks include every prefix of the small fixture, 1,000 seeded truncations, repaired checksums,
swapped entries and bodies, and a final-byte index mismatch per real tile. CRC and SHA checked
both through container verification and whole-file fingerprints. 10,000 WASM allocation/check/free cycles
showed stable linear-memory size after warm-up. This does not independently measure live heap bytes.
All three K outputs matched JS and the R0 SHA pins. Five-value smoke digest
270c6f2fde0f6a5399e3240030cd7135f041946a45582d17106850f92dd52b46 matched on both targets.

DEDUCED — The C pointer contract requires a cooperating host. An unknown ancillary body can change without
invalidating the JS root, which authenticates its table digest only. No code should consume that body.
The host needs a separate chunk-set check before rendering. The 68-byte harness output is full root,
whole-file CRC32 LE and whole-file SHA-256. ABI v1 here is a skeleton, with no table or tile functions yet.
Before a locked workspace build the coordinator needs to refresh native/Cargo.lock offline
(adds libm and o3e-reader) and record libm in native/THIRD_PARTY_CRATES.md. Both files were outside scope.

## R2-1b repair design (before edits)

DEDUCED — A rejection count alone cannot show which check ran. Keep the Rust reader as the sole
validator and the JS reader as oracle. Test the actual numeric code and successful controls for
each key boundary. Reseal lengths and CRCs, and recompute the full identity for isolated raw digest
and order checks. Require all 20 codes in synthetic data alone, then compare the two Rust targets
with JS on every real object. Mutate the physical last entry even when ancillary, and independently
mutate the last known entry. Unauthenticated IDS must stay skipped until its consumer exists.
Rebuild the eleven single-fault variants in disposable mirrors. A build error, timeout or missing
tool is never a kill. Keep serial offline builds and the coordinator-owned lock untouched.
Document the provisional ABI so existing harnesses keep working. Disable libm defaults and retain
the existing smoke pin. Missing target libraries or Node must cause a visible skip.

### Corpus and interpretation

LOCAL-MEASURED — The previous 1,301 refusals covered 20 distinct numeric classes (100–119)
but left five reviewer mutants alive in a fresh baseline run. The revised corpus asserts the
same 20 classes before loading Fells. It requires 1,548 refusals per target in the measured
run, comprising 1,416 synthetic (1,203 unchanged prefix/seeded cuts and 213 other cases)
and 132 Fells (four per object). It also checked 69 successful records per target,
including 33 original objects, 12 synthetic positives and 24 repinned ancillary entries.
The 10,000 repeated WASM reuse checks are separate. There were zero traps or 9xx results.
The earlier corpus had only 32 synthetic refusals beyond truncation.

LOCAL-MEASURED — The last physical entry on 24 of 33 objects is `IDS `. Flipping its final
digest byte and recomputing the root and header CRC still passes JS and Rust. On every object
the last **known** entry was tested separately, with final payload byte flipped (114)
and final digest byte flipped with repaired pin (117). The synthetic cases include all raw
digest positions, all three reserved bytes per entry, both coordinate signs, key precedence,
higher minor versions, zero padding of length eight, an extra table entry overlapping a
payload, and one entry beyond the maximum that fits in the file.

DEDUCED — Preserve the diagnostic exports as documented provisional v1 calls. R2-3 must
exercise version refusal at the real glue boundary. P2-2 is still coordinator-owned.
The wrapper intentionally omits `--locked` while the checked-in lock is stale. Add it to
the reader workspace calls after refresh. The standalone o3e-bench mirror has its own
workspace and needs a disposable lock before a locked build.

### Mutation rerun

LOCAL-MEASURED — Each row was a single source substitution in an offline scratch mirror
of container.rs (digest.rs for normalization). Restored the file between builds. First ran
the original differential harness with both variants and Fells. For the revised harness,
ran each WASM mutant with a clean native binary and each native mutant with clean WASM,
always including the Fells site argument. All variants compiled. Every revised run failed
on an assertion. The first observed mismatch was identical across targets (22/22 kills).
“Accept” denotes successful fingerprint output. The reserved-byte case reaches the root
in the mutant because the test reseals the CRC. Additional cases also repair the root.

| Single change | Original | Revised expected | Mutant result on both |
|---|---|---|---|
| Skip padding zero check | killed | 110 | accept |
| Allow gap of eight | killed | 109 | accept |
| Keep codec and dictionary in root | killed | 115 | 112 |
| Remove index comparison | killed | 119 | accept |
| Skip unknown critical refusal | killed | 113 | accept |
| Remove raw length check | killed | 116 | accept |
| Compare only first eight digest bytes | survived | 117 | accept |
| Check only reserved byte 9 | survived | 107 | 112 |
| Sort x before y | survived | 111 | accept |
| Sort coordinates as u32 | survived | accept | 111 |
| Reject minor above one | survived | accept | 102 |

LOCAL-MEASURED — Final pytest invocation with TMPDIR=/tmp, nice 19, no cache provider
and bytecode disabled passed both tests in 8.58 s. The wrapper ran serial release Cargo
tests and builds offline on native and wasm32 (Node runner). Both Clippy runs passed with
--all-targets and -D warnings. Cached libm 0.2.16 lists arch as its sole default feature.
With defaults disabled the §2.7 smoke pin held on both targets. Simulating missing Node
and missing target libstd separately gave two explicit skips each. Removed the 175 MB
reader target directory and disposable mutation mirror. Tracked lock and inventory unchanged.
