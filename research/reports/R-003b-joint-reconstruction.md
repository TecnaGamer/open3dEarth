# RESEARCH REPORT: Joint transportation + terrain + structure reconstruction (extends R-003)

- Task: R-003b   Workstream: WS03 (with WS02, WS04, WS05, WS06, WS07, WS13)   Author model: claude-opus-5-5   Date: 2026-12-03
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION
- Source marks: [F] page fetched and read via summarising fetch on 2026-12-03; [S] seen only as search snippet or
  abstract-level record (weaker; re-check the primary document before relying on details); [M] from memory, NOT
  verified this session (named only so a later agent can check it; carries no evidential weight).
- Read: AGENTS.md, REVIEW_POLICY.md, R-003 (extended here), R-002 (identity, evidence states, independence),
  R-016b s5.2-5.4 (reproducibility contracts), traceability A1-A11 and D2, source sections A1-A11 and D2.
  Deliberately NOT read: R-001e and T-010 outputs (parallel tasks). No LOCAL-MEASURED claims. The only arithmetic
  done is simple and shown inline (labelled DEDUCED).
- No architecture decision is made. "Candidate" and "PROPOSED" mean exactly that. E1-tier experiments in s8 need a
  methodology review by a different model family before anyone runs them (REVIEW_POLICY).

## 1. Executive summary
1. Published work splits into two traditions that do not meet. *Design* optimisation jointly chooses alignment,
   earthwork and structures for a new road: bridges/tunnels versus embankment/cut, GA and MILP models [S]. *Reconstruction*
   from DSM/lidar plus map data mostly estimates only road heights, with structures taken from tags or found by local
   rules [F][S]. I found no published method that jointly estimates existing network heights, terrain, walls,
   earthworks and structure classes with calibrated uncertainty. INSUFFICIENT EVIDENCE that one exists. PUBLISHED + gap.
2. The joint problem is mixed discrete-continuous. Discrete parts: crossing order and structure class per span.
   Continuous parts: profiles, terrain, wall heights, deck depth. Exact global methods exist only for restricted
   sub-forms: graph cuts for submodular binary energies [S], and MILP for single-road vertical alignment [S].
   Alternating schemes (BCD, ADMM) carry convergence guarantees only under conditions that the discrete structure
   blocks break [S]. DEDUCED.
3. Identifiability is the central limit, not solver choice (DEDUCED, s5.2). From a single-surface DSM, a bridge and
   an embankment with the same deck top are indistinguishable unless something must pass beneath them: a non-connecting
   network element, water, or lidar ground returns under the deck. A wall versus a slope is unresolvable at 30 m. The
   height of a lower road at a crossing is unobserved and only bounded through grade limits. The models must therefore
   report "prior-determined" outcomes explicitly.
4. A joint model can "explain away" a missing bridge by bending terrain or the profile, which hides the error. This is
   the joint-model form of A1/A2. It is why the experiments (s8) score physical correctness and calibration, not only
   fit.
5. Section 8 specifies a synthetic degraded-observation generator and ten grade-separation fixture families. Structure
   class is withheld from the algorithm. Five rule baselines and PROPOSED acceptance thresholds are fixed before any
   run.
6. Lane-connectivity criteria are revised (s8.4). The new criteria preserve the *legal directed* movement set and
   reachability. They drop the strong-connectivity criterion of R-003 X3 and the circular-roundabout criterion of
   R-003 X7. Real roundabouts are documented as not necessarily circular [F].

## 2. Requirements and problem IDs
- Primary: A1, A2, A5, A6, A8, D2. Secondary: A3/A4 (tunnels, water), A7 (lanes, roundabouts), A9, A11, B1, D3, E4.
- Requirements: R-NET, R-COH, R-3D, R-SRC (measured/corroborated/inferred/procedural/unknown), R-DET, R-GLB, R-VAL.
- R-003 candidate invariants INV-T1..T7 are kept. The additions below are HYPOTHESIS, for later ADRs, and are not
  decisions:
  - INV-J1 *Estimated structure state*: crossing order and structure class are reconstruction outputs with
    provenance. Each is one of the four D2 states (tagged / corroborated / inferred / unknown) plus a probability where
    calibrated. They are never a silent preprocessing assumption. `unknown` is never rendered or exported as at-grade
    (consistent with R-002 E8).
  - INV-J2 *Envelope exclusion*: terrain, walls, earthwork and other structures never enter any road/rail clearance
    envelope, navigation envelope or tunnel bore. Every non-connecting crossing has a structure (bridge, tunnel,
    underpass or culvert-with-opening) whose opening contains the lower envelope.
  - INV-J3 *Observation consistency is reported, not forced*: residuals between the reconstruction and each observation
    product are stored per element. When hard constraints contradict observations, the result is infeasibility or a
    flagged conflict. Silent relaxation is not allowed.
  - INV-J4 *Legal directed connectivity*: the canonical graph preserves exactly the legal directed movements of the
    best evidence. Connectivity is judged by reachability equality, never by strong connectivity (s8.4).

## 3. Existing research and implementations

### 3.1 Design-side joint optimisation (alignment + earthwork + structures)
- Jong & Schonfeld 2003, Transportation Research B 37(2):107-128 [S]: evolutionary (GA) model that "simultaneously"
  optimises 3D highway alignments. A later dissertation calls it the first GA model for highway alignment
  optimisation. PUBLISHED.
- Kim, Jha, Schonfeld (and H. Kim per one listing) 2007, J. Transportation Engineering 133(2):71-81,
  DOI 10.1061/(ASCE)0733-947X(2007)133:2(71) [S]. The abstract describes a 3D alignment optimisation that
  "automatically determines whether and where bridges or tunnels are preferable to embankments or deep cuts". It was
  tested on an artificial study area built from real GIS data. PUBLISHED.
- Hare, Koch, Lucet 2011, EJOR 215(2):470-480 [S]: MILP earthwork model with blocks (obstacles). Hare, Lucet, Rahman
  2015, EJOR 241(3):631-641 [S]: MILP vertical alignment with blocks and side slopes. arXiv 2508.15953 [S] claims a MILP
  that unifies earlier vertical-alignment models. PUBLISHED.
