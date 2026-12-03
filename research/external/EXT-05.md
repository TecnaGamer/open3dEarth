# EXT-005: Information-efficient world storage

## Executive summary

**[DEDUCED]** No single existing format solves the project’s storage problem end to end. The strongest reusable pieces are complementary: **OGC 3D Tiles 1.1** for planet-scale spatial subdivision and LOD; **glTF 2.0** for portable renderable assets; **meshoptimizer** or **Draco** for mesh compression; **KTX2/Basis Universal** for portable texture compression; **GPU/data instancing** for repeated assets; **PMTiles/COG/COPC** for range-readable static archives; and **OpenUSD** for offline composition and reusable asset descriptions. citeturn807762search1turn807762search4turn917081search0turn807762search5turn551142search0turn393697search5turn584035search0turn691920search0turn644073search5

**[PUBLISHED]** Mature codecs already provide substantial reductions: meshoptimizer reports roughly **2–4×** vertex-data compression after quantization, typically **1–1.2 bytes/triangle** for optimized triangle indices, and **3–6 GB/s** CPU decoding; LASzip reports LAZ at **7–20% of original LAS size**; Basis ETC1S commonly operates at roughly **0.3–1.25 bits/texel**. citeturn917081search0turn691920search2turn917081search5

**[DEDUCED]** The largest likely storage win is not a better codec but avoiding unique data: shared meshes, shared PBR materials, procedural/semantic descriptions and instancing can eliminate entire classes of duplicated geometry and texture before compression is applied. Existing standards support these techniques, but published **bytes/km²** measurements for simulation-grade worlds are notably scarce. citeturn551142search0turn375239search8turn709968search0

**Confidence:** high for standards/codecs and their documented properties; medium for applicability to this planetary simulation use case; low for global storage-density forecasts because comparable published km² figures were not found.

## Evidence base and screened technologies

**[PUBLISHED]** The survey screened more than thirty relevant standards, formats, codecs, scene systems or procedural techniques, including 3D Tiles, I3S, OGC CDB, glTF, OpenUSD, X-Plane DSF/autogen, Microsoft Flight Simulator’s scenery stack, PMTiles, MVT, COG, COPC/LAZ, Cesium quantized-mesh, OpenVDB/NanoVDB, Draco, meshoptimizer, KTX2/Basis Universal, MPEG G-PCC/V-PCC, Gaussian splatting, OSM2World, CGA shape grammars, procedural-city L-systems and associated variants. The table below lists the primary sources that materially informed the conclusions. citeturn807762search0turn393697search2turn393697search0turn807762search4turn644073search4turn709968search0turn709968search5turn393697search5turn393697search4turn584035search0turn691920search0turn515613search4turn551142search4turn516792search5turn917081search0turn807762search5turn619345search0turn473917search0turn375239search0turn375239search8

### Source table

