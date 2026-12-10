# RESEARCH REPORT: OSM tag census and opportunity audit for world generation (Fells Point test area)

- Task: OSM-1   Workstream: places / generation inputs   Author model: claude-opus-5-5   Date: 2026-12-10
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION
- Data: research/places/osm1/census_fells.json (counts only; name, address, contact, free-text, ref, postal-code and route-endpoint values withheld, with distinct-value counts given instead). Scratch scripts were run read-only with python -I.
- Licence of the counted data: OSM, ODbL 1.0, (c) OpenStreetMap contributors. The ODBL-1 packaging design is parked; this report does not touch it.
- Note (coordinator): this file was saved by the coordinator from the agent's hand-back text because the agent's own write to this path was blocked by the harness.

## 1. Executive summary
- The compiler's Fells region (fellspoint_place3, 500 m x 750 m, EPSG:6347) reads <data>/raw/osm_fellspoint_north_2026-12-08/overpass.json (osm_base 2026-12-09T02:46Z). Elements touching the box: 915 tagged nodes, 1639 tagged ways, 30 relations, 296 distinct keys, 1181 buildings (156,808 m2 of footprint), 9.4 km of car roads and 9.1 km of separately mapped footways (LOCAL-MEASURED).
- Massing tags are sparse: height 0, min_height 0, building:levels 175 (14.8% of buildings, 21.9% of footprint area), roof:shape 18, roof:levels 136 (108 of them "0"), roof:colour and roof:material 0, building:part 2. Lidar gives a roof height for 99.5% of footprints, so OSM massing hardly matters in Fells. It matters worldwide wherever there is no lidar (DEDUCED).
- The street level is well tagged: 250 kerb nodes, 230 crossing ways and nodes (207 with crossing:markings), 204 tactile_paving, 45 street lamps (27 with lamp_mount), 23 bollards, 19 benches, 9 waste baskets, 26 bicycle parkings, surface on 86.5% of road length, lanes on 73%, parking on about 57%, sidewalk:both=separate on 42% (LOCAL-MEASURED).
- Used today: highway class, surface, width, lanes, oneway, parking, kerb and crossing nodes (KERB-1), man_made=pier (PIER-1), building type and levels as height fallback, natural=tree as confirmation of lidar trees, plus the uncommitted MARK-2 and PAV-1 work. Point furniture readers exist but are off for Fells.
- Unused and promising: POIs inside footprints (139 buildings, 80 not tagged building=retail) for shopfronts. Also: street lamps, benches, bins, bollards and bike parking for furniture; tactile_paving; traffic_calming=hump; crossing:markings values beyond zebra; lit; entrance; parking areas; and, for regions without lidar, roof:* and building:part with a calibrated levels-to-height rule. Lidar puts the effective storey height at 3.55 m, against the 3 m + 1 m rule in the region file.
- OSM tree mapping is badly incomplete here: 24 natural=tree nodes against 551 city street-tree records in the smaller PLACE-1 box (LOCAL-MEASURED). Lidar must stay the main tree source.

## 2. Requirements and problem IDs
- R-PRG (D3, B8, C1, C2): a consistent baseline everywhere. OSM tags are the only global attribute source for most of the planet.
- R-SRC (D1-D5, B3, C3): every OSM-driven attribute must stay labelled OBSERVED (tag), INFERRED or PROCEDURAL. Tagged absence (crossing:markings=no, tactile_paving=no, kerb=raised) is OBSERVED, not missing. OSM and Overture share origin and are not independent.
- R-NET (A1, A2, A5, A7, A9, A11): lanes, width, parking, turn lanes, traffic calming, roughness (smoothness).
- R-COH (A1-A3, A5, A8, B6): furniture, kerbs and humps need one owner each.
- R-LIC (D1, D2, D4, D5): each new OSM consumer adds ODbL-derived content (ODBL-1 parked).
- Invariant for every proposal: no per-place hand work. Each rule is a table keyed by tag values, plus at most an automatic calibration from measured data in the same region.

