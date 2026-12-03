# RESEARCH REPORT: Offline compilation architecture, determinism, incremental content-addressed builds, heterogeneous workers

- Task: R-016   Workstream: WS16   Author model: Sonnet (determinism-theory items flagged NEEDS OPUS REVIEW)   Date: 2026-12-03
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION
- Scope note: documentation research only. Nothing installed, downloaded, run, or connected. No LOCAL-MEASURED claims exist in this report. Web pages were read through a summarising fetch tool, so quoted wording is as returned by that tool and should be re-checked against the primary page before being relied on in a decision.

## 1. Executive summary
1. PUBLISHED: Bazel/Buck2 (via the shared Remote Execution API), Nix, DVC, OCI all use content hashes as identity; they differ in what the key covers (action description vs. output bytes vs. declared stage deps vs. blob only).
2. PUBLISHED: the Remote Execution API explicitly *assumes* actions are reproducible and says a server may run an action on any qualifying worker; it provides a `platform` property list for worker matching and a `salt` to partition cache namespaces. It does not verify equality of results.
3. PUBLISHED: NVIDIA's own floating-point guidance states CPU vs GPU results often differ (FMA, math-library, reduction order, thread count) and that bitwise equality across CPU/GPU is not guaranteed. Cross-vendor GPU bit-identity is therefore not something to assume (DEDUCED).
4. DEDUCED: the safest way to meet R-DET without forcing one GPU backend is to make *authoritative decisions* depend only on integer/fixed-point or exact-predicate computation (CPU-exact), and confine GPU work to jobs whose output is either integer-exact by construction or verified within a declared tolerance and re-quantised before it becomes canonical. NEEDS OPUS REVIEW.
5. DEDUCED: capability-tagged queues are a well-trodden pattern (RE API platform properties, Snakemake `resources: gpu=1`), but "capability" must include vendor+driver+compiler+math-library identity if outputs are cached across workers.
6. Maturity: Bazel/Nix/DVC/Snakemake are established; Buck2 states no stable release tag; HIP/CUDA, Kokkos, wgpu portability layers exist but none documents cross-vendor bit-reproducibility (Kokkos page silent).
7. Insufficient evidence on planetary-scale behaviour of any listed build system for geospatial workloads; all scale claims here are HYPOTHESIS pending experiments (Sec. 8).
8. No architecture or technology is chosen.

## 2. Requirements and problem IDs
- R-OFF (offline-first compile), R-DET (reproducibility contract per subsystem; order/thread/time-independent authoritative decisions; frozen manifests; content addressing; full dependency identity; atomic releases; incremental rebuild; schema vs cache versions), R-ECO, R-LIC (manifest-level licence records), R-VAL.
- E2 Determinism: BNE-reported ARM vs x86, 36/116 plans differ ~1e-12 m (max 9e-7 m), numpy SIMD dispatch; dict-insertion-order reads = thread timing; anchor key rounding 7 decimals vs exact (requirements/traceability.md E2, BNE-reported, UNVERIFIED).
- E3 Cache keys: manual PLANS_FORMAT/FACTS_FORMAT bump; code-keyed road tiles; missing input in key = risk; acceptance = mutation test (change each input, expect invalidation).
- E4 Seams: result independent of tile partition and client origin; halo/shared boundary rules.
- D3 DEM surface model / timing-dependent lidar answers: surveys that return late change results -> inputs must be frozen into a manifest before compile; compile must not depend on arrival time.
- Invariants addressed: I1 same frozen manifest + same compiler identity => same product bytes (or declared-tolerance equal); I2 every output-affecting input is in the identity; I3 schema version (meaning of bytes) is separate from cache key (how to rebuild); I4 a release is an atomic, immutable set; I5 feature identity survives rebuild when the real-world feature is unchanged.

