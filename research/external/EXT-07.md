# EXT-007 — Final Research Gap Analysis and Implementation Readiness

## Executive summary

**DEDUCED — High confidence.** The project is ready to begin implementation. The remaining high-value research gaps are not broad questions such as “which 3D format exists?” but a smaller set of architectural risks that can cause expensive rework if handled carelessly: robust geometry and numerical policy, persistent feature identity, spatial compilation boundaries, incremental rebuild semantics, provenance/license lineage, deterministic build behavior, and separation of authoritative physical truth from delivery products. The earlier reports accessible in this session—EXT-002 through EXT-006—already establish that mature components exist for point-cloud processing, road representation, building reconstruction, rendering/storage, and national data ingestion; EXT-001 was not accessible and is therefore not claimed as reviewed here. fileciteturn0file0L1-L1 fileciteturn0file1L1-L1 fileciteturn0file2L1-L1 fileciteturn0file4L1-L1 fileciteturn1file0L1-L1

**DEDUCED.** The strongest implementation pattern is a modular offline compiler with explicit source adapters, a small versioned internal contract, spatially bounded compile jobs, dependency-tracked outputs, and independent exporters. It should begin as a modular monolith, not a distributed service architecture. Borrow the ideas behind reproducible build systems—declared inputs, deterministic actions, immutable/cacheable outputs—but do not adopt a heavy build platform unless the project outgrows a simpler manifest/DAG. Bazel’s action model and content-addressed remote cache, and Nix’s immutable derivations/store, are useful precedents rather than mandatory dependencies. citeturn588714search1turn588714search6turn588714search8

**DEDUCED.** A practical first implementation can use Python for orchestration and geospatial experimentation while retaining the option to move geometry- or throughput-critical modules to C++ or Rust. GDAL and PDAL expose mature C++ and Python APIs; Python’s Shapely/GEOS stack is already vectorized, while Rust’s geospatial ecosystem is promising but still thinner around some mature GIS libraries and depends on wrappers such as `gdal`. citeturn660442search2turn660442search3turn660442search4turn270075search7turn660442search1

The best initial demonstration pair is **Rotterdam plus Bergen**: Rotterdam offers unusually strong authoritative 3D/elevation data and complex water/transport infrastructure; Bergen adds mountainous terrain, tunnels and difficult road/terrain coupling. A second wave should add a Japanese dense-urban site and an arid or alpine site. Dutch 3D Basisvoorziening is CC BY 4.0 and includes AHN-derived terrain plus LoD2.2 buildings; Norway’s NVDB is NLOD-licensed and exposes road topology and assets including tunnels, drainage, signs and culverts. citeturn385316search1turn385316search6turn385316search7turn994415search11

## Consequential gaps and additional reusable technologies

The most important missing domains are summarized below. These are not reasons to delay coding; they are areas where the initial implementation should avoid hard-to-reverse assumptions.

| Priority | Gap | Why it matters | Evidence status | Recommendation |
|---|---|---|---|---|
| **Critical** | Robust geometric predicates and topology | Tiny numeric errors can turn touching surfaces into overlaps/gaps, break cut/fill operations, corrupt portals or produce non-manifold geometry | PUBLISHED/DEDUCED | Establish a geometry-policy layer early; use proven kernels/libraries |
| **Critical** | Persistent feature identity | Rebuilds and source updates require knowing whether an object changed, moved, split or is the “same” feature | PUBLISHED/DEDUCED | Assign internal immutable IDs; optionally map external IDs such as GERS |
| **Critical** | Compilation boundaries and ownership | Roads, terrain, bridges and tunnels cross tiles; naive tile ownership recreates seam/duplication problems | DEDUCED | Separate reconstruction domains from delivery tiles |
| **Critical** | Provenance and legal lineage | Derived artifacts may mix CC BY, public-domain and platform-term-constrained sources | PUBLISHED/DEDUCED | Provenance must survive normalization and derivation |
| **High** | Incremental rebuild dependency graph | Rebuilding whole regions after a source or algorithm change will become prohibitively expensive | PUBLISHED/DEDUCED | Record declared inputs, tool versions and outputs per compile action |
| **High** | Global/local coordinate policy | Planetary ECEF is useful globally; detailed geometry benefits from local frames | PUBLISHED/DEDUCED | Store authoritative references globally, operate locally where appropriate |
| **High** | Deterministic serialization/build outputs | Same logical world can serialize differently because of ordering, timestamps or parallelism | PUBLISHED/DEDUCED | Define semantic determinism first; test byte determinism only where needed |
| **High** | Water/hydrology interface | Roads, bridges, coastlines and terrain often meet water; bad water levels create very visible artifacts | DEDUCED | Treat water surfaces as explicit geometric constraints, not texture-only |
| **Medium** | Confidence/error propagation | Mixed-vintage sources create uncertain geometry | PUBLISHED/DEDUCED | Track source confidence/age without inventing a full probabilistic framework yet |
| **Medium** | Offline CV reproducibility | Learned models can vary by weights, runtime and preprocessing | DEDUCED | Pin model hashes and inference settings; do not make CV a mandatory first-milestone dependency |

