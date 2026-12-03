# Existing End-to-End World Reconstruction Systems

## Executive summary

**PUBLISHED — High confidence.** I screened more than 30 relevant systems, standards, national programs, datasets, and component pipelines, then examined the most relevant in depth. The strongest finding is that **substantial parts of the problem are already solved well enough that rebuilding them would be wasteful**, but no reviewed system delivers the complete target: open, planet-scale, semantically rich, deterministic, simulation-ready terrain + buildings + roads + stacked structures + tunnels + high-quality ground appearance. citeturn315198view0turn754635search12turn226447search1

The most reusable work is concentrated in TU Delft's ecosystem: **3dfier** already fuses semantic 2D topography with LiDAR into stitched terrain/roads/water/buildings and explicitly supports bridges; **Roofer/3DBAG** demonstrates fully automated LoD2 building reconstruction at country scale; **City4CFD** demonstrates watertight integration of terrain, semantic surfaces, and detailed buildings. The Netherlands' national 3D Basisvoorziening is especially important because it is a real government-scale example of buildings, terrain, roads, and water delivered as CityJSON/3D Tiles. citeturn754635search0turn482058search3turn754635search4turn987277search7

For interchange topology, lane connectivity, tunnels, and simulation semantics, however, these systems remain incomplete. **OpenDRIVE, SUMO, Lanelet2, CityGML, PDAL, CityJSON, 3D Tiles, and photogrammetry pipelines should be treated as reusable building blocks rather than evidence that the full reconstruction problem is solved.** citeturn747730search0turn747730search3turn747730search5turn754635search12turn434707search0

## Survey and source base

### Breadth screening

**PUBLISHED.** The screening set covered at least 36 materially relevant candidates or candidate families: 3dfier, City4CFD, Roofer, 3DBAG, Dutch 3D Basisvoorziening, CityGML, CityJSON/CityJSONSeq, 3DCityDB, val3dity, cjio, PLATEAU, PLATEAU SDKs, Helsinki 3D+, Germany LoD2-DE, swissBUILDINGS3D, OSM2World, osm2city, TerraGear, FlightGear scenery, CARLA OSM→OpenDRIVE, SUMO/netconvert, OpenDRIVE, Lanelet2, 3D Tiles, Entwine/EPT, PDAL, OpenDroneMap, COLMAP, OpenMVS, AliceVision/Meshroom, CGAL reconstruction packages, OpenTopography-hosted elevation/LiDAR, OpenStreetMap, national AHN/BAG-derived Dutch pipelines, commercial photogrammetric city meshes as comparison targets, and conventional GIS extrusion systems. The CityGML open-data catalog alone lists many national/city model programs, while the OGC and TU Delft ecosystems expose numerous interoperable implementations. citeturn869192search11turn754635search11turn987277search1

The commercial systems were useful mainly as comparison points. I found no evidence in the reviewed primary sources that a proprietary photogrammetric or digital-twin platform offers a legally reusable open pipeline satisfying your source-code, output portability, and planet-scale redistribution constraints; I therefore did not rank them as reuse candidates. **DEDUCED.** citeturn226447search2turn315198view0

### Source table

“Full text” means I was able to inspect the relevant primary page, repository, specification, or paper text in this research session. The label describes how claims from that source are used below.

