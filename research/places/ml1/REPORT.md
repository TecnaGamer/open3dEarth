# RESEARCH REPORT: where learned components should enter the generator, and what comes first

- Task: ML-1   Workstream: places / generation strategy   Author model: Claude Opus (licence page reads by three
  Claude Sonnet sub-agents, ML-1a/b/c)   Date: 2026-12-10
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION. UNVERIFIED marks a
  licence or fact not confirmed on the producer's own page.
- Method: reading the repository (code constants with file:line, earlier reports and handoffs), plus web reading of
  dataset and model licence pages on 2026-12-10. Nothing was run, built, trained or downloaded. Not legal advice.
- Independence caveat (AGENTS.md rule 4): the sub-agents read pages through a summarising fetch tool, so their quotes
  are "as relayed", not checked word by word. Some rows rest on Google Earth Engine (GEE) catalog pages, which are
  official but are not the producer's own page. Re-read every licence on the primary page before writing a terms
  record. Most measured numbers quoted here come from earlier Claude-family tasks; they count as one source family.
- Private-area rule kept: no viewpoint, search or example near the excluded address.

## 1. Executive summary
1. **Learned parts should enter as measurement and calibration that writes facts, never as generators.** Every learned
   output becomes a quantised, labelled fact in a facts file, with the model, weights hash and inputs pinned. The
   compiler and any later instruction reader consume only those facts and run no model (DEDUCED from the F1-F6 and I1-I4
   invariants in auto2/FINAL.md, and from the phase-3 plan in docs/ROADMAP_PHASES.md).
2. **Start with the cheapest and most deterministic learning: automatic calibration against measured references.**
   No deep learning. The generator holds about 150 hand-set constants in the modules read (ESTIMATE; section 3). Several
   are already measured as wrong:
   - storey rule bias -0.67 m;
   - retail default height 8 m against a lidar median of 10.2 m;
   - kerb default 150 mm against a measured median of 125 mm;
   - sett, sidewalk and kerb albedo constants 2-2.6x the measured patch luminance.
   A registry plus a held-out scorer turns the pre-registered-bar method into a reusable tool.
3. **Second: regional priors, first by counting with partial pooling, then small gradient-boosted models only where they
   beat the counts under leave-region-out testing.** The measured evidence points this way. At Fells Point a
   leave-one-out regional prior beat every image extractor: floors 0.78 against OWLv2 0.57 held-out; bay spacing
   0.17 m against 0.49 m (LOCAL-MEASURED, MODEL-1). Priors are also the only thing that scales to places with no
   observations.
4. **Perception models come third, on legally usable imagery, and only after a registration and licence gate.** Our
   measured results so far are negative:
   - zero-shot facade detection did not beat the priors;
   - lidar alone and the CHMv2 canopy map both failed the tree bar (0.56 and 0.04-0.09 against 0.90).
   The bottleneck measured so far is registration and the data's date and season, not model quality.
5. **Natural environments are where learning pays most per km2**, because truth there is statistical and most of the
   planet has no lidar. Proposed recipe:
   - a rule-based biome generator driven by global rasters with permissive grants: land cover (ESA WorldCover,
     Dynamic World and CGLS-LC100, all CC BY 4.0), canopy height (ETH 2020, CC BY 4.0), soil (SoilGrids, CC BY 4.0),
     ecoregions (RESOLVE, CC BY 4.0), surface water (JRC GSW) and terrain (NASADEM, "any purpose");
   - plus learned downscaling, from 10 m classes to canopy cover, height and density statistics, trained where lidar
     gives a canopy height model.
   The first experiment (NAT-1, section 8) needs only CPU and public-domain lidar.
6. **Do not:**
   - use generative textures or image-to-3D;
   - run models in the reader;
   - use non-commercial weights or data (LoveDA, WorldClim, FABDEM, the MERIT CC BY-NC option, several TorchGeo
     weights);
   - ship CHMv2-derived facts before its licence is settled;
   - tune on held-out sets.

   Copernicus GLO-30 commercial terms are unclear (two licences in one ESA PDF) and need a human read.

## 2. Requirements and problem IDs
- Owner statement 2026-12-10: the whole Earth, no per-place hand work, natural environments not yet looked at.
- Hard owner requirement: deterministic output across machines. A shell digest that differs across machines is
  refused (USER_DIRECTIVE_2026-12-09 item 5).
- Licence rules (same directive):
  - photos are measurement-only, never textures;
  - every OSM-derived release file is ODbL;
  - Mapillary and CC BY-SA images: facts only, images private;
  - colour numbers from private photos may enter a public colour table (item 7a).
- Invariants kept (auto2/FINAL.md section 2):
  - I1: facts only change plan parameters;
  - I2: abstain rather than invent;
  - I3: determinism;
  - I4: rights by artifact and use;
  - I5: only OBSERVED facts feed priors.
- Roadmap (docs/ROADMAP_PHASES.md):
  - phase 1 is the look;
  - phase 2 is throughput;
  - phase 3 is ultra-light instructions read by a separate reader.
  A learned part must not break phase 3.

## 3. The decision map: hand-set constants, class defaults and rules today
Column key:
- **Obs?**: is the true value observable from legal data, and from which source;
- **Distance**: how far the current rule is from truth (cited numbers, LOCAL-MEASURED unless marked);
- **Scaling**: what happens in a place with less data than Fells Point;
- **Learn**: which learned class fits. (a) = calibration, (b) = regional prior, (c) = perception, "-" = keep the rule.

