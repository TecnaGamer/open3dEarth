# FELLS-8 final: one level id per package; ground surfaces decided per pocket (no stair-stepped edges), 2026-12-09

Role: implementer. Model: Claude Opus. Nothing committed. `<data>` = the data root. Labels as in AGENTS.md.
Checkpoint: handoffs/FELLS-8-1.md. Design note: docs/ROAD_LOOK.md 13 (also DESIGN.md 21 bullet, DESIGN_FELLS2.md
note). The private build (photo facts) is only under `<data>`; nothing private is in the repo.

## 1. (A) Level id / packaging
- Cause (DEDUCED): build.py already took folder `levels/<id>/`, `<id>.zip`, the preview and the tile paths from the
  ONE `level` argument. The FELLS-7 script passed `--level o3e_fellspoint_4`; out/fells7 holds `o3e_fellspoint_4.zip`;
  the zip was renamed to `_5` after the build (game report: mountEntry o3e_fellspoint_5.zip, folder _4). Nothing
  checked a zip name against its folder.
- Gaps closed (build.py, check.py, run.py):
  - `check.level_identity(pkg_or_zip, level)`: zip name = its one folder `levels/<id>/`; nothing outside it; every
    member path, every `levels/<x>/` reference and every same-family id (o3e_fellspoint_<x>) in text members is <id>.
  - The build fails closed on any problem before the swap (temp dir removed).
  - `run.py check --zip <zip> [--level]`: exit 1 on a mismatch. On a copy of the game-tested zip (FELLS-7 zip renamed
    _5) it reports "zip name o3e_fellspoint_5.zip does not match its level folder levels/o3e_fellspoint_4/" (exit 1,
    `<data>/build/tmp/fells8/renamed_check.txt`).
  - The menu title of a place route carries the id: "Open3DEarth Fells Point street test (FELLS-4) [o3e_fellspoint_5]"
    (before: two installed Fells builds had the same title). The README says it and warns not to rename.
  - Package zips of another id in the out dir are removed (only zips whose members are all under levels/).
  - Ids outside `[a-z0-9][a-z0-9_]*` are refused. `run.py build` needs `--level` when the route names a place (the
    default was o3e_rotterdam_demo2).
- Residual: the Rotterdam title (no place in its route) has no id, to keep demo35 byte-identical.

## 2. (B) Stair-stepped brick edge near level (8, -208): real cause
- NOT the FELLS-7 polygon path and NOT the polygon data (the plaza polygon is 5-8 m further south, straight).
- The brick there is a brick FOOTWAY band (straight edges in the release) plus unclassified ground that took brick from
  the FELLS-2 rule "continues the nearest walk surface within 4 m". That rule used the nearest walk on a 1 m raster and
  coloured WHOLE ground triangles (about 2 m, DEM grid) by their centroid. Three sidewalk footways meet the band at
  right angles, so the nearest-walk boundary between them ran at 45 deg and the 4 m reach parallel to the band. On whole
  triangles both became the 2-4 m teeth (LOCAL-MEASURED on the release and the FELLS-7 package at that spot; per-triangle
  decision plots).
- Fix (road.py, `_ground_pockets`, `_cut_along`, `_ground_parts`), general, visual only:
  - ground is decided per POCKET (connected unclassified ground between released features, 346 in Fells);
  - its border is probed every 0.25 m for the feature beyond; change points are refined to 1e-6 m;
  - a walk surface with >= 2/3 of the walk border (ESTIMATE) is the pocket's only walk surface, else each bordering
    walk surface takes the ground nearest to its border (Voronoi of border samples);
  - each surface reaches 4 m from its own border (old reach kept); beyond that, the country default;
  - region outlines cut the triangles exactly (the FELLS-7 cut, generalised and shared with the override polygons).
  - Invariant: every edge between two drawn ground surfaces is a feature edge, a data polygon outline, a split line or
    the 4 m line, never a triangle staircase.
- Ground area change, LOCAL-MEASURED (build reports): brick ground 942 -> 908 m2, paving_block 6,669 -> 7,105 m2,
  sett 365 -> 354 m2; the rest is sidewalk. Total unchanged. The first version (no reach) grew paving_block to
  22.6k m2; that is why the 4 m reach was put back.

## 3. Build, checks, renders (LOCAL-MEASURED)
- Script: `<data>/build/tmp/fells8/run_fells8.sh`. Flags are the FELLS-7 ones, with `--level o3e_fellspoint_5`.
- Output `<data>/out/fells8/`: `o3e_fellspoint_5.zip` (sha256 996f0e7e...4eec), package/levels/o3e_fellspoint_5/,
  reports, README. Logs `<data>/out/fells8.{build,check,zipcheck}.log`.
- Build: exit 0, 25 tiles, 2,281,947 visual triangles. Collision 437,373 triangles, the same as FELLS-7.
  ground_pocket_cut: 1,608 triangles cut into 9,744 pieces. ground_polygon_cut: 176 into 554, as FELLS-7.
- `run.py check --obstruction`: exit 0. The 3 wheel lines have 0 gaps and 0 steps (max |dz| 0.0213 m). Obstruction
  passes: 0 hits of 6,488 candidates. `check --zip`: ok.
