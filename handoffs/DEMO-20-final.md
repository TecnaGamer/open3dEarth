# DEMO-20 final: the facade generator expresses podiums, glazing bands, observed awnings and balcony limits

Role designer+implementer (opus). Design note: handoffs/DEMO-20-1.md. Checkpoints: DEMO-20-2 and DEMO-20-3.
Nothing is committed.

## What was done, by priority
All of it is opt-in by fact. The specification is in adapter DESIGN.md 15.2.

1. **Glazing bands** (`windows: "band"`; `ribbon` keeps its DEMO-19 meaning).
   - Per upper storey, every bay cell gets the per-window checks: F3 region and F4 mass probes.
   - Neighbouring cells merge into one opening, with a mullion at each bay line and one glass panel per mullion interval.
     The record field is `frame.mullions`.
   - With balconies, the storey gets continuous slab-balcony runs. They are built from per-cell checks: F3, F4, 2.5 m
     clearance and the lane guard.
   - Band glass is always a plain cell (sky, sky2 or dark). The curtain, blind and net cells repeat badly per panel,
     which was seen on 02679.
2. **Storey zones** (`zones: {lower?, upper?}`).
   - Each zone has its own wall material and colour, window rule (punched, ribbon, band or none), win_frac, frame and
     balconies.
   - Record field: `wall_zones`. The builder splits wall pieces at the zone edges.
   - New observed-only palette entry: `concrete_black`.
3. **Awnings.**
   - **Root cause** (LOCAL-MEASURED, from the demo19 record): 02614 has a 3.68 m ground storey, so its shop openings are
     2.38 m tall. That is under the bool path's 2.5 m shop-height precheck in `_layout_shop_trims`. The DEMO-19
     placement (1.3 m below the storey top) would also have needed a ground storey of at least about 3.8 m for its
     clearance rule. The drop was silent.
   - **Fix:** a dict form `awning: {kind?, run?}`.
     - The awning is mounted 0.15 m under the ground storey top. Its lowest point must be at least 2.5 m above the
       ground outside (the documented F5 value); F4 and the lane guard apply as before.
     - Drops are counted in `skipped.awning_low`.
     - `white` uses the existing atlas cell, so the atlas is unchanged.
   - The bool form is unchanged.
4. **Balcony limits:** `balconies.floors [k ...]` and `bays: ends`.

Optional item (exposed diagonal columns): not done.

## Evidence
All LOCAL-MEASURED unless labelled.
- **Tests:** `compiler/tests/test_demo20.py`, 15 tests.
  - test_demo10 (25), test_demo12 (13), test_demo19 (9) and test_demo20 pass, in the repo and in the isolated build
    trees (`<data>/build/demo20_bytes/tests_demo*.log`).
- **Fail-first:**
  - the 14 original DEMO-20 tests run on HEAD: 13 fail (`failfirst_head.log`). The bad-value test also passes on HEAD,
    because HEAD refuses unknown facts;
  - the wall-end regression test (below) fails on the pre-fix code, with only 2.6 m of 9 m glazed
    (`failfirst_lean_prefix.log`).
- **Byte identity (final code, sha256 of facade.py 1e480bd7...):**
  - demo17 flags with the demo12 file: 177 files, empty `diff -rq`;
  - demo19 flags with the demo19 file: 180 files, identical package, build_report, facade_layouts, route, cameras,
    README and check_report.
  - The references are `build/demo19_bytes/new` and `out/demo19`. Their source equals HEAD 84325a9, which I checked.
  - Both sides use the pre-DEMO-21 route, as the coordinator required.
- **Demo20 package** `<data>/out/demo20` (level `o3e_rotterdam_demo20`, zip sha256 5d7c0b46...):
  - built from HEAD e584831 (new DEMO-21 route, 750.9 m) plus the DEMO-20 files, with the demo19 flags;
  - references OK, route passes;
  - facade lane clearance: 70 candidates, 0 hits;
  - `run.py check --obstruction` passes (`out/demo20_check.log`);
  - only the 8 observed buildings differ from demo19 in `facades.buildings`.
- **Observation file** `<data>/derived/demo20_facade_obs_2026-12-07/facade_observations.json` (sha256 e897e24e...):
  - written by `<data>/demo20/scripts/make_obs.py`;
  - it is the demo19 file (sha recorded in `merged_from`) plus 7 new and 5 replaced OPEN photo facts on 8 buildings;
  - the replaced facts are recorded in `replaces`;
  - DEMO-19's labelling and attribution are kept: CC BY-SA 4.0, ids, creators and dates, "visual reading by eye ... not
    a measurement", confidence, note;
  - open-only, it loads as 354 buildings and 418 OPEN facts, with 110 PRIVATE dropped;
  - no city-model texture was used.

## Facts added (DEDUCED by eye; views in `<data>/demo20/work/v_*.jpg`)
- **02364:** ribbon re-encoded as band.
- **02551:** band; upper 2 storeys are glass with no windows.
- **02679:**
  - band;
  - lower 4 storeys black panel, no windows, no balconies.
  - Counts: balcony doors 1265 -> 0; tower bands 478 and balcony runs 480.
