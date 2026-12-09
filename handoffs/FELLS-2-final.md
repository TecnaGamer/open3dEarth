# FELLS-2 final: ground, road and level look (o3e_fellspoint_2), 2026-12-08

Role: implementer. Nothing committed. `<data>` = the data root. Labels as in AGENTS.md. Design note:
`compiler/adapters/beamng/DESIGN_FELLS2.md`. Everything is on the opt-in `--road-look` path except finding 4
(facade style). No compiler file touched (ownership_exact.py, validate/policy.py unchanged). No downloads.

## 1. Findings and fixes
1. **granite_curb crash** (`road.py _edge_material`). The kerb atlas required the gutter set's repeat to divide the
   kerb period (granite 6.0 m over a 1.1 m set). The same bug also hit `concrete_kerb` (4.0 m) on any 1.1 m set.
   Fix: whole gutter repeats per kerb period (round, at least 1). The gutter grain is scaled to fit, by at most 15 %
   (`GUTTER_STRETCH_MAX`, ESTIMATE). Beyond that the build still refuses. The scale is reported
   (`road_look.gutter_grain_scaled`). Fells Point: `o3e_v_road_edge_granite_curb_concrete` 1.0909 (LOCAL-MEASURED).
   Whole multiples are unchanged.
2. **Bare soil.** What the release carries (LOCAL-MEASURED, release a8717c2f):
   - Terrain is 25 tile features, all `material=ground` ("DTM ground not owned by another level-0 feature"), drawn
     as soil: 70.3 k m2, i.e. every m2 that is not road, building or water.
   - Footways and cycleways are class `road` with `osm_highway` and the OSM `osm_surface` tag. The compiler sets
     their material by a default (`walk_default(pavement)` = paving_block, `walk_default(bike_path)` = asphalt_red)
     whatever the tag says.
   - Dropped by the compiler and needed (inside the box): `landuse=grass` 1 area (43 m2), `place=square` (2,469 m2,
     the square at the water), `amenity=parking` 17 (two tagged sett), `man_made=pier` 14 (largest 7,527 m2),
     `leisure=*`, `area=yes` highways.
   - NOT added. Each would be a new level-0 area class with new ownership splits of the terrain tiles, not small.
     Consequence: the 43 m2 grass lot is drawn paved; the piers and parking lots are drawn as whatever ground/rule says.
   Fix (adapter, visual only, one decision owner `RoadLook.surface_parts`):
   - Walk and cycle ways: a mapped OSM surface wins (OBSERVED): concrete -> US sidewalk panels (other countries:
     the concrete palette entry), asphalt -> asphalt, paving_stones -> paving_block, sett/cobblestone -> sett,
     brick(s) -> brick, wood -> boards. Untagged or `paved` -> country default (US: sidewalk; INFERRED). A country
     without a rule keeps the released material.
   - Unclassified ground (`material=ground` only; classified terrain such as BGT grass/yard is never touched) in a
     built-up area -> the surface of the nearest walk way within 4 m when it is a paving (sidewalk, sett, brick,
     paving_block, concrete), else the country default (US sidewalk). All INFERRED.
     Built-up = buildings plus released road/walk surfaces cover at least half of the land in the 120 m square
     around the triangle (1 m raster; ESTIMATES). Below that it stays soil. Grass only where the release maps it.
   - The 60 m window first tried left 14.0 k m2 soil, including the square at the water (share 0.39 there). With
     120 m: 3.9 k m2 soil remains; the square's share is 0.66 (LOCAL-MEASURED). 160 m would leave 1.0 k m2.
     120 m (about two city blocks) was chosen; it is an ESTIMATE, not calibrated on any other place.
   - New generated looks: `sidewalk` (CC0 concrete grain, 5 ft panels, tooled joints, per-panel tint) and `boards`
     (procedural timber). ESTIMATE sizes, INVENTED tint.
3. **Red cycle asphalt** outside NL: `o3e.mat.asphalt_red` is kept only when the country is NL
   (`RED_CYCLE_COUNTRIES`), and kept when the country is unknown. Elsewhere: by surface tag, else the walk default
   or asphalt. The Fells promenade cycleways are tagged paving_stones (4) and wood (2): now paving_block and boards.
   Compiler residual: the generic profile's `walk_default(bike_path)` is Dutch and ignores the surface tag.
