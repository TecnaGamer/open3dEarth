# RESEARCH REPORT: Interoperability catalog review, capability gaps and open architectural questions

- Task: R-019b   Workstream: WS19 (R-INT, R-ENG)   Author model: claude-opus-5-5   Date: 2026-12-03
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION
- Role: research reviewer/analyst. Inputs: AGENTS.md, REQUIREMENTS.md, requirements/traceability.md (issue headings and section F),
  R-019 report and YAML. R-001a/b, R-003 and other reports were not read (per brief), so overlap with them has not been checked.
- Method tags on PUBLISHED claims: **RAW** = exact text fetched from the steward's site or repo and searched locally; **WF** = WebFetch
  small-model summary of a primary page; **API** = GitHub REST metadata (SPDX detection is a pointer, not a licence reading);
  **SEARCH** = web-search summary (secondary, low weight). Machine-readable corrections: `research/reports/R-019b-catalog-corrections.yaml`.
- No dataset downloads, installs, accounts or third-party code execution. Licence readings are **not legal advice**.
- Nothing here selects a format, renderer, CRS or index (AGENTS.md rule 5). Section 4b lays out options and does not decide.

## 1. Executive summary
- I re-checked 14 catalog entries against primary sources. VERIFIED: glTF 2.0.1, GeoPackage 1.4.0, Cesium for Unreal. PARTIAL (core facts right; licence, maturity or date corrected or filled): 3D Tiles 1.1, I3S, CityGML 3.0, OpenUSD, COPC. MISMATCH: EXT_meshopt_compression (misread "mode 1"), OpenDRIVE (wrong licence, scope understated) and the "3D Tiles Next" stub. FILLED: EXT_structural_metadata, EXT_mesh_gpu_instancing, KTX2, CityJSON. All labelled PUBLISHED, with RAW, WF or API tags.
- Licence questions resolved from the primary text (not legal advice). 3D Tiles spec: CC BY 4.0. I3S spec: CC BY-ND 4.0, implementation unrestricted, modified copies may not be redistributed. CityGML 3.0 and GeoPackage: the OGC copyright-only licence, no patent grant. OpenUSD code: TOST 1.0 (Apache 2.0 with a different trademark section). OpenDRIVE 1.9.0: "unlimited license to use". IFC 4.3 formal releases: CC BY-ND 4.0.
- Still unresolved: the licence of the AOUSD Core Spec 1.0 text, and COPC (the page says "All rights reserved" but the site repo is MIT).
- New facts that matter for decisions:
  - glTF extensions: KHR_meshopt_compression is a Release Candidate. EXT_structural_metadata and EXT_mesh_features show status "Draft" in the CesiumGS fork. Khronos publishes no glTF 2.1, yet 3D Tiles 2.0 (in development) is built on "glTF 2.1".
  - Time support: 3D Tiles 1.1 has no time-dynamic content. I3S 1.10 has `timeInfo`. CityGML 3.0 has Dynamizer and Versioning modules.
  - IFC 4.3.x has no IfcTunnel entity.
  - LAS 1.5 now exists (COPC 1.0 is defined against LAZ 1.4).
  - Lanelet2 treats z as secondary.
- Capability finding (DEDUCED from the verified features): no single standard carries all four project needs (stacked surfaces, underground volumes, provenance/uncertainty, dynamic layers). Semantic models (CityGML 3.0, IFC 4.3) carry spaces and volumes. Streaming formats (3D Tiles, I3S) carry meshes plus generic metadata. Road formats (OpenDRIVE, Lanelet2) carry networks. None of them defines the provenance classes R-SRC requires. This supports R-INT's "no single format sufficient". It does not choose a format.
- Recommendation: insufficient evidence to decide any of the 8 questions. Section 8 lists experiments with acceptance criteria set before any run.

## 2. Requirements and problem IDs
- Drivers: R-INT (all F issues), R-ENG (B2, C4, F1-F10). Also in scope: R-3D (A1, A3, A4, A8, B1), R-NET (A1, A2, A5, A7, A9, A11), R-SRC (D1-D5, B3, C3), R-DYN (B7, C5), R-GLB (B3, B4, E4), R-OFF (E1, E5, E6), R-LIC (D1, D2, D4, D5), R-DET (E2, E3, E7).
- Invariants this review tests standards against (DEDUCED from REQUIREMENTS.md):
  - I1: the canonical world stays independent of any engine or export format.
  - I2: one geometry owner per physical surface or volume (R-COH), and that ownership must survive export.
  - I3: identities stay stable across tiling and LOD (R-SRC corrections, R-GLB "tiling never changes geography").
  - I4: provenance class and "missing ≠ 0" survive export.
  - I5: persistent geometry stays separate from dynamic conditions.
  - I6: section F engine limits live only in adapters.

