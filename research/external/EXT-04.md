# EXT-004: Ground-Level Visual Reconstruction

## Executive summary

**[DEDUCED]** The strongest reusable path is not a single “photorealistic reconstruction” system. Mature pieces exist for **ground/terrain cleaning, registration, semantic segmentation, building massing, procedural rendering, street-object extraction, and reusable PBR assets**, but no open system I found turns heterogeneous Earth-scale observations into clean, physically coherent, driver-eye-height scenes automatically. Confidence: **high** on the component landscape; **moderate** on the negative conclusion because the literature is large and fast-moving. citeturn414897search0turn204869search9turn461268search0turn549970view0

**[PUBLISHED]** Particularly reusable components are PDAL for LiDAR cleaning/ground classification; COLMAP/Open3D for registration and geometry operations; OSM2World for deterministic semantic 3D generation; Roofer for automatic LoD2 building reconstruction from point clouds plus footprints; Mapillary/KartaView for street imagery and extracted street features; and CC0 material/asset libraries such as Poly Haven and ambientCG. citeturn414897search0turn204869search7turn204869search9turn461268search1turn549970view0turn549970view2turn600761search0turn600761search1

**[DEDUCED]** NeRFs and Gaussian splats are valuable as **appearance references and gap-filling tools**, but current published systems are much weaker fits for authoritative collision geometry, semantic editability, deterministic regeneration and planet-scale storage. Block-NeRF required 9–24 hours on 32 TPU-v3 cores per block, while Mega-NeRF itself described interactive rendering at large scale as an open problem. citeturn598922view0turn598922view2

## Source landscape

I screened more than thirty candidate papers, repositories, standards, datasets and provider documents across semantic segmentation, street imagery, aerial imagery, LiDAR processing, photogrammetry, procedural generation, material estimation, building reconstruction and neural rendering. The table below contains the most consequential primary sources.