**PUBLISHED.** CGAL directly addresses a class of expensive-to-debug geometry problems by offering kernels with exact geometric predicates and, optionally, exact constructions. Its licensing is mixed: some packages are LGPL, while others are GPL, with commercial licensing available, so each package actually used must be checked rather than treating “CGAL” as one license. citeturn868991search0turn868991search1turn270075search0turn270075search5

**PUBLISHED.** Manifold is another useful candidate for solid geometry: its stated goal is guaranteed manifold mesh output, it supports material/face provenance through vertex properties and IDs, and it is Apache-2.0. It requires manifold inputs for its strongest guarantees, so it does not eliminate the need for input validation or terrain-specific topology work. citeturn247224view0turn951082view0

**PUBLISHED.** libigl provides a broad C++ geometry-processing toolkit under MPL-2.0 for its core, although its repository also contains GPL-licensed components. It is well suited to algorithms and analysis, but it is not itself a geographic authority model or full robust solid kernel. citeturn247224view1

**PUBLISHED / DEDUCED.** GeoParquet is a strong candidate for intermediate/staging vector data rather than a final world representation. Version 1.1 defines open Parquet-based geometry storage, CRS metadata, optional coordinate epoch and forward-compatibility rules; the 2.0 line is still evolving, so pinning a version matters. DuckDB can efficiently query Parquet and provides spatial functionality, making the pair useful for offline inspection and joins without forcing a persistent database server. citeturn247224view2turn120926search4turn120926search8

**PUBLISHED.** Overture’s GERS is worth studying specifically for identity design. Current GERS IDs are stable UUIDs backed by a registry, changelogs and bridge files; Overture explicitly replaced its earlier location/theme-encoded IDs because meaning encoded in identifiers caused problems when entities moved or changed theme. That is an unusually relevant lesson: project-internal identity should not encode mutable location, tile, object type or source ownership. citeturn588714search12turn247224view3

**PUBLISHED.** PROJ already provides ECEF/geocentric-to-local-topocentric transformations, so a custom planetary-coordinate implementation would be unnecessary. It also supports coordinate transformations including time-dependent transformations. citeturn660442search6turn660442search7

### Architecture precedents worth copying

Several mature systems embody useful patterns without needing to be adopted wholesale.

**PDAL pipelines** provide declarative JSON processing graphs with explicit readers, filters and writers, and can stream when an operation permits it. The useful precedent is composable, inspectable transformations with recorded parameters. citeturn868991search4

**GDAL VRT/COG** demonstrates separation between logical datasets and physical storage. VRTs can describe transformations without eagerly materializing everything; COGs organize tiled, compressed overviews for range-efficient reading. The useful precedent is that compilation does not need to bake every intermediate representation into bespoke project files. citeturn868991search2turn868991search3

**Bazel** models work as actions with declared inputs, outputs, commands and environment; a reproducible action result can be reused from a content-addressed cache. The project can adopt this concept with a much smaller custom manifest before considering Bazel itself. citeturn588714search1

**Nix** demonstrates immutable build inputs/outputs and dependency-derived environments, but its own reproducible-build documentation stresses that sandboxing alone does not guarantee bit-identical output because timestamps and other nondeterminism can leak in. This is directly relevant to claims of deterministic compilation. citeturn588714search6turn588714search8

