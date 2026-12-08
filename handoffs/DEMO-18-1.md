# DEMO-18 checkpoint 1: design note, written before any tower result (designer+implementer, opus)

Goal: lidar-corrected shells for the three route towers that DEMO-14b left as released (02469, 02679, 02673).
This is a redesign after DEMO-14b's two repair rounds. Budget: one design attempt plus at most one fix round.

## What was read
- handoffs/DEMO-14b-1.md (acceptance, fixed), DEMO-14b-2.md, DEMO-14b-final.md (root cause).
- `lidar_shapes.py`, compiler/adapters/beamng/DESIGN.md section 17, compiler/tests/test_demo14.py.

## Facts gathered before designing (LOCAL-MEASURED)
Taken from per-building crops of the DEMO-14 cloud (`<data>/build/demo18/crops.npz`, same point parity as the full
cloud).

| Building | Footprint | Class-6 points | Density | Points between tiers |
|---|---|---|---|---|
| 02469 | 2 591 m2 | 38 552 | 14.9/m2 | 0 between 23 m and 98 m |
| 02679 | 1 528 m2 | 23 731 | 15.5/m2 | 18 between 26 m and 81 m |
| 02673 | 2 238 m2 | 49 406 | 22.1/m2 | 13 between 31 m and 71 m; 360 near 71-76 m (DEDUCED: probably a crane or a facade feature) |

- About 7-11 points per 1 m cell per holdout half.
- Aerial lidar has almost no wall returns here. A tower is therefore a clean height split: every point is either
  "high" or "low", with an empty band between.
- Largest gap between adjacent level heights:
  - towers: 79.9 m, 62.4 m and 161.4 m;
  - the 7 shipped buildings: 20.45 m at most (02349), the others 4.2-20.2 m.
- Footprint outline edges of at least 1 m: 5 at 02469, 23 at 02679, 24 at 02673. These are the A1 floor, because
  every outline edge is a wall.
  - DEDUCED: 02679 has only 5 planes of A1 room (limit 1.5 x 16 + 4 = 28) for its tower, the podium steps and
    rooftop levels, so it is at risk on A1 whatever the tower walls do.

## Root invariants
- I-a. Where two adjacent levels differ by a large dz, the wall must lie where the point heights switch, to well
  under one cell. A wall misplaced by d along a length L costs about dz x d x L in plan-integrated error.
  - DEDUCED: at 02469 (dz 82 m, about 200 m of tower walls, 2 149 scoring cells), d = 0.1 m costs about
    +0.75 m MAE. The A2 budget against the staircase is 0.15 m.
  - So tower walls need about 1-3 cm of systematic accuracy. A 1 m cell median cannot give that; the roughly 600
    points along each wall can.
- I-b. A tower wall has its own direction. DEMO-14b snapped every ring to ONE direction family (mod 90 deg), which
  cannot represent the non-orthogonal towers (02679's roughly 6-sided tower, 02469's angled tower sides).
- I-c. Unchanged: exact coverage of the released footprint by levels; a closed 2-manifold shell; per-building gates
  decide; a failing building stays as released.

## Alternatives compared
| | Mechanism | For | Against | Verdict |
|---|---|---|---|---|
| A | Point-classified tier walls. Split the level heights at gaps >= 5 m into tiers. Each tier region is a polygon whose edges are lines fitted to the HIGH/LOW point labels (tier split height). Per edge: its own angle (+-6 deg around the coarse edge) and an offset at the max-margin gap between high and low points. Levels inside a tier keep the DEMO-14b cell regularisation. | Uses every point (about 600 per wall), not about 7 per cell. Per-edge direction (I-b). No new data, no new dependency. | Needs a coarse polygon to start; no-data stretches leave the offset free (tie-break needed). | **chosen** |
| B | Finer raster for tower levels (0.25-0.5 m cells), then the DEMO-14b regulariser. | Reuses code. | About 2 points per 0.5 m cell per half, under min_pts 3, so nearest-fill dominates. Still one direction family. Still cell-quantised. | rejected |
| C | Primitive fit: minimum rotated rectangle or convex hull of each tower level's points. | Fewest planes. | Cannot represent concave or non-rectangular towers (02679). Outliers (cranes, 02673's 71 m points) move whole walls. | rejected |
| D | Optimise each line offset against the half-A 1 m cell medians (the scoring metric on the training half). | Directly targets A2. | Fits a quantised, noisy proxy (about 7 points per median), so the same blur as DEMO-14b. Close to fitting the metric. | rejected |

