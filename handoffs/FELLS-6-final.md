# FELLS-6 final: one Fells Point level with all generation-quality work (o3e_fellspoint_4), 2026-12-09

Role: implementer (integration). Model: Claude Opus. Nothing committed. `<data>` = the data root. Labels as in
AGENTS.md. KERB-1 and LIDAR-1 were not yet committed when this ran: built from the working tree (their files
untouched by me). Checkpoint: handoffs/FELLS-6-1.md. Design notes: compiler/adapters/beamng/DESIGN.md 15.8,
docs/ROAD_LOOK.md 11. Private local build: PRIVATE photo facts are in the level; nothing private is in the repository.

## 1. Level (LOCAL-MEASURED)
- `<data>/out/fells6/`: `o3e_fellspoint_4.zip` (sha256 c8d938ea...8c84), package/, route.json, cameras.json,
  build_report.json, check_report.json, facade_layouts.json, README.md. Logs `<data>/out/fells6.{build,check}.log`.
- Inputs: KERB-1 release fc705d18... (curbs, raised walks, ramps, lidar street widths); lidar shapes re-run on that
  release (section 2); FELLS-4 facts (OPEN + PRIVATE) carried to its ids; FELLS-5 waterfront file;
  `--road-look granite_curb --facades midatlantic_rowhouse --daylight --drop-trees all`; route fellspoint_fells4 (942 m).
- Build exit 0: 25 tiles, 2.27 M visual / 437 k collision triangles; 542 lidar shells; facades 1,179 buildings,
  30,819 windows, 1,978 doors, 558 shopfronts, 360 arches, 22 stoops, 88 shutters; facts applied OPEN 1,570 /
  PRIVATE 468 (306 buildings with PRIVATE facts); waterfront 37 lamps, 60 bollards, 17 benches, 1 railing, rails.
- `run.py check --obstruction`: exit 0. References OK; 3 wheel lines 0 gaps, 0 steps (max |dz| 0.021 m);
  obstruction 0 hits of 6,488 candidates; facade and waterfront lane clearance pass. No gate touched.
- Browser view: `<data>/viewer/o3e_fellspoint_4/index.html` (section 7 command, spots listed there).

## 2. Joining the pieces (what had to be done)
- The KERB-1 release has the same frame as PLACE-3 (fb6b5cc0) but renumbered building ids. Both id-bound inputs
  were redone for it:
  - lidar shapes: same tool and flags as LIDAR-1 on the new release -> 542 corrected / 637 kept (LIDAR-1: 541);
    D1 -0.010 m, D2 (0, 0); `<data>/derived/fells6_2026-12-09/shapes/building_shapes.json` sha256 13134e27...8955.
  - facade facts: carried by OSM key when the building's footprint and heights are the same (1,130 identical
    collision triangles, 31 same bbox and z where only kerb vertices changed the triangulation; 1,161 of 1,161):
    `<data>/derived/fells6_2026-12-09/facade_observations.json` (script `<data>/build/tmp/fells6/rekey_obs.py`).

## 3. Code (uncommitted)
1. facade.py, storey grid per wall (DESIGN.md 15.8): `eave_of`, `grid_fits`, `Facades._wall_plan`; a wall whose own
   eave differs from the building eave (and is not served by whole storeys of the building grid) is fitted to its
   own eave with the building's fit inputs; record field `floors` per such wall (checked by `check_layout`), report
   `wall_grids`. A fallback grid (one tall storey) is never extended. Fix found by looking at renders: after an
   observed floors fact the per-wall fit must start from the drawn ground storey (it started from an already
   fitted 8.3 m one and gave a 7 m single storey on a gable wall).
2. road.py: no road-look kerb face where the release already has a curb wall (KERB-1 class `kerb`); the two were
   drawn in the same plane (streaks in the renders, flicker in game). 10,554 m skipped, 13.8 m still drawn.
   Releases without class `kerb` (Rotterdam, older Fells) take the old path.
3. Tests: new compiler/tests/test_fells6.py (10 OK). Fail-first on the pre-change tree
   (`<data>/build/tmp/fells6/base_tree`): 1 failure + 3 errors of 8 (`failfirst_base.txt`; the behavioural one: the
   first upper-storey window row sits above a 5.7 m fallback ground storey). Also OK after the change: demo10,
   demo12, demo14, demo19, demo20, demo23, demo28, demo29, demo30, facfp, fells1, fells2, fells4, fells5, use1,
   lidar1, road1, kerb1 (`tests_a.txt` + later runs). Full suite not run.
4. Docs: DESIGN.md 15.8, docs/ROAD_LOOK.md 11. `tools/check_public_text.py` clean on every file I wrote.

