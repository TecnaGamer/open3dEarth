# FELLS-5 final: waterfront and ground of the priority stretch, from a data file (implementer), 2026-12-08

Role: implementer. Model: Claude Opus. Nothing committed. `<data>` = the data root. Labels as in AGENTS.md. Design
note: `compiler/adapters/beamng/DESIGN_FELLS5.md`. Coordinator follow-ups handled in the same task: measured surface
colours and variation (section 3), the s 435 "paving patch" (section 4). ownership_exact.py, validate/policy.py,
facade.py and facade_tex.py are untouched. No downloads.

## 1. What was built (opt-in `run.py build --waterfront <spec.json>`)
- New module `compiler/adapters/beamng/waterfront.py`. One data file (kind `o3e-waterfront@1`, licence class
  declared) drives everything. Items are keyed by OSM id (through the release's `external_keys`) or by WGS 84
  position (through the release's own coordinate record), so the file works on any release of the area. No
  coordinates, ids or place names in code. Every item carries a label (OBSERVED, PUBLISHED, LOCAL-MEASURED, INFERRED,
  ...), and the build report repeats it per object (`waterfront.objects`).
- Paving: overrides handed to `road.RoadLook` (still the one owner of the drawn surface): walk features by OSM key,
  unclassified ground by polygon (OSM area or photo-read polygon). A swap of the released triangles, no copies,
  collision unchanged.
- Rails: OSM `railway=disused|abandoned|tram` ways, gauge only from the `gauge` tag (a way without it is not drawn,
  counted), two rail heads with grooves, flush (+12 mm), only where the released carriageway is.
- Lantern lamp posts (black cast iron, lantern head; INVENTED shape), bollards (OSM nodes, and OSM bollard ways as
  rows at a 2 m ESTIMATE spacing), benches (OSM, backrest tag; facing the water within 8 m, INFERRED), a short low
  railing (photo-read). Each has a closed collision proxy (METAL/WOOD). Objects in the lane envelope are not built;
  everything the module makes then goes through `check.route_obstruction` and the build refuses on any hit.
- Granite coping along the top edge of the released bank wall (band on the land side + face over the wall top),
  visual only.
- Water: harbour look (dark green-grey, low roughness, tileable ripple normal map) instead of the saturated blue.
  Visual only; water stays non-collidable.
- Without the flag nothing runs (test with a raising stub; Fells and Rotterdam identity in section 6).

## 2. Data file (PRIVATE; never in the repository)
- `<data>/derived/fells5_waterfront_2026-12-08/waterfront.json`, written by `<data>/build/tmp/fells5/s1_spec.py`
  (photo ids, creators and dates per item; CC BY-SA 4.0 photo facts, ODbL OSM).
- Open data first: lamps (OSM street_lamp, 32 in scope), bollards (2 nodes + 2 bollard ways), benches (17), rails
  (2 ways, 247.6 m drawn), street-side parking areas tagged sett (2 OSM areas).
- From photos (read by eye, 2016-05-07, 2018-07-22, 2020-01-20/22):
  - lamp style (lantern posts at the plaza and along the water);
  - a row of 5 lantern posts on the east kerb of South Ann Street south of Thames (existence OBSERVED; positions
    INFERRED, 14 m spacing ESTIMATE);
  - red brick on 6 walk ways (Thames north sidewalk, the corner at Broadway, the water-edge walk, Broadway west
    sidewalk x2, the Broadway median walk); OSM says paving_stones or nothing there;
  - the brick plaza at the foot of Broadway (polygon, extent INFERRED);
  - setts on the pier forecourt (polygon, extent INFERRED);
  - the railing at the South Ann Street end (position low confidence).
- `not_placed` in the file lists what was seen but not positioned (lamps along the basins' north edge, bollards by
  the west basin, tall street-light poles on Thames north side).

## 3. Measured colours, variation, relief (coordinator follow-up)
- Method (`<data>/build/tmp/fells5/s4_colours.py`, results `colours.json`):
  - patch medians in linear sRGB (5-95 % luminance) on 9 photos (soft light 2016-05-07, overcast 2018-07-22);
  - patches chosen by eye and checked by cropping (a first brick patch was mostly setts and was replaced);
  - exposure anchored on concrete = 0.30 albedo (ESTIMATE) in the two 2016 photos; other photos are white-balanced
    and exposed so their setts match; then the setts are taken as neutral grey (ASSUMPTION) to remove the cameras'
    colour cast.
  - LOCAL-MEASURED pixels on uncalibrated phone cameras; ESTIMATE as albedo.
- Results (linear albedo):
  - sett (0.241, 0.241, 0.241), per-photo luminance spread 0.16;
  - brick (0.326, 0.171, 0.175), 3 photos, spread 0.16;
  - concrete sidewalk (0.310, 0.297, 0.296): luminance is the anchor, only the chromaticity is measured;
  - granite kerb (0.241, 0.240, 0.224): one photo, low confidence;
  - asphalt (0.119, 0.128, 0.135): 2 photos, with dark repairs.
  - Before: the procedural sett albedo was 0.20, the US sidewalk 0.36, and the asphalt set's mean (0.175, 0.177, 0.181).
- Code (road.py):
  - Looks with a measured colour are drawn by `varied_maps`: 2048 px over 4 (sett, brick) or 2 (sidewalk) base
    periods; low-frequency patches periodic over the tile; per-stone or per-panel tone; joints; micro relief. The
    mean is matched to the measured colour.
  - The kerb atlas stone takes the kerb colour.
  - The asphalt set file in the package is rescaled to the measured mean, and the asphalt gutter grime uses the same
    factor (no seam).
  - Without colours in the file: exactly as before.
- Relief check (normal-map tilt; `swatches.png` and `swatches.png.json`):
  - sett: mean tilt 11.1 -> 13.0 deg; share above 5 deg 0.47 -> 0.70;
  - brick: 6.1 -> 8.2 deg; 0.30 -> 0.44;
  - sidewalk: 0.9 -> 2.1 deg; 0.04 -> 0.04 (concrete is flat; joints carry the relief).
  - Lit swatches show domed setts and panel joints. Not checked in game.
- Not done: wear along wheel paths. Look UVs are world-anchored per feature, so a texture cannot know where the wheel
  paths are; this needs a per-vertex mask or a second UV set.
- The pale CC0 `paving_block` palette walks that photos did not cover stay as released.

## 4. The s 435 "paving patch" (in-game report)
- Found (LOCAL-MEASURED on release a8717c2f): it is not an overlapping feature. A 0.25 m raster over the area finds
  no point with two released surfaces.
- What it is: at s 435 the unclassified ground between the Thames Street carriageway and the pier's service drive
  (way/1017840294, sett) was drawn as US concrete slabs (FELLS-2 country default, INFERRED). Granite kerb bands ran
  along both carriageway edges (soil neighbour -> kerb rule). From the kerb camera this reads as a flat slab patch
  across the setts with a raised-looking straight edge.
- Fix (data-driven, opt-in, so the default output stays identical):
  - the two OSM street-side parking areas tagged surface=sett (PUBLISHED) and the pier forecourt (OBSERVED setts,
    extent INFERRED) become sett ground;
  - road.py no longer draws a kerb where the neighbouring ground is declared to be the carriageway's own surface
    (85.5 m of edge in the after build).
- Residual: the same mechanism is not applied by default. A general rule (ground between two sett carriageways
  continues the setts) would change the default output; left for a decision.

## 5. Builds, checks, renders (LOCAL-MEASURED)
Script with every step: `<data>/build/tmp/fells5/run_fells5.sh before|after|place3|render|render_after|ident|ident_mine`.
- Flags (both builds): FELLS-2 flags with the FELLS-3 facts file, `--road-look granite_curb --daylight --drop-trees
  all --no-zip`; after adds `--waterfront`.
- before `<data>/out/fells5_before`, after `<data>/out/fells5_after` (release a8717c2f):
  - build exit 0; references OK; route pass;
  - `run.py check --obstruction` exit 0 (0 gaps, 0 steps);
  - waterfront lane clearance pass (3,542 candidates, 0 hits); 1,190 collision triangles added.
  - Code hashes: `code_{before,after}.sha256`.
- place3 `<data>/out/fells5_place3` (release fb6b5cc0, the larger one; script `run_place3.sh`):
  - the same file, without the FELLS-3 facade facts (they are bound to the a8717c2f frame, and the first attempt
    was refused on that, as designed);
  - build exit 0; references OK; route pass; `check --obstruction` exit 0 (0 gaps, 0 steps);
  - identical waterfront counts: 37 lamps, 60 bollards, 17 benches, 1 railing, rails 247.6 m, coping 450.1 m,
    6 walk and 4 ground overrides, 85.5 m of kerb dropped (keys by OSM id, not by feature number).
- Renders (tools/beamng/render_package.py: flat colours = texture means, not the game; no relief or variation
  visible in it): `<data>/build/tmp/fells5/pairs/*_before_after.png`. Views (`views.json`):
  - plaza_from_corner, plaza_from_thames_west, plaza_water_edge, lane_by_west_basin;
  - thames_east_start, thames_mid, thames_east_end, ann_street_south;
  - s435_pier_forecourt, broadway_median, broadway_square_south.
- Seen in the renders:
  - the rails in the setts along Thames Street, with the turnout near Broadway;
  - brick sidewalks and the brick plaza instead of pale slabs;
  - lantern posts at the plaza, along the west basin and on South Ann Street;
  - dark water instead of saturated blue;
  - s 435: the pale wedge across the setts is gone, and the setts run to the pier front;
  - the asphalt on Broadway is darker (measured mean).
- Caveat: facade.py and facade_tex.py changed between the before and after builds (FELLS-4's work, see the code
  hashes). Facade differences in the pairs are not mine.

## 6. Byte identity (default paths)
- Pairs: HEAD adapter vs HEAD plus my four files (build.py, road.py, run.py, waterfront.py); HEAD facade.py on both
  sides, so FELLS-4's edits do not enter.
- Fells default flags (FELLS-2 set, no `--waterfront`) and the Rotterdam demo35 flag set: `diff -rq` is empty for
  both (exit 0; LOCAL-MEASURED). The mine side was rebuilt with the final code (`run_fells5.sh ident_mine`).
- Diffs: `<data>/build/tmp/fells5/ident_diff_{fells,rot}.txt`; code hashes `ident_code_final.sha256`.

## 7. Tests
- `compiler/tests/test_fells5.py`, 13 tests, OK. They cover:
  - overrides through RoadLook: swapped, not copied; route floor unchanged;
  - surfaces need `--road-look`; a carriageway key is refused;
  - rails only on the carriageway; gauge never guessed;
  - objects, collision and the lane gate; the gate fires when the pre-filter is defeated (fail-first);
  - the default path is untouched; determinism;
  - fail-closed spec cases (kind, licence, label, kind, look, polygon, water, colour range, colour key, sha);
  - measured colour = texture mean, 2048 px, relief share, patches, kerb tint;
  - no kerb where the ground is declared the same surface;
  - asphalt set tint; coping on the land side; water texture.
- Fail-first (`<data>/build/tmp/fells5/failfirst_*.txt`):
  - HEAD: import error;
  - HEAD with the new road.py and waterfront.py but HEAD build.py and run.py: 6 failures and 2 errors of 13.
- Also OK after the change: test_fells2, test_road1, test_demo13, test_fells1, test_demo2, test_demo22, test_demo10.

## 8. Exact commands (repository root; D=<data>; PY=$D/envs/py/bin/python)
```
$D/build/tmp/fells5/run_fells5.sh after        # build + check --obstruction (logs build_after.log, check_after.log)
$D/build/tmp/fells5/run_fells5.sh place3
$D/build/tmp/fells5/run_fells5.sh render       # before + after views; then s3_pairs.py composes pairs/
$D/build/tmp/fells5/run_fells5.sh ident        # HEAD vs HEAD + FELLS-5 files, Fells default + Rotterdam demo35
O3E_TEST_TMP=$D/build/tmp nice -n 19 $PY -I -B -m unittest discover -s compiler/tests -t . -p test_fells5.py
$PY -I -B $D/build/tmp/fells5/s4_colours.py    # colours (cwd $D/build/tmp/fells5)
$PY -I -B $D/build/tmp/fells5/s1_spec.py <release a8717c2f> $D/raw/osm_fellspoint_2026-12-08/overpass.json \
    $D/raw/mapillary_fellspoint_2026-12-08/manifest.json $D/derived/fells5_waterfront_2026-12-08/waterfront.json
```
The after build:
`run.py build --release <a8717c2f> --out $D/out/fells5_after --materials $D/raw/materials --route
compiler/adapters/beamng/routes/fellspoint_fells1.json --facades midatlantic_rowhouse --facade-observations
$D/derived/fells3_photos_2026-12-08/facade_observations.json --road-look granite_curb --daylight --drop-trees all
--no-zip --waterfront $D/derived/fells5_waterfront_2026-12-08/waterfront.json --level o3e_fellspoint_5`.
It runs under `flock -w 900 /tmp/o3e-heavy.lock nice -n 19 timeout 5400 prlimit --as=8000000000`, 2 threads.

## 9. Files changed
- New: waterfront.py, DESIGN_FELLS5.md, compiler/tests/test_fells5.py, handoffs/FELLS-5-1.md, this file.
- Edited:
  - road.py (overrides, kerb seam, measured colours, varied_maps, gutter tint);
  - build.py (flag, water swap, waterfront build, set tint, README);
  - run.py (flag);
  - docs/ROAD_LOOK.md section 10.

## 10. Residuals and caveats
- One reader, by eye; photo poses are off by metres, so photo-read positions are INFERRED.
- The colour calibration rests on two assumptions: concrete = 0.30 albedo, and neutral setts. The per-photo spread
  is large (0.16 in luminance).
- Flat-colour renders cannot show relief or variation. Not seen in game.
- The water look relies on the game's environment reflections (HYPOTHESIS until seen in game).
- Lantern heads are not emissive. The benches' facing is INFERRED.
- Ground polygons swap whole terrain triangles by centroid (about 2 m triangles), so their outlines are jagged.
- Collision ground types are unchanged (visual swap only), as in FELLS-2.
- Granite kerb height is KERB-1's (the road.py face path is unchanged and still drawn where the release has a step).
- The gutter blending into the asphalt is unchanged: on the asphalt part it now uses the measured asphalt colour.
