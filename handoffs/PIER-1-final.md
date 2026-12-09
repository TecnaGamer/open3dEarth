# PIER-1 final: quay edges and pier decks from lidar (generic compiler mechanism), level o3e_fellspoint_6, 2026-12-09

Role: designer+implementer (CPU only). Model: Claude Opus. Nothing committed. `<data>` = the data root. Labels as in
AGENTS.md. Design note (written before the compile code): compiler/real/DESIGN_PIER1.md. Checkpoints:
handoffs/PIER-1-1.md (3 parts). Private local build (FELLS-4/6 PRIVATE photo facts in the level); nothing private in
the repository.

## 1. Mechanism (opt-in; DESIGN_PIER1.md S1-S6)
- ONE owner: the corrected 1 m DEM array built by `shore_surface.corrected_dtm`; the unchanged 2 m block mean turns it
  into the one ground field, so every reader (terrain, roads, footways, kerb field/walls, ramps, bank wall tops,
  building bases, centrelines, shore rule) gets deck and quay heights through ground_z. No second surface.
  - W: DEM cells in the compiler's water (sea + OSM water, minus accepted piers) are excluded from the block mean
    (the hydro-flattened -0.30 m cells were dragging land nodes down).
  - Q: land cells within `shore_band_mm` (3 m) of the water take the class-2 cell median from the document, else
    are excluded (the DEM edge is a TIN ramp across the breakline over about 2 cells).
  - P: OSM man_made=pier AREA polygons whose deck the document accepted become land (subtracted from the sea and the
    OSM water before the partition) and take the measured deck cells.
- Offline tool `compiler/real/places/shore_measure.py` -> `shore_obs.json` (pinned input kind `shore_obs`, CRS-verified,
  terms record us.usgs.3dep-shore@1). Deck = class 1/2 returns in (wl+0.25, wl+4] m, cell minima, 7 x 7 grey opening
  (cars, people, small boats), class-2 cells win, robust-plane outliers dropped on flat decks (boats, gangway ends),
  gap fill 3 m, then the pier's median for still-unmeasured cells; cells under OSM bridge ways never measured.
- Opt-in: region param `shore_surface` (+ input `shore_obs`); step evidence added only when the param is set.
  Region: compiler/real/regions/fellspoint_place3_pier1.json (= kerb1 + shore_obs + param).
- Failure cases handled (design note section 4): bridges/gangways (cells masked; the first rule, refusing a pier
  crossed by a bridge, refused the central pier because a gangway touches it: replaced), boats/ships (outside pier
  polygons never read; inside: window + plane rule; ships at quays are class 1, band uses class 2 only), tidal water
  (returns below wl+0.25 never deck; floating piers measured at flight tide), missing lidar (pier rejected -> today's
  behaviour; band cell without returns excluded), line piers without width (not built, counted), adaptive terrain or
  another profile with the param (fail closed), stale document (pin, terms sha, grid, region name, accepted key
  missing from OSM -> error).

## 2. Release and level (LOCAL-MEASURED)
- Measurement: `<data>/derived/pier1_2026-12-09/shore_obs/shore_obs.json` sha256 e3e98eed...8238 (all returns of the
  class 1/2 box LAS of the declared tile). 6 of 7 area piers accepted; 765276235 rejected (coverage 0.46 < 0.5);
  7 two-node line piers without width not built (stay water). 1,985 band cells measured.
- Release `<data>/out/pier1/compile/releases/342b8ba8...80c4` (region fellspoint_place3_pier1): status OK (exact
  ownership gate passed; gate/policy files untouched). Feature counts as KERB-1; ledger.json byte-identical to the
  KERB-1 release, so every feature id (and the FELLS-6 facade facts keyed by them) carries unchanged.
  Report shore_surface: 21,638 water cells excluded, 1,421 of 1,764 band cells measured, 4,222 pier cells measured
  (907 neighbourhood-filled, 418 pier-median), 8,976 field nodes changed.
- Lidar shapes re-run on this release (LIDAR-1 flags): 542 corrected / 637 kept (as FELLS-6),
  `<data>/derived/pier1_2026-12-09/shapes/building_shapes.json` sha256 7196a55b...991d.