## 3. Existing research and implementations
### 3.1 Census (LOCAL-MEASURED; method: count an element when its geometry intersects the region box; lengths and areas clipped; tagged elements only)
| Theme | Keys (counts) |
|---|---|
| Massing | building 1183; building:levels 175; roof:levels 136; building:part 2; height, min_height, building:min_level 0 |
| Roof | roof:shape 18 (flat 14, gabled 2, hipped 1, saltbox 1); roof:colour, roof:material, roof:height 0 |
| Facade, material | building:material 5 (brick); building:colour 4; material 126 (kerb concrete 89, bench wood 16 and plastic 3, bollard metal 11, waste basket metal 7, planter wood 2, picnic table stone 1) |
| Building types | yes 959, house 105, retail 77, terrace 26, apartments 8, parking_garage 2, church 2, industrial, office, kiosk and warehouse 1 each |
| Address, name | addr:street 1274, addr:housenumber 1270 (78.9% of buildings), name 353 (values withheld) |
| POI | amenity 178 (restaurant 46, bicycle_parking 26, bar 21, bench 19, parking 18, waste_basket 9, pub 6, cafe 5, bank 4); shop 83; office 16; tourism 8; historic 7 (district 1); leisure 11; man_made 16 (pier 14); entrance 13; outdoor_seating 34 |
| Highway | footway 246, crossing 127, service 47, street_lamp 45, residential 35, secondary 18, primary 15, traffic_signals 12, path 12, stop 8, cycleway 8, unclassified 6, bus_stop 4 |
| Highway attributes | surface 327; kerb 250 (lowered 241, raised 9); footway 235 (sidewalk 121, crossing 106); crossing 230 (unmarked 133, traffic_signals 68, marked 16, uncontrolled 13); crossing:markings 207 (no 133, lines 41, yes 17, ladder 13, ladder:skewed 3); tactile_paving 204 (yes 55); smoothness 177; crossing:island 143; lanes 77; maxspeed 76; lit 71; button_operated 63; oneway 63; sidewalk:both 57 (separate); parking:both 56; parking:both:orientation 38 (parallel 37); width 4; traffic_calming 2 (hump); tunnel=building_passage 4; turn:lanes:* 6; incline, step_count, maxheight 0 |
| Barriers | kerb 172, bollard 23, gate 8, fence 3, wall 1, block 1 |
| Land, water | landuse 18 polygons (78.9% of the box); natural tree 24, coastline 1, water 1; 14 piers (11,907 m2; 2 floating) |
| Lamps, utility | street_lamp 45 (straight_mast 27); power 0; fire_hydrant 4 |
| Vegetation | tree 24; leaf_type 4; denotation=avenue 2; genus, species, diameter_crown 0 |
| Furniture | bench 19, waste_basket 9, bicycle_parking 26 (stands 16), post_box 2, picnic_table 1, planter 2, billboard 2 |
| Transit, control | bus_stop 4, platform 4, shelter=yes 1; traffic_signals 12, stop 8, give_way 0, traffic_sign 0 |
| Relations | multipolygon 12, route 9 (bus 7), restriction 4, boundary 3 |

Road coverage by length, car classes only (9,435 m): surface 86.5%, lanes 73%, maxspeed 63%, oneway 62%, parking:both 57%, sidewalk:both 42%, orientation 38%, smoothness 25%, lit 8.4%, width 2%. Surface by length: car asphalt 6,307 m, untagged 1,374 m, sett 1,141 m, concrete 500 m, cobblestone 157 m; walk concrete 3,243 m, paving_stones 3,235 m, untagged 1,790 m, paved 1,214 m, asphalt 582 m, sett 261 m.

