# RESEARCH REPORT: Multi-source fusion, conflation, identity, uncertainty

- Task: R-002   Workstream: WS02   Author model: Sonnet (research agent)   Date: 2026-12-03
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION (plus UNVERIFIED = memory or page not read)
- Scope: documentation research only (web pages read through a summarising fetch tool, access 2026-12-03). Nothing installed or downloaded. No architecture is chosen. Pages were summarised by a small model, not read verbatim; quotes are as returned and should be re-read before reliance.

## 1. Executive summary
- Conflation methods split into geometric, attribute, topological, probabilistic and ML families; geometric+attribute dominate the literature (PUBLISHED via search excerpts of Xavier et al. 2016 survey; full text not read). Topological (node-arc) matching is reported to cut false matches for roads (PUBLISHED, abstract-level).
- Overture's buildings matcher is simple: geometry IoU > 0.5, OSM highest priority, matched features share one GERS ID, only height documented as merged (PUBLISHED). It is a priority-override scheme, not evidence fusion.
- GERS stability is explicitly weak at splits/merges: "Splits and merges produce new identifiers", with no old-to-new mapping; changelog shows `removed` + `added` unlinked (PUBLISHED). Base theme and building_part get no stable IDs (PUBLISHED). All GERS IDs were replaced in release 2025-06-25.0 (PUBLISHED). This directly explains D1 failures (DEDUCED).
- OSM IDs: unique only per element type; deleted elements stay in history as `visible=false` (PUBLISHED). The wiki Elements page says nothing about stability of IDs for real-world objects; split/merge behaviour is not documented there (PUBLISHED absence). Treating a way id as identity is therefore unsupported (DEDUCED; BNE learned the same, per traceability D1).
- No surveyed system provides per-property lineage plus a corrections layer that survives upstream change. Overture `sources[]` is a feature-level list with `property`, `dataset`, `record_id`, `confidence` fields (PUBLISHED, example had blank `property`). W3C PROV supplies the vocabulary (Entity/Activity/Agent, wasDerivedFrom, wasRevisionOf) but not the storage design.
- Independence: shared-upstream groups from R-014 (OSM->Overture; AHN->3DBAG->Mapterhorn; GLO-30->Mapterhorn; Sentinel-2->WorldCover) must be collapsed to one vote before any corroboration count (rule from AGENTS.md 4). Uncollapsed Bayesian or Dempster combination double-counts.
- Determinism (D3) is an algebraic property: fusion must be a function of a frozen manifest, with commutative/associative combination or canonical ordering, independent of arrival order. Candidate designs and tests below.
- Nothing here was measured locally; all experiments are proposals with pre-set criteria (section 8).

## 2. Requirements and problem IDs
R-SRC (provenance, dates, CRS, accuracy, licence, lineage; measured/corroborated/inferred/procedural/unknown; missing != 0; shared-origin sources not independent; corrections layer on stable IDs). Problems: D1 (Overture vs OSM disagreement; tags lost at tile cells; bridge+tunnel changed to two bridges; Compiegne roundabout), D2 (missing grade separations: four evidence states), D3 (DSM contamination; arrival-order nondeterminism), A6 (crossing topology with provenance, kept distinct from lifecycle), C3 (Overture POI pins 10-60 m off, whole lot as one building), B1 (smoothed DEM; DSM-to-DTM interplay), D4/D5 (supply). Also invariant: output = f(frozen manifest).

