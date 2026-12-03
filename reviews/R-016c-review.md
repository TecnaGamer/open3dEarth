CHANGES-REQUIRED

# R-016c-review · Independent E1 methodology review

**DEDUCED.** Scope covers R-016c, the three antecedent reports, W2-B and the local R-014b rights analysis. **LOCAL-MEASURED.** I ran small isolated Python arithmetic checks on reviewer-written input. No remote sources or platform behavior were verified.

## Findings

### 1 · Major · Correct the endpoint comparison and separate exact-value and sign experiments

**Evidence (DEDUCED / LOCAL-MEASURED arithmetic).** R-016c §§1.4, 5.2 and Z1. Put (K=max |x/q|) in quanta and (D=2K). After translating to the query point, the determinant expansions have 2, 6, 6 and 24 products, with lift entries bounded by (2D^2) or (3D^2). Bounds on magnitudes of determinants and intermediate terms and sums in these expansions are (2D^2,6D^3,12D^4,72D^5), respectively. Origin-side without translation gives (6K^3). For an inclusive magnitude bound (B), use (1+operatorname{bitlength}(B)) to cover both signs. The report’s (B-1) formula applies to a strict bound.

| Endpoint at (q=2^{-17}) m | (K) | orient2d | orient3d | incircle | insphere | origin-side |
|---|---:|---:|---:|---:|---:|---:|
| Strict | (2^{40}-1) | 84 | 127 | 169 | 213 | 124 |
| Inclusive | (2^{40}) | 85 | 127 | 169 | 213 | 124 |

**Evidence (DEDUCED).** These are sufficient signed widths for this expansion. The report’s 130, 173 and 218 are valid but inflated by replacing the inclusive endpoint with the strict envelope (|x/q|<2^{41}); inclusive orient3d has (6cdot 2^{123}<2^{126}) even with the original sum-of-terms calculation. Hadamard on the translated matrix also works: ((sqrt{3},2^{41})^3=2^{125.377ldots}), fitting 127 signed bits. Modular evaluation recovers the exact signed result when every operation is defined modulo (2^w) and the final value is in the signed range. Wrapping is unnecessary for this difference expansion at (2^{-17}) m. A sharper final-value bound follows from Hadamard on the homogeneous determinant with rows ((1,x/K,y/K,z/K)). Every row norm is at most 2, so (|det|le16K^3) after restoring scale. Alternating cube corners attain the bound, and interchanging two vertices reverses the sign. Thus at (2^{-18}) m strict endpoints fit signed 128 via a suitable evaluation, while inclusive endpoints admit (+2^{127}), which cannot be recovered as a signed 128-bit value. This is a determinant-width result, with no verdict on other sign-only algorithms.

**Evidence (LOCAL-MEASURED arithmetic).** The listed incircle and insphere witnesses at (2^{-17}) m require 162 and 202 bits. The 1 µm orientation and 1 mm insphere witnesses require 134 and 167 bits. For incircle use the origin query and rows ((K,0),(0,K),(-K,0)); for insphere use the origin query and rows ((K,0,0),(0,K,0),(0,0,K),(-K,0,0)).

**Required correction (DEDUCED).** Use actual extrema for both conventions and label the widths as bounds. In Z1, distinguish exact determinant recovery from sign agreement and measure what each candidate claims. Include signed overflow witnesses in both orientations, strict endpoint rejection, inclusive endpoint acceptance for cases within the claimed width, deliberate intermediate-width failures, repeated points and degeneracies. Use an independent oracle formulation, such as a homogeneous big-integer determinant against the translated candidate. Predeclare case generation and width-specific fail-first expectations, and use the bound to certify range.

### 2 · Major · Close the dependency and cache rules for variable output

**Evidence (DEDUCED).** R-016c §§4.0–4.2, 4.6, 4.9–4.10 and Z6. No class explicitly defines identity by a pairwise tolerance. Class 3 shares exact position bytes, classes 9–11 measure fidelity, and class 7 separates quality from observation identity. But the taint rule is checked only at a short list of immediate consumer classes. Class 6 protected outputs and class 10 exact seam texels are omitted, and a tolerant payload can be canonically encoded and passed onward with its variability invisible to a class-label-only audit. Class 2A also treats different output bytes for one action key as a defect, while class 10 explicitly permits differing accepted interiors and records the device class outside the action key. One cached result per key can silently reuse a different device's result or let timing choose which accepted bytes enter a protected build. A fixed determinant sign or a quality tolerance says nothing about the identity of a serialized payload.

**Required correction (DEDUCED).** Carry variability through dependencies to every protected observable, including mixed seam/interior products and the protected manifest. Require a frozen digest or a guarantee covering that observable, with both forbidden and allowed multi-hop fixtures in Z6. Scope the single-result cache invariant to reproducible actions, and give variable actions explicit cache/reuse and freeze semantics. Test same-key divergent results and cross-device reuse as negative fixtures.

