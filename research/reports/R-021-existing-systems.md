# RESEARCH REPORT: Survey of existing systems, standards, data programmes and libraries

- Task: R-021   Workstream: cross-cutting (reuse-vs-build input to all 20 workstreams)   Author model: Sonnet 5.5   Date: 2026-12-03
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION
- Scope note: this is a breadth survey. Nothing was installed, downloaded or executed. Most facts come from repo landing pages and vendor pages read with a summarising fetch tool, which sometimes omitted language, release dates and licence names; those gaps are marked UNVERIFIED rather than filled from memory. Assessments are inputs to later ADRs, not selections. Licence readings are not legal advice.
- Companion catalog: `R-021-catalog.yaml`. Checkpoint: `handoffs/R-021-1.md`.

## 1. Executive summary
1. Almost every individual stage has a mature open component: ingest and CRS (GDAL, PROJ), point clouds (PDAL), LoD2 building reconstruction (roofer, 3dfier), validation (val3dity), streaming (3D Tiles, cesium-native), mesh optimisation (meshoptimizer), photogrammetry (COLMAP, OpenMVS).
2. No surveyed system combines: multi-source conflation with per-property provenance and licence, single geometry ownership across roads/bridges/terrain/buildings, true-3D stacked surfaces, planet-wide domains separate from tiles, and deterministic reproducible compilation. Existing national pipelines (3DBAG) do the first-class job for one country and one object class.
3. Licences matter more than code quality: several best-in-class tools are GPL-3.0 (roofer, 3dfier, val3dity, MeshLab), AGPL-3.0 (OpenMVS) or research-only (3D Gaussian Splatting reference implementation). A permissive core would have to call these as separate processes or reimplement; whether that is acceptable is a legal and ADR question (non-advice).
4. Google Photorealistic 3D Tiles terms prohibit caching/offline use outside visualisation, and building 3D or terrain models from them. It is Not-suitable as a data source for this project's compiled world (PUBLISHED, policy page read 2026-12-03). Treat as a competitor reference only.
5. Standards cover transport and exchange well (3D Tiles, glTF, CityGML/CityJSON, GeoPackage, COG) but none carries provenance, uncertainty, stable-ID corrections, or physical-coherence ownership natively. Extensions or sidecar schemas would be needed (HYPOTHESIS).
6. Road/bridge/tunnel continuous parametric networks: OpenDRIVE (ASAM, v1.9.0) is the only mature open-ish description found; its spec is free but under ASAM terms. Generators from OSM exist in the AV-sim world (CARLA, SUMO) but evidence for bridge/tunnel/stacked-road quality was NOT verified.
7. Evidence for academic categories (DSM-to-DTM, roof structure learning) is thin in this pass: two papers verified. Large academic gaps remain and are listed in section 10.
8. Highest-confidence new-development items are listed in section 9: provenance/conflation model, single-owner geometry coherence, true-3D planetary domain model, deterministic content-addressed compilation, licence-aware release gating.

## 2. Requirements and problem IDs
Authoritative index: `REQUIREMENTS.md` (R-ENG, R-COH, R-3D, R-NET, R-SRC, R-GLB, R-OFF, R-PRG, R-DYN, R-INT, R-DET, R-ECO, R-LIC, R-VAL). The per-issue file `requirements/traceability.md` (A1-F10) was NOT read in this task; issue IDs below are taken only from the REQUIREMENTS.md table (A1,A2,A3,A5,A8,B6 coherence; A1,A3,A4,A8,B1 true 3D; A1,A2,A5,A7,A9,A11 networks; D1-D5,B3,C3 provenance; B3,B4,E4 global; E1,E5,E6 offline; E2,E3,E7 determinism; F1-F10 interop). Any A-F ID not in that table (for example A6, A10, B5) is not mapped here (UNVERIFIED mapping).

## 3. Existing research and implementations
Format per item: what / maturity / licence / data-licence implication / language / workstream coverage / evidence quality / assessment. Evidence is PUBLISHED unless noted; access date 2026-12-03 for all URLs. "WS" = our 20 workstreams, numbering as in REQUIREMENTS.md (01-06 geometry/coherence/networks, 02/14 provenance and licence, 12 progressive/procedural, 13 dynamic, 15 global, 16-18 compile/economics, 19 interop, 20 validation). Workstream names beyond those numbers were not read.