| ID | Title | Authors / organization | Year | Type | URL / DOI | License / terms | Full text | Claim label |
|---|---|---|---:|---|---|---|---|---|
| S1 | PDAL SMRF ground filter | PDAL project | current | software/doc | https://pdal.io/en/stable/stages/filters.smrf.html | BSD overall | Yes | PUBLISHED citeturn414897search0turn204869search5 |
| S2 | PDAL ground filters | PDAL project | current | software/doc | https://pdal.io/en/stable/tutorial/ground-filters.html | BSD | Yes | PUBLISHED citeturn414897search3 |
| S3 | USGS 3DEP LiDAR | USGS | current | dataset | https://data.usgs.gov/datacatalog/data/USGS%3Ab7e353d2-325f-4fc6-8d95-01254705638a | U.S. public domain | Yes | PUBLISHED citeturn204869search1 |
| S4 | USGS 1 m DEM | USGS | current | dataset | https://data.usgs.gov/datacatalog/data/USGS%3A77ae0551-c61e-4979-aedd-d797abdcde0e | U.S. public domain | Yes | PUBLISHED citeturn204869search3 |
| S5 | OpenAerialMap | HOT / OIN | current | dataset/service | https://openaerialmap.org/about/ | CC BY 4.0 imagery | Yes | PUBLISHED citeturn286342search5turn286342search6 |
| S6 | Open3D | Open3D project | current | code | https://github.com/isl-org/Open3D | MIT | Yes | PUBLISHED citeturn204869search7turn204869search10 |
| S7 | COLMAP | Schönberger et al. / COLMAP | current | code | https://github.com/colmap/colmap | BSD-3-Clause; dependencies separate | Yes | PUBLISHED citeturn204869search9turn204869search12 |
| S8 | OpenDroneMap | ODM project | current | code | https://github.com/OpenDroneMap/ODM | AGPLv3 | Yes | PUBLISHED citeturn414897search4turn414897search5 |
| S9 | OSM2World | OSM2World contributors | current | code | https://github.com/tordanik/OSM2World | MIT code; OSM input separately ODbL | Yes | PUBLISHED citeturn461268search0turn461268search5turn863644search0 |
| S10 | Roofer | 3DBAG / 3DGI | current | code | https://github.com/3DBAG/roofer | GPLv3 | Yes | PUBLISHED citeturn549970view0 |
| S11 | Texture2LoD3 | Tang et al. | 2025 | paper | CVPRW 2025 | Paper; code/data publication announced | Yes | PUBLISHED citeturn461268search9 |
| S12 | Mapillary imagery licensing | Mapillary / Meta | current | terms/doc | https://help.mapillary.com/hc/en-us/articles/115001770409-CC-BY-SA-license-for-open-data | CC BY-SA for imagery; API/terms also apply | Yes | PUBLISHED citeturn286342search7turn823680search3 |
| S13 | Mapillary map features | Mapillary / Meta | current | dataset/service | https://help.mapillary.com/hc/en-us/articles/115002332165-Map-features | Derived-metadata terms require care; ODbL route documented | Yes | PUBLISHED citeturn549970view2turn823680search2 |
| S14 | KartaView | Grab | current | dataset/code | https://kartaview.org/terms | Imagery/3D spatial data CC BY-SA 4.0; code MIT | Yes | PUBLISHED citeturn286342search4turn286342search9 |
| S15 | SEPIA Driving | Grün et al. | 2026 | dataset | https://github.com/FelixGruen/sepia-driving | Repository BSD-3-Clause | Yes | PUBLISHED citeturn240864view1 |
| S16 | CeyMo | Jayasinghe et al. | 2022 | dataset/paper | https://github.com/oshadajay/CeyMo | Repository appears MIT; no separate data-specific license was verified | Yes | PUBLISHED / LICENSE CAUTION citeturn240864view2turn468794search1 |
| S17 | RoadGIE / WorldRoadSeg-360K | Peng et al. | 2026 | paper/code/dataset | https://openaccess.thecvf.com/content/CVPR2026/html/Peng_RoadGIE_Towards_A_Global-Scale_Aerial_Benchmark_for_Generalizable_Interactive_Road_CVPR_2026_paper.html | Dataset/code license not verified from retrieved primary material | Yes | PUBLISHED citeturn832874search2turn240864view0 |
| S18 | Cityscapes | Cordts et al. | 2016 | dataset | https://www.cityscapes-dataset.com/license/ | **Non-commercial only** | Yes | PUBLISHED citeturn286342search0 |
| S19 | OpenLane-V2 | Wang et al. | 2023 | dataset/code | https://github.com/OpenDriveLab/OpenLane-V2 | Data CC BY-NC-SA 4.0; code Apache-2.0 | Yes | PUBLISHED citeturn468794search4turn468794search5 |
| S20 | SAM 2 | Meta | 2024 | model/code | https://github.com/facebookresearch/sam2 | Apache-2.0 checkpoints/code/training | Yes | PUBLISHED citeturn302955search0turn302955search1 |
| S21 | MMSegmentation | OpenMMLab | current | code | https://github.com/open-mmlab/mmsegmentation | Apache-2.0 | Yes | PUBLISHED citeturn302955search2 |
| S22 | Poly Haven | Poly Haven | current | asset library | https://polyhaven.com/license | CC0 | Yes | PUBLISHED citeturn600761search0 |
| S23 | ambientCG | ambientCG | current | asset library | https://docs.ambientcg.com/license/ | CC0 | Yes | PUBLISHED citeturn600761search1 |
| S24 | Material Palette | Lopes et al. | 2024 | paper/code | https://openaccess.thecvf.com/content/CVPR2024/html/Lopes_Material_Palette_Extraction_of_Materials_from_a_Single_Image_CVPR_2024_paper.html | Code/models described as open source; exact repo license not independently verified here | Yes | PUBLISHED citeturn600761search10 |
| S25 | SurfaceNet SVBRDF | Vecchio et al. | 2021 | paper/code | https://openaccess.thecvf.com/content/ICCV2021/papers/Vecchio_SurfaceNet_Adversarial_SVBRDF_Estimation_From_a_Single_Image_ICCV_2021_paper.pdf | Code MIT | Yes | PUBLISHED citeturn600761search8turn600761search12 |
| S26 | Block-NeRF | Tancik et al. | 2022 | paper | https://arxiv.org/abs/2202.05263 | Paper; training data not generally open | Yes | PUBLISHED citeturn394145academia6turn598922view0 |
| S27 | Mega-NeRF | Turki et al. | 2022 | paper | https://arxiv.org/abs/2112.10703 | Code/data rights vary; UrbanScene3D research/education only | Yes | PUBLISHED citeturn394145academia7turn598922view2 |
| S28 | 3D Gaussian Splatting | Kerbl et al. | 2023 | paper/code | https://repo-sam.inria.fr/fungraph/3d-gaussian-splatting/ | Original implementation has its own research-oriented licensing terms; do not assume permissive commercial use | Yes | PUBLISHED citeturn394145search0 |
| S29 | Hierarchical 3D Gaussians | Kerbl et al. | 2024 | paper/code | https://repo-sam.inria.fr/fungraph/hierarchical-3d-gaussians/ | Verify repo license before production use | Yes | PUBLISHED citeturn394145search5 |
| S30 | Nerfstudio | Berkeley/community | current | code | https://github.com/nerfstudio-project/nerfstudio | Apache-2.0 | Yes | PUBLISHED citeturn394145search1turn394145search2 |