- Edge at the spot (`edge_profile.py`: northernmost brick per 0.5 m of x, from the package DAE):
  - FELLS-7: y from -203.05 to -207.4, 2.07 m from a straight line;
  - FELLS-8: 0.026 m from a straight line outside two notches (`edge_{fells7,fells8}.json`, `edge_summary.txt`).
- Renders (flat-colour software renderer, NOT the game), FELLS-7 above or left, FELLS-8 below or right:
  - `<data>/build/tmp/fells8/pair_brick_edge_{eye,low,oblique}.png`, `pair_plan.png`;
  - views in `views_spot.json`.
- What I saw: the teeth are gone; the band edge is straight at eye height, low and oblique.

## 4. Still wrong (looked at)
1. Two rectangular notches in the band's north edge remain: about 2 m wide and 1 m deep, at x 13.2-15.3 and at the
   east end. They are RELEASE geometry: a sidewalk footway's end overlaps the band and the release cut the band around
   it. They read as a pale notch at eye height. A fix needs the compiler (owner PLACE) or a data polygon.
2. The small ground pocket west of the band end (between the band, the west footway and the sett) is now brick within
   4 m of the band (before: mostly sidewalk). Its edges are feature edges and the rounded end of the 4 m reach.
3. The built-up test and the pattern direction of override ground still use the 1 m raster. A pocket is built-up or
   not as a whole, so no staircase comes from that. Pattern direction per pocket = its longest bordering feature, so
   a large pocket can show texture joints at an angle to a nearby walk.
4. Not seen in game. Brick hue (FELLS-7 residual), pier/quay height and the FELLS-6 residuals are unchanged.

## 5. Identity and tests
- Rotterdam demo35 flag set: `diff -rq` of HEAD (`<data>/build/tmp/fells8/base_tree`) vs the working tree is EMPTY
  (`ident_rot.txt`; outputs `<data>/out/fells8_ident/rot_{base,new}`, deletable).
  - The last README-text edit in road.py (`readme_lines` surfaces line, "reaching 4 m") came after rot_new started.
    Rotterdam has no surfaces section in its README (checked), so this edit cannot reach it.
- compiler/tests/test_fells8.py: 12 OK.
  - Fail-first on HEAD: 7 failures + 4 errors of 12 (`failfirst_base.txt`). The behavioural failures are: brick teeth
    in the pockets, split off the grid, 4 m line, package brick edge, stale zip, renamed zip. The 12th test (drawn
    ground = released ground, area and plane) passes on both by design.
  - Fixture: the spot's dimensions in local metres (band 2.7 m; footways 2.3-2.5 m wide and 4.3-10.6 m apart; 2 m
    ground triangles), no place data.
- Restated, not weakened: test_fells2 "swapped, not copied" now compares area and allows the count to grow (as FELLS-7
  did in test_fells5); test_fells1 title now includes " [o3e_test_place]".
- Also OK with the final code: test_fells7, fells5, fells6, fells2, fells1, road1, demo22 (`tests_final.txt`).
  - Earlier code state (pocket rule without the reach), also OK: kerb1, demo2, demo10, demo13 (`tests_round1.txt`),
    and 18 more adapter modules: demo4/6/7/9/12/14/16/19/20/23/28/29/30, facfp, lidar1, fells4, view1, use1
    (`tests_round2.txt`).
  - The full repository suite was not run.
- `tools/check_public_text.py`: clean on every repo file I wrote.

## 6. Commands (repo root; D=<data>; PY=$D/envs/py/bin/python; heavy steps flock/nice 19/prlimit/2 threads in script)
```
$D/build/tmp/fells8/run_fells8.sh rot_base rot_new ident build check zipcheck
$PY -I -B compiler/adapters/beamng/run.py check --zip $D/out/fells8/o3e_fellspoint_5.zip
$PY -I -B $D/build/tmp/fells8/edge_profile.py $D/out/fells8            # and $D/out/fells7
$PY -I -B $D/build/tmp/fells8/pkg_spot.py $D/out/fells8/package <kerb1 release> \
  $D/derived/fells7_2026-12-09/waterfront.json -30 50 -235 -185 $D/build/tmp/fells8/plan_spot_fells8.png
$PY -I -B tools/beamng/render_package.py --out $D/out/fells8 --dest $D/build/tmp/fells8/render_fells8 --cams 1 \
  --extra "$(cat $D/build/tmp/fells8/views_spot.json)"
O3E_TEST_TMP=$D/build/tmp nice -n 19 $PY -I -B -m unittest discover -s compiler/tests -t . -p test_fells8.py
```

## 7. Files
- Modified: compiler/adapters/beamng/{road,build,check,run}.py, DESIGN.md, DESIGN_FELLS2.md; docs/ROAD_LOOK.md;
  compiler/tests/test_fells2.py, test_fells1.py.
- New: compiler/tests/test_fells8.py, handoffs/FELLS-8-1.md, this file.
- Nothing was copied to ~/bnge-tests. The viewer was not regenerated.