**Overture GERS** demonstrates stable entity identity and explicit release-to-release changelogs. This is more relevant to persistent geographic identity than inventing IDs from tile coordinates. citeturn588714search12

### Implementation language and ecosystem

| Option | Strengths | Weaknesses | Evidence-based role |
|---|---|---|---|
| **Python** | Best integration with GDAL/PDAL, GeoPandas, Shapely, NumPy and ML tooling; rapid iteration | Interpreter overhead for tight custom loops; packaging native dependencies needs care | Coordinator, adapters, experiments, validation, pipelines |
| **C++** | Native home of GDAL, PDAL, CGAL, libigl and Manifold; mature geometry ecosystem | Higher development complexity; memory safety burden | Geometry kernels and high-throughput modules where needed |
| **Rust** | Strong safety, concurrency and modern tooling; growing geospatial ecosystem | Some mature GIS capabilities still reached via C bindings; wrapper documentation may lag underlying libraries | Good candidate for long-lived core services/tools after measured need |
| **Hybrid** | Lets the project exploit mature GIS/geometry code without rewriting it | Cross-language boundaries add packaging complexity | **Best candidate for evaluation** |

**PUBLISHED.** GDAL maintains C/C++ and Python APIs, and PDAL is fundamentally a C++ library with a Python API. Python therefore does not imply pure-Python heavy geometry; much work executes in compiled libraries. Shapely likewise wraps GEOS and exposes vectorized NumPy operations, releasing Python’s GIL around many GEOS computations. citeturn660442search2turn660442search4turn270075search7

**PUBLISHED.** Rust has usable GDAL bindings, but those bindings explicitly state that GDAL’s C/C++ documentation remains authoritative and that Rust coverage may lag. The `geo` ecosystem provides planar algorithms, CRS conversion support through PROJ integration and R-tree compatibility, making Rust viable, but there is insufficient evidence here to justify rewriting mature C/C++ geospatial functionality merely to make the whole compiler single-language. citeturn660442search1turn868991search5turn868991search6

**DEDUCED.** The low-risk starting point is therefore **Python orchestration plus existing native libraries**, with clear process/file boundaries so that individual modules can later become C++ or Rust binaries. Do not choose Rust or C++ for the entire system before a profiler shows where Python-driven orchestration is inadequate.

## Reversible decisions and showcase-region shortlist

### Reversible versus difficult-to-reverse decisions

| Decision | Reversibility | Guidance |
|---|---|---|
| Python vs Rust for a specific importer | Easy | Choose whatever is fastest to implement |
| Viewer technology | Easy | Treat as a client |
| Compression codec | Easy–medium | Keep behind exporter boundary |
| Particular building generator | Easy | Algorithm module |
| Particular road-fitting algorithm | Easy | Algorithm module |
| GeoParquet vs GeoPackage for an intermediate | Easy | Do not make either the semantic authority |
| Build scheduler | Easy–medium | Begin local; preserve explicit action contracts |
| Internal field names | Medium | Version schemas |
| Spatial compile-domain boundaries | Hard | Define carefully before large-scale cached builds |
| Feature identity semantics | Hard | Establish early |
| CRS/global-local coordinate policy | Hard | Establish early |
| Provenance/license lineage model | Hard | Establish early |
| Physical-surface ownership rules | Hard | Establish early |
| Conflating render meshes with authoritative physics | Very hard to unwind | Avoid from day one |
| Public derived-data licensing assumptions | Potentially irreversible legally | Verify before redistribution |

**DEDUCED.** The project should therefore “lock” invariants and contracts, not algorithms. The expensive mistakes are identity, ownership, provenance and coordinate semantics; choosing the wrong roof generator or compression codec is comparatively cheap to reverse.

### Demonstration-region shortlist

iturn367705image2turn367705image3turn367705image0turn367705image1

