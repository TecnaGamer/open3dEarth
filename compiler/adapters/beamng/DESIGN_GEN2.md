# GEN-2 design note and pre-registered calibration protocol (opt-in `--facade-scale`)

Task GEN-2 (implementer+measurer, Claude Opus), 2026-12-09. Written and hashed (sha256 in
`<data>/build/tmp/gen2/prereg.sha256`) BEFORE any parameter was fitted or any GEN-2 output was scored. Labels as in
AGENTS.md. Follows DESIGN_GEN1.md (class rule, storey profiles, `_bay_grid` stay the owners); this note changes only
the class bay module, adds a mezzanine row, door sizing and one entrance placement per facade composition.

## 1. What GEN-1 missed (LOCAL-MEASURED, handoffs/GEN-1-final.md section 4)
- Benchmark building (BENCH-1): openings per read side within 0.8-1.25 of the hand read on 1 of 3 sides (bar 2);
  bay pitch error -1.2 to -1.7 m (bar <= 1.0 m); 2 rows where the head house has 3 (ground, mezzanine, main floor).
- Rotterdam civic with a measured `bay_m`: median |pitch - bay_m| 0.17 -> 0.28 m (bar: not worse).
- Rotterdam commercial: openings +16 %, no reference.
- Doors: 2.4 m tall in a 7 m storey; one per released street facet (4 on the benchmark front).
GEN-1's k (0.7-0.9 x storey, drawn position) was an unfitted ESTIMATE. Root cause for this round: an unfitted
module and missing capabilities, not the mechanism (to be tested here; section 6 says what happens if it fails).

## 2. Pre-registered calibration protocol
### 2.1 Data sets (split by place, hence by building)
- FIT set (place: Rotterdam, demo35 release `da5521ef...`): buildings that the unchanged GEN-1 class rule puts in a
  class, with a measured `bay_m` fact (DEMO-12 city-texture measurement, PRIVATE class). The facts are not build
  inputs (the Rotterdam build uses `--facade-observations-open-only`); they are used only as numbers to fit one
  scalar per class. Exclusion rule (fixed here): a `bay_m` outside 0.5-2.0 x the building's release
  `facade_storey_mm` is not a window bay and is excluded (this excludes the 12.8 m reading GEN-1 already named).
  Known before fitting: civic has 4 usable buildings (one excluded), commercial has 0.
- HELD-OUT set (place: Fells Point; never used to fit or choose any parameter): BENCH-1 benchmark building read
  sides (references frozen in research/places/bench1/BENCH1.md 4.3: north head 16 openings, 9 bays at about 5.2 m,
  3 rows; west head 15 openings, about 5.5 m, 3 rows; west wing about 50 openings, 5.5-6 m (5.75 used), 2 rows);
  GEN-1 hand reads (handoffs/GEN-1-final.md 4): market hall OSM way 206041502 (civic; long side about 9-11 openings,
  10 used; pitch about 5-6 m, 5.5 used; 1 row) and OSM way 337507932 (commercial; street side about 30 openings,
  pitch about 3.2 m, 3 rows).
- Contamination disclosed: the designer knows the held-out references and GEN-1's scores on them (they motivated
  this task). The mezzanine and door mechanisms were asked for because of the benchmark front, so H3 and H4 below
  test a mechanism the benchmark motivated, not a blind prediction. The clean held-out quantity is the bay module k:
  it is fitted on Rotterdam only, by the procedure below, without looking at any Fells number for it.

### 2.2 Fitting procedure (one scalar k per class)
- Model: class bay target = k_class x s_wall (s_wall = the wall plan's standard upper storey, the ground storey when
  the wall has no upper storey; as GEN-1). One fixed k per class: the GEN-1 drawn spread (0.7-0.9 by the drawn bay's
  position) is dropped. No new random draw (DESIGN_GEN1.md I4 holds).
