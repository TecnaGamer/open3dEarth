# Bridge Structure Recognition and Member Extraction from Airborne LiDAR

**Scope and provenance convention.** **[PUBLISHED]** denotes a result, method, specification, or documented behavior stated in a cited primary source. **[AUTHORS’ MEASUREMENT]** denotes a quantitative result measured or evaluated by the source authors on their data. **[INFERENCE]** denotes an engineering conclusion or pipeline recommendation derived here from the published evidence. Where the literature does not support a defensible conclusion, the report says **insufficient evidence**.

## Evidence boundary and main findings

**[PUBLISHED]** The strongest published evidence for reconstructing bridge *structure* from conventional national airborne laser scanning (ALS) is much narrower than the taxonomy in the prompt. At 4–10 points/m², Goebbels and Dalitz demonstrated recognition of large **suspension, cable-stayed, arch, and steel-truss** superstructures by fitting catenaries, circular arcs, and line arrangements to points above the deck. Their study does not establish ALS-only recognition of slab, beam/girder, box-girder, cantilever, culvert, bascule, lift, or swing bridges. citeturn128317search0turn269495view3

**[AUTHORS’ MEASUREMENT]** In that study, bridge type was correctly recognized for **27 of 30 bridges, or 90%**. The test set consisted principally of conspicuous large Rhine bridges rather than a representative national bridge inventory. Errors were caused by power lines and by a combined steel-truss/arch structure; fitted arches, catenaries, and upper-boundary line segments agreed with the structures to the method's 30 cm threshold, while the frequency and placement of vertical construction elements were only approximate. citeturn809808search0

**[PUBLISHED]** A companion reconstruction study using cadastral bridge footprints and 4–10 points/m² ALS explicitly concludes that airborne point clouds are unsuitable for reconstructing structures below a deck because those structures are at least partly occluded. It also reports examples where small tied-arch hangers were undetectable, a pylon was absent from the point cloud, a steel truss was too sparse for complete reconstruction, and most vertical suspension hangers were missed. citeturn269495view0turn269495view4

**[INFERENCE]** This creates a fundamental observability split for the proposed compiler. A national, mostly nadir-looking ALS survey can reliably describe **the exposed deck and sufficiently large above-deck structure**, but it usually cannot determine construction whose distinguishing geometry lies beneath the deck. Therefore, “no visible superstructure” must not be converted into “slab,” “girder,” or “box girder”; it should be represented as **unknown structural subtype** unless inventory information supplies the type.

**[PUBLISHED]** National datasets span exactly the density range where this distinction matters. AHN4 is documented at approximately **10–14 points/m²**, with some areas around 20–24 points/m², while Norway's National Detailed Height Model was acquired at a minimum of **2 points/m²**, with about 53,500 km² acquired at 5 points/m². AHN also documents centimetric point-height accuracy, but positional accuracy is not equivalent to feature observability: a 5 cm-accurate point cloud can still contain no returns from a thin cable or concealed girder. citeturn349476search0turn349476search2

**[PUBLISHED]** AHN classification is useful as an object mask rather than as a structural taxonomy. AHN3/AHN4 contain a “kunstwerken”/civil-structure class, and the programme documentation states that docks, bridges, and motorway gantries were manually moved into that class during classification. It therefore tells a compiler “this point belongs to a civil structure,” not “this is a box girder.” citeturn349476search0turn349476search1

**[INFERENCE]** The most defensible production policy is therefore asymmetric: be ambitious about **deck geometry and large above-deck signatures**, conservative about **supports and underside members**, and allow inventory records to override or constrain geometric inference when their provenance is stronger than the ALS evidence.

## Structure-type recognition from ALS

### Rule-based and geometric bridge detection

**[PUBLISHED]** Sithole and Vosselman proposed an early shape-independent bridge detector for airborne laser scanner data based on landscape cross-sections. Topological relationships in profiles generate seed bridge points, after which individual bridge regions are grown. The method was explicitly designed not to require parallel edges, constant width, or a straight alignment; bridges can curve, split, and contain holes. It detects the *existence and footprint* of a bridge, not its structural system. DOI: **10.1016/j.isprsjprs.2006.07.004**. citeturn128317search2turn128317search3