### 3.1 Buildings
| Decision | Current rule (file:line) | Obs? | Distance | Scaling | Learn |
|---|---|---|---|---|---|
| Footprint | OSM or release outline | Yes. Lidar where present. Overture and Microsoft footprints are ODbL (osm1 11) | IoU against lidar 0.867 Fells, 0.849 Rotterdam (ACC-1) | Global footprint layers exist; quality varies (HYPOTHESIS) | - |
| Height with lidar | p70 of cells >= 2.5 m (region `roof_percentile` 70, `min_roof_above_ground_mm` 2500) | Yes (3DEP "without use restrictions", PUBLISHED via ML-1b) | Shell height error 0.021 m; LoD1 bias +0.26 m (ACC-1) | Lidar covers only some countries (DEDUCED) | - |
| Height from levels | `storey_height_mm` 3000 + `roof_allowance_mm` 1000 (fellspoint_place3_pier1.json; scene_osm.py:453) | Yes, where lidar overlaps tagged buildings | Median -0.67 m, MAE 1.44 m. Best constant 3.55 m has the same MAE (osm1 3.4). Calibration removes bias, not scatter | `building:levels` on 5.7 % of buildings worldwide (osm1 3.3) | (a) then (b) |
| Height default by type | `default_heights_mm` (`*` 9 m, retail 8, terrace 10, apartments 15) | Yes, with lidar | Retail 8 against 10.2 m (n 77); church 9 against 15.8 (n 2); others within 1 m (osm1 3.4) | The only fallback for most of the planet (DEDUCED) | (a) per region, (b) from footprint features |
| Multi-part massing | One scalar per id; HGT-1 refuses multi-part | Yes, lidar height clusters | Pendry head 13.34 m against about 20 m (HGT-1) | `building:part` on 0.7 % of buildings (4.83 M of 714 M, osm1) | (b) for part-split likelihood; mostly a rule |
| Roof shape | Lidar shapes or release LoD1; `roof:shape` rarely tagged | Yes: lidar; 3D BAG LoD2.2 in NL | LoD1 flat/pitched agreement 0.53 (ACC-1) | `roof:shape` on 1.3 % of buildings worldwide | (b): footprint, era, region give a roof class; (c) from orthophoto |
| Roof colour and material | Every up face uses the `roof_flat` asphalt proxy (level.py:25) | Partly. Legal orthophoto (iMAP 2023 EXCLUDED, FACT-1; NAIP terms UNVERIFIED in the catalog); lidar intensity uncalibrated | One grey, where most real flat roofs are light (CMP-1 5.4, viewed) | `roof:colour` about 0.4 % worldwide | (c) ortho brightness class; (b) class prior |
| Facade family and era | `STYLE_SETS` era weights (facade.py:113-127), "calibrated by eye" | Partly. Street photos (CC BY-SA, facts only, registration-limited) | Not measured as a distribution | Style set chosen by hand per place (SCALING.md 1) | (b) partial pooling |
| Floors | Eave height divided by the storey range of the family (facade.py FAMILIES `storey`) | Partly (photos) | Geometry prior 0.75 exact held-out; regional prior 0.78; OWLv2 0.57 (MODEL-1) | Needs only height, so it scales | (b); (c) later |
| Bays, window size | FAMILIES `bay`, `win_w`, `win_h` (facade.py:87-111, ESTIMATE) | Partly (photos) | Bay spacing MAE: prior 0.17 m, OWLv2 0.49 m held-out (MODEL-1) | Invented everywhere without photos | (b) |
| Shopfront | Use words (facade.py:82); POIs unused | Yes: OSM POIs inside footprints (osm1 O1) | Prior balanced accuracy 0.50; OWLv2 1.00 on 7 (MODEL-1) | `shop` 7.3 M and `amenity` 35.6 M worldwide | Rule from POIs first; (c) later |
| Wall colour | `_ROW_WALLS` weights (facade.py:133) and palettes (facade_tex.py:23-72) | Partly (photo numbers, decision 7a) | CIEDE2000 median: prior 12, classical extractor 27 (AUTO-1) | Palettes grow by hand per place | (a) bounds (COLOR-2); (b) palette by region |
| Brick tint envelope | `--brick-tint-bounds` (COLOR-2) | Photo patches | One bar missed (COLOR-2) | Same | (a) |

### 3.2 Ground: roads, sidewalks, kerbs, ramps, markings, paving
| Decision | Current rule | Obs? | Distance | Scaling | Learn |
|---|---|---|---|---|---|
| Carriageway width | `highway_widths_mm` ladder (residential 7.5 m, primary 12 m); `lane_width_mm` 3000, parking 2400 | Yes: lidar kerb edges (78 % of car-way length, GROUND-3 1.1); orthophoto | +0.18 m median, MAE 0.48 m against the 2000-2011 EoP layer (n 64, eval-only; ACC-1) | `width` on 1.4 % of highways, `lanes` on 7.5 % (osm1 3.3) | (a) per country; (b) from class, lanes and parking |
| Sidewalk shape and width | 2 m buffer of the footway line (scene_osm.py:351; `footway` 2000) | Yes: lidar plus footprints; orthophoto | Real 3.5-6 m where brick against a 2 m strip (AERIAL-1, approximate) | Footway lines on about half the street sides in Fells (GROUND-3 1.1); sparse elsewhere (HYPOTHESIS) | Rule first (GROUND-3 kerb-to-footprint fill); (c) ortho segmentation; (a) default |
| Kerb height | Lidar per-way median, else `kerb_default_mm` 150 | Yes, lidar | Default 150 mm against measured median 125 mm (directive item 8) | National lidar only | (a) per country |
| Walk height | DEM plus kerb raise, deficit mode | Yes | Median +0.024 m after the fix; worst tile +0.074 m (GROUND-4) | Depends on DEM quality | - |
| Ramps | OSM `kerb=lowered` plus inferred ramps; 2.0 m wide, 1.8 m run | OSM nodes; orthophoto | 69 of 243 dropped for zone overlap (GROUND-3 1.3) | `kerb` on 3.25 M nodes worldwide | Rule |
| Markings | Tag tables (us_markings_rules.json), INFERRED colours | OSM tags; orthophoto | Yellow too pale, no wear (CMP-1 5.8) | Country rule tables are written by hand | (a) colour; rules stay |
| Paving material | OSM `surface` (road.py:50), PAV-1 corridor rule | OSM; orthophoto (HYPOTHESIS at 0.6 m) | 1,374 m of car ways untagged in Fells; PAV-1 brick rule UNCLEAR (AERIAL-1) | `surface` on 29 % of highways worldwide | (b) tag completion; (c) ortho class |
| Ground colours | SETT albedo 0.20 (road.py:51), SIDEWALK 0.36 (road.py:116), kerb 0.22-0.32 | Photo patches; lidar intensity (ordering only) | 2.6x, 2.5x and about 2x the measured luminance (color1 1.1) | The constants apply everywhere | (a) |
| Unclassified pockets | `NEAR_WALK_M` 4.0, `POCKET_DOMINANT` 2/3, `URBAN_MIN` 0.5 (road.py:103-107) | Orthophoto | Not measured | Everywhere | (a) |
| Texture repeat | Period constants (road.py:51-122) | Not a truth question | Visible repeat (GAME-12) | - | - (COLOR-1 variants) |

### 3.3 Furniture and trees
| Decision | Current rule | Obs? | Distance | Scaling | Learn |
|---|---|---|---|---|---|
| Lamps, benches, bins, bollards | OSM nodes, off for Fells (osm1 3.2) | OSM; city layers (not cleared); lidar poles (HYPOTHESIS) | 45 lamps tagged; signals, signs and poles missing (CMP-1 5.6) | Lamps 6.9 M and benches 3.5 M worldwide | (b) density priors by street class |
| Street tree positions | 18 OSM-confirmed trees (decision 7d) | City register (owner-only); leaf-on imagery | Kept precision 7/18 = 0.39 against a 0.85 bar; recall 0.02 (TREE-1); lidar rule 0.56; CHMv2 0.04-0.09 (tree2) | `natural=tree` 35 M worldwide, 23x under-mapped here | (b) density prior; (c) leaf-on detector |
| Tree form | trees.py:18-32 (crown style, LEAF_TINT, CARD_COVER), INVENTED | Lidar crown height and radius | No species; leaf-off heights (TREE-1 4) | Invented everywhere | (b) species and form by climate |

