# FELLS-3 final: facade facts read from street photos, Fells Point route (observer), 2026-12-08

Role: observer (data only). Model: Claude Opus. Nothing committed. No adapter code edited (FELLS-2 was editing
build.py, facade.py and road.py at the same time; the builds below ran on that working tree, hashes recorded).
`<data>` = the data root. Labels as in AGENTS.md. No photos, crops, person or plate details are in this file or
the repository.

## 1. Result
- Merged file: `<data>/derived/fells3_photos_2026-12-08/facade_observations.json`
  (kind o3e-facade-observations@1, frame sha256:af3b88c6..., the frame of release a8717c2f...). It holds the FELLS-1
  facts plus 133 photo facts on 25 buildings: 117 new, 16 replacing an older fact of the same name. The replaced
  value and source are kept in the fact's `note`.
- Per-building reading notes: `<data>/derived/fells3_photos_2026-12-08/photo_readings.json`. For each building:
  image ids and capture dates, how the match was checked, confidence, and what the schema cannot express.
- Strict loader (`facade.load_observations`): PASS. 668 buildings; 822 OPEN and 453 PRIVATE facts kept. Open-only
  drops all 453 PRIVATE facts, including every photo fact (LOCAL-MEASURED).
- Fail-closed check on edited copies: an unknown fact, a missing licence class, a bad shutter colour, a wrong frame
  and 9 stoop steps are each refused (LOCAL-MEASURED).
- Licence: every photo fact is licence_class PRIVATE.
  - Licence text: CC BY-SA 4.0. Creator, image id and capture date are in `attribution`, and `ids` holds
    `mapillary:<id>`.
  - File source `mapillary` is declared PRIVATE, so `fact_class` stays PRIVATE.
  - Whether share-alike reaches facts read by eye is unresolved.

## 2. Coverage (priority stretch first)
Priority stretch: Thames Street from Broadway to South Ann Street, route s about 338-535 m.
- North side, west to east, 17 buildings: 0862, 0859, 0860, 0495, 0436, 0435, 0437, 0413, 0414, 0416, 0415, 0422,
  0430, 0421, 0426, 0418, 0428.
  - Every facade in the run was matched in order from the corner at Broadway to the corner at South Ann Street.
  - Checks used: the side gap after number 1704, the address number 1700, a tavern sign on 1702, and widths and
    heights against the released footprints.
  - 0416 and 0415 are one six-bay facade over two released buildings.
- Water side: 0003, the pier building, with medium confidence.
- Photos: the 2018-04-08 panorama sequence; waterfront views from 2020-01-20 and 2020-01-22.
  - Newer photos of the north row exist only as forward-looking 2020 views, which were not used for facts.
- Rest of the route (Broadway), 7 buildings: the two market sheds 0185 and 0054, plus 0561, 0552, 0553, 0554 and
  0549.
  - The shed facts prefer the 2020 photos: the north shed has a black annex and the south shed was rebuilt in wood.
- Not done:
  - Broadway west side south of 616 (0558-0224);
  - the 700 and 800 blocks (0633-0609);
  - 0864 and 0865 at the Broadway and Thames corner;
  - the east side of Broadway;
  - Thames east of South Ann Street;
  - 0863, 0861 and 0480 (Broadway fronts next to the square). Their match was not certain, so they have no facts.
- Facts used: wall (material and rgb), floors, shop, frame, zones, houses (width and bays fixed so the generator
  does not split a single house), shutters, cornice, lintels, arches, course, awning, and `balconies: none` on
  every observed building (none were seen).
- Wall rgb: the median of hand-picked wall patches in the crops, by colour family (LOCAL-MEASURED pixels on an
  uncalibrated camera, ESTIMATE as albedo). Three exceptions:
  - 0437: set to white by eye (the shaded sample would snap to grey).
  - 0003: by eye, because it is backlit.
  - 0413, 0422, 0428: no usable colour, so no rgb.
- Floors that disagree with older facts:
  - 0561: 3, replacing Maryland parcels 4.
  - 0554: 2 plus a dormer, replacing parcels 3.
  - 0862: 3 (2 brick storeys plus a glazed rooftop storey), replacing parcels 2.
- Pose quality: Mapillary panorama headings were off by up to about 18 deg on Broadway and positions by metres
  (LOCAL-MEASURED by eye against released walls). Matching therefore relied on order and landmarks, not on
  projection alone.

## 3. Waterfront (not expressible in the facade schema; readings for a later task)
Seen in 2020-01-20/22 photos at the foot of Broadway and at South Ann Street, and in the 2018 panoramas (OBSERVED by
eye):
- Thames Street and the square carriageway: Belgian block (granite sett) paving, with old rail tracks set in the
  setts in front of the pier.
- Sidewalks and the plaza: red brick; granite kerbs.
- Water edge: a low bulkhead with stone coping, with no continuous railing seen. A short low metal railing stands
  at the South Ann Street end.
- Lamps: black cast-iron posts with lantern heads, in a regular row along the water edge and in the square.
- Bollards: short black posts in a row along the pier front and the square edge.
- Also present: benches, planters, and glass-walled restaurant patio enclosures on the west side of the square.
- The pier front has café furniture under the giant arch, and tall banners on the upper colonnade.