## Chosen mechanism (ONE rule; what it replaces)
**Scope.** Only for "tower" buildings, where the largest gap between adjacent cell-level heights is
>= `tower_gap_m` = 40 m.
- No shipped building comes near this (20.45 m at most), so the 7 shipped shells cannot change. This will be
  verified by comparing meshes.
- Everything else uses the DEMO-14b path, byte for byte.

**Replaces.** For towers, it replaces DEMO-14b's cell-union boundary *between tiers*. Inside a tier, the DEMO-14b
regulariser is unchanged.

Steps, in the dominant-wall frame already used, on holdout half A only:
1. Levels from `segment_levels`, unchanged.
2. Splits are the midpoints of every gap >= `tier_gap_m` = 5 m between sorted level heights.
3. Tier regions are nested. R0 is the footprint. For each split s, in ascending order:
   - coarse = (union of the cells of levels >= s) intersected with R(k-1);
   - R(k) = `fit_region(coarse, points of half A inside R(k-1), s)`, intersected with R(k-1).
4. `fit_region` works on each ring of each coarse part of at least `min_level_m2`:
   - Douglas-Peucker simplify at 1.0 m.
   - Each edge >= `reg_min_edge_m` (1.5 m) gets a line fitted to the points in a strip: +-2 m across the edge, and
     along the edge excluding 0.75 m at each end.
   - The fit is a grid search over angle (+-6 deg in 0.25 deg steps around the coarse edge). For each angle the
     offset minimises the misclassification count (high points outside plus low points inside), at the midpoint
     of the optimal gap. Ties go to the gap nearest the coarse offset.
   - An edge with no low point beyond the optimum (flush with the parent boundary or the outline) is "open". It is
     pushed out 3 m, so that the parent clip makes it exactly flush.
   - Corners are line intersections. Near-parallel neighbours (< 10 deg, or an intersection more than 5 m from the
     junction) get a perpendicular connector, as in DEMO-14b.
   - Result: valid polygon, opened by `thin_m` (0.6 m, removes slivers), parts < `min_level_m2` dropped, snapped to
     the 1 mm grid.
5. Tier part P(k) = R(k) minus R(k+1).
   - Cells of other tiers lying inside P(k) are relabelled to the tier level nearest in height.
   - The DEMO-14b level construction (regularise, overlay reassign, thin cleanup, coverage simplify) runs with P(k)
     as its "footprint", so tier boundaries are kept exactly.
6. The concatenated level polygons go into the unchanged shell builder.
   - `terrace_mesh` is split into `level_polys` and the shell part: a pure refactor, verified byte-identical.

**Parameters**, fixed now, before any tower result: `tower_gap_m` 40, `tier_gap_m` 5, simplify 1.0 m, strip 2 m,
end trim 0.75 m, angle +-6 deg in 0.25 deg steps, open push 3 m. Existing thin_m, min_level_m2 and reg_min_edge_m are
reused. `P_STAIRCASE` has the tower path off (it stays the DEMO-14 staircase).

## Failure cases considered
- No-data stretch along a wall (02469's dark roof between the towers): the cost is flat there, so the tie-break
  keeps the coarse offset. Those cells are not scored either.
- Outlier high points outside the tower (crane, antenna): the misclassification count tolerates a few. Lines are
  per edge, not hulls.
- An edge too short or with fewer than 20 strip points keeps its coarse line.
- A fitted polygon that is invalid, empty, or changes the coarse area by more than 25 % for that ring: that coarse
  part is kept, a fail-safe to cell precision (recorded).
- A tier part with no level cells inside it gets the tier level nearest in height of its neighbours.
- Partial writes and crashes: unchanged. The producer writes one file, and its sha is written last.
- Determinism: no randomness. Ordering is by sorted heights, sorted parts and stable sorts (checked by
  test_deterministic).
- Shared vertices or pinches: the existing `_unpinch` path and G5.

## Acceptance (unchanged from DEMO-14b-1.md; NOT loosened)
- A1 (hand counts E: 02469 14, 02679 16, 02673 28), A2 against the same staircase fit, G1-G8, A3, A4, A5.
- Plus for DEMO-18:
  - the 7 shipped shells are identical (V and T arrays equal) when produced by the new code;
  - a build without `--building-shapes` is byte-identical to HEAD (`diff -rq`).
- Tests:
  - a synthetic non-orthogonal tower (a pentagon at 70 m on a 15 m podium), where DEMO-14b's one-family regulariser
    fails A1/A2 and the new path must pass;
  - a deliberately wrong fit (a shifted tier wall) must fail A2 (validation detects an invalid fixture).
