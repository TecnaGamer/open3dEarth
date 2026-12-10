# RESEARCH REPORT: computer vision on aerial, satellite and street-level imagery, where it is allowed and where it pays

- Task: CV-1   Workstream: places / perception strategy   Author model: Claude Opus (terms and licence page reads by
  four Claude Sonnet sub-agents, CV-1a to CV-1d, plus own reads)   Date: 2026-12-10
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION. UNVERIFIED marks a
  licence or fact not confirmed on the producer's own page.
- Method:
  - read the repository (reports, handoffs, registry, directives);
  - counted attributes of label layers already held (no image viewed);
  - read terms and licence pages on the web on 2026-12-10.
  Nothing was run, built, trained or downloaded. No GPU. Not legal advice.
- Independence caveat (AGENTS.md rule 4):
  - every page was read through a summarising fetch tool, so quotes are "as relayed", not checked word by word;
  - all sub-agents are the same model family as the author;
  - most measured numbers cited come from earlier Claude-family tasks, so they count as one source family.
  Re-read each licence on its primary page before a terms record is written.
- Private-area rule kept: no view, search or example near the excluded area. Every experiment below applies the
  existing private exclusion mask before any pixel is read.
- Hardware rule kept (directive item 9b): no hardware details; "LAN GPU machine" means the owner's private LAN
  hardware.

## 1. Executive summary
1. **The best next step is label-free classical measurement on legal orthophotos, not deep models.** Every
   perception trial so far lost to priors or failed its bar (section 3):
   - OWLv2, Grounding DINO and SigLIP;
   - the classical facade extractor;
   - lidar trees and CHMv2 trees;
   - the NAT-1 learned arm.
   In every case the bottleneck was **registration, date or season**, not model capacity (LOCAL-MEASURED in
   MODEL-1, AUTO-1, REG-1, SFM-1, TREE-2). Nadir orthophotos avoid the photo-to-wall association problem, because
   ortho pixels sit on map coordinates.
2. **The facts imagery can supply that are worth most are:**
   - ground surface class;
   - roof colour and brightness;
   - sidewalk extent;
   - leaf-on canopy.
   All four have measured gaps:
   - AERIAL-1 ranks brick extent, brick tone and walk width as the top 3 ground gaps;
   - every roof is drawn with one grey asphalt proxy;
   - trees are the largest realism gap.
   All four are visible at 0.08-0.6 m. Street-level facade facts come last: three trials were negative, and
   association is unsolved.
3. **The self-supervised label idea works best where lidar or registers can see what the imagery sees.** We already
   hold a zero-download test bed for one square kilometre of Rotterdam:
   - the 2025 PDOK orthophoto at 0.08 m (CC BY 4.0 per its manifest);
   - the BGT (CC0) over the same area. It has 2,665 road-part polygons with:
     - function: footway 1,433, carriageway 535, parking 434, cycleway 172;
     - surface: paver-type "open verharding" 2,030, closed asphalt or concrete 616;
   - plus 979 vegetation polygons.
   (LOCAL-MEASURED attribute counts.) Lidar can label canopy, buildings, kerbs and ground, but not material or
   colour.
4. **Limit of the idea (DEDUCED).** Open sub-metre imagery and open lidar usually come from the same national
   agencies (NL, CH, FR, ES, DK, FI, EE, NRW, and US 3DEP with NAIP). Places with sub-metre imagery but no lidar are
   rare. So a model that learns from lidar mostly earns its keep in two cases:
   - facts lidar cannot see: material, colour, paint, surface;
   - imagery newer than the lidar.
   Planet-wide transfer from lidar goes through 10 m Sentinel-2 statistics (the NAT track), not through sub-metre
   computer vision.
5. **Imagery terms:**
   - Usable as measurement: NAIP, USGS HRO, MD iMAP 2025, PDOK, swisstopo, IGN France, PNOA, NRW, Sentinel-2,
     Satellogic EarthView, OpenAerialMap (per image) and Maxar Open Data (NC, event areas only).
   - Street level: Mapillary through its API, with conditions. Panoramax and KartaView are usable as CC BY-SA
     images, but the KartaView terms page was not read.
   - **Google Street View and Google Maps imagery: no allowed path found.** The Street View policy page says
     (PUBLISHED, as relayed):
     - "Don't export, extract, or scrape Google Maps Content for use outside the Services";
     - "Don't create content based on Google Maps Content";
     - it lists "construct a location index from Street View imagery" as prohibited.
   - Bing and Apple terms were not readable: presume no.
6. **Models:** clean permissive weights exist for every first experiment:
   - DINOv2 (Apache-2.0);
   - SAM 2.1 (Apache-2.0 weights, but its SA-1B training data says "Research purposes only");
   - SigLIP 2 and OWLv2;
   - Florence-2 (MIT);
   - Depth Anything V2 Small (Apache-2.0);
   - MoGe-2 (MIT);
   - SatlasPretrain (ODC-BY);
   - Clay and Prithvi (Apache-2.0);
   - SSL4EO (CC BY 4.0).
   The first two experiments need no deep model at all.
7. **Determinism:**
   - Prefer integer pipelines and integer-table models. NAT-1's numpy GBM already ran byte-equal.
   - Float deep features stay in the measure stage, on one pinned CPU environment. Their outputs are quantised,
     decisions near a threshold abstain, and a second machine must produce the same bytes.
   - Only facts files enter the build, opt-in and pinned by sha256.
   - The ultra-light reader never runs a model.
8. **First experiments, smallest first (section 8):**
   - E1: PAV-1 brick check on the held MD 2025 ortho (answers owner decision 7c);
   - E2: a BGT-labelled surface and function classifier on the Rotterdam ortho;
   - E3: transfer of E2 to Fells;
   - E4: crossing-paint detection with a resolution sweep;
   - E5: roof colour per building;
   - E6: NAIP leaf-on canopy on the NAT-1 tiles.
   E1, E3 and E4 need no download. E2 needs none in its classical arm (DINOv2-S weights, about 85 MB, only for its
   arm B), and E5 none without its optional second date.

## 2. Requirements and problem IDs
- Owner request 2026-12-10: use computer vision where possible, on satellite, aerial and street-level imagery, where
  allowed.
- Owner decisions in force (requirements/USER_DIRECTIVE_2026-12-09_maps_sources.md items 7-10):
  - Licences:
    - licence type is not a criterion, only "allowed to use";
    - the project stays non-commercial, so NC is allowed, with NC lineage recorded;
    - unclear terms block until read.
  - Use of imagery and learned parts:
    - photos are measurement-only;
    - learned parts produce pinned quantised facts.
  - Compute and data:
    - one-off GPU training on LAN hardware is allowed; inference and verification are CPU-reference;
    - 1 GB download budget;
    - the main-PC GPU window is closed.
- Image data policy (verbatim in USER_DIRECTIVE_2026-12-09_decisions.md): imagery improves geometry and selects
  library materials. It is not applied as texture and not stored in releases.
- Invariants (auto2/FINAL.md 2; ml1 4.5):
  - I1: facts only change plan parameters;
  - I2: abstain rather than invent;
  - I3: determinism (strict refusal on a cross-machine mismatch, directive item 5);
  - I4: rights by artifact and use (G0 records, auto2/FINAL 8.1);
  - I5: only OBSERVED facts feed priors.
- Problem IDs touched:
  - GROUND-3 P1 (walk width) and P3 (ramps);
  - GROUND-5 A3.2 (ramp recall 0.618 against 0.90);
  - PAV-1 (decision 7c);
  - COLOR-1/2 (ground and roof tone);
  - TREE-1/2 (street trees);
  - NAT-1 (density, height);
  - MODEL-1/AUTO-1 (facades);
  - ML-1 E8 ORTHO-1 and E9 MODEL-2.

