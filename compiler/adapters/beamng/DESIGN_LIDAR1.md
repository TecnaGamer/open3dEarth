# LIDAR-1 design note: lidar building shapes without a building class, with sloped roofs

Status: written before results (LIDAR-1, 2026-12-08). Extends `lidar_shapes.py` (DEMO-14/14b, DESIGN.md section 17).
Labels as in AGENTS.md.

## Problem
- DEMO-14 needs ASPRS class 6 (building) points and builds only flat terraces (LoD1.3-like).
- Many public clouds (USGS 3DEP projects, for example the Fells Point tile) have no building class: buildings are
  in class 1 (unclassified) together with trees, cars, poles and wires (LOCAL-MEASURED in PLACE-2).
- Many old buildings have pitched roofs (gables, sheds, dormers). A flat terrace on a gable puts the roof at one
  height: either the eaves are too high or the ridge is cut off.

## Root invariants
- L1 One meaning of "building point" per run, decided in ONE place (`Cloud.select_building`): either class 6
  (default, unchanged) or a declared rule: listed classes, last-or-only returns, at least `min_hag_m` above the
  lidar ground surface. The rule and its parameters are written into the output file.
- L2 Default output is byte-identical: `P` (the DEMO-14b parameters, written into every shapes file) is not
  changed; new parameters live in `P_PLANES`; without the new options every code path computes what it did.
- L3 One mesher for flat and sloped roofs (`terrace_mesh`): a level carries a plane z = a x + b y + c; a flat level
  is (0, 0, h), which evaluates to exactly h, so flat shells come out bit-identical. Walls between two levels follow
  both surfaces at each end vertex (trapezoids); an edge where the two surfaces cross is split at the crossing
  first, so no wall is a bow-tie. The shell stays closed (G5) by the same directed-edge rule.
- L4 Honest score unchanged: fit on even-index points, score on odd-index points (held out). Model choice (plane
  shell or flat terrace) uses only the fit half.
- L5 No place constants: nothing in code names a city, survey, CRS or coordinate.

## Mechanism
1. Building points (L1). Ground surface: 1 m cell median of ground-class points, nearest-cell fill. A point is a
   building point when its class is in `building_classes`, it is the last (or only) return when
   `last_return_only`, and its height above that surface is at least `min_hag_m`. Leaf-off trees mostly give
   several returns per pulse; their last returns fall to the ground or to a roof below, which are kept correctly.
2. Planes (`segment_planes`). 1 m cells on the footprint's dominant grid (as DEMO-14b). Per cell a local plane from
   the fit-half points of its 3 x 3 neighbourhood. Region growing from the most planar cells: a neighbour joins when
   the region plane predicts its median within `plane_tol_m` and (if it is planar) its normal is within
   `plane_deg`. Regions under `min_plane_m2` and unassigned cells go to the neighbour that predicts them best;
   neighbours with near-equal planes merge. Final planes: least squares with one 3-MAD trim. Slopes under
   `flat_deg` are set flat. A plane steeper than `max_slope_deg` is refused (merged away).
3. Mesh: the region labels and planes go through the DEMO-14b outline regularisation and `terrace_mesh` (L3).
4. Choice per building: the plane shell replaces the terrace shell only when its fit-half MAE is at least
   `choose_gain_m` lower. Then the unchanged gates G1-G8 (and A1/A2 against the staircase fit) decide whether the
   building is corrected at all.
5. Measured only, not built (density decides): parapet rise along the footprint edge, roof objects (chimneys,
   dormers, roof units) as clusters of building points above the fitted roof, with the point density per building.

## Parameters (`P_PLANES`, fixed before results; ESTIMATES)
- building_classes (1,), last_return_only true, min_hag_m 2.0, ground_cell_m 1.0
- plane_tol_m 0.25, plane_deg 15, min_plane_m2 6, merge_deg 6, merge_dz_m 0.25, flat_deg 2, max_slope_deg 60,
  planar_rms_m 0.15
- choose_gain_m 0.05
- roof objects: rise >= 0.6 m above the plane, at least 4 points, cluster radius 0.75 m
- parapet: points within 0.75 m of the outline, rise 0.3 to 2.0 m above the plane
- All G1-G8, A1/A2 values unchanged from DEMO-14/14b.

## Failure cases
- Trees over roofs (leaf-on clouds, or evergreens): first returns rejected; a dense evergreen still adds points.
  Measured by the held-out score; a tree-covered roof fails G3/G4 rather than being shaped by the tree.
- Too few points: G1 coverage (unchanged) refuses.
- Ridge not on the level boundary: small vertical step along the ridge (measured as wall planes; A1 guards).
- Crossing surfaces on an edge: split (L3). Collinear degenerate splits within 1 mm of an end are skipped.
- Stale cloud (building newer than capture): G2 when a year is known; otherwise held-out error shows it.
- Cloud in another frame: `to_frame` refuses (unchanged); datum checks D1/D2 refuse a shifted cloud.

## Changes after first results (recorded honestly; no gate value changed)
- Found by the synthetic gable test: a ridge half a cell off the level boundary left a sliver wall. Added
  `_snap_ridges` (boundary moved onto the planes' meeting line within `ridge_snap_m` 1.0 when the planes cross
  between the two levels) and per-vertex welding of surfaces within `seam_tol_m` 0.15.
- Found on Fells Point data: (1) the ground fill for heights above ground needed 11.8 GiB (nearest cell); now a
  ring-by-ring neighbour mean. (2) planes re-fitted after merges could exceed `max_slope_deg`; re-checked now.
  (3) a regularised plane level touching itself on the outline left a doubled wall column in 6 buildings; the
  unregularised outline is tried once. (4) A1/A2 compared a plane shell with the FLAT staircase: roof steps
  counted as ribs (463 rejections). A1/A2 now compare like with like (the same roof model without outline
  regularisation), which is what DEMO-14b's A1/A2 compare. The strict first run is kept for comparison
  (332 corrected vs 541).
- Known gap: facade.py fits one storey grid per building to the median wall top. On stepped or gabled shells this
  lowers the storey count and blanks upper walls (section "Hooks" in handoffs/LIDAR-1-final.md).

## Acceptance
- Rotterdam DEMO-14b shapes file reproduced byte-identical (sha256 4744a5d9...) with the new code.
- Synthetic tests: a gable roof without class 6 is rebuilt as two planes, closed, error < 0.1 m; a flat roof stays
  flat; a crossing-surface edge is split and the shell is closed; trees (multi-return points) are excluded.
- Fells Point: report counts and held-out error; facade build with `--building-shapes`, `check --obstruction`.