### 3.4 Terrain, water, natural ground
| Decision | Current rule | Obs? | Distance | Scaling | Learn |
|---|---|---|---|---|---|
| Terrain | 1 m lidar DEM, 2 m drape cell (`drape_cell_mm` 2000) | Yes, lidar | Carriageway ground MAE 0.018 m (ACC-1) | Elsewhere a 30 m DSM (GLO-30, NASADEM) that includes buildings and trees; GLO-30 LE90 under 4 m (catalog) | (d) learned DSM-to-DTM correction |
| Sea level | `sea_level_mm` 70 constant | Tide gauges, datum (R-026) | Not measured | Every coast needs a datum (R-026) | - (rule plus data) |
| Water look, bathymetry | Flat plane; no bed | GEBCO 15 arc-s, public domain | n/a | GEBCO only | - |
| Natural ground class | OSM landuse and register classes become grass, shrub_ground, soil or sand (materials.py:34-54; scene.py:119) | WorldCover, Dynamic World, Sentinel-2 | Not measured | Classes exist only where tagged | Rule from global rasters plus (b) |
| Natural ground colour | Flat colours, for example grass (96,142,70) (materials.py:34; INVENTED) | Sentinel-2 surface reflectance | Not measured | Same everywhere | (a) per biome from S2 statistics |
| Biomes, forests, rock, snow | **None** | See section 3.6 | n/a | n/a | section 3.6 |

### 3.5 Summary of the map (DEDUCED)
- About 30 of the decisions above have a legal observable truth in at least one region. Fewer than 10 have been
  scored.
- Where scored, the error of the hand-set constant is mostly **bias**, which calibration fixes. Examples:
  - storey -0.67 m;
  - retail -2.2 m;
  - kerb +25 mm;
  - albedo 2-2.6x.
- The **per-object scatter** (storey MAE 1.44 m at any constant) needs per-object features. That is where priors
  conditioned on features, or perception, can help.
- The worst-scaling decisions have no global tag coverage and fall back to invented constants:
  - roof class and colour;
  - facade family;
  - sidewalk width;
  - trees;
  - all natural cover.
  These are the targets for learned priors.

### 3.6 Natural environments: legal sources (first look)
Each source marked PUBLISHED was read on 2026-12-10 by a sub-agent, through a summarising fetch tool, on one of: a
producer page, a DOI landing page, an official registry or the GEE catalog. Re-read each one before writing a terms
record.

| Theme | Source | Licence as read | Resolution / note | Status |
|---|---|---|---|---|
| Land cover 10 m | ESA WorldCover v100 (2020), v200 (2021) | CC BY 4.0 (Zenodo 7254221: "Creative Commons Attribution 4.0 International"; GEE "CC-BY-4.0") | 10 m, 11 classes; the two years use different algorithms | PUBLISHED (DOI page). The producer site refused the connection. No newer version found |
| Land cover 10 m, time series | Google Dynamic World V1 | "licensed under CC-BY 4.0", plus a fixed credit string and "Contains modified Copernicus Sentinel data" | 10 m, 2015 to present | PUBLISHED (GEE catalog) |
| Land cover 100 m | CGLS-LC100 Collection 3 | CC BY 4.0 (Zenodo 3939050) | 100 m, 2015-2019; includes forest-type information (HYPOTHESIS, not read) | PUBLISHED |
| Land cover 300 m | ESA CCI / C3S land cover | The C3S page names three licences ("ESA CCI", "CC-BY", "VITO") without text | 300 m, annual from 1992 | UNVERIFIED |
| Forest change | Hansen Global Forest Change | CC BY 4.0 (GEE page) | about 30 m, loss 2001-2023 and later | GEE only; UMD page UNVERIFIED |
| Canopy height 10 m | ETH Global Canopy Height 2020 (Lang et al.) | CC BY 4.0 (ETH Research Collection, doi 10.3929/ethz-b-000609802) | 10 m, 2020; Sentinel-2 and GEDI based | PUBLISHED. Urban and street-tree accuracy unknown |
| Canopy height 1.2 m | Meta/WRI CHMv2 | CC BY 4.0 per AWS, Zenodo and the paper; the arXiv line names the DINOv3 licence (tree2) | 1.2 m, integer metres | **Unsettled**; owner decision 7d: no build use |
| Canopy structure | GEDI L2A (LARSE monthly raster) | "public domain and ... available without restriction" (GEE LARSE page) | Footprints, 51.6 S to 51.6 N | L2A raster PUBLISHED; L2B and L4A UNVERIFIED |
| DEM 30 m | NASADEM, SRTM | "may be used for any purpose without prior permission" (GEE pages) | 30 m, epoch 2000; a DSM | PUBLISHED via GEE; LP DAAC page 403 |
| DEM 30 m | Copernicus GLO-30 | One ESA PDF holds two regimes. The ESA User licence says other users "may only use ... for non-commercial activities". The WorldDEM-30 general-public licence grants reproduction, distribution and adaptation | 30 m DSM, 2010-2015 | **Commercial use UNVERIFIED**: a human must decide which licence governs the route used |
| DEM 30 m, bare earth | FABDEM | CC BY-NC-SA 4.0 (search result only) | 30 m | **OUT** (non-commercial) |
| DEM 30 m | JAXA AW3D30 | Free; commercial use needs advance notice to JAXA | 30 m | Notice is outward contact (not authorised): **OUT for now** |
| Surface water | JRC Global Surface Water 1.4 | "free of charge, without restriction of use" (GEE) | 30 m, 1984-2021, occurrence and seasonality | PUBLISHED via GEE; JRC page not read |
| Imagery | Sentinel-2 L2A | EU Regulation 1159/2013, "free, full and open"; reproduction, distribution and adaptation allowed; notice "Contains modified Copernicus Sentinel data [Year]" | 10-60 m | PUBLISHED (EC legal notice PDF) |
| Soil properties | ISRIC SoilGrids 2.0 | CC BY 4.0: "SoilGrids is available under a CC BY 4.0 license" (docs.isric.org FAQ) | 250 m, 6 depths | PUBLISHED. The underlying WoSIS profiles carry provider licences |
| Lithology | GLiM (Hartmann and Moosdorf 2012) | CC BY 3.0 (PANGAEA doi 10.1594/PANGAEA.788537) | Polygons | PUBLISHED |
| Rivers, basins | HydroSHEDS v1 core, HydroRIVERS | Custom licence agreement: "freely available for scientific, educational and commercial use" | about 90 m derived | The agreement text was NOT read: redistribution terms UNVERIFIED. HydroLAKES UNVERIFIED |
| Hydro DEM | MERIT Hydro, MERIT DEM | Dual CC BY-NC 4.0 **or** ODbL 1.0; the full original data may not be redistributed without permission; registration required | 3 arc-s | PUBLISHED. Only the ODbL option fits, and derived data are then share-alike. Registration needs an account: NOT authorised |
| Bathymetry | GEBCO 2024 Grid | "placed in the public domain and may be used free of charge"; citation required | 15 arc-s (about 450 m) | PUBLISHED (product page; the separate terms page is still unread) |
| Bathymetry (EU) | EMODnet DTM | UNVERIFIED (terms page 404) | finer than GEBCO (HYPOTHESIS) | UNVERIFIED |
| Global relief | NOAA ETOPO 2022 | UNVERIFIED (no use statement on the product page) | 15-60 arc-s | UNVERIFIED |
| Glaciers | RGI 7.0 | CC BY 4.0 (site footer, not dataset-specific) | Outlines | Partly PUBLISHED. GLIMS UNVERIFIED |
| Snow | MODIS MOD10A1 v61 (NSIDC) | No named licence; citation condition; Earthdata login | 500 m daily | Login is an account: NOT authorised. ESA CCI Snow UNVERIFIED |
| Ecoregions | RESOLVE Ecoregions 2017 | "Licensed under CC-BY 4.0" | Global polygons | PUBLISHED |
| Climate class | Köppen-Geiger (Beck et al. 2018/2023) | UNVERIFIED (figshare 403; a third-party copy says CC BY 4.0) | 1 km | UNVERIFIED |
| Climate normals | WorldClim 2.1 | "freely available for academic use and other non-commercial use"; "Redistribution or commercial use is not allowed without prior permission" | 30 arc-s | PUBLISHED, **OUT** (non-commercial) |
| Climate reanalysis | ERA5 (Copernicus licence) | Copernicus licence (catalog); CDS needs an account | 0.25 deg | Catalog row; account NOT authorised |
| Lidar | USGS 3DEP | "free of charge and without use restrictions" (usgs.gov 3DEP page) | 0.5-1 m DEM, point clouds | PUBLISHED |
| Lidar (NL, other) | AHN, national DEMs | Per country (catalog other_national_open_dem) | 0.5-5 m | Catalog; per-country decisions |
| Land cover (US) | NLCD | UNVERIFIED (no licence text on mrlc.gov) | 30 m | UNVERIFIED |
| OSM natural=*, water, landuse | OpenStreetMap | ODbL ("open data, licensed under the ... ODbL") | Vector | PUBLISHED |