4. **Balconies were guessed.** All 1,741 came from the random family draw: modern 0.4 (1,468 balconies on 32
   buildings), postwar 0.55 (273 on 5). masonry_old already had 0. midatlantic_rowhouse now overrides postwar and
   modern with balcony 0.0. The draw still consumes the same random number, so no other draw shifts. An observed
   balconies fact still places them. Side fix: `_layout_bands` tested "modern" by object identity; it now
   also recognises a style set's override. Fells build: balconies 0, balcony doors 0 (they became windows).
5. **surface_look swap.** The ROAD-2 sett/brick overlay (a lifted copy) is removed. Each released triangle is
   drawn once, with the decided material. Sett and brick now apply to every tagged feature, not only the route
   corridor.

## 2. Evidence
- Tests: `compiler/tests/test_fells2.py` (9).
  - Fail-first on a `git archive HEAD` tree (8fdd8db) with granite_curb: 6 failures and 2 errors
    (`<data>/build/tmp/fells2/failfirst_head.txt`).
  - With `auto` instead of granite (so the crash does not mask the rest): 5 failures and 3 errors
    (`failfirst_head_auto.txt`). These include the overlay duplicate (14,740 drawn vs 13,990), no sidewalk, red
    drawn, and postwar balcony 0.55. HEAD also crashed `concrete_kerb` on a 1.1 m set.
  - The one guard test (a far-off gutter period still refuses) passes on both, as it must.
- Updated `test_road1` (overlay test -> swap test; 16 OK).
- Also OK on the working tree: test_demo2, 6, 9, 10, 12, 13, 14, 16, 19, 20, 22, 23, 28, 29, 30, facfp, fells1,
  use1. test_demo23 first failed on my identity fix (a Facades built by `__new__` has no style); fixed, now OK.
- Fells build: see section 3. Rotterdam identity: see section 4.

## 3. Fells Point level (LOCAL-MEASURED)
- Package: `<data>/out/fells2/`. Zip `o3e_fellspoint_2.zip` 102 MB, sha256 61bead63...6a3b. Also package/,
  route.json, cameras.json, check_report.json, build_report.json, README.md.
- Release a8717c2f (REV4). Flags: granite_curb, `--facade-observations-open-only`.
  - Evidence was regenerated for this release: `<data>/derived/fells2_evidence_2026-12-08/facade_observations.json`.
  - 764 OPEN facts used, 0 PRIVATE (`buildings_with_private_facts` 0).
- Size: 16 tiles, 1,745,622 visual triangles (FELLS-1: 1.79 M; no balconies, no overlay), 216,880 collision triangles.
- `run.py check --obstruction`: exit 0. References OK, 3 wheel lines with 0 gaps and 0 steps, obstruction pass.
  The check is unchanged.
- Facades: 0 balconies, 0 balcony doors (FELLS-1: 1,741 each).
- Road look: kerb 6,456 m, gutter 4,565 m.
- Surfaces drawn (m2):
  - sidewalk: concrete-tagged walks 3,717 (OBSERVED); untagged walks 3,883 (INFERRED);
  - ground, sidewalk: 46,131 by country default and 11,657 continuing a walk (INFERRED);
  - ground, paving_block: 8,094 continuing a paving_stones walk (INFERRED);
  - ground, sett: 491 (INFERRED);
  - sett: 11,301 (OBSERVED);
  - paving_block: 1,060 (OBSERVED);
  - asphalt walks: 128;
  - boards: 27.
- Soil left: 3.9 k m2 of 70.3 k. Where: a lot at the west box edge, where the window is clipped, and a strip along
  the pier edge. asphalt_red: none.
- Renders (flat colour, my rasteriser, not the game): `<data>/build/tmp/fells2/render_v2/`.
  - Contents: top.png, top_small.png, cam01-10, sheet0-2.
  - The street views show light sidewalks and a paved median and square; no brown ground at street level; no
    balconies.
  - In flat colour sett looks like asphalt (similar mean albedo).
  - The first build, with a 60 m window: `<data>/build/tmp/fells2/v1/` (soil patches incl. the square).