## 3. Existing research and implementations
### 3.1 Build systems and stores
- Bazel remote caching (PUBLISHED, bazel.build/remote/caching): action cache `/ac/` maps action hash to result metadata; CAS `/cas/` keyed by SHA-256 of content; env vars only included if whitelisted (`--action_env`); tools outside the workspace are untracked so differing system compilers can yield wrong cache hits; input mutation during a build can poison the cache (guard flag exists). Page gives no licence statement.
- Remote Execution API v2 (PUBLISHED, bazelbuild/remote-apis proto): Digest = hash + size_bytes; Action = command digest + input-root digest + timeout (+ do_not_cache, salt, platform); Command env vars and output paths must be sorted; platform properties sorted; "Ideally, all Actions will be reproducible"; server may run an action on any qualifying worker and more than once; canonicalisation is required of clients but servers may not enforce it. Buck2 uses the same API (see below).
- Buck2 (PUBLISHED, github.com/facebook/buck2 README): "fast, hermetic, multi-language"; MIT or Apache-2.0; remote execution via Bazel RE API (BuildBarn, BuildBuddy, EngFlow, NativeLink named as servers); no stable release tag, rough edges expected outside Meta; local-only steps not sandboxed.
- Nix (PUBLISHED, nix.dev manual, store chapter): content-addressed store objects have a path digest depending only on file-system contents, references, store dir and name; manual contrasts them with input-addressed objects (not explained on the page fetched). Store paths are `/nix/store/<hash>-name`. Details of input-addressed derivation hashing and the sandbox were NOT verified this session; treat as HYPOTHESIS from general knowledge. Nix content-addressed derivations were labelled experimental in my background knowledge (not verified here).
- DVC (PUBLISHED, doc.dvc.org pipelines): stage deps and outs hashed by content; changed dependency invalidates the stage and cascades downstream; outputs cached and tracked in `dvc.lock`/`.dvc`; parameter deps invalidate per key. Licence not verified.
- Snakemake (PUBLISHED, snakemake.readthedocs.io rules): rules declare `resources:` such as `gpu=1`; scheduler obeys `--resources` totals; does not monitor actual usage; whether `gpu` is honoured depends on the executor plugin; rerun is timestamp-based with checksum comparison for small inputs (default up to 1 MB) and optional code-change triggers. Licence not verified.
- OCI image spec (PUBLISHED, opencontainers/image-spec descriptor.md): descriptors carry `digest` as `algorithm:encoded`; sha256 MUST be supported, sha512 and blake3 optional. Useful as a generic content-addressed artifact/manifest envelope; repository licence not shown on the page fetched.
- Not verified this session (listed for completeness, no claims made): Dagster, GNU Make, Git LFS, Merkle-DAG literature, Pachyderm, Bazel/Nix licences. Do not cite them from this report.
### 3.2 Reproducibility practice
- reproducible-builds.org docs (PUBLISHED; headings only retrieved): variations in build environment, SOURCE_DATE_EPOCH, deterministic build systems, stable order for inputs and outputs, timestamps, timezones, locales, archive metadata, randomness, build path. Page text was headings only, so details are not evidenced here.
### 3.3 Floating-point and GPU
- NVIDIA "Floating Point and IEEE 754 Compliance for NVIDIA GPUs" (PUBLISHED, docs.nvidia.com/cuda/floating-point): GPU has FMA; CPU/GPU math libraries differ so results "will often differ slightly"; parallelisation changes operation order; "organization of parentheses or thread counts can affect the final result"; basic IEEE operations reproducible serially; many math functions not required to be correctly rounded. FMA merging can be disabled by compiler flag. Doc dated 2011 in the fetched text; CPU FMA statement is outdated (modern CPUs have FMA), which itself shows the CPU-side hazard (compiler contraction depends on target).
- Vulkan SPIR-V environment (PUBLISHED, Vulkan-Docs spirvenv.adoc, partial): rounding modes other than RTE/RTZ not allowed; denormal flush, signed-zero/Inf/NaN preservation and FMA availability are per-device capability limits (`shaderDenormFlushToZero*`, `shaderSignedZeroInfNanPreserveFloat*`, `shaderFmaFloat*`, rounding-mode limits); `RelaxedPrecision` exists. This implies a device must be queried and the capability recorded; the section on numeric accuracy of arithmetic ops (ULP tolerances) was in the unread part, so not claimed.
- HIP (PUBLISHED, rocm.docs.amd.com HIP porting guide): HIP mirrors CUDA API; hipify-clang/hipify-perl translate CUDA source; wavefront size 64 on GCN/CDNA (RDNA, incl. 7900 XTX, supports 32 and 64 in my background knowledge, NOT verified); page has no numerical-difference discussion. A fetch of AMD's FP math API page returned 404, so AMD-vs-NVIDIA libm accuracy is UNVERIFIED.
- Kokkos (PUBLISHED, github README): backends CUDA, HIP, SYCL, HPX, OpenMP, C++ threads; Apache-2.0 WITH LLVM-exception; silent on reduction determinism.
- wgpu (PUBLISHED, github README): Vulkan, Metal, DX12 first-class; GL best effort; WebGPU on web; Apache-2.0 OR MIT; WGSL spec still working draft, translated via Naga; no determinism claim.
- Shewchuk robust predicates (PUBLISHED, cs.cmu.edu/~quake/robust.html): adaptive-precision orient/incircle (2D, 3D) in C, public domain; fails on extended-precision registers unless set to double rounding (x87 hazard).
- Not verified: SYCL/OpenCL specs, CGAL exact-kernel docs, ReproBLAS/superaccumulator papers, Intel oneAPI reproducibility. Listed as follow-up reading.