**[PUBLISHED]** Google Street View is unsuitable as a source for this derived-world use under standard Google Maps Platform terms: Google explicitly prohibits using its content to construct 3D or terrain models and prohibits bulk extraction/storage outside the service. citeturn823680search5turn823680search6

## Ranked reuse candidates

The ranking is for **component reuse in offline world compilation**, not for selecting an overall architecture.

| Rank | Candidate | What it provides | License / obligation | Maturity | Evidence | Integration risk | Failure modes addressed |
|---:|---|---|---|---|---|---|---|
| 1 | **PDAL** | LiDAR ingest, reprojection, ground/non-ground classification, filtering | BSD | Mature, actively maintained | High | Low | DSM contamination, trees/buildings in terrain, noisy LiDAR citeturn414897search0turn414897search1turn204869search5 |
| 2 | **COLMAP + Open3D** | SfM/MVS, camera registration, point-cloud registration, ICP/GICP, geometry processing | BSD + MIT; dependency audit needed | Mature | High | Low–medium | Misregistered street imagery/LiDAR; camera-pose refinement citeturn204869search7turn204869search8turn204869search9 |
| 3 | **OSM2World** | Deterministic vector-to-3D roads, lanes, buildings, bridges, tunnels, trees, furniture, PBR export | MIT software; OSM data ODbL attribution/share-alike rules | Mature and active | High | Medium | Missing generic 3D asset generation; lane markings; semantic rendering baseline citeturn461268search1turn461268search7turn863644search3 |
| 4 | **Roofer** | Fully automatic LoD2/2.2 buildings from point cloud + roofprint | GPLv3 | Active, production-backed by 3DBAG | High | Medium due GPL boundary | Flat/poor roofs; building massing; clean low-poly geometry citeturn549970view0 |
| 5 | **Mapillary imagery + map features** | Street appearance, signs, lights, hydrants, benches, lane markings, triangulated map objects | Imagery CC BY-SA; derived metadata terms/ODbL path require provenance discipline | Large-scale production service | High | Medium–high legal/data-model risk | Missing street objects, facade/ground appearance, sign placement citeturn286342search8turn549970view2turn823680search2 |
| 6 | **KartaView** | Open street-level images and some high-coverage regional imagery | CC BY-SA 4.0 imagery/3D data; MIT code | Operational | High | Medium | Street appearance where Mapillary is sparse; independent source diversity citeturn286342search4turn286342search9 |
| 7 | **Poly Haven + ambientCG** | Reusable high-resolution PBR materials and some assets | CC0 | Mature | High | Low | Blurry imagery; unique-texture storage explosion; generic materials/assets citeturn600761search0turn600761search1 |
| 8 | **SAM 2 + MMSegmentation** | Permissively licensed segmentation infrastructure/models | Apache-2.0 | Active/mature | High for tooling, task-specific quality must be measured | Medium | Pixel-level semantic extraction from street/aerial data citeturn302955search0turn302955search2 |
| 9 | **SEPIA Driving** | Camera+LiDAR plus unusually rich road-surface, lane, visibility and world-coordinate labels | Repo BSD-3-Clause; verify downloaded-data terms separately | New in 2026 | Medium-high | Medium | Lane boundaries, road semantics, occlusions, cross-view projection citeturn240864view1 |
| 10 | **Material Palette / SurfaceNet** | Photo-to-PBR/SVBRDF estimation | SurfaceNet code MIT; Material Palette license needs re-verification | Research-grade | Medium | Medium–high | Real-world material matching, roughness/normal estimation citeturn600761search8turn600761search10 |