## 3. Existing research and implementations (verified this session)
Full rows are in the corrections YAML. Key primary facts follow.
- **glTF 2.0.1** (2021-10-11, RAW). The Khronos repo has only 1.0 and 2.0 spec folders (API). Base POSITION is 3×FLOAT, and quantization relies on node transforms (KHR_mesh_quantization, RAW).
- **glTF extensions.**
  - EXT_meshopt_compression: Ratified. Filters restrict byteStride, "effectively prohibits storing interleaved data". "Mode 1 only supports triangle list storage; indices of other topology types can be stored using mode 2" (RAW). R-019 misread this.
  - KHR_meshopt_compression: Release Candidate. Adds a COLOR filter. Must not share a bufferView or buffer with EXT_meshopt (RAW).
  - KHR_texture_basisu: Ratified. Uses ETC1S+BasisLZ or UASTC+Zstd, with a PNG/JPEG fallback or extensionsRequired (RAW).
  - KTX 2.0 (rev 2.0.4, 2025-02-20): mips are stored smallest-first "for streaming" (WF).
  - EXT_mesh_gpu_instancing: Ratified. Per-instance T/R/S plus custom attributes. No per-instance material or animation. No fallback (RAW).
  - EXT_structural_metadata and EXT_mesh_features: CesiumGS fork, status Draft. They provide property tables, attributes and textures, and feature IDs (RAW).
- **3D Tiles 1.1**: OGC Community Standard 22-025r4, approved 2022-12-17, published 2023-01-12 (RAW).
  - glTF is the primary content; b3dm, i3dm, pnts and cmpt are deprecated. Implicit quadtree/octree tiling with subtrees.
  - Metadata is core and supports noData, offset/scale and enums (RAW).
  - The CRS is "often" ECEF but this is not required. Region bounding volumes use EPSG:4979 in radians. An S2 bounding-volume extension exists.
  - No time-dynamic content (WF). 3D Tiles 2.0 is "Currently in development" and covers vector tiles, voxels, time-dynamic tiles, AEC and splats on glTF 2.1 (RAW).
- **I3S**: OGC CS 1.3 (17-014r9). The community spec has moved on to 1.10 and point cloud 2.x (RAW).
  - Layer types: 3D object, integrated mesh, point, point cloud, building.
  - Bounding volumes: MBS/OBB. Node pages. Draco geometry.
  - Global mode allows only EPSG 4326 or 4490, with vertex offsets in metres. Vertical CRS can be ellipsoidal or gravity-related.
  - v1.10 adds `timeInfo` and `rangeInfo` (RAW).
- **CityGML 3.0** Part 1 (20-010, v3.0.0, published 2021-09-13, RAW).
  - 17 modules, including Relief, Transportation, Bridge, Tunnel, WaterBody, PointCloud, Dynamizer and Versioning.
  - "four predefined Levels of Detail (LOD 0-3)" for both outdoor and indoor.
  - Space, OccupiedSpace and UnoccupiedSpace concepts. The DTM is the boundary between over- and underground space. ADE extension mechanism (RAW).
- **CityJSON 2.0.2** (2026-03-27, CC0 repo, API): a JSON encoding of a *subset* of CityGML 3.0.0 (RAW).
- **IFC 4.3.x** (buildingSMART):
  - Present: alignment with cant, road, railway, bridge, marine facility, earthworks, geotechnical strata, boreholes, map conversion and projected CRS.
  - Absent: IfcTunnel (API tree).
  - Formal releases are CC BY-ND 4.0 (RAW). ISO identity not confirmed (iso.org 403).
- **OpenDRIVE 1.9.0** (spec edition 2026-05-08, RAW).
  - Static road network, including georeferencing (cl. 8.5), road elevation methods, CRG surfaces, lane layers and groups, direct and virtual junctions, junction elevation grid, objects, tunnels (13.11), bridges (13.12) and railroads (cl. 15).
  - Licence: "unlimited license to use" (RAW).
  - The OpenX suite is "in maintenance mode" (WF).
- **Lanelet2 1.2.3** (BSD-3-Clause): points, linestrings, lanelets, areas and regulatory elements, with osm-XML IO.
  - "Lanelet2 assumes that maps are layed out in the x-y plane". z is used to tell crossings from intersections, and a "2.5D" layer-index hack is allowed (RAW).
- **OpenUSD v26.11.1** (TOST 1.0, RAW).
  - Composition arcs, payloads, timeSamples, value clips and file-format plugins (WF).
  - No geospatial content on the intro page.
  - AOUSD Core Spec 1.0 ratification was announced 2025-12-17 (SEARCH, secondary). It excludes materials, physics and domain vocabularies (WF).
- **Point clouds.**
  - COPC 1.0: LAZ 1.4, PDRF 6-8, EPT-keyed hierarchy (WF).
  - LAS 1.5 R00 (2025-08-26, API). Its TOC lists PDRF 6-10 and a required WKT CRS record (WF).
  - E57 (ASTM E2807, via the libE57Format README): points, attributes and images.