### 3.2 Usage map: where the compiler reads each family today
Method: string-literal scan for 120 keys in compiler/, tools/ and native/, then reading the call sites. The Fells profile is scene_osm.py plus the BeamNG adapter. buildings_detail.py is imported only by scene.py (Rotterdam) and scene_no.py (Bergen).
- USED: building type (scene_osm.py:455 type defaults; facade.py:1311); height (scene_osm.py:444, rung after lidar, 0 tags here); highway class (scene_osm.py:51-54); surface (scene_osm.py:56; road.py:49-50 sett and brick looks; paving.py:26-32, PAV-1 uncommitted); width, lanes, parking:both, parking:lane (scene_osm.py:71-115; us_markings.py, MARK-2 uncommitted); kerb, barrier=kerb and crossing nodes (kerb_osm.py:117-175; kerbs_osm on in place3_pier1); bridge, tunnel, layer, covered, indoor as road exclusion (scene_osm.py:303-308); coastline and water; man_made=pier (shore_surface.py:42-53).
- PARTLY USED: building:levels (scene_osm.py:449 fallback; place_evidence.py:342 floors fact); building:material and building:colour (place_evidence.py:347-348); start_date (facade.py:81, 0 tags); crossing:markings (furniture.py:464 zebra only; us_markings.py:205-217); oneway, turn:lanes, lane_markings and maxspeed (us_markings.py:114,172; markings/lanes.py:80-101; maxspeed only in NL markings proto.py:227 and release.py:529); cycleway:* (NL lanes.py:114); traffic_signals and stop (us_markings.py:448-463, stop lines only); bollard, fence, wall, bench, waste_basket, bicycle_parking, post_box, bus_stop and shelter, hydrant (furniture.py:92-117, opt-in --furniture, with no Fells spec; real/assets/furniture.py:111-121, instances_furniture false for Fells); street_lamp (registry only, off; no streetlight kind in the adapter); natural=tree with genus, species, leaf_type (place_evidence.py trees: 26 of 526 lidar trees confirmed; instances.py:650-658, off; Fells builds use --drop-trees all); roof:shape, roof:levels, roof:height, roof:material (buildings_detail.py:178, 1921-1929, 2021-2040, NL and NO only; scene_osm.py:499 copies roof:shape into attributes).
- UNUSED: min_height, building:min_level, building:part, roof:colour, shop/amenity/office POI nodes for facades (facade.py:82 SHOP_WORDS act on use strings, not POIs), tactile_paving, crossing:island, button_operated, traffic_calming, parking orientation and restriction, sidewalk tags, lamp_mount, landuse, leisure areas, parking areas, historic, tourism, entrance, incline, step_count, maxheight, smoothness (NL refline only), restriction relations. Addresses and names are copied into attributes but not used for generation.

### 3.3 Global population (PUBLISHED, taginfo API; data_until 2026-12-09T00:59:52Z; shares are upper bounds unless "with building" or "with highway")
building ways 714.3 M | building:levels with building 40.65 M (5.7%) | height with building 23.90 M (3.3%) | roof:shape with building 9.07 M (1.3%) | roof:levels 5.22 M | building:part 4.83 M | roof:colour 2.75 M, roof:material 2.50 M (about 0.4%) | building:colour 1.49 M, building:material 2.55 M | min_height 0.29 M || highway ways 270.8 M | surface with highway 78.9 M (29%) | lanes 20.3 M, maxspeed 22.5 M, lit 14.8 M, width 3.9 M, smoothness 7.2 M, incline 1.8 M, step_count 0.52 M, turn:lanes 1.2 M | sidewalk 4.79 M, sidewalk:both 1.13 M, footway=sidewalk 8.80 M | parking:both 0.59 M || natural=tree 35.35 M; genus 1.67 M, species 2.16 M, leaf_type 8.60 M, diameter_crown 0.74 M | street_lamp 6.90 M, lamp_mount 1.56 M | bench 3.49 M, waste_basket 1.29 M, bicycle_parking 0.97 M | bollard 1.05 M, barrier=kerb 3.26 M, fence 9.86 M, wall 6.32 M | highway=crossing 13.89 M, crossing:markings 11.93 M, tactile_paving 6.61 M, kerb 3.25 M | traffic_calming 1.65 M, stop 2.57 M, traffic_signals 2.04 M, bus_stop 4.24 M, power=pole 21.30 M, man_made=pier 0.76 M | shop 7.33 M, amenity 35.56 M, historic 2.36 M, tourism 4.15 M.

