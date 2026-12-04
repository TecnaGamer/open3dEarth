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