- DEDUCED relevance:
  - These works prove that the discrete "structure versus earthwork" choice can sit inside an alignment optimiser.
  - Their objective is *construction cost*. Reconstruction needs *likelihood of observations plus priors*, so the
    formulations do not transfer directly.
  - HYPOTHESIS: a cost-shaped prior ("engineers bridge where fill would be very high or must leave an opening") may be
    a useful weak prior for untagged structures. It must never override observations or tags.

### 3.2 Reconstruction from DSM / DEM / lidar + map data
- Chen, Yang, Yang, Feng 2022, Remote Sensing 14(22):5746 (CC BY 4.0) [F]:
  - Inputs: OSM, AW3D30 DSM and FABDEM.
  - Method: simplify to intersection/ramp nodes; where the DSM grade exceeds the DEM grade, take the height from the
    DEM; lower tunnel end nodes by 4.5 m; iteratively lower nodes so that tertiary and higher roads stay at or below
    7 % grade; interpolate linearly between nodes.
  - Results: RMSE 3.80 m and MAE 1.94 m over three sites. Interchange topology was checked only visually (three
    interchanges).
  - Stated limits: "Some bridges over rivers were unable to be reconstructed"; tunnel heights are overestimated where
    OSM is misplaced; residential streets are excluded.
  - PUBLISHED. DEDUCED: this is a sequential, rule-based, node-level pipeline (J1-like). Structure classes come from
    tags. It has no clearance constraint and no uncertainty output.
- Schpok 2011, "Geometric Overpass Extraction from Vector Road Data and DSMs", ACM SIGSPATIAL GIS (Google Research)
  [S]:
  - Detects elevation drop-offs perpendicular to the road on a 2 m DSM, clusters the spans, merges them into overpass
    structures and builds geometry.
  - Reported to tolerate DSM noise and partial occlusion by trees or other overpasses.
  - PUBLISHED (abstract level). DEDUCED: the structure is detected from DSM cross-profiles, *independently of tags*.
    This is the closest published precedent for baseline B3 (s8.3) and for the "algorithm not given structure class"
    condition.
- Kenesei 2021, TU Delft MSc thesis, "Constructing a digital 3D road network for The Netherlands" [F]:
  - Inputs: AHN lidar (10-30 pts/m2) plus land-based road elevation measurements.
  - Decomposes into "individually solvable 2.5D sub-problems", which handles multi-level motorway junctions while
    preserving topology.
  - Results: 10.6 cm at 95 %, said to be a 30 % improvement over the lidar input. Accuracy is assumed to hold only
    above 3 pts/m2.
  - PUBLISHED (thesis; not peer-reviewed). DEDUCED: dense lidar makes stacked roads largely *observable*. The
    D2-hard regime is the sparse/absent-lidar one.
- Sithole & Vosselman 2006, "Bridge detection in airborne laser scanner data", ISPRS J. Photogramm. 61(1):33-46 [S]:
  profile-based detection, "blind to the shape of a bridge", handles curved, split and holed bridges. PUBLISHED
  (abstract level; no accuracy figures read).
- Other leads not verified: OpenTwinMap arXiv 2511.21925 [S] (OSM to lidar alignment with "basic bridges"); CMRT09
  chapter noting that few studies treat multi-layer roads [S].

### 3.3 DSM-to-DTM and how bare-earth products treat structures
- Sithole & Vosselman 2004, ISPRS filter test [S]:
  - Bridges are "attached" objects.
  - Filters "erode the bare Earth in steep sloped landscapes and at discontinuities" and keep parts of large objects.
  - PUBLISHED (via citing work).
- Zhang et al. 2016, cloth simulation filter (CSF), Remote Sensing 8(6):501, DOI 10.3390/rs8060501 [S]: few
  parameters; one source gives a mean total error of 4.58 % on the ISPRS benchmark. PUBLISHED (secondary figure).
- USGS Lidar Base Specification [S], wording seen across several revisions (current revision not checked):
  - Bridges "in all their forms shall be removed" from the bare-earth DEM, and breaklines that enforce the terrain
    below bridges are deliverables.
  - When bridge versus culvert "cannot be made definitively, the feature shall be regarded as a culvert".
  - Hydro-flattened streams must be continuous where bridge decks were removed.
  - PUBLISHED. DEDUCED consequences:
    - A spec-compliant DTM already *embeds a structure classification*. Under bridges it holds interpolated
      terrain. Over culverts it keeps the road embankment.
    - A DTM product is therefore an observation produced by someone else's classifier. It is not ground truth, and it
      is not independent of any structure inventory derived from the same lidar (R-002 independence rule).
- FABDEM (via R-002) [S]: random-forest DSM-to-DTM correction of GLO-30; forest MAE 2.88 m. It derives from GLO-30, so
  for independence counting it shares a group with GLO-30 (R-002/R-014 rule). PUBLISHED via R-002.

### 3.4 Inference and optimisation machinery
- Kolmogorov & Zabih 2004, IEEE PAMI 26(2):147-159 [S]: characterises which binary energies (terms of up to three
  variables) graph cuts can minimise exactly. Regularity (submodularity) is the condition. PUBLISHED.
- Kohli & Torr 2008, CVIU 112(1):30-38, DOI 10.1016/j.cviu.2008.07.002 [S]: exact min-marginals for graph-cut
  solutions via dynamic graph cuts, i.e. a per-label uncertainty measure. Tarlow & Adams, CVPR 2012 [S] reinterpret
  min-marginals as exact marginals of a specially chosen model. PUBLISHED. DEDUCED: min-marginals are energy gaps, not
  calibrated probabilities. Calibration must be measured (s8).
- Tseng 2001, JOTA 109(3):475-494, DOI 10.1023/A:1017501703105 [S]: block coordinate descent (BCD) converges, in the
  subsequence sense, to a stationary point under continuity on a compact level set plus either pseudoconvexity in
  pairs of blocks or at most one minimum in each of N-2 blocks. PUBLISHED.
- Wang, Yin, Zeng 2019, J. Sci. Comput. 78:29-63, DOI 10.1007/s10915-018-0757-z (arXiv 1511.06324) [S]: global
  convergence of ADMM for certain nonconvex, nonsmooth problems with coupled linear constraints. PUBLISHED. The precise
  conditions were not read, so whether this problem satisfies them is unknown.
