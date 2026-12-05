# TASKS (markdown task database; one block per task; states per coordinator prompt §5)

States: backlog, blocked, ready, assigned, in-progress, hand-back, awaiting-review, changes-requested, awaiting-validation,
technically-accepted, awaiting-user, done, parked, rejected. Only the user sets `done`.
Limits (user, 2026-12-03): max 4 concurrent research agents, max 2 concurrent reviewers. Research/docs only.

## Phase 0
### T-000 Initialize project records  [Infrastructure] status: awaiting-user
- Coordinator (Sonnet 5.5). Evidence: records at repo root, requirements/traceability.md.
- Correction log: initial report claimed "56 issues"; correct count is 46 (11+8+5+5+7+10). Matrix contains 46 entries. Fixed 2026-12-03.
- Residual: matrix prevention/acceptance fields are hypotheses; acceptance criteria not yet measurable.

### T-001 Independent review of traceability matrix  [Review] status: technically-accepted WITH RESIDUALS (3 review rounds; residuals: T003-06/07/08 deferred to T-005; T-007 line-ref fixes only mechanically verified by coordinator, not independently re-reviewed)
- Verify: count (46), completeness vs full original report, accidental duplication, fidelity of root causes, no resolved claims, all UNVERIFIED.
- Output: reviews/T-001-verdict.md (structured verdict).

## Phase 1 research, wave 1 (approved 2026-12-03)
Reports: research/reports/<task>-*.md; template research/templates/REPORT_TEMPLATE.md; hand-back <=8 lines; checkpoint ~25 tool calls.
Every architecture-related report must compare multiple fundamentally different alternatives, not justify a preferred one.
| ID | WS | Title | Model | Needs | Issues | Status |
|---|---|---|---|---|---|---|
| R-014 | 14 | Source catalog + per-dimension licensing -> datasets/ (not legal advice) | Sonnet | - | D1-D5 | hand-back (29 sources; several UNCLEAR-BLOCKING; not legal advice) |
| R-015 | 15 | Geodesy, global index, antimeridian/poles, spatial indexing | Opus | - | B3,B4,E4 | hand-back (11 experiments; X9 needs 470 MB download approval) |
| R-001a | 01 | Canonical world representation: multiple fundamentally different families | Opus (Claude) | - | A1,A3,A8,B1 | hand-back (no decision; 9 experiment thresholds need approval) |
| R-001b | 01 | Same question, independent family; neither sees the other's report until both done | Codex | - | A1,A3,A8,B1 | hand-back (citations UNVERIFIED; no decision) |
| R-003 | 03 | Transportation: alignment, cross-sections, junctions, plus interactions with terrain, rail, bridges, tunnels, retaining walls, water, structures, navigation | Opus | - | A1,A2,A5-A7,A9,A11 | hand-back (8 experiments; thresholds need approval) |
| R-002 | 02 | Conflation, identity, uncertainty, corrections layer | Sonnet | R-014 partial | D1-D3 | hand-back (8 experiments; GERS has no old-to-new ID map) |
| R-016 | 16 | Offline compilation, determinism, content-addressed incremental builds, heterogeneous CPU/GPU (AMD ROCm/Vulkan + CUDA) workers | Sonnet (escalate determinism to Opus) | - | E1-E4 | hand-back (13 experiments; X5 blocked on NVIDIA machine; needs Opus review R-016b) |
| R-017 | 17 | Storage, compression, dedup, hosting economics (separate from R-016) | Sonnet | - | E1,E6 | hand-back (8 experiments; X1 needs approval; most per-class bytes are ESTIMATE) |
| R-019 | 19 | Interop standards: Haiku discovery/catalog; architectural conclusions reviewed by stronger model | Haiku then review (Opus) | - | F-series | hand-back partial; R-019b Opus review done (corrections filed) |
| R-021 | 21 | Existing systems survey: academia, OSS reconstruction, national 3D mapping, digital twins, civil engineering software, AV simulation, photogrammetry/semantic recon, planetary renderers, standards, reusable algorithms/libraries; output = reuse vs build | Sonnet (+Opus synthesis) | - | all | hand-back (thin academic coverage; follow-up R-021b proposed) |
| R-022 | - | Data-sharing with BeamNG.Earth: shared cache feasibility (licence + reproducibility) | Sonnet; reads only authorized BNE inputs, none yet | R-014 | E1,D4 | backlog |
Not started: WS04-13, 18, 20.
Do not finalize any major architecture decision during wave 1.

## Phase 0 deliverables added 2026-12-03
- DATA_POLICY.md, RESOURCES.md (compute inventory incl. unverified remote machines).

### T-002 Revise traceability matrix per T-001 findings  [Documentation] status: hand-back (accepted 36, partial 11, disputed 0)
- Inputs: reviews/T-001-verdict.md, source report, matrix. Output: revised requirements/traceability.md; disputes (with evidence) in reviews/T-002-responses.md.
- Then: T-003 re-review by Codex (read-only) before technical acceptance of T-000/T-001.

### T-003 Re-review of revised matrix  [Review] status: hand-back; verdict CHANGES-REQUIRED (3H 4M 1L)
- Verify T-001 findings are resolved, no new inaccuracies from T-002, responses file honest; verdict to reviews/T-003-verdict.md.

### R-001c Compare R-001a vs R-001b, source overlap, citation spot-check  [Research] status: assigned (Opus)
- Output: research/reports/R-001c-comparison.md. No architecture decision.

### Root-cause reassessment after 2nd repair round (coordinator, 2026-12-03)
- T-001 and T-003 findings split into (a) factual/attribution errors (T003-01..05) and (b) draft acceptance criteria not yet measurable (T003-06..08, repeated V91/V92). (b) recurs because drafts are being reviewed as if final; matrix states criteria are drafts to be made measurable in Phase 2.
- Decision (reversible, coordinator): fix (a) in T-004; defer (b) to T-005 (Phase 2 acceptance-criteria task, with architecture); finish with narrow verification T-006 of T-004 fixes only, not a third full review. User may overrule.

