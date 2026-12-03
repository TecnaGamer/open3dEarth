# RESEARCH REPORT: Determinism review: integer range and resolution, tolerance contracts for discrete decisions, and snap-boundary flips

- Task: R-016b (review and extension of R-016 sec. 9.1 and sec. 10)   Workstream: WS16 (touches WS15, WS01, WS02, WS18, WS20)   Author model: claude-opus-5-5 (Opus)   Date: 2026-12-03
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION
- Scope: documentation research plus a small bit-budget calculation in the scratchpad (`python3 -I`, no network, no third-party code). LOCAL-MEASURED here means only that arithmetic. Nothing was installed, downloaded or benchmarked, and no other machine was contacted. Web pages were read through a summarising fetch tool, so check quoted wording against the primary page before using it in a decision.
- Status: review and analysis only. **No technology, representation, quantum or architecture is chosen.** All values below are candidates (AGENTS.md rule 5).
- Independence: R-015 is related here only through reading its report. I re-derived its numbers instead of reusing them (sec. 5.1). Sources that R-015 and R-016 also cite (Shewchuk, NVIDIA FP guide) do not count as independent confirmation (rule 4).

## 1. Executive summary
1. A discrete decision (snap, cell, owner, topology, ID) gives the same result on every platform only if four conditions all hold. **(i)** Its inputs are bit-identical. **(ii)** It is evaluated exactly or certified. **(iii)** Exact ties are broken by a rule that uses only canonical data. **(iv)** The algorithm around it is order-independent, or runs in a canonical order. R-016's B1–B4 each address at most two of these four. DEDUCED (sec. 5.2)
2. No input tolerance, however small, guarantees equal discrete outputs. On a connected input space, any non-constant discrete function has points arbitrarily close together that get different outputs. Lamport's Buridan's Principle is the published time-domain form of this argument. DEDUCED / PUBLISHED [B1]
3. Tolerance-equality is not transitive, so it cannot serve as identity or as a content-address key. "Same bytes **or** tolerance-equal" (R-016 I1) has to be split into separate contract levels per product. DEDUCED
4. R-016 contains one substantive error. "GPU result verified within tolerance and **re-quantised** before it becomes canonical" brings the boundary flips back, because re-quantisation is itself a discrete decision. A defensible variant is a certified filter with an exact CPU fallback (sec. 4.3). CUDA's own math-function error bounds are "not guaranteed" [N2], so only IEEE basic operations can be used to certify. DEDUCED / PUBLISHED
5. Integer bit budget, computed with crude upper bounds: absolute ECEF at ±2^23 m with a dyadic quantum q between 2^-17 m (7.6 µm) and 1 mm fits int64 storage (37–40 magnitude bits at 7.6–100 µm), and fits **int128 for orient2d/orient3d**. At q = 1 µm, orient3d needs more than 128 bits. incircle needs 192 bits and insphere 192–256 bits at any useful absolute quantum. R-015's "exact predicates with 128-bit intermediates" therefore holds only for orientation predicates at q ≳ 7.6 µm. LOCAL-MEASURED arithmetic / DEDUCED
6. Integers are not strictly required. Exact predicates work on doubles (Shewchuk, CGAL Epick, S2) [S1, C1, G1]. IEEE basic operations are bit-reproducible if the evaluation order is fixed and FMA contraction is off [N1, N2]. The hazards are toolchain defaults: GCC contracts by default outside ISO C [T1], and CUDA allows contraction by default [N2]. DEDUCED / PUBLISHED
7. Real data puts **probability mass exactly on decision boundaries**. Examples: OSM 1e-7° coordinates land exactly on geographic-quadtree boundaries for levels ≤ 10, and raster posts sit on tile edges. Explicit tie rules are therefore mandatory, not a corner case. LOCAL-MEASURED arithmetic / DEDUCED
8. Sec. 5.4 proposes contract levels L0–L4 and assigns them per subsystem, with failure modes. Sec. 8 sets out 12 experiments (Y1–Y12) with acceptance criteria fixed in advance. Recommendation: insufficient evidence to choose any library or quantum.

## 2. Requirements and problem IDs
- R-DET: reproducibility contract per subsystem; authoritative decisions independent of order, threads and time. E2: BNE ARM vs x86 36/116 plans differ by ~1e-12 m (max 9e-7 m); dict order equals thread timing; rounded vs exact keys (BNE-reported, UNVERIFIED). E3: identity and cache keys. E4: seams independent of partition and origin. D3: frozen inputs.
- R-016 invariants I1 (bytes or tolerance) and I5 (identity stability). R-015 INV-G3 (one cell per point, explicit tie rule), INV-G4 (bitwise shared seam vertices) and INV-G5 (ID stability).
- Questions assigned: Q1 integer range and resolution; Q2 what tolerance can mean for discrete decisions; Q3 snap-boundary flips and how to remove or bound them; plus an audit of R-016's claims.