**[PUBLISHED]** Lorite Martínez et al. combined aerial-LiDAR radiometric/geometric variables with Spanish road and hydrographic networks to constrain the search region for bridges and water. Again, this is semantic bridge/water classification, not classification into slab/girder/truss/etc. DOI: **10.5194/isprs-archives-XLII-2-W13-1047-2019**. citeturn128317search4

**[AUTHORS’ MEASUREMENT]** A more recent network-oriented Australian study compared a purely geometric segmentation route with use of existing LAS point classification on six 1 km² Queensland scenes. It reported median/average bridge-identification performance of **64% for geometric segmentation and 93% for the point-classification approach**, with strong dependence on bridge/environment configuration. The same study reported median length accuracy of 85% and 95%, respectively, and median width accuracy of 66% for both methods. DOI: **10.1080/14488353.2025.2533670**. citeturn472017search0

**[INFERENCE]** These methods are useful before structural recognition: a road centerline, water/terrain context, elevation discontinuity, and existing LAS “bridge/civil structure” classes can locate and delimit the deck cheaply. They provide essentially no evidence for distinguishing slab from girder or box-girder construction.

### Model fitting for structural type

**[PUBLISHED]** Goebbels and Dalitz's structural classifier first searches for bridge-aligned planes containing points above the deck, then interprets projected upper boundaries using simple geometric families. Catenary-like curves indicate suspension systems; circular/arcuate curves indicate arches; straight-line configurations support cable-stayed or truss interpretations. Their workflow uses RANSAC, projection to bridge-aligned planes, image processing, Hough lines, and curve fitting. DOI: **10.5194/isprs-annals-VIII-4-W2-2021-121-2021**. citeturn128317search0

**[PUBLISHED]** In the related city-model implementation, planes above the deck were accepted when they contained more than 100 inliers within a 2 m plane-distance threshold and lay at least 2 m above the highest deck point; the 100-point support threshold was chosen for **4–10 points/m²** ALS. Points were projected to 10 cm raster cells, Hough segments required at least 20 supporting pixels, and gaps as large as 4 m were bridged in the projection. citeturn269495view3turn269495view4

**[AUTHORS’ MEASUREMENT]** The dedicated classification paper's 27/30 result should be read as a proof of feasibility for **large exposed superstructures**, not a generic 90% bridge-type classifier. Its failure examples include power lines being interpreted as truss-like structure and a hybrid truss/arch bridge defeating the mutually exclusive type logic. citeturn809808search0

**[INFERENCE]** For the compiler's taxonomy, ALS-observable evidence can be summarized as follows:

| Requested type | National-ALS evidence | Recommended compiler behavior |
|---|---|---|
| Suspension | **[PUBLISHED] Strongest evidence among requested types** when main cables/pylons rise well above deck; catenary fitting has been demonstrated. citeturn128317search0turn809808search0 | **[INFERENCE]** Infer only with coherent catenary + tower evidence; otherwise unknown/inventory. |
| Cable-stayed | **[PUBLISHED]** Straight inclined line families and pylons were reconstructed from above-deck returns. citeturn269495view4 | **[INFERENCE]** Require pylon plus multiple consistent stay-line detections, not isolated Hough lines. |
| Arch | **[PUBLISHED]** Arc/circle fitting works for exposed through/tied arches. citeturn128317search0turn809808search0 | **[INFERENCE]** Infer only for ribs projecting materially above deck. A deck arch beneath the roadway remains effectively invisible. |
| Truss | **[PUBLISHED]** Large through-truss geometry can generate a recognizable line lattice, but sparse ALS may omit enough members for reconstruction to fail. citeturn269495view4turn809808search0 | **[INFERENCE]** Treat as high-confidence only with repeated chord/diagonal structure; power-line rejection is mandatory. |
| Slab | **[PUBLISHED]** No demonstrated ALS-only classifier found in the primary literature searched. Under-deck structure is occluded. citeturn269495view0 | **[INFERENCE]** Unknown unless inventory supplies the type. |
| Girder | Same as slab. | **[INFERENCE]** Do not infer merely from a flat deck. |
| Box girder | Same as slab. | **[INFERENCE]** Do not distinguish from slab/girder from top-down ALS. |
| Cantilever | **Insufficient evidence** for an ALS type classifier. | **[INFERENCE]** Inventory/model-derived only unless unusually exposed above-deck form supplies independent evidence. |
| Culvert | **Insufficient evidence** for structural-type classification from national ALS. | **[INFERENCE]** Detect road/drainage crossing context, but assign culvert from inventory/hydrography or leave unknown. |
| Bascule/lift/swing | **Insufficient evidence** for an ALS classifier covering these movable types. | **[INFERENCE]** Large lift towers may be geometrically conspicuous, but that is not published evidence of reliable type recognition; prefer inventory. |

