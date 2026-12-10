# RESEARCH REPORT: Open data and techniques for accurate sidewalks, road markings, kerb ramps and pavement relief

- Task: GROUND-2   Workstream: places/ground   Author model: Claude Sonnet 5.5   Date: 2026-12-10
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION
- Method: web search plus page fetches on 2026-12-10 through a page-summarising tool (so quotes are "search excerpt / summary" quality and must be re-read on the page before going into a terms record). Nothing downloaded, no accounts. Not legal advice. Earlier survey (research/places/maps1/FINAL.md, docs/DATA_LICENSING.md, compiler/terms/registry.json, research/places/LICENCES_BALTIMORE.md) was reused, not redone.

## 1. Executive summary
- No single open source gives sidewalk polygons, markings, ramps and potholes. The best open stack for Fells Point is: OSM/Overture footway centrelines (ODbL, worldwide) for topology, the 2024 Baltimore City airborne lidar (CC0, 8 pts/m2, NVA 3.55 cm) for surface height, and a few city layers whose licence is NOT yet cleared (PUBLISHED that they exist; licence UNPROVEN).
- Baltimore City has sidewalk, pedestrian-ramp and pavement-message layers (Cyclomedia-derived, 2022-2025) but their published extent stops at about longitude -76.604; Fells Point (about -76.593) is just OUTSIDE it (DEDUCED from item extents). `sidewalk_slices` is city-wide but its licence is blank and it is not in the catalogue held earlier (ask the city, Q4).
- Worldwide, the only generalisable open geometry is OSM tags (sidewalk, footway=crossing, kerb, crossing:markings, tactile_paving, lanes) and Overture's copy of them, all ODbL. Mapillary detections are CC BY-SA with unresolved derived-data terms.
- Potholes and bumps: at 8 pts/m2 airborne lidar (about 35 cm spacing) cannot resolve potholes or cracks (DEDUCED from spacing). It gives a good smooth surface (crown, cross-fall, kerb steps of a few cm are marginal). Real defect-level relief needs mobile lidar or photogrammetry, which have no open Baltimore source. 311 pothole reports give location only, not shape.
- Practical answer for "bumps and potholes worldwide": procedural micro-relief driven by surface class and condition priors (CC0 ambientCG asphalt/damage sets), with open measured relief used only as validation. Say this honestly to the owner.
- Marking geometry is best generated procedurally from lane tags and crossing:markings against the road polygon, then decal-textured; no open worldwide marking-geometry dataset was found.

## 2. Requirements and problem IDs
Owner goal 2026-12-10 (sidewalk shape, markings, kerb ramps, bumps/potholes, no per-place hand work). Invariants: every shipped feature carries source + terms id (registry.json); ODbL-derived geometry blocks publication until the ODbL decision (ODBL-1, parked); measurement-only sources must not leak into redistributable output.

## 3. Existing research and implementations (per feature, with verdicts)
Class key: MEAS = usable as measurement/truth only; GEOM = geometry source. NC listed separately.

