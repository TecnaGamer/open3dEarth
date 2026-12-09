# GEN-3 design note and pre-registered evaluation: bay width from evidence, one bay grid per facade composition

Task GEN-3 (designer+implementer, Claude Opus), 2026-12-09. Sections 1-5 were written and hashed (sha256 in
`<data>/build/tmp/gen3/prereg.sha256`, snapshot `DESIGN_GEN3_prereg.md`) BEFORE any GEN-3 code was run on a place or
any GEN-3 output was scored. Labels as in AGENTS.md. Follows DESIGN_GEN2.md section 6 (root-cause reassessment,
candidates A, B, C, D). GEN-1's class rule and storey profiles stay as committed; GEN-2 code is not used (its
`compositions` grouping rule is reused as written there, section 3 M-d).

## 1. Problem (from GEN-1/GEN-2, LOCAL-MEASURED)
- Class x storey does not predict the bay module: measured bay / storey 0.70-0.89 on 4 Rotterdam civic buildings,
  about 0.9-0.95 on the benchmark head, about 1.1 on the Fells market hall. A fitted k (GEN-2) did worse in-sample
  in Rotterdam than the old family draw (0.40 vs 0.17 m median error).
- Bays are gridded per released facet: a 19 m facet gets 5 bays of 3.8 m whatever k is; pavilion facets round on
  their own and the spacing jumps at the joints; doors land on every street facet.
- Evidence is thin: Rotterdam has 110 buildings with a measured `bay_m` (DEMO-12 city texture, PRIVATE), only 5 of
  them in a non-domestic class (4 usable, one 12.8 m reading); Fells Point has no `bay_m` fact and 6 `wall_layout`
  facts (rowhouses, domestic).

## 2. Evidence sources checked before the design (LOCAL-MEASURED unless labelled; no reference label read)
- Lidar wall periodicity (candidate D): return density on the faces of the 2,868 laid-out Fells walls >= 8 m (GEN-1
  record; points 0.15-0.8 m outside the plane, 0.5 m in from the ends, z0 + 1 m to the top - 1 m; script
  `<data>/build/tmp/gen3/wall_density.py`): median 0.065 points/m2, 75th percentile 0.42, 90th 0.70; 3 % of walls
  reach 1 point/m2, none 4. A 4 m bay of a 4 m storey holds about one return at the median. A window-column
  period cannot be read from this (DEDUCED). Roof-edge periodicity (dormers) would apply to low pitched wings only,
  and the one held-out wall where it applies (benchmark west wing) has a reference partly read from the same ortho
  dormer rhythm (BENCH1.md 4.3), so it cannot be shown measurable on held-out buildings here. Building-edge jogs are
  pavilions, not bays. Result: no lidar/ortho periodicity source is implemented in this round (the evidence level
  stays in the order as a slot with no producer).
- Observed openings counts: the `windows` fact is a mode (punched/ribbon/band), not a count; no openings fact exists.
  Observed bay evidence = building `bay_m` and per-wall `wall_layout` bays.

## 3. Design (opt-in mode `bays="evidence"` of `Facades`; needs `--facade-scale`; non-domestic classes only)
### 3.1 Root invariants
- J1 (one bay source per facade composition): every laid-out wall of a non-domestic building that is not fixed by
  its own `wall_layout` bays takes its bay grid from exactly one composition grid; the grid's bay target comes from
  one evidence decision per building, recorded with its source and provenance.
- J2 (evidence order, per building): observed `bay_m` fact of the building > (slot: measured periodicity, no
  producer) > regional prior > the old family draw `P["bay"]` (the pre-GEN-1 module, the drawn value after any
  observation redraw). A wall with its own `wall_layout` bays keeps them (observed, per wall; outside compositions).
- J3 (prior from facts passed in): the regional prior is computed at run time from the observed bay evidence of
  the OTHER buildings loaded in the same run (after the loader's licence filter, so `--facade-observations-open-only`
  removes PRIVATE facts from the prior too), never from a constant in code. It carries n, median, quartiles, the
  stratum, the licence classes and the fact sources of its pool.