| Candidate | What it stresses | Data position | Initial suitability |
|---|---|---|---|
| **Rotterdam / A16–Nieuwe Maas, Netherlands** | Major bridge, water, dense urban/industrial terrain, motorway geometry | National 3D Basisvoorziening, AHN-derived terrain, LoD2.2 buildings, national vectors | **Excellent — first pair** |
| **Bergen, Norway** | Tunnels, mountain roads, retaining/cut terrain, fjord interfaces | NVDB + national detailed elevation/open NDH data | **Excellent — first pair** |
| **Copenhagen, Denmark** | Bridges, flat dense city, coast, high-quality classified LiDAR | DHM classified LiDAR, 0.06 m vertical RMS reported, CC BY 4.0 | Excellent |
| **Tokyo/Yokohama, Japan** | Dense buildings, elevated roads/rail, multi-level urban geometry | PLATEAU semantic 3D cities; 306 locations in current portal | Excellent second wave |
| **Lyon or Grenoble, France** | Urban/mountain transition, rivers, bridges, steep relief | LiDAR HD ≥10 pts/m², classified DTM/DSM products | Excellent |
| **Zurich/Lucerne, Switzerland** | Alpine terrain, lake edge, tunnels, precision terrain | swissALTI3D 0.5 m/2 m terrain; licensing/derived-product terms need final confirmation | Very good |
| **Barcelona, Spain** | Dense city, hills, coast, layered roads | PNOA LiDAR third coverage at 5 pts/m², national LAZ coverage | Very good |
| **Wellington, New Zealand** | Steep coastal roads, cuttings, vegetation | LINZ open LiDAR/1 m DEM, CC BY 4.0 | Very good |
| **U.S. interstate/bridge site, e.g. Baltimore** | Large interchanges, bridge inventory validation, industrial urban context | 3DEP + NBI/NTI; prior research found strong federal truth sources | Good validation site |
| **Arid western U.S. site** | Sparse vegetation, rock cliffs, long sightlines, erosional terrain | 3DEP coverage must be verified for the exact chosen area | Good visually; choose only after coverage check |

Dutch 3D Basisvoorziening is actively updated: PDOK states that the 2026 release moved terrain to AHN-derived heights and provides LoD2.2 building products; its API declares CC BY 4.0. citeturn385316search1turn385316search6 Norway’s NVDB exposes road-network topology and roadside assets under NLOD, while Kartverket states that national detailed elevation project data are published free through Høydedata. citeturn385316search7turn994415search11 Denmark’s DHM point cloud classifies terrain, buildings, vegetation and bridges, reports approximately 4.5 points/m² average overall with newer surveys at about 8 points/m², and gives 0.15 m horizontal and 0.06 m vertical RMS accuracy under its published conditions. citeturn367988search0

PLATEAU now reports more than 300 open 3D-city locations and uses CityGML-based semantic models, which makes a Japanese city useful not only visually but as a test of ingesting an authoritative semantic 3D source rather than reconstructing everything from raw measurements. citeturn385316search10turn385316search11 France’s LiDAR HD publishes classified point clouds plus terrain/surface products and specifies at least 10 points/m² average acquisition density. citeturn385316search12 Spain’s current third PNOA LiDAR coverage specifies 5 points/m² and 1 km tiles. citeturn367988search2 New Zealand’s national 1 m DEM is assembled from current LiDAR surveys, is distributed under CC BY 4.0, and states ±0.2 m vertical accuracy at 95% for the product specification. citeturn367988search4

**DEDUCED.** Start with roughly **5–15 km² per region**, large enough to include several structural cases but small enough to regenerate repeatedly. The exact extent should be chosen around known bridges/tunnels/interchanges rather than administrative boundaries.

## Minimum viable compiler and practical development sequence

### Minimum viable compiler

The first useful system does **not** need planetary streaming, neural reconstruction, distributed compilation or every simulator. It needs one real reproducible path from observations to a physical scene.

A minimal internal contract should contain at least:

```text
WorldFeature
  id
  feature_type
  geometry / parametric geometry reference
  coordinate_frame / CRS reference
  physical_role
  source_observations[]
  provenance[]
  confidence / quality flags
  dependency_ids[]
  compiler_stage/version
```

and a separate compile-unit manifest:

```text
CompileUnit
  domain_id
  geographic_bounds
  halo / dependency bounds
  source snapshots
  tool and model versions
  configuration
  output hashes
  dependency hashes
```

