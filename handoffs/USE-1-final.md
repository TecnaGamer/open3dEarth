# USE-1 final: building use from the BAG register (implementer, sonnet)

Nothing committed or pushed. Spec: adapter DESIGN.md 15.5.

## Changes (mine)
- `compiler/adapters/beamng/facade.py`: fact `use`, value `{"main": C, "also"?: [C]}`, C in `USE_CATEGORIES`; strict
  check; `_use_plan` (no random draw), applied after `construction_year` and before every seen fact.
- `tools/acquire/bag_use.py` (new): `fetch --bbox --out` and `merge --release --bag --base --out`.
- `compiler/tests/test_use1.py` (new, 14 tests); adapter DESIGN.md 15.5.
- Not mine, in the same working tree (concurrent road agent): build.py, release.py, run.py, road.py, docs/ROAD_LOOK.md.

## Data (under <data>)
- `raw/bag_vbo_use1_2026-12-08/` (pand 419, verblijfsobject 11100; PDM 1.0; provenance with URL, time, sha256).
  Units are fetched 200 m beyond the building box: a first fetch on the exact box missed 310 listed units (units are
  points, some outside the box). That first directory and its derived file, both made by this task, were removed.
  A pand with a listed unit not downloaded now gets no fact.
- `derived/use1_facade_obs_2026-12-08/facade_observations.json` (sha256 b04568af3dc6...): the demo29 file plus 316
  OPEN `use` facts. Open-only load: 798 OPEN kept, 110 PRIVATE dropped, 316 use facts. Existing files untouched.
- Use it with `--facade-observations <that file>`.

## Counts (LOCAL-MEASURED, 354 buildings)
- Main use: residential 194, office 58, assembly 32, industrial 19, other 5, lodging 4, retail 2, education 1,
  healthcare 1; no fact 38 (35 pands with no unit, 3 with only withdrawn units).
- `main` rule (DEDUCED): residential when homes hold at least half the unit floor area, else the largest other use.

## Effect (facade generator only, demo29 obs vs use1 obs; lidar shapes and route lane as in the demo build)
- 168 buildings change. Without any photo or OSM fact (only year / PRIVATE bay_m / use): 331, of which 156 change
  (293 of the 331 have a use fact). Counting buildings with only a year fact: 231, of which 105 change.
- Balconies 6413 -> 3914; shopfronts 913 -> 581; awnings 278 -> 144; buildings with a shop floor 152 -> 65.
- No building without a use fact changed; no unobserved non-residential building has a balcony.

## Evidence
- Fail-first: test_use1 against HEAD facade.py gave 17 errors (`unknown observed fact 'use'`, missing constant);
  run before the 14th test (incomplete download) was added.
- Byte identity without a use fact: HEAD tree vs HEAD tree + new facade.py, demo29 observations: layouts, report and
  mesh arrays identical (`<data>/build/use1_ab/{head,new}_demo29.json`, cmp equal). This is the facade generator in
  process, not a full package build.
- test_demo*.py (17 files) and test_use1.py all OK (`<data>/build/use1_ab/logs`), run on the working tree that also
  held the road agent's unfinished edits.

## Limits and open points
- NOT built into a package, not rendered, not checked in game.
- Use is per pand, not per storey: a mixed building whose main use is not residential loses balconies on its homes.
- A retail unit anywhere in a pand gives shopfronts on all its street walls; assembly / commercial keep the draw.
- BAG "overige gebruiksfunctie" is a catch-all; "industriefunctie" includes small workshops (ESTIMATE of their look).
- The register is the state on 2026-12-08; the release geometry is older. 2435 downloaded units belong to panden
  outside the building box (ignored).
- Package credits come from the existing README credit mechanism (source, licence, attribution per fact).
- Baltimore: a parcel land-use producer only has to write `use` facts with these categories (`commercial` for
  unspecified business, `residential` + `also: ["retail"]` for mixed use) with its own declared open source key.
- No independent review yet.