### Learned methods

**[PUBLISHED]** Deep-learning literature on ordinary ALS is much stronger for semantic **bridge/non-bridge point labeling** than for civil-engineering bridge type. Zhu et al.'s point-based convolutional network was evaluated on the 2019 IEEE GRSS Data Fusion Contest airborne-LiDAR point cloud; the “bridge” semantic class achieved an IoU of **0.8468**. The class denotes elevated roads/bridges, not structural system. DOI: **10.3390/ijgi10070444**. citeturn472017search18turn472017search37

**[PUBLISHED]** NOAA's current `bridge-classification` repository similarly processes OSM bridge geometry and USGS 3DEP LiDAR with weak supervision and a sparse 3D U-Net. Its manually annotated “gold” schema has only four classes: **Background, Ground/Water, Bridge Deck, Obstacles**. Full training/inference uses PyTorch and `spconv` and is documented around an NVIDIA-GPU environment; the CPU-only environment is for data-processing tasks. The repository is therefore useful evidence for scalable bridge-point segmentation, but not for the requested structural taxonomy and not as a CPU-only deterministic production recognizer. citeturn192341view0turn144932search2

**[PUBLISHED]** Component-level neural segmentation results do exist for **UAV LiDAR**, but acquisition geometry differs materially from nationwide ALS. The 2026 UAV LiDAR bridge dataset provides fine-grained annotations, and its associated paper targets component segmentation; the repository states that the dataset is for academic research purposes only. DOI: **10.1016/j.autcon.2026.107045**. citeturn472017search2turn472017search3

**[INFERENCE]** There is **insufficient evidence** for a learned model that takes 8–20 points/m² national ALS, optionally a road centerline, and robustly classifies the complete requested taxonomy. For an offline deterministic compiler, learned semantic bridge segmentation can be an optional candidate-generation aid, but structural type should remain rule/model/inventory driven unless a future dataset matches the actual acquisition regime and taxonomy.

## What bridge members are observable from the air

**[PUBLISHED]** The dominant physical limitation is occlusion rather than nominal ranging precision. In Goebbels' reconstruction, pier footprints could be used when supplied by cadastral data, but the paper says pillars are “in general” occluded by the deck in ALS; it separately concludes that structures below the deck cannot be reconstructed reliably because of partial occlusion. citeturn269495view0

**[PUBLISHED]** The same work demonstrates the positive case: sufficiently tall pylons, main cables, arches, and portions of truss work can be recovered from points above the deck by fitting planes, projecting them, and connecting line/curve evidence. citeturn269495view3turn269495view4