- Level `<data>/out/pier1/beamng/`: `o3e_fellspoint_6.zip` sha256 e6b10b67...fa53, FELLS-8 flags with --level
  o3e_fellspoint_6, the new shapes, FELLS-6 facade facts. 25 tiles, 2,280,651 visual / 438,320 collision tris.
  `run.py check --obstruction`: exit 0, pass; route 942 m, 3 wheel lines 0 gaps 0 steps (max |dz| 0.021 m); build
  report obstruction 0 hits of 6,488 candidates; facade and waterfront lane clearance pass; `check --zip` ok.

## 3. Acceptance measured
- Field vs held-out lidar (even-index returns build the document, odd-index returns score; `heldout.json`):
  land cells 0-2 m from water median -0.192 -> -0.004 m, p10 -0.482 -> -0.051, share > 0.3 m 0.324 -> 0.028 (bar
  |median| <= 0.05, p10 >= -0.10, share <= 0.05: met). Pier decks (odd-half deck cells): central -1.348 -> -0.002,
  80317907 -1.648 -> -0.003, 837298002 -0.900 -> 0.000, 485984675 -0.003 -> -0.001; floating 837298001
  -1.558 -> -0.125 (bar 0.10: NOT met). The pier reference is the same rule on the other half (not independent).
- Level collision (top surface, as a game raycast from above; `eval_level.py`, all returns, so not held out):
  FELLS-8 -> PIER-1: band 0-2 m median -0.147 -> +0.009, p10 -0.484 -> -0.021, share > 0.3 m 0.312 -> 0.044; central
  pier deck median -1.294 -> -0.001 (p10/p90 -0.068/+0.067); 837298002 -0.661 (15 of 35 cells land) -> -0.001
  (31/31); 80317907, 765276234, 837298001 were water (0 hits) -> medians -0.003, +0.020, -0.002.
- Game numbers (FELLS-6 game test: west strip 1.6 -> 0.7 m over 30 m): strip 2 m inside the central pier's west edge,
  31 samples over 145 m (level x 84.6..90.7, y -228.6..-373.5): FELLS-8 1.68 falling to 0.39-0.62; PIER-1 1.55-1.86
  over the first 110 m, then 1.96-2.27 at the south plaza (lidar has a raised level there). First 30 m: range 0.15 m
  (bar 0.25: met). Two samples hit the pier building (14.9 m) in both.
- Renders (flat-colour software renderer, NOT the game): `<data>/build/tmp/pier1/render_{fells8,pier1}/`
  (pier_west_strip, pier_west_strip_side, pier_west_high, pier_east_floating, plaza_water_edge,
  east_small_piers_high). Seen: the pier strip no longer runs down into the water; quay edges are a clean wall with a
  flat top instead of a rolled slope; the floating pier and the comb pier east of it are now decks with walls.
  An earlier build showed 0.5-0.8 m humps at the ends of the narrow floating pier (unmeasured cells filled from
  distant land by the block mean's pull-push): fixed by the pier-median rule; seen flat in the final render.

## 4. Identity and tests
- HEAD archive vs working tree, compile-region, non-manifest products (`<data>/build/tmp/pier1/ident.sh`,
  `ident_status.txt`): fellspoint_place3_kerb1 10/10 identical, bergen_slice1_int3 12/12 identical,
  rotterdam_slice1_int3 12/12 identical; manifests differ (code digests, terms registry), as KERB-1.
  These compiles ran before the last shore_measure/shore_surface edits (outlier rule, pier-median count); those code
  paths are not entered without the param (DEDUCED).
- Rotterdam demo35 adapter flag set (working tree, final code) vs FELLS-8 `<data>/out/fells8_ident/rot_new` (HEAD-equal
  adapter and compiler code): `diff -rq` EMPTY (`<data>/build/tmp/pier1/ident_rot.txt`; output `<data>/out/pier1_ident/`, deletable).
- compiler/tests/test_pier1.py 17 OK. Fail-first on HEAD: 1 failure + 15 errors of 17 (`failfirst_base.txt`); the one
  passing test documents the defect on the unchanged block mean (a land vertex 0.1 m from the water is > 0.5 m low).
  Also OK: test_kerb1, test_place2, test_attr1, test_evidence, test_m2a, test_rev4 (`tests_related.txt`).
  Full suite not run.
- `tools/check_public_text.py` clean on every file I wrote; pipeline_real.py's only hit is a pre-existing line.

## 5. Still wrong / not checked
1. Not seen in the game. Flat renders only.
2. Piers are solid land with bank walls down to the water (no piles, open water under decks); terrain material
   (ground); no deck material or railings. A pier area class with a deck material needs the adapter (not done).
3. The 7 marina finger piers (OSM two-node lines, no width) stay water; one small pier rejected at coverage 0.46;
   the comb pier accepted at exactly 0.50 (threshold-sensitive: the even half rejected another one).
4. Floating pier 837298001 deck spread 1.16-2.23 m (boats moored inside its polygon: HYPOTHESIS); its held-out
   median is -0.125 m. Floating decks are measured at the flight's tide state.
5. The central pier's south plaza has 2.2-2.8 m blocks in the lidar (raised terraces or planters: HYPOTHESIS, no
   photo check); the deck follows them (steps up to 0.6 m inside one terrain owner, sloped over a 2 m cell).
