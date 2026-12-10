# MARK-2 (US markings, 2026-12-10) checkpoint 1

Note: an earlier, different MARK-2 task (2026-12-04, NO/NL conventions registry v2) owns compiler/tests/test_mark2.py
and the committed handoffs/MARK-2-final.md. This task therefore uses compiler/tests/test_mark2_us.py and will keep the
earlier final record verbatim below its own when it writes handoffs/MARK-2-final.md.

## Done (read-only investigation, ~25 tool calls)
- Read MARK-1 report, GROUND-1 audit (G5), GEN-4 final (commands), build.py, run.py, furniture.py (zebra/paint
  draping), release.py, check.Ground, scene_osm road width ladder, kerb_osm.lidar_buffer.
- Fells release (pier1 342b8ba8...) OSM input = raw/osm_fellspoint_north_2026-12-08/overpass.json, sha256 9b3a459e...,
  which the release provenance names (source_version "sha256:9b3a459e..."): usable as a fail-closed identity check.
- furniture.georef reproduces released OSM centrelines to 0.64 mm max (LOCAL-MEASURED, 4,677 vertices).
- Released road features carry width_rule `lidar_kerb(l=..,r=..)` (per-side kerb offsets, left = left of the OSM
  way direction) or `osm_lanes(..)`/`class_default(..)` (symmetric). Road class = car carriageway only (ramps and
  walks are class footway). 32 marked crossing nodes (18 lines, 6 ladder, 8 yes), 20 unset at traffic_signals;
  13 signal/stop-all junction nodes, 7 directional stop nodes; perpendicular/diagonal parking on 9 ways.
- No other task has uncommitted edits in build.py/run.py at this time (git diff --stat empty).

## Next
Write compiler/adapters/beamng/DESIGN_MARK2.md (sections 1-4 = pre-registration), hash it, then implement
us_markings.py + us_markings_rules.json + hooks + tests, then builds under flock.
