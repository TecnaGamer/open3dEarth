# RESEARCH REPORT: recovering street-panorama poses offline and reading wall colour and material from them

- Task: DEMO-16   Workstream: demo / appearance (3D facades)   Author model: claude-opus-5-5   Date: 2026-12-07
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION
- Private-data note: no photo, crop, derived pose or derived fact is in the repo. Photos are Mapillary CC BY-SA 4.0;
  everything derived stays in the data root (`<data>/demo16/`, `<data>/derived/demo16_photo_obs_2026-12-07/`).

## 1. Executive summary
- Result: poses were NOT recovered to the pre-registered bar, so no photo facts ship. The observation file
  exists with zero facts and loads (`<data>/derived/demo16_photo_obs_2026-12-07/`). LOCAL-MEASURED.
- SfM itself works offline on CPU. Both 2025 sequences reconstruct completely: 53/53 and 31/31 panoramas,
  mean reprojection 0.75 px, about 5-8 min each with 2 threads. LOCAL-MEASURED
- Registration to our frame is the weak step. Check points (released LoD2 eave corners, clicked by eye before
  scoring, not used in fitting) gave these angle errors in 2048-px equirect pixels (bar: median <= 6, p90 <= 12,
  >= 8 points on >= 3 buildings):
  - sog30: refined median 25.5 px (about 4.5 deg), GNSS-only 37.3 px, n=4, all on one building;
  - 3siL97: refined median 49.7 px, GNSS-only 57.2 px, n=2.
  Refinement helps, but it is about 4x off the bar, and both sequences also fail on the number of check points.
  LOCAL-MEASURED (few points, one annotator)
- Why: (1) aerial lidar has too few wall points to fix the along-street position, and lidar-only ICP slid 25 m
  on one sequence; (2) adding exact released LoD2 wall planes and a degeneracy-aware GNSS prior removes the slide,
  but a post-hoc overlay still shows metre-level position error on near objects; (3) this area has few unambiguous
  building corners. Cantilevers and arcades missing from LoD2 hide the corners the model predicts, and
  same-height row junctions are ambiguous in height. LOCAL-MEASURED / DEDUCED
- The method is generic (equirect + GNSS + released walls + classified lidar). The repo module and 13 synthetic
  tests are in place. The colour, material and floors extractor was written but not run, because no wall passed the
  pose gate.

## 2. Requirements and problem IDs
Decision AD (facades as 3D geometry; photos become evidence), AC (degrade in accuracy, not in finish), AA.3 (local
tools only). DEMO-11 showed that Mapillary poses are off by metres and degrees (4 of 6 walls showed the wrong facade);
DEMO-12 showed that colour read from the hazy aerial city texture fails its bars. Invariant addressed: a photo fact
may be OBSERVED only if the photo's pose is verified against geometry we ship, on check points not used in fitting,
and the fact itself passes a bar fixed before scoring.