### (a) Sidewalks, crossings, kerbs
| Source | Provides | Coverage / resolution | Licence (as read) | Verdict |
|---|---|---|---|---|
| OSM tags sidewalk=*, footway=sidewalk/crossing, kerb=*, barrier=kerb, kerb:height, tactile_paving, crossing:markings (wiki pages read) | Centrelines and nodes; kerb=flush/lowered/raised/rolled (about 0, <=3, >3 cm); height in m | Worldwide, completeness very uneven; centreline only, width must be inferred | ODbL 1.0, attribution + share-alike on derived database (PUBLISHED, project record) | GEOM (topology, attributes). Publication blocked until ODBL-1 decision. |
| Overture transportation theme | footway segments with subclass sidewalk (4,398,799) and crosswalk (2,703,779) in the sampled release; LineString centreline; Parquet on S3/Azure, monthly | Worldwide; mostly OSM-derived | Theme "published under the ODbL" (docs.overturemaps.org transportation guide); TomTom-derived part unverified | Same as OSM; convenient format. No extra geometry detail beyond OSM. |
| Baltimore `Edge of Pavement` (held) | sidewalks and pavements polygons, last updated 2011 | City-wide | City Code 9-8 open licence, no restrictions (see LICENCES_BALTIMORE.md) | GEOM, already held; old, check against imagery. |
| Baltimore `Sidewalks_downtown` item (id d4a9a29d...) | "Sidewalk data as of 2025", modified 2026-03-04 | extent lon -76.6238 to -76.6039, lat 39.281 to 39.302 (PUBLISHED item metadata) = downtown, excludes Fells Point (DEDUCED) | licenseInfo null; not confirmed in portal catalogue | Insufficient evidence on licence. Ask the city. Out of area anyway. |
| Baltimore `sidewalk_slices` (id 574d977e...) | sidewalk slice data (widths per earlier LIDAR-1 notes) | city-wide extent | licenseInfo blank | Not cleared (existing open Q4). |
| Baltimore `Downtown Pedestrian Ramps_2022_2023`, `Downtown Pavement Messages_2022_2023` | Cyclomedia-derived ramp points and pavement-message (marking) features | downtown extent only, modified 2025-04-16 | licenseInfo null | Best-quality lead for ramps and markings, but wrong area and licence unproven; a template for what to ask the city to extend. |
| MDOT SHA OMOC Sidewalk service (Sidewalk, Crossing, Curb Cut, Obstruction events; published 2024-12-06) | Statewide linear events | Maryland; lines not polygons; 50,000-record query limit | licenseInfo empty; access "MDOT, MDOT SHA ..." | Insufficient evidence on licence; whether it covers Baltimore City streets is UNVERIFIED (state-road focus likely). State-collaboration effort still a pilot (PUBLISHED, MDOT page). |
| Other US municipal inventories (NYC Pedestrian Ramp Locations, Portland, Bend, Seattle, DC; hits on catalog.data.gov) | Ramp points, sidewalks | those cities only | each differs; not read | Not Baltimore; useful only as training/validation, per-city licence check. |
| Project Sidewalk | Crowd labels: curb ramp, missing curb ramp, obstacle, surface problem; CSV/GeoJSON/Shapefile/API | Selected cities; I found no Baltimore deployment | API docs: data dedicated to public domain, CC0 1.0 (search excerpt of project API pages); code MIT | If a deployment covers the area: MEAS and attribute source (point labels, not geometry). Not available for Baltimore (UNVERIFIED absence). |
| RampNet (arXiv 2508.09415) | 214,376 panoramas, 849,895 curb ramp labels; detector AP 0.9236 | NYC, Portland, Bend metadata origin | No licence stated on the page I read (only arXiv header CC BY 4.0, not tied to data) | Technique candidate (detect ramps in street imagery); dataset licence UNPROVEN; imagery inputs would still need rights. |
| OpenSidewalks schema, AccessMap, TDEI | Schema for pedestrian network (nodes, kerb ramps, crossings) layered on OSM-like data | Seattle, Washington State focus | Schema licence not found; AccessMap data repo archived, derived from municipal data | Use schema as vocabulary only (HYPOTHESIS: free to follow). No data source for Baltimore. |
| TILE2NET, APE dataset | Aerial-imagery segmentation to sidewalk/crosswalk polygons; APE ~2,700 km2, six cities | Pilots in NYC, DC, Boston, Cambridge | APE licence unconfirmed; TILE2NET is code | Technique: run on open NAIP/city orthos to get polygons anywhere (ESTIMATE: 0.6 m NAIP too coarse for thin crossings; MEASURE before trusting). |
| Microsoft/Meta/Overture ML sidewalk polygons | None found. "Insufficient evidence" that a nationwide open ML sidewalk dataset exists. | | | |