- **Engine and adapter implementations.**
  - cesium-native (Apache-2.0) is the shared C++ core for Cesium for Unreal (v2.32.0), Unity (v1.27.0) and Omniverse. Its engine seam is `IPrepareRendererResources`: prepareInLoadThread (async), prepareInMainThread, free, and attach/detach raster (RAW).
  - Unity glTFast (Apache-2.0) supports basisu, meshopt, gpu_instancing and quantization (RAW).
  - Godot: runtime glTF load/save through GLTFDocument, with a GLTFDocumentExtension hook API and KHR_texture_basisu via its KTX extension. No meshopt, instancing or draco strings were found in the core glTF document code (DEDUCED from two files only).
  - Blender bundles the Khronos glTF IO.
  - Unreal: Interchange "can be used at runtime" with a customisable pipeline (WF, UE 5.9 docs). Large World Coordinates use 64-bit doubles and are marked Beta (WF).
  - osgEarth is MIT (Pelican Mapping, C++17, OSG and GDAL).

## 4. Candidate approaches (from R-019, kept as categories; not ranked)
- Delivery families:
  - (a) tileset + glTF (3D Tiles)
  - (b) layer tree + buffers (I3S)
  - (c) single-file range archives (PMTiles, COPC, FlatGeobuf, COG)
  - (d) tile APIs (OGC API - Tiles)
  - (e) chunked arrays (Zarr)
- Semantic interchange families:
  - (f) city/infrastructure models (CityGML 3.0/CityJSON, IFC 4.3)
  - (g) road networks (OpenDRIVE, Lanelet2)
  - (h) scene composition (OpenUSD)
- Adapter patterns seen:
  - (P1) shared native streaming core plus a thin engine seam (cesium-native)
  - (P2) engine-native importer with extension hooks (Godot GLTFDocumentExtension, UE Interchange pipelines, glTFast)
  - (P3) offline conversion into an engine's own asset format (Blender to glTF, then Godot import; Datasmith, not verified)

### 4a. Capability matrix against project needs (DEDUCED from the verified features unless marked)
"Carries" means the standard has a native construct. "Generic" means only through free-form metadata or extensions. "No" means no construct was found in the sources checked. A blank in the evidence means it was not checked.

| Standard | Stacked surfaces (A1, A2, A5, A6) | Underground / volumes (A3, A4, B5) | Provenance / uncertainty (D1-D5, R-PRG) | Dynamic layers (B7, C5) | Where it cannot represent the need |
|---|---|---|---|---|---|
| glTF 2.0 + exts | Carries arbitrary triangle meshes; no surface-ownership or adjacency semantics | Surfaces only; closed meshes possible but no solid or space semantics | Generic (EXT_structural_metadata, Draft) | Node animation only | Float32 positions need local frames (B4, E4). No topology, so deck-to-ground continuity cannot be asserted (A2). No ownership (R-COH). |
| 3D Tiles 1.1 | Carries meshes; implicit tiling splits content | No voxels in 1.1 (2.0 draft lists voxels) | Generic metadata with noData (supports "missing ≠ 0") | **No** (tilesetVersion only); 2.0 draft has time-dynamic | Tiles are a delivery hierarchy, not geographic domains; seams are the producer's job (E4). Geometric-error LOD is visual, not physical (E5, F1 collision readiness). |
| I3S 1.3 / 1.10 | Carries meshes (3D object, integrated mesh) | No volume layer type | Generic attributes | `timeInfo` start/end per layer (1.10, community spec, not OGC 1.3) | Global mode is geographic 4326/4490 only (pole/antimeridian behaviour unverified, B3). ND licence blocks redistributing a modified spec. |
| CityGML 3.0 / CityJSON | Carries: Bridge, Transportation traffic spaces, Relief as separate features | Carries: Tunnel, OccupiedSpace/UnoccupiedSpace, WaterBody, DTM as the over/underground boundary | Generic plus ADE; Versioning (histories) | Dynamizer (time series, sensors) | LOD 0-3 is semantic, not a streaming LOD (E1, E5). No parametric road alignment (clothoid, banking) was confirmed (HYPOTHESIS gap for A7, A9). CityJSON covers only a subset. |
| IFC 4.3 | Carries alignment (with cant), road, rail, bridge, earthworks | Geotechnical strata, boreholes, earthworks; **no IfcTunnel** (A3, A4) | Property sets (generic) | | Local engineering CRS via IfcMapConversion (B3, B4 planetary scale unaddressed). Project-scale files. |
| OpenDRIVE 1.9 | Carries roads with elevation; junction elevation grid; bridges and tunnels as objects | Tunnel objects along roads, not bore solids | No | **No** (static; dynamics in OpenSCENARIO) | No terrain, buildings or water (B1, C1, B5). Single XML file, not tiled (E1, E5). Superelevation not confirmed in the 1.9 TOC. |
| Lanelet2 | Carries via 3D points; "2.5D" layer index allowed | No | Tags (generic) | No | z treated as secondary, which risks A1 and A6 grade-separation errors. Not a formal standard. Lane-level only. |
| OpenUSD | Carries arbitrary geometry plus composition | Generic schemas | Custom attributes/schemas | timeSamples, value clips | No geospatial or CRS construct seen in core docs (B3, B4). The Core Spec 1.0 licence text is unresolved. |
| Heightfield / raster (COG, GeoTIFF; quantized-mesh UNVERIFIED) | **No** (one z per xy) | No | Generic bands/tags | Separate rasters per time | Cannot represent overhangs, tunnels, stacked decks or vertical cliffs (A1, A3, A8, B1). Feeds the B2/F5 engine hole rules. |
| Point clouds (LAS 1.5, COPC, E57) | Observations, not a world model | Observations | Per-point classification and extra bytes (generic) | Per-acquisition files | They are evidence inputs (D3), not export targets for canonical geometry. |
| Zarr (not re-checked) | No | N-d arrays could hold voxel fields (generic) | Generic | Time as an array dimension | Not a geometry standard. |