## 3. Existing research and implementations
- Structure from motion: COLMAP (Schonberger & Frahm, CVPR 2016, "Structure-from-Motion Revisited"), used here via
  pycolmap 4.2.1 (BSD-3-Clause, PyPI wheel, CPU). COLMAP 3.12+ supports camera rigs; panoramas are handled by
  rendering virtual pinhole views with fixed relative rotations (the approach of COLMAP's panorama example). PUBLISHED
  (package metadata and API read locally; papers not re-read for this task).
- Registration of an SfM model to a reference: similarity from camera centres to GNSS (Umeyama 1991), then ICP
  (Besl & McKay 1992; point-to-plane: Chen & Medioni 1992). Degenerate geometry handling: Zhang, Kaess & Singh,
  ICRA 2016, "On degeneracy of optimization-based state estimation problems". PUBLISHED (from memory of the papers;
  not re-read; no claim here depends on their numbers).
- Alternatives not run: OpenSfM (Mapillary's own SfM, BSD-2), learned features (SuperPoint/LightGlue; licence and
  weights not vetted), direct registration of images to the textured city mesh (DEMO-11 tried SIFT against city
  rectifications: 0/10 pairs).

## 4. Candidate approaches
- A (run). Per-sequence SfM (8 virtual 90-deg views per panorama as a rig) -> Sim3 to the release frame:
  gravity from the panoramas, 2D similarity to Mapillary computed positions, then robust point-to-plane ICP with
  scale against trusted geometry, then per-panorama refinement from its own observations.
- A1 lidar only (AHN5 ground + roofs + sparse walls); A2 lidar + degeneracy-aware GNSS prior; A3 lidar + released
  LoD2 wall planes + prior.
- B (not run). Register each panorama directly to rendered LoD2 silhouettes (edge alignment). Expected to suffer
  from LoD2 lacking cantilevers/arcades (seen here).
- C (baseline). Mapillary computed_geometry + computed_compass_angle, camera at ground + 2 m.

## 5. Comparative evaluation
### 5.1 Set-up (LOCAL-MEASURED)
- Data: the 84 downloaded 2025 panoramas (2048 x 1024; 53 of 74 and 31 of 50 in two sequences by one creator, handheld,
  about 3 s apart), released LoD2 walls (2 027 segments, 31 buildings near the route), AHN5 lidar crop already in the
  release frame (DEMO-14; ground offset +0.009 m vs the release).
- Views: 8 virtual 90-deg 640 px views per panorama (yaw every 45 deg, pitch +10 deg) as a fixed rig. pycolmap SIFT,
  sequential matching (overlap 6, rig expansion), incremental mapping with intrinsics and rig fixed.
- Criteria fixed before results: handoffs/DEMO-16-1.md, amendments A1 (eave corners only, real corners only, per
  reconstruction, >= 3 buildings) and A2 (blind sheets: crop centred on the refined prediction + hidden random
  offset). A third change, LoD2 walls added to the fit, was recorded in DEMO-16-4 before any score.

### 5.2 SfM (LOCAL-MEASURED)
| Sequence | Panos in model | Views | 3D points | Mean reprojection |
|---|---|---|---|---|
| 3siL97 | 53/53 | 424 | 24 116 | 0.75 px |
| sog30 | 31/31 | 248 | 14 446 | 0.75 px |

### 5.3 Registration variants (LOCAL-MEASURED; offset = median distance from the Mapillary computed position)
| Variant | Seq | Plan offset | Camera height (IQR) | Point-to-plane median | Points matched |
|---|---|---|---|---|---|
| A1 lidar only | sog30 | 24.7 m (slid) | 0.99 m (0.24) | 0.13 m | 541/13 423 |
| A1 lidar only | 3siL97 | 2.3 m | 2.03 m (0.24) | 0.17 m | 1 561/22 082 |
| A2 + GNSS prior (degeneracy-aware) | sog30 | 0.36 m | 1.64 m (0.27) | 0.14 m | 384 |
| A2 + GNSS prior | 3siL97 | 1.95 m | 2.02 m (0.25) | 0.18 m | 1 566 |
| A3 + LoD2 wall planes | sog30 | 3.15 m | 1.62 m (0.14) | 0.15 m | 2 591 |
| A3 + LoD2 wall planes | 3siL97 | 1.39 m | 1.64 m (0.68) | 0.18 m | 2 922 |
In A2 both plan directions were flagged degenerate: lidar alone fixes height only. In A3 none were flagged. A3 is
the scored variant; per-pano refinement moved cameras by 0.04-0.05 m median. Peak memory 0.55 GB per run.

### 5.4 Check points (LOCAL-MEASURED, A3 poses)
I looked at 36 candidate views: 12 of the 23 GNSS-centred v1 candidates (the rest of v1 was dropped for the blind
A2 sheets), then all 24 blind ones. 7 clicks were identifiable, 6 distinct corner observations after removing a
duplicate. Error in 2048-px equirect pixels:
| Seq | n (buildings) | GNSS-only median / p90 | Global Sim3 median | Refined median / p90 | Bar |
|---|---|---|---|---|---|
| sog30 | 4 (1) | 37.3 / 42.8 | 25.7 | 25.5 / 34.5 | FAIL (count and error) |
| 3siL97 | 2 (1) | 57.2 / 66.9 | 50.0 | 49.7 / 59.7 | FAIL (count and error) |
Post-hoc decomposition: on building 2364 the predicted eave is 1.5-6 deg above the clicked one and azimuth errors are
+-3-5 deg. A post-hoc overlay (one panorama) shows the hotel outline about 10-20 px off, but a kiosk about 10 m away
50-80 px off with both poses. This points to camera position error of the order of a metre. HYPOTHESIS: the LoD2
eave also sits above the visible parapet on 2364, which adds to the elevation bias.

### 5.5 Facts
Not run. No sequence passed, so by the pre-registered rule no wall was selected, annotated or extracted.
`s6_walls.py`, `s7_extract.py`, `s8_score.py` and `s9_write.py` exist in `<data>/demo16/scripts/` (untested on real data).

## 6. Failure modes and limitations
- Degenerate geometry: a street with parallel facades and flat ground does not fix the along-street position.
  Aerial lidar (1-6 points per m2 on walls) gives only ground/roof planes, and the fit slid 25 m. Fix used: a
  degeneracy-aware GNSS prior plus exact LoD2 wall planes. Residual: metre-level position error near the camera.
- Model vs reality: released LoD2 lacks cantilevers and arcades (Wilhelminapier area). The camera walks under
  overhangs that the model does not have, so predicted corners are hidden, and SfM points on overhang undersides
  have no matching plane.
- Check-point supply: eave corners that are unambiguous are rare. In rows of same-height buildings the junction's
  azimuth is clear but its eave height is not (parapets, railings). Most sheets gave nothing; 6 corner observations
  on 2 buildings in total. One annotator.
- Input resolution: the stored panoramas are 2048 px wide (0.176 deg per px); full-resolution 7680 px images were
  not downloaded (needs the Mapillary API).
- Resource incident: one registration attempt reached about 21 GB (Python dict voxel index, unbounded wall sampling)
  and pushed the shared PC into swap. Rewritten to sorted int64 keys, chunked bincount covariance and exact
  wall planes: 0.55 GB peak. All stages now run under `prlimit --as=8 GB`.

## 7. Cross-system dependencies
- facade.py: `load_observations`, `OBS_FACTS` (`wall` = {rgb, material}, `floors`) are used as is; not edited.
  photo_poses.observation_doc writes OPEN facts with CC BY-SA licence, attribution (creator per image), and
  `mapillary:<image id>` + `wall:<feature>_seg<k>` ids.
- DEMO-14 lidar crop in the release frame is reused read-only. A change to the release frame invalidates the
  registered poses (they are frame coordinates).
- Check points depend on LoD2; fit A3 also uses LoD2 walls. The check therefore measures agreement with the shipped
  model (what projection needs) but cannot detect a LoD2 error shared by fit and check.

## 8. Recommended experiments and acceptance criteria
Pre-registered criteria for this run: handoffs/DEMO-16-1.md (+ amendments A1, A2 in DEMO-16-1/-2, LoD2-wall fit in
DEMO-16-4, all before scores). Next (set before running):
- E1 per-pano silhouette/edge alignment: refine each panorama's 6 DOF by matching image edges (sky line, vertical
  corner edges) to the rendered released walls. Same check bar, on a street with simple punched-window blocks
  (more unambiguous corners), >= 8 points over >= 3 buildings.