### (b) Lanes and markings
- OSM: lanes=*, turn:lanes, lane_markings, crossing:markings (lines, zebra, ladder, pictograms; colour key) (wiki read). Worldwide but sparse; ODbL.
- Overture: no lane or marking information in the transportation guide page read (PUBLISHED absence on that page; the roads guide not read).
- Mapillary: point features (42 classes incl. crosswalk-type items), traffic signs (1,500+), line features such as lane markings and curb cuts announced 2017 (blog). Needs 2-3 detections. Images CC BY-SA; derived-data conditions on the developer terms page not retrieved (403 on one page). Registry already records com.mapillary as class B facts-only. Verdict: MEAS or facts-only attributes; not a polygon source.
- Baltimore: pavement-messages layer above (downtown only, licence unproven). No state DOT marking inventory found.
- Aerial: markings are not resolved by 3DEP intensity at 2.8 gnd pts/m2 (LOCAL-MEASURED in LIDAR_USES, older collect); the 2024 collect at about 8 pts/m2 is HYPOTHESIS-better but not measured. Orthos at 7.5-15 cm (city) could resolve crossings; local buy-up status unknown.

### (c) Ramps, manholes, driveways
- Ramps: OSM kerb=lowered/flush nodes; MDOT Curb Cut events; downtown ramp layer; RampNet/Project Sidewalk-style detection. Driveways: OSM service=driveway ways, kerb=lowered nodes; no open driveway-apron polygons found. Manholes: no open Baltimore layer found (OSM manhole=* nodes exist, sparse; not read for coverage). Verdict: attributes only; geometry synthesised.

### (d) Surface relief
- USGS 3DEP, Maryland 4 County 2024 (includes Baltimore City), NOAA InPort item 79659 (page read): collected 2024-12-17 to 30; aggregate nominal pulse spacing 0.35 m (8 pts/m2); 0.5 m DEM; NVA 3.55 cm RMSEz; ASPRS Ed. 2 10 cm RMSEz class; horizontal 18.9 cm RMSEh class; CC0 1.0, access constraints none; USGS bulk GeoTIFF on AWS and NOAA viewer (PUBLISHED). Quality level not stated on that page. Verdict: GEOM for smooth road/sidewalk height and cross-section (supersedes older 2.8 pts/m2 figures in LIDAR_USES for this area, HYPOTHESIS until the point cloud is measured). Cannot show potholes (hole width 20-60 cm approx 1-2 samples; DEDUCED).
- General 3DEP QL2: 10 cm RMSEz, at least 2 pts/m2 (USGS QL table); QL2 check-point RMSEz 3.3 cm. Worldwide equivalent: national lidar (AHN4 CC0 already in use, others per country).
- Baltimore 311 pothole service requests: ArcGIS feature services for current and prior years (2025, 2026 daily) and many pothole web maps; request types TRM-Potholes (citizen) and TRM-Pickup Pothole (proactive) (storymap, search excerpt). Provides point and date only. Licence per portal ordinance probably open if catalogue-listed; not verified per layer. Verdict: MEAS (density prior; "this street has frequent potholes").
- RDD2022: 47,420 images, six countries, damage classes longitudinal/transverse/alligator cracks, potholes; licence conflicting across mirrors (CC BY-SA vs CC BY; official record not read). Verdict: training data for detection only; licence UNPROVEN.
- Crowd roughness / mobile-lidar open datasets: no open IRI or road-roughness dataset covering Baltimore found. Common mobile-lidar research sets are typically non-commercial (not verified here; HYPOTHESIS), so NC bucket: nothing confirmed.
- Photogrammetry from CC BY-SA imagery (Mapillary) could in principle give cm-scale relief on selected streets; SFM-1 earlier work is the place for that; terms for derived geometry are the blocker (share-alike).

### (e) Techniques and asset sets
- ambientCG: all assets CC0 1.0, attribution not required (docs.ambientcg.com/license, read). Site has categories Road, Road Lines, Asphalt, Asphalt Damage (Set), Tire Tracks and material/decal types (filter labels only; specific assets not verified, so check each asset page).
- Poly Haven: CC0 per MAPS-1 and registry; asphalt-bitumen category exists; asset list not retrieved (use api.polyhaven.com assets endpoint).
- Commercial/marketplace sets (Poliigon, CGTrader, Fab, aitextured) are not CC0; exclude.
- Geometry method (DEDUCED, standard practice): sidewalk = footway centreline buffered by tag width (default per class) then clipped against road polygon and building footprints; kerb = extruded 12-15 cm step, lowered ramp polygon where kerb=lowered/flush at crossing nodes; crossing = zebra/ladder decal strip from crossing:markings across the carriageway; lane lines = parametric strokes offset from centreline by lane widths; heightfield micro-relief = tiling normal/displacement from asphalt damage material, masked by condition prior; large-scale shape from lidar DEM.