Key DEDUCED conclusions:
- Stacked surfaces are carried natively only by mesh formats (as untyped triangles) and by semantic models (as typed features). No standard carries the project's ownership invariant (I2). That invariant must be enforced in the canonical model and checked on export.
- Underground volumes as first-class spaces appear only in CityGML 3.0 (tunnels and spaces) and IFC 4.3 (strata and earthworks, but no tunnels).
- No standard defines R-SRC's provenance classes (measured, corroborated, inferred, procedural, unknown) or shared-origin dependence. All of them would carry a project-defined schema through generic metadata. Whether a consumer can read it depends on publishing that schema.
- Dynamic layers: native in CityGML (Dynamizer), USD (time samples) and I3S 1.10 (timeInfo). Absent in 3D Tiles 1.1 and OpenDRIVE.

### 4b. The eight open questions from R-019 (analysis; no decisions)

**Q1. Which streaming family fits R-OFF offline-first compile, and at which layer?**
- Evidence:
  - 3D Tiles and I3S both assume a pre-built hierarchy of bounding volumes plus content, which is compatible with offline compile (PUBLISHED).
  - Range-request single files (COPC, PMTiles, FlatGeobuf) need only static hosting (R-019 WF).
  - OGC API - Tiles is a service interface over tile matrix sets (R-019 WF).
  - Zarr chunks arrays (R-019 WF).
- Options:
  - (A) One mesh tileset family for all geometry, with vector and raster delivered separately.
  - (B) Per-domain families: meshes as tilesets, networks as vector archives, fields as chunked arrays, points as COPC.
  - (C) A project-internal compiled container, with standards produced only by export adapters.
- Tradeoffs:
  - A: least client code, but forces networks and fields into mesh metadata, and ties LOD to visual geometric error (E5 collision readiness).
  - B: each domain gets a fitting index, but brings several clients and cross-file identity sync (I3).
  - C: maximum control and the ability to retain procedural/instanced forms (R-OFF), but every consumer then needs an adapter, and R-INT is only met through exports.
- Deciding experiment: E-INT-3 (section 8).

**Q2. Is a semantic model (CityGML/CityJSON) a canonical store, an export, or both?**
- Evidence:
  - CityGML 3.0 is a conceptual model with multiple encodings, Space semantics, LOD 0-3 and ADEs (RAW).
  - CityJSON encodes only a subset (RAW).
  - R-ENG requires engine independence, and R-COH requires a single owner per surface. CityGML does not define the project's ownership or provenance rules (DEDUCED).
- Options:
  - (A) Canonical = a CityGML 3.0 conceptual model plus a project ADE.
  - (B) Canonical = a project model, with CityGML/CityJSON as one export.
  - (C) A project model whose vocabulary is *aligned* to CityGML classes (with a mapping table), without adopting its encoding.
- Tradeoffs:
  - A: reuses a mature vocabulary, but inherits a semantic LOD that conflicts with procedural refinement (R-PRG). ADE tooling uncertainty.
  - B: freedom, with a round-trip loss risk.
  - C: a middle path whose cost is maintaining the mapping.
- Deciding experiment: E-INT-1 round-trip of the stacked-interchange and tunnel fixture.

**Q3. OpenDRIVE, Lanelet2, both, or neither for R-NET export?**
- Evidence:
  - OpenDRIVE 1.9 carries reference-line geometry (line, spiral, arc, parametric cubic), elevation, lanes, junctions with an elevation grid, tunnels, bridges, railroads and georeferencing. It is static only, and its licence is "unlimited license to use" (RAW).
  - Lanelet2 is lane-level and routing-oriented. z is secondary, and "2.5D" layer indices are allowed (RAW).
  - IFC 4.3 has IfcAlignment with cant (API).
  - None of them carries terrain coupling (A5 grading).