## 3. Existing research and implementations
### 3.1 Inventory: computer vision already used or tried in this project (LOCAL-MEASURED unless marked)
| Task | What | Imagery | Result | Why it failed or stopped |
|---|---|---|---|---|
| DEMO-11 | Facade openings: classical, OWLv2 zero-shot (CPU), hybrid | Rotterdam city-model renders; Mapillary 360 | No method met P/R >= 0.8. OWLv2 P 0.80, R 0.28. Post-hoc hybrid: P 0.90, R 0.81 on punched-window walls; P 0.17 on modern walls | Published Mapillary poses off by metres; SIFT and NCC pose search failed |
| AUTO-1 | Classical colour, floors, bays and shop; SigLIP zero-shot shop | Mapillary 360 (CC BY-SA, private crops) | No bar met; none beat the leave-one-out prior. Colour CIEDE2000 median 27 (classical) against 12 (prior). Floors exact 0.22 against 0.64-0.71 | 71 of 100 views put the wall in the sky: association, not extraction. Correct on a synthetic panorama |
| REG-1 | Skyline pose refinement against released meshes | Same | R5 accepted 47 % of panoramas | Partial fix. 20-25 s of CPU per panorama |
| SFM-1 | OpenSfM (CPU) re-posing | Pendry set | FAIL: corner median 175 px, against 63 px for REG-1 | Raw device GPS about 11 m off along the street. Walls parallel to the street cannot correct that |
| MODEL-1 | OWLv2 and Grounding DINO Tiny, zero-shot, on the LAN GPU | Registered (R) and gated (A) wall crops | Held-out floors 0.57 (OWLv2) against a 0.78 prior. Bay spacing 0.49 m against 0.17 m (significantly worse). Grounding DINO hallucinated on 18/18 sky crops | Positive signal only on registered crops (dev bay spacing 0.18 m for R against 0.99 m for A). Very small n |
| MARK-1 | Paint visibility on ortho | PDOK 8 cm | Paint contrast 80/255; dash pattern measurable; width not (FWHM 0.24 m). Generated lane-line offset p50 +0.14 m | Feasibility only; one crop |
| TREE-1 | Lidar-only street-tree admission | 3DEP 2024 lidar (leaf-off) | Best rule 0.56 against a 0.90 bar | Only 161 of 346 live street trees have a lidar candidate within 3 m |
| TREE-2 | CHMv2 canopy (DINOv3-based product) | CHMv2 1.19 m raster, March 2019 | Street-zone precision 0.04-0.07; exploratory shift fit 0.62 | Map displaced about 4-7 m; season and date |
| NAT-1 | WorldCover class table, ETH height, own integer GBM | 10 m rasters; 3DEP lidar as truth | Cover MAE 0.050 (learned arm) passes. p95 height (6.05 m at best) and density (relative error 1.67 at best) miss for every arm | Two tiles, tile B leaf-off; transfer between regions is the open problem |
| AERIAL-1 | LLM agent reading a satellite viewer by eye | Google Maps satellite (owner permission) | Words and approximate metres: brick extent, walk widths 3.5-6 m, box crosswalks, ramp pads, trees | Eyeballed, unregistered. **Terms: see 3.3; these observations should stay evaluation-only** |
| COLOR-1/2 | Colour numbers from photo patches | Private CC BY-SA photos | Ground constants 2-2.6x too bright (color1); tint envelope missed one bar | The measurement worked. It is calibration, not CV |
| IMAP-1 | Proposal: roof, street and vegetation measurement from the 2025 three-inch ortho | MD iMAP 2025, 5 bands in the service | Not run | Derived facts are PRIVATE in the registry until the owner promotes them |

Reading (DEDUCED): the record shows one pattern of perception success: correctly registered input plus a simple
measurement. Examples:
- the synthetic panorama in AUTO-1;
- stratum R in MODEL-1;
- the MARK-1 paint contrast.
Orthophotos give that registration almost for free: they are map-projected, and they can be checked against lidar
building edges.

### 3.2 Literature and open implementations (PUBLISHED as relayed; detail in section 4)
- **Tile2Net:** segments aerial images into sidewalk, crosswalk and road polygons.
  - Code BSD-3. Weights on figshare, licence not stated.
  - README: "one CUDA-enabled GPU for inference".
- **RampNet:** curb-ramp detection on "more than 210,000 annotated Google Street View (GSV) panoramas". Labels come
  from government curb-ramp layers. No code, data or weights link was found.
- **Project Sidewalk:** crowd labels. CC0 per earlier excerpts; UNVERIFIED this round (pages returned 404).
- **DeepForest:** tree crowns in RGB. Its card says it was first trained on "millions of moderate quality
  annotations ... generated using a LiDAR unsupervised tree detection algorithm", then on human labels. This is
  published precedent for the lidar-as-teacher idea of section 4.2.
- **Chesapeake Land Cover and SatlasPretrain:** published precedents for map layers used as imagery labels at scale.
  - Chesapeake: 1 m, NAIP 4-band; labels credited, no formal licence.
  - SatlasPretrain: weights ODC-BY; labels partly from OSM and Microsoft buildings.

### 3.3 Imagery sources and terms (read 2026-12-10; quotes as relayed unless marked LOCAL-MEASURED)
**Aerial and satellite**

The NAIP row needs two notes:
- Access: the USGS TNM image service needs no account. Its iteminfo was read: licenseInfo is empty, and access reads
  "USGS, USDA, The National Map: Orthoimagery". The AWS buckets are **Requester Pays**, which needs an account, so
  they are not usable.
- Terms: the AWS registry page (registry.opendata.aws/naip) says "Public Domain with Attribution". The project
  registry record `us.usda.naip-nd-2024` cites the data.gov usa.gov public-domain label. The FSA page timed out.

