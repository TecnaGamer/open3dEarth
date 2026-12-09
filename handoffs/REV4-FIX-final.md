# REV4-FIX final: DEMO-REV4 findings 1, 2, 3, 5, 6, 7, 8

Role: implementer. Nothing committed. `<data>` = the data root. Finding 4 not changed (coordinator disposition).
Labels: PUBLISHED, LOCAL-MEASURED, DEDUCED.

## 1. Rules now in force
1. Input evidence (new `compiler/real/crs_evidence.py`, DESIGN_PLACE2 3.6): horizontal CRS, vertical datum, geoid and
   survey identity of elevation inputs come from the file's own metadata or a region declaration bound to the file's
   sha256. A file statement is never overruled (one listed exception: NAD83 -> NAD83(2011), same UTM zone, declared
   explicitly). Ellipsoidal heights, other geoid, a WKT whose code disagrees with its parameters: refused.
   Enforced in `places/derive.py` (raw files, before any output), `pipeline_real.declared_inputs` (every compile and
   verify) and `scene_osm.load`. Declarations are part of the action key. `dtm_crs_epsg`/`dtm_crs_note` are refused.
2. Terms: `us.usgs.3dep@2` has no prefix; it covers three (source_id, sha256) products only. Checked at input open,
   in the terms gate (primary and every contribution) and in attribution.
3. Per attribute: road `surface` is OBSERVED only for a mapped OSM surface tag; centrelines carry a `width`
   assertion (OBSERVED only for a width tag). The terms gate now refuses an OBSERVED assertion whose value a
   default step supplied (`terms.ATTRIBUTE_DEFAULT_STEPS`).
5. `facade.Facades._ground_parts` is the one decision for door steps and kick plates deeper than 0.1 m, generated
   (both door paths; the plain door had no guard at all) and supplied: road, ground-level lane envelope, and a step
   must stand on the ground.
6. `bag_use.pand_uses`: repeats of a unit must agree on use words, area and pands, else the run stops; the same for
   conflicting pand item ids.
7. `mapillary_fetch.read_token`: one open with O_NOFOLLOW|O_NONBLOCK; regular file, owner and mode checked by fstat
   on that descriptor, which is the one read.
8. `test_missing_grid_fails` moved out of the grid-gated class.

## 2. What is read, declared or deduced (finding 1 and 2)
- LAZ: EPSG:6347 + 5703, Geoid18 read from the header (LOCAL-MEASURED). Survey name: declared; PUBLISHED by the
  tile metadata (title and download URL).
- DEM tile: file states EPSG:26918 only. NAD83(2011), NAVD88/GEOID18 and survey are DECLARED and DEDUCED (project
  URL; DEM metadata not read; DEM minus lidar ground median -1 mm).
- Terms: lidar surface = PUBLISHED tile use constraints (carry-over to the derived raster DEDUCED); DEM crop and tree
  candidates = DEDUCED.

## 3. Evidence
- Fail-first: `compiler/tests/test_rev4.py` (29 tests) on a `git archive HEAD` tree: 45 failures and 4 errors
  (subtests included); on the working tree 29 pass.
- Pass on the working tree (LOCAL-MEASURED): test_rev4, place2, geodesy, attr1, evidence, coordinates, bergen, m3v,
  m3v2, m3b2, mapillary_token, use1, demo2, 6, 10, 12, 14, 16, 19, 20, 22, 23, 28, 29, 30, facfp. test_bergen ran before the
  last scene_osm edit (generic centrelines only; Norway does not execute that method).
- Fells Point: compile OK, verify-region OK (no problems). Exact ownership gate OK, `ownership.json` byte-identical
  to the old release, stacked pairs 1,737 as before; `ownership_exact.py` and `validate/policy.py` unchanged.
  collision.o3col, instances.arrow, assets.glb, materials.json, ledger.json byte-identical; geometry of all 1,619
  features equal; visual.glb binary buffers equal (only 99 `extras.kind` labels differ). features.arrow and
  provenance.json differ (labels, terms @2). Centrelines: 103 OBSERVED before, now 4 OBSERVED and 99 INFERRED.
  The VAL validator suite was not re-run (geometry unchanged).
- Rotterdam (`rotterdam_slice1_int3.json`, `<data>/out/rev4/rot`): all 11 non-manifest files byte-identical to the
  PLACE-2 build `<data>/out/place2/new_rot`; manifest differs only in code digest, markings code digest and action
  key, terms registry digest (LOCAL-MEASURED).
- Re-derivation into `<data>/derived/fellspoint_2026-12-08/rev4`: dem_crop, lidar_surface, vegetation, stats
  byte-identical to the old `place2` directory, so the region pins are unchanged.

## 4. Release
`<data>/out/rev4/fells_final/releases/a8717c2f786065c9d98297dd962e5b003d17a092110b15cbb1b2a4a797b16ed2`
Old release `<data>/out/place2/fells_rerun/releases/9add82f0...` and old derived directory are untouched.
Note: the old release references `us.usgs.3dep@1`, which the registry no longer has, so the `attribution` command
would refuse it; use the new release for that.

## 5. Residuals and caveats
- Declarations are trusted statements: a wrong declaration with the right checksum is accepted if the file is silent.
- LAS < 1.4 with GeoTIFF keys: a vertical key laspy does not parse is not seen.
- OSM input CRS (WGS 84 by format) is not part of the declaration rule.
- Supplied sill, lintel and door-head trims may still be up to 1 m deep; above 0.25 m the final obstruction check
  covers the lane, but not a road beside the route.
- Finding 5 changes the BeamNG facade generator (not compiler products): on the Rotterdam release, facades
  generated without a route lane now leave out 36 of 569 door steps (18 touch a road surface, 18 hung more than
  0.3 m above the ground; LOCAL-MEASURED). A build with a lane can leave out more. The BeamNG package with facades
  is therefore not byte-identical to before. The "stands on the ground" part is an addition beyond the finding.
  FELLS-1 builds started after this edit run the new facade.py.
- Finding 4 stays as recorded residual.
- Not run: full test suite (only the modules listed above). `test_road1` and `test_fells1` belong to other agents'
  in-progress edits.

## 6. Commands
As PLACE-2-final section 4 with `--out <data>/derived/fellspoint_2026-12-08/rev4` (derive) and
`--out <data>/out/rev4/fells_final` (compile, verify), validate to `<data>/out/rev4/fells_validate.{json,txt}`.
Compiles, test_bergen, test_m3v and the facade measurement ran under `flock -w 900`, retried when the lock wait
expired (other agents' builds held it). The small synthetic unit tests and the final verify-region ran without the
lock (nice 19, memory cap, timeout).
