# DEMO-REV4: Codex read-only review of d922df7~1..90f36b3 (2026-12-08)

DEMO-REV4 · Static review of `d922df7~1..90f36b3`. Findings are **DEDUCED**. No builds ran and no credential files were opened.

1. **High · PLACE-2 assigns CRS, datum, and source identity to unchecked inputs.** `compiler/real/places/derive.py:214–228` accepts a LAZ with overlapping coordinates and ellipsoidal heights, writes its elevations under the region’s horizontal CRS, then claims the source heights were NAVD88/GEOID18 and the flight was MD_4County_D24. The compiler also accepts an arbitrary `dtm_crs_epsg` with a note and uses the DEM coordinates directly. A note can authorize treating a UTM 17N raster as UTM 18N. `compiler/real/scene_osm.py:198–207`
2. **High · USGS terms cover inputs beyond the cited evidence.** The tile metadata supports the named lidar tile, while the DEM terms are deduced and the registry covers the entire `us.usgs.3dep.*` namespace. An unrelated tile with a matching sidecar label passes compiler terms resolution. `compiler/terms/registry.json:73–84`, `compiler/real/sources.py:92–99`
3. **High · PLACE-2 labels default road materials as observed.** An untagged residential way gets asphalt through `default-material@1`, an `INFERS` step, while its `surface` assertion is `OBSERVED`. The aggregate feature is inferred, so the aggregate provenance check misses the overclaim. `compiler/real/scene_osm.py:275–276`, `compiler/real/scene_osm.py:315–317`, `compiler/terms.py:102–108`
4. **High · ROAD-1 installs output after a lane obstruction failure.** A generated face spanning a 0.28 m kerb step within 1.1 m of the lane can trip the visual obstruction check. The builder still replaces the existing package and ZIP before the CLI returns failure. `compiler/adapters/beamng/road.py:486–495`, `compiler/adapters/beamng/build.py:481–505`
5. **Medium · FAC-FP replay bypasses the ground-level door-step guard.** A supplied door step 3 cm high and 0.8 m deep can extend onto the lane. Replay emits it directly, and the final obstruction check starts 25 cm above the lane floor. `compiler/adapters/beamng/facade.py:3050–3074`, `compiler/adapters/beamng/facade.py:3144–3147`, `compiler/adapters/beamng/check.py:254–256`
6. **Medium · USE-1 silently resolves conflicting duplicate units by input order.** Two standing records with the same unit ID and equal areas, one residential and one retail, can produce either main use when their order is reversed. The second record is discarded before comparison. `tools/acquire/bag_use.py:125–152`
7. **Medium · Saved-token reads follow symlinks and check a different lookup from the read.** A symlink to a mode-0600 file passes the mode check and its contents are read as the token. The code also accepts nonregular files, so a mode-0600 FIFO can block the fetch. `tools/acquire/mapillary_fetch.py:43–51`
8. **Low · The US missing-grid regression test is skipped when GEOID18 is absent.** The class-wide skip suppresses the test that should exercise an empty grid directory. The existing Dutch and Norwegian registered-operation assertions remain intact. `compiler/tests/test_place2.py:55`, `compiler/tests/test_place2.py:114`, `compiler/tests/test_geodesy.py:140–151`

VERDICT: CHANGES-REQUIRED

## Coordinator disposition
Fix 1, 2, 3, 5, 6, 7, 8 (REV4-FIX). 4: not a change - writing outputs and exiting 3 on an obstruction is the documented
behaviour, kept for diagnosis; only an exit-0 build is handed to testing. Recorded as a residual.
