# FELLS-7 final: curb step that reads, polygon edges, brick colour, quay/pier cause, README text (2026-12-09)

Role: implementer. Model: Claude Opus (one read-only Sonnet sub-investigation for item 3). Nothing committed.
`<data>` = the data root. Labels as in AGENTS.md. Checkpoint: handoffs/FELLS-7-1.md. Design note: docs/ROAD_LOOK.md 12,
DESIGN.md 21 (last bullet). Private local build: PRIVATE photo facts are in the level; nothing private in the repo.

## 1. Level (LOCAL-MEASURED)
- `<data>/out/fells7/`: `o3e_fellspoint_4.zip` (sha256 3298eab1...b620), package/, reports, README.md. Logs
  `<data>/out/fells7.{build,check}.log`. Same inputs as FELLS-6 except the waterfront file (section 4).
- Build exit 0: 25 tiles, 2,273,811 visual / 437,373 collision triangles (collision identical to FELLS-6).
- `run.py check --obstruction`: exit 0; 3 wheel lines 0 gaps, 0 steps (max |dz| 0.021 m); obstruction pass,
  0 hits of 6,488 candidates. No gate touched.
- Viewer: `<data>/viewer/o3e_fellspoint_5/index.html` (same spots as FELLS-6).
- Renders: `<data>/build/tmp/fells7/render/` (10 route cams + 11 waterfront views); before/after pairs (FELLS-6 left,
  FELLS-7 right) `<data>/build/tmp/fells7/pairs/`.

## 2. Curb step (item 1), road.py + build.py hook
- Released curb walls (class `kerb`, 23,914 vertical triangles) are swapped to ONE material
  `o3e_v_road_kerb_step_granite_curb` (`RoadLook.wall_parts`, called from `build._add_feature_visual` for non-up
  triangles of class `kerb`). Same triangles, collision untouched. v = height over the wall (0 foot, 1 top);
  u = arc length of the kerb chain it stands on (joints line up with the top band) for 14,274 triangles, along the
  wall itself for 9,640 (walls outside the 120 m road-look corridor, or ambiguous ends).
- Atlas (`kerb_step_maps`): kerb stone of the top band, face x0.72, foot grime to x0.55, light arris (top 10 %,
  x1.30); second row a dark 6 cm silt/contact-shadow strip that `strips` lays on the carriageway at the foot of every
  released wall (10,554 m); the gutter band there starts at -6 cm (no overlap). Kerb top band arris light (x1.25)
  instead of dark when the release has curb walls. All factors INVENTED, 6 cm ESTIMATE.
- Seen (flat-colour renders, pairs o3e_cam04, broadway_square_south): the curb now shows a dark face and foot line
  under a light top; before, the face was a thin light-grey line. NOT seen in game.

## 3. Jagged polygon edges (item 2)
- `RoadLook._split_at_polygons` (only when a data file has ground polygons): triangles whose outline crossings are
  cut by shapely (per polygon, first wins, plus the rest; constrained Delaunay), corners on the original plane
  (z, normals interpolated), no T-junctions on shared edges. Fells: 176 triangles cut into 554 pieces. Seen: the
  saw teeth in plaza_water_edge are gone (pair). Visual only.
- test_fells5's "swapped, not copied" check now compares area of the released surfaces (count may grow): a
  restatement of the same invariant (a copy adds area), not a weakening.

## 4. Brick colour (item 2b): measured handling checked
- road.py handling is as designed (`_match_mean`: texture mean = data-file colour). The data was the cause: FELLS-5
  brick (0.326, 0.171, 0.175) has B >= G -> salmon-pink from above. Raw photo patches all have B/G 0.77-0.81; the
  calibration's cross-photo per-channel white balance from setts (green-tinted 2018 sett patches, setts assumed
  neutral) lifted B. Oblique views also desaturate (sheen, joints): photo chroma is not albedo (DEDUCED).
- Fix in the data only: `<data>/derived/fells7_2026-12-09/waterfront.json` (sha256 11523cd4...e4) = FELLS-5 file with
  brick lin_rgb (0.3361, 0.1732, 0.1277): measured luminance x chromaticity of the CC0 brick set, label ESTIMATE
  (script `<data>/build/tmp/fells7/brick_colour.py`). Reads terracotta in renders. Real Fells brick hue not measured.