- Options:
  - (A) OpenDRIVE only.
  - (B) Lanelet2 only.
  - (C) Both, generated from one canonical network.
  - (D) IFC 4.3 alignment for engineering consumers, plus one of the above.
  - (E) Neither; a project network format with documented schema.
- Tradeoffs:
  - OpenDRIVE fits driving simulators and carries analytic curves (A7, A9). The OpenX "maintenance mode" is a stewardship risk (WF).
  - Lanelet2's z handling risks A1/A6 misclassification.
  - C doubles conformance work.
  - E fails R-INT unless also exported.
- Deciding experiment: E-INT-2.

**Q4. Unclear-licence specs: which are acceptable under R-LIC, and who decides?** (not legal advice)
- Resolved readings:
  - 3D Tiles: CC BY 4.0 (repo); OGC copy under ogc.org/license.
  - I3S: CC BY-ND 4.0. Implementation is unrestricted; modified copies of the spec may not be redistributed. Note the LICENSE.md vs README version mismatch (3.0 vs 4.0).
  - CityGML 3.0 and GeoPackage 1.4.0: the OGC License Agreement (copyright licence to implement/copy/modify/distribute with notices; no patent rights).
  - OpenUSD code: TOST 1.0.
  - OpenDRIVE 1.9.0: "unlimited license to use", unrestricted distribution.
  - IFC 4.3 formal releases: CC BY-ND 4.0.
  - Khronos specs (glTF, KTX): conditional copyright to reproduce unmodified; no patent rights unless you become an Adopter.
- Unresolved: COPC (page "All rights reserved" vs MIT site repo); AOUSD Core Spec 1.0 text licence; LAS 1.5 terms; E57 (ASTM, normally sold, UNREACHABLE).
- Note (DEDUCED): spec-text licences mostly govern copying the *document*. Implementing a format is a separate question that turns on patents. Several of these licences explicitly convey no patent rights, so "implementation freedom" is not established by them.
- Options for who decides:
  - (A) the R-014 licensing workstream, with user sign-off;
  - (B) a qualified legal reviewer;
  - (C) the user directly.
- Deciding step: an R-014 follow-up comparing implementation and patent statements (OGC IPR policy, Khronos IP policy, ASAM terms) rather than document licences.

**Q5. How to weight non-OGC formats (Zarr, PMTiles, FlatGeobuf, MVT, COG) against OGC standards under R-INT?**
- Evidence:
  - R-INT asks for "open documented standards". The R-019 rows show community specs with permissive repo licences but no formal steward (R-019 WF; not re-checked here).
  - OGC's own I3S is ND-licensed, while CityJSON is CC0 (RAW). So formal status and openness are not the same thing.
- Options:
  - (A) Formal-steward requirement.
  - (B) Openness criteria: public spec, a permissive or no-derivatives text licence, no known royalty, two or more independent implementations, versioned spec.
  - (C) Per-role tiers: standards for exchange, community formats for delivery.
- Tradeoffs: A excludes the de facto delivery formats; B needs evidence per format; C can blur R-INT.
- Deciding step: score each format on the B criteria with primary evidence. This is a desk task, not a lab task.

**Q6. Which time/dynamic representation is in scope for the export contract?**
- Evidence: CityGML Dynamizer and Versioning (RAW); USD timeSamples and value clips (WF); I3S `timeInfo` (RAW); 3D Tiles 1.1 none, 2.0 draft only (RAW); OpenSCENARIO is not verified.
- R-DYN requires persistent geometry to stay separate from conditions, and snow only from observation (B7).
- Options:
  - (A) No dynamic export in v1; conditions stay canonical-only.
  - (B) Condition layers exported as separate time-indexed datasets keyed to stable IDs (format-neutral).
  - (C) Use each target's native time mechanism.
- Tradeoffs:
  - A is simplest, but adapters then invent their own.
  - B keeps I5 and needs a key-stability guarantee (I3).
  - C maximises native support but fragments semantics, and some targets have none.
- Deciding experiment: E-INT-4.

**Q7. Does the adapter list need verified support before selection?**
- Evidence:
  - Verified this session: Cesium for Unreal and Unity (Apache-2.0, 3D Tiles via cesium-native); Unity glTFast extension support; Godot runtime glTF and its hook API, KTX only (no meshopt or instancing found in core files); Blender glTF IO bundled; UE Interchange usable at runtime; UE LWC doubles (Beta).
  - BeamNG facts exist only as BNE-reported F1-F9 constraints.
  - Datasmith is unverified.
- Options: (A) verify before listing; (B) list as candidates, and verify before any adapter design gate; (C) choose two structurally different reference consumers for conformance testing.
- Tradeoffs: verification costs desk time, while unverified lists invite assumptions (rule 2). C reduces the risk of over-fitting to one engine (R-ENG).
- Deciding experiment: E-INT-5.

