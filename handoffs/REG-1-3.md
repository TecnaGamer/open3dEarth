# REG-1 checkpoint 3: dev iterations and a label identity error (2026-12-09)

## Dev results so far (LOCAL-MEASURED; dev = 5 Thames panoramas, error in 2048-px equirect units)
- On v1 labels (frozen sha 9005a30b...): R0 (AUTO-1 pose) median 97 px, 0/11 pairs within 12 px; R2 (free 6-dof
  skyline refinement) median 33 px, p90 247, 0/11 pairs.
- R2 fits roll -12 to -13 deg on Thames and leaves the across-street position almost unchanged. Diagnosis (dev only):
  roll and across-street position are degenerate for a skyline-only cost; the angular widths of footprints say the
  camera is 13-16 m from the north row, not the published 7-9 m.
- R4 (dev-tuned: near-level camera, tilt prior 1.5 deg, grid +-2 deg; position prior 5 m, search +-10 m) moves the
  cameras 4-6 m south (away from the north row) with roll about 0.

## Label identity error (found after dev scoring; dev only)
- On 2 of 5 dev panoramas (581621..., 259045...) the v1 labels were shifted by one house: two brick facades with
  similar colour were read as one, so the next white facade was named as the brick building's neighbour. Seen on
  3x zoom crops (no model drawn). 6 of 19 dev labels affected.
- Labels v2 (`<data>/reg1/labels/corners_v2.json`, sha256 1d7b7789...6f3a): dev corrections only, each marked
  "v2 post-hoc dev correction" in its note. Held-out labels are byte-identical to v1 in content; v1 reproduces
  (r4_freeze rerun gives the same sha 9005a30b...).
- Held-out identity was audited **by image only before any held-out scoring** (zoom crops of 2 of 5 held-out
  panoramas): anchors (white 6-bay facade over two released buildings, the low dark building, the tall red brick)
  are consistent; no change made. Two held-out labels on one narrow brick building (0733) look roof-ambiguous.
- Label precision: cornice overhang vs wall corner differs by 5-8 px on the zooms (ESTIMATE). The 6 px median bar is
  therefore close to the label noise; 12 px is measurable.
- This is the "shifted by one house" failure mode of FINAL 8.2, occurring in the reader, not the method: blind
  single-reader identity in rows of similar facades is unreliable without a second reader.

## Dev on v2 labels
| arm | corners median / p90 px | <=12 px | pairs within 12 px |
|---|---|---|---|
| R0 AUTO-1 A | 89.7 / 103.9 | 0.00 | 0/13 |
| R1 terrain height | 92.5 / 106.1 | 0.00 | 0/13 |
| R2 free 6-dof | 27.7 / 134.3 | 0.26 | 0/13 |
| R4 near-level, wide position | 15.6 / 33.6 | 0.43 | 3/13 |

## Running / next
- R5 = R4 + polish at 1024 and 2048 columns (dev). Then choose the arm on dev, fit the acceptance rule on dev,
  run the chosen arm on all panoramas, held-out once, N2 negatives, AUTO-1 gate rerun.