### 3 · Major · Give each experiment one accountable owner and an oracle that can reject violations

**Evidence (DEDUCED).** §§4.1–4.11 and 7 all provide at least one falsifiable proposed check. The ownership and coverage audit is below. Open assignments alone can remain research questions, but comparisons need a named authority for each tested contract instance.

| Class | Owner coverage in the report | Proposed falsifiable check and consequential gap |
|---|---|---|
| 1 Decisions | Single role, WS15/WS16 unresolved | Exact-oracle disagreement, tie and indeterminate fixtures. See finding 1. |
| 2 Identity | Registry role for lineage, registry/corrections/manifest unresolved. Authority for key and digest contracts is unclear | Lifecycle recovery and action-key mutation. See finding 2. |
| 3 Interfaces | One role per type. No fixture ownership map | Cross-partition equality and stale reference rejection. Include a double-claim and an unowned interface fixture. |
| 4 Serialization | One registry per schema family | Golden bytes and rejection. Acceptance must separate legal round-trip cases from schema-forbidden values and follow the chosen reject/canonicalize policy. Otherwise §§4.4 and Z2 test conflicting outcomes. |
| 5 Release | Single release manager role, storage boundary unresolved | Kill/mix/rollback fixtures. Digest agreement with a manifest supplied by the same mirror cannot establish that the manifest was authorized. Expiry is optional in acceptance despite the freshness invariant. |
| 6 Rebuild | WS16 build owner, CI authority versus WS20 unresolved | Clean/cached/incremental byte comparison. Freeze the protected product list before the run, including treatment of manifest entries for variable products. |
| 7 CV | Store owner unresolved. Promoter's authority over eligible manifest inputs is unspecified | Missing-field and frozen-consumption fixtures, statistical acceptance. See finding 4. |
| 8 Experiments | WS20 or author, unresolved | Rerun and invalid fixture. Record the candidate set, independent reference, sampling plan, uncertainty method and stopping rule before a comparative run. |
| 9 Derived geometry | Derivation role at WS16/WS18 boundary, unresolved | Validity/Hausdorff and boundary bytes. Bind the validator to declared product and LOD interface semantics. |
| 10 Textures | WS12/WS18 unresolved | Exact seams and bounded interiors. Check the delivered decoded seams through mip and compression boundaries, where pre-encode equality can coexist with visible divergence. |
| 11 Rendering | WS18 named | Write isolation and image metrics. Depth-fighting is an invariant observable with no acceptance rule, and the double reference needs an independent definition and pre-fixed camera/device/scene cases. |

**Required correction (DEDUCED).** Assign one accountable owner for each tested contract instance, with explicit record and interface authority. Close the acceptance gaps in the table before using the respective results to pass or rank a candidate. In class 5, define the trusted manifest reference and the source of rollback/freshness state. Test a self-consistent substituted manifest and blobs, plus expired or replayed metadata over client restart. This requires an oracle and a trust assumption, with the implementation mechanism open.

### 4 · Major · Make frozen CV promotion, drift and output rights enforceable

**Evidence (DEDUCED).** §4.7 puts both the observation ID and lifecycle state inside the hashed immutable record. The ID is self-referential as written. Promotion would require changing immutable bytes or creating an unspecified second identity. The contract also requires every rerun to create a new observation, although an identical record hashes identically. Quality is specified as precision/recall with intervals, without specifying how a population-level verdict authorizes individual observations or batches. Drift is report-only in one check, optional under F5, and a precondition for supersession in another check, with no cohort, baseline, trigger, or action specified. Input licence references and an R-014b referral provide provenance leads but do not cover the right to store, serve or redistribute scores, labels, masks or derived products.

**Required correction (DEDUCED).** Define a non-self-referential immutable observation body with separate run/attempt identity and append-only authorized promotion and supersession records. Define exactly what a promotion covers, what the manifest pins, and how the promoter commits atomically and handles retries and competing candidates. Pin ordered input lineage and source/acquisition versions, actual preprocessing and inference code/configuration identity, payload schema with spatial registration, acceptance protocol and truth-set digests. Predeclare the quality decision rule, reference population, holdout/leakage controls, sample sizes, confidence decision rule and failure actions. If drift is part of the guarantee, predeclare fixed-input repeatability and representative-data quality audits, comparators, cadence and actions, including quarantine or retention of already pinned observations. Gate real-data persistence, promotion and release on evidence covering each applicable use and output, with distinct rights for retention, downstream reuse and distribution, including inherited obligations. Include negative fixtures for unpromoted or mismatched evidence, concurrent promotion, disallowed retention or release, and failed drift checks. Maintain the toy plumbing test as a separate downstream check.

### 5 · Major · Scope platform evidence and keep unverified claims from ranking candidates

