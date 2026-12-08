# DEMO-16 checkpoint 1: design + pre-registration (written before any pose, check-point or colour result)

## Done so far
- Read AGENTS.md, DECISIONS AA-AD, research/demo-11-facade-layout.md, handoffs/DEMO-12-final.md, DEMO-14-2/3.
- Data: Mapillary manifest has 382 images; 2025 360 panoramas are 2 sequences by one creator (mapconcierge,
  2025-06-19, handheld/backpack, ~3 s apart): 3siL97... 53 of 74 downloaded, sog30... 31 of 50 downloaded (84 total;
  stored at 2048 x 1024, so about 5.7 px per degree). The camera operator is visible near the bottom.
- Venv `<data>/envs/demo16` (pycolmap 4.2.1 BSD-3, OpenCV 5.1 headless, numpy, scipy, Pillow; 544 MB; PyPI wheels,
  O3E_MANIFEST.json). No model weights downloaded (COLMAP SIFT is built in).
- Lidar: AHN5 crop already in the release frame (`<data>/derived/demo14_shapes_2026-12-07/work/ahn5_crop_frame.npz`,
  11.0 M points, same frame digest e4f7e43d... as DEMO-12; DEMO-14 measured the lidar-vs-release ground offset at
  +0.009 m). Read-only use.

## Method (not city-specific; inputs: equirect panoramas + any GNSS prior + released LoD2 + classified lidar)
1. s1_render: each panorama -> 8 virtual pinhole views (90 deg FOV, 640 px, yaw every 45 deg, pitch +10 deg) with
   fixed, known rotations (a rig). Names `<capture index>_<id>.jpg` so sequential matching follows capture order.
2. s2_sfm: pycolmap SIFT, rig config (cam_from_rig fixed), sequential matching with rig expansion, incremental
   mapping with intrinsics and rig fixed. One run per sequence.
3. s3_register: (a) Sim3 SfM -> release frame from camera centres vs Mapillary computed_geometry (robust); camera
   height prior = lidar ground + unknown constant (solved). (b) refine with geometry we trust: SfM 3D points vs AHN
   lidar (building + unclassified facade points + ground) by robust point-to-plane ICP with scale; (c) optional final
   check against LoD2 wall planes. Fitting never uses the check points below.
4. s4_checkpoints: hand-picked image positions of released LoD2 building corners (vertical wall edge at the eave or at
   ground), picked by eye on gridded crops that show no projected model geometry. Crops are centred on the
   GNSS-only prediction, so both poses are scored on the same clicks.

## Pose acceptance criteria (fixed now)
- Units: equirectangular pixels at 2048 px width (1 px = 0.176 deg). Error = angle between the observed ray and the
  projected LoD2 corner, expressed in those pixels.
- A sequence's poses PASS if, on >= 8 check points (>= 4 different buildings) not used in fitting:
  median error <= 6 px (about 1.05 deg; 0.27 m at 15 m) AND 90th percentile <= 12 px.
- Also required: SfM registered >= 70% of the sequence's panoramas in one model, mean reprojection <= 1.5 px; camera
  height above lidar ground median 1.2-3.0 m with spread (IQR) <= 0.3 m; median SfM-point-to-lidar distance <= 0.3 m
  after refinement.
- Baseline reported on the same clicks: Mapillary computed_geometry + computed_compass_angle, camera 2.5 m above
  lidar ground (the DEMO-11 pose).
- If a sequence fails, nothing from it is used for facts. That is a valid result.

## Fact stage (only for walls seen from passing poses)
- Wall selection (geometry only): released wall segments (facade.wall_segments) whose centre is 5-40 m from a posed
  panorama, viewed at <= 60 deg incidence, length >= 4 m, height >= 5 m; ranked by number of viewing panos; never by
  image content.
- GT by eye BEFORE extractor code: annotation sheets per wall (2-3 photo crops with the projected wall outline;
  outline is needed to know which wall is meant). Per wall: readable y/n (outline on the intended wall, wall >= 50%
  unoccluded), colour family (DEMO-12 set of 8: red_brick, brown_brick, dark_brick, yellow_tan, cream, white, grey,
  glass), material (brick, render, concrete, glass, other), floors (storeys up to the main eave of that wall).
  sha256 of the GT file recorded before the extractor exists.
- Bars (same as DEMO-12, not lowered later): colour family accuracy >= 0.75; material accuracy >= 0.80; floors exact
  >= 0.80; each must answer on >= 30% of readable GT walls; the gate must emit nothing on >= 80% of unreadable GT
  walls. A fact that fails its bar is not shipped. Thresholds tuned only on non-GT walls.
- Output: separate file `<data>/derived/demo16_photo_obs_2026-12-07/facade_observations.json`, kind
  o3e-facade-observations@1, same frame; fact `wall` = {rgb, material} (and `floors` only if it passes);
  source "mapillary ...", licence_class OPEN, ids = image ids + wall id, attribution CC BY-SA 4.0 + creator.
  Load check with `run.py build --facades --facade-observations`.

## Assumptions / open
- The 2025 panoramas see only route s ~350-650 m (DEMO-11); walls elsewhere get no photo fact.
- White balance: camera AWB is used as is, plus a per-pano grey-world check reported; HYPOTHESIS that overcast June
  light makes AWB adequate. Will be judged only through the colour bar.

## Amendment A1 (before any SfM, registration or check-point result exists)
- Check points are eave corners only (ground corners are mostly hidden by people, cars and trees), and only real
  building corners (another wall of the same building turns >= 45 deg within 0.5 m and has the same eave within 1 m),
  10-50 m away, 5-45 deg elevation, unoccluded by released walls (ray test); sky-silhouette corners first.
  Curved facades give no check points. Script `<data>/demo16/scripts/s4_pick.py`, 23 candidates,
  `work/checks/candidates.json` (sha256 recorded in DEMO-16-2).
- The bar applies per reconstruction (if the two 2025 sequences merge into one model, pooled); >= 8 identified check
  points over >= 3 buildings (was 4: only 5 buildings per sequence offer true corners at all). Bars unchanged.
- Each click gets a confidence (sure / probable / cannot identify); only "sure" and "probable" are scored, decided
  before scoring; "cannot identify" is reported as a count.
