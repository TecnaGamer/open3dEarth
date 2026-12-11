# RESEARCH REPORT: Generator accuracy survey of the Fells build (buildings, trees, markings)

- Task: ACC-1 (second use of the id; first was the 2026-12-09 scorecard, kept in handoffs/ACC-1-*.md)   Workstream: places/generator accuracy   Author model: Claude Sonnet 5.5   Date: 2026-12-11
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION
- Build under test: level 28b, out/ground16 (release 88c56ad7..., shapes file 450c3567...). Bars fixed before results: PREREG.md (hashes in PREREG.sha256). No compiler edit. Private zone excluded (45 m; 36 of 1179 buildings not scored). Scripts: research/places/acc1/scripts/. Data and per-building rows: <data>/build/tmp/acc1/.

## 1. Executive summary
1. LOCAL-MEASURED. Massing is mostly good: of 1143 scored buildings, 37 (3.4 %, all LoD1 boxes) are "off" (>= 30 m2 and >= 15 % of cells more than 2 m wrong). Shell buildings (524): median roof MAE 0.17 m, none off.
2. LOCAL-MEASURED. 73 % of the off area sits in 5 buildings refused ONLY by gate G6 (footprint change 0.05-0.11 m2 on 600-5200 m2 footprints, i.e. 0.2-0.5 mm per metre of outline). Pendry (0043) is one of them: lidar shows 13.3 m wing and 22.2 m head, drawn as one 14.9 m block.
3. LOCAL-MEASURED. 22 head/wing candidates (list in 5.1); 13 are refused by A1 (more wall planes than the staircase fit) although their own shell error is 0.15 m against 1.29 m for the box.
4. LOCAL-MEASURED. Roof form: 115 of 318 box buildings with a measurable form are pitched in lidar and drawn flat (36 %); 37 of them were refused only by G3 (box already within 0.5 m).
5. LOCAL-MEASURED. Trees are the largest visible deficit: 18 trees drawn; the NAIP 2023 leaf-on canopy mask has 29,993 m2 and the drawn trees cover 1.0 % of it (the 772 released candidates would cover 53 %). 1316 lidar canopy peaks, 16 matched.
6. LOCAL-MEASURED. Of 772 released candidates, 24 % (183) have no leaf-on canopy support (support < 0.1), so they are phantoms. Adding NAIP support does not reach the 0.85 bar against the city register (held-out 0.545, Wilson 0.46-0.63); the register has street trees only, so this is a lower bound (DEDUCED).
7. Markings: counts only. The aerial test could NOT be completed (see 6). 52 crosswalks, 32 stop lines, 42 centrelines, 33 stall rows drawn; 46 of 72 OSM crossing nodes are tagged unmarked and draw nothing (unverified).
8. Top 3 next tasks (section 9): G6 relative footprint tolerance; shape fallback ladder (A1/A2 to staircase, G3 form-aware); tree admission by two-source canopy support.

## 2. Requirements and problem IDs
Owner overnight scope item 19c (building shapes, roof forms, trees, markings); invariants: ownership gate and default-off identity (opt-in flags, `diff -rq` empty without them), deterministic bytes, no private data in the repo.

## 3. Existing research and implementations
All in-repo: ACCURACY_BASELINE.md (scorecard; the same bias +0.26 m and 0.53 flat/pitched for boxes reproduce here), DEMO-14/14b (stepped shells, tower scope cut), HGT-1 (Pendry still refused), G6-1 (regeneration design parked by the owner), TREE-1/TREE-2 (no lidar-only or CHMv2 rule reaches 0.90), MARK-2, ROOF-1. Nothing new is published-source here.

## 4. Candidate approaches
Per top task in section 9.

