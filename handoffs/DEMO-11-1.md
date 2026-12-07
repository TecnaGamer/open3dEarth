# DEMO-11 checkpoint 1 (researcher + feasibility experiment, opus)

## Done
- Venv `<data>/envs/demo11` (python 3.14; opencv-python-headless 4.x, scipy, numpy, pillow, pygltflib). No models yet.
- Scripts (data root, not repo): `<data>/demo11/scripts/s1_select.py` (street-facing LoD2 wall segments of usable
  DEMO-4 buildings, using `facade.wall_segments`; Mapillary positions to the release frame), `s1b_pick.py`
  (12 walls: geometry and pano availability only, never image quality), `s2_rectify.py` (5 cm/px rectification from
  the DEMO-4 textured mesh and from 360 panoramas with the Mapillary pose, camera 2.5 m above the lane, no refinement),
  `s3_gridview.py` (1 m grid views for annotation).
- 53 candidate street-facing segments; 12 picked; 6 of them have 2025 360 panoramas in front (panos exist only along
  route s 350-650; flat images have no intrinsics in the manifest and are not used).
- Licence survey (sonnet sub-agent, web, PUBLISHED with URLs; to go into the report): OWLv2 Apache-2.0, Grounding DINO
  Apache-2.0 (O365 data academic-only), Florence-2 MIT (florence-community native port), SAM2 Apache-2.0 (SA-1B
  research-only data), OneFormer/UperNet MIT tags on ADE20K (images non-commercial), Mask2Former ADE CC BY-NC,
  NVIDIA SegFormer and its CMP fine-tunes NVIDIA research licence, Ultralytics AGPL, YOLO-World GPL. CMP facade
  database CC BY-SA; eTRIMS research; LabelMeFacade non-commercial. ADE20K-150 has windowpane, door, railing, awning,
  balustrade; no balcony, no shopfront.

## Bug found and fixed
- City rectification depth buffer started at +inf with a "keep larger" test: every wall came out black. Fixed (-inf).

## Pre-registered acceptance criteria (written BEFORE the hand annotation and before any extractor run)
- Ground truth: per wall, boxes in wall metres (u from left seen from outside, z from wall bottom): window, door,
  shopfront (glazed ground-floor run), balcony (slab/railing zone), plus floor count and bay (window column) count.
  One annotator (this agent), from the gridded city and pano views; annotation reading error ESTIMATE +-0.2 m.
- Match rule: same type, IoU >= 0.3 (greedy by IoU). Report P, R, F1 per source; centre error median.
- "Usable to drive the generator" if, on the city-mesh source: windows P >= 0.80 and R >= 0.80; floors exact on
  >= 10/12 walls; bays exact on >= 9/12. Pano source scored on its 6 walls with the same thresholds.
- Doors, shopfronts, balconies: reported, no threshold (small n). Balcony depth: not measurable from images; lidar
  check separately.

## Next
- Hand annotation -> `<data>/demo11/work/gt/` (sha256 + time recorded), then classical extractor, then (if time) one
  open-vocabulary model (OWLv2, Apache-2.0, safetensors) on CPU, then report `research/demo-11-facade-layout.md`.