**DEDUCED.** These are conceptual minimums, not a recommendation for a specific serialization format.

The first milestone should support only: source ingestion; CRS normalization; provenance preservation; bare terrain; a road graph with basic width/elevation; explicit bridge/tunnel semantics when supplied; simple building volumes; reusable materials; basic collision geometry; one visual exporter; one validation pass; and reproducible manifests. This is enough to expose almost every architectural boundary without requiring photorealism.

### Development sequence with exit conditions

**Compiler skeleton.** Build source-adapter interfaces, normalized feature records, local compile domains, manifests and one export path. **Exit:** the same small source snapshot builds twice with semantically identical output, with every output traceable to source/version/configuration.

**Terrain and water.** Use PDAL/GDAL rather than custom raw-point-cloud processing; classify/consume bare earth, generate terrain, encode explicit water levels and test domain seams. PDAL already supports recorded JSON pipelines and streaming where algorithmically possible. citeturn868991search4 **Exit:** terrain contains no obvious building/tree contamination in selected fixtures, adjacent domains agree at shared boundaries, and water does not depend on visual texture tricks.

**Transportation skeleton.** Generate continuous road surfaces, preserve network topology, assign explicit structural relationships for tagged/authoritative bridges and tunnels, and export a debugging network representation. Prior EXT-002 found mature standards but no complete solution for missing grade separation or unseen tunnel geometry, so initially handle known structures correctly before trying to infer unknown ones. fileciteturn0file3L1-L1 **Exit:** a vehicle path can traverse the selected region without road discontinuity, impossible grades or terrain collisions on authoritative known structures.

**Integrated structures and grading.** Introduce abutments, cut/fill, portals and joint terrain/road ownership. This is where robust Boolean/triangulation libraries should be evaluated rather than implementing low-level kernels immediately. Manifold and CGAL are candidates with materially different licensing and robustness properties. citeturn868991search0turn951082view0 **Exit:** a small fixed set of complex bridge/tunnel/cutting regression locations passes geometric validity and clearance checks.

**Buildings and appearance.** Ingest authoritative 3D buildings where available, otherwise use a building reconstructor; bind reusable PBR materials and vegetation assets; add visual regression captures. Earlier research found that semantic geometry plus reusable assets is better aligned with clean simulation geometry than making neural rendering the physical authority. fileciteturn0file7L1-L1 **Exit:** driver-height screenshots are sharp enough to communicate the project’s value while collision remains independent of visual LOD.

**Delivery and packaging.** Produce glTF/3D Tiles or another open delivery artifact only after the authoritative compile product is stable enough to export. Earlier storage research concluded that delivery formats should remain downstream and that physical fidelity should not follow aggressive visual LOD. fileciteturn0file5L1-L1 **Exit:** the same world can be loaded by at least one standalone viewer and one simulator integration without recompiling source observations.

**Second region.** Run the complete pipeline on the contrasting region without special-case manual authoring. **Exit:** algorithms may have region-specific configuration, but no “hand-modeled showcase rescue” is required.

## Validation, experiments, risks and what to defer

### Proportionate testing strategy

The testing system should have four layers rather than one giant formal benchmark.

**Synthetic geometry fixtures** should target invariants: stacked surfaces, T-junctions, bridge clearance, tunnel portals, vertical walls, cliff/road adjacency, antimeridian/pole coordinates and domain boundaries. Use exact expected relationships rather than pixel-perfect full scenes.

**Real-world regression sites** should capture actual hard locations from the showcase regions. Every serious bug gets a permanent fixture.

**Format validators** should reuse existing tools. `val3dity` validates ISO 19107-style 3D primitives and supports CityJSON diagnostics; it is GPLv3, so process-level use may be preferable if licensing isolation matters. ASAM provides an open quality-checking framework and official checker libraries for OpenDRIVE. citeturn120926search0turn120926search20turn120926search50

**Determinism checks** should distinguish semantic determinism from byte identity. Rebuild selected compile units with different thread counts or machines and compare canonical world semantics and, where intentionally required, byte hashes. Nix’s reproducible-build experience demonstrates that isolated builds can still leak nondeterminism from timestamps and related inputs. citeturn588714search8

