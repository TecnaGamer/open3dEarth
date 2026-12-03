# EXT-002: Transportation Infrastructure Reconstruction

## Executive summary

**PUBLISHED / DEDUCED.** The strongest existing reusable pieces are not an end-to-end “reconstruct every road, bridge, tunnel, cut, wall and interchange” system. Instead, mature components exist for specific layers: PDAL/CSF for bare-earth filtering, ASAM OpenDRIVE/OpenCRG for engine-independent road and surface representation, Lanelet2/CommonRoad/SUMO for lane topology and validation/conversion, airborne/mobile LiDAR methods for alignment and clearance extraction, and FHWA/USGS inventories for bridge/tunnel/elevation ground truth. No source found demonstrates automatic planetary-scale recovery of missing grade separation, tunnel geometry, surrounding cut/fill, retaining structures and lane topology jointly from contradictory public observations. citeturn684076search7turn742423search0turn167548search6turn136649search1turn136649search2

**PUBLISHED.** The best quantitative reconstruction results are narrower: recent airborne-photogrammetric extraction reports roughly 84% correctness/completeness at 25 cm and about 98% at 40 cm with ~4 pts/m², at ~9.5 s per road-km; a 2026 MLS alignment method reports >99.4% correctness/completeness at a 50 cm buffer and ~266 s/km single-core processing; mobile-LiDAR bridge-clearance work detected overhead objects at 97.8%, classified them at 96.2%, and measured clearance with 0.03–0.47% difference from ground truth. These results are encouraging but do **not** establish automatic recovery of network topology or hidden structures. citeturn167548search0turn993297search8turn110666search0

**Confidence:** high for the reusable standards/tools and the existence of component methods; medium for comparative accuracy because experiments use different sensors, buffers and definitions; low that the literature contains a mature open solution for automatic grade-separation/tunnel/cut-fill reconstruction at planetary scale.

## Research landscape and source table

I screened more than 30 systems, standards, algorithms, validators and datasets. The ten most relevant families were then examined in more depth. “License” below refers to the software/data where one was identifiable; publication access is not automatically a software license.

