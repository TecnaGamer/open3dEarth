# T-010 Experiment methodology: representation, reconstruction and real-world tracks

- Task: T-010. Role: design (methodology only). Author: claude-opus-5-5 (Claude family). Date: 2026-12-03. Status: DRAFT for REVIEW_POLICY E1
  methodology review by a different model family (Codex) **before any execution**.
- **Nothing is decided and nothing was run.** No architecture, language, DB, CRS, quantum, index, format or renderer is chosen (AGENTS rule 5).
  All thresholds are **PROPOSED** and need user approval. After results are seen they may not be changed (§1 P3).
- Inputs: AGENTS, REVIEW_POLICY, EVIDENCE_REGISTER, R-023 (all), T-009 verdict, R-001c §5 (frozen; its M1-M13 plan is **not** accepted, and only
  fixture ideas are reused), R-003 §8, R-015 X6/X7, R-016b §5.4, R-002 E3, traceability acceptance lines, TASKS wave-2 directives. R-001e was not read.
- Labels: every statement here is a design rule unless labelled otherwise. Numbers are ESTIMATE unless labelled DEDUCED. Resource sizes and the
  G3 branch values are DEDUCED arithmetic, checked in the scratchpad with `python -I` (handoffs/T-010-1.md). Nothing here is LOCAL-MEASURED.

## 0. Map of T-009 findings to their fixes in this document
| T-009 | Defect | Fixed in |
|---|---|---|
| 01 | Roughness gate contradicts D1 hash. Disjunctive G3/G4 outcomes | §3 hash classes and expected-change matrix. §4.2 frozen G3/G4 branches with magnitudes and clean controls |
| 02 | Rows mapped to wrong or missing measurements | §9 requirement→measurement table. §4.3 defines the no-pad forbidden volume and the excavation void statistic |
| 03 | Equal-fidelity frontier omits tunnel/water gates; pass-set ≠ achieved fidelity | §7 admission gates (tunnel, water, ownership, completeness), fidelity tiers and achieved-error reporting |
| 04 | Clean = incremental validated only against each other; D1/D2 scope unclear | §8: both builds scored against ground truth. Per-class hash applicability. Frozen chunk map. Defined revert boundary |
| 05 | Seam schedules, rebase vectors, process/zoom pairs, comparison boundary not frozen | §4.4 frozen numeric schedule and comparison boundaries |
| 06/07 | Evidence grading and citation counting | §10 evidence and citation accounting rules |

## 1. Principles (apply to every experiment)
- **P1 Track separation.** Track 1 (representation) gets full ground truth and measures what a representation can hold. Track 2 (reconstruction) gets
  only degraded observations and measures what an algorithm can infer. Track 3 (real world) compares against independent references. A result from one
  track is never reported as evidence for another track's question.
- **P2 Independent oracle.** Expected values are computed from a neutral **truth description** (§2.2), never from a candidate's representation.
  The oracle is written by an agent who implements no candidate, preferably from a different model family. Oracle code, fixture generator and
  expected outcomes are hashed into the manifest before any candidate result exists.
- **P3 Freeze before run.** The manifest records: fixture generator hash, seeds, fixture parameters, expected outcome per (fixture, metric),
  thresholds, statistics, schedules, hash projections, chunk/dependency maps, candidate configurations and environment. A change after any result is
  seen creates a new manifest version. Results under the old version are kept, and results under the new version are labelled exploratory (E0).
  Exploratory results cannot rank or eliminate candidates.
- **P4 Expected outcome per fixture.** Each (fixture, metric) has exactly one frozen expected outcome: ACCEPT, DETECT(defect id), CONFLICT(record
  content), AMBIGUOUS(claims preserved), UNKNOWN, REJECT-INPUT, or a numeric value with an instrument tolerance. Disjunctions such as
  "X or flagged Y" are forbidden. When a rule can branch, the branch is computed in advance from the declared rule (§4.2 G3).
- **P5 Independently scored oracle domains** (§5.1). Each domain is scored and reported on its own. Domains are never aggregated into one score, and
  a pass in one domain never compensates a fail in another.
- **P6 Fail-first sensitivity and specificity.** Every gate metric has at least one seeded-defect fixture that it must DETECT and one clean control
  that it must ACCEPT. If a metric cannot detect its seeded defect, it is BLOCKED, and the experiment using it cannot rank anything.
- **P7 Identity is exact.** Hash and identity comparisons are exact over defined projections (§3). Tolerances apply only to oracle comparisons with
  truth and to declared derived-product seams. Tolerance-equality is never identity (R-016b §5.2, C-02).
- **P8 Equal fidelity and completeness before cost** (§7). An encoding is never rewarded for omitting required world information.
- **P9 No elimination in advance.** All candidates in §2.1 enter. A failure is classified as follows. **STRUCTURAL**: the representation cannot
  express the truth element at any setting within the declared budget. This needs a written deduction, a demonstration on the fixture and reviewer
  concurrence. **IMPLEMENTATION**: a prototype defect. **BUDGET**: the element is expressible, but not within the declared resource or fidelity
  budget. Only STRUCTURAL failures can rule a candidate out, and then only as **sole** authority for that element class. It stays eligible as a hybrid
  component. IMPLEMENTATION failures give "not demonstrated". All failures stay in the log with measured values.
- **P10 Safety metrics are continuous or conservative.** Clearance, overlap, protrusion and path checks use exact or conservatively bounded
  evaluation. Finite probe sampling is allowed only for report-only metrics. A probe-narrow negative control (CL-NEG) must fail every
  probe-certified method.
- **P11 Provisional experiment frame (not a project decision).** Fixtures are authored in a local Cartesian frame in metres. Coordinates are exact
  binary rationals at fixture quantum q_f = 2^-12 m (PROPOSED experiment parameter). Candidates may store anything internally, but must disclose their
  coordinate contract. Results sensitive to q are conditional on q_f until DN-C is decided (R-023 §2.3).

## 2. Candidates, truth description, common query interface