| ID | Title | Authors / organization | Year / current status | Type | Direct reference | License / IP status | Full text accessed | Claim label |
|---|---|---|---|---|---|---|---|---|
| S1 | 3D Tiles 1.1 | OGC | 2022/23 | Standard | https://docs.ogc.org/cs/22-025r4/22-025r4.html | OGC Community Standard; specification terms apply | Yes | PUBLISHED citeturn807762search1 |
| S2 | Indexed 3D Scene Layers 1.3 | OGC / Esri | current OGC community standard | Standard | https://www.ogc.org/standards/i3s/ | Royalty-free OGC community standard; document CC BY-SA lineage described by OGC | Yes | PUBLISHED citeturn393697search2turn393697search3 |
| S3 | OGC CDB | OGC | current 2.0 series | Standard | https://www.ogc.org/standards/cdb/ | Open OGC standard; check component-format licenses | Yes | PUBLISHED citeturn393697search0 |
| S4 | glTF 2.0 | Khronos | current 2.0.1 | Standard | https://registry.khronos.org/glTF/ | Spec source CC BY 4.0; build tooling Apache-2.0; ratified extensions under Khronos IP framework | Yes | PUBLISHED citeturn807762search6turn516792search0 |
| S5 | EXT_mesh_gpu_instancing | Khronos | ratified | Standard extension | https://github.com/KhronosGroup/glTF/blob/main/extensions/2.0/Vendor/EXT_mesh_gpu_instancing/README.md | Vendor-extension source licensing in glTF repo is not uniformly simple; Khronos marks vendor extension license details separately | Yes | PUBLISHED citeturn551142search0turn516792search0 |
| S6 | meshoptimizer | Arseny Kapoulkine | active, 2026 repository | Code/codec | https://github.com/zeux/meshoptimizer | MIT | Yes | PUBLISHED citeturn917081search0turn516792search3 |
| S7 | Draco | Google | active | Code/codec | https://github.com/google/draco | Apache-2.0 | Yes | PUBLISHED citeturn516792search5turn807762search7 |
| S8 | KTX 2.0 | Khronos | active | Standard/tooling | https://www.khronos.org/ktx/ | KTX-Software mostly Apache-2.0; some bundled components have separate licenses | Yes | PUBLISHED citeturn807762search5turn515613search3 |
| S9 | Basis Universal | Binomial | active through 2026 | Codec | https://github.com/BinomialLLC/basis_universal | Apache-2.0; trademark applies | Yes | PUBLISHED citeturn515613search2turn917081search5 |
| S10 | PMTiles v3 | Protomaps | current | Archive format/code | https://github.com/protomaps/PMTiles | Spec public domain/CC0; reference implementations BSD-3-Clause | Yes | PUBLISHED citeturn516792search6turn516792search7 |
| S11 | Mapbox Vector Tile | Mapbox | 2.1 | Standard | https://github.com/mapbox/vector-tile-spec | Specification CC BY 3.0 US; product/code use described as royalty/restriction free by publisher | Yes | PUBLISHED citeturn515613search0 |
| S12 | Cloud Optimized GeoTIFF 1.0 | OGC | 2023 | Standard | https://docs.ogc.org/is/21-026/21-026.html | Royalty-free, non-discriminatory OGC standard | Yes | PUBLISHED citeturn584035search0 |
| S13 | COPC 1.0 | Hobu | 2021 | Format spec | https://copc.io/ | Specification page copyright Hobu; implementation licenses vary | Yes | PUBLISHED citeturn691920search0 |
| S14 | LASzip | rapidlasso | active | Codec | https://laszip.org/ | Apache-2.0 | Yes | PUBLISHED citeturn691920search2 |
| S15 | Quantized Mesh 1.0 | CesiumGS | maintained spec repo | Terrain format | https://github.com/CesiumGS/quantized-mesh | Repository is public; exact specification licensing should be checked before redistribution of modified spec text | Yes | PUBLISHED citeturn515613search4 |
| S16 | OpenUSD | Pixar / AOUSD ecosystem | active | Scene description/code | https://openusd.org/ | Current repository uses Tomorrow Open Source Technology License 1.0 plus third-party licenses; not simply “Apache-2.0” | Yes | PUBLISHED citeturn644073search3turn644073search4 |
| S17 | OpenVDB / NanoVDB | ASWF | OpenVDB 12 documented | Sparse-volume code | https://www.openvdb.org/ | Apache-2.0 | Yes | PUBLISHED citeturn551142search4turn551142search7 |
| S18 | MPEG G-PCC / TMC13 | MPEG | active standard work | Standard/reference codec | https://github.com/MPEGGroup/mpeg-pcc-tmc13 | Reference code BSD-style, **explicit patent-rights caveat** | Yes | PUBLISHED citeturn619345search1turn619345search3 |
| S19 | KHR_gaussian_splatting | Khronos | ratified in 2026 | glTF extension | https://github.com/KhronosGroup/glTF/blob/main/extensions/2.0/Khronos/KHR_gaussian_splatting/README.md | Khronos extension IP framework / specification copyright | Yes | PUBLISHED citeturn473917search0turn473917search3 |
| S20 | OSM2World | Tobias Knerr et al. | active in 2026 | Code | https://github.com/tordanik/OSM2World | MIT current repository; OSM-derived outputs inherit applicable OSM data obligations | Yes | PUBLISHED citeturn375239search0turn375239search1 |
| S21 | Procedural Modeling of Buildings | Müller et al. | 2006 | Paper | https://doi.org/10.1145/1141911.1141931 | Paper copyright; CGA implementation rights are not granted by the paper itself | Yes | PUBLISHED citeturn375239search5turn375239search8 |
| S22 | Procedural Modeling of Cities | Parish & Müller | 2001 | Paper | https://people.eecs.berkeley.edu/~sequin/CS285/PAPERS/Parish_Muller01.pdf | Paper copyright; no reusable software license established here | Yes | PUBLISHED citeturn375239search7 |
| S23 | X-Plane DSF | Laminar Research | maintained documentation | Format documentation | https://developer.x-plane.com/article/dsf-file-format-specification/ | Public documentation; simulator/product license remains proprietary | Yes | PUBLISHED citeturn709968search0 |
| S24 | Microsoft Flight Simulator SDK scenery format | Microsoft | current 2024 docs | Production documentation | https://docs.flightsimulator.com/msfs2024/flighting/introduction/using-the-sdk/ | Proprietary SDK/product terms | Yes | PUBLISHED citeturn709968search5 |
| S25 | USD Crate format / performance docs | OpenUSD | current | Technical documentation | https://openusd.org/25.11/glossary.html | Same OpenUSD licensing caveats as S16 | Yes | PUBLISHED citeturn644073search5turn644073search6 |

