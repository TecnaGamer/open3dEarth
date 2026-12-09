# LIDAR-1 final: lidar building shapes without a building class, other lidar uses, data sources

Date 2026-12-09. Role: researcher and implementer. Model: Claude Opus (part C web survey delegated to a Sonnet
subagent). Nothing committed. `<data>` = the data root. Labels as in AGENTS.md. Checkpoints: LIDAR-1-1.md, -2.md.

## 1. Part A result (LOCAL-MEASURED)
- Tool generalised, no place constants (`compiler/adapters/beamng/lidar_shapes.py`, design note first:
  `DESIGN_LIDAR1.md`):
  - `crop-pdal`: reads through the project PDAL path (`compiler/real/pointcloud.py`), keeps return numbers,
    intensity and GPS time; `frame` carries them.
  - Building-point rule for clouds without class 6 (`--building-classes 1`): listed classes, last-or-only return,
    at least 2 m above the ground-class surface. Decided in one place (`Cloud.select_building`), written into the
    output file.
  - `--roof planes`: plane-fitted roof faces (region growing, merges, ridge snapping, seam welding); one mesher for
    flat and sloped levels (`terrace_mesh`, flat = (0, 0, h), crossing edges split); chosen per building on the
    fit half only; then the unchanged gates G1-G8 and A1/A2.
  - Roof objects and parapets measured only (`roof_detail`), not built.
- Fells Point (release fb6b5cc0..., 1,179 buildings): `<data>/derived/lidar1_2026-12-08/building_shapes.json`,
  sha256 c90f7f6c508ff0ae39070744d4d6a99b763d479bcd69658e6b6d8c32b8f12f83.
  - 541 corrected (410 plane shells; 321 with a face >= 10 deg, 153 >= 25 deg; 524 with more than one level).
  - Held-out error (odd-index points), corrected buildings: MAE 1.65 -> 0.23 m mean, 1.46 -> 0.17 m median;
    cell-weighted 1.71 -> 0.23 m over 50,884 cells; P90 median 3.29 -> 0.29 m.
  - Kept: G3 457 (379 fail only the 0.5 m absolute gain: 0.35 -> 0.09 m median), A1 107, G8 77, G1 36, G4 31,
    A2 14, G6 9, G5 1.
  - Datum: D1 +0.002 m (192,464 samples); D2 shift (0, 0), 91.7 % of building points inside footprints.
  - Capture 2024-12-23 (GPS time; DEDUCED).
  - Roof detail (measured only): 1,106 chimney-sized, 765 dormer-sized, 162 larger roof objects; parapet rise on at
    least half the outline of 177 buildings. Density about 9.2 points/m2 on roofs: about 5-6 returns per small
    chimney. Enough to detect and count, not to model.
- Building types asked about (generic; identities stay out of the repo):
  - Large pier building: plane shell fits, 3.78 -> 0.47 m held-out, but **refused by G6** (footprint change
    0.113 m2 of 4,430 m2 from un-pinching its self-touching released outline). Render with the refused shell:
    `<data>/out/lidar1/renders_refused/`.
  - Corner buildings at the main north crossing: one corrected (stepped, 1.96 -> 0.24 m), one kept by G3.
  - Waterfront main street: 13 of 33 frontage buildings corrected.
- Rotterdam unchanged: with the final code the DEMO-14b command gives a file byte-identical to HEAD's
  (`git archive HEAD`), sha 28d90039.... The 2026-12-07 file (4744a5d9...) differs from BOTH in one field
  (02479 lane_clearance candidates 3 vs 4) because check.py changed in later commits (DEMO-30-FIX), not here.
  Outputs: `<data>/build/tmp/lidar1/ident{,_head}/`.

## 2. Level o3e_fellspoint_lidar (LOCAL-MEASURED)
- `<data>/out/lidar1/after` (with shapes) and `<data>/out/lidar1/before` (same flags, no shapes); no zip.
  Flags: `--facades midatlantic_rowhouse --facade-observations <data>/derived/fells4_2026-12-08/facade_observations.json
  --facade-observations-open-only --road-look granite_curb --daylight --drop-trees all`, route
  `routes/fellspoint_fells4.json`. Script: `<data>/build/tmp/lidar1/run_lidar1.sh [ident|fells|uses|before|after]`.
- After: 25 tiles, 2,041,086 visual / 401,556 collision triangles; build check references OK, route 0 gaps,
  0 steps, lane obstruction 0 hits of 5,995 candidates; `run.py check --obstruction` exit 0 (before: exit 0 too).
- Renders (flat-colour software splat, not the game): `<data>/out/lidar1/compare/o3e_cam01..10.png` (before left,
  after right); per-building released vs shell with points: `<data>/out/lidar1/renders/`. Looked at: gable ends
  and stepped masses now appear; see section 3 for the facade cost. The four extra viewpoints in `view_*_x/` are
  wrongly placed (eye heights given as absolute z): ignore.