## 3. Existing research and implementations (verified this session unless marked)
**Exact and filtered predicates**
- [S1] Shewchuk, adaptive-precision FP expansions and robust orient/incircle predicates, DCG 18:305–363 (1997). The code is public domain. It "will not work correctly" with extended-precision registers unless the FPU is set to round to double. "The sign of a small determinant can typically be determined quickly unless the determinant is close to zero." No overflow/underflow statement on the page. PUBLISHED
- [C1] CGAL Kernel manual. Epick "provides exact geometric predicates, but geometric constructions may be inexact". Epeck adds exact constructions. Filtered_kernel uses "a filtering technique based on interval arithmetic". Rounding errors "may lead to inconsistent decisions". PUBLISHED
- [C3] CGAL licence page: "Approximately, the Kernel and Support libraries are under the LGPL, and most geometric algorithms … under the GPL, but there are some exceptions". The licence of individual packages (Snap_rounding_2, Arrangements) was not stated there and is not verified. PUBLISHED / unverified per package
- [F1] Brönnimann, Burnikel, Pion, "Interval arithmetic yields efficient dynamic filters for computational geometry", Discrete Appl. Math. 109(1–2):25–47 (2001); SoCG'98:165–174. PUBLISHED (bibliographic data and abstract)
- [F2] Fortune & Van Wyk, "Static analysis yields efficient exact integer arithmetic for computational geometry", ACM TOG 15(3):223–248 (1996), doi:10.1145/231731.231735. Floating-point filter with generated exact multiprecision-integer fallback. PUBLISHED (abstract level)
- [A1] Attene, "Indirect predicates for geometric constructions", Computer-Aided Design (2020), doi:10.1016/j.cad.2020.102856. The volume number conflicts between catalogues (126 vs 120). Predicates on constructed points are evaluated from their defining primitives, using FP filtering. PUBLISHED (abstract level)
- [A2] Cherchi, Livesu, Scateni, Attene, "Fast and robust mesh arrangements using floating-point arithmetic", ACM TOG 39(6) (2020), doi:10.1145/3414685.3417818. Exact mesh arrangements and booleans on FP hardware, built on indirect predicates. PUBLISHED (abstract level)

**Degeneracy handling**
- [P1] Edelsbrunner & Mücke, "Simulation of Simplicity", ACM TOG 9(1):66–104 (1990), doi:10.1145/77635.77639. A general symbolic-perturbation technique for degenerate input. PUBLISHED (bibliographic data and abstract). The claim that CGAL uses symbolic perturbation in 3D Delaunay is from background knowledge only and is **not verified**.

**Snap rounding**
- [R1] Hobby, "Practical segment intersection with finite precision output", CGTA 13:199–214 (1999), doi:10.1016/S0925-7721(99)00021-8. PUBLISHED (abstract level)
- [R2] CGAL Snap_rounding_2 manual. Pixels are unit squares centred on integer points. A hot pixel contains an arrangement vertex. In SR, vertices move to hot-pixel centres and edges become chains through the hot pixels they cross. ISR keeps each vertex at least half a pixel from non-incident edges, but "the guaranteed quality of the approximation in ISR degrades". Input is "represented with arbitrary-precision coordinates", and the example uses an exact quotient number type. Further citations are given only as keys (gght-srlse-97, gm-rad-98, h-psifp-99, hp-isr-02). PUBLISHED
- [R3] Halperin & Packer, "Iterated snap rounding", CGTA 23(2):209–225 (2002), doi:10.1016/S0925-7721(01)00064-5. PUBLISHED (bibliographic data)
- [R4] Hershberger, "Stable snap rounding", CGTA 46(4):403–416 (2013), doi:10.1016/j.comgeo.2012.02.011; SoCG 2011. Gives output similar to SR, and it is stable. PUBLISHED (bibliographic data; content via secondary description only)
- [R5] Devillers, Lazard, Lenhart, "3D Snap Rounding", SoCG 2018, LIPIcs 99:30, doi:10.4230/LIPIcs.SoCG.2018.30. L∞ Hausdorff motion is at most 3/2 (in pixel units). Points that become equal stay equal. Worst-case output size is **O(n^15)** and time O(n^19), or O(n^5) and O(n^6 √n) "under reasonable hypotheses". PUBLISHED (abstract)

**Libraries that use grid snapping**
- [G1] S2Builder (Apache-2.0). It guarantees snap radius, vertex separation and edge–vertex separation, and "topology … preserved (up to the creation of degeneracies)". It sorts input vertices "primarily by S2CellId", with ties broken lexicographically ("Tie-break to ensure deterministic result"). It chooses sites greedily along the Hilbert curve, and states that otherwise "changing the order of the input edges could cause S2Builder to snap to a different set of Voronoi sites". It is "not as sophisticated as Stable Snap Rounding (Hershberger)". PUBLISHED (source comments)
- [G2] JTS OverlayNG: "for fixed precision models noding is performed using a SnapRoundingNoder". JTS 1.19.0 fixed SnapRoundingNoder tolerance handling. GEOS (a port) ticket 1038 reports wrong SnapRoundingNoder output in 3.9.0. The JTS and GEOS licences and the current status of the ticket were not verified. PUBLISHED (search-level)
- [G3] Clipper2: BSL-1.0, with int64 `Paths64` and double `PathsD` types. The README's robustness claims were not retrieved. PUBLISHED (licence, types only)

