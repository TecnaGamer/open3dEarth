# RESEARCH REPORT: CAL-0 constant registry, CAL-1 height calibration, CAL-2 street calibration

- Task: CAL-1   Workstream: learned components (ML-1 experiments E0, E1, E2)   Author model: Claude Sonnet 5.5   Date: 2026-12-10
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION
- Pre-registration: research/places/cal1/PREREG.md, sha256 5cdd49c56e8d85206bfa90c8b3db8af46f7ef368f21c6e6dad2040803b042746, hashed 2026-12-10T20:56:03Z before any prediction-versus-truth number (handoffs/CAL-1-1.md).

## 1. Executive summary
- E0 MET. 209 constants registered (147 module-level numeric constants in 7 files, 62 numeric region-param keys); 179 are GUESS, 22 STANDARD, 6 INFERRED, 2 MEASURED (DEDUCED from the registry). The test fails on an unregistered constant (invalid fixtures). No generator file was touched.
- E1 heights MISSED, every bar except determinism. A global (pooled across regions) fallback table fitted on other regions is worse than the hand-set constants in all three held-out regions: macro MAE change -1.86 m (worse), bootstrap 95 % interval [-2.18, -1.58] m (LOCAL-MEASURED).
- Cause (DEDUCED from the numbers): building stock differs by region. Rotterdam centre untagged buildings are about 15 m, Fells about 9 m. A fit that must run unchanged in every region cannot transfer type defaults between them.
- Within Fells (pre-registered experiment A) calibration removes the bias (median signed -0.41 to +0.10 m) but not the scatter: MAE 1.728 to 1.720 m (bar needed 0.30 m). This confirms osm1 3.4.
- Exploratory, not a bar: a per-region fit on its own dev blocks helps where the hand constants are far off (Bergen -0.53 m, Rotterdam -1.26 m) and not in Fells (-0.01 m). That is the use case where lidar is already present.
- E2 streets MISSED (kerb default off by 16 mm against a 10 mm bar; width MAE worse by 0.10 m lidar and 0.12 m EoP; residential class worse). The pre-registered fit had a defect (it fitted the ladder on ways the ladder never serves); a post-hoc correction leaves too few ways (3 residential, 2 primary) to fit anything.
- Facts files (canonical JSON, quantised, byte-equal across two runs) exist but must NOT be wired into a build: they failed their bars.

## 2. Requirements and problem IDs
ML-1 sections 3, 4.1, 8 (E0, E1, E2), 4.5 (one pinned-facts mechanism); osm1 task 3 (OSM-HGT-CAL); owner decision 2026-12-10 (deterministic backbone; learned parts only through pinned quantised facts). Invariants: I1-I4 as in ML-1; eval-only layers are never build inputs; the fit runs unchanged in every region.

## 3. Existing research and implementations
Measured gaps used as context (already published in this repository): osm1 3.4 (levels rule median -0.67 m, MAE 1.44 m, retail 10.2 against 8 m); ACC-1 (street width against EoP +0.18 m median, MAE 0.48 m, 64 ways; this scored the lidar-kerb width rung of the build, not the ladder defaults, DEDUCED from scene_osm.py road_width order); GROUND-4 (kerb default 150 against lidar median about 125 mm); HGT-1 (multi-part buildings). AERIAL-1 readings as words: real brick walks 3.5-6 m against a 2 m footway strip (MEASURED-APPROX, one reader).

## 4. Candidate approaches
Implemented the ML-1 4.1 class (a) fit only: closed form or exhaustive grid, integer arithmetic, dev/held-out split by 150 m blocks. Not tried (not pre-registered): partial pooling toward a regional prior, feature models (ML-1 4.2, E4).