## 4. Candidate approaches
Different axes, each with genuinely different alternatives.
**A. Build orchestration**
- A1 Action-graph + content-addressed CAS + action cache (Bazel/Buck2 RE API model). Identity = hash of (command, input tree, env, platform). Hermetic by construction if enforced.
- A2 Data-pipeline lock-file model (DVC/Snakemake): stage deps/outs hashed, lock file records state; scheduling by declared resources; less hermetic (no sandbox implied; not verified).
- A3 Store-path model (Nix): identity by derivation (inputs) or by output content; strong environment capture; steep modelling cost for large data (HYPOTHESIS).
- A4 Purpose-built manifest + job table (own implementation): frozen source manifest hashed -> job ids = H(manifest slice, compiler identity, params, schema); results stored by content hash; OCI-like descriptors as envelope. Highest control, highest build-and-maintain cost.
- Orthogonal: incremental granularity. Per-file (Make-like), per-stage (DVC), per-action (Bazel), per-tile-with-halo (domain-specific, A4 only). Regional rebuild requires the dependency graph to be expressed at region/tile granularity with halo dependencies explicit (DEDUCED from E4).
**B. Numerical strategy for authoritative decisions (NEEDS OPUS REVIEW)**
- B1 Integer/fixed-point geometry for canonical coordinates and decisions (exact, thread-order independent by associativity of integer ops). Cost: range/precision budget at planetary scale; not evidenced here.
- B2 Floating point with exact/robust predicates (Shewchuk-style) for sign decisions plus quantisation of outputs. Constructions (intersection points) remain inexact.
- B3 Floating point with pinned toolchain, FMA off, fixed reduction trees, single libm (vendored/correctly-rounded) on CPU only; GPU kept out of authoritative path.
- B4 Floating point allowed within declared tolerance; authoritative decision is made on a quantised/snapped value with hysteresis-free rules (risk: values near a snap boundary flip between workers; needs explicit analysis).
**C. GPU worker model**
- C1 Per-backend native kernels (CUDA, HIP) as separate worker classes, each job type implemented only where useful; CPU reference implementation always exists.
- C2 Single portability layer (Vulkan compute / wgpu, SYCL, Kokkos, HIP-as-CUDA-portability) so one source runs on both vendors; cost: tied to the layer; determinism still per-device.
- C3 CPU-only canonical path; GPU used only for non-canonical derived products (previews, metrics) or as an accelerator verified against CPU.
**D. Heterogeneous scheduling**
- D1 Capability-tagged queues (RE-API platform properties; Snakemake-style resources): job declares needs, worker advertises properties.
- D2 Pull-based workers with a coordinator ledger (job table); workers self-register capability descriptor.
- D3 Static partition by job class (AMD jobs to AMD host, CUDA jobs to NVIDIA host); simplest, no matching logic.
**E. Product immutability and release**
- E-1 Immutable content-addressed blobs + manifest tree (Merkle) + release pointer switched atomically (single rename/pointer update). 
- E-2 Versioned directories with symlink swap.
- E-3 Registry-style (OCI) with tags as mutable pointers over digests.
Merkle-tree hashing of tile sets gives regional diff: unchanged subtrees share digests (DEDUCED).

## 5. Comparative evaluation
| Aspect | A1 Bazel/Buck2-model | A2 DVC/Snakemake | A3 Nix | A4 custom |
|---|---|---|---|---|
| Identity covers | command+inputs+env+platform (PUBLISHED) | declared deps/params (PUBLISHED) | derivation inputs or content (PUBLISHED partially) | whatever defined |
| Undeclared input risk | tools outside workspace untracked (PUBLISHED) | high if deps incomplete (DEDUCED) | low by design (HYPOTHESIS) | depends on enforcement |
| Result verification | none; assumes reproducible (PUBLISHED) | none (DEDUCED) | optional rebuild checks (HYPOTHESIS) | can add dual-run check |
| Heterogeneous workers | platform properties (PUBLISHED) | resources, executor-dependent (PUBLISHED) | build-machine features (HYPOTHESIS, unverified) | free design |
| Planetary scale (millions of small outputs) | unknown for geodata (HYPOTHESIS) | unknown; per-file metadata cost likely (HYPOTHESIS) | store-path-per-object overhead (HYPOTHESIS) | unknown |
| Maturity | Bazel established; Buck2 no stable tag (PUBLISHED) | established (background) | established (background) | none |
| Licence | Buck2 MIT/Apache-2.0 (PUBLISHED); Bazel not verified | not verified | not verified | n/a |
| Complexity for us | high rule authoring; data tasks awkward (HYPOTHESIS) | low-medium | high | high |

