# DEMO-18 final: point-placed tower walls (designer+implementer, opus)

## Result
**No tower passes the fixed DEMO-14b acceptance.** 02469, 02679 and 02673 stay as released.
- As the task rules say, no new shapes file, no demo18 build and no renders were made. demo17 stays the current
  build.
- Acceptance was not changed or loosened.
- Budget used: one design attempt and one fix round. The fix round had no effect and was reverted (see below).

Design note, written before any tower result: handoffs/DEMO-18-1.md. It compares 4 alternatives (A chosen; B finer
raster, C primitive or hull fit, D metric-fitted offsets rejected). Checkpoint: handoffs/DEMO-18-2.md.

## Mechanism (in the code, opt-in through the producer only)
`lidar_shapes.py`:
- `tier_splits`: a building is a tower when its largest gap between adjacent level heights is at least 40 m. Its
  tiers split at every gap of at least 5 m.
- `fit_region`, `_fit_ring`, `_fit_edge`:
  - each tier boundary starts from a Douglas-Peucker outline (1 m) of the cell union;
  - each edge then gets a line fitted to the HIGH/LOW labels of the half-A points: angle +-6 deg, offset with the
    fewest misclassified points, at the middle of the optimal gap;
  - an edge flush with the parent boundary is pushed out and clipped;
  - thin strips are reassigned by their points.
- `tower_levels`: the DEMO-14b level construction runs inside each tier part.
- `terrace_mesh` is split into `level_polys` plus the shell part (a pure refactor).
- `P_STAIRCASE` has the tower path off. VERSION is lidar-shapes@3. `rec["tower"]` records the splits and edge kinds.
- DESIGN.md section 17 has a new bullet.

## Evidence
Per-building crops of the DEMO-14 AHN5 cloud are in `<data>/build/demo18/crops.npz`, with the same point-index parity
(the holdout split) as the full cloud. Scripts are in the session scratchpad (`d18/`), not in the repo.

**The 7 shipped shells are unchanged** (LOCAL-MEASURED). With the new code, V (rounded as written) and T are
array-equal to `demo14b_shapes_2026-12-07/building_shapes.json` for 02349, 02353, 02477, 02479, 02551, 02584 and
02615. Their largest level gap is 20.45 m, so the tower path never triggers for them.

**Towers** (LOCAL-MEASURED). MAE is in metres on the B-half scoring cells. "Planes" is A1 (the regularised shell's
planes, with the allowed window in brackets).

| Tower (rank) | MAE: DEMO-14b / DEMO-18 / staircase (A2 limit) | A2 | Planes: DEMO-14b / DEMO-18 [window] | A1 | Other |
|---|---|---|---|---|---|
| 02469 (1) | 1.99 / 0.764 / 0.517 (0.667) | fail | 40 / 43 [7, 25] | fail | G1-G8 pass |
| 02679 (3) | 2.90 / 1.55 / 1.309 (1.571) | **pass** | 76 / 80 [8, 28] | fail | G1-G8 pass |
| 02673 (8) | 3.85 / 4.35 / 3.249 (3.899) | fail | 88 / 95 [14, 46] | fail | G6 0.0556 m2 (limit 0.05) |

**Synthetic check** (LOCAL-MEASURED, test_demo14): a non-orthogonal pentagon tower at 70 m on a 15 m podium.
- DEMO-14b's one-family regulariser makes it a 4-gon: outline error 55.9 m2, MAE 2.85 against a staircase 0.567,
  so A2 fails.
- DEMO-18 recovers it: outline error 1.47 m2, MAE 0.408; A1 and A2 pass.
- But it has 7 lines instead of 5: the coarse outline splits two sides.