## 4. Facades on lidar shapes (A3-style count, LIDAR-1's setting: PLACE-3 + its shapes, OPEN facts)
- Openings on the 541 corrected buildings: LoD1 17,865; shapes with one grid 11,581; shapes per-wall 12,910.
- Raw counts mislead: much LoD1 wall area was above a neighbour's roof that the lidar shows is not there (party
  walls, correctly blind now). Per 100 m2 of EXPOSED wall (0.5 m grid inside each wall, no building 0.5 m in
  front): 12.17 / 9.15 / 10.20. Flat-topped walls 12.16 (LoD1 12.59): restored.
- Still lower: walls whose top varies by > 1 m (gables, two masses flush in one plane) 9.81 per 100 m2; walls on the
  fallback "tall ground storey" grid (eaves 5-6 m above ground: the 2.6 m storey / 3.2 m ground minima) 6.99;
  setback walls standing on a lower roof 6.35. Scripts `<data>/build/tmp/fells6/{harness,count_a3,agg}.py`;
  results `<data>/build/tmp/fells6/a3_{lod1,old,new2}.json`.

## 5. Identity
Pre-change tree = `<data>/build/tmp/fells6/base_tree` (working tree before my edits, KERB-1/LIDAR-1/FELLS-4/5
files included); new = working tree. Outputs `<data>/out/fells6_ident/{rot,fells}_{base,new}` (deletable, ~1.3 GB);
diffs `<data>/build/tmp/fells6/ident_{rot,fells}.txt` (script `ident_diff.py`).
- Rotterdam demo35 flag set: NOT byte-identical, intended and stated. 152 of 189 files identical; 33 tiles, the
  reports, README and facade_layouts.json differ. 299 of 354 facade buildings changed, every one of them has a wall
  with its own grid (none changed without one); 3,224 own-grid walls. Rotterdam's released buildings (3D BAG, not
  only the 7 lidar-shaped ones) have walls with different tops, so the per-wall rule applies there too. Openings
  37,715 -> 38,208. Route and lane obstruction pass on both sides. Render pair (cams 2, 5, 8):
  `<data>/build/tmp/fells6/render_rot_{base,new}/`. road.py change: Rotterdam has no class `kerb` (no effect).
- Fells, same level flags without the lidar shapes: 82 of 110 files identical; 7 buildings change (trimmed LoD1
  walls with their own eave, all with an own-grid wall); the tiles also change because road.py no longer draws its
  kerb face over the released curb walls (10,419 m of face before, 13.8 m after, 10,554 m skipped). Route pass both.

## 6. Looked at (renders `<data>/build/tmp/fells6/render2/`: 10 route cameras + 11 waterfront views; flat-colour
software renders, not the game; first build's renders in `render/` for before/after of the fixes)
- Roofs: gable ends, pitched roofs and stepped masses from the lidar shells read at street level (cam02, cam08);
  no chimneys or dormers (LIDAR-1 measured them only).
- Facades: one gable wall had a 7 m single "storey" with 5 m shop openings (first build); after the fit fix it
  has a shop storey, a row of windows and a blank gable above. Fronts of stepped
  buildings keep their upper rows. Flat walls look as before.
- Kerbs: first build showed streaks along every curb face (two coplanar faces); after the road.py fix the curb faces
  are clean (cam04, cam07, cam10 in render vs render2). Lane-to-curb clearance is KERB-1's (min 2.23 m on fells1).
- Waterfront: rails in the sett street, lantern posts, benches, brick walks and plaza, dark harbour water, coping;
  the pier forecourt setts reach the pier front (s435 view).