| Numeric strategy | Cross-arch bit-identity | Cost | Risk |
|---|---|---|---|
| B1 integer | yes by construction (DEDUCED) | range design; conversion at boundaries | overflow/precision limits; unevidenced for global scale |
| B2 robust predicates | decisions yes, constructed coords no (DEDUCED) | moderate; library is public domain (PUBLISHED) | x87/extended precision hazards (PUBLISHED) |
| B3 pinned FP CPU-only | yes if toolchain+flags+libm pinned (DEDUCED, needs experiment) | throughput | SIMD dispatch (E2 evidence), compiler upgrades |
| B4 tolerance+snap | no; boundary flips (DEDUCED) | low | seam/identity instability |

| GPU option | AMD+NVIDIA with one source | Bit-identity across vendors | Notes |
|---|---|---|---|
| C1 native | no | per-vendor only | CUDA and HIP source similar; hipify exists (PUBLISHED) |
| C2 portability | yes | not claimed by any layer read (PUBLISHED silence) | Vulkan exposes capability limits (PUBLISHED); Kokkos/wgpu licences permissive (PUBLISHED) |
| C3 CPU canonical | n/a | yes if B1-B3 | throughput limit |

## 6. Failure modes and limitations
- Cache poisoning: undeclared tool/env/libm/driver version not in key (PUBLISHED Bazel warning); mutation of inputs mid-build; RE API server may run an action twice, so non-deterministic outputs give two different results for one key.
- Non-canonical action encoding yields cache misses, not errors (PUBLISHED).
- Hash iteration order, thread-timing-dependent reads of shared memo dicts, rounded-vs-exact keys (BNE-reported E2). Order-dependent reads of "everything planned so far" violate tile-partition independence (E4).
- FMA contraction differs by target and flags; libm differs between glibc/CUDA/ROCm/MSVC (PUBLISHED NVIDIA); SIMD dispatch (numpy) changes summation (BNE-reported); x87 extended precision (PUBLISHED Shewchuk).
- GPU: atomics-based float reductions have nondeterministic order (my background knowledge; page for it not retrieved: HYPOTHESIS); wavefront/warp width 32 vs 64 changes reduction trees (PUBLISHED HIP guide notes the width difference, effect on results DEDUCED); denormal flush and rounding capabilities vary per device (PUBLISHED Vulkan); driver updates can change shader compiler output (HYPOTHESIS).
- Tolerance-equal is not identity: downstream hashing of a toleranced product breaks content addressing unless products are quantised before hashing (DEDUCED).
- Stable feature identity: IDs derived from source IDs (OSM id etc.) break when sources merge/split/re-id; IDs derived from geometry hash break on any edit. No source evaluated here; see Sec. 10.
- Schema vs cache: bumping a schema version should not be the only invalidation trigger (E3 manual bump failure); conversely cache key must include schema version so old readers are never fed new bytes. Mixed-version seam data must be rejected by clients (E3 acceptance).
- Atomic release failure: partial write on crash, concurrent release, stale pointer; remedy is write-then-pointer-switch and verification of all digests before switch (DEDUCED).
- Scale: metadata count (millions of tiles) can dominate; Merkle depth/fan-out design needed (HYPOTHESIS).
- Machine facts: only the AMD workstation is usable; NVIDIA and others NOT CONNECTED, so any CUDA-side claim is untestable now.

## 7. Cross-system dependencies
- R-001a/b representation (not read, by instruction): defines what a "product" and feature identity are; R-016 identity scheme must be reconciled with it by the coordinator.
- R-017 storage/dedup: CAS layout, chunking, compression and hosting; shared decision on object granularity.
- R-014 licensing: per-source licence records must travel in the frozen manifest and be propagated to product manifests (R-LIC); not read in detail here.
- WS15 coordinates/CRS and WS18 streaming: tile partition, halo, rebase invariance (E4); client-side schema compatibility.
- WS20 validation: owns cross-arch CI, mutation tests.
- R-022 BNE sharing: shared raw store keyed by source+version+hash.
- Ownership conflict risk: who owns the canonical identity function (compiler vs storage vs catalog).