**[PUBLISHED]** OpenUSD’s current upstream license deserves particular attention: the repository describes the **Tomorrow Open Source Technology License 1.0**, which differs from Apache 2.0 in its trademark clause. It should therefore be reviewed rather than casually categorized as Apache-licensed. citeturn644073search3

**[PUBLISHED]** MPEG’s G-PCC reference code is redistributable under a BSD-style software license, but its own headers explicitly warn that third-party and contributor **patent rights are not granted**; that makes it less straightforward for unrestricted planetary distribution than codecs with clearer patent positioning. citeturn619345search3turn619345search4

## Ranked reuse candidates

The ranking below means **“worth testing as a reusable component,” not “recommended architecture.”**

| Rank | Candidate | What it provides | Published size/performance evidence | License | Maturity | Evidence quality | Integration risk | Project failure modes addressed |
|---|---|---|---|---|---|---|---|---|
| 1 | **3D Tiles 1.1 + implicit tiling** | Planet-scale hierarchical streaming, spatial LOD, sparse availability, metadata | **[PUBLISHED]** Spec gives concise implicit quad/octrees and random tile access; no universal compression ratio claimed | OGC standard | High | High | Low–medium | High-speed streaming, tile hierarchy, large-world paging citeturn807762search1turn807762search2 |
| 2 | **glTF + meshoptimizer** | Portable asset payloads plus fast geometry compression | **[PUBLISHED]** vertices typically 2–4× smaller after quantization; indices ~1–1.2 B/triangle; CPU decode 3–6 GB/s | glTF spec terms; meshoptimizer MIT | High | High | Low | Geometry storage and streaming bandwidth citeturn917081search0turn516792search3 |
| 3 | **KTX2 + Basis Universal** | GPU-ready portable texture distribution | **[PUBLISHED]** ETC1S commonly ~0.3–1.25 bits/texel; UASTC can be ~4–6 bpp after RDO/LZ for individual textures | KTX tooling mostly Apache-2.0; Basis Apache-2.0 | High | High | Low | Texture bandwidth/storage, cross-GPU portability citeturn917081search5turn515613search2 |
| 4 | **glTF data/GPU instancing** | Reuse of trees, signs, lights, façade pieces, barriers etc. | **[PUBLISHED]** format stores mesh once with per-instance transforms; no general compression ratio published | Extension/spec licensing caveat; glTF ecosystem | High | High | Low–medium | Avoids massive duplicate geometry/material storage citeturn551142search0turn551142search2 |
| 5 | **PMTiles-style range-readable archives** | Bundles enormous tile sets into static archives with HTTP ranges | **[PUBLISHED]** Protomaps reports 70%+ size reduction for global vector basemap archives through internal deduplication, workload-specific | Spec CC0/public domain; code BSD-3 | Medium–high | Medium–high | Medium | Object-count/request explosion, cheap object storage citeturn393697search5turn516792search6 |
| 6 | **OpenUSD composition/instancing/payloads** | Offline semantic asset composition and reusable referenced assets | **[PUBLISHED]** crate files use multilevel deduplication and lazy reads; no generic ratio published | TOST 1.0 + third-party licenses | High in DCC/VFX | High | Medium | Reusable libraries, offline composition, semantic/appearance separation citeturn644073search0turn644073search1turn644073search5 |
| 7 | **COPC + LAZ** | Efficient storage/range access for source or retained LiDAR | **[PUBLISHED]** LASzip compresses to 7–20% of LAS; COPC adds clustered-octree range access | LASzip Apache-2.0; COPC spec copyright | High | High | Low | Compiler-side point-cloud storage and selective access citeturn691920search0turn691920search2 |
| 8 | **COG** | Range-readable imagery/elevation pyramids | **[PUBLISHED]** standardized tiled overviews + HTTP ranges; compression depends on selected codec | OGC royalty-free standard | High | High | Low | Source imagery/DEM storage, avoids whole-file reads citeturn584035search0 |
| 9 | **NanoVDB/OpenVDB** | Sparse volumetric regions for genuine 3D occupancy/SDF-like data | **[PUBLISHED]** sparse hierarchical representation; NanoVDB contiguous GPU/CPU-readable form; no universal compression ratio | Apache-2.0 | High for volumes | High | Medium–high | Localized tunnels/caves/volumetric exceptions without dense planetary voxels citeturn551142search4turn551142search5turn551142search6 |
| 10 | **OSM2World procedural generation concepts/code** | Converts semantic map data to generated roads/buildings/assets/LOD | **[PUBLISHED]** supports 250+ OSM tags, LOD and glTF/3D Tiles exports; no storage-density benchmark published | MIT code; input data obligations separate | Active | High for code, low for simulation fidelity | Medium–high | Demonstrates semantic→geometry generation and reusable styling citeturn375239search0turn375239search2 |

