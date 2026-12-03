# RESEARCH REPORT: Reproducibility contracts for 11 classes (identity vs tolerance, ownership, failures, acceptance), with frozen versioned inference observations

- Task: R-016c   Workstream: WS16 (touches WS01, WS02, WS12, WS15, WS17, WS18, WS20)   Author model: claude-opus-5-5 (Opus)   Date: 2026-12-03
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION
- Inputs, in order of authority: reviews/W2-B-verdict.md (CHANGES-REQUIRED; W2-B-03 table and W2-B-04 table are the starting point), then R-016b, R-016, R-015 and R-023 sec. 6. R-015, R-016 and R-016b are **not** patched. Their known errors are folded in here as corrections with citations (sec. 5.1).
- Scope: documentation research plus arithmetic in the scratchpad (`python3 -I`, standard library only, no network, no third-party code). LOCAL-MEASURED in this report means only that arithmetic. Eight web pages were read through a summarising fetch tool on 2026-12-03 (sec. 11), so check quoted wording against the primary page before using it in a decision. Nothing was installed, downloaded, benchmarked or run on a GPU.
- Status: **no coordinate quantum, exact-arithmetic mechanism, language, DB, CRS, index, serialization format or signing scheme is chosen** (AGENTS rule 5). The sections list candidates and evaluation criteria. All thresholds are proposals for the coordinator and user to ratify before any run, and must not be loosened afterwards.
- Independence: W2-B is a non-Claude review. R-015, R-016 and R-016b are Claude-family work, so agreement between them counts as one source (rule 4). The predicate bit widths were recomputed independently here, not copied (sec. 5.2).

## 1. Executive summary
1. W2-B-04 is right that R-016b's L0–L4 are not a contract system. They are reusable *properties*. Each of the 11 classes below has its own contract with these fields: inputs and versions, execution scope, observables, equivalence relation, independent oracle, thresholds fixed in advance, failure behaviour and a single owner (sec. 4). DEDUCED
2. Identity always means an equivalence relation: byte equality of a canonical encoding, or equality of a canonical key from a declared total function. Tolerance (d(a,b) ≤ T) is only an acceptance test. It is never used for hashing, cache keys, IDs, deduplication, joins or seam sharing. Witness: 0 ~ 0.75T and 0.75T ~ 1.5T, but 0 ≁ 1.5T. DEDUCED
3. A discrete decision can be guaranteed equal across workers in four ways: exact evaluation on canonically equal inputs, a proven margin on a declared admissible input set, a certified enclosure lying wholly on one side (with an authoritative fallback otherwise), or a frozen observation. Tolerance alone never gives this guarantee. R-016b's four conditions are *sufficient*, not necessary (correction K-01). DEDUCED
4. I recomputed the W2-B-03 widths and they hold exactly under the strict convention |x| < 2^23 m: orient2d 84, orient3d 127, origin-side 124, incircle 169 and insphere 213 signed bits at q = 2^-17 m. **New:** with an inclusive endpoint (|x| ≤ 2^23 m), each dyadic quantum gains one bit of m, which gives orient3d 130 by the sum-of-terms bound. A Hadamard bound on the final value combined with wrapping (modular) evaluation brings orient3d back inside 128 bits. That is DEDUCED and must be tested (Z1). LOCAL-MEASURED arithmetic / DEDUCED
5. CV inference cannot be promised rebuild-equal across the CPU/AMD/NVIDIA fleet. PyTorch states that results are not reproducible across releases, commits or platforms, nor between CPU and GPU even with identical seeds [P2]. The candidate contract is therefore: freeze each accepted output as an immutable, content-addressed, versioned **observation** with full model, runtime and device provenance. The compile consumes it only by digest. Quality acceptance and drift audit are checked separately from downstream consumption (sec. 4.8). DEDUCED / PUBLISHED
6. New platform facts, both PUBLISHED:
   - The Vulkan SPIR-V environment lets implementations *rearrange* float operations, changing the number of roundings, unless NoContraction is used [V1].
   - Hardware texture filtering precision is a per-device limit (subTexelPrecisionBits, mipmapPrecisionBits) [V2].
   - The HIP math error tables are *measured* over test ranges and are not stated as guarantees [H1].
   - Consequence (DEDUCED): seam texels and anything feeding a decision must not depend on hardware sampling or vendor libm unless frozen.
7. Release integrity needs atomic visibility, completeness, no rollback, freshness, and rejection of mix-and-match. TUF names exactly these threats [U1]. This is a candidate threat model, not a chosen mechanism.
8. Sec. 5.1 lists 22 corrections to R-015, R-016 and R-016b. Sec. 8 proposes 8 small CPU-only experiments (Z1–Z8). These need methodology review first and are **not run**.
9. Recommendation: insufficient evidence to choose any mechanism. The evidence supports only the per-class obligations and acceptance criteria below.

## 2. Requirements and problem IDs
- R-DET: a documented reproducibility contract per subsystem; authoritative decisions independent of order, threads and time; frozen manifests; content addressing; full dependency identity; atomic releases; incremental rebuild; schema version separate from cache version.
  - E2: BNE-reported ARM vs x86 differences of 1e-12 m (max 9e-7 m); dictionary order following thread timing; rounded vs exact keys. UNVERIFIED.
  - E3: cache keys, mixed versions at seams.
  - E4: seams independent of partition and origin.
  - E7: review loop.
  - D3: frozen inputs; arrival order.
- R-SRC: missing ≠ 0; provenance; corrections layer on stable IDs (D1).
- R-GLB / B3 / B4: polar coverage; origin and rebase invariance.
- Invariants carried in: R-016 I1–I5 (I1 corrected, K-18); R-015 INV-G1–G6; R-016b conditions (i)–(iv) (rescoped, K-01).
- W2-B-04 table: the 11 required contracts and their minimum obligations. Each is addressed in sec. 4.1–4.11.

## 3. Existing research and implementations
Verified this session (summarising fetch, 2026-12-03):
- [J1] RFC 8785, JSON Canonicalization Scheme (Informational, June 2020). Key rules:
  - No whitespace between tokens; I-JSON required; "JSON objects MUST NOT exhibit duplicate property names".
  - Properties are sorted recursively on raw property names; "code units are treated as unsigned integers, independent of locale settings"; array order is preserved.
  - Numbers must be IEEE 754 doubles, serialized per ECMAScript 7.1.12.1. NaN and Infinity terminate with an error.
  - Integers SHOULD lie within ±(2^53−1). Higher-precision numbers are RECOMMENDED as strings.
  - PUBLISHED
- [J2] RFC 8949 §4.2, Deterministically Encoded CBOR:
  - Preferred (shortest) serialization MUST be used; floats MUST use "the shortest form that preserves the value".
  - Indefinite-length items MUST NOT appear.
  - Map keys MUST be sorted "in the bytewise lexicographic order of their deterministic encodings". §4.2.3 offers a length-first variant.
  - Protocols with floats "may need to define extra requirements". NaN needs a single representation.
  - PUBLISHED
- [U1] The Update Framework specification 1.0.37:
  - Defines rollback, freeze and mix-and-match attacks. Snapshot metadata prevents mix-and-match; timestamp metadata prevents replay of stale metadata.
  - Consistent snapshots use version- or hash-named files, so readers are not disrupted by a concurrent writer.
  - "Clients MUST NOT replace a metadata file with a version number less than the one currently trusted"; "Clients MUST NOT trust an expired file".
  - PUBLISHED
