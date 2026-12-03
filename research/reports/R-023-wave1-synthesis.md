# RESEARCH REPORT: Wave-1 cross-report synthesis (conflicts, dependencies, experiments, evidence, coverage, user decisions)

- Task: R-023   Role: synthesis (decision support only)   Author model: claude-opus-5-5 (Claude family)   Date: 2026-12-03
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION
- Inputs read in full: AGENTS, TASKS, REQUIREMENTS, DECISIONS, PROJECT_STATE, RESOURCES, DATA_POLICY, RISKS, research/BACKLOG, traceability headings,
  R-001a, R-001b, R-001c (revised), R-002, R-003, R-014 + datasets/source_catalog.yaml (summary), R-015, R-016, R-016b, R-017, R-019 (+yaml skim),
  R-019b (+corrections yaml skim), R-021 (+yaml), R-021b (+yaml). Verdict headers only: T-001, T-003, T-006, T-008.
- **Nothing is decided here.** No architecture, language, DB, CRS, index, format or renderer is chosen (AGENTS rule 5). "Stronger evidence" means
  the better-supported claim, not an adopted one. Recommendations in section 6 are about process and approvals, labelled as recommendations.
- Nothing was installed, downloaded or run. The only LOCAL-MEASURED item is a `grep` count of catalog entries (L-09).
- Citation form: `R-003 §8 X1 (l.287-297)` = file research/reports/R-003-transportation.md, section 8, experiment X1, line numbers.
- Family caveat: this synthesis is Claude-family, as are 13 of the 14 wave-1 reports (only R-001b is Codex). See section 4.3.

---

## 0. Headline findings

1. **R-016b corrects R-016 and R-015 on load-bearing points.** Five other reports still carry "tolerance-equal" or "round then compare" acceptance
   wording that R-016b shows cannot work as identity for discrete outputs (C-02). These need harmonising before any thresholds are approved.
2. **Experiment thresholds conflict across reports for the same fixtures.** Examples: deck-end step 0.005 m vs 0.01 m, slope 0.2° vs 0.5° (not the same
   quantity), three different clearance definitions, worker counts and permutation counts that differ in every report (C-13 to C-19).
   R-003 was written without R-001, so its X1/X5 values were never reconciled with the merged R-001c plan.
3. **Coordinate contract is the most-cited missing interface.** Seven reports assume or need it (R-001a/b/c, R-003, R-015, R-016b, R-019b). No report
   allocates an error budget across the canonical quantum, the solvers and the experiment tolerances (C-21, section 1.3).
4. **Licensing gaps:** FABDEM, MS building footprints, Building3D, the EGM2008 grid and Google 3D Tiles appear in reports but not in the source catalog.
   Software licences (GPL/AGPL/NC) are scattered across five reports with no catalog. The catalog entry count is stated three ways: 35, 29 and 31 (L-01..L-09).
5. **Decision ordering:** licensing posture, accuracy semantics and approved thresholds come first. Then the representation-neutral contracts (determinism
   levels, ownership semantics, oracle). Then coordinates and index. Representation and the transport interface come after that, then storage and
   interchange. There are four dependency cycles; each needs a provisional, versioned contract to break it (section 2).
6. **Experiments:** about 95 proposed experiments collapse to 23 register clusters. A **first batch of 9 items needs no downloads, no third-party code and
   no GPU**. It still needs user approval to run Phase-3 experiments at all (section 3.3).
7. **Coverage:** 12 of the 21 workstreams have no dedicated research yet. Issues with no or only incidental coverage: A10, A11, B5, B7, B8, C2, C4, C5, E5, E6,
   E7, plus all F-series beyond R-019b's adapter-contract list (section 5).
8. **Evidence quality:** most PUBLISHED claims rest on summaries of fetched pages written by a small model. Many legal and licence verdicts rest on a secondary
   aggregator (Mapterhorn attribution.json). Storage figures are ESTIMATE only. The determinism and geodesy reports, Claude-authored, have had no
   non-Claude review (section 4).

---

## 1. Conflicts and contradictions between reports

### 1.1 Corrections already filed (status of the corrected file noted)
| ID | Original claim | Correction | Stronger evidence | Status / consequence |
|---|---|---|---|---|
| C-01 | R-016 §1 item 4 (l.11): GPU output "verified within a declared tolerance and re-quantised before it becomes canonical" | R-016b §5.5 #1 (l.174): re-quantisation is itself a discrete decision, so flips return. Defensible variant: certified filter with exact CPU fallback, built only from guaranteed-bound ops | R-016b (DEDUCED + CUDA guide [N2] PUBLISHED: libm bounds "not guaranteed") | R-016 file **not amended**. Readers of R-016 §9.1 must use R-016b §9 |
| C-02 | R-016 I1 (l.23) "same bytes (or declared-tolerance equal)" | R-016b §5.2 (l.120), §5.5 #7: tolerance-equality is not transitive, so it cannot be identity or a cache key | R-016b (elementary topology; Lamport [B1] analogue) | **Propagates to:** R-001a E6 fallback (l.457); R-001c M6 alternative "pre-declared tolerance fallback" (l.296, l.411); R-003 X3 "within 1e-9 m if declared" (l.306); R-002 E4 "identical after documented canonical rounding" (l.103); R-016 X3 tolerance T (l.124). R-015 X6 "≤ 1 mm across partitions" (l.265) is compatible only if the partition is a declared manifest input (C-19) |
| C-03 | R-016 B1 "thread-order independent by associativity" (l.55, table l.87) | R-016b #2: holds for +, −, × without overflow only; division, rounding shifts and constructions are not covered; signed overflow is UB | R-016b | Open in R-016 |
| C-04 | R-016 B2 "constructed coords no"; B3 "CPU-only" (l.56-57) | R-016b #3/#4: constructions can be bit-reproducible under strict IEEE; GPU strict IEEE is possible; GCC and CUDA contract FMA by default [T1, N2] | R-016b (PUBLISHED GCC/CUDA docs) | Open in R-016 |
| C-05 | R-016 rec 2 (l.139): worker capability descriptor in the cache key | R-016b #11: correct for L1 classes only; for L0 classes a split key hides non-determinism, so dual-run verification is needed | R-016b (DEDUCED) | Open |
| C-06 | R-016 X6 (l.127) "id changes iff output bytes could change" | R-016b #12: untestable; reworded | R-016b | Apply the reworded criterion when approving X6 |
| C-07 | R-015 §5.3 (l.199): C1/C2 float coordinates have "no" exact predicates | R-016b §5.1 (l.110): exact predicates on doubles exist (Shewchuk, CGAL Epick, S2); R-015 conflated exact predicates with bit-identical storage | R-016b; R-015's own S2 citation [R3] agrees | R-015 not amended |
| C-08 | R-015 C3 (l.87): int64 "exact predicates with 128-bit intermediates", example quantum "1 µm or 0.1 mm" | R-016b §1 item 5 (l.14), §5.1: int128 suffices for orient2d/3d only at q ≳ 7.6 µm; incircle needs 192 bits, insphere 192-256; 1 µm fails orient3d in int128. Candidate dyadic window 2^-17..2^-13 m | R-016b (LOCAL-MEASURED arithmetic, crude upper bounds; **no independent review**) | Needs non-Claude check (W2-B) |
| C-09 | R-019 (l.27): OpenDRIVE licence "ASAM terms, free download with account/terms"; same framing in R-001a (l.74), R-003 (l.204), R-021 (l.64) | R-019b §3 (l.67): spec 1.9.0 grants an "unlimited license to use" (RAW) | R-019b (raw text). Both can be true: download behind a terms click, content licence unlimited | R-019 corrections yaml filed |
| C-10 | R-019 meshopt "mode 1" limitation | R-019b (l.40): misread; mode 1 is triangle lists, mode 2 other index types (RAW) | R-019b | Filed |
| C-11 | R-019 "3D Tiles Next" stub | R-019b: it is 3D Tiles 2.0, "in development", built on an unpublished glTF 2.1 (RAW) | R-019b | Filed |
| C-12 | R-001c v1 tally 19/2/5; val3dity cited as conflict-detection precedent | T-008-01/02 → R-001c §3.2 (l.213): 20/2/4; val3dity credited for geometric checks only (§2.3 l.155-157) | T-008 (Codex) + R-001d | Revised; **T-009 non-Claude verification pending** |