**Reproducible arithmetic and platforms**
- [E1] Neal, "Fast exact summation using small and large superaccumulators", arXiv:1505.05571 (2015). The abstract says exact summation of a large array takes "less than twice the time of simple, inexact, ordered summation" (serial). An exact sum is order-independent. PUBLISHED (abstract)
- [E2] Ahrens, Nguyen, Demmel, "Efficient reproducible floating point summation and BLAS", UCB/EECS-2015-229. Order-independent reproducible summation using a subset of IEEE 754-2008. The ReproBLAS page failed (TLS error), and the IEEE TC journal citation is **not verified**. PUBLISHED (TR abstract)
- [N1] Whitehead & Fit-Florea, NVIDIA "Floating Point and IEEE 754 Compliance for NVIDIA GPUs" (Spring 2011): "The same inputs will give the same results for individual IEEE 754 operations … on the CPU and GPU". Thread counts and parentheses change results. "no commercially available x86 CPUs which offer hardware FMA" is dated to 2011. PUBLISHED
- [N2] CUDA Programming Guide 13.4.1, Floating-Point appendix. Built-in operators guarantee "a maximum ULP error of zero using a round-to-nearest-ties-to-even rounding mode". Double sin/cos have a 2 ULP maximum, exp/log 1 ULP. "The error bounds are derived from extensive, though not exhaustive, testing. Therefore, they are not guaranteed." Contractions "are allowed by default". "The ordering of arithmetic atomic operations depends on hardware scheduling which can vary between runs." PUBLISHED
- [T1] GCC manual: "The default is -ffp-contract=off for C in a standards compliant mode (-std=c11 or similar), -ffp-contract=fast otherwise". PUBLISHED
- [B1] Lamport, "Buridan's Principle", Found. Phys. 42:1056–1066 (2012): "a discrete decision based upon an input having a continuous range of values cannot be made within a bounded length of time"; it "rests only on the assumption of continuity". PUBLISHED
- Not verified, so no claims are made from them: Greene–Yao finite-resolution geometry; Goodrich–Guibas–Hershberger–Tanenbaum and Guibas–Marimont (seen only as CGAL citation keys); Yap's exact geometric computation paradigm; Packer's ISR with bounded drift (seen only as a thesis citation); Collange et al. ExBLAS; PyTorch determinism notes (the page fetch failed).

## 4. Candidate approaches
### 4.1 Q1: canonical numeric substrate for decisions
- N-a: int64 fixed-point ECEF with a dyadic quantum q = 2^-k m, using bit-budgeted exact integer predicates (int128, int192/256, or adaptive integers à la [F2]).
- N-b: doubles constrained to a dyadic grid (every stored value is an integer multiple of 2^-k m, which is exact in double when |x|/q < 2^53, i.e. k ≤ 30 at 2^23 m), with exact FP-expansion or filtered predicates [S1, C1]. For storage this is equivalent to N-a, and it reuses mature double-based predicate code. DEDUCED
- N-c: unconstrained doubles with exact predicates. Constructions are inexact but reproducible under strict IEEE discipline (fixed order, no contraction, correctly rounded or vendored libm). DEDUCED
- N-d: cell ID plus integer offset (R-015 C4). The offset width shrinks the budget, but home-cell ties appear.
- N-e: translated local frames, where an exact integer offset (never a rotation) reduces magnitude bits for degree-4 and degree-5 predicates. Rotations to ENU are not exact in integers. DEDUCED

### 4.2 Q2: semantics a "tolerance" contract can have
- T-exact: decision identical (bit-exact) given bit-identical canonical inputs.
- T-rate: fraction of differing decisions ≤ p for a stated input distribution. Not defensible when the data has atoms on boundaries (sec. 5.2).
- T-object: output objects are equivalent under validity plus a continuous metric, for example a Hausdorff distance ≤ δ with valid topology and a complete, disjoint partition. Discrete choices may differ, but only inside a certified ambiguity band.
- T-frozen: output is non-reproducible. It is accepted once, its bytes are frozen into the manifest, and downstream reproducibility is defined relative to the frozen bytes (D3 pattern).
- T-sticky: hysteresis against the previous release. This reduces churn, but makes the output depend on history, so the previous release must be a manifest input.

### 4.3 Q3: techniques against flips, grouped by the flip cause they remove
Flip causes: (c1) evaluation error in the decision; (c2) divergent inputs from upstream float constructions or libm; (c3) exact ties; (c4) order dependence (reductions, greedy passes, hash and memo reads, first-writer-wins caches, union-find representatives, iteration-count stopping rules).
Techniques: exact or adaptive predicates (c1); filtered exact kernels (c1); exact constructions or indirect predicates (c1, and c2 inside one stage); integer fixed-point with bit budget (c1, and c2 for +, −, ×); correctly rounded libm and strict IEEE discipline (c2); exact or reproducible summation (c2, c4); symbolic perturbation with canonical indices (c3); explicit canonical tie rules (c3); snap rounding as a function of the input *set* (c2→c3 at storage, and c4 if it is a set function); canonical sorting before greedy steps (c4); certified filter with exact fallback, including GPU-as-filter (c1, and c2 when inputs are canonical); T-frozen (isolates whatever cannot be fixed).

## 5. Comparative evaluation
### 5.1 Q1: range and resolution derivation (LOCAL-MEASURED arithmetic, DEDUCED bounds)
Method: |coordinate| < 2^m quanta. The bounds are crude sum-of-terms upper bounds, so tighter Hadamard-style bounds may save 1–3 bits. Bits needed: orient2d (difference form) 2m+3; orient3d (difference form) 3m+5.6; side-of-plane through the origin det(a,b,c) 3m+2.6 (the S2-style great-circle side test); incircle (lifted) 4m+7.6; insphere (lifted) 5m+11.2. Signed width w is enough if bits ≤ w−1.

| Predicate | max m in int64 | int128 | int256 |
|---|---|---|---|
| orient2d | 30 | 62 | 126 |
| orient3d | 19 | 40 | 83 |
| side3 det(a,b,c) | 20 | 41 | 84 |
| incircle2d | 13 | 29 | 61 |
| insphere3d | 10 | 23 | 48 |