### Experiments that directly influence implementation

| Experiment | Inputs | Procedure | Success criterion | Effort |
|---|---|---|---|---|
| **Geometry-kernel shootout** | 20–50 pathological synthetic road/terrain/portal geometries | Run GEOS/Shapely, Manifold, selected CGAL operations; record failures, determinism, runtime, licensing impact | Identify which operations require robust exact/solid kernels | 1–2 days |
| **Compile-domain seam experiment** | One bridge/interchange deliberately spanning 4 domains | Compile independently with halos, merge outputs, perturb job order | No duplicate ownership, cracks or changed semantics by compile order | 1 day |
| **Persistent identity experiment** | Two vintages of Dutch/Norwegian data | Update moved/split/changed features and test ID survival | Stable unchanged IDs; explicit replacement lineage on splits/merges | 1 day |
| **Python/native throughput experiment** | 1 km², 10 km² and 25 km² representative samples | Profile ingest, spatial joins, terrain generation, geometry operations | Find actual bottlenecks before rewriting modules in Rust/C++ | 1 day |
| **Cross-machine reproducibility experiment** | Same pinned sample and environment on two machines | Build independently and compare canonicalized output + artifact hashes | Explain every semantic difference; ideally no semantic difference | Half–1 day |
| **First complete showcase slice** | 5–15 km² Rotterdam or Bergen | Run full source→world→viewer pipeline | A visibly coherent drivable slice with provenance and metrics | Several days |

The geometry experiment is especially important because CGAL provides exact kernels while Manifold promises robust manifold Boolean output; selecting which class of geometry library handles which operation is better determined by actual project fixtures than by theory. citeturn868991search1turn247224view0

### Principal risks and mitigations

**Source-law risk.** An open-looking dataset may have attribution, share-alike or platform terms that affect redistribution. Earlier EXT-006 found that street-imagery rights vary substantially between providers/instances. fileciteturn1file1L1-L1 **Mitigation:** every observation carries source/license identity; outputs can emit attribution manifests.

**Over-abstraction risk.** Designing a universal ontology before seeing two compiled regions may freeze incorrect abstractions. **Mitigation:** version a deliberately small internal contract; add semantics when at least one reconstruction problem requires them.

**Tile-first architecture risk.** Making delivery tile boundaries authoritative recreates seams and ownership ambiguity. **Mitigation:** compile domains may overlap or carry halos; one feature has one authority owner independent of delivery tiling.

**Geometry-kernel risk.** Implementing custom Boolean/triangulation code can consume months. **Mitigation:** test CGAL, Manifold, GEOS and existing triangulation libraries first. citeturn868991search0turn951082view0

**Premature performance rewriting.** A Rust/C++ rewrite can occur before any measured bottleneck exists. **Mitigation:** profile the first complete slice; optimize only stages that dominate wall time or memory.

**Demonstration bias.** A showcase can look impressive while hiding auto-generation failures. **Mitigation:** publish automatic-generation boundaries, defect counters and before/after source overlays.

### What should explicitly be deferred

Do not build distributed compilation yet. Bazel demonstrates that remote execution is useful once actions are explicit and reproducible, but there is no evidence the initial showcase workloads require a cluster. citeturn588714search0

Do not build a custom geometry kernel, compression codec, point-cloud framework, CRS library, or database engine. Existing libraries already cover those layers. citeturn868991search0turn660442search7turn868991search4turn0file2L1-L1

Do not make neural rendering a required world representation. Earlier research found no evidence that NeRF/Gaussian-splat approaches satisfy the combined requirements of clean collision, semantic editability, deterministic regeneration and planetary storage better than explicit geometry. fileciteturn0file9L1-L1

Do not implement every simulator exporter. Prove one independent viewer plus one real simulator path first.

Do not implement global compilation or global hosting before measuring actual bytes/km², compile seconds/km² and download behavior on showcase regions. EXT-005 specifically found that credible simulation-grade bytes/km² benchmarks are missing. fileciteturn0file5L1-L1

Do not revive EX-0 merely because coding begins. Formal comparative benchmarking is still separate from exploratory implementation.