| ID | Title / candidate | Organization / authors | Year | Type | URL / DOI | License / obligations | Full text accessed | Claim |
|---|---|---|---:|---|---|---|---|---|
| S01 | ASAM OpenDRIVE 1.9.0 | ASAM | 2026 | spec | https://www.asam.net/standards/detail/opendrive/ | Spec freely downloadable; ASAM copyright, not equivalent to permissive OSS | yes | PUBLISHED citeturn167548search6 |
| S02 | ASAM OpenCRG 2.0.1 | ASAM | 2026 | spec/API | https://www.asam.net/standards/detail/opencrg/ | Freely downloadable standard; ASAM copyright | yes | PUBLISHED citeturn742423search8 |
| S03 | OpenDRIVE geometry/elevation/superelevation | ASAM | 2024–26 | spec | https://publications.pages.asam.net/standards/ASAM_OpenDRIVE/ | ASAM specification terms | yes | PUBLISHED citeturn811107search0turn811107search9turn811107search26 |
| S04 | Lanelet2 | FZI/KIT | current | code | https://github.com/fzi-forschungszentrum-informatik/Lanelet2 | BSD-3-Clause | yes | PUBLISHED citeturn742423search0turn742423search2 |
| S05 | Eclipse SUMO / netconvert | Eclipse/DLR | current | code/docs | https://github.com/eclipse-sumo/sumo | EPL-2.0; GPL secondary option for some builds | yes | PUBLISHED citeturn684076search2turn742423search6 |
| S06 | CommonRoad Scenario Designer | TUM/CommonRoad | current | code | https://github.com/CommonRoad/commonroad-scenario-designer | GPL-3.0 | yes | PUBLISHED citeturn684076search0turn684076search1 |
| S07 | ASAM Quality Checker Framework | ASAM | current | code | https://github.com/asam-ev/qc-framework | MPL-2.0 | yes | PUBLISHED citeturn291500search0 |
| S08 | ASAM OpenDRIVE checker | ASAM | current | code | https://github.com/asam-ev/qc-opendrive | License not independently confirmed from retrieved page; framework MPL-2.0 | yes | PUBLISHED citeturn555404search9turn291500search3 |
| S09 | PDAL ground filters | PDAL project | current | code/docs | https://pdal.io/ | BSD | yes | PUBLISHED citeturn684076search6turn684076search7 |
| S10 | Cloth Simulation Filter (CSF) | Qi et al. | 2016/current | paper/code | https://github.com/jianboqi/CSF | Apache-2.0 | yes | PUBLISHED citeturn684076search5 |
| S11 | Airborne photogrammetric road alignment extraction | Rezazadeh et al. | 2026 | paper | https://doi.org/10.1061/JCCEE5.CPENG-7855 | Paper access available via abstract; implementation license not verified | partial | PUBLISHED citeturn167548search0 |
| S12 | Coarse-to-refined MLS alignment extraction | Chen et al. | 2026 | paper | https://doi.org/10.1016/j.autcon.2026.106996 | Publisher copyright; reusable code not verified | partial | PUBLISHED citeturn993297search2turn993297search8 |
| S13 | Semiautomatic horizontal alignment from MLS | Holgado-Barco et al. | 2015 | paper | https://doi.org/10.1111/mice.12087 | Article reported open access; code license not verified | partial | PUBLISHED citeturn993297search0 |
| S14 | Curved-ramp geometric extraction | — | 2025 | paper | TRID record 2570512 | Code/license not verified | partial | PUBLISHED citeturn993297search3 |
| S15 | Automated bridge/overhead clearance from MLS | Gargoum et al. | 2018 | paper | https://doi.org/10.1016/j.autcon.2018.08.015 | Publisher article; implementation license not verified | partial | PUBLISHED citeturn110666search0 |
| S16 | Highway clearance validation with MLS | — | 2022 | paper | https://isprs-archives.copernicus.org/articles/XLVIII-2-W2-2022/69/2022/ | ISPRS OA article; code not verified | yes | PUBLISHED citeturn110666search2 |
| S17 | Bridge superstructure reconstruction from ALS | Goebbels & Dalitz | 2021 | paper | https://doi.org/10.5194/isprs-annals-VIII-4-W2-2021-121-2021 | ISPRS OA; code license not verified | yes | PUBLISHED citeturn563073view0 |
| S18 | Multi-shaped tunnel reconstruction from MLS | — | 2024 | paper | https://doi.org/10.3390/rs16224329 | Open-access article; implementation license not established | yes | PUBLISHED citeturn563073view2 |
| S19 | Tunnel semantic segmentation + cross-section reconstruction | — | 2026 | paper | https://www.mdpi.com/2076-3417/16/6/3042 | Open-access article; data/code terms not established here | yes | PUBLISHED citeturn563073view3 |
| S20 | Lane-level street map extraction from aerial imagery | He & Balakrishnan | 2022 | paper | CVF WACV 2022 | CVF open-access paper; code/data license not verified here | yes | PUBLISHED citeturn563073view4 |
| S21 | LaneGNN / UrbanLaneGraph | Büchner et al. | 2023 | paper/code/data | https://github.com/jzuern/lanegnn | Code MIT; dataset CC BY-NC-SA 4.0 | yes | PUBLISHED citeturn291500search13turn291500search1 |
| S22 | Automatic construction of lane-level HD maps | — | 2021 | paper | https://arxiv.org/abs/2107.10972 | Paper available; code license not verified | yes | PUBLISHED citeturn563073view6 |
| S23 | DAGMapper | Homayounfar et al. | 2019 | paper | CVF ICCV | Paper access; code/data terms not verified | yes | PUBLISHED citeturn815013search38 |
| S24 | LaneDAG | — | 2024 | paper | https://doi.org/10.1109/IV55156.2024.10588515 | Paper; implementation license not verified | partial | PUBLISHED citeturn167548search8 |
| S25 | RoadTracer | MIT | 2018 | code/paper | https://github.com/mitroadmaps/roadtracer | MIT | yes | PUBLISHED citeturn291500search7 |
| S26 | Microsoft US road detections | Microsoft | current | dataset | https://github.com/microsoft/USRoadDetections | ODbL; attribution/share-alike database obligations | yes | PUBLISHED citeturn291500search14 |
| S27 | USGS 3DEP LiDAR | USGS | current | dataset | https://data.usgs.gov/datacatalog/data/USGS%3Ab7e353d2-325f-4fc6-8d95-01254705638a | U.S. public domain | yes | PUBLISHED citeturn136649search4 |
| S28 | USGS 3DEP DEM | USGS | current | dataset | https://data.usgs.gov/datacatalog/data/USGS%3A3a81321b-c153-416f-98b7-cc8e5f0e17c3 | U.S. public domain | yes | PUBLISHED citeturn136649search3 |
| S29 | FHWA National Bridge Inventory | FHWA | 2026 | dataset | https://www.fhwa.dot.gov/bridge/nbi/nbi_data.cfm | U.S. government work/public access; data.gov points to government-works terms | yes | PUBLISHED citeturn136649search0turn136649search1 |
| S30 | FHWA National Tunnel Inventory | FHWA | 2026 | dataset | https://www.fhwa.dot.gov/bridge/inspection/tunnel/inventory/download.cfm | Public U.S. government dataset; verify downstream metadata terms before redistribution | yes | PUBLISHED citeturn136649search2 |
| S31 | Argoverse 2 | Argo AI | current | dataset/API | https://www.argoverse.org/av2.html | **CC BY-NC-SA 4.0 data**; API/code MIT | yes | PUBLISHED citeturn136649search5 |
| S32 | Roadway ground extraction from MLS | Yadav et al. | 2018 | paper | https://doi.org/10.5194/isprs-annals-IV-5-103-2018 | ISPRS OA article; code not verified | yes | PUBLISHED citeturn993297search5 |
| S33 | Automated curb break-line extraction | Gézero & Antunes | 2019 | paper | https://doi.org/10.3390/ijgi8110476 | OA article; implementation license not verified | yes | PUBLISHED citeturn993297search6 |
| S34 | FHWA Project Development & Design Manual | FHWA | current | design guidance | https://highways.fhwa.dot.gov/federal-lands/pddm/highway-design | U.S. government publication; cites proprietary AASHTO criteria too | yes | PUBLISHED citeturn811107search8turn811107search48 |
| S35 | UrbanLaneGraph dataset | Freiburg / Argo-derived | current | dataset | project download | **CC BY-NC-SA 4.0**, so unsuitable for unrestricted commercial derived world data without careful legal analysis | yes | PUBLISHED citeturn291500search1 |
| S36 | OpenTopography USFS Road46 LiDAR | USFS/OpenTopography | 2013/current host | dataset | https://portal.opentopography.org/datasetMetadata?otCollectionID=OT.032023.26910.4 | CC0 1.0 | yes | PUBLISHED citeturn811107search21 |

