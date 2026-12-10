# NAT-1 checkpoint 1: E5 size estimates and E6 PRE-REGISTRATION (written before any tile data was fetched or scored)

Task NAT-1, role research + measurement. Date 2026-12-10. The sha256 of this file is stored in
`handoffs/NAT-1-1.sha256` before any held-out number exists. Nothing below may be edited after that; later changes go
into a new file named as an amendment, with the reason.

## Part 1. E5 (NAT-0): tile choice and size estimates (written BEFORE the fetch)

Tools found (LOCAL-MEASURED): PDAL 2.10.2 and GDAL 3.13.3 in the pixi env; numpy 2.5.5, rasterio, pyproj in the project
venv. scikit-learn, LightGBM and scipy are NOT installed and installs are not authorised: the GBM of R2 is a small own
numpy implementation (below).

Tiles (both chosen from WorldCover class maps plus a 200 m lidar coverage probe, not from any score):
- **Tile A, forest:** USGS 3DEP project OR_McKenzieRiver_1_2021 (western Cascades foothills, Oregon). Evergreen
  conifer forest (Douglas-fir type; HYPOTHESIS from the class map and region, species not checked), WorldCover 2021
  tree class about 77 % in the window, about 23 % grass, shrub and cleared land, no built-up class. Acquisition from
  GpsTime of the probe: about mid-2021 (LOCAL-MEASURED, adjusted GPS time 3.095e8 to 3.096e8 s; summer: DEDUCED, to be
  confirmed in the report), so the survey is leaf-on in time and conifers keep needles anyway. Density 13 to 26 pts per
  square metre after octree thinning (LOCAL-MEASURED on a 300 m probe). Window: 800 m square, UTM 10N (EPSG:26910),
  E 553700-554500, N 4884900-4885700.
- **Tile B, open land:** project NE_Northeast_1_2020 (northeast Nebraska, near the Missouri River bluffs; cropland,
  pasture and grass with tree belts and riparian trees). WorldCover tree class about 14-25 % in the area scan. About
  6 pts per square metre (LOCAL-MEASURED on a 300 m probe). Acquisition: adjusted GPS time 2.697e8 s, about spring 2020
  (DEDUCED): **leaf-off for deciduous trees**. No leaf-on survey was found in the 3DEP EPT list for this area. Window:
  1200 m square, UTM 14N (EPSG:26914), E 667200-668400, N 4734500-4735700.
- Not in or near Baltimore or Maryland; neither is near any private home area.
- Regions differ: Pacific Northwest versus Great Plains edge; different counties and states.

Size estimates (pre-flight, `ept_size.py`: HEAD Content-Length of every EPT node file PDAL will read; LOCAL-MEASURED
before fetching):
| Item | Estimate | Cap |
|---|---|---|
| Tile A EPT nodes, 237 nodes, depth 10 (about 1 m point spacing) | 88.1 MB, 12.7 M points in nodes | under 100 MB per tile set |
| Tile B EPT nodes, 248 nodes, depth 12 | 49.0 MB, 9.0 M points in nodes | under 100 MB |
| WorldCover v200 2021 windows (COG 1024 px blocks, DEFLATE, range reads) | under 3 MB for both | |
| ETH canopy height windows (3-degree COG on the ETH share, range reads) | under 6 MB for both | |
| NASADEM windows (OpenTopography public S3 GeoTIFF, range reads) | under 5 MB, worst case whole 1-degree file 17.7 MB each | |
| Probes already read (WorldCover 200 m probes, a few 100 m EPT probes) | under 2 MB | |
| Total | about 160 MB, worst case about 200 MB | 1 GB approved, 300 MB without coordinator approval |
Output of the fetch is written to new directories under raw/nat1/. Points outside the square are dropped on write.

Licences re-read on primary pages on 2026-12-10 (details and quotes in the report):
- ESA WorldCover: "The ESA WorldCover product is provided free of charge, without restriction of use." and CC BY 4.0
  (esa-worldcover.org/en/data-access, Zenodo 7254221 names CC BY 4.0). PUBLISHED.
- ETH canopy height: "Creative Commons Attribution 4.0 International" (research-collection.ethz.ch handle
  20.500.11850/609802). PUBLISHED.