### Comparative storage/streaming characteristics

| Technique | Compression / reduction evidence | Visual fidelity | Collision fidelity | Decode/runtime cost | Streaming friendliness | Determinism | Open tooling / license |
|---|---|---|---|---|---|---|---|
| meshoptimizer | **[PUBLISHED]** ~2–4× vertex reduction; ~1–1.2 B/triangle indices | Quantization-dependent | Can preserve exact decoded quantized collision mesh | **[PUBLISHED]** 3–6 GB/s CPU; meshlets 7–10 GB/s | Excellent | **[DEDUCED]** deterministic decode; encoder settings must be frozen | MIT citeturn917081search0turn516792search3 |
| Draco | **[PUBLISHED]** designed for mesh/point-cloud compression; source inspected did not provide a universal ratio | Quantization-dependent | Possible but decode/reordering implications must be tested | **[PUBLISHED]** designed around compression efficiency; no comparable throughput figure verified here | Good | **[DEDUCED]** stable bitstream decoding; reproducible encoding still needs fixed tool/version/settings | Apache-2.0 citeturn807762search7turn516792search5 |
| Basis ETC1S | **[PUBLISHED]** ~0.3–1.25 bpp common usable range | Lossy; lower quality than UASTC | N/A | Fast GPU-format transcoding | Excellent | **[DEDUCED]** decoder deterministic; encoder reproducibility needs pinned version/settings | Apache-2.0 citeturn917081search5turn515613search2 |
| Basis UASTC | **[PUBLISHED]** fixed 8 bpp before additional compression; ~4–6 bpp individual textures after RDO/LZ cited by project | Higher than ETC1S | N/A | Fast transcoding | Excellent | Same caveat | Apache-2.0 citeturn917081search5 |
| LAZ | **[PUBLISHED]** 7–20% of LAS | Lossless | Preserves source points exactly | Direct compressed reads supported | Good; COPC improves spatial reads | Strong lossless decode | Apache-2.0 citeturn691920search2 |
| PMTiles | **[PUBLISHED]** 70%+ internal-dedup reduction cited for global vector basemaps | Payload-dependent | Payload-dependent | Range lookup + decompression | Excellent for immutable archives | Strong given immutable archive | CC0/Public Domain spec, BSD-3 code citeturn393697search5turn516792search7 |
| OpenUSD crate | **[PUBLISHED]** “much more compact” than text above small-file scale; multilevel dedup; no fixed ratio | Full scene description | Schema-dependent | Lazy/random reads | Good offline; not a planet-streaming protocol itself | **[PUBLISHED]** some prototype selection is explicitly nondeterministic though equivalent by USD semantics | TOST 1.0 + dependencies citeturn644073search0turn644073search5 |
| NanoVDB | No general ratio verified | Volume-dependent | Suitable for collision/static boundary queries according to docs | Fast random access CPU/GPU | Good for bounded sparse volumes; not planetary traversal by itself | Needs deterministic construction testing | Apache-2.0 citeturn551142search5turn551142search7 |
| G-PCC | Compression standard for point clouds; no comparable ratio extracted in this survey | Point-cloud dependent | Point data, not clean surfaces | Reference implementation explicitly not performance-optimized | Potentially useful for point-cloud transport | Codec deterministic in principle; encoder settings/version matter | BSD-style code, **patent rights unresolved by code license** citeturn619345search1turn619345search3 |
| Gaussian splats | **[PUBLISHED]** ratified base glTF representation is currently uncompressed/GPU-oriented; compression extensions were still evolving in 2026 | Excellent view synthesis in appropriate captures | Poor fit for authoritative collision geometry | Rendering-specific | Emerging | Training/reconstruction reproducibility problematic | Khronos format available; source implementations vary citeturn473917search0turn473917search2 |