## 4. Candidate approaches
A. Tag-driven procedural generation (OSM/Overture + lidar DEM + CC0 decals): worldwide, no hand work; accuracy limited by OSM completeness and inferred widths.
B. Municipal inventories where open (Baltimore layers if cleared, MDOT, NYC etc.): high accuracy locally; per-place adapters, so not "no hand work" worldwide.
C. Vision-derived (aerial segmentation like TILE2NET; street-image detectors like RampNet; Mapillary features): generalises, but needs imagery rights, GPU, and licences (share-alike for Mapillary).
D. Measured relief (mobile lidar/photogrammetry): only accurate route to real potholes; no open source for the pilot area.

## 5. Comparative evaluation
| | Accuracy | Worldwide | Licence risk | Effort |
|---|---|---|---|---|
| A | medium, width and ramp position inferred | yes | ODbL (parked decision) | low |
| B | high locally | no | city layers unproven | medium per place |
| C | medium-high ML-dependent | yes if imagery open (NAIP US only; many countries have open orthos) | share-alike or unproven | high |
| D | high | no | none open found | very high |

## 6. Failure modes
OSM sidewalk absent or tagged as attribute on the road (sidewalk=both) with no geometry; widths wrong; tactile_paving often wrong on crossing ways (OSM PWG guide); city layers old (Edge of Pavement 2011); lidar from Dec 2024 shows only surface at that date; 311 requests reflect reporting behaviour not defect distribution; catalogue and item licences silent; summary-tool reading of pages may drop caveats.

## 7. Cross-system dependencies
ODBL-1 (parked) gates any OSM/Overture-derived shipped geometry; KERB-1 owns curb heights; LIDAR-1/LIDAR_USES owns DEM use; SRC-1 owns registry records (propose, not edit, here); G6-1 renderer decides decal/heightmap budget.

## 8. Recommended experiments and acceptance criteria (set before running)
1. Lidar relief: from the 2024 Baltimore City point cloud measure ground-class density on 20 pavement tiles in Fells Point and compute roughness (RMS of residual to 1 m plane). Accept: report density per m2, RMS in cm, and fraction of tiles where a 15 cm-deep, 40 cm-wide synthetic pit is detectable (expected under 30%, HYPOTHESIS). Needs coordinator approval for the download size.
2. Kerb step from lidar: sample across 10 known kerbs, accept if median step error under 3 cm vs hand-measured imagery reading (and decide whether kerb height should come from tag, lidar or default).
3. Coverage test: count OSM/Overture sidewalk and crossing features in the Fells Point box vs a hand count on open imagery from a Mapillary-free source; accept report of recall and precision; threshold to choose A only: recall at least 0.8.
4. City data: send the owner a draft question (not sent by me) asking Baltimore Enterprise GIS to confirm open licence and extent for Sidewalks_downtown, ramps, pavement messages, sidewalk_slices.
5. Decal check: open the specific ambientCG road-line and asphalt-damage asset pages, record names, type, resolution and CC0 text.

## 9. Recommendations supported by evidence
- Adopt approach A as the worldwide default; treat city layers as optional higher-priority overrides once their terms clear (B).
- Use 2024 lidar as the CC0 height truth for the Baltimore area; do not promise pothole-level relief from it.
- For "bumps and potholes", ship procedural micro-relief from CC0 damage materials, flagged as synthetic, optionally biased by 311 density; mark as not real-location accurate.
- Treat Mapillary, RDD2022, RampNet data as MEAS/training only until licences are re-read on the primary pages.
- Register only after re-reading: MDOT OMOC (no licence stated), Project Sidewalk (CC0 per API pages), 3DEP 2024 (CC0 per NOAA record).

