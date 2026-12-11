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

# Addendum 2: AMENDMENT 3 (global-shift gate), E1 stopped, E2 run

PREREG_AMEND3.md sha256 bd7e7e262bd154d372067cf1545b13ffee2800364158185b13efcc2f817f6cb6. It is WEAKER than the original gate (it tests only |median shift vector| <= 0.5 m), was written after the three
earlier failures (kept above), by owner decision, and its 1 m polygon-edge margin rule replaces the 0.3/0.15 m erosions.
- E1 (AMEND1 ground gate, MD ortho): FAILED. 4 usable blocks (need 10), |median vector| 2.08 m, injected-shift fixture not recovered. The building-edge
  vector (0.20 m) is information only (no fixtures, not eligible). E1 stopped: no cards, no readers; ZERO crops left the machine.
- E2 (AMEND2 gate, PDOK): PASSED the global-shift gate: 63 blocks, |median vector| 0.226 m, fixtures recovered (0.07, 0.18 m). Scatter still poor: p90 2.39 m, 29 of 63
  blocks within 0.5 m, 11 at the search edge. E2 was run as pre-registered, TEST scored once.
- Licences re-read on primary pages 2026-12-10: DINOv2-S, Hugging Face model page, Apache-2.0; model.safetensors 88,249,960 bytes (HEAD x-linked-size), sha256
  ae1e99fcefd534ed978cdeb8326f08030c96e28b7a81ffcbc98a857c84d14be1, in own dir. NGR record bc9b2d88...: 'creativecommons.org/licenses/by/4.0' and 'Naamsvermelding verplicht, Beeldmateriaal.nl' (record bytes equal the held copy, 47,353).
- Sample after the 1 m margin and token rule: 784 polygons (train 577 veg/paved pool, test 207). Dropped: 248 no pixel >= 1 m from the edge, 113 under 200 px, 19 with no DINOv2 token; both arms use the same set.

| Bar (TEST, east block) | Arm A (classical + geometry) | Arm B (DINOv2-S + geometry) | Bar | Verdict |
|---|---|---|---|---|
| Surface balanced accuracy (open vs closed; n=156, 114 open; majority 0.731) | 0.538 | 0.612 | >= 0.85 | MISSED |
| Footway vs carriageway balanced accuracy (n=135, 116 footway; majority 0.859) | 0.581 | 0.567 | >= 0.85 | MISSED |
| Vegetation IoU, area-weighted (n=207, 51 veg) | 0.623 (BA 0.900) | 0.526 (BA 0.938) | >= 0.85 | MISSED |
| Arm B beats A by >= 0.05 on both surface and function | surface +0.074, function -0.014 | | | NOT ADOPTED |
| Integer head and features byte-equal over two runs | models, results: equal; feature hashes recorded in e2_results.json | | | MET |
4-class function BA (no bar): A 0.489, B 0.349. Image-only ablations are no better (A_img surface 0.562, function 0.611; B_img 0.620, 0.659). LOCAL-MEASURED.
Reading: in-domain, with 8 cm RGB and free BGT labels, these small heads do not learn open-vs-closed surface or footway-vs-carriageway; vegetation separates by pixels but the area-weighted IoU is below the bar. Caveats: the 1 m margin discarded most narrow polygons, so the set is small and biased to wide polygons; fixed GBM hyper-parameters (no tuning, as registered); the gate scatter is large, so label-to-pixel misregistration may cap results (HYPOTHESIS). The cv1 falsifier "E2 below its bars" is triggered under this protocol; E3 (transfer) is not run.
What left the machine: nothing in E2 or E1 (no crops, no requests). Fetches: DINOv2-S files (88.3 MB) and the NGR record XML (47 KB), nothing else. Files: scripts e2_prep.py, e2_dino.py, e2_eval.py, results e2_results.json in the data build dir. Nothing committed.