## 4. Rotterdam demo35 identity (LOCAL-MEASURED)
- Release da5521ef. The demo35 flag set from FELLS-1 run_all2.sh, `--road-look` auto.
- Sides: HEAD 8fdd8db adapter vs HEAD plus my final beamng *.py. Both exit 0, route pass.
- `diff -rq` over package, reports, README and layouts: empty (`ident_diff_final.txt`; an earlier pair before the
  last constant change: `ident_diff.txt`, also empty).
- Code hashes: `ident_code_final.sha256`. They equal the working tree and the final Fells build (`fells_code.sha256`).
- Why it holds: NL country, classified BGT terrain and no osm_surface, so no surface decision. Integer gutter repeats.
  temperate_brick facades are unchanged.
- Outputs: `<data>/out/fells2_ident/` (1.1 GB, deletable).

## 5. Exact commands (repository root; D=<data>; PY=$D/envs/py/bin/python)
Script with every step: `$D/build/tmp/fells2/run_fells2.sh [evidence|fells|ident|mine]`.
- evidence: place_evidence facades, as FELLS-1 section 8, `--release` = the REV4 release, out
  `$D/derived/fells2_evidence_2026-12-08/`.
- fells: build, then check.
- ident: the HEAD and working-tree Rotterdam pair.
- mine: re-runs only the working-tree side.
- Heavy steps run under `flock -w 900 /tmp/o3e-heavy.lock nice -n 19 timeout 5400 prlimit --as=8000000000`, with
  2 threads.
```
$PY -I -B compiler/adapters/beamng/run.py build --release $D/out/rev4/fells_final/releases/a8717c2f786065c9d98297dd962e5b003d17a092110b15cbb1b2a4a797b16ed2 \
  --out $D/out/fells2 --materials $D/raw/materials --route compiler/adapters/beamng/routes/fellspoint_fells1.json \
  --facades midatlantic_rowhouse --facade-observations $D/derived/fells2_evidence_2026-12-08/facade_observations.json \
  --facade-observations-open-only --road-look granite_curb --daylight --drop-trees all --level o3e_fellspoint_2
$PY -I -B compiler/adapters/beamng/run.py check --package $D/out/fells2/package --route $D/out/fells2/route.json --obstruction
$PY -I -B tools/beamng/render_package.py --out $D/out/fells2 --dest $D/build/tmp/fells2/render_v2 --top-m 0.3
O3E_TEST_TMP=$D/build/tmp nice -n 19 $PY -I -B -m unittest discover -s compiler/tests -t . -p test_fells2.py
```
Files changed by me:
- road.py, build.py, facade.py;
- tests: test_road1.py, new test_fells2.py;
- docs/ROAD_LOOK.md section 9;
- new DESIGN_FELLS2.md;
- this handoff.
Other modified files in the tree (scene_osm.py, terms, DESIGN_PLACE2.md, test_place2.py, VIEW-1 files) belong to
other agents.

## 6. Not done / residuals
- Collision ground types are unchanged (visual only, invariant I1): a sidewalk drawn as concrete still has the
  release's soil (DIRT) or paving (COBBLESTONE) ground type.
- Dropped OSM areas (section 1.2) need a compiler change: a level-0 area class from landuse/leisure/amenity/place/
  man_made with its own material. Until then, the grass lot is paved and the piers follow the DTM ground.
- The built-up share (0.5 in 120 m) and NEAR_WALK_M (4 m) are ESTIMATES set on one place. A suburban or rural US
  release has not been tried.
- OSM `paving_stones` stays the grey paving_block set. Many Fells Point sidewalks are red brick in reality, but OSM
  says paving_stones there, and no brick tag exists in the box. The real colour needs photos (FELLS-3).
- My renderer is flat colour (texture means): the sidewalk joints, sett and boards patterns are not judged; not seen
  in game.
- `Belgium` and others with red cycle paths are not in RED_CYCLE_COUNTRIES (the task said NL only).