## 5. Comparative evaluation (measurements)
### 5.1 Buildings (LOCAL-MEASURED; odd-half lidar, 1 m cells; PREREG A1-A6)
| group | scored | bias median (m) | MAE median / p90 (m) | off | MAE > 2 m |
|---|---|---|---|---|---|
| all | 1104 | +0.065 | 0.29 / 1.20 | 37 (3.4 %) | 51 |
| shells | 519 | +0.018 | 0.17 / 0.47 | 0 | 0 |
| boxes | 585 | +0.260 | 0.46 / 1.75 | 37 (6.3 %) | 51 |
- Off area by refusal gate (cells of 1 m2 with error > 2 m, off buildings only, total 8841): G6 6414 (73 %, 5 buildings), A1 878 (10 %, 16), A2+G3 790 (9 %, 1), G8 343 (4 %, 8), G5 134, G1 105, rest small.
- Kept boxes by refusal reason (619 outside the zone): G3 only 368 (median box MAE 0.34 m, shell 0.09 m: already fine), A1 64, G8 55, G1 34, G3+G4 28, A1+G3 26, G6 7, rest < 10 each.
- Levels (A3): boxes with lidar 2+ levels and 1 drawn: 55 (51+3+1); stepped and drawn as steps: 151.
- Head/wing candidates (A4), 22, by gate: A1 13, G8 4, G6 2, A2 1, G1 1, G5 1. Largest (feature id suffix, level-frame x,y m, footprint m2, lidar levels z m / cells, drawn z): 0043 (109,-285; 4430; 13.3/2584 and 22.2/1090; 14.9); 1947 (-95,-342; 2929; 21.5 and 25.7; 25.8); 1698 (247,-336; 635; 9.1 and 24.0); 1710 (-59,-321; 312; 4.7 and 13.7; 14.5); 1364; 1202; 1531; 1652; 0996; 0601. Full list: run bld_summary.py.
- Off, not head/wing, 15: biggest 0580 (5186 m2, bias +2.4, lidar pitched), 0131 (1628, +3.0, pitched), 1215 (1303), 0257 (1574), 1339.
- Roof form (A5), flat/pitched lidar|generated: boxes flat|flat 203, pitched|flat 115; shells flat|flat 124, pitched|pitched 147, pitched|flat 48, flat|pitched 6.
- Completeness (A6): 82 clusters >= 25 m2 (5623 cells) of solid structure with no released footprint within 1 m (largest 431, 357, 269, 239 cells); 22 released footprints with < 20 % lidar support. NOT verified as missing buildings (could be sheds, piers, container stacks, scaffold): HYPOTHESIS; needs the aerial.
- Limits: lidar and the shells share one flight (shells scored on the held-out half only); box-vs-lidar is independent of the build.

### 5.2 Trees (LOCAL-MEASURED; PREREG B1-B4)
- NAIP 2023-05-25 4-band 0.3 m, NDVI >= 0.25 AND lidar height >= 2.5 m, not building: canopy mask 29,993 m2 (22,175 within 15 m of a road). NAIP/lidar registration best shift 3 m (overlap 0.59 vs 0.54 at zero): the NAIP is only roughly registered, so per-tree support is noisy.
- Drawn (18, all OSM-confirmed): cover 1.0 % of the canopy mask; 16 of 18 within 3 m of a lidar peak; height minus lidar peak median -0.01 m (p10 -0.30, p90 +0.11). The ones drawn are accurate.
- Released candidates (772 outside the zone): cover 53 % (street 57 %, elsewhere 41 %); 542 within 3 m of a peak; 530 have support >= 0.3, 183 < 0.1.
- Peaks: 1316 (960 in the street zone); matched by drawn trees 16; by released candidates 535 (781 not).
- B4 exploratory vs the city register (aggregate only): baseline 0.33 dev / 0.42 held-out; NAIP support >= 0.3 chosen on development (0.44), held-out 73/134 = 0.545 [0.46, 0.63]; higher support or peak-distance variants do not improve. Bar 0.85 missed. DEDUCED: the register lacks yard and park trees, so precision is understated; the register cannot judge look.
- Evidence PNG: out/acc1/trees_canopy_vs_generated.png (green canopy mask, olive lidar-only canopy, yellow = released candidates, red = drawn trees; black disc = excluded zone).

### 5.3 Markings (LOCAL-MEASURED counts only; C2-C4 NOT done)
- Drawn (records): crosswalk 52 (38 transverse, 8 continental, 6 ladder), stop line 32, centreline 42, lane line 10, parallel stall rows 25, angled 8.
- Not drawn (reasons): crosswalk markings=no 75 (OSM: 46 of 72 crossing nodes are crossing=unmarked, 20 signalised, 4 uncontrolled), parallel stalls "unmarked rule" 79 (ESTIMATE rule), stalls no room 6, centreline absent on oneway 41 and service 33, stop lines in junction 29 / no control 16, 8 ways with no released surface.
- Everything is INFERRED from OSM tags plus a MUTCD table; none OBSERVED. Whether the 46 unmarked crossings and the 79 unmarked stall rows match the street is untested.

## 6. Failure modes and limitations
- The aerial markings test failed twice. First, my window georeference assumption for the A/B/C site crops was wrong (paint drew on roofs); those results were discarded. Second, the rerun on the correct 25-tile mosaic was refused by the permission classifier (reason given: unauthorised access / oversight); I did not work around it. Scripts mark_measure.py (now tile-based, skips tiles within 135 m of the private zone) is ready to run.
- Scorecard.py cannot decode the tree-policy build (it raises); own scripts used.
- Height numbers are 1 m cell medians; thin wings under 15 m2 are below the head/wing bar.

## 7. Cross-system dependencies
Shell gates live in lidar_shapes.py (producer, offline); the consumer loader (ShapedRelease) and ownership gate are unchanged by tasks 1-2 below. G6 intersects the parked DESIGN_G6_REGEN. Trees touch tree_policy.py and the ATTR credits for NAIP (public domain, USDA).