Semantics (PUBLISHED, OSM wiki Simple_3D_Buildings): height includes the roof; building:levels excludes roof levels; roof:levels counts roof floors only; facade height = height - roof:height; when building:part areas exist, the outline is ignored for 3D. The wiki gives no default storey height.

Geography: Geofabrik regional taginfo returned HTTP 429 and was not retried. That massing tags concentrate in well-mapped cities stays a HYPOTHESIS. Roof and facade colour and material are on about 0.4% of buildings worldwide (DEDUCED), while street-level tags exist at the 1-14 M scale.

### 3.4 Lidar cross-check (LOCAL-MEASURED; 3DEP MD_4County_D24 max-z 0.5 m and DEM 1 m, leaf-off Dec 2024; footprints inset 0.5 m; ground = minimum DEM value in a 1 m ring; p70 of cells at least 2.5 m above ground, used when they cover >= 50% of the footprint; same rule family as scene_osm.lidar_roof, different code)
- 1094 footprints sampled; 1089 (99.5%) with lidar cover.
- building:levels (n=169): the 3 m per level + 1 m rule gives median error -0.67 m, MAE 1.44 m, p90 2.9 m, and 79% of buildings within 2 m. Median lidar height per level 3.6 m (p10 2.89, p90 4.59); best constant storey 3.55 m (MAE 1.44 m). Medians: 1 level 5.2 m (n=6), 2 levels 8.1 m (47), 3 levels 10.3 m (106), 4 levels 14.5 m (8). 8 buildings differ by more than 4 m (not inspected).
- Type defaults against lidar medians: retail 10.2 m against 8 m (n=77); church 15.8 m against 9 m (2); terrace 9.0 m against 10 m (22); house 9.4 m against 9 m (103); yes 9.0 m against 9 m (874); apartments 14.7 m against 15 m (7).
- roof:shape=flat (n=14): roof spread p90-p10 median 1.22 m, against 2.90 m for untagged roofs. roof:levels 0 against 1 does not separate (3.1 m against 3.6 m).

## 4. Candidate approaches
A. Tag-table consumers (like OSM_POINT_RULES and SURFACE_MATERIAL): cheap, global, labelled.
B. Measured-calibrated rules: fit rule constants per region from lidar where present, global table otherwise.
C. Cross-source fusion: OSM class or existence combined with lidar or photo geometry (tree confirmation, KERB-1 ramps).
D. Overture or other OSM-derived layers: not independent, needs an install and approval; pointer only.

