# CAL-1 pre-registration (E1 heights, E2 streets). Written and hashed before any prediction-versus-truth number was computed.

Labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS. Bars follow research/places/ml1/REPORT.md section 8
(ESTIMATE thresholds) and research/places/osm1/REPORT.md task 3. Bars are never weakened after a miss.

## 0. Exposure declaration (what was seen before registration)
- Whole-Fells numbers seen in earlier reports, not on the splits below: osm1 3.4 (levels rule median -0.67 m, MAE 1.44 m, retail 8 vs 10.2 m,
  best constant storey 3.55 m; all 1,094 Fells footprints), ACC-1 (street width +0.18 m median, MAE 0.48 m against the EoP layer, 64 ways),
  directive item 8 (kerb median about 0.125 m). These are development exposure on the whole of Fells.
  Leave-region-out claims for Rotterdam and Bergen are unexposed. The Fells held-out split below is therefore only partly independent.
- Before this file was hashed I looked only at record counts (OSM buildings with levels/types, file schemas, raster extents), no heights.

## 1. Common design
- Split rule (fixed here): object representative point (building centroid; way midpoint of the kerb_obs station list) in the region's projected CRS
  (Fells EPSG:6347, Bergen EPSG:25833, Rotterdam EPSG:28992). Block = (floor(x/150), floor(y/150)). Held-out iff
  int(sha256("<region>:<bx>:<by>").hexdigest()[:8], 16) % 3 == 0, else dev. Region names: fells, rotterdam, bergen.
- Fits use dev records only. Fit code is one function, unchanged in every region. No per-place hand tuning.
- Output: canonical JSON (sorted keys, no floats: integer mm), values quantised, support counts, input sha256 manifest, no timestamps.
- Determinism: the fit is run twice (second run with PYTHONHASHSEED different and OPENBLAS_NUM_THREADS=1); facts bytes must be equal.
  A second CPU vendor is not available (stated limit; the fit is integer/median arithmetic, DEDUCED to be portable).
- Nothing is wired into a build. EoP is evaluation-only and never an input to any fit.

## 2. E1 heights
Data (all already held; AGENTS rule: nothing downloaded):
- Fells: OSM buildings of raw/osm_fellspoint_2026-12-08 inside the place3 box; truth = lidar rule (osm1 3.4): footprint inset 0.5 m;
  ground = minimum DEM value in a 1 m ring around the footprint; truth height = 70th percentile of (surface - ground) over inset-footprint
  cells with surface - ground >= 2.5 m; valid iff such cells cover >= 50 % of the inset-footprint cells. Surface = lidar_surface.tif (0.5 m max-z),
  DEM = dem_crop.tif (1 m), both 3DEP MD_4County_D24 (same flight: lidar and DEM are not independent for ground; the roof rule is).
- Bergen: OSM buildings of raw/osm/bergen_slice1; same rule with dom_1m.tif (surface) and dtm_1m.tif (ground).
- Rotterdam: OSM buildings of raw/osm/rotterdam_slice1 matched to BAG footprints (raw/bag/.../pand.geojson) by intersection-over-union >= 0.5
  (best match per OSM building, one-to-one, ties by smaller BAG id); truth = 3D BAG b3_h_dak_70p - b3_h_maaiveld (CC BY 4.0).
Eligible record: building not in {roof, bridge, no, ruins, construction}; no OSM `height` tag; footprint area >= 15 m2; truth present.
Rung: levels rung iff `building:levels` parses to an integer 1..12; else type rung (type = `building` value, "yes" included).
Current model (baseline) = the build ladder with the constants in the region's own params file: Fells fellspoint_place3_pier1.json,
Bergen bergen_slice1.json, Rotterdam (no OSM-height params in its file) = the Fells params. Levels: h = L x storey_height_mm + roof_allowance_mm;
type: default_heights_mm[type] else ["*"]. Second baseline column: Fells params in all regions.
Calibrated model (one variant, pre-registered):
- Levels rung: (s, a) = argmin of MAE over dev levels-rung records of fit regions, grid s in 2.50..4.50 step 0.05 m, a in -2.0..3.0 step 0.1 m,
  ties -> smaller s, then smaller a. Prediction h = s x L + a.