6. 176 land field nodes went down by more than 0.1 m, all inside or within 2 m of buildings (the DEM under buildings
   is a TIN; now the adjacent deck decides). Building bases there follow.
7. Quay band: 4.4 % of band cells 0-2 m from water still differ by more than 0.3 m (OSM coastline offset, about
   0.75 m north in this box per PLACE-2 stats, puts some lidar bank-face returns into land cells).
8. Field nodes over water now carry land heights (pull-push fill); nothing is draped there in this region; a region
   with decks or bridges over water would need field.upper checked (fail-closed for adaptive terrain only).

## 6. Commands (repository root; D=<data>; PY=$D/envs/py/bin/python; script `$D/build/tmp/pier1/run_pier1.sh`;
heavy steps run under `flock -w 1800 /tmp/o3e-heavy.lock nice -n 19 timeout 5400 prlimit --as=8000000000`, 2 threads)
```
$D/build/tmp/pier1/run_pier1.sh measure       # shore_measure.py -> $D/derived/pier1_2026-12-09/shore_obs
$D/build/tmp/pier1/run_pier1.sh compile shapes # release into $D/out/pier1/compile; lidar shapes on it
SHAPES=$D/derived/pier1_2026-12-09/shapes/building_shapes.json $D/build/tmp/pier1/run_pier1.sh build check zipcheck
$D/build/tmp/pier1/run_pier1.sh rot           # demo35 flag set from the working tree, diff vs fells8_ident/rot_new
$D/build/tmp/pier1/ident.sh fellspoint_place3_kerb1 bergen_slice1_int3 rotterdam_slice1_int3
$PY -I -B -c "import sys; sys.path.insert(0, '.'); from compiler.real.places.shore_measure import main; main()" \
  --region compiler/real/regions/fellspoint_place3_kerb1.json --data-root $D --laz <tile.laz> \
  --las $D/build/tmp/kerb1/box12.las --subset even|odd --out $D/build/tmp/pier1/obs_<subset>
$PY -I -B <scratch>/eval_heldout.py <even doc> <odd doc> 3.0 $D/build/tmp/pier1/heldout.json
$PY -I -B $D/build/tmp/pier1/eval_level.py <package> <release> <shore_obs.json> <out.json> \
  --strip 362660.5,4349245,362664.1,4349100
$PY -I -B tools/beamng/render_package.py --out $D/out/pier1/beamng --dest $D/build/tmp/pier1/render_pier1 --cams "" \
  --extra "$(cat $D/build/tmp/pier1/views_pier1.json)"
O3E_TEST_TMP=$D/build/tmp nice -n 19 $PY -I -B -m unittest discover -s compiler/tests -t . -p test_pier1.py
```
The held-out evaluator lives in session scratch (`eval_heldout.py`); a copy is at `$D/build/tmp/pier1/eval_heldout.py`.

## 7. Files (uncommitted)
New: compiler/real/DESIGN_PIER1.md, compiler/real/shore_surface.py, compiler/real/places/shore_measure.py,
compiler/real/regions/fellspoint_place3_pier1.json, compiler/tests/test_pier1.py, handoffs/PIER-1-1.md, this file.
Modified: compiler/real/scene_osm.py (build_ground, water_cands, _add S6), compiler/real/pipeline_real.py (step switch),
compiler/real/sources.py (kind shore_obs, pinned), compiler/real/crs_evidence.py (ELEVATION_INPUTS),
compiler/terms/registry.json (+us.usgs.3dep-shore@1), compiler/terms/attribution.json (its entry).
Not touched: compiler/ownership_exact.py, compiler/validate/*, compiler/adapters/*. Nothing copied to ~/bnge-tests.