## 4. What the schema or generator cannot express, ranked by harm to recognisability (DEDUCED from the readings)
1. Pier building massing and order: the giant ground-storey arch, the stone colonnade, end pavilions, attic and
   parapet. It is the landmark of the stretch, and the facts give only brick, round arched windows, stone lintels
   and a course.
2. Waterfront hardscape (section 3): setts, brick paving, the bulkhead edge, lamp rows and bollards. These are
   compiler or street-furniture work, not facade work.
3. Roof forms and dormers: dormers (0421, 0426, 0428, 0553/0554), pitched front slopes, gambrel and saltbox roofs.
   The released walls are flat-topped, and the generator owns no roof geometry.
4. Paint colours outside the palette: teal and turquoise (0413 has no fact; 0421 snaps to painted blue), yellow
   (snaps to painted cream), and pale pink soft brick. A few more observed-only painted entries would fix most of
   it.
5. Market shed specifics:
   - the tall blind round-arch arcade and corbel cornice of the north shed;
   - its 2020 black annex: two materials along one wall cannot be expressed except through house spans;
   - the south shed's wood cladding and deep canopy on posts (approximated by a black awning run).
6. Shopfront character: painted wooden storefronts with pilasters and sign boards, in black, blue-grey, cream and
   teal. Only the generic shops exist.
7. One facade over two released buildings (0416 and 0415), and 7+ bays on one house (0862). Houses allow at most 4
   bays.
8. Minor items:
   - Formstone was not seen in this stretch;
   - Flemish bond;
   - window boxes;
   - ghost signs (Broadway 0558);
   - the glazed rooftop railing (0862).

## 5. Builds and renders (LOCAL-MEASURED)
- Two builds, same flags as FELLS-1 plus `--level o3e_fellspoint_3test --no-zip`, on release a8717c2f...:
  - before: FELLS-1 facts → `<data>/out/fells3test_before`
  - after: merged file → `<data>/out/fells3test`
- Both ran on the same adapter tree, which includes FELLS-2's uncommitted edits. Code hashes:
  `<data>/build/tmp/fells3/code_{before,after}.sha256`, identical. Command: `<data>/build/tmp/fells3/build.sh
  before|after`.
- Both builds:
  - build exit 0;
  - references OK, route pass;
  - facade lane clearance pass;
  - `run.py check --obstruction` exit 0. Outputs: `<data>/out/fells3_check_{before,after}.txt`.
- After build: 403 PRIVATE facts applied (before: 282). Every photo fact on the 25 buildings was applied except
  `floors` on 9 buildings: 0003, 0054, 0185, 0413, 0414, 0421, 0553, 0554, 0561.
  - The fit refused those counts against the released eave, and the fitted value stands (DESIGN.md 15.1, by design).
  - So the pier still gets 4 drawn storeys, and the dormer houses get 3.
- Defect found and fixed in the data:
  - 0413 (released eave fits one storey of 9.2 m): an observed `shop` became an 8.3 m door and a 7.9 m shop
    opening.
  - The `shop` fact was removed from 0413 (noted in its reading), and the after build was rerun.
  - Generator gap: shop and door heights follow the ground storey with no upper bound.
- Before/after renders of the priority stretch: `<data>/derived/fells3_photos_2026-12-08/renders/*_before_after.png`.
  - Views: north_row_west, north_row_mid, north_row_east, pier, thames_eastbound, square_from_water.
  - Renderer: tools/beamng/render_package.py, flat colours, not the game.
  - Camera list: `<data>/build/tmp/fells3/views_extra.json`.
- Seen in the renders:
  - the yellow corner building and the white painted fronts now appear;
  - shutters appear on 1702 and 1704;
  - the random blue house in the middle of the row is gone;
  - the pier gets round-arched upper windows and a course.
- Still wrong in the renders:
  - pier storey count and massing;
  - 0413 is almost blind (one tall storey);
  - a striped band across the pier front appears in both builds (pre-existing, not caused by these facts).
- Work files: scripts s1-s12, crops and maps under `<data>/build/tmp/fells3/` (crops are derived from CC BY-SA
  photos: keep them out of the repository). Deletable except s12_facts.py, which writes the facts file.

## 6. Caveats
- One reader, by eye, using one photo sequence (2018) for most facts. No second annotator, so agreement is not
  independent.
- Real Property years of 2015 on the historic-front Broadway houses (0552, 0553, 0549, ...) push the generator to
  the modern family. Photo facts cannot override a register year, so they only add `balconies: none` and the facts
  above.
- 134 to 133 photo facts after the 0413 change: 117 new, 16 replaced. File sha256 ed6274a2...3f9f.
- One 2024 photo in the download shows an indoor private event. It was not used, and nothing from it was recorded.
- Next steps:
  - finish Broadway (the 700 and 800 blocks are densely covered by 2018 panoramas every 6-10 m);
  - the Broadway corner buildings 0864 and 0865;
  - a second reader for the priority stretch.
- Pose offsets: the per-sequence heading correction (-18 deg on Broadway, 0 on Thames) was judged by eye.
