# PIER-2 final: two pier centroids reading 0.00 and the thin pier car slide (game test of o3e_fellspoint_10), 2026-12-09

Role: analyst (read-only follow-up to PIER-1). Model: Claude Opus. No code changed, so no rebuild (no o3e_fellspoint_12,
no `<data>/out/pier2`). Nothing committed. `<data>` = the data root. Labels as in AGENTS.md.
Package probed: `<data>/out/roof1/package` (the o3e_fellspoint_10 build; release 342b8ba8..., the PIER-1 release).
Tools: `<data>/build/tmp/pier1/probe_pkg.py` (every collision and visual hit at a level point, top first) and
`probe_aisle.py` (the release feature owning a point). Also `deck_points.py`: per pier, the pole of inaccessibility of
(pier - OSM buildings buffered 1 m), in level coordinates.

## 1. Verdicts (LOCAL-MEASURED on the package and the release)
| pier | tester point | what is there | verdict |
|---|---|---|---|
| way/80317907 | centroid (230.1,-365.8): 0.00 | building f-o3e-default-0000000725 owns it (65 % of the pier is under OSM buildings). Package collision is roof 14.65 plus a face at 1.44 (the lidar shell's base); visual is roof and brick wall | hollow-building case: the test point is not on the deck |
| way/485984675 (west, built up) | centroid (-95.4,-341.1): 0.00 | building f-o3e-default-0000001969 owns it (74 % of the pier is under buildings); collision roof 25.79 only | hollow-building case: the test point is not on the deck |
- The decks are present at the measured heights at points off the buildings (package collision z vs measured deck median):

  | pier | point | z | measured median |
  |---|---|---|---|
  | 80317907 | (217.3,-369.9) | 1.772 | 1.77 |
  | 485984675 | (-135.0,-322.7) | 1.997 | 2.04 |
  | central 485984118 | (119.7,-361.4) | 2.294 | 2.18; this pier has 1.7 and 2.2-2.8 levels |
  | comb 765276234 | (211.7,-366.0) | 1.145 | 1.15 |
  | comb 765276234 | its centroid (217.8,-356.9) | 0.994 | spread 0.89-1.68: fingers and boats, HYPOTHESIS |
  | floating 837298001 | (-55.6,-354.7) | 1.332 | 1.45 |
  | floating 837298002 | (146.0,-310.6) | 0.582 | 0.58 |
- The PIER-1 table's centroids are polygon centroids, not deck points: for 80317907 and 485984675 they fall inside
  buildings. Use the deck points above for ray tests.
- Why the ray returns nothing: building interiors have no floor. The ground layout gives the footprint to the
  building, and the shell's base face points down, so a downward ray started inside the shell does not hit it
  (DEDUCED). The proposal for a collidable floor is in handoffs/PIER-1-positions.md.

## 2. Thin floating pier 837298002: geometry, not a defect
- Collision cross-section at y -297.5, 0.25 m steps: deck from x 143.25 to 147.75 = 4.75 m wide (polygon extent
  142.6..148.4). It is 0.580-0.587 m everywhere: slope under 1.5 % even at the edges.
- Long profile at x 145.5: y -312.5..-282.5 = 30.5 m, 0.580-0.586 m. Outside it there is no collision down to the
  game's z=0 water plane: a vertical 0.51 m drop, which is what a 0.5 m freeboard floating pier is.
- A car (about 1.9 x 4.5 m) fits on 4.75 m only when it lands aligned and centred. A car dropped across the strip,
  off-centre, or with sideways speed goes over the edge. The tester's car ended at z 0.32 (the water plane).
- No edge ramp, no step and no wrong height: the strip is as measured (OSM outline, lidar deck 0.59-0.61).
- Not modelled: railings or kerbs, which would hold a car (no data for them).

## 3. Still open (unchanged from PIER-1)
Building interiors have no floor. Piers are solid blocks with no piles. 765276235 and the 7 finger lines stay water.
The comb pier's deck spread is not checked against photos. Not seen in game by me.
