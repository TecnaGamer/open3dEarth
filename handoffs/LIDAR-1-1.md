# LIDAR-1 checkpoint 1 (2026-12-08)

## Done
- Part C delegated to a sonnet subagent: `research/places/DATA_SOURCES.md`, `research/places/LICENCES_BALTIMORE.md`
  written (web reads only, nothing downloaded, nobody contacted). Not yet reviewed line by line.
- Design note first: `compiler/adapters/beamng/DESIGN_LIDAR1.md` (invariants L1-L5, P_PLANES fixed before results).
- `lidar_shapes.py` (additive; P untouched):
  - `crop_pdal` + CLI `crop-pdal` (project PDAL path, point format 1, keeps rn/nr/intensity/GPS time);
  - `to_frame` carries rn, nr, intensity; `Cloud.extra`, `Cloud.select_building` (rule L1), in_poly uses it;
  - `segment_planes`, `fit_plane`, `_choose_planes`, `roof_detail`, `_snap_ridges`;
  - `terrace_mesh` takes heights OR planes (flat = (0,0,h), identical arithmetic); crossing edges split; seams welded;
  - CLI `run`/`render`: `--roof planes`, `--building-classes`, `--corridor-m`.
- Tests: `compiler/tests/test_lidar1.py` 7 OK; `test_demo14.py` 21 OK.
- Found by tests (not tuned on real data): a ridge 0.33 m off the cell boundary left a sliver wall (A1 failed);
  fixed by `_snap_ridges` (ridge_snap_m 1.0) and `seam_tol_m` 0.15 welding. Recorded as added parameters.
- `tools/eval/lidar1_uses.py` written (part B measurements), not yet run.

## Waiting
- crop-pdal + frame of the Fells tile into `<data>/derived/lidar1_2026-12-08/work/` (queued on the heavy lock).

## Remaining
1. Rotterdam identity: rerun DEMO-14b produce (release da5521ef, `<data>/derived/demo14_shapes_2026-12-07/work/
   ahn5_crop_frame.npz`, route `<data>/out/demo17/route.json`, source.json, expected_walls.json) -> sha 4744a5d9...
2. Fells run: `run --roof planes --building-classes 1 --corridor-m 2000 --route <data>/out/fells4/route.json`.
3. Level o3e_fellspoint_lidar (before/after, flags from `<data>/build/tmp/fells4/build.sh` + open-only facts), check.
4. Renders of a sample of corrected and refused buildings (waterfront, corners, a main street).
5. Part B run; research/places/LIDAR_USES.md; handoff final.
