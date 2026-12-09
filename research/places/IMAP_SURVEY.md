# RESEARCH REPORT: Maryland iMAP for generation (Fells Point box)

- Task: IMAP-1   Workstream: places / data sources   Author model: claude-opus-5-5   Date: 2026-12-09
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION
- Box: x 362330..362830, y 4349100..4349850, EPSG:6347. Converted with `compiler/real/geodesy.py`
  (us-utm18 profile) to about lon -76.5963..-76.5904, lat 39.2803..39.2872.
- Licence readings are a research agent's reading of published text, not legal advice.
- Private data:
  - Per-building rows and all downloads stay under `<data>`.
  - A private exclusion list, kept under `<data>`, removed 12 buildings before anything was counted.
  - This file holds aggregates only: no addresses, account numbers or names.
- Companion files:
  - [LICENCES_BALTIMORE.md](LICENCES_BALTIMORE.md) section 2 (earlier licence reading; extended here in 5.1).
  - [DATA_SOURCES.md](DATA_SOURCES.md).
  - Measurement script `tools/eval/imap1_cama.py`; result `<data>/derived/imap1_2026-12-09/cama_eval.json`.
  - Checkpoint `handoffs/IMAP-1-1.md`; final `handoffs/IMAP-1-final.md`.

## 1. Executive summary
1. **Most useful iMAP content: the SDAT/CAMA building records.** They give:
   - storeys for 747 of 1,167 released buildings (64 %);
   - a construction class for 729;
   - a commercial-use flag;
   - a basement flag for 488;
   - a half-storey flag (attic or dormer) for 97.

   Against OSM `building:levels` (n = 130), CAMA storeys agree 0.785. The geometry-only prior agrees 0.615 on the
   same buildings (LOCAL-MEASURED). Today `place_evidence.py` reads only `BLDG_STORY` (262 buildings). Parsing the
   style text would triple storey coverage at a similar agreement rate (0.77 versus 0.80).
2. **Against the photo facts read by eye, the samples are too small to rank anything:**
   - floors 8 of 13 (equal to the geometry prior on the same 13);
   - wall family 10 of 10 (photo baseline 0.95);
   - shop 9 of 10 (baseline 0.955).
3. **Year built adds nothing.** It is the same SDAT field the open Baltimore Real Property layer already supplies
   (0.992 identical). 34 % of buildings carry the decade 1920 (HYPOTHESIS: a default value).
4. **CAMA has no roof, colour or style field.** Roof type can only be hinted at: "2.5 Story" implies an attic or
   dormer roof.
5. **Licence:**
   - PUBLISHED: the item licence allows free distribution and requires that derived data acknowledge the State of
     Maryland.
   - Commercial use is not expressly addressed.
   - Maryland law states an open-data policy but grants no licence.
   - Under the project's current rule, CAMA/parcel facts stay **PRIVATE**. Section 5.1 gives the evidence the user
     needs to decide whether to promote them to OPEN with attribution.
6. **Imagery (addenda):**
   - 2025 three-inch leaf-off orthophotos cover the whole box: flown 2025-03-10 around 12:31 local time, sun 45.7
     degrees high, 5 bands.
   - They are public through the image service without an account. The box at full resolution is about 12 MB of JPEG
     (ESTIMATE); the held 2026-12-08 tiles already reach y 4349680, so the missing north strip is about 4 MB.
   - No public obliques exist; obliques are a licensed buy-up.
   - **New licence conflict found:** the vendor metadata shipped with the 2023 three-inch and six-inch download tiles
     says "should not be re-distributed" and "cannot be used without express consent". The two 2023 tiles fetched
     here are quarantined, unused.
7. Under the image-data policy, imagery is a measurement source only. Section 4.3 proposes how roof, street and
   vegetation measurements select entries of the shared material library.

## 2. Requirements and problem IDs
- Directives:
  - `requirements/USER_DIRECTIVE_2026-12-08_places.md`: local data, Fells Point.
  - `requirements/USER_DIRECTIVE_2026-12-09_decisions.md`:
    - item 1, photo facts may be OPEN;
    - limit: Maryland parcel points stay PRIVATE;
    - image data policy: imagery measures and selects library entries, never ships.
- Interfaces: observation facts of kind `o3e-facade-observations@1` (DESIGN.md 15.1, 20, 20.1):
  - facts change plan parameters only;
  - one licence class per fact (`fact_class`): the most restrictive of the fact's class, its licence text and its
    cited sources;
  - `--facade-observations-open-only` drops PRIVATE facts.