**Evidence (DEDUCED).** §§1, 3, 4.7, 4.10, 5.1 K-14/K-21 and §9. The report discloses summarising fetches, partial V2, inherited NVIDIA/GCC documentation, and missing AMD contraction/denormal/atomic evidence. No empirical CPU/AMD/NVIDIA comparison is established. P2 as represented supports lack of a portability guarantee and possible CPU/GPU disagreement. The assertion that CPU, AMD and NVIDIA outputs differ is an unverified claim about the fleet. H1's sampled error tables supply no certified enclosure and no evidence of AMD defaults beyond the particular stated rounding-mode scope. V1/V2 and inherited N1/N2/T1 are load-bearing where they guide candidate exclusion, certification or controls. Permitted variation establishes insufficient evidence of unconditional determinism, while a candidate-specific proof or certified path remains possible under G1–G3. PyTorch framework guidance also does not rank specific inference paths by speed. The §4.1 flip rate is an estimate conditional on the assumed uniform phase within a quantization bin.

**Required correction (DEDUCED).** Mark P2/H1/V1/V2 and N1/N2/T1 as reported primary-source claims pending inspection of exact, version-scoped passages before relying on them. Keep AMD and NVIDIA behavior separate, and label actual fleet differences and speed as hypotheses pending evidence. Scope K-14 to a fixed and fully specified numerical execution model, including effective evaluation order, intermediate format, contraction and exceptional-value handling. NoContraction alone cannot establish cross-platform identity. Replace the blanket sampler/libm exclusion in §9 with the per-observable guarantee and test any hardware negative control on a prevalidated witness. Keep CPU-only tests from certifying GPU behavior.

## Audit of K-01 through K-22

**DEDUCED unless marked otherwise.** Audited against R-015, R-016, R-016b and W2-B. Entries grouped by disposition.

| Corrections | Disposition |
|---|---|
| K-01 | Sound if the conditions cover the complete evaluation and its state. G2/G3 must refer to the same authoritative mathematical decision. |
| K-02 | Corrects the slogan. 221/278 are sufficient expansion budgets, not minimal signed widths. At 1 nm the same coordinate witnesses exceed 192/256 bits, respectively. |
| K-03 | Sound for the named translated sum-of-terms bound. Repair endpoint discussion and keep the strict (2^{-18}) m final-value result separate. |
| K-04–K-07 | Numeric corrections check (LOCAL-MEASURED arithmetic). K-06 assumes round to nearest with no overflow/underflow and the stated summation depths. K-07's spherical numbers use surface arc distance and cannot identify causation. |
| K-08 | Correctly withdraws the universal RTE threshold. Apply the same scoping to the RTC 1 mm at 8 km acceptance clause in X7. K-04 only fixes spacing. |
| K-09 | Correct for the componentwise rounding model and the unsupported exclusion. Preserve the separate integer round-trip injectivity/domain test and specify tie behavior. |
| K-10 | “Only orient2d/orient3d at q ≥ 2^-17” overgeneralizes. At that endpoint quantum origin-side also fits, orient2d fits at finer quanta, and coarser quanta can admit lifts (for example, at 1 m and strict endpoints the insphere expansion fits 128 bits). State per-predicate bounds. |
| K-11 | Sound. Predefine separate geographic containment, logical hierarchy, and cover-excess metrics. Use a coverage/ownership oracle separate from the candidate. |
| K-12–K-13 | Sound. Boundary representability leaves mass unmeasured. Certification can use any validated enclosure that covers the actual execution model. |
| K-14 | Sound motivation, but qualify the requirements and source evidence as in finding 5. |
| K-15–K-16 | Sound. R-016b already combines some levels in practice. CV inference acceptance and freeze consumption need independent gates, as in finding 4. |
| K-17 | Sound for a deterministic function of the full canonical input set. It can remove order dependence while retaining sensitivity to coordinate perturbation. |
| K-18 | Correct rejection of tolerance as identity. Re-quantizing divergent values can introduce flips if they straddle a boundary. Qualify the categorical wording to preserve certified same-cell paths. |
| K-19 | Sound separation of matching from identity. Allow any scorer with an authoritative decision guarantee under G1–G3, and use a frozen result when a variable scorer lacks one. Preserve observation and release identities as separately scoped kinds. |
| K-20 | Correct diagnosis. The proposed release contract still needs the trust and freshness acceptance described in finding 3. |
| K-21 | Correctly identifies the AMD evidence gap. HIP documentation as summarized provides measured errors, not a validated enclosure or fleet result. See finding 5. |
| K-22 | Correct evidence limitation. Require candidate-specific idempotence for the actual repeated operation and supported domain before relying on it. |

**DEDUCED.** E1 clearance requires the consequential corrections above and a pre-registered protocol for each proposed comparison. No quantum or arithmetic mechanism is selected.