**[DEDUCED]** For this project, the key distinction is between **representation-level savings** and **codec-level savings**. A codec might shrink a unique mesh 3×, while instancing can avoid storing thousands of copies altogether; semantic rules can avoid materializing high-frequency geometry until compilation or possibly render time. Therefore codecs should be benchmarked only after duplicate data has been structurally eliminated. citeturn551142search0turn644073search0turn375239search8

**[PUBLISHED]** X-Plane’s DSF is an especially relevant production precedent: a 1°×1° scenery cell can combine mesh patches, placed objects, extruded polygons, vector transportation networks and raster layers; resources are referenced separately, terrain patches can have multiple LODs, and mesh triangles can be marked as **physical** independently of visual use. citeturn709968search0

**[DEDUCED]** DSF therefore demonstrates that a mature simulator can separate reusable definitions from geographic placement and can separate visual terrain organization from physical properties, although DSF itself is X-Plane-specific and should not be adopted as an engine-independent project format. citeturn709968search0

**[PUBLISHED]** Microsoft Flight Simulator’s SDK similarly exposes scenery as a mixture of 3D model libraries, material/texture resources, placement, vector data and compiled scenery packages; the 2024 SDK documents a streaming-oriented `*.ktx2p` texture optimization. citeturn709968search5

**[DEDUCED]** These production systems support the broader proposition that reusable asset libraries plus compact geographic placements are preferable to globally unique baked geometry wherever semantics permit reuse, but their proprietary runtime implementations do not provide transferable planet-wide storage benchmarks. citeturn709968search0turn709968search5

## What should not be built from scratch

- **Mesh compression. [DEDUCED]** A custom triangle/vertex codec is difficult to justify before testing meshoptimizer and Draco. meshoptimizer already reports multi-GB/s decoding, glTF integration and useful compression on game-ready quantized data; Draco is mature, Apache-licensed and standardized through glTF. citeturn917081search0turn516792search5

- **Portable GPU texture compression. [DEDUCED]** KTX2/Basis Universal already solves cross-platform supercompressed texture delivery and runtime transcoding. Building another planetary texture codec would duplicate mature open tooling without evidence of a project-specific advantage. citeturn807762search5turn515613search2

- **A new planet-scale LOD tree syntax. [DEDUCED]** 3D Tiles already defines explicit and implicit spatial hierarchies, geometric error, availability and random tile access. The project may need its own semantic authority, but inventing another delivery-tree format should require evidence that 3D Tiles cannot express the required traversal. citeturn807762search1turn807762search2

- **A bespoke global vector-tile archive container. [DEDUCED]** PMTiles already demonstrates immutable, HTTP-range-addressable pyramid archives; MVT already provides a compact 2D vector tile encoding. A new archive should only be considered if 3D/semantic payload access patterns show concrete shortcomings. citeturn393697search5turn515613search0

- **A new cloud-native raster container. [DEDUCED]** COG already provides standardized tiled overviews and byte-range access over HTTP for raster imagery/elevation and is widely implemented. citeturn584035search0turn584035search2

- **A new cloud-native LiDAR container or lossless LAS codec. [DEDUCED]** COPC + LAZ already combine spatial octree organization, HTTP-range access and mature lossless point compression. citeturn691920search0turn691920search2

- **Basic scene instancing/composition machinery. [DEDUCED]** glTF provides data/GPU instancing for runtime assets, while OpenUSD provides references, payloads, nested instancing and lazy composition for authoring/offline pipelines. Either or both are more mature starting points than a custom graph solely to avoid duplicate assets. citeturn551142search0turn644073search0turn644073search1

- **Generic sparse-voxel tree storage. [DEDUCED]** If bounded volumetric representation proves necessary for tunnels/caves, OpenVDB/NanoVDB already provides mature sparse hierarchical volume structures and GPU/CPU-readable representations. Project-specific semantics may still be needed around it. citeturn551142search4turn551142search5

- **A basic procedural-building grammar system without first testing existing approaches. [DEDUCED]** Shape-grammar research has demonstrated city-scale generation of highly detailed building shells for two decades, and OSM2World provides an active open implementation of semantic map-to-3D generation. Their fidelity may be insufficient, but the underlying mechanisms should be evaluated before reimplementation. citeturn375239search5turn375239search0

## Open problems and important failure modes