### Semantic ground and road detail

**[PUBLISHED]** High-resolution road extraction is no longer a fundamentally unsolved segmentation problem, but topology and cross-domain generalization remain problematic. WorldRoadSeg-360K contains 366,947 high-resolution images from 38 countries and 223 cities; its authors explicitly report that automated methods still struggle to preserve road connectivity. citeturn832874search2turn240864view0

**[PUBLISHED]** ScRoadExtractor demonstrates that existing vector centerlines can act as weak supervision for road-surface extraction: the authors report more than 20 percentage points IoU improvement over a classic scribble baseline and at least four points over then-current scribble-supervised methods on three remote-sensing datasets. citeturn832874academia6

**[PUBLISHED]** For detailed road markings, CeyMo provides eleven classes with polygon, box and pixel masks; its reported Mask R-CNN/ResNet-50 baseline reached 90.62 overall F1 while dropping to 89.08 in rain and 87.30 in shadow, illustrating that environmental variation remains material even in a modest benchmark. citeturn240864view2

**[PUBLISHED]** SEPIA is especially relevant because its annotations are tied to a high-precision 3D world model rather than only image pixels: it includes road-surface categories, lane instances, marking types, driving directions, visibility/occlusion, distance-to-surface and coordinates in image, sensor and world frames. citeturn240864view1

**[PUBLISHED]** LiDAR curb extraction is practical but not solved at global production quality. Apellániz et al. combine per-scan neural curb segmentation with sequence-level reconstruction and report that automatic pre-annotations reduced human annotation time by 50.99%; this is evidence for useful automation, not evidence of flawless autonomous curb reconstruction. citeturn832874academia7

### Materials, buildings and reusable assets

**[PUBLISHED]** Material Palette estimates reusable albedo, normal and roughness maps from image regions and is explicitly designed to turn material appearance in photographs into PBR assets; SurfaceNet similarly estimates high-resolution SVBRDF properties from a single image. These are much closer to the project's “semantic geometry + reusable material” goal than baking each photograph into a unique scene texture. citeturn600761search10turn600761search12

**[DEDUCED]** Material estimation from arbitrary street photography should be treated as a **material-classification/appearance-hint source**, not authoritative physics. Illumination, weathering, camera tone curves and view angle make single-image albedo/roughness separation underconstrained; the existence of learned inverse-rendering methods does not remove that ambiguity. The papers themselves frame the problem as estimation and use learned priors or generated material domains. citeturn600761search10turn600761search12

**[PUBLISHED]** Poly Haven and ambientCG both provide CC0 assets, including PBR texture maps; Poly Haven exposes common interchange forms such as glTF and maps including AO, roughness and normals. This makes them unusually straightforward sources for globally reused generic surface classes. citeturn600761search0turn600761search5turn600761search1

