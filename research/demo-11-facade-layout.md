# RESEARCH REPORT: reading each real facade's layout from imagery we have (windows, doors, balconies, floors, bays)

- Task: DEMO-11   Workstream: demo / appearance (3D facades)   Author model: claude-opus-5-5   Date: 2026-12-07
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION
- Private-data note: the experiment used the Rotterdam textured city model (licence NOT cleared, private use only) and
  Mapillary photos (CC BY-SA 4.0). No image, overlay or derived layout is in the repo; they stay in the data root.

## 1. Executive summary
- Partly. On plain punched-window facades a layout can be read automatically; on modern ribbon-window or
  balcony-heavy facades it cannot yet. No method met the targets set before the run. LOCAL-MEASURED, 12 walls, one annotator.
- City-model textures, 10 readable walls, pre-registered rule (same type, IoU >= 0.3). Classical rectify + darkness +
  grid: openings P 0.50 / R 0.45. OWLv2 zero-shot (Apache-2.0, CPU): P 0.80 / R 0.28. Post-hoc hybrid: P 0.58 / R 0.45,
  bays exact 6/7, floors exact 3/10 (within 1: 7/10). Targets were P and R >= 0.8, floors 10/12, bays 9/12. LOCAL-MEASURED
- Split by facade kind (post-hoc): on 6 punched-window walls the hybrid reaches P 0.90 / R 0.81. On 4 modern or
  balcony walls it reaches P 0.17 / R 0.11. Balconies: no method found them reliably (best R 0.43 at P 0.15). LOCAL-MEASURED
- 2 of 12 walls cannot be read from the city model: one is untextured above 5.7 m, one has a roof painted onto it.
  The classical method still emitted 8 and 27 made-up elements on them, so any production use needs a readability gate.
  LOCAL-MEASURED
- Mapillary 360 photos are sharp enough (about 3-5 cm per pixel at 10-16 m, DEDUCED from 2048 px panoramas), but the
  published camera poses are off by metres and degrees. 4 of 6 walls showed the wrong facade or a skewed corner.
  Automatic registration to the city model failed on 10/10 pairs. Street photos are not usable for layouts until
  camera poses are fixed. LOCAL-MEASURED
- Depth (how far balconies and bays stick out) cannot be read from these images. AHN4 lidar (1-6.6 points per m2 on
  walls) gives depth per wall, not per element. Example: full-width balconies on w07 stand out 1.0-1.5 m (1062
  points). It also flags objects in front of a wall. LOCAL-MEASURED
- Recommendation: use extracted layouts as gated parameters for DEMO-10's generator (bay count, window column
  positions, floor bands, shopfront yes/no), with each element labelled OBSERVED or INFERRED. Do not use them as
  per-element truth yet. The next experiment should fix photo poses.

## 2. Requirements and problem IDs
User directive 2026-12-07 (`requirements/USER_DIRECTIVE_2026-12-07_3d_facades.md`): facades as real 3D geometry with
the windows, balconies and distinctive shapes of the actual buildings. Decision AD (facades as 3D geometry; photos become
evidence) and AC (degrade in accuracy, not in finish). Consumer: DEMO-10 generator (`compiler/adapters/beamng/facade.py`,
not edited). Invariant addressed: a generated element may claim to be OBSERVED only if an image measurement supports
it, and never on a wall that the source could not see.

## 3. Existing research and implementations
- Classical: rectification by vanishing points or known geometry, then repetition and symmetry detection
  (Müller et al. 2007 "Image-based procedural modeling of facades", SIGGRAPH; Wu et al. 2010 symmetry detection;
  Teboul et al. 2010 shape-grammar parsing on ECP). HYPOTHESIS that these transfer; papers not re-read for this task.
- Learned facade parsing: trained on CMP (Tylecek & Sara 2013, 606 rectified facades, 12 classes), ECP, eTRIMS,
  LabelMeFacade, and recent sets (Oxford-RobotCar-Facade 2022, CFP 2023, WinSyn 2024, Texture2LoD3 2025). General
  segmenters (ADE20K-150 has windowpane, door, railing, awning and balustrade, but no balcony and no shopfront) and
  open-vocabulary detectors (OWLv2, Grounding DINO, Florence-2), plus SAM 2 for class-free masks.