| Element | What ALS can measure | Evidence and practical accuracy |
|---|---|---|
| Deck top surface | **[PUBLISHED]** Robust deck elevations can be estimated from nearby above-ground points; Goebbels used filtered/median statistics along a medial-axis representation. ALS input was 4–10 pts/m², with source point positions reported as substantially better than 10 cm against cadastral building geometry. citeturn128317search1turn269495view4 | **[INFERENCE]** At AHN4 density, decimetric surface geometry is defensible after robust binning; centimetric sensor accuracy does not justify centimetric bridge-edge/member accuracy. |
| Abutment/counter-bearing position | **[PUBLISHED]** Can be inferred where the elevated bridge footprint transitions into terrain; Goebbels uses footprint boundary/elevation relationships and creates counter-bearing walls from terrain to deck. citeturn269495view0 | **[INFERENCE]** Longitudinal position can often be estimated to the order of a few decimetres where the transition is sharp and unobscured; vegetation/approach fill can broaden the interval. |
| Interior piers | **[PUBLISHED]** Usually occluded in nadir ALS; the cited reconstruction relied on cadastral pillar footprints when available. citeturn269495view0turn269495view4 | **[INFERENCE]** A visible side return can create a candidate, but absence of returns is not evidence of absence. Treat most interior support positions as inferred/inventory-derived, not measured. |
| Deck underside | **[PUBLISHED]** Not reliably reconstructable from ordinary ALS because it is beneath the deck. citeturn269495view0 | **[INFERENCE]** “Measured underside” should normally be prohibited in the compiler unless the acquisition metadata/point geometry demonstrates oblique under-deck coverage. |
| Deck thickness | Follows from needing both upper and lower surfaces. | **[INFERENCE]** Generally **unobservable** from national ALS; store inventory value if available, otherwise procedural or unknown. |
| Underslung girder lines / box cells | Same occlusion boundary. | **[INFERENCE]** Practically unobservable from normal national ALS. Any generated girders should be procedural, never “measured.” |
| Pylons | **[PUBLISHED]** Reconstructed in some large-bridge examples, but another pylon was absent from the point cloud. citeturn269495view4 | **[INFERENCE]** Large towers are conditionally observable; individual success depends more on view geometry and sampling than nominal vertical accuracy. |
| Main suspension cables | **[PUBLISHED]** Catenary fitting is demonstrated, but construction clutter can corrupt cable shape. citeturn809808search0turn269495view4 | **[INFERENCE]** Coarse cable centerlines are possible where multiple pulses hit the cable/bundle; diameter is not defensible. |
| Vertical suspenders | **[PUBLISHED]** Many were missed in sparse 4–10 pts/m² data; small tied-arch cables were too small to detect. citeturn269495view4 | **[INFERENCE]** Usually unobservable individually at national ALS density. |
| Stay cables | **[PUBLISHED]** Hough-line completion was used successfully on a cable-stayed bridge. citeturn269495view4 | **[INFERENCE]** Recover cable *families* as line evidence, not cable diameters or guaranteed complete sets. |
| Arch ribs | **[PUBLISHED]** Exposed arch curves were fitted to about the method's 30 cm threshold in the 30-bridge study. citeturn809808search0 | **[INFERENCE]** Good candidate for coarse centerline geometry when the rib is above the deck; hidden deck arches are not. |
| Truss chords/diagonals | **[PUBLISHED]** Line/lattice evidence can identify trusses, but one railroad truss was too sparsely sampled for complete reconstruction. citeturn269495view4 | **[INFERENCE]** Model the envelope/chord system only when strongly supported; do not claim a complete member graph. |
| Parapets/railings | **[PUBLISHED]** Goebbels' data-driven deck-height comparison did not yield a robust heuristic for railing placement, so railings were added generically. citeturn269495view0 | **[INFERENCE]** Continuous broad parapets may leave usable returns at 10–20+ pts/m²; slender rails do not merit a measured claim. |
| Expansion joints | **Insufficient published ALS evidence** found for automatic extraction at national density. | **[INFERENCE]** Treat as unobservable at 8–20 pts/m² unless exceptionally wide or supplied by inventory; procedural joints can be placed at inferred supports but must remain labelled procedural. |

**[INFERENCE]** A useful sampling sanity check is the nominal two-dimensional spacing \(1/\sqrt{\rho}\): about **0.50 m at 4 pts/m², 0.35 m at 8, 0.32 m at 10, 0.27 m at 14, and 0.22 m at 20**. These are not accuracy figures; they explain why decimetre-scale strips, cables, joints, and slender diagonals can receive zero or very few returns even when individual point coordinates are accurate.

**[PUBLISHED]** Water adds another failure mode. The DFC benchmark explicitly treats water as a separate semantic class, and national ALS programmes likewise classify or otherwise handle water separately because laser return behavior differs from ordinary solid terrain. citeturn349476search0turn349476search3

**[INFERENCE]** For bridge reconstruction, “no points below the deck” is therefore ambiguous among physical occlusion, water non-return, scan geometry, filtering/classification, and genuine open space. Clearance over a roadway can be estimated from deck elevation versus the lower road surface if that lower surface is sampled; clearance over water should be marked inferred/unknown when a contemporaneous water elevation is unavailable.

## Fusion with sparse inventory facts

