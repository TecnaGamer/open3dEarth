# RESEARCH REPORT: what the Fells Point airborne lidar can honestly give

- Task: LIDAR-1 (parts A and B)   Author model: Claude Opus   Date: 2026-12-09
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION
- Data: one USGS 3DEP tile (project MD_4County_D24), cropped through the project PDAL path to the PLACE-3 box plus
  10 m: 4,129,334 points over 0.416 km2. Measurement code: `compiler/adapters/beamng/lidar_shapes.py` (part A),
  `tools/eval/lidar1_uses.py` (part B). Outputs and logs in the data root (`derived/lidar1_2026-12-08/`).
- Other data sources (imagery, photos, GIS layers, newer point clouds) and their terms: `DATA_SOURCES.md` and
  `LICENCES_BALTIMORE.md` in this folder (part C).

## 1. Executive summary

- The cloud is 9.9 points/m2 overall, 2.8 ground points/m2, captured on one day (2024-12-23, leaf-off, from GPS
  time: DEDUCED). Classes: unclassified 69 %, ground 28 %, water, noise; **no building class** (LOCAL-MEASURED).
- **Building shapes work well.** With a declared building-point rule (unclassified, last-or-only return, at least
  2 m above the ground surface) and plane-fitted roofs, 541 of 1,179 buildings pass every fixed gate. Their
  held-out roof error drops from 1.65 m to 0.23 m mean (median 1.46 to 0.17 m). 410 of them use sloped roof
  faces; 321 have a face of 10 degrees or more, 153 of 25 degrees or more (LOCAL-MEASURED, section 5).
- Chimney-sized objects get about 5-6 returns each (density 9.2 per m2 median on roofs): enough to **detect and
  count** roof objects and parapets, **not enough to model their shape** (ESTIMATE from density; section 5).
- Trees: a leaf-off multi-return crown detector is **not better** than the release's current trees against the
  city street-tree register (section 6.1). Heights agree only to about 2-3 m.
- Lamp posts: 43 of 47 mapped street lamps have lidar returns within 1.5 m; blind pole detection is useless
  (precision 0.3 %). Signals on mast arms: mostly missed. Wires: not detected (section 6.2).
- Water edge: the lidar quay top is about 0.7 m higher than the released bank wall top (section 6.3).
- Intensity separates sidewalks from carriageways on average, but 2.8 ground points/m2 cannot resolve markings.
  Parked cars show as holes in the ground returns (section 6.7).

## 2. Requirements and problem IDs

- Accurate building massing and roofs from public data where no 3D model exists (FELLS series, PLACE-2/3).
- Invariants kept: building shapes are opt-in (`--building-shapes`), gated per building, and every reader sees
  one closed shell (DESIGN.md section 17, DESIGN_LIDAR1.md L1-L5). No place constants in code.

## 3. Existing research and implementations

- DEMO-14/14b (this project): terrace shells from classified AHN points with gates G1-G8, A1-A2.
- Roofer (TU Delft, GPL-3.0; held locally under `envs/roofer`, evaluation only by policy, THIRD_PARTY.md) builds
  LoD2.2 roofs from building-classed points. Not run here: it needs class 6 points and its outputs are
  evaluation-only under the current policy. A comparison run would need relabelled LAS (`--bld-class`).
- No published accuracy figure for this tile was read; the 3DEP quality level of the project was not checked
  (insufficient evidence).

## 4. Candidate approaches (building shapes)

1. Flat terraces (DEMO-14b) on rule-selected points.
2. Plane-fitted roof faces (this task): region growing on 1 m cell medians, plane merges, ridge snapping,
   chosen per building only when better on the fit half.
3. Roofer LoD2.2 on relabelled points (not run; see 3).

## 5. Building shapes: measured results (part A)

Gates (unchanged values): G1 coverage >= 0.70; G3 held-out MAE at most half of released and at least 0.5 m better;
G4 P90 not worse; G5 closed; G6 footprint change < 0.05 m2; G7 no lane hit; G8 no invented height;
A1 no more wall planes than the same roof model without outline regularisation; A2 error not worse than that model.
(The first run compared plane shells with the flat staircase instead: 332 corrected; see DESIGN_LIDAR1.md.)
Scoring: fit on even-index points, score on odd-index points (held out). LOCAL-MEASURED unless marked.

| | buildings | MAE before (mean / median) | MAE after (mean / median) |
|---|---|---|---|
| corrected (all gates) | 541 | 1.65 / 1.46 m | 0.23 / 0.17 m |
| kept only because the gain is < 0.5 m (G3) | 379 | 0.39 / 0.35 m | 0.17 / 0.09 m |
| all scored | 1,143 | 1.16 / 0.97 m | |