| ID | Source | Organization / authors | Year/current status | Type | License / terms | Full text | Claim label |
|---|---|---|---|---|---|---|---|
| S1 | [3dfier paper, DOI 10.21105/joss.02866](https://doi.org/10.21105/joss.02866) | Ledoux et al., TU Delft | 2021 | Paper | Paper CC BY 4.0; software GPL-3.0 | Yes | PUBLISHED citeturn315198view0turn482058search1 |
| S2 | [3dfier repository](https://github.com/tudelft3d/3dfier) | TU Delft 3D Geoinformation | active; v1.5.0 surfaced | Code | GPL-3.0 | Yes | PUBLISHED citeturn482058search1turn637650search7 |
| S3 | [3dfier reconstruction docs](https://tudelft3d.github.io/3dfier/) | TU Delft | current docs | Documentation | software GPL-3.0 | Yes | PUBLISHED citeturn754635search0turn754635search1 |
| S4 | [City4CFD](https://github.com/tudelft3d/City4CFD) | TU Delft | current repo | Code / pipeline | AGPL-3.0 | Yes | PUBLISHED citeturn482058search2 |
| S5 | [Roofer](https://github.com/3DBAG/roofer) | 3DGI / TU Delft / Kadaster-funded | v1.0.0 stable; 1.1 beta activity in 2026 | Code | GPL-3.0 | Yes | PUBLISHED citeturn482058search3turn637650search6 |
| S6 | [3DBAG reconstruction paper, DOI 10.14358/PERS.21-00032R2](https://doi.org/10.14358/PERS.21-00032R2) | Peters et al. | 2022 | Paper | publication copyright; openly readable repository copy | Yes | PUBLISHED citeturn315198view1 |
| S7 | [3DBAG data/license](https://docs.3dbag.nl/en/copyright/) | TU Delft / 3DGI | current | Dataset | CC BY 4.0, attribution | Yes | PUBLISHED citeturn482058search4 |
| S8 | [Dutch 3D Basisvoorziening](https://www.kadaster.nl/zakelijk/producten/geo-informatie/3d-producten/3d-basisvoorziening) | Kadaster | updated 2026 | National dataset/service | CC BY 4.0 listing | Yes | PUBLISHED citeturn987277search6turn987277search7 |
| S9 | [CityGML 3.0](https://www.ogc.org/standards/citygml/) | OGC | 3.0 | Standard | OGC standard terms | Yes | PUBLISHED citeturn754635search11turn754635search12 |
| S10 | [CityJSON](https://github.com/cityjson/specs) | CityJSON / TU Delft community | active | Standard/encoding | specification CC0-1.0 | Yes | PUBLISHED citeturn987277search0 |
| S11 | [3DCityDB](https://github.com/3dcitydb/3dcitydb) | TUM + partners | stable 5.1.4 | Code / DB | Apache-2.0 | Yes | PUBLISHED citeturn191633search1turn488257search1 |
| S12 | [val3dity](https://github.com/tudelft3d/val3dity) | TU Delft | 2.7.0 released Aug. 2026 | Code | GPL-3.0 | Yes | PUBLISHED citeturn100731search0turn987277search5 |
| S13 | [Project PLATEAU](https://www.mlit.go.jp/plateau/en/) | Japan MLIT | ~250 cities stated by official site | National program | datasets/software under multiple open licenses including CC BY 4.0; dataset-specific check required | Yes | PUBLISHED citeturn482058search5turn482058search6 |
| S14 | [PLATEAU SDK](https://github.com/Project-PLATEAU) | Japan MLIT | active in 2026 | Code/tooling | many official SDKs MIT; VIEW Apache-2.0 | Yes | PUBLISHED citeturn869192search1turn869192search12 |
| S15 | [Helsinki 3D](https://www.hel.fi/en/decision-making/information-on-helsinki/maps-and-geospatial-data/helsinki-3d) | City of Helsinki | current | City model | CC BY 4.0 | Yes | PUBLISHED citeturn869192search4 |
| S16 | [OSM2World](https://github.com/tordanik/OSM2World) | OSM2World contributors | 0.4.0 numbered release; repo active | Code | MIT | Yes | PUBLISHED citeturn191633search5turn637650search5 |
| S17 | [TerraGear](https://terragear.org/) | FlightGear project | actively maintained source referenced by current FlightGear docs | Code/pipeline | GPL tools; some linked libraries LGPL per project docs | Yes | PUBLISHED citeturn488257search22turn488257search24 |
| S18 | [osm2city](https://gitlab.com/bartacruz/osm2city) | FlightGear community | maintained but older portions visible | Code | FlightGear-style GPL family; verify exact component before reuse | Yes | PUBLISHED citeturn226447search5turn488257search17 |
| S19 | [ASAM OpenDRIVE 1.9](https://publications.pages.asam.net/standards/ASAM_OpenDRIVE/ASAM_OpenDRIVE_Specification/latest/specification/index.html) | ASAM | May 2026 | Standard | broad use license stated by ASAM; copyrighted standard | Yes | PUBLISHED citeturn747730search0turn747730search1 |
| S20 | [SUMO / netconvert](https://eclipse.dev/sumo/docs/netconvert.html) | Eclipse Foundation / DLR ecosystem | current | Code | EPL-2.0 OR GPL-2.0-or-later, depending distribution/components | Yes | PUBLISHED citeturn747730search3turn100731search1 |
| S21 | [Lanelet2](https://kit-mrt.github.io/lanelet2-website/official/) | FZI / KIT ecosystem | active ecosystem | Code/HD map | BSD-3-Clause | Yes | PUBLISHED citeturn747730search5turn747730search6 |
| S22 | [3D Tiles 1.1](https://docs.ogc.org/cs/22-025r4/22-025r4.html) | OGC / Cesium contributors | 2023 standard | Streaming standard | specification CC BY 4.0 repository license | Yes | PUBLISHED citeturn226447search0turn226447search1 |
| S23 | [PDAL](https://pdal.io/) | PDAL project / Hobu contributors | 2.10.2, Jun. 2026 | Code | BSD | Yes | PUBLISHED citeturn637650search0turn637650search2 |
| S24 | [Entwine/EPT](https://entwine.io/) | Entwine project | mature but older release lineage | Code/point-cloud format | LGPL-2.1 | Yes | PUBLISHED citeturn434707search5turn434707search6 |
| S25 | [OpenDroneMap](https://github.com/OpenDroneMap/ODM) | OpenDroneMap | active | Code | AGPL-3.0 | Yes | PUBLISHED citeturn204515search0turn488257search5 |
| S26 | [COLMAP](https://github.com/colmap/colmap) | COLMAP contributors | active | Code | BSD-style; dependencies separately licensed | Yes | PUBLISHED citeturn204515search4 |
| S27 | [OpenMVS](https://github.com/cdcseacave/openMVS) | OpenMVS contributors | active | Code | AGPL-3.0 | Yes | PUBLISHED citeturn204515search5 |
| S28 | [AliceVision/Meshroom](https://github.com/alicevision/meshroom) | AliceVision contributors | active | Code | MPL-2.0 | Yes | PUBLISHED citeturn204515search6turn204515search7 |
| S29 | [OpenStreetMap copyright](https://www.openstreetmap.org/copyright) | OSM Foundation | current | Dataset | ODbL; attribution + share-alike database obligations | Yes | PUBLISHED citeturn747730search4 |
| S30 | [swissBUILDINGS3D 3.0 Beta](https://www.swisstopo.admin.ch/en/landscape-model-swissbuildings3d-3-0-beta) | swisstopo | Nov. 2026 beta | National dataset | swisstopo open-data terms; exact downstream terms require dataset-specific verification | Yes | PUBLISHED citeturn987277search12turn987277search13 |

### What the strongest systems actually do

**3dfier is the closest open system I found to the specific “multiple map layers must become one coherent physical surface” problem. PUBLISHED.** It takes topologically connected 2D polygons plus LAS/LAZ point clouds, classifies polygons as terrain, forest, water, roads, buildings, bridges/overpasses, and separation objects, lifts them using class-specific rules, then stitches adjacent polygons so that the output surface is intended to be watertight. Roads can be smoothed, water flattened, and bridges are explicitly treated differently from ordinary surfaces. citeturn754635search0turn754635search1turn664438view2

Its bridge logic is important but also exposes a limitation for your use case: the documentation expects input semantics including a `height_field` defining relative vertical levels; values above ground can identify bridges and negative values can identify below-ground features. **DEDUCED:** this means 3dfier is valuable when grade separation is already encoded, but it is not evidence that it can reliably *infer* an untagged flyover, rail-over-road relationship, or tunnel from contradictory raw sources. citeturn754635search2turn754635search3

**The Dutch 3D Basisvoorziening is the strongest national-scale proof that this family of methods is operational rather than purely academic. PUBLISHED.** Kadaster says its 3D products include terrain, roads, water, and buildings; terrain products are based on ground-level BGT data, with CityJSON for analysis and 3D Tiles for visualization. 3dfier's JOSS paper states that the software is used by Kadaster in creating the Dutch 3D base registration. citeturn987277search7turn315198view0

**Roofer/3DBAG is the strongest reusable building-specific pipeline. PUBLISHED.** Roofer takes a point cloud plus building roofprint and performs fully automatic LoD1.2/1.3/2.2 reconstruction, with CLI/library usage and CityJSONSequence output. The 3DBAG program has applied its reconstruction lineage to all roughly 10 million Dutch buildings. citeturn482058search3turn987277search10

The published 3DBAG evaluation reports RMSE to input points below 31 cm for 95% of LoD2.2 models and below 9 cm for 75%; all 10 million buildings were reconstructed in about 40 hours using 30 concurrent processes on a dual-Xeon E5-2650, 128 GB machine. **PUBLISHED.** The paper says computational cost scales approximately linearly with building count because buildings are processed independently. citeturn815645view0turn664438view1

**City4CFD is especially relevant for physical watertightness. PUBLISHED.** It generates terrain from point clouds, imprints semantic water/road/green-area surfaces, reconstructs or imports buildings, and describes its result as watertight with buildings and surfaces seamlessly integrated into terrain. It also exposes terrain thinning/smoothing and warns that high-density point clouds and good building classification matter for higher-detail reconstruction. citeturn754635search4turn754635search6

**PLATEAU is the strongest large national semantic-city-model program reviewed outside the Netherlands. PUBLISHED.** Japan's MLIT reports hundreds of city models, standardized around CityGML, with buildings, roads and semantic attributes; its tooling includes open-source converters and Unity/Unreal SDKs. The official FAQ says PLATEAU data and software are distributed under open-license frameworks including CC BY 4.0 and other licenses, with commercial use permitted subject to the actual dataset's terms. citeturn754635search10turn482058search6turn869192search1

**TerraGear + osm2city is the closest mature open flight-simulator analogue. PUBLISHED.** TerraGear converts elevation, vector land-cover, water/coastline and airport data into offline-built FlightGear scenery; osm2city procedurally creates plausible buildings, roads, power lines, piers and other objects from OSM. This demonstrates offline worldwide simulator-content generation, but its goals are visual/plausible flight scenery rather than centimeter-level road/bridge/tunnel physical reconstruction. citeturn181861view2turn226447search5

**OSM2World is a useful semantic/procedural generator but not a reconstruction authority. PUBLISHED.** It converts OSM directly into 3D outputs and is MIT licensed. It is attractive for understanding how to interpret the enormous variety of OSM tags into geometry and materials, but its source is principally OSM rather than a fused LiDAR/imagery/elevation solution. citeturn191633search5turn191633search6

**CARLA + SUMO + OpenDRIVE demonstrates a reusable road-network path, not a terrain-reconstruction solution. PUBLISHED.** CARLA can convert OSM to OpenDRIVE and generate road geometry; SUMO imports OSM and OpenDRIVE and can export OpenDRIVE; OpenDRIVE explicitly models road geometry, lanes, road objects, signals, and road-surface profiles. CARLA's own documentation warns about generated OSM roads ending at map boundaries and overlapping collision walls for separately mapped opposing directions, illustrating that syntactic conversion does not guarantee physical correctness. citeturn226447search7turn747730search3turn747730search1

## Ranked reuse candidates

The ranking is for **reuse value to this project**, not an overall software-quality ranking.

| Rank | Candidate | What it provides | License / obligations | Maturity | Evidence | Integration risk | Main failures addressed |
|---|---|---|---|---|---|---|---|
| 1 | **3dfier** | Semantic polygon + LiDAR lifting, road smoothing, bridge handling, stitched/watertight surface | GPL-3.0; input-data licenses remain separate | Mature, national deployment lineage; current v1.5.0 surfaced | High | Medium: code copyleft; assumes useful topology/semantics already exist | road/terrain seams, DSM contamination, bridge surfaces, water, cross-layer geometry citeturn754635search0turn637650search7 |
| 2 | **Roofer / 3DBAG workflow** | Fully automatic LoD2 building reconstruction + quality metrics | Roofer GPL-3.0; 3DBAG data CC BY 4.0 | Very strong; country scale, active development | Very high | Low–medium as standalone process | building geometry, roof detail, quality auditing, repeatable offline compilation citeturn482058search3turn664438view1 |
| 3 | **PDAL** | Point-cloud IO, classification, filtering, reprojection; SMRF/CSF ground classification | BSD | Very mature; 2.10.2 in 2026 | High | Low | trees/buildings contaminating terrain, LiDAR preprocessing, reproducible pipelines citeturn434707search0turn637650search2 |
| 4 | **CityGML + CityJSON** | Engine-independent semantic model/encoding for buildings, bridges, tunnels, terrain, transport, vegetation, water | Standards open; CityJSON spec CC0 | Mature standard/ecosystem | High | Medium: richer than rendering formats, but not a simulator-ready answer by itself | cross-engine semantics, LoD, feature typing, interchange between tools citeturn754635search12turn987277search0 |
| 5 | **City4CFD** | Watertight terrain + semantic surfaces + detailed buildings | AGPL-3.0 | Active research/production-quality research tool | High | Medium-high copyleft; CFD-specific assumptions | holes/intersections, terrain/building joins, water/roads imprinted into terrain citeturn754635search4turn754635search6 |
| 6 | **3DCityDB** | Proven semantic 3D object database implementing CityGML 3.0 | Apache-2.0 | Mature, stable 5.1.4 | High | Low–medium | semantic persistence, query, interchange, versioned offline products citeturn191633search1turn488257search1 |
| 7 | **SUMO netconvert + OpenDRIVE + Lanelet2** | Lane/junction topology, road-network conversion, simulation-oriented road semantics | SUMO EPL-2/GPL option; Lanelet2 BSD-3; OpenDRIVE use license | Mature | High | Medium: topology still depends on source quality | lane connectivity, junction semantics, simulator portability citeturn747730search3turn747730search5turn747730search0 |
| 8 | **3D Tiles** | Open engine-independent hierarchical streaming format for massive heterogeneous 3D | Spec CC BY 4.0 | International standard | High | Low as *delivery* format; wrong layer for authoritative topology | runtime streaming, heterogeneous LoD delivery, vendor independence citeturn226447search1turn226447search2 |
| 9 | **OpenDroneMap / COLMAP** | Image→camera poses→dense clouds/meshes/orthophotos/DTMs | ODM AGPL-3; COLMAP BSD with separately licensed deps | Mature | High | High at planetary scale; imagery rights and compute dominate | local high-detail reconstruction, imagery alignment, DTM/DSM generation citeturn204515search0turn204515search4 |
| 10 | **OSM2World** | Mature OSM semantic interpretation into procedural 3D | MIT; OSM data ODbL | Active and mature enough for reuse | Medium-high | Low code risk; high data/share-alike planning risk | procedural buildings/assets, OSM semantics, low-storage geometry generation citeturn191633search5turn747730search4 |

Two additional systems deserve targeted use rather than top-ten architectural weight. **Entwine/EPT** is proven for indexing extremely large point clouds and is useful for compiler-side source-data access; **val3dity** is a mature ISO-19107-oriented 3D geometry validator and should be evaluated instead of inventing basic solid-validity tests. citeturn434707search5turn100731search0

## What we should not build ourselves

1. **Do not build a generic LAS/LAZ point-cloud processing framework. PUBLISHED/DEDUCED.** PDAL already supplies readers, writers, reprojection, filtering, outlier handling, SMRF, CSF and many other processing stages under a permissive BSD license. Implement custom methods only where existing filters demonstrably fail your terrain cases. citeturn434707search0turn637650search2

2. **Do not build a new generic LoD2 roof reconstruction system before benchmarking Roofer. PUBLISHED/DEDUCED.** Roofer is fully automatic, actively funded/developed, reusable as CLI/library, and descends from the pipeline already applied to roughly 10 million buildings. Its recent release notes specifically describe deterministic fixes and roughly order-of-magnitude reductions in val3dity errors. citeturn482058search3turn637650search6

3. **Do not invent another semantic 3D-city interchange standard. PUBLISHED/DEDUCED.** CityGML 3.0 already models buildings, bridges, tunnels, construction, furniture, land use, relief, transportation, vegetation, and water; CityJSON offers a simpler JSON encoding of much of that model. This does **not** mean CityGML should necessarily be your internal authority, only that inventing equivalent exchange semantics from scratch would duplicate extensive standards work. citeturn754635search12turn987277search0

4. **Do not invent a generic massive-3D streaming hierarchy until 3D Tiles has been tested. PUBLISHED/DEDUCED.** 3D Tiles is explicitly designed for massive heterogeneous geospatial streaming and is vendor-independent at the standard level. Whether it is optimal for your exact packed world products remains an experimental question. citeturn226447search1turn226447search2

5. **Do not build your own basic 3D manifold/solid validator. PUBLISHED/DEDUCED.** val3dity already validates MultiSurface, CompositeSurface, Solid, MultiSolid and CompositeSolid primitives against ISO-19107-oriented rules. Its GPL-3.0 license may favor process isolation or simply using it as a research/reference validator rather than linking it into proprietary software. citeturn100731search0

6. **Do not write an OSM→lane-network converter from scratch before evaluating SUMO and existing CARLA conversion. PUBLISHED/DEDUCED.** SUMO's `netconvert` already imports OSM, elevation, OpenDRIVE and several other network formats and exports OpenDRIVE; CARLA supplies an OSM→OpenDRIVE path. You may need substantial repair and inference afterwards, but basic parsing and lane-network construction are solved problems. citeturn747730search3turn226447search7

7. **Do not build a new structure-from-motion engine. PUBLISHED/DEDUCED.** COLMAP, OpenDroneMap, OpenMVS, and AliceVision already supply mature photogrammetry stages. The research question should be whether and where photogrammetry is worth using, not how to recreate bundle adjustment or dense stereo. citeturn204515search0turn204515search4turn204515search5turn204515search7

8. **Do not invent a national-scale building-job scheduler without first studying 3DBAG's tiling and processing strategy. PUBLISHED/DEDUCED.** Their published workflow uses quadtree partitioning capped by building counts, parallel reconstruction and explicit quality attributes, and has already demonstrated country-scale processing. citeturn815645view0

## Open problems not solved well by the reviewed systems

The wording here is deliberately conservative: these are problems for which **I found no reviewed system demonstrating a complete solution under your requirements**, not a claim that no unpublished or proprietary solution exists.

### Automatic grade-separation inference

**DEDUCED — High confidence.** 3dfier can model bridges and relative height levels, but its documentation assumes that vertical relationships can arrive as attributes; OSM-derived tools consume tags; OpenDRIVE represents an already-resolved road network. I found no reviewed open pipeline demonstrating reliable inference of untagged, contradictory multilayer road/rail crossings from heterogeneous vectors + DTM/DSM + imagery/LiDAR at continental scale. citeturn754635search3turn747730search1turn226447search7

This is particularly important because your earlier “overpass collapsed onto lower road” failure occurs *before* rendering: the system needs to determine that two coincident XY features belong to different physical surfaces.

### Tunnels as real three-dimensional volumes

**DEDUCED — High confidence.** CityGML has a Tunnel module, so the *representation* exists, but the reviewed reconstruction pipelines focus mostly on surfaces, buildings, terrain, and tagged transportation objects. I found no open planet-scale pipeline that discovers portals, reconstructs a bore, removes terrain at portals, preserves overburden, and validates collision/drivability automatically. citeturn754635search12turn754635search0

### Joint source-conflict resolution

**DEDUCED — High confidence.** The 3DBAG authors explicitly describe inconsistencies caused by differing footprints, height references, dates, and missing objects across source datasets. Their solution is disciplined use of a consistent source set for building reconstruction, not a general probabilistic resolver for arbitrary conflicting global inputs. citeturn315198view1

I found no reviewed system that provides a general solution for deciding, for example, whether OSM, LiDAR, a national road inventory, a DTM, and imagery should win when they disagree, while retaining uncertainty and provenance.

### Simulation-grade joint road/terrain/structure reconstruction

**DEDUCED — High confidence.** 3dfier demonstrates stitched semantic surfaces and bridge handling; City4CFD demonstrates watertight terrain/building integration; SUMO/OpenDRIVE handle lane/network semantics. But I found no reviewed system combining these capabilities into a proven reconstruction that guarantees lane-continuous, collision-correct roads through bridge approaches, cuts, fills, retaining walls, tunnels, intersections, and arbitrary terrain. citeturn754635search0turn754635search4turn747730search3

### Planetary ground-level visual fidelity without unique photogrammetry

**DEDUCED — Medium-high confidence.** OSM2World and osm2city procedurally generate plausible assets cheaply; photogrammetry systems generate detailed scene-specific meshes/textures; semantic national models provide clean geometry but usually much less facade detail. The reviewed evidence does not show a mature open pipeline combining sharp reusable PBR materials, facade semantics, street imagery, instanced assets and sparse unique textures at planetary scale. citeturn191633search5turn488257search45turn204515search0

### Deterministic incremental reconstruction across all modalities

**DEDUCED — Medium confidence.** Roofer's 2026 release notes explicitly removed a wall-clock-dependent reconstruction decision because it could make identical inputs yield different outcomes under resource contention; that is excellent evidence that determinism is actively being addressed in real reconstruction software. But I found no reviewed end-to-end platform documenting strict deterministic identities/topology across imagery inference, map conflation, terrain, structures, network generation, and compiled delivery products. citeturn637650search6

## Failure modes, limitations, and quantitative evidence

### Main-candidate limitations

| Candidate | Evidence-backed limitation |
|---|---|
| **3dfier** | It reconstructs from already-topologized semantic polygons and class/height-level information. Its model is fundamentally a lifted/stiched surface workflow; therefore it does not by itself establish general underground-volume or unknown-grade-separation inference. **PUBLISHED + DEDUCED.** citeturn754635search1turn754635search3 |
| **Roofer/3DBAG** | Buildings only; output quality depends on source point quality and missing/no-data regions. The authors explicitly identify no-data, temporal/version alignment and richer semantic inference as remaining work. **PUBLISHED.** citeturn664438view1 |
| **City4CFD** | High-detail reconstruction needs high-density point clouds and classified building points; its target is CFD, not driving topology, tunnels, lane semantics or planetary streaming. **PUBLISHED.** citeturn754635search6 |
| **CityGML** | It is a conceptual/storage/exchange model, not a reconstruction algorithm. Having Bridge/Tunnel/Transportation classes does not infer those objects from observations. **PUBLISHED + DEDUCED.** citeturn754635search12 |
| **PLATEAU** | Excellent evidence of large-scale semantic 3D standardization and open dissemination, but available LoD/content varies geographically; the official site describes broad model availability rather than a single homogeneous automated reconstruction method. **PUBLISHED.** citeturn482058search5turn482058search6 |
| **TerraGear/osm2city** | Optimized for simulator scenery generation and plausibility; not evidence of ground-vehicle-grade geometric correctness. Its current demonstration documentation itself notes build-branch instability and says its measured demonstration awaits upstream review. **PUBLISHED.** citeturn181861view2 |
| **CARLA OSM conversion** | CARLA warns about abruptly terminated roads at map borders and potential overlapping walls because opposing OSM directions may be separate roads. **PUBLISHED.** citeturn226447search7 |
| **Photogrammetry stacks** | Produce dense clouds/meshes/textures but do not automatically supply the semantic/topological road and underground model your simulation needs. ODM's documented DTM generation relies on ground classification such as SMRF, meaning classification errors can propagate to terrain. **PUBLISHED + DEDUCED.** citeturn204515search1turn204515search4 |
| **OSM2World** | Excellent procedural interpretation of OSM, but the source data are ODbL and geometry quality is constrained by what OSM knows. It cannot resolve absent elevation/structural evidence by itself. **PUBLISHED + DEDUCED.** citeturn191633search5turn747730search4 |
| **3D Tiles** | Delivery only: the OGC spec explicitly leaves visualization to clients and defines a streaming spatial structure, not authoritative world semantics or physical correctness. **PUBLISHED.** citeturn226447search2 |

### Published scale and quality numbers

I found surprisingly few defensible published compute figures, and **no comparable per-square-kilometer benchmark across the leading systems**. That absence itself matters.

The strongest quantitative result is 3DBAG. **PUBLISHED:** roughly 10 million Dutch buildings were reconstructed in about 40 hours using 30 concurrent processes on one dual-Xeon E5-2650/128-GB machine. The same paper reports LoD2.2 point-to-model RMSE below 31 cm for 95% and below 9 cm for 75% of models. This is building reconstruction only, not full terrain/roads/tunnels. citeturn815645view0turn664438view1

TerraGear's current documentation records a **37-second** end-to-end build of a single 1°×1° San Francisco Bay demonstration input, yielding 11 MB and 44 scenery files; the site explicitly says this is one recorded demonstration build pending upstream review, so it should not be generalized into a planetary km² rate. **PUBLISHED, low external-validation confidence.** citeturn181861view2turn488257search23

I found no published per-km² compute cost in the reviewed primary material for 3dfier, City4CFD, Roofer as a current standalone tool, OSM2World, PLATEAU production, CityGML/3DCityDB, CARLA OSM conversion, or the heterogeneous complete-world reconstruction problem. **Insufficient evidence.**

### Licensing implications

**PUBLISHED.** The technically attractive ecosystem spans very different licenses: 3dfier/Roofer/val3dity are GPL-3.0; City4CFD and ODM are AGPL-3.0; PDAL and COLMAP are BSD-family; OSM2World is MIT; 3DCityDB is Apache-2.0; Lanelet2 is BSD-3; SUMO is EPL-2.0 with a GPL secondary option; CityJSON's specification is CC0; 3DBAG data are CC BY 4.0; OSM data are ODbL. citeturn482058search1turn482058search2turn100731search0turn488257search5turn637650search2turn204515search4turn191633search6turn191633search1turn747730search6turn100731search1turn987277search0turn482058search4turn747730search4

**DEDUCED / legal-review required.** These licenses do not make the stack unusable, but they strongly favor treating copyleft tools as independently evaluated pipeline components until your distribution model is settled, while keeping detailed data provenance. I am not making a legal conclusion about whether any particular process boundary or generated artifact avoids copyleft or ODbL obligations.

No relevant patent restriction specific to these implementations was established in this review. The OpenDRIVE specification itself contains the usual notice that elements of a standard may potentially be subject to patent rights and that ASAM/OGC do not identify all such rights. **PUBLISHED / insufficient evidence for specific patent risk.** citeturn226447search1turn747730search0

## Practical experiments and explicit unknowns

### Experiments

| Experiment | Inputs | Procedure | Success criterion | Effort |
|---|---|---|---|---|
| **3dfier interchange stress test** | Small permissively usable LiDAR sample + manually created polygons for an overpass, at-grade crossing, water, road and terrain | Run current 3dfier twice: first with correct bridge/level metadata, then deliberately remove/corrupt it. Validate mesh and inspect road elevations. | Establish precisely what 3dfier solves when topology is known and how it fails when topology is missing. Repeated runs produce identical semantic geometry. | 4–8 hours |
| **3dfier vs City4CFD terrain seam test** | Same 1–4 km² point cloud and semantic polygons | Build both pipelines with equivalent road/water/building inputs. Compare holes, intersections, road roughness, terrain seams, runtime, RAM and output bytes. | Quantified comparison, not subjective screenshots; zero invalid geometry where each tool promises watertightness. | 1–2 days |
| **Roofer building benchmark** | Public 3DBAG/AHN-compatible sample or another permissive LiDAR + footprints sample | Reconstruct 100–1,000 buildings with Roofer; run val3dity; calculate point-to-model residuals; repeat with different worker counts. | Reproduce stable geometry/quality attributes and characterize runtime/building, RAM and failure rate on your hardware. | 4–12 hours |
| **Ground-filter contamination test** | Public LiDAR containing trees, buildings, bridge decks and steep slopes | Run PDAL SMRF and CSF, compare classified ground against an existing high-quality DTM or manually labeled sample; specifically inspect bridge/retaining-wall areas. | Quantify false-ground rates for structures and terrain breaks; determine whether generic filtering is adequate before custom terrain cleaning. | 4–8 hours |
| **OSM→SUMO/OpenDRIVE topology test** | Several difficult permissibly sourced OSM extracts containing motorway interchanges, roundabouts, ramps and rail crossings | Import with SUMO/netconvert and CARLA's converter; inspect lane graph, grade semantics, and OpenDRIVE; compare against source tags and aerial reference manually. | Count missing/incorrect lane connections and grade relationships; identify which errors are conversion defects versus absent source knowledge. | 1 day |
| **Delivery-format experiment** | Same reconstructed 10–100 km² scene encoded as CityJSONSeq, glTF/3D Tiles, and simple custom binary baseline | Measure stored bytes, object count, range-request behavior, decode CPU and memory; do not judge authoritative semantics by render format. | Determine whether open formats are already adequate for compiled delivery before inventing a new one. | 1–2 days |

All experiment performance numbers above are **ESTIMATED effort**, not measured performance. The proposed input datasets must be license-checked individually before use.

### What I could not verify

- **Insufficient evidence:** I found no open end-to-end system demonstrating automatic planet-scale reconstruction of **roads + lane topology + bridges + tunnels + terrain + buildings + water + retaining structures + provenance** into one simulation-ready physical world.
- **Insufficient evidence:** I found no primary-source benchmark comparing 3dfier, City4CFD, PLATEAU-style production, simulator scenery generators and photogrammetric pipelines on the same area.
- **Insufficient evidence:** I found no credible published compute cost in CPU/GPU-hours **per km²** for the complete target workload. The useful published numbers I found are 3DBAG's country-scale building timing and TerraGear's single demonstration tile. citeturn815645view0turn181861view2
- **Insufficient evidence:** I could not establish a mature open algorithm that reliably infers missing grade separation from heterogeneous global observations.
- **Insufficient evidence:** I could not establish a mature open algorithm that turns sparse/tags-only tunnel information into validated tunnel bore geometry, portals, collision surfaces and terrain excavation.
- **Insufficient evidence:** I found no existing system proving planet-scale “clean semantic geometry + sharp reusable ground-level materials/assets” with storage costs low enough for your intended worldwide distribution.
- **Insufficient evidence:** I did not independently test any software in this research session; therefore **no claim in this report is MEASURED by me**.
- **Insufficient evidence:** I did not perform legal counsel-level analysis of ODbL, GPL/AGPL process boundaries, dataset/database derivation, or image-provider terms. License statements above report what the primary sources say; implications for a commercial/public world product need separate review.
- **Insufficient evidence:** swissBUILDINGS3D's exact downstream redistribution obligations were not fully analyzed here; the official source establishes dataset availability and production method, but a separate terms review is needed before using it in distributed derived content. citeturn987277search12turn987277search13
- **Insufficient evidence:** PLATEAU's project-wide FAQ references several permitted open licenses; each city's actual dataset package still needs its own license/provenance record rather than assuming every file has identical terms. citeturn482058search6

The most consequential conclusion is therefore **DEDUCED, high confidence**: there is no reason to start by inventing an entire world-reconstruction stack. The existing Delft/Kadaster ecosystem already supplies serious solutions for point-cloud cleaning, semantic terrain/surface fusion, watertight reconstruction, building reconstruction, validation, national-scale job processing, semantic formats and delivery. The genuinely novel research effort should concentrate on the gaps those systems do not demonstrate: **uncertain multi-source fusion, automatic grade-separation inference, real tunnel reconstruction, joint transportation/terrain/structure consistency, simulation-grade lane connectivity, and scalable high-quality ground appearance.** citeturn754635search0turn482058search3turn754635search4turn747730search3