| Source | GSD, bands | Access without an account | Terms quote (URL) | Read status | Measurement use |
|---|---|---|---|---|---|
| USDA NAIP | 0.3-0.6 m (1 m in older years), RGB+NIR, leaf-on, 2-3 year cycle, CONUS | Yes, through USGS TNM (see note) | See note | READ (AWS) | Allowed |
| USGS HRO | <= 1 m, 2000-2016, patchy | EarthExplorer guest | "Sources/Usage: Public Domain." (usgs.gov EROS HRO) | READ | Allowed |
| MD iMAP 2025 three-inch (held: 25 tiles at 0.08 m) | 0.0762 m, 5 bands in the service, leaf-off 2025-03-10 | Public REST | Item licence: "The Data can be freely distributed as long as the metadata entry is not modified or deleted. Any data derived from the Data must acknowledge the State of Maryland in the metadata." (IMAP_SURVEY 5.1). The 2023 vintage is EXCLUDED (vendor restriction) | READ earlier (IMAP-1) | Allowed. Derived facts are PRIVATE in the registry until the owner decides (Q1) |
| PDOK Luchtfoto 2025 orthoHR (held: 1 km2 at 0.08 m) | 0.08 m RGB (a CIR layer exists) | WMS, no account | Held manifest: "CC BY 4.0 (open data); naamsvermelding verplicht", NGR record bc9b2d88... (LOCAL-MEASURED from the manifest). MARK-1 noted the CC BY 4.0 text was not confirmed on the primary page | SNIPPET this round | Allowed with attribution, once the NGR record is re-read |
| swisstopo SWISSIMAGE | 0.10 m in the plains, 0.25 m in the Alps | Yes | "may be used, distributed and made accessible" ... "may be enriched and processed and also used commercially" ... "A reference to the source is mandatory." (swisstopo terms of use for free geodata) | READ | Allowed with attribution |
| IGN France BD ORTHO / ORTHO HR | 0.20 m RGB + IRC | Yes | Etalab Licence Ouverte 2.0 (older records say Licence Ouverte 1.0) | SNIPPET | Allowed with attribution, after a read |
| NRW DOP | 0.10-0.20 m RGB, CIR | Yes | dl-de/zero-2.0 per the catalogue (one older record says dl-de/by-2-0) | SNIPPET | Probably allowed; read per dataset |
| Spain PNOA | 0.25-0.50 m | CNIG download centre | CC BY 4.0-compatible; an "Obra derivada de" prefix is required | SNIPPET | Allowed with attribution, after a read |
| Finland NLS; Estonia Maa-amet | 0.25-0.5 m; about 0.2-0.4 m | Yes | Finland: CC BY 4.0 (second-hand). Estonia: the Land Board's open data licence, commercial use allowed | SNIPPET | After a read |
| Denmark, UK EA, Norway, Japan GSI, NY State | Various | Various | Not read on primary pages. UK EA: OGL claimed; OS/APGB not open. Norway: per dataset | UNVERIFIED | Blocked until read |
| Sentinel-2 L2A | 10/20/60 m, 13 bands, about 5-day revisit | AWS COGs with `--no-sign-request` | "The access and use of Copernicus Sentinel data is available on a free, full and open basis" (dataspace.copernicus.eu terms) | READ | Allowed with credit |
| Satellogic EarthView | 1 m RGB+NIR, sample areas on all continents | AWS open data | "CC BY 4.0" (registry page) | READ | Allowed with attribution; coverage of our areas UNVERIFIED |
| OpenAerialMap | Per image | Yes | "you grant OAM to license the imagery as CC-BY 4.0"; "The original copyright remains with the original source" (openaerialmap.org/legal). Some images carry CC BY-NC 4.0 (forum excerpt) | READ | Per image |
| Maxar Open Data | Sub-metre (GSD not stated) | AWS bucket | "Creative Commons Attribution Non Commercial 4.0"; "New data is released in response to activations" | READ | Allowed under the owner's NC rule; disaster areas only |
| Umbra, Capella (SAR) | SAR, up to 0.16 m | AWS | CC BY 4.0 | READ | Allowed; SAR is a poor fit for these facts |
| Planet NICFI; Planet Education and Research | 4.77 m tropics; 3 m | No (programme sign-up or university email) | NICFI status unclear. E&R is academic-only, for institution users | SNIPPET | Not available |
| ESA WorldCover; Dynamic World | 10 m classes | WorldCover yes; Earth Engine needs an account | "provided free of charge, without restriction of use" (CC BY 4.0); "licensed under CC-BY 4.0" | READ | Allowed (already registered) |

**Street level**

*Mapillary.* READ (own read plus CV-1a). Terms effective 2024-02-15:
- s.3: user content is "subject to the Creative Commons Share Alike (CC BY-SA) license, unless we indicate
  otherwise".
- s.5.1:
  - no "attempt to re-identify or unblur";
  - access only "through the currently available, published interfaces";
  - no "data mining, robots or similar data gathering or extraction methods not approved by Mapillary" (CV-1a).
- s.11: logo and link attribution for "data that Mapillary extracts from street-level images using the Mapillary API
  or our vector tiles".
- s.12: commercial purposes include "improvement, training, and development of products, services, maps". They
  require "technical safeguards and business processes that prohibit reidentification or unblurring".
- s.13: contributing to OSM or Overture is allowed.

Verdict: **yes with conditions** for facts from images fetched through the API (owner decision item 1). The licence
of Mapillary's own machine detections and map features is **UNCLEAR**: the API documentation page has no licence
text for them, and the help "Licenses" page returned 403.

*Google Street View and Google Maps imagery.* Read status: the Street View policies and the consumer terms were READ;
the service terms were read only in part.
- Street View policies (developers.google.com/maps/documentation/streetview/policies, own read):
  - "Don't export, extract, or scrape Google Maps Content for use outside the Services";
  - "Don't create content based on Google Maps Content";
  - prohibited examples include "bulk download map tiles, Street View images" and "construct a location index from
    Street View imagery";
  - the only exemption: "The panorama ID ... is exempt from the caching restriction".
- Maps Service Specific Terms (CV-1a, first 100k characters only):
  - only IDs such as `pano_ID` may be cached (A.3);
  - 10.2 and 10.3.2 refer to a "prohibition on model training" for Maps content.
- Consumer Google Maps/Earth Additional Terms (last modified 2026-01-27, own read):
  - no "use Google Maps to create or augment any other mapping-related dataset";
  - no "mass download or create bulk feeds of the content".
- Main Maps Platform ToS 3.2.3: the page did not render (JavaScript only). **UNVERIFIED.**

Verdict: **no allowed path found** for extracting facts from Street View or Google aerial imagery into our world,
through the official APIs or otherwise.
- One derived-data carve-out was seen ("Customer Data", 8.1.4): content "substantially transformed" so that it cannot
  be identified as originating from Google. It sits in a different service context and is untested for Street View.
  Do not rely on it.
- Asking Google for written permission would be outward contact, which is not authorised.
- RampNet, trained on GSV, inherits the same question.

*Other street-level sources:*
| Source | Terms quote | Read status | Verdict |
|---|---|---|---|
| Panoramax | CC BY-SA 4.0 on every item and in the instance configuration (DATA_SOURCES.md, LOCAL-MEASURED 2026-12-09). The configuration endpoint returned 404 this round; blurring policy UNVERIFIED | Earlier API read | Yes for measurement. BY-SA images stay private; facts only |
| KartaView | The terms page renders only with JavaScript (FAILED). OSM wiki: CC BY-SA 4.0 | UNVERIFIED | Blocked until the terms are read |
| Wikimedia Commons | "The license that applies to an image or media file must be indicated clearly on the file description page" | READ | Per file |
| Bing Maps / Azure Maps; Apple Look Around | Pages redirected or returned 404 | UNVERIFIED | Presume no; not needed |

Consequence for AERIAL-1 (DEDUCED, not legal advice):
- AERIAL-1 wrote words and approximate numbers from the Google satellite viewer, under owner permission.
- Under the consumer terms above, the risk is using them to "create or augment" a mapping dataset.
- Recommendation:
  - keep them evaluation-only;
  - never use them as labels, facts or training data;
  - repeat the PAV-1 check (decision 7c) on the legal MD 2025 ortho (experiment E1).

## 4. Candidate approaches
### 4.1 Which generator facts imagery could supply, ranked by value
Value combines four things:
- the measured gap;
- how much of the planet lacks the fact;
- whether the needed resolution is openly available;
- the licence and determinism risk.
Rank and reasons are DEDUCED from the cited measurements.