### What the literature actually covers

**Road alignment.** Airborne and mobile point-cloud workflows can recover pavement boundaries, centerlines, horizontal curves, vertical profiles and design primitives. The 2026 airborne-photogrammetry method extracts centerline/edges plus horizontal and vertical parameters from approximately 4 pts/m²; it reports ~9.5 s/km processing and correctness/completeness near 98% at a 40 cm tolerance. The 2026 MLS method explicitly fits lines, arcs and clothoids and reports >99.4% correctness/completeness at 50 cm, parameter errors below 0.401% on simulated data, and roughly 245 s/km for geometry extraction plus 21 s/km for alignment identification on one CPU core. Earlier MLS work also explicitly recovered straight, arc and clothoid elements with reported relative accuracy under 2%. citeturn167548search0turn993297search8turn993297search0

**Bridge geometry and clearance.** The strongest operational evidence is for **detecting overhead structures and measuring clearance**, not reconstructing their complete civil geometry. Gargoum et al. evaluated three highways including a 242 km corridor and reported 97.8% overhead-object detection, 96.2% object classification, and clearance differences of 0.03–0.47% relative to ground truth. A separate bridge-reconstruction paper reconstructs ALS-observed superstructure elements such as arches, pylons and cables using RANSAC/model fitting, but its scope assumes bridge point clouds and cadastral footprints rather than inferring a missing flyover from contradictory map/elevation sources. citeturn110666search0turn563073view0

