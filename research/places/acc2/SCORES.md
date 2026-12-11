# ACC-2 scores: shape fallback ladder and form-aware G3 (level 29 = out/acc2 vs level 28b = out/ground16)

All numbers LOCAL-MEASURED unless stated. Criteria C1-C9 are in DESIGN.md (fixed before any run). Audit metrics: research/places/acc1/scripts copies re-pointed at out/acc2 (odd-half lidar, 1 m cells, private zone 45 m excluded, 1143 buildings scored as in ACC-1b). Data: <data>/build/tmp/acc2 (shapes runs, audit rows, chain logs), <data>/out/acc2 (level o3e_fellspoint_29, renders).

## Mechanism result
- Producer `lidar_shapes.py run --ladder` on the PIER-1 release (sha 557995c7..., kind o3e-building-shapes@1, version lidar-shapes@3), re-keyed to the 28b release by tools/remap_ids.py (level file sha 07662ad7...). Corrected buildings 542 -> 693 (+151): 108 by the unregularised rung, 43 by the form-aware G3 alone. Region file compiler/real/regions/fellspoint_place3_acc2r.json is identical to ground16r (the shapes file is chosen by the build flag only).
- Boxes -> shells in the 1143 scored buildings: 148 changed (3 in the private zone are not scored).

## Acceptance
| id | bar | result |
|---|---|---|
| C1 identity | producer without flag reproduces PIER-1 sha 7196a55b; remap reproduces the 28b file sha 450c3567; Rotterdam demo35 and Fells release default-off identical | MET. Both shas reproduced exactly. Rotterdam demo35 `diff -rq` empty. Fells release `diff -rq` differs only in manifest.json (as in GROUND-12). Level 29 compile output equals level 28b's release (no diff). |
| C2 coverage | >= 10 of the 14 A1/A2 head/wing candidates stepped; >= 12 of the 18 A1/A2 off buildings shelled | MET. Head/wing candidates 22 -> 6: 14 of 14 A1/A2 ones now shells (16 of 22 overall), 0 still head/wing among them. Off buildings refused by A1/A2: 20 (audit said 18 with the G8 combos), 18 now shells, 2 still off. |
| C3 accuracy | median held-out MAE of the newly shelled <= 0.20 m; none above its own box | MET. 145 scored: median MAE 0.129 m (box 0.883 m); 0 buildings with MAE above the box. All shells now: median 0.162 m (28b: 0.17), p90 0.47 m. |
| C4 never worse than box | 0 buildings with more off cells or higher MAE; total off <= 25 | PARTLY MET. Total off 37 -> 15 (<= 25 met), no new off building; MAE never worse. One building (id suffix 1220, 338 m2, regularised refused by A1, unregularised shell) has MAE 1.29 -> 0.11 m but off cells 0 -> 6 (edge cells): the literal off-cells bar has 1 violation. |
| C5 footprints | shell footprint change < 0.05 m2; corrected footprints identical between producer release and 28b release | MET. Every new shell passes G6 on its own outline (producer gate unchanged). Footprint drift PIER-1 -> 28b: 11 buildings <= 0.003 m2 (rounding, pre-existing; the one newly shelled among them, 0.0007 m2). |
| C6 gates | compile, remap, pav, roof, build, check --obstruction, check --zip exit 0; ownership gate; second build `diff -rq` | MET. All exit 0 (check pass true, level_identity_ok true, zip problems []); second build `diff -rq out/acc2/build out/acc2/det` empty. The ownership gate is part of compile (exit 0). Height-fact conflict check in build (shell vs re-extruded box) did not fire. |
| C7 budget | shell triangles <= +10 % | MISSED. Shell triangles in the shapes file 136,132 -> 168,488 (+23.8 %). Level-wide: visual triangles 2,700,664 -> 2,677,247 (-0.87 %, fewer facade/roof elements on the simpler walls), collision Colmesh-1 455,792 -> 469,537 (+3.0 %); zip 190.97 -> 190.63 MB. The +10 % bar was an estimate made before measuring (ACC-1 section 9); not relaxed here. |
| C8 form-aware G3 | flat box, pitched shell, ratio <= 0.5, MAE not above the box | MET by construction and re-checked: 58 buildings used it (43 alone, 15 together with the ladder); 0 worse than the box by MAE. Lidar form of those: 16 pitched, 3 flat, rest unmeasurable (small); the audit's own pitched test differs from the shell-slope test used by the producer. |
| C9 tests | compiler/tests/test_acc2.py fail-first; related suites green | MET. test_acc2 12 OK; three source mutations each detected (no ladder hook; no form gate; stair accepted without its own gate status). test_demo14 21, test_lidar1 9, test_hgt1 28 OK. |