| Rank | Fact | Measured gap today | Imagery and GSD needed | Free labels or truth we hold | Method class |
|---|---|---|---|---|---|
| 1 | **Ground surface class** (brick, sett, concrete, asphalt, grass, bare) per walk, road and plaza polygon | AERIAL-1 gaps 1, 2 and 5 (brick extent, brick tone, sett). `surface` is on 29 % of highways worldwide. The PAV-1 rule is UNCLEAR; decision 7c asks for an aerial check | <= 0.3 m for colour. Telling sett from asphalt by texture needs <= 0.15 m (HYPOTHESIS) | BGT `fysiek_voorkomen` (CC0) over the held Rotterdam ortho; OSM `surface` (ODbL, sparse, noisy) | Classical CIELAB statistics plus texture energy per polygon, then an integer GBM trained on the BGT. Frozen DINOv2-S features as a second arm |
| 2 | **Roof colour, brightness and material class** | Every roof uses one grey asphalt proxy (level.py:25). Real flat roofs are often light (CMP-1, TEX-1) | 0.3-0.6 m is enough for colour (ESTIMATE); material class needs <= 0.15 m | Lidar roof planes (to mask chimneys and HVAC) and footprints. No material labels anywhere: two readers are needed | Colour: the shadow-masked median per roof plane. That is a measurement, needing no model and no labels. Material class: a small classifier, later |
| 3 | **Sidewalk extent and width; plaza and island outlines** | Real walks 3.5-6 m against a 2 m strip (AERIAL-1). Footway default calibration INSUFFICIENT (CAL-1) | <= 0.3 m | BGT `functie` (footway, carriageway, parking, cycleway; CC0). Fells lidar kerb edges (78 % of car-way length, GROUND-3) plus footprints. EoP is evaluation-only (decision 7b) | Where lidar exists, GROUND-3's rule (fill from kerb to footprint) comes first. Imagery segmentation serves places without lidar, and splits walk from parking and plaza |
| 4 | **Tree and vegetation position (leaf-on canopy) and natural density** | TREE-1 kept precision 0.39. NAT-1 density missed for every arm (relative error >= 1.67) | Leaf-on NIR at <= 0.6 m (NAIP) | 3DEP lidar canopy height and tree tops (NAT-1 truth already computed). City tree register (owner-only, evaluation only) | NDVI canopy mask, threshold calibrated per region on lidar. Crowns counted by local maxima or DeepForest. Statistical target for nature (decision 9a) |
| 5 | **Crossing marking type and position, stop lines, lane-line style** | Crossing style (box outlines, AERIAL-1) and stop lines come only from sparse tags. MARK-1 lane-line offset p50 +0.14 m | <= 0.15 m (paint bars 0.3-0.6 m wide; ESTIMATE) | OSM `crossing:markings`; MARK-1 generated markings; reader labels | Classical: bright, low-chroma linear blobs inside the carriageway polygon, then rule-based style classification |
| 6 | **Kerb-ramp position** | GROUND-5 recall 0.618 against 0.90. 92 lowered nodes lack a ramp within 1.5 m, mostly 3-6 m away. Cause: **site generation** (no crossing site at those nodes), not perception (GROUND-5) | <= 0.10 m for ramp pads (AERIAL-1 saw "light tan pads" at about 0.12 m/px) | OSM `kerb=lowered` nodes; lidar flush step (M5 not run) | **Rule first:** treat nodes as sites. Then imagery as a precision check (pad present: yes, no or abstain) |
| 7 | **Building footprint and height checks** | Footprint IoU 0.85-0.87 against lidar (ACC-1). Heights come from lidar where present | 0.3 m for edge offsets. Shadows give height = shadow length x tan(sun elevation) (DEDUCED) | Lidar | QA flags only (I2: route to abstention). Outside lidar coverage, a published dataset such as GlobalBuildingAtlas (NC, now allowed after a terms read) should beat our own CV (HYPOTHESIS) |
| 8 | **Land cover for natural areas** | WorldCover 10 m covers it; NAT-1 cover MAE is already 0.050 | 10 m | Lidar CHM | Little to gain from sub-metre CV. Sentinel-2 statistics are the planetary path (ml1 3.6) |
| 9 | **Facade windows, openings, materials and colour (street level)** | Three negative trials (DEMO-11, AUTO-1, MODEL-1) | Registered street photos | FELLS-3/4 reads (one reader) | Wait for registration (REG-1 next steps). Priors win for now |

### 4.2 The key idea: labels from our own lidar, OSM and registers, to train or calibrate imagery models per region
**What each label source can teach (DEDUCED from the layers held):**
| Label source (licence) | Labels it gives for imagery | Cannot give |
|---|---|---|
| Lidar: 3DEP 2024 Fells (CC0 per the NOAA record), AHN4/5 (CC0), Norway | Canopy mask and height, building mask, roof planes, kerb lines, ground versus raised, slope | Material, colour, paint, surface type |
| BGT (CC0), NL only | Surface class (pavers against closed surface; vegetation subtypes); function (footway, carriageway, parking, cycleway); wall-to-wall polygons | Colour. Probably not brick against concrete pavers: both are "open verharding" (HYPOTHESIS that the subclass is not recorded) |
| OSM (ODbL) | Footway lines, crossings, kerb nodes, `surface`, trees (sparse) | Polygons and widths. Positions carry metre-level error (GROUND-5) |
| City layers | EoP (evaluation only, decision 7b); tree register (owner-only evaluation) | Must never become training labels for a shipped model (ml1 6) |
| MD CAMA (OPEN) | Roof-type hints per parcel from construction fields (HYPOTHESIS) | Colour |

**Three uses, from cheapest to most ambitious:**
1. **Calibrate a classical rule per region against lidar.**
   - Example: choose the NDVI canopy threshold, or the paint brightness threshold, that best matches lidar or
     register truth on development blocks.
   - Freeze it, then score on held-out blocks.
   - The fit runs unchanged in every region that has lidar; elsewhere a pooled default applies (ml1 class (a)).
   - Lowest risk, fully integer.
2. **Train a small model where labels exist, and predict where they do not, within a label-rich country.**
   - Example: train on BGT in one Dutch city and predict another.
   - This helps only where the label layer is missing or stale. The BGT is national, so inside the Netherlands the
     value is mainly *change detection* (the 2025 ortho against BGT edits). Low gain.
3. **Train where labels exist, transfer to other countries.**
   - Example: from the BGT and the PDOK ortho to Fells on the MD ortho, then to any NAIP area.
   - This is the real prize for surface class and sidewalk extent. It is also the real risk:
     - domain shift: other sensors, sun, season, and paving cultures (Dutch concrete pavers against Baltimore
       brick);
     - label-taxonomy mismatch.
   - It must be measured leave-region-out before any claim (E3).

**Failure cases the design must handle:**
- **Label noise at polygon edges** (registration about 0.1-0.5 m): erode label polygons by 0.5 m before training.
  Score per polygon, not per pixel.
- **Date gap** between label and image (BGT edits; lidar December 2024 against ortho March 2025): exclude polygons
  edited after the image date. Keep both dates in the facts file.
- **Building lean** in orthos that are not true orthos: mask a buffer around footprints, scaled by lidar height and
  view angle. Prefer true-ortho products where the producer says so.
- **Geolocation offsets** (TREE-2 saw 4-7 m on CHMv2): run a pre-registered registration check against lidar
  building edges for every image source, before any score.
- **Circularity:** a score where the teacher exists says nothing about places without it. Only leave-region-out
  scores count (ml1 D2).
- **Rights reach:** a model trained on ODbL labels may carry ODbL lineage. Under owner decision 9d, OSM-trained
  priors may ship as ODbL material, and facts derived from them carry OSM lineage.

