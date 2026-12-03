# RESEARCH REPORT: Street-level detail, buildings/facades, vegetation, materials (WS09-WS12)

- Task: R-027   Workstream: WS09, WS10, WS11, WS12   Author model: claude-sonnet-5-5 (Sonnet)   Date: 2026-12-03
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION
- Method note: DESK SYNTHESIS OF REPO REPORTS ONLY. No web fetch, no download, no install, no local measurement was done. "PUBLISHED" below means "published
  per the cited repo report, which itself opened or searched the source"; I did not re-verify. Anything from my general knowledge is marked
  UNVERIFIED-BACKGROUND and carries no weight. No matrix issue is marked VERIFIED (all traceability statuses are UNVERIFIED).
- Inputs read: AGENTS.md, REPORT_TEMPLATE, traceability.md (C1-C5, A10, B6, B8, D1, D4, D5, F3, F6, F7 entries, plus the A-F index), R-023 (headings, 5.1 coverage map),
  R-025 (sections 2, 6.4, 8, 9), R-002, R-021, R-021b, R-019-interop-catalog (headings), R-003 (lane/marking lines), R-001e (ownership lines), datasets/source_catalog.yaml (licence fields).
  NOT read in full: R-001a/b/c, R-003b, R-019b, R-014/R-014b. Claims from them are only as relayed by R-023/R-025.