**[PUBLISHED]** Bridge inventories can contain exactly the constraints that ALS lacks. For example, the U.S. bridge inventory standard includes total bridge length, maximum and minimum span lengths, number of spans, number of beam lines, span material, span continuity, and span type. Such fields are semantic/engineering observations independent of the aerial point-cloud sampling process. citeturn133022search5turn133022search6

**[PUBLISHED]** The ALS literature found here does fuse point clouds with cadastral bridge footprints, road/hydrographic networks, and semantic classifications. Goebbels uses footprints to determine bridge topology and support-related boundary geometry; Lorite Martínez et al. use road and hydrographic networks to narrow bridge/water classification regions. citeturn128317search1turn128317search4

**Insufficient evidence.** I did **not** find a primary-source method that takes the particular tuple **{span count, longest span, total length, width} + national ALS** and produces interior pier/abutment positions with a formally reported uncertainty distribution. Nor did I find a public benchmark directly evaluating that fusion problem.

**[INFERENCE]** A deterministic solution fits this problem unusually well. Parameterize the bridge along the road centerline by station \(s\). Detect the two most likely deck/approach transitions \(s_0,s_n\), and create a one-dimensional set of candidate interior-support stations from any vertical returns, local deck-edge/terrain discontinuities, water-bank constraints, cadastral features, or OSM/inventory hints. If the inventory says there are \(n\) spans, solve for \(n-1\) interior stations under hard ordering and span-count constraints.

**[INFERENCE]** A suitable objective is

\[
J(S)=
w_L\,|(\,s_n-s_0\,)-L_{\rm inv}|
+w_M\,|\max_i(s_i-s_{i-1})-M_{\rm inv}|
+\sum_i C_{\rm lidar}(s_i)
+\lambda\,R(S),
\]

where \(C_{\rm lidar}\) is low where the point cloud supplies support evidence and high where evidence contradicts a support; \(R\) penalizes implausible span patterns without forcing equal spans. With integer station bins of, for example, 0.1–0.25 m, dynamic programming can find the global optimum reproducibly on CPU.

**[INFERENCE]** Inventory facts should be encoded according to provenance rather than all treated as exact constraints. A surveyed span count can be hard; a legacy total length can be a tolerance band; a reported longest span can constrain the maximum but should not dictate which span is longest. The resulting support record should distinguish: **measured** if a stable geometric support return is directly visible; **inferred** if selected by the constrained optimization; **procedural** if introduced solely to make a type-specific model complete; and **unknown** if the feasible set remains broad.

**[INFERENCE]** Deterministic uncertainty reporting does not require Monte Carlo sampling. Preserve all solutions whose objective is within a fixed \(\Delta J\) of the optimum; for each support, report the minimum/maximum station occupied by that support across the near-optimal set, plus the score margin between the best and second-best materially different support layouts. An interval such as `pier_2.station = 121.4 m [120.7, 123.1], inferred` is more faithful than a fabricated centimetric coordinate.

**[INFERENCE]** Validation should be bridge-wise, not point-wise. Ground truth should be surveyed bearing/pier centerlines, construction drawings, authoritative BIM/asset records, or independently acquired dense terrestrial/UAV scans. Report longitudinal support error, span-length error, correct span-count rate, 95% interval coverage, and calibration versus confidence class. Split validation geographically or by bridge, not by points from the same bridge, to prevent near-duplicate geometry entering both training/tuning and test sets.

## Offline open-source implementations

