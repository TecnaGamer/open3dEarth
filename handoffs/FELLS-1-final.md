# FELLS-1 final: first drivable Fells Point level (o3e_fellspoint_1), 2026-12-08

Role: implementer (BeamNG adapter). Nothing committed or pushed. `<data>` = the data root. Labels as in AGENTS.md.

## 1. Result
- Package: `<data>/out/fells1/` (o3e_fellspoint_1.zip 107 MB, sha256 dbe8631b...ef35e3; package/, route.json,
  cameras.json, check_report.json, build_report.json, facade_layouts.json, README.md). Release
  9add82f0... (PLACE-2). 16 tiles, 1.79 M visual / 217 k collision triangles.
- Route: South Broadway west carriageway (one-way southbound) from the north box edge, left onto Thames Street
  eastbound past the Recreation Pier: 594.3 m, 12 OSM way keys, junction cuts of 3-11 m bridged, 4 m trimmed at
  both ends (LOCAL-MEASURED).
- `run.py check --obstruction` on the package: exit 0. References OK, 3 wheel lines with 0 gaps and 0 steps
  (max |dz| 2.7 mm), obstruction pass (1.1 m half width, 0.25-2.3 m). Not gated, but reported: the wheels run on
  COBBLESTONE ground type (sett) from s 262 m to the end (LOCAL-MEASURED).
- The first honest check FAILED with 1-2 gap samples at each route end. Both end ways run to the 500 m box border,
  where the collision ends. Fix: route-file `trim_m` [4, 4]. The route now stops inside the delivered world; the
  check itself is unchanged.

## 2. Flags actually used, and deviations
- Used: `--facades midatlantic_rowhouse --facade-observations <obs> --road-look concrete_curb_gutter --daylight
  --drop-trees all`, no `--ortho`, no `--trees`.
- **`--road-look granite_curb` crashes in the committed ROAD-2 road.py** (sha256 acdc4350 = HEAD 74efca1).
  Error: `ValueError: road style granite_curb: kerb period 6.0 m is not a multiple of the gutter period 1.1 m`
  (`road.py:577`, `_edge_material`). Cause: the grime gutter takes its period from the carriageway texture set
  repeat (1.1 m here), and the mixed granite stones sum to 6.0 m. Log:
  `<data>/build/tmp/fells1/fells_build_granite_crash.log`. road.py is not mine; I built with `concrete_curb_gutter`
  (the US `auto` style, pan gutter) instead. Rebuild with granite_curb once road.py is fixed (same command, ROADLOOK).
- Optional ROAD-2 hook `rl.surface_look(fid)` (material swap): NOT done. road.py `_surfaces` still draws the
  overlay for every corridor sett feature, so a swap in build.py alone would double the triangles. It needs a
  paired road.py change (skip features the build swapped). The build.py side is about 6 lines in
  `_add_feature_visual` once road.py offers the skip.
- Daylight: sun and place come from the release frame origin (39.28 N, -76.59): elevation 48.6, azimuth 260.6
  (`look.place`, already place-independent).

## 3. Trees (left out, and why)
- Release: 526 lidar tree candidates, existence INFERRED (leaf-off, no building class).
- Evidence filter tried (tools/beamng/place_evidence.py trees): a tree counts as confirmed when an OSM natural=tree
  node is within 3 m. 26 confirmed.
- Private comparison against the city tree layer (no stated licence; used for evaluation only, not as an input):
  8 of the 26 lie within 3 m of a city tree record, against 166 of all 526. So OSM confirmation does not raise
  precision (about 31 % against 32 %; LOCAL-MEASURED, small sample).
- Decision: `--drop-trees all`. 526 trees out, 12,624 trunk-proxy collision triangles removed. The README says so.
  The street therefore has no trees at all, though real ones exist (about a third of the candidates).