### 4.3 Candidate models per task (licences as relayed 2026-12-10; quotes as published in section 11)
| Task | Candidate | Code / weights licence | Training data terms | CPU inference | GPU training needed? |
|---|---|---|---|---|---|
| Surface class, function, roof material (aerial) | None at first: classical features plus an integer GBM (own code, as in NAT-1) | Project MIT | Our labels (BGT CC0, readers) | Yes, exact | No |
| Same, stronger features | DINOv2 ViT-S/14, frozen, 21 M params | Apache-2.0 code and weights | 142 M images; dataset licence not stated | Yes (ESTIMATE about 0.1-0.5 s per 224 px patch) | No: a linear or GBM head on frozen features. Fine-tuning on the LAN GPU optional |
| Same, remote-sensing features | SatlasPretrain (aerial 0.5-2 m variants) | Apache-2.0 code; "The models are released under ODC-BY" | Mixed open: NAIP public domain, OSM and Microsoft ODbL, WorldCover CC BY | Plausible (ESTIMATE) | Head only |
| Same | Clay v1.5; Prithvi-EO-2.0 (30 m HLS); SSL4EO-S12, DOFA, Copernicus-FM (CC BY 4.0); AnySat (MIT) | Apache-2.0 / CC BY 4.0 / MIT | Clay training data not stated; licences of AnySat's datasets not stated | Prithvi (300 M) is heavy | Prithvi suits Sentinel-scale tasks only |
| Same, satellite backbone | DINOv3 ViT-L SAT-493M | "DINOv3 License", gated. Trade-control and military end-use bar; no commercial bar; outputs not claimed (tree2 addendum) | SAT-493M terms not stated | Yes (300 M) | The weights need an access form, and submitting it is outward contact (not authorised) |
| Promptable masks (roof planes, plazas) | SAM 2.1 tiny/small (38.9-46 M) | Apache-2.0 code and weights | SA-1B: "Research purposes only" (Q2) | Slow but feasible (ESTIMATE seconds per tile) | No |
| Same | SAM 3 (848 M) | "SAM License", trade-control bar. README needs a CUDA 12.6+ GPU | Not read | No | Not now |
| Sidewalk and crosswalk polygons | Tile2Net | BSD-3 code. Weights on figshare, licence not stated (UNVERIFIED) | Not named (APE unconfirmed) | README: "one CUDA-enabled GPU for inference" | Blocked: weights terms and GPU |
| Tree crowns (RGB) | DeepForest | MIT code; HF card MIT | Lidar-derived pseudo-labels plus hand labels. NEON data licence not on the card (UNVERIFIED) | Yes (RetinaNet ResNet-50; ESTIMATE) | Optional local fine-tune |
| Tree crowns | detectree2 | MIT code; model-garden weights licence not stated | UNVERIFIED | Slow | Blocked until the weights terms are read |
| Canopy height from RGB | Meta HighResCanopyHeight v1 | "code and model weights are released under the Apache License 2.0" | Satellite self-supervised backbone (Maxar-type imagery underneath: reach UNVERIFIED); US forest lidar head | README mentions CPU models | No. TREE-2's CHMv2 product (DINOv3-based) failed at Fells |

**Open-vocabulary detection (street or aerial).** Candidates, all usable on CPU but slowly; heads could be
fine-tuned on the LAN GPU if one is ever used:
- OWLv2 base (Apache-2.0);
- Florence-2 base (MIT, 0.23 B; the sample code runs on CPU in float32);
- Grounding DINO (code Apache-2.0, weights licence not stated; Objects365 in its training data);
- RT-DETR, D-FINE, and RF-DETR N/S/M/L (Apache-2.0). Objects365-pretrained variants "may be subject to the
  Objects365 dataset terms", and Objects365 states no licence.

**Monocular depth and normals (street level, facades).** None needs GPU training:
- Depth Anything V2 Small (Apache-2.0, 24.8 M);
- Depth Anything 3 (DA3) Small, Base and Metric-Large (Apache-2.0); DA3 training data is "public academic datasets";
- MoGe-2 (vitl card: MIT);
- Metric3D v2 (BSD-2 code, weights licence not stated).
The larger Depth Anything V2 and DA3 variants are CC BY-NC 4.0: allowed under the owner's NC rule, with lineage
recorded. The page states no training data for Depth Anything V2.

**Facade parsing (street level).** Mask2Former or OneFormer (MIT code) trained on CMP Facade. This needs a LAN GPU
fine-tune, and only after registration works. Dataset terms:
- CMP Facade: "Attribution-ShareAlike";
- eTRIMS: "research purposes";
- Mapillary Vistas: terms UNVERIFIED;
- Cityscapes: non-commercial, but trained models may be redistributed;
- ADE20K images: "non-commercial research and educational purposes".

**Curb ramps (street level).** RampNet is **out**: no code, data or weights were found, and it was trained on Google
Street View (terms in section 3.3).

**Avoid for this project:**
- Ultralytics YOLO (AGPL-3.0 or Enterprise);
- SegFormer (NVIDIA: "'non-commercially' means for research or evaluation purposes only");
- Depth Pro ("exclusively for Research Purposes");
- UniDepth (CC BY-NC 4.0 code; weights licence not stated);
- Marigold (OpenRAIL++-M use restrictions; 0.9 B).

**What needs one-off GPU training on LAN hardware (ESTIMATE):**
- Nothing in E1-E6.
- Later: fine-tuning a segmentation head (DINOv2 or Satlas backbone) on about 1-5k BGT-labelled tiles, about 1-3
  GPU-hours.
- A Mask2Former facade parser on CMP Facade, after registration is solved.
- The trained weights are pinned by sha256, and inference re-runs on the CPU reference. Training need not be
  deterministic; inference must be.

## 5. Comparative evaluation
| Approach | Expected accuracy | Scale | Licence risk | Compute | Determinism |
|---|---|---|---|---|---|
| A. Classical measurement on ortho (colour, NDVI, paint) | Good where registered (MARK-1 contrast; AUTO-1 synthetic test) | Wherever legal sub-metre ortho exists | Low (imagery terms only) | CPU minutes per km2 (ESTIMATE) | Exact in integer arithmetic |
| B. Classical rule calibrated per region on lidar or registers | Better than A where the best threshold varies by sensor and season (HYPOTHESIS) | Regions with lidar or registers, plus a pooled default elsewhere | Low | CPU | Exact |
| C. Small learned head (integer GBM or linear) on classical or frozen deep features, trained on BGT or lidar | Unknown; E2/E3 measure it | Transfer UNPROVEN (NAT-1 showed transfer is the weak point) | Low to medium (backbone data terms) | CPU; deep features are slow | Integer head exact. Float features need the margin and second-machine contract |
| D. Fine-tuned deep segmentation (Tile2Net-like) | Strong in its own training cities (PUBLISHED claims, not measured here) | Needs a GPU to train, maybe to infer | Medium-high (weights and training data often unstated) | GPU training; CPU inference slow | Margin and abstention needed |
| E. Street-level perception | Negative so far | Limited by registration | Medium (BY-SA images, research-only datasets) | Registration dominates (25-50 s of CPU per building) | Byte-equal shown on one GPU environment only (MODEL-1) |
| F. Google imagery of any kind | n/a | n/a | **Prohibited by the terms as read** | n/a | n/a |

## 6. Failure modes and limitations
- **One neighbourhood each.** We have Fells and one Rotterdam square kilometre. Fells brick and Dutch pavers are
  different paving cultures, so transfer may fail. E3 exists to find out.
- **Leaf-off orthos.** The MD 2025 ortho is from March, so canopy read from it is wrong. NAIP is leaf-on but coarser
  and older.
- **Shadows.** At 45.7 degrees sun elevation (MD 2025), shadows hide much of the narrow streets. Ground classes must
  abstain under shadow, or use a second date.
- **Lean in orthos that are not true orthos** displaces roofs from footprints. Sample roof colour from the lidar roof
  plane projected with the lean, or from eroded footprints only.
- **Taxonomy mismatch.** BGT "open verharding" probably lumps brick, concrete pavers and setts together (HYPOTHESIS).
  The finer field `plus_fysiek_voorkomen` is empty for road parts in the held slice (LOCAL-MEASURED).
- **Reader labels.** Prior tasks used one reader. Truth needs two readers of different model families (auto2 8.2).
  Sending private imagery crops to an external model service may count as outward data transfer (Q8).
- **Summarised terms reads** may drop caveats. Several primary pages failed:
  - Maps Platform ToS 3.2.3;
  - KartaView terms;
  - Mapillary help "Licenses";
  - the Panoramax configuration endpoint;
  - the NAIP FSA page;
  - Apple and Azure terms.
- **Prior negative results apply.** Do not expect deep models to rescue unregistered inputs.

## 7. Cross-system dependencies
- **Observation-facts mechanism** (`load_observations` fails closed): new fact kinds need schema entries. Owner:
  adapter.