## Why the towers still fail (root causes)
1. **A1 floor is above the window** (DEDUCED from LOCAL-MEASURED counts). Every footprint outline edge is a wall,
   and G6 fixes the footprint. A single-level shell on each tower's own footprint already has 8 planes (02469),
   24 (02679) and 26 (02673).
   - 02679: 24 outline planes plus the hand-described tower (about 6 sides) and 2 podium steps comes to more than
     28. No terrace shell on this footprint can meet A1. The hand count (E 16, "about 8 footprint edges") is below
     the footprint's own plane count.
   - 02469: 8-9 outline planes, plus about 6 non-flush tower walls, plus two lidar rooftop boxes (35 and 32 m2,
     4.4 m up, 4 planes each), plus a 20.8 m level (18.5 m2, at least 3 planes). That is at least about 26, against
     a limit of 25.
     - The hand count did not include the rooftop boxes.
     - Dropping real levels of at least 15 m2 would mean tuning `min_level_m2` after seeing results. Not done.
2. **The coarse outline fragments walls** (LOCAL-MEASURED). The 1 m Douglas-Peucker outline of the cell union has
   neighbouring edges 15-46 deg apart on one physical wall. This happens at no-data stretches and cell steps (02469:
   the right tower's left and bottom walls come out as 3-4 pieces).
   - The +-6 deg angle search cannot rejoin them. 8 of 23 edges were too short to fit at all.
   - This costs planes and keeps 02469's A2 above its limit. Wrong-side cells along the tower walls account for
     1 368 of the 1 642 m summed error.
3. **02673's crown is not a terrace** (LOCAL-MEASURED nadir diagnostic). It shows concentric height rings
   (181.8 / 190.85 / 205.9 m and in between): a stepped or sloped crown. Flat terraces misfit it (staircase MAE
   3.25), and the extra tiers make it worse (4.35).

## Fix round (the only one): tried, no effect, reverted
- Change: merge neighbouring fitted lines of one wall (directions within 6 deg, at most 0.5 m apart at the
  junction) and refit them jointly.
- Result: identical numbers for all three towers. No pair qualified, because the fragments differ by 15-46 deg
  (cause 2), not by small angles.
- The code was reverted to attempt 1, so the repo state matches the measured table.

## What would be needed (decisions for the coordinator or user; not done)
- **A1 for towers.** As fixed, the hand counts exclude the footprint's own planes (02679) and the rooftop levels
  (02469). Whether A1 should count planes beyond an outline-only shell is a criteria decision, not mine.
- **Coarse outline.** Detect boundary lines directly in the high/low point boundary (for example a deterministic
  line detection on the boundary points of each height cluster) instead of simplifying cell unions. This is a new
  design, beyond this task's budget.
- **02673.** A non-terrace (sloped or stepped) roof model for the crown.

## Other checks
- Tests: `test_demo14` has 25 tests, all passing (LOCAL-MEASURED). There are 4 new tests:
  - `tier_splits` triggers only for towers;
  - point-placed pentagon walls pass A1/A2 within 5 cm of mean wall error;
  - a fail-first record that the DEMO-14b one-family path fails A2 on the same tower;
  - an invalid fixture: walls pushed 0.6 m out are rejected by A2.
- No-flag byte identity (A5): DEDUCED, not rebuilt.
  - Only `lidar_shapes.py` producer internals changed. `apply`, `load_shapes` and `ShapedRelease` are untouched,
    and a no-flag build calls only `apply(rel, None)`, which returns the release.
  - No build was run because no tower passed.
  - Note: `facade.py` and `facade_tex.py` currently have uncommitted edits by another agent (DEMO-19, not mine).
    Any byte comparison now would include them.
- Shared PC: nice 19, at most 2 BLAS threads, `prlimit --as` 8 GB. Crops are about 0.4 GB of RAM. There were no
  builds, so the heavy lock was not needed.

## Files
- Code (uncommitted): `compiler/adapters/beamng/lidar_shapes.py`, `compiler/tests/test_demo14.py`,
  `compiler/adapters/beamng/DESIGN.md` (section 17 bullet).
  - Reverting all three restores DEMO-14b exactly; the shipped data is unaffected either way.
- Handoffs: `handoffs/DEMO-18-1.md` (design), `DEMO-18-2.md` (checkpoint), this file.
- Data (outside the repo): `<data>/build/demo18/`, holding `crops.npz`, `eval.pkl` and the `*_diag.png` nadir
  diagnostics. The diagnostics show wall segments numbered and wrong-side cells boxed.