## 4. Per-building facts (tools/beamng/place_evidence.py facades)
- Output: `<data>/derived/fells1_evidence_2026-12-08/facade_observations.json`. 668 buildings have facts.
- OPEN facts (834):
  - OSM building:levels gives floors (161).
  - OSM building:material and building:colour give wall (3).
  - Baltimore Real Property YEAR_BUILD gives construction_year (665). It is taken where one year covers at least
    60 % of the footprint. 1900 and 1920 are flagged in a note as possible assessor placeholders.
  - Lot short sides give houses.width_m (5).
  - Real Property is classed OPEN on the item's stated licenseInfo "CC BY 3.0 Unported" (PUBLISHED in the PLACE-1
    manifest). It is not a reviewed terms record: a reviewer may want it PRIVATE.
- PRIVATE facts (324): Maryland iMAP parcel points.
  - DESCCNST gives wall material (231): brick and stucco only. Frame and siding are not expressible.
  - BLDG_STORY gives floors where OSM has none (93).
  - Licence text: "custom terms ... NOT cleared". Open-only drops all of them (verified with load_observations).
- The build used all facts (local test; not open-only). Applied: 1,046 facts; 142 floor counts fitted the eave.

## 5. Adapter changes (files)
- route.py:
  - OSM centrelines (`org.osm.*`, key `way/<id>#cl[<part>]`).
  - oneway legality (refused if driven against).
  - `junction_gap_m` (OSM-to-OSM joins only, at most 25 m).
  - `trim_m`.
  - optional `place` texts (validated).
  - search() skips OSM entries.
- build.py:
  - `drop_trees` / `tree_evidence`: one id set removes visual instances, procedural trees and trunk collision; the
    lane check is on.
  - README and info.json texts from the route file's `place` (Rotterdam texts when absent).
- run.py: `--drop-trees all|unconfirmed`, `--tree-evidence`, usage text.
- New:
  - compiler/adapters/beamng/tree_evidence.py
  - compiler/adapters/beamng/DESIGN_FELLS1.md (design note; DESIGN.md not edited)
  - compiler/adapters/beamng/routes/fellspoint_fells1.json (OSM keys, no coordinates)
  - tools/beamng/place_evidence.py
  - tools/beamng/render_package.py
  - compiler/tests/test_fells1.py
- release.py unchanged. facade.py and road.py not touched. No downloads.

## 6. Evidence (LOCAL-MEASURED)
- test_fells1: 11 tests OK. Fail-first: on a HEAD copy 8 of 10 failed. The two refusal tests pass on both, as they
  must. trim_m was added later, with its own test.
- Also OK after ROAD-2: test_demo2, test_demo9, test_demo13, test_demo22, test_road1 (16).
- Rotterdam byte identity on a real build:
  - Flags: the demo35 set (ROAD-1 command with use1 obs, `--road-look`, `--level o3e_rotterdam_demo35`,
    `--no-zip`).
  - Sides: HEAD 02db0b7 adapter vs HEAD plus my route/build/run/tree_evidence.
  - Result: `diff -rq` empty over package, reports, README and layouts. Both exit 0, route pass.
  - Files: `<data>/build/tmp/fells1/ident_diff.txt`, `ident_code.sha256`, outputs in `<data>/out/fells1_ident/`
    (1.1 GB, deletable).
  - trim_m came after that run. It is guarded by `"trim_m" in spec`, which the Rotterdam file lacks. The unit test
    test_nwb_build_identical_to_head_adapter covers the current tree.
- Code used for the final Fells build: `<data>/build/tmp/fells1/fells_code.sha256`. road.py = HEAD 74efca1;
  facade.py = the working tree with REV4-FIX edits by another agent (ec58f131).

## 7. What looks wrong (renders: `<data>/build/tmp/fells1/render_v1/`)
The renders are my own flat-colour rasteriser (no textures, no shadows), not the game. Worst first:
1. Sidewalks, the Broadway median and the square at the water are bare brown soil.
   - OSM has no sidewalk areas, so terrain fills from the kerb to the house fronts. In reality this is brick
     sidewalk, and brick and stone in the square.
   - Fix side: the compiler (sidewalk/plaza areas, terrain material by context).
2. A red asphalt band along the whole waterfront promenade: the Dutch cycle-path colour applied to a US
   footway/cycleway.
