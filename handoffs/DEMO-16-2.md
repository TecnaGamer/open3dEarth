# DEMO-16 checkpoint 2 (about 50 tool calls)

## Done
- Scripts in `<data>/demo16/scripts/`: s0_scene (project env: GNSS prior per pano in the release frame, lidar ground
  under it, 2 027 released wall segments of 31 buildings), s1_render (8 rig views per pano; pitch sign bug found by
  eye and fixed before use), s2_sfm (pycolmap rig SfM), s3_register (gravity + GNSS 2D similarity, lidar ICP Sim3,
  per-pano refinement on lidar-snapped points; written, not yet run), s4_pick (check-point candidates + sheets),
  run_sfm.sh (render + SfM, each stage under the shared flock).
- Check-point candidates frozen: `work/checks/candidates.json` sha256 e34a0e64...0733e (23 eave corners).
- First picks on GNSS-centred crops (`work/checks/picks_v1.json`, sha256 1fba4020...fc1e00): only 3 of 14 viewed
  candidates identifiable (one physical corner twice). Reasons: GNSS-predicted views look under an overhang or at
  the wrong building (the GNSS pose is that far off), or the target is one of several similar junctions in a row.
  Example baseline error visible on #10: the corner is about 6 deg from the GNSS prediction.

## Waiting
- run_sfm.sh waits on /tmp/o3e-heavy.lock (held by DEMO-14's render job, not mine). Background task id bixoe2pb7.

## Planned amendment A2 (to be recorded before any check-point score is computed)
- If GNSS-centred crops give too few identifiable points, new sheets will be centred on the refined prediction plus a
  hidden random offset (yaw +-12 deg, pitch +-6 deg, stored in the file, not shown) so the crop centre carries no
  pose information; same candidate rule, plus candidates newly visible from refined positions. Junction corners in
  rows are excluded unless the junction is a silhouette. Bars unchanged.

## Continuation
1. When SfM is done: `<data>/envs/demo16/bin/python -I <data>/demo16/scripts/s3_register.py <data> <data>/demo16/work <seq>`
   (under flock). Check SfM coverage and the non-check-point criteria first.
2. s5: score check points (angle -> equirect px at 2048) for GNSS baseline and refined poses.
3. Then wall selection, GT sheets, GT file + sha256, extractor, scoring, output file, load check, tests, report.

## Amendment A2 recorded (before any check-point score was computed)
As planned above: blind sheets `work/checks/v2/` from s4b_blind.py (90 deg crops, centred on the refined prediction +
hidden offset yaw +-12 / pitch +-6 deg, seed 1617). Scored together with picks_v1 (unchanged). Bars unchanged.
