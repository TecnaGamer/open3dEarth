# Native (Rust) compiler core: migration strategy

Status: PROPOSAL (RUST-1, 2026-12-04). Implements DECISIONS.md S. Reversible per component. Claim labels per AGENTS.md.

## 1. Strategy
* Incremental and evidence-led. A component is ported only when profiling (PERF-1) or a correctness argument shows a
  need. Python is the **reference implementation**; Rust replaces a Python component only after the adoption gate (sect. 6).
* One crate first (`native/o3e-core`): the pure, data-parallel, specification-pinned kernels (quantization, frame
  transforms, canonical encoding/digests, exact predicates). Orchestration, I/O policy, CLI and pipelines stay in Python.
* No second architecture: Rust kernels are called by the existing Python pipeline through one coarse batch boundary.
  A larger native pipeline is a later decision, made only when a whole stage (not a function) passes the gate.

## 2. Language-independent contracts
* Authoritative data are **typed arrays** with explicit dtype, shape and byte order (little-endian; int64 ECEF quanta,
  int64 V coordinates, uint32/int64 indices) plus **explicit schemas** (canonical records, product headers).
* Canonical records keep the existing encoding (compiler/canon.py): UTF-8, sorted keys (code-point order), no
  whitespace, only null/bool/int/str/list/map, floats forbidden, tagged `sha256:` digests. `array_digest` is
  `canonical({"dtype","shape"}) || 0x00 || LE bytes`. Both implementations must be byte-identical (sect. 6).
* Recommended tightening (finding, not applied): pin canonical integers to signed 64-bit. Today the domain is
  "whatever CPython accepts" (arbitrary precision up to its 4300-digit str limit), which other languages cannot match
  without bignum code paths; the Rust port mirrors it with decimal-string integers.
* JSON is allowed only as the canonical record encoding (it is the hashed form). Bulk data never crosses a component
  boundary as JSON or as Python object graphs.

## 3. FFI boundary: comparison and recommendation
| Option | Pros | Cons |
|---|---|---|
| PyO3 + maturin | ergonomic, typed errors, numpy crate | heavy deps (pyo3, numpy crate), Python-ABI coupling (abi3 needed), maturin is a pip tool |
| **C ABI (cdylib) + ctypes** | zero Python deps (stdlib ctypes), zero-copy numpy pointers, same ABI usable from any language | `unsafe` at the boundary, manual length/dtype checks, error codes not exceptions |
| Standalone executable over files | process isolation, crash containment, contract = file format, trivially cross-language | process + I/O overhead per call; fine per stage, poor per batch |

**Recommendation (DEDUCED):** C ABI + ctypes now (RUST-1 implements it: few coarse functions, each over whole typed
slices, returning an integer status; Python wrapper owns dtype/shape/contiguity checks). Use a standalone executable for
whole stages that already exchange files (e.g. a future native product writer). Revisit PyO3 only if the binding surface
grows beyond ~10 functions or needs rich error objects. Never per-feature or per-point calls.

## 4. Determinism contract (native and Python alike)
* **Float ops:** only correctly rounded IEEE binary64 `+ - * /`, `sqrt`, comparisons, `floor`, round-half-even, in a
  fixed, written evaluation order. No fast-math, no `-ffast-math`/`-Ofast`, no reliance on FMA contraction (Rust never
  contracts implicitly; explicit `mul_add` is forbidden on the authoritative path), no x87, no `-march=native` reliance
  for results. Transcendentals (`sin`, `atan2`...) are libm-dependent: **frame tooling only**, results pinned (basis hex),
  never recomputed on the authoritative path; cross-implementation comparisons use a documented tolerance.
* **Authoritative geometry is integer** (int64 quanta; exact predicates via integer polynomials in >= 512-bit fixed
  width or a filter with rigorous bound and exact fallback). Overflow is an error, never a wrap.
* **Quantization:** absolute grid q = 2^-17 m, round-half-even, strict domain |k| < 2^40 checked before any cast.
* **Reductions:** fixed order (sequential, or fixed-shape tree independent of thread count). `rayon` only for map-style
  kernels whose per-element result is independent of scheduling, or reductions over integers/exact values.