- J4 (no new randomness, identity): no random draw is added; without the mode every path is the committed code
  (`--facade-scale` alone byte-identical to committed GEN-1; no flag byte-identical to demo35); domestic buildings
  never enter the GEN-3 path.

### 3.2 Owners and what they replace
- `bay_samples(...)` / `bay_prior(pool, cls, fam, exclude)` (pure functions). Pool sample per building with
  applied observed bay evidence: its `bay_m` value; else the median over its matched `wall_layout` walls of
  wall length / bays (bays >= 1). Each sample carries the building's class and family, computed without a draw:
  family from the `construction_year` fact, else the release year attribute (a building without either is left out
  of the pool and counted); class = `scale_class` with the same inputs as `_scale_plan`. Stratum = same class and same
  family; the prior exists when the stratum holds >= PRIOR_MIN_N = 3 buildings other than the target; value = median
  (metres, not a storey ratio: stated before scoring). No pooling across classes (a rowhouse bay is not evidence for
  a civic front; stated a priori).
- `_bay_evidence(fid, B)`: the decision of J2, written to `B["bays"] = {source, target_m, prior?}`. Replaces the
  GEN-1 module `k x storey` on this path (the record keeps `scale.k` for comparison; it is not used).
- `_comp_grid(segs, B)`: THE bay grid of the building (replaces `_bay_grid`'s per-wall count on this path).
  Members: walls laid out (length >= MIN_WALL_M) without `wall_layout` bays. Grouping: GEN-2 `compositions`
  (facing within 20 deg, planes within 3.0 m along the normal, extents along the wall within 3.0 m, transitively).
  Per composition: axis r = the longest member's direction, extent [t0, t1], Lc = t1 - t0; nb = odd_bays(Lc,
  max(target, MIN_BAY_M)) (MIN_BAY_M rule as `_bay_grid`), b = Lc / nb, centres t_i = t0 + (i + 0.5) b (symmetric
  about the composition centre; odd count = a centre axis). Each centre goes to the member whose extent holds it
  (front-most along r's normal, then longest, then lowest index) and is kept only when the window
  (win_frac x b wide) plus SIDE_MARGIN lies inside that wall's extent; else it is dropped (a pier at a jog; counted).
  Doors: when a member is a door candidate (street or front wall, no shop, no observed ground items), nd = max(1,
  round(Lc / 14 m)) door bays = `sym_doors(nb, nd)` on the composition grid; a door bay on a non-candidate wall
  or dropped is not placed (counted). Every wall gets its bays as (u centres, width b); `_layout_wall` reads them via
  `B["comp_grid"][wall index]` (bays, doors) instead of `_bay_grid` and the per-wall door rule.
- Exclusion: buildings whose plan or zones carry consumers that assume a u0-anchored uniform grid (`band`,
  `ground_band`, `bal_run`, oriels) keep the per-wall grid (GEN-1 `_bay_grid` with the J2 target); counted.
- Record (layout): `scale.bays = {source, target_m, n?, median?, q25?, q75?, stratum?}` and
  `compositions = [{walls, bays, bay_m, dropped, doors}]`; `check_layout` validates both (the builder reads neither).
  Report: `scale.bays {value, source}` per building; `summary.by_bay_source`; `bay_prior` pool summary (n per
  stratum, licence classes, sources, buildings left out). Credit: prior facts are credited where their own
  building applies them; the prior's use is recorded, not credited twice.
- Opt-in: `Facades(..., bays="evidence")`. build.py/run.py belong to ROOF-1 in this round: the CLI flag
  (`--facade-bays evidence`) is a proposed 3-line patch in the handoff; the GEN-3 builds pass the mode through a
  driver (`<data>/build/tmp/gen3/build_gen3.py`) that sets the keyword and calls `run.main` unchanged.

### 3.3 Failure cases
No evidence (fallback draw); prior stratum too small (fallback, counted); a target building's own fact excluded
from its prior (J3); `bay_m` reading that is not a window bay (pooled; the median limits it; at run time a fact is
a fact); composition shorter than a bay (one bay); walls of one composition with different per-wall storey plans
(rhythm shared, storeys per wall); bay centre at a jog (dropped, counted); door bay on a shop wall (not placed);
nb = 0 on a wall (no bays; a shop wall without bays gets no shop: counted); supplied layout records (untouched);
buildings without walls; observed `wall_layout` walls (own grid).

## 4. Pre-registered evaluation
### 4.1 Data sets and contamination
- HELD-OUT Fells Point (place; never used to choose any value): BENCH-1 read sides of the benchmark building (refs
  as BENCH1.md 4.3 and DESIGN_GEN2.md 2.1: N head 16 openings, pitch 5.2 m, 3 rows; W head 15, 5.5 m, 3 rows; W wing
  50, 5.75 m, 2 rows) and the GEN-1 hand reads (market hall E/W: 10 openings, 5.5 m, 1 row; way 337507932 street
  side: 30 openings, 3.2 m, 3 rows). Disclosed: the designer has seen these references and the old/GEN-1/GEN-2
  scores on them. Fells has no non-domestic bay evidence, so on Fells the prior cannot fire (stated before running):
  Fells tests the composition grid and the fallback only.
- HELD-OUT Rotterdam (place: fit/eval by building): non-domestic buildings (class from the committed
  `--facade-scale` report `<data>/out/gen1_ident/rot_scale/build_report.json`) with a `bay_m` fact, sorted by feature
  id, alternately into TEST fold A (even index) and B (odd). Fold build A = OPEN facts of the use1 file + every `bay_m`
  fact except those of fold-A test buildings (no `--facade-observations-open-only`; PRIVATE local build); fold B
  likewise. Each test building is scored in the build where its own fact is withheld. A test building whose `bay_m`
  lies outside 0.5-2.0 x its release `facade_storey_mm` is not scored (GEN-2 rule) but stays in the pool.
  Disclosed: GEN-1/GEN-2 looked at these 4-5 buildings and their errors.
- Estimator-level set S (Rotterdam, all buildings with a `bay_m` fact, any class): fold = int(sha256(feature id)
  [:8], 16) mod 2; the prior of a fold-0 building is computed from fold-1 samples and vice versa (`bay_prior` with
  the class and family of the committed `--facade-scale` report and the year facts). Draw side: the old-path
  pitch (`<data>/out/fells8_ident/rot_new`). Prior side: the same metric walls of that old record with nb =
  max(1, round(L / prior)), pitch L / nb. Buildings without a prior or a metric wall are counted and left out.

### 4.2 Metrics (as GEN-2 `score_gen2.py`)
Openings = window, balcony_door, door, shop, shop_door. Rows = distinct window bottoms (5 cm). Fells pitch = median
top-row window spacing on the side's longest wall with windows. Rotterdam pitch = length-weighted median over walls
>= 8 m with >= 2 top-row windows/balcony doors. M12 symmetry (north head side walls): world x of top-row windows and
of doors; centre c = mid of the x extent of the side's walls >= 1.6 m; error = max over these openings of the
distance from 2c - x to the nearest opening of the same type.

### 4.3 Bars (set before scoring; scored once on the final builds; never lowered)
Primary:
- H1 benchmark openings / ref within 0.8-1.25 on >= 2 of 3 read sides.
- H2 benchmark |pitch - ref| <= 1.0 m on each of the 3 read sides.
- H5 market hall E and W: openings within 0.8-1.25 of 10 and |pitch - 5.5| <= 1.0 m.
- R1 Rotterdam held-out non-domestic (folds A/B): median |pitch - bay_m| <= the old path's median on the same
  buildings (0.172 m on the 4 GEN-2 measured) and not worse than GEN-1's median on them.
- M12 benchmark north head symmetry error <= 0.3 m.
Secondary (reported): H3 rows exact on >= 2 of 3 sides; H4 2-3 doors on the north head mirrored within 1.0 m; H6 way
337507932 openings in range and pitch error not worse than the old path; R2 Rotterdam commercial openings within
+-10 % of the old path (mode on, open-only facts); S1 prior vs draw: paired median |error| on set S with a 95 %
bootstrap interval (1000 resamples, seed 3) of the median paired difference (prior beats draw when the interval lies
below 0).
Invariants: domestic layouts identical with the mode (Fells, Rotterdam); demo35 without flags `diff -rq` empty;
`--facade-scale` without the mode identical to committed GEN-1 (unit test; Rotterdam build diff if the lock allows);
`check --obstruction` passes; new tests fail on the committed code.
Expected before running (stated, not a bar): on Fells the fallback is the old draw (2.2-2.9 m masonry module), so
H1 and H2 are expected to fail and be worse than GEN-1 on the benchmark; the round tests whether evidence where it
exists (Rotterdam) beats the draw, and whether one grid per composition gives a symmetric front.
Stop rule: if any primary bar fails, no tuning; section 6 gives a short explanation and a proposal to the user.

## 5. Scoring commands (written before scoring)
`<data>/build/tmp/gen3/score_gen3.py fells <old> <gen1> <gen3> <out>`, `... rot <old> <gen1> <foldA> <foldB>
<report> <out>`, `... s1 <old layouts> <gen1 report> <facts file> <out>`.

## 6. Results (added after scoring; sections 1-5 unchanged since the hash, LOCAL-MEASURED)
Builds: Fells `<data>/out/gen3` (o3e_fellspoint_11, flags as GEN-1 section 7, mode through the driver); Rotterdam
folds `<data>/out/gen3_ident/rot_fold{A,B}`, mode with open-only facts `rot_g3`. Scores: `<data>/build/tmp/gen3/
score_{fells,rot,s1}.json`.
| Bar | Result | Detail (old path -> GEN-1 -> GEN-3) |
|---|---|---|
| H1 openings 2/3 sides in 0.8-1.25 | FAIL (0/3) | N 6.19 -> 1.31 -> 2.88; W head 4.00 -> 0.80 -> 2.00; W wing 4.08 -> 0.92 -> 2.04 |
| H2 pitch err <= 1.0 m each side | FAIL (0/3) | N -3.47 -> -1.40 -> -3.45; W head -3.67 -> -1.23 -> -3.71; W wing -3.94 -> -1.73 -> -3.96 |
| H5 market hall | FAIL | openings 29 -> 15 -> 29 (ref 10); pitch 1.88 -> 3.64 -> 1.88 (ref 5.5) |
| R1 Rotterdam held-out civic | FAIL | median abs err 0.172 -> 0.283 -> 0.233 m (n 4; fold B prior 2.52 m from 3 civic facts incl. the 12.8 m reading: 2577 -0.445, 2625 -0.019; fold A pool 2 < 3, draw: 2622 -0.252, 2626 -0.215) |
| M12 north symmetry <= 0.3 m | FAIL | 7.10 -> 7.98 -> 14.11 m (the grid is mirrored about the composition centre, but the released pavilion facets are not: 5.7 m west vs 4.9 m east; on the shorter one a bay whose window would cross the jog by 0.02 m is dropped and the door bay is refused by element admission, so one window and one door lack a mirror; the other top-row windows pair within 0.01-0.11 m) |
| H3 rows exact 2/3 (secondary) | fail | rows 2/2/2 as GEN-1 (refs 3, 3, 2): 1 of 3 |
| H4 north doors (secondary) | fail | 2 doors, mirror error 7.05 m |
| H6 way 337507932 (secondary) | fail | 36 -> 39 -> 39 (ratio 1.30); pitch err -0.27 -> -0.50 -> -0.50 |
| R2 Rotterdam commercial openings +-10 % (secondary) | pass | 8,755 -> 10,184 -> 8,759 (+0.05 %); civic 1,619 -> 1,651 -> 1,604 |
| S1 prior vs draw, set S (secondary) | not met | n 50: median abs err prior 0.671 vs draw 0.658 m; paired median diff 0.0, CI [0, 0]; prior better on 16, worse on 17, tie 17; domestic/masonry_old better (0.45 vs 0.63), domestic/modern worse (1.27 vs 0.65) |
- Every primary bar fails. What got worse against GEN-1 (the committed `--facade-scale` output): on Fells the
  fallback (the family draw, 1.8-1.9 m on the benchmark and the market hall) brings the old rowhouse density back on
  every non-domestic building without evidence: benchmark openings 2.0-2.9x the reference (GEN-1 0.8-1.3x), pitch
  error -3.5 to -4.0 m (GEN-1 -1.2 to -1.7), market hall back to the old path; Fells civic openings 972 -> 1,600
  (old 2,538). In the renders (flat-colour software splats, `<data>/build/tmp/gen3/render_gen3/`, NOT the game) the
  north front now has one continuous rhythm across the pavilion joints (better than GEN-1's per-facet spacing),
  but 22 narrow bays per row where the photo shows 9; the wing reads as a long mill-like row of narrow windows.
  What got better or held: one grid per composition (spacing continuous across jogs, odd count, centred: the
  composition record of the north head shows 25 bays, 3 dropped at jogs); Rotterdam commercial density back to the
  old path (R2); the fold B prior beat both the old path and GEN-1 on 2625 (-0.02 m) and was worse than both on 2577 (-0.45 m).
- Fells has no non-domestic bay evidence (pool: 6 domestic rowhouse samples from `wall_layout`), so the prior could
  not fire there, as stated before scoring; in Rotterdam it fired on 4 buildings in fold B and none in fold A
  (pool 2 < 3). On the estimator level (S1, n 50) a same-stratum regional median does not beat the family draw.
- Invariants (LOCAL-MEASURED): domestic layouts identical with the mode (Fells 1,168/1,168 vs GEN-1; Rotterdam open-only
  337/337); `check --obstruction` exit 0, pass (0 hits of 6,488 candidates; 3 wheel lines 0 gaps 0 steps, max |dz|
  0.0213 m); `check --zip` exit 0; test_gen3 9 OK, fails on HEAD (3 setUpClass errors: the mode does not exist).
  Rotterdam demo35 without flags `diff -rq` empty; `--facade-scale` alone `diff -rq` empty against GEN-1's build.

## 7. Stop rule: explanation and proposal (no tuning, no further round)
Why it fails (DEDUCED from section 6 and DESIGN_GEN2.md 6):
1. Three rounds have now tried three automatic bay estimators for non-domestic walls: class x storey with a drawn k
   (GEN-1), a fitted k (GEN-2), a same-region same-class median with the family draw as fallback (GEN-3). None
   meets "not worse than the old path" on the Rotterdam held-out buildings, and none comes within 1 m on the
   benchmark. The best Rotterdam predictor stays the old family draw (0.17 m); the best Fells predictor stays GEN-1's
   k x storey (still -1.2 to -1.7 m). The two places want opposite fallbacks, and no input available at run time
   tells them apart.
2. The evidence that would tell them apart does not exist in the right stratum: Fells has 0 non-domestic bay facts,
   Rotterdam 5 (one a non-bay reading). Lidar wall returns (median 0.065 points/m2) cannot carry a window period.
3. The composition grid works as a mechanism (one rhythm across jogs, centred, odd), but its output is only as good
   as its module, and its symmetry is limited by the released outline (facets of unequal length) and by element
   admission at short facets.
Proposal to the user:
- A. Accept that no automatic bay estimator beats observed facts on the data we have, and put the effort into
  getting more observed facts for non-domestic walls: a window-column counter on registered street images (REG-1
  poses) or city textures, run per wall, with a blind photo check like FACT-1's (bar fixed before scoring). A
  regional prior only becomes testable with tens of non-domestic facts per place.
- B. Keep the composition grid (it is a geometry rule, not an estimator), but only behind the opt-in mode and with
  GEN-1's module as its target until A delivers facts; its remaining defects (unequal released facets, door refused
  on short facets) are small and stated.
- C. Do not merge the GEN-3 evidence order as written: on Fells its fallback is worse than committed GEN-1. If kept,
  the fallback should be a user decision between the family draw (better in Rotterdam) and GEN-1's module (better on
  the Fells benchmark), stated per place, not tuned.
- D. Score M7 on the benchmark only after massing (G6) and building parts exist (unchanged from GEN-2).


**STATUS: NOT MERGED.** Every pre-registered bar failed (see handoffs/GEN-3-final.md); the code was kept out of the tree. The facade code at HEAD is the GEN-1 state.
