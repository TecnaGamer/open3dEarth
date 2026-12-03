# RESEARCH REPORT: Reproducibility contracts, revision d (closing R-016c review findings 1–5)

- Task: R-016d   Workstream: WS16 (touches WS01, WS02, WS09, WS12, WS14, WS15, WS17, WS18, WS19, WS20)   Author model: claude-opus-5-5 (Opus)   Date: 2026-12-03
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION. Two further *evidence-status* tags are used for sources (sec. 3): REPORTED (read this project via a summarising fetch, exact version-scoped passage not inspected) and INHERITED (carried from an earlier report, not re-read).
- Revises: research/reports/R-016c-reproducibility-contracts.md, in response to reviews/R-016c-review.md (Codex, CHANGES-REQUIRED, five Major findings plus a K-01..K-22 audit). R-016c is **not** edited. Where this report says "carried", the R-016c text stands unchanged, subject to the corrections and status rules here. Where they conflict, R-016d governs.
- Scope: documentation revision plus exact-integer arithmetic in the scratchpad (`python3 -I`, standard library only, no network, no third-party code, run under `nice`). LOCAL-MEASURED means only that arithmetic. No web page was fetched for this revision, nothing was installed, downloaded, benchmarked or run on a GPU.
- Status: **no coordinate quantum, endpoint convention, arithmetic mechanism, language, DB, CRS, index, serialization format, signing scheme or rights decision is selected** (AGENTS rule 5). Every owner named below is a **proposal requiring user assignment**. All thresholds are proposals to ratify before any run and must not be loosened afterwards.
- Independence: this is Claude-family work revising Claude-family work. The reviewer (Codex) recomputed the endpoint table independently. My recomputation below agrees with it. Under rule 4 that is two computations of the same formulas, which is useful as an arithmetic check but is not independent evidence about whether the formulas are the right ones.

## 0. Disposition of reviewer findings

| # | Finding (R-016c-review) | Disposition | Where closed in R-016d | Still open after R-016d |
|---|---|---|---|---|
| 1 | Endpoint comparison wrong; split exact-value vs sign experiments | **Fixed.** I recomputed every width with actual extrema under both conventions. The reviewer's 84/85, 127, 124, 169 and 213 are reproduced exactly. R-016c's 130/173/218 are withdrawn as inflated. I found further R-016c errors at decimal quanta (K-23). Z1 is split into Z1a (exact value) and Z1b (sign), checked against a homogeneous big-integer oracle, with predeclared strata and width-specific fail-first expectations. **Partial dispute of the dispatch wording only:** R-016c's witness bit counts (162, 202, 134, 167) were already correct for the strict convention. The reviewer states the same. They lacked a convention label and inclusive variants, both now added, and stronger witnesses exist (sec. 5.2.3). | 5.2, 8 (Z1a/Z1b), K-02/K-03/K-10/K-23/K-24 | Exact maxima of incircle/insphere final values are unproven: there is a witness–Hadamard gap of 3–4 bits. The order-specific maximum intermediate of the translated orient3d off the {−K,0,K} grid is unknown. Z1 has not been run. |
| 2 | Taint/variability and cache rules not closed | **Fixed in design.** Variability is now an attribute of every artifact. It propagates along every dependency edge by a single fixpoint rule. Every protected observable, the protected manifest included, must resolve to reproducible or frozen. Canonical encoding and G3 no longer count as cleansers (K-25). The single-result cache invariant now applies only to reproducible actions. Variable actions get result-set, pin and freeze semantics. Z6 gets forbidden and allowed multi-hop fixtures. A new Z9 holds the cache negative fixtures. | 4.0.1–4.0.4, 4.6, 4.10, 8 (Z6, Z9) | Z6/Z9 not run. Whether decoded seam texels can be shown insensitive to interior variability across block compression is an open evidence question (sec. 4.10). |
| 3 | One accountable owner and a rejecting oracle per tested contract instance | **Fixed structurally.** Sec. 4.12 lists one proposed accountable owner, the record/interface authority, an independent oracle and a rejecting fixture for each of 20 contract instances. It closes every acceptance gap in the reviewer's table. Four previously unassigned owners are listed explicitly as **proposals needing user assignment**. Gate: an instance whose owner is unassigned cannot pass or rank a candidate. | 4.12, 4.3–4.11 deltas, 7 | All owner assignments are open, pending the user. Class 5 trust anchor mechanism is open (the oracle and trust assumption are specified). |
| 4 | CV promotion, drift and rights not enforceable | **Fixed in design.** The observation body is non-self-referential. Run/attempt identity is separate. Promotion, supersession and quarantine use append-only records with compare-and-set commits. Promotion scope is batch-level and covers the stated use. The manifest pins promotion records and the status-log head. The quality decision rule and the drift audits are predeclared and mandatory. Three rights gates (retain, reuse, distribute) use R-014b's status vocabulary. Negative fixtures are in Z10. Z7 stays a separate plumbing test. | 4.7, 8 (Z7, Z10) | Rights for CV outputs are UNCLEAR-BLOCKING in R-014b, so real-data persistence beyond research scope, promotion for products, and release are all blocked until WS14 records a decision. Numeric quality thresholds still need to be set by the proposed owner. |
| 5 | Platform evidence scoping; UNVERIFIED claims ranking candidates | **Fixed in text.** P2/H1/V1/V2 are REPORTED and N1/N2/T1 are INHERITED, each pending inspection of the exact version-scoped passage. AMD and NVIDIA are kept separate. Fleet differences and speed are HYPOTHESIS. K-14 is scoped to a fully specified numerical execution model. The §9 blanket exclusion is replaced by a per-observable guarantee. A ranking rule (sec. 4.0.5) bars REPORTED, INHERITED, HYPOTHESIS and UNVERIFIED claims from excluding, ranking or certifying a candidate. CPU-only tests do not certify GPU behaviour. | 3, 4.0.5, 4.1, 4.7, 4.10, 9, K-14/K-21/K-27 | Inspecting the primary passages is open. This task allowed no remote access. |
| K-audit | K-01..K-22 dispositions | Accepted as written. Amendments are in sec. 5.1 for K-02, K-03, K-08, K-09, K-10, K-11, K-13, K-14, K-17, K-18, K-19, K-20, K-21 and K-22. New corrections K-23..K-28. | 5.1 | — |

No finding is disputed on substance. I found no evidence against any reviewer claim. Every reviewer number I re-derived matched (sec. 5.2).

## 1. Executive summary
1. **Widths (finding 1).** With actual extrema (strict K = E−1, inclusive K = E, where E = 2^23 m / q) and width = 1 + bitlength(B) for an inclusive magnitude bound B, the translated sum-of-terms bounds at q = 2^-17 m are as follows. Strict: orient2d 84, orient3d 127, origin-side 124, incircle 169, insphere 213. Inclusive: 85, 127, 124, 169, 213. These are **sufficient bounds for this expansion**, not minimal widths. R-016c's inclusive 130/173/218 came from treating |x| ≤ 2^40 as |x| < 2^41. They are withdrawn. LOCAL-MEASURED arithmetic / DEDUCED
2. Final-value bounds (relevant to modular evaluation) are **proven maxima** for three predicates: orient2d 4K², orient3d 16K³, origin-side 4K³. Incircle and insphere have only a witness and a Hadamard bound: 8K⁴ ≤ max ≤ 49K⁴ and 48K⁵ ≤ max ≤ 13^2.5·K⁵. At 2^-18 m, orient3d's final value fits signed 128 under the strict convention but not under the inclusive one (+2^127 in one orientation). DEDUCED / LOCAL-MEASURED
3. Z1 now separates **exact-value recovery** from **sign agreement**. It checks both against an independent homogeneous (untranslated, lifted) big-integer oracle, with predeclared strata, both orientations, endpoint rejection/acceptance, degeneracies, and fail-first targets drawn only from **pre-validated witnesses**, never from bound exceedance alone.
4. **Variability (finding 2).** Each artifact carries ρ ∈ {R, C(c), V}, joined over *all* inputs and the action itself. Only a freeze or a recorded insensitivity proof for the specific observable lowers it. Every protected observable must be R or frozen, and that includes class 6 outputs, decoded class 10 seam texels, class 9 boundaries and the protected manifest M_p. Encoding is not a cleanser. G3 removes only the action's own evaluation variability. DEDUCED
5. **Cache.** The single result per key applies only to R and C(c) actions. A V action has a result *set* per key. A protected consumer can only get a V result through an explicit freeze pin committed by compare-and-set. There are no implicit cache hits across devices or time. DEDUCED
6. **Owners (finding 3).** There are 20 contract instances, each with one proposed accountable owner and an oracle shown to reject a violation. Four owners were previously unassigned and are listed as proposals for the user: decision function (quantum and tie keys), identity registry, observation store and promotion, and interface owner per type.
7. **CV (finding 4).** Observation ID = H(body). The body holds no lifecycle state and no self-reference. Run IDs are separate. Promotion is a batch-scoped, append-only, CAS-committed record covering the stated use. The quality rule and drift audits are predeclared and mandatory. Three rights gates (retain, reuse, distribute) are checked per source × artifact × operation × audience. DEDUCED
8. **Platform (finding 5).** No CPU/AMD/NVIDIA comparison exists. The statement "the fleet's outputs differ" is HYPOTHESIS. REPORTED and INHERITED source claims may motivate controls and experiments but **may not exclude, rank or certify** any candidate. DEDUCED
9. Recommendation: there is still **insufficient evidence to select** any quantum, endpoint convention, arithmetic mechanism, format or owner. The next steps are user owner assignment, methodology review of Z1a/Z1b, Z6, Z9 and Z10, and primary-passage inspection of the REPORTED sources.