* **Sorting:** stable sorts with total, explicit keys (byte-wise for strings = code-point order for valid UTF-8).
* **Serialization:** explicit little-endian; canonical records as above; no platform `usize` in persisted formats.
* **Cross-platform:** CI must run the differential suite on each target; a mismatch blocks adoption.

## 5. Crate / library policy
Use mature libraries through bindings; do not reimplement GEOS, PROJ, GDAL, zstd, SHA-2 (`sha2` crate) or Arrow.
Every crate is pinned in `native/Cargo.lock` and recorded with licence in `native/THIRD_PARTY_CRATES.md`; prefer
permissive (MIT/Apache-2.0/BSD) and few transitive dependencies; no build scripts that download. Small, fully
specified kernels (fixed-width exact integer, canonical encoder) are written in-crate when a dependency would be
larger than the code it replaces, and are then covered by differential tests.

## 6. What stays in Python
Research, prototypes, CV/ML, dataset adapters and investigation, evaluation and validation tooling, developer
utilities, orchestration/CLI, and the reference implementations (kept until the gate deletes the duplicate). The
ownership gate (`compiler/ownership_exact.py`) remains authoritative in Python; the Rust predicates are a read-only
cross-check until a separate decision.

## 7. Per-component adoption gate
A Rust component replaces its Python duplicate only when ALL hold, recorded in a review file:
1. **Equality:** byte-identical outputs on random + adversarial + fixture inputs (including identical accept/reject
   decisions), or a documented tolerance justified by an error bound (frame tooling only).
2. **Mutation check:** the harness detects deliberately wrong fixtures/implementations.
3. **Determinism:** identical outputs across two runs, thread counts and (when available) platforms.
4. **Resources:** LOCAL-MEASURED speed and peak RSS no worse than Python at production batch sizes, with a stated gain
   worth the maintenance cost (target >= 3x on a PERF-1-ranked hotspot).
5. **Maintainability:** tests in `cargo test` + differential harness in CI; no `unsafe` beyond the FFI boundary.
6. Then the Python duplicate is deleted (or kept as test oracle only), and DECISIONS.md records the switch.

