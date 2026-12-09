# FELLS-6 checkpoint 1 (2026-12-09, opus)

## Done
- KERB-1 / LIDAR-1 not committed yet: working from the working tree. Base snapshot of compiler/ and tools/ before my
  edits: `<data>/build/tmp/fells6/base_tree/` (for identity builds).
- KERB-1 release fc705d18... has the SAME frame as place3 (fb6b5cc0...) but building feature ids are renumbered
  (888 ids shared, none the same building). 1147 of 1179 buildings map by OSM key with identical collision triangles;
  the other 32 map by OSM key with identical bbox and z (only the triangulation differs: kerb vertices).
  Map: scratchpad `bmap_place3_to_kerb1.json` (to be regenerated in `<data>/build/tmp/fells6/`).
- Lidar shapes re-run on the KERB-1 release (same tool, same flags as LIDAR-1 `fells`):
  `<data>/derived/fells6_2026-12-09/shapes/building_shapes.json` sha256 13134e27...8955; 542 corrected, 637 kept;
  D1 -0.010 m (KERB-1 raised walks), D2 (0, 0).
- facade.py: per-wall storey grid (`eave_of`, `grid_fits`, `Facades._wall_plan`, wall record `floors`, report
  `wall_grids`, check_layout validates wall `floors`). New tests `compiler/tests/test_fells6.py` (8 OK).
- A3 count (place3 + LIDAR-1 shapes, facts open-only; scratch count_a3.py, results `<data>/build/tmp/fells6/a3_*.json`):
  openings LoD1 17,865 / shapes one grid 11,581 / shapes per-wall 12,902. Per 100 m2 of EXPOSED wall (0.5 m grid,
  no building mass 0.5 m in front): 12.17 / 9.15 / 10.20. Flat-topped walls now 12.13 (LoD1 12.59). Remaining gap:
  sloped/stepped-top walls 9.81, walls on a fallback "tall ground floor" grid 6.96, setback walls 6.40.
  Many "lost" openings were on LoD1 wall area above a neighbour's roof that the lidar shows is not there (correct).
- LoD1 (no shapes) gets 3 own-grid walls in Fells (trimmed walls): Fells no-shape output is NOT byte-identical
  in those buildings (to state).

## Remaining
Rekey facts file; Rotterdam identity/diff; build o3e_fellspoint_4 (+check); renders; viewer; trees decision; handoff.

## Checkpoint 2
- Facts carried to KERB-1 ids: `<data>/derived/fells6_2026-12-09/facade_observations.json` (1161 of 1161; 1130
  identical collision, 31 same bbox; script `<data>/build/tmp/fells6/rekey_obs.py`).
- First level build (`run_fells6.sh build check`, before the fit_in fix and road.py change): build exit 0, check exit 0,
  obstruction 0 hits / 6,488 candidates, 3 wheel lines 0 gaps 0 steps. Renders `<data>/build/tmp/fells6/render/`.
- Seen: kerb faces show a streaky pattern = released KERB-1 curb wall (concrete) and road.py granite face drawn in the
  same plane. Fixed in road.py (`_wall_cells`, no face where the release has a curb wall; docs/ROAD_LOOK.md 11).
- Seen: one gable building got a 7 m "single storey" on its own-grid wall: the per-wall fit started from the
  building's already-fitted ground storey after an observed floors fact. Fixed (`fit_in` keeps the drawn one).
- Trees: OSM-confirmed lidar trees 8/26 within 3 m of a register tree vs 167/787 for all: kept out (--drop-trees all).
- G6 effect (not changed): 7 buildings fail only G6, relative change 1.4e-5..8.4e-5 of the footprint.
- Rebuild running; identity builds rot_base/fells_base running; rot_new/fells_new to run after the code is final.
