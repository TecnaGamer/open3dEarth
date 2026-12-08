# DEMO-13 checkpoint 1 (implementer, opus)

## Done
- Read AGENTS.md, DECISIONS AA-AD, DESIGN.md 14, DEMO-9 handoffs, build.py/run.py/street.py/check.py.
- Downloads (each in its own new dir under the data root, untrusted, parsed as JSON with python -I):
  - `raw/osm_demo13_alltags_2026-12-07/` Overpass `nwr(bbox); out tags geom;` (no user metadata), route bbox + 60 m,
    1 161 775 B, sha256 97a49ea5..., manifest.json written. ODbL.
  - `raw/bgt_demo13_street_2026-12-07/` PDOK BGT OGC API, RD bbox 92440,435840,92820,436340: bak, kast, put,
    scheiding_lijn, straatmeubilair, bord, paal, wegdeel, ondersteunendwegdeel, scheiding_vlak, overigbouwwerk
    (empty: overigescheiding, weginrichtingselement_*, sensor_punt, installatie, mast). manifest.json with sha256. CC0.
- Inventory within 40 m of the route: `derived/demo13_street_2026-12-07/inventory_40m.json` (script in scratchpad).

## Key inventory (40 m, LOCAL-MEASURED)
- OSM: 10 highway=crossing (8 crossing:markings=zebra), 26 bench (release has benches), 21 fire_hydrant,
  5 waste_basket, 5 charging_station, 1 post_box, 1 bicycle_parking, 5 traffic_calming=hump, 18 parking_space ways,
  2 tram_stop + 3 platform ways (2 shelter=yes), 3 picnic_table, 4 tourism=information, 1 fence, 1 gate,
  lanes/surface tags on ways; NO traffic_signals, bollards, give_way/stop, street_cabinet nodes.
- BGT: bak afvalbak 20, container 15; kast 23; put 109; scheiding_lijn hek 16, muur 4; straatmeubilair
  fietsenkluis 7, lichtpunt 34, abri 1, betaalautomaat 2, reclamezuil 1, toilet 1, fontein 1, art 1, monuments 2;
  paal lichtmast 88 (release has); boom 97 (release has).
- Level already has: road/footway/red cycle-path surfaces, edge + lane lines (arrows not drawn), trees, streetlights,
  benches, poles, signs (release instances), tram rails/wires (DEMO-9).

## Plan
New module `furniture.py`, opt-in `--furniture <spec>` (kind o3e-street-furniture@1): table-driven OSM tag / BGT
type -> object kind; paint (zebras, manhole covers) visual only; point objects with collision proxies for things a
car hits; fences/walls lines; lane-clearance gate; small edits to build.py/run.py; test_demo13.py.
