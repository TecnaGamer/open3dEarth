# DEMO-12 final: observed facade facts + palette fix (implementer, opus)

Checkpoints: DEMO-12-1 (design), -2 (pre-registration), -3 (ground truth), -4 (compiler side), -5 (scores).

## Result in one paragraph
Reading wall colour, material, floors, shop, frame and window proportion from the city textures does NOT pass the bars
set before scoring (LOCAL-MEASURED, 36 hand-annotated walls, 20 readable). Only window-column count passes, at the
bar (7/10 exact). The visible improvement comes from open data and the palette: BAG bouwjaar (all 354 buildings)
now chooses the building family (219 pre-1940 instead of 127 drawn), and the fallback palette is warmer
(neutral walls 77 of 354, was 147). In renders, old blocks now read as dark red-brown brick with cornices instead of
orange brick with slab balconies (v1_westplein); colours remain INVENTED within the family table.

## Compiler (repo, uncommitted)
- `facade.py`: `load_observations`, `nearest_wall`, `Facades(observations=, open_only=)`, `_observe` (after every
  DEMO-10 draw). Record `observed`; report `facades.observations`, `facades.summary.observed`. DESIGN.md 15.1.
- `run.py build --facades --facade-observations <obs.json> [--facade-observations-open-only]` (build.py passes it
  through; refuses the file without `--facades`). DEMO-13 edits the same two files; my edits are 2 small hunks each.
- Palette fix (changes `--facades` output, allowed): `facade_tex.WALL_TYPES` 8 -> 17 types, darker warmer mortar,
  `FAMILIES` warmer (>= 60% warm each); glass_curtain only via observation. DESIGN.md 15.
- Without `--facades` nothing changes (facade code not reached; test_demo10's patched-raise byte-identity test
  passes). The full-scale byte-identity build against HEAD was NOT rerun this time (reasoned from the code path only).
- Tests: test_demo2 14, demo4 12, demo6 14, demo7 12, demo9 18, demo10 25, new demo12 13: all OK.

## Observation step (data root `<data>/demo12/`, not committed)
- scripts: o1 inventory (BAG/3DBAG/OSM coverage), o2 rectify (all 2 326 walls, 5 cm/px, city texture), o3 select +
  annotation sheets, o4 extract, o4b colour v2, o5 explore/calibrate (non-GT only), o6 score, o7 final + file.
- GT `work/gt/gt_v1.json` sha256 283b73b1...298ed8, written before o4 existed. Thresholds `work/thresholds.json` (+sha256)
  frozen on non-GT walls before scoring.
- Output: `<data>/derived/demo12_facade_obs_2026-12-07/facade_observations.json` (frame-checked): construction_year
  354 (OPEN, BAG), bay_m 110 (PRIVATE, city texture, wall + glb ids per fact).
- OSM fetch (coordinator-approved): `<data>/raw/osm_demo12_buildings_2026-12-07/` (query, 2.1 MB, manifest, ODbL).

## Coverage of the 354 released buildings (LOCAL-MEASURED)
BAG bouwjaar 354, gebruiksdoel 319 (winkelfunctie 30); 3DBAG b3_bouwlagen 144 (= release `floors`); OSM: way 354,
start_date 354, building:levels 59, height 59, roof:shape 37, roof:levels 27, name 35, building:colour 4,
roof:colour 4, building:material 1; POI node (shop/amenity/office/craft/healthcare) inside footprint 67, entrance 4.
City texture: 2 309 walls measured; 602 walls of non-GT buildings pass the readability gate with a colour reading.

## Scores vs GT (bars from checkpoint 2; LOCAL-MEASURED)
- Wall gate rejects 12/16 unreadable walls (bar 0.80: FAIL), keeps 18/20 readable. 7 of 16 unreadable walls have
  roof imagery painted on them.
- Colour family v1 6/21 (bar 0.75), material v1 5/21 (bar 0.80), material class v3 6/13 (second attempt, designed
  after seeing v1, thresholds on non-GT): FAIL. Cause: hazy aerial texture (lit brown brick reads pale greige, L* 78-85,
  C* 4-8; shadowed brick neutral grey); v1's "brighter half" rule picked white trim.
- Floors exact: city 2/5, OSM building:levels 0/1, 3DBAG 1/9 (within 1: all). FAIL. 3DBAG/release floors is +1 vs
  in-plane window rows on 8/9 GT walls (a DEMO-10 input; not changed).
- Bays exact 7/10 (answers on 10/16): PASS at the bar; window proportion 4/6 FAIL.
- Shop: city 0.73 / precision 0.5; BAG winkelfunctie 0.77 / 0.5; OSM POI 0.71 / 0.33: FAIL (17 GT walls).
- Frame light/dark 0/12 (ring around windows reads dark; GT all light): FAIL.

## Builds (`<data>/out/demo12`, task command + `--facade-observations`; `<data>/out/demo12_open` open-only)
- Both: references OK, route pass, facade lane clearance pass, 354 generated. demo12: 3 565 691 visual tris
  (DEMO-10 generated build 3 646 411), facades 1.80M tris; 8 min 19 s. 110 buildings carry PRIVATE facts;
  open-only drops those 110 facts (report `private_facts_dropped` 110).
- Renders `<data>/out/demo12/renders/` (photo | DEMO-10 | open-only | full): v1, v2, v3, s160_R, s330_L, g158.
  Seen: warmer, old-style brick on old blocks; v3 near building still reads grey-brown (render shading + brick type);
  bay changes are subtle. Not checked in game.

## Labels
- construction_year: OBSERVED register value (BAG); family derived from it: INFERRED. bay_m: OBSERVED (PRIVATE).
- Everything else drawn: INVENTED (colour shade, layout, frames, balconies, shops).

## Caveats
- One annotator who also built the extractor; GT colour from photos on 13 walls, city texture on the rest; bays bar
  met on n=10 (wide uncertainty).
- DEMO-13's concurrent `--facades` build may have imported my facade files mid-edit.
- Next: paired texture/photo colour calibration (needs photo poses, DEMO-11 E1); a roof-imagery detector for the gate.
