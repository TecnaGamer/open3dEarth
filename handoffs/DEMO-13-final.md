# DEMO-13 final: street furniture, fences and painted crossings from OSM / BGT (implementer, opus)

## Result
- New opt-in flag `run.py build --furniture <spec.json>`. The owner is the new module
  `compiler/adapters/beamng/furniture.py`; the design is in DESIGN.md section 16.
  - One mapping table turns OSM tags and BGT types into object kinds. Each kind has a procedural shape (INVENTED),
    an ESTIMATE size, a flat material and a collision groundType (or none).
  - Positions come from the data only. Orientation is the OSM `direction` tag, or else faces the nearest released
    road (DEDUCED).
  - Nothing in it is Rotterdam-only. The georeference is the release's own coordinate record (any region CRS; OSM
    goes through `geodesy.Wgs84ToRegion`). BGT is an optional better rung, used only for RD releases: an OSM object
    of the same kind within 2 m of a BGT object is dropped.
- Build: `<data>/out/demo13`, level `o3e_rotterdam_demo13`, the coordinator's command plus
  `--furniture <data>/derived/demo13_street_2026-12-07/furniture.json`.
  - references OK; route pass with 0 gaps and 0 steps;
  - max |dz| 8.3 / 8.4 / 11.1 mm per wheel line, the same as DEMO-9;
  - package lane clearance check: pass (23 086 candidates);
  - the module's own lane clearance gate: pass (575 candidates, 0 hits).
  - Built within 60 m of the route (LOCAL-MEASURED):
    - zebra crossings: 6 crossings, 57 stripes;
    - manhole covers: 145;
    - point objects: bins 29, underground-container inlets 17, cabinets 25, bike lockers 7, EV chargers 4,
      picnic tables 5, ticket machines 2, bike stands 2, shelter 1, advertising column 1, post box 1,
      drinking water 1;
    - lines: fences 22 lines, walls 8.
  - Added: 14 640 collision triangles and 66 954 visual triangles.
  - Dropped, with the count reported:
    - zebra crossing whose node is not on the released road surface: 3;
    - EV charger standing on an asphalt carriageway: 1;
    - no floor: 13;
    - duplicate of a BGT object: 6.
- Byte identity (LOCAL-MEASURED): without the flag, the current code and HEAD (`git archive`) give identical output.
  - Flags used: `--materials --trees --street`, without `--facades`, because DEMO-12 has uncommitted facade edits.
  - 125 files, `diff -rq` clean, in `<data>/build/demo13_bytes/{new,head}`.
- Tests: test_demo13 (14 tests, new) passes; test_demo2, 4, 6, 7, 9 and 10 all pass. test_demo13 covers:
  - the default path is byte-identical, with Furniture and route_obstruction made to raise;
  - route floor lines are identical with and without the flag, so paint cannot bump;
  - the released collision is a subset of the new collision;
  - determinism;
  - table counts and rungs: BGT wins, a historic record is ignored, a lane-envelope drop, an on-asphalt drop, an
    unknown bike-parking design is not guessed;
  - the zebra spans the carriageway, sits flat at floor + 0.02 m and faces up;
  - fail-closed cases: a sha mismatch, an unknown format and a wrong kind are each refused;
  - fail-first gate test: with the pre-filter disabled, a fence across the lane is refused;
  - collision proxies are closed and face outward.

## Inventory within 40 m of the route (`<data>/derived/demo13_street_2026-12-07/inventory_40m.json`)
Status of each item:
- **Already in the level:**
  - from the release: streetlights (BGT lichtmast 88), trees 97, benches (OSM 26), poles, signs;
  - road, footway and red cycle-path surfaces;
  - edge and lane lines;
  - DEMO-9 rails and wires.
