# FELLS-8 checkpoint 1 (implementer, Claude Opus), 2026-12-09

## Done (investigation only, no code changed yet)
- (A) Level id: build.py already derives folder `levels/<level>`, `<level>.zip`, preview, tile shape paths from the ONE
  `level` argument (run.py `--level`). The FELLS-7 script `<data>/build/tmp/fells7/run_fells7.sh` passed
  `--level o3e_fellspoint_4`; out/fells7 holds `o3e_fellspoint_4.zip`; the zip was renamed to `_5` outside the adapter
  (DEDUCED from the game report: mountEntry o3e_fellspoint_5.zip, inner folder _4). Real leaks found: info.json
  title comes from the route file place title ("... (FELLS-4)"), not from the level id; out dir keeps stale zips of
  another level id; nothing checks a zip name against its folder.
- (B) Brick teeth near level (8, -208): NOT the polygon path. The brick there is a brick FOOTWAY feature (straight band
  y -206.8..-209.2 in the release) plus UNCLASSIFIED GROUND that inherits brick by road.py rule "continues the walk
  surface within 4 m" (nearest walk on a 1 m raster, assigned per whole ground triangle by centroid). The teeth are the
  nearest-walk Voronoi between the brick band and the perpendicular sidewalk footways, quantised to the 2 m DEM
  triangles. Plots: scratchpad diag.png / diag2.png / pkg_spot.png (session scratch, not kept).
- Ground pockets (connected unclassified ground, shared edges): 346 pockets, largest 4034 m2; the spot is a 42.7 m2
  pocket bounded by the brick band (one side) and sidewalk footways (three sides).

## Plan
- Ground decision per pocket: the walk surface with the longest common edge (>= 2/3 of the walk border, ESTIMATE),
  else the pocket is split among its border surfaces by exact nearest-border Voronoi, cut along the lines. Country
  default only for pockets with no walk border. Urban test per pocket (area-weighted). Override polygons as FELLS-7.
- (A): title carries the level id for place routes; build fails closed if any path/string in the package names
  another id of the same family; stale package zips removed from out dir; `run.py check --zip` for an installed zip.
- Fail-first tests in compiler/tests/test_fells8.py; Rotterdam demo35 byte identity; rebuild as o3e_fellspoint_5 into
  <data>/out/fells8; check --obstruction; render the spot.

## Checkpoint 2 (implementation done, runs pending)
- Code: road.py (`_ground_pockets`, `_cut_along`, `_ground_parts` per pocket; NEAR_WALK_M removed), check.py
  (`level_identity`, `LEVEL_ID_RE`), build.py (id check, title `[id]`, fail-closed scan, stale zips), run.py
  (`check --zip`, `--level` required for place routes). Docs: ROAD_LOOK.md 13, DESIGN.md, DESIGN_FELLS2.md.
- Tests: compiler/tests/test_fells8.py 11 OK; on HEAD (`<data>/build/tmp/fells8/base_tree`) 6 fail + 4 errors of 11
  (`failfirst_base.txt`). Related suites: `<data>/build/tmp/fells8/tests_round1.txt`.
- FELLS-7 package edge at the spot: north edge y from -203.05 to -207.4, max dev 2.0 m, rms 1.05 m
  (`edge_fells7.json`, script `edge_profile.py`).
- Next: `run_fells8.sh build check zipcheck rot_base rot_new ident`; edge_profile on out/fells8; render the spot.