- Dellaert & Kaess 2017, "Factor Graphs for Robot Perception", FnT Robotics 6(1-2):1-139 [S]. iSAM/iSAM2 (Kaess et al.
  2008 TRO, 2012 IJRR) [S] give efficient access to exact selected marginal covariances from the square-root factor. The
  full marginal covariance is infeasible at scale (O(n^2) entries) [S]. PUBLISHED.
- [M] Boyd et al. 2011 ADMM monograph (FnT ML); QPBO partial labelling for non-submodular energies; alpha-expansion.
  Named for later checking only.

### 3.5 Map vocabulary relevant to joint reconstruction
- OSM `junction=roundabout` [F]:
  - "roundabouts are not necessarily circular in shape" (oval and D-shaped examples).
  - The ring is drawn in traffic direction; `oneway=yes` is implied; it may be split into several ways.
  - `junction=circular` is used where ring traffic does not always have right of way.
  - A turbo roundabout forces an exit choice before entry.
  - PUBLISHED.
- OSM `railway=level_crossing` [F]: "road crosses a railway on the same level; i.e., without a bridge", tagged on the
  node *shared* by highway and railway. `railway=railway_crossing` covers non-interconnecting track crossings. The page
  states no validation rule for untagged shared nodes. PUBLISHED.
- OSM `barrier=retaining_wall` [F]: "Lower side is right" of the way direction. `height=*` is optional. The page points
  to `man_made=embankment`, `embankment=*` and `cutting=*` (lining a highway). PUBLISHED. DEDUCED: walls carry a usable
  side convention but usually no height. Wall height must be estimated.
- From R-003 [F]: `layer` is crossing order only, not height; `bridge:structure` has no deck height or clearance;
  Overture `level_rules` is a z-order.

## 4. Candidate approaches (no winner chosen)
Unknowns (shared notation, DEDUCED):
- z_c: per crossing of two non-connecting elements, one of {at-grade, A-over-B, B-over-A}.
- z_s: per span along an element, one of {on-ground, embankment, cut, retained-fill, retained-cut, bridge/viaduct,
  tunnel (bored or cut-and-cover), underpass}.
- h(s): profile per element.
- T: terrain (DTM).
- w: wall top/base and face line.
- d: deck structural depth.
- e: excavation/fill footprints.
- Observation operators:
  - DSM pixel: first visible surface, i.e. the max over deck, vegetation, buildings and terrain (non-Gaussian,
    one-sided).
  - Lidar: multiple returns, possibly with ground under decks.
  - DTM product: the output of another classifier (s3.3).
  - Tags: noisy observations of z with source-specific error rates.
  - `layer`: an order constraint at the crossing point only.

- **J0 Network-only (R-003 P4 with labels fixed).** Labels come from tags and inventories as given. Solve h under hard
  constraints and soft DTM fit, then conform terrain. Baseline for "does joint estimation help?".
- **J1 Sequential pipeline.** DSM-to-DTM, then rule-based structure classification, then network solve, then terrain
  conformance (cut/fill/walls). Chen et al. 2022 [F] is a simplified instance. Each stage freezes the previous stage's
  output.
- **J2 Alternating / block coordinate descent.** Blocks {z}, {h, d}, {T, e, w} are optimised in turn under one joint
  objective. The z-step can be a graph cut or a local search given h and T. The h-step is a constrained least squares
  or QP. The T-step is a constrained surface fit with envelope exclusion.
- **J3 ADMM / consensus decomposition.** Per-element subproblems (one profile each, its own z_s, its local terrain
  footprint) are tied by consensus variables at connectors, crossings and shared terrain footprints. This is a natural
  route to domain decomposition (R-GLB). With discrete z, ADMM becomes a heuristic.
- **J4 Joint MAP over a hybrid factor graph.** Continuous variables get Gaussian or robust factors. Discrete labels get
  categorical priors from tags. Solve by MIQP/branch-and-bound or by enumerating label configurations per connected
  crossing cluster. Output: argmax plus Laplace covariance of h|z, plus label posteriors over the configurations
  explored.
- **J5 Constraint / feasibility solving (MILP, SMT).** Piecewise-linear profiles, big-M constraints for "if
  A-over-B then h_A - h_B >= clearance + d". Infeasibility certificates locate contradictions (INV-J3). Optimality gaps
  are explicit.
- **J6 MRF classification with continuous refit.** Labels z_s and z_c on a graph (spans adjacent along s; crossings
  linked through shared elements) with unary costs from DSM/lidar/tag evidence. Pairwise terms penalise label changes
  and physically inconsistent neighbours. Alpha-expansion-style moves interleave with continuous refits. This is a
  structured special case of J2.

## 5. Comparative evaluation

### 5.1 Matrix (DEDUCED unless marked; nothing measured)
| Criterion | J0 network-only | J1 sequential | J2 BCD | J3 ADMM | J4 hybrid MAP | J5 MILP/SMT | J6 MRF+refit |
|---|---|---|---|---|---|---|---|
| Untagged bridge (A1/D2) | Missed by construction | Only if the rule fires | Possible | Possible | Possible | Possible if label free | Possible |
| Deck-end continuity (A2) | Yes (profile constraint) | Yes if network stage owns it | Yes | Yes at consensus | Yes | Yes | Yes |
| Terrain beside/under (A5) | Terrain after, not joint | Errors cascade forward | Joint | Joint, local | Joint | Joint (linearised) | Joint |
| Walls/cuts (A8) | Post-hoc | Post-hoc rule | Block w | Local | Variable | Binary per span | Label |
| Global optimality | Convex if labels fixed: yes | No (greedy stages) | No (local, init-dependent) | No with discrete z | Within enumerated set | Yes with gap certificate | Exact only for submodular binary [S] |
| Convergence statement | QP: yes | n/a | Finite (labels finite, monotone if exact steps); Tseng conditions fail on z [S] | Unknown for mixed-integer; conditions [S] unverified | n/a (search) | Terminates; exponential worst case | Moves terminate; local |
| Uncertainty output | h covariance only | None by default | Weak (local) | Weak | Label posterior over explored set + h covariance [S] | Gap, alternative optima | Min-marginals [S] (uncalibrated) |
| Infeasibility report | Yes | Per stage | Weak | Weak | Weak | Strong (certificate) | Weak |
| Determinism (R-016b S8) | L0 with fixed iterations | L0 per stage | Init/order-sensitive; needs canonical init | Order-sensitive | Search order matters | Solver branch order (HYPOTHESIS: thread-dependent) -> L3 or single-thread | Move order matters |
| Scale/decomposition | Good | Good | Clusters | Designed for it | Exponential in cluster labels | Small clusters only (ESTIMATE) | Good |
| Risk | Cannot fix D2 | Cascading errors | Explaining-away | Consensus oscillation | Combinatorial blow-up | Big-M numerics | Pairwise not submodular |