## 3. Existing research and implementations
All below PUBLISHED unless noted; see section 11.
- **Matching taxonomy.** Xavier, Ariza-Lopez, Urena-Camara, ACM Computing Surveys 2016 (DOI 10.1145/2963147): survey of ~30 years of matching measures/methods with a common taxonomy (search excerpt only).
- **Geometric:** length, area, perimeter, angle, Hausdorff/Frechet (pointwise distances alone reported incomplete). **Composite:** weighted average of position, shape, direction, topology (ISPRS Annals IV-4/W4 2017 excerpt). **Assignment:** minimise total discrepancy ("map assignment problem"). **Topological:** node-arc conflation of centrelines and junctions together, MDPI IJGI 13(1):15 (2024) claims fewer false matches (abstract-level). Exact Angular Index (ISPRS XL-2/W1, 2013).
- **OSM practice.** Conflation is "a form of importing" and falls under import guidelines; tools listed: JOSM Conflation plugin, Hootenanny (powerful, hard to install), RoadMatcher (used in GeoBase Canada and TPGInc Albania imports), OSM Conflator (points only), Osmose, OpenJUMP non-rigid plugin (OSM wiki Conflation page; plugin pages not read). Overmatch matches OSM amenities to Overture using spatial index + fuzzy name matching (search snippet only; page not read).
- **Overture buildings:** IoU > 0.5 match; community above ML; OSM top; matched features share one GERS ID; non-overlapping footprints merged hierarchically; height merged between matches; geometry retained identical to source; no overlap allowed between sources (docs.overturemaps.org/guides/buildings). Transportation: OSM the only source per one presentation summary (secondary snippet; conflicts with R-014 which lists TomTom, so UNVERIFIED).
- **GERS:** 128-bit random UUID, no embedded meaning; registry holds first seen/last seen/last changed; only registered types (building, division, division_area, division_boundary, place, segment, connector) get commitments; base and building_part do not; addresses excluded for now; bridge files map source IDs to GERS IDs; third parties must run their own conflation against each release (docs.overturemaps.org/gers/, /gers/stability/).
- **OSM data model:** IDs per type, version increments per edit, deleted = `visible=false` retained in history, negative IDs only temporary in uploads (wiki Elements).
- **MapRoulette:** tasks grouped in Challenges, sourced from Overpass query or GeoJSON; OSM IDs passed to editor with feature pre-selected; guidance: task under a minute, one or two objects (OSM wiki MapRoulette/Challenges; search snippets). Review workflow of JOSM not verified.
- **Provenance:** W3C PROV-O: Entity, Activity, Agent; wasGeneratedBy, wasDerivedFrom, wasAttributedTo, wasRevisionOf, specializationOf (only first ~100k of 263k characters read).
- **Dempster-Shafer:** belief/plausibility interval; mass on whole frame = ignorance; rule needs independent sources, renormalises by 1-K and has known counterintuitive results (Zadeh example) (Wikipedia, secondary).
- **DSM to DTM:** FABDEM (Hawker et al., ERL 17:024016, 2022, DOI 10.1088/1748-9326/ac4d4f): random-forest removal of forest and buildings from Copernicus DEM; MAE 5.15 to 2.88 m in forest, 1.61 to 1.12 m in built-up; coverage 60S-80N, 1 arcsec; V1-2 fixed tile-edge discontinuities (search snippet; licence of FABDEM not checked, UNVERIFIED and not in R-014).
- **Not found/not read:** Conflator internals, JOSM review mechanics, OSM-Overture matching beyond IoU rule, any published identity scheme handling split/merge lineage for map features (insufficient evidence located; possibly exists, e.g. cadastral/INSPIRE lifecycle, UNVERIFIED).