- [P2] PyTorch 2.15 "Reproducibility" notes:
  - "Completely reproducible results are not guaranteed across PyTorch releases, individual commits, or different platforms."
  - Results "may not be reproducible between CPU and GPU executions, even when using identical seeds".
  - `torch.use_deterministic_algorithms` throws for ops with no deterministic implementation.
  - cuDNN `benchmark=False` selects algorithms deterministically, "possibly at the cost of reduced performance"; "Deterministic operations are often slower".
  - PUBLISHED
- [RB1] reproducible-builds.org definition: "A build is reproducible if given the same source code, build environment and build instructions, any party can recreate bit-by-bit identical copies of all specified artifacts". The expected artifacts are "defined by the authors or distributors". PUBLISHED
- [H1] HIP 7.17.0 "HIP math API". ULP error tables are measured against the C++ standard library over stated test ranges, with no claim that they hold for all inputs. "Only the nearest-even rounding mode is supported by default on AMD GPUs." The page says nothing about FMA/contraction defaults or denormals. PUBLISHED; silence noted
- [V1] Vulkan spec appendix, "Precision and Operation of SPIR-V Instructions":
  - OpFAdd, OpFSub and OpFMul are correctly rounded. Single-precision OpFDiv is 2.5 ULP within a range.
  - "Implementations may rearrange floating-point operations using any of the mathematical properties", which "may involve a different number of rounding steps". This "can be prevented … by using the NoContraction decoration".
  - Unlisted GLSL.std.450 instructions "have implementation-defined precision". Denormal flushing is controlled per execution mode.
  - PUBLISHED
- [V2] Vulkan spec, Sampling chapter:
  - Linear filtering keeps fraction bits "specified by subTexelPrecisionBits". LOD "must be computed with mipmapPrecisionBits of accuracy".
  - Scale factors "may be approximated" within bounds; the anisotropic sampling rate may be rounded up.
  - Depth comparison filtering may be "implementation-dependent". Cube-corner texels may be replaced.
  - Sampling in a non-linear colour space "can introduce color and intensity shifts".
  - PUBLISHED; first 100k of 156k characters read

Carried from earlier reports, as reported there and not re-verified here:
- NVIDIA FP guide [N1] and CUDA 13.4.1 appendix [N2]: basic ops 0 ULP; libm bounds "not guaranteed"; contraction allowed by default; atomic order varies. Via R-016b.
- GCC default `-ffp-contract=fast` outside ISO mode [T1]. Via R-016b.
- Shewchuk predicates [S1]; CGAL Epick/Epeck [C1]; S2Builder canonical sort [G1]; stable and 3D snap rounding [R4, R5] (R4 content only via a secondary account, W2-B-06); Neal exact summation [E1]; Lamport [B1]. Via R-016b.
- Bazel remote cache, Remote Execution API (assumes reproducible actions, may run an action more than once), OCI `algorithm:encoded` digests. Via R-016.
- GERS (splits and merges produce new IDs with no mapping; full re-ID in 2025-06-25.0) and OSM IDs (unique per element type only). Via R-002.
- Not verified, so no claims are made from them: protobuf deterministic-serialization semantics, GLSL/WGSL `invariant` guarantees, BC/ASTC encoder determinism, ONNX Runtime determinism, AMD atomics ordering, CUBLAS_WORKSPACE_CONFIG (not on the PyTorch page read).

## 4. Candidate approaches: the 11 contracts

### 4.0 Common framework (applies to every class)
**Equivalence relations (DEDUCED).**
- **E-bytes:** a ≡ b iff canon(a) and canon(b) are equal byte strings.
- **E-key:** a ≡ b iff k(a) = k(b), where k is a declared, total and deterministic canonicalization function. This is an equivalence relation by construction.
- **E-decision:** equality of discrete outcomes.
- **A_T(a, b) := d(a, b) ≤ T** is an *acceptance predicate*. It is never identity. It is reflexive and symmetric but not transitive.