**Tunnels.** Modern tunnel reconstruction methods work well when **interior point clouds already exist**. The 2024 multi-shaped-tunnel work turns MLS scans into meshes for multiple cross-section forms, and 2026 work segments lining vs. clutter before reconstructing vectorized cross-sections. These do not solve the planetary mapping problem of inferring a bore, portal, cover depth and longitudinal alignment when the only inputs are surface imagery, a coarse DEM and a map tag. citeturn563073view2turn563073view3

**Terrain cleaning.** This is comparatively mature. PDAL provides SMRF/PMF ground segmentation, CSF provides an Apache-2.0 bare-earth classifier, and roadway-specific MLS work reported about 2.15% total ground-classification error and κ≈96.61% on its 800 m test site. These are valuable preprocessing components but cannot by themselves decide that a high planar return is a bridge deck that must remain above a lower road rather than be discarded from terrain. citeturn684076search7turn684076search5turn993297search5

**Lane topology.** Aerial and onboard methods increasingly infer routable lane graphs, junction turns and connectivity. He & Balakrishnan evaluated an automated aerial pipeline across roughly 400 km of lanes in four U.S. cities; LaneGNN explicitly aggregates local predictions into a globally more consistent graph; another approach starts from OSM as a directed graph and combines it with semantic observations from vehicle imagery. These are relevant, but the benchmark datasets are often autonomy-oriented and may carry non-commercial licenses such as Argoverse/UrbanLaneGraph’s CC BY-NC-SA 4.0. citeturn563073view4turn815013search1turn563073view6turn136649search5

## Ranked reuse candidates

| Rank | Candidate | What it provides | License / legal status | Maturity | Evidence quality | Integration risk | Failure modes addressed |
|---:|---|---|---|---|---|---|---|
| 1 | **PDAL + CSF** | Repeatable LiDAR ingestion, classification and bare-earth extraction | PDAL BSD; CSF Apache-2.0 | mature | high | low | vegetation/building contamination in terrain, DSM-vs-DTM errors citeturn684076search5turn684076search6 |
| 2 | **ASAM OpenDRIVE + OpenCRG as interchange/reference formats** | Parametric roads, elevation profiles, lanes, spirals, superelevation and dense road-surface grids | Specs publicly downloadable; not an OSS code license | mature standard | high | medium | banking, vertical profile, cross-sections, lane geometry, high-frequency road surface detail citeturn167548search6turn742423search8turn811107search0 |
| 3 | **Lanelet2** | Engine-independent 2D/3D lane primitives, routing and traffic-rule-aware topology | BSD-3-Clause | mature / actively packaged in 2026 | high | low-medium | lane connectivity, routing, shared boundary consistency citeturn742423search0turn742423search2 |
| 4 | **ASAM QC + CommonRoad verification concepts** | Structural/logical map checks and repair/verification tooling | QC framework MPL-2.0; CommonRoad designer GPL-3.0 | active | high for format checks; medium for arbitrary real maps | medium | malformed lanes, discontinuities, topology inconsistencies citeturn291500search0turn555404search0 |
| 5 | **Recent parametric road-alignment extraction** | Recover lines/arcs/clothoids, centerline and profile from point clouds | research implementations not verified as reusable OSS | research-to-practical | medium-high | medium-high | noisy centerlines, incorrect curvature, poor vertical profiles citeturn167548search0turn993297search8 |
| 6 | **Mobile-LiDAR overhead-object/clearance extraction** | Detect bridges/gantries and measure deck-to-road clearance | implementation license not verified | field-tested research | high for its narrow task | medium | overpass deck height, clearance, deck-vs-ground separation citeturn110666search0 |
| 7 | **FHWA NBI + NTI** | Independent U.S. bridge/tunnel existence and attribute references | public U.S. government data | operational national inventories | high | low | missing/wrong map tags, bridge/tunnel validation citeturn136649search1turn136649search2 |
| 8 | **USGS 3DEP** | Classified LiDAR and bare-earth DEM reference data | public domain | national operational dataset | high | low | terrain contamination, bridge/ground measurements, reconstruction benchmarking citeturn136649search3turn136649search4 |
| 9 | **SUMO netconvert** | OSM/OpenDRIVE import, lane/junction generation, network conversion, elevation input | EPL-2.0 | mature | high for conversion | medium | lane topology bootstrapping and network normalization, not 3D reconstruction citeturn742423search6turn684076search2 |
| 10 | **Lane-level aerial reconstruction / LaneGNN family** | Automated lane vectors and graph topology from imagery | LaneGNN code MIT; training data CC BY-NC-SA | active research | medium-high | high for production licensing/generalization | missing lane geometry, junction topology, turn connectivity citeturn291500search13turn291500search1turn563073view4 |