- Generator parameters in reach (DESIGN.md 15.x, `facade.py`):
  - `floors`, which `fit_floors` accepts only when 2.6-4.2 m storeys fit the eave;
  - `wall.material` (brick, render, concrete, painted, glass);
  - `construction_year` (family by year);
  - `shop`;
  - `houses` and `group`;
  - style key `lower_ground`;
  - rowhouse steps and stoop.

## 3. Existing research and implementations
- Inside the project:
  - LIDAR-1 / PLACE-1 survey and licence notes ([DATA_SOURCES.md](DATA_SOURCES.md),
    [LICENCES_BALTIMORE.md](LICENCES_BALTIMORE.md)).
  - FELLS-1 `place_evidence.py`, which already writes PRIVATE `wall` facts (from DESCCNST) and `floors` facts (from
    BLDG_STORY).
  - FELLS-3/4 photo facts.
  - AUTO-1 geometry prior: 0.64-0.75 floors exact.
- Outside: MdProperty View user guide (attribute definitions). It is cited by the layer description, which points
  to planning.maryland.gov; not read in this task.

### 3.1 Inventory: what MD iMAP offers, per layer (box counts from `returnCountOnly` queries, 2026-12-09)
Every count is LOCAL-MEASURED from the service. Terms: unless noted, the standard MD iMAP "Access and Use
Constraints" statement (section 5.1). Services were read at:
- `https://mdgeodata.md.gov/imap/rest/services` (24 folders);
- `.../imagery/rest/services` (8);
- `.../lidar/rest/services` (28).

**Buildings and property**

| Layer (service/layer) | In box | Vintage | Attributes of use | Size for box | Value |
|---|---|---|---|---|---|
| CAMA Detailed Building Characteristics (`MD_ComputerAssistedMassAppraisal/0`) | 1,326 points | CAMADATE 2026AUG | building type, style text (storeys, basement, end/centre unit), commercial class (masonry / wood frame), year built, enclosed area | about 0.8 MB | **high** (held) |
| CAMA Building Subarea (`/3`) | 2,589 | 2026AUG | subarea kind with storeys ("STRY 3 Story ..."), porch, deck, built-in garage, area, perimeter | about 1.2 MB | medium (held) |
| CAMA Core (`/1`) | 1,297 | 2026AUG | number of buildings, rooms, use | 0.4 MB (south held) | low |
| CAMA Land (`/2`) | 1,332 | 2026AUG | land items | small | none |
| Parcel Points (`MD_PropertyData/0`) | 1,256 | MDPVDATE 2026APR, SDAT 2026AUG | BLDG_STORY, DESCCNST, DESCSTYL, DESCBLDG, YEARBLT, use, zoning, historic-influence flag. Owner, address and value fields exist: do not request them | about 0.9 MB without those fields | high (held) |
| Parcel Boundaries (`MD_ParcelBoundaries/0`) | 1,106 polygons | 2026 | lot polygons; carries owner and address fields | about 1-2 MB (ESTIMATE) | low: the city's open Real Property layer already gives lots |
| Property Sales (`MD_PropertySales/0`) | 101 | | sale records | | **none; never fetch** (personal data) |
| Building Footprints (`MD_BuildingFootprints/0`) | 71 | ML footprints (Microsoft, ODbL per upstream) | geometry only | 37 KB | low (OSM is better) |
| BEPS Covered Buildings (`MD_BEPSCoveredBuildings/0`) | 16 | 2026-03-03 | large-building outlines (>= 35,000 sq ft) | small | low |
| Inventory of Historic Properties (`MD_InventoryHistoricProperties/0`) | 81 polygons | | MIHP number, class, name, form PDF link | 77 KB (held) | medium: heritage flag; forms hold materials and dates (form-text rights unclear, Q6) |
| National Register (`MD_NationalRegisterHistoricPlaces/0`) | 4 | | NR name, listing date, nomination PDF link | 5 KB (fetched) | low-medium |
| MHT Preservation Easements (`MD_MHTPreservationEasements/0`) | 12 | | easement outlines | 5 KB (fetched) | low |

**Land, water and environment**