What a rule-based biome generator would need (DEDUCED). Layers per cell:
1. **Bare-earth terrain:**
   - lidar DTM where present;
   - elsewhere NASADEM or GLO-30, both DSMs;
   - so forests and towns sit metres high unless corrected (FABDEM showed forest bias, R-027 6.3, but FABDEM itself is
     OUT).
2. **Land cover class** at 10 m: WorldCover, or Dynamic World for season.
3. **Canopy statistics:** cover fraction, height distribution, stem density, clumping. Sources:
   - lidar CHM (DSM minus DTM);
   - elsewhere ETH 10 m;
   - GEDI footprints as sparse truth.
4. **Biome and climate zone:** ecoregion (RESOLVE), plus a climate class once its licence is cleared. These choose the
   species palette, leaf type, phenology and ground cover.
5. **Ground material:**
   - slope and lithology (GLiM) give rock, scree or soil;
   - SoilGrids texture gives sand, clay or loam colour;
   - snow and glacier masks (RGI).
6. **Water:**
   - OSM water and coastline vectors;
   - JRC GSW occurrence for seasonal shores;
   - rivers (HydroRIVERS, after its agreement is read);
   - bathymetry (GEBCO; national surveys where open).
7. **Rules per cell:**
   - class plus biome selects a material blend and an instance recipe;
   - placement by a deterministic hashed Poisson-disk sampler, in the style of R-027 X7;
   - exclusion zones owned by roads, buildings and water.

Every density, height and species number in step 7 is a new hand-set constant (about 11 classes x about 14 biomes x
about 5 parameters, roughly 800 numbers; ESTIMATE). That is the strongest single argument for learned priors in
nature.

Where learning helps most in nature (HYPOTHESIS, ranked):
1. **Downscaling 10-30 m classes to instance statistics:**
   - inputs: class, Sentinel-2 indices, DEM derivatives, ecoregion, ETH canopy height;
   - targets: canopy cover, p50 and p95 height, tree-top density;
   - trained on lidar-CHM regions (3DEP is unrestricted) and applied where no lidar exists.
   - It replaces the roughly 800 invented numbers with fitted ones, in a small tabular model on CPU.
2. **DSM-to-DTM correction** of NASADEM or GLO-30, trained on lidar DTMs. We would have to train our own, because
   FABDEM is non-commercial.
3. **Ground material** from Sentinel-2 spectra plus slope, where WorldCover classes are coarse (bare/sparse, moss,
   rock).
4. **Species or leaf-type prior** from climate and ecoregion, where open plot or inventory data with clear terms exist
   (INSUFFICIENT EVIDENCE; not researched here).

## 4. Candidate learned components
Cost and gain figures are ESTIMATE unless cited. "Facts file" means a canonical, quantised, sorted file with
provenance. The build and any future reader consume these files; neither runs a model.

### 4.1 Class (a): automatic calibration against measured references (no deep learning)
- **What.** A constant registry and a calibration runner:
  - **Registry.** Every hand-set constant gets an id, file:line, unit, current value, label (ESTIMATE, INVENTED,
    INFERRED), allowed range and owner.
  - **References.** Each has a terms class:
    - lidar heights, kerb steps, walk heights, carriageway edges, footprints (3DEP, unrestricted);
    - colour patches (decision 7a);
    - eval-only layers stay eval-only.
  - **Fitting.** Closed-form or exhaustive grid fit on a dev split grouped by block or street.
  - **Scoring.** On the held-out split and leave-region-out.
  - **Output.** A versioned calibration table, with region keys and support counts.
- **First targets** (measured gaps, section 3):
  - storey and roof allowance;
  - type default heights;
  - kerb default;
  - highway width ladder and lane width;
  - sett, concrete and kerb albedo;
  - footway default width;
  - NEAR_WALK and URBAN_MIN (against ortho labels later).
- **Expected gain.**
  - Removes known biases. For example, retail -2.2 m on 77 buildings, and kerb +25 mm on every street with no lidar.
  - Does **not** reduce per-object scatter: storey MAE stays 1.44 m (osm1 3.4).
  - Makes every later learned part comparable against a calibrated baseline. A deep model must beat a calibrated
    constant, not a guessed one.
