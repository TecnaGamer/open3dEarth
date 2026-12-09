# REG-1 checkpoint 1: design note and pre-registration (written before any registration result or label exists)

Role: implementer/measurer. Model: Claude Opus. Date: 2026-12-09. Labels as in AGENTS.md. `<data>` = the data root.
Work dir: `<data>/reg1/` (scripts, work, labels). Nothing committed.

## Inputs read
AGENTS.md; research/places/auto2/FINAL.md (8.2, 8.3); auto2/codex-r3.md; handoffs/AUTO-1-final.md; FELLS-3-final.md;
AUTO_FACTS.md 4.2, 5.1; DEMO-16-1/final; tools/acquire/facade_facts.py; `<data>/auto1/scripts/a0-a2`.

## Root invariant
A photo fact may be read only from pixels that the pose puts on the intended released wall. Registration owns one
thing: the camera pose (and nothing about facts). One authoritative mechanism: per-photo pose refinement against the
released geometry, with a GNSS prior and an explicit acceptance test; the AUTO-1 heading-only refinement
(`refine_heading`) is what it replaces for the S0 experiment (not edited in the repo here).

## Mechanism (rule-based; no model weights, no downloads)
- Scene: released building meshes (release fb6b5cc0..., the frame of the FELLS-4 facts) and released terrain for the
  ground height under each camera (released geometry is lidar-derived).
- Photo signal: classical sky mask connected to the image top -> per-column skyline (lowest sky row).
- Model signal: per-azimuth skyline of the released buildings rendered from the candidate pose (max elevation of
  densely sampled mesh points), plus the building id that forms it.
- Pose parameters per panorama: yaw, pitch, roll, along/across position (bounded, GNSS prior), camera height above
  released terrain (bounded 1.5-3.5 m). Search: coarse grid then local refinement; robust truncated loss.
- Arms: R0 = AUTO-1 pose A (published position and heading, camera at wall base + 2.3 m); R0b = AUTO-1 B (heading
  refinement); R1 = terrain height only (published xy, heading); R2 = skyline refinement, primary arm; R3 = R2 with
  per-sequence shared pitch/roll/height (ablation, if time allows). Flat photos: same objective plus focal length;
  reported separately (a secondary arm).

## Labels (S0a-style dev set; one reader, Claude Opus, by eye; NOT independent of the designer's family)
- Photos: panoramas of the 2018 sequence that are AUTO-1 candidate views of hand-read buildings, plus flat photos if time.
- Excluded entirely: the two features of the priority building (and any pair whose wall belongs to them).
- Per photo, blind sheets (gridded crops of the photo, no projected model geometry). Per labelled released wall
  (street-facing wall of a hand-read building or its row neighbour): eave corners at the facade's left/right end
  (pixel x, y in the 2048-px image), confidence sure / probable / cannot; wall visible yes/no and occluded share.
- Identity of each corner from building order in a plan map (footprints, ids, widths, heights) counted from a
  street corner, as FELLS-3 did; recorded per label.
- Labels frozen by sha256 (recorded in checkpoint 2) before any refined pose is scored against them.

## Scoring (fixed now)
- Unit: equirectangular pixels at 2048 px width (0.176 deg); error = angle between labelled ray and projected
  released corner (DEMO-16 unit; flat photos converted through the fitted focal).
- Per street (DEMO-16 bar as restored in FINAL 8.2): >= 8 corners on >= 3 buildings, median <= 6 px, p90 <= 12 px;
  else NOT EVALUABLE. Camera height above terrain: median 1.2-3.0 m, IQR <= 0.3 m per sequence.
- Photo-wall pair registered within tolerance: every labelled corner of that wall within 12 px (also reported at
  6 and 24 px). Headline: fraction of labelled pairs within tolerance, R2 against R0 / R0b on the same pairs.
- Association: projected wall azimuth interval vs labelled interval (both corners labelled): correct if IoU >= 0.5
  and the projection overlaps no other labelled building more than the intended one.
- Acceptance rule (decides whether a pose/pair may feed facts): skyline residual and peak distinctness thresholds
  fitted on the dev street only, then frozen. Report precision of accepted pairs with coverage; zero acceptances
  required on negatives:
  - N1 adjacent walls in the same panorama (claimed wall's projection lands on the neighbour);
  - N2 the refined pose shifted along the street by one house width (must fail the acceptance rule);
  - N3 walls labelled not visible (occluded or out of frame).
- Split: dev = one street, held-out = the other street; held-out scored once with frozen parameters. Per-street
  numbers, building-clustered bootstrap intervals where n allows; small n stated.
- Secondary: the AUTO-1 readability gate (sky <= 0.15, inside >= 0.9) rerun on the AUTO-1 candidate views under each
  pose arm (baseline 28-29 of 100 passed).

## Failure cases considered
Trees/poles/wires above roofs (robust loss, report); white overcast sky vs white walls (sky must connect to the
image top); released walls taller than the visible eave (roof included); degenerate along-street sliding (GNSS prior
plus both street sides); a wrong but self-consistent pose (N2 negative); one bad photo dragging a sequence (per-photo
first); camera operator / car hood at the bottom (only the upper half is used).

## Run discipline
flock -w 1800 /tmp/o3e-heavy.lock, nice 19, 2 threads, prlimit --as=8e9, `<data>/envs/py/bin/python -I -B`,
O3E_TEST_TMP=`<data>/build/tmp`. No GPU. Disk added: small (< 1 GB expected).