**[DEDUCED] Compact storage of simulation truth and visual detail together remains unsolved as a standard.** 3D Tiles and I3S are delivery structures; glTF is a renderable asset format; CDB is much closer to a simulation-environment database; OpenUSD is a general scene-description system. None of these, in the sources reviewed, natively defines a worldwide authoritative relationship among road alignment, collision surface, bridge deck, tunnel void, terrain cut/fill, lane graph, provenance and uncertainty while also prescribing efficient streaming. citeturn807762search0turn393697search2turn393697search0turn644073search4

**[DEDUCED] There is no verified universal “semantic world → N KB/km²” benchmark.** The reviewed primary sources publish useful codec ratios and structural properties but not an apples-to-apples storage figure for a physically coherent driving-quality world containing terrain, roads, bridges, buildings, vegetation, collision and materials. Consequently, any planetary storage forecast derived from these technologies would currently be an **ESTIMATE**, not a published measurement. citeturn917081search0turn917081search5turn691920search2

**[PUBLISHED] Aggressive visual LOD can diverge from physics.** X-Plane explicitly distinguishes physical terrain triangles from visual use, demonstrating that mature simulator scenery needs a notion of physical surfaces separate from appearance/LOD. citeturn709968search0 **[DEDUCED]** A project that merely simplifies visual meshes and reuses them for collision risks changing clearance, road smoothness, curb height or tunnel openings as LOD changes.

**[PUBLISHED] Instancing has batching/culling tradeoffs.** Khronos explicitly warns that a very large instanced batch can cull poorly and recommends grouping instances into spatially colocated cells for large worlds. citeturn551142search0 **[DEDUCED]** “Instance everything globally” is therefore not sufficient; geographic partitioning remains necessary.

**[PUBLISHED] OpenUSD scenegraph instancing contains a deliberately nondeterministic implementation detail:** when equivalent instanceable prims form a prototype group, the stage may select any eligible source prim because USD semantics make them equivalent. citeturn644073search0 **[DEDUCED]** This does not imply nondeterministic scene meaning, but a compiler requiring byte-identical artifacts must not assume every upstream serialization/composition path is byte-deterministic without testing.

**[PUBLISHED] PMTiles is immutable and cannot be updated in place.** Updating requires rewriting the archive. citeturn393697search5 **[DEDUCED]** That is attractive for versioned releases but problematic for frequently changing world regions unless archives are regionally partitioned or content-addressed.

**[PUBLISHED] Large range-readable files trade object-count reductions for extra range requests and latency.** COG’s standard notes the latency added per HTTP request and structures files so clients can request only needed tile/overview ranges. citeturn584035search0 **[DEDUCED]** Similar behavior must be measured for packed world archives: extremely large files may reduce request/object-management cost while increasing range amplification and cold-cache latency.

**[PUBLISHED] NanoVDB assumes static topology.** Values may change, but tree topology is not intended to be modified in place. citeturn551142search5 **[DEDUCED]** That is compatible with immutable compiled volumes but less suitable as the authoritative editable reconstruction representation.

**[PUBLISHED] G-PCC’s reference implementation is expressly not intended to demonstrate production efficiency, and its license does not grant all potential patent rights.** citeturn619345search1turn619345search3 **[DEDUCED]** It should therefore remain an experimental point-cloud option rather than a default distribution choice until legal and performance evaluation is complete.

**[PUBLISHED] Khronos’s ratified Gaussian-splatting extension presently standardizes the base splat representation; the 2026 announcement described it as uncompressed GPU-ready data and noted that several compression extensions were still proposed/evolving. citeturn473917search0turn473917search2** **[DEDUCED]** Splats may be useful for appearance layers, but they do not solve authoritative collision/road geometry and are currently a poor candidate for the sole planetary representation.

**[PUBLISHED] Procedural generation can create enormous detailed environments from compact rules: Müller et al. describe grammar-generated building models reaching up to a billion polygons. citeturn375239search8** **[DEDUCED]** The storage benefit comes with a fidelity risk: procedurally synthesized façade detail is not necessarily the real-world façade at that location. For geographic reconstruction, procedural parameters must therefore be distinguished from observed facts.

### Published bytes-per-km² evidence

**[PUBLISHED/INSUFFICIENT EVIDENCE]** I did **not** find primary-source, apples-to-apples measurements of bytes/km² for 3D Tiles, glTF+meshopt, KTX2, OpenUSD, X-Plane scenery, CDB or OSM2World at a fixed driving-simulation fidelity. The available primary evidence is codec-level, file-format-level, or system-specific rather than geographically normalized. citeturn917081search0turn709968search0turn807762search1