**Reusable properties** (replacing R-016b's "levels", per W2-B-04):
- P-EXACT-ANY: E-bytes on any conforming worker, thread count and order.
- P-EXACT-CLASS: E-bytes within a declared execution class, with the class in the key.
- P-BOUNDED: validity plus metric bounds against an oracle.
- P-FROZEN: an accepted, immutable observation; downstream reproducibility is relative to its bytes.
- P-STAT: a statistical oracle on a versioned reference set.
- P-PERC: a perceptual or screen-space oracle.

A class contract may combine several. Example: CV uses P-FROZEN for consumers and P-STAT for promotion.

**Contract record (mandatory fields).**
- id and owner
- inputs and their versions
- execution scope: any worker, or a class
- observables
- equivalence relation
- oracle, which must be independent of the candidate (W2-B-05)
- acceptance thresholds, with a timestamp predating results
- failure behaviour (fail-closed, reject, freeze, or fallback)
- dependent contracts

**Decision-guarantee mechanisms.** Every discrete output must name one:
- (G1) exact evaluation on canonically equal inputs
- (G2) a proven margin over a declared admissible set
- (G3) a certified enclosure, with an authoritative fallback when the enclosure straddles the boundary
- (G4) consumption of a frozen observation

**Taint rule (DEDUCED, extends R-016b Y12).**
- An edge from a P-EXACT-CLASS, P-BOUNDED, P-STAT or P-PERC product into a class-1, 2, 3-position, 4 or 5 consumer is forbidden unless it goes through one of:
  - (a) a freeze;
  - (b) a recorded and tested *insensitivity proof*, i.e. that upstream variability cannot change the protected result (W2-B-04);
  - (c) G3.
- A finite test can falsify (b) but cannot certify a platform class (W2-B-04).

**Universal failure checklist.** Each contract below answers it: partial writes; crash and restart; races; missing data; reused IDs; stale versions; cross-platform (CPU ISA and toolchain, AMD, NVIDIA).

### 4.1 Class 1: Discrete authoritative decisions
Scope: snap and quantize, cell membership, domain ownership, topology predicates, tie-breaks, rule-based matching decisions, and simplification choices *inside authoritative products*.

- **Invariant.** Each decision f is a function only of the canonical semantics of its declared inputs (E-key) and its declared parameters. It is identical across workers, thread counts, input orders, partitions and permitted platforms. Exact ties are resolved by a rule over canonical keys. An indeterminate evaluation fails closed: it falls back or rejects, and never guesses.
- **Owner, writers, readers.**
  - Owner: exactly one decision-function owner, holding the quantization function and tie keys. Whether that is WS15 or WS16 is unresolved (R-016b sec. 7); this report does not choose.
  - Writers: compile stages only.
  - Readers: classes 2, 3, 6 and 9, plus QA.
- **Identity vs tolerance.**
  - Outputs: E-decision only; "tolerance" has no meaning for a label.
  - Inputs: canonical equivalence is required, not bit-identical raw bytes (K-01). Different encodings of one canonical value are fine. Bounded input differences are allowed only under G2/G3.
- **Mechanism candidates** (not selected):
  - exact or adaptive FP predicates on doubles [S1, C1]
  - integer fixed point with width-budgeted predicates (sec. 5.2)
  - a filter with exact fallback [F1 via R-016b]
  - symbolic perturbation with canonical indices
  - canonical sorting before greedy passes [G1]
  - snap rounding defined on the input *set*. This removes order sensitivity but still flips when set coordinates cross a snap boundary (K-17).
- **Failure cases.**
  - Partial writes: a half-written decision table is read downstream. Write-once plus digest verification is required (class 5 and 6 rules).
  - Crash or restart: a re-run on another worker must give the same result. This holds under G1–G4 and fails under uncertified float paths.
  - Races: first-writer-wins memo tables and reads of "everything planned so far" (BNE E2). Union-find representatives chosen by arrival order.
  - Missing data: a decision over an absent input must yield an explicit `unknown` state, never a 0 default (R-SRC).
  - Reused IDs: a tie key built on source IDs that are reused (OSM per-type IDs) flips silently. Tie keys must be canonical project keys.
  - Stale versions: a decision-function version left out of the action key.
  - Cross-platform:
    - libm 1-ulp differences upstream of a quantizer give flip probability about Δ/q, an ESTIMATE. My recomputation gives 1.2e-4 per disagreeing coordinate at q = 2^-17 m with Δ = 1 ulp at 6.4e6 m.
    - FMA contraction defaults (GCC [T1], CUDA [N2]) and Vulkan rearrangement unless NoContraction [V1].
    - FTZ/DAZ, x87 extended precision, SIMD dispatch (BNE E2).
    - HIP libm bounds measured, not guaranteed [H1].
    - Signed integer overflow is UB in C/C++.
- **Acceptance (proposed).**
  - (a) 0 differing decisions over ≥ 20 input permutations × {1, 2, 4, 8, 16} threads × ≥ 3 shifted partitions, on fixtures with exact ties and near-ties at margins 0 to 2^20 ulp.
  - (b) 100 % agreement with an independent exact-rational oracle over ≥ 1e7 cases, including extremal magnitudes at the declared domain endpoint, testing *both* strict and inclusive conventions.
  - (c) An injected indeterminate case (filter fails with the fallback disabled) causes the stage to fail closed: 0 silent outputs.
  - (d) Fail-first: a naive-double variant must show ≥ 1 flip on the near-tie set. Otherwise the verdict is BLOCKED (insensitive harness).
  - (e) An overflow detector fires on an *explicit overflow witness* run through a deliberately undersized path. Exceeding a sufficient bound alone proves nothing (W2-B-03).
  - (f) 0 differences across ≥ 2 compilers × contraction on/off × baseline/AVX2 dispatch for every path claiming G1/G3.

### 4.2 Class 2: Stable identities
Kinds kept separate (W2-B-04 X6):
- **(F) persistent feature IDs**: real-world continuity
- **(A) action/cache keys**: identify a computation
- **(B) blob digests**: identify bytes
- **(O) observation IDs** (class 7)
- **(R) release IDs** (class 5)

- **Invariant (F).**
  - Assignment is a function of three things: (prior registry state, canonical inputs to matching, lineage events).
  - IDs are unchanged under re-tiling, rebase, worker count, input order and rebuild.
  - IDs change only through explicit lineage events: create, split, merge, supersede, tombstone.
  - An ID is never reused after a tombstone. Every ID ever issued resolves to itself, its successors or a tombstone.
  - Assignment is history-dependent by design, so the prior registry state is a declared manifest input (R-016b T-sticky).
  - Spatial cells are not embedded in IDs (R-015 failure 7).
- **Invariant (A).**
  - The key changes for every declared-input mutation and stays the same for declared-irrelevant ones (time, path, host).
  - An output byte change without a key change is a defect. This is the corrected X6 wording (R-016b #12).
  - The execution-class descriptor goes into the key only for P-EXACT-CLASS jobs (R-016b #11).
- **Invariant (B).** digest = H_alg(canonical bytes), carrying an explicit algorithm tag (OCI style). A tolerance-equal set is never hashed as one.
- **Matching vs identity (K-19).**
  - Continuity *matching* is a class-1 decision if rule-based on canonical inputs with exact comparisons. If it is ML-based, or uses float scores near thresholds, it is class 7 (frozen).
  - Matching quality (R-002 E1 recall and false-continuity thresholds) is a P-STAT contract, separate from reproducibility.
- **Owner, writers, readers.**
  - Owner: one identity registry. R-002 flags the conflict between registry, corrections layer and manifest; unresolved.
  - Writers: an append-only lineage log written only by the registry.
  - Readers: compile, corrections layer, clients, interop.
- **Failure cases.**
  - Partial write: a lineage event is half-appended, leaving orphan or dangling IDs. Framed and checksummed appends are needed.
  - Crash mid-allocation: the same ID is allocated twice, or one feature gets two IDs. Allocation must be idempotent on a deterministic request key, or derived deterministically from (registry version, canonical key).
  - Races: concurrent allocators for the same new feature.
  - Missing data: a feature temporarily absent from one source release. The tombstone policy must separate "not observed" from "deleted".
  - Reused IDs: OSM per-type IDs; GERS full re-ID (via R-002). Source IDs are attributes, never identity.
  - Stale versions: corrections keyed to superseded IDs must resolve through lineage or be flagged.
  - Cross-platform: IDs hashed from float-derived content churn on platform flips. Random-UUID allocation (the GERS model) is nondeterministic, so the registry must be persisted as frozen state.
- **Acceptance (proposed).**
  - 0 churn of (F) under re-tile, rebase, worker count and 20 permutations (R-015 X10).
  - The same manifest and registry state yield a byte-identical registry delta.
  - A crash-injection property test over ≥ 1e6 synthetic lifecycle events gives 0 duplicate IDs, 0 orphans after recovery, 0 reuse, and 100 % resolvability.
  - (A) mutation test: 100 % of declared-input mutations change the key; 0 % of declared-irrelevant mutations change it; an undeclared-input canary fails closed.

### 4.3 Class 3: Physical interfaces
Scope: shared boundaries between independently produced domains (terrain–road, road–bridge, water–terrain, domain seams), plus units and frames.

- **Invariant.**
  - Each interface quantity has exactly one owner. Neighbours consume it *by reference* (digest) and never recompute it.
  - Units, frame, realization, epoch, vertical reference and geoid model or grid version are explicit and versioned (INV-G6).
  - Continuity of position: shared vertices are byte-equal (INV-G4).
  - Higher-order continuity (slope, normals, cross-section) is checked by P-BOUNDED criteria per interface type.
  - A consumer rejects an interface whose version differs from the one it was built against.
- **Owner, writers, readers.** One owner per interface type, for example the boundary-first P2 owner (R-015). Writers: that owner only. Readers: both adjacent producers, plus clients.
- **Identity vs tolerance.** Positions: E-bytes by reference. Derived quantities on each side: A_T as acceptance only. Recomputing a boundary independently on both sides is not acceptable for positions.
- **Failure cases.**
  - Partial write: the interface is published but one neighbour is not rebuilt, giving a mixed release. Class 5 atomicity covers this.
  - Crash during the boundary solve: neighbours must wait or fail closed. There is no "default" boundary.
  - Races: double ownership or no ownership of a boundary segment. This needs a canonical ownership rule independent of the closed geometric regions (W2-B-05).
  - Missing data: an absent neighbour (ocean, no data) must produce an explicit `open/unknown` interface, never zero height (the B3 "0 m past 85°" pattern).
  - Reused IDs: interfaces keyed by domain IDs that change on re-partition.
  - Stale versions: geoid, datum or epoch version mismatch. The plate-motion example is about 0.7 m per decade; per W2-B-06 this is a reason to track epoch, not a global accuracy envelope.
  - Cross-platform: each side recomputing in floats (E4 steps); unit mistakes (degrees vs radians, feet vs metres).
- **Acceptance (proposed).**
  - Across ≥ 3 partitions and ≥ 2 index families (R-015 X6): 0 cracks, 0 T-junctions, 100 % byte-equal shared vertices.
  - 100 % of interface records carry the unit, frame and epoch fields.
  - A validator rejects 100 % of deliberately mislabelled fixtures: wrong unit, missing epoch, mismatched geoid version, mixed interface version.
  - Slope and cross-section discontinuity stay within thresholds that the owning WS declares before the run.

### 4.4 Class 4: Canonical serialization
- **Invariant.**
  - Each canonical value has exactly one byte encoding per schema version: canonical values are equal ⇔ their bytes are equal. Decode followed by encode is the identity on canonical bytes.
  - Non-canonical input is either rejected, or canonicalized in a separate, logged, versioned step. One policy per schema.
- **Candidates** (not selected):
  - deterministic CBOR [J2]
  - JCS [J1]
  - a fixed-layout binary schema with fixed-width little-endian integers and explicit lengths
  - a custom text format. Least favoured: locale and float printing are hazards (DEDUCED).
- **Rules any candidate must pin down (DEDUCED from [J1, J2]).**
  - Key order: JCS sorts UTF-16 code units of raw names, while CBOR sorts the bytes of encoded keys. These are different canonical orders, so tie the order to one specification.
  - Numbers:
    - −0 vs +0; a single NaN or none (JCS errors on NaN [J1]; CBOR needs one representation [J2]); subnormals.
    - Integers above 2^53 must not be JSON numbers [J1].
    - Coordinates should be stored as integers or dyadic values, not decimal floats (R-016b sec. 5.1, a decimal quantum adds a rounding decision).
  - Strings: whether Unicode normalization is applied is a schema rule. Not checked in the sources read.
  - Duplicate keys rejected [J1]; definite lengths only [J2]; unknown fields rejected or preserved by a declared rule.
  - Absent, null, `unknown` and zero must have distinct encodings (R-SRC, missing ≠ 0).
  - The schema version lives in the envelope (R-016 I3).
- **Owner, writers, readers.** Owner: a schema registry, one per schema family. Writers: all producers, through one encoder library per language. Readers: every consumer, plus hashing (class 2B).
- **Failure cases.**
  - Partial write: a truncated object that still parses. Length-prefixed framing plus a digest is needed.
  - Crash or restart: no in-place rewrite; write-once into the CAS.
  - Races: concurrent writers to one path. Content addressing makes writes idempotent.
  - Missing data: encoding collapse of absent and 0.
  - Reused IDs: a schema version number reused for different semantics.
  - Stale versions: an old reader fed new bytes must reject them (E3, R-016 X12).
  - Cross-platform: float printing (shortest round-trip formats differ in exponent syntax between languages; DEDUCED, to test in Z2); locale decimal separator; endianness; hash-map iteration order; line endings.
- **Acceptance (proposed).**
  - Golden canonical fixtures per schema version are byte-identical across ≥ 2 independent implementations (or languages).
  - Round-trip of ≥ 1e6 generated values including edge cases (−0, NaN, subnormal, ±(2^53 ± 1), int64 extremes, empty containers, non-ASCII strings): 100 % byte-identical.
  - 100 % rejection of non-canonical variants: reordered keys, non-shortest integers, indefinite length, duplicate keys, trailing bytes, forbidden −0 or NaN.
  - A reader of version N rejects an unknown major version 100 % of the time.

### 4.5 Class 5: Published artifact integrity
- **Invariant.**
  - A release is an immutable, complete set named by a release-manifest digest. Every object verifies against that manifest.
  - Readers see either the whole old release or the whole new one, never a mix.
  - Release metadata versions are monotonic (no rollback). Freshness can be checked (detects freeze).
  - A combination of metadata that never existed together is rejected (mix-and-match).
  - These threat terms come from TUF [U1]. Signing and key management are candidates, not decisions.
- **Owner, writers, readers.**
  - Owner: a single release manager, the only writer of the release pointer.
  - Compile workers write only write-once CAS blobs.
  - Readers: clients, mirrors, R-022 sharing.
- **Identity vs tolerance.** E-bytes for every object against its manifest digest. Tolerance has no role here.
- **Failure cases.**
  - Partial upload.
  - Crash between blob write and pointer switch.
  - Two concurrent release writers (lost update).
  - The pointer flipped before mirrors or the CDN hold every blob (DEDUCED: eventual consistency). Result: 404s or old blobs.
  - A client cache holding tile N next to neighbour N+1 (E3 seam mixing). The client must pin a release ID per session or per dependency set.
  - A mirror serving an old manifest (freeze); rollback to an older version.
  - Mutable tags reused (OCI tags are mutable pointers per R-016 E-3); only digests are trusted.
  - Missing objects; hash-algorithm agility.
  - Cross-platform: path case sensitivity and Unicode filename normalization on different OSes, and tools converting line endings. DEDUCED
- **Acceptance (proposed).**
  - Kill the publisher at random points in ≥ 1,000 trials, using only processes we started (R-016 X8). The pointer always names a complete, verified release (100 %).
  - A concurrent-reader fuzz gives 0 mixed-release reads.
  - Every manifest entry is fetched and digest-verified before the pointer switches.
  - 100 % rejection of these fixtures: mix-and-match, rollback (lower version), expired freshness (if adopted), and a single bit flip in any object.

### 4.6 Class 6: Compiler rebuilds
- **Invariant.**
  - Given a frozen manifest M (including frozen observations and the registry state), a compiler identity C, parameters P and schema S, the *protected* outputs are E-bytes equal across clean, cached and incremental rebuilds and across all *permitted* execution profiles.
  - C covers the code digest, dependency lock digests, toolchain, flags, libm and the permitted profile list.
  - Outputs that are not protected follow their own class contract. The analogue is the published reproducible-builds definition [RB1]: bit-by-bit identical "specified artifacts".
- **Regeneration scope (W2-B-04).**
  - This contract covers rebuilding *from* M. It does not regenerate upstream products that are not reproducible: class 7 observations and accepted float producers.
  - Those enter M frozen. The contract lists which upstream products are regenerable under it (deterministic ingest and parse) and which are not.
- **Owner, writers, readers.** Owner: the WS16 build system. Writers: workers write results to the CAS, and the coordinator ledger records action results. Readers: the release manager and QA.
- **Failure cases.**
  - Undeclared inputs (environment, locale, time, host, network, RNG) cause wrong cache hits [Bazel via R-016].
  - The incremental graph misses halo edges, leaving stale tiles (E4).
  - The RE API may run an action more than once [via R-016]. With nondeterminism this yields two results for one key: compare digests and fail; never last-writer-wins.
  - Partial action-result write: write to a temp file, verify the digest, then rename.
  - Crash or restart: the resumed build must equal a clean one.
  - Stale versions: a code change left out of the key (E3 PLANS_FORMAT).
  - Cross-platform: SIMD dispatch (BNE E2); contraction defaults [T1, N2]; Vulkan rearrangement [V1]; measured-only HIP libm [H1]; x87; AMD contraction and denormal defaults unverified [H1 silent].
- **Acceptance (proposed)**, restating R-016 X1–X3, X6, X7 and X11 with corrected wording:
  - The release-manifest digest is equal for clean, cached and incremental builds in 100 % of ≥ 20 edit scenarios.
  - Protected outputs show 0 differing bytes across threads {1, 2, 4, 8, 16} × 10 repeats, 20 input permutations, randomized hash seeds, and ≥ 2 permitted profiles.
  - Dual execution on a pre-fixed sample gives 0 mismatches for protected classes.
  - An undeclared-input canary fails closed.
  - Fail-first: a contraction-fast build of a float-sensitive fixture must differ. Otherwise that fixture is marked insensitive.

### 4.7 Class 7: CV inference
This class carries the required investigation of frozen observations. Scope: segmentation, detection and classification from imagery, street-level imagery or lidar, and any learned scorer.

- **Invariant.**
  - (a) Inference is **not** promised to be rebuild-reproducible across releases, platforms or devices [P2].
  - (b) Every output accepted for use is an immutable **observation** O. Its record includes:
    - observation ID = H(canonical record), and the payload digest
    - input digests, plus licence references for those inputs
    - model identity: weights digest, architecture/code digest, pre- and post-processing parameters (tiling, stride, resampling, score thresholds)
    - runtime identity: framework and kernel library versions, determinism flags
    - device class (vendor, model, driver) and precision mode
    - seeds and batch policy
    - the digest of the acceptance evidence and the reference-set version
    - lifecycle state
  - (c) The compile consumes observations only by digest through M. The compile never invokes a model.
  - (d) A re-run creates a new observation. Nothing is overwritten; supersession is an explicit lineage event (class 2 rules).
  - (e) Promotion from `candidate` to `accepted` is gated by a P-STAT quality oracle on a versioned reference set. This check is separate from the downstream consumption check (R-016b Y10, K-14).
- **Thresholds and frozen bytes (DEDUCED).**
  - Freeze both raw scores and derived labels.
  - Re-thresholding frozen bytes downstream is deterministic, provided the parse is canonical and the comparison exact (G1 on frozen inputs).
  - Re-*inferring* and then thresholding is not deterministic.
- **Alternatives compared** (candidates, not chosen):
  - F1 freeze outputs as observations
  - F2 deterministic inference within one execution class (P-EXACT-CLASS). Fragile to driver, runtime and commit changes per [P2], and slower [P2].
  - F3 a CPU-only reference inference: release-specific per [P2], and slow (HYPOTHESIS)
  - F4 regenerate and accept within a quality tolerance. Violates class 1 unless an insensitivity proof exists.
  - F5 F1 plus a scheduled re-run drift audit
  - Evaluation criteria: storage cost; audit completeness; licence of stored derived data (route to R-014b, unresolved); drift-detection power; cost of a model upgrade.
- **Owner, writers, readers.**
  - Owner: one observation-store owner (WS02 or a CV workstream; unresolved).
  - Writers: inference runners, append-only and only in the `candidate` state. A single promoter performs state transitions.
  - Readers: the compile, via M.
- **Failure cases.**
  - Partial write: a record committed before its payload. The record may commit only after the payload digest is verified.
  - Crash mid-batch: a partial set. Make each item atomic, or make the whole batch atomic through a batch manifest.
  - Restarts: two observations for the same inputs and model, possibly with different payloads. Keep both, and promote one by a declared rule.
  - Races: two promoters.
  - Reused IDs: imagery re-issued under the same filename with different bytes. Inputs are identified by digest only.
  - Missing data: no imagery must yield `not observed`, not "no object" (R-SRC).
  - Stale versions: a superseded model with promoted observations still in use. Allowed, but visible in provenance.
  - Reference-set leakage (training/evaluation overlap) invalidates the quality oracle.
  - Cross-device: CPU, AMD and NVIDIA outputs differ [P2 for CPU vs GPU]; nondeterministic atomics [N2 for CUDA; AMD unverified].
- **Acceptance (proposed).**
  - (i) 100 % of promoted observations have all record fields. A validator rejects fixtures missing any single field.
  - (ii) 100 % of overwrite attempts are rejected.
  - (iii) A compile from frozen observations is byte-identical on ≥ 2 CPU configurations, with the inference runtime *absent* from the sandbox.
  - (iv) A P-STAT threshold, set before the run, on a versioned reference set: per-class precision and recall with confidence intervals.
  - (v) Report only: same-configuration repeat disagreement rate (N = 5) and CPU vs AMD-GPU disagreement rate.
  - (vi) Supersede only when drift criteria, pre-registered before the audit, are met.

### 4.8 Class 8: Numerical experiments
Scope: research experiments, benchmarks, calibrations and solver studies.

- **Invariant.** A result is reproducible if a re-run from its frozen experiment record reproduces it. The record includes:
  - fixture digests, seeds, method and code digests, parameters
  - platform and profile, machine load
  - analysis-script digest
  - criteria with a timestamp predating the results
- What "reproduced" means:
  - **exact** for exact-class observables (disagreement counts, digests)
  - **within the pre-declared uncertainty** against a declared reference for statistical observables (timings, rates)
- Exact summation alone does not reproduce a solver or an experiment (W2-B-04, K-15). Solvers need a fixed iteration count, or residual stopping recorded as a discrete decision (R-016b sec. 6).
- **Owner, writers, readers.** Owner: the WS20 or experiment author. Writers: the experiment runner, append-only under `experiments/<id>/`. Readers: reviewers.
- **Failure cases.**
  - Thresholds changed after the fact (forbidden).
  - Seed not recorded; fixture edited in place; partial runs reported as complete.
  - Crash: partial results must be marked.
  - Timing contaminated by load: record load, use `nice`, run one timing benchmark at a time (AGENTS rule 13).
  - Reused experiment IDs; stale code.
  - A non-independent oracle, for example a candidate's own predicate (W2-B-05).
  - Generalizing from one machine: finite tests do not certify a platform class (W2-B-04/06).
- **Acceptance (proposed).**
  - A re-run by a different agent from the record reproduces exact-class outputs 100 % and statistical outputs within the declared interval.
  - The record validator rejects records missing a seed, a fixture digest or a criteria timestamp.
  - A deliberately invalid fixture is detected (greenfield fail-first).

### 4.9 Class 9: Derived geometry
Scope: LOD, simplification, clipped delivery tiles, meshes derived from canonical data.

- **Invariant.**
  - Each product is a function of canonical inputs and declared derivation parameters.
  - Boundary vertices are copied from the canonical shared boundaries (E-bytes).
  - Per-product validity is declared: manifold or watertight as declared, no self-intersection, valid topology.
  - Fidelity is a metric, for example Hausdorff distance ≤ δ against canonical, measured by an independent oracle rather than the simplifier's own error estimate.
  - Exact pipelines: P-EXACT-ANY. Others: P-BOUNDED (T-object).
  - P-BOUNDED products never feed back into canonical data (INV-G2), into IDs, or into class 1.
- **Owner, writers, readers.** Owner: the derivation stage (the WS16/WS18 boundary). Writers: derivation jobs. Readers: clients and adapters.
- **Failure cases.**
  - Greedy collapse order; LOD-transition cracks; T-junctions; slivers from clipping.
  - Partial tile write.
  - A stale derived tile left behind after a canonical change (dependency missing from the key).
  - Holes vs explicit no-data.
  - Cross-platform float clipping; GPU mesh processing.
- **Acceptance (proposed).**
  - 100 % validity by an independent validator.
  - Hausdorff ≤ δ per product, declared before the run.
  - 100 % of boundary vertices byte-equal to canonical; 0 cross-LOD cracks.
  - For exact-claim pipelines: byte-identical across permutations, threads and profiles.

### 4.10 Class 10: GPU texture processing
Scope: baking, resampling, mip generation, colour conversion, block compression.

- **Invariant.**
  - **(a) Seam texels**, and texels feeding decisions or shared across tiles: generated from canonical data by a deterministic sampler. The sampler declares its colour space (linear vs sRGB), filter kernel, border/halo rule, mip rule and global texel-grid alignment (E4). They must be P-EXACT-ANY (a CPU reference or certified path) or P-FROZEN.
  - **(b) Interior texels:** P-BOUNDED/P-PERC per device class against a CPU reference, never identity. Outputs are content-addressed by the bytes actually produced, with the device class recorded. The device class goes into the key only for P-EXACT-CLASS.
- **Basis.**
  - Hardware sampling precision is device-limited (subTexelPrecisionBits, mipmapPrecisionBits); LOD may be approximated; depth compare may be implementation-dependent [V2]. PUBLISHED
  - Shader float operations may be rearranged unless NoContraction [V1]. PUBLISHED
  - Therefore hardware samplers must not produce (a) unless frozen. DEDUCED
  - Block-compression encoder determinism across threads and versions: insufficient evidence. Pin the encoder and parameters in the key, and measure run-to-run (HYPOTHESIS that some encoders vary).
- **Owner, writers, readers.** Owner: the texture pipeline (WS12/WS18). Writers: bake jobs. Readers: clients.
- **Failure cases.**
  - Filtering in a non-linear space [V2]; premultiplied vs straight alpha.
  - Mips crossing tile borders without a halo.
  - Partial atlas write; a stale texture referencing old UVs.
  - AMD, NVIDIA and CPU differences in filtering and denormals.
  - Driver updates changing shader compilation (HYPOTHESIS, R-016).
  - Float atomics in bake accumulation [N2 for CUDA; AMD unverified].
  - Compression blocks straddling tile edges.
- **Acceptance (proposed).**
  - Seam texels byte-equal across neighbours and across ≥ 3 partitions (100 %).
  - Interior error vs the CPU reference within per-device-class thresholds declared in advance.
  - 20 runs on the same device: report differences, and require 0 if P-EXACT-CLASS is claimed.
  - Colour-space metadata present 100 %; mislabelled fixtures rejected.
  - Fail-first: a hardware-sampler path on the seam fixture must differ from the CPU reference on ≥ 1 configuration, or the fixture is marked insensitive.

### 4.11 Class 11: Client rendering
- **Invariant.**
  - Client rendering never writes authoritative state (INV-G2).
  - Displayed quality is bounded per (camera envelope, device class, scene set) by declared observables, each measured against a double-precision reference:
    - screen-space or world-space vertex error
    - temporal stability (jitter under motion)
    - seam and crack limits
    - depth-fighting rate
  - There is no cross-device bit identity. Offline bakes are classes 9 and 10, not this class.
- **Corrections.** R-015's float32 and RTE figures become hypotheses per named algorithm, input range, camera transform and metric (W2-B-01/06, K-04, K-08).
- **Owner, writers, readers.** Owner: WS18. Writers: none for authoritative data; client caches only. Readers: users and adapters.
- **Failure cases.**
  - Mixed-release tiles in the cache (class 5).
  - Rebase jumps; float32 range and precision loss far from the origin.
  - Device FP and driver differences.
  - A partial download rendered as zero height instead of explicit no-data.
  - Stale caches; mutable tile URLs (use digests).
- **Acceptance (proposed).**
  - The authoritative hash is unchanged across client runs (100 %).
  - No client write path exists: static check, and runtime attempts are rejected.
  - Per scene and per tested device class: screen-space error ≤ declared pixels, jitter ≤ declared threshold, 0 seam-crack pixels above threshold.
  - A mixed-release fixture is rejected.

## 5. Comparative evaluation

### 5.1 Corrections folded in (R-015, R-016, R-016b not edited)
| # | Where | Error or overreach | Correction | Basis |
|---|---|---|---|---|
| K-01 | R-016b §1.1, §5.5 | Four conditions stated as "only if" | Sufficient, not necessary. Canonical equivalence replaces bit-identical raw inputs; G2/G3 are alternatives | W2-B-04 |
| K-02 | R-016b §1.5, §9.4 | "incircle 192, insphere 192–256 at any useful absolute quantum" | Holds only for the bounded quantum range: at 1 nm, incircle needs 221 and insphere 278 signed bits. R-016b's per-predicate formulas match W2-B; the slogans do not | W2-B-03; sec. 5.2 LOCAL-MEASURED |
| K-03 | R-016b §5.1 | 2^-17 m called "the finest" int128 orient3d quantum | Finest dyadic quantum *certified by the sum-of-terms bound and this evaluation*, under the strict endpoint. Not optimal across evaluation forms (sec. 5.2) | W2-B-03; DEDUCED |
| K-04 | R-015 §1.3, §5.1 | Float32 "1 mm within about 8 km"; 65.5 km → 7.8e-3; 131 km → 1.56e-2 | Spacing < 1 mm holds just below 16,384 m. 65,500 m → 3.90625 mm; 131,000 m → 7.8125 mm. The jumps to 7.8125 mm and 15.625 mm happen at 65,536 m and 131,072 m | W2-B-01; LOCAL-MEASURED |
| K-05 | R-015 §5.1 | int64 at 1 nm "±9.2e9 km" | ±9.22e6 km, a factor of 1,000 smaller | W2-B-01; LOCAL-MEASURED |
| K-06 | R-015 §5.1 | Summation rows given as sum errors | They are mean-level bounds. The raw-sum bound γ_{n−1}Σ\|x\| is about 710 m at n = 1e6 (sequential) and 0.014 m (balanced tree), at \|x\| = 6.4e6 m | W2-B-01; LOCAL-MEASURED |
| K-07 | R-015 §5.1 | B4 "confirms the root cause was a planar approximation" | *Consistent with* tangent-plane drop (0.313922 / 7.848049 / 196.200260 m exact spherical). Causation unverified | W2-B-02; LOCAL-MEASURED |
| K-08 | R-015 X7, §6.11 | RTE ≤ 1.5 cm universal threshold | A hypothesis tied to one 2008 description; needs named algorithm, range, transform and metric | W2-B-01/06 |
| K-09 | R-015 X1 | q/2 integer acceptance; 50 km exclusion around Earth's centre | Componentwise against exact rounding, or an explicit conversion allowance (binary64 at 6.4e6 m rounds by up to 4.66e-10 m before quantization). The 50 km exclusion does not follow from [R19 there] | W2-B-01 |
| K-10 | R-015 §5.3 C3 | "Exact predicates with 128-bit intermediates" equated with bit-identical storage | Only orient2d/orient3d at q ≥ 2^-17 m (strict, ±2^23 m). Exact predicates and storage reproducibility are separate contracts (classes 1 and 4) | W2-B-03; R-016b §5.1 |
| K-11 | R-015 X3, X4 | Nesting checked with the candidate's own predicate; 1e-9 area threshold | Use an independent oracle and explicit face/vertex/pole/pentagon fixtures. Outer covers can fail 1e-9 by granularity | W2-B-05 |
| K-12 | R-016b §1.7, §5.2 | "Real data puts probability mass exactly on boundaries" | Representability is shown; mass is unmeasured (Y3). DEM posts on tile edges depend on the tiling design | W2-B-06 |
| K-13 | R-016b §1.4, §5.3 | "Only IEEE basic operations can be used to certify" | Any validated operation set with guaranteed enclosures, including certified transcendental implementations. Bounds must cover rounding mode, denormals, overflow and contraction | W2-B-04 |
| K-14 | R-016b §1.6 | Bit-reproducible "if order fixed and contraction off" | Also needed: rounding mode, FTZ/DAZ, no extended precision, no compiler or driver rearrangement ([V1] permits it unless NoContraction) | [V1]; DEDUCED |
| K-15 | R-016b §5.4 | L0–L4 used as exclusive levels | Reusable properties combined per class contract | W2-B-04 |
| K-16 | R-016b Y10 | Tests consumption of a freeze as if it accepted inference | Separate inference acceptance (sec. 4.7 iv) | W2-B-04 |
| K-17 | R-016b §4.3, S4 | Snap rounding on the input set listed as removing flips | Removes order sensitivity only. Flips when set coordinates cross a snap boundary | W2-B-04 |
| K-18 | R-016 I1, Ex.sum 4 | "Same bytes or declared-tolerance equal"; GPU re-quantize | Not an identity; re-quantizing re-introduces flips | R-016b #1, #7; W2-B-04 |
| K-19 | R-016 I5; R-016b S6 | Matching and ID mixed | Split into feature ID, action key and blob digest; matching is class 1 or 7 | W2-B-04 |
| K-20 | R-016 I4/X8 | Release integrity only partial | Class 5 contract | W2-B-04 |
| K-21 | R-016b Y7; R-016 §3.3 | AMD target, CUDA evidence | HIP bounds are measured over ranges, not guaranteed [H1]. AMD contraction and denormal defaults unverified | W2-B-06; [H1] |
| K-22 | R-016b §6, R4 | Stable snap-rounding idempotence relied on | Secondary account only. Obtain candidate-specific guarantees before relying on repeated snapping | W2-B-06 |

### 5.2 Predicate bit widths, rechecked (LOCAL-MEASURED arithmetic, DEDUCED bounds)
Method, as in W2-B-03: |coordinate| < 2^m quanta, D = 2^(m+1) for differences. Upper bounds:
- orient2d: 2D²
- orient3d: 6D³
- origin-side: 6·2^(3m)
- incircle (lifted, two squares): 12D⁴
- insphere (three squares): 72D⁵

Signed width = bitlength(bound − 1) + 1.

| Quantum at ±2^23 m | m strict | o2d | o3d | side | incircle | insphere | m inclusive | o3d / incircle / insphere (inclusive) |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| 1 mm | 33 | 70 | 106 | 103 | 141 | 178 | 33 | same |
| 0.1 mm | 37 | 78 | 118 | 115 | 157 | 198 | 37 | same |
| 2^-14 m | 37 | 78 | 118 | 115 | 157 | 198 | 38 | 121 / 161 / 203 |
| 2^-17 m | 40 | 84 | 127 | 124 | 169 | 213 | 41 | 130 / 173 / 218 |
| 1 µm | 43 | 90 | 136 | 133 | 181 | 228 | 43 | same |
| 1 nm | 53 | 110 | 166 | 163 | 221 | 278 | 53 | same |

- The W2-B-03 strict-convention columns are reproduced exactly.
- Witnesses, checked with exact integers:
  - incircle 2K⁴ → 162 signed bits, and insphere 2K⁵ → 202, at K = 2^40 − 1. So int128 is insufficient for incircle and int192 insufficient for insphere at 2^-17 m.
  - At 1 µm, a regular-tetrahedron orient3d with K just below 2^23·10^6 gives 16K³ → 134 bits, so int128 is insufficient.
  - The 1 mm insphere witness needs 167 bits.
- Maximum strict m per width (o2d / o3d / side / incircle / insphere):
  - int64: 30 / 19 / 20 / 13 / 10
  - int128: 62 / 40 / 41 / 29 / 23
  - int192: 94 / 61 / 62 / 45 / 35
  - int256: 126 / 83 / 84 / 61 / 48
- **Endpoint (new, DEDUCED).** m changes between conventions only for dyadic quanta, because only then does ±2^23 m land exactly on a power of two in quanta. If the inclusive convention is chosen, the 2^-17 m int128 orient3d claim fails *by the sum-of-terms bound*. Two remedies:
  - Hadamard: with |x| ≤ 2^40 quanta, every difference satisfies |d| ≤ 2^41, so |det| ≤ ∏‖rowᵢ‖ ≤ (√3·2^41)³ ≈ 2^125.38, which fits 127 signed bits. At 2^-18 m the same bound gives 2^128.38, which does not fit, so 2^-17 m stays the finest dyadic quantum under this form too.
  - Two's-complement wrapping arithmetic is exact modulo 2^w. So if the final value provably fits, intermediate wrap is harmless. This needs unsigned/wrapping types, because signed overflow is UB in C/C++.
  - This is an evaluation-form argument (W2-B-03 "optimality across evaluation forms"). It must be verified by Z1 before anyone relies on it.
- These widths apply only to exact integer evaluation of the expanded determinant. Double-based adaptive predicates [S1] have different constraints (no overflow or underflow, no extended precision). Neither is selected.

### 5.3 Mechanism × class matrix (DEDUCED)
| Class | Equivalence for identity | Acceptance oracle | Guarantee mechanism candidates | Freeze allowed? |
|---|---|---|---|---|
| 1 Decisions | E-decision | exact rational oracle | G1, G2, G3; tie rule; canonical order | as input (G4) |
| 2 Identities | E-bytes of ID | lineage resolvability; R-002 quality (P-STAT) | registry + append-only lineage | registry state is a manifest input |
| 3 Interfaces | E-bytes (positions) | continuity metrics (P-BOUNDED) | single owner, by reference | yes |
| 4 Serialization | E-bytes | golden fixtures, rejection set | deterministic CBOR / JCS / fixed binary | n/a |
| 5 Release | E-bytes vs manifest | kill/fuzz/rollback fixtures | write-once CAS + atomic pointer; TUF-like metadata | release is itself frozen |
| 6 Rebuild | E-bytes (protected) | clean = incremental = cached | hermetic key, dual execution | upstream only |
| 7 CV | E-bytes of observation | P-STAT reference set | F1/F5 | **required** for downstream use |
| 8 Experiments | E-bytes (exact observables) | declared CI | frozen record | record frozen |
| 9 Derived geometry | E-bytes if exact | validity + Hausdorff | exact pipeline or T-object | optional |
| 10 Texture | E-bytes for seams only | per-device metrics | CPU-reference sampler | seams if GPU |
| 11 Rendering | none (no identity) | P-PERC / screen-space | adapter RTE/RTC (hypotheses) | n/a |

Evaluation criteria for choosing mechanisms later:
- correctness over the full declared domain, including endpoints
- an independent oracle exists
- cost (Y11/Z1)
- maturity and licence (R-014)
- AMD/NVIDIA/CPU coverage
- failure visibility: fail-closed vs silent

## 6. Failure modes and limitations
- Many class obligations rest on ownership decisions that are still open: the quantization and tie-key owner, the identity registry owner, the observation-store owner. Contracts are unenforceable until each has one owner.
- Freezing (class 7) trades rebuild equality for stability. It shifts risk to storage, licence (derived data from imagery; R-014b) and drift auditing.
- Insensitivity proofs (taint exception b) can be falsified by tests but not certified by finite tests (W2-B-04).
- GPU evidence is documentation only. AMD contraction, denormal and atomics behaviour is unverified [H1 silent]. Nothing was measured on the RDNA3 host.
- Web sources were read through a summariser; quotations need primary re-check. [V2] was read only partially.
- The sec. 5.2 bounds are sufficient, not tight. The endpoint/Hadamard argument is unreviewed.
- Single-family caveat: this report is Claude-family. A non-Claude review (W2-B style) of sec. 4 and sec. 5.2 is needed before use.

## 7. Cross-system dependencies
| Contract | Depends on | Ownership conflict (unresolved, one owner required) |
|---|---|---|
| 1 | WS15 quantum, frame, index predicate; R-001 representation | WS15 vs WS16: quantization and tie keys |
| 2 | R-002 matching; class 4 encoding; class 7 when ML matching is used | registry vs corrections layer vs manifest (R-002) |
| 3 | WS15 INV-G6; WS03–07 interface types; class 5 | boundary owner per interface type |
| 4 | WS17 storage; WS19 interop formats | schema registry owner |
| 5 | R-017/R-024 hosting; R-022 sharing | release manager vs storage |
| 6 | all compile stages; T-010 methodology | WS16 vs WS20 for CI |
| 7 | R-014b licensing; R-027 street-level CV; WS02 | observation store: WS02 vs a CV workstream |
| 8 | T-010, WS20 | – |
| 9 | WS18, R-025 | WS16 vs WS18 |
| 10 | WS12, WS18, R-025 | WS12 vs WS18 |
| 11 | WS18, WS19 adapters | – |

## 8. Recommended experiments and acceptance criteria (proposed only; NOT run; need methodology review per T-010 and coordinator authorisation)
All are CPU-only, use own code with the standard library, need no download or install, use < 2 GB, run under `nice`, and run one at a time.
- **Z1 Width and endpoint witness test** (extends R-016b Y1). Exact-integer orient2d, orient3d, origin-side, incircle and insphere at the sec. 5.2 m values, for strict and inclusive endpoints, in sum-of-terms and Hadamard-plus-wrapping forms. Oracle: Python big integers, kept separate from the candidate code path.
  - Accept: 0 sign disagreements in ≥ 1e7 cases including the explicit witnesses.
  - Fail-first: an undersized width fails on its explicit witness. If it does not, the verdict is BLOCKED.
- **Z2 Canonical serialization fixtures.** Two independent encoders (e.g. two languages already present on the host; read-only check that they exist first) for one candidate canonical form.
  - Accept: byte-identical golden fixtures, 100 % rejection of the sec. 4.4 non-canonical set, and recorded float-text differences.
- **Z3 Tolerance non-transitivity and certified-margin demo.** Show A_T chaining (0, 0.75T, 1.5T) and a flip at a boundary under a float stage. Then show 0 flips with a G3 filter plus exact fallback.
  - Accept: flip shown (fail-first); 0 flips afterwards.
- **Z4 Atomic release kill test** (class 5). Run ≥ 1,000 random kills of our own publisher process in the scratchpad, plus concurrent readers.
  - Accept: per sec. 4.5.
- **Z5 Identity lifecycle crash injection** (class 2). Run ≥ 1e6 synthetic events.
  - Accept: per sec. 4.2.
- **Z6 Contract taint audit** (R-016b Y12, generalized to sec. 4.0). Use a fixture graph containing forbidden edges.
  - Accept: 100 % flagged, 0 false passes.
- **Z7 Freeze plumbing with a stand-in "inference".** A deterministic toy scorer with injected order-dependent float reduction across threads.
  - Accept: the toy differs across runs (fail-first); downstream compile from the frozen observation is byte-identical on ≥ 2 CPU profiles with the scorer absent; the record validator rejects each missing field.
  - Real-model repeatability on CPU and AMD GPU is deferred until install is authorised.
- **Z8 Float32 and binary64 spacing table, exhaustive per binade** (K-04/K-05 regression).
  - Accept: matches sec. 5.1 values exactly.

## 9. Recommendations supported by evidence (not decisions)
1. Adopt the contract-record fields and the equivalence/acceptance separation (sec. 4.0) as the template for every subsystem contract. Basis: W2-B-04 plus the non-transitivity witness (DEDUCED).
2. Treat CV and other non-reproducible producers as frozen, versioned observations, with separate promotion and drift checks. Basis: [P2] PUBLISHED plus sec. 4.7 DEDUCED. Choosing between F1 and F5 needs an R-014b licence input.
3. Do not use hardware texture sampling or vendor libm for seam texels or any decision input unless the output is frozen. Basis: [V1, V2, H1, N2].
4. Use the sec. 5.2 table, not R-016b's slogans, for any width discussion. Decide the endpoint convention explicitly. **Insufficient evidence to choose** a quantum or an arithmetic mechanism.
5. Run Z1, Z3, Z6 and Z8 first after methodology review. They are the cheapest and most informative.
6. Assign the single owners listed in sec. 7 before any contract becomes normative.

Insufficient evidence for: any serialization format, signing scheme, GPU determinism on AMD, encoder determinism, ML runtime determinism beyond [P2].

## 10. Unresolved questions
- Endpoint convention for the canonical domain: strict or inclusive ±2^23 m, or another range. Is near-centre coverage required (W2-B-01)?
- Single owners for quantization and ties, the identity registry, the observation store and each interface type.
- Licence status of stored CV-derived observations (R-014b).
- Which outputs are "protected" in class 6, by product list.
- AMD ROCm/HIP and Vulkan contraction, denormal and atomic-order defaults on the RDNA3 host.
- Whether any candidate block-compression encoder is deterministic across threads and versions.
- Unicode normalization policy for canonical strings.

## 11. Primary-source references (accessed 2026-12-03 via summarising fetch)
- [J1] RFC 8785, JSON Canonicalization Scheme: https://www.rfc-editor.org/rfc/rfc8785 (IETF Trust; Informational)
- [J2] RFC 8949 §4.2: https://www.rfc-editor.org/rfc/rfc8949#section-4.2 (first 100k of 184k characters read)
- [U1] TUF specification 1.0.37: https://theupdateframework.github.io/specification/latest/ (licence not checked)
- [P2] PyTorch 2.15 Reproducibility: https://docs.pytorch.org/docs/2.15/notes/randomness.html (reached via redirect from pytorch.org)
- [RB1] https://reproducible-builds.org/docs/definition/
- [H1] HIP 7.17.0 math API: https://rocm.docs.amd.com/projects/HIP/en/latest/reference/math_api.html
- [V1] https://raw.githubusercontent.com/KhronosGroup/Vulkan-Docs/main/appendices/spirvenv.adoc (characters 200k–245k for the precision section)
- [V2] https://raw.githubusercontent.com/KhronosGroup/Vulkan-Docs/main/chapters/textures.adoc (first 100k of 156k characters; spec CC-BY-4.0 per the fetch)
- Via earlier reports, not re-verified: [N1, N2, T1, S1, C1, G1, R4, R5, E1, B1, F1] (R-016b sec. 11); Bazel, RE API, OCI (R-016 sec. 11); GERS and OSM IDs (R-002).
- Project: reviews/W2-B-verdict.md; research/reports/R-015, R-016, R-016b, R-023 §6–7, R-002; requirements/traceability.md (E2–E5, D3); TASKS.md wave-2 rows. Scratchpad arithmetic: bits16c.py (not retained as evidence beyond the sec. 5.1/5.2 numbers).
- Failed or unused: pytorch.org (301 redirect, resolved); CUBLAS_WORKSPACE_CONFIG not on [P2]; Vulkan spirvenv characters 100k–200k contained no precision text.