## 4. Candidate approaches
### 4.1 Matching/conflation
M1. **Geometric overlap/proximity thresholds** (IoU, buffer, Hausdorff). Cheap, local, parallel by tile.
M2. **Attribute-augmented scoring** (name, class, height, address) with weights.
M3. **Topological/network matching** (node-arc, junction-anchored) for roads and rail.
M4. **Probabilistic record linkage** (Fellegi-Sunter style match/non-match weights, calibrated; UNVERIFIED as applied to geodata here) producing P(match) and keeping ambiguity.
M5. **ML matching** (learned classifier on pair features). Needs labelled pairs; domain shift between regions (HYPOTHESIS).
M6. **Identifier-join** (bridge files, shared OSM IDs, Wikidata IDs). Exact but only where a shared key exists.
### 4.2 Identity
I1. **Source-native key** (OSM type+id; BNE legacy key was way id).
I2. **Registry-assigned opaque ID with matcher** (GERS model; matching maintained by registry operator).
I3. **Content/geometry-derived deterministic ID** (e.g. hash of canonical geometry/anchor): reproducible, but changes with any edit (DEDUCED).
I4. **Lineage-aware IDs**: opaque ID plus explicit event log (split/merge/supersede/tombstone) so old IDs resolve; the project-side property GERS lacks (GERS publishes no mapping, PUBLISHED).
### 4.3 Property fusion and uncertainty
U1. **Priority override** (Overture style): highest-ranked source wins per feature/property; no uncertainty carried.
U2. **Bayesian/weighted fusion** with explicit error models (covariance for position; calibrated probabilities for categorical attributes). Needs independence or explicit correlation.
U3. **Dempster-Shafer** belief/plausibility with an explicit "unknown" mass. Handles ignorance naturally; rule has pathological conflict behaviour and independence requirement (PUBLISHED, Wikipedia).
U4. **Evidence-class lattice** (measured > corroborated > tagged-by-one-source > inferred > procedural > unknown) without numeric probabilities, plus numeric confidence only where calibrated. Simple and auditable; coarse (DESIGN-LEVEL HYPOTHESIS).
U5. **Keep all claims** (no fusion at store time): store per-source assertions, resolve at read time by a deterministic policy over a frozen manifest.
### 4.4 Corrections
C-A. **Patch/overlay keyed by identity**, applied at read time (OSM-like edit delta stored outside upstream).
C-B. **Fork/merge into project copy** (JOSM-style manual editing then upstream rebase).
C-C. **Upstream feedback only** (MapRoulette/OSM edit; Overture feedback): corrections live upstream; slower, benefits others, but licence/latency and no guarantee of acceptance (Overture buildings docs: fix by editing OSM, appears next release, PUBLISHED).
C-D. **Rule-based corrections** (predicates, e.g. "all gas-station canopies in lot") that re-evaluate on every release rather than pinning to an object.

## 5. Comparative evaluation
| Approach | Accuracy / quality | Complexity | Planetary scalability | Main weakness |
|---|---|---|---|---|
| M1 IoU/buffer | good for same-scale polygons; fails on offset or differently-segmented data (D1 tile splits) (DEDUCED) | low | tile-parallel; border handling needed | n:m splits, 10-60 m offsets (C3) |
| M2 +attributes | better disambiguation; attributes themselves disagree/missing | medium | parallel | weights tuned per region |
| M3 topological | fewer false matches on roads (abstract-level claim) | high | graph partition at tile edges; seams | cost; fails if one source lacks topology |
| M4 probabilistic | keeps ambiguity, calibrated | high | blocking needed; parallel | needs labelled/estimated parameters |
| M5 ML | potentially best | high | GPU/inference cost (ESTIMATE: not measured) | label scarcity, bias, opaque, licence of training data |
| M6 ID join | exact | low | trivial | only where keys exist; keys themselves unstable |
| I1 native key | free | none | trivial | splits/merges change it (OSM docs silent; DEDUCED) |
| I2 registry | consistent across consumers | high ops | proven by Overture at global scale | no split/merge mapping; external dependence; excluded types |
| I3 derived hash | reproducible, no registry | low | trivial | identity churns on edits; no continuity |
| I4 lineage events | continuity | high | event volume (ESTIMATE: proportional to edit rate) | needs a matcher anyway |
| U1 priority | deterministic | trivial | trivial | hides conflict; OSM-top rule imports OSM errors |
| U2 Bayesian | principled | high | cheap per feature | independence; calibration |
| U3 D-S | explicit ignorance | medium | cheap | independence, Zadeh pathology |
| U4 lattice | auditable | low | trivial | coarse |
| U5 keep claims | no information loss | medium-high | storage multiple (ESTIMATE) | read-time cost, policy complexity |

