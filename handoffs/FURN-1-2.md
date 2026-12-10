# FURN-1 checkpoint 2 (2026-12-10)

## Done since checkpoint 1
- Round 1 Fells build (o3e_fellspoint_17 into <data>/out/furn1): exit 0, 286.8 s wall; `check --obstruction` exit 0,
  pass; `check --zip` ok. osm furniture counts: lamps 3 built (28 owned_by_waterfront, 16 outside corridor), bench 1
  (16 waterfront), bollard 11 (1 waterfront), bike_stands 4, bike_post 4, waste_basket 4, planter 2, picnic 1,
  post_box 1, hydrant 0. on_carriageway drops: 11 (bike 6, bins 3, hydrant 1, post box 1): centres lie ON released
  car-road surfaces (diag <data>/build/tmp/furn1/diag_road.py): either in-street bike corrals / OSM position error or
  released road width over-estimates. Not tuned (pre-registered miss).
- Round 1 renders (<data>/build/tmp/furn1/r1_new/): lamps, bollard row, bench, bin, blue post box upright on walks,
  not floating; broadway_south camera stood inside a building (view error, moved).
- Fix round (the one allowed): report gains `dropped` (key, kind, reason) for every refusal (review aid; no geometry
  change). test_furn1 13 OK.
- Baseline build attempt 1 timed out on the heavy lock (flock -w 3600, other agents' builds ~1 h each); wait raised
  to 10800 s.

## Running (chain <data>/build/tmp/furn1/chain2.sh -> steps3.txt)
base (steps2.txt) -> final build + check + zipcheck -> eval_furn1.py (eval2.json/txt) -> renders r2_new/r2_base/
r2_pairs -> ident_fells, det, ident_rot.

## Remaining
Score bars, DESIGN_FURN1.md section 5, handoffs/FURN-1-final.md.