| Domain (half-range) | q | m | width needed: o2d / o3d / side3 / incircle / insphere |
|---|---|---|---|
| ECEF ±2^23 m (8,389 km, surface + 2,000 km) | 1 mm | 33 | 128/128/128/192/192 |
| same | 0.1 mm | 37 | 128/128/128/192/256 |
| same | 2^-14 m (61 µm) | 37 | 128/128/128/192/256 |
| same | 2^-17 m (7.6 µm) | 40 | 128/128/128/192/256 |
| same | 1 µm | 43 | 128/**192**/192/192/256 |
| same | 1 nm | 53 | 128/192/192/256/384 |
| local ±2^14 m (16 km), translated | 0.1 mm | 28 | 64/128/128/128/192 |
| local ±2^10 m (1 km), translated | 7.6 µm | 27 | 64/128/128/128/192 |

Derived statements (DEDUCED):
- The finest quantum for which int128 orient3d is exact at ±2^23 m is 2^-17 m ≈ 7.6 µm, or 3.8 µm for the origin-side test. int64 storage has 23+ bits of headroom at those quanta.
- Constructions do not close over integers. A 2D segment–segment intersection has a denominator of about 2m+3 bits and a numerator of about 3m+5 bits: 116 bits at m = 37, and 137 at m = 44. Plane–line intersection in 3D is degree 4 over degree 3, about 4m+ bits. Exact rounding of a constructed point to the grid therefore needs 128–256-bit or adaptive arithmetic, and every construction ends in a snap, which is a discrete decision. Integer coordinates do not remove the snap problem. They make the snap *exactly computable*.
- The quantum is bounded from three sides:
  - (a) Accuracy budget. If k snapping stages each move a vertex by up to √2/2·q (2D SR) or 3/2·q in L∞ (3D SR [R5]), and the stages are not idempotent, the drift is up to about k·q. With an assumed budget of 1 mm drift and k = 10 stages, q ≤ ~0.1 mm (ESTIMATE; k and the budget are assumptions to ratify).
  - (b) Feature separation. Snapping merges features closer than about q, and the smallest mapped features are centimetres or more, so this bound is loose.
  - (c) Bit budget: q ≳ 7.6 µm for int128 orientation at absolute ECEF.
  - Candidate window to test: dyadic q from 2^-17 to 2^-13 m (7.6 µm to 122 µm). Not a decision.
- Prefer a dyadic q (2^-k m) to a decimal one (1e-4 m) in tests. A decimal quantum is not representable in binary FP, so every int↔metre conversion adds a rounding step, which is a decision point. DEDUCED
- Relation to R-015:
  - R-015 states C1/C2 (float) have "no" exact predicates. That conflates exact predicates with bit-identical storage: exact predicates on doubles exist [S1, C1], and R-015's own S2 citation [R3 there] describes exact predicates on double coordinates.
  - R-015's "int64 with 128-bit intermediates" is confirmed for orient2d/3d at q ≳ 7.6 µm, and fails for incircle/insphere and for q = 1 µm orient3d.
  - R-015's X11 should add extremal-magnitude cases (sec. 8, Y1).

### 5.2 Q2: what "identical within tolerance" can mean for discontinuous decisions
- Impossibility (DEDUCED, elementary topology). Let X be connected (e.g. ℝⁿ) and f: X → D discrete and non-constant. Then the boundary set ∂f is non-empty, and for every ε > 0 there are x, x′ with ‖x − x′‖ < ε and f(x) ≠ f(x′). An input tolerance therefore never implies equal decisions. [B1] is the published time-domain analogue (metastability).
- Rate contracts (T-rate) depend on how much input mass lies near ∂f. Real data has atoms *on* ∂f:
  - 3.6e9 = 2^10 · 3,515,625, so on the OSM 1e-7° integer grid every geographic-quadtree longitude boundary at level ≤ 10 is exactly representable. Data drawn along graticule lines, or rounded coordinates, therefore produces exact ties with positive probability. LOCAL-MEASURED arithmetic / DEDUCED
  - DEM posts on tile edges are ties by construction (DEDUCED).
  - Given a platform disagreement Δ in a value about to be quantised, the flip probability per coordinate is about Δ/q, assuming a uniform fractional position. With Δ = 1 ulp at ECEF magnitude (9.3e-10 m), that is 9.3e-5 per disagreeing coordinate at q = 10 µm and 9.3e-6 at 0.1 mm, i.e. ~1e4–1e5 flips per 1e9 disagreeing coordinates. The disagreement frequency between two libms is unknown. ESTIMATE
- Tolerance-equality (|a − b| ≤ T) is not transitive, so it cannot define equivalence classes, hashes or cache identity. Any product that is hashed for identity or shared at a seam must be bit-canonical. DEDUCED
- Defensible per product class (DEDUCED). Each class gets the strongest level that is achievable and needed:
  - **Authoritative topology, IDs, ownership, tile/domain assignment**: T-exact only. A "tolerance" has no meaning for a discrete label. If a stage cannot reach T-exact (e.g. ML matching), its output must be T-frozen before any T-exact stage consumes it.
  - **Authoritative geometry**: T-exact on canonical bytes, because it is hashed and seam-shared (INV-G4). Accuracy against reality (δ to sources) is a separate quality metric. Accuracy and reproducibility are different contracts.
  - **Derived geometry (LOD, clipped tiles)**: T-exact if derived through an exact pipeline. Otherwise T-object with δ and validity, plus a rule that boundary vertices are copied from the canonical shared boundaries, never recomputed.
  - **Rendering products**: T-object or a perceptual metric for interiors, keyed by producer class. Seam texels are generated from shared canonical data by a deterministic sampler (E4 "pale squares").
  - **GPU outputs**: T-exact only for kernels restricted to IEEE basic operations, with a fixed order, no contraction and no float atomics [N2]. Otherwise bit-exact per execution class, with the class in the key, or T-frozen.
  - **ML outputs**: T-frozen, with model, weights, runtime and device recorded. Acceptance is statistical against a reference set. Rebuild equality is not promised.