**Q8. Should the SDK/adapter-API catalog be a separate task?**
- Evidence: this review found three adapter patterns (P1-P3). Each engine's runtime-import surface differs (RAW/WF above). The scope of mapping section F constraints is large.
- Options: (A) a separate discovery task; (B) fold it into WS18/19 design; (C) defer until the canonical model draft exists.
- Tradeoffs: A risks cataloguing without contract context. C risks the contract being designed without engine reality. The section 9 contract-input list can serve as the scoping document for A.

## 5. Comparative evaluation
- Licensing: see Q4.
- Planetary scalability (DEDUCED from PUBLISHED features):
  - 3D Tiles ECEF/region plus the S2 extension and I3S global mode address global extent. Pole and antimeridian behaviour is not verified for either (B3).
  - glTF float32 needs local frames (E4, B4).
  - IFC and OpenDRIVE are project-scale with local or georeferenced frames.
- Complexity: not measured. Accuracy, quality and resources: not measured (no LOCAL-MEASURED data). A full comparison needs E-INT-1 to E-INT-5.

## 6. Failure modes and limitations
- Some facts rest on WF summaries (the OpenDRIVE product page, COPC, KTX, UE pages, OpenUSD intro). RAW quotes are reliable; WF wording is not.
- Unreachable sources: buildingSMART docs (Cloudflare), iso.org, astm.org and asprs.org (403/404). IFC facts therefore come from the official GitHub repo tree, where entity *absence* (IfcTunnel) is DEDUCED from a file search.
- The EXT_structural_metadata "Draft" status comes from the 3d-tiles-next branch README. Ecosystem practice may treat it as stable; this is unresolved.
- AOUSD ratification is known only from a secondary search summary.
- CityGML was read from the first 3 MB of 20-010 only. Part 2 and the Transportation details (linear and clothoid representation) were not read, so the "no parametric alignment" gap is a HYPOTHESIS.
- Agreement between this review and R-019 is not independent where the same pages were used (rule 4). The licence corrections come from different primary texts (repo LICENSE files and spec front matter).

## 7. Cross-system dependencies
- WS14 (R-014 licensing): owns the Q4 decision. Patent and implementation questions are outside document licences.
- WS02 / R-SRC: provenance schema design. Every export carries it only as generic metadata.
- WS15 (geodesy/indexing): delivery tiles must not become geographic domains (R-GLB). Both 3D Tiles and I3S embed CRS choices.
- WS03/04 (networks): OpenDRIVE and Lanelet2 mapping. A11 and F9 navgraph constraints.
- WS13 (dynamic): Q6.
- WS16-18 (compile, storage, streaming): Q1 and R-OFF.
- Ownership conflict risk (DEDUCED): if a delivery format is allowed to define tiles, LOD or IDs, it becomes a second owner of identity (I3 violation).

## 8. Recommended experiments and acceptance criteria (set before running; none run)
All of these need synthetic fixtures (R-VAL) and, where third-party validators or converters would be run, coordinator authorisation (AGENTS rule 7).
- **E-INT-1 Semantic and mesh round-trip.**
  - Fixture: a synthetic stacked interchange (3 levels), a bridge deck meeting ground, a tunnel with portal, and an underground volume.
  - Export to each candidate (3D Tiles 1.1 + glTF metadata, CityGML 3.0 or CityJSON, IFC 4.3, OpenUSD) and re-import.
  - Pass:
    - 100% of feature IDs preserved;
    - max geometric deviation at or below a threshold the user sets before the run (rule: not derived from results);
    - surface and volume ownership recoverable for every element;
    - the provenance class and noData preserved for every element;
    - schema validator passes.
  - Report per-standard losses mapped to A1, A2, A3, A4.
- **E-INT-2 Network export.**
  - Fixture: a clothoid ramp with banking, a lane-count change, a 3-level grade separation, and a rail-over-road crossing.
  - Export to OpenDRIVE 1.9, Lanelet2 and IFC 4.3 alignment.
  - Pass:
    - curvature and banking error within a pre-set tolerance;
    - grade separations never routed as intersections (A1, A6);
    - lane topology isomorphic to the canonical graph (A7, A11).
- **E-INT-3 Delivery-family cost.**
  - One region in families A, B and C (Q1).
  - Measure bytes, request count, cold-start time and collision-readiness distance (E1, E5, F1) on fixed hardware.
  - Pass criteria to be set by the user before the run (the BNE numbers are not accepted targets).
- **E-INT-4 Dynamic separation.**
  - A snow and traffic layer keyed to stable IDs, exported via options A, B and C (Q6).
  - Pass: persistent geometry bytes are identical with and without the condition layers (hash equality), and the condition layers resolve 100% of their keys after a re-tiling (I3, I5).