## 3. Regression found (facades): A3-style count on the 541 corrected buildings
- Openings 17,717 -> 11,453 (x 0.65); per metre of wall 0.60 -> 0.32; 148 buildings lose more than half; storey
  counts change on 237. Visible in compare/cam02 (a gable building whose upper wall goes blank).
- Cause (DEDUCED from facade.py `_plan`): one storey grid per building fitted to the length-weighted median wall
  top; lower rear wings and gable slopes pull it down. Not fixable in my files. DEMO-14b's advice stands: shapes
  with `--facades` need the facade hook first.

## 4. Hooks needed in files owned by others (not edited)
1. facade.py: fit storeys per wall segment (its own top, or the highest level it bounds), not one building median;
   on a gable end, windows below the sloped edge and optional attic windows; optional parapet height from
   `building_shapes.json` `roof_detail.parapet.median_rise_m` when `outline_coverage` >= 0.5.
2. Compiler (PLACE owner): bank wall top from lidar (released quay edge about 0.7 m below the lidar edge: +0.83 vs
   +1.51 m) and pier decks as an area class with lidar deck heights (largest pier released 0.88 m low; six small
   piers released as water).
3. Gate decisions for the coordinator (not done; gates were fixed): a G6 relative to footprint size (would admit the
   pier building), and a relative-only G3 for released LoD1 boxes (would admit 379 more, 0.35 -> 0.09 m median).
4. Roofer (GPL, evaluation only) as an independent check needs relabelled class-6 LAS; not run.

## 5. Part B (`research/places/LIDAR_USES.md`, data `<data>/derived/lidar1_2026-12-08/uses/uses.json`)
- Trees: lidar crowns not better than the release's trees against the street-tree register (street zone, 3 m:
  0.40 / 0.33 vs 0.45 / 0.29 precision / recall); heights +1.95 m median vs register.
- Lamps: 43 of 47 OSM lamps have returns within 1.5 m (confirm positions only); blind pole detection precision
  0.003; signals on mast arms missed; wires not detected; fences not usable.
- Water level +0.056 m; quay edge +1.51 m (see hook 2). Cross-slope: release already within 0.24 pp median.
- 645 parked cars; ground and release not lifted by them. Intensity separates sidewalk from carriageway on
  average (17.8 k vs 12.6 k); markings not resolvable (2.8 ground points/m2).
- Skipped as assigned to KERB-1: kerbs and street widths.

## 6. Part C (`research/places/DATA_SOURCES.md`, `research/places/LICENCES_BALTIMORE.md`)
- Web reads only; no data downloaded by this task; nobody contacted. Top any-use sources: Panoramax 360 photos
  (CC BY-SA 4.0, 2026, 500+ in the box), the held 2024 lidar, city catalogue layers under City Code 9-8, Overture
  buildings (ODbL), Wikimedia Commons (per file). No newer or denser open point cloud, street scan, free oblique
  imagery or city 3D model found; NOAA topobathy misses the box. Non-commercial and better: none for this box.
- Owner-only terms: city trees, hydrants, signals, parking meters, sidewalk and streetlight layers; draft questions
  in the licence file (unsent). Caveat: some licence quotes are search excerpts; verify before a terms record.
- I spot-checked the structure and ran the public-text check; I did not re-verify each quote.

## 7. Files (mine)
- Modified: `compiler/adapters/beamng/lidar_shapes.py` (additive; P unchanged).
- New: `compiler/adapters/beamng/DESIGN_LIDAR1.md`, `compiler/tests/test_lidar1.py` (9 tests OK),
  `tools/eval/lidar1_uses.py`, `research/places/{LIDAR_USES,DATA_SOURCES,LICENCES_BALTIMORE}.md`,
  `handoffs/LIDAR-1-{1,2,final}.md`.
- Tests run: test_lidar1 (9 OK), test_demo14 (21 OK). The A1 like-for-like test is fail-first by reasoning (the flat
  staircase scores about 1.2 m on that gable), not run on the old code.
- `python3 tools/check_public_text.py` on all files above: clean.
- Data: `<data>/derived/lidar1_2026-12-08/` (315 MB incl. crop and frame npz), `<data>/out/lidar1/` (487 MB),
  `<data>/build/tmp/lidar1/` (20 MB, incl. run-2 strict shapes file). Data root 128 GB of 150 GB.

## 8. Commands (repository root; PY=<data>/envs/py/bin/python; heavy steps under the flock wrapper in the script)
```
$PY -I -B compiler/adapters/beamng/lidar_shapes.py crop-pdal --bbox 362320 4349090 362840 4349860 \
  --out <W>/work/crop.npz --workdir <W>/work <data>/raw/lidar_fellspoint_2026-12-08/USGS_LPC_MD_4County_D24_18suj620490.laz
$PY -I -B compiler/adapters/beamng/lidar_shapes.py frame --release <REL> --src <W>/work/crop.npz --out <W>/work/frame.npz
sh <data>/build/tmp/lidar1/run_lidar1.sh fells uses after before ident
O3E_TEST_TMP=<data>/build/tmp nice -n 19 $PY -I -B -m unittest discover -s compiler/tests -t . -p test_lidar1.py
```
