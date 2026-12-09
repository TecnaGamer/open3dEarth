# FELLS-7 checkpoint 1 (2026-12-09)

Done (uncommitted): road.py (curb walls drawn with `o3e_v_road_kerb_step_<style>`: `wall_parts`, `_wall_u`, `_wall_z`,
`kerb_step_maps`; 6 cm foot strip in `strips`, gutter starts after it; light arris when the release has class
`kerb`; `_split_at_polygons` cuts ground triangles along data-file polygons; README text conditional), build.py
(hook for class `kerb` non-up triangles; `walls_report`), docs/ROAD_LOOK.md 12, DESIGN.md 21 note, new
compiler/tests/test_fells7.py (8 OK), test_fells5 "swapped not copied" now asserts area (count may grow).
Fail-first: `<data>/build/tmp/fells7/failfirst_base*.txt` (HEAD archive in `<data>/build/tmp/fells7/base_tree`).
Brick colour: data fix `<data>/derived/fells7_2026-12-09/waterfront.json` (script `<data>/build/tmp/fells7/brick_colour.py`).
Pier/quay: documented only (deck points are lidar class 1, not in the bare-earth DEM; compiler change needed).
Running: `<data>/build/tmp/fells7/run_fells7.sh build check rot_base rot_new ident` (log run_all.log).
Remaining: check results, Rotterdam identity, renders (render_package.py), viewer o3e_fellspoint_5, final handoff.
