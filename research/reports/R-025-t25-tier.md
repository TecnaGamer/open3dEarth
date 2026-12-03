# RESEARCH REPORT: Storage tier T2.5 (detailed semantic geometry + reusable high-resolution materials/assets) vs unique textured geometry; raw / working / canonical / distributed separation

- Task: R-025   Workstream: storage/economics (follow-on to R-017)   Author model: Sonnet 5.5   Date: 2026-12-03
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION
- Scope: desk research from existing repo reports only. No web access, downloads, installs, spending, outward contact. No format, DB, language, renderer or CRS is selected. Nothing here is LOCAL-MEASURED except the arithmetic re-checks in 2.2. Licence readings are not legal advice.

## 1. Executive summary
1. T2.5 is DEFINED HERE (R-017 defines only T0-T3; "T2.5" appears nowhere else in the repo): semantic detailed geometry (buildings, roads, structures) whose appearance is carried by REFERENCES into a shared, versioned library of materials and assets, plus per-object parameters. It is a candidate storage tier, not a decision.
2. No measured bytes/km2 exist for T2.5, for T3, or for instancing/dedup ratios on city data (INSUFFICIENT EVIDENCE). Everything below is ESTIMATE/HYPOTHESIS with formulas so numbers can be replaced by measurements.
3. R-017's T2/T3 arithmetic re-computes correctly from its own class table (5.2-37.3 TB and 218-1132 TB, LOCAL-MEASURED arithmetic), but its inputs are HYPOTHESIS (tri densities, area shares which sum to 100.2%, a 3x-12x urban scaling of a Dutch average). Its 3DBAG anchor (~1.65 MB/km2) is a multi-LoD building dataset with no roads and no textures, so it does not anchor "untextured buildings+roads" cleanly (flagged, 2.2).
4. DEDUCED structural result: T2.5 has a FIXED library cost L (order 0.5-450 GB depending on material count and resolution) plus a PER-AREA cost that is geometry-dominated, because textures no longer scale with area. In dense urban cores, detailed geometry (central ESTIMATE ~60 MB/km2) can exceed R-017's whole T3 low bound (100 MB/km2 lower end) only if triangle budgets are high; with modest geometry T2.5 is near T2. The saving over T3 comes from removing the area-proportional texture term, not from the geometry.
5. Global T2.5 total (ESTIMATE, section 5.3 formulas): roughly 3-425 TB corner range, ~30-40 TB central, plus library; vs R-017 T2 5-37 TB and T3 218-1132 TB. Central values are dominated by dense urban (0.2% of land by R-017's unverified share).
6. What reuse cannot give: true per-place appearance (specific facade, signage, weathering, murals, roof colour/patina, ground-truth look). What unique texture cannot give: cheap updates, determinism, small downloads, licence cleanliness, consistent resolution at close range (street level).
7. Licence (non-advice): textures copied from imagery inherit the imagery licence risk (R-014: NAIP, NLCD UNCLEAR-BLOCKING; EOX NC; Google 3D Tiles terms forbid deriving models, R-021). Author-made or clearly-licensed library assets sidestep that, but the assignment of material class from OSM/Overture tags places ODbL-derived data in the reference layer (keep separable, R-014 strategy B).
8. Recommended: keep T2.5 as an OPEN candidate; do not choose it over unique texture on evidence; run the section 8 experiments (all CPU-only, <2 GB, need methodology review first).

## 2. Requirements and problem IDs
Problem IDs touched: E1 (cold-load/streaming), E6 (RAM/CPU/storage totals), C1-C4 (buildings, facades, materials, lights; R-023 5.1 shows C2 and A10/B8 as "no research"), D1-D5 (licensing/provenance), E3/E7 (determinism, versioning, R-DET), R-ECO, R-OFF (retain instanced/procedural forms when measured to pay off), R-LIC, R-SRC, R-INT. Invariants addressed: (i) one authoritative owner per datum; (ii) every output reproducible from frozen inputs + library versions; (iii) no unlabelled number; (iv) per-feature source/licence ID travels to the distributed form.
Evidence gap: R-023 5.1 lists A10, B8, C2 as having no or only secondary research; this report therefore cannot cite any materials/appearance-pipeline study from the repo (WS10/WS12 not started).

### 2.1 Definition of T2.5 (this report's proposal)
Contains: (a) detailed semantic geometry: building shells with detail beyond LoD2 (openings, balconies, parapets, roof furniture) where source data supports it, road surfaces with lanes/curbs/markings, structures (bridges, tunnels) as semantic parts (cf. R-003, R-001e); (b) per-surface MATERIAL REFERENCES (library ID + version + parameters: tint, scale, wear seed, trim-sheet region) instead of baked pixels; (c) ASSET INSTANCES (street furniture, repeated building modules, vegetation prototypes) as prototype ID + transform + optional parameter block; (d) the shared LIBRARY: materials (PBR maps or procedural graphs), trim sheets, atlases, prototype meshes, with licence and provenance per entry.
Excludes: per-place baked imagery textures (T3), photogrammetry meshes, splat/radiance-field appearance, terrain (T0/T1), vegetation placement rules (B6/WS11), dynamic/time-varying layers, collision/physics meshes (may derive from same geometry; separate concern), lighting bakes.
Boundary rule (DEDUCED necessity): any pixel that is a function of a specific location's imagery is T3, not T2.5. A per-object colour sampled from imagery and stored as a few bytes (tint) is T2.5 parameter data but still carries the imagery-licence question (section 6.4).
Relation to R-017: T2 = untextured buildings+roads (R-017 5.3). T2.5 = T2 geometry with greater detail + references + library. T3 = textured/photoreal geometry+texture.

### 2.2 Re-check of R-017 tier numbers (requested)
| R-017 claim | Check | Status |
|---|---|---|
| Area shares of land classes sum to 100% | 0.2+0.8+20+30+12+18+10+9.2 = 100.2% | Minor arithmetic inconsistency; shares themselves ESTIMATE and urban 1% (dense+suburban) is not sourced; real impervious/built share may differ materially (UNSUPPORTED here) |
| T2 5-37 TB | recomputed 5.2-37.3 TB (LOCAL-MEASURED arithmetic from its table) | arithmetic reproduces; inputs HYPOTHESIS |
| T3 218-1132 TB | recomputed 217.8-1132.4 TB | reproduces; inputs HYPOTHESIS |
| 3DBAG ~1.7 MB/km2 | 68.55 GB / 41,500 km2 = 1.65 MB/km2 reproduces. But 3DBAG 68.55 GB is one FlatCityBuf of 10.77 M features with attributes and (per general knowledge, UNVERIFIED here) multiple LoDs; no roads; NL area figure is "general figure", not from source | Weak anchor for "untextured buildings+roads"; also 3DBAG is from lidar+footprints with LoD1.2-2.2 only, not "detailed" T2.5 geometry |
| T2 dense-urban 5-20 MB/km2 = 3DBAG x3-12 | scaling factor has no source | UNSUPPORTED (HYPOTHESIS) |
| T3 per-class texture (0.1-1 B/px, x1.33 pyramid) | texture term alone at 20 cm: 3.3-33 MB/km2; at 10 cm: 13-133 MB/km2 (LOCAL-MEASURED arithmetic). R-017 dense-urban 100-600 therefore needs ~10 cm at the high BPP end plus meshes | consistent only at 10 cm GSD; global 10 cm imagery availability UNSUPPORTED |
| T3 average 1.5-7.6 MB/km2 of land vs MSFS 13-17 MB/km2 | 1.462-7.6 reproduces; R-017's own caveat that MSFS is source not delivered stands | OK as comparison with caveat |
| "KTX2/AVIF figures not verified" | still unverified here. Only format block-size facts used below (BC7 = 8 bpp, ASTC 4x4 = 8 bpp, 6x6 = 3.56 bpp, 8x8 = 2 bpp; fixed block-compression geometry, DEDUCED from the formats' block definitions, not re-fetched) | flagged |
| Global 1 m source does not exist (T1) | not rechecked; carried | carried |
I could not support: the urban area shares, the 3-12x scaling, triangle densities (1-5 M tri/km2), and any compression ratio for AVIF/basis on aerial data.

## 3. Existing research and implementations (repo-sourced only; nothing newly fetched)
| Item | Fact | Label | Source |
|---|---|---|---|
| glTF extension EXT_mesh_gpu_instancing | per-instance T/R/S + custom attributes; no per-instance material, no animation, no fallback; Ratified (vendor) | PUBLISHED | R-019b |
| KHR_texture_basisu | ETC1S+BasisLZ or UASTC+Zstd, with PNG/JPEG fallback or extensionsRequired | PUBLISHED | R-019b |
| KTX 2.0 | mips stored smallest-first for streaming | PUBLISHED (WF summary) | R-019b |
| EXT_structural_metadata / EXT_mesh_features | Draft status in CesiumGS fork; generic property tables, feature IDs | PUBLISHED | R-019b |
| 3D Tiles 1.1 | glTF primary content; i3dm/b3dm deprecated; implicit tiling; `tilesetVersion` only for versioning; CC BY 4.0 spec | PUBLISHED | R-019b |
| I3S | OGC CS 1.3; community 1.10; spec CC BY-ND 4.0 | PUBLISHED | R-019b |
| OpenUSD | arbitrary geometry + composition (references/variants); Core Spec 1.0 excludes materials, physics (per search, secondary) | PUBLISHED / secondary | R-019b |
| R-019b canonical contract items 8-9 | retain instancing intent (prototype + transforms); physical surface material classes separate from appearance; source-quality textures with colour-space metadata so adapters transcode; licence/attribution per element | PUBLISHED (own report; DEDUCED from review) | R-019b section 9 |
| meshopt / Draco / SPZ | index ~1-1.2 B/tri; vertex data 2-4x over packed; Draco quantisation defaults | PUBLISHED (author) | R-017 |
| PMTiles internal dedup | "70%+" on vector basemaps (publisher claim; mostly blank/ocean tiles) | PUBLISHED, not transferable | R-017 |
| Overture count | ~2.35 B buildings; average 15.8 per km2 of land (2.35e9 / 149e6; DEDUCED, count is secondary) | DEDUCED | R-017 |
| MSFS | photogrammetry for ~400 cities, ML-generated buildings elsewhere (press only); proprietary | PUBLISHED secondary, reference-only | R-021b |
| Google Photorealistic 3D Tiles | visually rich, semantically empty; terms forbid caching/offline and deriving models; unsuitable as source | PUBLISHED (policy page read) | R-021 |
| CARLA | code MIT, assets CC-BY; OpenDRIVE maps authored in RoadRunner (proprietary) | PUBLISHED | R-021 |
| City reconstruction tools (roofer GPL, City3D GPL, OpenMVS AGPL) | procedural/semantic reconstruction exists; separate-process use only | PUBLISHED | R-021/R-023 L-07 |
Insufficient evidence in-repo for: trim-sheet/atlas production practice in games, procedural-material systems (Substance, MaterialX/MDL, Blender node graphs), ambientCG/Poly Haven style CC0 libraries, GPU texture-streaming practice. These are general industry knowledge I could not cite; they are HYPOTHESIS as used here and need a primary-source pass (W2-J scope).

## 4. Candidate approaches
Approach U (unique textured geometry per object/area): bake pixels from imagery/photogrammetry onto each mesh (T3).
Approach R (T2.5 reference model): geometry + material/asset references + shared library.
Approach H (hybrid, HYPOTHESIS): T2.5 baseline everywhere; unique texture/mesh only where an authoritative, licensed, high-fidelity source exists (e.g., landmarks, photogrammetry cities); the compiler stores which regime applies per feature.

### 4.1 Reuse mechanisms and limits
| Mechanism | What is shared | Limit / failure |
|---|---|---|
| Material library (PBR set) | albedo/normal/roughness/etc. per surface class | Visible repetition when tiled over large areas; limited by library size; cannot encode place-specific marks. Memory: GPU-resident cost per distinct material, not per area |
| Asset instancing (prototype + transform) | mesh + materials | Variation limited by prototype count and parameters; EXT_mesh_gpu_instancing has no per-instance material (R-019b), so tint variation needs another channel (custom attributes are allowed) |
| Texture atlas | many small textures in one image | Mip bleeding, fixed packing, atlas is a versioned unit: changing one entry rewrites/changes the whole atlas hash (update granularity) |
| Trim sheet | strips of reusable detail referenced via UV regions | Requires authored UVs per mesh and constrained shape vocabulary; poor for organic/irregular surfaces; UV region IDs become part of the content contract |
| Procedural material (graph + parameters + seed) | the graph | Determinism burden (section 7); runtime cost vs bake-at-install; limited expressiveness vs photographic complexity; graph language is a format commitment (not chosen) |
| Content-addressed dedup (hash blobs) | byte-identical blobs | Dedups only EXACT duplicates. Any per-instance tint, scale, wear baked into pixels breaks identity. Gains come only if the compiler emits identical bytes for identical logical content (R-016/R-016b determinism). Small-object explosion, GC (R-017 6) |
| Chunk-level (content-defined) dedup | similar chunks | Mesh vertex/index streams after quantisation rarely align at byte level; gain on meshes UNKNOWN (R-017 X5 unrun) |

## 5. Comparative evaluation

### 5.1 Fidelity: what each gives that the other cannot
| Property | Unique texture (T3/U) | Reuse (T2.5/R) |
|---|---|---|
| Place-specific appearance (this facade, this roof, signage, paint, graffiti) | Yes, bounded by source GSD/photos | No (only via parameters: colour tint, material class, variant index) |
| Ground-truth consistency with imagery | Yes, incl. shadows baked in (a defect for relighting, HYPOTHESIS) | No; plausible-not-true |
| Close-range resolution (cm scale) | Capped by source GSD: aerial 10-20 cm smears at street level; ground photos needed | Library materials can be authored at mm-scale texel density independent of area (limited by library, not coverage) |
| Consistency across regions | Varies with source date/quality/seams | Uniform |
| Relighting / time of day / weather | Baked lighting must be removed (de-lighting) | PBR maps are lighting-neutral by construction (DEDUCED) |
| Physical material semantics (friction, roughness class) | Needs classification from pixels | Native: material ID carries class (R-019b item: physical class separate from appearance) |
| Repetition artefacts | None | Present; mitigated by variants, macro-variation, stochastic tiling (HYPOTHESIS, untested) |
| Update (building changed) | Re-bake and re-ship the texture region | Change a record + reference |
| Missing data | Hole or blur | Default material by class (fallback) |
| Licence | Inherits imagery licence | Controlled by library licence |
| Install size | Scales with area | Fixed library + scales with geometry |

### 5.2 Size model (formulas; all ESTIMATE until measured)
Notation: per-class density parameters; A_c area of class c (km2). Per km2:
- Geometry_semantic(c) = N_b(c)*(T_b(c)*beta + r_b) + K_r(c)*B_road + N_i(c)*r_i
  N_b buildings/km2; T_b triangles per building; beta bytes/triangle after quantisation+index coding (3-8, bracketing meshopt ~1-1.2 B/index at ~2 tris per vertex plus vertex attributes; HYPOTHESIS); r_b reference bytes per building (material IDs, trim-region IDs, tint, seeds: 24-64 B); K_r road km/km2; B_road bytes per road-km (5-50 kB for meshed detail with markings/curbs; 0.2-2 kB if stored as centerline + cross-section parameters; both HYPOTHESIS); N_i instance count/km2; r_i 20-32 B per instance (position+ID+rotation+scale; DEDUCED from field sizes).
- T2.5 per-area bytes = Geometry_semantic(c) + provenance/ID overhead (ESTIMATE 5-20%).
- T2.5 library bytes L = n_mat * n_maps * res^2 * bpp * 1.33 (+ prototypes + procedural graphs); n_maps typically 3-5 (albedo, normal, roughness/AO/metal packed, optional height/emissive). Computed examples (LOCAL-MEASURED arithmetic, assumptions as shown): 200 materials at 1024^2, 0.5 B/px (ASTC-6x6-like, 3.56 bpp is ~0.44 B/px) = 0.6 GB; 1,000 at 2048^2 and 1 B/px (BC7-like 8 bpp) = 22 GB; 5,000 at 2048^2 = 112 GB; 5,000 at 4096^2 = 446 GB. L does NOT scale with area, but scales with how many distinct looks are wanted; library of regional variants (climate, culture, era) multiplies n_mat.
- T3 per-area texture = (1e6/GSD^2) * bpp * 1.33 / 1e6 MB/km2 with GSD in metres, only over areas with imagery at that GSD (see R-017 2.2 rows). Facade/street-level texture adds: facade area F (m2/building) * texel density D (texel/m2) * bpp: e.g. 300 m2 at 100 texel/m2 = 0.03 MB/building; 2000 m2 at 400 texel/m2 = 0.8 MB/building (1 B/texel, mip excluded; LOCAL-MEASURED arithmetic).

### 5.3 Per-class ESTIMATES (MB/km2 delivered, per area; library excluded)
Corner = all-low or all-high parameters (not a confidence interval; product of extremes). Central = geometric mean of ranges.
| Class | N_b /km2 | T_b | beta | K_r (road km/km2) | Instances /km2 | T2.5 corner low | T2.5 corner high | T2.5 central | R-017 T2 | R-017 T3 |
|---|---|---|---|---|---|---|---|---|---|---|
| Dense urban | 1,000-5,000 | 1,500-20,000 | 3-8 | 15-30 | 2,000-20,000 | 4.6 | 800 | ~60 | 5-20 | 100-600 |
| Suburban | 200-1,000 | 800-6,000 | 3-8 | 8-15 | 300-3,000 | 0.5 | 49 | ~5 | 1-5 | 30-150 |
| Rural/agri (and similar sparse) | 3-30 | 300-3,000 | 3-8 | 0.5-3 | 10-100 | 0.005 | 0.9 | ~0.07 | 0.05-0.5 | 2-10 |
(Building densities and triangle counts are HYPOTHESIS; the only published-derived anchor is the global mean 15.8 buildings/km2 of land, DEDUCED.)
Reading (DEDUCED from the model): the dense-urban corner-high 800 MB/km2 exceeds R-017 T3 because detailed-geometry triangle counts (20,000/building) are an upper bound not a plan; the point is that T2.5's size is a function of the chosen geometry-detail budget, and a poorly bounded detail budget can erase the gain over T3. With T_b near 1,500-6,000 central T2.5 is below T3 but above T2.

Global total (ESTIMATE; formula: S = A_land * sum_c f_c * d_c, then + L, using R-017 shares 0.2% / 0.8% / remainder at the rural row, which overestimates desert/ice): corner-low ~3 TB, central ~30-40 TB, corner-high ~425 TB; plus L (0.6-450 GB). Per R-017 prices (R2 $15/TB-mo, B2 from $6.95/TB-mo; vendor pages dated 2026-12-03, price risk noted there): central ~$0.5k/mo per copy at R2, corners ~$45 to ~$6.4k/mo (ESTIMATE; storage only, excludes egress/requests/compile). Dedup/update-cost terms follow R-017's Stored_t formula with u (churn) lower for T2.5 if the library is stable (HYPOTHESIS).

### 5.4 Effects
- Streaming (E1): T2.5 per-tile bytes are geometry-dominated and smaller, but the client must first hold the library; cold start = library fetch + tiles. Library fetch is amortised across areas (HYPOTHESIS: only if library is partitioned so a region needs a subset; otherwise first-minute cost is large). Material LOD: low-mip-first streaming is possible for KTX2 (PUBLISHED, R-019b) but applies equally to T3. Draw-call/state cost per distinct material is a runtime cost not measured here (UNKNOWN, WS18).
- Client install: T3 install scales with downloaded area; T2.5 splits into a fixed core library + per-region geometry. Offline regional packages (DATA_POLICY "regional packages") are smaller; the core library must be in every package or guaranteed present (version dependency, section 7).
- Update granularity: T2.5 updates change records, not pixels: finer-grained than T3 baked textures; but library version bumps are global events. Atlases and trim sheets are coarse update units. Releases are atomic and immutable per DATA_POLICY; changing one library material creates a new library version and, if references are by (ID,version), a manifest change but not necessarily tile changes.
- Hosting/egress: library is the hottest, most cacheable object; per-area bytes lower. Effect on request counts depends on packing (R-017 X6 unrun).

## 6. Failure modes and limitations

### 6.1 Storage-tier separation (raw / working / canonical / distributed). Mapping onto DATA_POLICY classes
| Layer | Content for T2.5 | Authority | Rebuildable? | Notes |
|---|---|---|---|---|
| Raw | source imagery, lidar, footprints, OSM/Overture extracts, asset-library source files (authored DCC files, source PBR sets, procedural graph sources) | external; read-only, content-hashed, keyed by source+version+hash (DATA_POLICY raw) | re-download if source versioned | Licence record per source. Imagery is raw regardless of tier and is NEEDED by T3 distribution but only transiently by T2.5 (if used merely to classify) |
| Working | intermediate classified surfaces, de-lit/rectified imagery, UV unwrap, atlas packing, candidate material matches, baked previews, compile scratch | none (not authoritative) | yes | Disposable (DATA_POLICY temporary/experiment). Must never be referenced by canonical data |
| Canonical | semantic geometry, material/asset reference graph, library at SOURCE quality (lossless or highest quality + colour-space metadata, R-019b item 9), provenance/uncertainty/licence per feature | the one authoritative store (DATA_POLICY canonical: never evicted without user approval) | needs frozen inputs | Library is part of canonical: a reference to a library entry must be resolvable in the same canonical epoch. Canonical must not contain engine-specific compressed texture formats |
| Distributed | tiles/packages with quantised/compressed geometry, transcoded textures (GPU-ready), manifests, subset libraries, attributions | derived, immutable per release, content-addressed (DATA_POLICY products/packages/releases) | yes, from canonical + a pinned compiler | Contains compression and layout choices (format undecided); ODbL-derived layer separable (R-014 strategy B) |
Invariant (DEDUCED): data flows raw -> working -> canonical -> distributed only; distributed is never an input back; library at distributed quality is never the canonical copy. Library entries are authored data (new class) and, unlike imagery, their canonical home is under author control, not an external vendor.

### 6.2 Failure cases
| Failure | Effect | Mitigation to test (not selected) |
|---|---|---|
| Missing asset (reference to library entry not present in package) | hole/pink fallback | Manifest closure check at compile and at client load; per-class fallback material; reference lists derived from the tile set |
| Version skew (client library v_a, tile references v_b) | wrong look, silent mismatch | Reference = (ID, content hash), not (ID only); package declares library closure; refuse or fall back |
| Reused ID with changed content | stale caches show old material; dedup collision semantics | IDs never reused; content hash plus monotonic version; tombstones (cf. R-023 W2-M identity/reuse failure class, unresearched) |
| Partial write of library/atlas | tiles reference non-existent atlas region | Atomic release (DATA_POLICY); verify hashes before activation |
| Atlas repack reorders UVs | all dependent geometry's UV regions break | Reference trim regions by stable name/ID, not coordinates; atlas is a build output |
| Library growth makes first install large | cold start cost | Partitioned library by region/theme; measure |
| Cross-platform decode differences (block compression/transcode, colour space) | different pixels | Canonical stays source-quality; distributed transcode deterministic per target; R-019b item 9 |
| Visible tiling/repetition | poor realism | Library variety, parameters, procedural macro-variation (HYPOTHESIS); perceptual test needed |
| Wrong material assignment (OSM building:material absent or wrong, or classification error) | plausible but incorrect | Store assignment provenance and confidence; default class (insufficient evidence on accuracy of tags/classifiers) |
| Procedural generator non-determinism | irreproducible builds, dedup breaks | see 6.3 |
| Imagery-derived pixels in T3 with mixed licences | cannot redistribute | per-feature licence IDs (R-SRC), separable layers |
| Detail-budget overrun (T_b unbounded) | T2.5 bigger than expected | per-class triangle/byte budgets as compile constraints |

### 6.3 Determinism of generated materials
DEDUCED requirements: a procedural material must be a pure function of (graph version, parameters, integer seed); randomness from a specified integer PRNG, not platform RNG; no dependence on thread count, iteration order of unordered containers, float contraction/FMA, or GPU driver. Floating-point results can differ across CPUs/compilers/GPUs unless the generator uses fixed-point/integer arithmetic or a pinned, correctly-specified float subset (relates to R-016b determinism analysis; not re-derived here). Two regimes (candidates): (i) generate at compile time and store the result as a library/tile blob (determinism needed only to make rebuilds byte-identical; client sees fixed pixels); (ii) generate on the client (determinism needed across all client hardware or accept visual-only equivalence, which breaks content hash identity and any cross-client "same look" guarantee). Regime (i) shifts bytes back into storage (the saving of procedural reduces); regime (ii) saves bytes but sacrifices bit-exactness. Insufficient evidence which pays off; experiment E4. Dedup and manifests depend on regime (i) byte determinism.

### 6.4 Licensing of source imagery (conservative; NOT legal advice)
- Textures copied or resampled from imagery (T3) are derived from the imagery: they inherit its licence conditions (NC, share-alike, attribution, no-redistribution). R-014/R-023: NAIP, NLCD, NOAA UNCLEAR-BLOCKING (pages unreadable); EOX cloudless is CC BY-NC-SA; Mapillary/KartaView are CC BY-SA (share-alike), and whether CV extraction from them is an "adaptation" is UNCLEAR (R-014 open point). Google Photorealistic 3D Tiles: terms forbid caching/offline and deriving models (R-021, read policy page): not a source.
- Author-made / permissively licensed library assets (T2.5 library): clearer provenance and licence, but each asset needs a verified licence record; third-party CC0/CC-BY packs are widely used in practice (HYPOTHESIS, not verified here) and need per-asset checks; CC BY requires attribution to travel with distributed copies.
- Hybrid trap: classifying surface material from imagery (a derived label, not pixels) is probably less encumbered than copying pixels (SPECULATION), but R-014 left even this UNCLEAR for CC BY-SA imagery; treat as blocked pending review for share-alike sources and as "check licence" otherwise.
- Assignments sourced from OSM/Overture tags (building:material, roof:colour) are ODbL-derived: they should live in a separable layer or attribute set with per-feature source/licence IDs; a package from which OSM-derived features can be re-extracted risks being a Derivative Database (R-014).
- Imagery-derived textures at street level can contain faces, licence plates: GDPR/personal data is unresearched (R-014 Q7). T2.5 reduces exposure by not shipping pixels, unless library entries are themselves photographic.
- Library-asset licences are the reverse dependency: all distributed packages need the library's attributions.

### 6.5 Other limitations
- All size numbers rest on HYPOTHESIS densities; R-017's compounded-error warning (>10x) applies equally.
- No in-repo evidence on repetition perceptibility, instancing ratios in real cities, or how many distinct materials are needed.
- Semantic detail (LoD3-type openings) is sourced where? Geometry detail beyond lidar/footprint LoD2 has no verified global source (roofer/City3D are LoD2; facade geometry mostly absent): T2.5's "detailed geometry" may be inferred/procedural, which makes it plausible-not-true, with accuracy semantics undecided (U-06).
- T2.5 does not remove the need for source imagery as an INPUT to classification/orientation, only for distribution.

## 7. Comparison table: T2 / T2.5 / unique-textured geometry (T3)
| Dimension | T2 untextured | T2.5 reference model | T3 unique textured |
|---|---|---|---|
| Geometry detail | LoD1-2 shells, simple roads | detailed, semantic | photogrammetry or LoD2 + texture; semantically empty if photogrammetry |
| Appearance | none/flat | library materials via references, plausible | place-specific pixels |
| Size scaling | geometry only | geometry + fixed library L | geometry + area-proportional texture |
| Global ESTIMATE (this report/R-017) | 5-37 TB | ~3-425 TB (central 30-40) + L 0.6-450 GB | 218-1132 TB |
| Install size | small | core library + regional geometry | large, area-proportional |
| Update granularity | per feature | per record; global on library bump | per baked texture region |
| Close-range quality | none | good if library authored for it; repetition | limited by source GSD |
| Determinism burden | geometry only | geometry + material gen + library versioning | geometry + baking (imagery selection by date) |
| Licensing exposure | ODbL layers, source lidar | ODbL tags in reference layer; library licences | imagery licences directly in output; weakest |
| Semantics (material class for physics/sound) | no | native via material ID | needs classification |
| Failure surface | few | missing asset, version skew, ID reuse | seams, stale imagery, licence |
| Evidence status | R-017 estimates, weak | none measured | none measured |
No row is a decision.

## 8. Recommended experiments and acceptance criteria (set BEFORE running; none run; each needs methodology review, then coordinator approval; all CPU-only, own code, no downloads, no installs, working data < 2 GB; one timing-sensitive benchmark at a time, `nice`)
Preflight (DATA_POLICY): download 0 / extracted 0 / temp <2 GB / output <500 MB / peak <2.5 GB; host free ~68 GB; first a read-only check of which encoders/tools already exist (no install; if none, experiment is limited to stdlib/own-code proxies and says so).
| ID | Experiment | Method summary | Pre-set acceptance / output |
|---|---|---|---|
| E1 | Library-vs-per-area break-even by formula | Monte Carlo over the 5.2/5.3 parameter ranges (desk; no data), sensitivity ranking | Report which parameters explain >80% of variance in T2.5 and T3 totals; prerequisite: parameter ranges signed off. Pass = ranking stable over 3 seeds |
| E2 | Synthetic-city dedup/instancing ratio | Own deterministic generator emits N buildings with M prototypes, P variants, tint/seed parameters; encode as (a) per-object baked, (b) instanced+references; count bytes with a stdlib compressor as a proxy and exact-hash dedup; vary M, P, tint-per-instance | Curves of bytes vs M, P; shows where baked-with-tint defeats exact dedup. Explicit label: measures the mechanism on synthetic data, not real cities. Pass = deliberately invalid fixture (tint baked into pixels) detected as dedup failure |
| E3 | Failure-injection on the manifest/library model | Toy store with (ID, hash, version) references; inject missing asset, version skew, reused ID, partial write, atlas repack | Pass = 100% of injected faults detected before activation with reference scheme; and the naive (ID-only) scheme demonstrably fails on the same fixtures (fail-first) |
| E4 | Procedural determinism | Pure-integer/fixed-point and float versions of a small noise-based material generator; run across thread counts, process restarts, compiler flags available on this host; hash outputs | Pass = integer version byte-identical in all runs; float version's variability recorded. Single host only: cross-vendor/ARM untested (U-05). Output: bytes of generated vs stored |
| E5 | Repetition perceptibility | Software renderer of own code (CPU) tiling a synthetic material over a plane at N library sizes; pre-registered metric (autocorrelation peak) plus a small human rating protocol if user approves human raters | Pass = metric correlates (pre-set Spearman >= 0.6) with human rating; otherwise report INSUFFICIENT EVIDENCE. Needs design review (human-rating step is optional) |
| E6 | Texture bytes proxy: unique vs library | Only if an encoder already exists locally and a locally generated synthetic aerial-like image set is used; otherwise skip | Report bytes/px vs quality curve per tool; no real imagery used; licence-clean by construction. Real-imagery version is R-017 X4 (needs approval) |
| E7 | Library partitioning working set | Synthetic region trace with per-tile material references; compute fraction of library touched per N km2 | Output: library fraction vs area curve (feeds cold-start estimate); acceptance: >=100 traces, p50/p95 |
Each experiment records tool versions, seed, input hashes, wall time, peak RSS. Real-world calibration of N_b, T_b, beta etc. needs data not authorised here (R-017 X1/X3).

## 9. Recommendations supported by evidence
- Treat T2.5 as a distinct, well-defined candidate tier; evidence does not support selecting it or rejecting it (INSUFFICIENT EVIDENCE: no measured sizes).
- Supported (DEDUCED): fixed-vs-area-proportional cost structure; reuse cannot supply place-specific appearance, and unique texture cannot supply cheap update/determinism/licence cleanliness; a hybrid per-feature regime (approach H) is structurally possible and keeps R-OFF's "retain instanced forms".
- Supported by R-019b (published/own review): canonical stores instancing intent and source-quality textures with colour-space metadata and per-element licence; physical material class separate from appearance. These should be preserved regardless of tier.
- Do not use R-017's T2 dense-urban figures or area shares as design inputs (UNSUPPORTED, section 2.2).
- Licensing: conservative working rule for design (not advice): no imagery-derived pixels in any distributed product until a licence check passes per source; keep ODbL-derived material assignments separable (U-01 option b).
- Detail budgets must be explicit compile-time constraints, or T2.5 can become larger than T3 in dense cores.

## 10. Unresolved questions
- Real bytes/km2 for T2/T2.5/T3 by class (all experiments).
- Required library size and variety for acceptable realism; repetition perceptibility.
- Whether global sources exist for "detailed" geometry (facade/openings) beyond LoD2; how much is inferred and its accuracy semantics.
- Which procedural/material standard to use (candidate-only: glTF PBR, MaterialX, MDL, USD materials; none verified here; AOUSD core excludes materials).
- Client-side material draw-call/state cost vs per-area bytes (WS18).
- Whether CV-derived material labels from share-alike or NC imagery are redistributable (R-014 open).
- Library asset licences and supply (authoring cost is labour, outside storage economics).
- Regime (i) vs (ii) for procedural generation (6.3).
- Real built-up area shares (R-017 table unsourced).

## 11. Primary-source references
No new primary sources fetched in this task. All facts above are taken from in-repo reports, each carrying its own source citations and confidence labels (secondary: not independent of each other where they share pages):
- research/reports/R-017-storage-economics.md (prices dated 2026-12-03; 3DBAG, Overture, MSFS, meshopt, Draco, SPZ figures; many from search snippets)
- research/reports/R-023-wave1-synthesis.md sections 1.4, 1.6, 5, 6 (licence conflicts L-01..L-09, storage conflicts N-01..N-04, coverage gaps A10/B8/C2, user decisions U-01/U-06)
- research/reports/R-019b-interop-review.md (glTF/KTX/3D Tiles/I3S/USD licences and features; contract items 8-9)
- research/reports/R-019-interop-catalog.md, R-021-existing-systems.md, R-021b-academic-followup.md (Google 3D Tiles terms, CARLA, MSFS press-only)
- research/reports/R-014-licensing.md (ODbL, imagery licences, UNCLEAR-BLOCKING list)
- DATA_POLICY.md (storage classes), architecture/EVIDENCE_REGISTER.md (no T2.5 entry exists; suggested standing: OPEN, DEDUCED, not independent)
Block-size facts for BC7/ASTC are general format knowledge not re-fetched this session: UNVERIFIED citation.