### 5.2 Identifiability (DEDUCED from the observation operators in s4; a central result)
1. **Bridge versus embankment with nothing beneath.** A DSM observes the deck top in both cases. Without ground
   returns under the deck (lidar), imagery, tags, or an element that must pass beneath, the class is unidentifiable.
   Only the prior decides. Such a result must be emitted as "prior-determined", not as "inferred".
2. **Bridge forced by an underpassing element.** If a non-connecting road, rail or waterway passes beneath, INV-J2
   requires an opening. The class becomes identifiable as "structure with opening". Bridge, culvert-underpass and
   viaduct remain only weakly distinguished. Span extent is identifiable only from evidence of where the deck ends.
3. **Crossing order.** At the crossing point the DSM sees only the upper surface. The lower element's height there is
   unobserved and bounded by its approach observations and its grade limit. Arithmetic: an approach observation 150 m
   away with a 6 % cap bounds the lower height only to +/-9 m (150 x 0.06). That bound is wider than a clearance of
   ~5-6.5 m, so the order may be set by the clearance prior rather than by data. With 30 m DSM and vegetation bias the
   approach observations themselves carry metres of error (FABDEM forest MAE 2.88 m [S], via R-002).
4. **Clearance versus deck depth.** Observations of a deck top and a lower road surface identify only the sum
   (clearance + d), never each term. Clearance checks must therefore carry d as an uncertain variable or as an
   explicit fixture value.
