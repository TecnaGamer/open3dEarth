# DEMO-16 checkpoint 3 (about 75 tool calls)

## Done since checkpoint 2
- Repo: `compiler/adapters/beamng/photo_poses.py` (numpy only: equirect/rig geometry, gravity+GNSS init, voxel
  PlaneMap, Sim3 point-to-plane ICP, per-pano refinement, check-point error + pre-registered gate, wall mask,
  dominant colour, colour family/material rules, observation document writer). `compiler/tests/test_demo16.py`:
  11 tests pass in envs/py (synthetic street cloud: ICP recovers a Sim3 from 2 m GNSS noise + 2 wild fixes to
  < 0.10 m; a bad init stays wrong and the check-point gate rejects it; per-pano refinement with 7% outliers;
  occluder rejection; doc loads with facade.load_observations and fails closed on another frame).
- Data-root drivers: s3_register (now uses the repo module), s4b_blind (amendment A2 sheets), s5_checks (scoring),
  s6_walls (wall selection, rectification, GT/tune sheets), s7_extract (params JSON).
- Views rendered (672 = 84 panos x 8). SfM queued: the lock was taken by another job at 20:51; my s2_sfm waits.

## Continuation
- After SfM: s3_register per sequence (repo, data, work, seq) -> s4b_blind (data, work, 16, seqs) -> pick by eye ->
  s5_checks -> if a sequence passes: s6_walls -> GT file + sha256 -> tune params on tune walls -> s7 -> score -> write.