### Why OpenDRIVE is useful but should not be mistaken for reconstruction

**PUBLISHED.** OpenDRIVE already models road reference-line geometry with lines, arcs and spirals, longitudinal elevation, lane-width geometry and superelevation; OpenCRG adds high-resolution road-surface elevation or other surface properties. That makes these standards highly useful as a neutral *representation, import/export target or validation fixture*. They do not infer those values from LiDAR, imagery or incomplete map tags. citeturn811107search26turn811107search0turn811107search24turn742423search8

**DEDUCED.** Therefore, implementing yet another bespoke representation for clothoids, elevation and superelevation before evaluating OpenDRIVE/OpenCRG would duplicate mature work. Conversely, adopting OpenDRIVE as the entire canonical planetary model would overextend it: its documented scope is the static road network rather than terrain ownership, uncertainty, source provenance, underground geology or whole-world semantic reconciliation. citeturn167548search6

## What should not be built from scratch

- **Bare-earth point-cloud filtering.** PDAL already exposes established PMF/SMRF workflows and CSF supplies a permissively licensed Apache-2.0 implementation; custom ground filtering should only be justified by measured failures on bridge/tunnel/cut environments. citeturn684076search7turn684076search5
- **Basic parametric road primitives and dense road-surface grids.** OpenDRIVE/OpenCRG already define lines, arcs, spirals, elevation, superelevation, lanes and curved regular-grid road surfaces. Reimplementing incompatible equivalents would add conversion and validation burden. citeturn811107search2turn811107search0turn742423search8
- **Lanelet routing primitives.** Lanelet2 already has 2D/3D primitives, traffic-rule-aware routing, shared-object consistency and BSD licensing. A custom routing-map object model should need a demonstrated requirement Lanelet2 cannot satisfy. citeturn742423search0
- **Generic OSM/OpenDRIVE/SUMO conversion.** SUMO and CommonRoad already convert among several network formats and expose years of edge cases. CommonRoad itself warns that OSM-to-lane estimation is imperfect, which is useful evidence about where reconstruction—not another converter—is required. citeturn742423search6turn684076search1
- **OpenDRIVE syntax/semantic checking.** ASAM has an extensible quality-checker framework and official OpenDRIVE checker bundle. Project-specific physical checks can be added around it rather than starting from an XML validator. citeturn555404search8turn555404search9
- **U.S. bridge/tunnel truth catalogs.** FHWA NBI/NTI should be consumed as validation/fusion sources rather than recreated by mining imagery for facts the government already publishes. NBI nevertheless warns against using its clearance values for routing because inspections can be stale, so observation-based geometry remains valuable. citeturn136649search1turn136649search2
- **Basic road centerline/curve fitting.** Multiple published methods already extract lines, arcs and clothoids from point clouds. Reuse or reproduce those methods first; custom research should target conditions where they fail, such as sparse airborne data, occlusion and interchange stacking. citeturn993297search0turn993297search8