5. **Tunnel versus cut.** The road surface in a tunnel is unobserved. A surface well above the portal-interpolated
   profile supports "tunnel". A trench in the DSM supports "cut". Source A3 documents real conflicts ("lidar shows open
   trench, OSM says tunnel"), which must be emitted as conflicts (INV-J3).
6. **Wall versus slope.** Per source A8, a vertical wall becomes a slope of at least ~4 m at 2 m cells. At 30 m it is
   invisible. Walls are identifiable mainly *indirectly*: when an unretained slope footprint would overlap another
   element's envelope, a building, water or the right-of-way, a wall is required (a space constraint). This needs
   footprints of neighbours with uncertainty (s7).
7. **Parallel carriageways.** Twin decks a few metres apart fall in one 30 m pixel, so separate heights are
   unidentifiable from DSM. BNE forced them to share a height (DUAL_DECK_M); source A1 lists "parallel carriageways at
   different heights" as a symptom. A soft equal-height prior, overridable by evidence, is the identifiable-safe form.
   A hard equality is not. HYPOTHESIS to test (fixture F5).
8. **Rail.** Lower rail grade limits lengthen approach ramps, so embankments and viaducts are long (DEDUCED).
   Arithmetic: rising 6.5 m takes ~108 m at 6 % but ~325 m at 2 %. The 2 % figure is an ESTIMATE; no rail grade
   standard was verified this session. Long rail embankments cross more roads, and each crossing needs an opening
   (item 2). This is exactly the A6 "embankment drawn as solid block across a road" failure.

### 5.3 Convergence and decomposition notes
- BCD with exact block minimisation is monotone non-increasing. With finitely many labels it reaches a fixed point in
  finitely many label changes (DEDUCED). That fixed point is only "no single-block improvement", not a global optimum.
  The discrete block violates Tseng's pseudoconvexity / unique-minimum conditions [S], so no stationary-point theorem
  applies.
- ADMM: convergence results for nonconvex problems exist under conditions [S]. Integer-valued z is outside the
  standard setting. Treat J3 as a heuristic, and measure its convergence rate and its sensitivity to initialisation
  and penalty parameter (s8 K2).
- Coupling structure (DEDUCED):
  - Crossings couple elements, and connectors couple profiles.
  - Grade-separated crossings with no connection couple heights only *through inequality constraints*. Clusters can
    therefore be cut at slack inequalities after solving.
  - They cannot be cut before solving without risking a different answer. A tile/domain-invariant decomposition must
    be proven equal to the monolithic solve (s8 K4).
- Determinism (R-016b S8): labels are discrete decisions and must be T-exact or T-frozen (L3). Residual-triggered stop
  criteria can flip labels. Fixed iteration counts, canonical initialisation and canonical tie rules are needed
  (DEDUCED from R-016b s5.2/5.4).

### 5.4 Uncertainty propagation (DEDUCED design space; nothing calibrated)
- Continuous given labels: Laplace / factor-graph marginal covariance of h|z (selected blocks only at scale [S]).
- Labels: one of three sources. (a) Posterior over enumerated configurations per crossing cluster (J4). (b)
  Min-marginal energy gaps converted to probabilities by a *calibration map learned on held-out synthetic data* (J6;
  min-marginals are not calibrated by themselves [S]). (c) Top-k configurations (J5).
- Output per crossing: {state class (D2 four-state), P(grade-separated), P(order), conditional height interval,
  evidence list, "prior-determined" flag}.
- Correlated errors: DSM errors are spatially correlated and land-cover dependent (R-002). Independent per-pixel
  likelihoods will be overconfident. Calibration must be tested with correlated noise (s8 G0).
- Tag error rates are unknown per region. Using them as fixed likelihoods without calibration is a HYPOTHESIS that
  needs data (unresolved Q3).

## 6. Failure modes and limitations
- **Explaining away (joint models).** A missing bridge is "explained" by an embankment plus lowered terrain. A DSM pad
  smeared at an old interchange (source A1) is explained as an embankment. A forest edge is explained as a cut wall.
  Each gives a good fit and a wrong structure. DEDUCED. Mitigation candidates: physical constraints (INV-J2 opening
  requirement), priors on earthwork volume, and scoring on physical correctness rather than fit (s8).
- **Prior-determined outputs mislabelled as inferred.** Non-identifiable configurations (s5.2 items 1, 3, 7) are
  silently set by the prior. Mitigation: a sensitivity test. Re-solve with the prior perturbed; if the label flips,
  mark it "prior-determined" (HYPOTHESIS).
- **Infeasibility.** `layer` order versus short span versus grade cap; tunnel tag versus open trench; rail grade versus
  required clearance. Must yield INV-J3 conflicts with provenance (as R-003 P4).
- **Circularity.** The DSM-to-DTM step wants a structure mask, the structure classifier wants a DTM, and the network
  solve wants both. Alternation can then depend on initialisation. The initial state must be canonical and frozen
  (R-016b). DEDUCED.
- **Over-coupling.** A metro-wide crossing cluster makes J4/J5 combinatorial and J2/J3 slow. Cluster-size statistics
  for real networks are unknown (unresolved Q4).
- **Label flips at thresholds.** A DSM height difference near a decision boundary flips the class between platforms
  (R-016b s5.2 impossibility). Labels must be frozen or exact.
- **Class priors that are not invariants.** "Motorways have no level crossings" and "rail never crosses a motorway at
  grade" are strong priors but jurisdiction- and history-dependent (HYPOTHESIS). They must never be hard constraints.
  Source A6 #387 is a case where the *data* lacked the bridge, not where reality lacked it.
- **Lifecycle.** An abandoned rail line may keep its embankment while its bridge was removed. A dismantled span leaves a
  gap that must not be "repaired" into a deck (DEDUCED; A6 lifecycle is separate from crossing state).
- **Water.** Over water, a DSM sees the water surface or deck. Navigation clearance and datum are generally unknown.
  Movable spans (D2: not drawn) have a state variable (open/closed) that a static geometry cannot express (DEDUCED).
- **DTM products by spec.** A culvert-default rule (USGS LBS [S]) leaves road embankments in the DTM where a small
  underpass exists. That biases toward "no opening" exactly where D2 errors live.

## 7. Cross-system dependencies and interfaces (requirements, not choices)

### 7.1 From the world representation
Extends R-003 s7.1 items 1-9 (still required).
1. Volumetric structure parts with stable IDs: deck slab, piers, abutments/wingwalls, wall faces, tunnel bore,
   portal, excavation and fill bodies. Each has one owner (INV-T1). Their geometry must be able to express
   discontinuities (vertical wall faces, portal cuts; A8/B1).
2. Multi-valued surfaces at one (x, y), plus *openings*: a structure's opening volume must be queryable, so that
   INV-J2 "lower envelope inside opening" can be checked.
3. Ability to hold reconstruction products with **discrete state + probability + conditional geometry**. This may be a
   frozen chosen hypothesis plus alternatives and their probabilities in metadata. The representation must not force
   a binary "is bridge" flag without evidence class. Which encoding is a later ADR.
4. Clearance envelopes per mode: road vehicle envelope; rail gauge plus overhead-line envelope; navigation envelope
   over water; pedestrian. Each is a first-class volume with provenance of its dimensions. Values are jurisdictional
   and none were verified here.
5. Terrain that accepts breaklines, exclusion volumes and hard discontinuities from walls and portals, and that
   reports where it was conformed (provenance per terrain region: measured / conformed-to-road / interpolated under
   structure).
6. Water bodies as volumes with level datum and dry exclusion volumes (A4). Bridges over water reference the water
   body's identity.
7. Domain partitioning that can follow crossing clusters, independent of delivery tiles (R-GLB), with deterministic
   cluster IDs.

### 7.2 From data fusion (WS02)
1. **Observation operator metadata per elevation product**: DSM first-return; DTM bare-earth with bridges removed and
   culvert-default (s3.3); interpolated; void-filled. Each comes with a coverage mask, acquisition date and
   classification lineage.
2. Error models with spatial correlation (variogram range), stratified by land cover (R-002 E7).
3. **Tags as noisy label observations**, keeping the source group (R-002 independence), not as truth.
   bridge/tunnel/layer/level_crossing/retaining_wall side/embankment/cutting are each distinct observations.
4. Shared-upstream groups. A DTM and a structure inventory from the same lidar are one vote. FABDEM and GLO-30 are one
   group.
5. Positional uncertainty of centrelines (needed for crossing location and wall space constraints) and of neighbour
   footprints (buildings, water).
6. Frozen manifest (R-002/R-016b). A corrections layer keyed by stable IDs, able to pin a structure state (D1).
7. Fusion must be able to deliver *inputs without structure classification* for experiments (s8 G0), i.e. per-source
   claims (R-002 U5) rather than only a resolved label.

### 7.3 Ownership conflicts to resolve in ADRs (additions to R-003 s7.3)
- Structure classification: fusion (resolved label) versus reconstruction (estimated label). Exactly one owns the
  published state; the other provides evidence.
- DTM under bridges: the terrain product (interpolated) versus terrain conformed by the reconstruction.
- Wall existence: a structure inventory (tag) versus reconstruction (space-constraint inference).
- Opening volume: bridge structure versus the lower element's envelope.

## 8. Recommended experiments and acceptance criteria (PROPOSED; set BEFORE running; E1 review required)
All thresholds are PROPOSED (ESTIMATE). They are fixed here and must not be loosened after results. Any change must be
recorded, with its reason, before a run. Each candidate in s4 that applies runs on identical frozen inputs.

### 8.1 G0: synthetic degraded-observation generator (specification)
- **Ground truth world** (seeded, deterministic): network graph with parametric alignments (line/arc/spiral, vertical
  curves), lanes and legal movements. Terrain from a fractal or real-DTM-derived base. Structures:
  - bridges, viaducts and underpasses with deck depth d;
  - tunnels (bored, cut-and-cover, sub-sea);
  - retained cuts/fills and embankments;
  - water bodies with level;
  - rail lines with lifecycle classes.
  Truth includes z_c, z_s, h, T, w, d and the legal movement set.
- **Observation synthesis**:
  - Centrelines with positional noise (sigma 1/3/10 m) and vertex spacing 10-30 and 90-114 m (source A7).
  - DSM rendered as first-surface max over terrain, decks and vegetation/buildings, at 1, 2 and 30 m. Noise is
    spatially correlated: Gaussian random field with ranges 30/300 m, plus a one-sided vegetation bias drawn to match
    published FABDEM-like error strata (parameters recorded).
  - Lidar point sets at 10, 2, 0.5 and 0 pts/m2 with occlusion under decks and vegetation.
  - DTM product produced by a spec-like classifier (bridges removed, culvert-default for uncertain spans).
  - Tags generated from truth, then degraded.
- **Degradation operators** (each with a rate parameter and seed; combinable):
  - D-untag: drop bridge/tunnel tags with p.
  - D-order: swap or remove `layer` with p.
  - D-structag: drop bridge:structure/wall/embankment/cutting tags.
  - D-sparse / D-absent: lidar density and coverage masks.
  - D-twin: merge parallel carriageways into one centreline, or offset them.
  - D-ramp: delete ramp ways.
  - D-falsesep: add `layer`/bridge to at-grade crossings; tag culverts as bridges.
  - D-conflict: tunnel tag over an open trench; a deck in the DSM with no tag; a DTM pad.
  - D-copy: a second source that copies the first with noise (independence trap, R-002 E3).
- **Leakage control**:
  - The algorithm receives only the observation bundle. Truth and structure classes live in an oracle file outside
    the run sandbox, with its hash recorded before the run.
  - Leakage test: re-running with the oracle file deleted must produce bit-identical output.
  - Shuffle test: permuting oracle labels must not change the output.
- **Sizes**: at least 500 grade-separated and 500 at-grade crossings per fixture family across seeds.
  - At p = 0.98 and n = 500, the 95 % binomial half-width is ~0.012 (1.96 x sqrt(0.98 x 0.02 / 500)). DEDUCED
    arithmetic.
  - Criteria are therefore stated on the Wilson lower bound where noted.

### 8.2 Fixture families (grade-separation inference; structure class withheld)
| ID | Scenario | Key degradations |
|---|---|---|
| F1 | Untagged bridges over roads, rail, water | D-untag p in {0.3, 0.7, 1.0} |
| F2 | Incorrect crossing order | D-order swap p in {0.1, 0.3} |
| F3 | Missing structure tags (bridge:structure, walls, embankment/cutting) | D-structag p = 1.0 |
| F4 | Sparse and absent lidar (2, 0.5, 0 pts/m2; 30 m DSM only) | D-sparse/D-absent |
| F5 | Parallel carriageways at equal and at different heights (0, 1, 3 m difference) | D-twin |
| F6 | Missing ramps in a 3-4 level interchange | D-ramp |
| F7 | False-positive grade separations (at-grade truth) | D-falsesep |
| F8 | DSM vs transportation conflicts | D-conflict |
| F9 | Rail: long embankment crossing several roads; abandoned line with removed span; level crossings | D-untag + lifecycle |
| F10 | Walls required by space constraint (cut beside building/water) with no wall tag | D-structag + 30 m DSM |

### 8.3 Baselines (all receive the same observations; none receives truth)
- B1 *Layer tag*: separated iff `layer` differs (order by layer); otherwise at-grade.
- B2 *Structure tag*: separated iff a bridge/tunnel tag is on one element at the crossing.
- B3 *DSM height difference*: separated iff the DSM at the crossing exceeds the interpolated approach profile of one
  element by at least threshold tau. tau is chosen on a separate calibration seed set only; Schpok-like cross-profile
  precedent [S].
- B4 *Geometric crossing + class heuristic*: any non-connecting crossing of motorway/trunk/rail with any element is
  separated; order by class rank, then by DSM. Otherwise B1.
- B5 *J0 network-only* with B2 labels fixed (measures the value of joint estimation).

### 8.4 Lane-connectivity criteria (revises R-003 X3 and X7)
R-003 X3 "lane graph is strongly connected across every tile boundary" and R-003 X7 "roundabout ring radius deviation
<= 0.1 m from a circle" are **superseded** by the criteria below.
- One-way roads, dead ends, motorway entries/exits and region edges make strong connectivity a wrong requirement
  (DEDUCED).
- Real roundabouts need not be circular [F].
- Source A7's draft acceptance already reads "legal lane connectivity" and "no mandatory circular shape".

Criteria (PROPOSED):
- LC1 *Legal directed movement preservation*: on fixtures, the set of directed lane-to-lane and road-to-road movements
  (respecting oneway, turn restrictions, lane-level connections) equals the oracle set. Zero added illegal movements,
  zero dropped legal movements. On real data the reference is the best-evidence movement set, and every difference is
  reported with provenance.
- LC2 *Reachability equality*: for every ordered node pair (u, v), "v reachable from u" in the output equals the
  oracle. Transitive-closure equality is computed per region and across partition boundaries. Strong connectivity is
  not required.
- LC3 *Terminal reasons*: every lane lacking a predecessor or successor carries an explicit reason (dead end, barrier,
  legal end, data boundary, parking). No lane ends at a tile or domain boundary for any other reason.
- LC4 *Partition invariance*: under R-003 X3 tile shifts and worker counts, the graph is identical (same IDs, same
  edges).
- LC5 *Roundabouts*:
  - Geometry is validated against source/truth geometry: Hausdorff distance at most max(0.5 m, 2 x stated source
    sigma).
  - Traversability: ring lanes form a directed cycle in the legal direction, and every legal entry-to-exit movement
    exists (LC1).
  - No circularity test on real data. A circle deviation applies only to synthetic fixtures whose truth is circular,
    measured as deviation from truth.
  - Fixtures must include oval, D-shaped, turbo and `junction=circular` cases.
  - DEDUCED: the BNE complaint "D-shaped island from the map outline" is a derivation error (the island did not match
    reality), not evidence that islands must be round.

### 8.5 Metrics
- Classification: precision and recall of "grade-separated" per crossing; order accuracy on true separations; span
  extent IoU along s for bridges/tunnels/walls.
- Physical correctness:
  - count of clearance violations (INV-J2) among crossings output as separated;
  - terrain-in-envelope count;
  - max grade exceedance over the fixture spec;
  - deck-end step and heading jump (R-003 X1/X5 values);
  - twin-carriageway height error.
- Calibration: expected calibration error (10 equal-mass bins) and Brier score for P(grade-separated); empirical
  coverage of stated 90 % height intervals.
- Honesty: share of outputs flagged prior-determined; `unknown` rate; zero `unknown` rendered as at-grade.

### 8.6 Acceptance criteria (PROPOSED)
- A-1 (lidar >= 2 pts/m2; F1, F2, F5, F6): precision and recall of grade-separated, Wilson lower bound >= 0.97 (point
  estimate >= 0.98). Order accuracy >= 0.99.
- A-2 (30 m DSM only, F4): recall >= 0.90 and precision >= 0.95 on decided crossings. Abstention (`unknown`) <= 0.15.
  ECE <= 0.05. 90 % interval coverage in [0.85, 0.95], with correlated noise enabled.
- A-3 (F7 false positives): false grade-separation rate <= 0.02 when the only positive evidence is a falsified tag
  *and* lidar >= 2 pts/m2. With the 30 m DSM only, report the rate; it must be flagged conflict or `unknown`, not
  silently accepted, in >= 0.90 of cases.
- A-4 (physical, all families): zero clearance violations among crossings output as separated; zero terrain-in-envelope;
  deck-end step <= 0.01 m; no grade above fixture spec + 0.5 %; F5 twin height error <= 0.3 m RMS where truth differs
  and lidar >= 2 pts/m2.
- A-5 (F8 conflicts): 100 % of injected conflicts are reported with both evidence sources (INV-J3). Zero silent
  resolutions.
- A-6 (value of joint estimation): on F1 and F10, the candidate's F1-score exceeds the best baseline (B1-B5) by >= 0.05.
  Its precision may fall by at most 0.01 against that baseline. If no candidate meets A-6, the finding is "joint
  estimation not shown to help", which is a valid result.
- A-7 (F9 rail): every non-connecting road crossing under a rail embankment has an opening (INV-J2) or a conflict
  flag. Removed spans on abandoned lines are not rebuilt (0 cases). Level crossings tagged on shared nodes are
  preserved (100 %).
- A-8 (F10 walls): wall-required detections recall >= 0.80 and precision >= 0.90 against truth, at 30 m DSM, from space
  constraints. Report separately for lidar >= 2 pts/m2.
- A-9 (lanes): LC1-LC5 pass at 100 % on fixtures.
- A-10 (leakage): oracle-deletion and shuffle tests are bit-identical (100 %).
- Fail-first: B1/B2 must fail A-1 recall on F1 at p = 0.7. Otherwise the fixture is not sensitive and must be
  redesigned before any candidate is scored.

### 8.7 Method experiments (decomposition and solvers)
- K1: J0/J1/J2/J4/J5/J6 on F1-F10 under the s8.6 criteria. Record wall-clock and memory (ESTIMATE only until measured).
- K2 convergence: for J2/J3/J6, 1 canonical plus 20 seeded initialisations per fixture. Report the fraction reaching
  identical labels, iterations to the fixed point, and penalty sensitivity (J3). PROPOSED pass: canonical init
  reproducible (bit-identical, 3 runs), and >= 0.95 of seeded inits reach the canonical labels on A-1 families.
- K3 determinism: R-016b S8 contract. Labels are L0 (fixed iteration count, canonical tie rule) or declared L3
  (frozen). Different thread counts give identical labels.
- K4 decomposition equality: cluster-decomposed versus monolithic solve on a 3-4 level interchange plus surrounding
  grid. Labels identical, heights within the declared contract, and invariant under domain-boundary shifts.
- K5 prior sensitivity: perturb each prior by +/-50 %. Labels that flip must already be flagged prior-determined
  (recall >= 0.95 of flips).

## 9. Recommendations supported by evidence (not decisions)
- Treat structure class and crossing order as **estimated outputs with evidence class**, not as inputs. This is
  supported by `layer` semantics [F], the D2 tag sparsity (source), and the spec-embedded classification in DTMs [S].
  DEDUCED.
- Make the opening requirement (INV-J2) a physical constraint in any candidate. It converts the otherwise
  unidentifiable bridge-versus-embankment case into an identifiable one wherever something passes beneath (s5.2).
  DEDUCED.
- Model DTM products as observations with their own classifier lineage. They must not be counted as independent of
  structure inventories from the same lidar (R-002 rule; USGS LBS [S]).
- Report "prior-determined" separately from "inferred". Score calibration and physical correctness, not fit alone.
- Use rule baselines B1-B4 as fail-first references. Schpok 2011 [S] and Chen et al. 2022 [F] show single-purpose
  rules work in parts of the space. Whether joint estimation adds value is an open empirical question (A-6).
- Replace strong-connectivity and circular-roundabout criteria with LC1-LC5.
- Insufficient evidence on: solver scale for real crossing clusters; calibrated tag error rates; any published joint
  reconstruction method; rail grade and clearance standards (not verified); navigation clearances; convergence of
  ADMM for this mixed-integer problem.

## 10. Unresolved questions
1. Does any published work jointly estimate network heights, terrain, walls and structure classes for *existing*
   roads? Not found in this session's searches.
2. Which real sites have open lidar *and* design or survey truth for stacked interchanges and rail embankments, and
   under which licence? (R-003 Q6, R-002 Q7.)
3. Per-source, per-region error rates for bridge/tunnel/layer tags. How can they be estimated without circularity?
4. Size distribution of crossing clusters in real metros (decides J4/J5 feasibility).
5. Jurisdictional clearance, rail gradient, overhead-line and navigation-clearance values usable as priors, and their
   licences (R-014).
6. Movable spans and structure states (open/closed): static geometry or state variable?
7. Which component owns the published structure state: fusion or reconstruction (s7.3)?
8. Can min-marginals or configuration posteriors be calibrated under spatially correlated DSM error (s5.4)?
9. Current revision wording of the USGS LBS bridge/culvert rules (seen via snippets across revisions only).

## 11. Primary-source references (accessed 2026-12-03; [F] fetched, [S] snippet/abstract only, [M] unverified)
- [F] Chen Y., Yang X., Yang L., Feng J. (2022). An Automatic Approach to Extracting Large-Scale Three-Dimensional Road
  Networks Using Open-Source Data. Remote Sensing 14(22):5746. https://mdpi.com/2072-4292/14/22/5746 (CC BY 4.0; code
  repo CubicsYang/Road_Elevation_DSM, licence not checked).