## 5. Quay edge / pier deck (item 3): documented, NOT fixed (no safe general mechanism in this task's scope)
- Cause (DEDUCED from LIDAR-1 `uses.json` + code paths): the largest pier's deck returns are 98 % lidar class 1, not
  class 2 (ground share 0.02), so the bare-earth 3DEP DEM has no deck there; the compiler drapes pier land on that DEM
  (terrain.py build_field, 2 m block mean, bilinear; scene_no.py build_ground), giving 0.88 m low and a smooth ramp
  toward the water edge (the west strip 1.6 -> 0.7 m: HYPOTHESIS, same mechanism). The one pier whose deck is class 2
  (share 0.68) agrees within 0.01 m. Bank wall top = ground field at the water boundary (scene_osm.py `_bank_wall_mesh`,
  `z_rule water_level_to_ground_field`); the 2 m block mean mixes hydro-flattened water cells: +0.83 vs lidar +1.51 m.
  OSM man_made=pier is not read (sources_no.py load_osm); six small piers are water.
- A fix needs a compiler change (owner PLACE): a lidar deck/edge input kind (as kerb_obs), a pier/deck area class with
  PREC and materials entries, bank wall top from a measured edge function, a new region revision and release, and
  re-keying of the id-bound inputs (shapes, facade facts). Adapter-side raising would break I1 (collision = release).

## 6. README (item 4)
- Generator `road.readme_lines` said "the release has no kerb step here" unconditionally. It now says the step is
  REAL (in the collision) when the build has released curb walls; old text otherwise (Rotterdam unchanged).

## 7. Identity and tests
- Rotterdam demo35 flag set: `diff -rq` of HEAD archive (`<data>/build/tmp/fells7/base_tree`) vs working tree output
  is EMPTY (`<data>/build/tmp/fells7/ident_rot.txt`, outputs `<data>/out/fells7_ident/rot_{base,new}`, deletable). The
  final shapely fix in `_wall_u` came after that run; it is on a path Rotterdam never enters (no class `kerb`).
- Fells output changes are intended (sections 2-4).
- compiler/tests/test_fells7.py: 9 OK. Fail-first on HEAD: 2 failures + 6 errors of 8 (`failfirst_base.txt`;
  behavioural: sett ground saw teeth outside the polygon, README "no kerb step"); the 9th (chains of mixed length)
  was added after the first real build crashed on it. Also OK: test_fells5 (13), test_fells6 (10), test_road1 (16),
  test_fells2 (9), test_fells1, test_kerb1, test_demo2, test_demo10, test_demo13, test_demo22
  (`<data>/build/tmp/fells7/tests_final.txt` + earlier runs). Full suite not run.
- `tools/check_public_text.py`: clean on every repo file I wrote.

## 8. Commands (repo root; D=<data>; PY=$D/envs/py/bin/python; heavy steps flock/nice 19/prlimit/2 threads in script)
```
$D/build/tmp/fells7/run_fells7.sh build check          # level into $D/out/fells7 + check --obstruction
$D/build/tmp/fells7/run_fells7.sh rot_base rot_new ident
$PY -I -B $D/build/tmp/fells7/brick_colour.py $D/derived/fells5_waterfront_2026-12-08/waterfront.json \
  $D/raw/materials/paving_brick_red/color.jpg $D/derived/fells7_2026-12-09/waterfront.json
$PY -I -B tools/beamng/render_package.py --out $D/out/fells7 --dest $D/build/tmp/fells7/render --cams all \
  --extra "$(cat $D/build/tmp/fells6/views_fells5.json)"
$PY -I -B tools/beamng/web_view.py --out $D/out/fells7 --release <kerb1 rel> --dest $D/viewer/o3e_fellspoint_5 <FELLS-6 spots>
O3E_TEST_TMP=$D/build/tmp nice -n 19 $PY -I -B -m unittest discover -s compiler/tests -t . -p test_fells7.py
```
Build flags = FELLS-6 section 7 with `--waterfront $D/derived/fells7_2026-12-09/waterfront.json`.

## 9. Files
Modified: compiler/adapters/beamng/road.py, build.py, DESIGN.md; docs/ROAD_LOOK.md; compiler/tests/test_fells5.py.
New: compiler/tests/test_fells7.py, handoffs/FELLS-7-1.md, this file.

## 10. Still wrong / not checked
1. Pier deck and quay edge still 0.7-0.9 m low, small piers water (section 5; compiler work).
2. Not seen in game: whether the face shading, light arris and 6 cm strip read from the driver seat in BeamNG
   lighting; whether the strip (gutter lift, 0.8 cm) flickers. Flat renders only.
3. 40 % of wall triangles (outside the corridor) have u along the wall: joints there do not line up with any top
   band (there is none outside the corridor either).
4. Brick hue is the CC0 set's, not measured; luminance from photos (ESTIMATE). Sett/kerb/asphalt colours unchanged.
5. FELLS-6 residuals unchanged (gable grids, low rear storeys, no trees, no roof objects, 69 dropped corner ramps).