- **Data and licence.** References already held (3DEP; region files). No new licence class.
- **Compute.** CPU seconds to minutes per constant.
- **Determinism.**
  - Integers in mm, exact medians, sorted tie-breaks: byte-identical across machines (DEDUCED).
  - The table carries the reference manifest hash.
- **Instruction fit.** Perfect. The calibrated table is part of the recipe version: a few kB.

### 4.2 Class (b): learned regional priors
- **What.** Two stages:
  - **Stage 1, counting with partial pooling** (AUTO-2 rank 2). Per (cell, era, type) group, an empirical
    distribution. The fallback chain is neighbouring cells, region, country, global, then INVENTED. Each value carries
    its support count.
  - **Stage 2, gradient-boosted trees** (LightGBM MIT, XGBoost Apache-2.0, scikit-learn BSD-3: repository statements,
    ML-1c). Used only where stage 1 is beaten on leave-region-out. Inputs are features available everywhere:
    - footprint area, shape, orientation and neighbours;
    - OSM tags and their explicit absence;
    - road class and density;
    - WorldCover mix;
    - elevation and slope;
    - ecoregion;
    - country.
- **Targets with legal truth.**
  - Building height and roof class, from lidar regions and 3D BAG.
  - Floors and facade family, from photo facts (PRIVATE until owner decision Q5).
  - Sidewalk and carriageway width, from lidar edges.
  - Surface class, from OSM-tagged segments, to fill the untagged ones (osm1 O13).
  - Street-tree and furniture density, from well-mapped OSM areas.
  - Natural-cover statistics (section 3.6).
- **Expected gain.**
  - Measured at one place only: the leave-one-out prior beat every extractor (AUTO-1, MODEL-1).
  - Cross-region transfer is **untested** (auto2/FINAL E5). It is the first thing to measure.
  - HYPOTHESIS: large gains for places with only OSM and global rasters. DEMO-34 saw unobserved blocks drift, with
    "balconies too freely".
- **Data and licence.**
  - Lidar: 3DEP unrestricted; others per country.
  - OSM features: ODbL. Under owner rule 4, any prior or model trained on OSM is treated as ODbL lineage. Whether a
    fitted model is a "Derived Database" or a "Produced Work" is an open legal reading (non-advice; Q3).
  - City registers: per licence. The Baltimore tree layer stays owner-only.
- **Risks.**
  - Distribution shift: training sits in lidar-rich, mostly Western regions (DEDUCED).
  - **Mitigation:**
    - leave-region-out scoring;
    - an out-of-distribution guard (feature ranges, support counts) that falls back to INVENTED;
    - per-region error in every build report.
  - Feedback loop: only OBSERVED facts may train (I5).
- **Compute.** CPU. Training ESTIMATE minutes per target on 10^5-10^6 rows; inference microseconds per object.
- **Determinism.**
  - Training with one thread and fixed seeds. That LightGBM has a deterministic mode is HYPOTHESIS, not read here.
  - **Inference made exact:**
    - quantise inputs to integers (mm, permille);
    - round every split threshold to the same integer grid;
    - store leaf values as fixed-point integers.
    - Tree traversal is then integer comparison and integer addition: bit-exact on any CPU (DEDUCED).
  - The model file is canonical JSON, sorted and hashed.
- **Instruction fit.** Two options:
  - (i) bake predictions into the facts per object (simple reader);
  - (ii) ship the integer model (tens of kB per target, ESTIMATE) in the recipe, so the reader can predict for
    objects not in the facts.
  - Recommend (i) now. Keep (ii) open, because it shrinks instructions for large rural and natural areas.

### 4.3 Class (c): perception models on legally usable imagery, as measurement only
**Imagery we may legally use as measurement (status):**
- 3DEP lidar (unrestricted).
- Sentinel-2 (EC legal notice: free, full and open; reproduction and adaptation allowed).
- NAIP (public domain expected; catalog UNVERIFIED, fetch failed).
- National orthophotos: per country, not read here.
- Mapillary: CC BY-SA images, facts only, private; registration-limited.
- Owner photos.
- Excluded: Google imagery, iMAP 2023 orthophoto.

| Task | Candidate model (licence as published) | Training data and reach | Notes |
|---|---|---|---|
| Window and door openings on registered street crops | OWLv2 base (card apache-2.0; auto2 4.1) | Objects365 "academic purpose only", reach UNPROVEN | Measured: floors 0.57 and bays 0.49 m held-out, worse than priors (MODEL-1). Registration first |
| Tree crowns in RGB ortho | DeepForest (code MIT; HF `deepforest-tree` card `license: mit`; 32.3 M params) | Lidar-derived and hand-annotated RGB; NEON data licence not on the card: reach UNVERIFIED | Needs leaf-on, at most about 0.3 m ortho (HYPOTHESIS) |
| Tree crowns (alternative) | detectree2 (code MIT; weights licence UNVERIFIED) | UNVERIFIED | - |
| Canopy height from RGB | Meta HighResCanopyHeight v1 (README: code and weights Apache-2.0; compressed models "(CPU only)") | Satellite SSL backbone, US forest lidar head | The CHMv2 product (DINOv3) failed at Fells (tree2). The v1 weights are Apache, but its satellite input imagery would need rights |
| Land cover and segmentation backbone | Prithvi-EO-2.0-300M (card apache-2.0; HLS training); Clay (card apache-2.0; training data not stated); SatlasPretrain (weights ODC-BY); SSL4EO-S12 (data and weights CC BY 4.0) | HLS and Sentinel: open (HYPOTHESIS per catalog) | Fine-tuning needs labels and a GPU; inference on CPU possible (HYPOTHESIS) |
| Sidewalk and crosswalk polygons | Tile2Net (code BSD-3; weights on figshare, licence UNVERIFIED; README: "one CUDA-enabled GPU for inference") | APE dataset licence unconfirmed (ground2) | The GPU need conflicts with the closed GPU window |
| Land-cover labels for training | FLAIR (IGN, Etalab 2.0, via HF card and snippets); LoveDA (**OUT**: "academic purposes only"); OpenEarthMap (possibly CC BY-NC-SA, UNVERIFIED: treat as OUT) | - | - |
| Toolkit | TorchGeo (code MIT; per-weight licences differ, several CC BY-NC 4.0 or "non-commercial": check each) | - | - |
| Promptable segmentation | SAM 2.1 tiny (Apache-2.0; SA-1B "research purposes only", reach UNPROVEN; auto2) | - | segment-geospatial is MIT; its SAM weight terms UNVERIFIED |

- **Expected gain.** Uncertain. Our two measured perception trials were negative (MODEL-1; tree2). The positive dev
  signal appeared only on registered crops (bay spacing 0.18 m on stratum R against 0.99 m unregistered; MODEL-1).
- **Data and licence.** A permissive card does not clear the training-data reach or the input imagery rights. Each
  model needs the G0 record of auto2/FINAL 8.1.