## 5. Comparative evaluation
### E0 (CAL-0)
Files: compiler/calibration/registry.py (the one scanner), registry.json (the one registry), compiler/tests/test_cal0.py (7 OK). Scope: road.py, facade.py, trees.py, look.py, materials.py, kerb_osm.py, scene_osm.py module-level assignments whose value holds a numeric literal (tables mixing strings and numbers included), plus numeric keys of `params` in every compiler/real/regions/*.json. Each entry has label, role, evidence pointer, calibration target and a sha256 of its source text; a drift list is informational (not a failure) so that other agents can edit constants. Invalid fixtures proved: unregistered module constant, unregistered region param (a bool is not numeric), stale entry, bad label, empty evidence. Limits: function-local constants (for example thresholds inside functions) are out of scope by definition; label MEASURED means a local measurement stands behind the value (only 2: the haze scattering pair and, in region files, none strictly; sea_level_mm took the weakest label because Bergen is an ESTIMATE). Default output is unchanged because no generator file was edited (git diff for the seven files is empty apart from other agents' uncommitted GROUND-5 edits to kerb_osm.py and scene_osm.py; the registry hashes were taken from the working tree at 2026-12-10, so a GROUND-5 constant change shows up as drift).

### E1 (CAL-1 heights), all numbers LOCAL-MEASURED, in metres
Truth: Fells and Bergen lidar rule (p70 of roof cells at least 2.5 m, inset 0.5 m, ground = ring minimum); Rotterdam 3D BAG b3_h_dak_70p minus b3_h_maaiveld. Eligible records (no height tag, area at least 15 m2, truth present): Fells 683 (dev 367, held 316; 159 with levels), Rotterdam 270 (201, 69; 17 levels), Bergen 488 (277, 211; 153 levels). Held-out blocks are uneven (about 20 Fells blocks).

| Experiment | Region | n | MAE current | MAE calibrated | Change (positive = better) |
|---|---|---|---|---|---|
| A within region (fit Fells dev) | Fells held-out | 316 | 1.728 | 1.720 | +0.008 |
| B leave-region-out | Fells | 683 | 1.723 | 5.537 | -3.814 |
| B | Rotterdam | 270 | 6.598 | 7.204 | -0.606 |
| B | Bergen | 488 | 2.988 | 4.159 | -1.172 |
| B macro mean | | | | | -1.864 (95 % block bootstrap -2.18 to -1.58) |
| C pooled fit, held-out blocks (context, not a bar) | Fells / Rotterdam / Bergen | 316 / 69 / 211 | 1.728 / 5.179 / 2.712 | 1.844 / 4.631 / 1.926 | -0.12 / +0.55 / +0.79 |

Second baseline (Fells constants in all regions): Bergen 2.636, Rotterdam 6.598 (the Rotterdam baseline is that column by definition).
Fitted pooled facts (experiment C, pinned): storey 2950 mm, roof allowance 3000 mm; defaults mm: `*` 9790, yes 9740, house 10340, apartments 16130, commercial 16480, garage 4050, semidetached_house 9750 (support: 186 levels-rung and 659 type-rung dev records; types with at least 10 records only).

Bars (PREREG section 2):
| Bar | Result | Verdict |
|---|---|---|
| B1 macro delta at least +0.30 m | -1.864 m | MISSED |
| B1s (osm1 reading: at least +0.30 m on Fells and on Rotterdam each) | -3.814 and -0.606 | MISSED |
| B2 no region worse than +0.10 m | worse by 3.814, 0.606, 1.172 m | MISSED |
| B3 per-group median signed error within 0.20 m (n at least 20, pooled fit, held-out) | levels 2: -0.22; levels 3: +1.46; apartments +0.37; garage -0.04; house +0.72; yes +0.29 | MISSED (1 of 6 groups met) |
| B4 within Fells: held-out +0.30 m and not worse than 0.10 m | +0.008 m | MISSED |
| B5 byte-equal facts on two runs | equal; sha256 4f77ee9e0b8b369a88e0cb6fc248903d7f73b39bd08eaa8e7092ed000f2a5a82 | MET |

Exploratory D (not a bar, written after seeing B): per-region fit on that region's dev blocks, scored on its held-out blocks: Bergen 2.712 to 2.187 (storey 3400, allowance 3000, house 10090 mm), Rotterdam 5.179 to 3.915 (storey 3350, yes 15980), Fells 1.728 to 1.720. By rung (B, all records): levels rung improves only in Bergen and Rotterdam; the type rung is worse everywhere under leave-region-out (Fells 1.78 to 6.43, Bergen 2.81 to 4.77, Rotterdam 6.70 to 7.38).

### E2 (CAL-2 streets), Fells only, LOCAL-MEASURED
Data: kerb_obs 117 car ways (producer kerb-measure@1); dev 44, held 73; measured width: dev 24, held 37; kerb step: dev 36, held 57; EoP held-out ways with at least 3 stations 36 (EVALUATION-ONLY, scoring only).
Fit (dev only): kerb_default 120 mm (dev median 120.5); classes fitted (n 4 or more): primary 12,200, residential 11,650, secondary 12,850, service 4,200 mm; lane_width unchanged (1 qualifying way); other classes unchanged "no support"; footway default none (INSUFFICIENT, no held measured source).
| Bar | Result | Verdict |
|---|---|---|
| K1 kerb default within 10 mm of held-out median | held-out median 104 mm (n 57); calibrated 120 (gap 16 mm); current 150 (gap 46 mm) | MISSED by 6 mm (the direction is right, current gap shrinks by 30 mm) |
| W1 width MAE improves at least 0.15 m, lidar truth (35 ways) | 3.996 to 4.097 (-0.10) | MISSED |
| W1, EoP truth (33 ways) | 5.040 to 5.159 (-0.12) | MISSED |
| W2 no class worse, lidar / EoP | residential worse in both (4.60 to 4.89 lidar; 5.58 to 6.00 EoP) | MISSED |
| W3 byte-equal facts | equal; sha256 f55d2665264c5b92938d0f85a0bb5b59eef83b680132f348c5f2ae32bddb57d4 | MET |
Defect found after scoring (stated, not repaired as a bar): the pre-registered fit used every width-measured dev way of a class, while the build ladder only serves ways with neither a width nor a lanes tag. Fitted widths therefore do not reach the ways they would change (in-sample dev MAE also rose 2.36 to 2.53 m). Post-hoc E2b (exploratory, exposed to held-out): ladder-rung dev ways 20, only primary 2 and residential 3 ways, so no class meets n >= 4 and nothing is fitted; the current ladder scores MAE 6.28 m against lidar on the 17 held-out ladder-rung ways, with median signed error -2.1 m (too narrow). Truth caveat (DEDUCED): measured width is the distance between detected kerb edges and includes parking lanes and wide service aisles, so it is not the same quantity as the ladder's "carriageway".

## 6. Failure modes and limitations
- Three regions only, one lidar flight per region; Rotterdam levels n = 17 and 3D BAG is a derived truth; Fells lidar truth and DEM share a flight (same-flight caveat).
- Held-out blocks are few and uneven (Fells 316 of 683 records; E2 held 73 of 117 ways), so dev and held-out medians differ by chance (kerb 120.5 against 104 mm).
- Exposure: whole-Fells numbers from osm1 and ACC-1 were known before registration (PREREG 0); the Rotterdam and Bergen results are unexposed.
- Different region tables hide different building stock; a fit that "runs unchanged in every region" cannot also be region-specific. This is a structural limit of a global table, not tuning noise.
- No second CPU vendor was available; byte equality was checked across two runs only (integer and median arithmetic, DEDUCED portable).
- Function-local constants are not covered by the registry.

## 7. Cross-system dependencies
- compiler/real/scene_osm.py and kerb_osm.py are being edited by GROUND-5 (uncommitted); registry hash drift for their constants is informational.
- HGT-1 height facts and ATTR-4 credits are separate; nothing here changes them. The facts files are not read by any builder.
- Facts must carry the usgs_3dep fact-source mapping (HGT-1 open item 2) before any credit path could use them.

## 8. Recommended experiments and acceptance criteria
Registered in PREREG.md (set before running). Proposed next (not run): (1) per-region lidar-fit mode where lidar exists is not needed, so the value is for places without lidar: test a regional prior keyed by a coarse stock class (ML-1 E4 partial pooling) with at least 5 regions; (2) fit the street ladder only on ladder-rung ways with a larger lidar kerb-edge set (needs more regions or a wider Fells box); (3) fix the truth quantity (carriageway without parking) before refitting widths.

## 9. Recommendations supported by evidence
1. Do not wire cal1_heights.json or cal1_streets.json into any build: they missed their bars (LOCAL-MEASURED).
2. Keep the registry as the gate for any future calibration: it names what is GUESS and where each constant is read.
3. Treat the median -0.41 m levels bias and the 150 against 104-125 mm kerb gap as real but small; a per-region lidar fit removes them where lidar exists, which is where they are not needed.
4. For places without lidar, a single global table is a bad idea given Rotterdam against Fells; the next learned component should be a regional prior with an explicit out-of-distribution fallback (ML-1 E4), not a global constant refit.
5. Insufficient evidence: transfer between more than three regions; ladder widths (too few ladder-rung ways); footway default (no held measured source, AERIAL-1 words suggest 2 m is too low).

## 10. Unresolved questions
- Does the owner want region-specific height tables for lidar-free places chosen from a stock class (needs more regions, for example further 3DEP counties)?
- Which quantity should the street ladder describe: kerb-to-kerb or the travelled way without parking?

## 11. Primary-source references
Local data only (no downloads): 3DEP MD_4County_D24 DEM and lidar surface (PREREG section 2); Hoydedata DOM/DTM Bergen; 3D BAG pand pages and BAG pand (CC BY 4.0, TU Delft/Kadaster); OSM overpass extracts (ODbL; fits on OSM-tagged records fall under owner rule 4, ODbL lineage); city edge-of-pavement layer (EVALUATION-ONLY, scoring only). Code: tools/eval/cal1_heights.py, tools/eval/cal1_streets.py, compiler/calibration/. Results JSON: <data>/derived/cal1_2026-12-10/e1_results.json, e2_results.json, e1_records.json. Facts: compiler/calibration/facts/cal1_heights.json, cal1_streets.json. Tests: compiler/tests/test_cal0.py (7), test_cal1.py (9), run with the project env python.