## 5. Opportunity table
Gain: Fells / world, L, M or S, ESTIMATE. Cost: S under 1 day, M 1-3 days. Licence for every row: ODbL; rows that also use city GIS need LICENCES_BALTIMORE.md.
- O1. POIs inside footprints. 154 POIs in 139 buildings (11.8%); 80 hosts are yes or house. Bias: churn; the node may sit at the entrance. Drives shopfront, awning and signage class. Gain M/M, cost S. Validation: photo shop facts (auto1 or facade_facts), precision and recall.
- O2. street_lamp, lamp_mount, lit. 45 lamps (27 straight_mast); lit on 8% of car length. Drives streetlight poles and a lamp-density prior. M/M, S. Validation: lidar or Mapillary pole detections within 2 m.
- O3. Bench, bin, bike parking (with capacity), post box, bollard, hydrant, picnic table, planter: 86 points. Code exists but is off. M/M, S. Validation: city hydrants (24) for positions; zero overlap with buildings or carriageway.
- O4. crossing:markings values, crossing=unmarked, crossing:island. 207 tagged, 133 unmarked. Drives crosswalk style, explicit absence and refuge islands. M/M, S (MARK-2 owner). Validation: orthophoto confusion matrix.
- O5. tactile_paving with kerb. 204 (55 yes); 250 kerb. Drives tactile pads at ramps. S/S, S. Validation: photo check of 20 ramps.
- O6. traffic_calming=hump, stop, give_way, signals, button_operated. 2, 8, 0, 12 and 63. Drives hump geometry (physical) and signal or sign objects. S/M, S-M. Validation: DEM or lidar profile across the humps.
- O7. Levels and type-default calibration. 175 levels, 1181 types. Height fallback for regions without lidar. S/L, S. Validation: leave-lidar-out MAE on Fells and Rotterdam.
- O8. roof:shape, roof:levels, roof:height, building:part, min_height. 18, 136, 0, 2, 0. Drives roof templates and part massing in the generic profile. S/L, M. Validation: Rotterdam OSM-template roofs against 3D BAG LoD2.2.
- O9. roof and building colour and material. 0, 0, 4, 5. Drives albedo and material class. S/S, S.
- O10. Tree attributes. 24 trees (about 23x under-mapped against 551 city records). Drives species and leaf class, avenue rows. S/M, S-M. Validation: OSM against city species agreement; crown diameter against lidar.
- O11. Parking orientation and restriction, amenity=parking areas. 38 orientation tags; 14 lots, 8,713 m2. Drives stall markings and lot surfaces. S/M, S. Validation: orthophoto stall lines.
- O12. sidewalk:both=separate, footway=sidewalk. 57 and 121. Guards against double sidewalks. S/M, S. Validation: 0 duplicated walk surfaces.
- O13. surface gaps and smoothness. 1,374 m car and 1,790 m walk untagged; 177 smoothness. Drives tag learning and a roughness channel. S/M, S. Validation: held-out tagged segments.
- O14. entrance, tunnel=building_passage, covered. 13 and 4. Drives door positions and passages through buildings. S/S, M. Validation: facade photos.
- O15. historic=district, landuse, leisure. 1 district, 18 landuse polygons. Drives a style-region prior and ground cover. S/M, S.
- O16. Pier floating and mooring. 2 floating piers. Drives floating docks at water level. S/S, S. Validation: lidar deck height against water.
- O17. Restrictions, turn:lanes, lanes:forward/backward, maxspeed. 4, 6 and 76. Drives turn arrows and engine traffic data. S/M, S.

## 6. Failure modes
- One dated snapshot.
- POIs on party walls: assign by containment; report the 16 POIs not inside any building.
- POI churn: label OBSERVED(tag, date).
- Lidar p70 includes parapets and chimneys, so 3.55 m is an effective value for this rule, not a true storey.
- Taginfo shares are upper bounds with no geography.
- Furniture against kerb and marking ownership conflicts: keep the proxy-conflict and corridor rules as the single owners.
- Overture and city data may share origin with OSM: not independent validation.

