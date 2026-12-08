# DEMO-16 checkpoint 4 (about 120 tool calls)

## Results so far (LOCAL-MEASURED)
- SfM (pycolmap 4.2.1, rig of 8 views, CPU 2 threads, ~5-8 min per sequence): 3siL97 53/53 panos (424 views,
  24 116 points, mean reprojection 0.75 px); sog30 31/31 panos (248 views, 14 446 points, 0.75 px).
- Registration v1 (lidar-only ICP, no prior): sog30 slid 25 m along the street (gnss offset median 24.7 m, camera
  height 0.99 m) -> failure. Root cause: aerial lidar walls are too sparse (1-6 pts/m2) for 0.5 m voxel planes, so
  only ground/roofs constrain and the plan directions are degenerate. Saved in work/reg_v1/.
- Registration v2 (lidar-only + degeneracy-aware GNSS prior, sigma 3 m): both plan translation directions flagged
  degenerate in both sequences; plan then comes from GNSS. Saved in work/reg_lidar_only/.
- Registration v3 (running): lidar + released LoD2 wall planes (sampled 0.2 m, walls within 45 m, below 45 m) + prior.
  Recorded BEFORE any check-point score: LoD2 walls are now used in fitting; check points are LoD2 eave corners
  (image clicks are independent; the check measures agreement with the released model, which is what projection
  onto our walls needs, but it does not detect a LoD2 model error shared by fit and check).
- Memory: the first v3 attempt was OOM-killed (machine swap 57/62 GB, shared); wall sampling and covariance were made
  lean (bincount instead of add.at).
- Check points, sequence 3siL97: only 1 physical corner identifiable on v1 + v2 sheets (2 clicks). Main cause: the
  camera walks under cantilevers/arcades that the released LoD2 model does not have. By the pre-registered rule
  (>= 8 points over >= 3 buildings) 3siL97 cannot pass -> its poses are not used for facts.
- Repo: GNSS prior + degeneracy handling in photo_poses.icp_sim3; test_demo16 12 tests OK (new degenerate-street test).

## Shared-PC incident and rule change (coordinator, 2026-12-07 ~21:25)
- My registration v3 job reached about 21 GB and pushed the PC into swap (it also hurt another project's game run).
  Cause: the plane map used a Python dict over millions of voxels plus full-size (n,3,3) temporaries, and the LoD2
  wall sampling was not bounded. Stopped cleanly (my PIDs only) at 21:25.
- New rules followed from now on: every heavy job < 8 GB (guard `prlimit --as=8000000000`), 2 threads, nice 19,
  under /tmp/o3e-heavy.lock; NO heavy jobs 21:30-22:32 EST.
- Fix: PlaneMap rewritten: sorted int64 voxel keys + searchsorted (no dict), chunked covariance by bincount; wall
  sampling limited to walls within 45 m and below 45 m, float32. Unit tests still 12/12 OK.
- run_reg.sh / run_sfm.sh now wrap every stage in prlimit; registration scheduled to start after 22:33 (task
  b712y2wlh), through the lock; it prints peak RSS.