## 8. Recommended experiments and acceptance criteria (set before running; require authorisation per DATA_POLICY preflight)
All use small synthetic or already-authorised inputs; none requires downloads beyond a size-approved fixture. Results must be recorded as LOCAL-MEASURED.
- X1 Thread-count invariance. Run compile of a fixed fixture with 1, 2, 4, 8, 16 threads, 10 repeats each. Accept: product digests identical for every run (zero differing bytes). Fail: any difference; record which stage.
- X2 Input-order invariance. Shuffle order of input features/files and hash-seed (e.g. randomised hash seeds) over 20 permutations. Accept: identical digests. Include rounded-vs-exact key case from E2.
- X3 Cross-arch rebuild diff. Same manifest on x86-64 (this host) with SIMD dispatch forced to different levels (e.g. baseline vs AVX2 vs AVX-512 where available); ARM/other machine only after user authorises. Accept for authoritative outputs: bit-identical; for any declared non-authoritative float field: max abs difference below tolerance T declared in the reproducibility contract before the run (T not chosen here). Report count of differing records, as BNE did (36/116).
- X4 GPU vs CPU equivalence (AMD host only until others connected). For each GPU-eligible job type, run CPU reference and GPU kernel on fixed fixtures. Accept: integer/quantised canonical outputs identical; float intermediates within pre-declared tolerance; and the downstream quantised result identical. Include adversarial fixtures with values near quantisation boundaries. Repeat GPU run 20 times for run-to-run determinism on the same device (accept: bit-identical, else job class is non-canonical).
- X5 Cross-vendor check (BLOCKED until an NVIDIA machine is connected with user authorisation). Same acceptance as X4 comparing AMD vs NVIDIA outputs; this is the only evidence that would settle cross-vendor claims.
- X6 Mutation test of identity (E3). For each declared input (source file, parameter, code/toolchain version, schema version, worker capability descriptor), change it by the smallest amount; accept: product id changes iff the output bytes could change; and for an irrelevant change (e.g. timestamp, path, hostname), id unchanged. Also test an undeclared-input canary: run in a sandbox with an extra visible file; accept that the compile either ignores it or fails closed.
- X7 Incremental/regional rebuild. Change one source feature in one tile; accept: only tiles whose dependency closure (including halo) contains it get new digests; all others byte-identical; full rebuild equals incremental result (digest equality of release manifest).
- X8 Atomic release. Kill the release process at randomised points (use only processes you started); accept: pointer always names a complete verified release; readers never see a mix of two releases.
- X9 Tile-partition and origin invariance (E4). Shift-grid/rebase fixture with overlapping geometry; accept: authoritative geometry identical modulo declared rebase transform, exactly.
- X10 Scheduler capability matching with fake workers (no real GPUs needed): queue with jobs tagged `cpu`, `gpu:vendor=amd`, `gpu:vendor=nvidia`, `gpu:any`; workers advertise subsets. Accept: no job runs on a non-qualifying worker; jobs requiring an absent class remain queued with a visible reason; CPU-only workers complete all CPU-reference jobs; results identical to single-worker run.
- X11 Dual-execution verification policy. For a sample of jobs (e.g. 1 in N, N set in advance), run on two different workers and compare digests. Accept: zero mismatches for canonical classes; mismatch rate and magnitude measured for tolerance classes. This measures how often the RE-API assumption "all actions reproducible" breaks.
- X12 Schema-vs-cache. Bump schema without input change and vice versa; accept: client rejects unknown schema; unchanged-schema, changed-input rebuild invalidates only affected products.
- X13 Scale probe of the identity store (metadata only): synthetic 10^6 and 10^8 small objects through the candidate Merkle/manifest layout; record time, memory, directory fan-out; acceptance thresholds to be set by coordinator before run (none set here; ESTIMATE).