**[PUBLISHED]** Roofer already solves an important piece that should not be reinvented casually: automated LoD2 building reconstruction from a point cloud plus a 2D roofprint, producing CityJSONSequence and multiple refined LoDs. It is explicitly used in production for the Dutch 3DBAG pipeline. citeturn549970view0

**[PUBLISHED]** Street imagery can then enrich clean low-detail buildings. Texture2LoD3 rectifies panoramic imagery onto existing building surfaces and segments facade components; the authors report an 11% improvement in facade-segmentation accuracy while retaining georeferencing, watertightness and low-poly structure. They nevertheless describe LoD3 reconstruction itself as unresolved. citeturn461268search9

### Registration

**[PUBLISHED]** COLMAP is a mature general-purpose SfM/MVS pipeline, while Open3D implements conventional and generalized ICP, robust kernels and registration evaluation. These are appropriate baselines for camera-to-world and point-cloud alignment rather than writing new registration solvers first. citeturn204869search8turn204869search9turn204869search10

**[PUBLISHED]** Mapillary's own production documentation demonstrates why registration uncertainty must survive downstream processing: its extracted objects are triangulated from multiple images, and Mapillary states that positional accuracy depends on source-image GPS accuracy. citeturn549970view2

**[DEDUCED]** Misregistration should therefore be measured in meters/pixels and propagated as confidence rather than hidden by texture blending. A 20–50 cm offset that looks small in aerial imagery can visibly move a curb, door, sign or road marking at driver eye height; this conclusion follows geometrically from the scale of those objects, but I did not find a universal published threshold for acceptable simulation-scene registration.

## What should not be built again, and what remains open

### What should not be built ourselves

1. **Basic LiDAR ground/non-ground filtering.** PDAL already contains SMRF, PMF, CSF and related filters, and USGS's 3DEP workflow demonstrates mature classified-LiDAR practice. Custom work should target difficult exceptions, not recreate morphological ground classification. **[PUBLISHED/DEDUCED]** citeturn414897search0turn414897search1turn414897search8
2. **Generic SfM/MVS and ICP registration.** COLMAP and Open3D are mature, permissively licensed and actively maintained. Replace them only if a measured failure requires a specialized algorithm. **[PUBLISHED/DEDUCED]** citeturn204869search7turn204869search9
3. **OSM-to-basic-3D extrusion and generic street furniture.** OSM2World already supports more than 250 OSM tags, PBR materials, multiple LoDs and open exports, including roads, buildings, lane markings, bridges, tunnels and street furniture. It is a strong reference implementation even if its geometry is not sufficient for simulation authority. **[PUBLISHED]** citeturn461268search1turn461268search7
4. **LoD2 roof reconstruction from footprints and LiDAR.** Roofer is a production-backed automated implementation; a new implementation should first demonstrate a missing requirement Roofer cannot meet. **[PUBLISHED/DEDUCED]** citeturn549970view0
5. **Generic PBR asset capture.** CC0 libraries already contain substantial high-quality materials and models. Building another generic asphalt/brick/stone/wood library would spend effort on solved asset production rather than geographic inference. **[PUBLISHED/DEDUCED]** citeturn600761search0turn600761search1
6. **A bespoke foundation segmentation framework.** SAM 2 and MMSegmentation provide permissively licensed modern infrastructure. Domain-specific labels and training data are still needed, but not a new training/inference framework. **[PUBLISHED/DEDUCED]** citeturn302955search0turn302955search2

### Open problems where custom work may be unavoidable

**[DEDUCED, high confidence] Semantic fusion is the central unsolved problem.** I found no mature open pipeline that jointly reconciles aerial imagery, street imagery, vector maps, bare-earth LiDAR, structural LiDAR and procedural priors into one clean, simulation-grade environment while retaining uncertainty and provenance. The fact that mature tools each solve only portions of this problem, while current road-extraction work still reports topology failures and LoD3 work calls object-oriented reconstruction unresolved, is strong evidence of the gap. citeturn240864view0turn461268search9turn549970view0