- **GROUND-3/5** (`kerb_osm.py`, `scene_osm.py`): ramp sites and walk fill. CV facts only parameterise them.
- **Ground and material consumers:**
  - PAV-1 (brick corridor rule, decision 7c);
  - the COLOR-1/2 resolver (evidence order: observed, then prior, then constant);
  - the TEX-1 material library (a roof membrane entry is missing).
- **CAL-1 registry** (`compiler/calibration`): calibrated thresholds become registered constants with evidence.
- **Terms registry** (`compiler/terms/registry.json`, SRC-1) needs new records for:
  - PDOK (after a re-read);
  - the fact class of the MD 2025 ortho;
  - NAIP via TNM;
  - each model, under G0 (auto2 8.1).
- **NAT and TREE tracks:**
  - E6 reuses the NAT-1 truth;
  - TREE decision 7d: nothing from canopy maps enters a build until their licences are settled.
- **ODBL-1 packaging:** OSM-labelled models and facts carry ODbL lineage.

## 8. Recommended experiments and acceptance criteria (set before running; thresholds are ESTIMATE)
**Rules common to all experiments:**
- Pre-register and hash the plan before any score.
- Split by spatial blocks into development and held-out sets.
- Apply the private exclusion mask first.
- First run a registration check against lidar building edges: the median offset must be <= 0.5 m, otherwise stop
  and report.
- CPU only, niced, under the heavy lock.
- Facts are canonical integers, and two runs must be byte-equal.
- Bars are never weakened.
- E1-E5 stay at U1/U2 (local, PRIVATE) until G0 records and the owner decisions of section 10 exist.

**E1 PAV-CHECK**
- What: brick or not-brick for each of the 18 PAV-1 inferred walks, plus all Fells walk polygons. A classical CIELAB
  rule (red-brown chroma on sunlit pixels) on the MD 2025 ortho; abstain when more than 50 % of the walk is in
  shadow.
- Data and licence: held (25 tiles). MD iMAP item licence; facts PRIVATE (Q1).
- Truth: two blind readers of different model families, reading ortho crops. Google is not used.
- Bar: per-walk agreement with the reader consensus >= 0.85 on readable walks, with abstention <= 30 %. Inter-reader
  agreement is reported.
- Output: a corridor polygon set for PAV-1, or the verdict "rule stays off".
- Compute: CPU minutes.
- Expected gain: settles decision 7c, and gives the first legal ground-surface facts.

**E2 SURF-NL**
- What: a polygon classifier for BGT road parts, with a west-east block split. Targets:
  - surface (open or closed);
  - function (footway, carriageway, parking or cycleway);
  - vegetation against paved.
- Arms:
  - arm A: classical features plus an integer GBM;
  - arm B: frozen DINOv2-S features plus an integer head.
- Data and licence: held PDOK 2025 ortho (CC BY 4.0; re-read the NGR record first) and BGT (CC0). Arm B needs the
  DINOv2-S weights, about 85 MB (ESTIMATE, Apache-2.0).
- Bars:
  - held-out balanced accuracy >= 0.85 for surface (majority-class accuracy is 0.77, hence balanced accuracy);
  - footway against carriageway: balanced accuracy >= 0.85;
  - vegetation IoU >= 0.85;
  - arm B is adopted only if it beats arm A by >= 0.05 balanced accuracy;
  - the integer head is byte-equal over two runs.
- Compute: CPU; hours for arm B.
- Expected gain: tests the free-label idea at zero download (arm A) or about 85 MB (arm B).

**E3 SURF-XFER**
- What: apply the frozen E2 models, unchanged, to Fells walk and road polygons. The primary arm does no refit on
  Fells data.
- Data: held MD 2025 ortho. Truth: E1 reader labels, plus OSM `surface` where tagged.
- Bar: balanced accuracy >= 0.80 on Fells. Otherwise the verdict is "no transfer: needs per-region labels or
  calibration (approach B)".
- Compute: CPU.
- Expected gain: answers whether imagery labels transfer across countries, which is the core planetary question.

**E4 PAINT**
- What: detect crossing bars, stop lines and lane-line style with a classical rule. Then degrade the image by integer
  area-averaging to 0.15, 0.3 and 0.6 m, and re-run.
- Data: held Fells (0.076 m) and Rotterdam (0.08 m) orthos.
- Bars at native resolution:
  - crossing precision >= 0.90 and recall >= 0.80, against reader labels plus OSM crossings;
  - style (zebra, ladder or box outline) exact >= 0.80.
  Report the coarsest GSD that still meets the bars.
- Compute: CPU.
- Expected gain: says whether NAIP (0.3-0.6 m) can supply markings anywhere in the US.

**E5 ROOF-COL**
- What: roof colour and brightness class (light, mid or dark) per lidar roof plane, from the median of sunlit pixels.
  HVAC is masked using the ROOF-1 clusters.
- Data:
  - held Fells ortho and lidar; Rotterdam ortho and AHN;
  - optional second date for a repeatability check: one MD six-inch window (ESTIMATE 10-15 MB per km2).
- Bars:
  - brightness-class agreement with two blind readers >= 0.80, and not below inter-reader agreement minus 0.05;
  - two-date CIEDE2000 median <= 8 on roofs that lidar shows unchanged;
  - abstain when the sunlit share of a roof plane is under 0.3.
- Compute: CPU.
- Expected gain: replaces the one-grey roof with measured roof colour, and feeds library selection in TEX-1.

**E6 CANOPY-NAIP**
- What: NAIP 4-band leaf-on windows over NAT-1 tiles A and B.
  - Canopy mask: NDVI, with the threshold calibrated on tile A lidar.
  - Crown count: arm 1 by local maxima; arm 2 by DeepForest (weights about 130 MB, ESTIMATE; only after a G0
    record).
- Data and licence: NAIP through the USGS TNM image service, no account; ESTIMATE 10-25 MB for both windows. Public
  domain. Prefer the NAIP year nearest the lidar year.
- Bars: NAT-1 bars unchanged:
  - cover MAE <= 0.15;
  - density relative error <= 0.30;
  - p95 height not attempted.
  Adopted only if it beats NAT-1 R0 on tile B on both metrics. Caveat recorded: tile B lidar is leaf-off.
- Compute: CPU.
- Expected gain: attacks the NAT-1 density miss, the hardest natural-cover number.

**E7 RAMP-SITES (a rule, not CV)**
- What: GROUND-5 follow-up. Treat lowered nodes as sites. Then check for ramp pads at 0.076 m as a precision filter.
- Data: held.
- Bars: A3.2 unchanged (recall >= 0.90, precision >= 0.85).
- Compute: CPU.
- Expected gain: closes the measured recall cap where it actually is.

**E8 MAPILLARY-DET (later)**
- What: measure the position accuracy of Mapillary's own map features (crossings, poles, signs) against lidar and
  OSM.
- Data and licence: API metadata only, small JSON. The licence of the detections is UNCLEAR, so owner decision Q5
  comes first. Only the coordinator handles the token.
- Bar: median position error <= 1.5 m for >= 80 % of features.
- Compute: negligible.
- Expected gain: CV at zero compute from a permitted source, if its terms allow.

**E9 MODEL-2 (later)**
- What: facade openings, registered views only.
- Data: as ml1 E9.
- Bar: MODEL-1 gates unchanged.
- Compute: LAN GPU or slow CPU.
- Expected gain: only after association works.

Download total for E1-E6 (ESTIMATE): under 300 MB of the 1 GB budget. Each fetch is size-checked first.

**Why a new attempt might differ from MODEL-1, AUTO-1, TREE-1/2 and NAT-1 (HYPOTHESIS, stated so that it can be
falsified):**
- MODEL-1 and AUTO-1 failed on association. Ortho pixels are map-registered, and E1-E5 add a registration gate
  before any score.
