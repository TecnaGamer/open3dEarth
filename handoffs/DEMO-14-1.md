# DEMO-14 checkpoint 1: lidar-checked building shapes (implementer, opus)

## Done so far
- Read AGENTS.md, DECISIONS AA-AD, docs/DATA_AVAILABILITY.md, DESIGN.md sections 10 and 15, demo-11 report 5.4.
- Release buildings (LOCAL-MEASURED): 354 buildings; 77 have a convex hull within 60 m of the DEMO-9 lane.
  - LoD of the 77: 56 LoD2.2 from 3D BAG faces; 7 LoD1 extrusions; 13 LoD1 flat tops demoted by the compiler
    (6 near-vertical roof triangle, 5 needle roof triangle, 2 steep), 1 without a 3D BAG match.
  - Example: f-...2673 is drawn flat at 190.7 m (3D BAG h_dak_max 206.9 m).
  - Building collision is the visual shell (same triangle count). The shell is open at the base.
- Point cloud. The 3D BAG used AHN5 (2022/2023) for 310 of 342 3D BAG panden in the slice. The local AHN4 tiles
  are older (2020).
  - So AHN5 was downloaded (user-approved, < 3 GB): 37HN1_03 (254 MB) and 37HN1_08 (189 MB).
  - Location: `<data>/raw/ahn5-laz_demo14_2026-12-07/`, with MANIFEST.json and sha256.
  - Route RD bbox: x 92503-92757, y 435904-436279, so both tiles are needed.
- The georeference is the release's own coordinate record (`furniture.georef` pattern; `geodesy.Converter`). RD+NAP
  points become release-frame ENU exactly as the release did it.
- laspy + lazrs exist only in `<data>/envs/demo11`. They are used for the LAZ crop only; everything else runs in
  envs/py.

## Design (fixed before looking at results)
Module: `compiler/adapters/beamng/lidar_shapes.py`. It is a standalone producer plus a loader and wrapper for build.py.

Shape model: lidar terraces (LoD1.3-like).
- The footprint is kept exactly as released: the plan union of the building's up-facing triangles.
- Inside it, a 1 m cell grid holds the median building-class height per cell.
- 4-neighbour region growing (step 1.0 m) gives the levels. Levels under 15 m2 merge into the nearest-height
  neighbour; adjacent levels closer than 1.5 m merge.
- Polygons: coverage-simplified with the footprint boundary kept. One noding of all edges.
- Mesh: flat roofs (CDT per face), vertical walls on every noded edge between unequal sides (ladder-triangulated
  with every incident height, so there are no T-junctions), and a bottom cap at the released base. The result is a
  closed 2-manifold.

Honest fit: points are split into two halves by flight strip (point_source_id parity; index parity if there is one
strip). Half A fits; half B scores both the released shape and the fitted shape. The product is the A fit.

Error per building: MAE and P90 of |surface - B cell median| over interior cells (footprint shrunk 0.5 m), 1 m
cells with >= 3 B points.

Acceptance (all must hold, else the building stays as released, with the reason recorded):
- G1 coverage: >= 70 % of interior cells have B data.
- G2 not stale: when a construction year is known (optional input), it is <= the capture year.
- G3 material gain: MAE_after <= 0.5 * MAE_before and MAE_before - MAE_after >= 0.5 m.
- G4 no worse tail: P90_after <= P90_before.
- G5 mesh closed: every directed edge has exactly one reverse; no zero-area triangles; positive volume.
- G6 footprint unchanged: plan area of the symmetric difference < 0.05 m2.
- G7 lane clear: `check.route_obstruction` finds no corrected triangle in the lane envelope.
- G8 no invented height: top <= max building point in footprint + 0.5 m; every level >= base + 2.5 m.

Global fail-closed checks (abort the whole file):
- D1 vertical: |median(lidar ground - released ground)| <= 0.25 m.
- D2 horizontal: the shift maximising building points inside footprints is <= 0.5 m.

Measurement (all 77; also for kept ones):
- flat or wrong height: |median e| and P90;
- spikes: released roof more than 3 m above the lidar, by area;
- missing mass: lidar more than 3 m above the release;
- setbacks: lidar levels against released levels;
- overhang: building points 0-4 m outside the footprint, higher than ground + 3 m, not inside another footprint;
- protrusion: building points 0.3-2.5 m in front of walls between ground + 2.5 m and roof - 1 m.

Overhangs, arcades and protrusions are measured only. Aerial lidar has no underside, and arcades are occluded.

Visibility rank: a column raycaster from route samples every 10 m, eye 1.5 m, 0.5 deg azimuth columns. Released
wall edges, with horizon occlusion. Score = summed visible solid angle.

## Remaining steps
1. Crop the LAZ (demo11 env) to npz in RD.
2. Transform and measure (py env), with D1/D2.
3. Fit and gate.
4. Write the shapes JSON.
5. Render before/after.
6. Tests.
7. Final handoff with the integration diff.