3. Black balcony slabs and balcony doors on rowhouses (1,741 balconies). Fells Point rowhouses have none; the
   rowhouse set or the "modern" family (90 buildings by year) draws them. Fix side: facade.py.
4. No trees anywhere (section 3).
5. Sett (Belgian block):
   - ROAD-2 lays an overlay on 19 corridor features, 7.5 k triangles, 5 mm up. My renderer cannot resolve 5 mm,
     so it is unjudged here; watch for z-fighting in game.
   - Outside the corridor, sett streets stay plain asphalt.
   - Broadway north is asphalt (OSM says asphalt: correct).
6. Roofs are one dark grey; from the air they are mixed white, grey and black (PLACE-1).
7. Rowhouse fronts look plausible (brick reds, salmon, painted colours, stoops, cornices). Window and door rhythm
   is per drawn house, not per real house: only 5 buildings got lot widths.
8. Not visible at this resolution and still open:
   - road widths (PLACE-2: OSM ladder about 1.8 m narrower than the city's unlicensed pavement edges);
   - the 6 geometry-defective buildings;
   - water level (+0.07 m against -0.30 m).

## 8. Exact commands (repository root; PY=<data>/envs/py/bin/python; REL=<data>/out/place2/fells_rerun/releases/9add82f09f9813781dbb047e8eef06db2ec93c850ff39bc2bcbacece4e01924e)
```
# evidence (fast, no lock needed)
$PY -I -B tools/beamng/place_evidence.py trees --release $REL --region compiler/real/regions/fellspoint_place2.json \
  --osm <data>/raw/osm_fellspoint_2026-12-08/overpass.json \
  --vegetation <data>/derived/fellspoint_2026-12-08/place2/vegetation.json \
  --out <data>/derived/fells1_evidence_2026-12-08/tree_evidence.json \
  [--eval-points <data>/raw/city_gis_fellspoint_2026-12-08/trees.json]   # private comparison, printed only
$PY -I -B tools/beamng/place_evidence.py facades --release $REL --region compiler/real/regions/fellspoint_place2.json \
  --osm <data>/raw/osm_fellspoint_2026-12-08/overpass.json \
  --baltimore-real-property <data>/raw/city_gis_fellspoint_2026-12-08/real_property.json \
  --maryland-parcels <data>/raw/mdimap_fellspoint_2026-12-08/parcel_points.json \
  --out <data>/derived/fells1_evidence_2026-12-08/facade_observations.json
# build (about 2 min once the lock is free) and check
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 flock -w 3600 /tmp/o3e-heavy.lock nice -n 19 timeout 5400 \
  prlimit --as=8000000000 $PY -I -B compiler/adapters/beamng/run.py build --release $REL --out <data>/out/fells1 \
  --materials <data>/raw/materials --route compiler/adapters/beamng/routes/fellspoint_fells1.json \
  --facades midatlantic_rowhouse --facade-observations <data>/derived/fells1_evidence_2026-12-08/facade_observations.json \
  --road-look concrete_curb_gutter --daylight --drop-trees all --level o3e_fellspoint_1
$PY -I -B compiler/adapters/beamng/run.py check --package <data>/out/fells1/package --route <data>/out/fells1/route.json --obstruction
# renders (about 6 min, 2 threads)
$PY -I -B tools/beamng/render_package.py --out <data>/out/fells1 --dest <dir> --top-m 0.3
# script with all of the above incl. the Rotterdam identity pair: <data>/build/tmp/fells1/run_all2.sh [fells|ident]
# (ROADLOOK=... env selects the road look; default granite_curb)
# tests
O3E_TEST_TMP=<data>/build/tmp nice -n 19 $PY -I -B -m unittest discover -s compiler/tests -t . -p test_fells1.py
```

## 9. Open
- granite_curb crash (road.py owner).
- surface_look swap needs a road.py skip first.
- Sidewalk and plaza areas, the promenade colour, rowhouse balconies.
- Real Property licence class to be confirmed by a terms review.
- New REV4 release path: rerun the evidence tools first. Both files are bound to the release frame and fail closed
  on another frame. Then rebuild; the route keys should survive if OSM way ids are unchanged.
- Not seen in game.