- TREE-2 failed on a 4-7 m offset and a March date. E6 uses a leaf-on source, checked against lidar first.
- TREE-1 failed because leaf-off lidar misses crowns. E6 adds leaf-on NIR.
- NAT-1 failed on height and density from 10 m layers. E6 adds sub-metre crowns, for density only. Height stays a
  matter for lidar or priors.
- What would falsify the plan:
  - E2 below its bars: imagery plus free labels cannot learn even in-domain;
  - E3 below its bar: labels do not transfer, so only per-region calibration (approach B) remains;
  - E1 or E5 with reader agreement under 0.7: the truth itself is too weak, so stop.

**What NOT to do:**
- **Imagery and data sources:**
  - No Google imagery (Street View, Maps or Earth satellite, Photorealistic 3D Tiles) as labels, facts, training data
    or textures. AERIAL-1's Google observations stay evaluation-only.
  - No RampNet, nor any other model trained on Google imagery.
  - No scraping of any street-level service. Mapillary only through its API, under its s.5.1 and s.12 conditions.
  - No training on evaluation-only layers (EoP, the city tree register).
  - No imagery, crop or tile in the repository or a build (image data policy).
  - Never process pixels inside the private exclusion area.
- **Weights and models:**
  - No research-only or academic-only weights or data until Q2 is answered. Unclear terms block (decision 10d).
    This covers SA-1B reach (SAM 2.1), SegFormer, Depth Pro, LoveDA, eTRIMS and ADE20K images.
  - No gated weights that need an access form (DINOv3, CHMv2): submitting the form is outward contact.
  - No Tile2Net or detectree2 weights while their licences are unstated.
  - No Ultralytics (AGPL) in the pipeline.
  - No deep models for facts lidar already gives (heights, roof shape, kerb lines). No monocular depth for heights.
- **Method:**
  - No tuning on held-out data, and no weakened bars.
  - No scale-up before E3's transfer verdict.
  - No model in the reader, and no float network after the measure stage.

## 9. Recommendations supported by evidence
1. **Pipeline design (one mechanism, extending ml1 4.5; DEDUCED):**
   - **Inputs pinned:**
     - an imagery manifest: URL, retrieval time, sha256 per tile, CRS, GSD, acquisition date and sun angles;
     - a label manifest;
     - code commit, environment lock, weights sha256, thresholds, thread count.
   - **Resampling in project code**, by integer area-average or nearest neighbour. Do not use library warps, whose
     output may change between versions (HYPOTHESIS: GDAL and Pillow resampling differ across versions; avoid the
     question).
   - **Measure stage on one pinned CPU reference:**
     - classical stages in integer arithmetic;
     - deep features in float32 with fixed threads, quantised to int8 bins before any decision;
     - learned heads as integer tables (GBM with integer thresholds and fixed-point leaves, as in NAT-1);
     - any decision within a margin of its threshold becomes ABSTAIN.
   - **Output: a canonical facts file:**
     - sorted keys;
     - integer units (sRGB 0-255, permille, mm) and class ids;
     - source and terms ids per fact;
     - label OBSERVED-CV or INFERRED-ML (Q7);
     - the image date in the evidence.
   - **Verification:** a second machine with a different CPU re-runs the measure stage from the pinned inputs.
     Byte-equal facts are required; a mismatch refuses the facts (owner rule, directive item 5).
   - **Build entry:**
     - an opt-in flag per fact kind (for example `--surface-observations FILE`);
     - the region recipe pins the facts sha256, and the build refuses a mismatch, as ROOF-1 and GROUND-5 already do;
     - default-off identity is tested.
   - **Reader (phase 3):** it reads only facts (class ids, colours) or integer tables. Weights and imagery never
     ship. A fact needs about 10-20 bytes per polygon (ESTIMATE), so even a city fits in kilobytes to megabytes.
   - **GPU training on the LAN is outside the determinism boundary:** only its pinned output weights matter.
2. **Order of work:**
   - E1, then E2, then E3, which is the decision point;
   - E4 and E5 in parallel;
   - E6 after a size estimate and approval;
   - E7 belongs to the GROUND track;
   - E8 and E9 later.
3. **Planet scale (DEDUCED):**
   - Where national sub-metre ortho exists (US NAIP, much of Western Europe), approaches A and B scale, with
     per-region calibration against lidar or registers.
   - Elsewhere, open sub-metre imagery is mostly absent (MAPS-1: "No open equivalent found for: recent sub-metre
     satellite imagery"). There, facts come from Sentinel-2 statistics and priors.
   - Satellogic EarthView (1 m, CC BY 4.0), OpenAerialMap and Maxar ODP (NC, event areas) are patchy supplements,
     worth a coverage check per region.
4. **Insufficient evidence:**
   - cross-country transfer of imagery classifiers (E3);
   - CPU speed of the deep backbones on our data;
   - the licence of Mapillary detections;
   - the text of the main Google Maps Platform ToS 3.2.3;
   - the primary licence pages of PDOK, IGN, NRW and PNOA;
   - the weights terms of Tile2Net, detectree2, Mask2Former, OneFormer, Grounding DINO and Metric3D, and the data
     terms behind DeepForest.

## 10. Unresolved questions (owner decisions, posted as questions)
- **Q1.** Facts measured from the Maryland 2025 three-inch orthophoto would include surface class, roof colour and
  paint. May they move from PRIVATE to OPEN, carrying the "State of Maryland" acknowledgement the item licence asks
  for? Background: the question to the state (Q5) was not sent (your answer 3), and we have found no vendor
  restriction on the 2025 tiles.
- **Q2.** Some training data and weights are marked "research purposes only" or "academic purposes only": SA-1B
  behind SAM 2.1, SegFormer, Depth Pro, LoveDA, eTRIMS and ADE20K images. Does a free, non-commercial public world
  count as "research"? Until you answer, the default is not allowed. This is different from NC, which you have
  allowed.
- **Q3.** The DINOv3 and SAM 3 licences pass on a trade-control and military end-use ban on the materials, and
  getting DINOv3 needs a request form. Do you want these models at all? Default: no; use DINOv2 (Apache-2.0).
- **Q4.** Do you approve these fetches within the 1 GB budget (all ESTIMATE, each size-checked first)?
  - DINOv2-S weights, about 85 MB;
  - NAIP windows for the NAT-1 tiles, about 10-25 MB;
  - one MD six-inch second-date window, about 10-15 MB.
- **Q5.** May Mapillary's own detections and map features (its CV output) be used as facts, with the s.11
  attribution, although no licence for them was readable (the help page returned 403)?
- **Q6.** Please confirm two things:
  - AERIAL-1's Google-viewer observations stay evaluation-only, never facts or labels;
  - the PAV-1 check (your decision 7c) is redone on the legal Maryland ortho (E1).
- **Q7.** Which label should CV facts carry in build reports: OBSERVED (measured from imagery), or a separate
  INFERRED-ML with the model id? Classical measurements (E1, E5) are arguably OBSERVED; classifier outputs (E2, E3)
  would be INFERRED-ML.
- **Q8.** Truth labels need two readers of different model families. May crops of the Maryland and PDOK orthos be
  sent to a non-Claude model service (Codex or Gemini) for blind labelling? Or should the second reader be you?

## 11. Primary-source references (accessed 2026-12-10 unless noted; read through a summarising fetch tool)
Repository (LOCAL):
- Reports: research/places/ml1/REPORT.md, AUTO_FACTS.md, SCALING.md, auto2/FINAL.md, aerial1/REPORT.md and PLAN.md,
  nat1/REPORT.md, tree2/REPORT.md, ground2/REPORT.md, IMAP_SURVEY.md, DATA_SOURCES.md, OBLIQUE_SURVEY.md,
  LICENCES_BALTIMORE.md, maps1/FINAL.md.
- Handoffs (finals): MODEL-1, AUTO-1, GROUND-5, TREE-1, TREE-2, NAT-1, AERIAL-1, ROOF-1, MARK-1, DEMO-11, REG-1,
  SFM-1, CAL-1, COLOR-2, TEX-1.
- Directives: requirements/USER_DIRECTIVE_2026-12-09_maps_sources.md and USER_DIRECTIVE_2026-12-09_decisions.md.
- Registry: compiler/terms/registry.json, records `us.usda.naip-nd-2024`, `us.md.imap-imagery-2023` and `nl.bgt`.
- Held data manifests (LOCAL-MEASURED, attribute counts only):
  - `<data>/raw/ortho_rotterdam/manifest.json`;
  - `<data>/raw/ortho_fellspoint_2026-12-08/manifest.json`;
  - `<data>/raw/bgt/rotterdam_slice1/*.geojson`.

Street level:
- Google Street View policies: https://developers.google.com/maps/documentation/streetview/policies (own read).
- Google Maps Service Specific Terms: https://cloud.google.com/maps-platform/terms/maps-service-terms (CV-1a,
  partial).