- E2 full-resolution panoramas (7680 px; needs Mapillary API access, an account decision for the owner) or the 2015-2020
  perspective sequences (intrinsics unknown, would have to be self-calibrated).
- E3 vertical-edge check points (azimuth only) as a second, pre-registered metric, so row junctions are usable.

## 9. Recommendations supported by evidence
- Do not project these photos onto walls yet. The best poses are about 4.5 deg (25 px) off on check points, and
  colour sampling within a 1 m inset needs about 1 deg at 20 m.
- Keep the method: SfM is reliable (100% registration, 0.75 px). The registration needs E1 (per-image alignment
  to released edges), because point-to-plane ICP on sparse SfM points cannot fix metre-level local error.
- Keep `photo_poses.icp_sim3`'s prior and degeneracy handling. Without them a street scene can slide by tens of
  metres while every residual looks fine (median 0.13 m in the failed run).
- Colour: insufficient evidence (not measured).

## 10. Unresolved questions
- Whether per-image edge alignment reaches 1 deg on these 2048-px panoramas.
- Whether the residual is pose error or LoD2 eave definition (parapet vs eave) on 2364.
- Whether CC BY-SA share-alike applies to wall facts derived from the photos (not legal advice).

## 11. Primary-source references (accessed 2026-12-07)
1. pycolmap 4.2.1 on PyPI (https://pypi.org/project/pycolmap/), BSD-3-Clause (COLMAP licence); API introspected
   locally. Venv manifest `<data>/envs/demo16/O3E_MANIFEST.json`.
2. Mapillary images and manifest `<data>/raw/mapillary_rotterdam_2026-12-07/manifest.json` (CC BY-SA 4.0, creator
   per image; fetched by an earlier task).
3. AHN5 point cloud crop in the release frame from DEMO-14 (`<data>/derived/demo14_shapes_2026-12-07/work/`),
   CC0-1.0 (AHN) and CC BY 4.0 (GeoTiles sub-tiling), as recorded in its MANIFEST.