## 2. Requirements and problem IDs
Carried from R-016c §2 (R-DET, E2–E4, E7, D3, R-SRC/D1, B3/B4, R-016 I1–I5, R-015 INV-G1–G6, W2-B-04). Added for this revision:
- R-LIC / D1–D5 (R-014b): rights per exact source, access route, operation, artifact and audience. Gates class 7 retention, reuse and distribution (finding 4).
- E7 review loop: this report answers R-016c-review findings 1–5.

## 3. Existing research and implementations: evidence status (finding 5)
No source was re-fetched for this revision. The R-016c sources are re-classified so that no claim is stronger than its evidence:

| Ref | What R-016c reported | Status now | Permitted use |
|---|---|---|---|
| [P2] PyTorch 2.15 Reproducibility | No guarantee across releases, commits or platforms. CPU vs GPU may differ even with identical seeds. Deterministic ops "often slower". | REPORTED (summarising fetch, version 2.15 page, passage not inspected verbatim) | It supports *no portability guarantee* and that *CPU/GPU disagreement is possible*. It does **not** establish that this fleet's outputs differ (HYPOTHESIS). It does not rank any specific inference path by speed: "often slower" is general framework guidance. |
| [H1] HIP 7.17.0 math API | Measured ULP tables over test ranges. Round-to-nearest-even default on AMD GPUs. Silent on contraction and denormals. | REPORTED | Measured errors only. **Not** a certified enclosure and **not** a fleet result. Says nothing about AMD defaults beyond the stated rounding-mode scope. Cannot certify or exclude a path. |
| [V1] Vulkan SPIR-V precision appendix | Rearrangement permitted unless NoContraction. Basic ops correctly rounded. | REPORTED (main-branch raw spec, version not pinned) | Motivates the K-14 execution-model scope. NoContraction alone cannot establish cross-platform identity. |
| [V2] Vulkan sampling chapter | Filtering precision set by subTexelPrecisionBits/mipmapPrecisionBits. LOD approximations. | REPORTED (first 100k of 156k characters, version not pinned) | Motivates the class 10 seam rule as a *control*. Not a measured difference on any device. |
| [N1], [N2] NVIDIA FP guide and CUDA appendix | Basic ops 0 ULP. libm bounds "not guaranteed". Contraction default. Atomic order varies. | INHERITED via R-016b | NVIDIA only. Never transferred to AMD. |
| [T1] GCC `-ffp-contract=fast` default | — | INHERITED via R-016b | Toolchain-specific control motivation only. |
| [J1], [J2], [U1], [RB1] | as R-016c §3 | REPORTED | Rules that a candidate format or release scheme must pin down. No selection. |
| [S1], [C1], [G1], [R4], [R5], [E1], [B1], [F1], Bazel/RE API/OCI, GERS/OSM | as R-016c §3 | INHERITED | as R-016c, with K-22 still in force. |

AMD and NVIDIA behaviour are kept separate throughout. AMD contraction, denormal and atomic-order defaults are **unverified**. NVIDIA statements are INHERITED and apply to NVIDIA only. No empirical CPU vs AMD vs NVIDIA comparison exists in the project. DEDUCED

## 4. Candidate approaches: revised contract framework and deltas

### 4.0 Framework revisions (replace R-016c §4.0 "Taint rule"; the rest of §4.0 is carried)

#### 4.0.1 Root invariant and the single authoritative mechanism (finding 2)
**Root invariant (DEDUCED).** Every protected observable is a function of frozen, digest-pinned inputs alone. So any conforming rebuild reproduces it byte for byte, or it is itself a frozen digest pinned in the protected manifest. Nothing else may decide its bytes, including timing, device, cache-hit order or which accepted variant happened to be stored.

**Mechanism: the variability attribute ρ, computed over the full dependency graph.** One rule replaces R-016c's class-label edge list:
- Lattice: `R` (reproducible on any conforming worker) < `C(c)` (byte-reproducible within execution class c only) < `V` (variable: P-BOUNDED, P-STAT, P-PERC, or no proven property). C(c1) ⊔ C(c2) = V for c1 ≠ c2.
- Every action a has its own property π(a) ∈ {R, C(c), V}. It is R only if a claims P-EXACT-ANY under G1, or under G2/G3 with every decision certified for the actual execution model (sec. 4.0.5).
- **Propagation:** ρ(output of a) = π(a) ⊔ ⨆ ρ(input) over **every** declared input. Declared inputs include parameters, code, model weights, registry state and the prior status-log head. ρ is computed by fixpoint over the whole graph, with no limit on hop count.
- **Pinned inputs:** an input referenced by a freeze pin (sec. 4.0.3) enters with ρ = R relative to its pinned digest.
- **The only two cleansers:**
  - (a) **Freeze.** The output's identity becomes its digest, recorded in a freeze pin in M_p.
  - (b) **Recorded insensitivity proof** for a *specific* (edge, protected observable) pair. It shows that every admissible upstream variation leaves that observable's bytes unchanged. A G2 margin argument counts as (b) only if the admissible variation envelope is itself proven for the actual execution model and not merely sampled. A finite test can falsify (b) but cannot certify it (W2-B-04).
- **Not cleansers (K-25):**
  - Canonical encoding. Encoding is an R action, so ρ(encode(x)) = ρ(x): a V payload canonically encoded is still V.
  - Hashing.
  - Re-quantization. It can flip when variants straddle a cell boundary (K-18).
  - A quality tolerance.
  - G3 applied to variable inputs. G3 makes the *evaluation* of a decision on given inputs authoritative, which removes π-variability. It does not make the decision invariant when the *inputs* differ, so it leaves input ρ unchanged.

#### 4.0.2 Protected observable set and its check
The protected set 𝒫 is declared, digest-frozen before any rebuild or audit run, and owned by the class 6 owner (sec. 4.12). It contains at least:
- class 1 decisions in authoritative products
- class 2 feature IDs, action keys, blob digests, observation IDs and release IDs
- class 3 shared positions
- class 4 canonical bytes of any protected value
- class 5 release manifest and every object it lists
- class 6 protected product list P (by product)
- class 9 boundary vertices
- class 10 **decoded delivered** seam texels, at every mip level and after any block-compression decode
- the protected manifest **M_p** itself

**Check (DEDUCED):** ∀ o ∈ 𝒫: ρ(o) = R, or o is a freeze-pinned digest. The audit (Z6) computes ρ on the artifact graph, not on class labels, so a V payload hidden behind canonical encoding, or behind several R hops, is still caught.

**Mixed products.** A product whose bytes combine R and V parts (a texture tile with exact seams and device-dependent interior) has ρ = V *as a whole*. Its own digest can be in 𝒫 only through a freeze. Its R sub-observable (the decoded seam texels) can be in 𝒫 only if it is extracted as its own artifact with ρ = R. That requires either a codec-level insensitivity proof that decoded seam values do not depend on interior texels, or a delivery layout in which no compression block or mip footprint mixes seam and interior. Otherwise the seam is V and must be frozen (sec. 4.10).

**Protected manifest M_p.** M_p lists only R outputs and freeze pins. V products that are not frozen go in a separate, non-protected *variable-products index* and are never part of M_p's digest. A rebuild reproduces M_p by reusing freeze pins, never by re-running V actions. This replaces the R-016c §4.6 wording "the release-manifest digest is equal", which was undefined for V products.