### 1.2 Tolerance and threshold disagreements (all values are PROPOSED; none has empirical or design-code support)
| ID | Metric | Values by report | Nature | Note |
|---|---|---|---|---|
| C-13 | Approach / deck-end / ramp-merge position step | R-001a E2 ≤ 0.005 m (l.453); R-001b ≤ 0.01 m (l.104); R-001c merged ≤ 0.005 m (l.289); R-003 X1 ramp merge ≤ 0.01 m (l.296), X5 deck end ≤ 0.01 m (l.316) | Value conflict on overlapping fixtures | R-003 did not read R-001 (R-003 l.5). One value per fixture is needed |
| C-14 | Slope / tangent / heading at joins | R-001a 0.5 % grade jump; R-001b 0.2° along-travel tangent; R-001c ≤ 0.2° measured as an angle (l.290); R-003 X1 "heading jump ≤ 0.5°" (l.296), X5 "grade change ≤ vertical-curve spec" (l.316) | Partly **different quantities**. R-003's "heading" may be plan-view, while R-001's is along-travel vertical tangent | Define the quantity before setting the value |
| C-15 | Clearance | R-001a reproduce 5.0 m ± 0.01 m; R-001b continuous min ≥ 4.50 m at 4.55 m nominal; R-003 X1 separation ≥ clearance + structure depth (5.0 + 1.5 m) (l.293-294) | Three different measured objects | R-001c keeps CL-A and CL-B as separate fixtures (l.369-372). R-003's separation includes deck depth. Jurisdictional minima are unverified (R-003 §3.4 l.143) |
| C-16 | Placement contact (B6) | R-001a 0.05 m; R-001b 0.02 m + invalidation on support edit; R-001c merged 0.02 m (l.295) | Value conflict | |
| C-17 | Determinism repetition | Workers: 1/2/8/32 (R-001c M6 l.405), 1/8/64 (R-015 X2 l.261), 1/2/4/8/16 × 10 repeats (R-016 X1 l.122), 1/4/16 (R-016b Y5 l.216), "3 repeated runs" (R-003 X1 l.297). Permutations: 10 (M6), 20 (R-016 X2, Y5), ≥ 50 (R-002 E4 l.103), 100 (Y9) | Design conflict | Host has 16 threads (PROJECT_STATE l.12). One harness needs one parameter set (W2-A) |
| C-18 | Tile/offset matrices | R-001c M7: 12 + 10 + 9 runs (l.413-419); R-003 X3: offsets (0,0), (17.3, 41.9) m, half tile (l.305); R-015 X6: shifts 0.37 and 0.5 cell, two depths, two index families (l.265); R-016 X9 (l.130) | Design overlap | Merge into one matrix. R-015's "two index families" is needed to separate index effects from partition effects (R-015 §9.6) |
| C-19 | Partition dependence | R-015 X6 allows ≤ 1 mm declared deviation for algorithms not claiming partition invariance (l.265), while INV-G4 requires bitwise seams (l.37) and R-016b says anything hashed or seam-shared must be bit-canonical (l.120-123) | Tension, not a contradiction | Consistent only if the partition is a frozen manifest input and results across partitions are labelled L2 (never identity) |
| C-20 | Float32 precision radius | R-015 §1 item 3 (l.14) and X7 gate (l.266): 1 mm spacing "within about 8 km"; R-015's own table (l.134) shows spacing 9.8e-4 m up to 16.4 km; R-001c §1.3 (l.80-83) uses 16,384 m | Internal inconsistency in R-015 (DEDUCED from its table); conservative by 2× | Harmless for safety, but the X7 gate should state which bound it uses |
| C-21 | Error budget allocation | R-016b bounds q by an **assumed** 1 mm drift and k = 10 snap stages (l.104); R-001c uses 5 mm step and 10 mm seam; R-003 uses 10 mm | Gap | No report allocates error between quantum, solver and instrument. Needs the user's accuracy semantics (U-06) |

### 1.3 Coordinate-frame assumptions (no report states a complete numerical contract)
| Report | Assumption | Tension |
|---|---|---|
| R-001a §5.2, R-001b §5 | 12 B float32 XYZ vertices; R-001a 16-bit heights with unstated quantum; frame unstated (R-001c §1.3 l.78-84) | Float32 is unusable for absolute values (R-015 l.133). Valid only in local patches ≤ ~16 km at mm budget |
| R-003 §7.1 item 9 (l.261) | Local frame per element or domain; evaluation in (s, t, h) | R-015 C5 (l.89): result depends on the anchor unless the anchor is canonical. R-016b N-e (l.64): only exact integer translations, never rotations, keep exactness |
| R-015 §4.1-4.2 | Candidates C1-C7; datum D-a/b/c; vertical V-a/b/c; INV-G2 no authoritative float32 or client-local values | Vertical policy is open and its ownership is split WS07 vs WS15 (R-015 Q2) |
| R-016b §4.1, §5.1 | Dyadic q in absolute ECEF ±2^23 m, or translated local frames for degree-4/5 predicates | Decimal quanta (R-015 C3 "0.1 mm") add a rounding decision (R-016b l.108) |
| R-019b §9 item 2 (l.305-308) | Adapter contract: CRS + realisation + epoch; per-chunk double anchor + local frame | I3S global mode only EPSG 4326/4490 (l.54); 3D Tiles region volume undefined across ±180° (R-015 §6.12) |
| R-002 E3(d) (l.102) | Swapped-CRS and dropped-minus-sign fixtures must be rejected at input | Requires per-source CRS and epoch metadata (R-015 INV-G6) |
| R-017 §5.4 (l.101) | Refers to "R-ACC accuracy needs" | **No R-ACC exists** in REQUIREMENTS.md |
Missing everywhere: the vertical reference for the nominal water surface (A4; R-001c §6.2 l.492) and the epoch the canonical world represents (R-015 Q1).