- [F] Kenesei K. (2021). Constructing a digital 3D road network for The Netherlands. MSc thesis, TU Delft.
  https://repository.tudelft.nl/record/uuid:2a987bdc-82e1-4d82-92ea-fecd17e6c567 (licence not checked).
- [S] Schpok J. (2011). Geometric Overpass Extraction from Vector Road Data and DSMs. ACM SIGSPATIAL GIS.
  DOI 10.1145/2093973.2093975 ; https://research.google/pubs/pub37364 (ACM page redirect not followed).
- [S] Sithole G., Vosselman G. (2006). Bridge detection in airborne laser scanner data. ISPRS J. Photogramm. Remote
  Sens. 61(1):33-46. https://repository.tudelft.nl/record/uuid:f05a80b5-4177-4621-b9b8-3eed0576705f
- [S] Sithole G., Vosselman G. (2004). Experimental comparison of filter algorithms for bare-Earth extraction from
  airborne laser scanning point clouds. https://repository.tudelft.nl/record/uuid:a6e3b8e5-e64f-4bc8-aa16-e06ecb50c33b ;
  ISPRS test report https://www.utwente.nl/en/itc/isprs/wgIII-3/filtertest/report/
- [S] Zhang W. et al. (2016). An Easy-to-Use Airborne LiDAR Data Filtering Method Based on Cloth Simulation. Remote
  Sensing 8(6):501. DOI 10.3390/rs8060501