#### 4.0.3 Cache, reuse and freeze semantics (replaces R-016c §4.2 (A) single-result clause for non-R actions)
- **R actions and C(c) actions** (c in the key): exactly one result digest per action key. A second, different digest for the same key is a **defect**. On a defect: keep both result records, quarantine the key, fail closed for every consumer, and report. Last-writer-wins is forbidden. For C(c), divergence also falsifies the P-EXACT-CLASS claim for c.
- **V actions:** the action key k identifies the *request*, not the result. The store keeps a **result set**: records (k, run_id, device class and runtime identity, output digest, acceptance-evidence digest). Several distinct accepted digests for one k are legal and are all retained.
  - **No implicit reuse.** A cache lookup for a V action never returns "the" result of k to a protected consumer. A protected consumer can only reference a V result through a **freeze pin** f = (slot, k, output digest, run_id, device record, acceptance-evidence digest, authorizer, prior M_p-slot value).
  - **Freeze commit.** Only the freeze authority (the owner of the producing contract, sec. 4.12) commits pins, by compare-and-set on the M_p slot against the expected prior value. Concurrent freezes of one slot: exactly one commits and the other is rejected and recorded. A retry with identical content is idempotent.
  - **Selection.** Choosing which accepted digest to pin is an explicit, recorded act. It is never decided by cache-read order or timing. Its outcome is immutable thereafter, and later builds are reproducible relative to it.
  - **Cross-device.** A V result from device class A reaches a build on device B only through a pin, which records A. An unpinned cross-device hit is rejected.
  - **Unpinned rebuild.** If a protected output depends on a V action and no pin exists, the build fails closed for that output. It does not silently re-run and substitute.
- **Non-protected V consumers** (previews, quality reports) may use any result in the set if they record which run_id they used.

#### 4.0.4 Contract-instance rule (finding 3)
A contract instance is *tested* only when:
- (i) exactly one accountable owner is assigned (a role, not "WSa or WSb");
- (ii) the record and interface authority is named;
- (iii) the oracle is independent of the candidate;
- (iv) the oracle has been shown, before the comparative run, to **reject** a deliberately violating fixture (fail-first or greenfield invalid fixture).

An instance missing any of (i)–(iv) can produce research observations but **cannot pass or rank** a candidate.

#### 4.0.5 Evidence-to-decision rule (finding 5)
- Only two kinds of claim may be used to exclude, rank or certify a candidate:
  - LOCAL-MEASURED results on the stated scope;
  - PUBLISHED claims whose exact, version-scoped primary passage has been inspected and quoted.
- REPORTED and INHERITED claims, HYPOTHESIS, SPECULATION and UNVERIFIED items may only motivate controls, fixtures and experiments.
- A comparison row resting only on these is marked "insufficient evidence".
- CPU-only tests certify nothing about GPU behaviour. A test on one device certifies nothing about another vendor or device class.

### 4.1 Class 1 deltas
- **Cross-platform bullets** (replacing R-016c §4.1 "Cross-platform"):
  - The flip-rate figure Δ/q ≈ 1.2e-4 per disagreeing coordinate (q = 2^-17 m, Δ = 1 ulp at 6.4e6 m) is an **ESTIMATE conditional on the true value's phase within a quantization bin being uniform and independent of the discrepancy**. Real data may concentrate near boundaries (K-12: mass unmeasured).
  - Contraction and rearrangement items are REPORTED/INHERITED motivation for controls (sec. 3), not evidence of fleet behaviour.
- **Acceptance (b), replaced:**
  - 100 % agreement with the **independent homogeneous big-integer oracle** (sec. 8 Z1a/Z1b). Exact-value candidates are checked by value, sign-only candidates by sign, including 0.
  - The domain endpoint convention is declared per run. Inputs outside it must be rejected, not evaluated.
- **Acceptance (f), scoped:** "0 differences across ≥ 2 compilers × contraction on/off × baseline/AVX2" certifies only the CPU execution models actually run. Each GPU path needs its own device-class run (sec. 4.0.5).
- Oracle rejection proof (4.0.4 iv): the naive-double fail-first (d) and the explicit overflow witness (e) are kept. Every fail-first target must be a **pre-validated witness**, i.e. confirmed by the oracle to exercise the failing condition (sec. 5.2.4).

### 4.2 Class 2 deltas
- Instances are split into F (feature ID), A (action key), B (blob digest), O (observation ID) and R (release ID). Each has its own owner and oracle (sec. 4.12).
- Invariant (A) is restated:
  - for R/C(c) actions, an output digest change without a key change is a defect;
  - for V actions, multiple digests per key are legal and governed by sec. 4.0.3.
- Acceptance adds the Z9 fixtures: same-key divergence on an R action → quarantine; same-key divergence on a V action → both retained, neither consumed without a pin; c stripped from a C(c) key → the mutation test detects it.