| Software/code | Documented capability | Language / license | Maturity and determinism assessment |
|---|---|---|---|
| **PDAL** | **[PUBLISHED]** General point-cloud pipeline with ground filters, clustering, normals, local covariance features, height-above-ground and other building blocks; no documented bridge-structure classifier is included. citeturn526129search0turn526129search12 | **[PUBLISHED]** C++ core with CLI/Python bindings; **BSD**, permissive. citeturn526129search0 | **[INFERENCE]** Best foundation for the compiler. Mature and automation-friendly. Deterministic when filters, ordering, threading, and seeds are controlled; do not assume arbitrary neighborhood/parallel pipelines are bitwise reproducible across versions/platforms. |
| **CloudCompare** | **[PUBLISHED]** Desktop/CLI point-cloud processing; optional `qRANSAC_SD` performs automatic RANSAC shape detection. citeturn526129search4turn526129search5 | **[PUBLISHED]** Predominantly C++; repository describes the application as **GPL**. citeturn526129search2turn526129search3 | **[INFERENCE]** Mature as an inspection/processing application but awkward as the core of a planetary compiler. **GPL flag:** linking/redistribution architecture deserves legal review. Strict stochastic determinism of the RANSAC plugin is not documented strongly enough to rely upon: **insufficient evidence**. |
| **TX-BRIDGE** | **[PUBLISHED]** Extracts bridge-deck data from USGS 3DEP/Entwine classified bridge points, chiefly to construct “healed” terrain for flood mapping. citeturn192341view1 | **[PUBLISHED]** Python 3.8.12; **MIT**. citeturn192341view1 | **[PUBLISHED]** Repository labels itself version 0.1, preliminary. citeturn192341view1 **[INFERENCE]** Useful reference implementation for bridge masks/deck boundaries, not type/member extraction. Determinism is not explicitly guaranteed. |
| **NOAA-OWP `bridge-classification`** | **[PUBLISHED]** OSM + USGS LiDAR pipeline, weak supervision, sparse 3D U-Net, four point classes; designed to scale to hundreds of thousands of bridges. citeturn192341view0turn144932search2 | **[PUBLISHED]** Python; NOAA organization listing identifies **Apache-2.0**. citeturn144932search0 | **[PUBLISHED]** Active repository with tests and model registry; full inference environment is GPU-oriented. citeturn192341view0 **[INFERENCE]** Valuable candidate-labeling research code, but not a match for CPU-only deterministic structural recognition. |
| **Goebbels/Dalitz reconstruction** | **[PUBLISHED]** Bridge decks plus large pylons/cables/arches/trusses from ALS and cadastral footprints; RANSAC/Hough/curve fitting. citeturn128317search0turn128317search1 | **Insufficient evidence:** no maintained public implementation with a verifiable open-source license was found in this search. | **[INFERENCE]** The algorithms are simple enough to reimplement deterministically without inheriting a research codebase. |

**[PUBLISHED]** PDAL's license is a BSD license, making it considerably simpler to embed in proprietary or permissively licensed offline software than GPL CloudCompare. citeturn526129search0turn526129search2

**[INFERENCE]** For strict reproducibility, avoid conventional random RANSAC in the production path. For the small, road-aligned bridge crops, deterministic enumeration or ordered hypothesis generation is feasible: derive candidate planes/curves from sorted point tuples or fixed quantized bins, evaluate hypotheses in a stable order, and resolve equal scores lexicographically. Hough accumulation is naturally easier to make deterministic than randomized sampling.

**[INFERENCE]** A production stack of **PDAL + GEOS/OGR-style vector operations + a small custom C++ or Rust geometry kernel** is preferable to embedding CloudCompare. Python is appropriate for experimentation and batch orchestration, but a compiler seeking exact reproducibility across planetary runs benefits from explicit sorting, fixed floating-point tolerances, versioned parameters, and serialized intermediate evidence.

## Benchmarks and ground truth

**[PUBLISHED]** The closest widely available national/large-area ALS semantic benchmark is the **2019 IEEE GRSS Data Fusion Contest US3D** dataset. It covers roughly 100 km² in Jacksonville and Omaha, includes airborne LiDAR with an aggregate nominal pulse spacing of approximately **80 cm**—about 1.56 pulses/m²—and labels “elevated roads and bridges” as a semantic class. It does **not** provide pier, abutment, girder, cable, truss-member, or structural-type ground truth. citeturn349476search3

**[PUBLISHED]** The DFC terms are also unsuitable for an unrestricted commercial compiler benchmark: redistribution is forbidden and scientific-publication use is subject to case-by-case approval from the organizers/data owners. Thus it is useful for published semantic comparisons but is **not a clean commercial-use component dataset**. citeturn349476search3

**[PUBLISHED]** Zhu et al.'s bridge-class IoU of 0.8468 was measured on this DFC-style semantic task. This is evidence that learned ALS point classification can recognize a bridge surface class even at relatively sparse urban ALS density; it is not evidence that structural members or type can be recovered at that density. citeturn472017search37turn349476search3