### T-004 Fix factual/attribution findings T003-01..05  [Documentation] status: hand-back (55 prior findings recounted: accept 42, partial 13, dispute 0)
- Output: revised requirements/traceability.md, reviews/T-004-responses.md (one entry per T003 finding, per-finding tally of the 55 T-001 findings recounted individually).
### T-005 Make acceptance criteria measurable (T003-06..08, V91, V92)  [Architecture/Validation] status: backlog (Phase 2)
### T-006 Narrow verification of T-004 fixes  [Review] status: hand-back CHANGES-REQUIRED (1H 2M: line refs/labels only; T003-01,03,04,05 resolved; 21/25 sampled rows passed; no invented facts)

### R-016b Opus review of R-016 determinism questions  [Research] status: assigned (Opus)
- Questions: fixed-point range, 'within tolerance' for discontinuous decisions, snap-boundary flips (R-016 sec 9.1, 10). Output research/reports/R-016b-determinism-review.md.

### T-007 Apply T-006 fixes  [Documentation] status: hand-back; coordinator spot-checked
### T-008 Codex review of R-001c comparison for same-family bias  [Review] status: assigned (Codex)
### R-021b Existing-systems follow-up  [Research] status: hand-back (abstract-level evidence; no OSM-Overture conflation paper found; several fetches failed)

### T-008 result: CHANGES-REQUIRED (3 High, 3 Medium, 1 Low) on R-001c. Confirms citation tally should be 20/2/4 (not 19/2/5).
### R-001d Revise R-001c per T-008  [Research] status: assigned (Opus). Output: revised R-001c-comparison.md + reviews/R-001d-responses.md; then narrow Codex verification T-009 (only if findings were accepted).

### R-016b result: hand-back (12 experiments Y1-Y12; corrects R-016 and R-015 claims; thresholds need user ratification)

### R-001d result: hand-back (T-008-01..07: 7 accept, 0 partial, 0 dispute; citation tally 20/2/4; M13 A5 grading added). New parts need non-Claude review -> T-009.
### T-009 Narrow Codex verification of revised R-001c  [Review] status: assigned
### R-023 Cross-report conflict and dependency synthesis (wave 1)  [Research/coordination] status: assigned (Opus)

### T-009 result: CHANGES-REQUIRED (2 High, 4 Medium, 1 Low). Closes T-008-01..07 but finds protocol defects in the NEW merged experiment plan: roughness gate contradicts D1 hash (T-009-01), equal-fidelity frontier omits tunnel gates (T-009-03), D1/D2 scope, seam schedules, citation rule defects.
### Root-cause reassessment (coordinator): 2nd round on R-001c; defects are in draft experiment protocols for experiments that need user threshold approval and are Phase 3. Decision (reversible): R-001c FROZEN as comparison report, status technically-accepted-with-residuals AS A COMPARISON INPUT ONLY; its merged experiment plan M1-M13 is NOT accepted; T-009 findings carried as open defects into T-010 (experiment protocol design, after wave-1 decisions). No further patching of R-001c.
### T-010 Experiment protocol design and hardening (all candidate experiments across reports)  [Architecture/Validation] status: backlog (after user decisions from R-023)

### R-023 result: hand-back (23 experiment clusters XR-01..23; first batch B1-B9 needs no downloads; 11 user decisions U-01..U-11; wave-2 proposals W2-A..W2-M). Wave 1 complete.

## WAVE 2 (approved 2026-12-03). See REVIEW_POLICY.md. Directives: separate representation/reconstruction/real-world experiment tracks (never give inference experiments the answer); keep both representation proposals + evaluate hybrid; extend R-003 to joint transport+terrain+structure incl. grade-separation inference; revise lane connectivity to legal directed connectivity; roundabouts need not be circular; complete T-010 before comparative experiments; reproducibility contracts per class; T2.5 storage tier; licensing reinvestigation incl. Mapillary; full scope coverage.
| ID | Task | Model | Status |
|---|---|---|---|
| T-010 | Experiment methodology: 3 tracks, oracles, requirement->measurement map, frozen schedules, equal-fidelity admission incl. tunnel/water gates, independent clean/incremental validation, citation accounting; then methodology review (Codex) | Opus | assigned |
| R-024 | Storage/hosting/distribution provider research + cost calculator (Sonnet), then Codex challenge | Sonnet | assigned |
| R-003b | Joint transportation+terrain+structure reconstruction; grade-separation inference experiments; directed connectivity | Opus | assigned |
| R-001e | Hybrid authority (unified semantic authority + heterogeneous geometry) evaluation, independent family | Codex | assigned |
| W2-B | Non-Claude review of R-015 + R-016b determinism/coordinate claims | Codex | queued (reviewer slot) |
| R-014b | Licensing reinvestigation: Mapillary/street-level, ODbL, CC BY-SA, GPL/AGPL, CV-derived info; primary evidence | Codex | queued |
| R-016c | Reproducibility contracts per class (11 classes), frozen versioned inference observations | Opus | queued |
| R-025 | T2.5 tier: semantic geometry + reusable materials/assets vs unique textures | Sonnet | queued |
| R-026 | WS05-07: tunnels/underground, terrain/retaining walls, water/hydrology | Opus/Sonnet | queued |
| R-027 | WS09-12: street-level reconstruction, buildings/facades, vegetation, materials | Sonnet (+Codex) | queued |
| R-028 | WS13,18: navigation/dynamic infrastructure; streaming/client install costs | Sonnet | queued |
| R-029 | WS20: automated reconstruction validation (may merge into T-010) | Opus | queued |