- Licence survey (PUBLISHED, a sub-agent read the pages on 2026-12-07 through a summarising fetch tool; re-read the
  LICENSE text before relying on any row; not legal advice):

| Model (Hugging Face id) | Weights licence | Training-data terms | Size | CPU / AMD |
|---|---|---|---|---|
| google/owlv2-base-patch16-ensemble | Apache-2.0 (model card front matter, re-checked locally) | web image-text, COCO, OpenImages; terms partly undocumented | 620 MB safetensors | **ran on CPU here**, 5.7-10 s per wall with 2 threads (LOCAL-MEASURED); AMD: plain PyTorch, ROCm untested |
| IDEA-Research/grounding-dino-tiny / -base | Apache-2.0 | O365 (academic use only), GoldG, Cap4M, ... | 689 / 933 MB safetensors | pure-PyTorch path in transformers |
| microsoft/Florence-2-base / -large | MIT | FLD-5B (built from ImageNet-22k, O365, OpenImages, CC, LAION); release unclear | 463 / 1550 MB | Microsoft repos need remote code; native port at florence-community/Florence-2-base |
| facebook/sam2-hiera-small (family) | Apache-2.0 | SA-1B (research-only licence), SA-V (CC BY 4.0) | 184 MB | gives masks only, no facade classes |
| shi-labs/oneformer_ade20k_swin_tiny | MIT tag | ADE20K images: non-commercial research | 203 MB .bin (pickle) | PyTorch |
| openmmlab/upernet-convnext-small | MIT tag | ADE20K (by name) | 328 MB .bin (pickle) | PyTorch |
| facebook/mask2former-*-ade-semantic | CC BY-NC 4.0 upstream | ADE20K | 190-866 MB | avoid (non-commercial) |
| nvidia/segformer-* and its CMP fine-tunes (e.g. Marco333/segformer-b0-facade-cmp, which has an MIT tag that conflicts with its NVIDIA base) | NVIDIA research-only licence | ADE20K / CMP | 15-110 MB | avoid |
| Ultralytics YOLO / YOLO-World | AGPL-3.0 / GPL-3.0 | n/a | n/a | avoid for an MIT project |

| Dataset | Terms (PUBLISHED, as read) |
|---|---|
| CMP Facade (606 images; window, door, balcony, shop, ...) | CC BY-SA (official page); an HF mirror says MIT, but the official page governs |
| eTRIMS | research purposes |
| LabelMeFacade | non-commercial research |
| ADE20K | images non-commercial research/education; annotations BSD-3 |
| ECP, Graz50, CFP | no licence found |
| Oxford-RobotCar-Facade | derived from RobotCar (CC BY-NC-SA 4.0): treat as non-commercial (DEDUCED) |

No model checked has both weights and training data verified as clean for commercial use. The least restricted
options are OWLv2 and Florence-2 (permissive weights, mixed or undocumented data). The cleanest path to a
facade-specific model is to train a small head on CMP (CC BY-SA) on top of a permissively licensed backbone
(DEDUCED). It is unsettled whether share-alike carries over to trained weights.

## 4. Candidate approaches
- A. Classical: rectify the wall at 5 cm per pixel, map local darkness (pixel vs 4 m median), Otsu threshold,
  connected components, snap boxes to rows and columns, fill missing grid cells where the darkness supports them,
  type ground-floor elements by rules. Balconies from long horizontal edge pairs.
- B. Open-vocabulary detector (OWLv2) on the same rectified image, queries "a window / a door / a shop window /
  a balcony", score >= 0.15, NMS 0.3 (fixed before running).