- Type rung: table[type] = median truth over dev type-rung records of the fit regions, rounded to 10 mm, only when that type has n >= 10; "*" = median
  over all dev type-rung records. A type with n < 10 uses "*".
Experiments:
- A (within Fells): fit on Fells dev blocks; score Fells held-out blocks.
- B (leave-region-out): for each region R, fit on the dev blocks of the other two regions; score every eligible record of R.
- C (pooled): fit on dev blocks of all three regions (the facts file); score held-out blocks of all regions; per-type bias.
Bars:
- B1: macro mean over the three regions of [MAE_current(R) - MAE_calibrated(R)] (fallback ladder, all eligible records of R, experiment B) >= 0.30 m.
  Per-region improvements are also reported; osm1's stricter reading (>= 0.30 m on Fells and on Rotterdam each) is reported as B1s and the overall
  E1 verdict says which reading is met. A miss under either reading is stated as a miss.
- B2: no region worse: MAE_calibrated(R) - MAE_current(R) <= 0.10 m for each R (experiment B).
- B3: bias: in experiment C, for each group with n >= 20 held-out records (type rung by type; levels rung by L), |median(pred - truth)| <= 0.20 m.
- B4: experiment A: Fells held-out improvement >= 0.30 m and no worse than +0.10 m (same form as B1/B2 on one region).
- B5: determinism: two fit runs give byte-equal facts.
Metrics are stated with n, median and p90 of |error| as well as MAE; bootstrap over blocks (2000 resamples, seed 20261210) for the CI of the B1 delta.

## 3. E2 streets (Fells only: kerb_obs is the only lidar kerb-edge product held; Rotterdam and Bergen have none)
Leave-region-out is therefore NOT possible for E2 and is reported as insufficient data, not as a pass.
Data: derived/fellspoint_2026-12-08/kerb1/kerb_obs.json (producer kerb-measure@1; 117 ways), OSM tags of those ways (raw/osm_fellspoint_2026-12-08),
EoP layer (EVALUATION-ONLY; scoring only).
Per-way truths (a way has a measured width/height iff it has >= 3 stations with both sides accepted): width = median over such stations of
e_left + e_right (metres, edge to edge across the centreline); kerb height = median over accepted sides of h. Dev/held-out by section 1 on the way's mid-station.
Targets and fits (dev ways only):
- kerb_default_mm = median per-way kerb height over dev ways, rounded to 5 mm. (Stations with h < 0.05 m or > 0.35 m are rejected by the producer: a selection bias, stated.)
- highway_widths_mm[class] = median per-way width over dev ways of the class (car classes), rounded to 50 mm, only if n_dev >= 4 for that class; else unchanged
  from the current ladder and flagged "no support".
- lane_width_mm = median over dev ways with an integer `lanes` tag, no `width` tag and no parking:* tags of width / lanes, rounded to 50 mm, only if n_dev >= 4; else unchanged.
- footway_default: no held measured source of footway width (lidar kerb edges measure carriageways only; EoP is eval-only; AERIAL-1 readings are words, 2 m strip against
  real 3.5-6 m, approximate). Reported as INSUFFICIENT, no fitted value. AERIAL-1 is used only to state whether the direction agrees.
Score on held-out ways (current ladder = `scene_osm.road_width` with the Fells params; calibrated = same function with the fitted params), ways without an OSM `width` tag only:
- Truth 1 (lidar): per-way measured width. Truth 2 (EoP, eval-only): per-station cross-section of the EoP polygons (subtypes RDPVD, RDINT, as ACC-1), +-15 m, the piece
  holding the centreline point; per-way median over stations, ways with >= 3 stations.
Bars:
- K1: |kerb_default_calibrated - held-out median per-way kerb height| <= 10 mm. (The current 150 mm is reported against the same median.)
- W1: width MAE improves by >= 0.15 m on held-out ways (current MAE - calibrated MAE), on Truth 1 and, separately, on Truth 2.
- W2: no class worse: for each class with >= 3 held-out ways, MAE_calibrated <= MAE_current (strict), on Truth 1 and on Truth 2.
- W3: determinism as B5.
The E2 verdict is MET only when K1, W1 and W2 hold on both truths; each is stated separately. A bar missed on one truth is reported as missed, with the held-out n.