### Public demonstration and financial sustainability

**PUBLISHED.** Donations and sustaining memberships can support mature open-source infrastructure, but they should be treated as upside rather than a forecast. Blender operates a public Development Fund supported by individual and corporate contributions; QGIS uses sustaining memberships and donations to fund infrastructure and development; OpenStreetMap Foundation likewise reports funding from membership dues, donations and conference income. citeturn502902search0turn502902search12turn502902search30

**PUBLISHED.** Cesium also operates ecosystem grants for open-source/interoperable 3D-geospatial projects, which demonstrates that grant-style funding can coexist with public showcases and open standards. It is not evidence this project would receive funding. citeturn502902search15

**DEDUCED.** The strongest early public package would be a downloadable or streamed showcase slice, a reproducible compiler run, side-by-side source-vs-result visualizations, known-defect counters, and a short technical explanation of how bridges/tunnels/terrain are physically reconstructed. That makes donations fund visible progress rather than an abstract planetary promise.

## Implementation-readiness assessment and source register

### Readiness assessment

**DEDUCED — High confidence.** There is no remaining general research question that justifies delaying implementation. Broad research has already identified mature building blocks and the central unresolved problem: fusing heterogeneous observations into one physically coherent authority while preserving uncertainty and provenance. Earlier transportation research explicitly found no mature planetary solution for recovering missing grade separation, unseen tunnels and joint road–terrain–structure geometry, while visual research reached the same conclusion for global semantic/appearance fusion. fileciteturn0file6L1-L1 fileciteturn0file8L1-L1

The next research should be triggered by measured implementation problems. The project is sufficiently informed to code the compiler skeleton, source contracts, compile-unit manifests, identity model and first regional pipeline now.

### Selected primary-source register

| ID | Source | Type | License/status | Direct reference | Use in this report |
|---|---|---|---|---|---|
| S1 | CGAL Kernel documentation | software docs | mixed GPL/LGPL by package | `https://doc.cgal.org/latest/Kernel_23/` | exact predicates/constructions |
| S2 | Manifold | code | Apache-2.0 | `https://github.com/elalish/manifold` | robust manifold solids/Booleans |
| S3 | libigl | code | MPL-2.0 core; GPL components exist | `https://github.com/libigl/libigl` | geometry processing |
| S4 | GDAL | code/docs | MIT-style GDAL license | `https://gdal.org/` | raster/vector/CRS I/O |
| S5 | PDAL | code/docs | BSD | `https://pdal.io/` | point-cloud pipelines |
| S6 | PROJ | code/docs | MIT | `https://proj.org/` | ECEF/topocentric/CRS transforms |
| S7 | GeoParquet 1.1 | specification | open community spec | `https://geoparquet.org/releases/v1.1.0/` | intermediate vector storage |
| S8 | DuckDB spatial | code/docs | MIT | `https://duckdb.org/docs/current/core_extensions/spatial/overview` | local analytical processing |
| S9 | Overture GERS | data-system docs | Overture data licenses vary by theme/source | `https://docs.overturemaps.org/gers/` | persistent entity IDs/changelogs |
| S10 | Bazel remote cache/execution | build-system docs | Apache-2.0 | `https://bazel.build/remote/caching` | explicit actions/content-addressed caching |
| S11 | Nix | build-system docs | LGPL-2.1 for Nix | `https://reproducible.nixos.org/` | reproducible-build precedent |
| S12 | Dutch 3D Basisvoorziening | dataset/API | CC BY 4.0 | `https://api.pdok.nl/kadaster/3d-basisvoorziening/ogc/v1` | first showcase |
| S13 | Norway NVDB | dataset/API | NLOD | `https://dataut.vegvesen.no/dataset/nasjonal-vegdatabank` | road/infrastructure authority |
| S14 | Denmark DHM | dataset | CC BY 4.0 option/agency terms | `https://dataforsyningen.dk/data/3931` | classified elevation |
| S15 | Japan PLATEAU | dataset/program | resource-specific open licenses | `https://www.mlit.go.jp/plateau/en/` | semantic city models |
| S16 | IGN LiDAR HD | dataset/program | French open-data terms; verify product record | `https://www.ign.fr/institut/programme-lidar-hd-vers-une-nouvelle-cartographie-3d-du-territoire` | dense classified LiDAR |
| S17 | LINZ national elevation | dataset | CC BY 4.0 | `https://www.linz.govt.nz/products-services/data/types-linz-data/elevation-data` | steep/coastal region |
| S18 | ASAM Quality Checker | code/framework | project-specific open-source terms | `https://www.asam.net/standards/` | road-format validation |
| S19 | val3dity | code | GPL-3.0 | `https://github.com/tudelft3d/val3dity` | 3D geometry validation |