- C. Hybrid (post-hoc): B's windows as precise seeds, A's grid completion and ground floor.
- D. Not run: a facade-specific segmenter (CMP-trained), SAM 2 masks with rules, and inverse procedural modelling
  (fitting the DEMO-10 grammar's parameters directly to the image).
- Sources: (1) the Rotterdam city-model mesh textures (aerial oblique, about 18.7 texels per metre, DEMO-1);
  (2) Mapillary 2025 360-degree panoramas projected onto our LoD2 wall plane with the published pose (camera 2.5 m
  above the lane); (3) AHN4 lidar for depth.

## 5. Comparative evaluation

### 5.1 Experiment set-up (LOCAL-MEASURED)
- Walls: 53 street-facing LoD2 wall segments of usable DEMO-4 buildings near the demo route. 12 were picked by
  geometry and photo availability only, never by image quality (`s1b_pick.py`). 6 of the 12 have a 2025 panorama
  in front; panoramas exist only for route s 350-650 m, and flat photos lack intrinsics in our manifest.
- Ground truth: hand annotation by this agent from gridded views, written before any extractor code existed
  (`gt_v1.json`, sha256 597fb6f7...becbfa09, 2026-12-07T23:37:58Z). Reading error ESTIMATE +-0.25 m. One annotator,
  who also designed the extractor: not independent. 10/12 walls were readable from the city model.
- Acceptance criteria, fixed before the run (handoffs/DEMO-11-1.md): windows P >= 0.8 and R >= 0.8; floors exact
  on >= 10/12 walls; bays exact on >= 9/12.

### 5.2 Results, city-model source (10 readable walls; 112 GT openings, 14 balconies)

| Method | Openings P / R (same type) | Openings P / R (any type) | Windows P / R | Balconies P / R | Floors exact (within 1) | Bays exact | Elements on the 2 unreadable walls |
|---|---|---|---|---|---|---|---|
| A classical | 0.50 / 0.45 | 0.55 / 0.50 | 0.55 / 0.44 | 0 / 0 | 4/10 (8/10) | 5/7 | 8 + 27 |
| B OWLv2 | 0.80 / 0.28 | 0.82 / 0.29 | 0.80 / 0.34 | 0.15 / 0.43 | 2/10 (4/10) | 4/7 | 0 + 1 |
| C hybrid (post-hoc) | 0.58 / 0.45 | 0.61 / 0.46 | 0.62 / 0.48 | 0.23 / 0.43 | 3/10 (7/10) | 6/7 | 8 + 27 |

Median centre error of matched openings: 0.25-0.29 m, about the same as the annotation error. Split by facade
kind (post-hoc, any-type openings):

| | Punched windows, w00-w05 (57 GT) | Modern / ribbon / balcony, w06 w07 w09 w10 (55 GT) |
|---|---|---|
| A classical | P 0.71 R 0.74 | P 0.33 R 0.25 |
| B OWLv2 | P 0.91 R 0.56 | P 0.00 R 0.00 (4 predictions) |
| C hybrid | P 0.90 R 0.81 | P 0.17 R 0.11 |

A ground-truth problem found after scoring: wall w09 has continuous ribbon windows, but GT v1 marks 6 separate
windows per row. The classical method's per-row bands look closer to the real facade in the overlay. GT v1 was
kept as written; this costs every method on w09 (39 GT boxes). Ribbon versus separate windows is a real ambiguity
the layout record must be able to express (DEDUCED).

### 5.3 Results, Mapillary panoramas
- Pose: with the published pose, the projected wall shows the target facade on 2 of 6 walls. Elsewhere it shows a
  different or scaled facade (w09: the photo's roofline is at about 20 m, the city model's at 24.5 m), a corner
  mid-wall (w10), or open street (w11). Pose refinement by gradient correlation did not converge (NCC 0.04-0.20).
  SIFT + RANSAC homography against the city-model rectification was rejected on 10/10 pairs (9-59 inliers,
  degenerate fits) because of repeated windows, different light and different resolution. LOCAL-MEASURED
- Reading accuracy in the photo's own frame (2 walls, 23 GT openings): classical P 0.50 R 0.43; OWLv2 P 1.00 R 0.13.
  Too few walls to compare with the city source. LOCAL-MEASURED
- Image quality is not the limit: windows, frames, balconies, awnings and shop signs are clearly readable at
  15-16 m (visual). Trees, poles, parked cars and sun glare occlude parts. LOCAL-MEASURED (visual)

### 5.4 Depth (balconies, bays) from AHN4 lidar
Method: AHN4 tiles 37HN1_08 and 37HN1_03 (CC0, already in the cache), excluding ground and water points. Wall
lines were moved to RD New via the release frame and pyproj; whether pyproj used the RDNAPTRANS grid was not
checked, so absolute offsets may be about 1 m off (ESTIMATE). For each wall: points within 0.4 m of the wall plane
above 3 m, and a "protrusion" zone 0.6-2.5 m in front, above 3 m. LOCAL-MEASURED (`lidar.json`):
- Points on the wall itself: 1.0-6.6 per m2 (median about 2.6). That shows the wall plane but not window openings.
- w07 (balconies across the full width on every floor): 1062 building-class points 0.6-2.5 m in front, from 3 to
  27 m up, peaking at 1.0-1.5 m. The balcony depth is clearly visible as one number per wall.
- w06 (balconies on its right half in the image) shows almost no protrusion (3 points). Either those balconies are
  recessed loggias, or my annotation is wrong. The images cannot tell which (HYPOTHESIS: loggias).
- w00, w01, w03, w04: 80-205 points at 0.5-1.5 m. These may be cornices, sills or the frame-conversion offset; the
  images show no balconies. Ambiguous.
- w08 and w11: large spreads in front (1355 and 1181 points) that match a lower building or roof in front of
  the LoD2 wall. That also explains why the city model painted a roof onto w11.
- Conclusion (DEDUCED): aerial lidar gives depth per wall, or per long run (balcony stacks, bays, overhangs). It
  cannot give the depth of each element, because stacked balconies hide each other from above and wall point
  density is low. That is still enough to choose balcony or bay depth for the generator and to flag "something in
  front of this wall" for the readability gate.

### 5.5 Resources (LOCAL-MEASURED)
CPU only, nice 19, 2 threads. Rectification of 12 walls plus 12 panorama views: under 2 min. Classical extractor:
seconds. OWLv2: 5.7-10 s per wall. Isolated venv 1.6 GB (CPU torch 2.15, transformers 5.27, OpenCV 5.1). Model
download 0.62 GB. GPU not used.

## 6. Failure modes and limitations
- Occlusion painting in the city model (roofs, trees and other buildings on walls) and missing texture. Without a
  readability gate the classical method invents layouts on such walls.
- Aerial-oblique smear on balcony facades: balcony fronts and the windows behind them blur together.
- Dark brick with dark glass (w03 top row) lowers darkness contrast; white frames are the real cue.
- Ribbon windows, curtain walls and loggias do not fit a "boxes in a grid" model. The record needs band and
  recessed types.
- Photo poses: metre-level errors make metric layouts from street photos wrong without better registration.
- Evaluation limits: 12 walls, one annotator who also built the extractor, a GT error on w09, post-hoc
  stratification and a post-hoc hybrid (tuned on the test set, so optimistic). Thresholds were not tuned per wall.
- Licences: city-model textures are not cleared. Layouts derived from them are private (decision AB) until the
  owner resolves the licence. Mapillary-derived layouts carry CC BY-SA attribution, and possibly share-alike if
  they are a derived database (not legal advice).
- Landmarks and unusual shapes (honest assessment, DEDUCED): a layout reader produces boxes on a flat wall. Curved,
  tilted, cantilevered or sculptural buildings (for example cube houses, towers with set-backs, bridge pylons) are not
  layouts. Options are a hand-modelled asset per landmark (best quality, manual, licence-clean if authored);
  photogrammetry from dense street and aerial imagery (needs many posed images and gives noisy meshes; not tested);
  or the city model's own LoD2 mesh (block-level only). Automatic extraction will not produce recognisable
  landmarks in the near term.

## 7. Cross-system dependencies
- DEMO-10 generator (owner of `facade.py`): it should accept an optional per-wall layout record with confidence and
  provenance, and keep its own regularity and style table as the fallback (decision AC). Proposed record, as
  produced here (`layout_*.json` in the data root):
  `{wall: {feature_id, segment, length_m, height_m, normal_xy}, frame: "u from left seen from outside, z from wall
  bottom", source: city|pano|lidar, extractor, floors, bays, elements: [{type: window|window_band|door|shopfront|
  balcony, u0, u1, z0, z1, depth, depth_source, score?, origin?}]}`. Depth is null from images. Recommended
  addition: per-wall `readable: bool` and per-element `provenance: OBSERVED|INFERRED`.
- Release pipeline: wall planes come from `facade.wall_segments` over released LoD2 walls; any change to segment
  ids invalidates stored layouts (key by feature id plus wall plane, not by index).
- Licensing workstream: city-model clearance governs whether layouts derived from it can ship.

## 8. Recommended experiments and acceptance criteria (for the next round, set before running)
- E1 photo poses: rerun structure-from-motion on the 2025 panorama sequences (local OpenSfM or COLMAP, no hosted
  service), anchored to LoD2 roof silhouettes. Pass: median reprojection error of LoD2 wall corners < 0.3 m on 10
  walls.
- E2 readability gate: classify walls as readable or unreadable from texture coverage, a sky or roof detector, and
  extractor self-consistency. Pass: 0 elements emitted on unreadable walls, no more than 1 readable wall lost, on a
  fresh set of 20.
- E3 parameter fitting instead of boxes: fit DEMO-10's grammar parameters (bays, window width, floor heights, ground
  floor kind) to the image, scoring parameters, not boxes. Pass: bays exact >= 90%, floors exact >= 90%, window
  width within 0.3 m on a fresh set of 20 walls with a second annotator.
