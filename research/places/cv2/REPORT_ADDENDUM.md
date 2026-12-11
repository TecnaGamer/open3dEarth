# CV-2 addendum (2026-12-10): amended gates, both failed; E1 and E2 not run

Hashes (sha256, written before the pixels of each gate were read): PREREG.md 9a3c7af5352b5407c17d45928b765050abc5d2914073897782290ae5fff0faaa;
PREREG_AMEND1.md 06916e50fa0537e629fa04ab5a45d253b698da54aa9e71eb8efaa5fe0a379804 (written after the first gate failed, for ground
objects); PREREG_AMEND2.md a49cc75cdbf642aa22e3055fe3d70a479841c38d0763acd7b7b7f5d58889f300.
All numbers LOCAL-MEASURED; scripts and result files in `<data>/build/tmp/cv2/` (reg_check.py, reg_ground.py, reg_e2.py, *_result.json).

| Gate | Result | Bar | Verdict |
|---|---|---|---|
| E1 original: lidar building edges vs MD ortho | median 1.81 m, 34 components, 13 at search edge, 12 within 0.5 m | <= 0.5 m | FAILED (recorded) |
| E1 amendment 1: lidar ground kerb steps vs MD ortho, 60 m blocks | only 2,272 kerb-step samples, 4 usable blocks (need 10); median 2.49 m; the first injected-shift fixture was not recovered (error 2.94 m) | >= 10 blocks, <= 0.5 m, fixtures valid | INCONCLUSIVE / FAILED. The 0.5 m lidar ground grid is too sparse for 0.08-0.4 m steps |
| E2 amendment 2: BGT road outlines vs PDOK ortho, 100 m blocks | 312,107 samples, 63 blocks, median 0.72 m (p90 2.39), median vector (-0.16, +0.16) m, 29 of 63 within 0.5 m, 11 at search edge; both fixtures recovered (errors 0.07 and 0.18 m) | <= 0.5 m | FAILED. The method is valid (fixtures pass); the median vector is small, so the 0.72 m is scatter (many BGT edges, for example asphalt to asphalt, are not image edges) rather than a global shift (HYPOTHESIS) |

Per the common rule ("otherwise stop and report") no cards, readers, brick rule, DINOv2 fetch or classifier were run. The bars were not weakened.
What left the machine: nothing (no crops, no requests). Nothing fetched; the DINOv2 licence and size checks and the NGR re-read were not started.
PAV-1 decision 7c stays open; the 18-walk brick inference stays OFF.

Suggestions (not done): (1) a per-edge-type gate (only edges with a colour or material change, such as kerb to asphalt, chosen from the labels before
looking at the image) for E2; (2) for E1, build the ground registration from lidar intensity or from the existing kerb observations (kerb1) at finer
cell size, or from painted features; (3) or accept a gate of "median vector <= 0.5 m" instead of "median of magnitudes", which needs an owner decision because
it is a different bar.