## Open problems and main failure modes

### Missing grade separation remains unsolved at the level required here

**DEDUCED from scope evidence.** I found methods that (a) detect overhead structures from dense mobile LiDAR, (b) reconstruct known bridge superstructures, (c) infer 2D/lane topology from imagery, and (d) represent 3D road elevation. I did **not** find a mature open method that takes a coarse road graph plus sparse/noisy DEM/DSM/imagery, recognizes that an untagged crossing is grade-separated, decides which branch is above, assigns mutually consistent vertical profiles to all ramps and preserves clearance through a multilevel interchange. citeturn110666search0turn563073view0turn563073view4turn811107search12

That distinction is crucial. Existing clearance algorithms perform well after an overhead object is visible in a dense point cloud; that is materially easier than recovering the topology of a flyover where the source graph itself is wrong or ambiguous. citeturn110666search0

### Tunnel reconstruction has a severe observability gap

**PUBLISHED / DEDUCED.** Tunnel-scanning literature reconstructs high-quality cross-sections and meshes once interior MLS/SLAM data exists. The 2026 method even needs an initial manual crop of unreliable extremity points. None of the tunnel sources reviewed demonstrates reliable inference of an unseen bore between portals from only surface observations, nor reconciliation of an incorrect “tunnel” map tag against an open-cut geometry. citeturn563073view2turn563073view3

For a planetary compiler, portal/bore inference without interior observations therefore remains a genuine research problem rather than something an existing open tunnel-meshing package solves. That is a **DEDUCED** conclusion from the mismatch between published inputs and the target problem. citeturn563073view2

### Joint road–terrain–structure reconstruction is weakly covered

**PUBLISHED / DEDUCED.** Ground-classification methods intentionally remove non-ground objects, while road-alignment methods extract the roadway itself and bridge papers often assume already isolated bridge data. Retaining-wall literature is much thinner; one review explicitly notes few retaining-wall LiDAR studies, while curb-breakline research says extending the method to retaining walls and road slopes is future work. citeturn993297search7turn993297search6

That leaves the difficult coupling problem—road profile, abutment, retaining wall, cut slope, embankment and adjacent terrain agreeing at the same time—largely outside the scope of mature open tools. **DEDUCED.** citeturn993297search6turn993297search7

### Design standards are useful priors, not ground truth

**PUBLISHED.** FHWA guidance and AASHTO-derived design practice constrain horizontal/vertical alignment, grades, clearances and superelevation, and OpenDRIVE can encode the corresponding primitives. Existing-road reconstruction cannot simply force every road to current standards because roads contain grandfathered geometry, exceptions and local standards. FHWA itself discusses design exceptions and varying criteria. citeturn811107search6turn811107search53turn811107search18

**DEDUCED.** These rules are therefore best treated as plausibility priors or validation bounds, not deterministic “repair” rules that override stronger measurements.

### Lane topology is still brittle in unusual intersections

**PUBLISHED.** CommonRoad states that lane courses inferred during OSM conversion are imperfect and manual editing can be advisable. Its issue tracker in 2026 still records failures such as roundabout discontinuities and invalid boundary ordering; LaneGNN-related work explicitly motivates graph aggregation because local predictions can be inconsistent. citeturn684076search1turn555404search4turn815013search1

**DEDUCED.** Mature map formats exist, but complete automatic lane topology from arbitrary global public data remains a reconstruction problem.

### Legal openness of benchmark data is a real constraint

