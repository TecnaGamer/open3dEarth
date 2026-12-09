# PIER-1 positions in level coordinates, and the central pier building floor (follow-up to the fellspoint_6 game test)

Read-only analysis, 2026-12-09. Model: Claude Opus. No code edited. `<data>` = the data root. Labels as in AGENTS.md.
Frame: release 342b8ba8... frame (local ENU m), mapped with the release's own coordinate record
(`compiler.real.geodesy.Converter` + `Release.frame`, as `<data>/build/tmp/pier1/positions.py`). It is the level
frame. Check (LOCAL-MEASURED): collision probes at the tester's points give terrain z 2.23 at (110,-290) and 1.73 at
(86,-270); the tester measured 2.2 and the west strip at 1.6-1.8. Full data: `<data>/build/tmp/pier1/positions_level.json`.

## Piers (OSM man_made=pier; deck z = median of measured deck cells, level z)
| OSM id | centroid x, y | extent x0..x1, y0..y1 | area m2 | deck z | result |
|---|---|---|---|---|---|
| way/485984118 (central pier with the hall) | 110.1, -299.0 | 82.4..137.6, -373.6..-223.9 | 7246 | 2.18 | accepted (was land, 1.3 m low) |
| way/485984675 (west built-up pier) | -95.4, -341.1 | -140.0..-47.0, -376.9..-293.4 | 3953 | 2.04 | accepted (was already right) |
| way/765276234 (comb pier, 7 fingers) | 217.8, -356.9 | 202.7..232.8, -371.4..-340.1 | 158 | 1.15 | accepted: small, newly walkable |
| way/80317907 | 230.1, -365.8 | 213.6..245.2, -371.4..-355.2 | 250 (in box) | 1.77 | accepted: small, newly walkable |
| way/837298001 (floating) | -53.5, -358.3 | -59.7..-47.0, -366.1..-349.8 | 93 | 1.45 | accepted: small, newly walkable |
| way/837298002 (floating) | 145.5, -297.5 | 142.6..148.4, -313.0..-282.0 | 141 | 0.58 | accepted: small, newly walkable (the tester's "low thin strip") |
| way/765276235 | 209.6, -327.1 | 200.4..217.6, -338.0..-316.9 | 65 | 0.61 | rejected: deck coverage 0.46 < 0.5 (stays water) |
| way/242900454/455/459/460/463/465/466 | - | - | - | - | not built: OSM two-node lines without width (marina fingers, stay water) |
The box's south edge is y about -374 to -377: piers 80317907 and 765276234 continue beyond it.

## Corrected quay line (water edge of the compiler's water after the piers; vertices simplified to 1 m)
- Run A, 581.7 m (central pier east side, east basin, east piers): (137.6,-372.7) (131.3,-223.9) (187.5,-222.0)
  (190.1,-290.1) (199.3,-289.8) (200.4,-307.0) (205.1,-313.3) (208.4,-322.8) (231.9,-347.7), then the comb pier
  fingers between x 202.7..235.0 and y -371.4..-340.1, ending (213.6,-371.3). Full vertex list in the JSON.
- Run B, 349.8 m (west basin around the central pier's west side): (32.7,-374.5) (26.5,-228.5) (82.4,-225.9) (88.8,-373.5).
- Run C, 185.0 m (west of the west basin, incl. floating 837298001): (-47.0,-375.9) (-52.5,-366.1) (-47.0,-363.3)
  (-54.8,-349.8) (15.1,-306.0) (17.8,-324.4) (20.8,-374.7).
- Run D, 70.8 m: the floating pier 837298002 outline (142.6..148.4, -313.0..-282.0).
- Land within 3 m of these lines takes the lidar ground height. Measured quay tops are about 1.25-1.7 m; the median
  is about 1.35 m.

## Why a raycast in the central pier hall returns nothing (LOCAL-MEASURED on the release, DEDUCED from the code)
- At (100,-240), (110,-250) and (118.8,-231.8) the only collision is building f-o3e-default-0000000043: its roof at
  z 14.89. The level-0 partition gives the whole footprint to the building owner (precedence building 1), so no
  ground face lies under it. The generic-profile building is a LoD1 extrusion: a flat roof plus walls down to its
  base (`scene_osm._building_no`: meshing.flat + meshing.walls). It has no floor.
- A ray from z 6 inside the footprint therefore misses everything until BeamNG's z=0 plane. This is intentional
  (building interiors are not modelled; the exact gate gives one owner per plan face). It is the same in
  FELLS-8/KERB-1, so not a PIER-1 defect.
- The lidar has roof returns over that part of the footprint. The walkable deck at 2.2 m the tester found
  (x 104-116, y -262..-324) is the OSM courtyard: the building relation's inner ring, released as terrain at the
  measured deck height.
- Whether the hall is open at street level cannot be told from airborne lidar. The pale floor in the low view was not
  checked (HYPOTHESIS: the inside faces of the box seen from a camera inside it).

## If the hall floor should be collidable (proposal, not done)
- Emit a floor INSIDE the building feature (same owner, so ownership is unchanged). Drape it on ground_z over the
  building's own level-0 faces.
- Because it is the same pure function as the neighbouring terrain, the shared outline vertices get identical heights
  (dz = 0 exactly), so the exact gate's 0 < dz <= 50 mm case cannot arise. A flat floor at the base height could hit
  that case.
- Make it opt-in (region param, for example building_floor), with collision physical; walls and roof stay as they are.
- Walkable access also needs openings in the walls: the adapter's facade doors are visual only. Without openings the
  floor is reachable only by teleport.
- If the building is replaced by a lidar shell (`--building-shapes`), the shell is a separate collision mesh: the
  floor must then come from the shell's base cap or be kept as a separate floor feature.