## 10. Unresolved questions
Does Baltimore City publish ramp/marking layers for Fells Point (not seen)? Are the downtown layers portal-published (ordinance 9-8) or only on the ArcGIS org? Quality level and classification of the 2024 point cloud; actual ground density on pavement. MDOT OMOC coverage of city streets. Official RDD2022 and RampNet data licences. Overture TomTom-sourced segment terms. Specific ambientCG/Poly Haven asset names. Whether any mobile-lidar open set with permissive licence exists (not found, not exhaustively searched).

## 11. Primary-source references (accessed 2026-12-10; licence of source in brackets)
- NOAA InPort 2024 USGS Lidar DEM Maryland 4 County: https://www.fisheries.noaa.gov/inport/item/79659 [CC0 per record]
- USGS quality levels: https://www.usgs.gov/3d-elevation-program/topographic-data-quality-levels-qls
- Overture transportation guide: https://docs.overturemaps.org/guides/transportation [ODbL data]
- OSM wiki Key:kerb https://wiki.openstreetmap.org/wiki/Key:kerb ; Key:crossing:markings https://wiki.openstreetmap.org/wiki/Key:crossing:markings ; Key:tactile_paving https://wiki.openstreetmap.org/Key:tactile_paving [wiki CC BY-SA, data ODbL]
- Baltimore ArcGIS items: https://www.arcgis.com/sharing/rest/content/items/ec1f7bb895204e549afcb624ea574606 (ramps), .../d4a9a29d36024293828dd1a9fdc93f0d (sidewalks downtown), .../7ca071b3865243a2b9a231a6adc0fc04 (pavement messages), .../574d977e8bf843b0a8eb7f53d41a992e (sidewalk_slices) [licence blank]
- MDOT OMOC Sidewalk item: https://gisportalapps.sha.maryland.gov/arcgis/rest/services/OMOC/Sidewalk_Public_Maryland_MDOTSHA/FeatureServer/info/iteminfo?f=pjson [licence blank]; MDOT collaboration page https://mdot.maryland.gov/tso/pages/Index.aspx?PageId=162
- Baltimore 311 feature server: https://services1.arcgis.com/UWYHeuuJISiGmgXx/ArcGIS/rest/services/311_Customer_Service_Requests_current/FeatureServer
- Project Sidewalk API (data CC0 per excerpt): https://sidewalk-cdmx.cs.washington.edu/api ; RampNet https://arxiv.org/html/2508.09415v1
- OpenSidewalks: https://github.com/OpenSidewalks/OpenSidewalks-Schema ; TILE2NET/APE https://arxiv.org/abs/2303.02323
- RDD2022: https://arxiv.org/abs/2209.08538 (licence unresolved)
- Mapillary legal https://mapillary.com/legal ; licences https://help.mapillary.com/hc/en-us/articles/115001770409-Licenses (403 on fetch; excerpt only)
- ambientCG licence https://docs.ambientcg.com/license/ [CC0 1.0]; Poly Haven https://polyhaven.com/license

## 12. Addendum (owner scope addition 2026-12-10): plazas, paving materials, street furniture, angled parking
Benchmark: Broadway Square, Fells Point (red brick plaza, stone-sett streets, angled parking, steps, trees, fountain/pool). Same method and caveats as above (OSM wiki pages read via summarising tool, 2026-12-10). All OSM tag data is ODbL; wiki text itself is not data.