**[PUBLISHED]** The 2026 **UAV LiDAR bridge point-cloud dataset** supplies much richer component-level annotations than DFC and is directly associated with DOI **10.1016/j.autcon.2026.107045**. Its repository explicitly restricts the dataset to **academic research purposes only**. It is therefore both acquisition-mismatched to national ALS and unsuitable as a commercial-use training/validation corpus without separate permission. citeturn472017search1turn472017search3

**[PUBLISHED]** ISPRS urban semantic-labeling benchmarks provide reference data and evaluation infrastructure for ALS/urban-classification research, but they are general urban semantic benchmarks, not bridge-component inventories. citeturn349476search4

**Insufficient evidence.** No public benchmark was found that simultaneously has all of the following: **ordinary national fixed-wing ALS density, individual bridge-member ground truth, structural-type labels matching the requested taxonomy, surveyed support locations, and a licence clearly permitting commercial use**.

**[INFERENCE]** That absence matters more than the lack of a sophisticated classifier. A useful BRG benchmark should probably be created from a stratified sample of national ALS bridges paired with authoritative bridge plans/surveys, with ground truth expressed in the compiler's own provenance-aware schema. A few hundred bridges deliberately stratified by density, scan angle, water/road crossing, vegetation, and type would be more informative than a very large UAV dataset with fundamentally different visibility.

## Recommended deterministic CPU pipeline

**[PUBLISHED]** There is evidence that conventional geometric reconstruction is computationally modest. In Goebbels' 482-bridge workflow, all bridges in a 1 km² tile were processed together; after loading that tile and its neighbors, per-bridge calculation took **at most a few seconds on an i5 laptop** for 4–10 points/m² data. citeturn269495view1

**[INFERENCE]** For planetary scale, the compiler should exploit the road/inventory index before touching LiDAR. Tile the road network and build a bridge candidate table from inventory records, OSM bridge/tunnel/layer semantics, road–hydro intersections, and existing national LAS classes. Read only a road-aligned corridor around each candidate—typically the known width plus a safety margin—and share decompressed tiles among all bridges intersecting them.

**[INFERENCE]** Transform every crop to a bridge-local coordinate system: longitudinal station \(s\), transverse offset \(t\), and elevation \(z\). Stable-sort points by quantized \(s,t,z\) plus source-tile and point index before processing. Preserve LAS class, return number, scan angle/channel where available, source epoch, and strip identifiers; those are useful later for separating true absence from sampling/occlusion.

**[INFERENCE]** The first geometry level should be deliberately type-agnostic. Estimate the deck surface from robust longitudinal/transverse bins, fit a low-order piecewise planar or spline surface, find deck sides from occupancy/elevation boundaries, and estimate start/end stations from the approach-to-elevated-surface transition. Output deck polygon, road-aligned centerline, top-surface elevation function, length, width, crossfall/grade where supported, and clearance against a sampled lower road/terrain/water surface. These become **measured** only where direct point support exists.

**[INFERENCE]** Next run support inference. Use visible vertical evidence where present, but never require it. Combine the inventory's span count/length facts with candidate support stations in the deterministic dynamic-programming formulation described above. Output support *intervals* if multiple layouts fit nearly equally well. Do not convert inferred support stations into “measured piers.”

**[INFERENCE]** Only then attempt structural classification, using a whitelist of evidence-bearing rules: a coherent catenary family plus towers can vote for suspension; tower plus multiple convergent straight cable families for cable-stayed; one or more large smooth ribs for arch; repeated chords/diagonals for truss. Any type whose diagnostic members should lie below the deck remains unknown unless supplied by inventory. A classifier should have an explicit `UNKNOWN` class rather than forcing a winner.

**[INFERENCE]** Above-deck member extraction should be coarse and topology-first. Record fitted centerlines/envelopes for arch ribs, main cables, tower axes, stay-line families, or major truss chords, with residual and point-support statistics. Generate visually complete secondary members only as **procedural geometry**. Never let procedural geometry feed back into “measured” provenance.

**[INFERENCE]** Power-line rejection needs its own rule because it is a published failure case. Candidate cables/lines should be tested for spatial relationship to the deck and towers, consistency across both sides of the bridge, termination at plausible structural nodes, and continuity beyond the bridge footprint. A catenary or line that simply crosses the bridge and continues into the surrounding corridor should be rejected or strongly down-weighted. citeturn809808search0