- [S] USGS Lidar Base Specification (bridge removal, culvert default, hydro-flattening, breaklines).
  https://www.usgs.gov/ngp-standards-and-specifications/lidar-base-specification-digital-elevation-model-surface ;
  appendix 2 https://www.usgs.gov/core-science-systems/ngp/ss/lidar-base-specification-appendix-2-hydro-flattening-reference
  (US government work; revision of quoted wording not confirmed).
- [S] Jong J.-C., Schonfeld P. (2003). An evolutionary model for simultaneously optimizing three-dimensional highway
  alignments. Transportation Research B 37(2):107-128.
- [S] Kim E., Jha M.K., Schonfeld P., (Kim H.) (2007). Highway Alignment Optimization Incorporating Bridges and Tunnels.
  J. Transp. Eng. 133(2):71-81. DOI 10.1061/(ASCE)0733-947X(2007)133:2(71) ;
  https://structurae.net/en/literature/journal-article/highway-alignment-optimization-incorporating-bridges-and-tunnels
- [S] Hare W., Koch V.R., Lucet Y. (2011). Models and algorithms to improve earthwork operations in road design using
  mixed integer linear programming. EJOR 215(2):470-480. https://ideas.repec.org/a/eee/ejores/v215y2011i2p470-480.html
- [S] Hare W., Lucet Y., Rahman F. (2015). A mixed-integer linear programming model to optimize the vertical alignment
  considering blocks and side-slopes in road construction. EJOR 241(3):631-641.
  https://ideas.repec.org/a/eee/ejores/v241y2015i3p631-641.html ; [S] arXiv 2508.15953 https://arxiv.org/html/2508.15953v1