- Simulation: for each FIT building, the walls and their s_wall are read from the GEN-1 Rotterdam `--facade-scale`
  layout record (`<data>/out/gen1_ident/rot_scale/facade_layouts.json`; neither depends on k). Walls that carry the
  pitch metric: length >= 8 m and >= 2 windows in the top row in that record. Wall pitch(k) = L / nb with
  nb = odd_bays(L, max(k s_wall, MIN_BAY_M)) and the MIN_BAY_M rule of `_bay_grid`; building pitch = length-weighted
  median over its metric walls (the eval_rot.py metric).
- k_class = argmin over k = 0.50, 0.51, ..., 1.60 of the mean over FIT buildings of |pitch(k) - bay_m|; ties go to
  the smaller k. Leave-one-building-out errors are reported (each building predicted with k fitted on the others).
- Minimum evidence: a class needs >= 3 FIT buildings. Below that its bay module is NOT changed: the wall keeps the old
  rule nb = round(L / bay) with the family bay draw (the pre-GEN-1 module), only the storey profile, mezzanine and door
  rules apply. Expected (stated before running): commercial has no fit data, so commercial falls back.
- Priors without fit data (no metric measurements of mezzanines or doors exist in either set): the values in
  section 3 are ESTIMATE, fixed here, and are not tuned after scoring.

## 3. Mechanisms (opt-in; only non-domestic classes; domestic and no-flag paths unchanged)
- M-a, class bay module: `_bay_grid` uses k_class x s_wall when the class has a fitted k, else the old rule (above).
  Observed `bay_m` and `wall_layout` still win. Record `scale.k` = the fitted value; a class without a fitted k
  records `scale.module: "family"` and no `k`.
- M-b, mezzanine row: a building of a non-domestic class whose profile has an upper storey (n_up >= 1) and a ground
  storey h0 >= MEZZ_MIN_M = 5.6 m (two civic storeys of 2.8 m, the civic lower bound) gets a mezzanine row inside
  storey 0: ground row [z0, z0 + (1 - MEZZ_FRAC) h0], mezzanine row above it, MEZZ_FRAC = 0.4 (ESTIMATE). A
  one-storey building (a hall) has no mezzanine: one tall space (rule stated generally; the designer knew the
  market hall is one storey, disclosed in 2.1). Storey indices and the storey count do not change (arches,
  balconies, zones, string courses keep their storey numbering); the mezzanine windows are laid out per bay (over
  doors too) with the upper-window rules (sill_h, win_h x row height), no ground probes. Record: `floors.mezz_m`
  (ground row height) and, per wall with its own grid, `walls[i].floors.mezz_m`; `check_layout` validates both. The
  per-wall refit (`_wall_plan_scale`) recomputes it from the wall's own profile.
- M-c, door size: in a non-domestic class the generated door height is clip(DOOR_FRAC x ground row, 2.4,
  ground row - 0.6), DOOR_FRAC = 0.6, width clip(DOOR_ASPECT x height, 1.15, bay - 0.6), DOOR_ASPECT = 0.45 (a double
  leaf) (ESTIMATE). Arched doors add their rise on top as before. Stoop/transom doors (rowhouse path) unchanged.