### W2-B result: CHANGES-REQUIRED (6 Major; reviews/W2-B-verdict.md). Not patched in R-015/R-016b; folded into R-016c scope:
- W2-B-01 separate representation spacing from end-to-end error; -02 B4 magnitude fits tangent-plane drop but causation unverified; -03 integer predicate widths need scoping (W2-B recomputed table: e.g. +-2^23 m: 2^-17 m quantum -> orient2d 84 bits, orient3d 127, incircle 169, insphere 213; 1 mm -> 70/106/141/178; conflicts with R-016b's 128/192/192-256 statements); -04 tolerance works as a metric but the 11 contract classes (user list) need independent explicit obligations (table in verdict); -05 scope geographic nesting claims and test coverage; -06 limit conclusions from weak/narrow evidence.
- R-016c MUST start from W2-B-04 table and W2-B-03 numbers; no coordinate quantum or exact-arithmetic mechanism selected.

### M-001 Sanitized BeamNG.Earth infrastructure workload report  [Measurement] status: awaiting-user (source approval)
- Spec: datasets/bne_workload/REQUEST.md and report_template.json. NO private source accessed. Needs exact files/dashboards/tools from user before any collection; local aggregation; only sanitized report goes to agents (R-017, R-024, R-025, R-028).
- Feeds new-platform workload models per class (interactive, high-speed, flight sim, browser, regional download, bulk export, compiler acquisition); OBSERVED-BNE vs PROJECTED kept separate.
- Wave 2 continues without waiting.

### R-001e Hybrid authority investigation (Codex) status: hand-back (awaiting independent review)
- Report: research/reports/R-001e-hybrid-authority.md. DEDUCED: unified ownership is compatible with heterogeneous geometry; physical consistency depends on shared interfaces, conflict validation and revision-consistent publication. HYPOTHESIS: synthetic trials compare hybrid vs ground-led, volume-led, conforming-boundary candidates. No experiments run; evidence insufficient to rank; no decision made.
- Same-family caveat: not yet reviewed by a different model family (Claude review planned).

### R-003b Joint transport/terrain/structure reconstruction (Opus) status: hand-back (awaiting independent review)
- Report: research/reports/R-003b-joint-reconstruction.md (586 lines). Checkpoints handoffs/R-003b-1.md, -2.md.
- Agent-reported (not yet independently verified): no published joint reconstruction for existing roads found (insufficient evidence); identifiability is the main limit (bridge vs embankment needs a required-opening constraint INV-J2; prior-determined outputs must be flagged); BCD/ADMM/graph-cut/MILP lose guarantees with discrete labels; section 8 proposes degraded-observation generator, fixtures F1-F10, baselines B1-B5, PROPOSED criteria A-1..A-10 (need E1 methodology review by another model family before anything runs); lane criteria LC1-LC5 replace R-003 X3/X7.
- Caveats: rail grade/clearance not verified; USGS lidar spec wording unconfirmed; Boyd ADMM, QPBO, alpha-expansion cited from memory (unverified); several sources abstract-level only.

### T-010 Experiment methodology (Opus) status: awaiting-review (Codex methodology review, E1)
- Document: architecture/experiment-methodology.md (419 lines); checkpoints handoffs/T-010-1.md, -2.md. Nothing run/installed/downloaded; no architecture chosen.
- Agent-reported: 3 tracks separated (Track 3 deferred); all 7 T-009 findings mapped to fixes (sec 0); EX-0..EX-6 minimal first set (CPU-only, own code, <=2 GB, ~1-4 CPU-h ESTIMATE). All thresholds PROPOSED; several new with no source support. Own-code prototypes => prototype-level evidence only.
- GATE: no comparative experiment runs until Codex methodology review passes AND user approves thresholds.

### R-024 Storage/hosting/distribution alternatives (Sonnet) status: awaiting-review (Codex challenge)
- Files: research/reports/R-024/ (R-024-report.md, provider-comparison.md, prices.json, cost_model.py, workload-assumptions.md, architecture-and-risk.md, samples). Checkpoint handoffs/R-024-1.md.
- Agent-reported: no single best vendor; R2 not cheapest for storage ($15/TB-mo vs $6-8 B2/OVH/Hetzner/IDrive); R2 request fees $0.36/TB delivered at 1 MB objects, $18 at 20 KB (DEDUCED) => pack small artifacts; egress terms differ (listed-free / ratio-capped / metered); Cloudflare CDN terms restrict large-file serving outside paid services.
- UNVERIFIED: AUP/fair-use for sustained public geospatial streaming; S3 Deep Archive price; STRG; Akamai/Vultr/DO/Fastly not evaluated; colo/hardware quotes none; B2/IDrive/Wasabi/Bunny figures came via a summarising fetch tool (recheck); OVH free egress/requests least-explained. All workloads PROJECTED; labor 1500 USD/mo, EUR/USD 1.10 are ESTIMATES.
- Agent requests NOT approved (user decisions): BNE aggregate stats (covered by M-001, pending source approval); written provider-terms inquiries X-C6 (outward contact: NOT authorized).

### T-010 review result (2026-12-03): CHANGES-REQUIRED (Codex). Verdict: reviews/T-010-methodology-review.md (T-010-01..05+; 01 Critical, 02-05 High)
- Blockers: Track 2 information boundary (readable files, seeds, record order, joint/conditional encodings, B-CEIL boundary); validation contract and G3/G4 identifiability; QI adapter can hide overlaps/free-space certification; storage comparison at equal ACHIEVED fidelity undefined; EX-1 mislabelled (runs K2b not sparse volumetric); T-009 findings 01-05 partially open.
- ROOT-CAUSE REASSESSMENT TRIGGERED (second substantive round on related methodology findings: T-009 -> T-010). NO patch round dispatched. Hypothesis: one prose document is trying to fix the whole program (info boundary, gates, fidelity, storage) at once; defects recur at specification boundaries. Proposed scope cut for user: freeze only EX-0 (oracle self-validation + enforced observation/holdout boundary) as the executable first step; defer expressiveness/storage comparisons until EX-0 passes independent review. Run NO experiments.

### R-014b Licensing reinvestigation (Codex) status: hand-back (awaiting independent/counsel-question review)
- Report: research/reports/R-014b-licensing-reinvestigation.md. Covers Mapillary, ODbL, CC BY-SA, GPL/AGPL, NC, CV-derived; counsel-question table; comparison with R-014. Not legal advice.
- Agent-reported: Mapillary links CC BY-SA 4.0 for imagery and describes an ODbL publication route for qualifying derived metadata (PUBLISHED); Mapillary current Terms of Use required login and could NOT be verified. Unresolved rights questions gate public redistribution only.

### R-025 T2.5 tier (Sonnet) status: hand-back (awaiting review)
- Report: research/reports/R-025-t25-tier.md. Result on tier choice: INSUFFICIENT EVIDENCE.
- ESTIMATE only: T2.5 ~3-425 TB corners (central ~30-40 TB) + fixed library 0.6-450 GB vs R-017 T2 5-37 TB, T3 218-1132 TB. DEDUCED: T2.5 gain over T3 comes from dropping area-proportional texture; unbounded detail budgets can make dense-urban T2.5 exceed T3. R-017 recheck: area shares sum to 100.2%; urban scaling, tri densities, AVIF/KTX2 ratios unsupported. Seven CPU-only experiments proposed (need methodology review). Materials/trim-sheet/BC7/ASTC practice uncited (UNVERIFIED).

### M-001 update: user-named public sources
- /players/ and /players/advanced: JS shells, no values. /stats/ : 404. /stats/advanced : raw JSON (586 KB; only first ~40 KB read verbatim, rest model-summarised): countries counts, dem24h source/zoom/category counters, errors7d, hourly records (online, playing, per-host req counts, 3600 s apart). No units/definitions. Individual-level data not seen in the verbatim part. NOT yet processed locally; no bandwidth/cache/storage/cost data in it.

### R-026 Tunnels, terrain/walls, water (Sonnet) status: hand-back (awaiting review)
- Report: research/reports/R-026-tunnels-terrain-walls-water.md. Desk synthesis only; every PUBLISHED label inherited, nothing re-opened. No winner among T-a..T-f, W-a..W-e, H-a..H-e. Bathymetry: only GEBCO (~450 m, terms unread) and a NOAA row (UNCLEAR-BLOCKING); no water level/flow/tide/river-bed source in the catalog. 11 synthetic experiments X-W1..X-W11 proposed (need methodology review + user approval). Open user/coordinator decisions: vertical policy and geoid owner, cut/fill overlap rule, floor ownership in tunnels, tide state of canonical coastline.

### R-024 challenge result: CHANGES-REQUIRED (Codex). reviews/R-024-challenge.md
- R2 request-fee arithmetic confirmed (marginal Class B when each viewer read triggers one billed origin GET); cheaper storage alternatives to R2 exist. OVH published throughput limits qualify direct-delivery rankings and a GiB conversion error reverses the first-tier storage comparison with R2. CloudFront plans undermine the categorical exclusion of S3 from public delivery; model needs separate request vs byte cache-hit rates, min billable object sizes, equivalent CDN assumptions for self-hosted. Unverified: AWS bulk snapshots, Hetzner monthly cap/overage, Tigris sustained-load terms.
- Repair round 1 on R-024 (revision dispatched as R-024r to the original author; a second round triggers reassessment).

### R-027 Street level, buildings, vegetation, materials (Sonnet) status: hand-back (awaiting review)
- Report: research/reports/R-027-street-buildings-vegetation-materials.md. Desk synthesis of repo reports only (no web fetch, no measurement); did not read R-001a/b/c, R-003b, R-019b, R-014/R-014b in full. LoD1/LoD2 from footprint+lidar well covered; curbs/markings/signs/furniture, facades, tree species, ground materials: INSUFFICIENT EVIDENCE. Imagery-derived pixels and labels from CC BY-SA street imagery treated as blocked pending licence review. Unowned overlaps: sidewalk/curb vs road/building frontage (A7, C1 #505), tree vs host surfaces (B6, F7). Experiments X1-X9 proposed (not run; thresholds PROPOSED). Several items UNVERIFIED-BACKGROUND.

### R-016c Reproducibility contracts per class (Opus) status: awaiting-review (Codex)
- Report: research/reports/R-016c-reproducibility-contracts.md; checkpoints handoffs/R-016c-1.md, -2.md. 11 class contracts; shared rule: identity = byte/canonical-key equality only, tolerance = acceptance never identity; discrete outputs must name a guarantee (exact / proven margin / certified enclosure+fallback / frozen input).
- LOCAL-MEASURED: W2-B-03 predicate widths reproduced (2^23 m strict, 2^-17 m: 84/127/124/169/213 bits). DEDUCED, unreviewed: inclusive endpoint adds a bit (orient3d bound 130); Hadamard bound with wrapping arithmetic fits 128 bits (proposed Z1).
- CV outputs: frozen immutable content-addressed observations with full provenance (DEDUCED). Vulkan/HIP float behaviour facts came via a summarising fetch (needs primary recheck). 22 corrections K-01..K-22 to R-015/R-016/R-016b folded in. 4 owners unassigned (sec 7). Z1-Z8 not run. Same-family (Claude) => needs non-Claude review.

### R-028 Navigation, dynamic infrastructure, streaming (Sonnet) status: hand-back (awaiting review)
- Report: research/reports/R-028-navigation-dynamic-streaming.md. INSUFFICIENT EVIDENCE to pick routing structure, streaming family or update granularity. No new sources fetched; PUBLISHED labels inherited. Candidate invariants NV1-3, SV1-4 proposed (not adopted). Workload classes W1-W8 all PROJECTED; BNE numbers only as scenario parameters. Illustrative: 223.5 m/s with 2 km corridor => 5-27 Mbit/s (from R-017 1.5-7.6 MB/km2 ESTIMATE). Failure table F-1..F-14; experiments X1-X8 not run (need methodology review). Open ownership: WS03 vs WS13 vs WS10/C4 for sign/signal semantics. No source for signal timing/closures/snow. Routing literature unread (HYPOTHESIS).

### R-001e review result: CHANGES-REQUIRED (Opus). reviews/R-001e-review.md
- H1 circular framing (hybrid ownership contract imposed on all candidates makes HF+exceptions and volume+overrides "hybrid" by definition, a de facto elimination against the user directive); H2 gates test hybrid mechanisms, not representation-independent physical outcomes; H3 polyhedral/swept-only truth biases F9 cost comparison toward boundary/hybrid. Medium: best-of-N sub-variants, unowned band between heightfield samples and seam (A2), asymmetric DEDUCED/hypothesis labelling (propagates into R-026), unreconciled with R-001c/T-010/R-023.
- Usable now as input: sec 1-3, 6-7 and the sec 4 ownership/conflict design. Sec 8 plan MUST NOT be used.
- Disposition (R-001c precedent, no patch round): R-001e frozen as comparison input; findings H1-H3/M1-M4 routed to the T-010 freeze. R-026 line ~82 inherits H1 framing: treat as affected.

### M-001 partial result: PUBLIC collector stats pulled (user supplied endpoints; no token; no private source accessed)
- Report: datasets/bne_workload/REPORT_public_v0.md (OBSERVED-BNE, aggregates only). Covers concurrency/player-hours (7d + 22.3 d available), unique installs, country shares, client-side bytes/requests per host (24 h, 7 d). Raw JSON outside repo.
- STILL UNOBTAINED: CDN/origin bandwidth, cache-hit, storage ops, object sizes, costs, geographic cells. Need an authenticated/private source (awaiting user). 30d/90d unavailable (collector data starts 2026-11-11).
- May be given to R-017/R-024/R-025/R-028 as scenario parameters only (not as the new platform's workload).

### R-016c review result: CHANGES-REQUIRED (Codex). reviews/R-016c-review.md (5 Major findings; K-01..K-22 audited, mostly sound)
- F1: R-016c's inclusive-endpoint widths (130/173/218) are inflated; correct inclusive widths: orient2d 85, orient3d 127, incircle 169, insphere 213, origin-side 124 (strict orient2d 84). Listed incircle/insphere witnesses need 162/202 bits, not the claimed values. Separate exact-value from sign-only experiments in Z1; independent homogeneous big-integer oracle. (My earlier relay of "inclusive adds a bit, orient3d 130" is superseded: do not use.)
- F2: taint rule not carried through all dependencies (class 6, class 10 seam texels, protected manifest); cache single-result invariant must be scoped to reproducible actions. F3: one accountable owner + rejecting oracle per tested contract. F4: CV promotion/drift/output rights enforceable. F5: scope platform (GPU) evidence; unverified claims must not rank candidates.
- Repair round 1 on R-016c. A second round triggers reassessment.

### R-024r revision (Sonnet) status: hand-back (verification pending)
- Dispositions: research/reports/R-024/R-024-report.md sec 12; checkpoints handoffs/R-024r-1..3.md. Agent-reported: units fixed (decimal TB, native price+unit stored, load-time audit); raw curl re-fetch of B2, IDrive, Wasabi, Bunny, OVH, Hetzner, Tigris, CloudFront, AWS (no B2/Bunny price changed; IDrive 1 TB minimum; Wasabi 1 TB = 1024 GB); model now has separate request-hit/byte-hit, min billable sizes, CloudFront flat-rate and PAYG, Worker-gateway, CDN-fronted self-host rows with spare server + setup amortisation; [Nb] flag for OVH/Hetzner per-bucket limits.
- Changed conclusions (agent-reported, ESTIMATE/PROJECTED, not yet re-verified by the challenger): OVH 3-AZ $366 vs R2 $375 at 25 TB (reverses old $393); S3+CloudFront no longer excluded ($737 vs R2+CF $377 at 25 TB); self-host+Bunny Volume $7,502 vs $11,515 direct-only at 100 TB 10x; 20 KB reversal reproduced (R2 no cache $20,175 vs B2+Bunny Volume $5,195; R2+CF 90% request hit $3,975).
- Still UNVERIFIED: Deep Archive retrieval, Hetzner monthly cap, Tigris sustained-load terms, Akamai (reviewer-reported only), Fastly regions, R2/Pages limits (reviewer-cited). AWS bulk file version 20261129213300 sha256 prefix 4bd6b382 recorded. Written provider inquiries remain only a proposal (NOT authorized). Repair round 1 done; a further substantive round triggers reassessment.

### Decisions recorded 2026-12-03: M-001 sources approved (user provides exports; no authenticated access); T-010 scope cut approved => new task EX-0 freeze; exploratory prototype tier (E0) defined; provider inquiries NOT authorized. See PROJECT_STATE.md.
### EX-0 Independent freeze (Opus design -> Codex review before execution) status: assigned
### XP-1 Exploratory prototype proposals (Opus): rank small disposable CPU-only experiments by uncertainty reduction; each individually authorizable. status: assigned

### R-003b review result: CHANGES-REQUIRED (Codex, GPT family). reviews/R-003b-review.md
- Critical: Track 2 observation bundle can carry oracle answers (baked masks, structure tags, class-dependent lidar missingness, F6 ramp edges, IDs/order/seeds); G0/A-10 deletion/shuffle only catch direct reads. High: INV-J2 conditional on established passage and separation (culvert, tunnel, at-grade, missing topology cases); cannot yet rank candidates reproducibly (units undefined); LC5 can reject lawful turbo lanes, LC1/LC2 can admit illegal paths; solver guarantees exceed hypotheses.
- Citations: 3 memory references (Kohli-Torr, Chen, Kenesei, Kim, Hare) verified real and correctly scoped; no fabrication in load-bearing works; literature gap = insufficient evidence of absence. Schpok ACM DOI not independently accessible.
- Disposition (no patch round; same boundary-defect family as T-010-01): R-003b sections 1-7 usable as input; sec 8 plan NOT usable. Findings routed to the EX-0 freeze (information boundary) and later reconstruction-track methodology. LC5/LC1/LC2 findings go to the lane-connectivity criteria when a navigation experiment is proposed.

### XP-1 Exploratory prototype proposals (Opus) status: awaiting-user (individual authorization)
- Report: research/reports/XP-1-exploratory-prototypes.md; handoffs/XP-1-1.md. Eight proposals, none run: XP-01 predicate bit-widths (R-016c-review F1), XP-02 bridge/embankment/culvert/tunnel distinguishability from synthetic elevation (no candidate algorithm), XP-03 pack size/request counts from public BNE request sizes, XP-04 which cost-model input most often changes cheapest stack, XP-05 exhaustive update/manifest protocol check, XP-06 streaming readiness at speed, XP-07 float near-tie sign flips and exact-fallback rate, XP-08 single-writer seam ownership (results stay out of comparisons until EX-0 freezes oracle rules).
- ESTIMATE: each <=0.1-1 CPU-h and <100 MB; total about 5 CPU-h, 0.6 GB; one at a time. Recommended first three: XP-01, XP-02, XP-04. All can start without EX-0. XP-03/04/06 share BNE averages (not independent). XP-02 'indistinguishable' threshold (Bayes error >= 0.4) PROPOSED, needs sign-off. BNE '84.6 KB' mean has ~5% MiB/KiB unit ambiguity.
- Side finding: /home free space differs from AGENTS.md figure (see df in coordinator log); AGENTS.md/RESOURCES.md figures need refresh.

### R-016d Reproducibility revision (Opus) status: hand-back (non-Claude re-review pending; not dispatched)
- Report: research/reports/R-016d-reproducibility-revision.md (sec 0 disposition table); checkpoints handoffs/R-016d-1.md, -2.md. R-016c not edited.
- Agent-reported: widths recomputed (python -I) and match the Codex table at 2^-17 m: 84/85, 127, 124, 169, 213; R-016c's 130/173/218 were the 2^-18 m numbers and are withdrawn; further R-016c errors found (K-23: 0.1 mm and insphere 1 mm/1 um/1 nm widths). Two model families (Opus recompute, Codex review) agree on the 2^-17 m widths, but both are arithmetic on the same stated assumptions (not independent of the shared problem statement). Z1 split into Z1a exact value / Z1b sign vs homogeneous big-integer oracle. Taint/variability computed over every dependency; variable actions keep all results and reach protected builds only via explicit freeze pin. 20 contract instances each with proposed owner + rejecting oracle; unassigned instance cannot pass or rank a candidate.
- Needs user assignment (proposed owners): decision function WS15, identity registry WS02, observation store WS02, one interface owner per type. Open: exact incircle/insphere maxima, CV-output rights (R-014b: UNCLEAR-BLOCKING), non-Claude re-review, methodology review before Z1/Z6/Z9/Z10. GPU claims (P2/H1/V1/V2) REPORTED, not inspected at primary source.
- Implication for XP-01: width question largely answered by arithmetic from two families; XP-01 narrows to sign-agreement/overflow witnesses (Z1b) and exact incircle/insphere maxima.

### EX-0 freeze spec (Opus) status: awaiting-review (Codex, required before execution)
- Spec: architecture/EX-0-freeze.md (249 lines); handoffs/EX-0-1.md. Nothing run. Validates the HARNESS only: 15 purpose-built test doubles (honest + deliberate cheaters); 6 root invariants; Track R (reads truth) vs Track C (reads observations only), build step + query step, build artifact is the only channel. Boundary: per-case sandbox, no network, scrubbed metadata; holdout seed drawn after freeze; hash-derived streams; opaque IDs/order; detectors: byte-identical observation pairs with different hidden classes (primary), accuracy bound, sentinels, canary scans, artifact swaps, pairwise/conditional leak audit (L1-L6). claims(p) returns the full owner set; fixtures F-C1..3, F-I1..8, F-S1..3; checker mutants M1-M15; misconfigured sandboxes MS-1..6. ESTIMATE <=300 MB disk, <2 GB RAM, 20-40 CPU-min.
- Caveats: all agents run as the same Unix user so seed custody, author separation, no-rerun and log integrity are convention + tamper evidence only; bwrap installed but unprivileged operation on this kernel UNVERIFIED (precheck P0 fail => EX-0 BLOCKED, no fallback to convention); toy worlds (dyadic boxes, binary class); leak audit misses three-way encodings; thresholds PROPOSED, need user approval.

### EX-0 review result: CHANGES-REQUIRED (Codex). reviews/EX-0-review.md. status: changes-requested (PARKED; blocks ONLY formal comparative benchmarks)
- EX0-R1 Critical: oracle leak inside the declared inputs can pass (no independent check of the V-sampler or full serialized O/Q against a frozen schema; paired construction shares V so passes by construction; conditional audit omits the allowed tag jointly with x). R2 High: byte-identical-pairs gate can omit leaks (Q and build artifacts not bound; NONDET escape). R3 High: P0/boundary probes can validate a weaker launch than claimed (needs fail-closed effective-view preflight with exact launcher; fds, /tmp, metadata). R4 High: mutant kills/acceptance underdetermined or self-confirming (need frozen witness manifest, baseline vs single-fault on same input). R5 High: Track R can show fixture agreement without validating committed-artifact authority.
- Earlier findings: T-010-01 open for EX-0, R-003b finding 1 open for the toy analogue, T-010-03 partly closed, R-001e H2 closed for the EX-0 query surface.
- ROOT-CAUSE NOTE: the information-boundary defect family has now appeared in T-010-01, R-003b-1 and EX0-R1. Pattern: leak ABSENCE is argued by detectors; the reviewer's fixes all point to constructing inputs from a frozen minimal canonical schema with custodian-side reference vectors rather than auditing for leaks. Corrections are specific and finite (apply when a formal comparison is next needed). NO further repair round dispatched now: exploratory prototypes (XP-01/02/04) do not depend on EX-0, and user priority is empirical evidence over refining documents.

### 2026-12-03 workflow adjustment recorded (PROJECT_STATE.md, REVIEW_POLICY.md). EX-0 status: parked. XP-01(narrowed), XP-02, XP-04: authorized, assigned. EXT-001..006 prompt preparation: assigned. Standing exploratory authorization active.

### EXT-001..006 external research prompts (Sonnet) status: done, ready for user (coordinator audit passed)
- Files: external-research/EXT-00{1..6}-*.md + INDEX.md (priority, dependencies, return format; returns go in external-research/returns/). Audited by coordinator: no project/provider/cost/internal-ID/candidate-architecture leakage (grep + full read of EXT-002). Author read only part of the BNE report for failure modes (generic list). User decides which to run; suggested P1: EXT-001, EXT-002, EXT-006.

### XP-01 (narrowed) Predicate width witnesses (Codex) status: done, EXPLORATORY, coordinator-reproduced
- experiments/XP-01/ (SCOPE.md predeclared; RESULTS.md; results.json). Coordinator re-ran from a clean copy: results.json byte-identical except process_cpu_seconds (8.618 vs 8.581). CPU 8.6 s; <100 KiB.
- LOCAL-MEASURED: 165,344 evaluations all matched expected signed residue; value recovery exact wherever the determinant fits the width; predicted signed-128 failures observed (inclusive orient3d at 2^-18 = +2^127, incircle and insphere lifted witnesses at 128 bits); 188 degenerate cases = 0 even with wrapped intermediates; ordinary swap negation fails at -2^127 (modular negation holds); largest incircle/insphere magnitudes found 8K^4 / 48K^5 on the grid (full-domain maxima still open). Coordinator spot check: 16*K^3 = 2^127 at K=2^41 (2^-18 m inclusive), and 125 bits fits signed 128 at 2^-17 m.
- Decision affected (DN-C/DN-D, no quantum chosen): signed 128 admissible for exact orient3d at 2^-17 m and for strict endpoints at 2^-18 m under modular arithmetic; ruled out for inclusive endpoint at 2^-18 m, and for exact lifted (incircle/insphere) values at 2^-17 m. Single-host Python simulation; says nothing about native int128 speed, adaptive/sign-only predicates, or GPUs. Next: reuse witnesses as fixtures in the exact-value harness (XP-07).

### XP-02 Crossing observability census (Codex) status: done, EXPLORATORY, coordinator-reproduced
- experiments/XP-02/ (DESIGN.md, census.py, results.json, curves.csv 3,648 rows/304 operating points/12 arms, RESULTS.md). Coordinator re-ran from a clean copy: curves.csv byte-identical, results.json identical ignoring timing; 36.1 CPU s; numpy already installed (nothing installed).
- User requirements satisfied: 0.4 used as reporting marker only; theoretical Bayes error (model-based, stratified MC with SEs) kept separate from measured nearest-centroid accuracy; priors (0.20 x5; pairs 0.50) and chance baselines stated; continuous curves, confusion matrices, noise/pooling/correlation sensitivity; additional observations quantified; no claim that classifier weakness proves ambiguity.
- ESTIMATE/DEDUCED (synthetic model; authored assumptions): at 2 m pitch / 30 m span the 3x3 DSM window misses shoulders so bridge, culverted fill and tunnel have identical DSM likelihoods (pair Bayes error exactly 0.500; five-class >= 0.60 at any noise; repeat acquisition cannot help). With a modeled side-looking terrain product: five-class 0.600 -> 0.404, bridge/culvert 0.500 -> 0.011; a 5 m DSM window already detects some flanks => challenges a blanket DSM-only ambiguity claim. Gains at 2 m/2 m (over DSM): fallible tag 0.300, flank profile 0.178, oblique void 0.149, same-pose repeat and navigation requirement <0.001.
- CAVEAT (coordinator): the exact-ambiguity result is largely a consequence of the modeled window geometry (window narrower than span) and favorable simplifications; tag/void/navigation probabilities are authored assumptions; real DTM independence is the key unknown. Supports retaining an UNKNOWN class in Track 2; supplies no real detection rate, no accuracy and no gate.
- Decision affected: Track-2 observation records must carry terrain-product provenance and be able to represent unknown/prior-determined classes. Next: vary flank stations at fixed physical footprint across pitches (separate averaging from coverage); then real-data check of how often terrain products give independent undercrossing ground (EXT-002 may find existing evidence).

### XP-04 Cost-model ranking-flip map and VOI (Sonnet) status: done, EXPLORATORY/PROJECTED, coordinator-reproduced
- experiments/XP-04/ (xp04_flip.py, RESULTS.md, out/*.csv, results.json). Coordinator re-ran with the same directory layout: 10/11 outputs byte-identical; results.json differs only in absolute path strings and cpu_seconds. 22 s CPU, 258 MB RSS. cost_model.py unmodified; fail-first checks (R-024 $1,538 and $5,195 reproduced) passed.
- Findings (model-conditional; all PROJECTED; ranges chosen by the agent): delivered/stored multiple is the only workload input that flips the cheapest stack at every baseline (OAT flip rate 1.00) via a free-egress cliff near 3x from IDrive/B2 "3x stored" terms (one provider-page term, primary-raw); GET size, object size, hit ratios and churn matter mainly via [Nb] capacity-eligibility flags, not prices; 15 of 28 stacks never cheapest in any sample (R2 no cache, B2 direct, Wasabi, all S3/CloudFront rows, Worker gateway, others): candidate-elimination signal only (latency, durability, terms and ops not modelled; 'never cheapest' != unsuitable); runner-up within 10% in 9% (ALL) to 34% (CAPCLEAN) of samples, so winner labels are fragile; Akamai CAPCLEAN wins (6.1%) rest on an unverified price and no capacity entry: treat as artifact; price census 80 primary-raw / 33 primary-earlier / 6 unverified numeric.
- Decision affected: which pending Cloudflare statistic matters most: total delivered bytes/month relative to stored bytes (delivery multiple); then GET-size distribution and peak origin req/s. Hit ratios rank low. Next: re-read IDrive/B2 free-egress ratio terms (does the cliff exist as modelled, plus fair-use), then rerun with ranges narrowed by measured delivery.
- Commit hygiene: Wave 2 reports/reviews/handoffs were untracked until this commit (agents do not commit); committed by explicit directory, no -A.

## 2026-12-03 EXT-006 (Codex) spot-check
- Return: external-research/returns/EXT-006-report-codex.md (20 datasets, metadata-only, nothing downloaded).
- Primary-page spot-check (3 of the load-bearing claims), PUBLISHED, by web-fetch agents reading original pages:
  - LINZ 1 m DEM: CC BY 4.0, +/-0.2 m vertical and +/-1.0 m horizontal (95%) are SPECIFICATIONS not measurements, NZVD2016: CONFIRMED. Page notes per-tile accuracy may differ (amalgam of surveys).
  - swisstopo free-geodata terms: use, distribute, process, commercial use allowed with mandatory source reference: CONFIRMED. But the page does not name swissALTI3D/swissTLM3D/SWISSIMAGE (per-product pages not checked); swissALTIRegio/swissEO need different attribution; excessive-use clause; FSDI general terms (geo.admin.ch/terms-of-use) not read. Report's "yes" for those products is PARTIALLY verified.
  - PLATEAU site policy: PDL 1.0 default, CC BY compatible, ODC-BY/ODbL options: CONFIRMED. Page does not itself state commercial use/redistribution; PDL 1.0 text not read; some content restricted by other law (Survey Act). Report's "commercial" implication UNVERIFIED here.
- NOT yet checked: NVDB CC0 scope, Singapore ODL, GUGiK, US federal inventories, PGC, GEBCO.
- Status: EXT-006 = useful lead list, licences partially verified; not authoritative. EXT-001/002 still running.

## 2026-12-03 EXT-001 and EXT-002 (Codex) returns
- Files: external-research/returns/EXT-001-report-codex.md, EXT-002-report-codex.md (desktop research, no downloads, no software run).
- EXT-001 top reuse: PDAL, GDAL/PROJ, SUMO netconvert, Roofer (buildings), OSM2World. EXT-002 top reuse: USGS 3DEP + FHWA inventories, ASAM OpenDRIVE + qc-opendrive, SUMO netconvert. Both say no source shows reliable recovery of multilevel order, hidden bore geometry and lane topology together.
- Convergence on netconvert is NOT independent evidence (shared public sources; same family).
- Spot-check (PUBLISHED, primary pages): ASAM OpenDRIVE 1.9.0, released 19 May 2026: CONFIRMED. SUMO licence EPL-2.0 (GPL v2+ secondary): CONFIRMED. SUMO "1.28.0, Oct 2026" claim NOT confirmed: DLR download page shows latest 1.29.0 dated 03.12.2026; EXT-002 pin/version statement is stale or unsupported (minor).
- Unchecked: all other citations, 3DEP public-domain status, qc-opendrive MPL-2.0, Roofer/3DBAG figures.

## 2026-12-03 Phase 2 transition (user directive)
- User supplied 7 external Deep Research reports (stored research/external/EXT-01..07.md), accepted invariants, authorised local compiler implementation (M0..M5), autonomy and escalation policy.
- Dispatched: M0 implementer (opus), EXTSYN-A (EXT-01..04), EXTSYN-B (EXT-05..07, Rotterdam/Bergen data check). Merge into research/external/SYNTHESIS.md afterwards.
- Pending user: RESOURCE_REQUEST.md.

## 2026-12-04 status (coordinator; appended at task completion)
- DONE+committed: M2-c landing, VAL-2/EDGE-1 validators, BIN-1 formats, REF-1/2 (Nonnekloppen only), M3-T/T2/T3 (TIN default, footway class), M3-B/B2 (310/345 LoD2.2), M3-V/V2 (instances), BRG-1 (taxonomy+fixtures), MARK-1 (prototype, hooks not applied), VERIFY-1, DR round 2 stored (research/external/dr2).
- RUNNING: M3-K kerbs re-triangulation; M3-B3 sliver-free roof ramps (coverage must not cost accuracy); MARK-2 conventions from lane topology/junction connectivity; BRG-2 supports solver/gates.
- QUEUED: independent Codex review of M3 stack; integration build (all products, baseline camera set incl. ground-level views, exact release/code digests on every size/perf number); REF-3 generalisation beyond Nonnekloppen; MARK topology hooks; REG-1 (BNE GitHub report NOT yet received 2026-12-04; combine with requirements/source/worldgen-hard-list-1202.md; treat historical statuses as stale); licensing in parallel (ODbL, AHN5 CC BY, Hoydedata conflict, per VERIFY-1); no publication.
- User priorities 2026-12-04: localized terrain error + triangle density + storage efficiency; vegetation precision with recall; exact artifact revisions in all comparisons.
- 2026-12-04 plan for integrated build: render with tools/visual/views/{rotterdam,bergen}_slice1.json (22/25 baseline views incl. 04-06 street, 07 bridge deck walk, portals) + ADD ground-level vegetation/building/terrain views (not in baseline); label with release+code digest; review brief in reviews/M3-REVIEW-BRIEF.md. Peer-requested load pause active (BeamNG.Earth in-game check) until their 'resume'.

## 2026-12-05 status (coordinator; appended at task completion)
- DONE+committed+pushed (public repo TecnaGamer/open3dEarth): INT-1 integrated Rotterdam/Bergen builds + renders (3809f38); PERF-2 indexed water distance/STRtree, byte-identical, Rotterdam CPU -32% (00a0049); VAL-2 validation register (906b6ed, docs/VALIDATION_REGISTER_INT1.md); RUST-2 native gate kernel + fail-closed opt-in cross-check, 0 mismatches over 9M+ real pairs, three platforms (99264ea); BRG-3 refline rejection root causes + per-cell prism ownership (5a22a71); INT-3 markings + bridge records as optional derived products with validators (67ff5f0); viewer markings overlay (36fb12d).
- Directives: requirements/USER_DIRECTIVE_2026-12-04_verbatim.md (authoritative), decisions U (integration milestone) and V (AAA-level target, incremental detail-ready contracts).
- Key findings: refline accepted groups stay 1/13 (Bergen 1, Rotterdam 0); 9 of 13 are the Nygardstangen interchange needing a junction/road-link model (BRG-4); integration defects fixed (rule masking, plan-only prism test, truncation counted as rejection, whole-group reject for 1-7 m2, blank NL wvk); REF-2 silently lost 81% of dcd5 deck (now coverage rule). Validator: Rotterdam 20 / Bergen 23 failing subchecks unchanged; kerb build regressions (KERB-2 owner); drivable_slope has no owner (TERR-3).
- RUNNING (light window, design only): BRG-4-DESIGN (junction model). NEXT heavy (after 6:15 PM ET): independent Codex review of BRG-3/INT-3 (briefs in handoffs/REVIEW-BRIEFS-2026-12-05.md), integrated showcase build (INT-3 configs + BRG-3 code + kerbs decision), BRG-4 implementation, TERR-3, KERB-2, RUST-3 (box sweep+classify+lo/hi), CAS fsync fix.
- Constraints: BeamNG.Earth peer schedule (heavy work niced, 3:00-6:15 PM ET light only on 2026-12-05, one compile at a time, max 8 threads); ODbL blocks publishing compiled products.