- **02469:** lower 6 storeys band with dark frames; towers punched.
- **02363:** white ground storey; upper 4 storeys white with large windows.
- **02614:** white awnings in the dict form (0 -> 37 awnings).
- **02585:** French balconies on floor 1, end bays only (27 -> 5). One balcony is seen at the corner in
  189789869654505; 1461881690820767 shows the long facade with none.
- **02479:** balconies none (42 -> 0); dark stone ground storey.

## Regression found and fixed during the build
- **What happened:** on 02679's short tower facets (3-7 m), the first band version placed nothing, where demo19's
  per-bay path placed 27 storeys.
- **Root cause** (LOCAL-MEASURED, `<data>/demo20/scripts/dbg_band.py`): cells were region-tested over their full bay
  up to the wall end. Released walls are not plumb at the sub-mm level there, so every such cell failed, while the same
  cells pass 1 cm inside. The synthetic fixture walls are exactly plumb, so the tests could not see it.
- **Fix:**
  - cells are tested 2 cm inside the bay lines (balcony cells 10 cm);
  - every merged run is verified whole, with a fall-back to single cells;
  - a new fixture has wall ends leaning 0.3 mm.
- **Result:** all 12 short facets now get 24 storeys of bands.

## Renders compared with the photos (LOCAL-MEASURED by eye; `<data>/out/demo20/renders/cmp_*.jpg`)
- **What the renders are:** photo | demo19 | demo20, made by `<data>/demo20/scripts/compare.py`. The generator runs
  in-process on the shipped shells. Walls are flat colours; atlas parts are coloured by the UV centroid. The camera
  sits at the Mapillary position, metres off. Not seen in game.

**Closer:**
- 02551: the four clad storeys now read as continuous dark bands, like the photo, instead of a punched grid.
- 02364 hotel: white-framed bands over blue spandrels, instead of a punched grid.
- 02469: podium bands under punched towers.
- 02679:
  - black podium, with no balcony doors on it;
  - the tower reads as storeys of continuous glass with balcony runs, not 1265 balcony doors.
- 02363: white top storeys and a white ground storey over buff brick. The Willemskade row now reads closer to the photo.
- 02479: no invented balconies; dark ground storey.
- 02585: the long facade is plain, as in the photo.
- 02614: awnings now exist.

**Still not matching:**
- 02679:
  - no yellow V-columns;
  - the podium's floor-1 glazing band is lost (the lower zone is "none" on all 4 storeys; a zone cannot vary per storey);
  - the tower is still the released faceted box, not the round tower.
- 02551's glazed top storeys are dark blue-grey, but the photo shows light blue glass: `glass_curtain` is the only
  glass entry. Its cantilever is not modelled.
- 02614:
  - the 1.2 m awnings read in the flat render as thin dark strips, not the deep white awnings of the photo;
  - the striped awnings over the upper windows are not expressible;
  - its ground storey (3.68 m) is lower than the photo suggests.
- 02364: the ground floor shows the generator's shopfront plus fascia, not the photo's dark band over full glazing.
  Band glass renders black in this renderer; in game the atlas glass gradient shows.
- **A side effect on the observed buildings only:** the band and none paths skip the per-window glass draws, so later
  draws for the same building shift. Example: 02679 has 15 shopfronts instead of 16. Other buildings are unaffected
  (tested and A/B measured).

## Caveats
- One annotator, who also wrote the code. These are readings, not measurements; the podium storey counts are estimates
  (ESTIMATE).
- Whether CC BY-SA share-alike reaches derived facts is still unresolved (as in DEMO-19). The package README
  attribution for Mapillary is still not added. This needs a coordinator decision.
- Photo pixels are only in `<data>/demo20/work` and `<data>/out/demo20/renders`. None are in the repo or the package.

## Shared PC
- nice 19, 2 threads, prlimit 8 GB; heavy steps each ran under flock with a timeout.
- I held for the coordinator's gates. The job they stopped was not touched.
- A chain of mine hung on a self-matching pgrep; I stopped my own task, so nothing heavy ran from it.
- A/B outputs were deleted. `build/demo20_bytes` is 89 MB (source trees and logs).

## Files
- **Repo (uncommitted):**
  - `compiler/adapters/beamng/facade.py`, `facade_tex.py`, `DESIGN.md` (15.2);
  - `compiler/tests/test_demo20.py`;
  - `handoffs/DEMO-20-{1,2,3,final}.md`.
- **Data root:**
  - `demo20/scripts/{make_obs,view,compare,dbg_band}.py`;
  - `demo20/work/`;
  - `derived/demo20_facade_obs_2026-12-07/`;
  - `out/demo20*`;
  - `build/demo20_bytes/` (`new_src2` = old-route A/B tree, `new_src3` = demo20 build tree).
- **Chain scripts:** session scratchpad `demo20_step.sh` and `demo20_chain2.sh`.
