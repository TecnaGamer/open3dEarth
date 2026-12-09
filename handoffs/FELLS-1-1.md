# FELLS-1 checkpoint 1 (2026-12-08)

## Done
- route.py: OSM centrelines (`org.osm.*`, keys `way/<id>#cl[<part>]`), one-way from `osm_oneway` (refused when
  driven against it), `junction_gap_m` (OSM-to-OSM joins only, <= 25 m) bridged straight; optional `place` texts.
  NWB path unchanged (join tolerance 1 m, same `segments` records).
- routes/fellspoint_fells1.json: South Broadway (west, southbound) -> Thames Street eastbound, 12 OSM keys, 602 m
  (resolves on release 9add82f0; gaps 3-11 m at junctions).
- build.py: `drop_trees` / `tree_evidence` (new module tree_evidence.py; visual AND trunk collision removed), place
  texts for README and info.json from the route file (Rotterdam texts when absent). run.py: `--drop-trees`,
  `--tree-evidence`.
- tools/beamng/place_evidence.py: `trees` (OSM natural=tree within 3 m confirms a lidar tree) and `facades`
  (OSM levels/material/colour, Baltimore Real Property year + lot width [OPEN, CC BY 3.0 stated on the item],
  Maryland parcel points wall material + storeys [PRIVATE]). Outputs in <data>/derived/fells1_evidence_2026-12-08/.

## Evidence so far
- Tree evidence: 26 of 526 released trees confirmed by OSM; private comparison with the (unlicensed) city tree layer:
  8 of those 26 within 3 m of a city tree record vs 166 of 526 overall -> OSM confirmation does NOT raise precision.
  Decision: build with `--drop-trees all` (no released trees, no trunk collision), say so.
- Facade facts: 668 buildings; OPEN 834 (years 665, OSM floors 161, houses 5, wall 3), PRIVATE 324.

## Running
- `<data>/build/tmp/fells1/run_all.sh all` (background): Fells build -> <data>/out/fells1, `run.py check
  --obstruction`, then Rotterdam demo35 flags with HEAD adapter vs HEAD + my 4 files (route, build, run,
  tree_evidence) -> <data>/out/fells1_ident/{head,mine}, diff in <data>/build/tmp/fells1/ident_diff.txt.

## Remaining
- Read logs; fix failures honestly; renders (top-down + street views); test_fells1.py (fail-first vs HEAD);
  DESIGN.md 22 pointer (append only); final handoff.
- Note: other agents edit facade.py, road.py, compiler/real concurrently (REV4-FIX); the Fells build uses whatever
  is in the tree at launch (sha256 list in <data>/build/tmp/fells1/fells_code.sha256).