## 9. Recommendations supported by evidence
(Not architectural decisions.)
1. Treat "authoritative decision" and "float value" as separate classes in the reproducibility contract; require bit-identity only for the first (supported by DEDUCED reasoning from PUBLISHED FP guidance and BNE E2 evidence). NEEDS OPUS REVIEW.
2. Include worker capability descriptor (CPU arch/ISA level, compiler, libm, GPU vendor/driver/ISA, relevant device FP limits) in the job record, and in the cache key for any non-canonical-class job (supported: RE API platform in action digest; Vulkan per-device FP limits).
3. Do not assume any portability layer provides cross-vendor bit-identity; no read source claims it (PUBLISHED silence; absence of evidence, not evidence of absence).
4. Plan for a verification mechanism beyond hashing, since the RE API itself does not verify reproducibility (PUBLISHED).
5. Keep a CPU reference implementation for every GPU job so jobs can run on any worker (DEDUCED from the requirement not to force one backend).
6. Run X1-X4, X6, X7 first; they need only the primary workstation.
Insufficient evidence for: choosing between A1-A4; planetary scalability of any; cross-vendor GPU determinism; stable feature identity scheme.

## 10. Unresolved questions
- NEEDS OPUS REVIEW: whether a fixed-point/integer canonical representation can meet planetary range and sub-centimetre-to-millimetre needs while remaining compatible with R-001 representation choices; whether snap/quantise rules can avoid boundary flips between workers.
- NEEDS OPUS REVIEW: formal definition of "within declared tolerance" so downstream decisions remain order-independent (tolerance on inputs does not give invariance of discontinuous decisions).
- Which libm / math strategy (vendored correctly-rounded, or avoiding transcendentals in canonical path)? No evidence gathered on candidate libraries.
- AMD vs NVIDIA math-function accuracy and FMA/contraction defaults in current ROCm/CUDA: AMD page 404; unverified.
- Whether RDNA3 (7900 XTX) compute stack (ROCm/HIP vs Vulkan compute) is usable here: not probed (RESOURCES.md says GPU stack unverified).
- Stable feature identity under source re-ID/merge/split; link to R-001 and R-021.
- Licences for Bazel, Nix, DVC, Snakemake, Dagster, OCI repo, SYCL implementations not verified in this session.
- Dagster, Git-LFS-like, Make-like, Merkle DAG (e.g. IPFS-style) options not researched; their omission is a coverage gap.
- Does the compile need a sandbox/hermetic environment on this OS, and how is that enforced without installing anything (policy question).
- Planetary scale of per-tile identity storage (X13).

## 11. Primary-source references (accessed 2026-12-03; fetched via summarising tool)
- Bazel remote caching: https://bazel.build/remote/caching (licence not stated on page)
- Remote Execution API v2 proto: https://raw.githubusercontent.com/bazelbuild/remote-apis/main/build/bazel/remote/execution/v2/remote_execution.proto (first 100000 of 125714 chars read; repository licence not verified)
- Buck2: https://github.com/facebook/buck2 (MIT or Apache-2.0)
- Nix manual, content-addressing: https://nix.dev/manual/nix/stable/store/store-object/content-address.html ; derivations page https://nix.dev/manual/nix/stable/language/derivations.html (little content); manual licence not verified
- DVC pipelines: https://doc.dvc.org/user-guide/pipelines/defining-pipelines (licence not verified)
- Snakemake rules: https://snakemake.readthedocs.io/en/stable/snakefiles/rules.html (first 100000 of 153392 chars read; licence not verified)
- OCI image spec descriptor: https://github.com/opencontainers/image-spec/blob/main/descriptor.md (licence not shown)
- Reproducible Builds docs index: https://reproducible-builds.org/docs/ (headings only)
- NVIDIA floating point guide: https://docs.nvidia.com/cuda/floating-point/index.html (NVIDIA documentation terms; not a software licence)
- Vulkan SPIR-V environment: https://raw.githubusercontent.com/KhronosGroup/Vulkan-Docs/main/appendices/spirvenv.adoc (first 100000 of 245214 chars read)
- HIP porting guide: https://rocm.docs.amd.com/projects/HIP/en/latest/how-to/hip_porting_guide.html
- Kokkos: https://github.com/kokkos/kokkos (Apache-2.0 WITH LLVM-exception)
- wgpu: https://github.com/gfx-rs/wgpu (Apache-2.0 OR MIT)
- Shewchuk robust predicates: https://www.cs.cmu.edu/~quake/robust.html (public domain per page)
- Project-internal: requirements/traceability.md (E2, E3, E4, D3), requirements/source/worldgen-hard-list-1202.md (BNE-reported, UNVERIFIED), RESOURCES.md, DATA_POLICY.md.
- Failed fetches (not cited): ROCm fp_math_api page (404), RE API on github.com/google (404), CUDA programming guide landing page (no content on atomics), Vulkan full spec (too large).