**[DEDUCED, high confidence] Fine ground-detail reconstruction is not production-solved globally.** Markings and curbs are individually detectable, but there is no evidenced system here that reconstructs all curbs, gutters, manholes, sidewalk edges, drainage, patching and pavement material boundaries globally with simulation-grade geometry. CeyMo and curb-detection research are task-specific rather than full-scene pipelines. citeturn240864view2turn832874academia7

**[DEDUCED, high confidence] Appearance-to-reusable-asset matching is immature.** Material Palette can infer material representations and OSM2World can place semantic assets, but I found no mature open service that reliably recognizes a real facade/tree/barrier/bench, selects a legally distributable canonical asset, parameterizes it, and validates the result at planet scale. citeturn600761search10turn461268search1

**[DEDUCED, high confidence] Clean LoD3 facades remain a research problem.** Texture2LoD3 explicitly frames LoD3 reconstruction as unresolved; recent procedural-reconstruction research continues to focus on dominant visible facades and simple mass models rather than complete globally robust buildings. citeturn461268search9turn461268academia12

**[DEDUCED, moderate-high confidence] There is no established driver-eye-height world-quality metric.** Road-perception papers use IoU/F1/topology metrics; neural rendering uses PSNR/SSIM/LPIPS; building reconstruction has geometric/semantic metrics. I found no standard metric combining geometric correctness, readable markings, material plausibility, temporal stability and simulation utility from a driver's moving viewpoint. citeturn240864view2turn598922view0turn598922view2

## Failure modes, neural reconstruction and measured costs

### Main candidate limitations

| Candidate | Important limitations |
|---|---|
| PDAL ground filtering | Morphological filters depend on scale/slope/window parameters and can misclassify abrupt terrain or structures; PDAL documents multiple alternatives rather than a universally superior classifier. **[PUBLISHED]** citeturn414897search0turn414897search3 |
| COLMAP | Multi-view reconstruction depends on texture, coverage, calibration and pose quality; Mega-NeRF authors reported that their COLMAP dense baseline failed on scenes containing many sky pixels until foreground masking was added. **[PUBLISHED]** citeturn598922view3 |
| OSM2World | Geometry follows mapped semantics; missing/wrong OSM data remains missing/wrong geometry. It is a generator, not an independent truth-reconstruction system. **[DEDUCED]** supported by its vector-to-3D design. citeturn461268search0turn461268search7 |
| Roofer | Requires a point cloud and roofprint and targets building LoD1/2 rather than facade-detail LoD3. GPLv3 may affect integration strategy. **[PUBLISHED]** citeturn549970view0 |
| Mapillary | Coverage and capture quality vary; object positions depend on image geolocation and multiple observations. Attribution/share-alike and derived-metadata terms must be tracked. **[PUBLISHED]** citeturn549970view2turn286342search7turn823680search2 |
| KartaView | Open imagery is useful but coverage is uneven; some especially dense regional datasets use an access-request process even though KartaView states the imagery is CC BY-SA. **[PUBLISHED]** citeturn286342search9 |
| Single-image PBR estimation | Reflectance, illumination and geometry are entangled; methods use learned priors and should not be interpreted as physically measured BRDF values. **[DEDUCED]** citeturn600761search10turn600761search12 |
| Cityscapes / OpenLane-V2 | Excellent research benchmarks but restrictive for a commercial or unrestricted planet product: Cityscapes is non-commercial; OpenLane-V2 data is CC BY-NC-SA. **[PUBLISHED]** citeturn286342search0turn468794search4 |

### NeRF and Gaussian splatting

**[PUBLISHED]** Block-NeRF demonstrated city-neighborhood-scale novel-view synthesis from 2.8 million images. Each block took **9–24 hours on 32 TPU-v3 cores**, and rendering one 1200×900 image from one block took approximately 5.9 seconds in the published system. The evaluation used PSNR, SSIM and LPIPS; the work was about view synthesis rather than collision-ready semantic geometry. citeturn394145academia6turn598922view0

