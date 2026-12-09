# PLACE-2 checkpoint 2

## Done since checkpoint 1
- Design note compiler/real/DESIGN_PLACE2.md (before code).
- Fail-first tests compiler/tests/test_place2.py: on HEAD code 13 of 20 failed (11 errors, 2 failures); the 7 that
  passed pin nl/no conversion-record, frame and WGS 84 record digests computed on HEAD (identity guards).
- geodesy.py: us-utm{10..19}-navd88-geoid18 profiles (GEOID18 grid pinned), Profile datum fields with ETRS89
  defaults, PROFILE_BY_CRS lookup for profile `generic`, Wgs84ToRegion label per datum. coordinates.py: EPSG:6317
  frame contract. pipeline_real.py: profile `generic` -> scene_osm. sources.py: kinds dem, lidar_surface (pinned).
  assets/instances.py: existence_kind() (OBSERVED only for nl). scene_no.py: _terrain_contrib hook (same list).
- scene_osm.py (OsmSceneBuilder: OSM roads with width ladder, lidar roof rung, DEM terrain).
- places/derive.py (DEM crop, lidar surface raster, vegetation doc, stats incl. OSM alignment scan).
- terms/registry.json us.usgs.3dep@1; terms/attribution.json entry; OSM sidecar written next to the raw payload.
- test_geodesy control test: grid dirs restricted to the checked profiles (PROJ search path length limit, measured).
- Licence check (web, read only): Baltimore Edge of Pavement item 3a93fdf9...: licenseInfo empty, Hub openData
  false, license none -> NOT used in the release.

## Running
- HEAD baselines (Rotterdam int3, Bergen) into <data>/out/place2/head_{rot,ber}; derive into
  <data>/derived/fellspoint_2026-12-08/place2.

## Next
Pin sha256 + sea level in regions/fellspoint_place2.json; compile; Rotterdam/Bergen comparison; final handoff.
