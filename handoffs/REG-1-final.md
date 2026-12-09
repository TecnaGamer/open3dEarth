# REG-1 final: photo-to-wall registration by skyline alignment to released geometry (Claude Opus), 2026-12-09

Role: implementer/measurer. Nothing committed; no repo code edited. Checkpoints: REG-1-1 (design and
pre-registration), REG-1-2 (labels frozen), REG-1-3 (dev iterations, label identity error). `<data>` = data root.
Labels as in AGENTS.md. Everything below is LOCAL-MEASURED unless marked.

## 1. What was built (all in `<data>/reg1/`, numpy + Pillow, envs/py, CPU, 2 threads, nice 19, heavy lock, 8 GB cap)
- `scripts/regcore.py`: released-scene skyline renderer and pose refinement.
  - Silhouette edges of the released building meshes: wall top edges plus non-coplanar roof edges (104 k edges),
    sampled at a distance-adaptive spacing. Skyline render: 12 ms at 2048 columns.
  - Photo side: classical sky mask (blue or bright-unsaturated) connected to the image top, giving a per-column
    skyline.
  - Cost: truncated per-column skyline residual, plus priors on GNSS position, height above the released terrain,
    and tilt.
  - Search: staged. A yaw x tilt grid, then a position grid, then coordinate descent; optional polish at 1024 and
    2048 columns.
- `scripts/r0_scene.py`: scene. `r1_sheet.py`: blind gridded label sheets and plan maps. `r2_strip.py`: text identity
  aid. `r3_batch.py`: pose arms. `r4_freeze.py`: labels and model corners. `r5_score.py`: corner, pair and
  association scores. `r6_gate.py`: AUTO-1 gate rerun. `r7_accept.py`: acceptance rule and N2 negatives.
- Outputs:
  - `work/poses_{R2,R4,R5}.json`: R2 covers all 140 panoramas; R5 covers the 32 held-out and AUTO-1 candidate
    panoramas.
  - `work/score_v2_{dev,test}.json`, `work/accept_R5*.json`, `work/gate_*.json`.
- PRIVATE: `labels/sheets/` holds crops of CC BY-SA photos. Keep them in `<data>`.
- Labels: one reader (Claude Opus, by eye on blind gridded crops). Corners are eave or cornice tops at facade ends.
  - `labels/corners.json`, v1, sha256 9005a30b...7c2: 46 corners on 11 panoramas.
  - `labels/corners_v2.json`, sha256 1d7b7789...f3a: dev corrections only.
  - The private building was excluded from labels, scoring and this file.

## 2. Arms (pose = position, height, yaw, pitch, roll per panorama)
- R0: the AUTO-1 pose. Published position and heading, camera at the wall base + 2.3 m, level.
- R0b: R0 plus the AUTO-1 heading refinement.
- R1: R0 with the height taken from the released terrain.
- R2: free 6-dof skyline refinement.
- R4 and R5 (chosen on dev): near-level camera (tilt prior 1.5 deg), position prior 5 m, search +-10 m. R5 adds the
  high-resolution polish.

## 3. Results
Error unit: equirect px at 2048 width (0.176 deg). "Pair" = a labelled (photo, building wall). "Association" = the
projected wall interval matches the labelled facade (IoU >= 0.5, centre inside); only pairs with both ends labelled
count.

| Split | Arm | Corner median / p90 | Corners <= 12 px | Pairs within 12 px | Pairs within 24 px | Association |
|---|---|---|---|---|---|---|
| dev (5 pano, 6 bldg, v2) | R0 | 89.7 / 103.9 | 0.00 | 0/13 | 0/13 | 5/10 |
| dev | R5 | 15.3 / 33.6 | 0.48 | 4/13 | 8/13 | 9/10 |
| **held-out (5 pano, 7 bldg, scored once)** | R0 | 84.4 / 130.3 | 0.00 | 0/16 | 0/16 | 2/10 |
| held-out | R0b | 81.5 / 115.3 | 0.00 | 0/16 | 0/16 | 4/10 |
| held-out | R1 | 88.3 / 131.5 | 0.00 | 0/16 | 0/16 | 2/10 |
| held-out | R2 | 42.1 / 109.4 | 0.12 | 3/16 | 3/16 | 5/10 |
| held-out | **R5** | 62.8 / 255.6 | 0.31 | **3/16** | 6/16 | **6/10** |

- **Headline (held-out): 3 of 16 photo-wall pairs register within 12 px with R5, against 0 of 16 for the AUTO-1
  pose.** Association is right on 6 of 10 pairs, against 2 of 10.
- The held-out result is bimodal. 3 of 5 panoramas register well (per-panorama corner medians 7.0, 10.4 and
  13.8 px). The other 2 fall into a wrong basin: one turned 21 deg with the camera moved 6 m, the other moved 9 m
  (medians 241 and 145 px).
- Acceptance rule, fitted on dev and frozen: accept a panorama if its skyline residual median is <= 14.5 px **and**
  its best cost beats the best clearly different candidate by >= 1.15x.
  - Held-out: 4 pairs accepted (2 of 5 panoramas). All 4 are within 24 px, 2 within 12 px; association 3 of 3
    correct. Both wrong-basin panoramas were rejected.
  - Coverage: 4 of 16 pairs. Across all 32 R5 panoramas, 15 were accepted (47 %).