| Feature | How OSM maps it (PUBLISHED, wiki) | Geometry yield | Gap |
|---|---|---|---|
| Plaza | `highway=pedestrian` + `area=yes` closed way/multipolygon, inner rings for non-walkable islands; optional `place=square` for the named whole | real polygon outline | many plazas lack the area, only a node or a line |
| Paving material | `surface=paving_stones` (flat top, narrow gaps), `bricks` (plural; some mappers use paving_stones for brick), `sett` (cut stones, partial coverage), `unhewn_cobblestone`, `cobblestone` (ambiguous, discouraged); `surface:colour`, `surface:material` | one material per way/area, no pattern or bond, no joint width | many "cobblestone" values are really setts; a brick plaza may be tagged paving_stones; colour only if mapped |
| Road vs sidewalk bounds | `area:highway=*` (de facto; footway, pedestrian, steps, traffic_island, road outline) non-routable shape polygons, lanes only, excluding parking and sidewalks | useful where present | sparse; not rendered by standard map style so mappers skip it |
| Steps | `highway=steps` lines (with step_count, incline, `highway=steps` area via area:highway=steps) | line plus counts at best | no riser height unless tagged; use default 15-17 cm risers (ESTIMATE) and lidar DEM to check total rise |
| Trees, tree pits | `natural=tree` nodes (circumference, diameter_crown, height optional), `natural=tree_row` lines; Baltimore tree census (Davey Tree for Tree Baltimore) covers public trees and tree pits but its open-data status was not confirmed | nodes | tree pits as polygons rarely mapped; pit size must be a default |
| Fountain / pool | `amenity=fountain` node or area (area may mean the whole structure or only the water; inconsistent), `fountain=decorative|splash_pad|drinking`, `natural=water` + `water=reflecting_pool` for the basin | node or area | depth and rim height absent; reconcile with lidar and imagery |
| Street furniture | `highway=street_lamp`, `amenity=bench`, `barrier=bollard`, `amenity=waste_basket` (standard tags; I did not re-read each page) | nodes | coverage low; Baltimore city bench inventory not found, streetlight dataset not confirmed open (existing LIDAR-1 note: `streetlights_pt1/pt2` not cleared) |
| Angled parking | on the road way: `parking:left/right/both=lane|street_side|on_kerb|half_on_kerb|...` with `parking:<side>:orientation=parallel|diagonal|perpendicular`, plus optional marking, surface, width; old `parking:lane=*` is deprecated. Individual bays can be separate `amenity=parking` areas (some mappers use `amenity=parking_space`; the wiki points to `amenity=parking` + `parking=*`) | orientation and side only; angle (e.g. 45 vs 60 degrees), bay width and depth not mapped | generator must infer bay layout from road width, orientation and a per-country default (US 9 ft bays, 45-60 degrees: ESTIMATE); real bay edges only where bays are separate polygons |

Municipal sources:
- Street surface type (brick/sett/asphalt): no Baltimore layer found (search found none for Belgian block/cobblestone; absence of evidence, not proof). Existing LIDAR-1 note: no open paving-material layer found. Fells Point's stone setts and brick therefore cannot come from open municipal data.
- Street furniture: no open citywide bench dataset found; streetlight layers exist in the city org but uncleared (Q4). Tree census status unconfirmed.
- Open data worldwide for surface: OSM only; Overture transportation has road surface/width attributes (per its guide) derived largely from OSM.

Imagery-derived surface classification (HYPOTHESIS, not tested): classify brick/sett/asphalt from open orthophoto (NAIP 0.6 m too coarse for patterns but colour classes may work) or from CC BY-SA street imagery segmentation (Mapillary semantic classes), and use result as a per-polygon `surface` prior. Texture sets: ambientCG and Poly Haven are CC0, which allow brick, sett and cobblestone PBR materials; specific assets must be named and re-checked on their pages (not done). Pattern details (running bond, herringbone) would be texture-level, not geometry.

Verdict per benchmark element: plaza outline GEOM-from-OSM if mapped (else clip from city Edge of Pavement/buildings, DEDUCED); brick vs sett vs asphalt only from OSM tags or imagery classification; parking bays inferred; steps from OSM plus lidar rise; trees from OSM nodes plus canopy/CHM data (CHMv2 registered, CC BY 4.0) with a default pit; fountain from OSM area plus lidar; furniture from OSM nodes, sparse. Recommended added experiment: for the Broadway Square box, count how many of the above are present in OSM/Overture (recall vs a hand list from open imagery) and report which fall back to defaults; acceptance as in section 8, item 3 (use a per-feature table, not one number). Not run.