## 7. Commands (repository root; D=<data>; script `<data>/build/tmp/fells6/run_fells6.sh`)
```
$D/build/tmp/fells6/run_fells6.sh shapes build check      # shapes on the KERB-1 release, level, obstruction check
$D/build/tmp/fells6/run_fells6.sh rot_base rot_new fells_base fells_new   # identity builds (base_tree vs working tree)
$D/envs/py/bin/python -I -B $D/build/tmp/fells6/ident_diff.py $D/out/fells6_ident/rot_base $D/out/fells6_ident/rot_new
$D/envs/py/bin/python -I -B $D/build/tmp/fells6/rekey_obs.py <place3 rel> <kerb1 rel> \
  $D/derived/fells4_2026-12-08/facade_observations.json $D/derived/fells6_2026-12-09/facade_observations.json
$PY -I -B tools/beamng/render_package.py --out $D/out/fells6 --dest $D/build/tmp/fells6/render2 --cams all \
  --extra "$(cat $D/build/tmp/fells6/views_fells5.json)"
$PY -I -B tools/beamng/web_view.py --out $D/out/fells6 --release <kerb1 rel> --dest $D/viewer/o3e_fellspoint_4 \
  --spot "route start:223.4,217.4,7.3,267" --spot "north street west:185.7,215.4,7.0,267" \
  --spot "broadway:-12.0,-77.9,3.6,177" --spot "waterfront plaza:7.7,-208.2,3.5,134" \
  --spot "waterfront west:-3.1,-214.8,3.4,120" --spot "thames mid:86.6,-209.2,3.3,75" \
  --spot "pier forecourt:86.2,-214.6,3.2,85" --spot "ann street south:191.8,-221.6,3.0,155" \
  --spot "roofs from above:120.0,120.0,45.0,225"
O3E_TEST_TMP=$D/build/tmp nice -n 19 $PY -I -B -m unittest discover -s compiler/tests -t . -p test_fells6.py
```
Heavy steps run under `flock -w 1800 /tmp/o3e-heavy.lock nice -n 19 timeout 5400 prlimit --as=8000000000`, 2 threads.
The build line (in the script): `run.py build --release <kerb1 rel> --out $D/out/fells6 --materials $D/raw/materials
--route compiler/adapters/beamng/routes/fellspoint_fells4.json --facades midatlantic_rowhouse --facade-observations
$D/derived/fells6_2026-12-09/facade_observations.json --road-look granite_curb --daylight --drop-trees all
--waterfront $D/derived/fells5_waterfront_2026-12-08/waterfront.json --building-shapes <shapes> --building-shapes-sha256
13134e277c4d30bdb2988776d8b59c141ffe1552ae6ac9fa7680bbbc729c8955 --level o3e_fellspoint_4`.

## 8. Trees (kept out)
- Rule tested (FELLS-1's, on this release): a released lidar tree counts when an OSM natural=tree node is within 3 m.
  24 OSM tree nodes confirm 26 of 787 released trees. Against the city street-tree register (evaluation only,
  owner-only terms, never an input): 8 of 26 confirmed (0.31) vs 167 of 787 all (0.21) lie within 3 m of a register
  tree (5 m: same counts). Not credible; LIDAR-1 found lidar crowns no better (0.40/0.33 vs 0.45/0.29). `--drop-trees
  all` (787 out, 18,888 trunk-proxy collision triangles removed). Evidence files `<data>/derived/fells6_2026-12-09/trees/`.

## 9. Gate effect reported, not changed (LIDAR-1's size-relative G6)
- 7 buildings are kept only by G6 (absolute 0.05 m2): footprint changes 0.051-0.113 m2 = 1.4e-5..8.4e-5 of their
  footprints; held-out MAE would go 0.75-3.78 -> 0.20-0.47 m (the large pier building 3.78 -> 0.47, 14 m from the
  route). A relative G6 of about 1e-4 would admit all 7. G3/A1 etc. unchanged.

## 10. Still wrong, likely cause
1. Brick plaza / sett polygon outlines are jagged (saw teeth in plaza_water_edge): FELLS-5 swaps whole ~2 m
   terrain triangles by centroid; needs a polygon clip of the ground (FELLS-5 residual, not done).
2. Upper walls still sparser on walls whose top varies by more than 1 m (gables, flush tall-and-low fronts): one
   segment gets one eave (median); a per-section grid (split a wall where its top changes level) is the next step.
3. Rear walls 5-6 m high get one tall ground storey (fallback): the 2.6 m storey / 3.2 m ground minima of the style
   do not admit two low storeys; the lidar shows many such back buildings.
4. Walls at the building eave of a building with an observed floors count that does not fit keep a fallback grid
   (an 8 m "single storey" seen on one such building): FELLS-4's `_observe` refits from
   the already-fitted ground storey. Same root cause as fix 1 of section 3, left as is to keep FELLS-4 output;
   one-line change in `_observe` if wanted.
5. Curb face material: released curb walls keep the release's concrete; the granite colour is only on the top band
   (the walls are 6-20 cm). A kerb-atlas material for class `kerb` walls would match.
6. No trees (section 8); no roof objects; quay edge and pier decks still about 0.7-0.9 m low (LIDAR-1 hook 2,
   compiler); 69 corner ramps dropped and a few 0.15 m open steps by facades (KERB-1 residuals).
7. One building on Broadway (cam08 right) shows heavy dark boxes over its windows in the flat render; not checked
   whether these are hoods, awnings or a render artefact (HYPOTHESIS: observed hood records).
8. Not seen in the game: flat-colour renders show no textures, relief, sett pattern or flicker; the browser view
   (VIEW-1) is the closer check.