Licensing interaction (from R-014, DEDUCED): fused records mixing ODbL-origin and CC BY-SA/other attributes cannot be one inseparable database; per-property provenance with licence id is needed so layers can be separated. U5 (keep claims) preserves this separation best; U1/U2 collapse values and lose licence attribution unless lineage is carried.

## 6. Failure modes and limitations
- **Identity:** OSM way split/merge changes ids (DEDUCED); GERS split/merge yields new IDs, unlinked (PUBLISHED); GERS full re-ID in 2025-06-25.0 (PUBLISHED) means any correction keyed on pre-June-2025 GERS ids is orphaned unless the old-to-new mapping is used; ID reuse and tile-cell splitting (D1) breaks key-based joins; partial writes of an event log break lineage.
- **Matching:** IoU > 0.5 fails for 1:n and n:1 (a lot mapped as one building vs several), for offset POIs (C3: 10-60 m), and for tile-cut features; false merges silently combine unrelated attributes; matching 'drift' between releases changes which source is primary (Compiegne roundabout type regressions).
- **Priority override:** OSM-highest rule propagates OSM omissions (D2) with no confidence.
- **Independence:** uncollapsed shared upstream double counts (OSM in Overture; GLO-30 in Mapterhorn; AHN->3DBAG->Mapterhorn). Even "independent" sources may share a common imagery basis (HYPOTHESIS). Detection by metadata only (Overture `sources[]` dataset field, Mapterhorn attribution.json) is incomplete; undeclared copying (e.g. OSM imports from a national dataset) needs statistical tests: exact-duplicate geometry/coordinate rounding, shared rare errors/typos, identical vertex sequences (HYPOTHESIS).
- **Missing data:** absent tag != false; absence in a source with limited coverage is not evidence of absence. 0 or NaN fill in DEM voids or heights corrupts fusion (D3). Need explicit `unknown` with coverage mask per source.
- **Uncertainty:** published accuracy is often a global RMSE (e.g. FABDEM MAE figures are land-cover-level means, not per-pixel error); covariance rarely published; D-S conflict renormalisation can invert intuition; confidence fields in sources (Overture `confidence`) are not calibrated across datasets (UNVERIFIED).
- **DSM-to-DTM:** GLO-30 is a surface model; ML correction (FABDEM) reduces but does not eliminate error (forest MAE still 2.88 m, PUBLISHED); errors are spatially correlated and land-cover dependent, so naive per-pixel Gaussian assumptions understate error (DEDUCED); correcting using OSM/Overture building footprints makes DTM depend on the footprint source (shared-upstream and ordering hazards); where lidar DTM exists, blending at coverage seams makes output depend on which tiles arrived (D3).
- **Corrections layer:** patch applied to a changed upstream object may be stale, conflict, or duplicate an upstream fix; object-pinned corrections orphan on identity change; rule-based corrections are broader but can overfire. Unmerged OSM edits vs a corrections layer can diverge; licence of correction content must be set separately.
- **Ordering:** non-associative combination (iterative Bayesian updates with approximations, Dempster with renormalisation applied pairwise, greedy matching, floating-point sums in different order) gives arrival-order dependence (DEDUCED).

## 7. Cross-system dependencies
- WS14/R-014: per-feature `source_id`, `licence_id`; shared-upstream groups (collapse table in R-014 s5.3) must be machine-readable input to the independence logic; ODbL layer separability.
- WS03/04 (transportation/topology): A6 crossing classification and lifecycle classification are separate fields; conflation of rail/road networks overlaps with M3.
- WS06/08/16 (terrain, packaging): DSM-to-DTM and lidar seams; frozen manifests; cache keys must include manifest hash.
- WS09/10 (buildings/POI): C3 pin offsets and lot-vs-building problem; building matching n:m.
- Ownership conflict risk: identity registry, corrections layer and manifest each claim to be "the authoritative" record of what a feature is; exactly one must own identity (invariant-first rule), others reference it.
- R-001a/b/R-003 reports deliberately not read; no cross-check performed.