## 7. Cross-system dependencies
- MARK-2 (us_markings.py) and PAV-1 (paving.py) are uncommitted and owned elsewhere (O4, O11, O13, O17).
- Facade facts belong to place_evidence.py and facade.py (HGT-1 is uncommitted) (O1).
- Furniture: adapter furniture.py (DEMO-13) against the M3-V registry (real/assets/*). Pick one owner per object.
- Massing: scene_osm._plan_building_no and region params (O7); buildings_detail.py (O8; G6 parked).
- ODBL-1 is parked.

## 8. Top 10 tasks (gain/cost ESTIMATE; metrics pre-registered, thresholds for the coordinator to freeze)
1. OSM-POI-FACADE: POI contained in a footprint gives a ground-floor shop fact (rung below CAMA and photo). Metric: precision >= 0.85 and recall gain >= +0.15 against photo labels; 0 facts without a contained POI.
2. OSM-FURN-ON: run existing OSM furniture for Fells and add streetlight. Metric: >= 95% of in-corridor nodes emitted; 0 inside buildings or on the carriageway; hydrant offsets to city data reported.
3. OSM-HGT-CAL: automatic per-region storey and type-height fit from lidar, global fallback. Metric: leave-region-out fallback MAE improves by >= 0.3 m on Fells and Rotterdam; no region worse by more than 0.1 m.
4. OSM-CROSS-STYLE (MARK-2 owner): full crossing:markings table and explicit unmarked. Metric: ortho style accuracy >= 0.85; 0 painted crossings tagged no.
5. OSM-CALM-SIGNAL: humps as road-surface geometry with one owner; signal heads and stop signs. Metric: hump peak >= 5 cm in the DEM or lidar profile at both humps; continuity validators pass.
6. OSM-TACTILE: pads on KERB-1 ramps where tactile_paving=yes. Metric: pads only at ramps with yes; photo check of 10.
7. OSM-ROOF-GENERIC: roof:shape, roof:levels and building:part template for the generic profile without lidar. Metric: Rotterdam (3D BAG reference, lidar withheld) roof-type agreement >= 0.8; RMSE no worse than LoD1.
8. OSM-TREE-ATTR: genus, species, leaf and denotation onto confirmed lidar trees; city inventory as a registered source after the licence check. Metric: species filled for >= 90% of OSM-confirmed trees; counts reported.
9. OSM-PARKING-LOTS: lot surfaces and stall layout. Metric: stall-direction agreement >= 0.8 against the orthophoto.
10. OSM-PASSAGE-ENTRANCE: building passages kept as roads; entrance nodes as doors. Metric: 4 passages driveable without an ownership conflict; doors within 1 m at all 13 entrances.

Parallel plan, no file overlap:
- Wave 1: task 1 (place_evidence.py facades, facade.py loader); task 2 (adapter furniture.py plus a new Fells spec); task 3 (scene_osm._plan_building_no, params, a new calibration module); task 8 (real/assets/instances.py and furniture.py tree attributes; a separate tree module, or run after task 1 because both touch place_evidence.py).
- Wave 2, after MARK-2 and PAV-1 land: tasks 4 and 9 (markings owner); task 6 (kerb_osm.py).
- Wave 3: task 5 (road-surface owner, TERR-3 constraints); task 7 (buildings_detail.py, after the G6 decision); task 10.

## 9. Recommendations
1. Do tasks 1-3 first. Data and most code exist, and they generalise (shop 7.3 M, amenity 35.6 M, street lamps 6.9 M, levels 40.7 M; PUBLISHED).
2. Do not rely on OSM for massing in lidar regions (99.5% lidar cover, 0 height tags; LOCAL-MEASURED). Value lies in the fallback calibration and in regions without lidar.
3. Treat OSM tree and lamp absence as unknown.
4. Keep tagged negatives as OBSERVED evidence.
5. Insufficient evidence on geographic tag concentration: rerun the regional taginfo check later at a low request rate.

## 10. Unresolved questions
- Which furniture owner is canonical?
- City GIS licence for trees, hydrants and signals.
- Causes of the 8 level-height contradictions over 4 m.
- Whether ODBL-1 obligations change once OSM drives visible facade classes (parked; non-advice).
- Overture height coverage for the box (needs a reader install and approval).

## 11. References
- Overpass extract, osm_base 2026-12-09T02:46:48Z, sha256 9b3a459e4b3ce2ffa5dd9c5050104e5ac3dc23f36ce9a337708579a89783d989; ODbL 1.0, https://www.openstreetmap.org/copyright
- Taginfo API https://taginfo.openstreetmap.org/api/4/ (key/stats, tag/stats, key/combinations), accessed 2026-12-10, data_until 2026-12-09T00:59:52Z.
- OSM wiki Simple_3D_Buildings, https://wiki.openstreetmap.org/wiki/Simple_3D_Buildings , accessed 2026-12-10 (paraphrased).
- Geofabrik taginfo https://taginfo.geofabrik.de/ : HTTP 429, no data used.
- Local: 3DEP MD_4County_D24 (compiler/real/regions/fellspoint_place3.json declarations); <data>/raw/city_gis_fellspoint_2026-12-08/ (trees 551, hydrants 24, signals 4, parking meters 67; counts only); <data>/derived/fells1_evidence_2026-12-08/tree_evidence.json (26 of 526 confirmed).
- Pointers (not used): Overture buildings and transportation (ODbL), Microsoft US Building Footprints (ODbL), KartaView, Mapillary; see research/places/DATA_SOURCES.md.