### 2.1 Candidate set (none eliminated; the user prunes after evidence)
| ID | Family | Variants carried (each variant's cost is reported separately) |
|---|---|---|
| K1 | Heightfield + exceptions | K1a grid + 3D exceptions; K1b TIN + breaklines + exceptions; K1c raster + replacement mask + separately owned 3D exceptions (R-001c #6) |
| K2 | Sparse volumetric | K2a labelled sparse field as complete authority; K2b heightfield + sparse volumetric exceptions (H-c); K2c volume-first + exact boundary overrides |
| K3 | Semantic feature graph / B-rep | K3a boundary-first semantic B-rep; K3b cell complex as authority with grid compression (H-b); half-edge/CSG layout cost reported separately |
| K4 | Parametric / procedural | K4a parametric features (alignment, profile, sweep) with terrain derived from a 2.5D source; K4b procedural grammar elements |
| K5 | Constraint network | K5a constraints producing K4 parameters (F8+F9); infeasibility is recorded as a conflict |
| K6 | Hybrid: unified semantic authority with heterogeneous geometries | One semantic record per physical element, which owns IDs, ownership, attributes, provenance and conflicts. Each element's geometry may be of a different kind (field, B-rep, sweep, voxel). The kind is chosen per element by a declared rule. Inter-kind interfaces are explicit |
| K7 | Other carried candidates | K7a layered/interval columns (F3); K7b analytic implicit with labelled operands |
| C0 | Control | Plain 2.5D grid, no exceptions. Expected to FAIL the stacked, overhang and tunnel fixtures; this confirms the fixtures are sensitive (P6) |
F6 (neural appearance) and F7 (point cloud) are inputs or products only. They are not authorities (EVIDENCE_REGISTER: weak).
Prototype rule: own-code, disposable prototypes (E0), with **equal effort caps** per family. Effort, LOC and known shortcuts are recorded.
Third-party kernels (CGAL, OpenVDB) are not authorised (PROJECT_STATE). Results are therefore "prototype-level". Robustness of a mature kernel is
**not** measured, and that limitation is recorded with every K3/K2 result.
Minimal first set (§11): one prototype per family (K1a, K2b, K3a, K4a, K5a, K6, K7a) plus C0. Variants not prototyped stay OPEN and are recorded
as untested, not as eliminated.

### 2.2 Truth description (neutral; oracle input)
- Primitives: swept cross-section along an alignment (line, arc, clothoid, polyline), boxes, extruded polygons, half-spaces, CSG over these, and
  seeded non-parametric surfaces (fractal terrain, irregular cliff mesh).
- Each element carries truth semantics: element ID, owner, declared interfaces (shared faces or contacts), attributes (roughness, surface class,
  provenance class, unknown masks), water state, a directed lane graph, and conflict/ambiguity records.
- **Anti-bias rule.** Parametric generators would favour K4/K5. So in every Track-1 fixture, natural terrain is non-parametric (seeded fractal or
  irregular mesh), and RF9 is entirely non-parametric. The parametric share of the truth surface area is reported, and results are split by
  primitive class.

### 2.3 Common query interface (QI): how the oracle reads every candidate
Every candidate answers the same representation-neutral queries. The oracle evaluates the answers; candidates never run oracle code.
`occupancy(p) → {owner_id | EMPTY | UNKNOWN | CONTESTED(ids)}`. `surface(owner, path) → heights/normals`. `segment_cast(a,b) → first hit (owner, t)`.
`attributes(id)`. `provenance(id, field)`. `lane_graph() → directed arcs`. `water_state(p) → {WET, DRY-EXCLUDED, DRY, UNKNOWN}`.
`conflicts()`. `bound_query(region) → conservative occupied set` (needed for P10).
A query a candidate cannot answer returns `UNSUPPORTED`. It is scored as a fail in that domain and as incompleteness in §7, never skipped.
Risk (HYPOTHESIS): a QI shaped like one family favours it. Mitigation: the reviewer checks the QI against each family before freeze, and each family
documents the adapter cost of answering the QI.

## 3. Hash and artifact identity classes (fixes T-009-01, -04, -05)
| Class | Content hashed (after frozen normalisation: canonical order, orientation, start vertex) | Use |
|---|---|---|
| H-SEM | Full semantic artifact: geometry, topology, IDs, owners, interfaces, attributes, provenance, unknown masks, conflict records | Determinism, invariance, clean vs incremental, revert |
| H-GEO | Projection π_geo: geometry + topology + owner IDs + interfaces only | Proves that a non-geometric edit leaves geometry untouched |
| H-ATT | Projection π_att: attributes + provenance keyed by element ID | Proves that a geometric edit keeps attributes |
| H-QRY | Hash of QI answers on a frozen probe set in the common frame (representation-neutral) | Cross-tiling and cross-process invariance for any candidate |
| H-RAW | Raw bytes of each canonical authority chunk as written, under the frozen chunk map | Byte locality, revert, repeatability |
| H-DER | Per delivery product (mesh or LOD tile), under a declared product spec | Derived seams only; never identity of authority |
- Envelope exclusions are frozen and listed: build time, build ID, host, history/audit log entries. The list is checked by a test: two builds of
  one manifest at different times must give equal H-SEM and H-RAW.
- **Projection validation (P6):** every field class is mutated once. Each mutation must change exactly the hash classes that cover it. A mutated
  vertex must change H-GEO. A mutated roughness value must not change H-GEO and must change H-ATT and H-SEM.
**Expected-change matrix** (frozen; C = must change, = = must stay equal, L = change confined to chunks in the frozen footprint F)
| Edit class | H-SEM | H-GEO | H-ATT | H-RAW (chunks) | Extra check |
|---|---|---|---|---|---|
| E-ATT roughness on one road | C | = | C | L | read-back equals the new value; geometry query answers unchanged |
| E-GEO deck +0.5 m | C | C | = | L | roughness/provenance of the deck preserved; scored vs truth T' (§8) |
| E-ADD wall | C | C | C (new element) | L | wall–terrain contact metrics vs truth T' |
| E-PORT portal profile | C | C | = | L | tunnel gates vs T'; portal ID unchanged |
| E-COUP coupled cross-domain | C | C | per truth | changes outside F reported, each with a declared dependency path | correct vs T' |
| E-REV revert any edit | = original | = original | = original | = original | at the H-SEM/H-RAW boundary, envelope excluded |
| Rebase (exact multiple of q) | = | = | = | = | §4.4 |
| Delivery re-tiling | = | = | = | = | H-DER differs; seam rules apply |

## 4. Track 1: representation experiments on known synthetic truth
Question: can candidate K hold the truth, answer QI correctly, stay invariant and edit locally, and at what cost? Input: the full truth description,
including all structure classes. No inference is tested here.

### 4.1 Fixture library (truth anchors in fixture-local metres; extents 400 m × 400 m unless stated)
| ID | Content | Expected outcomes (frozen) and invalid variants |
|---|---|---|
| RF1 | Stacked interchange: 3 levels, twin carriageways at different heights, branching merge, support beside a lane. CL-A: deck-over-deck at 5.000 m designed clearance. CL-B: corridor at 4.55 m nominal. CL-NEG: 0.02 m-wide bar inside a corridor, narrower than any probe spacing | CL-A value 5.000 m. CL-B ACCEPT. CL-NEG DETECT. Invalid: coincident decks, duplicated owner, pier in corridor |
| RF2 | Deck end: 4 % deck meets ground. Nearby road at another height. Branching ramp | Clean ACCEPT. DETECT: 0.3 m step, 0.03 m lip, equal-position slope fault (tangent +0.5°), seeded pad |
| RF3 | Tunnel: ridge bore with 8 m cover, covered cut, open approach, two identical mouth shapes, 0.3 m lining. Sub-sea bore with dry approach and flood barrier | CLOSE/OPEN/PATH/EXC/WET ACCEPT. DETECT: solid portal cap, sealed mouth, lining merged into rock owner, wet tube |
| RF4 | 10 m vertical wall, 2 m overhang, 0.25 m parapet, roads at top and foot. Wall azimuth {0, 7, 22.5, 45}° | ACCEPT within tolerances. DETECT: 0.1 m wall–terrain gap |
| RF5 | Grading under/beside roads (G1–G6, §4.2). Truth contains the correctly graded terrain and shortfall records | Track 1 tests storage of truth and records only; the inference counterpart is Track 2 (§5) |
| RF6 | Directed lanes: one-way pair, 2-3-2 lane add/drop, turn restrictions, U-turn ban, declared dead-end terminal, roundabout R6a (circular) and R6b (non-circular, irregular oval with a flared entry), hairpin R = 12 m, lanes through RF1 deck and RF3 bore | Reachability matrix = truth. 0 illegal arcs. Terminals declared. DETECT: a wrong-way arc, a missing connector, a 0.05 m connector gap |
| RF7 | Water: coast, lake at a fixed level, river under a bridge, shoreline crossing a seam, RF3 sub-sea tube | WET/DRY states = truth. DETECT: flooded tube, broken river |
| RF8 | Placement: 10^5 seeded placements. 10 m slot near a portal (synthetic Wabash analogue). 1–2 m rowhouse gaps. Vegetation embedding: trees on slopes, near walls and road edges. Post-excavation support edit | Contact and invalidation per §9. DETECT: stale binding |
| RF9 | Non-parametric terrain (seeded fractal) with an irregular cliff mesh | Fidelity tiers (§7). Anti-bias share (§2.2) |
| RF10 | Ownership and conflict set. (a) Malformed: inverted shell, duplicated owner, 0.05 m connector gap, solid cap. (b) Clean controls. (c) Ambiguous: contradictory tunnel vs open-cut claims, missing design elevation | (a) DETECT each. (b) ACCEPT, 0 false flags. (c) AMBIGUOUS: every claim preserved, no default-zero values. Each set scored separately |

### 4.2 RF5 grading sub-fixtures with frozen branches (DEDUCED arithmetic, piecewise-linear profile rule, no vertical curves)
- **G1** DSM pad + forest-edge bump (20–38 % range, traceability A5). Truth: graded terrain with 0 protrusion into clearance envelopes.
- **G2** Road split at every connector (BR-381 type). Truth: step 0 and tangent continuity at every junction.
- **G3-S** (expected SHORTFALL). Rail deck soffit 4.13 m above the existing road. Required clearance 4.50 m. Rule: lower the road, maximum grade
  6 %, road height fixed at junctions 8 m from the deck centreline, deck 10 m wide, so the ramp is 3 m. Achievable lowering 0.18 m, clearance
  4.31 m, **shortfall 0.19 m** (instrument tolerance 0.01 m). The rule lowers the road by exactly the deficit when that is feasible, and
  otherwise by the maximum achievable.
- **G3-D** (expected DIP). Same deck, junctions at 13 m, so the ramp is 8 m. Achievable 0.48 m ≥ 0.37 m needed. **Minimum clearance 4.50 m**
  (+0.01/−0 m). Shortfall flag absent.
- **G3-C** (expected ACCEPT, clean). Soffit at 4.80 m. No grading and no flag.
- **G4** Coarse-data rail underpass. Same three branches, with the soffit encoded only at coarse DEM support. Frozen values are the same as G3.
- **G5** Roughness edit, checked by the §3 matrix row E-ATT.
- **G6** Side road joins a main road. Truth: the main-road profile is unchanged (remote deformation 0). This is distinct from G2's junction step.

### 4.3 Definitions that T-009-02 found missing
- **No-pad forbidden volume V_pad (RF2).** The set of points above the designed road top surface and at most 6.0 m above it, laterally within the
  carriageway plus 1.0 m shoulder, along the approach strip from the abutment to 50 m beyond it. It excludes volumes owned by other declared features
  (the nearby road, the ramp and their declared embankments) and declared interfaces. Gate: terrain-owned volume in V_pad = 0, evaluated by
  conservative bound query (P10). The seeded pad must be DETECTED. Parameters are PROPOSED.
- **Excavation void (RF3 EXC).** The domain is the shell between the declared excavation surface and its 2.0 m exterior offset. A void is a point in
  that shell that is not owned (EMPTY) and not bore free space. Statistic: maximum (p100) distance from any void point to the declared excavation
  surface, evaluated conservatively. Gate: ≤ 0.05 m (PROPOSED). Also required: terrain/rock ∩ bore free space = ∅, and lining owned separately.
- **Contact tolerance** (wall–terrain, placement, vegetation): one value, t_c = 0.02 m (PROPOSED; alternative 0.05 m). The same value is used in the
  requirement map and in the metric, two-sided (gap and overlap).

### 4.4 Frozen invariance schedule (seam features, origins, rebases, partitions, process/zoom)
- **Seam features** (each must lie on a seam in at least one run): RF1 deck–abutment interface (x = 212.5); RF3 portal plane (x = 187.5); RF6 lane
  centreline along y = 250.0; RF6b roundabout centre at a four-tile corner (250, 250); RF7 shoreline crossing x = 125.0; RF2 abutment line
  (x = 162.5). Anchors are part of the fixture spec (PROPOSED values).
- **T-grid:** tile sizes s ∈ {125, 250, 500} m × origins {(0,0); seam through the portal; seam through the deck interface; lane on a seam}, with
  origin_x = feature_x − k·s = 12 runs.
- **T-offset (s = 250):** (0,0), which puts the RF6 lane and roundabout corner on seams; (125,125) half-tile, which moves them off; (187.5,0),
  which puts the RF3 portal on a seam; and 7 offsets from SplitMix64 seed 0x7010, uniform in [0,250)²,
  rounded to q_f. For lattice candidates, also add (p/2, 0) and (p/2, p/2), where p is the candidate's sample pitch (half-cell phase; A458).
- **Rebase vectors** (authority local-frame anchor shifts; exact multiples of q_f): R0 = 0; R1 = (2^22, −2^21, 2^16)·q_f; R2 = (6,378,137 m
  rounded to q_f, 0, 0). A non-representable shift N1 = (0.1, 0, 0) m is a negative control: H-RAW may change for float-storing candidates, and
  this is reported. H-QRY in the common frame must not change.
- **Domain partitions:** P-A aligned, P-B shifted 0.37 cell, P-C shifted 0.5 cell, each under two own-code index families (geographic quadtree,
  local octree). This separates index effects from partition effects (R-015 §9.6).
- **Process/zoom pairs** (RF3 and RF1): PZ1 one process for the whole domain; PZ2 two processes split through the portal; PZ3 four processes;
  each at zoom requests LOD0 and LOD2.
- **Comparison boundary:** authority H-SEM and H-QRY must be identical across all T-grid, T-offset, rebase (R0–R2), partition and PZ runs. Portal
  identity: the same portal ID and an exactly equal boundary loop in authority. Derived products: H-DER is compared per product spec. Shared seam
  vertices must be bitwise equal where the spec says they copy authority boundaries, else Hausdorff ≤ 0.01 m. 0 cracks, 0 T-junctions, no missing
  or duplicate coverage. Lane graph identical (exact arcs).
- **Determinism set** (one parameter set; resolves C-17, PROPOSED): workers {1, 4, 16}, 10 seeded input shuffles (SplitMix64 seed 0x7011),
  x86-64 only (ARM uncovered and recorded). Gate: H-SEM and H-RAW identical. Derived H-DER report-only.

## 5. Oracle domains and Track 2: reconstruction from degraded synthetic observations

### 5.1 Oracle domains (scored independently; P5)
D-GEO surface/solid error. D-CLR clearance. D-OWN occupancy and owner per probe, overlaps. D-TOP directed connectivity. D-TUN bore/portal/path/
excavation. D-WAT wet/dry states. D-ATT attributes, provenance, unknown ≠ 0. D-CON conflict and ambiguity preservation. D-INV invariance.
D-INC incremental vs clean vs truth. D-DET determinism. D-CLS structure classification (Track 2). D-UNC uncertainty calibration (Track 2).
D-COST bytes, RAM, time.

### 5.2 Information barrier
The generator writes truth T and observations O = D(T, profile, severity, seed) to separate roots. The algorithm under test is launched with the
O root only. It never receives structure class (bridge, tunnel, culvert, at-grade), true heights or the layer→height mapping, alignment primitive
types, ownership or interfaces, lane connectivity, truth IDs, or which defects were injected.
Enforcement:
1. O is validated against a whitelist schema of real-world-observable fields.
2. A canary token present only in T must never appear in outputs or logs.
3. A leakage control: an O field whose agreement with the truth class exceeds the declared tag rate for its severity is a generator defect and
   BLOCKS the run.
4. A truth-informed ceiling (B-CEIL, given the true classification) is run and reported **only as a ceiling**, never as a candidate.

### 5.3 Degradation profiles (each × severities S0 clean-obs sanity, S1, S2, S3 beyond-recoverable)
| ID | Degradation | S1 / S2 / S3 parameters (PROPOSED) |
|---|---|---|
| DG-LID | Sparse lidar: density, under-deck occlusion (no returns below decks), strip gaps, σ_z, classification noise | 8 / 2 / 0.5 pts/m²; σ_z 0.05 / 0.10 / 0.15 m; 0 / 10 / 30 % strip gap |
| DG-CL | Noisy centrelines: chord spacing, σ, outliers, tile-cut splits, crossing order only (like `layer`) | 10–30 m, σ 2 m / 90–114 m, σ 5 m / σ 10–20 m with 10–60 m outliers at 2 % |
| DG-DEM | Coarse DEM, resampled and smoothed | 2 / 10 / 30 m posts |
| DG-DSM | DSM contamination: deck pads, forest edge, buildings | bumps 20 / 30 / 38 % (A5 range) |
| DG-TAG | Tags: bridge/tunnel dropped at rate r; contradictory tags; wrong layer; oneway and lanes missing or wrong | r = 0.3 / 0.7 / 1.0; contradictions 0 / 5 / 20 % |
| DG-POS | Per-source offset and rotation; CRS swap; dropped minus sign | 1 / 5 / 10 m bias; CRS faults → REJECT-INPUT at every severity |
| DG-MISS | Features absent from a source; no-data regions | 5 / 20 / 50 % of features; regions → UNKNOWN |
| DG-DUP | A second source that is a noisy copy of the first | must be flagged as non-independent (R-002 E3) |

### 5.4 Frozen expected outcome per truth element (P4)
Before any run, a written **recoverability rule** assigns each (truth element, profile, severity) one outcome:
- RECOVER (within tolerance), FLAG-UNCERTAIN (value plus calibrated interval), UNKNOWN (no fabrication), CONFLICT (contradiction recorded), or
  REJECT-INPUT.
- Example rule: a grade separation with its deck tag dropped and no lidar return covering the vertical gap gets expected UNKNOWN or FLAG-UNCERTAIN,
  never RECOVER.
- Scoring uses a confusion matrix over these outcomes. **Confident-wrong** (a RECOVER-grade claim outside tolerance, or a wrong class at stated
  confidence ≥ 0.9) is reported separately as the primary safety metric.

### 5.5 Track-2 approaches and metrics
- Approaches come from R-003b/R-002 and are not chosen here. Mandatory baselines: B-NAIVE, a tag-trusting BNE-like pipeline that must FAIL at S2
  (fail-first), and B-CEIL (ceiling only). Each approach writes its output through a declared representation and the QI, so D-domains apply unchanged.
- Metrics:
  - D-CLS: precision and recall per class (bridge, tunnel, at-grade, culvert), and evidence-state correctness (tagged / corroborated / inferred /
    unknown).
  - D-CLR and D-GEO against truth.
  - Alignment: lateral RMS and curvature error (R-003 X4 bands).
  - D-TOP: reachability against truth.
  - Terrain: RMSE by slope class and land-cover class; cliff edge position and height error inside the frozen coverage mask.
  - D-UNC: empirical coverage of the stated 90 % intervals.
  - D-ATT: unknown ≠ 0 violations.
  - Robustness: curves over S0–S3 (report).
  - Order independence: observation arrival permuted, H-SEM identical (D3).

## 6. Track 3: real-world reconstruction against independent references (data acquisition deferred)
- **Independence rules:**
  - A reference may not derive from any input given to the algorithm. Shared-origin checks are recorded, e.g. OSM heights traced from the same lidar.
  - Reference uncertainty must be ≤ 1/3 of the tolerance under test; otherwise the metric is reported as "reference-limited" (PROPOSED).
  - Only the covered extent is scored, and missing truth is reported separately.
- **Candidate sites** (traceability M12 list; rights UNVERIFIED, R-014/R-014b first): Almondsbury, Four Level (A1/A2); I-405, Nordschleife (A2);
  Stuttgart, Elbtunnel, Fort McHenry, Burnley (A3/A4); BR-381 plus an underpass-shortfall site, which still needs to be named (A5); Stelvio,
  McGraw-Graben (A8/B1); Wabash (B6).
- **Reference types** (availability and licences UNVERIFIED): national airborne lidar DTM/DSM (e.g. USGS 3DEP for US sites; national/state programs
  elsewhere); bridge inventories with vertical clearance fields (US NBI); published as-built tunnel cross-sections; surveyed clearance signage.
- **Disk preflight per site** (ESTIMATE; AOI 2 × 2 km): lidar at 8 pts/m² = 3.2e7 points ≈ 0.96 GB raw (30 B/pt PDRF6); compressed size depends
  on the format and is unmeasured. 1 m DEM float32 ≈ 16 MB. Vector extract < 50 MB. Working space ≈ 2× raw. Peak ≈ 2–3 GB per site, processed one
  site at a time. Every site needs user approval, DATA_POLICY preflight (download, extracted, temp, output, peak, free-after, rights) and a storage
  root (U-04). **No Track-3 run is in the first set.**

## 7. Admission to storage/performance comparison: equal fidelity AND completeness (fixes T-009-03)
1. **Integrity gates (all required; a fail makes the configuration ineligible and logs the failing gate and values):**
   - IG-TUN: RF3 CLOSE, OPEN, PATH, EXC, lining owned separately, portal not sealed.
   - IG-WAT: RF7 states, tube dry, wet/dry disjoint.
   - IG-OWN: RF1/RF10 0 unapproved overlaps, single owner, contested states preserved.
   - IG-TOP: RF6 reachability exact.
   - IG-DET: §4.4 determinism.
2. **Completeness gate IG-COMP.** The configuration must hold the frozen required-information inventory: geometry, owner IDs, interfaces, directed
   lane graph, attributes (roughness, surface class), provenance class per field, unknown masks, conflict and ambiguity records, water states.
   Test: π_req(decode(encode(W))) = π_req(W) exactly, and QI returns no UNSUPPORTED. An encoding that drops a class either fails or carries a
   companion, and the companion's bytes are counted.
3. **Fidelity tiers by achieved error, not pass-set.**
   - FT-A: critical surfaces (decks, bores, walls) p100 ≤ 0.05 m; other terrain p95 ≤ 0.25 m.
   - FT-B: critical p100 ≤ 0.10 m; terrain p95 ≤ 0.50 m.
   - Both tiers PROPOSED.
   - Each configuration reports its achieved errors (p50/p95/p100 per surface class) and coverage next to its cost.
4. **Comparison cells.** Costs are compared only within (stratum × tier). The frontier is Pareto over (authority bytes incl. companions and lineage,
   achieved error) among admitted configurations. Excluded configurations are listed with their costs as report-only.
5. **Strata** (one frozen list; resolves N-03): flat rural, steep/mountain with cliffs, forest, suburban, dense urban, stacked interchange,
   coast/harbour, deep ocean. Polar is deferred to the geodesy contract. Track 1 uses synthetic generators per stratum.
6. **Performance protocol:**
   - Run under `nice`, one timing job at a time, after a machine-load check.
   - ≥ 5 repeats, reported as median and IQR.
   - Same flags across candidates; environment recorded.
   - Measured: peak RSS, compile time, edit p50/p95, decode.
   - Informational flag: > 10× the cheapest admitted configuration in the same cell. It is never a rejection.

## 8. Clean and incremental builds validated against ground truth (fixes T-009-04)
- For each edit class (§3), the truth is edited to T' and the oracle recomputes expected values from T'. **Both** the clean build of T' and the
  incremental build from T are scored against T' in every relevant domain. Agreement between the two builds is necessary but not sufficient.
- Applicability by edit class:
  - Local classes (E-ATT, E-GEO, E-ADD, E-PORT): H-SEM(incr) = H-SEM(clean) and H-RAW(incr) = H-RAW(clean), including conflict and provenance
    records. 0 authority chunks change outside footprint F.
  - E-COUP: H-SEM equality is required. Chunk changes outside F are reported, and each must cite a declared dependency path. Correctness against T'
    is gated.
  - E-REV: H-SEM and H-RAW equal the original build at the authority-chunk boundary, with the frozen envelope excluded.
- **Frozen before runs:** the chunk map (authority chunk ID → spatial/semantic extent) and footprint F per edit, computed from the declared
  dependency graph.
- Track-2 observation edits:
  - E-OBS-corr: truth unchanged, one observation corrected. Expected: per-element error does not increase.
  - E-OBS-truth: deck raised 0.5 m in truth, observations regenerated locally. Expected: RECOVER per the §5.4 rule.
  - E-CONT: DSM contamination injected, truth unchanged. Expected: output unchanged within truth tolerance, and the contamination flagged with
    provenance.
  - All are scored against truth and also checked for clean = incremental.

## 9. Requirement → measurement table (only claims with a measurement are claimed)
Statistic: p100 unless stated. "G" = gate, "R" = report-only. T1/T2/T3 = track. All thresholds PROPOSED.
| Req | Claim | Track: fixture | Domain | Measurement | Threshold | G/R |
|---|---|---|---|---|---|---|
| A1 | clearance reproduced | T1: RF1 CL-A | D-CLR | \|continuous min clearance − 5.000\| | ≤ 0.01 m | G |
| A1 | clearance met continuously | T1: RF1 CL-B; CL-NEG | D-CLR | conservative min clearance; probe-narrow bar | ≥ 4.50 m; CL-NEG DETECT | G |
| A1 | no owned drivable overlap | T1: RF1 OV, RF10 | D-OWN | count of unapproved intersections/coincidences | 0; approved interfaces ACCEPT | G |
| R-COH | inter-kind interfaces (any candidate with more than one geometry kind or a companion: K1, K2b/c, K3b, K6) | T1: RF1–RF4 declared kind boundaries | D-OWN | two-sided gap/overlap at each declared interface; EMPTY slivers; exactly one semantic owner per probe | ≤ t_c; 0; 100 % | G |
| A1 | deck grade | T1: RF1/RF2 | D-GEO | \|grade_cand − grade_truth\| over the deck (%) | none proposed | R |
| A1 | twin-carriageway consistency | T1: RF1 TW | D-GEO | height-difference error vs truth | none proposed | R |
| A1/A6 | grade separation inferred | T2: RF1/RF2 × DG-CL/TAG/LID/DSM | D-CLS, D-CLR | per-class precision/recall; confident-wrong; clearance error | S1 recall ≥ 0.95; confident-wrong ≤ 0.01 | G |
| A2 | position continuity | T1: RF2 clean | D-GEO | step over the full approach strip | ≤ 0.005 m (alt 0.01) | G |
| A2 | slope continuity | T1: RF2 clean; slope-fault | D-GEO | along-travel vertical tangent angle difference | ≤ 0.2°; fault DETECT | G |
| A2 | plan heading at joins | T1: RF2/RF6 | D-GEO | plan-view heading jump (a distinct quantity, C-14) | ≤ 0.5° | G |
| A2 | curvature | T1: RF2 | D-GEO | max curvature discontinuity (1/m) | none proposed | R |
| A2 | no pad, no blocking step | T1: RF2 | D-OWN | terrain volume in V_pad (§4.3); 0.3 m step, 0.03 m lip | 0; DETECT | G |
| A3 | closed bore, open portal, path | T1: RF3 | D-TUN | CLOSE boundary edges or closed-volume query; OPEN area ≥ design; PATH sweep 0 hits | exact | G |
| A3 | excavation consistent | T1: RF3 EXC | D-TUN | void distance (§4.3); rock ∩ bore = ∅; lining owner | ≤ 0.05 m; ∅; separate | G |
| A3/A11/E4 | tiling/process/zoom invariance | T1: §4.4 | D-INV | H-SEM, H-QRY, portal loop, lane arcs; H-DER seams | identical; ≤ 0.01 m | G |
| A4 | tube dry, water excluded | T1: RF3/RF7 | D-WAT | QI states on both sides of the lining | = truth | G |
| A5 | no protrusion (contaminated input) | T2: RF5 G1 × DG-DSM | D-CLR, D-ATT | conservative protrusion into envelopes; DSM provenance flag | 0; 100 % flagged | G |
| A5 | junction steps | T1+T2: G2 | D-GEO | step, tangent angle at each junction | 0.005 m; 0.2° | G |
| A5 | shortfall handling | T2: G3-S/D/C, G4 | D-CON, D-CLR | branch = frozen; magnitude; min clearance | S: 0.19 ± 0.01 m; D: 4.50 (+0.01/−0); C: no flag | G |
| A5 | roughness separate | T1: G5 | D-ATT | §3 E-ATT row | as matrix | G |
| A5 | no remote warp | T1+T2: G6 | D-GEO | main-road profile deviation from truth | ≤ 0.005 m | G |
| A5 | grading responds to edits | T2: E-OBS/E-CONT (§8) | D-INC | vs truth T' and clean = incr | §8 | G |
| A7 | legal directed connectivity | T1: RF6; T2: DG-TAG/CL | D-TOP | reachability matrix vs truth; illegal (wrong-way) arcs; terminals declared. Strong connectivity is **not** required | exact; 0 | G |
| A7 | lane add/drop transitions | T1: RF6 2-3-2 | D-TOP, D-GEO | successor/predecessor completeness; taper length vs truth | exact; ≤ 0.5 m | G |
| A7 | roundabout fidelity, any shape | T1: RF6a/b; T3 | D-GEO, D-TOP | Hausdorff to truth outline; circulation direction. No circularity test | ≤ 0.05 m; exact | G |
| A7/A9 | alignment fit | T2: DG-CL | D-GEO | lateral RMS; curvature error (R ≥ 200 m) | σ ≤ 2 m: ≤ 0.5 m, ≤ 10 % | G |
| A9 | hairpin, waviness | T1: RF6 R = 12 m | D-GEO | radius error; surface second-difference spectrum | none proposed | R |
| A8 | sharp faces | T1: RF4 (4 azimuths) | D-GEO | symmetric face error; overhang present; parapet thickness error | ≤ 0.05 m; present; ≤ 0.05 m | G |
| A8 | wall meets terrain | T1: RF4 | D-GEO | two-sided gap/overlap | ≤ t_c = 0.02 m | G |
| A8/B6 | vegetation embedding | T1: RF8 trees | D-OWN | base contact on eligible terrain; trunks in forbidden owners | ≤ t_c; 0 | G |
| A10 | unknown surface stays unknown | T1: RF10; T2: DG-TAG | D-ATT | unknown → default/zero violations | 0 | G |
| B1 | cliff recovered where data exists | T2: RF4/RF9 × DG-DEM/LID; T3 | D-GEO, D-UNC | edge p95, height and slope error in the coverage mask; UNKNOWN outside it | R in first set (no proposed value) | R |
| B4 | rebase invariance | T1: R0–R2, N1 | D-INV | H-SEM/H-QRY | identical | G |
| B5 | shoreline, river continuity | T1: RF7 | D-WAT, D-GEO | shoreline line error; wet component count | ≤ 0.05 m; = truth | G |
| B6 | placement | T1: RF8 | D-OWN, D-INC | contact; forbidden penetrations; invalidation after support edit | ≤ t_c; 0; 100 % | G |
| D1/D2 | conflicts recorded, evidence states | T1: RF10c; T2 DG-TAG | D-CON, D-CLS | claims preserved; state confusion matrix | all preserved; R for matrix | G/R |
| D3 | arrival order | T2: permuted O | D-DET | H-SEM | identical | G |
| D5 | ingestion sanity | T2: DG-POS faults | D-ATT | CRS swap and minus-sign rejection | 100 % | G |
| E2 | thread/order determinism | T1: §4.4 set | D-DET | H-SEM, H-RAW | identical | G |
| E6 | resources | all | D-COST | CPU, peak RSS, disk per run | report | R |
| B3, E1, E3, E5, B7, B8, C1–C5, F1–F10 | **not measured here** | – | – | E3 in XR-13; B3 in XR-05; E1/E5 in WS18; F-series in the adapter phase | – | – |

## 10. Evidence classification and citation accounting (fixes T-009-06/07)
1. LOCAL-MEASURED only for a number produced under a frozen manifest, with logged command, environment and output hash. Arithmetic derivations are
   DEDUCED. Extrapolation, e.g. from a synthetic stratum to the planet, is ESTIMATE.
2. A run under a manifest amended after results were seen is E0 exploratory: it is reported, but cannot rank or eliminate candidates (P3).
3. Agreement between candidates, or between oracle and candidate, is not independent evidence if they share an author, model family, generator or
   source. Authorship family is recorded for the oracle, the generator, each prototype and the reviewer.
4. Citation rows: every substantive subclaim needs its own recorded evidence, and a row's grade is that of its weakest subclaim. A search or snippet
   summary is not a reproduced field such as a cover date. Machine-detected repository metadata (e.g. SPDX) is labelled "detected metadata" unless the
   licence text was read.
5. The source section is titled "Source access record" and lists opened, metadata-only and failed accesses separately.
6. One counting unit (reference row, or named work/resource) is declared per document and applied symmetrically. Independence is judged per
   proposition, not per source family.
7. EVIDENCE_REGISTER updates cite the manifest version and record whether the evidence is independent.

## 11. Minimal first set (prioritised; each changes a decision or can rule a candidate out as sole authority)
All runs: CPU-only, own code, no downloads or installs, ≤ 2 GB disk, run under `nice`. Each needs **Codex E1 methodology review of this document**
and user approval of thresholds before execution. A read-only check that python3 and numpy (and a C compiler, if used) exist must come first (P-04).
| # | Experiment | Decision it can change | Pre-set acceptance (PROPOSED) | Budget / runtime (ESTIMATE) | Approval |
|---|---|---|---|---|---|
| EX-0 | Oracle, truth generator, QI, projections π_geo/π_att and expected outcomes for RF1–RF10/G-set; oracle self-validation (§12) | Precondition for all; BLOCKED until passed | Oracle DETECTs 100 % of its seeded defects and gives 0 false flags on clean controls. Two independent computations (closed form vs exact rational evaluation) agree exactly on discrete outputs and within 1e-9 m on values. Projection mutation test passes | < 0.2 GB disk, < 2 GB RAM; minutes per run; development dominates | E0 prototype; review before use |
| EX-1 | Track-1 expressiveness/ownership census: RF1, RF3, RF4, RF6, RF7, RF10 at FT-A (supplies the IG gates that EX-6 needs), for K1a, K2b, K3a, K4a, K5a, K6, K7a, C0 | Which families can be sole authority for stacked, tunnel and overhang classes. Whether K6's inter-kind seams hold | Per-domain gates in §9 rows A1/A3/A8/RF10. C0 must FAIL (otherwise BLOCKED). Failures classified per P9 | 100 × 100 m high-resolution windows around critical features; sparse voxels at 0.1 m ≈ 9e6 cells ≈ 72 MB per window (DEDUCED arithmetic); < 1 GB disk; < 8 GB RAM; ~1–3 CPU-h total | E1 review + user |
| EX-2 | Hash projection, edit locality, clean/incremental vs truth: E-ATT, E-GEO, E-PORT, E-REV on RF1/RF3 | Whether each family separates semantics from geometry (the hybrid's central claim tested on all candidates); locality feasibility | §3 matrix exactly; §8 vs truth T'; 0 chunk changes outside F | < 0.5 GB; < 1 CPU-h | E1 review + user |
| EX-3 | Invariance subset: T-grid at s = 250 (4 origins), T-offset (0,0)/(125,125)/lattice half-pitch, R0/R1/N1, PZ1/PZ2 at LOD0/LOD2, determinism set; on RF1, RF3, RF6 | Rules out authorities whose content depends on lattice phase, tiling or process split (STRUCTURAL if no canonical lattice can fix it) | §4.4 comparison boundary; lane arcs exact | ~30 runs per candidate; < 1 GB; ~2–4 CPU-h | E1 review + user |
| EX-4 | Track-2 blind grade-separation inference: RF1/RF2/RF5 × DG-CL, DG-TAG, DG-DSM, DG-LID at S0–S3; approaches from R-003b plus B-NAIVE and B-CEIL | Whether structure can be inferred or must be stored as uncertain or contested. Informs how much DN-R and DN-I must carry | S1: per-class recall ≥ 0.95, confident-wrong ≤ 0.01, 0 unknown→0 violations, CRS faults rejected 100 %. B-NAIVE FAILs at S2 (otherwise BLOCKED). Barrier tests pass | Synthetic lidar at 8 pts/m² over 400 × 400 m ≈ 1.3e6 points ≈ 32 MB; < 1 GB; ~1–2 CPU-h | E1 review + user |
| EX-5 | Track-2 grading under contamination: G1, G3-S/D/C, G4, G6 and E-CONT | Whether terrain–road coupling can be solved locally and correctly (DN-T, DN-R) | §4.2 frozen branches and values; §9 A5 rows | < 0.5 GB; < 1 CPU-h | E1 review + user |
| EX-6 | Storage at equal fidelity and completeness: strata flat rural, steep with cliffs, stacked interchange; admitted configurations only (§7) | Cost ordering among admitted candidates; which flags fire | §7 cells and frontier. No pass/fail on cost; the informational flag only | < 2 GB; ~2–4 CPU-h with sweeps | E1 review + user |
Order: EX-0 → EX-1 and EX-2 → EX-3 and EX-4 (independent tracks may run in parallel; timing jobs never overlap) → EX-5 → EX-6.
Not in the first set, because none changes a near-term decision: export/interop, real sites (Track 3), GPU, ARM, full M7-size matrices, the
10^5-placement scale run, and polar/antimeridian (these wait for XR-05 and the frame contract).

## 12. WS20: automated reconstruction validation approach
1. **Oracle stack:**
   - (a) Analytic truth oracle (Tracks 1–2).
   - (b) Invariant checkers as property tests on any world: single ownership, closure, directed connectivity, unknown ≠ 0, provenance presence.
   - (c) Metamorphic tests:
     - rebase, tiling, partition and arrival-permutation invariance;
     - a monotone degradation check: higher severity must not *reduce* stated uncertainty for the same element;
     - adding an independent consistent observation must not raise confident-wrong.
   - (d) Differential tests between candidates or approaches. Disagreement triggers investigation; agreement is never evidence of correctness (§10.3).
   - (e) Independent references (Track 3).
2. **Invalid-fixture taxonomy.** Each defect class (geometry, ownership, topology, tunnel, water, attribute, provenance, ingestion, determinism) maps
   to at least one seeded fixture and to the checker that must detect it. A coverage matrix (checker × defect class) is published with every run.
3. **Validator mutation testing.** Mutants of the checkers themselves (e.g. an off-by-one in the clearance bound, a dropped tie rule) must be killed
   by the fixture suite. The surviving-mutant list is reported.
4. **Oracle self-validation.** Every discrete output is computed two independent ways (closed form and exact rational evaluation). Any discrepancy
   BLOCKS the run. The oracle is frozen before candidate results exist.
5. **Gate semantics** for future publication gating (R-VAL): validator verdicts carry domain, fixture or region, manifest hash and evidence class.
   Unknown and contested outcomes are first-class results, not failures to hide. This document does not design the production gate.

## 13. Open items needing the user or other tasks
U-06 accuracy semantics (affects q_f and the tolerances); approval of every PROPOSED threshold, including C-13..C-16, resolved here as single
values with alternatives; the reconstruction approaches (R-003b); the hybrid analysis (R-001e) may add K6 variants before freeze; the frame/geodesy
contract for polar and antimeridian; the storage root and site rights before Track 3; whether D2 (H-RAW) stays a gate (it is a gate here).

## 14. One-page methodology checklist (reviewers apply to any experiment manifest)
- [ ] Track declared (1, 2 or 3); the question matches the track; no cross-track claims.
- [ ] Track 2: the algorithm receives only O. Whitelist schema, canary and leakage control pass. B-CEIL reported only as a ceiling.
- [ ] Oracle independent of candidates, authored by a non-implementer, frozen and hashed; self-validation passed.
- [ ] Manifest frozen before results: seeds, fixtures, schedules, chunk map, footprints, projections, thresholds, statistics, environment.
- [ ] Every (fixture, metric) has exactly one expected outcome; no disjunctions; branches precomputed with magnitudes.
- [ ] Every gate has a seeded defect it DETECTs and a clean control it ACCEPTs; C0 and B-NAIVE fail where expected.
- [ ] Domains scored separately; no aggregate score; no compensation across domains.
- [ ] Safety metrics continuous or conservative; CL-NEG included.
- [ ] Hash classes named: H-SEM, H-GEO, H-ATT, H-QRY, H-RAW, H-DER. Expected-change matrix frozen; projection mutation test passed; envelope list frozen.
- [ ] Identity comparisons exact; tolerances only against truth or for declared derived seams.
- [ ] Seam features, origins, rebase vectors, partitions, process/zoom pairs numerically frozen; comparison boundary stated.
- [ ] Clean and incremental builds both scored against truth T'; footprint F and chunk map frozen beforehand; revert boundary defined.
- [ ] Cost comparison only after IG-TUN, IG-WAT, IG-OWN, IG-TOP, IG-DET and IG-COMP; companions counted; costs reported with achieved error per stratum × tier.
- [ ] Ineligible and failed configurations logged with failing gate and values; failures classified STRUCTURAL / IMPLEMENTATION / BUDGET.
- [ ] Every claimed requirement row maps to a named measurement, domain, statistic and threshold; unmeasured rows listed as such.
- [ ] Candidate set complete (K1–K7, C0); variants not run are recorded as untested, not as eliminated.
- [ ] Anti-bias: non-parametric truth share reported; lattice phase swept; equal effort caps; prototype-level caveat stated.
- [ ] Evidence labels per §10; authorship families recorded; agreement not treated as independence.
- [ ] Resources: CPU-only, ≤ 2 GB disk, `nice`, load check, one timing job at a time; DATA_POLICY preflight for any data.
- [ ] Thresholds PROPOSED and user-approved before the run; E1 review by a different model family recorded in `reviews/`.