## 8. Recommended experiments and acceptance criteria (set before running; all local/offline once data approved)
E1. **OSM version-pair replay.** Take pairs of OSM history snapshots (small regions, incl. a roundabout edit like Compiegne, ways split/merged). For each, run candidate identity schemes (I1, I3, I4 with M1/M2 matcher) and compare to manually labelled ground-truth continuity for >= 200 features per class (road, building, rail). Accept if: continuity recall >= 0.95 and false-continuity (wrong merge) <= 0.01 on buildings; roads >= 0.90/0.02; ties reported as ambiguous rather than forced; any scheme below threshold is rejected, thresholds not relaxed post hoc. Risk: label cost; labelling by two reviewers, agreement kappa reported.
E2. **GERS churn measurement.** On two consecutive Overture releases for 2-3 sample tiles, count added/removed/unchanged IDs and match removed/added pairs with M1 to estimate share of splits/merges (requires approved small extract; size estimate first). Accept as informational: report churn %, no pass/fail; used to size lineage-event volume.
E3. **Synthetic corrupted sources.** Generate a ground-truth feature set, derive 3 sources with known noise (positional offset incl. 10-60 m outliers, tile-cut splitting, attribute drop, rounding), one a verbatim copy of another with extra noise. Accept if: (a) matcher F1 >= 0.95 at <= 20 m noise, report F1 curve to 60 m; (b) fusion output error is not better than the best independent source when a copy is counted as a second vote (detects double counting): independence test flags the copy with recall >= 0.95, false alarm <= 0.05; (c) missing values never appear as 0 in output (zero violations); (d) deliberately invalid fixtures (swapped CRS, dropped minus signs per D5) are rejected by input checks (100%).
E4. **Order-independence.** For the same manifest, run fusion over >= 50 random permutations/partitions of source arrival and tile processing order. Accept if outputs are bit-identical (or identical after documented canonical rounding) in 100% of runs, including late-lidar-arrival scenario. Fail-first: demonstrate an order-dependent baseline (greedy pairwise merge) fails, to prove the test can detect.
E5. **Uncertainty method comparison (U1-U4).** On E3 data plus a real small site with surveyed reference (to be chosen; site and ground truth UNVERIFIED), compare calibration: for stated 90% intervals, empirical coverage in [0.85, 0.95]; Brier score for categorical attributes; D-S vs Bayes with injected correlated sources. Accept the method only if calibration holds with correlated copies present and the independence collapse enabled.
E6. **Corrections persistence.** Create 50 corrections on release N (e.g. tag fix, geometry nudge, delete), apply to release N+1 with real upstream changes. Accept if: >= 95% re-attach correctly or are flagged `needs-review`; 0 silent mis-attachments (audited); every conflict is recorded not auto-resolved (D1 criterion); a correction orphaned by identity change is reported.
E7. **DSM-to-DTM.** Compare GLO-30, FABDEM-style corrected, and lidar DTM over sites with lidar (needs approved data, FABDEM licence check first). Accept if error stats by land cover reported with spatial autocorrelation (variogram range) and seam-blend output is arrival-independent (E4 criteria).
E8. **Rail/road crossing evidence states (A6/D2).** On a labelled set, each crossing carries one of tagged / corroborated / inferred / unknown; corroborated requires >= 2 independent source groups; report precision/recall per state; lifecycle class tested independently. Accept: precision of `corroborated` >= 0.98 on labelled set; `unknown` never rendered as at-grade.

## 9. Recommendations supported by evidence
(No architecture chosen; these are findings.)
- Evidence supports: do not use OSM element ids or GERS ids as sole identity because both are documented (OSM silent; GERS explicit) not to preserve continuity through split/merge. A project identity design will need its own continuity record or matching step (DEDUCED).
- Evidence supports separating three concerns that Overture's docs conflate: (1) identity continuity, (2) property-level source lineage, (3) fusion policy. (DEDUCED from docs structure.)
- Evidence supports carrying per-property source id, dataset group and licence id; Overture's `sources[]` is feature-level in the example read (PUBLISHED), so per-property lineage must be verified or built.
- Evidence supports counting independence by shared-upstream group, not by dataset (AGENTS.md rule 4; R-014 s5.3).
- Evidence supports an explicit `unknown` state distinct from false/zero; D-S and the evidence lattice both give a representation, but neither has been tested here.
- Insufficient evidence to pick among M1-M5 or U1-U5; E1, E3, E5 are the discriminating experiments.
- Insufficient evidence on JOSM review workflow, Overture feedback channel, and any published split/merge lineage scheme.