- **E-INT-5 Adapter conformance.**
  - The same compiled fixture is consumed by two structurally different reference consumers (pattern P1 vs P2).
  - Pass: the section F style outcome tests, adapted per engine:
    - spawn-before-tile;
    - water-surface query;
    - hole/opening rendering;
    - lamp visibility across LOD;
    - out-of-domain height query returns "unknown", not a sentinel.
  - No canonical field may be added solely for one engine (I6).
- **E-INT-6 Precision.**
  - Round-trip vertex positions at the poles, the antimeridian and 8,848 m / -11,000 m elevations through each export frame scheme (ECEF + local, I3S global offsets, glTF float32 + node transforms).
  - Pass: error at or below a pre-set millimetre threshold (B3, B4, E4).

## 9. Recommendations supported by evidence
- Insufficient evidence to decide Q1-Q3 and Q5-Q8. Q4 can now go to R-014 with the primary readings above.
- Apply the corrections file to the R-019 catalog before anyone cites it. In particular: the OpenDRIVE licence and scope, the meshopt "mode 1" misreading, the 3D Tiles 1.1 Community Standard id and licence, the I3S ND licence, and the "3D Tiles Next" stub (now 3D Tiles 2.0, in development).
- **What an engine-adapter contract would need from the canonical model (inputs only; no design):**
  1. **Identity and versions:**
     - stable element IDs that do not depend on tile or LOD (I3);
     - release/manifest identity and content hashes (R-DET, E3);
     - schema version separate from cache version.
  2. **Frames:**
     - CRS identity with realisation and epoch;
     - per-chunk anchor in double precision plus a local frame (ENU or ECEF offset);
     - declared units, handedness and up-axis, so adapters can convert (glTF is Y-up per its spec: prior knowledge, not re-read here).
  3. **Geometry with ownership:**
     - each surface and volume with exactly one owner;
     - closed, oriented solids for volumes (tunnels, water, underground spaces);
     - openings and holes as canonical volumes, so adapters can map them to engine hole rules (B2, F5);
     - adjacency and continuity constraints at joins (A2 deck ends, E4 seams).
  4. **Render and physics separation:**
     - separate collision and render representations, or a flag saying which is which (F1, F2);
     - an error metric per LOD in metres plus a physical-validity flag, so adapters do not use visual LOD for collision.
  5. **Readiness hints:** per-chunk dependency lists and look-ahead priority data, so adapters can gate spawning or teleporting until support geometry is resident (F1, F2, E5).
  6. **Networks:** the lane and track topology graph with connectivity, traffic rules, grade-separation relations and analytic alignment (curvature, banking, width), with roughness separate (R-NET, A7, A11, F9).
  7. **Water:** water bodies as volumes with explicit surface definition (flat, sloped, tidal), so adapters can approximate them under engine water rules (B5, F4).
  8. **Semantics for engine-specific features:**
     - light emitters as semantic objects with photometric parameters (F6);
     - instancing intent (prototype + transforms) retained (R-OFF; EXT_mesh_gpu_instancing shows the per-instance material and animation limit);
     - surface material classes (physical) separate from appearance.
  9. **Textures and appearance:** source-quality textures with colour-space metadata, so adapters can transcode (KTX2/BasisU, DDS for F3) without the canonical model choosing an engine codec.
  10. **Queries:** a height/occupancy query contract that returns an explicit "unknown" or "outside domain" result, never a sentinel (F7: -64).
  11. **Provenance and licence:**
      - provenance class, confidence and source lineage per element;
      - licence and attribution per element and per product, so an adapter can refuse or attribute (R-SRC, R-LIC);
      - noData semantics (missing ≠ 0).
  12. **Dynamic layers:** condition layers keyed to stable IDs with validity intervals, kept physically separate from persistent geometry (R-DYN, B7, C5).
  13. **Domain metadata:** coverage extents, poles and antimeridian handling declared, so adapters with limited worlds (UE WORLD_MAX, F1 ±512 m collision) can partition without changing geography (R-GLB).
  14. **Engine-limit isolation:** adapter conformance tests reference canonical outcomes. Engine compatibility matrices (F8, F9) live in adapter specs only (I6).

## 10. Unresolved questions
- COPC spec-text licence (ask Hobu/copcio); AOUSD Core Spec 1.0 licence text; LAS 1.5 terms; E57 access terms; ISO 16739-1 identity for IFC 4.3.
- Is EXT_structural_metadata still Draft, and does 3D Tiles 1.1 normatively depend on it?
- When, if ever, will Khronos publish glTF 2.1 (3D Tiles 2.0 depends on it)?
- Does OpenDRIVE 1.9 still carry superelevation and lateral shape (not seen in the TOC)?
- Does CityGML 3.0 Transportation have parametric (clothoid) alignment?
- How do 3D Tiles region volumes and I3S global mode behave at the poles and antimeridian?
- Godot: meshopt and instancing support outside core files, and 3D Tiles plugins.
- Datasmith, OpenSCENARIO, Quantized Mesh, IndoorGML and OGC API Features/Coverages remain unverified.