**[PUBLISHED]** Mega-NeRF scaled aerial NeRF reconstruction to large scenes, but the paper says the problem could not fit on one GPU, reports 27–29 hour completion times for Mega-NeRF in its three large evaluation scenes, and states that interactive NeRF rendering at scale remained an open research question. A 200,000 m² capture required about two hours of drone collection; the paper does **not** provide a clean, transferable compute-per-km² figure because hardware/configuration and scene content dominate the result. citeturn598922view2turn598922view3

**[PUBLISHED]** The original 3D Gaussian Splatting work targeted high-quality real-time novel-view rendering, and later hierarchical Gaussian work explicitly addressed the resource limits encountered with very large captured datasets. These results make splats strong candidates for local visual reference layers, but they do not by themselves provide watertight roads, semantic curbs, collision surfaces or editable building topology. citeturn394145search0turn394145search5

**[DEDUCED]** For this project, a learned radiance representation should therefore be benchmarked against a much simpler question: *does it contribute visual information that cannot be represented economically as semantic geometry + reusable materials?* Using it as the primary authoritative world representation is not supported by the cited evidence.

### Published compute per square kilometre

**[PUBLISHED]** I found **no credible general compute-per-km² figure** for the reusable semantic pipelines above. Block-NeRF and Mega-NeRF publish training times for their own spatial partitions/scenes, not transferable km²-normalized rates. Roofer's retrieved documentation states automatic large-scale operation but does not give a universal CPU-hours/km² number. PDAL performance depends heavily on LiDAR density and filter parameters. Therefore any planet-scale compute rate for these components would be an **ESTIMATE**, and I am not supplying one under the user's “published or measured only” rule. citeturn598922view0turn598922view2turn549970view0

## Small practical experiments

| Experiment | Inputs | Procedure | Success criterion | Expected effort |
|---|---|---|---|---|
| **E1 — Bare-earth recovery** | One public USGS 3DEP LiDAR tile containing buildings, trees, roads and a steep cut; corresponding 1 m DEM | Run existing classifications, PDAL SMRF, PMF and CSF; compare road cross-sections and steep edges against manually selected LiDAR points | Determine which filter retains cuts/curbs/embankments while removing roofs/vegetation; report vertical RMSE and edge displacement | 4–8 hours. All inputs public-domain; PDAL BSD. citeturn204869search1turn204869search3turn414897search1 |
| **E2 — Street-to-world registration** | 50–200 KartaView or suitably licensed Mapillary images, public LiDAR, OSM vectors | Recover camera geometry with COLMAP; align reconstructed points to LiDAR with Open3D; measure residuals at poles, signs, building corners and curbs | Median residual <0.25 m and p95 <0.75 m would be a useful exploratory target, **not a published standard** | 1–2 days. citeturn204869search7turn204869search9turn286342search4 |
| **E3 — Semantic-road surface benchmark** | OpenAerialMap imagery + OSM centerlines; optional road-marking samples from a legally suitable benchmark | Compare naïve buffered OSM roads, SAM2-assisted masks and a road-specific model; score boundary error, IoU and disconnected components | A method must improve both area accuracy and topology; reject methods that raise IoU while breaking connectivity | 1–2 days. RoadGIE demonstrates why topology needs a separate metric. citeturn286342search5turn302955search0turn240864view0 |
| **E4 — Semantic/PBR versus baked imagery** | 500 m urban street with OSM geometry, 3–5 CC0 road/building materials, licensed street photos | Render two offline products: unique projected imagery versus semantic classes with reusable PBR assets; evaluate blinded driver-height frames plus bytes/m² | Semantic/PBR version should remain visually sharper at 1.5–2 m eye height while substantially reducing unique stored texture bytes | 1–2 days. Poly Haven/ambientCG remove licensing ambiguity for the reusable materials. citeturn600761search0turn600761search1 |
| **E5 — Building enrichment** | Public footprint + LiDAR sample, Roofer, licensed street panorama | Generate LoD2 with Roofer; manually or automatically rectify facade imagery; extract windows/doors and compare to the raw textured-photogrammetry baseline | Preserve watertight low-poly building while improving facade element precision and edge sharpness | 2–3 days. Texture2LoD3 is the closest published method found. citeturn549970view0turn461268search9 |
| **E6 — Radiance-field value test** | Same 100–200 m street captured by open/licensed images | Train a Nerfstudio NeRF or permissibly licensed splat implementation; export matched viewpoints; compare PSNR/LPIPS, storage, training time, and geometric deviation of extracted surfaces | Keep neural representation only if it provides a measurable visual gain that cannot be reproduced with reusable semantic assets at much lower storage/complexity | 1–3 days on suitable GPU hardware; Nerfstudio is Apache-2.0. citeturn394145search1turn598922view0 |