- N2 negatives (pose moved +-6 m along the street, other dof refitted): 0 of 10 accepted.
  - One shifted pose had a **lower** cost than the chosen pose (ratio 0.95). The residual threshold rejected it, but
    the cost alone does not separate the basins.
- N1 is covered by the association score. **N3 (walls labelled not visible) was not labelled: not done.**
- AUTO-1 readability gate on the 68 panorama candidate views of the hand-read buildings:
  - R0 26/68, R1 22/68, R2 55/68, R5 53/68.
  - On the 26 views from R5-accepted panoramas: R5 22/26, R0 6/26.
  - The gate pass rate is not an association measure (FINAL 8.2).
- Camera height above the released terrain (R5, 32 panoramas): median 2.32 m, IQR 0.38 m. This is above the
  0.3 m IQR bar, and it is dominated by the 2.3 m prior, so it is not independent evidence.

## 4. Against the gates (not weakened)
- **DEMO-16 corner bar (median <= 6 px, p90 <= 12 px, >= 8 points on >= 3 buildings): FAILS** on dev and on
  held-out, for every arm. Held-out R5 has 26 points on 7 buildings, median 62.8, p90 255.6.
  - Even the accepted subset does not reach the bar: 2 of 4 accepted pairs exceed 12 px.
- **Association pilot gate (precision >= 0.95, zero negative acceptances)**: 3/3 accepted associations correct and
  0/10 N2 acceptances. n is far too small to claim 0.95; the rule of three needs about 150.
- **Per-street rule: NOT MET.**
  - Broadway is NOT EVALUABLE: 4 panoramas were viewed, but glare and a homogeneous row made blind identity
    unreliable, so only 1 corner was labelled.
  - The split actually used is building-disjoint, on one street and one capture sequence (2018).
- Flat photos (30 of the 100 AUTO-1 candidate views; all views of the Eastern Avenue buildings): **not done**. The
  method extends with focal length as a free parameter, but it was not run or labelled.
- No fact was extracted or scored after registration (E2 not run).

## 5. Findings (labelled)
- LOCAL-MEASURED: the AUTO-1 vertical misregistration (sky inside the wall) is mainly a camera **position** error, not
  height.
  - The published panorama positions on this street sit about 5 m too close to the north row. R5 moves the camera
    south by 4.6-8.9 m on 9 of 10 labelled panoramas (2.3 m on the tenth).
  - Angular footprint widths in the photos agree with this.
  - Yaw corrections are 2-10 deg on most poses. The two wrong-basin poses turned 21-23 deg.
- DEDUCED: with a skyline-only cost, camera roll and across-street position are degenerate. Free tilt (R2) fits
  roll of about -12 deg instead of moving the camera. A near-level prior (R4/R5) fixes this on dev.
  - This prior choice was made on dev. It is right for a gravity-levelled car rig (HYPOTHESIS for other rigs).
- LOCAL-MEASURED: the remaining failures are along-street and yaw wrong basins. The skyline of a uniform row is
  nearly periodic. The basin-distinctness test catches them here, but on 5 + 5 panoramas only.
- LOCAL-MEASURED, and important for S0a: **the single reader mislabelled 2 of 5 dev panoramas by one house.** Two
  similar brick facades were read as one, which shifted every name after them.
  - This was found only after dev scoring; corrected in v2 (dev only, marked post-hoc).
  - The held-out identity was re-checked by image only before scoring (no change).
  - Label precision (cornice overhang against wall corner) is about 5-8 px (ESTIMATE). That is close to the 6 px
    bar.
- LOCAL-MEASURED (debug photo only): the released pier building's top sits about 70 px below its photo top, so its
  released height is likely too low. The truncated cost tolerates this.

## 6. Caveats
- One reader, one model family, no second reader. The dev correction is post-hoc.
- Small n: 10 labelled panoramas, 13 buildings, one sequence and street. No bootstrap intervals are given, because
  with 5 panoramas per split they would be meaningless.
- Arm, prior and threshold choices were all made on dev (5 panoramas). The held-out split was scored once per arm
  (R0, R0b, R1, R2, R5), and R5 was fixed before that.
- Run cost: R2 about 13 s per panorama; R5 about 20-25 s per panorama. Peak memory was well under the 8 GB cap.
  About 5 MB of new data plus label sheets.

## 7. Recommended next steps
1. Add a horizontal term against the along-street and yaw wrong basins. Candidates:
   - vertical-edge alignment at rendered facade junctions;
   - a sequence constraint (yaw = direction of travel + a per-sequence offset; smooth positions along the track).
2. A second reader of another family for identity, plus N3 labels. Then label Broadway in overcast or northbound
   photos.
3. Flat photos: a focal-length search plus the same rule.
4. Run E2 (facts) only on accepted poses.
5. If adopted, port `regcore.py` into `tools/acquire/` with synthetic fail-first tests:
   - a known-pose render must be recovered;
   - a 6 m shifted pose must be rejected.