**[DEDUCED]** This missing measurement is consequential enough that the project should generate its own storage-density benchmark early rather than extrapolate global storage from compression ratios alone.

## Small practical experiments

### Semantic scene storage benchmark

**Question. [HYPOTHESIS]** A semantic/instanced representation will require substantially less storage than baked unique geometry while preserving the same authoritative physical surfaces.

**Inputs. [DEDUCED]** Choose one 1–4 km² public test region with roads, buildings, trees, bridges and terrain. Build one fixed canonical scene and export three delivery variants: unique glTF geometry; shared glTF meshes with `EXT_mesh_gpu_instancing`; and an OSM2World-style/generated semantic variant if the data allows. Encode geometry using meshoptimizer at frozen settings and textures with KTX2. glTF, meshoptimizer, KTX2 and OSM2World have accessible tooling and permissive/open implementations as described above. citeturn551142search0turn917081search0turn807762search5turn375239search0

**Procedure. [DEDUCED]** Measure bytes/km² separately for geometry, instance transforms, semantic metadata, collision data and textures; record peak decode memory and cold-load time.

**Success criterion. [HYPOTHESIS]** The experiment succeeds scientifically if it produces comparable density numbers and demonstrates whether savings come primarily from instancing, codecs or procedural description; no particular winner is required.

**Expected effort. [ESTIMATE]** One to three days if a canonical test scene already exists; longer if scene preparation is required.

### Mesh codec comparison on simulation geometry

**Question. [HYPOTHESIS]** meshoptimizer may be preferable for runtime world tiles because its documented decode speed and preservation of game-ready vertex layouts outweigh possible compression-ratio advantages elsewhere.

**Inputs. [DEDUCED]** The same road, bridge, terrain and building meshes encoded raw, meshoptimizer and Draco. citeturn917081search0turn516792search5

**Procedure. [DEDUCED]** Freeze quantization error first, then compare compressed bytes, encode time, single-thread decode time, peak memory and reconstructed vertex error. Test collision-critical sharp edges separately.

**Success criterion. [DEDUCED]** A codec is admissible only if the decoded geometry remains within the predetermined physical error budget and no topology is changed.

**Expected effort. [ESTIMATE]** Several hours to one day.

### KTX2 material-library benchmark

**Question. [HYPOTHESIS]** A relatively small shared PBR material library can provide better storage economics than unique photographic textures for every geographic feature.

**Inputs. [DEDUCED]** 50–200 representative asphalt, concrete, grass, gravel, roof and façade materials, each with base-color/normal/roughness-related channels.

**Procedure. [DEDUCED]** Encode ETC1S and UASTC variants; measure bytes/material, transcode latency, GPU memory and driving-eye-height visual error. Basis’s documented bitrate ranges provide a baseline but not an application-quality guarantee. citeturn917081search5turn807762search5

**Success criterion. [HYPOTHESIS]** Determine an empirically acceptable quality tier and calculate how many material classes fit within 1 GB, 10 GB and 100 GB libraries.

**Expected effort. [ESTIMATE]** One day once source textures are prepared.

### Packed tiles versus individual objects

**Question. [HYPOTHESIS]** Range-readable regional archives may materially reduce object/request overhead without unacceptable read amplification.

**Inputs. [DEDUCED]** A few thousand generated world tiles packaged both as individual objects and in PMTiles-like immutable archives; alternatively create a minimal custom test index without changing production formats. PMTiles demonstrates at-most-small-number range lookup designs and static hosting. citeturn393697search5

**Procedure. [DEDUCED]** Replay simulated driving, aircraft and teleport access traces. Measure request count, bytes requested versus bytes consumed, time-to-first-useful-byte and cache-hit behavior.

**Success criterion. [HYPOTHESIS]** Identify the archive/tile size at which fewer origin requests stop compensating for range amplification.

**Expected effort. [ESTIMATE]** One to two days.

### Independent physics and visual LOD experiment

**Question. [HYPOTHESIS]** Collision geometry should have an independent LOD/error policy from visual geometry.

**Inputs. [DEDUCED]** A road/bridge/tunnel fixture with known clearance, curb edges, banking and vertical profile.

**Procedure. [DEDUCED]** Generate increasingly aggressive visual mesh LODs while retaining one fixed physical representation, then compare against using each visual LOD as collision. X-Plane’s DSF provides a production precedent for marking physical triangles separately. citeturn709968search0