### 5.3 Q3: technique comparison (cost, maturity, libraries)
| Technique | Removes | Does not remove | Cost | Maturity | Libraries (licence as verified) |
|---|---|---|---|---|---|
| Adaptive FP-expansion predicates | c1 | c2, c3 (returns exact 0), c4 | near naive except near-degenerate [S1] | high (1997) | Shewchuk (public domain) [S1] |
| Interval-filtered exact kernel | c1 | c2–c4 | filter cheap; exact fallback costly (not measured) | high | CGAL Epick (Kernel ≈ LGPL [C3]) |
| Exact constructions (lazy or rational) | c1, c2 inside a stage | storage still needs rounding; bit growth | high (ESTIMATE) | high | CGAL Epeck [C1] |
| Indirect predicates | c1 on constructed points | final rounding | FP-speed claims, not measured here [A1, A2] | research code (2020) | authors' repo (licence not verified) |
| Integer fixed-point + exact integer predicates | c1, c2 for +, −, × | constructions need rounding; overflow is UB in C/C++ | int128 cheap for orient; 192–256 bits for incircle/insphere | technique mature [F2] | none chosen; Clipper2 int64 (BSL-1.0) [G3] |
| Strict IEEE discipline + correctly rounded libm | c2 | c1, c3, c4 | moderate; toolchain policing | libm: R-015 [R30] CORE-MATH | GCC default contraction hazard [T1]; CUDA contraction default [N2] |
| Exact / reproducible summation | c2 and c4 for sums | other order effects | < 2× naive serial per [E1] abstract | medium–high | Neal xsum [E1]; ReproBLAS [E2] (licences not verified) |
| Symbolic perturbation (SoS) | c3 (exact ties) | needs exact predicates beneath; index order must be canonical | only in degenerate cases | high (1990) [P1] | in CGAL (not verified this session) |
| Explicit canonical tie rule (e.g. lowest canonical key) | c3 | – | negligible | trivial | – |
| Snap rounding (2D) as a function of the input set | turns c2 into exact grid output | vertex–edge proximity (SR); degraded approximation (ISR) [R2]; idempotence only with stable SR [R4] | O((n+k) log n)-class (background, not verified) | high in 2D | CGAL SR2 [R2]; JTS/GEOS [G2]; S2Builder [G1]; Clipper2 [G3] |
| Snap rounding (3D) | as above | worst-case O(n^15) output [R5] | impractical in general (DEDUCED) | research | none found |
| Canonical sort before greedy steps | c4 | – | O(n log n) | trivial | S2Builder does this [G1] |
| Certified filter with exact fallback (incl. GPU-as-filter) | c1; c2 only if inputs are canonical | needs *guaranteed* bounds: IEEE basic ops only, since CUDA libm bounds are not guaranteed [N2] | fallback rate × exact cost | technique mature [F1] | – |
| T-frozen observation | isolates anything non-reproducible | no rebuild equality | storage | – | – |

Key point (DEDUCED): exactness implies reproducibility, because the exact value of a function of identical inputs is unique. A certified filter run on two platforms with different rounding still gives the same final decision, since each platform either certifies the one true sign or falls back to exact evaluation. That is why condition (i), bit-identical inputs, is the binding one: it pushes L0 discipline back up the dependency chain to the frozen manifest.

### 5.4 Candidate reproducibility contracts per subsystem
Levels (proposal): **L0** bit-exact on any conforming worker, any thread count, any order. **L1** bit-exact within a declared execution class (ISA level, toolchain, libm, device, driver), with the class in the cache key. **L2** valid plus a bounded δ (T-object); never used as identity across classes. **L3** frozen observation. **L4** perceptual or statistical.