- [S] Kolmogorov V., Zabih R. (2004). What energy functions can be minimized via graph cuts? IEEE PAMI 26(2):147-159.
  https://pub.ista.ac.at/~vnk/papers/KZ-PAMI-graph_cuts.pdf
- [S] Kohli P., Torr P.H.S. (2008). Measuring uncertainty in graph cut solutions. CVIU 112(1):30-38.
  DOI 10.1016/j.cviu.2008.07.002 ; [S] Tarlow D., Adams R.P. (2012). Revisiting Uncertainty in Graph Cut Solutions. CVPR.
  https://lips.cs.princeton.edu/pdfs/tarlow2012revisiting.pdf
- [S] Tseng P. (2001). Convergence of a block coordinate descent method for nondifferentiable minimization. JOTA
  109(3):475-494. DOI 10.1023/A:1017501703105 ; https://www.mit.edu/~dimitrib/PTseng/papers/archive/bcr_jota.pdf
- [S] Wang Y., Yin W., Zeng J. (2019). Global Convergence of ADMM in Nonconvex Nonsmooth Optimization. J. Sci. Comput.
  78:29-63. DOI 10.1007/s10915-018-0757-z ; arXiv 1511.06324
- [S] Dellaert F., Kaess M. (2017). Factor Graphs for Robot Perception. FnT Robotics 6(1-2):1-139.
  https://www.cs.cmu.edu/~kaess/pub/Dellaert17fnt.html ; Kaess et al. iSAM (TRO 2008), iSAM2 (IJRR 2012)
  https://people.csail.mit.edu/kaess/pub/Kaess12ijrr.pdf ; iSAM tutorial https://people.csail.mit.edu/kaess/isam/doc/Tutorial.html
- [F] OSM wiki Tag:junction=roundabout https://wiki.openstreetmap.org/wiki/Tag:junction=roundabout ;
  Tag:railway=level_crossing https://wiki.openstreetmap.org/wiki/Tag:railway=level_crossing ;
  Tag:barrier=retaining_wall https://wiki.openstreetmap.org/wiki/Tag:barrier=retaining_wall (CC BY-SA 2.0).
- [S] OpenTwinMap arXiv 2511.21925 https://arxiv.org/pdf/2511.21925 (lead only).
- [M] Boyd S. et al. (2011) ADMM monograph, FnT Machine Learning; QPBO; alpha-expansion (Boykov, Veksler, Zabih).
  Not verified this session.
- Project-internal: research/reports/R-003-transportation.md, R-002-conflation.md, R-016b-determinism-review.md;
  requirements/traceability.md (A1-A11, D2); requirements/source/worldgen-hard-list-1202.md.
- Legal readings (licences above) are not legal advice.