**Success criterion. [DEDUCED]** No collision representation may violate the fixture’s clearance, road smoothness or drivability tolerances.

**Expected effort. [ESTIMATE]** Several hours.

### Sparse-volume exception benchmark

**Question. [HYPOTHESIS]** Sparse volumes may be economical for localized tunnels/caves but uneconomical as a general Earth representation.

**Inputs. [DEDUCED]** A tunnel/portal fixture represented as triangle mesh and as OpenVDB/NanoVDB at several voxel resolutions. citeturn551142search4turn551142search5

**Procedure. [DEDUCED]** Measure file size, memory, random occupancy/collision query speed and geometric error at the portal and bore.

**Success criterion. [HYPOTHESIS]** Determine the spatial complexity/resolution crossover where sparse volume storage becomes competitive with explicit geometry.

**Expected effort. [ESTIMATE]** One to two days.

## Unverified items and conclusions

### What could not be verified

**[INSUFFICIENT EVIDENCE]** I could not verify a published, comparable **storage cost per square kilometre** for any of the leading planet-scale delivery stacks at a fixed driving-quality fidelity. This is the largest evidence gap.

**[INSUFFICIENT EVIDENCE]** I did not find a primary, public specification describing Microsoft Flight Simulator’s proprietary global streaming backend, predictive-loading algorithms, worldwide object packing or actual bytes/km². The public SDK documents addon composition and some streaming-oriented asset formats, not the production Bing/Blackshark/Asobo backend. citeturn709968search5

**[INSUFFICIENT EVIDENCE]** I did not verify proprietary large-game open-world streaming systems because their production asset packers and predictive loaders are generally undocumented or engine-specific. Claims from conference presentations could be added in a follow-on survey, but they would not satisfy the same open, reusable standard requirement.

**[INSUFFICIENT EVIDENCE]** I did not establish a clean patent-clearance conclusion for MPEG G-PCC/V-PCC. The reference source explicitly disclaims grants of third-party/contributor patent rights, so a legal assessment would be needed before distribution. citeturn619345search3turn619345search10

**[INSUFFICIENT EVIDENCE]** The precise copyright/license status of the **COPC specification text** is not stated as a conventional open-source license on the main specification page; it states Hobu copyright. Implementations such as PDAL can nevertheless read/write COPC, but specification-text reuse should not be conflated with implementation permissions. citeturn691920search0turn691920search4

**[INSUFFICIENT EVIDENCE]** I did not verify that the Cesium **quantized-mesh specification text** has a specific OSI-style license from the primary repository result. Its public specification and implementation ecosystem are readily inspectable, but licensing of modified specification text should be checked before redistribution. citeturn515613search4

**[INSUFFICIENT EVIDENCE]** The current glTF repository explicitly marks vendor-extension licensing as potentially different/TBD. Therefore `EXT_mesh_gpu_instancing` should be evaluated primarily as an interoperable standard capability; any copying/modification of vendor-extension specification text needs the repository’s current licensing treatment checked. citeturn516792search0

**[INSUFFICIENT EVIDENCE]** I did not find published evidence that neural fields or Gaussian splats currently beat conventional semantic geometry plus reusable materials on the combined requirements of **clean collision geometry, deterministic compilation, editability, legal clarity, planetary storage and fast engine-independent streaming**. The Khronos ecosystem has standardized a base Gaussian-splat representation, but compression and broader production interoperability are still developing. citeturn473917search0turn473917search2

### Overall findings

**[DEDUCED]** The evidence strongly favors treating storage optimization as a hierarchy of interventions rather than “choose a compression codec”:

1. avoid storing redundant world information;
2. reuse semantic rules, assets, meshes and materials;
3. instance repeated objects;
4. separate authoritative physical representations from visual LOD;
5. spatially partition only what must be streamed;
6. compress the resulting geometry/textures with mature codecs;
7. pack immutable tiles when request economics justify range-readable archives.

This deduction is supported independently by glTF instancing, USD composition, X-Plane’s resource-based scenery model, procedural-building literature, 3D Tiles’ hierarchical delivery and existing compression codecs. citeturn551142search0turn644073search0turn709968search0turn375239search8turn807762search1turn917081search0

**[DEDUCED]** The most consequential next empirical question is therefore not “Which compressor is best?” but **“How many bytes/km² does the same physically validated scene require when represented as unique baked content versus reused/instanced/semantic content?”** None of the surveyed primary sources answers that question for this project’s fidelity target. Running the first experiment above would convert the largest storage-economic uncertainty from speculation into measured evidence.