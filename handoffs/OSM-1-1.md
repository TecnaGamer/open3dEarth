# OSM-1 checkpoint 1 (research/audit, read-only)

Done
- Census of the OSM extract the compiler uses for Fells (region fellspoint_place3 -> `<data>/raw/osm_fellspoint_north_2026-12-08/overpass.json`,
  osm_base 2026-12-09T02:46:48Z), clipped to the region box (EPSG:6347, 500 x 750 m). Written to research/places/osm1/census_fells.json.
  Tagged in region: 915 nodes, 1639 ways, 30 relations; 296 distinct keys.
- Usage scan of compiler/, tools/, native/ for 120 OSM keys as string literals (scratchpad script usage.py; results summarised in the report).
- Lidar check: building:levels (169 buildings with lidar) vs lidar p70: levels x 3 m + 1 m has median error -0.67 m, MAE 1.44 m;
  median lidar height per level 3.6 m; 99.5% of footprints have lidar cover >= 50%.

Assumptions
- Census and height scripts are light (<2 s); run with nice only, not under the heavy lock (two builds held it).
- DEM (EPSG:26918) grid taken as aligned with EPSG:6347 (same bounds; the compiler does the same).

Open / remaining
- Web: taginfo/wiki global statistics for key tags.
- OSM-adjacent pointers (Overture etc.) from research/places/DATA_SOURCES.md.
- Write REPORT.md (template, 11 sections), opportunity table, top-10 tasks, run check_public_text.

Continuation: scratch scripts in the session scratchpad (census.py, usage.py, heights.py); rerun with
`nice envs/py/bin/python -I <script> ...` from `<data>`.