## 8. Recommended experiments and acceptance criteria (set before implementing)
See each task below.

## 9. Recommendations (ranked by expected visual gain per work, then ownership risk)
Ranking: 1 and 3 give the visible gain; 2 is the cheapest and lowest risk.

**Task A (top): G6 size-relative footprint tolerance (+ re-run of the 9 G6 buildings).** Gain: removes ~73 % of the off area incl. Pendry (~6400 cells). Work: small, producer-side. Risk: medium (ownership gate; the 5-round Codex review found a coincident-edge fixture hole in the relative rule).
- Root invariant: a shell may differ from the released footprint only by float noise, never by a real outline change.
- One mechanism: replace the absolute 0.05 m2 by `change <= 1 mm x perimeter` (all nine measured cases are 0.2-0.52 mm equivalent) AND require every shell outline vertex within 2 mm of a released vertex or edge (exact check); the shell file pins the released footprint digest.
- Failures: coincident edges with separate indices (the round-4 hole: close with the exact vertex/edge support check), reused ids, stale release, partial shapes file.
- Acceptance: the 9 buildings admitted; fail-first on a deliberately 5 cm shifted edge (refused); lane obstruction pass; `diff -rq` empty without `--building-shapes` change; package budget +<1 %; held-out MAE <= 0.5 m for the 5 off buildings.
- Flag: none new; a new shapes-file version (lidar-shapes@3) selected with the existing --building-shapes flag.

**Task B: shape fallback ladder and form-aware G3.** Gain: ~60 buildings with off or head/wing steps (A1 64, A2 5) plus up to 37 pitched boxes. Work: small, producer-only. Risk: low (consumer unchanged).
- Root invariant: a building ships the best shape that passes the same G-gates, never the box when a passing shell exists. One mechanism: order regularised shell, staircase/unregularised shell, box; A1/A2 become a ranking between the two shells, not a refusal. G3 (gain >= 0.5 m) gets an alternative: accept when lidar form is pitched, box is flat and shell MAE <= 0.5 x box MAE (17 of 37 qualify at ratio 0.5, 23 at 0.6).
- Failures: staircase shell with many walls (triangle budget), G8 invented-height cases stay refused, A1 gate bypass hiding a bad regularisation (keep A2 error ceiling).
- Acceptance: new corrected count and off count reported with this survey's scripts (target: off buildings <= 20, head/wing candidates <= 10 apart from G8); shell triangles <= +10 %; tests that a deliberately bad fixture stays refused.
- Flag: --building-shapes with a new file only; no build.py change.

**Task C: tree admission by two-source canopy support (TREE-3).** Gain: biggest visual change (1 % -> up to ~50 % of the canopy). Work: medium. Risk: medium (new imagery-derived fact pinned; ownership gates for trunk collision and lane clearance already exist).
- Root invariant: draw a tree only where two independent sources agree a crown exists (lidar peak and leaf-on NAIP canopy), label existence INFERRED.
- Mechanism: producer `tree_evidence` v2 pins per-candidate NAIP support, registration shift and the NAIP file sha; tree_policy admits support >= 0.5 and within 1.5 m of a peak, keeping the existing refusals (building, carriageway, lane).
- Failures: NAIP misregistration (3 m measured: estimate a per-area shift and pin it), evergreen/vine on walls, collision proxies adding triangles (+18 k per 786 trees; budget), the TREE-1 bar (0.85 vs register) is not met and the owner must accept a look-based criterion.
- Acceptance: support defined before the run; phantom rate (support < 0.1) of admitted < 5 %; peak match >= 70 %; height error median < 0.3 m; trunk-proxy lane obstruction 0 hits; triangle growth bound set from the 786-tree figure.
- Flag: --tree-policy canopy-support (new value) with --tree-evidence <file>; default off.

Also open: markings aerial check (rerun after permission), 82 missing-structure clusters (verify against aerial), parapet/ell details are ROOF-1's.

## 10. Unresolved questions / owner decisions
1. Accept a look-based (two-source canopy) tree criterion instead of the register bar 0.85? 2. Is a relative G6 tolerance acceptable now (unparking a narrow slice of G6)? 3. May the aerial mosaic tiles be opened by this task (permission refused once)? 4. Unmarked crossings in OSM: trust the tag?

## 11. References
Local only: handoffs ACC-1-final (2026-12-09), DEMO-14b-final, HGT-1-1, G6-1-final, TREE-1/2; DESIGN_TREE1.md; NAIP metadata in <data>/raw/naip_fellspoint_2026-12-11 (acquired 2023-05-25, USDA-FSA-APFO; public domain per USDA, DEDUCED, not re-verified).