| Layer | In box | Vintage | Attributes of use | Size for box | Value |
|---|---|---|---|---|---|
| High Resolution Land Cover (`MD_HighResolutionLandCover`) | raster, 1 m | 2013-14 | classes incl. impervious, tree canopy, structures (Chesapeake Conservancy, accuracy 90 % stated) | raster export | low: older than the 2024 lidar. The newer CBP LULC 2022 edition (2017/18, USGS data release https://doi.org/10.5066/P981GV1L) states no use restriction, only a warranty disclaimer |
| Land Use (`MD_LandUse`) | 122 polygons (labels layer) | parcels plus CAMA 2020 | land-use class | query failed (HTTP 500) | low |
| Land Use Land Cover 2010 | 9 | 2010 | | | none |
| Canopy Cover / Height / Biomass (`Biota`) | raster, 30 m | 2011-13 | | | none at this scale |
| Forested buffers | 2 | | | | none |
| Shoreline Inventory (`MD_ShorelineInventory` 0, 1, 2, 6, 7) | 1-8 per layer | GPS survey | stabilization structure type (bulkhead, riprap), bank height and erosion, bank cover, access structures | 28 KB (fetched) | **medium** for waterfront edges |
| Waterbodies, rivers | 1-2 | | | | none (city water layer held) |
| Bathymetry contours (`MD_Bathymetry/0`) | 5 lines | | depth contours | 14 KB (fetched) | low (harbour bed) |
| FEMA floodplain (`MD_Floodplain/1`), storm surge, LiMWA | 14 / 4 / 0 | | flood zones | | none for appearance |
| Protected lands | 2 | | | | none |

**Transport**

| Layer | In box | Attributes of use | Size for box | Value |
|---|---|---|---|---|
| Road centerlines, local (`MD_RoadCenterlines/3`), comprehensive | 34 | route ids, names, direction | 30 KB (south held) | low (OSM and city centrelines held) |
| AADT lines (`MD_AnnualAverageDailyTraffic/1`) | 10 | `NUM_LANES`, AADT, functional system | 40 KB (fetched) | medium: lane counts and traffic density for AI traffic |
| HPMS functional class and others (`MD_HighwayPerformanceMonitoringSystem`) | 25-26 | functional class, access control, maintenance responsibility | 37 KB (fetched) | low-medium |
| MTA bus stops (`MD_Transit/9`) | 3 | `Shelter` flag, routes | 1 KB (fetched) | medium: furniture (shelter, sign) |
| Charm City Circulator stops (`MD_LocalTransit/12`) | 2 | | 0.4 KB (fetched) | low-medium |
| Traffic cameras | 0 | | | none |

Not found in the iMAP REST catalogue:
- street trees;
- sidewalks and curbs (planimetrics are a local buy-up only, PUBLISHED on the orthoimagery page);
- address points as a layer (not needed, privacy-sensitive);
- zoning polygons (only the parcel field `ZONING`).

**Elevation and lidar**

| Item | Coverage of box | Vintage | Size | Value |
|---|---|---|---|---|
| Statewide DEM service (`MD_statewide_dem_m`, 0.3048 m) | yes | mosaic of "the most current LiDAR available"; Last Updated May 2025 (PUBLISHED) | export | none over the held 2024 USGS tile |
| Baltimore City DEM services | yes | from the 2014-15 Sandy supplemental lidar (service text, PUBLISHED) | | none |
| Available acquisitions for the city | 2008 (1 m DEM, 15.6 cm vertical) and 2015 (0.7 m nominal point spacing) | | | none |
| LAZ download block BLK_33 | yes | 2015 | 5 GB (PUBLISHED in the downloads layer) | none: older and sparser than the held 2024 tile |
| City DEM downloads | yes | 2008, 2015 | 775 MB, 309 MB | none |

## 4. Candidate approaches
### 4.1 CAMA records as observation facts (A)
Join parcel points inside a released footprint to CAMA building and subarea records by account id. Majority rule as
in `place_evidence.py`: >= 60 % of points agree. Facts:

| CAMA field | Generator parameter | Rule |
|---|---|---|
| storeys (BLDG_STORY, else "N Story" in style text, else STRY subarea) | `floors` | whole storeys = floor(N); a .5 storey is an attic/dormer storey, not a wall storey (14 of 17 OSM counts agree with the floor) |
| ".5 Story" | roof hint | gable/dormer roof candidate (no roof fact exists today; proposal for the adapter owner) |
| "With Basement" | `lower_ground` / stoop steps | raised ground floor with steps (HYPOTHESIS; not validated) |
| DESCCNST (Brick, Stucco, Concrete, Frame/Siding, half brick) and, for commercial records, BL_DSCCLSS (Masonry / Wood Frame) | `wall.material` class | brick -> brick; Stucco -> render; Concrete/Block -> concrete; Frame/Siding -> **no library entry yet** (clapboard/siding needed); Masonry -> class only (brick, render or stone; the family chooses) |
| use (retail, restaurant, bar, mixed residential/retail) | `shop` | true when any point of the footprint says so |
| Townhouse centre/end unit | party-wall sides, `houses`/`group` | end unit = exposed side wall (HYPOTHESIS) |
| YEARBLT | `construction_year` | **no gain**: already OPEN from the city layer (same SDAT value) |

### 4.2 Geometry-only and OSM alternatives (B)
- Floors from the released eave height through `fit_floors` (the AUTO-1 geometry prior).
- OSM `building:levels` (175 of 1,167 buildings here).

### 4.3 Imagery as a measurement source (C; image-data policy of 2026-12-09)
**What each imagery set covering the box is:**

| Set | Access | Resolution, bands | Vintage, season | Box coverage | Terms seen |
|---|---|---|---|---|---|
| Three Inch image service `ThreeInch/MD_ThreeInchImagery/ImageServer` | public REST `exportImage`, no account (used 2026-12-08, LOCAL-MEASURED) | 0.0762 m, 5 bands (service JSON). The 2025 project page lists 4-band TIFF/JP2 and 5-band MrSID (PUBLISHED) | Baltimore City part flown 2025-03-10, about 12:31 local. As-flown photo centres in the box: sun elevation 45.7 degrees, azimuth 164 degrees, GSD 0.077 m (PUBLISHED, `Imagery/MD_AsFlownPhotoCenters/0`). Leaf-off (DEDUCED from the March date; the six-inch programme is "six-inch leaf-off", PUBLISHED) | whole box; held: x 362310..362910, y 4349080..4349680 (EPSG:26918) as 25 RGB JPEG tiles at 0.08 m, 11.8 MB | item licenseInfo: the standard statement (PUBLISHED, item `696f34fa05784ac6b1db6238c2c82425`); credit "MD iMAP, DoIT" |
| 2025 three-inch download tiles (MrSID Gen4, 2 tiles, 18 MB each) | public download | 0.0762 m | 2025 | whole box | no metadata link in the downloads layer; MrSID needs a decoder the env lacks |
| 2023 three-inch download tiles (JP2, 2 tiles) | public download | 0.0762 m | 2023-02-24 to 04-02, leaf-off (vendor metadata, PUBLISHED) | whole box | **vendor metadata restrictive** (5.1). Fetched, quarantined |
| Six Inch image service and per-period map services (2010-11 to 2023-25) | public REST | 0.152 m | Baltimore City sets in 2014, 2017, 2020, 2023, 2025 (downloads layer, PUBLISHED) | whole box | item licence as above. 2023 vendor metadata restrictive |
| NAIP (`NAIP/MD_NAIPImagery` 2023; 2021 and older years) | public REST | 0.3 m (2023), 0.6 m (2021), 3 bands in these services | growing season, leaf-on (PUBLISHED: "during the agricultural growing seasons") | whole box | NAIP is USDA. data.gov lists US public domain (search excerpt, LICENCES 2); the MD service shows no copyright text |
| Oblique imagery | **not public** | | | | "Licensed oblique imagery at various resolution levels can also be purchased" by local jurisdictions (PUBLISHED, orthoimagery page) |
| DOQs, historical maps, storm imagery | public | 1 m (DOQ, 1980s-1998) | | yes | no value now |

**What each can measure, never shipped as texture:**
- **2025 three-inch (primary):**
  - roof colour and material class per roof plane (membrane/bitumen, metal, slate/shingle, green roof);
  - street and sidewalk surface class (asphalt, concrete, brick, granite setts) and markings;
  - kerb and pavement edges for geometry checks against the city edge-of-pavement layer;
  - roof furniture (HVAC boxes, skylights) and roof-deck presence;
  - vegetation mask from the near-infrared band (NDVI), where the fifth band is near-infrared (the 4-band
    deliverables are RGB plus NIR per the 2025 page; band order of the service not checked);
  - shadow mask from the known sun position plus the lidar surface model. Shadows can also check building heights:
    shadow length = h / tan(45.7 degrees) (DEDUCED).
- **Second date (six-inch 2020 or 2017, or 2023 if cleared):** a different sun and season.
  - Medians across dates for shadow-free roof and street colour.
  - Change detection (new roofs, repaving).
- **NAIP leaf-on:** tree crowns in leaf; compare with the leaf-off three-inch to separate deciduous canopy from
  ground cover.

**What it adds over the held 2026-12-08 ortho:**
- the north strip of the box, y 4349680..4349850 (not held);
- the NIR band (the held tiles are RGB only, `bandIds=0,1,2` in their manifest);
- a second date;
- the flight's sun geometry;
- otherwise the same imagery.

Size for the whole box at 7.62 cm:
- 6,562 x 9,843 px = 64.6 MP;
- JPEG q92, RGB: about 12 MB, scaled from the held 25 tiles (11.8 MB for 0.36 km2) (ESTIMATE);
- 4-band lossless: about 200-260 MB (ESTIMATE, 4 bytes per pixel).

**Proposed mapping from a measurement to library materials (one mechanism, mirrors `facade.nearest_wall`):**
1. **Sample.** For each surface (roof plane from lidar shapes, road or sidewalk polygon from the street spec), take
   pixels that are:
   - inside the surface shrunk by 0.3 m;
   - sunlit (not in the cast-shadow mask from sun azimuth/elevation and the DSM);
   - not vegetation (NDVI below a threshold);
   - not occluded by a higher surface (DSM test).

   Abstain below 200 pixels.
2. **Normalise.**
   - Linear RGB.
   - Divide by a per-image gain set on reference surfaces of known class (fresh asphalt and concrete in the same
     image). Gives an albedo estimate, labelled ESTIMATE.
   - Record the gain and its residual.
3. **Classify the material class.**
   - Rule or small classifier on CIELAB, texture statistics (local variance, periodicity for setts, slate, standing
     seams) and NIR.
   - Classes come from the library's own class list.
   - Abstain if the top two classes are within a margin.
4. **Select the library entry.**
   - Nearest entry in CIELAB (CIEDE2000) within the class.
   - Optional bounded tint (for example at most 6 Delta E) so a shared texture is tuned, not replaced.
   - Abstain if the nearest Delta E exceeds a bar fixed before scoring.
5. **Record a fact.**
   - Fields: `{material_class, albedo_rgb, library_entry, delta_e, n_px, date, source ids (image service,
     tile), label MEASURED-AUTO, licence_class}`.
   - The fact is a compact observation; the release keeps no pixels (image-data policy).
   - Licence class follows 5.1.
6. **Acceptance (set before scoring):**
   - Roof class accuracy >= 0.85 and street-surface class accuracy >= 0.9, on >= 60 hand-labelled surfaces (half
     held out).
   - Colour: median CIEDE2000 between the selected entry and a hand-picked reference <= 8.
   - Measured on both dates; agreement between dates >= 0.85 where neither is shadowed.

Conflict to note: DEMO-6 (`compiler/adapters/beamng/ortho.py`) drapes the ortho on ground and roofs as texture. Under
the new policy that path is at most a local, private demo, and needs the user's say-so (DEDUCED).

## 5. Comparative evaluation
### 5.1 Licence and terms (settled as far as published text allows)
- **Item licence, all iMAP items read.** PUBLISHED, also in the MD iMAP Data Submission Policy v3.0 (March 2025),
  <https://maryland.maps.arcgis.com/sharing/rest/content/items/0dee2b9e0f1c496b8520bf463786a7ca/data>, as the
  mandatory "Use Limitation":
  > "The Spatial Data, and the information therein, (collectively the "Data") is provided "as is" without warranty of
  > any kind ... The Data can be freely distributed as long as the metadata entry is not modified or deleted. Any
  > data derived from the Data must acknowledge the State of Maryland in the metadata."

  The same policy: "'MD iMAP' should be included under credits for all submissions." Layer credits read here:
  - CAMA "MD iMAP, SDAT, MDP";
  - historic "MD iMAP, MDP, MHT";
  - imagery "MD iMAP, DoIT";
  - footprints "MD iMAP, DoIT, Microsoft".
- **State law.** PUBLISHED, 2025 Statute Web, <https://mgaleg.maryland.gov/2025RS/Statute_Web/gsg/10-1502.pdf>:
  > "It is the policy of the State that open data be machine readable and released to the public in ways that make
  > the data easy to find, accessible, and usable, including through the use of open data portals."

  Further provisions:
  - 10-1501(i): "open data" is data a State entity "is permitted, required, or able to make available to the
    public", consistent with "requirements or rights associated with the data".
  - 10-1504(a)(5): the Council is to establish "a plan for providing all open data to the public at no cost".
  - 10-902 and the repeal of 10-905 (2015 SB 94; LICENCES 2.1): GIS products "should not be unreasonably withheld
    from private commercial users".

  None of these texts grants a copyright licence or sets reuse terms (DEDUCED).
- **SDAT website usage statement.** PUBLISHED, <https://dat.maryland.gov/about/Pages/Website-Usage-Statements.aspx>:
  - real property data: "With some limited exceptions, the Department is required by law to provide this data to
    anyone that requests it";
  - "This information is used for a wide variety of government and commercial purposes";
  - the same page forbids "data mining, robots, screen scraping" of that site (this project uses the iMAP services,
    not the SDAT site).
- **Secondary, not independent.** The OSM wiki Contributors page reads SB 94 as "All Maryland state GIS data is
  specifically exempted from having any license under state law"
  (<https://wiki.openstreetmap.org/wiki/Contributors>, Maryland State Government). SB 94 repealed the contract
  requirement; the text read does not say that data carry no licence. Treated as an opinion.
- **Imagery vendor metadata.** PUBLISHED, files fetched 2026-12-09 from downloads.mdgeodata.md.gov:
  `2023_MD_WS_3in_Ortho.xml` and `2023_MD_WS_Resampled_6in_Ortho.xml`, contact organisation Sanborn Map Co.:
  > accconst: "This data may be used by the requested party for stated purposes and should not be re-distributed."
  > useconst: "This data is meant for use by requested parties. This data cannot be used without express consent."

  This contradicts the item licence on the same imagery. No metadata file was found for the 2025 tiles, so whether
  they carry the same vendor text is a HYPOTHESIS.
- **Verdict:**

  | Data | Private use | Redistribute derived facts | Commercial |
  |---|---|---|---|
  | CAMA, parcel, historic, shoreline, transit | yes | yes, acknowledging the State in metadata | not expressly granted; no restriction stated (DEDUCED permitted) |
  | Imagery-derived facts | yes for measurement (item licence) | conflict: item licence yes, vendor metadata no | unclear |

  Class under the current rule:
  - CAMA/parcel facts are **PRIVATE**: the coordinator reading of 2026-12-09 keeps Maryland parcel points PRIVATE.
  - Imagery-derived facts: **PRIVATE** until Q5 is answered.
- **For the user:** the evidence supports reclassifying CAMA-derived facts as OPEN with an attribution record, if the
  user accepts "no restriction stated" for commercial use. That record must cite the file source with the licence
  text above, as `fact_class` requires (DESIGN.md 20.1), and carry "State of Maryland (MD iMAP, SDAT)" in
  credits. This is the user's decision, not taken here.
- **Q5 (draft, not sent) gains two parts:**
  - "The vendor FGDC metadata delivered with the 2023 three- and six-inch tiles restricts redistribution and use
    without consent. Which governs: the item licence or the file metadata?"
  - "Do facts derived from the imagery (colour and material classes per surface) count as 'data derived from the
    Data' under the item licence?"

### 5.2 Measurement (LOCAL-MEASURED)
Setup:
- Data: PLACE-3 release `fb6b5cc0...` (1,179 buildings) minus the 12 privately excluded = 1,167 buildings.
- Parcel data: held south pull plus the north strip fetched here.
- Truth sources:
  - FELLS-3/4 photo facts read by eye (Mapillary facts only; the merged file's `md_parcels` facts are never truth);
  - OSM `building:levels`;
  - released eave height from FELLS-4 `geom.json`.

| Quantity | Result |
|---|---|
| Buildings with >= 1 parcel point (parking-space records ignored) | 769 of 1,167 (65.9 %) |
| Storeys known | 747 (BLDG_STORY 262, style text 485); 97 have a half storey |
| Material class known | 729: brick 387, masonry (commercial class) 235, frame 97, mixed 20, render 8, concrete 2 |
| Basement known | 488 (with basement 191) |
| Commercial use | 23.3 % of buildings with points |
| CAMA storeys vs OSM levels (whole storeys) | **0.785** (102/130); by source: BLDG_STORY 53/66, style text 49/64 |
| Geometry prior vs OSM levels, same 130 | 0.615 (80/130) |
| "CAMA if `fit_floors` accepts, else geometry" vs OSM | 0.638 (83/130): worse than CAMA alone, so the eave fit rejects good counts |
| `fit_floors` accepts the CAMA count | 0.684 (511/747) |
| CAMA vs geometry prior | 0.656 (490/747) |
| Released eave height by CAMA storeys, median (p10-p90) | 2 storeys: 8.04 m (6.52-9.43), n 315; 3 storeys: 9.72 m (8.52-12.19), n 367; 4 storeys: 13.38 m (11.80-15.34), n 15 |
| CAMA floors vs photo floors | 8/13 exact, 13/13 within one; geometry prior 8/13 on the same 13 (18/27 on all photo buildings); OSM 12/12 where present |
| Half storey vs OSM | 2.5 storeys -> OSM 2 in 14 of 17 |
| Wall: CAMA class vs photo material | brick family 10/10 (9 masonry -> brick, 1 masonry -> painted brick, 1 mixed -> brick). Exact 0/10 because CAMA classes are construction, not finish. Photo set is 19 of 20 brick: no discrimination shown |
| Shop: CAMA vs photo | 9/10; photo majority baseline 0.955; CAMA reaches only 10 of 22 photo-shop buildings |
| Year: CAMA vs Baltimore Real Property (OPEN) | 0.992 (745/751): same SDAT origin, not independent (AGENTS.md rule 4) |
| Year distribution | 259 of 751 in the 1920s (34 %; HYPOTHESIS: a default year) |

Interpretation:
- Storeys are the measurable gain: higher agreement than the geometry prior on 130 OSM-tagged buildings, and
  coverage 4.3 times OSM's (DEDUCED).
- OSM levels may themselves have been copied from SDAT in places. Insufficient evidence, so the 0.785 is an
  agreement rate, not an accuracy.
- Material: CAMA gives a construction class. It can identify the 97 frame buildings, which the rowhouse style
  currently draws as brick. It cannot give colour or finish.

## 6. Failure modes and limitations
- Points to footprints:
  - Condominiums put many points on one footprint.
  - Parcel points can fall outside a footprint: 398 buildings have no point.
  - Multi-building lots share one record; CAMA building number is not linked to a footprint.
- CAMA style text is truncated at 45 characters (for example "With Bas"); the parse is tolerant of this.
- "1920" and other default values; year is not used.
- Truth sets are small: photo floors n = 13 with CAMA, wall n = 10, shop n = 10. No bar can be scored on them.
- The eave heights come from the release, which may carry its own errors. The 0.684 acceptance mixes CAMA errors and
  release errors.
- Imagery: the vendor metadata conflict (5.1); MrSID tiles cannot be decoded in the env; the NIR band order of the
  service is not verified.
- Downloads: the land-use labels query failed (HTTP 500). The first extras fetch stopped there; its manifest was
  written afterwards from the files on disk (noted in that manifest).

## 7. Cross-system dependencies
- `tools/beamng/place_evidence.py` (FELLS-1 owner): the CAMA fields above would extend its `md_parcels` block. It
  already exists and stays PRIVATE.
- `facade.py`:
  - no library entry for frame/clapboard walls;
  - no roof fact;
  - `lower_ground` is a style key, not a per-building fact. Proposals for the adapter owner.
- DEMO-6 ortho drape conflicts with the image-data policy (4.3).
- Licence workstream: Q5 extended (5.1); the user's class decision for CAMA facts.
- FELLS-5 waterfront: shoreline inventory (bulkhead/riprap, bank height) is now held.
- Furniture: transit stops with a shelter flag are now held.

## 8. Recommended experiments and acceptance criteria (set before running)
- **E1, storeys:**
  - Method: emit `floors` from CAMA (BLDG_STORY, then style, then subarea; floor of N).
  - Bar: exact >= 0.8 on >= 30 buildings with floors read from photos by eye, read blind to CAMA. Also must beat
    the geometry prior on the same buildings by >= 0.1.
  - Today: 13 buildings, 0.62.
- **E2, basement / raised ground floor:**
  - Bar: photo-read "steps up to the door" agrees with the CAMA basement flag >= 0.85 on >= 30 rowhouses.
- **E3, frame walls:**
  - Bar: of CAMA "frame" buildings, >= 0.8 show siding or clapboard in photos (n >= 20). Only then add a library
    entry.
- **E4, imagery material classes:** bars in 4.3 step 6, on the 2025 three-inch set only, until Q5 is answered.
- **E5, shoreline:** bulkhead versus riprap from the inventory matches photos and imagery on >= 80 % of edge
  length.

## 9. Recommendations supported by evidence (ranked by value over effort)
1. **CAMA storeys via the style text** (A; 5.2: 0.785 versus 0.615 against OSM; coverage 262 -> 747). Small change
   in `place_evidence.py`. PRIVATE class until the user decides. Validate with E1 before trusting over OSM.
2. **CAMA commercial-use flag as a `shop` prior**, and **construction class** (masonry, brick, frame) as the wall
   material class. Colour stays from the family or from photos.
3. **2025 three-inch north strip and the NIR band for the whole box**, for measurement only (4.3): about 4 MB RGB
   for the strip, 200-260 MB for the whole box with 4 bands.
   Public and no-account. Licence for measurement: item licence. Fetch after the coordinator approves; recheck
   vendor metadata for 2025 first.
4. **Shoreline inventory** for waterfront edge type, and **transit stops** for shelters (fetched, small).
5. **Historic inventory / National Register** as a heritage flag and form links. Form text rights are unclear (Q6):
   facts only.
6. Do not use: MD iMAP lidar and DEMs (older than the held 2024 tile), 30 m canopy, ML footprints, land use 2010,
   property sales, parcel owner and value fields.
7. Year built: **no gain** over the OPEN city layer.

Staged plan:
- **S0:**
  - User decides the class of CAMA facts (5.1);
  - coordinator decides on Q5 (now including the vendor-metadata conflict);
  - coordinator decides whether to keep or delete the quarantined 2023 tiles.
- **S1:** extend `place_evidence.py` with the 4.1 rules (tests with deliberately invalid fixtures: truncated style
  text, mixed points, parking records).
- **S2:** E1-E3 with new blind photo reads (Panoramax 2026 or Mapillary).
- **S3:** imagery measurement prototype (E4) feeding library selection, no pixels kept.
- **S4:** generalise. SDAT CAMA is statewide in Maryland (PUBLISHED, layer description: "obtained from the State
  Department of Assessments and Taxation for all jurisdictions on a yearly basis"). Other states need their own
  assessor data and terms.

## 10. Unresolved questions
- Commercial use of MD iMAP data and derived facts; item licence versus vendor metadata on imagery (Q5).
- Whether the 2025 three-inch deliverables carry the same vendor metadata.
- Whether OSM levels in this box were copied from SDAT (independence of the 0.785).
- Band order and NIR content of the three-inch service's 5 bands.
- Whether `1920` is an SDAT default year.
- Rights in MIHP form text and photos (Q6).

## 11. Primary-source references (accessed 2026-12-09)
- MD iMAP REST directories:
  - <https://mdgeodata.md.gov/imap/rest/services>
  - <https://mdgeodata.md.gov/imagery/rest/services>
  - <https://mdgeodata.md.gov/lidar/rest/services>

  Per-layer JSON and counts are in `<data>/raw/mdimap_more_2026-12-09/*/manifest.json` and in the scratch survey
  (not kept).
- Hub pages (item data read through the ArcGIS sharing API; site item `b952d6018c9d4c57ab0aca6a0482c8f1`):
  - <https://imap.maryland.gov/pages/imagery-overview> (item `d9f1192242ef4bee894f48447fcb3bfa`): "six-inch
    leaf-off"; NAIP "one-meter leaf-on"; XWMS links.
  - `/pages/orthoimagery` (item `347d68e399d543ce8cb6e2faf472dff5`): inventory table; buy-up options including
    licensed obliques.
  - `/pages/imagery-2025-northern-tier-western-shore` (item `bd3271b2da7940ffa171526124e67e72`): 3-inch Baltimore
    City; acquisition February/March 2025; final delivery November 2025.
  - `/pages/policies-and-procedures` (item `93283a251bec48e783ed65828ac57c50`).
- MD iMAP Data Submission Policy v3.0, March 2025:
  <https://maryland.maps.arcgis.com/sharing/rest/content/items/0dee2b9e0f1c496b8520bf463786a7ca/data>.
- MD iMAP Data Management Plan (January 2015): <https://mdgeodata.md.gov/documents/MDiMAP_DataManagementPlan.pdf>.
- Maryland Code, State Government 10-1501, 10-1502, 10-1503, 10-1504:
  <https://mgaleg.maryland.gov/2025RS/Statute_Web/gsg/10-1501.pdf> (and -1502, -1503, -1504).
- SDAT Website Usage Statements: <https://dat.maryland.gov/about/Pages/Website-Usage-Statements.aspx>.
- Maryland.gov terms (acceptable use and linking only; no data reuse terms): <https://www.maryland.gov/terms-use>.
- Three Inch image service item: <https://www.arcgis.com/sharing/rest/content/items/696f34fa05784ac6b1db6238c2c82425?f=json>.
- Vendor metadata:
  - <https://downloads.mdgeodata.md.gov/Three%20Inch%20Imagery/2023%20Western%20Shore/Baltimore%20City/Metadata/2023_MD_WS_3in_Ortho.xml>
  - <https://downloads.mdgeodata.md.gov/Six%20Inch%20Imagery/2023%20Western%20Shore/Baltimore%20City/Metadata/2023_MD_WS_Resampled_6in_Ortho.xml>
- Chesapeake Bay LULC 2022 edition: <https://doi.org/10.5066/P981GV1L> (ScienceBase item
  `633302d8d34e900e86c61f81`, metadata use constraint: warranty disclaimer only).
- OSM wiki Contributors, Maryland State Government (secondary): <https://wiki.openstreetmap.org/wiki/Contributors>.
