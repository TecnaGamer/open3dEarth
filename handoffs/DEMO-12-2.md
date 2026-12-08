# DEMO-12 checkpoint 2: pre-registration (written before the wall selection, the annotation and any extractor code)

## Done so far
- Design note: DEMO-12-1.md.
- Public OSM fetch (coordinator-approved, small): `<data>/raw/osm_demo12_buildings_2026-12-07/` (query.txt,
  overpass.json 2.1 MB, manifest.json with sha256, ODbL). 476 building ways/relations with all tags, 5 639 POI /
  entrance / address nodes.
- Open-data inventory `<data>/demo12/scripts/o1_inventory.py` -> `<data>/demo12/work/open_facts.json`. Coverage of the
  354 released buildings (LOCAL-MEASURED): BAG record 354, BAG bouwjaar 354, BAG gebruiksdoel 319 (winkelfunctie 30),
  3DBAG b3_bouwlagen 144, OSM building way 354, OSM start_date 354, building:levels 59, height 59, roof:shape 37,
  roof:levels 27, name 35, building:colour 4, roof:colour 4, building:material 1, amenity on the way 6, shop on the way 0;
  OSM POI node (shop/amenity/office/craft/healthcare) inside the footprint 67, any POI 75, entrance node 4, address
  node 286. The release itself carries no construction year or usage (usage 'unknown' on 346), floors on 144
  (= 3DBAG).
- Rectification of every released wall segment (the builder's own `wall_segments`) from the city mesh, 5 cm/px:
  `<data>/demo12/scripts/o2_rectify.py` (preprocessing, reads no facts).

## Selection rule (geometry only)
One wall per building: the longest segment facing the route (lane_facing >= 0.7, lane distance <= 45 m,
length >= 4 m, height >= 5 m), buildings with a city mesh; 36 buildings drawn with numpy seed 1212 from that set,
stratified in 6 route-s bins. Never chosen by image quality.

## Ground truth (by eye, before extractor code)
Per wall: readable (y/n), floors (storeys above ground incl. ground floor, up to the main eave of that wall),
bays (window columns on the upper floors), window_frac (glass width / bay, coarse), colour family, material,
shopfront (ground floor mostly glass shop/office/cafe front), frame colour (light/dark), facade kind
(punched/ribbon/curtain/balcony/blank). Views: rectified city texture with a 1 m grid; Mapillary photos where
present (named per wall). Colour family set (8): red_brick, brown_brick, dark_brick, yellow_tan, cream, white, grey,
glass. Material set: brick, render (incl. stone/plaster), concrete, glass, other.

## Gates (fixed now; tuning only on NON-GT walls)
- Wall readable: textured fraction of the wall region >= 0.85 AND |depth| < 1.0 m on >= 0.8 of textured pixels AND
  no roof-like band (fixed later on non-GT walls; if not built, only the first two).
- Per fact a confidence; the threshold per fact is set on non-GT walls before scoring and written to checkpoint 3.

## Bars (per fact, on readable GT walls; a fact ships only if it passes)
1. colour family accuracy >= 0.75 (8 classes); material accuracy >= 0.80.
2. floors exact >= 0.80 (also scored: 3DBAG b3_bouwlagen, OSM building:levels, DEMO-10 fit, on the same walls).
3. bays exact >= 0.70 on punched walls where the extractor answers; window proportion within 0.12 on >= 0.70.
4. shopfront accuracy >= 0.85 with precision >= 0.80 (also scored: BAG winkelfunctie, OSM POI inside footprint).
5. frame light/dark accuracy >= 0.80.
6. Unreadable GT walls: the gate must reject >= 80% of them (no fact emitted).
A fact must also answer (pass its own gate) on >= 30% of readable GT walls to count as useful; otherwise "passes but
rarely answers" is reported.
Bars are not lowered after scoring. Post-hoc analyses are labelled post-hoc.