- **Compute.**
  - OWLv2 inference was 0.29 s per image on the RTX 3060; registration costs 25-50 s of CPU per building and dominates
    (MODEL-1).
  - CPU inference of small detectors is feasible but slower (ESTIMATE 5-20x).
  - Training or fine-tuning needs a GPU. Smallest useful job (ESTIMATE): fine-tune a small head on about 1k labelled
    tiles, about 1 GPU-hour.
  - With the main GPU window CLOSED, stay CPU-only: zero-shot or frozen-backbone inference, or wait.
- **Determinism.** GPU results are not assumed equal to CPU results (PyTorch: "This setting alone is not always enough
  to make an application reproducible", auto2 4.2). Contract:
  - run once in the generator's measure stage on a pinned CPU reference environment;
  - quantise;
  - abstain within a margin of each threshold;
  - write facts;
  - a second machine re-runs and compares canonical facts;
  - a mismatch is refused (gate R, auto2/FINAL 8.4).
- **Instruction fit.** Facts only. Weights never ship.

### 4.4 Class (d): other components judged valuable
- **D1. Learned DSM-to-DTM correction** (NASADEM base, "any purpose"; GLO-30 only after its terms are cleared).
  Highest planetary value for terrain (HYPOTHESIS).
  - Training: GBM or a small CNN, on 3DEP or AHN DTM pairs.
  - Gate: beat the raw DSM on a held-out lidar region.
- **D2. Leave-data-out testing harness.** Not ML, but required to evaluate (b) honestly. In a measured place, withhold
  inputs one at a time:
  - lidar;
  - then OSM levels;
  - then photos.
  Score the generator against the withheld truth. This simulates "places with less data" and turns DEMO-34's
  impression into numbers.
- **D3. Active choice of what to measure next.** Use prior uncertainty (support counts, leave-region-out error) to pick
  the next reference region or label batch. Cheap, CPU.
- **D4. OSM tag completion** (surface, lanes, width, sidewalk side): a (b) model trained on tagged neighbours. Its
  output is labelled INFERRED, never OBSERVED.
- **D5. Learned QA flags.** Detect contradictions, for example OSM levels against lidar height (8 buildings over 4 m,
  osm1). Route them to abstention, not correction.
- **Not recommended:**
  - diffusion or GAN textures, image-to-3D, learned layout generators as fact sources (licence and invented detail;
    auto2 section 5 "Out");
  - DEM super-resolution that invents relief (SPECULATION; violates I2);
  - any runtime model in the reader.

### 4.5 How learned parts keep cross-machine determinism (one mechanism)
**ONE rule (proposal):** a learned component may influence the world only through a facts file, or an integer model
table, whose canonical bytes are hashed and pinned in the recipe.

1. **Generator side.**
   - **Pin:** code, environment lock, weights sha256, inputs manifest, thresholds, threads.
   - **Canonical form:** sorted keys, integer units (mm, permille, sRGB 0-255), no timestamps.
   - **Threshold margin:** a decision within the margin abstains.
2. **Verification.** A second machine of a different CPU vendor or model re-runs the measure stage. Byte-equal facts
   are required. A mismatch blocks the facts: the same strict refusal the owner chose for shells.
3. **Reader side.**
   - It reads facts, or evaluates integer-only tables (GBM with integer thresholds and fixed-point leaves, linear
     models in fixed point).
   - No floating-point neural network ever runs in the reader.
4. **Re-training.** Produces a new model id. Old facts stay valid under their pin. A world release names exactly one
   set of pins.

Failure cases this covers:
- partial writes: temporary file, then rename, as in gate R;
- stale weights: hash mismatch, refused;
- library upgrades: requalification;
- CPU differences: deep models never re-run in the reader, and integer tables are exact;
- reused ids: release-frame digest;
- missing data: UNKNOWN evidence, then a prior or INVENTED, labelled.

## 5. Comparative evaluation
| Class | Gain now | Gain worldwide | Licence risk | Compute | Determinism risk | Instruction size |
|---|---|---|---|---|---|---|
| (a) calibration | Medium: known biases fixed | Medium: needs references per region | Low | CPU minutes | None | kB |
| (b) priors | Medium (measured at one place) | **High**: the only route to no-data places | Medium (ODbL lineage; private facts) | CPU | Low with integer tables | kB per target, or none if baked |
| (c) perception | Low so far (negative trials) | Medium-high where legal imagery exists | **High** (training-data reach, imagery rights) | GPU to train; CPU possible to infer | Medium: needs bake and margin | Facts only |
| (d1) DSM-to-DTM | n/a at Fells (lidar) | **High** for terrain | Low on NASADEM; GLO-30 unclear | CPU / small GPU | Low if baked | Baked into terrain facts |
| Nature downscaling ((b) in nature) | n/a | **High** | Low (3DEP, CC BY rasters) | CPU | Low | kB, or per-cell statistics |

## 6. Failure modes and limitations
- **One neighbourhood.** Fells Point is homogeneous rowhouses. Priors that win here may fail elsewhere (auto2 E5,
  untested).
- **Reference date and season mismatch.** Lidar is leaf-off December 2024; CHMv2 is mostly March 2019 (tree2). The
  ETH map is 2020. A model trained on one season mislearns cover.
- **Geolocation offsets between sources.** CHMv2 is displaced about 4-7 m (tree2 4.2). Every perception and raster arm
  needs a registration check first.
- **Eval-only references must not leak into training for a shipped model:** the EoP layer (decision 7b) and the city
  tree register.
- **Licence reach.** Permissive cards sit on restrictive data (Objects365, SA-1B, VKITTI2). Summarised page reads may
  drop caveats, and that is this report's method.
- **Statistical truth in nature.** "Correct" means distribution-matched, not tree-by-tree. Bars must say which (Q6).
- **Bias versus scatter.** Calibration cannot fix scatter. Do not over-promise.

## 7. Cross-system dependencies
- Constant owners:
  - road.py, facade.py, matlib.py and trees.py (adapter);
  - scene_osm.py, kerb_osm.py and the region JSON (real).
  The registry must not move ownership. It records and supplies values; owners keep reading their parameter.
- Other dependencies:
  - observation facts mechanism (`load_observations` fails closed);
  - HGT-1 OBSERVED height facts path (directive item 6);
  - ODBL-1 packaging (OSM lineage of priors);
  - COLOR-1 resolver (its evidence order already matches calibration, then prior, then constant);
  - R-027 X6 and X7 (tree placement exclusion, determinism);
  - R-026 water datum.

## 8. Recommended experiments and acceptance criteria (set before running; ESTIMATE thresholds)
Order is by gain per cost. Every bar is fixed before data is seen. Dev and held-out splits are grouped by block or
region. Bars are never weakened.

| # | Experiment | Data (licence) | Bar | Cost |
|---|---|---|---|---|
| E0 CAL-0 | Constant registry: inventory of road.py, facade.py, trees.py, look.py, materials.py, kerb_osm.py, scene_osm.py and region params, with labels. A test fails on an unregistered module-level numeric constant | Repository | 100 % of module-level numeric constants in those files registered; the test detects a deliberately unregistered constant (invalid fixture) | 0.5-1 day; no CPU load |
| E1 CAL-1 heights | Fit storey, roof allowance and type defaults on Fells dev blocks; score Fells held-out, then Rotterdam (3D BAG/AHN) and Bergen leave-region-out | Held lidar and releases (3DEP unrestricted; NL and NO per catalog) | osm1 task 3: leave-region-out fallback MAE improves by >= 0.3 m, no region worse by > 0.1 m; plus bias within +-0.2 m per type with n >= 20 | CPU minutes; 1 day |
| E2 CAL-2 streets | Kerb default, lane and width ladder per class, footway default, against lidar kerb edges (training), EoP (eval-only score) and AERIAL-1 readings | Held | Kerb default within 10 mm of the held-out median; width MAE improves by >= 0.15 m on held-out ways; no class worse | CPU; 1 day |
| E3 D2 leave-data-out | Rebuild the Fells facts with lidar withheld; score heights and roofs against lidar | Held | Report only (baseline for E4); determinism: 2 runs byte-equal | CPU; one build |
| E4 PRIOR-1 | Partial-pooling prior against a GBM for height and roof class, on 2+ regions, leave-region-out | Held lidar regions plus OSM (ODbL) | GBM adopted only if it beats pooling by >= 10 % MAE in every held-out region; integer inference byte-equal to float predictions after rounding on 100 % of rows | CPU; 2-3 days |
| E5 NAT-0 (desk plus window reads) | Pick 2 natural lidar tiles in different US counties (owner choice; forest plus open land), outside any private area. Read WorldCover, ETH canopy-height and NASADEM windows by HTTP range only | 3DEP (unrestricted), WorldCover and ETH (CC BY 4.0), NASADEM ("any purpose") | Size estimate before any fetch; coordinator approval; under 100 MB per tile set | Hours |
| E6 NAT-1 | Lidar CHM truth: cover per 10 m cell, p95 height per 30 m cell, tree tops per ha. Arms: R0 WorldCover class plus a constant table; R1 R0 plus the ETH 10 m canopy height; R2 GBM trained on tile A, tested on tile B | As E5 | Pre-registered: cover MAE <= 0.15; p95 height MAE <= 3 m; density within +-30 %; R2 adopted only if it beats R0 and R1 on tile B on 2 of 3 metrics; byte-equal re-run. Leaf-off lidar caveat recorded; prefer a leaf-on survey if one exists | CPU; 2-3 days |
| E7 TERR-1 | NASADEM (and GLO-30 once its terms are cleared) against the 3DEP DTM error map, by land cover, on the held Fells tile, then on a natural tile | NASADEM, 3DEP | Report RMSE by class; D1 is started only if the forest or built-up bias exceeds 2 m (ESTIMATE) | CPU; 1 day plus a size estimate |
| E8 ORTHO-1 | Roof brightness class and ground surface class on a legal orthophoto (NAIP after its terms are read) | NAIP (UNVERIFIED) | Roof class agreement >= 0.70 against hand labels by two readers of different model families; ground class >= 0.80 on 0.6 m pixels; else stop | CPU, after the licence read |
| E9 MODEL-2 | Fresh facade holdout, registered views only (MODEL-1 next steps) | Mapillary facts-only | MODEL-1 gates unchanged | Later; needs the GPU window or slow CPU |

## 9. Recommendations supported by evidence
1. **Adopt one rule now.** Learned parts produce pinned, canonical, labelled facts, or integer tables. Nothing learned
   runs in the reader. (DEDUCED from I1-I4 and the owner's determinism decision.)
2. **Order of work:**
   - E0 then E1 then E2 (calibration);
   - E3 then E4 (priors with leave-region-out);
   - E5 then E6 (nature; in parallel with E3 and E4, since it uses different files);
   - E7;
   - E8 and E9 only after licence and registration gates.
   Evidence: calibration targets have measured bias (section 3). Priors beat extractors where measured (MODEL-1,
   AUTO-1). Perception trials were negative (MODEL-1, TREE-1, tree2).
3. **Nature first look.**
   - A rule-based biome generator is feasible on permissive global layers: WorldCover, Dynamic World, CGLS-LC100, ETH
     canopy height, SoilGrids, RESOLVE, GLiM, JRC GSW, GEBCO, NASADEM, 3DEP and OSM. All carry attribution duties.
   - **Exclude:** WorldClim, FABDEM, MERIT's CC BY-NC option and AW3D30 (advance notice).
   - **Hold:** GLO-30 until a human settles which ESA licence applies. MERIT's ODbL option fits the all-OSM-derived
     ODbL rule but needs a registration account.
   - Learned downscaling (E6) is the first learned component for nature.
4. **What NOT to do:**
   - diffusion or GAN textures, image-to-3D, learned layout generators as fact sources;
   - models in the instruction reader, or float neural networks anywhere after the measure stage;
   - non-commercial or share-alike-unclear data and weights: LoveDA, OpenEarthMap until cleared, WorldClim, FABDEM,
     Cityscapes- or ADE20K-trained checkpoints, SegFormer, DUSt3R and MASt3R, the non-commercial TorchGeo weights;
   - CHMv2-derived facts in a build before its licence is in writing (decision 7d);
   - Google imagery as truth, label or texture;
   - training anything shipped on eval-only layers (EoP, the city tree register);
   - fitting on held-out data, or weakening a bar after a miss;
   - per-place hand tuning presented as calibration: the fit must run unchanged in every region;
   - GPU-dependent build steps while the window is closed;
   - deep models where a calibrated constant or a count already wins.
5. **Insufficient evidence:**
   - cross-region transfer of priors;
   - CPU-only accuracy of the perception candidates;
   - species and leaf-type data with clear terms;
   - urban accuracy of the global canopy-height products;
   - climate-class map licence.

## 10. Unresolved questions (owner decisions, posted as questions)
- **Q1.** Which reference regions besides Fells for leave-region-out: Rotterdam and Bergen (held) plus two natural 3DEP
  tiles? Which areas do you want?
- **Q2.** May we spend a download budget for E5-E7? ESTIMATE under 1 GB in total: lidar tiles plus raster windows.
  Exact sizes would be measured first.
- **Q3.** Under rule 4 ("license everything OSM-derived as ODbL"), may a prior or model trained on OSM features ship
  inside the instruction set as ODbL material? Or should only baked facts ship?
- **Q4.** Is CPU-only a hard rule for every learned step? Or may a one-off GPU training run on private LAN hardware be
  used, if inference and verification are CPU-reference and baked?
- **Q5.** May priors trained on facts from private CC BY-SA photos (floors, families, colours) ship in public tables?
  Decision 7a covers colour numbers only.
- **Q6.** For nature, is the target statistically right (distribution-matched cover, height and density) or instance
  right (each real tree)? This decides whether learning means downscaling or detection.
- **Q7.** What tree and vegetation budget per km2 can BeamNG carry? This bounds the natural instance recipe.
- **Q8.** Should a learned fact carry its own label in build reports (for example INFERRED-ML with the model id), or
  fold into INFERRED?
- **Q9.** Copernicus GLO-30: one ESA PDF holds a licence limiting "other users" to non-commercial use, and a
  general-public licence without that clause. Do you want this cleared by a human reader (or by asking ESA), or should
  we build on NASADEM only?

## 11. Primary-source references (accessed 2026-12-10 unless noted; read by sub-agents through a summarising tool)
Repository (LOCAL):
- handoffs/MODEL-1-final.md, TREE-1-final.md, HGT-1-final.md, ACC-1-final.md, GROUND-4-final.md, DEMO-34-less-data.md,
  GAME-12-result.md;
- research/places/auto2/FINAL.md, tree2/REPORT.md, color1/DESIGN.md, ground3/DESIGN.md, aerial1/REPORT.md,
  cmp1/REPORT.md, osm1/REPORT.md, ground2/REPORT.md, SCALING.md, LICENCES_BALTIMORE.md;
- research/reports/R-026, R-027;
- datasets/source_catalog.yaml;
- requirements/USER_DIRECTIVE_2026-12-09_maps_sources.md, docs/ROADMAP_PHASES.md.

Code:
- compiler/adapters/beamng/road.py:28-122, facade.py:44-177, trees.py:18-32, look.py:50-66, level.py:25;
- compiler/real/materials.py:34-54, scene_osm.py:453;
- compiler/real/regions/fellspoint_place3_pier1.json `params`.

Natural data (licence):
- ESA WorldCover: https://zenodo.org/records/7254221 [CC BY 4.0]; GEE ESA_WorldCover_v100 and v200
- Dynamic World: https://developers.google.com/earth-engine/datasets/catalog/GOOGLE_DYNAMICWORLD_V1 [CC BY 4.0]
- CGLS-LC100: https://zenodo.org/records/3939050 [CC BY 4.0]
- ESA CCI / C3S land cover: https://cds.climate.copernicus.eu/datasets/satellite-land-cover [names only, UNVERIFIED]
- Hansen GFC: GEE UMD_hansen_global_forest_change_2023_v1_11 [CC BY 4.0, GEE only]
- ETH canopy height: https://doi.org/10.3929/ethz-b-000609802 [CC BY 4.0]
- GEDI L2A monthly: GEE LARSE_GEDI_GEDI02_A_002_MONTHLY [public domain]
- Copernicus DEM: dataspace.copernicus.eu COP-DEM page; ESA PDF
  copernicus_contributing_mission_data_access_v2_cop_dem_licenses.pdf [two regimes, see 3.6]
- NASADEM, SRTM: GEE NASA_NASADEM_HGT_001, USGS_SRTMGL1_003 ["any purpose without prior permission"]
- FABDEM: Bristol data page timed out [CC BY-NC-SA 4.0 per search only]
- AW3D30: https://earth.jaxa.jp/en/data/policy/ [advance notice for commercial use]
- JRC GSW: GEE JRC_GSW1_4_GlobalSurfaceWater ["without restriction of use"]
- Sentinel-2: https://sentinels.copernicus.eu/documents/247904/690755/Sentinel_Data_Legal_Notice [free, full and open]
- SoilGrids: https://docs.isric.org/globaldata/soilgrids/SoilGrids_faqs_04.html [CC BY 4.0]
- HydroSHEDS: https://www.hydrosheds.org/products/hydrosheds and /hydrorivers [custom agreement, unread]
- MERIT: https://global-hydrodynamics.github.io/MERIT_Hydro/ and /MERIT_DEM/ [CC BY-NC 4.0 or ODbL 1.0]
- GEBCO: https://www.gebco.net/data-products-gridded-bathymetry-data/gebco2024-grid [public domain]
- EMODnet: https://emodnet.ec.europa.eu/en/bathymetry [UNVERIFIED]
- ETOPO: https://www.ncei.noaa.gov/products/etopo-global-relief-model [UNVERIFIED]
- RGI: https://rgidata.org/ [CC BY 4.0, footer]
- MODIS snow: https://nsidc.org/data/mod10a1/versions/61 [citation condition]
- RESOLVE: https://ecoregions.appspot.com/ [CC BY 4.0]
- WorldClim: https://www.worldclim.org/about.html [non-commercial]
- OSM: https://www.openstreetmap.org/copyright [ODbL]
- 3DEP: https://www.usgs.gov/3d-elevation-program ["without use restrictions"]
- GLiM: https://doi.pangaea.de/10.1594/PANGAEA.788537 [CC BY 3.0]

Models (licence):
- Prithvi-EO-2.0-300M: https://huggingface.co/ibm-nasa-geospatial/Prithvi-EO-2.0-300M [card apache-2.0]
- Clay: https://huggingface.co/made-with-clay/Clay [card apache-2.0]
- Satlas: https://github.com/allenai/satlas and https://github.com/allenai/satlaspretrain_models [code Apache-2.0,
  weights ODC-BY]
- DeepForest: https://github.com/weecology/DeepForest and https://huggingface.co/weecology/deepforest-tree [MIT]
- detectree2: https://github.com/PatBall1/detectree2 [code MIT, weights UNVERIFIED]
- HighResCanopyHeight: https://github.com/facebookresearch/HighResCanopyHeight [Apache-2.0 code and weights]
- TorchGeo: https://github.com/microsoft/torchgeo and https://docs.torchgeo.org/en/stable/api/models.html [MIT;
  per-weight licences]
- SSL4EO-S12: https://github.com/zhu-xlab/SSL4EO-S12 [CC BY 4.0]
- LoveDA: https://github.com/Junjue-Wang/LoveDA [academic only]
- FLAIR: https://huggingface.co/datasets/IGNF/FLAIR [Etalab 2.0]
- OpenEarthMap: https://zenodo.org/record/7223446 [search snippet only, UNVERIFIED]
- segment-geospatial: https://github.com/opengeos/segment-geospatial [MIT]
- Tile2Net: https://github.com/VIDA-NYU/tile2net [BSD-3; weights UNVERIFIED]
- LightGBM: https://github.com/microsoft/LightGBM [MIT]
- XGBoost: https://github.com/dmlc/xgboost [Apache-2.0]
- scikit-learn: https://github.com/scikit-learn/scikit-learn [BSD-3]