**[INFERENCE]** Vegetation should likewise be treated as an explicit nuisance class. Goebbels reports trees producing wrong deck elevations and being mistaken for superstructure; therefore local roughness, return structure/classification, height continuity, and persistence across scan strips should gate superstructure fitting. citeturn269495view1

### Density gates

**[PUBLISHED]** Published geometric superstructure reconstruction has been demonstrated at **4–10 points/m²**, but even within that range thin hangers, a pylon, and parts of a truss were missed. citeturn269495view4

**[PUBLISHED]** At approximately 1.56 pulses/m², the DFC data support semantic bridge-class recognition, but there is no member-level bridge ground truth demonstrating reconstruction of structural systems. citeturn349476search3turn472017search37

**[INFERENCE]** I recommend two different thresholds rather than pretending the literature supports one sharp physical boundary:

| Effective local density on the bridge | Compiler claim policy |
|---|---|
| **<4 pts/m²** | **Hard L1-only gate.** Deck/top-surface geometry, footprint/length/width, and clearance where the lower surface is independently observable. No ALS-derived structural type or member graph. |
| **4–8 pts/m²** | **L1 by default.** Permit only a low-risk “above-deck signature” hint when a very large arch/catenary/tower/lattice is supported by many points. Do not promote ordinary structural subtype. |
| **8–20 pts/m²** | Permit coarse classification of *exposed* arch/truss/cable-stayed/suspension systems when model support and ambiguity tests pass. Still do not infer slab/girder/box-girder from absence of exposed members. |
| **>20 pts/m²** | More parapet and secondary-member evidence becomes plausible, but the occlusion boundary remains: higher nadir density does not reveal a concealed underside. |

**[INFERENCE]** Thus the requested minimum density below which the compiler should claim only type-agnostic L1 geometry is **4 points/m² as a hard floor**, while **8 points/m² is the safer production gate for making any ALS-derived structural-type claim at all**. The distinction is intentional: the 4–10 points/m² literature proves that large superstructures can sometimes be recognized near the lower end, but it also documents serious missing-member failures in that same range. citeturn269495view3turn269495view4

### CPU cost target

**[AUTHORS’ MEASUREMENT]** The only directly relevant published runtime located is the “at most a few seconds per bridge” result on an i5 laptop after point-cloud tiles were loaded. It includes a complete footprint/deck/superstructure city-model workflow at 4–10 pts/m² but is not normalized by bridge length and is not a modern controlled benchmark. citeturn269495view1

**[INFERENCE]** A reasonable engineering budget for a well-indexed implementation is **0.2–2 CPU-minutes per kilometre of bridge for L1 geometry plus inventory-constrained supports**, with **roughly 1–5 CPU-minutes/km** if full local-neighborhood features and multiple superstructure model fits are run. These are planning estimates, not published benchmarks; LAZ decompression, storage latency, corridor width, density, and vegetation can dominate. The compiler should therefore report its own counters—points read, points retained, CPU seconds per stage, and bytes decompressed—and calibrate a cost model from representative AHN/Norway/3DEP batches rather than embed those estimates as performance guarantees.

**[INFERENCE]** At planetary scale, the largest saving is architectural rather than algorithmic: never run k-nearest-neighbor or RANSAC-style processing over entire national tiles when road/inventory geometry can first reduce the problem to narrow bridge corridors. Deck reconstruction is essentially a one-dimensional-plus-cross-section problem after alignment to the road, and support inference is a small discrete optimization.

**[INFERENCE]** The final record should consequently look conservative. A typical ordinary overpass at AHN4 density might legitimately contain `deck_surface: measured`, `width: measured`, `abutment_station: inferred`, `pier_station: inferred`, `clearance: measured/inferred`, `structure_type: inventory` or `unknown`, `deck_thickness: unknown`, `girders: procedural/unknown`, `parapets: inferred or procedural`, and `expansion_joints: procedural`. A large cable-stayed bridge could additionally contain measured/inferred tower axes and stay-line families. That distinction is the central safeguard against turning sparse, top-down sampling into falsely precise structural geometry.