- **Now drawn:**
  - OSM: crossing:markings=zebra (8), waste_basket 5, charging_station 5, post_box 1, bicycle_parking 1,
    picnic_table 3, fence, drinking_water, recycling / waste_disposal;
  - BGT: bak afvalbak 20 and container 15, kast 23, put 109, scheiding_lijn hek 16 and muur 4, fietsenkluis 7, abri 1,
    betaalautomaat 2, reclamezuil 1.
- **Not drawn, by reason:**
  - not visible as an object: fire_hydrant (all `underground` or `wall`);
  - speed humps (traffic_calming=hump 5, BGT verkeersdrempel 1): they would change the driving surface and collision,
    which is a release change;
  - the table has no shape for them: BGT lichtpunt 34 (facade- or wire-hung lamps, no height or mount), art,
    monuments, fountain, toilet, playground;
  - no lane-level paint data: parking_space ways 18, lanes and turn tags;
  - no direction available: stop lines and give-way;
  - a tram platform as a surface;
  - shop names and awnings (left to the facade agents).
- **Absent in the data:** traffic_signals (1 in the bbox, but not within 40 m), bollards (BGT bolder only outside the
  corridor), give_way and stop nodes, street_cabinet nodes.

## Data (data root only; untrusted, JSON with python -I; each download in its own new directory)
- `raw/osm_demo13_alltags_2026-12-07/`: Overpass `nwr(bbox); out tags geom;`.
  - No user metadata; route bbox + 60 m; 1 161 775 B, sha256 97a49ea5...
  - ODbL; manifest.json written.
- `raw/bgt_demo13_street_2026-12-07/`: PDOK BGT OGC API, 18 collections for RD bbox 92440,435840,92820,436340. CC0;
  manifest.json with sha256s.
- Spec `derived/demo13_street_2026-12-07/furniture.json`: OSM + BGT bak, kast, put, scheiding_lijn, straatmeubilair.

## Renders (`<data>/out/demo13/renders/`)
- Comparison panels: photo | the same package with the furniture materials hidden | with furniture.
  - Files: zebra_-289_57, zebra_-128_35, zebra_-55_211, bike_locker_-134_59, bin_-262_79, cabinet_-69_111,
    bin_-161_339.
  - Close-ups: `detail_objects.png`.
  - Scripts: compare.py, render.py (skip option), pick_cams.py, detail.py, cams13.json.
- What the panels show:
  - The zebras match the photos at Westplein (s ~60) and at the quay side street (zebra_-128_35).
  - Manhole covers read as dark discs.
  - Bins, containers, cabinets and lockers stand on the pavement and face the road.
- Caveats:
  - Several of the photo viewpoints do not line up with the camera (pano heading and position).
  - zebra_-55_211: the photo does not show the crossing from that angle. OSM tags it as a zebra; this is unverified.
  - The shapes are crude boxes and cylinders. The picnic table is a solid block.
  - Real Rotterdam bike lockers are rounded.

## Labels
- PUBLISHED: positions and types (OSM ODbL / BGT CC0).
- DEDUCED: orientation; zebra width from the released road surface; that BGT `bak/container` is an underground-
  container inlet (a HYPOTHESIS for other cities).
- ESTIMATE: sizes; zebra pattern 0.5 / 0.5 / 3 m.
- INVENTED: all shapes and colours.

## Open / next
- In game, check that the paint (z +0.02 m) and the covers (z +0.015 m) do not z-fight with the release markings, and
  that the thin fence bars do not alias.
- Better shapes, especially the picnic table, the rounded bike locker and the bin on a post.
- Parking bay lines from OSM parking_space; give-way teeth; a tram platform surface.
- Nothing is committed. Files changed or added:
  - `compiler/adapters/beamng/furniture.py` (new);
  - `compiler/adapters/beamng/build.py` and `run.py`: small edits;
  - `compiler/adapters/beamng/DESIGN.md`: section 16;
  - `compiler/tests/test_demo13.py`;
  - `handoffs/DEMO-13-*.md`.
- DEMO-12 edited build.py, run.py and DESIGN.md at the same time. Both sets of edits are present, and all tests pass
  after them.