| Subsystem | Candidate contract | Mechanisms needed | Main failure modes | Test |
|---|---|---|---|---|
| S1 Source ingest, manifest freeze | L0 on frozen bytes | content hashes; arrival time excluded | late survey changes result (D3); hidden fetch | R-016 X6, Y12 |
| S2 CRS/datum transform + quantisation | L0 (needs correctly rounded or vendored transcendentals) or L3 (freeze quantised output per source version) | strict IEEE; dyadic q; exact rounding rule | libm 1-ulp → quantisation flip ≈ Δ/q (sec. 5.2); contraction defaults | Y4 |
| S3 Canonical coordinate store | L0 | integer or dyadic-grid values; canonical serialisation | decimal q rounding; float printing differences | Y12, R-015 X1 |
| S4 Noding / snap / overlay | L0 | exact predicates + snap rounding defined on the input set + canonical tie rule | greedy site choice depends on input order without a sort [G1]; SR vertex–edge proximity; ISR drift [R2]; library bugs [G2] | Y5 |
| S5 Topology build (graphs, CDT/TIN) | L0 | exact incircle/insphere at adequate width; SoS with canonical indices | memory-order indices in SoS; int128 overflow for incircle | Y1, Y2 |
| S6 Conflation, matching, feature IDs | L0 if rule-based on canonical inputs; L3 if ML or score-thresholded with float scores | exact score comparisons or frozen matches; tie rule | threshold flips; ID churn (R-015 X10) | Y6, Y10 |
| S7 Ownership / domain and tile assignment / clipping | L0 | exact cell predicate; explicit tie rule (INV-G3); clip on the integer grid | atoms on boundaries (sec. 5.2); double or zero ownership | Y3 |
| S8 Solvers (road alignment, grading, hydrology) | L0 if fixed iteration count, fixed order and exact sums; else L2 with T-frozen output | fixed iteration counts (not residual-triggered); exact or reproducible reductions | stop-criterion flips change the iteration count (HYPOTHESIS: may explain BNE's 9e-7 m max vs 1e-12 m typical) | Y8, Y9 |
| S9 DEM / raster resampling | L0 (integer kernels) or L1 | fixed-point kernels; edge-post ownership rule | posts on tile edges; FMA differences | Y3, Y4 |
| S10 LOD / simplification | L0 if exact, with canonical collapse order; L2 otherwise, with boundary vertices copied from canonical data | canonical priority-queue tie-break | greedy-order dependence; seam cracks | Y8, R-015 X6 |
| S11 Tile encoding / compression | L0 per declared encoder version | pinned encoder, level, parameters | encoder version changes output bytes (HYPOTHESIS, not checked) | R-016 X6 |
| S12 Rendering bakes | L4 interior; L0 seam texels | deterministic seam sampler from canonical data | pale squares, steps (E4) | R-015 X6/X7 |
| S13 GPU kernels | L0 only if Y7 passes; else L1 or L3 | IEEE basic ops; contraction off; no float atomics [N2]; certified filter | atomic order varies between runs [N2]; driver/compiler changes | Y7 |
| S14 ML inference | L3 (+ L4 acceptance) | freeze outputs + model/runtime/device record | non-reproducible rebuild; silent drift | Y10 |
| S15 QA metrics / statistics | L1 or L0 with exact sums | exact summation [E1] | order-dependent sums | Y9 |
| S16 Manifests, hashing, serialisation | L0 | canonical encoding (sorted keys, canonical numbers) | locale or float-format differences | Y12 |

### 5.5 Audit of R-016 claims
| # | R-016 claim | R-016 label | Finding | Basis |
|---|---|---|---|---|
| 1 | Ex.sum 4: GPU output "verified within a declared tolerance and re-quantised before it becomes canonical" | DEDUCED | **Error.** Re-quantisation is a discrete decision whose boundary is a tie (R-015 sec. 6.1 says the same). Defensible fix: certified filter with exact CPU fallback, built from guaranteed-bound operations only. | DEDUCED + [N2] |
| 2 | B1 "exact, thread-order independent by associativity"; table "yes by construction" | DEDUCED | **Overstated.** Holds for +, −, × without overflow. Division and rounding shifts are not associative. Constructions need rounding. Signed overflow is UB in C/C++. | DEDUCED |
| 3 | B2 "decisions yes, constructed coords no" | DEDUCED | **Partly wrong.** Decisions agree only on identical inputs. Constructed coordinates are inexact but can be bit-reproducible (IEEE basic ops [N1, N2]). | PUBLISHED + DEDUCED |
| 4 | B3 framed as CPU-only | DEDUCED | **Incomplete.** CUDA basic operators are IEEE RN, 0 ULP [N2], so strict discipline is possible on GPU. R-016 omits the concrete hazards: the GCC default contraction [T1] and the CUDA default contraction [N2]. | PUBLISHED |
| 5 | B4 "hysteresis-free rules" | – | **Unsupported or unclear.** A stateless rebuild has no hysteresis. Sticky decisions reduce churn, not flips, and need the previous release as an input. | DEDUCED |
| 6 | Rec 9.1: bit-identity only for "authoritative decisions", not float values | DEDUCED | **Incomplete.** Any value that is hashed, shared at a seam, or fed into a discrete decision must be bit-identical. The split has to follow data flow (L0–L4), not data type. | DEDUCED |
| 7 | I1: "same bytes (or declared-tolerance equal)" | – | **Not a valid identity.** Tolerance-equality is not transitive. | DEDUCED |
| 8 | Sec. 6: GPU atomic reductions nondeterministic | HYPOTHESIS | **Upgrade to PUBLISHED** for CUDA [N2]. AMD not verified. | PUBLISHED |
| 9 | Sec. 3.3: NVIDIA doc dated 2011, CPU-FMA statement outdated | PUBLISHED | **Confirmed** [N1]. | PUBLISHED |
| 10 | Shewchuk: public domain, x87 hazard | PUBLISHED | **Confirmed** [S1]. The page says nothing on overflow/underflow; do not infer a guarantee. | PUBLISHED |
| 11 | Sec. 1.5: capability descriptor in the key | DEDUCED | Sound for L1. For L0 classes it must **not** be in the key, because a split key hides non-determinism. Dual-run (X11) has to verify instead. | DEDUCED |
| 12 | X6: "id changes iff output bytes could change" | – | **Not testable as worded.** Replace with: id changes for every declared-input mutation, is unchanged for declared-irrelevant ones, and any output change without an id change is a defect. | DEDUCED |
| 13 | X4: adversarial near-boundary fixtures with "downstream quantised result identical" | – | Expected to **fail** for any uncertified GPU float path. State this as a fail-first expectation. | DEDUCED |
| 14 | Ex.sum 3: cross-vendor GPU bit-identity not to be assumed | DEDUCED | Sound. | DEDUCED |
| 15 | Vulkan FP-capability limits; HIP wavefront width | PUBLISHED / background | Not re-verified in this review. | – |
| 16 | Rec 9.5: keep a CPU reference per GPU job | DEDUCED | Sound. The reference is L0 only if it meets conditions (i)–(iv). | DEDUCED |
R-016 also omits order-dependent greedy algorithms (c4, which exact arithmetic does not fix [G1]), boundary atoms in real data, and the construction-rounding step.

## 6. Failure modes and limitations
- Exact predicates applied to divergent inputs still flip (condition i). All upstream constructions back to the frozen manifest must be L0, or frozen (L3).
- SoS or tie rules keyed on memory order, arrival order or hash order turn exactness into non-determinism.
- Greedy snapping, clustering, simplification or union-find are order-dependent even with exact arithmetic unless inputs are canonically sorted [G1].
- Residual-based stopping makes the iteration count a discrete decision on a continuous value.
- int128 overflow in incircle/insphere at planetary magnitudes (sec. 5.1) is silent in release builds of some languages; checked arithmetic or proven bounds are needed.
- Snap rounding: vertex–edge proximity (SR); degraded approximation (ISR); repeated SR is non-idempotent unless stable [R4]; 3D SR output blow-up [R5]; implementation bugs exist [G2].
- Certification needs guaranteed error bounds; vendor libm tables are observed maxima, not guarantees [N2].
- L3 freezing trades rebuild equality for stability, so it needs manifest discipline and storage.
- Limits of this review: library licences beyond those listed were not verified; no measurement was made; my bit bounds are crude upper bounds; full texts of [R1, R4, A1, A2, F1, F2] were not read.

## 7. Cross-system dependencies
- WS15 (R-015): the quantum q, the frame and the index predicate (sphere side test vs ellipsoid) set the bit budget. INV-G3/G4 need tie rules from here.
- WS01 (R-001a/b): the representation must expose canonical, exactly predicable primitives. R-001a already flags exact or fixed-point predicates (its executive summary, item 2).
- WS02: feature IDs must not depend on L2–L4 outputs unless those are frozen.
- WS18: renderers consume L0 seam data. Client floats never feed back (R-015 INV-G2).
- WS20: hosts Y1–Y12 and the taint audit.
- Ownership conflict: who owns the quantisation function and the canonical tie-break keys (WS15 vs WS16). It must be one owner (invariant-first rule).

## 8. Recommended experiments and acceptance criteria (set BEFORE running; Phase-3 candidates, need coordinator authorisation; thresholds are proposals that must not be loosened later)
- **Y1 Integer bit budget.** For each predicate and width, use extremal inputs (all coordinates ±(2^m − 1)) plus near-degenerate ones, compared against an arbitrary-precision rational reference. Accept: 0 sign disagreements and 0 checked-arithmetic overflows in ≥ 1e7 cases at the sec. 5.1 maximum m. Fail-first: at m+2, the overflow detector must fire.
- **Y2 Near-tie flip census.** Margins from 0 (exact ties) through 1, 2, … 2^20 ulp. Implementations: naive double, contraction-on double, adaptive, filtered, integer. Configurations: −O0/−O3, −ffp-contract=off/fast, baseline/AVX2 (AVX-512 if present), 1 and 8 threads. Accept: the exact, filtered and integer paths show 0 differences across configurations and equal the reference in 100% of cases. The naive path must show flips at margins ≤ a few ulp (fail-first). If it shows none, the harness is suspect: verdict BLOCKED.
- **Y3 Boundary-atom census and tie-rule coverage.** On authorised OSM and DEM fixtures, for each candidate partition and three shifted grids, count points exactly on a boundary and points within q of one. Accept: 100% of on-boundary points get exactly one owner; the partition is complete and disjoint in 100% of cells.
- **Y4 Quantisation flips from float constructions.** Geodetic→ECEF on 1e8 points, contraction on/off builds and any other locally available math paths (no installs), quantised at the dyadic candidates 2^-13 to 2^-17 m. Accept for an L0 candidate path: 0 integer differences. Non-correctly-rounded paths are recorded as a baseline, and their flip fraction is compared with the Δ/q estimate.
- **Y5 Snap-rounding determinism.** Run only after install authorisation. Candidates from sec. 5.3, on adversarial fixtures, 20 permutations × 1/4/16 threads. Accept: byte-identical canonical output; 0 proper crossings; separation ≥ the declared guarantee; Hausdorff ≤ the declared bound. Report idempotence. Pass/fail on idempotence applies only to candidates claiming stability.
- **Y6 Tolerance falsification (fail-first).** A float stage with tolerance T feeds a discrete decision, with an input placed within T of the boundary. Accept: the harness demonstrates a flip. After adding a certified filter with exact fallback: 0 flips.
- **Y7 GPU as certified filter** (AMD host only). Basic IEEE ops, contraction disabled, static error bound, CPU exact fallback. Accept: decisions equal the exact reference in 100% of 1e8 cases, including adversarial ones; bit-identical across 20 runs; fallback rate reported.
- **Y8 Order independence of discrete algorithms** (snap clustering, union-find, simplification, iterative solvers). Shuffle inputs and thread counts. Accept: identical outputs. Fail-first: an injected unsorted variant must be detected.
- **Y9 Exact summation.** Integer and superaccumulator vs naive, 100 permutations × thread counts. Accept: bit-identity for the exact methods; naive differs (fail-first).
- **Y10 L3 freeze.** Run inference or another GPU job twice, and freeze the output. Accept: downstream builds from the frozen bytes are bit-identical on ≥ 2 CPU configurations; the manifest records model, weights hash, runtime and device.
- **Y11 Cost.** Throughput of naive, adaptive, filtered, int128, int256 and rational predicates on random and near-degenerate inputs. Proposed threshold for the coordinator to ratify: the L0 path ≤ 3× naive on random inputs. Near-degenerate inputs: report only.
- **Y12 Contract taint audit.** Every product is tagged L0–L4. Accept: no L0 product depends on L1, L2 or L4 output except through an L3 freeze. Fail-first: a fixture with a forbidden edge must be flagged.

## 9. Recommendations supported by evidence (not decisions)
1. Replace R-016's "authoritative decision vs float value" split with data-flow contract levels L0–L4, and define L0 by conditions (i)–(iv). Basis: sec. 5.2 (DEDUCED) plus [N1, N2] and BNE E2.
2. Correct R-016 ex.sum 4 and B1–B4 as listed in sec. 5.5 before R-016 feeds any design note.
3. Do not use "tolerance" for discrete outputs. Allow L2 only with validity and certified-ambiguity semantics, never as identity.
4. Test dyadic quanta in the 2^-17 to 2^-13 m window: int64 storage, int128 orientation predicates, and wider or adaptive arithmetic (or translated local frames) for incircle/insphere. **Insufficient evidence to choose** q or N-a vs N-b vs N-c.
5. Treat GPU outputs as L1 or L3 unless Y7 passes, and ML outputs as L3.
6. Require an explicit, canonical-key tie rule for every discrete decision, because boundary atoms are certain (sec. 5.2).
7. Run Y1, Y2, Y6, Y8 and Y9 first. They need no data and no installs beyond a compiler and Python.
Insufficient evidence for: library choice; determinism of any library across its own versions; real-world fallback rates and costs; AMD GPU FP behaviour.

## 10. Unresolved questions
- What accuracy budget and how many snapping stages k does the pipeline have? These set the upper bound on q (sec. 5.1a).
- Is the canonical edge model great-circle or plane-through-origin (exactly predicable), or ellipsoidal (no known exact predicates; R-015 [R3])?
- Who owns quantisation and tie keys (WS15 vs WS16)?
- Can stable 2D snap rounding [R4] be extended or adapted to the 3D needs (bridges, tunnels), given the 3D SR complexity [R5]? Or must 3D be handled as stacked 2D plus heights?
- How often do two libms disagree on geodetic transforms (needed for the Δ/q flip estimate)?
- AMD (ROCm/HIP, Vulkan) atomic ordering, contraction defaults and libm guarantees: unverified.
- Licences of JTS, GEOS, the indirect-predicates code, ReproBLAS and xsum, and of individual CGAL packages: unverified.

## 11. Primary-source references (accessed 2026-12-03, via summarising fetch or search)
- [S1] https://www.cs.cmu.edu/~quake/robust.html (code public domain); Shewchuk, DCG 18:305–363, 1997
- [C1] https://doc.cgal.org/latest/Kernel_23/index.html ; [C3] https://www.cgal.org/license.html
- [R2] https://doc.cgal.org/latest/Snap_rounding_2/index.html
- [F1] Brönnimann, Burnikel, Pion, DAM 109:25–47 (2001); https://hal-univ-tlse3.archives-ouvertes.fr/INRIA/inria-00344281 ; dblp journals/dam/BronnimannBP01
- [F2] Fortune & Van Wyk, ACM TOG 15(3):223–248 (1996), doi:10.1145/231731.231735
- [A1] Attene, CAD 2020, doi:10.1016/j.cad.2020.102856 ; arXiv:2105.09772
- [A2] Cherchi et al., ACM TOG 39(6) 2020, doi:10.1145/3414685.3417818 ; https://github.com/gcherchi/FastAndRobustMeshArrangements (licence not checked)
- [P1] Edelsbrunner & Mücke, ACM TOG 9(1):66–104 (1990), doi:10.1145/77635.77639 ; arXiv:math/9410209
- [R1] Hobby, CGTA 13:199–214 (1999), doi:10.1016/S0925-7721(99)00021-8
- [R3] Halperin & Packer, CGTA 23(2):209–225 (2002), doi:10.1016/S0925-7721(01)00064-5 ; https://www.cgl.cs.tau.ac.il/projects/iterated-snap-rounding/
- [R4] Hershberger, CGTA 46(4):403–416 (2013), doi:10.1016/j.comgeo.2012.02.011
- [R5] Devillers, Lazard, Lenhart, SoCG 2018, doi:10.4230/LIPIcs.SoCG.2018.30 ; https://drops.dagstuhl.de/opus/volltexte/2018/8743
- [G1] https://github.com/google/s2geometry/blob/master/src/s2/s2builder.h and src/s2/s2builder.cc (Apache-2.0)
- [G2] https://locationtech.github.io/jts/javadoc/org/locationtech/jts/operation/overlayng/package-summary.html ; https://trac.osgeo.org/geos/ticket/1038 (licences not verified)
- [G3] https://github.com/AngusJohnson/Clipper2 (BSL-1.0)
- [E1] Neal, arXiv:1505.05571 (2015)
- [E2] https://www2.eecs.berkeley.edu/Pubs/TechRpts/2015/EECS-2015-229.html (ReproBLAS page fetch failed: TLS error)
- [N1] https://docs.nvidia.com/cuda/floating-point/index.html (NVIDIA documentation terms)
- [N2] https://docs.nvidia.com/cuda/archive/13.4.1/cuda-programming-guide/05-appendices/mathematical-functions.html (first 100k of 128k chars read)
- [T1] https://gcc.gnu.org/onlinedocs/gcc/Optimize-Options.html (GFDL documentation)
- [B1] Lamport, Found. Phys. 42:1056–1066 (2012); https://www.microsoft.com/en-us/research/publication/buridans-principle/
- Project-internal: research/reports/R-016-compilation.md, research/reports/R-015-geodesy-indexing.md, requirements/traceability.md (E2–E4), requirements/source/worldgen-hard-list-1202.md (BNE-reported, UNVERIFIED). Scratchpad arithmetic: bits.py (not retained as evidence beyond the tables above).
- Failed or unused: PyTorch randomness notes (redirect failure, not cited); ReproBLAS home page (TLS error).