## 1. Executive summary
1. Evidence base for WS09-12 in this repo is thin: R-023 5.1 records C2, C5, B8 as "no research", C4 and A10 as secondary/none, C1/C3 as secondary. This report is the first dedicated pass and is itself desk-only. (DEDUCED)
2. Buildings are the best-covered topic: LoD1/LoD2 from footprint + airborne lidar is established in PUBLISHED open pipelines (3DBAG, roofer, City3D, 3dfier). No verified open national dataset supplies LoD3 facade detail (R-021, R-025 6.5). Outside lidar-covered regions, only footprints + heights (OSM/Overture/ML) are available, with unmeasured height error.
3. Street-level furniture, curbs, markings, signs: global sources are OSM tags (sparse, uneven) and crowd street imagery (Mapillary/KartaView, CC BY-SA, share-alike reading UNCLEAR per R-014 as relayed). Geometry (curb height, marking width) is mostly NOT identifiable from OSM or aerial imagery. Generated detail is plausible-not-true unless labelled as such.
4. Vegetation: land cover (ESA WorldCover CC BY 4.0) gives class, not individual trees or species; canopy height needs lidar or a model-derived product whose licence/accuracy is not in the catalog (INSUFFICIENT EVIDENCE). OSM tree tags are sparse. Individual-tree placement is therefore statistical/procedural outside lidar areas.
5. Materials: physical surface class (asphalt, gravel, grass...) and appearance (colour, texture) are separable (R-019b via R-025). Classification from imagery yields labels; copying pixels inherits imagery licence (R-025 6.4). A10 and B8 have no research at all.
6. Composition with a single geometry-ownership rule: every topic below produces either (a) a property attached to a surface owned by someone else (material, marking, curb-face attribute), (b) a part of an owned object (building part), or (c) an instance placed on an owned surface (tree, lamp, sign). Which of these a given feature is must be decided per feature class; this report lists the candidates, it does not decide. (HYPOTHESIS consistent with R-001e's ownership/interface-contract framing)
7. Biggest unowned overlaps: building footprint vs road/sidewalk (C1 #505 FrontageCoverage), tree vs road/building/terrain-hole (B6, F7), sidewalk/curb vs road surface (A7 curb slabs), material continuity across ownership boundaries (A10).
8. 9 experiments proposed (section 8), all CPU-only, no download, <2 GB; none run; each needs methodology review first.
9. No representation, format, DB, language or renderer is selected.

## 2. Requirements and problem IDs
Matrix IDs touched (all UNVERIFIED; none marked VERIFIED here):
| Topic | Primary IDs | Secondary IDs |
|---|---|---|
| Street-level (WS09) | C4 (lighting, signs, furniture), A7 (junction kerb slabs, lane count/width), C5 (parked cars/traffic: dynamic layer, out of scope except boundary) | A2 (deck-end lips), A9 (parapets), A10 (surface type), D4, F3 (DDS textures for signs), F6 (lights/LOD) |
| Buildings (WS10) | C1 (roofs, courtyards, parts), C2 (windows/facades/night lights), C3 (canopies, gas stations, industrial) | D1 (Overture vs OSM), D5, A3 (portals meeting buildings), F6 |
| Vegetation (WS11) | B6 (terrain trees, floating objects), B7 (snow/weather rules) | F1 (forest/collision rebuild race), F7 (Forest local space, castRayStatic hits tree), D3 (DSM includes trees), B1 |
| Materials (WS12) | A10 (gravel/dirt roads), B8 (generated ground), C2 (material one-per-sheet) | F3 (texture cooker), D4, D5, E1/E6 (library cost via R-025) |
Invariants (from AGENTS/R-025 2): one authoritative owner per datum; reproducible output from frozen inputs + library versions; no unlabelled number; per-feature source/licence ID travels with the distributed form. Draft acceptances from the matrix (e.g. C1 "no overlap with owned road surfaces; height uncertainty recorded") are inherited as drafts, not endorsed.

## 3. Existing research and implementations
Sources are those already in the repo; "R-nnn says" means relayed, not re-verified.

### 3.1 Buildings (WS10)
- Footprint+lidar LoD1/LoD2: 3DBAG (methodology arXiv 2201.01191, opened abstract per R-021b; CC BY 4.0 per catalog, dataset licence page not read directly); roofer (LoD1.2/1.3/2.2 from point cloud + roofprint; repo moved to 3DBAG org per R-021); City3D (arXiv 2201.10276; GPL per R-021b licence note); 3dfier (R-021). PUBLISHED.
- National LoD2: swissBUILDINGS3D 3.0 beta (roof shapes, overhangs, +-30-50 cm; LoD2 omits dormers/annexes, R-021); NYC 3D model (LOD1/1.5 mostly, licence not found in R-021). LoD3 detail: none verified open (R-021, R-025 6.5). PUBLISHED.
- Global footprints: Overture buildings (ODbL; embeds OSM, Microsoft ML ODbL, Google Open Buildings CC BY 4.0, Esri CC BY 4.0, municipal; matching IoU > 0.5, OSM top priority, height merged, `building_part` only from OSM; splits/merges give new GERS IDs, R-002/R-021b). A 2026 comparison of global building products (arXiv 2607.19766, abstract only per R-021b) reports worse accuracy in dense urban and Africa/Asia. PUBLISHED (abstract-level).
- Building3D benchmark (CC BY-NC-SA, R-021): NC; not usable as data for distributed products (DEDUCED: conservative).
- Procedural: Parish and Mueller 2001 (SEARCH-ONLY via R-021b). Reference only. BNE's own roof/skeleton/parts work is BNE-reported (traceability C1) and not independent evidence.
### 3.2 Street level (WS09)
- OSM tags for lanes/width/kerb/sidewalk/crossing/street_lamp/traffic_sign (tag names UNVERIFIED-BACKGROUND; R-003 verified only the `lanes` tag semantics: "minimum", ways split where lanes change).
- OpenDRIVE/Lanelet2/IFC 4.3 carry lane/marking/surface semantics (R-003, R-019b as relayed). Marking/sign geometry in these is parametric. PUBLISHED per R-003.
- Mapillary / KartaView: CC BY-SA 4.0 imagery (catalog); derived map data may carry other terms. Whether CV extraction is an "adaptation" is UNCLEAR (R-014 via R-025 6.4). No CV-detection accuracy study was read in this repo. INSUFFICIENT EVIDENCE for sign/marking extraction quality. BNE-reported: NYC rooftop tank detector P 0.95 / R 0.73 (C3), scope-limited.
### 3.3 Vegetation (WS11)
- ESA WorldCover 2020/2021 (CC BY 4.0, catalog); embedded in Overture base. NLCD (US; licence UNVERIFIED, public domain expected); Sentinel-2/Landsat (catalog). Lidar DSM/DTM (3DEP, AHN, IGN LiDAR HD, swisstopo): can give canopy height model as DSM minus DTM where both exist (DEDUCED); AHN licence record open question (catalog).
- FABDEM (R-002/R-021b; NC licence per R-021b note): ML removal of forest/buildings from GLO-30; forest MAE 2.88 m after correction (PUBLISHED); shows that vegetation is a dominant DSM error source (D3) and that terrain and building/forest footprints are coupled (circular-dependency risk noted by R-021b).
- No species/height product, tree-detection method or licensing read in this repo. INSUFFICIENT EVIDENCE for species. (Candidates exist in the literature, e.g. global canopy-height products and individual-tree detection from lidar; not opened here, UNVERIFIED-BACKGROUND, no claim made.)
### 3.4 Materials (WS12)
- R-025: T2.5 tier concept: per-surface material references (library ID + version + parameters), shared library, no per-place baked pixels; size model all ESTIMATE. R-019b (as relayed): physical material class separate from appearance; source-quality textures with colour-space metadata and per-element licence. glTF/3D Tiles/I3S catalog in R-019.
- No PBR library licence study, no ground-material-from-imagery study in repo. Third-party CC0/CC-BY material packs "widely used" is HYPOTHESIS (R-025 6.4).

## 4. Candidate approaches
Candidates only. Four cross-cutting source-strategy options per feature class; none selected.
- S1 Tag/footprint-driven procedural: derive geometry from OSM/Overture attributes (height, levels, roof:shape, material, lanes, kerb) with rules; deterministic; plausible-not-true where tags are absent.
- S2 Sensor-derived (lidar/DSM/imagery inference): LoD2 roofs via roofer/City3D class methods; canopy via DSM-DTM; classification via CV. Accurate where data exist and licence allows; coverage patchy.
- S3 Authoritative regional datasets (3DBAG, swissBUILDINGS3D, BD TOPO, municipal): highest quality where present; licence per dataset; regional adapters.
- S4 Hybrid per-property: each property of a feature takes the best available source with provenance (R-002 R-SRC: measured/corroborated/inferred/procedural/unknown; missing != 0).
Per-topic mapping of candidates:
| Topic | Candidate approaches (genuinely different) |
|---|---|
| Footprint/height | (a) single winning footprint source with priority (Overture-style); (b) multi-source with uncertainty retained and height merge by property; (c) lidar-derived roofprint where lidar exists |
| Roof | (a) tag-driven parametric roof (shape tags); (b) lidar plane fitting (roofer/City3D class); (c) outline-only flat/heightfield fallback |
| Building parts / courtyards | (a) OSM `building_part` hierarchy (only source for Overture parts); (b) decomposition from lidar height discontinuities; (c) single solid with no parts |
| Facade | (a) parameter model (storeys, bay width, window ratio, material) plus library; (b) imagery-derived facade parameters (CV); (c) none/generic. T2.5-compatible only for (a) and label-only (b) |
| Entrances | (a) OSM `entrance` nodes and address points snapped to footprints; (b) inferred from facing street/sidewalk; (c) omitted |
| Street surfaces (curb, sidewalk, markings) | (a) as properties on the road-owned surface; (b) as separate owned sub-surfaces with explicit interfaces to road and building; (c) as normal/decal-like attributes with no geometry (representation-agnostic: a modelling option, not a format choice) |
| Furniture/signs/lamps | (a) instances (prototype + transform + parameters) from OSM nodes; (b) from CV detections on street imagery (share-alike risk); (c) rule-generated spacing (BNE-reported lamp spacing per state, C4) |
| Trees | (a) lidar individual-tree detection; (b) OSM tree nodes/rows + land-cover-driven stochastic placement; (c) land-cover class only (no individual geometry) |
| Surface material | (a) class from OSM `surface`/landuse/landcover + rules; (b) class from imagery CV (label only); (c) imagery-sampled colour tint (few bytes, still imagery-derived per R-025 2.1/6.4) |

## 5. Comparative evaluation
Qualitative only; no numbers measured. Ratings are DEDUCED from cited repo content unless stated.
| Topic | Accuracy where inputs exist | Coverage (global) | Complexity | Licence posture (conservative; not legal advice) | Scalability |
|---|---|---|---|---|---|
| LoD2 from lidar+footprint | PUBLISHED: LoD2 national sets +-30-50 cm (swiss); roofer/City3D validation per tile is an open experiment (R-021 exp.2) | Lidar-limited; patchy | Medium; third-party tools GPL (City3D) vs permissive status of roofer UNVERIFIED here | Lidar mostly public/open but terms vary (catalog); tools' licences must be checked per tool (R-014) | Per-tile parallel (DEDUCED) |
| Tag/procedural buildings | Plausible-not-true; height from tag/ML with unmeasured error | Best (footprints global) | Low-medium | OSM-derived layer is ODbL: keep separable (R-025 6.4) | Cheap |
| Street furniture from OSM | Positional accuracy depends on mapper; coverage uneven (UNVERIFIED-BACKGROUND) | Sparse | Low | ODbL | Cheap |
| Street furniture/markings from street imagery CV | UNKNOWN (no evidence read) | Where imagery exists | High | CC BY-SA share-alike; derived-label status UNCLEAR: treat as BLOCKED pending review | Heavy compute |
| Canopy from lidar | Good where lidar exists (DEDUCED); DTM/DSM date mismatches possible | Lidar-limited | Medium | Per-dataset | Medium |
| Land cover (WorldCover) | Class level, 10 m grid (UNVERIFIED-BACKGROUND resolution) | Global | Low | CC BY 4.0 (catalog) | Cheap |
| Stochastic trees | Statistically plausible, individually wrong | Global | Low | Clean if parameters are author-made | Cheap |
| Material class from tags | Sparse `surface` tags; defaults needed | Sparse | Low | ODbL | Cheap |
| Material class from imagery | UNKNOWN | Imagery-limited | High | Imagery-licence dependent; EOX NC-SA, NAIP/NLCD UNCLEAR (R-023/R-025) | Heavy |
| Library PBR materials | Appearance only, not place-true | n/a | Medium | Per-asset licence verification | Fixed cost + references (R-025) |
Resources and sizes: all ESTIMATE-level in R-025/R-017, which R-025 2.2 shows to be weakly anchored; not reused here as design inputs.

## 6. Failure modes and limitations
### 6.1 Street level
- Curb height, sidewalk width, marking pattern, sign face are NOT identifiable from OSM (usually absent) or nadir imagery at typical GSD; vertical offsets of a few cm are invisible to DSM at metre resolution. (DEDUCED; SPECULATION on lidar: dense airborne lidar may resolve curb lines in some regions, untested.) Consequence: generated values are defaults and must carry `procedural`/`unknown` provenance, never "measured".
- Lane count/width is OPEN in BNE's own matrix (A7); OSM `lanes` is a minimum, tapers need explicit transition (R-003).
- CV on street imagery: uneven coverage, GPS error of the imagery, occlusion by parked vehicles and trees, time-staleness; faces/licence plates (GDPR unresearched, R-014 Q7); share-alike licence.
- Positional offset of OSM nodes vs road centrelines yields lamps/signs in the carriageway (D1/C3 class of offset: 10-60 m for Overture gas-station pins, BNE-reported).
- Engine constraints (F3, F6) belong to adapters; canonical data must stay engine-neutral (C4 draft prevention, HYPOTHESIS).
### 6.2 Buildings
- Footprint disagreement and matching: IoU > 0.5 fails for 1:n / n:1, tile cuts; false merges silently merge attributes; GERS IDs change on split/merge (R-002).
- Height: tag vs ML vs lidar disagreement; storeys*height assumption; no shadow timestamp for imagery-derived height (MSFS note SEARCH-ONLY).
- Roof: LoD2 pipelines omit dormers/annexes; skeleton roofs from sparse tags are plausible only; courtyards and parts need a valid hierarchy (C1).
- Exclusion rules hide data: 3DBAG drops underground and overlapping buildings (R-021), conflicting with underground needs (A3/A4 interplay).
- Facades: no verified open global source; imagery-derived facade colours are imagery-licence questions (R-025 6.4).
- Entrances: sources sparse; identifiability from aerial imagery is nil (DEDUCED); accessible only with tags, address points or street imagery.
- Building-on-road/sidewalk overlap (#505) arises when independent layers each assert geometry (C1 DEDUCED).
### 6.3 Vegetation
- DSM includes canopy: DSM-based terrain is biased high under trees (D3; FABDEM forest MAE 2.88 m PUBLISHED). Tree detection errors feed back into terrain correction and vice versa (circularity).
- Seasonal/leaf-off lidar, point-density variation, merged crowns, hedges vs trees, tall shrubs vs low trees, vineyards/orchards (regular rows) mis-typed.
- Species: not identifiable from lidar alone with confidence (SPECULATION, no source read); needs imagery spectral data + training labels with unresolved licences.
- Land-cover products have class confusion (shrub/grass/crop) and date mismatch with other sources.
- Floating/embedded trees from terrain mismatch (B6) and engine collision limits (F1, F7) are consumer constraints.
### 6.4 Materials
- Appearance vs physical class conflated in legacy (one material per sheet, C2); needs separation (R-019b via R-025).
- Imagery-derived material labels are probabilistic; shadows, wetness, seasonal cover alter classification; resolution limits at kerb/sidewalk scale.
- Procedural materials must be bit-deterministic across platforms to satisfy E2; float variants vary (R-025 E4 is the pre-registered test).
- Library licence provenance per asset; attribution must travel with distributed copies (R-025 6.4).
- Seams at ownership boundaries: material continuity across tile/owner interface (E4-type seam).
- Dirt/gravel (A10) and generated ground (B8): no source-based approach evaluated; INSUFFICIENT EVIDENCE.

## 7. Cross-system dependencies and ownership composition
Frame: one authoritative owner per datum (AGENTS invariant; R-001e contract with a single snapshot committer, HYPOTHESIS). Proposed classification of each feature class by relation to ownership (candidate, undecided):
| Feature | Relation | Owner candidate | Interface it must declare | Conflict if undecided |
|---|---|---|---|---|
| Road surface material, markings | attribute on owned surface | transportation (WS04/ R-003) | which surface/lane it decorates | marking drifts when road geometry is revised (stale version, E3) |
| Curb, sidewalk | either sub-surface of road or its own owned object | UNDECIDED (A7 junction kerb slabs) | curb line shared with road edge and building frontage | gap/overlap between road, sidewalk, building (C1 #505) |
| Building footprint/shell | owned object | buildings (WS10) | footprint edge vs sidewalk/road, ground contact vs terrain, portal contacts (A3) | building on road; floating or buried base |
| Building part (OSM `building_part`) | part of building owner | buildings | parent-child relation and union with parent | double-counted volumes |
| Entrance | attribute/opening of building | buildings | which street/sidewalk element it faces | entrance onto owned wall or road lane |
| Facade/windows/material | attribute set on building surface | buildings with library reference | surface ID and library version | version skew (R-025 E3) |
| Tree instance | placed on terrain/land-cover; excluded from roads, buildings, terrain holes | vegetation or "placement layer" (UNDECIDED) | exclusion zones from owners of road/building/water | floating/embedded trees (B6), trees in tunnels portals (A3) |
| Forest/land cover | area attribute | vegetation/terrain | boundary with water, buildings | double land-use polygons |
| Lamp/sign/furniture | instance on owned surface | street furniture (WS09) | host surface (road/sidewalk) and offset | lamp inside carriageway, sign behind wall |
| Ground material | attribute of terrain/surface | per host owner | continuity across owners | visible material seams at boundaries |
| Parked cars/traffic (C5) | dynamic, outside persistent geometry | consumer layer | none | mixing traffic state into persistent data |
Dependencies on other workstreams: WS04/WS06 (roads, terrain) for host surfaces and DTM; WS03/WS02 conflation (R-002 IDs, provenance); WS14 licensing (ML/CV outputs, imagery licences); WS13 (dynamic content); WS17/R-016 determinism; WS19 adapters (F3, F6, F7); R-025 (library as separate dependency with its own versioning).
Observation (DEDUCED): sidewalks/curbs and building frontage are the weakest-owned items in the matrix; R-023 5.1 lists A7 junction/roundabout surface model as an open question (R-003 Q4).

## 8. Recommended experiments and acceptance criteria
All are PROPOSALS; none run. Each needs methodology review, then coordinator approval. CPU-only, own code, stdlib/existing local tools only, no download/install, working data < 2 GB, `nice`, one timing benchmark at a time, tool versions + seeds + input hashes recorded. Thresholds below are pre-registered PROPOSED values with no empirical support; reviewers may change them before any run.
| ID | Topic | Experiment | Data | Pre-set acceptance / output |
|---|---|---|---|---|
| X1 | Buildings/ownership | Overlap-detection harness on synthetic blocks: building footprints, road polygons, sidewalks with injected overlaps (building-on-road, sidewalk gap, partial overlap). Compare "independent layers" vs "single owner with declared interface" rule | Own synthetic generator | Pass: rule detects 100% of injected faults; independent-layer baseline demonstrably misses at least one class (fail-first). Output: detection table per fault class. Addresses C1 #505 |
| X2 | Buildings/height | Height-source disagreement model: synthetic building set with known truth; three simulated sources (tag, ML, lidar) with parametrised error; compare merge rules (priority, inverse-variance, keep-all with uncertainty). Error parameters are INPUTS, not claims | Synthetic | Report RMSE of each merge rule over 3 seeds; deliberately invalid case (correlated sources treated as independent) must be flagged. Output feeds R-002 independence rule. No real-world accuracy claim |
| X3 | Buildings/parts | Part-hierarchy validity checks on synthetic building + parts (courtyard, overlap, gap, duplicated parent volume) | Synthetic | Pass: validator flags all injected invalid cases; no false alarms on 20 valid fixtures |
| X4 | Street | Curb/sidewalk/lane interface checker on synthetic cross-sections (lane taper, curb height step at junction, crossing), property-based tests | Synthetic | Pass: checker flags 100% of injected gaps/steps > tolerance T (T pre-set per review); lane-count conservation (INV-T4 in R-003) holds. Does not test real-world identifiability |
| X5 | Street/identifiability | Resolution-vs-detectability simulation: render synthetic curb steps (h = 5-20 cm), markings (width 10-30 cm) at DSM/imagery GSDs 0.1-10 m with noise, test a simple detector | Synthetic raster | Output: detectability vs GSD/noise curves. Label: simulation bounds, not real imagery; supports/refutes the DEDUCED claim in 6.1 for idealised cases only |
| X6 | Vegetation | Canopy-height-model sensitivity: synthetic terrain+trees+buildings DSM/DTM with controlled DTM error and misregistration; test tree-top detection by local maxima; measure miss/duplicate rates vs point density, crown overlap | Synthetic point sets | Output: recall/precision curves with CI; prerequisite: real-data calibration needs separate authorisation (a small already-local lidar tile may exist: read-only check first; if absent, synthetic only) |
| X7 | Vegetation/ownership | Tree-placement exclusion test: stochastic placement on a synthetic city with road/building/water/hole exclusion zones, deterministic seeds | Synthetic | Pass: 0 trees in exclusion zones over 1000 seeds; byte-identical placement across 3 runs/threads (E2) |
| X8 | Materials | Material-continuity at boundaries: two owners assign materials to adjoining surfaces, with and without a declared shared-boundary rule; check seam artefacts via a CPU raster of material IDs | Synthetic | Pass: with rule, 0 unresolved boundary pixels; without rule, seams demonstrably occur (fail-first). Complements R-025 E3 |
| X9 | Licence/provenance | Provenance-propagation test: synthetic features carrying per-property source/licence IDs through merge, simplify, instancing; verify an ODbL-derived property can be separated and that CC BY attribution travels | Synthetic | Pass: 100% of features reconstruct their licence set; injected loss (dropped attribution, merged properties of different licences) is detected. Non-advice: tests mechanism only |
Not proposed (would need data/approval): real-imagery CV accuracy, real-footprint matching (R-002 E-series, R-021 exp.2 roofer on Swiss tile), real lidar canopy, material classifier. These remain listed for a later authorised phase.

## 9. Recommendations supported by evidence
- INSUFFICIENT EVIDENCE to choose a source strategy per feature class for street furniture, markings, facades, tree species, ground materials. (No measured accuracy for any candidate.)
- Supported (DEDUCED from cited work): LoD1/LoD2 building geometry from footprint+lidar is established where lidar and licence permit; a hybrid per-property approach with provenance (S4) is needed because no source covers all properties globally.
- Supported (DEDUCED): sidewalk/curb/road/building-frontage and tree/host-surface overlaps are ownership problems, not geometry problems; an explicit interface declaration per pair is a precondition for any acceptance test (aligns with R-001e hypothesis, not yet validated by experiment).
- Supported (R-025/R-014): physical material class and appearance should not be conflated; imagery-derived pixels and (until reviewed) share-alike-derived labels should be treated as blocked from distribution; OSM-derived attributes stay separable.
- Not supported: any claim that facade detail, curb height or marking geometry can be recovered globally from OSM or aerial imagery; any species inference; any numeric size/cost for T2.5 detail.
- Recommend that generated (plausible-not-true) detail be labelled `procedural` in provenance so validators and users can distinguish it (HYPOTHESIS, consistent with R-002 R-SRC).

## 10. Unresolved questions
1. Are sidewalks/curbs separate owned objects or road sub-surfaces? (A7, C1; R-003 Q4)
2. Is a tree an instance on terrain or an owned object? Who owns exclusion zones? (B6, F7)
3. What error does Overture/OSM/ML building height have against lidar, by region? (no measurement in repo)
4. Does extracting labels (not pixels) from CC BY-SA street imagery trigger share-alike? (R-014 open; blocking)
5. Which canopy-height and tree-inventory products exist, with what licence and accuracy? (not researched)
6. Which lidar-capable regions are likely to resolve curb lines, and is that licence-clean? (SPECULATION)
7. How many distinct materials/prototypes are needed for perceptual quality (R-025 E5)?
8. GDPR/personal data in street-level imagery (R-014 Q7).
9. What precision targets define "acceptable" plausible-not-true detail (R-025 U-06)?
10. B7 snow/weather: no observation-source research; outside this report beyond noting tree/surface interaction.
11. R-001a/b/c, R-003b, R-019b, R-014/R-014b were not read in full; findings there may refine or contradict items above.

## 11. Primary-source references
No new sources were opened for this report. Access dates are those of the cited repo report (all 2026-11/12); licences as recorded there.
- Repo: AGENTS.md; research/templates/REPORT_TEMPLATE.md; requirements/traceability.md (C1-C5, A7, A10, B6, B8, D1, D4, D5, F3, F6, F7); research/reports/R-002-conflation.md; R-003-transportation.md; R-001e-hybrid-authority.md; R-021-existing-systems.md; R-021b-academic-followup.md; R-019-interop-catalog.md; R-023-wave1-synthesis.md; R-025-t25-tier.md; datasets/source_catalog.yaml.
- Via R-021/R-021b (not re-opened): 3DBAG https://docs.3dbag.nl/en/ (CC BY 4.0 per catalog); arXiv 2201.01191; roofer https://github.com/3DBAG/roofer; City3D arXiv 2201.10276 / DOI 10.3390/rs14092254 (GPL per R-021b); 3dfier https://github.com/tudelft3d/3dfier; swissBUILDINGS3D https://www.swisstopo.admin.ch/en/landscape-model-swissbuildings3d-3-0-beta; Building3D arXiv 2307.11914 (CC BY-NC-SA); Overture buildings guide https://docs.overturemaps.org/guides/buildings (ODbL); arXiv 2607.19766 (abstract only); FABDEM DOI 10.1088/1748-9326/ac4d4f (NC per R-021b); Parish and Mueller SIGGRAPH 2001 (SEARCH-ONLY).
- Via catalog (licence per catalog entry, not re-verified): ESA WorldCover (CC BY 4.0); NLCD (UNVERIFIED); Mapillary and KartaView (CC BY-SA 4.0); OSM (ODbL); USGS 3DEP, AHN, IGN LiDAR HD, swisstopo (see catalog).
- UNVERIFIED-BACKGROUND (no weight): OSM tag names beyond `lanes`/`building_part`; dense lidar curb resolvability; WorldCover resolution.