- USGS 3DEP: "All 3DEP products are available free of charge and without use restrictions." (usgs.gov/3d-elevation-program);
  "USGS-authored or produced data and information are considered to be in the U.S. Public Domain." (usgs.gov
  copyrights-and-credits). The /legal page itself holds no terms text. PUBLISHED. The per-project `useconst` text of
  these two projects was not read (EPT has no metadata file): UNVERIFIED for these projects specifically; the Fells tile
  record `us.usgs.3dep@3` quotes a request to acknowledge the agency.
- NASADEM: the LP DAAC / Earthdata page returned HTTP 403: **primary NASA terms UNVERIFIED**. The mirror
  (OpenTopography terms) says "Data obtained from OpenTopography are free of all copyright restrictions", and asks for
  attribution of the dataset source and OpenTopography; its dataset page says "Use License: Not Provided". NASADEM is
  an experiment input only (slope feature); no product use.

## Part 2. E6 (NAT-1): PRE-REGISTRATION

### 2.1 Grids and truth (all numpy, deterministic)
- Lidar: points of classes other than noise (7 and 18); Z in metres. Work in the tile UTM CRS. Tile squares as above.
- 1 m raster per tile aligned to the tile origin. DSM = max Z of all kept points per cell. DTM = mean Z of class 2
  points per cell, holes filled by iterating the mean of valid 8-neighbours (50 passes max, then the tile minimum). If
  fewer than 95 % of 10 m cells contain a class 2 point, the tile fails gate G2 (then pick another window; no score has
  been seen at that time).
- CHM = max(DSM - DTM, 0); cells above 80 m are treated as noise and set to NaN.
- **Cover truth, per 10 m cell:** fraction of its 100 1 m cells with CHM >= 2.0 m.
- **p95 truth, per 30 m cell** (26 x 26 cells in A, 40 x 40 in B; edge remainder dropped): 95th percentile
  (numpy `linear` method) of CHM over its 1 m cells with CHM >= 2.0 m. Defined only if at least 45 of 900 cells
  (5 %) have CHM >= 2.0 m; otherwise the cell is excluded from the p95 metric for every arm.
- **Tree-top truth, per 50 m cell, expressed as tops per hectare:** CHM smoothed with a 3x3 box mean (NaN ignored);
  a top is a cell with smoothed value >= 5.0 m that is the maximum of its 5x5 window, ties broken in favour of the
  smallest (row, col). Count per 50 m cell times 4 gives tops per hectare.
- Gates: G1 at least 90 % of 10 m cells hold at least 100 points; G2 above; G3 registration check, reported only, no
  shift is ever applied: correlation of ETH height with the lidar CHM mean per 30 m cell for shifts of -30..+30 m in
  10 m steps.
- Inputs warped to the tile UTM grid (gdalwarp, nearest neighbour, 10 m for WorldCover and ETH; bilinear to 30 m for
  NASADEM), grid origin at the tile origin. WorldCover v200 (2021). ETH 2020 version 1. Both at native 10 m, so each
  10 m UTM cell takes the value of the source pixel containing its centre.

### 2.2 Arms (fixed now; no value below is tuned on tile B or tile A)
WorldCover classes: 10 tree, 20 shrub, 30 grass, 40 crop, 50 built, 60 bare, 70 snow, 80 water, 90 wetland, 95 mangrove,
100 moss. **R0 constant table (INVENTED defaults, written before any data; same table for all tiles):**
| class | cover | p95 height m | tops per ha |
|---|---|---|---|
| 10 | 0.80 | 25 | 200 |
| 20 | 0.30 | 3 | 20 |
| 30 | 0.02 | 2 | 0 |
| 40 | 0.01 | 2 | 0 |
| 50 | 0.10 | 8 | 10 |
| 60, 70, 80, 100 | 0.00 | 0 | 0 |
| 90 | 0.20 | 8 | 40 |
| 95 | 0.80 | 15 | 200 |
R0 prediction for a cell of any scale = area-weighted mean of the table values of the 10 m pixels inside it (p95: the
maximum of the table p95 over classes present with at least 10 % of the cell, else the area-weighted mean).
**R1** = R0 plus the ETH height h of each 10 m pixel:
- cover per 10 m cell: 0.80 if h >= 3 m, else min(R0 cover of the class, 0.05); at larger scales, the mean of the 10 m
  values;