- Google Maps Platform ToS: https://cloud.google.com/maps-platform/terms (did not render; UNVERIFIED).
- Google Maps/Earth Additional Terms: https://www.google.com/help/terms_maps/ (own read; last modified 2026-01-27).
- Mapillary Terms: https://www.mapillary.com/terms (own read; effective 2024-02-15).
- Mapillary API documentation: https://www.mapillary.com/developer/api-documentation (CV-1a; no licence text for
  detections).
- Mapillary help, Licenses: https://help.mapillary.com/hc/en-us/articles/115001770409-Licenses (403).
- KartaView: https://kartaview.org/terms (JavaScript only; UNVERIFIED).
- Panoramax: https://docs.panoramax.fr (generic text only); API configuration endpoint 404 this round.
- Wikimedia Commons Licensing: https://commons.wikimedia.org/wiki/Commons:Licensing.

Aerial and satellite:
- NAIP:
  - https://registry.opendata.aws/naip/ ["Public Domain with Attribution"; Requester Pays];
  - USGS TNM NAIP service iteminfo:
    https://imagery.nationalmap.gov/arcgis/rest/services/USGSNAIPImagery/ImageServer/info/iteminfo [licenseInfo
    empty] (own read);
  - https://catalog.data.gov/dataset/national-agriculture-imagery-program-naip-imagery [public-domain label per the
    project registry].
- Sentinel-2: https://dataspace.copernicus.eu/terms-and-conditions ; https://registry.opendata.aws/sentinel-2-l2a-cogs/
- Commercial open-data programmes on AWS:
  - https://registry.opendata.aws/maxar-open-data/ [CC BY-NC 4.0];
  - https://registry.opendata.aws/satellogic-earthview/ , /umbra-open-data/ , /capella_opendata/ [CC BY 4.0].
- https://openaerialmap.org/legal
- https://www.swisstopo.admin.ch/en/terms-of-use-free-geodata-and-geoservices
- USGS EROS HRO page [Public Domain].
- https://esa-worldcover.org/en/data-access ; GEE GOOGLE_DYNAMICWORLD_V1.
- PDOK NGR record: https://www.nationaalgeoregister.nl/geonetwork/srv/api/records/bc9b2d88-9d6b-46c9-ad0e-23f0b7da657c
  (from the held manifest; not re-read).
- Snippet only (UNVERIFIED): IGN France, NRW, PNOA, NLS Finland, Maa-amet, Dataforsyningen, EA UK, Norge i bilder,
  GSI, NYS, Planet NICFI, Planet E&R.

Models and datasets (code / weights / data, as relayed):
- Meta segmentation and backbones:
  - https://github.com/facebookresearch/sam2 [Apache-2.0];
  - https://ai.meta.com/datasets/segment-anything/ ["Research purposes only"];
  - https://github.com/facebookresearch/sam3 [SAM License];
  - https://github.com/facebookresearch/dinov2 [Apache-2.0];
  - https://github.com/facebookresearch/dinov3 [DINOv3 License, gated];
  - https://ai.meta.com/resources/models-and-libraries/dinov3-license/ (tree2 addendum).
- Image-text models:
  - https://huggingface.co/google/siglip2-base-patch16-224 [apache-2.0];
  - https://huggingface.co/google/owlv2-base-patch16-ensemble [apache-2.0];
  - https://huggingface.co/microsoft/Florence-2-base [mit].
- Detectors:
  - https://github.com/IDEA-Research/GroundingDINO [Apache-2.0 code];
  - https://github.com/lyuwenyu/RT-DETR ; https://github.com/Peterande/D-FINE ;
  - https://github.com/roboflow/rf-detr [Apache-2.0; some weights PML 1.0];
  - https://github.com/ultralytics/ultralytics [AGPL-3.0].
- Depth:
  - https://github.com/DepthAnything/Depth-Anything-V2 [Small Apache-2.0; the others CC BY-NC 4.0];
  - https://github.com/ByteDance-Seed/Depth-Anything-3 ;
  - https://github.com/apple/ml-depth-pro [apple-amlr, research only];
  - https://github.com/microsoft/MoGe [MIT];
  - https://github.com/YvanYin/Metric3D [BSD-2 code];
  - https://huggingface.co/prs-eth/marigold-depth-v1-1 [OpenRAIL++-M];
  - https://github.com/lpiccinelli-eth/UniDepth [CC BY-NC 4.0].
- Segmentation architectures:
  - https://github.com/facebookresearch/Mask2Former [MIT for the majority];
  - https://github.com/SHI-Labs/OneFormer [MIT];
  - NVlabs SegFormer licence [non-commercial: research or evaluation only];
  - https://github.com/tue-mps/eomt [MIT].
- Street-scene and facade datasets:
  - https://www.cityscapes-dataset.com/license/ ;
  - https://ade20k.csail.mit.edu/terms/ ;
  - https://cmp.felk.cvut.cz/~tylecr1/facade/ [CC BY-SA];
  - https://www.ipb.uni-bonn.de/projects/etrims_db/ [research use];
  - Mapillary Vistas page (title only; UNVERIFIED).
- Sidewalks and ramps: https://github.com/VIDA-NYU/tile2net [BSD-3; weights unstated];
  https://arxiv.org/abs/2508.09415 (RampNet).
- Trees and canopy:
  - https://github.com/weecology/DeepForest and https://huggingface.co/weecology/deepforest-tree [MIT];
  - https://github.com/PatBall1/detectree2 [MIT code];
  - https://github.com/facebookresearch/HighResCanopyHeight [Apache-2.0].
- Geospatial foundation models:
  - https://huggingface.co/ibm-nasa-geospatial/Prithvi-EO-2.0-300M ;
  - https://huggingface.co/made-with-clay/Clay ;
  - https://github.com/allenai/satlas [weights ODC-BY];
  - https://github.com/zhu-xlab/SSL4EO-S12 [CC BY 4.0];
  - https://github.com/zhu-xlab/DOFA ; https://github.com/nasaharvest/galileo ; https://github.com/gastruc/AnySat .
- Footprints, land cover and label datasets:
  - https://github.com/microsoft/GlobalMLBuildingFootprints [CDLA-Permissive-2.0];
  - https://sites.research.google/open-buildings/ [CC BY 4.0 or ODbL];
  - https://spacenet.ai/datasets/ [per dataset];
  - https://lila.science/datasets/chesapeakelandcover ;
  - https://ignf.github.io/FLAIR/ [Etalab 2.0];
  - https://github.com/Junjue-Wang/LoveDA [CC BY-NC-SA 4.0, academic only];
  - DrivenData Open Cities AI rules [no redistribution];
  - https://github.com/opengeos/segment-geospatial [MIT].
