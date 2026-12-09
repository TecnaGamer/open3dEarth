# PLACE-2 checkpoint 3

## Since checkpoint 2
- HEAD baselines built: <data>/out/place2/head_rot (Rotterdam int3, 928.5 s on a loaded machine), head_ber (51 s).
- Derivation ran (<data>/derived/fellspoint_2026-12-08/place2/, stats.json): 2,522,761 points in box; class 1
  1,772,552, 2 675,317, 9 41,536, 7 29,086, 18 3,168, 20 1,102. DEM minus lidar ground: median -1 mm, p05 -34,
  p95 +36 mm (675,309 points). Water class median +0.070 m NAVD88 (p05 0.05, p95 0.09); the DEM's hydro-flattened
  water is -0.30 m (21,325 cells), OSM sea polygon 22,272 m2. OSM footprint alignment scan: score 0.9852 at zero
  shift vs 0.9856 at (0, +0.75 m): flat, no measurable offset at this resolution (weak test).
  Vegetation doc: 2,142 "tree" candidates, 80 flat crowns rejected: most are roofs (no building class); the compile's
  instance step excludes building footprints.
- First Fells compile failed the exact gate (4 DOUBLE_OWNERSHIP: 3 building x building, 1 bank_wall x building).
  Root causes found (LOCAL-MEASURED): (1) OSM rowhouses mapped a few cm apart -> partition leaves a 3-6 cm strip of
  one footprint along its neighbour; its wall coincides, same facing, with the neighbour's wall. (2) A building on
  the coastline: its wall and the sea bank wall coincide. Fix (no gate change): scene_osm.clean_footprints (disjoint,
  opened by 60 mm so no part < 120 mm > 2T; modified footprints INFERRED, step footprint-clean) and a
  scene_no._bank_shore hook (identity for Norway) that removes bank walls along building pieces, with shore
  buildings' walls extended to the water level (step base-to-water-level).
- Drape cell 2000 mm (terrain.build_field needs an even multiple of the DEM cell).
- Private evaluation (not a release input): OSM ladder widths vs Baltimore Edge of Pavement (no licence) on 62 car
  ways: median -1.83 m (ladder narrower), mean |d| 6.0 m (lanes rung n 40: median -1.57, mean |d| 4.3).

## Next
Fells compile result; Rotterdam + Bergen rebuild with final code and comparison; final handoff.