**PUBLISHED.** Argoverse 2 and UrbanLaneGraph are CC BY-NC-SA 4.0. They are valuable for research and evaluation but their non-commercial/share-alike terms make them poor default sources for unrestricted planet-scale production content. USGS 3DEP, by contrast, is public domain; Lanelet2, PDAL and CSF have permissive software licenses. citeturn136649search5turn291500search1turn136649search4turn742423search0turn684076search5

### Published compute cost is sparse and not directly comparable

**PUBLISHED.** I found no defensible literature basis for a universal “compute seconds per km²” comparison. Some road methods publish **per linear road-kilometre** rates: about 9.5 s/km for the 2026 airborne-photogrammetry workflow and about 266 s/km combined for the 2026 single-core MLS geometry/alignment pipeline. Xu et al.'s road width/clearance work reports 2.113 s per 100 m. These workloads, sensors and outputs differ too much to convert honestly into planet-scale km² cost without assumptions. citeturn167548search0turn993297search8turn167548search7

No comparable published runtime was found for complete bridge geometry reconstruction, tunnel inference from surface data, or whole-interchange joint reconstruction. **Insufficient evidence.**

## Small practical experiments

### Ground versus structure preservation

**Question:** Can mature ground filters clean terrain without destroying information needed to distinguish a bridge deck, embankment and road surface?

**Inputs:** one small public-domain 3DEP LAZ tile containing an overpass, plus the same location's 1 m DEM and OSM road geometry. USGS 3DEP point clouds and DEMs are public domain. citeturn136649search3turn136649search4

**Procedure:** run PDAL SMRF, PDAL PMF and CSF with documented fixed parameter sets; measure classification of manually sampled road, ground, deck, abutment and vegetation points. Do not optimize separately per method.

**Success criterion:** ≥98% ground precision/recall on the manually labeled sample **and** preservation of enough non-ground deck points to recover an overpass plane and clearance within 0.25 m.

**Expected effort:** 4–8 hours. **HYPOTHESIS:** this will reveal whether general-purpose filtering must become structure-aware around crossings.

### Recover an OpenDRIVE alignment from public LiDAR

**Question:** Can published-style alignment fitting recover physically useful line/arc/clothoid/elevation parameters from moderate-density public LiDAR?

**Inputs:** a 1–3 km 3DEP road corridor with clear curves and grade change; OSM only for approximate corridor location.

**Procedure:** extract pavement/curb candidates, fit line/arc/clothoid segments following the published coarse-to-refined family, encode the result in OpenDRIVE, and sample both the fitted road and point cloud at fixed stations. OpenDRIVE explicitly supports spiral and elevation/superelevation primitives. citeturn993297search8turn811107search9turn811107search0

**Success criterion:** centerline RMS ≤0.25 m and vertical-profile RMS ≤0.15 m on visible pavement points, with no discontinuity above 5 cm at segment boundaries.

**Expected effort:** 1–2 days for a prototype if using existing numerical libraries. These thresholds are **HYPOTHESIS**, not literature-derived acceptance standards.

### Bridge existence and clearance cross-check

**Question:** Can NBI + 3DEP automatically correct an OSM crossing whose bridge metadata is missing or wrong?

**Inputs:** 20 U.S. crossings selected from NBI, 3DEP point clouds and OSM; deliberately hide OSM bridge/layer tags from the algorithm. NBI is public and 3DEP is public domain. citeturn136649search1turn136649search4

**Procedure:** use NBI only to select/evaluate sites, not as candidate input. Candidate inputs receive road vectors and LiDAR only. Detect separate road/deck surfaces, infer above/below ordering and minimum clearance.

**Success criterion:** ≥18/20 correct over/under assignments; clearance error <0.25 m where field/reference clearance is usable. NBI's warning that clearance may be stale means manual/LiDAR-derived reference checking is needed. citeturn136649search1

**Expected effort:** 1–3 days.

### Tunnel observability test

**Question:** How much tunnel geometry is actually inferable without an interior scan?

**Inputs:** 10 NTI tunnels with public portal locations, surface DEM/LiDAR where available and OSM centerlines; NTI withheld from the reconstruction algorithm except for site selection/evaluation. citeturn136649search2turn811107search25