- E4 facade-specific segmenter (CMP-trained, permissive backbone) against OWLv2 on the same fresh set. Use the
  GPU only with coordinator approval.

## 9. Recommendations supported by evidence
- Do not drive the generator element by element from automatic extraction yet (5.2: no method met the bar on
  the full set).
- Do use extraction now, behind a gate, for parameters it reads well on punched-window facades: bay count (6/7),
  window column positions (centre error about 0.25 m), floors within 1 (7-8/10), and shopfront presence. Label
  them OBSERVED. The rest stays INFERRED from the style table.
- For modern, ribbon and balcony facades, the record needs window_band and loggia/balcony types, and these walls
  should fall back to the generator until E3/E4 show otherwise.
- Depth: take balcony and bay depth per wall from AHN4 (protrusion zone in front of the LoD2 wall, building class),
  labelled OBSERVED per wall and INFERRED per element. Use the same measurement as a readability signal: a large spread
  of points in front means something stands before the wall.
- Street photos: fix poses first (E1). Until then they are evidence for a person to look at, not measurements.
- Learned models: OWLv2 (Apache-2.0, runs on CPU) is a precise but low-recall seed. It is worth keeping as an
  optional, user-fetched dependency, not committed to the repo.

## 10. Unresolved questions
- City-model texture licence (from DEMO-1). Whether CC BY-SA attribution or share-alike applies to layouts derived
  from Mapillary photos.