- Corrected area: 67,434 of 156,858 m2 of footprint.
- Kept, by first failing gate (a building can fail several): G3 457, A1 107, G8 77, G1 36, G4 31, A2 14, G6 9, G5 1.
- 379 buildings fail only the absolute part of G3: their plane fit is better (0.35 -> 0.09 m median), but the
  released height was already within about 0.5 m. A relative-only G3 would admit them (not done: gate fixed).
- Datum checks: lidar ground minus released ground +0.002 m (192,464 samples); best horizontal shift (0, 0) with
  91.7 % of building points inside footprints.
- Roof details, measured only: 1,106 chimney/vent-sized clusters, 765 dormer/roof-unit-sized clusters and 162
  larger roof structures (points at least 0.6 m above the fitted roof, at least 4 points). Parapet rise found on
  at least half of the outline for 177 buildings (median rise about 0.4-0.5 m on the probed ones). These are
  candidate counts, not validated against photos.
- Building types (generic findings):
  - Large waterfront building on a pier: the plane shell fits (held-out MAE 3.78 -> 0.47 m, 19 faces; the
    released box is several metres too low over its tall part). **Refused by G6**: the closed shell changes the
    footprint by 0.113 m2 (0.003 % of 4,430 m2) because its released outline touches itself and is un-pinched by
    3 mm. An absolute G6 limit penalises large footprints.
  - Corner buildings: stepped masses resolve well as terraces (example: 4 levels, MAE 1.96 -> 0.24 m); low-pitch
    roofs on buildings whose released height was already close are kept by G3.
  - Main-street frontage along the water: 13 of 33 frontage buildings corrected (largest gain 3.09 -> 0.79 m).

### 5.1 In a level (o3e_fellspoint_lidar, local build)
- Built twice with identical flags (facades with OPEN facts only, granite kerbs, daylight, trees dropped), with
  and without `--building-shapes`. Both: references OK, 3 wheel lines with 0 gaps and 0 steps, lane obstruction
  check 0 hits (after: 5,995 candidates). LOCAL-MEASURED.
- Geometry reads more truthful at street level: gable ends and stepped masses appear where the release had boxes
  (flat-colour software renders, not the game).
- **Facades regress on corrected buildings** (A3-style count, 541 buildings): openings 17,717 -> 11,453 (x 0.65);
  openings per metre of wall 0.60 -> 0.32; 148 buildings lose more than half; storey counts change on 237.
  Cause (DEDUCED from facade.py): one storey grid per building fitted to the length-weighted median wall top, so
  lower rear wings and gable slopes pull the storey count down and upper walls go blank. Fix belongs in facade.py
  (per-wall storey fit, gable-end rule). Until then, shapes plus generated facades are a trade-off.

## 6. Other uses (part B): quick measurements on this data

### 6.1 Trees
- Rule: unclassified points 2.5 m or more above ground, outside footprints, 1 m cells with at least 30 % of points
  from multi-return pulses, connected crowns of at least 3 cells.
- Against the city street-tree register (evaluation only; register terms are owner-only), within its coverage:
  lidar crowns precision 0.23 / recall 0.33 at 3 m (0.34 / 0.49 at 5 m); the release's current trees 0.33 / 0.30
  at 3 m (0.46 / 0.41 at 5 m). LOCAL-MEASURED.
- Street zone only (within 6 m of a carriageway, where the register should be near complete), 3 m: lidar crowns
  0.40 / 0.33; a stricter crown rule (5 m tall, 8 m2 crown) 0.51 / 0.23; release trees 0.45 / 0.29.
- Precision is a lower bound (the register lists street trees only; yard trees are real but unlisted).
- Heights of 148 matched trees: lidar minus register median +1.95 m, MAE 2.84 m (register heights are field
  estimates in feet).
- Conclusion: leaf-off lidar at 10 pts/m2 does not separate trees from other clutter better than the current rule.
  Better data: leaf-on lidar, or the register itself if its terms are cleared.

### 6.2 Poles, lamps, signals, wires
- Known positions (OSM street lamps 47, bollards 20, signals 12; city signals 4): lamps 43 of 47 have at least one
  point 1-12 m above ground within 1.5 m (27 have 3 or more); bollards 12 of 20; signals 2 of 12 (OSM) and 0 of 4
  (city): signal heads hang on mast arms over the road, away from the mapped node.