### 3.1 Open-source reconstruction and building pipelines
- **OSM2World** (https://github.com/tordanik/OSM2World). Builds 3D models from OSM; outputs glTF/GLB, OBJ, POV-Ray, 3D Tiles; can render images with OpenGL. MIT per repo page. Language appears Java (pom.xml; not stated). 2,009 commits; release date not shown. Data: OSM is ODbL, so derived databases/produced works carry share-alike and attribution questions (see `datasets/source_catalog.yaml` entry `osm`, not re-analysed here). WS: 03-06 (partial), 12, 19. Evidence: moderate (landing page only). Assessment: **Reference-only / Adapt candidate** for its OSM tag-to-geometry rules (a large body of encoded mapping knowledge); it is a height-per-feature rendering style tool, not a coherent-ownership compiler (DEDUCED from description; not code-reviewed).
- **3dfier** (https://github.com/tudelft3d/3dfier). Lifts 2D planar partitions (buildings, roads, water, terrain, bridges, forest) to a watertight 3D surface model using classified LAS/LAZ; LOD1 buildings; outputs OBJ, CityGML, CityJSON, STL, PostGIS. GPL-3.0. C++ inferred. Needs a planar-partition input. WS: 03, 05, 06. Maturity: 1,506 commits, binaries and Docker; last-commit date not shown. Assessment: **Reference-only** (GPL, LOD1, still essentially 2.5D height-per-xy per surface; DEDUCED).
- **roofer** (https://github.com/3DBAG/roofer; older 3DGI repo archived read-only 2024-11-12 and moved there). Automatic LoD2 reconstruction from point cloud + roofprint polygon; LoD1.2/1.3/2.2; CityJSONSequence output; C++ core with Python bindings (inferred); GPLv3; maintained by spin-off 3DGI, funded by Kadaster through 2026 (project-stated; funding continuation after 2026 unknown). WS: building reconstruction (LOD2). Assessment: **Adapt (as external process) / Reference** because of GPLv3; strongest verified open LoD2 reconstructor. Quality on non-Dutch data and on non-AHN point densities NOT verified.
- **3dbag-pipeline** (https://github.com/3DBAG/3dbag-pipeline). Dagster/Python orchestration of ingestion, tiling, reconstruction, validation, deployment; sub-packages for party walls, underpasses (carves LoD2.2), floor estimation, terrain tiles. Apache-2.0 or MIT. Local-scale only (2,544 commits, 14 stars). Assessment: **Reference-only / Adapt** as a worked example of a country-scale reproducible compile, relevant to R-DET; whether it is deterministic in our sense is UNVERIFIED.
- **cjio** (https://github.com/tudelft3d/cjio). Python CityJSON CLI (merge, subset, reproject, triangulate, validate, glTF export). MIT; CityJSON v2.0. Assessment: **Reuse (tooling/test)** candidate for interop checks (WS19, 20).
- **val3dity** (https://github.com/tudelft3d/val3dity). Validates 3D primitives per ISO 19107; CityJSON, IndoorGML, JSON-FG, OBJ inputs; CLI, C++ lib, web. GPL-3.0. Assessment: **Reuse as external validator** (test oracle role, not linked) for WS20; GPL affects linking only.
- **MeshLab** (https://github.com/cnr-isti-vclab/meshlab). Mesh editing/cleaning on VCGlib; GPL-3.0; C++. Assessment: **Reference-only** (interactive tool, GPL).

### 3.2 Photogrammetry, radiance fields, semantic reconstruction
- **COLMAP** (https://github.com/colmap/colmap). SfM/MVS, GUI+CLI, pycolmap, GLOMAP global SfM; new BSD; ETH/UNC; widely cited; third-party dependencies may change effective licence. Assessment: **Reuse** candidate for ground-level photogrammetry experiments; planet scale not what it is for.
- **OpenMVS** (https://github.com/cdcseacave/openMVS). MVS densify/mesh/refine/texture; scene splitting script for large scenes; **AGPL-3.0**. Assessment: **Reference-only** unless AGPL is acceptable (network-service clause); legal question.
- **3D Gaussian Splatting reference implementation** (https://github.com/graphdeco-inria/gaussian-splatting; LICENSE.md). Licence permits research/evaluation only, commercial use needs consent from Inria/MPII; derivative works must keep the non-commercial limit. Assessment: **Not-suitable** as a dependency; the technique (paper) is Reference-only. Other splatting implementations were NOT surveyed (gap).
- **Google Photorealistic 3D Tiles** (https://developers.google.com/maps/documentation/tile/3d-tiles ; policy https://developers.google.com/maps/documentation/tile/policies). Textured mesh of many populated areas via 3D Tiles; API key; renderer must show attribution. Policy: no pre-fetch/index/store/cache beyond agreement; offline use prohibited for non-visualisation; "Don't create content based on Google Maps Content" including building 3D or terrain models; no bulk download; image analysis/object detection uses not allowed. Assessment: **Not-suitable as source** (PUBLISHED). Useful as visual benchmark only for human comparison inside the viewer, subject to terms (non-advice).
- Other commercial photogrammetry (Bentley ContextCapture/iTwin, Pix4D, RealityCapture, Apple/Bing meshes) were not read: **UNVERIFIED / not covered**.

### 3.3 Planetary rendering and streaming
- **CesiumJS** (https://github.com/CesiumGS/cesium): WebGL globe, streams 3D Tiles, terrain; Apache-2.0; JavaScript.
- **cesium-native** (https://github.com/CesiumGS/cesium-native): C++ 3D Tiles streaming, glTF read/write, WGS84 maths, raster overlays; powers Cesium for Unreal/Unity/Omniverse/O3DE; Apache-2.0. Assessment for both: **Reuse / Reference** for consumer-side adapters (R-ENG: engine adapters). Cesium ion hosted services are commercial and were not assessed.
- **osgEarth** (https://github.com/gwaldron/osgearth): C++17 terrain/map SDK on OpenSceneGraph and GDAL; MIT; many commits (16,378); recent release not shown. Assessment: **Reference-only** (OSG-based; one possible consumer).
- **NASA WorldWind Java** (https://github.com/NASAWorldWind/WorldWindJava): desktop Java globe SDK; Apache-2.0; page describes 2.2.1 as a maintenance release; release date not shown, so maintenance level UNVERIFIED. Assessment: **Reference-only**.
- **Google Earth, Microsoft Flight Simulator (Bing photogrammetry + Azure AI procedural), Unreal/Unity terrain tools, Esri CityEngine**: NOT verified in this pass. MSFS approach is commonly described as photogrammetry plus AI-generated buildings and OSM-based vegetation, but no source was read (UNVERIFIED, do not rely).
- **Terrain tiles: Mapterhorn** (https://protomaps.com/blog/mapterhorn-terrain/ ; https://source.coop/mapterhorn/mapterhorn). Open terrain as PMTiles; global base from Copernicus GLO-30 zoom 0-12, regional LiDAR layers (e.g. swissALTI3D 0.5 m); one project update gives 2.6 TiB; Terrarium-encoded raster-dem. Licence of the product itself NOT found; attribution is per source (see `source_catalog.yaml` entry `mapterhorn`). Height-per-xy by construction. Assessment: **Reference / candidate data source** for global DEM baseline, not a true-3D solution.

### 3.4 Geospatial and geometry libraries
- **GDAL** (https://github.com/OSGeo/GDAL): MIT; raster/vector translation; very active (65k commits; NumFOCUS sponsored). Specific driver list (COG, Zarr, GeoPackage, MVT) not shown on page: UNVERIFIED here. Assessment: **Reuse** candidate for ingest (WS ingest/CRS).
- **PROJ** (https://github.com/OSGeo/PROJ): CRS transformations; datum grids shipped separately in proj-data and fetchable on demand over network; licence not on fetched page (commonly MIT; UNVERIFIED). Assessment: **Reuse** candidate; grid-licence per country is a separate R-LIC item.
- **PDAL** (https://github.com/PDAL/PDAL): "GDAL for point cloud data"; BSD (LICENSE.txt read); filters/IO. Assessment: **Reuse** candidate. SMRF/CSF/EPT/COPC support not confirmed on the page: UNVERIFIED.
- **CGAL** (https://github.com/CGAL/cgal; licence page https://doc.cgal.org/latest/Manual/license.html): foundation packages LGPL, higher-level packages GPL, commercial licences via GeometryFactory; per-package licence of Straight_skeleton_2, Surface_mesh_simplification, Alpha_wrap_3 NOT verified. Alpha_wrap and Kinetic_space_partition/Kinetic_surface_reconstruction packages exist (listed on repo page). Assessment: **Adapt / Reference**, pending per-package licence check.
- **meshoptimizer** (https://github.com/zeux/meshoptimizer): MIT; v1.3; simplification (attribute-aware), vertex/index/meshlet compression, clusterisation; voxel remeshing marked experimental. Assessment: **Reuse** candidate (WS16-18 cost/size).
- **CityGML/CityJSON tooling**: cjio, val3dity above. **PLATEAU converters** (below).

### 3.5 Standards and formats
| Standard | Verified facts | Gaps for our needs |
|---|---|---|
| OGC 3D Tiles (https://github.com/CesiumGS/3d-tiles) | 1.1 on main (glTF content, multiple contents per tile, implicit tiling); 1.0 an OGC Community Standard approved 2018-12-14; 2.0 in development; older payloads deprecated | Licence text not on page; no provenance or uncertainty; geometric LOD is tile-level |
| glTF 2.0 (https://www.khronos.org/gltf/) | ISO/IEC 12113:2022; royalty-free; 2.1 draft on GitHub | Geospatial extensions (EXT_mesh_features etc.) not verified here |
| CityGML 3.0 (https://www.ogc.org/standards/citygml/) | Part 1 conceptual model listed; page inconsistent on Part 2 GML encoding status; CityJSON described as encoding of CityGML 2.0 (OGC Community Standard); OGC pages carry "All Rights Reserved" footers | Terms of use for the spec UNVERIFIED |
| OGC I3S 1.3 (https://www.ogc.org/standards/i3s/) | Community Standard; SLPK persistence; Esri GitHub spec | Governance by Esri not assessed |
| GeoPackage 1.4.0 (https://www.ogc.org/standards/geopackage/) | Vector + tile matrix + tiled gridded coverage extension; no 3D content mentioned | No native true-3D |
| ASAM OpenDRIVE 1.9.0, released 2026-05-19 (https://www.asam.net/standards/detail/opendrive/) | XML .xodr road networks (geometry, lanes, objects, signals); free of charge, download via ASAM terms; English authoritative | Redistribution terms of the spec not read; bridge/tunnel/3D stacking semantics not verified |
| OpenUSD (https://github.com/PixarAnimationStudios/OpenUSD) | Scene description and streaming; build targets include WebAssembly; licence not shown on page (LICENSE.txt; commonly Apache-2.0 modified, UNVERIFIED); geospatial support UNVERIFIED | |
| COG, Zarr, IndoorGML, LandXML, IFC/IFC-Infra, OGC CDB, MVT | OGC COG URL returned 404; others not read: UNVERIFIED | |

### 3.6 National and city programmes (data and pipelines)
- **3DBAG, Netherlands** (https://docs.3dbag.nl/en/ ; viewer page): building models LoD1.2/1.3/2.2; CityJSON, GeoPackage, OBJ, WMS, WFS (FlatGeobuf, IFC listed in navigation); **CC BY 4.0** per footer; sources BAG and AHN; val3dity-checked; underground and overlapping buildings excluded. Strongest open reproducible example (PUBLISHED). Assessment: **Reuse as data** (licence permitting, attribution) and **Reference** for process. See also `source_catalog.yaml` `three_dbag`.
- **swissBUILDINGS3D 3.0 beta** (https://www.swisstopo.admin.ch/en/landscape-model-swissbuildings3d-3-0-beta): roof shapes, overhangs; solid and separated-element versions; +/-30-50 cm; DWG, ESRI FileGDB, CityGML 2.0 (CityGML only where EGID data); LV95/LN02; updated every 3 years, updated areas twice a year; terms-of-use not on page (see catalog entry `swisstopo`). Assessment: **Reuse as data pending terms check**; note non-CityJSON/glTF delivery.
- **Project PLATEAU, Japan** (https://github.com/Project-PLATEAU): national CityGML-based open 3D city models plus open tooling: Unity SDK (C#, MIT), Unreal SDK (C++, licence not shown), PLATEAU-GIS-Converter (Rust, fork of MIERUNE), QGIS plugin (Python, GPL-2.0), simulators (Apache-2.0). Data licence NOT read. Assessment: **Reference** (national semantic 3D model with consumer SDKs; closest policy analogue to R-INT).
- **USGS 3DEP** (AWS registry https://registry.opendata.aws/usgs-lidar/ ; GitHub https://github.com/hobuinc/usgs-lidar via search listing): point clouds as Entwine Point Tile on AWS (>10 trillion points, >950 resources, per project page; hosted by Hobu); requester-pays raw LAZ bucket more complete but incomplete CRS metadata for some; QL concept per USGS (pre-2014 data often below QL2). USGS main page timed out. Data-licence caveat already in the catalog. Assessment: **Reuse as data**, with per-resource QL and CRS checks.
- **NYC 3D Building Model**: hybrid LOD1/LOD2 (mostly LOD1.5, ~100 iconic LOD2), Multipatch/DGN, CityGML copy via TU Delft/TUM; no explicit licence found (search results only; NYC page itself not read). Assessment: **Reference**; licence UNCLEAR, blocks redistribution under R-LIC until read.
- **Virtual Singapore**: launched 2014-12-03 per search result summary, co-led by NRF, SLA, GovTech; Dassault 3DEXPERIENCE City per Wikipedia (secondary); proprietary platform; data not open. Assessment: **Reference-only**.
- **IGN France, Germany LoD2, Denmark DHM, Estonia, Vienna**: catalog entries exist for some (`ign_france`, `german_states`, `dk_dhm`) but programme-level pipeline details were NOT read here; Vienna and Estonia programmes UNVERIFIED (search returned nothing). Estonian Land Board data underlies Building3D.
- **Overture Maps** (https://docs.overturemaps.org/ ; https://github.com/OvertureMaps/overturemaps-py, MIT, CLI download/gers/releases/changelog): six themes (addresses, base, buildings, divisions, places, transportation); GERS stable IDs for joining and tracking over time; schema v2.0.0 listed. Landing page says nothing about 3D, heights or building parts; licences per theme are on separate pages (catalog entries `overture_*`). Assessment: **Reuse as data** (GERS is a directly relevant stable-ID precedent for R-SRC) and **Reference**; 3D content quality UNVERIFIED.

### 3.7 AV simulation and HD-map generation
- **CARLA** (https://github.com/carla-simulator/carla): code MIT, assets CC-BY, depends on Unreal Engine (own licence; UE5.8 branch requires access to CARLA's UE fork via linked GitHub account); OpenDRIVE maps authored with RoadRunner (external, proprietary MathWorks; commercial status per page "MATLAB GUI based", UNVERIFIED); OSM import not mentioned on the page read. Assessment: **Reference-only**; tied to a single engine, contradicting R-ENG as a core, but a consumer target.
- **SUMO** (https://github.com/eclipse-sumo/sumo): EPL-2.0; netconvert capabilities not verified on fetched page. Assessment: **Reference** (OSM/OpenDRIVE-to-network conversion assumed from general knowledge; UNVERIFIED).
- RoadRunner, NVIDIA Omniverse/DRIVE Sim, Apollo, Autoware/Lanelet2 maps, OpenStreetMap-to-OpenDRIVE converters, Waymo/nuScenes datasets: NOT surveyed.

### 3.8 Academic research (verified items only)
- Building3D (Wang, Huang, Yang; ICCV 2023; https://arxiv.org/abs/2307.11914 ; https://building3d.ucalgary.ca/): ~160,000 buildings, ~998 km2, 16 Estonian cities, point clouds + mesh + wireframe, baselines; **CC BY-NC-SA 4.0** (non-commercial), raw data from Estonian Land Board; other cities listed "coming soon". Assessment: **Reference-only** (NC licence; usable for research evaluation only, and ML-training implications under our R-LIC need legal review).
- Zhang et al., "An Easy-to-Use Airborne LiDAR Data Filtering Method Based on Cloth Simulation", Remote Sensing 8(6):501, 2016, DOI 10.3390/RS8060501: CSF for ground/non-ground separation; evaluated on ISPRS WG III/3 benchmark (reported average total error 4.58% per a search summary, full text NOT opened). Assessment: **Reference** for DSM-to-DTM baseline; a different 2016 paper (semi-global filtering, ISPRS Annals III-3) also exists.
- Not verified/not read (do not cite): PolyFit, City3D, Kinetic Shape Reconstruction, Points2Surf, SMRF (Pingel 2013), Nouvel-style LoD frameworks, Biljecki LoD paper, CityGML LOD3 research, procedural city generation (Parish & Mueller), Lanelet/HD-map generation, conflation literature. These are acknowledged gaps; HYPOTHESIS that literature exists for each.

## 4. Candidate approaches (as patterns found, not choices)
1. **Per-class specialist pipelines glued together** (3DBAG style: BAG footprints + AHN lidar -> roofer -> CityJSON; Mapterhorn style for terrain; OSM2World for OSM features). Mature but each owns its geometry; cross-class conflicts (road vs bridge vs terrain) are resolved ad hoc.
2. **Planar-partition lift** (3dfier): one watertight surface from a 2D partition. Guarantees coherence in 2.5D; cannot represent stacked surfaces.
3. **Mesh-of-reality streaming** (Google, commercial photogrammetry): visually rich, semantically empty, rights-restricted.
4. **Scene-graph/engine-native** (CARLA, Unreal/Unity SDKs, PLATEAU SDKs): consumer-side only.
5. **Descriptive network + procedural geometry** (OpenDRIVE + generators): matches R-NET conceptually; needs evidence on bridge/tunnel coverage.

## 5. Comparative evaluation
No benchmark was run. Qualitative (DEDUCED from verified descriptions):
| Aspect | Specialist pipelines | Planar lift | Photogrammetry mesh | OpenDRIVE-style |
|---|---|---|---|---|
| Accuracy documented | swissBUILDINGS3D +/-30-50 cm; 3DBAG Dutch-specific | not stated | not stated | n/a |
| Planetary scalability | country-level shown | unknown | Google-scale proprietary | unknown |
| True 3D | buildings yes; terrain no | no | yes but unstructured | partly (elevation profile; stacking UNVERIFIED) |
| Provenance | dataset-level only | ID preserved 1:1 | none | none |
| Licensing | mixed GPL/permissive | GPL | restrictive | spec free, ASAM terms |
Planetary scalability, resources and costs: insufficient evidence in this survey.

## 6. Failure modes and limitations of existing systems
- Licence traps: GPL/AGPL/non-commercial tools in the best-quality slots (section 1 item 3).
- Country-specific data models (BAG IDs, LV95/LN02, EGID) do not generalise.
- Delivery formats lock-in: swissBUILDINGS3D in DWG/FileGDB/CityGML2; NYC in Multipatch/DGN.
- Exclusion rules hide gaps: 3DBAG drops fully underground and overlapping buildings (PUBLISHED), conflicting with R-3D underground needs.
- LoD2 reconstruction omits dormers/annexes (swissBUILDINGS3D page) so LoD3 detail is not supplied by any verified open national dataset.
- Maintenance risk: roofer funding stated only through 2026; the older roofer repo already archived; WorldWind maintenance cadence unknown.
- Terms drift: Google policy and EEA terms changed 2025-07-08; ASAM version moved to 1.9.0 in 2026-05.

## 7. Cross-system dependencies
Tool licence decisions touch WS14 (licence), WS19 (interop), WS16-18 (compile) and the choice of process boundary; the choice of exchange formats interacts with R-INT. 3D Tiles/glTF/meshoptimizer interplay (compression extensions) affects WS17 cost. No ownership conflicts identified because no workstream documents were read beyond REQUIREMENTS.md.

## 8. Recommended experiments and acceptance criteria (to be set before running)
1. Licence-boundary audit: for each tool in the catalog marked GPL/AGPL/NC, record whether it can sit behind a process boundary and what must be disclosed. Acceptance: signed-off table per tool by the licence workstream; unclear -> blocks use. (Non-advice.)
2. roofer on a non-Dutch region (e.g. a swiss tile with swissSURFACE3D points) compared with swissBUILDINGS3D. Acceptance: roof-plane RMSE and val3dity pass rate reported per tile, thresholds fixed first.
3. CSF vs another ground filter (SMRF, UNVERIFIED availability) on ISPRS benchmark and one 3DEP resource. Acceptance: ISPRS total/type I/II error reported, thresholds set before run.
4. Round-trip test of provenance through 3D Tiles 1.1 metadata / glTF extras: can per-property source ID, date, uncertainty survive? Acceptance: no field loss over a defined 20-field schema.
5. Overture GERS stability study across two releases for a fixed region. Acceptance: percent of IDs preserved/split/merged measured.
6. OpenDRIVE expressiveness fixture set: stacked interchange, bridge over road, tunnel under river. Acceptance: each fixture can/cannot be represented with documented reasoning.

## 9. Recommendations supported by evidence, and what genuinely requires new development (hypotheses)
No architecture or technology selection is made. Evidence strength is low-to-moderate because most sources were landing pages.
| # | Hypothesis: needs new development | Basis | Issue IDs (from REQUIREMENTS.md) | Confidence |
|---|---|---|---|---|
| 1 | Cross-source conflation with per-property provenance, uncertainty, independence tracking and stable-ID corrections layer | No surveyed system or standard carries it; GERS gives IDs only; 3DBAG gives dataset-level provenance | D1-D5, B3, C3 | High (80%) |
| 2 | Single geometry ownership / coherence resolver across road, bridge, tunnel, terrain, water, buildings | Specialist pipelines are per class; 3dfier does it only in 2.5D | A1,A2,A3,A5,A8,B6 | High (75%) |
| 3 | True-3D planetary representation not height-per-xy, including underground and stacked surfaces | Mapterhorn/3dfier are height-per-xy; 3DBAG excludes underground | A1,A3,A4,A8,B1 | High (75%) |
| 4 | Continuous parametric road/rail network inference from heterogeneous sources (alignment, banking, junctions) | Only OpenDRIVE as target description found; no verified open inference pipeline | A1,A2,A5,A7,A9,A11 | Medium (60%) |
| 5 | Global domain model (poles, antimeridian, oceans) separate from delivery tiles, with tiling-invariant geography | Not addressed in any verified source; 3D Tiles is a delivery hierarchy | B3,B4,E4 | Medium (60%) |
| 6 | Deterministic, content-addressed, incrementally rebuildable compile with frozen manifests | 3dbag-pipeline (Dagster) is an orchestration precedent; no determinism evidence | E2,E3,E7,D3 | Medium (55%) |
| 7 | Licence-aware product gating and share-alike/ML/derive tracking per property | Catalog exists in-project; no tool found | D1,D2,D4,D5 | Medium (60%) |
| 8 | Dynamic-state separation (snow only from observation) | Nothing surveyed addresses it | B7,C5 | Low-medium (50%; thin search) |
| 9 | Compact procedural/instanced representation with measured cost trade-off | meshoptimizer reuse likely for mesh side; procedural-form pipeline not found | E1,E5,E6 | Medium (50%) |
| 10 | Engine adapters | Cesium Native, PLATEAU SDKs show adapters are standard practice; reusable pieces exist | F1-F10 | Low need: likely largely Reuse/Adapt (55%) |
Candidates likely to be reusable rather than built (HYPOTHESIS): GDAL/PROJ/PDAL for ingest, CSF/other ground filters, meshoptimizer, cesium-native consumer side, val3dity/cjio for validation, roofer behind a process boundary, 3DBAG/Overture/swisstopo as data subject to licence review.

## 10. Unresolved questions
- Per-package CGAL licences; PROJ, USD, 3D Tiles repo licences (not shown on pages).
- COG, Zarr, IndoorGML, LandXML, IFC, OGC CDB status and licences (not read).
- Genuine evidence of OSM-to-OpenDRIVE generator quality for bridges/tunnels/stacked roads.
- Microsoft Flight Simulator, Google Earth, Esri CityEngine, Unreal/Unity terrain tools, NVIDIA Omniverse approaches.
- IGN France, German LoD2, Danish, Estonian, Viennese national programme details; PLATEAU data licence.
- Academic coverage: conflation, procedural world generation, LoD3, road/bridge/tunnel reconstruction, kinetic shape reconstruction; none verified.
- roofer behaviour on lower-density lidar; terms of swisstopo OGD; NYC licence.
- Whether the maintenance status of each repo is current (landing pages did not show release dates).

## 11. Primary-source references (all accessed 2026-12-03; licence of source in brackets where known)
- https://github.com/tordanik/OSM2World [MIT]
- https://github.com/CesiumGS/3d-tiles [licence not shown]
- https://github.com/tudelft3d/3dfier [GPL-3.0]
- https://github.com/3DBAG/roofer [GPLv3]; https://github.com/3DGI/roofer (archived 2024-11-12)
- https://github.com/3DBAG/3dbag-pipeline [Apache-2.0 or MIT]
- https://github.com/tudelft3d/cjio [MIT]; https://github.com/tudelft3d/val3dity [GPL-3.0]
- https://github.com/CesiumGS/cesium [Apache-2.0]; https://github.com/CesiumGS/cesium-native [Apache-2.0]
- https://github.com/gwaldron/osgearth [MIT]; https://github.com/NASAWorldWind/WorldWindJava [Apache-2.0]
- https://github.com/OSGeo/gdal [MIT]; https://github.com/OSGeo/PROJ [licence not shown]; https://github.com/PDAL/PDAL [BSD, via LICENSE.txt]
- https://github.com/CGAL/cgal ; https://doc.cgal.org/latest/Manual/license.html
- https://github.com/zeux/meshoptimizer [MIT]
- https://github.com/colmap/colmap [BSD]; https://github.com/cdcseacave/openMVS [AGPL-3.0]; https://github.com/cnr-isti-vclab/meshlab [GPL-3.0]
- https://github.com/graphdeco-inria/gaussian-splatting (and raw LICENSE.md) [Inria/MPII non-commercial research licence]
- https://github.com/PixarAnimationStudios/OpenUSD [licence not shown]
- https://www.ogc.org/standards/citygml/ ; https://www.ogc.org/standards/i3s/ ; https://www.ogc.org/standards/geopackage/ [All Rights Reserved footer]
- https://www.khronos.org/gltf/ ; https://www.asam.net/standards/detail/opendrive/
- https://docs.3dbag.nl/en/ [CC BY 4.0 per footer]
- https://www.swisstopo.admin.ch/en/landscape-model-swissbuildings3d-3-0-beta
- https://github.com/Project-PLATEAU [per-repo licences]
- https://registry.opendata.aws/usgs-lidar/ ; https://github.com/hobuinc/usgs-lidar ; https://www.usgs.gov/3d-elevation-program/topographic-data-quality-levels-qls (all seen as search results only; pages not opened)
- https://developers.google.com/maps/documentation/tile/3d-tiles ; https://developers.google.com/maps/documentation/tile/policies
- https://github.com/carla-simulator/carla [MIT code, CC-BY assets]; https://github.com/eclipse-sumo/sumo [EPL-2.0]
- https://github.com/OvertureMaps/overturemaps-py [MIT]; https://docs.overturemaps.org/
- https://arxiv.org/abs/2307.11914 ; https://building3d.ucalgary.ca/ [CC BY-NC-SA 4.0, per search result]
- https://doi.org/10.3390/RS8060501 (abstract-level only)
- https://protomaps.com/blog/mapterhorn-terrain/ ; https://source.coop/mapterhorn/mapterhorn (search results; not opened)
- NYC: https://catalog.data.gov/dataset/3-d-building-model ; https://www.nyc.gov/assets/planning/download/pdf/data-maps/open-data/nyc-3d-model-metadata.pdf (search results; not opened)
- Virtual Singapore: https://www.tech.gov.sg/technews/5-things-to-know-about-virtual-singapore/ (search result; not opened); https://en.wikipedia.org/wiki/Virtual_Singapore (secondary)
- Failed fetches: docs.ogc.org/is/20-010 (too large), usgs.gov/3d-elevation-program (timeout), ogc.org glTF and COG pages (404), City3D/Building3D/Points2Surf GitHub guesses (404).