**Procedure:** compare three input sets: map only; map + bare-earth terrain; map + terrain + aerial imagery-derived portal cues. Score portal localization, inferred bore length, road elevation continuity and whether an open cutting is incorrectly classified as buried.

**Success criterion:** primarily diagnostic rather than pass/fail; report error distributions and cases where bore geometry is underdetermined.

**Expected effort:** 1–2 days once sites are selected. **HYPOTHESIS:** cover depth and bore cross-section will often be non-identifiable without additional evidence.

### Lane-network validation stack

**Question:** How much useful automatic validation can be obtained without inventing a custom validator?

**Inputs:** 20 OpenDRIVE fixtures: valid roads plus deliberate broken predecessor/successor links, lane-width discontinuities, illegal overlaps, sharp elevation discontinuities and malformed junctions.

**Procedure:** run the official ASAM QC OpenDRIVE checker, convert to SUMO, convert selected cases through CommonRoad/Lanelet2, and compare which defects each tool detects. ASAM QC is explicitly intended to go beyond schema validity; SUMO and CommonRoad already support the relevant conversions. citeturn555404search8turn742423search6turn684076search1

**Success criterion:** build a coverage matrix; retain existing validators wherever they catch a class reliably, and write custom checks only for uncovered *physical* invariants such as terrain collision and bridge clearance.

**Expected effort:** 4–8 hours.

## Unverified items and caveats

I could **not verify** an open, maintained implementation of the 2026 airborne-photogrammetric road-alignment method or the 2026 coarse-to-refined MLS method; their published algorithms and results are useful evidence, but reuse may require reimplementation. citeturn167548search0turn993297search8

I could **not verify** a permissively licensed implementation of Gargoum et al.'s overhead-object/clearance pipeline, nor a public production implementation of Goebbels & Dalitz's bridge-superstructure reconstruction. citeturn110666search0turn563073view0

I found **no verified open pipeline** that automatically reconstructs tunnel portals plus longitudinal bore, cover depth, internal cross-section and surrounding approach cuttings from ordinary global surface data. The tunnel methods reviewed assume interior scans. citeturn563073view2turn563073view3

I found **no verified end-to-end open method** for simultaneously solving road vertical profile, bridge deck, abutments, retaining walls, cut/fill and neighboring terrain while preventing one structure from contaminating another. The available literature treats these mostly as separate extraction/inspection problems. citeturn993297search6turn993297search7

I found **no credible published planet-scale compute cost per km²** for this reconstruction problem. The only directly usable performance figures located were task-specific linear-road processing rates, not area-normalized full-world compiler costs. citeturn167548search0turn993297search8

The **ASAM standards are openly viewable/downloadable but are not equivalent to permissively licensed source code**. Their exact redistribution/incorporation terms should be reviewed before embedding specification text or schemas into a distributed product. The ASAM Quality Checker Framework itself is MPL-2.0. citeturn167548search6turn291500search0

The **CommonRoad Scenario Designer is GPL-3.0**, so embedding or linking it into a proprietary compiler would require license analysis; using it as a separate research/conversion tool is a different question and should not be assumed to eliminate GPL obligations. citeturn684076search0

The **Argoverse 2 and UrbanLaneGraph datasets are CC BY-NC-SA 4.0**, so I would use them for research/benchmarking only unless legal review concludes the intended production use and derived outputs are compatible with those terms. citeturn136649search5turn291500search1

The strongest overall conclusion is therefore **DEDUCED**: mature reusable components exist for terrain cleaning, road geometry representation, lane topology, network validation and several measurement subproblems; the unsolved work is mainly the **fusion and inference layer**—especially recovering unseen or wrongly tagged grade separation, tunnels and road/terrain/structure interfaces from incomplete observations. The evidence does not support building every low-level component from scratch, but it also does not support adopting any existing system as the complete reconstruction solution. citeturn684076search7turn167548search6turn742423search0turn110666search0turn563073view2