- Blind detector (thin tall clusters): 5,535 candidates, precision 0.003, recall 0.17 against all known objects.
- Wires: 43,725 points 5-15 m over carriageways; isolated returns only, no linear runs found.
- Conclusion: useful to confirm or nudge mapped lamp positions; not a detector.

### 6.3 Water edge, bulkhead, piers
- Water class median +0.056 m (IQR 0.012 m), one tide state.
- Ground points next to water cells: median top +1.51 m (P10-P90 1.26-1.73 m): about 1.45 m above the water.
- Released bank wall top (P90 of its vertices): +0.83 m. **The release's quay edge is about 0.7 m too low** against
  the lidar (LOCAL-MEASURED; the bank wall follows the DEM ground field, `z_rule water_level_to_ground_field`).
- OSM piers: 12 of 14 have deck returns; deck medians 0.6-2.0 m, IQR 0.06-0.9 m (a large IQR means boats or
  railings mixed in). Against the release: the largest pier (7,527 m2) is released 0.88 m below the lidar deck;
  six small piers are released as water (1.3-2.1 m below the deck); one built-up pier agrees (-0.01 m).
  LOCAL-MEASURED. Pier decks need a release area class (FELLS-2 residual); lidar gives their heights.

### 6.4 Fences and walls
- Low linear runs (0.8-3 m): 134 runs, 1,199 m; 0 m of the 127 m of OSM barriers lie within 1.5 m of a run.
- Conclusion: not usable at this density (thin vertical objects return few points from above).

### 6.5 Steps and stoops
- 1,799 compact low clusters within 3 m of facades over 38 km of outline. No reference; includes parked cars,
  planters and bins. HYPOTHESIS that some are stoops; photos are needed.

### 6.6 Medians and cross-slope
- Cross-slope on car centrelines, 484 samples every 10 m: lidar median |slope| 0.73 %, release 0.66 %; the
  difference has median 0.24 and P90 0.74 percentage points. The released DEM drape already carries the
  cross-slope to well under 1 % (LOCAL-MEASURED); lidar adds little here.
- Raised medians: not measured separately (curbs and widths belong to KERB-1).

### 6.7 Parked vehicles and intensity
- 645 car-sized clusters on carriageways (0.4-2.6 m above ground). The ground class excludes them, so the DEM and
  release are not lifted by cars: released ground minus lidar ground at the 645 positions, median -0.011 m,
  max 0.225 m (LOCAL-MEASURED).
- Intensity (ground points, median, 16-bit units): car asphalt 12,602; sett 13,287 (narrower spread); concrete
  sidewalks 17,842; paving stones 15,938. Sidewalk vs carriageway is separable on average, not per point.
- Markings: at 0.25 m only 15.5 % of cells hold a ground point (37 % at 0.5 m); crossings are not visible in the
  raster. Parked cars appear as holes (no ground returns), a usable parking map (HYPOTHESIS).

## 7. Failure modes and limitations

- Cell medians at 1 m blur steep roofs near ridges and edges; residual held-out MAE 0.17 m median.
- The building-point rule keeps evergreen crowns and roof-top vegetation; leaf-off helps here.
- One capture date: buildings changed after 2024-12 are wrong; G2 needs a year input (none passed here).
- G6 refuses large buildings whose released outline touches itself (absolute 0.05 m2 limit).

## 8. Recommended experiments and acceptance criteria

- Relative G6 (for example 0.05 m2 or 1e-5 x area, whichever is larger) and a relative-only G3 for released
  LoD1 boxes: decide BEFORE re-running; expected effect measured here (1 and 379 buildings).
- Roofer on relabelled points as an independent check of the plane shells (evaluation only).

## 9. Recommendations supported by evidence

- Use the plane shells (opt-in) for Fells Point once facade.py fits storeys per wall; before that, choose per
  level between truer massing and fuller facades. Do not use lidar trees, fences or poles as detectors here.
- Raise the released quay edge (bank wall) from the lidar edge height; that needs a compiler change (owner: PLACE).

## 10. Unresolved questions

- 3DEP quality level and published accuracy of this project (not read).
- Whether a leaf-on 3DEP or state collection exists for this box (part C found none).

## 11. Primary-source references

- USGS 3DEP LPC tile `USGS_LPC_MD_4County_D24_18suj620490.laz`, rockyweb.usgs.gov (URL in the raw manifest),
  retrieved 2026-12-08 by PLACE-1; licence recorded there as U.S. public domain, credit U.S. Geological Survey.
- OpenStreetMap (ODbL 1.0), Overpass extract of 2026-12-08 (PLACE-3).
- City street-tree and traffic-signal layers: evaluation only, terms owner-only (`LICENCES_BALTIMORE.md`).