### What could not be verified

**UNVERIFIED.** EXT-001 was not accessible through the available file library during this assignment, so none of its contents are relied upon here.

**UNVERIFIED.** No complete legal assessment was performed for mixing GPL geometry utilities with the eventual project distribution. Running GPL tools as separate compile-stage processes may have different implications from linking libraries, but that is a legal question rather than a technical conclusion.

**UNVERIFIED.** The exact best 5–15 km² rectangles for each showcase region have not been selected or checked against all source vintages and licenses.

**UNVERIFIED.** This report did not benchmark Python, C++ or Rust on project data; language recommendations are ecosystem deductions, not measured performance.

**UNVERIFIED.** Exact byte-for-byte reproducibility across platforms has not been demonstrated for GDAL, PDAL, geometry kernels, mesh compressors or future exporters. It should be tested rather than assumed.

**UNVERIFIED.** No donation revenue forecast is supportable from the cited open-source projects. Their funding models show possible mechanisms, not likely income for this project.

### Decisions supported sufficiently to begin development

- **DEDUCED:** Begin with a modular offline compiler rather than a runtime reconstruction system.
- **DEDUCED:** Keep source ingestion, authoritative physical representation and delivery/export products separate.
- **DEDUCED:** Establish persistent IDs, provenance, coordinate policy and physical ownership before large-scale compilation.
- **DEDUCED:** Use mature GDAL/PDAL/PROJ/geometry libraries rather than rebuilding foundational geospatial machinery.
- **DEDUCED:** Start as a modular monolith with local compilation.
- **DEDUCED:** Use Python for orchestration initially, with native libraries underneath and replaceable C++/Rust modules where measurements justify them.
- **DEDUCED:** Start with Rotterdam and Bergen-sized showcase slices rather than cities, countries or the planet.
- **DEDUCED:** Keep visual LOD and collision/physical authority separable.
- **DEDUCED:** Treat provenance and license lineage as first-class data, not release documentation added later.
- **DEDUCED:** Begin coding now.

### Decisions that require a small experiment during development

- Whether CGAL, Manifold, GEOS/libigl or a combination best serves each geometry operation.
- The exact shape/halo size of reconstruction domains.
- Whether semantic determinism is sufficient or which artifacts require byte identity.
- Which modules are performance bottlenecks worth moving to Rust/C++.
- Which intermediate tabular format is most convenient for staging.
- Whether Dutch authoritative 3D products reduce reconstruction work enough to consume directly.
- How much NVDB materially improves bridge/tunnel correctness versus global sources.
- Bytes/km², compile seconds/km² and peak RAM for the first real regions.
- Which viewer/export path gives the fastest useful demonstration.

### Decisions that genuinely must be resolved before development

Only four issues merit a pre-code decision, and they can be stated as principles rather than detailed designs:

1. **Identity invariant:** feature IDs must be stable and must not encode mutable tile/location/type semantics; external IDs may be mapped, not blindly adopted. This follows the lesson from GERS changing away from location/theme-encoded IDs. citeturn588714search12
2. **Coordinate invariant:** authoritative geographic position must retain an explicit CRS/datum/epoch where relevant, while detailed geometry may use bounded local frames. PROJ already supports the required global/local transformations. citeturn660442search6turn247224view2
3. **Ownership invariant:** one physical surface/structure must have a defined authority owner independent of delivery tile boundaries.
4. **Provenance invariant:** every derived authoritative feature must be traceable to source observations, their dates and their legal terms.

Everything else can be refined while working software is being built.