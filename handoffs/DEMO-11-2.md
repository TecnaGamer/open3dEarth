# DEMO-11 checkpoint 2

## Done since checkpoint 1
- City rectification fixed; 12 walls rectified (city mesh), 6 walls x 2 panos rectified with the raw Mapillary pose.
- Pano pose: raw Mapillary pose is off by metres/degrees (w10 shows a building corner mid-wall; w09 pano shows a
  different facade from the city mesh). Pose search by gradient NCC did not converge (NCC 0.04-0.20). SIFT+RANSAC
  homography pano-vs-city: 10/10 pairs rejected (degenerate, 9-59 inliers). Pano scored only in its own frame.
- GT `<data>/demo11/work/gt/gt_v1.json` sha256 597fb6f7...fa09, 2026-12-07T23:37:58Z, before any extractor code.
  10/12 walls readable from the city mesh (w08 untextured above 5.7 m; w11 roof painted onto wall).
- Classical extractor v1 (`s5_extract.py`), city, pre-registered same-type IoU>=0.3: openings P 0.495 R 0.446;
  windows P 0.548 R 0.440; balconies 0/14; floors exact 4/10 (within 1: 8/10); bays exact 5/7. Emits 8 and 27
  elements on the 2 unreadable walls (no self-check). Pano own frame: openings P 0.50 R 0.435 (n=23).
- OWLv2 base (Apache-2.0, 620 MB safetensors, `<data>/models/owlv2-base-patch16-ensemble_2026-12-07` with MANIFEST),
  CPU 2 threads, 5.7-10 s per wall, threshold 0.15 fixed before running: city openings P 0.795 R 0.277; windows
  P 0.795 R 0.341; balconies P 0.15 R 0.43; floors exact 2/10; bays 4/7; 0-1 elements on unreadable walls.
- POST-HOC hybrid (OWLv2 seeds + grid completion + classical ground floor): city openings P 0.581 R 0.446; windows
  P 0.62 R 0.48; floors 3/10 (within 1: 7/10); bays 6/7. Post-hoc subset of punched-window walls w00-w05 (57 GT):
  hybrid P 0.90 R 0.81, classical P 0.71 R 0.74, OWLv2 P 0.91 R 0.56.
- GT problem found after scoring: w09 city has ribbon windows; GT v1 annotated 6 separate windows per row. Kept v1.
- Pre-registered thresholds (P,R >= 0.8; floors 10/12; bays 9/12) NOT met by any method on the full set.

## Running
- `s9_lidar.py` (AHN4 37HN1_08 + 37HN1_03 points in front of each wall; protrusion zone 0.6-2.5 m, > 3 m high).

## Next
- Lidar numbers; report `research/demo-11-facade-layout.md`; optionally keep the scripts under `tools/facade_layout/`.