- p95 per 30 m cell: the 95th percentile (linear) of h over the 9 pixels with h >= 3 m; 0 if none;
- tops per ha: 250 x (fraction of 10 m pixels in the cell with h >= 3 m) (250 = R0 tree tops divided by R0 tree cover).
**R2** = own gradient-boosted regression trees, trained on all cells of tile A, evaluated on all cells of tile B:
- One model per target scale (10 m cover, 30 m p95, 50 m tops). p95 trained only on cells where truth is defined.
- Features, all quantised to integers: WorldCover class fractions in permille for classes 10, 20, 30, 40, 50, 60, 80, 90;
  ETH mean (dm), ETH max (dm), fraction of ETH pixels >= 3 m (permille); slope of NASADEM (0.1 degree; dropped for
  all models if NASADEM cannot be read). For the 10 m cell model, "cell" features use the pixel itself and a 3x3
  neighbourhood mean of ETH (dm) and of tree-class (permille).
- Learner: squared loss; depth 3; 100 rounds; learning rate 0.1; at least 20 samples per leaf; candidate thresholds =
  the training values at ranks floor(k (n-1) / 32), k = 1..31; ties by lowest feature index then lowest threshold;
  initial value = mean target; no sub-sampling, no randomness; single thread; float64 training. The model is then
  exported as an integer table (thresholds integer; leaf values rounded half-even to integer units of permille for
  cover, cm for height, 0.1 tops per ha for density). Predictions are the integer sum, clipped to the valid range.
- The scored R2 output is that integer prediction.
Supplementary arms, reported but NOT part of the adoption rule (labelled post-hoc where they were added after seeing
tile A only): **R0f** = class means fitted on tile A applied to tile B (separates "fitted constants" from "model");
**S1** R2 trained on B and tested on A; **S2** R2 with 4x4 spatial block cross-validation inside each tile.

### 2.3 Metrics and bars (tile B primary; tile A reported with S1)
Metric M1 cover MAE on 10 m cells; bar <= 0.15. M2 p95 height MAE on defined 30 m cells; bar <= 3 m. M3 density: relative
error of the tile mean tops per ha, |mean_pred - mean_true| / mean_true; bar <= 0.30 ("within +-30 %"). Also reported:
share of 50 m cells with |pred - true| <= 30 % of true; bias; RMSE; a distribution check S3: two-sample
Kolmogorov-Smirnov distance between predicted and true cell cover (owner target is statistical correctness, not cell
accuracy).
**Adoption rule:** R2 is adopted only if on tile B it has a strictly lower value than both R0 and R1 on at least 2 of the
3 metrics M1, M2, M3. Failing any bar is reported as a failure of that arm regardless of ranking. The bars are not
changed after seeing results.

### 2.4 Determinism check
The whole chain (decode points, CHM truth, features, model training, integer table, predictions, metrics) is run twice
as separate processes, single thread, with outputs written in canonical form (sorted keys, integer-quantised: CHM in mm
for rasters, metrics rounded to 6 decimals). Required: sha256 of every output file byte-equal. Also run once under a
different `OPENBLAS_NUM_THREADS`. A mismatch is reported as a failure.

### 2.5 Known caveats registered in advance (do not change the bars)
- Tile B is leaf-off deciduous (spring 2020): cover and tops of deciduous trees are measured from bare branches; lidar
  penetration lowers CHM and cover in leaf-off crowns. Tile A is leaf-on (summer 2021) conifer.
- Different years: lidar 2020 and 2021, WorldCover 2021, ETH 2020. ETH and WorldCover are about 8-10 m geolocation
  accuracy at best; no shift applied.
- Forest-to-open-land transfer is deliberately harsh (R2 sees one tile of one biome).
- A tile of 64 (A) or 144 (B) 1 ha-scale cells gives a noisy density statistic.
- Own GBM, not LightGBM or XGBoost: the libraries are not installed and installs are not authorised.
