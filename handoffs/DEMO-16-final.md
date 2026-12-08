# DEMO-16 final: offline photo poses + photo wall facts (researcher + implementer, opus)

Checkpoints: DEMO-16-1 (design + pre-registration + A1), -2 (A2), -3, -4 (results, OOM incident).
Report: research/demo-16-photo-poses.md.

## Result
Poses were NOT recovered to the pre-registered bar, so no photo facts ship (LOCAL-MEASURED).
- SfM works offline. pycolmap 4.2.1, rig of 8 views per panorama, CPU, 2 threads: 53/53 and 31/31 panoramas,
  0.75 px mean reprojection.
- Registered poses vs hand-picked LoD2 eave corners (bar: median <= 6 px, p90 <= 12 px in 2048-px equirect,
  >= 8 points, >= 3 buildings):
  - sog30: refined median 25.5 px (GNSS-only 37.3), n=4, 1 building;
  - 3siL97: refined median 49.7 px (GNSS-only 57.2), n=2, 1 building.
  Both FAIL on error and on count. 3siL97 also fails camera-height IQR (0.68 m > 0.3).
- Causes: lidar-only ICP is degenerate along the street (slid 25 m once); LoD2 lacks cantilevers/arcades; few
  unambiguous corners (6 corner observations from 36 viewed candidates). Post-hoc overlay suggests metre-level
  position error near the camera.
- Output: `<data>/derived/demo16_photo_obs_2026-12-07/facade_observations.json` (+ MANIFEST). Kind
  o3e-facade-observations@1, frame e4f7e43d..., 0 facts, pose-check numbers embedded. It loads with
  facade.load_observations, the function `--facade-observations` calls. A full `run.py build` was NOT run (nothing
  would change with 0 facts).

## Repo (uncommitted; no photos, derived data or machine paths)
- `compiler/adapters/beamng/photo_poses.py` (numpy only): equirect/rig geometry, gravity + GNSS init, PlaneMap
  (sorted int64 voxel keys, chunked), SegmentPlanes (exact released walls), CombinedPlanes, Sim3 point-to-plane ICP
  with a degeneracy-aware GNSS prior, per-pano refinement, check-point error + pose_gate, wall mask, dominant
  colour, colour family/material rules, observation_doc writer (OPEN, CC BY-SA, creator attribution, mapillary ids).
- `compiler/tests/test_demo16.py`: 13 tests OK in envs/py (synthetic only; each validation shown to reject bad
  input: bad init, degenerate street without prior, gate counts/p90, occluders, wrong frame).
- Not edited: build.py, run.py, facade*.py. The M on build.py/run.py/DESIGN.md/lidar_shapes.py in git status belongs
  to DEMO-14b.

## Data root (not committed)
- venv `<data>/envs/demo16` (pycolmap 4.2.1, OpenCV 5.1, numpy, scipy, Pillow; 544 MB; O3E_MANIFEST.json).
- `<data>/demo16/scripts/`: s0 scene, s1 render, s2 sfm, s3 register, s4/s4b check sheets, s5 score, s6-s9 fact
  stage (written; not run, since no pose passed), run_sfm.sh / run_reg.sh (flock + prlimit 8 GB + nice + 2 threads).
- `<data>/demo16/work/`: views, sfm models, reg (A3), reg_lidar_only (A2), reg_v1 (A1), checks (candidates, picks
  with sha256 in checkpoints, score.json, diag overlays).

## Caveats
- One annotator; 6 corner observations; HYPOTHESIS that the LoD2 eave on 2364 sits above the visible parapet.
- My first wall-plane registration reached about 21 GB and pushed the shared PC into swap. Fixed (0.55 GB peak).
  All stages now run under the 8 GB cap.
- 11 of the 23 v1 GNSS-centred candidates were never viewed (superseded by the blind A2 sheets).

## Next (proposal)
- E1: per-pano edge/silhouette alignment to rendered released walls, scored on a simpler street with the same bar.
- E2: full-resolution panoramas (needs a Mapillary account/API decision by the owner).
- E3: an azimuth-only vertical-edge check metric, pre-registered.