## 10. Unresolved questions
1. Does OSM documentation or community practice recommend any persistent identifier beyond type+id (e.g. split-way ID retention rules in editors)? Not found.
2. Does GERS registry changed-property history allow reconstruction of split/merge links? Page says re-matching needed.
3. Is Overture `sources[]` per-property in released data (property path populated)? Example blank.
4. FABDEM licence (likely restricts commercial use, UNVERIFIED) and whether a project-made DSM-to-DTM is required instead.
5. How are correlation structures between source errors estimated at planetary scale?
6. Legal: corrections content licence, and whether fused attribute values from ODbL and non-ODbL sources constitute one Derivative Database (R-014 open point).
7. What labelled ground truth exists for rail/road grade separation?
8. Handling of Overture transportation sources: snippet says OSM-only, R-014 lists TomTom; needs primary check.

## 11. Primary-source references (accessed 2026-12-03 via summarising fetch/search; licences of source pages not individually checked)
- Overture GERS overview https://docs.overturemaps.org/gers/ ; GERS stability https://docs.overturemaps.org/gers/stability/ ; buildings guide https://docs.overturemaps.org/guides/buildings ; infrastructure schema https://docs.overturemaps.org/schema/reference/base/infrastructure/ (all Overture documentation, licence unstated on pages read)
- OSM wiki Elements https://wiki.openstreetmap.org/wiki/Elements ; Conflation https://wiki.openstreetmap.org/wiki/Conflation ; MapRoulette/Challenges https://wiki.openstreetmap.org/wiki/MapRoulette/Challenges (snippet only); Overmatch https://wiki.openstreetmap.org/wiki/Overmatch (snippet only). OSM wiki text CC BY-SA 2.0.
- W3C PROV-O https://www.w3.org/TR/prov-o/ (partial read; W3C document licence)
- Dempster-Shafer theory https://en.wikipedia.org/wiki/Dempster%E2%80%93Shafer_theory (secondary, CC BY-SA)
- Xavier, Ariza-Lopez, Urena-Camara, "A survey of measures and methods for matching geospatial vector datasets", ACM Computing Surveys 2016, DOI 10.1145/2963147 (excerpt via search only)
- "Towards Topological Geospatial Conflation: An Optimized Node-Arc Conflation Model for Road Networks", ISPRS Int. J. Geo-Inf. 13(1):15, 2024, https://mdpi.com/2220-9964/13/1/15 (abstract-level, via search)
- Exact Angular Index, ISPRS Archives XL-2/W1, 2013, https://isprs-archives.copernicus.org/articles/XL-2-W1/87/2013/ (abstract-level); multi-measure weighted conflation ISPRS Annals IV-4/W4, 2017, https://isprs-annals.copernicus.org/articles/IV-4-W4/3/2017/isprs-annals-IV-4-W4-3-2017.pdf (abstract-level)
- Hawker et al., "A 30 m global map of elevation with forests and buildings removed", Environ. Res. Lett. 17:024016, 2022, https://iopscience.iop.org/article/10.1088/1748-9326/ac4d4f (figures via search snippet; author order differs across listings)
- Project docs: datasets/source_catalog.yaml, research/reports/R-014-licensing.md, requirements/traceability.md rows D1-D5, A6, B1, C3.
- Failed: OSM wiki page "Elements_Should_be_Separate_from_Objects" (404). Not read: JOSM Conflation plugin page, Hootenanny, RoadMatcher docs, OSM Import Guidelines.