### 4.3 Class 3 deltas
- **Ownership oracle:** an ownership map from boundary segment to exactly one owner, computed by a canonical rule independent of the closed geometric regions (W2-B-05). It is checked by a separate validator.
- **Added rejecting fixtures:**
  - a segment claimed by two owners (double claim) → reject;
  - a segment with no owner → reject;
  - a neighbour recomputing a shared position instead of referencing it → reject (the byte comparison against the owner's digest fails).

### 4.4 Class 4 deltas (reviewer gap: legal round-trip vs forbidden values)
- Each schema declares **one** policy, REJECT or CANONICALIZE, and the fixture sets are partitioned to match:
  - **L (legal canonical values):** decode∘encode = id on canonical bytes, and encode∘decode = id on L. Only L is used in round-trip fixtures.
  - **N (legal value, non-canonical bytes):** reordered keys, non-shortest integers, indefinite lengths, trailing bytes. The decoder rejects them 100 %. Under CANONICALIZE, a separate, versioned, logged canonicalizer maps N to L. The canonicalizer is an R action with its own version in action keys. The encoder still rejects N.
  - **X (schema-forbidden values):** for example −0 or NaN if the schema forbids them. The encoder and decoder reject X 100 % under either policy. X never appears in a round-trip set.
- This removes the R-016c §4.4 vs Z2 conflict, where −0 and NaN appeared in both the round-trip and the rejection lists.

### 4.5 Class 5 deltas (trust and freshness)
- **Trusted manifest reference.** The client verifies the release manifest against a trust anchor provisioned out of band, not against anything served by the mirror that serves the blobs. The mechanism (pinned key, pinned root digest, threshold signatures) is **open**.
  - **Trust assumption:** the anchor and its provisioning channel are not controlled by the mirror.
- **Rollback and freshness state.** The client persists the highest trusted release version and the metadata expiry time durably, so they survive client restart.
  - If freshness stays in the invariant, expiry is **mandatory**, not "if adopted".
  - If the project drops freshness, the invariant must drop it too and state the freeze-attack residual.
  - **Residual trust assumption:** loss or tampering of the client's persisted state is outside this contract.
- **Added rejecting fixtures:**
  - a self-consistent substituted manifest plus blobs (all digests agree with each other, but the manifest is not authorized by the anchor) → reject;
  - expired metadata → reject;
  - a replay of older, validly authorized metadata after a client restart → reject;
  - a pointer naming a manifest with a lower version → reject.

### 4.6 Class 6 deltas
- **Protected product list P.** P is declared and digest-frozen **before** any rebuild run, together with 𝒫 (sec. 4.0.2). Adding or removing a product changes P's digest and needs owner sign-off.
- **Manifest treatment.** "Release-manifest digest equal across clean, cached and incremental builds" becomes "**M_p digest** equal". V products appear only via freeze pins or in the variable-products index.
- **RE API double execution** [INHERITED via R-016]: for R/C(c) actions, divergent digests → defect (sec. 4.0.3). For V actions, both results are retained, and neither enters M_p without a pin.

### 4.7 Class 7: CV inference, contract rewritten (finding 4)
**Root invariant (DEDUCED).** A compile consumes an observation's bytes only if:
- an authorized, unrevoked promotion record whose scope covers this product and use includes that observation; and
- the rights records for every input source permit the operation for the audience; and
- both facts are pinned in M_p as of a recorded status-log head.

**(a) Non-reproducibility.** Inference is **not** promised to be rebuild-reproducible across releases, platforms or devices. Basis: [P2] REPORTED. That the fleet's CPU, AMD and NVIDIA outputs actually differ is **HYPOTHESIS** until measured.

**(b) Immutable observation body B** (content-addressed; observation_id = H_alg(canon(B))). B contains only facts fixed at production time:
- payload digest; payload schema ID and version, **including spatial registration**: frame/CRS reference by version, grid or geometry encoding, units, pixel-to-ground transform;
- **ordered input lineage**: input digests in canonical order, each with source ID, acquisition ID and acquisition/source release version;
- preprocessing code and configuration digest (tiling, stride, resampling, normalization);
- inference code/architecture digest, weights digest, post-processing configuration digest (score thresholds, NMS, vectorization);
- runtime identity (framework, kernel library, driver versions, determinism flags), device class (vendor, model, driver), precision mode;
- seeds and batch policy;
- raw scores **and** derived labels (both frozen);
- references to input rights records. These are references, not a rights decision.

B contains **no** observation ID, **no** lifecycle state, **no** acceptance verdict and **no** timestamp of promotion. That removes the self-reference and keeps B immutable under promotion. Rejecting fixture: a body containing any of these fields is rejected.

**(c) Run/attempt identity.** Every execution writes a run record (run_id allocated uniquely per attempt, not content-derived; host; start and end; exit status; log digest; produced observation_id or failure).
- An identical rerun yields a **new run_id and the same observation_id**. This corrects R-016c §4.7(d) (K-26).
- A differing rerun yields a new observation_id.
- Repeatability evidence is the multiset of observation_ids per configuration across runs.

**(d) Append-only status log.** The single promoter appends three kinds of record:
- **promotion** P = (batch-set digest over the sorted observation_ids; configuration identity; acceptance-protocol ID and version; truth-set digest; acceptance-evidence digest; decision outcome; **scope** = list of (product, use, region cohort) slots; rights-record references for retain/reuse/distribute; promoter; expected prior log head);
- **supersession** S = (old P, new P, reason, evidence);
- **quarantine** Q = (P or observation_ids, triggering audit, action).

Lifecycle state is *derived* by folding the log. It is never stored in B.

**(e) What a promotion covers.**
- Exactly the observation_ids in its batch-set digest.
- Only those produced by the one configuration identity it names, from inputs inside the protocol's declared **reference population**, for the slots in its scope.
- An observation outside the batch, from another configuration, outside the population or used for another slot is **not covered**.
- A batch partly outside the population is rejected whole, unless the protocol declares strata as independent promotion units in advance.

**(f) Atomic commit, retries, competition.**
- The promoter appends P by compare-and-set on the expected prior log head.
- P's content digest (excluding the sequence number) makes a retry idempotent: the existing identical record is detected and no duplicate is written.
- At most one *active* promotion per slot. A second one for the same slot needs an S record referencing the first, also committed by CAS.
- Two concurrent promoters: one commits and the other's CAS fails and is recorded.

**(g) What the manifest pins.** M_p pins:
- the status-log head sequence number and digest at freeze time;
- the promotion record IDs consumed;
- the rights-record versions.

The compile checks, as of that head, that each consumed observation_id ∈ some pinned active P whose scope covers the consuming product and use, and that no Q covers it. Later Q or S records affect only later manifests. Published releases stay immutable (class 5).

**(h) Quality decision rule (predeclared, P-STAT).** Before any evaluation, the protocol record (owned per sec. 4.12) fixes:
- task metric(s) per class;
- the reference population and its stratification (region, sensor, season, resolution);
- the truth-set digest and labelling protocol;
- **holdout and leakage controls**: truth inputs disjoint from training inputs by digest and by spatial blocking and temporal holdout declared in advance. Rejecting fixture: an overlap → protocol invalid, no promotion;
- sample size from a stated power target;
- the confidence method;
- the decision rule: promote iff the lower one-sided confidence bound ≥ threshold for every required class, with a stated multiplicity treatment;
- failure actions: reject the batch, record it, allow no partial promotion unless strata were predeclared.

Numbers are set by the owner, not here. Population-level evidence authorizes individual observations only through (e).

**(i) Drift: mandatory if F5 is chosen; explicitly excluded if F1 alone is chosen.** "Optional" is removed. If drift is part of the guarantee, the protocol predeclares:
- **D1, fixed-input repeatability:** rerun the promoted configuration on a pinned canary input set. Comparator: digest equality if P-EXACT-CLASS is claimed, otherwise a disagreement rate against the baseline run multiset with a predeclared bound.
- **D2, representative-data quality audit:** a fresh truth sample from the current input population, judged by the same decision rule as (h).
- **Cadence:** on every new source release feeding the slot, and at a fixed interval.
- **Actions:**
  - a D2 failure writes a Q record for the affected P. New manifests may not consume it, and pinned observations already in published releases are retained and flagged in the next release notes;
  - a D1 failure on a P-EXACT-CLASS claim falsifies that claim, and the slot falls back to F1 semantics with Q pending review.

Supersession requires a new P that passes (h). It does **not** require a drift failure, which removes the R-016c contradiction (§4.7 vi vs F5).

**(j) Rights gates (R-014b vocabulary RESOLVED / UNCLEAR-BLOCKING / UNCLEAR-NONBLOCKING; non-legal-advice).** Rights are recorded per (input source, access route, artifact type ∈ {raw scores, labels, masks, derived geometry or attributes}, operation, audience):
- **R1 retain.** Persisting real-data observations beyond the permissions of the research access needs R1 = RESOLVED for each input source and artifact type.
- **R2 reuse.** Consuming observations into a product needs R2 = RESOLVED for that product. The compile refuses otherwise.
- **R3 distribute.** Including a product derived from observations in a release for an audience needs R3 = RESOLVED for that audience. The release manager refuses otherwise.

Inherited obligations (attribution, share-alike, notices) propagate as obligation records into the release manifest.

**Current state:** R-014b rates "CV outputs across jurisdictions" and in-house Mapillary detections UNCLEAR-BLOCKING. So under this contract R1/R2/R3 are **blocked** for real data today. Synthetic and toy data are unaffected. The proposed rights-record owner is WS14 (sec. 4.12).

**(k) Failure cases:** carried from R-016c §4.7, plus:
- a promoter crash between the evidence write and the P append: evidence is orphaned and harmless, and the retry is idempotent;
- a truth set edited in place: the digest mismatch invalidates P;
- an input re-issued under the same name: identified by digest only.

**(l) Acceptance (replaces R-016c §4.7 i–vi).**
- (i) Record validator: rejects bodies missing any single required field, and bodies containing lifecycle or ID fields.
- (ii) An identical rerun gives the same observation_id and a new run_id.
- (iii) Compile from pinned observations is byte-identical on ≥ 2 CPU configurations with the inference runtime absent. This certifies plumbing only, not GPU behaviour.
- (iv) The quality rule (h) is applied exactly as predeclared.
- (v) If D1/D2 are adopted, they run on cadence and every failure produces Q.
- (vi) The Z10 negative fixtures are rejected 100 %.

Report-only repeatability numbers (R-016c v) are kept as measurements and may not rank devices (sec. 4.0.5).

### 4.8 Class 8 deltas
Before any **comparative** run the experiment record must fix:
- the candidate set;
- the independent reference;
- the sampling plan (strata, seeds, case counts);
- the uncertainty method;
- the **stopping rule**.

Rejecting fixture: a record missing any of these is refused by the validator.

### 4.9 Class 9 deltas
- The validator is bound to the product's declared semantics (watertight or not, manifold or not, allowed degeneracies). It is also bound to the declared **LOD interface semantics**: which vertices are shared between LOD levels and between neighbours.
- Boundary vertices are in 𝒫 (sec. 4.0.2).
- Rejecting fixtures:
  - a non-manifold edge in a product declared manifold → reject;
  - an LOD boundary vertex differing by one quantum from canonical → reject.

### 4.10 Class 10 deltas
- **Seam observable redefined.** The protected seam observable is the **decoded, delivered** seam texels, at every mip level, after any block-compression encode and decode, as the client would sample them. Pre-encode equality is insufficient: a compression block or mip footprint that mixes seam and interior texels can make decoded seams differ while pre-encode seams match.
- **Mixed tiles:** sec. 4.0.2. The tile digest is V unless frozen.
- **Variable interior outputs** follow sec. 4.0.3. Device class is recorded in the result record, and reuse across devices happens only by pin.
- **Seam path rule (replaces R-016c §9 rec. 3):** any sampler, math library or GPU path may produce a protected seam observable only if that observable has a G1–G4 guarantee or a recorded insensitivity proof covering the actual execution model. Otherwise it is frozen. There is no blanket exclusion and no blanket permission.
- **Hardware negative control.** Run only on a **pre-validated witness**: a seam fixture shown on the CPU reference to change under the variation class being probed, for example emulated reduced sub-texel precision. A GPU run that shows no difference on an unvalidated fixture is uninformative. GPU results apply only to the device class run (sec. 4.0.5).
- Acceptance adds:
  - decoded seam texels byte-equal across neighbours and ≥ 3 partitions at every mip level;
  - a rejecting fixture: a compression block straddling the seam with a perturbed interior must change the decoded seam. This shows the check is sensitive, after which that layout is rejected.

### 4.11 Class 11 deltas
- **Depth-fighting acceptance.** On a camera/device/scene case list frozen before the run, depth-fighting rate = the fraction of pixels where two surfaces separated by ≥ s_min (declared world distance) are drawn in the wrong visibility order relative to the reference, counted per frame and as frame-to-frame flips over a declared camera path. Accept iff ≤ the threshold declared in advance per device class.
- **Reference defined independently.** Visibility and screen positions come from a separate code path: CPU double-precision projection with exact ordering, computed from the canonical geometry. It is not the candidate shader recompiled in float64.
- Rejecting fixture: two surfaces at separation just below the candidate's predicted depth resolution must register depth-fighting. If not, the metric is insensitive and the run is BLOCKED.

### 4.12 Contract instances: owner, authority, oracle, rejecting fixture (finding 3)
**Every owner below is a PROPOSAL requiring user assignment.** ★ marks the four previously unassigned owners (R-016c §10) that the reviewer and dispatch require to be listed explicitly. Each rationale cites the BACKLOG workstream scope.

| # | Contract instance | Proposed single accountable owner | Record / interface authority | Independent oracle | Fixture showing the oracle rejects |
|---|---|---|---|---|---|
| 1 | ★ Class 1 decision function: quantization, endpoint convention, tie keys | **WS15** (geodesy, coordinates, indexing; owns B3/B4/E4). WS16 implements and reads | Decision-function spec and version; WS16 may not alter it | Homogeneous big-integer oracle (Z1a/Z1b); exact rational snap oracle | Explicit width witnesses; naive-double near-tie flip; out-of-domain endpoint input |
| 2 | ★ Class 2F persistent feature IDs and lineage | **WS02** (fusion, conflation, identity, D1–D3) as identity-registry owner. The corrections layer writes correction records keyed to IDs but cannot allocate IDs. The manifest pins registry state | Append-only lineage log; allocation API | Lifecycle model checker separate from the registry code (Z5) | Duplicate allocation after crash; reused tombstoned ID; dangling successor |
| 3 | Class 2A action keys | WS16 build-system owner | Action-key schema | Mutation tester (Z9 and R-016c §4.2) | Undeclared-input canary; c stripped from a C(c) key |
| 4 | Class 2B blob digests | WS17 storage/CAS owner | Digest algorithm tag and CAS write API | Re-hash by a second implementation | Bit-flipped blob; wrong algorithm tag |
| 5 | Class 2O observation IDs | Same owner as #9 | Body schema (sec. 4.7 b) | Recompute H(canon(B)) | Body with an embedded lifecycle field or ID |
| 6 | Class 2R release IDs | Same owner as #13 | Release-manifest schema | Recompute the manifest digest | Mutable tag used as an ID |
| 7 | ★ Class 3 interface owner, **per interface type** | road–terrain: **WS03** (alignment first, terrain derived; BACKLOG Q2); road–bridge: **WS04**; terrain–wall/cutting: **WS06**; water–terrain/coast: **WS07**; tunnel–terrain: **WS05**; domain/partition seams and units/frames registry: **WS15** | Interface record per type (units, frame, epoch, version) | Separate ownership-map validator; byte compare against the owner's digest | Double claim; unowned segment; recomputed shared vertex; mislabelled unit or epoch |
| 8 | Class 4 schemas, per family | canonical world data: **WS01**; build, manifest and record schemas: **WS16**; interop exports: **WS19** | Schema registry per family; policy REJECT or CANONICALIZE | Second independent encoder (Z2) | N and X sets (sec. 4.4) |
| 9 | ★ Class 7 observation store, status log and promoter | **WS02** as store and promotion owner (observations feed fusion). Producer is WS09 (street-level CV) or another CV stream. The acceptance protocol and truth sets are authored by **WS20** as the independent oracle provider | Body schema, run records, status log, slot registry | WS20 protocol (sec. 4.7 h), independent of the producer | Z10 fixtures |
| 10 | Class 7 rights records (R1/R2/R3) | **WS14** (datasets, licensing, redistribution, D1–D5) | Rights record per source × artifact × operation × audience | R-014b status table, reviewed by a non-author | UNCLEAR-BLOCKING record must block consumption and release |
| 11 | Class 5 release pointer and manifest authorization | **WS16** (distribution is in its scope). WS17 owns durability of the stored bytes | Release pointer, manifest, trust anchor provisioning (mechanism open) | Client-side verifier against the anchor | Self-consistent substituted manifest; expired; replay after restart; rollback |
| 12 | Class 5 client freshness state | WS18 (client) | Persisted highest version and expiry | Restart-replay harness | Replay after restart |
| 13 | Class 6 rebuild, P and 𝒫 lists, M_p | WS16 build-system owner | P, 𝒫, M_p, freeze-pin commits for R products | **WS20** independent rebuild verifier (separate harness) | Undeclared-input canary; contraction-fast sensitivity fixture; unpinned V dependency |
| 14 | Variability audit (sec. 4.0.1–4.0.2) | WS16 | ρ annotations per action | Z6 auditor implemented separately from the build scheduler | Z6 forbidden set |
| 15 | V-action freeze pins (non-CV) | Owner of the producing contract (e.g. #18, #20) | Pin record and M_p slot (CAS) | Z9 harness | Concurrent freeze; unpinned cross-device hit |
| 16 | Class 8 experiment records | **WS20** owns the record schema and validator. The experiment author is accountable per record | Experiment record | Record validator; re-run by a different agent | Missing seed, stopping rule or reference |
| 17 | Class 9 derived geometry | **WS16** (offline derivation); WS18 declares LOD interface semantics as an interface input | Derivation parameters; LOD interface record | WS20 validator bound to declared semantics | Non-manifold edge; boundary vertex off by one quantum |
| 18 | Class 10 texture bake and seams | **WS12** (materials, procedural detail; offline). Grid alignment comes from WS15 | Sampler declaration; seam extraction | CPU reference sampler (separate code) | Straddling compression block; pre-validated seam witness |
| 19 | Class 11 client rendering | **WS18** | Device-class and camera envelope list | Independent CPU double-precision reference (sec. 4.11) | Sub-resolution separation fixture |
| 20 | Class 1 matching decisions (rule-based) | Same owner as #2 for continuity rules | Matching rule version | Exact re-evaluation on canonical inputs | Near-threshold float score must route to class 7 |

Other ownership conflicts from R-016c §7 are resolved *as proposals* in the table above. They remain proposals: release manager vs storage (#11 vs #4), CI WS16 vs WS20 (#13), derivation WS16 vs WS18 (#17), texture WS12 vs WS18 (#18) and schema registry (#8).

## 5. Comparative evaluation

### 5.1 Corrections ledger: amendments and additions (K-01..K-22 otherwise carried from R-016c §5.1)
| # | Amendment (per reviewer audit or this revision) | Basis |
|---|---|---|
| K-02 | 221 / **277** (not 278) at 1 nm are *sufficient expansion budgets* with actual K, not minimal signed widths. Witnesses at 1 nm need 214/267 bits (reviewer rows) and 216/272 bits (sec. 5.2.3 witnesses), so they exceed 192/256 | LOCAL-MEASURED arithmetic |
| K-03 | Endpoint repaired: at 2^-17 m both conventions give 127 for the orient3d expansion. The strict 2^-18 m **final-value** result (128 bits, modular evaluation) is kept separate. It is a determinant-width result with no verdict on other sign-only algorithms | Reviewer; sec. 5.2 |
| K-08 | The same scoping applies to R-015 X7's "RTC 1 mm at 8 km" clause: HYPOTHESIS per named algorithm, range, transform and metric | Reviewer audit |
| K-09 | Keep a separate integer round-trip injectivity and domain test, and declare tie behaviour (round-half rule) in the decision-function spec (#1) | Reviewer audit |
| K-10 | Replaced by per-predicate tables (sec. 5.2.5). At 2^-17 m, origin-side also fits int128, orient2d fits at much finer quanta, and coarse quanta admit lifts (insphere expansion fits int128 at 1 m, under both conventions) | LOCAL-MEASURED arithmetic |
| K-11 | Predefine separate metrics for geographic containment, logical hierarchy and cover excess. Use a coverage and ownership oracle separate from the candidate | Reviewer audit |
| K-13 | Certification may use any validated enclosure that covers the *actual execution model* | Reviewer audit |
| K-14 | Scoped: bit-reproducibility of float code holds only relative to a **fixed, fully specified numerical execution model**: effective evaluation order after compiler and driver transformation, intermediate formats, contraction, rounding mode, subnormal/FTZ/DAZ handling, exceptional values and library implementations. NoContraction ([V1], REPORTED) addresses one rearrangement class and cannot establish cross-platform identity | Reviewer finding 5 |
| K-17 | A deterministic function of the full canonical input set removes order dependence but stays sensitive to coordinate perturbation | Reviewer audit |
| K-18 | Qualified: re-quantizing *divergent* values can flip if they straddle a boundary. Certified same-cell paths (a G3 enclosure wholly inside one cell, on canonical inputs) are preserved | Reviewer audit |
| K-19 | Any scorer with an authoritative decision guarantee under G1–G3 on canonical inputs may be class 1. A variable scorer without one is frozen (class 7). Observation and release identities are separately scoped kinds (sec. 4.12 #5, #6) | Reviewer audit |
| K-20 | Needs the trust and freshness acceptance of sec. 4.5 | Reviewer finding 3 |
| K-21 | HIP tables are measured errors, not a validated enclosure and not a fleet result. AMD and NVIDIA kept separate | Reviewer finding 5 |
| K-22 | Candidate-specific idempotence is required for the actual repeated operation and supported domain | Reviewer audit |
| **K-23** (new) | R-016c §5.2 decimal-quantum rows used rounded-up m. With actual K: 0.1 mm → 77/116/113/154/194 (R-016c 78/118/115/157/198); insphere 1 mm 177, 1 µm 227, 1 nm 277 (R-016c 178/228/278) | LOCAL-MEASURED arithmetic |
| **K-24** (new) | R-016c §1.4 and §5.2: inclusive 130/173/218 at 2^-17 m and the claim that wrapping is needed there are withdrawn. Inclusive values are 127/169/213, and wrapping is unnecessary for the difference expansion at 2^-17 m | Reviewer finding 1; LOCAL-MEASURED |
| **K-25** (new) | R-016c §4.0 taint exception (c), G3, does not cleanse input variability. Encoding is not a cleanser (sec. 4.0.1) | Reviewer finding 2; DEDUCED |
| **K-26** (new) | R-016c §4.7(b) self-referential observation ID and in-body lifecycle state; §4.7(d) "a re-run creates a new observation". Replaced by sec. 4.7 (b)–(d) | Reviewer finding 4 |
| **K-27** (new) | R-016c §4.7 and §4.10 "CPU, AMD and NVIDIA outputs differ" → HYPOTHESIS; §9 rec. 3 blanket exclusion → per-observable guarantee (sec. 4.10) | Reviewer finding 5 |
| **K-28** (new) | R-016c §5.2 "m changes between conventions only for dyadic quanta". With actual K the conventions always differ by one quantum, but **widths** change only at dyadic quanta in the tested set (sec. 5.2.1) | LOCAL-MEASURED |

### 5.2 Predicate widths, recomputed (finding 1)
Scripts are in the scratchpad (`w16d.py`, `wit16d.py`, `search16d.py`, `final16d.py`, `kmax16d.py`, `inter16d.py`), all `python3 -I`, exact Python integers. They are not retained as project evidence beyond the numbers below, which Z1 must reproduce.

**Conventions.** Domain |x| < 2^23 m (strict) or |x| ≤ 2^23 m (inclusive). In quanta, E = 2^23/q is an integer for every listed quantum. Strict K = E − 1, inclusive K = E, and D = 2K bounds translated differences. For an inclusive magnitude bound |v| ≤ B, the signed width is 1 + bitlength(B). For a value v, the *exact* signed width needed is bitlength(v)+1 for v > 0 and bitlength(|v|−1)+1 for v < 0.

#### 5.2.1 Expansion bounds (translated sum-of-terms, no wrapping)
Bounds: orient2d 2D², orient3d 6D³, origin-side (untranslated) 6K³, incircle 12D⁴ (lift ≤ 2D²), insphere 72D⁵ (lift ≤ 3D²). Every intermediate product and partial sum in these expansions is bounded by the same B. Labels: **bounds, sufficient for this expansion, not minimal widths.** LOCAL-MEASURED arithmetic

| Quantum | Convention | K | o2d | o3d | side | incircle | insphere |
|---|---|---:|---:|---:|---:|---:|---:|
| 1 mm | strict / incl | 8 388 607 999 / 8 388 608 000 | 70 / 70 | 106 / 106 | 103 / 103 | 141 / 141 | 177 / 177 |
| 0.1 mm | strict / incl | E−1 / E | 77 / 77 | 116 / 116 | 113 / 113 | 154 / 154 | 194 / 194 |
| 2^-14 m | strict / incl | 2^37−1 / 2^37 | 78 / **79** | 118 / 118 | 115 / 115 | 157 / 157 | 198 / 198 |
| **2^-17 m** | strict / incl | 2^40−1 / 2^40 | **84 / 85** | **127 / 127** | **124 / 124** | **169 / 169** | **213 / 213** |
| 2^-18 m | strict / incl | 2^41−1 / 2^41 | 86 / 87 | 130 / 130 | 127 / 127 | 173 / 173 | 218 / 218 |
| 1 µm | strict / incl | E−1 / E | 90 / 90 | 136 / 136 | 133 / 133 | 181 / 181 | 227 / 227 |
| 1 nm | strict / incl | E−1 / E | 110 / 110 | 166 / 166 | 163 / 163 | 221 / 221 | 277 / 277 |

The 2^-17 m row reproduces the reviewer's table exactly. R-016c's 130/173/218 equal the **2^-18 m** row. That is the result of substituting m = 41 into the strict formula (K-24). Translated Hadamard at 2^-17 m inclusive: (√3·2^41)³ = 2^125.377…, which fits 127 signed bits (reviewer). Recomputed exactly: |det| < 2^126, so the signed width is 127.

#### 5.2.2 Final-value bounds (what a modular, wrapping evaluation must represent)
If every operation is performed modulo 2^w (ring operations only) and the true final value v satisfies −2^(w−1) ≤ v ≤ 2^(w−1)−1, the result is recovered exactly. In C/C++ this needs unsigned or explicitly wrapping arithmetic, because signed overflow is UB (DEDUCED, carried). Final-value maxima over the domain box:
- orient2d: **max = 4K²** (proven: |det| with rows (1, x/K, y/K) is multilinear in entries, so the maximum is at ±1 entries, and the 3×3 ±1 maximum is 4).
- orient3d: **max = 16K³** (proven: Hadamard with row norms ≤ 2 gives ≤ 16K³. Alternating cube corners attain it. Swapping two vertices reverses the sign).
- origin-side (untranslated 3×3): **max = 4K³** (proven, as for orient2d).
- incircle (lifted 4×4 homogeneous): **8K⁴ ≤ max ≤ 49K⁴**. The witness was found by search and re-evaluated exactly. The upper bound is Hadamard with normalized row norm² ≤ 1+1+1+4 = 7. The exact maximum is unproven.
- insphere (lifted 5×5): **48K⁵ ≤ max ≤ 13^2.5·K⁵ ≈ 609.3K⁵**. Same method, row norm² ≤ 13. Unproven.

| Quantum | Conv. | o2d | o3d | side | incircle [witness, bound] | insphere [witness, bound] |
|---|---|---:|---:|---:|---|---|
| 1 mm | s / i | 69 / 69 | 104 / 104 | 102 / 102 | [136, 139] both | [172, 176] both |
| 0.1 mm | s / i | 76 / 76 | 114 / 114 | 112 / 112 | [150, 152] both | [189, 192] both |
| 2^-14 m | s / i | 77 / 78 | 116 / 117 | 114 / 115 | [152, 155] / [153, 155] | [192, 196] both |
| 2^-17 m | s / i | 83 / 84 | 125 / 126 | 123 / 124 | [164, 167] / [165, 167] | [207, 211] both |
| 2^-18 m | s / i | 85 / 86 | **128 / 129** | 126 / 127 | [168, 171] / [169, 171] | [212, 216] both |
| 1 µm | s / i | 89 / 89 | 134 / 134 | 132 / 132 | [176, 179] both | [222, 225] both |
| 1 nm | s / i | 109 / 109 | 164 / 164 | 162 / 162 | [216, 219] both | [272, 275] both |

The figures assume the worst orientation (the positive value). Consequence, as the reviewer stated and now reproduced: at 2^-18 m, **strict** endpoints fit signed 128 for orient3d under a suitable modular evaluation. **Inclusive** endpoints admit +2^127, which a signed 128-bit result cannot represent. The opposite orientation gives −2^127, which it can. So a sign test fails in exactly one orientation, which makes it a fail-first witness. DEDUCED / LOCAL-MEASURED

#### 5.2.3 Witnesses (LOCAL-MEASURED, exact homogeneous big-integer evaluation)
| Witness (query first where lifted) | 2^-17 strict | 2^-17 incl | Note |
|---|---:|---:|---|
| incircle, reviewer rows: query (0,0); (K,0),(0,K),(−K,0) → 2K⁴ | 162 | 163 | R-016c's 162 is correct for strict |
| insphere, reviewer rows: query (0,0,0); (K,0,0),(0,K,0),(0,0,K),(−K,0,0) → 2K⁵ | 202 | 203 | R-016c's 202 is correct for strict |
| incircle, search: (−K,K),(K,K),(0,0),(K,−K) → \|v\| = 8K⁴ | 164 | 164 (neg.) / 165 (pos. orientation) | stronger lower bound |
| insphere, search: (−K,K,−K),(−K,−K,K),(K,−K,−K),(K,K,K),(0,0,0) → 48K⁵ | 207 | 207 | stronger lower bound |
| orient3d, alternating cube corners → 16K³ | 125 | 125 (neg.) / 126 (pos.) | 2^-18: 128 strict, 128/129 inclusive |
| orient2d, half-square → 4K² | 83 | 84 | — |
| origin-side, 3 cube corners → 4K³ | 123 | 124 | — |
| orient3d at 1 µm (K = E−1), 16K³ | 134 | 134 | R-016c's 134 correct |
| insphere at 1 mm, reviewer rows | 167 | 167 | R-016c's 167 correct |

#### 5.2.4 Intermediate witnesses for the checked (non-wrapping) translated orient3d
These are evaluation-order-specific. Fixed Leibniz order: a1b2c3, −a1b3c2, −a2b1c3, a2b3c1, a3b1c2, −a3b2c1. I enumerated all 3^12 inputs with coordinates in {−K, 0, K}, tracking max |product| and max |partial sum|:
- 2^-17 m: needs 125 (strict) or 126 (inclusive) checked signed bits.
- 2^-18 m: needs **128** (strict) or **129** (inclusive).

The maximum is attained at a **repeated-point, degenerate input** with final value 0. LOCAL-MEASURED

Consequences (DEDUCED):
- (i) The 130-bit expansion bound at 2^-18 m strict is **not attained on this grid**. Whether some off-grid input exceeds 2^127−1 in this order is unknown. So "checked 128-bit Leibniz evaluation traps at 2^-18 strict" is **not** a valid fail-first expectation until a witness is found.
- (ii) Valid fail-first targets come only from pre-validated witnesses. Examples: the grid witness at w = 127 (2^-18 strict), or w = 128 (2^-18 inclusive).
- (iii) Degenerate inputs belong in the overflow strata as well as the correctness strata.

#### 5.2.5 Finest dyadic quantum 2^-j m per signed width (j; strict / inclusive)
| Width | Form | o2d | o3d | side | incircle | insphere |
|---|---|---|---|---|---|---|
| 64 | expansion | 7 / 6 | −4 / −4 | −3 / −3 | −10 / −10 | −13 / −13 |
| 64 | final value | 7 / 7 | −4 / −4 | −3 / −3 | −9 / −9 (bound) | −13 / −13 (bound) |
| 128 | expansion | 39 / 38 | **17 / 17** | 18 / 18 | 6 / 6 | 0 / 0 |
| 128 | final value | 39 / 39 | **18 / 17** | 18 / 18 | 7 / 7 (bound) | 0 / 0 (bound) |
| 192 | expansion | 71 / 70 | 38 / 38 | 39 / 39 | 22 / 22 | 12 / 12 |
| 192 | final value | 71 / 71 | 39 / 39 | 40 / 39 | 23 / 23 (bound) | 13 / 13 (bound) |
| 256 | expansion | 103 / 102 | 60 / 60 | 61 / 61 | 38 / 38 | 25 / 25 |
| 256 | final value | 103 / 103 | 60 / 60 | 61 / 61 | 39 / 39 (bound) | 26 / 26 (bound) |

Negative j means coarser than 1 m. For incircle and insphere the "final value" rows use the Hadamard upper bound, so they are sufficient, not tight. These widths concern exact integer determinant evaluation only. Double-based adaptive predicates [S1, INHERITED] have different constraints. **No quantum, endpoint convention or mechanism is selected.**

### 5.3 Mechanism × class matrix
Carried from R-016c §5.3 with two changes:
- the "Freeze allowed?" column is governed by sec. 4.0.1–4.0.3;
- the "AMD/NVIDIA/CPU coverage" criterion counts only evidence admissible under sec. 4.0.5. Every current entry is "insufficient evidence".

## 6. Failure modes and limitations
- **Ownership.** Every owner is a proposal. Until the user assigns them, no contract instance can pass or rank a candidate (sec. 4.0.4).
- **Width gaps.** Incircle and insphere final-value maxima are bracketed, not proven. The order-specific off-grid intermediate maximum for the translated orient3d is unknown. Both are bounds and witnesses only.
- **Insensitivity proofs** are falsifiable but not certifiable by finite tests. The mixed seam/interior codec question may have no practical proof, in which case seams fall back to freeze.
- **Freeze-pin selection** is deliberately arbitrary but recorded. It gives reproducibility relative to the pin, not a canonical choice among accepted variants. This is a stated design property, not a defect.
- **Client persisted state.** Loss of the client's freshness state reopens replay after restart. This is a declared trust-assumption residual (sec. 4.5).
- **CV rights.** These are UNCLEAR-BLOCKING (R-014b). The class 7 design can be built and tested only on synthetic data until WS14 records decisions. This report is not legal advice.
- **Platform evidence.** All platform evidence is REPORTED or INHERITED documentation. Nothing was measured on CPU vs AMD vs NVIDIA.
- **Single-family authorship.** This is a Claude-family revision. A non-Claude re-review of sec. 0, 4.0, 4.7, 4.12 and 5.2 is needed before E1 clearance.

## 7. Cross-system dependencies
Carried from R-016c §7, with the "Ownership conflict" column now answered *by proposal* in sec. 4.12. New dependencies:
- class 7 → WS14 rights records (R1/R2/R3) and WS20 acceptance protocols;
- class 5 → WS18 client freshness state;
- class 9 → WS18 LOD interface declarations;
- class 10 → WS15 texel-grid alignment;
- the variability audit → every compile stage's ρ annotation.

## 8. Recommended experiments and acceptance criteria (proposed only; NOT run)
All are CPU-only, use own code with the standard library, need no download or install, stay under 2 GB, run under `nice` one at a time, and need **methodology review (T-010) and coordinator authorisation first**. Seeds, strata, case counts and expected outcomes are fixed in a pre-registration record before the run. Carried unchanged from R-016c: Z2 (with the sec. 4.4 L/N/X partition), Z3, Z4 (plus the sec. 4.5 fixtures), Z5 and Z8 (now matching sec. 5.1/5.2 values).

**Common to Z1a/Z1b.**
- **Oracle:** an independent **homogeneous big-integer** formulation. It uses the untranslated (n+1)×(n+1) matrix with a 1-column, plus the lift column for incircle and insphere, evaluated by exact Laplace expansion with Python integers. It shares no code with the candidate.
- **Candidate under test:** the translated difference form. It is evaluated by a fixed-width simulator that masks to w bits after **every** operation in one of two modes:
  - wrap mode (two's complement modulo 2^w);
  - checked mode (trap on any intermediate outside the signed range).
- Any other candidate algorithm must state its claim (value or sign, width, domain) and is tested under the same strata.
- **Predeclared strata (each run under both conventions and both orientations, swapping two points):**
  - S1 uniform random in the domain;
  - S2 all coordinates at ±K;
  - S3 every sec. 5.2.3 witness, plus the sec. 5.2.4 grid witnesses;
  - S4 exact degeneracies: repeated points; collinear, coplanar, cocircular and cospherical integer sets, the last two from Pythagorean-type integer points;
  - S5 degeneracies perturbed by ±1 quantum;
  - S6 **strict-endpoint rejection:** an input with a coordinate equal to ±E offered to a strict-domain candidate must be *rejected by input validation*, not evaluated;
  - S7 **inclusive-endpoint acceptance:** coordinates at ±E are accepted and evaluated correctly when the claimed width covers the inclusive bound;
  - S8 deliberate intermediate-width failures (sec. 5.2.4).
- Case counts: ≥ 1e7 total, with S2–S8 enumerated in full where finite.
- **Range certification:** before the run, each (predicate, quantum, convention, w, mode) is labelled IN-RANGE only if the sec. 5.2 bound (expansion for checked mode, final value for wrap mode) fits w. Otherwise it is labelled OUT-OF-RANGE and is expected to fail on a named witness.

**Z1a: exact-value recovery.**
- Claim tested: the candidate returns the exact determinant value.
- Accept, for every IN-RANGE configuration: 100 % value equality with the oracle.
- Width-specific fail-first expectations (each must occur, or the verdict is **BLOCKED** as an insensitive harness):
  - wrap, orient3d, 2^-18 m inclusive, w = 128: value mismatch on the positive cube-corner witness (+2^127 wraps to −2^127). The negative orientation must pass;
  - wrap, orient3d, 2^-18 m strict, w = 128: 100 % pass (final value ≤ 2^127−1);
  - checked, orient3d, 2^-18 m strict, w = 127: trap on the sec. 5.2.4 grid witness;
  - checked, orient3d, 2^-18 m inclusive, w = 128: trap on the sec. 5.2.4 grid witness;
  - checked or wrap, incircle, 2^-17 m, w = 128: fail on the 2K⁴ witness (needs 162/163). At w = 192 checked: 100 % pass (bound 169);
  - checked or wrap, insphere, 2^-17 m, w = 192: fail on the 2K⁵ (202/203) and 48K⁵ (207) witnesses. At w = 256 checked: 100 % pass (bound 213);
  - wrap, orient2d, 2^-17 m, w = 83: **inclusive** must fail on the positive half-square witness (4K² = 2^82 needs 84). **Strict** must pass 100 % (4(2^40−1)² needs 83). This is a direct strict-vs-inclusive endpoint discriminator.
  - Configurations whose final value needs exactly w are marked as boundary cases in pre-registration. Their expected outcomes are recomputed there by the oracle, not taken from this list.
- Also recorded, not a pass criterion: the observed maximum intermediate per configuration. This narrows the sec. 5.2.4 gap.

**Z1b: sign agreement.**
- Claim tested: the candidate returns sign ∈ {−, 0, +} only. It may use filters or other forms.
- Accept: 100 % sign equality with the oracle, including **0 on every S4 case**, on IN-RANGE configurations.
- Fail-first: on the wrap, 2^-18 m inclusive, w = 128 configuration, a value-then-sign candidate must flip sign on the positive cube-corner witness.
- A sign-only algorithm that legitimately passes OUT-OF-RANGE configurations is recorded as such. Z1a's width results say nothing about it (reviewer: "no verdict on other sign-only algorithms").

**Z6: variability audit (rewritten; sec. 4.0.1–4.0.2).**
- Fixture graphs with ρ annotations. The auditor computes ρ by fixpoint and checks 𝒫.
- **Forbidden fixtures (each must be flagged):**
  - F1 V raster → canonical encoder → hash → class 2F ID (three hops, through class 4);
  - F2 mixed seam/interior tile digest listed in M_p without a pin;
  - F3 V float producer → R action → R action → class 6 protected output;
  - F4 GPU-sampled seam texels → shared seam → neighbour tile;
  - F5 V input → G3-certified decision → class 1 output (G3 does not cleanse inputs);
  - F6 C(c1) and C(c2) inputs joined → protected output;
  - F7 V → five R hops → M_p entry;
  - F8 an insensitivity proof recorded for observable o1, used to pass o2 on the same edge;
  - F9 a freeze pin whose digest differs from the stored blob;
  - F10 a decoded seam depending on an interior texel through a straddling compression block, while pre-encode seams are R;
  - F11 a CV observation consumed without a pinned covering promotion record.
- **Allowed fixtures (each must pass):**
  - A1 V → freeze pin → R action → class 2F ID;
  - A2 V interior tile in the variable-products index only, with the seam extracted on an R path and protected;
  - A3 V → G2 margin with a proven variation envelope recorded as an insensitivity proof for that observable → class 1;
  - A4 C(c) → C(c) consumer with c in the key, protected only within c;
  - A5 V → quality report (non-protected);
  - A6 an R → R chain of length 10.
- Accept: 100 % of F flagged, 0 of A flagged.
- Fail-first: an auditor variant that checks only immediate class labels (the R-016c rule) must miss at least F1, F3 and F7. Otherwise the fixtures are insensitive and the verdict is BLOCKED.

**Z9: cache, reuse and freeze semantics (new; sec. 4.0.3).** In-memory store simulation in the scratchpad, using processes we start.
- **Negative fixtures:**
  - N1 R action, same key, two digests → key quarantined, both retained, consumers fail closed, no last-writer-wins;
  - N2 V action, same key, divergent digests → both retained; a protected consumer without a pin is refused;
  - N3 unpinned cross-device hit for a V action → rejected;
  - N4 ≥ 1,000 trials of two concurrent freezes on one slot → exactly one commit, the other rejected, no torn slot;
  - N5 pinned rebuild must not re-execute the V action and must reproduce M_p; with the pin removed the protected output must fail closed;
  - N6 c stripped from a C(c) key → detected;
  - N7 identical-content freeze retry → idempotent.
- Accept: 100 % expected outcome per fixture.
- Fail-first: a last-writer-wins store variant must fail N1, N2 and N4.

**Z7: freeze plumbing.** Carried, explicitly a separate downstream plumbing check. A toy scorer injects order-dependent float reduction. Z7 does not test promotion, quality or rights.

**Z10: CV promotion, drift and rights fixtures (new; sec. 4.7).** Synthetic observations only, with no real imagery (rights UNCLEAR-BLOCKING). Each fixture must be rejected:
- an unpromoted observation consumed;
- the evidence digest refers to another batch or configuration;
- a promotion scope excluding the consuming product or use;
- an out-of-population batch;
- a truth set overlapping training digests;
- ≥ 1,000 trials of concurrent promotion of one slot (one commit);
- a retry duplicating P;
- a body containing a lifecycle field or ID;
- a Q record present at the pinned log head;
- R1 UNCLEAR-BLOCKING → persistence beyond research scope refused;
- R2 blocking → compile refuses;
- R3 blocking for an audience → release refuses;
- a missing obligation record for an attributed input;
- a D2 audit failure → Q written and the next manifest refuses.

Positive control: a fully covered observation is consumed. Accept: 100 % expected outcomes. Fail-first: a validator variant that ignores scope or rights must accept at least one of the forbidden fixtures.

**Order** (after user owner assignment and methodology review): Z1a/Z1b, Z6, Z9 and Z8 first (cheapest, most informative), then Z10, Z2, Z4 and Z5.

## 9. Recommendations supported by evidence (not decisions)
1. Adopt the variability attribute, protected set and cache semantics (sec. 4.0.1–4.0.3) as the single mechanism for reproducibility claims. Basis: reviewer finding 2; DEDUCED. It replaces R-016c's class-label taint rule and the unscoped single-result clause.
2. Use the sec. 5.2 tables, labelled as bounds and witnesses, for any width discussion. Declare the endpoint convention explicitly. It moves widths at dyadic quanta, and decides orient3d final-value fit at 2^-18 m. **Insufficient evidence to choose** a quantum, convention or arithmetic mechanism.
3. CV: adopt the sec. 4.7 body/run/log separation, batch-scoped promotion and mandatory-or-excluded drift. Real-data use is blocked on WS14 rights records. Basis: reviewer finding 4; R-014b (UNCLEAR-BLOCKING); [P2] REPORTED.
4. Seams and decisions: require a per-observable G1–G4 guarantee or freeze (sec. 4.10). There is no blanket sampler or libm exclusion. Basis: reviewer finding 5; [V1, V2] REPORTED as motivation only.
5. The user assigns the four ★ owners and confirms or replaces the other proposals in sec. 4.12 before any contract becomes normative.
6. Inspect the exact version-scoped primary passages of P2, H1, V1, V2, N1, N2 and T1 before any of them is used beyond motivating controls.

Insufficient evidence for: any serialization format, signing or trust-anchor scheme, GPU determinism on AMD or NVIDIA, encoder determinism, ML runtime determinism, or speed ranking of inference paths.

## 10. Unresolved questions
- User assignment of every sec. 4.12 owner, especially the four ★.
- Endpoint convention (strict or inclusive) and domain range. Is near-centre coverage required (W2-B-01)?
- Exact maxima for the incircle and insphere final values. Does an off-grid input exceed 2^127−1 in the checked translated orient3d at 2^-18 m strict?
- Can decoded seam texels be proven insensitive to interior variability under any candidate block-compression layout?
- Will F5 drift be part of the CV guarantee (then D1/D2 are mandatory) or excluded (F1 only)?
- WS14 rights decisions for CV outputs per source × artifact × operation × audience.
- Trust-anchor mechanism and the client-state trust assumption for class 5.
- AMD ROCm/HIP and Vulkan contraction, denormal and atomic-order behaviour on the target devices. This needs authorised measurement, kept separate from NVIDIA.
- Unicode normalization policy for canonical strings (carried).

## 11. Primary-source references
- No source was fetched for this revision. All external references are as listed in R-016c §11 (accessed 2026-12-03 via summarising fetch), with the status tags of sec. 3 here: [J1], [J2], [U1], [P2], [RB1], [H1], [V1], [V2] are REPORTED; [N1], [N2], [T1], [S1], [C1], [G1], [R4], [R5], [E1], [B1], [F1], Bazel/RE API/OCI and GERS/OSM are INHERITED.
- Project documents: reviews/R-016c-review.md (findings 1–5, K audit); research/reports/R-016c-reproducibility-contracts.md; research/reports/R-014b-licensing-reinvestigation.md (rights status vocabulary and the UNCLEAR-BLOCKING rows for CV outputs and in-house Mapillary detections); research/BACKLOG.md (workstream scopes used for owner proposals); reviews/W2-B-verdict.md (via R-016c).
- Local arithmetic: scratchpad scripts named in sec. 5.2 (python3 -I, standard library, exact integers). The numbers in sec. 5.2 are the claimed outputs. Z1 must reproduce them independently.