## 11. Primary-source references (all accessed 2026-12-03; licence of each source as stated)
- glTF 2.0 spec: https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html (Khronos conditional copyright)
- EXT_meshopt_compression: https://github.com/KhronosGroup/glTF/blob/main/extensions/2.0/Vendor/EXT_meshopt_compression/README.md
- KHR_meshopt_compression: https://github.com/KhronosGroup/glTF/tree/main/extensions/2.0/Khronos/KHR_meshopt_compression
- KHR_texture_basisu: https://github.com/KhronosGroup/glTF/tree/main/extensions/2.0/Khronos/KHR_texture_basisu (Khronos copyright statement)
- KHR_mesh_quantization: https://github.com/KhronosGroup/glTF/tree/main/extensions/2.0/Khronos/KHR_mesh_quantization
- EXT_mesh_gpu_instancing: https://github.com/KhronosGroup/glTF/tree/main/extensions/2.0/Vendor/EXT_mesh_gpu_instancing
- EXT_structural_metadata / EXT_mesh_features: https://github.com/CesiumGS/glTF/tree/3d-tiles-next/extensions/2.0/Vendor
- KTX 2.0: https://registry.khronos.org/KTX/specs/2.0/ktxspec.v2.html ; KTX-Software LICENSE: https://github.com/KhronosGroup/KTX-Software/blob/main/LICENSE.md
- 3D Tiles repo: https://github.com/CesiumGS/3d-tiles (README, specification/README.adoc, specification/LICENSE.adoc CC BY 4.0, next/2.0/README.md)
- OGC 3D Tiles 1.1: https://docs.ogc.org/cs/22-025r4/22-025r4.html (OGC licence https://www.ogc.org/license)
- I3S: https://github.com/Esri/i3s-spec (README CC BY-ND 4.0; LICENSE.md; version_history.md; format spec)
- CityGML 3.0 Part 1: https://docs.ogc.org/is/20-010/20-010.html (OGC License Agreement; first 3 MB read)
- CityJSON specs: https://github.com/cityjson/specs (CC0-1.0)
- GeoPackage 1.4.0: https://docs.ogc.org/is/12-128r19/12-128r19.html (OGC License Agreement); draft copy https://www.geopackage.org/spec/
- OpenUSD: https://openusd.org/release/intro.html ; LICENSE.txt https://github.com/PixarAnimationStudios/OpenUSD (TOST 1.0)
- AOUSD Core Spec blog: https://aousd.org/uncategorized/foundations-of-open-3d-development-introducing-aousd-core-specification-1-0/ ; LF press (SEARCH only): https://www.linuxfoundation.org/press/alliance-for-openusd-announces-core-specification-1.0-the-universal-language-for-building-3d-worlds
- ASAM OpenDRIVE: https://www.asam.net/standards/detail/opendrive/ ; spec 1.9.0: https://publications.pages.asam.net/standards/ASAM_OpenDRIVE/ASAM_OpenDRIVE_Specification/v1.9.0/specification/index.html
- COPC: https://copc.io/ ; site repo licence https://github.com/copcio/copcio.github.io (MIT)
- LAS: https://github.com/ASPRSorg/LAS ; https://lasformat.org
- libE57Format: https://github.com/asmaloney/libE57Format
- IFC 4.3.x: https://github.com/buildingSMART/IFC4.3.x-development (README, LICENSE.md, docs/schemas tree)
- Lanelet2: https://github.com/fzi-forschungszentrum-informatik/Lanelet2 (BSD-3-Clause; lanelet2_core/doc/LaneletPrimitives.md)
- osgEarth: https://github.com/pelicanmapping/osgearth (MIT)
- Cesium for Unreal / Unity / Native: https://github.com/CesiumGS/cesium-unreal , https://github.com/CesiumGS/cesium-unity , https://github.com/CesiumGS/cesium-native (Apache-2.0)
- Unity glTFast: https://github.com/Unity-Technologies/com.unity.cloud.gltfast (Apache-2.0)
- Godot: https://github.com/godotengine/godot-docs (class_gltfdocumentextension.rst, available_formats.rst, runtime_file_loading_and_saving.rst); https://github.com/godotengine/godot/tree/master/modules/gltf
- Blender glTF IO: https://github.com/KhronosGroup/glTF-Blender-IO
- UE Interchange: https://dev.epicgames.com/documentation/en-us/unreal-engine/interchange-framework-in-unreal-engine ; UE LWC: https://dev.epicgames.com/documentation/en-us/unreal-engine/large-world-coordinates-in-unreal-engine-5
- Unreachable this session: buildingSMART docs site, iso.org/standard/84123, astm.org E2807, asprs.org LAS page.