**[DEDUCED]** E4 is the most decision-relevant experiment for this project. It directly tests the hypothesis that **sharp semantic geometry plus reusable PBR detail can outperform blurry unique imagery at driver height while using far less storage**. E1 and E2 should come first technically because dirty terrain and bad registration can make every visual method look worse than it really is.

## What could not be verified

The following points remain explicitly unresolved:

| Item | Status |
|---|---|
| A truly open, production-grade, global model that segments asphalt, concrete, gravel, sidewalks, curbs, markings, grass and water consistently across aerial **and** street imagery | **Not found / insufficient evidence** |
| WorldRoadSeg-360K's exact dataset redistribution/commercial license | **Not verified from the retrieved primary repository material**; do not use in production until checked. citeturn240864view0 |
| Material Palette repository's exact current software/model license | **Not independently verified**, despite the paper calling the release open source. citeturn600761search10 |
| CeyMo image-data rights separate from the repository license | **Ambiguous**; the official repository distributes the data, but I did not find a separate data-specific license in the retrieved primary material. Treat as research-only until clarified. citeturn240864view2turn468794search1 |
| Whether every SEPIA downloadable dataset artifact is covered identically by the repository's BSD-3-Clause license | **Not fully verified**; inspect the actual released dataset package/terms before production training. citeturn240864view1 |
| A permissively licensed global facade dataset suitable for commercial training and redistribution at planetary scale | **Not established in this search** |
| A permissively licensed global library of standardized traffic signs, street furniture and vegetation models with enough geographic diversity to cover Earth | **Not found** |
| A published universal geometric accuracy threshold for “good enough at driver eye height” | **Not found** |
| A published objective metric that predicts driver-perceived quality across semantic geometry, PBR texturing and neural rendering | **Not found** |
| Published compute cost per km² for PDAL→building reconstruction→facade enrichment→semantic/PBR compilation | **Not found** |
| Legal effect of mixing ODbL-derived OSM databases, CC BY-SA imagery-derived content and independently licensed world products | **Requires license-specific legal analysis**; the OSMF documents ODbL share-alike requirements, while Mapillary/KartaView imagery is CC BY-SA. citeturn863644search3turn286342search7turn286342search4 |
| Standard Google Street View as a source for reconstructing the proposed world | **Verified unsuitable under ordinary Maps Platform terms**, which prohibit constructing 3D/terrain models from Google Maps Content. citeturn823680search5 |

**[DEDUCED] Final finding:** the evidence favors treating **visual reconstruction as a fusion and asset-assignment problem rather than a photogrammetry problem**. Existing open tools are already strong at cleaning LiDAR, registering observations, generating basic semantic geometry, reconstructing roof forms and supplying reusable materials. The expensive unsolved work lies in deciding *what real-world object or material is actually present, where its clean boundary is, how confident that inference is, and how to reconcile contradictory observations*. None of the systems surveyed eliminates that problem, and current neural view-synthesis work does not replace it for simulation-grade physical worlds. citeturn414897search0turn204869search9turn461268search1turn549970view0turn600761search10turn598922view0