### 1.4 Licence conflicts (R-021/R-021b/other reports vs R-014 catalog). Not legal advice
| ID | Item | Claims | Stronger evidence | Action needed |
|---|---|---|---|---|
| L-01 | FABDEM | R-002 l.31 and Q4: licence not checked, not in R-014; R-021b l.33: data "freely available for non-commercial use" (page OPENED, exact licence text unread) | R-021b | **Absent from catalog.** R-002 E7 and R-021b exp 1 depend on it |
| L-02 | Overture Transportation sources | R-014 l.38: ODbL + TomTom "no licence stated" → UNCLEAR-BLOCKING; R-002 l.25: snippet says OSM only; R-003 l.129: "ODbL (per R-014 checkpoint, not re-verified)" | R-014 (attribution page; small-model summary) | R-014 exp 4 (ask Overture) needs outward-contact permission |
| L-03 | GERS as identity precedent | R-021 l.76: "stable IDs for joining and tracking over time; directly relevant precedent"; R-002 l.10, l.26: no split/merge mapping, base/building_part uncovered, all IDs replaced in 2025-06-25.0 | R-002 (GERS docs pages vs R-021's landing page) | Treat GERS as an ID-registry precedent only |
| L-04 | Mapterhorn | R-014: OK-WITH-NOTICE, no product terms found; R-021 l.46: product licence not found | Same facts, different confidence. R-014's verdict rests on per-source attribution.json (secondary) | Keep "per source" and treat the product licence as unverified |
| L-05 | swisstopo | R-014: OGD, OK-WITH-NOTICE; R-021 l.70: swissBUILDINGS3D terms "not on page" | Product-specific terms unverified | Per-product check |
| L-06 | Sources used in reports but absent from catalog | MS GlobalMLBuildingFootprints, CDLA-P-2.0 (R-017 l.29); Building3D, CC BY-NC-SA (R-021 l.84); Google Photorealistic 3D Tiles, ToS forbids derived 3D (R-021 l.37); EGM2008 grid (R-015 X9); PLATEAU data; NYC 3D model, no licence found (R-021 l.73); MERIT DEM | – | Add to catalog (W2-E) |
| L-07 | Software licences (no catalog) | CGAL GPL/LGPL per package (R-001b, R-021, R-016b agree; per-package unverified); val3dity GPL-3.0 (R-021 l.30) although R-001a/c use it as the validator precedent; 3DGS reference code NC (R-001c B-7, R-021); HEALPix GPLv2, DGGRID AGPL (R-015); roofer GPL, OpenMVS AGPL, City3D GPL, osm-merge AGPL (R-021/b). PROJ: MIT per R-015 (proj.org) vs "not shown" in R-021 (l.50). OpenUSD: TOST 1.0 per R-001b and R-019b (RAW) vs "commonly Apache-2.0, unverified" in R-021 (l.65). 3D Tiles spec: CC BY 4.0 per R-019b (RAW) vs "not shown" in R-021 | R-015 for PROJ, R-019b for OpenUSD and 3D Tiles | Software-licence catalog needed. Copyleft tools usable as separate processes is a legal question (U-07) |
| L-08 | Experiments using unclear sources | R-017 X4 uses NAIP, UNCLEAR-BLOCKING in catalog (R-017 flags "confirm first", l.132). R-017 X2 uses GLO-30, whose commercial terms are UNCLEAR, for internal measurement only | – | Approve only as internal measurement |
| L-09 | Catalog size | R-014 l.5: "35 entries"; TASKS l.22: "29 sources"; `datasets/source_catalog.yaml` has **31** `- id:` entries (LOCAL-MEASURED, grep) | File count | Fix the counts in R-014 and TASKS |

### 1.5 Standards claims (R-019 vs R-019b vs other reports)
| ID | Topic | Claims | Stronger evidence |
|---|---|---|---|
| S-01 | OpenDRIVE 1.9 superelevation | R-019b l.113, l.338: "not confirmed in 1.9 TOC"; R-001a l.73: not confirmed from headings; R-003 l.59-62 [F]: §10.5 of 1.9.0 fetched, superelevation and shape quoted; R-001c B-4: verified in 1.8.1 | R-003 (page fetched; small-model summary) |
| S-02 | Lanelet2 3D | R-003 l.99-100: "2D and 3D" (README); R-019b l.70: maps assumed in the x-y plane, z only for crossings, "2.5D" layer hack (RAW doc) | R-019b. Compatible reading: 3D coordinates, planar topology |
| S-03 | CityJSON base model | R-021 l.61: encoding of CityGML 2.0 (OGC page); R-019b l.61: CityJSON 2.0.2 encodes a subset of CityGML 3.0.0 (RAW); R-001b: subset | R-019b for the current version |
| S-04 | IFC 4.3 status | R-001a l.67: ISO 16739-1:2024 (catalogue metadata; R-001c A-12 UNREACHABLE); R-019b l.65: ISO identity not confirmed; R-021b l.73: "ISO-approved" on buildingSMART repo (OPENED). No IfcTunnel in 4.3.x: R-019b (repo search, DEDUCED) agrees with R-001a (IFC-Tunnel targets 4.4, secondary) | Moderate: one opened repo statement; iso.org unreachable for all three |
| S-05 | 3D Tiles 1.1 identity | R-019 l.53: id/date not confirmed; R-001a, R-019b (RAW): OGC CS 22-025r4, approved 2022-12-17 | R-019b |
| S-06 | OpenDRIVE stacking | R-003 l.66: no explicit stacking/level concept in the TOC (DEDUCED); R-019b l.66 lists "junction elevation grid" and "lane layers and groups" | Unresolved: is "lane layers" a stacking construct? |
| S-07 | OpenDRIVE edition | R-001b 1.8.1; all others 1.9.0 (R-001c §1.2 l.73) | 1.9.0 is current. Pinning an edition is an approval item |
| S-08 | "No standard carries provenance classes" | R-019b §4a (DEDUCED from verified features); R-021 §1 item 5 (HYPOTHESIS) | Same conclusion from different page sets, but the same model family |

### 1.6 Storage figures (all ESTIMATE; none measured)
| ID | Topic | Claims | Assessment |
|---|---|---|---|
| N-01 | Global 1 m terrain | R-001a ~110 TB (land, 0.75 MB/km², assumes unverified 2-4× compression; l.313); R-017 T1 200-790 TB (1-4 B/px × 1.33 pyramid; l.91); R-001b 1 MB/km² → 510 TB for the whole planet (l.74) | Different bases: compression, pyramid, land vs planet. R-017 adds that no global 1 m source exists. Only R-017 X2 / R-001c M10 can settle it |
| N-02 | Volumetric 1 m band | A 29 MB/km², B 24 MB/km² | Same formula and constants; **not independent** (R-001c §2.3 l.158) |
| N-03 | Strata / environment classes | R-001a E5: 8 types incl. interchange, coast/harbour, polar (l.456); R-017: 8 land-cover classes with ESTIMATE area shares (l.64-74); R-001b: deep ocean, coast, flat/steep rural, urban, stacked infrastructure (l.74); R-001c M10: A's 8 + deep ocean (l.436) | **Incompatible lists.** Measurements will not be comparable without one list |
| N-04 | R-001a summary ratios (15-200×; B-rep within 2-10×) | R-001c §4.1 (l.255-256): not reproducible on any single basis | Superseded by R-001c's recomputed ranges |

### 1.7 Process and scope inconsistencies
- P-01: R-017 §8 (l.126) cites a policy "keep peak below 20 GB without approval". Neither DATA_POLICY nor AGENTS sets any numeric cap; they require approval plus a preflight report. Treat 20 GB as R-017's proposal only.
- P-02: R-017 (l.5), R-021 (l.19) and R-021b (l.21) did not read the traceability matrix. Their issue mappings are UNVERIFIED. R-021's workstream labels (l.22) were guessed and differ from BACKLOG (e.g. WS12, WS13).
- P-03: Experiments assume ARM64 (R-001a E6, R-001c M6, R-015 X2, R-016 X3) and AVX-512 (R-016 X3, R-016b Y2) "if available". RESOURCES lists no ARM machine. The Zen 3 Ryzen 5800XT is not expected to support AVX-512 (background knowledge, not probed).
- P-04: Several experiments assume a compiler, numpy, PROJ or GeographicLib on the host. Availability is unverified, and dependency installs are not authorised (PROJECT_STATE l.4).
- P-05: R-016 §7 and R-002 §7 deliberately did not read R-001, so their identity and product assumptions were never reconciled with it. This synthesis is the first cross-read.

---

## 2. Cross-system decision dependency graph

### 2.1 Decision nodes (class per DECISIONS.md: F foundational, X cross-system)
| Node | Decision (open) | Class | Main evidence so far |
|---|---|---|---|
| DN-0 | User parameters: accuracy semantics (cm relative vs absolute; canonical epoch), approved tolerances, scope | user | R-015 Q1; R-001c §5.1; REQUIREMENTS l.26 (BNE numbers not targets) |
| DN-L | Licensing posture: ODbL produced work vs derivative database; project licence; copyleft tool policy | F-gate | R-014 §4-5; R-019b Q4; R-021 §1 item 3 |
| DN-D | Determinism contract per subsystem (vocabulary L0-L4 and assignment) | F | R-016b §5.4; R-016; R-015 §6.1 |
| DN-O | Ownership semantics (designed interface vs coincident claim; occupied / empty / unknown / contested) and mechanism | F | R-001b §2; R-001a O1; R-001c §2.3, common rule 4; R-003 INV-T1 |
| DN-C | Numeric substrate, frame, quantum q, datum/epoch, vertical policy | F | R-015 §4.1-4.2; R-016b §4.1, §5.1 |
| DN-X | Global index and domain partition (P1-P5), separate from delivery tiles | F | R-015 §4.3-4.4 |
| DN-I | Identity, conflation, uncertainty and corrections model | F (R-SRC) | R-002 §4.2-4.4; R-015 §6.7 |
| DN-R | Canonical world representation | F | R-001a/b/c |
| DN-T | Transportation interface (P1-P4) and terrain conformance | X | R-003 §4, §7 |
| DN-S | Storage tiers, product/packaging format, content addressing, hosting | X | R-017; R-016 axis E |
| DN-E | Interchange/export targets and engine-adapter contract | X | R-019b §4b, §9 |
| DN-B | Build orchestration (A1-A4) and GPU worker model (C1-C3) | X | R-016 §4 |

### 2.2 Edges (A → B: B needs A); cycles marked ⟲
```
DN-0 ──► DN-C (accuracy budget bounds q: R-016b §5.1a, §10)      DN-0 ──► every experiment gate (R-001c §5)
DN-L ──► DN-I (per-property licence separability; R-002 §5 last para; R-014 §1 item 9)
DN-L ──► DN-S (what may be redistributed; R-017 §6)   DN-L ──► DN-E (spec/patent terms; R-019b Q4)   DN-L ──► tool reuse for DN-R (CGAL GPL)
DN-D ◄─⟲─► DN-C   L0 conditions (i)-(iv) judge N-a/N-b/N-c; q sets bit budgets (R-016b §4.1, §5.1)
DN-R ◄─⟲─► DN-C   predicate degree needed by the representation (incircle for TIN/CDT: 192 bits) vs the provisional quantum (R-016b §5.1; R-001c §1.3)
DN-R ◄─⟲─► DN-X   R-3D needs 2D cell + height interval, or a 3D octree (R-015 §7 WS01 row, Q3)
DN-T ◄─⟲─► DN-X   network solves must be domain-decomposable and still invariant (R-003 Q3; R-015 Q4, §6.5)
DN-O ──► DN-R (oracle and obligations are representation-neutral: R-001c common rule 4)   DN-O ◄──► DN-T (road vs terrain at abutments: R-003 §7.3)
DN-I ──► DN-X (identity separable from cell keys: R-015 §6.7)   DN-I ──► DN-D (ML or score-thresholded matching → L3: R-016b S6)
DN-T ──► DN-D (solver contract S8: fixed iterations → L0, else L2/L3: R-016b §5.4)
DN-R, DN-D ──► DN-S (bytes; content addressing needs bit-canonical output: R-017 §6, §7)
DN-R, DN-C, DN-I, DN-L ──► DN-E         DN-D, DN-S, NVIDIA-machine availability ──► DN-B
```

### 2.3 Necessary ordering of foundational decisions (DEDUCED from 2.2; no option chosen)
| Step | Decide or freeze | Prerequisites | Unblocks |
|---|---|---|---|
| 0 | DN-0 parameters, DN-L working posture, storage root, install/download/machine policy (section 6) | user only | all experiments; R-014 follow-up |
| 1 | Representation-neutral contracts: DN-D vocabulary (levels L0-L4 as an experiment language); DN-O semantics as an oracle spec (W2-A) | Step 0 | M-series, X-series and Y-series gates become well-defined |
| 2 | Provisional DN-C (substrate, dyadic q window, frame, epoch, vertical) from register clusters XR-01..XR-04 | Steps 0-1 | R-001c §7 ("fix the coordinate contract before M1-M13") |
| 3 | DN-X partition evaluated with ≥ 2 index families; DN-I identity design | Step 2; XR-05, XR-08, XR-19 | DN-R/DN-T experiments with real seams and IDs |
| 4 | DN-R together with DN-T (joint, because of the DN-O and DN-X cycles) | Steps 1-3; XR-11, XR-13, XR-16 results | DN-S, DN-E |
| 5 | DN-S, DN-E, DN-B | Step 4; DN-L counsel before any release | release planning |
Cycle-breaking rule (proposal): freeze Step 1-2 outputs as **versioned provisional contracts**. Step-4 experiments must exercise those contracts.
Reopen Step 2 if a Step-4 candidate needs predicate widths outside the provisional budget (e.g. insphere at absolute ECEF).

---

## 3. Master experiment register (de-duplicated; all thresholds PROPOSED)

Legend. **Appr** = needs user approval (every Phase-3 run needs it; BACKLOG l.37 says experiments are "not yet authorized"). **Blockers**: DL = download;
3P = third-party code or install; NV = NVIDIA machine; ARM = ARM64 host; LAB = human labelling; OUT = outward contact or spending. Disk = peak
estimate from the source report where given (free: 68 GB, /home 99 % full). Source IDs: `001c-M1` = R-001c M1, `016b-Y1` = R-016b Y1, and so on.

### 3.1 Register
| XR | Merged source IDs | Question | Key PROPOSED thresholds (source) | Resources / disk | Blockers |
|---|---|---|---|---|---|
| XR-01 | 016b-Y1, 015-X11 | Integer bit budget; exact integer predicates vs rational reference | 0 sign disagreements and 0 overflows in ≥ 1e7 extremal/near-degenerate cases; overflow detector fires at m+2 (Y1); 0 disagreements in 1e7 adversarial cases (X11) | CPU; Python big-int reference; int128 in C; < 100 MB | none if a compiler is present (unverified) |
| XR-02 | 016b-Y2, 016b-Y6 | Near-tie flip census across builds; tolerance falsification | exact/filtered/integer paths: 0 diffs across −O0/−O3, contract off/fast, baseline/AVX2, 1/8 threads; naive path must flip, else BLOCKED; Y6: flip shown, then 0 flips with certified filter | CPU; < 200 MB | Adaptive (Shewchuk) path is a small public-domain download (DL); AVX-512 likely absent |
| XR-03 | 016b-Y8, 016b-Y9 (+016-X2 hash-seed case) | Order independence of discrete algorithms; exact summation | identical outputs under shuffles and threads; injected unsorted variant detected; exact sums bit-identical over 100 permutations; naive differs | CPU; < 200 MB | none (own code; xsum/ReproBLAS would be 3P) |
| XR-04 | 015-X1, 016b-Y4 | Coordinate round-trips; quantisation flips from float constructions | double paths ≤ 1e-6 m outside 50 km of Earth's centre; integer encode/decode bijective 100 %; no NaN/Inf at poles; L0 path: 0 integer differences at dyadic q 2^-13..2^-17 with contraction on/off | CPU hours for 1e8 points (ESTIMATE), streamed; < 1 GB | Own closed form OK; PROJ/GeographicLib paths are 3P |
| XR-05 | 015-X3, X4, X5, 016b-Y3 | Index nesting, pole/antimeridian coverage, distortion; boundary-atom census | nesting schemes: 0 logical and 0 geographic violations in 1e8; coverage 0 gaps, symmetric neighbours, union area ≤ 1e-9 relative; Web Mercator expected FAIL; Y3: every on-boundary point gets exactly one owner | CPU; < 1 GB | S2/H3/HEALPix/rHEALPix/DGGRID are 3P (and GPL/AGPL for two); Y3 real fixtures are DL. Own quadtree, Mercator and ECEF octree are feasible |
| XR-06 | 015-X7, 019b-E-INT-6 | Rebase invariance; client float32 precision | authoritative hash unchanged 100 %; float32 RTC ≤ 1 mm within 8 km (see C-20); RTE ≤ 1.5 cm; E-INT-6 mm threshold set by user | CPU; < 100 MB | E-INT-6 exporters are 3P; X7 stubs are own code |
| XR-07 | 015-X8, 015-X9 | Datum/epoch pipelines; geoid tooling reproduction | ≤ 1 mm vs agency check values, else "unvalidated"; reproduce GeographicLib table within 10 % | small; 470 MB geoid grid | 3P (PROJ, GeographicLib); DL (agency files, 470 MB grid); grid licence not catalogued |
| XR-08 | 001c-M7, 003-X3, 015-X6, 016-X9, 015-X10 | Tile / partition / rebase / process invariance; ID stability | D1 hash identical across T-grid/T-offset/T-rebase/T-proc; derived seams ≤ 0.01 m; 0 cracks / T-junctions (M7, X6); X3 "bit-identical or 1e-9 m" conflicts with C-02; X10: 0 ID churn from re-tiling | toy solver + candidates; few GB (ESTIMATE) | needs XR-12, a provisional frame contract (M7 T-geo is report-only until then), and candidate implementations |
| XR-09 | 001c-M6, 016-X1, X2, X3, 015-X2, 002-E4, 003-X1 (repeat clause), 016b-Y5 | Thread / order / platform determinism of authoritative outputs | D1 normalised + D2 raw-byte identity (M6); 0 differing bits for integer outputs (X2); counts conflict (C-17); Y5 byte-identical snap rounding over 20 permutations × 1/4/16 threads | CPU; pipeline fixture | ARM (no host); Y5 needs 3P (CGAL/JTS/S2Builder/Clipper2); AVX-512 likely absent |
| XR-10 | 016-X4, 016-X5, 016-X11, 016b-Y7, 016b-Y10 | GPU vs CPU equivalence; GPU as certified filter; cross-vendor; dual execution; L3 freeze | quantised outputs identical; 20 GPU runs bit-identical; Y7 100 % of 1e8 decisions equal exact reference; X4 near-boundary fixture expected to FAIL for uncertified paths (R-016b #13) | AMD GPU; < 2 GB | AMD stack (ROCm/HIP/Vulkan) unverified and GPU probing not yet allowed (RESOURCES l.10); 3P; **X5 needs NV** |
| XR-11 | 001c-M1, M2, M3, M4, M5, M13; 003-X1, X2, X5, X6; 021-6 | Synthetic geometry gates per representation candidate (stacked interchange, deck end, tunnel/sub-sea, wall/cliff, negative/ambiguous, A5 grading) | R-001c §5.1 merged table (l.287-303) and M1-M13 (l.368-462); R-003 X1/X5 thresholds conflict (C-13..C-15); X6: profile deviation ≤ 0.2 m, no grade oscillation > 1 % over 50 m (complements M13 G1) | 11 candidates; RAM/disk unknown (ESTIMATE several GB) | needs XR-12; candidate libraries (CGAL, OpenVDB: 3P, CGAL GPL); T-009 pending |
| XR-12 | 001c common rules 1-5; 019b E-INT fixture spec; WS20 | **Design deliverable, not a run:** independent analytic oracle, fixture × candidate matrix, units, gate vs report-only, harmonised parameters | n/a | desk | none (docs only) |
| XR-13 | 001c-M8, 016-X6, X7, X8, X12, X13, 019b-E-INT-4 | Incremental rebuild locality; identity mutation; atomic release; schema vs cache; metadata scale; dynamic-layer separation | incremental = clean build (D1/D2); 0 byte changes outside frozen footprint; mutation test as reworded in R-016b #12; release pointer always names a complete release; X13 thresholds unset | prototype pipeline; X13 at 1e8 small objects may exhaust disk or inodes (needs preflight) | needs a prototype pipeline; X13 disk |
| XR-14 | 016-X10 | Scheduler capability matching with fake workers | no job on a non-qualifying worker; absent class stays queued with a reason; results equal a single-worker run | CPU; trivial | none (low priority) |
| XR-15 | 001c-M9 | Placement and support binding (B6) | contact ≤ 0.02 m; 0 forbidden penetrations; 100 % invalidation on support edit | after XR-11 | as XR-11 |
| XR-16 | 001c-M10, 017-X2, X3, X4, X5, X6, X7 | Bytes/km² by stratum; compression; dedup; request traces; update churn | M10 frontier at equal fidelity, 10× flag informational; X2 B/px 95 % CI width < 30 %; X3 ≥ 10 samples per class; X5 index overhead < 5 % of saved bytes | X2 ~3 GB peak; X3 ~8 GB; X4 ~6 GB; X6 ~4 GB; X7 ~12 GB (R-017 §8) | DL (X2 GLO-30, X3 Overture/OSM/3DBAG, X4 NAIP licence UNCLEAR, X7); 3P (meshopt, Draco); X6 synthetic only; strata conflict N-03 |
| XR-17 | 017-X1, 017-X8 | Verify dataset sizes by listing; re-date vendor prices | sizes recorded with date; > 2× discrepancy flagged | < 1 MB | contacts third parties read-only (OUT-lite; approval) |
| XR-18 | 003-X4, X7, X8, 019b-E-INT-2, 021b-3 | Alignment fit accuracy; lane-graph continuity; roughness independence; network export | X4 at σ ≤ 2 m: lateral ≤ 0.5 m RMS, curvature ≤ 10 % on R ≥ 200 m; X7 roundabout radius ≤ 0.1 m; X8 hashes unchanged; E-INT-2 tolerances unset | CPU; < 500 MB | X4 needs a fitter (own or 3P Clothoids); X7/X8/E-INT-2 need pipeline and exporters (3P) |
| XR-19 | 002-E1, E2, E3, E4, E5, E6, E8; 021-5; 021b-2 | Identity continuity; GERS churn; synthetic corrupted-source fusion; order independence; calibration; corrections persistence; crossing evidence states | E1 recall ≥ 0.95 / false continuity ≤ 0.01 (buildings), roads 0.90/0.02; E3 matcher F1 ≥ 0.95 at ≤ 20 m, copy flagged recall ≥ 0.95, 0 zero-fill; E4 identical over ≥ 50 permutations; E6 ≥ 95 % re-attach, 0 silent mis-attach; E8 precision ≥ 0.98 | E3/E4 synthetic, < 1 GB; others small extracts (size TBD) | E1/E2/E6/021-5/021b-2: DL; E1/E8: LAB (≥ 200 features per class, two reviewers); E5 needs a surveyed site. **021-5 duplicates 002-E2** |
| XR-20 | 002-E7, 021-3, 021b-1 | DSM-to-DTM: GLO-30 vs FABDEM vs CSF/SMRF vs lidar DTM | error by land cover with variogram; seam blend arrival-independent; thresholds "fixed beforehand" (unset) | lidar tiles (size TBD) | DL; 3P (PDAL, CSF); FABDEM licence (L-01) |
| XR-21 | 001c-M11, 019b-E-INT-1, E-INT-3, E-INT-5, 021-4 | Export/interop round-trip; delivery-family cost; adapter conformance; provenance through 3D Tiles metadata | schema valid; complete crosswalk; ≤ 0.05 m on critical surfaces; loss record per unsupported property; 100 % ID preservation (E-INT-1); 021-4: no field loss over a 20-field schema; E-INT-3 criteria set by user | after XR-11 | 3P (validators, converters, engines) |
| XR-22 | 001c-M12, 021-2 | Real reference sites; roofer on non-Dutch data | gates and rights fixed before comparison | large (TBD) | DL; 3P (roofer GPL); rights per site (R-014) |
| XR-23 | 014-1, 014-2, 014-3, 014-4, 021-1, 021b-4, 019b Q4/Q5 | Legal and desk: counsel; read and hash licence texts; ODbL layer-separation prototype; ask Overture; licence-boundary audit; patent/implementation statements; openness scoring | 014-2: licence text hashed with retrieval date; 014-3: dropping the ODbL layer leaves other layers byte-identical | desk; 014-3 synthetic, trivial | 014-1 OUT (spending); 014-4 OUT; others desk |

### 3.2 Overlaps flagged for merging (proposal)
- One **determinism harness** (XR-09) should absorb the repetition clauses in R-003 X1, R-002 E4 and R-016 X1-X3, with one worker/permutation set (C-17).
- One **invariance matrix** (XR-08) for M7, R-003 X3, R-015 X6 and R-016 X9 (C-18).
- One **fixture library** (XR-12) shared by M1-M5/M13, R-003 X1/X2/X5/X6, R-019b E-INT-1/2/4 and R-021 exp 6. They describe the same synthetic stacked interchange, deck end and tunnel at least four times.
- XR-01 (Y1 + X11), XR-02 (Y2 + Y6) and XR-04 (X1 + Y4) are single experiments written twice.
- GERS churn: R-002 E2 = R-021 exp 5. Overture matching: R-021b exp 2 overlaps R-002 E3/E1. DSM-to-DTM: R-002 E7 = R-021 exp 3 ≈ R-021b exp 1.
- Provenance export: R-021 exp 4 is a subset of R-019b E-INT-1 (provenance class and noData preserved).

### 3.3 Minimal first batch (fits the workstation; no downloads, no third-party code, no GPU, no other machine)
| # | Item | Why first | Peak disk / RAM (ESTIMATE) |
|---|---|---|---|
| B1 | XR-01 (Y1 + X11) | Settles C-08 and narrows DN-C (Step 2) | < 0.1 GB / < 2 GB |
| B2 | XR-02 without the third-party adaptive path | Proves the harness can detect flips (fail-first); gives evidence for DN-D | < 0.2 GB / < 2 GB |
| B3 | XR-03 (Y8, Y9) | Order-dependence evidence for DN-D; own code | < 0.2 GB / < 4 GB |
| B4 | XR-04 own closed-form paths only | Quantisation-flip baseline (C-07, C-08) | < 1 GB streamed / < 8 GB |
| B5 | XR-05 own geographic quadtree, Web Mercator (expected FAIL) and ECEF octree; synthetic Y3 grids | B3 baseline; boundary-atom tie rules | < 0.5 GB / < 4 GB |
| B6 | XR-06 R-015 X7 stubs only | Rebase invariance and the INV-G2 boundary | < 0.1 GB |
| B7 | XR-19 E3 + E4 (synthetic fusion and order independence, including the fail-first greedy baseline) | Identity and fusion evidence without data | < 1 GB / < 4 GB |
| B8 | XR-23 014-3 (synthetic layer separation) | Tests the separable-ODbL-layer assumption mechanically, not legally | trivial |
| B9 | XR-12 (desk) | Precondition for XR-08/09/11; resolves C-13..C-19 for approval | none |
Conditions (proposed): user approves Phase-3 runs and these thresholds; a read-only check confirms that python3, numpy and a C compiler are present (P-04);
`nice`, one timing-sensitive job at a time (AGENTS rule 13); outputs go to a scratch root with only summaries in `experiments/` (DATA_POLICY); Y11 (cost) is excluded.
Total peak is ESTIMATE < 2 GB. Not in batch 1: anything needing DL, 3P, NV or ARM, and the M-series (needs XR-12 and candidate implementations).

### 3.4 Approvals each cluster needs beyond "run Phase-3 experiments"
- Threshold sets: XR-01..06, XR-08, XR-09, XR-11, XR-13, XR-16, XR-18, XR-19 (values in 3.1; conflicts C-13..C-19 to resolve first).
- Downloads with size estimate: XR-05 (Y3), XR-07 (470 MB), XR-16 (≤ 12 GB peak each), XR-19 extracts, XR-20, XR-22.
- Third-party code or installs: XR-02 adaptive path, XR-04/05/07 libraries, XR-09 Y5, XR-10, XR-11, XR-16, XR-18, XR-20, XR-21, XR-22.
- Hardware: XR-10 (AMD GPU probing; NVIDIA for X5), XR-09 (ARM64).
- Outward contact or spending: XR-17, XR-23 (014-1, 014-4).

---

## 4. Evidence-quality ledger (load-bearing conclusions)

### 4.1 Conclusions with weak or non-independent support
| # | Conclusion (used by) | Basis | Weakness | What would strengthen it |
|---|---|---|---|---|
| E-01 | Ownership-conflict detection is feasible (R-001a §9.3; R-001c §6.2) | val3dity docs (Q depth: small-model quotation), single track | Single track; geometric checks only; no owner/interface semantics (R-001c §2.3) | XR-11 M1/M5 through the independent oracle |
| E-02 | Exact predicates give platform-independent decisions (R-001a, R-015, R-016, R-016b) | Shewchuk page (Q), CGAL Nef (PARTIAL), CUDA/NVIDIA guides | **Same sources in four reports** (rule 4); component scope only; NVIDIA guide dated 2011 | XR-01/XR-02 measurements; non-Claude review (W2-B) |
| E-03 | int128 suffices for orientation at q ≳ 7.6 µm (R-016b §5.1) | LOCAL-MEASURED arithmetic, crude upper bounds | One author, same family as R-015 | W2-B recomputation; XR-01 |
| E-04 | Storage per km² and planetary totals (R-001a/b §5, R-017 §5) | ESTIMATE; same formulas in A and B; R-017 T3 HYPOTHESIS densities | No measurement; anchors are secondary (Mapterhorn 2.6 TiB from a Bluesky-mirror snippet; MSFS 2-2.5 PB from press; Overture sizes from blogs) | XR-16, XR-17 |
| E-05 | Compiled 3D packages from which features can be re-extracted risk being an ODbL Derivative Database (R-014 §1, §5.2) | ODbL text (PUBLISHED) + OSMF community guideline (not binding) | DEDUCED legal reading by an agent; **not legal advice** | Counsel (U-01) |
| E-06 | GERS has no split/merge mapping; all IDs replaced in 2025-06-25.0 (R-002 §1) | Overture docs via small-model summary | Single source; quotes "as returned" | Re-read primary pages raw; XR-19 E2 |
| E-07 | Licence verdicts for ~70 national DEMs (R-014 catalog `other_national_open_dem`, mapterhorn) | Mapterhorn attribution.json (secondary aggregator) | Secondary; AHN conflict already found | Primary licence texts hashed (014-2) |
| E-08 | Overture Transportation contains TomTom data without a stated licence (R-014) | Attribution page (summary) | Conflicts with an R-002 snippet (L-02) | Raw re-read; 014-4 |
| E-09 | FABDEM data is non-commercial (R-021b) | Page OPENED; exact licence text unread | Single source | 014-2 on data.bris |
| E-10 | "No surveyed system combines X" and the new-development percentages (R-021 §9, R-021b §9) | Landing pages; absence of evidence | Percentages are subjective; thin academic coverage; many fetches failed | Wave-2 literature passes (W2-H, W2-C) |
| E-11 | OpenDRIVE has no stacking semantics (R-003 §3.1; R-019b §4a) | DEDUCED from TOC | Absence in a TOC; S-06 unresolved | Read the relevant clauses raw |
| E-12 | IFC 4.3 has no IfcTunnel (R-019b) | Repo file search, DEDUCED | Absence; agrees with R-001a, a secondary source | Raw schema check |
| E-13 | Clothoid fit accuracy on OSM-like chords is unknown (R-003 §3.5) | Gap statement; key papers [S] snippet-level | Snippets | XR-18 X4 |
| E-14 | AMD GPU floating-point behaviour, atomics and contraction defaults (R-016, R-016b) | **Unverified in every report**; the AMD page returned 404 | No evidence | XR-10 after GPU probing is allowed |
| E-15 | WGS 84 ensemble accuracy 2 m; plate motion 7 cm/yr (R-015 §3) | epsg.io mirror; GA pages via search | Secondary mirrors | Primary EPSG/IGN tables |
| E-16 | R-001c citation audit: 20/2/4 verified | 3 of 26 rows on directly read text, 15 on Q, 4 on M | Mostly small-model extracts | Accept as a fabrication screen, not as content verification |
| E-17 | Price figures (R-017 §5.1) | Vendor pages; AWS S3 figures third-party (UNVERIFIED) | Time-sensitive | XR-17 |

### 4.2 Conclusions with comparatively strong support
- OSM `layer` / Overture `level_rules` are crossing order, not height (R-003 §3.3, fetched OSM wiki + Overture schema; matches the BNE A1 diagnosis).
- B4 curvature symptoms equal d²/2R (R-015 §5.1; closed form reproduces the BNE numbers).
- Float32 is unusable for absolute ECEF; double/int64 representation error is ~1e-9 m (R-015 §5.1 LOCAL-MEASURED; R-001c §1.3 independent recomputation, same family).
- Tolerance-equality cannot be identity (R-016b §5.2; elementary mathematics, no source dependence).
- Spec-text licences from raw text: 3D Tiles CC BY 4.0, I3S CC BY-ND 4.0, OpenDRIVE "unlimited license to use", IFC releases CC BY-ND 4.0 (R-019b RAW). Patents are not covered by these licences (R-019b Q4 note).
- Google Photorealistic 3D Tiles forbids building derived 3D or terrain models (R-021 §3.2; policy page read).

### 4.3 Independence of the wave-1 evidence base
- Author families: R-001b is Codex; all others are Claude (Opus: R-001a, R-001c, R-003, R-015, R-016b, R-019b; Sonnet: R-002, R-014, R-016, R-017, R-021, R-021b; Haiku: R-019).
  Reviews by another family so far: T-008 (Codex, on R-001c). T-009 is pending.
- **No non-Claude review yet** of R-015, R-016b, R-003, R-002, R-014 or R-017. These carry the coordinate, determinism, transport, identity, licence and cost conclusions.
- Shared upstream sources across reports (rule 4): Shewchuk + NVIDIA guide (R-001a, R-015, R-016, R-016b); OpenDRIVE pages (R-001a, R-003, R-019, R-019b, R-021);
  Overture docs (R-002, R-003, R-014, R-021b); the project traceability text (every report that read it). Agreement among these is not independent evidence.

---

## 5. Issue coverage (46 matrix IDs) and wave-2 proposals

### 5.1 Coverage map (P = primary analysis with experiment; S = secondary or interface mention; — = none)
| ID | Coverage | Gap | ID | Coverage | Gap |
|---|---|---|---|---|---|
| A1 | P: R-001a/b/c M1; R-003 X1/X2. S: R-019b, R-021 | WS04 structures (deck depth, supports) | C1 | S: R-021/R-021b tools; R-001a X6 | WS10 design research |
| A2 | P: R-001c M2; R-003 X5 | curvature gate has no value | C2 | — | **no research** (WS10/12) |
| A3 | P: R-001c M3. S: R-003 §7 | WS05 not started; portal data coverage unknown | C3 | S: R-002 (POI offsets, lot vs building) | WS09/10 |
| A4 | P: R-001c M3 WET. S: R-003, R-015 vertical | WS05/07; vertical datum for water | C4 | S: R-019b contract item 8 (lights) | **no dedicated research** |
| A5 | P: R-001c M13; R-003 X6; R-002 E7 | terrain-side overlap rule unowned (R-003 Q2; WS06) | C5 | S: R-019b Q6 | **no research** (WS13) |
| A6 | P: R-002 E8. S: R-003 §7.2, R-019b E-INT-2 | WS04 inference; precision target (R-003 Q8) | D1 | P: R-002; R-014 | – |
| A7 | P: R-003 X4/X7 | junction/roundabout surface model (R-003 Q4) | D2 | P: R-002 E8; R-014 (NBI/Wikidata). S: R-003 | WS04 inference |
| A8 | P: R-001c M4. S: R-003 | WS06 | D3 | P: R-002 E4/E7; R-016 manifests; R-021b | – |
| A9 | P: R-003 X4/X8 | parapets / wall gaps unowned | D4 | S: R-014 (imagery licences) | WS09 imagery/CV sources; GDPR (R-014 Q7) |
| A10 | S: R-003 X8 (roughness field) only | **no surface/material research** (WS12) | D5 | P: R-014. S: R-002 E3(d) | – |
| A11 | S: R-003 X7; R-019b (F9) | **traffic/AI graph not researched** (WS13) | E1 | S: R-017, R-016, R-019b E-INT-3 | client cold-load (WS18); targets unset |
| B1 | P: R-001a/b; R-002 E7; R-021b | WS06/08 | E2 | P: R-016, R-016b, R-015 X2, R-001c M6 | NVIDIA, ARM |
| B2 | S: R-019b item 3; R-001a F2 | adapter-only treatment | E3 | P: R-016 X6/X12. S: R-015 | – |
| B3 | P: R-015 X3-X5 | – | E4 | P: R-015 X6; R-001c M7; R-003 X3; R-016 X9 | harness merge |
| B4 | P: R-015 X1/X7 | – | E5 | S: R-015 X7; R-019b item 5 | **WS18 not started** |
| B5 | S: R-015 V-a/b/c; R-001a/b; R-014 (GEBCO/NOAA) | **WS07 water/coast/rivers not started** | E6 | S: R-017 (storage only) | **RAM/CPU totals not researched** |
| B6 | P: R-001c M9 | WS11 vegetation | E7 | S: AGENTS process; R-016b Y12 | WS20 not started |
| B7 | S: R-019b Q6/E-INT-4; R-021 H8 | **snow/weather observation sources: none** | F1-F9 | S: R-019b §9 contract + E-INT-5; R-015 Q11 (F1) | per-engine adapter research deferred (R-019b Q7/Q8) |
| B8 | — | **no research** (WS12) | F10 | process only (AGENTS rule 9) | exempt |
Workstreams with no dedicated report: WS04, 05, 06, 07, 09, 11, 12, 13, 18, 20 (TASKS l.33 lists "WS04-13, 18, 20"). WS08 and WS10 are covered only partly, through the R-021/R-021b surveys.
R-022 (BNE data sharing) is still backlog and blocked on authorised inputs.

### 5.2 Proposed wave-2 tasks (bounded; ≤ 4 research + 2 review concurrent; model routing per PROJECT_STATE)
| ID | Priority | Scope (bounded) | Issues | Model | Reads / outputs |
|---|---|---|---|---|---|
| W2-A | 1 | WS20 oracle and unified experiment protocol (XR-12): fixture library, fixture × candidate matrix, gate vs report-only, one parameter set resolving C-13..C-19 and strata N-03, rewording per C-02/C-06. No runs | E7, all A/B gates | Opus design; **Codex independent review** | R-001c §5, R-003 §8, R-015 §8, R-016/b §8, R-017 §8, this report → `research/reports/R-024-validation-protocol.md` |
| W2-B | 1 | Non-Claude review of R-016b and R-015 (bit budget, corrections C-01..C-08, L0-L4 levels). Read-only | E2, E4, B3, B4 | Codex reviewer | → `reviews/T-0xx-verdict.md` |
| W2-C | 1 | WS04+WS05 structures: bridges, interchanges, tunnels, sub-sea; grade-separation inference (precision/recall targets); structure depth; portal data coverage; licensable clearance tables | A1-A4, A6, D2 | Opus | R-003, R-002, R-001c → report; ≥ 2 genuinely different approaches |
| W2-D | 1 | WS06+WS07 terrain and water: cut/fill footprint overlap rule, walls/cliffs, coast/rivers/bathymetry, vertical datum and geoid ownership (WS07 vs WS15) | A5, A8, B1, B5, A4 | Opus | R-003 §7.1, R-015 §4.2, R-001c M3/M4/M13 |
| W2-E | 2 | R-014b licence follow-up: primary texts for UNVERIFIED rows; add L-01/L-06 sources; software-licence catalog (L-07); patent and implementation statements (R-019b Q4); fix counts (L-09). Not legal advice | D1-D5 | Sonnet | → `datasets/` + report |
| W2-F | 2 | WS18 streaming and client performance: cold-load, readiness, RAM/CPU totals, RTE/RTC, collision readiness | E1, E5, E6, F1, F2 | Sonnet | R-015 §6.11, R-017, R-019b §9 |
| W2-G | 2 | WS13 navigation, traffic, dynamic conditions; snow only from observation | A11, B7, C5 | Sonnet | R-003 X7, R-019b Q6 |
| W2-H | 2 | Conflation and identity-lineage literature second pass (Hootenanny, RoadMatcher/JCS, INSPIRE lifecycle, map matching) | D1, D3, C3 | Sonnet | R-002 §10, R-021b §3.4 |
| W2-I | 3 | R-019c: remaining UNVERIFIED formats (Quantized Mesh, OpenSCENARIO, IndoorGML, OGC API Features, Datasmith) + Q5 openness scoring | F-series, R-INT | Haiku discovery, then Sonnet scoring | R-019/R-019b yaml |
| W2-J | 3 | WS10/WS12 buildings, facades, materials, procedural detail, surface types | C1-C4, A10, B8 | Sonnet | R-021/R-021b |
| W2-K | 3 | WS08/WS09 LiDAR, photogrammetry, street imagery; privacy/GDPR | D4, C3, B1 | Sonnet (+ licence check) | R-014, R-021b |
| W2-L | 3 | WS11 vegetation placement and ecosystems | B6 | Haiku survey, Sonnet analysis | R-001c M9 |
| W2-M | 3 | Failure behaviour of the authoritative store: partial writes, crashes, reused IDs, stale versions (silent in R-001a/b; R-001c §1.4 l.109-111) | E3, E7, R-DET | Opus | R-016 X8, R-002 §6 |

---

## 6. User decisions required (options, tradeoffs, recommendation). These recommendations are not architecture decisions

**U-01 ODbL produced-work question for compiled 3D packages** (R-014 §5.2 item 3, §8 exp 1; E-05).
- (a) Commission counsel now. Authoritative, but spending and outward contact need permission.
- (b) Adopt a conservative working assumption now: compiled packages may be Derivative Databases, so keep ODbL data in a separable layer (R-014 strategy B). Get counsel before any public release. No cost now; keeps options open.
- (c) Plan for permissive-only distributed products (strategy C). Loses OSM/Overture coverage in redistributed output.
- (d) Defer entirely. Risks designs that are hard to separate later.
- Recommended: **(b) now, plus (a) as a gate before any release.**

**U-02 Approving experiment thresholds** (R-001c §5; R-003 §8; R-015 §8; R-016b §8; R-002 §8; R-017 §8).
- (a) Approve the R-001c merged "stricter of each" defaults as they stand. Fast, but leaves C-13..C-19 unresolved against R-003 and the others.
- (b) Approve per report. Contradictory gates on shared fixtures.
- (c) Wait for W2-A (one harmonised parameter set) and T-009, then approve once.
- (d) Defer all.
- Recommended: **(c)**. Batch-1 thresholds (XR-01..06, XR-19 E3/E4) do not collide and can be approved now.

**U-03 Authorise the minimal first batch** (section 3.3).
- (a) Approve B1-B9 (CPU-only, < 2 GB, own code).
- (b) Approve only the desk items B8/B9.
- (c) Defer experiments to after wave 2.
- Tradeoff: (a) produces the first LOCAL-MEASURED evidence for DN-C and DN-D at minimal risk. It also creates disposable prototype code, which needs explicit Phase-3 authorisation (AGENTS central rule).
- Recommended: **(a)**, with a read-only check first that the compiler and Python tools exist.

**U-04 Storage root `$DATA_ROOT`** (DATA_POLICY l.5; R-017 §6).
- (a) A capped subdirectory on /home (e.g. ≤ 20 GB). Immediate, but /home is 99 % full.
- (b) A separate disk or partition the user names. Best for XR-16 and XR-20.
- (c) Storage on a LAN machine. Needs connection info.
- (d) None until cleanup ends. Blocks every download experiment.
- Recommended: **(b)** if available; otherwise (a) with a hard cap. Batch 1 needs neither.

**U-05 Connecting other machines** (RESOURCES; XR-09, XR-10).
- (a) Connect the NVIDIA host now. Enables R-016 X5, but nothing yet exists to compare.
- (b) Provide its specs now; connect after the batch-1 harness exists.
- (c) Do not connect; keep authoritative paths CPU-canonical and the GPU non-canonical. Leaves cross-vendor claims untested.
- Also: is any ARM64 machine available (P-03)?
- Recommended: **(b)**, and answer the ARM64 question.

**U-06 Accuracy semantics and canonical epoch** (R-015 Q1, §9.5; C-21).
- (a) Centimetre *relative* within a domain; absolute accuracy "best available, labelled".
- (b) Centimetre *absolute* against ITRF at a fixed project epoch. Requires epoch propagation of all sources.
- (c) Defer. q and the error budgets stay unbounded.
- Tradeoff: per R-015 §5.1, absolute accuracy is a datum/metadata problem roughly 7 orders of magnitude larger than numeric error.
- Recommended: **decide before W2-A**. (a) is the lower-risk working hypothesis. User's call.

**U-07 Project licence and copyleft/NC tool policy** (L-07; R-021 exp 1; R-015 Q8).
- (a) Permissive core; GPL/AGPL tools only as separate processes or test oracles.
- (b) Copyleft project licence, allowing linking (e.g. CGAL GPL packages).
- (c) Decide later; restrict copyleft and NC tools to internal research runs.
- Tradeoff: (b) widens reuse but constrains downstream users. (a) may require reimplementation.
- Recommended: **(c) now**, with (a) as the default assumption in experiment design. Route to W2-E.

**U-08 Install, download and third-party-code policy for experiments** (P-04; section 3.4).
- (a) Per-experiment approval with a preflight, isolated environments in scratch, pinned versions.
- (b) A standing allowance for listed libraries (PROJ, GeographicLib, S2, H3, CGAL, OpenVDB, meshopt, PDAL) up to a cumulative disk cap.
- (c) Own code only.
- Recommended: **(a)** for wave-2 experiments. (c) already covers batch 1.

**U-09 Outward contact** (R-014 exp 4 Overture/TomTom; R-019b COPC licence query; R-017 X1 listings).
- (a) Allow the read-only listings only (XR-17).
- (b) Allow written questions to stewards.
- (c) None.
- Recommended: **(a)**. Hold (b) until W2-E shows the question cannot be settled from published text.

**U-10 Project naming** (PROJECT_STATE l.3).
- (a) Keep deferred.
- (b) Choose now.
- Recommended: **(a)**. No wave-1 finding depends on the name. The licence choice (U-07) matters more.

**U-11 Wave-2 scope** (section 5.2).
- (a) Approve priority-1 tasks W2-A..W2-D now (4 research + 1 review within limits).
- (b) Approve all priority 1-2 tasks in sequence.
- (c) Re-scope.
- Recommended: **(a)**, then W2-E..W2-H as slots free.

---

## 7. Bookkeeping notes for the coordinator (no decision implied)
- Annotate R-016 §1 item 4, §4 B1-B4, §9 and I1 with pointers to R-016b §5.5. Annotate R-015 §5.3 and C3 with pointers to R-016b §5.1 (C-01..C-08).
- Correct the catalog counts in R-014 l.5 and TASKS l.22 (L-09). Note in R-017 that "R-ACC" does not exist and that the 20 GB cap is not policy (P-01).
- Before an R-001c merged experiment is approved, record that R-003 X1/X5 thresholds collide with it (C-13..C-15). T-009 remains open.
- R-021's GERS characterisation should carry R-002's split/merge caveat (L-03).

## 8. Sources
Project files only (all under /home/tecnagamer/Documents/open3dearth): research/reports/R-001a-representation.md, R-001b-representation.md, R-001c-comparison.md,
R-002-conflation.md, R-003-transportation.md, R-014-licensing.md, R-015-geodesy-indexing.md, R-016-compilation.md, R-016b-determinism-review.md,
R-017-storage-economics.md, R-019-interop-catalog.md, R-019-catalog.yaml, R-019b-interop-review.md, R-019b-catalog-corrections.yaml,
R-021-existing-systems.md, R-021-catalog.yaml, R-021b-academic-followup.md, R-021b-catalog.yaml; datasets/source_catalog.yaml; requirements/traceability.md;
research/BACKLOG.md; reviews/T-001, T-003, T-006, T-008 verdict headers; AGENTS.md, TASKS.md, REQUIREMENTS.md, DECISIONS.md, PROJECT_STATE.md, RESOURCES.md,
DATA_POLICY.md, RISKS.md. No external source was opened for this synthesis.
