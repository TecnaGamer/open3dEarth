# Native-authoritative ownership gate: acceptance and switchover path (RUST-3, 2026-12-06)

Status: PROPOSAL for the user/coordinator. Nothing here changes the production default. The Python gate
(`compiler/ownership_exact.py`) is still the only authority today. Evidence labels: LOCAL-MEASURED / DEDUCED / ESTIMATE / PROPOSAL.
Directive: requirements/USER_DIRECTIVE_2026-12-06_terr3_foundation.md ("use Python as a reference during migration, rather than
maintaining two permanent production implementations").

## 0. RUST-4 (2026-12-07): DIRECT native entry point; the hook path is gone
Design note handoffs/RUST-4-design.md, evidence handoffs/RUST-4-final.md. `accel`/`shadow` now run ONE native call,
`o3e_gate_validate` (native/o3e-core/src/validate.rs): the whole `ownership_exact.validate` (domain checks, V transform,
degenerate/flat classes, both sweeps, classification, per-owner-pair aggregation, mixed phase, verdicts, crossings and
clearance, exact correctly-rounded reporting quotients) returning the report as the bytes of
`json.dumps(report, ensure_ascii=False, separators=(",", ":"))`. No Python gate code runs in `accel` (tested by making every
ownership_exact function raise). `shadow` compares those bytes with the reference report BYTE FOR BYTE (plus canonical
bytes) and fails closed; the per-stage hook comparisons of RUST-3 no longer exist, so every stats counter and key presence
is compared by construction (closes R-RUST3c "height counter skipped without overlaps"). Removed: `_bound_validate`,
`_Accel`, the RUST-2 `_Observer` and `O3E_NATIVE_GATE_CHECK` (a set value is now an error pointing to shadow),
`tools/native/rust3_variants.py`. The batch kernels stay for tools/vector tests only. The library pins the reference it
ports (`o3e_gate_reference` = sha256 of ownership_exact.py); a different imported reference -> NativeUnavailable. Inputs
outside the native domain (non-str ids, non-int64 positions, non-int clearances, |M| > 2^12) -> NativeUnsupported before
execution. R-RUST3c identity residuals closed: `variant()` returns a deep copy (schema_version 2, `entry: direct`, library
identity incl. the pinned reference); the library is dlopen'ed from a private content-addressed copy, so the keyed digest
is always the digest of the executing bytes. RUST-4b (reviews/R-RUST4.md): admission by EXACT type (Policy, Claim,
Crossing, str, int, plain np.ndarray; MaskedArray/subclasses refused), every FFI buffer checked against the dtype column of
`_ABI` (exact ndarray, dtype, native order, contiguity, alignment), same-path library reload, reference digest pinned at
import. Sections 1-8 below describe the RUST-3 hook design (history) unless noted.
RUST-4 real claims (LOCAL-MEASURED 2026-12-07, Linux x86_64, nice 19, one measurement per process under /tmp/o3e-heavy.lock,
load 1.1-2.7; harness tools/native/rust3_gate.py, raw out/rust4/raw/*.json; correctness is its own column):

| release (REG-4) | python wall / user / sys s | direct accel 1 thr wall / user / sys s | speedup | 2 thr wall | peak RSS MiB python -> accel (start 246-254) | report == release ownership.json | shadow |
|---|---|---|---|---|---|---|---|
| Bergen ber 3caa (767 k tris) | 9.19, 9.23 / 8.9 / 0.3 | 0.90, 0.94, 0.92 / 0.9 / 0.02 | 10.1x | 0.71 | 840 -> 394 | yes (all runs) | 0 mismatches, 10.2 s |
| Rotterdam rot da55 (1.37 M) | 30.4, 32.4 / 25.7-26.3 / 4.7-6.0 | 2.64, 2.70, 2.66 / 2.6 / 0.03-0.06 | 11.6x | 2.08 | 1847 -> 682 | yes (all runs) | 0 mismatches, 31.8 s |
Same work for the RUST-3 hook accel was 3.8 s (Bergen) / 8.2 s (rot_int). Minor faults python 221-224 k / 0.81-1.06 M vs accel
41-43 k / 43-54 k. User CPU tracks wall (single thread), so the gain is work, not contention. 2 threads: wall -21..-22 %, user
unchanged (only the per-pair stages are parallel; sweeps, aggregation and JSON are serial). Bytes into the FFI: 34 MB (Bergen),
58 MB (Rotterdam) of int64 claim arrays (vs 267 MB / 1.24 GB gathered pair arrays in RUST-3); out: the report (1.1 MB / 0.86 MB).
Exact reporting rows on real data: 0. Pipeline warm-cache rollback (Rotterdam slice, off -> shadow -> accel -> off -> shadow):
OK, one release digest (out/rust4/warm_cache_pipeline.log).

## 0b. RUST-5 (2026-12-07): ONE plain-data input snapshot feeds every engine
Design note handoffs/RUST-5-design.md, evidence handoffs/RUST-5-final.md, tests compiler/tests/test_rust5.py. Root cause
of R-RUST4/R-RUST4b (DEDUCED): the engines read the caller's objects separately (native marshalling once, the reference
again, crossings 3x, `frame.origin_q` kept by reference), so any impure read (stateful iterable, getter, override,
aliasing) split the verdicts; RUST-4b's exact-type admission patched classes of such objects. Now `Engine.run`, in EVERY
mode including the default, first calls `native_bridge.snapshot` (the only reader of the caller's inputs: each container
iterated once, each attribute read once) which keeps plain data only (owned read-only array copies, exact
str/int/float/bool/None, numpy scalars, frozen tuple/list/dict) and raises `InputNotPlain` (a NativeUnsupported)
otherwise; the Python reference (`GateInput.reference_args()`) and the native gate (`_marshal_input`) are fed from that
one snapshot. Claim/Crossing records are read and rebuilt (subclasses are no longer refused: they cannot act after
capture); the policy is captured as what the reference observes (t_v, ratios, back_to_back, to_record()), and native
admission is the VALUE rule "captured policy == capture of `Policy` with the same fields". FFI buffers must own their
allocation (`owndata`, no base): views over undersized allocations (as_strided) are refused. engine() for accel/shadow also
compares the imported ownership_exact definitions with the file on disk (`_reference_drift`, 9-12 ms), closing the
"imported, edited, bridge imported" window. Default engine: `variant()` None, release bytes equal (Bergen/Rotterdam
reports == ownership.json); behaviour changes only for non-plain inputs (now InputNotPlain instead of running the
reference on objects that cannot be pinned). Snapshot cost (LOCAL-MEASURED, nice 19, load 0.9-1.2, one process per
measurement, out/rust5/raw): Bergen 767 k tris / 32 MiB arrays: snapshot 15.6-16.3 ms + reference_args 4.4 ms; accel
0.926-0.929 s wall of which snapshot 17 ms (1.8 %); off 9.212 s vs `ownership_exact.validate` direct 9.218 s (overhead within
noise, ~0.2 % by component), peak RSS off 894 vs 841 MiB (+53 MiB). Rotterdam 1.37 M tris / 55 MiB: snapshot 18-23 ms,
accel 2.663-2.675 s (snapshot 0.9 %), off 29.9 s (direct 33.8 s at rising load 2.3 -> 3.9: not comparable), peak RSS off
1905 vs 1843 MiB (+62 MiB). Single runs: the RSS deltas are one sample each.

## 1. Where we are (LOCAL-MEASURED, Linux x86_64, 1 thread, nice 19, shared host load 3-4 on 16 cores)
`compiler/native_bridge.py::validate_accelerated` runs the UNCHANGED Python gate flow (claims -> V transform -> flat/steep masks ->
aggregation -> verdicts -> report) with two replaced stages: (1) candidate generation `_box_pairs` -> `o3e_box_pairs`
(grid sweep, set + order equal to the STRtree reference), (2) `_classify` -> `o3e_gate_classify_full` (overlap + class + reported
lo/hi bit-identical except the sign of zero + the Python `stats` counters orient_fallbacks / height_fallbacks). Ill-conditioned
reporting rows (bound > `_REPORT_ERR_V`, 0 on real data) are flagged and recomputed by the Python exact path.
Modes (env `O3E_NATIVE_GATE`, default off; unknown values are an error): `accel` (native stages, report from the native-accelerated flow),
`shadow` (accel + per-call Python re-evaluation + a full second Python gate; returns the Python report; any difference raises `NativeDisagreement`).
RUST-3b (reviews/R-RUST3.md, all six findings addressed): ONE engine snapshot (`native_bridge.engine()`) both runs the gate and keys its
ownership cache entry (`Engine.variant()`: mode, check level, library sha256/ABI/capabilities, bridge digest, threads; `None` for the
default Python gate, whose cache entry and action key are byte-identical to before); accel/shadow with a missing library or one without the
RUST-3 symbols raise `NativeUnavailable` before any cache lookup; kernels are bound per call (`_bound_validate`, a private copy of the
module's function globals: `ownership_exact` is never patched, concurrent calls are isolated); shadow also compares the exact-reporting
flag mask with a mask derived independently from the reference (`expected_report_mask`).
RUST-3c (reviews/R-RUST3b.md; invariants, tests in `compiler/tests/test_rust3c.py`): (I1) the `Engine` is a frozen snapshot and the
ONLY source of mode/check/library/threads/log destination/bridge digest for both `variant()` and execution; nothing is read from the
environment after `engine()` (O3E_NATIVE_THREADS must be 1 or 2, else an error); (I2) every non-default call ends in `_fail_closed`: any
native/Python difference observed in any mode (RUST-2 observation, accel incl. a class difference on its Python reporting-fallback rows,
shadow) raises `NativeDisagreement`, so no cache entry is written; (I3) gate-kernel ABI v2: every buffer is (pointer, element count), the
count is the size of the array passed, shapes come from one Python table (`_ABI`, `_PRED_ROWS`, `_STATS_LEN`) and Rust re-derives and
checks every count (BadShape); predicate output rows can no longer be chosen by the caller; (I4) `.github/workflows/tests.yml` job
`native` builds the library + runner and runs the native suites with `O3E_REQUIRE_NATIVE=1` (NOT yet run: needs a maintainer trigger).
Reporting bound: validated against exact rational candidate heights (5,954 overlapping sliver rows incl. 610 unflagged rows within 4x below
and 547 flagged rows within 4x above `_REPORT_ERR_V`; observed error <= 0.33 x the FE bound; worst unflagged reported extremum 3,839 V
< 2^14). DEDUCED: the FE bound omits the quotient rounding |q| u (1 + u) <= 2^-7 V for |q| < 2^46, so the reporting guarantee is
`_REPORT_ERR_V + 2^-7` V; making it exactly `_REPORT_ERR_V` needs an `ownership_exact` change (not done: file frozen for this task).

| release | python (wall / user / sys s) | accel (wall / user / sys s) | speedup | peak RSS MiB py -> accel | report == release ownership.json |
|---|---|---|---|---|---|
| Bergen ber_int (767 k tris) | 10.67, 10.70, 10.81 / 9.5-9.6 / 1.0-1.2 | 3.82, 4.01, 3.79 / 3.2 / 0.6-0.8 | 2.8x | 838 -> 817 | yes (all 6 runs) |
| Rotterdam rot_int (1.37 M) | 35.76, 35.66 / 28.0 / 7.4 | 8.28, 8.12 / 6.8 / 1.4 | 4.4x | 1846 -> 1193 | yes |
| Rotterdam rot_kerbs (0.98 M) | 32.74, 34.44 / 26.2-27.3 / 6.4-6.9 | 7.44, 7.76 / 6.6-6.7 / 0.8-1.0 | 4.4x | 1677 -> 1070 | yes |
Load average 3.0-4.2 during all runs (another agent/the peer project is active); repeat spread is under 2 % (python) / 5 % (accel), so
the gain is far outside noise. Shadow (python + native + per-call checks) on rot_int / rot_kerbs / Bergen: 0 mismatches, report == release, 1510 / 662 / 348 signed-zero-only lo/hi diffs, 0 reporting rows needing the exact path. User CPU and wall move together (single-threaded), i.e. the saving is work, not contention.
`sys` time drops 4-5x because the Python path allocates large numpy temporaries: `perf stat` (user-level, Bergen, 2 repeats each) python task-clock 10.8-11.4 s and 218-224 k page faults vs accel 4.87-4.92 s and 105-110 k faults; rot_kerbs minor faults 1.0-1.07 M vs 0.21 M, involuntary context switches 1.1-2.5 k vs 0.6 k (no sign of CPU starvation in either; a perf run of Bergen at load 3.1-4.4 gave 3.41/3.43 s accel, 9.4/10.0 s python wall). Candidate sweep alone (rust3_bench, 2 repeats): rot_int flat 13.8/12.8 s -> 1.5/1.6 s (python user 7.9 + sys 5.8-4.9 s: the STRtree path is page-fault heavy), mixed 1.8 -> 0.08 s; rot_kerbs flat 13.4/12.4 -> 1.6/1.9 s; set and order equal.

Attribution (Bergen, single-stage variants, `tools/native/rust3_variants.py`): box sweep only 7.4-7.6 s (-3.2 s), classify only 7.0-7.1 s
(-3.6 s), both 3.8 s (-6.9 s): gains are additive. "Algorithmic vs native": the box sweep changes the algorithm (STRtree + per-chunk
query + dedup/lexsort in Python -> one grid pass, no tree, one sort) AND the language; they were not separated (a numpy grid would be
needed). The classify gain is native-only plus one algorithmic fact: native evaluates the 15-candidate sign sets with early outs and without
numpy temporaries (the 4.1 s -> 0.41 s kernel, 10x; RSS -20..-35 %). An algorithmic gain that was REJECTED: skipping the `f + T` sign
evaluation for pairs already classified "up" would save ~25 % of the classify work, but it changes the reported `height_fallbacks` statistic
(it counts both evaluations) and therefore the release bytes: a schema/statistics decision, not taken.
After acceleration the Bergen gate is 3.8 s; DEDUCED remaining shares (cProfile of the accel run, 4.7 s profiled): per-piece Python aggregation
loop in `validate` 1.6 s (33 %), flat/degenerate/mixed-mask filters 1.1 s, native classify 0.41 s, native sweep 0.24 s, steep route + clearance < 0.5 s.
Next native candidate: the aggregation loop (group by owner pair of 430 k pieces) and the mask filters.

## 2. End state
One authoritative implementation of every gate stage in `native/o3e-core` (Rust), exposed through the existing C ABI; Python holds only
(a) the thin call-site (`pipeline_real.run_ownership`) that marshals claims into int64 arrays and reads the canonical report, and
(b) the REFERENCE implementation under `compiler/reference/` (moved, not deleted) used ONLY by tests, the shadow tool and release audits;
production code never imports it. The report schema, policy digest and `validator_digest` (code identity) become the Rust crate
version + source hash recorded in the release; `ownership_exact.py` keeps its role as the executable specification.

## 3. Acceptance criteria (all must hold; evidence goes to a review file under `reviews/`)
A. Correctness vs reference
 1. 0 mismatches, per call and per report byte, over at least the following vector corpus (counts below are the CURRENT figures):
    real gate inputs of every shipped release (Bergen 1.6 M classify pairs, rot_int 8.2 M, rot_kerbs 9.2 M; plus every new release that is
    produced while in stage S1/S2); the synthetic and adversarial pair/box vectors (848 k classify_full pairs + 9 box sets / 1.88 M pairs now;
    559,993 + 186,664 RUST-2 vectors); the repo fixtures `fixtures_rca` (all MUST_FAIL/MUST_PASS); at least 20 randomised scene seeds per CI run.
 2. The adversarial set must include (and must be shown to be reached, with a counter): +-T ties, coincident/shared-edge/shared-vertex
    pairs, +-2^45 extremes, exact-fallback rows (height, steep, orient), ill-conditioned reporting rows, degenerate/point/segment boxes,
    boxes touching at a corner, huge boxes, all-same-owner sets, empty and single-box sets, NaN/inf/inverted boxes (must be an ERROR).
 3. Mutation checks THROUGH THE PUBLIC SHADOW ENTRY (`Engine.validate`, the call the pipeline makes): class, lo last bit, hi last bit,
    each stats counter (orient, height), over-flagged exact-reporting rows with corrupted native extrema, dropped candidate pair,
    reordered candidate pairs: every reached fixture fails closed and every kind is reached by >= 1 fixture; under-flagged rows on sliver
    vectors (`compiler/tests/test_rust3b.py::PublicShadowMutations`). The vector runner (`examples/rust3vec.rs`, format R3V2) exits 1 on
    any class / flag-mask / lo-hi / stats / box discrepancy and 2 on an unsupported file (tested with tampered vectors).
 3a. Exact-reporting rows: the native flag mask must EQUAL the Python-derived mask (`native_bridge.expected_report_mask`, from the
    reference orient signs and the `_approx_heights` bound rule); rows handed to the Python exact path are never trusted blindly.
 4. Report bytes: every gate run in S1/S2 compares canonical report bytes with the Python reference; the release `ownership.json` equals
    the reference on all shipped releases (3/3 today).
 5. The only accepted non-bit difference is the sign of zero in non-reported intermediate lo/hi (consumers are insensitive; counted per run:
    348 on Bergen, 1510 on rot_int). Any other difference is a defect.
B. Determinism and platforms
 1. Output hash equal across 1 and 2 threads (RUST-2: yes for classify; to be re-proved for classify_full/sweep, sweep is single-threaded).
 2. Cross-platform: identical output FNV over the full vector set on Linux x86_64, macOS arm64 and Windows x86_64 (release, debug with
    overflow checks, target-cpu=native). PRESENT: Linux and Apple M1 (rustc 1.100.0): `b62b632b8956ab0b` identical in all three profiles, 0
    mismatches (LOCAL-MEASURED 2026-12-06). OPEN: Windows for RUST-3 kernels (RUST-2 kernels were Windows-verified).
 3. No `-ffast-math` equivalent exists in Rust; `target-cpu=native` must stay bit-identical (checked) and is not used for release builds.
C. Resources (measured separately; see section 8 for the method)
 1. Wall and user CPU of the native gate <= Python on every shipped release (met: 0.23-0.36x).
 2. Peak RSS <= Python (met: -2 % Bergen, -35 % rot_int) and no growth with the number of pairs beyond the output arrays.
 3. FFI copies are reported: bytes crossing per run (Bergen: 267 MB in, 56 MB out for classify/sweep, rot_int 1.24 GB in / 280 MB out), the
    gathered A/B arrays are the main avoidable copy (index-form kernel exists in RUST-2; the hook interface of the unchanged Python flow forces the gather).
D. Maintainability
 1. `cargo test` + `compiler/tests/test_rust{2,3,3b,3c}.py` + the differential harness run in the standard test entry point; CI sets
    `O3E_REQUIRE_NATIVE=1`, which turns a missing library or vector runner into a test failure instead of a skip. No `unsafe` outside the
    FFI boundary: CORRECTION (R-RUST3) the RUST-3 text claimed gate.rs had none, but it split output buffers with a raw-pointer `SendPtr`;
    RUST-3b replaced that by `chunks_mut` jobs, so sweep.rs, gate.rs and predicates.rs contain no `unsafe` (grep-checked).
    FFI boundary contract (ffi.rs "buffer contract"): per buffer non-null + aligned when count > 0, checked element-count/byte-length
    arithmetic, outputs overlap no other buffer (gate kernels), required `count` pointer non-null even for empty sweeps; caller obligations
    (liveness, initialized outputs, exclusivity) are met by `native_bridge._Lib` (zeroed owned outputs, validated dtype/shape/length/index
    range, aligned C-contiguous inputs, never-null pointers). 2. Library discovery is explicit (path env or pinned location); symbols are
    bound per capability (`rust2` observation, `rust3` accel/shadow) so an older library keeps its RUST-2 cross-check; a missing,
    ABI-mismatched or incomplete library is a hard error for accel/shadow NOW (S0), and remains a recorded skip only for the RUST-2
    observation (`O3E_NATIVE_GATE_CHECK`), which never decides a verdict.
E. Operational: a rollback switch exists and was exercised (section 6), INCLUDING on a warm cache: the ownership action cache is keyed
   by the engine variant (off / accel / shadow / check level x library digest), so switching mode on a warm output directory re-runs the
   gate under the new engine, and switching back to `off` reuses only the off verdict (`test_rust3b.py::WarmCacheRollback`, Rotterdam
   slice; unit level `CacheVariant`). Release bytes (including the manifest `action_key`) are identical in every mode.
F. Isolation: no shared mutable gate state: concurrent off/accel/shadow calls in one process are isolated (`Isolation` tests).

## 4. Stages
- S0 (today, done): opt-in `O3E_NATIVE_GATE=accel|shadow`; Python authoritative by default. Remaining S0 exits: Windows RUST-3 vectors; 2-thread proof; review file.
- S1 opt-in cross-check (default for CI and every developer compile that touches geometry): `shadow` on every gate call in tests/CI and on
  release candidates; production compiles stay on Python. Exit: 3 consecutive real releases + the full vector corpus with 0 mismatches,
  A-E met except stage S3-only items; reviewer of a different model family ACCEPT.
- S2 shadow in production: production compiles run `accel` for the result and a Python shadow re-run on a sample (every release candidate:
  100 %, interactive builds: >= 1 in N, N proposed 5); a mismatch fails the build (no silent fallback). Exit: >= 4 weeks / >= 20 releases
  or, in a compressed schedule, >= 10 releases across at least Bergen, Rotterdam and one new area, 0 mismatches; terrain/TERR-3 ownership inputs included.
- Before S3 (R-RUST3): a DIRECT native entry point -- DONE in RUST-4 (section 0; pending review). Still open: a decision on
  recording the engine in the release (provenance) -- a release-byte change, not taken (user decision: no release-byte changes).
- S3 native authoritative: `accel` is the default; Python reference is removed from the production import graph; `shadow`/reference runs only in
  CI, release audits (100 % of releases that are published) and on demand. The report records `engine: native`, library version/hash,
  and the reference-audit result. DECISIONS.md entry + review ACCEPT required.
- S4 retirement: delete the permanent Python production path (the `ownership_exact.validate` call from the pipeline and the hooks in
  `native_bridge`); keep `compiler/reference/ownership_exact.py` unchanged as test oracle; remove the per-call kernel binding
  (`_bound_validate`; the shared-state module patching itself was removed in RUST-3b) in favour of the direct native entry point. Exit: one full release cycle on S3 without rollback.
Each further native stage (aggregation loop, masks, V transform, steep route) enters the same ladder at S1 individually; do not batch stages
through S2/S3 together, so a mismatch has one suspect.

## 5. What "authoritative" requires beyond speed (invariants)
Single authoritative mechanism per decision (the sign of every predicate comes from float filter + exact fallback in ONE implementation);
identical accept/reject on the full domain, including inputs the reference rejects (domain checks, non-finite, out of range) -> a native
error status is a build failure, never a skip; reporting-only floats are not decisions (the gate's lo/hi never decide), but they enter the
release bytes, hence bit-parity; the library identity (version, source hash, target triple) is recorded in the release provenance.

## 6. Rollback plan
- Runtime: `O3E_NATIVE_GATE=off` returns to the Python gate (same function, same report bytes by A.4), no rebuild needed while the reference
  remains importable (until S4). Warm caches cannot defeat this: cache entries are per engine variant (E). Library absent or `NativeDisagreement` in S2/S3 never degrades silently: the build fails and reports which stage.
- Triggers to roll back one stage: any A-criterion mismatch on a real release; cross-platform hash difference; peak RSS above Python;
  a native panic/status error in production; an unreviewed change to `native/o3e-core/src/{gate,sweep,predicates}.rs`.
- Data: releases built under S2/S3 carry `engine` + library hash in provenance; a rolled-back release set is rebuilt with `off` and compared
  by `ownership.json` bytes (they must be equal; if not, the native run is the suspect and the incident is filed).
- Git: stages are separate commits; S4 is the only irreversible step (reference file moved, not deleted, so `git revert` plus the mode switch restores S3).

## 7. Open items before S1 can be declared
Windows RUST-3 vectors; thread-count proof for classify_full; 2-thread speedup on real batches remains unexplained (RUST-2); index-form
(no gather) integration needs the gate flow to move native (aggregation) first; a reviewer must inspect `piece_signs_full` and `approx_lo_hi`
(the reporting formulas duplicate Python's float expression order, so any edit to `_approx_heights` in Python needs the same edit natively:
the shadow check catches a divergence but only if the changed path is exercised).
Reporting fields `min_abs_dz_mm_approx` / `min_separation_mm_approx` could be recomputed natively as integers once the schema permits an
exact definition; that would remove the lo/hi bit-parity burden (schema decision, not taken).

## 8. Measurement method and raw data (so every number can be reproduced)
Harness: `tools/native/rust3_gate.py` (one measurement per process: wall, user, sys via os.times, peak RSS via ru_maxrss, minor/major
faults and voluntary/involuntary context switches via getrusage, load before and after, report == release ownership.json), `rust3_bench.py`
(candidate sweep Python vs native, equality, FFI bytes), `rust3_variants.py` (stage attribution), `make_rust3vec.py` + `examples/rust3vec.rs`
(cross-platform vectors, FNV). Correctness is a separate column from time everywhere; "copies" = bytes crossing the FFI as recorded
by `_Accel.rec["ffi_bytes_in/out"]` (shadow/accel records). Raw: /home/tecnagamer/open3dearth-data/out/rust3/{raw,*.json}. Method rule:
a CPU difference is attributed to contention only if user CPU of the same work differs between repeats under different load, or the involuntary
context-switch/`perf stat` counters show it; here repeats under constant load 3-4 vary < 5 %.

## Scope of the parity claim (coordinator, 2026-12-07, after R-RUST4b)
Parity is claimed for inputs the compiler itself produces: plain lists/tuples of exact Claim/Crossing records, plain arrays,
the standard frame and policy. Hostile in-process Python objects (stateful list subclasses, getters with side effects,
hand-built buffer views) are NOT in scope: such a caller can also patch the reference. Before S3 (native as default) the
entry point must take one immutable plain-data snapshot of all inputs and validate that snapshot (R-RUST4b residuals).