## Audit metrics, level 28b -> level 29
| metric | 28b | level 29 |
|---|---|---|
| off buildings (>= 30 m2 and >= 15 % of cells > 2 m wrong) | 37 | 15 |
| head/wing candidates | 22 | 6 |
| all MAE median / p90 (m) | 0.29 / 1.20 | 0.22 / 0.72 |
| shell buildings (scored) | 519 | 664 |
| shell MAE median (m) | 0.17 | 0.16 |
| box MAE median (m) | 0.46 | 0.37 |
| boxes with lidar pitched form (drawn flat) | 115 | 68 |
| buildings with MAE > 2 m | 51 | 27 |
Remaining off (15): 0043 Pendry-type (G6 only; the unregularised outline also fails G6 at 0.110 m2), 0580 and 0131 (G6), 1339 (A1; unregularised fails a gate), and G8 / G1 / G3 cases. 6 head/wing candidates remain: Pendry (G6) and five refused by G8 or G1 (their unregularised shell also fails G8/G1).

## Head/wing candidates before -> after (28b ids; MAE held-out, m; box -> shell)
0601 0.88 -> 0.22; 0770 2.81 -> 0.20; 0825 2.30 -> 0.22; 0897 1.57 -> 0.13; 0943 2.46 -> 0.13; 1106 2.38 -> 0.35; 1188 2.19 -> 0.29; 1195 1.99 -> 0.02; 1202 3.18 -> 0.10; 1367 1.21 -> 0.22; 1517 1.21 -> 0.16; 1634 2.60 -> 0.03; 1652 1.41 -> 0.09; 1698 2.44 -> 0.50 (G5 on regularised); 1710 2.82 -> 0.14; 1947 (2929 m2, G6 on regularised) 1.19 -> 0.30. Unchanged boxes: 0043 3.54, 0996 2.78, 1364 2.09, 1411 2.05, 1487 3.69, 1531 2.64. Full per-building table of all 148 changed: <data>/build/tmp/acc2/audit (bld_rows.json vs build/tmp/acc1/bld_rows.json) and shapes records (`rung`, `ladder`, `g3_form`).

## Observations
- The ladder also rescued three large G6-refused buildings (about 1570, 600 and 2930 m2) because their unregularised outline stays within the 0.05 m2 limit; G6 itself was not touched or relaxed. Pendry-type 0043 is NOT helped (G6 0.110 m2 on both rungs): it still needs the parked G6 decision.
- Renders (not sent): <data>/out/acc2/render/{before,after}/ (6 buildings x top-down + 2 street angles, same poses; before = level 28b build on the same release) and contact sheets <data>/out/acc2/render_pairs/. Buildings: 1947, 1698, 1710, 1202, 0601, 1220 (28b id suffixes). Private zone excluded (45 m). The after top-down of 1947 shows the stepped roof levels instead of one flat slab. Not seen in game.
- Residual hypothesis (not tested): unregularised staircase walls give the facade generator more short wall segments; here visual triangles fell, so no facade explosion appeared, but window layout on stepped walls was only looked at in 6 buildings.

## Erratum (ACC-3, 2026-12-11)
- C4 / building 1220: the regularised shell was refused by G8 (top above the highest point), not by A1 as written above; the shell that was shipped (unregularised) added 6 cells above 2 m error that the box did not have. ACC-3 adds the A3 check and the building is a box again.
- C5 was scored MET although the stated bar was exact footprint identity between the PIER-1 and 28b releases and the drift was up to 0.003 m2: not met as stated. ACC-3 records the original bar and the amended bar (drift < 0.003 m2 and shell change < 0.05 m2 against the 28b footprints) in research/places/acc3/SCORES.md.
- C7 stands as MISSED; the per-shell and aggregate caps and the measured effect are in research/places/acc3/SCORES.md.