- M-d, one entrance placement per facade composition: the door-candidate walls of a building (street or front walls
  on the generated door path: no shop, no observed ground items, laid out) are grouped into compositions: walls whose
  facing differs by <= COMP_DEG = 20 deg, whose planes lie within COMP_DEPTH_M = 3.0 m along the normal and whose
  extents along the wall direction are within COMP_GAP_M = 3.0 m (transitively). Per composition of length Lc
  (extent along the longest wall's direction): nd = max(1, round(Lc / 14 m)) (the old door spacing), targets
  t_j = t_min + (j + 0.5) Lc / nd (symmetric about the composition centre), each target goes to the wall containing
  it (else the nearest wall) and that wall's bay whose centre is nearest. Walls without a target get no door. Replaces
  the per-wall count (`sym_doors`) on the generated non-domestic path. Owner: `_comp_doors(segs, B)` in `_layout`,
  read by `_layout_wall` through `B["comp_doors"]`.
- Failure cases: no door-candidate wall (no door, as before when no wall was front); a target in a gap between walls
  (nearest wall); a composition wall shorter than MIN_WALL_M (not laid out, never a candidate); per-wall plans (copies
  of B) carry `comp_doors`; supplied layout records unaffected; a mezzanine row too low for a window (skipped like any
  window that does not fit, counted); doors that do not fit at the larger size fall back to nothing (counted) — to
  be checked in the skipped counts.

## 4. Acceptance bars (set before scoring; scored once on the final build; never lowered)
Held-out, Fells (build `<data>/out/gen2`, level o3e_fellspoint_9, flags as GEN-1 section 7):
- H1 benchmark M7: openings per read side / reference within 0.8-1.25 on >= 2 of 3 read sides.
- H2 benchmark M8: |pitch - ref| <= 1.0 m on each of the 3 read sides (pitch: median top-row window spacing on the
  side's longest wall).
- H3 benchmark M6: window rows exact on >= 2 of 3 read sides.
- H4 benchmark north front: 2-3 doors on the north composition, mirrored about its centre within 1.0 m.
- H5 market hall long side: openings within 0.8-1.25 of 10 and |pitch - 5.5| <= 1.0 m.
- H6 way 337507932 street side: openings within 0.8-1.25 of 30 and |pitch - 3.2| not worse than the old path's.
FIT place, Rotterdam (in-sample; LOO reported):
- F1 civic: median |pitch - bay_m| of the build <= 0.17 m (the old path's median; GEN-1's "not worse" bar).
- F2 commercial: total openings within +-10 % of the old path (no unreferenced density change).
Invariants: domestic layouts byte-identical with the flag (Fells, Rotterdam); Rotterdam demo35 without the flag
byte-identical; `check --obstruction` passes; new tests fail on the GEN-1 code.
Primary bars: H1, H2, H5, F1, F2. Stop rule (AGENTS.md, second repair round): if any primary bar fails, no further
tuning in this round; a root-cause reassessment is written (is class scaling the wrong abstraction; alternatives
such as per-wall rhythm from a regional prior or from lidar wall periodicity) instead of a patch.

## 5. Results (added after scoring; sections 1-4 unchanged since the hash, LOCAL-MEASURED)
Fit (2.2, `<data>/build/tmp/gen2/fit_k.json`): civic k = 0.78 from 4 Rotterdam buildings (bay/storey ratios 0.70,
0.75, 0.88, 0.89), simulated in-sample mean |err| 0.285 m, leave-one-out median |err| 0.56 m (k of the others 0.73-0.91);
commercial: 0 buildings, family module kept.
| Bar | Result | Detail (old path -> GEN-1 -> GEN-2) |
|---|---|---|
| H1 openings ratio, >= 2 of 3 sides in 0.8-1.25 | FAIL (1 of 3) | N head 6.19 -> 1.31 -> 2.06; W head 4.00 -> 0.80 -> 1.20; W wing 4.08 -> 0.92 -> 1.26 |
| H2 pitch error <= 1.0 m on each side | FAIL (0 of 3) | N -3.47 -> -1.40 -> -1.40; W head -3.67 -> -1.23 -> -1.23; W wing -3.94 -> -1.73 -> -1.34 |
| H3 rows exact >= 2 of 3 | pass | N 4 -> 2 -> 3 (ref 3); W head 4 -> 2 -> 3 (3); W wing 4 -> 2 -> 3 (2: now wrong) |
| H4 north entrances | pass | 4 doors on 4 facets -> 3 doors mirrored within 0.52 m; 2.59 x 1.17 m (was 2.4 x 1.15) |
| H5 market hall (E, W) | FAIL | openings 29 -> 15 -> 15 (ref 10, 1.50); pitch 1.88 -> 3.64 -> 3.64 (ref 5.5) |
| H6 way 337507932 street side | pass | 36 -> 39 -> 36 (ref 30, 1.20); pitch 2.93 -> 2.70 -> 2.93 (ref 3.2) |
| F1 Rotterdam civic median abs error <= 0.17 m | FAIL | 0.172 -> 0.283 -> 0.396 m (in-sample) |
| F2 Rotterdam commercial openings within +-10 % | pass | 8,755 -> 10,184 -> 8,573 (-2.1 %) |
GEN-1 figures in this table are rescored with `score_gen2.py` (it reproduces BENCH-1's old-path counts exactly; on the
GEN-1 output it counts W head 12 and W wing 46 where GEN-1 reported 10 and 48: wall assignment differs). Scored this
way GEN-1 had 2 of 3 sides in range (W head 0.80, W wing 0.92), so on H1 GEN-2 is WORSE than GEN-1: the mezzanine
row adds a row of openings on every side of the 13.3 m wall. Also worse: W wing rows (2 = ref before, 3 now); Rotterdam
civic pitch (0.28 -> 0.40 m). Better: north entrances, head rows, W wing pitch, commercial back to the old module.
Invariants: domestic identical (Fells 1,168/1,168, Rotterdam 337/337); demo35 without the flag `diff -rq` empty;
`check --obstruction` pass (0 hits of 6,488); new tests fail on the GEN-1 code (5 of 9 behavioural).
Primary bars H1, H2, H5, F1 fail: the stop rule applies. No parameter was changed after scoring.

## 6. Root-cause reassessment (stop rule; no patch in this round)
Evidence (LOCAL-MEASURED unless labelled):
1. The module is not predicted by class x storey. Measured bay / fitted storey: Rotterdam civic 0.70-0.89; the
   benchmark head about 0.90-0.95 (5.2-5.5 m over 5.76 m); the market hall about 1.1 (5.5 m over its 4.93 m storey).
   One k per class leaves +-10-25 % per building, 0.3-1.3 m. With the true module, equal bays per wall would land
   within 0.02-0.11 m on the Rotterdam walls (post-hoc, `diag_posthoc.json`): the error is the module, not the
   bay-count arithmetic. The class (footprint + era + use) mixes 1890s Rotterdam blocks with domestic-scale bays
   (the old family draw, 2.2-2.9 m, scores best there: 0.17 m) with monumental fronts (DEDUCED).
2. Released facets, not facades, carry the grid. The north head's 19 m facet gets 5 bays of 3.80 m whatever k is
   between 0.70 and 0.78 (odd count on a facet: 3 bays would be 6.3 m); pavilion facets each round on their own.
   The entrance rule (M-d) showed a composition owner works (3 mirrored doors instead of 4 per facet); bays still
   lack one.
3. Rows and openings cannot both be right on the wrong massing. The head is 13.3 m released vs about 20 m real (G6);
   the mezzanine row (H3 now exact on the head) adds a full row of openings to a wall that is too short and to the
   wing, which in reality is a separate 8 m mass with 2 rows (building parts, BENCH-1 rank 5). M7 on the benchmark is
   dominated by massing and parts, not by the module (DEDUCED).
4. The measurement is thin and fragile. Fit n = 4 (LOO 0.56 m); held-out 2 civic buildings; commercial 0. In
   Rotterdam only 2-3 walls per building carry the pitch metric (most top rows hold one window), so one facet
   changing its bay count moves a building score by 0.8 m (building 2622: simulated -0.25 m, built +0.54 m).
Conclusion: class scaling is the right owner for the storey profile, mezzanine and entrances (those passed or held),
but the wrong abstraction for the bay module. Candidates for the next design, in order (none implemented):
- A. Module as a measured per-wall quantity with a fallback: observed `bay_m` / `wall_layout` (photos, city textures)
  where present, else the family draw (the old path is the best predictor on the only fit data). Needs more
  measurements: an automatic window-column count on registered street images (REG-1 poses) or textures would give
  hundreds of walls per place instead of 4 buildings.
- B. One bay grid per facade composition (the M-d grouping), so pavilions and jogs share a rhythm and the odd axis is
  the composition's; testable on existing data before any module change.
- C. A regional prior of the module conditioned on wall features (storey, era, use, wall length), learned from all
  measured walls (Rotterdam 110 buildings with bay_m incl. domestic), held out by place; reports a distribution, not
  a constant.
- D. Lidar wall periodicity: facade returns are too sparse here (BENCH-1 5.1); roof-edge periodicity (dormers,
  parapet piers) may carry the rhythm of low wings only (HYPOTHESIS).
- Score M7 on the benchmark only after the massing (G6 size-relative gate) and parts exist; until then use H2-style
  pitch metrics and composition symmetry.