- Whether panorama sequences can be re-posed offline to about 0.3 m accuracy.
- How the reading accuracy scales on other cities and other annotators (this test had one annotator, one area,
  12 walls).

## 11. Primary-source references (accessed 2026-12-07)
1. OWLv2 model card and files: https://huggingface.co/google/owlv2-base-patch16-ensemble (front matter
   `license: apache-2.0`, verified in the downloaded README; revision and sha256 in the data-root MANIFEST.json).
2. Licence rows in section 3 come from the sub-agent survey: HF model pages for each id listed; https://github.com/NVlabs/SegFormer/blob/master/LICENSE;
   https://github.com/facebookresearch/Mask2Former/blob/main/MODEL_ZOO.md; https://www.objects365.org/download.html;
   https://ai.meta.com/datasets/segment-anything/; https://www.ultralytics.com/license;
   https://github.com/AILab-CVC/YOLO-World; https://cmp.felk.cvut.cz/~tylecr1/facade/;
   https://www.ipb.uni-bonn.de/projects/etrims_db/; https://github.com/cvjena/labelmefacade;
   https://ade20k.csail.mit.edu/terms/; https://github.com/CSAILVision/sceneparsing/blob/master/objectInfo150.csv;
   https://github.com/sijieaaa/Oxford-RobotCar-Facade; https://arxiv.org/html/2311.06242 (Florence-2).
3. DEMO-1 report (`research/demo-1-rotterdam-textures.md`) for the city-model source and its licence state.

Data (data root, not committed): `demo11/scripts/` (s1 select, s1b pick, s2 rectify, s3 grid views, s4 register,
s5 classical, s6 score and overlays, s7 OWLv2, s8 wall to RD, s9 lidar, s10 hybrid), `demo11/work/` (selected.json,
rect/, gridview/, gt/, overlay/, layout_*.json, score_*.json, register.json, lidar.json), venv `envs/demo11`, model
`models/owlv2-base-patch16-ensemble_2026-12-07/` with MANIFEST.json.