## Measurements: RUST-2 (2026-12-04) ownership-gate cross-check on real Rotterdam / Bergen data
Status: opt-in cross-check only. Python (`compiler/ownership_exact.py`) remains the authority and the production default; nothing was switched.
All numbers LOCAL-MEASURED (x86_64 Linux, Python 3.14.10, 1 thread, nice 19 under the shared heavy lock, load 2.5-4.3 on 16 cores; 2 repeats
unless noted; reports in out/rust2/raw/*.json; reproduce with tools/native/rust2_matrix.sh, rust2_gate.py, rust2_bench.py).

**What was built.** `native/o3e-core/src/gate.rs` (+ 3 FFI symbols `o3e_gate_classify`, `o3e_gate_classify_idx`, `o3e_gate_steep`, ABI unchanged):
the gate's pair classification (0 none / 1 conflict / 2 up / 3 down) and steep-pair route as float64 filter (same FE bound formulas as the gate)
with exact fallback (i128 for 2-D orientation, which is exact in the |V| < 2^45 domain; 512-bit for heights / steep predicates). One call per
batch of up to 200,000 pairs; triangles stay int64 (m,3,3) arrays (struct-of-arrays, indices for pairs), no gather needed (`classify_idx`),
optional scoped threads, results independent of thread count. `compiler/native_bridge.py`: `validate_crosschecked` runs the unchanged Python
gate with hooks on `_classify` and `_filtered`, compares per pair / per sign, raises `NativeDisagreement` after the Python report is complete
(fail closed), skips with a recorded reason when the library is missing. Wired at `pipeline_real.run_ownership` via `native_bridge.validate`;
OFF unless `O3E_NATIVE_GATE_CHECK=1|decision|full` (the gate result is cached by action key, so a cache hit does not re-run the check).

**Correctness (exact).** For all three real int1 releases the gate rebuilt from features.arrow + provenance relations + manifest frame gives a
report whose canonical bytes equal the release's ownership.json, and the native comparison has 0 mismatches:
| release | triangles | classify pairs compared | steep-route pairs | full-level predicate items (each = all rows of one batch element) | mismatches |
|---|---|---|---|---|---|
| Bergen ber_int | 767,264 | 1,621,959 | 78,963 | 4.68 M batch items | 0 |
| Rotterdam rot_int | 1,367,207 | 8,161,532 | 326,001 | 13.30 M | 0 |
| Rotterdam rot_kerbs | 979,817 | 9,158,885 | 406,845 | 13.17 M | 0 |
Caveat (honest): valid real releases contain no conflict pairs and the float filter never needed the exact height fallback on them
(height_exact = 0; steep_exact 636 / 6,223 / 10,167), so the conflict class and the 512-bit fallback are covered by the synthetic and adversarial
vectors: 559,993 pairs (+-T ties, coincident, rotated, shared edge/vertex, degenerate, +-2^45 extremes; classes 147k/326k/3.4k/83k;
160k exact height fallbacks, 111k exact steep fallbacks) and 186,664 steep pairs, all equal to the Python gate; 3 mutation tests (wrong class,
wrong steep route, wrong predicate sign) are detected and fail closed. cargo: 14 tests pass; `compiler/tests/test_rust2.py`: 10 (9 + the real-data
test under `O3E_RUST2_REAL=1`). Reproducibility: identical outputs at 1 and 2 threads (test) and across platforms (below).

**Cost (gate stage, process CPU seconds, whole `validate`; RSS = process peak incl. 0.25-0.5 GB claims):**
| release | Python only | + cross-check "decision" | + "full" | peak RSS MiB Py / decision |
|---|---|---|---|---|
| Bergen | 9.22, 9.22 | 9.40, 9.56 (+0.2 s) | 11.96 | 842-854 / 854-857 |
| rot_kerbs | 27.1, 26.9 | 27.5, 27.9 (+0.6 s) | 35.6 | 1675 / 1676 |
| rot_int | 28.3, 33.4 (load 3.4/4.2) | 35.0, 27.4 | 35.1 | 1846 / 1846 |
Stage kernel on identical inputs (rust2_bench.py, 1 thread): `_classify` Python 3.63 s (Bergen), 13.2 s (rot_int) vs native 0.18 s / 0.55-0.60 s
= 20x and 22-24x (target >= 3x met); steep route 0.019 -> 0.006 s and 0.091 -> 0.029 s. Gather copy (`TFc[pairs]`) costs 0.04 / 0.18 s, so the
index form saves little; native RSS beyond the 1 byte/pair output is nil. 2 threads: 1.85x on a synthetic 1.5 M-pair batch (0.46 -> 0.25 s) but NO
gain on the real batches (0.18 -> 0.18 s): unexplained (HYPOTHESIS: the class-0 majority is memory/branch bound, or load); not pursued.
The cross-check therefore costs 2-3 % of the gate ("decision") and ~30 % ("full", exact predicates for every row), RSS unchanged.

**Not yet a backend (why Python stays authoritative).** The native kernel returns classes only. The Python `_classify` also computes the float
min/max of f (reporting fields `min_abs_dz_mm_approx`, `min_separation_mm_approx`, `_approx_heights`), the candidate generation (`_box_pairs`,
shapely STRtree), the CCW/flat/tilt masks and the per-pair Python loop that aggregates pieces. Measured share of the gate (Bergen 9.2 s): `_classify`
3.6 s (39 %, kernel part ~3.4 s of it estimated by the 20x), box-pair candidates 2.9 s (31 %: flat 2.54 s, mixed 0.36 s), everything else < 0.3 s per
step; rot_int 8.9 + 1.6 s of 28 s box pairs, 13.2 s `_classify`. Replacing only the classification inside the Python flow would save at most
~3.4 s of 9.2 s (Bergen), ~12.5 s of 28 s (rot_int) (DEDUCED), and still needs native lo/hi approximations that are bit-identical to the Python
floats (or a decision that reported approximations may change in the last digit of mm: an explicit report-schema decision, not taken).

**Cross-platform (LOCAL-MEASURED, via the already configured LAN hosts; nothing installed, remote copies removed).** `gatevec` replays the
559,993 + 186,664 pair vectors produced by the Python gate. Release, debug (overflow checks) and target-cpu=native on Linux x86_64 (rustc 1.98), Apple M1
macOS arm64 (rustc 1.100.0) and Windows 11 x86_64-pc-windows-gnu (rustc 1.100.1): 0 mismatches, 14/14 cargo tests, and the identical output FNV
e12fbdf0dc3225f6 and identical exact-fallback counts (159,998 / 111,110) everywhere, i.e. the float filter decides the same rows on all targets.

**Profile of the integrated compiler (hooks mode, out/int1/frozen code, Bergen cold 126 s wall / 104 s CPU, 1.78 GB; out/rust2/prof).** partition 26.0 s
(21 %), terrain 22.2 s (18 %; adaptive field 17.5 s), build dispatch + CAS (fsync waits, CPU 6 s) 29 s wall, bridges 12.5 s, ownership gate 11.9 s (9 %),
vegetation instances 8.8 s, products 4.1 s, roads 3.8 s, feature records 2.6 s. Rotterdam was NOT re-profiled in RUST-2 (the run was cancelled when the machine was needed for a game test); use PERF-2 (post-change HEAD+PERF-2: partition 43 s,
gate 30-33 s, elevated/abutment 28 s of ~185 s CPU).

**Recommended next native components (ESTIMATE from the shares above; none is a decision).**
1. Gate candidate generation + classification as ONE native pass (box sweep over int64 boxes, `_box_pairs` 2.9 s of 9.2 s Bergen and 10.5 s of 28 s
   Rotterdam, plus the 20x classify kernel already written): up to ~70 % of the gate (gate = 9-12 % of the compile, so 6-8 % of total). Needs native lo/hi
   reporting values first (see above). Batching win: one native call per release instead of ~10-40 chunks of 200,000 pairs; no copy beyond the
   int64 triangle array.
2. Terrain adaptive field / TIN numpy kernels (17.5 s of 126 s Bergen, 14 % and pure CPU): ESTIMATE 3-8x on its non-GEOS part (PERF-1).
3. Frame/quantization/canonical-digest path (RUST-1: 3-26x, bit-exact) and the 29 s CAS put/dispatch: batching/ordering fsyncs is a Python-side change
   first (CPU only 6 s of 29 s).
Partition (26 s) and bridges stay GEOS-bound: reduce calls/tile-parallelise before considering Rust. Parallelism: the gate chunks are independent, so a
2-thread native pass is possible (1.85x measured only on synthetic batches), but the 1-core compile has the larger lever in tile-parallel
partition/terrain/gate (PERF-1 ESTIMATE ~2x at 4 cores).

## Measurements: RUST-3 (2026-12-06) native candidate sweep + classification with bit-identical reporting
Opt-in only (`O3E_NATIVE_GATE=accel|shadow`, default off); Python stays authoritative. Full acceptance/switchover plan: docs/NATIVE_SWITCHOVER.md.
LOCAL-MEASURED (x86_64 Linux, 1 thread, nice 19, host load 3-4). New: `native/o3e-core/src/sweep.rs` (grid box sweep == `_box_pairs`, set AND order,
vs STRtree and brute force; NaN/inf/inverted boxes are errors), `gate.rs::classify_full` (class + reported lo/hi bit-identical except sign of zero +
the Python `stats` counters; ill-conditioned reporting rows flagged and recomputed by Python), FFI `o3e_box_pairs`, `o3e_gate_classify_full`
(ABI v1 unchanged), `compiler/native_bridge.py::validate_accelerated`, tests `compiler/tests/test_rust3.py` (13), cargo 17.
Candidate sweep Bergen: flat 604 k boxes 3.3 s -> 0.21 s, mixed 169 k 0.36 -> 0.02 s, equal set+order. Whole gate: Bergen 10.7 -> 3.8 s (2.8x),
rot_int 35.7 -> 8.2 s (4.4x), report == release ownership.json, RSS 838 -> 817 / 1846 -> 1193 MiB, shadow 0 mismatches. Cross-platform vectors
(848 k pairs + 9 box sets): Linux and Apple M1 identical FNV b62b632b8956ab0b, 0 mismatches (Windows not run). Next native target: the per-piece aggregation loop
(~1/3 of the accelerated gate). Details, attribution, caveats: docs/NATIVE_SWITCHOVER.md.
