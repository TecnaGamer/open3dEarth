# CV-7 pre-registration: NAIP leaf-on cover statistics (NDVI + brightness), region level

Written and hashed BEFORE any NAIP-derived statistic is computed. Owner decision 2026-12-11 (USER_DIRECTIVE_2026-12-09_maps_sources.md item 11(d)): try NAIP leaf-on
imagery after CV-5 found the Maryland 3-inch ortho leaf-off and desaturated. Labels per AGENTS.md. Amendments are appended as `PREREG_AMEND<n>.md`, labelled and hashed;
failed bars stay on record. Scripts: `<data>/build/tmp/cv7/`. Heavy runs: `flock -w 900 /tmp/o3e-heavy.lock nice -n 19`, OPENBLAS_NUM_THREADS=2, CPU only, `envs/py` with `-I`.

## 0. Privacy
Same mask as CV-5: `<data>/build/tmp/cv2/private_mask_utm.wkt` (40 m buffer) plus 20 m (60 m total). Cells inside are invalid before any aggregation. No image of the Fells
area is viewed or cropped; statistics only. No addresses in repo files. Photos/imagery are measurement-only (no pixels in a build).

## 1. Data
- NAIP (PUBLISHED service metadata, LOCAL-MEASURED file): USGS The National Map `USGSNAIPImagery` ImageServer, catalogue item `m_3907644_sw_18_030_20230525`
  (acquisition 2023-05-25, 0.3 m, 4 band, USDA-FSA-APFO), exportImage window UTM 18N (EPSG:26918) 362310-362840 E, 4349100-4349860 N (the union of the NAT-1 extent and the
  WGS84 box -76.5963,39.2803,-76.5904,39.2848 and the Fells extent of `fellspoint_place3_ground8.json`; no finer or house-specific window). Folder
  `raw/naip_fellspoint_2026-12-11/` (tif 18 353 969 bytes, sha256 2019e1fb55ffcf4645fde436cee00f890b71610e692f53d9b898d5358ab2547f, retrieved 2026-12-11).
  Bands R,G,B,NIR (NAIP standard order; verified by gate B-N0, below). Native 0.3 m; exportImage with nearest neighbour at the native cell size, so no server resampling is DEDUCED.
- Only ONE acquisition is available in the primary mosaic for the area (2023-05-25; late May is leaf-on but early-leaf in Maryland: late-leafing species may still be thin,
  DEDUCED). Earlier acquisitions were not fetched.
- Truth (all local): lidar `derived/lidar1_2026-12-08/work/crop.npz` (classes 1,2,9; NO class 5/6, so canopy is height-derived: DEDUCED), covering x 362320-362840, y 4349090-4349860;
  OSM `raw/osm_fellspoint_2026-12-08` + `_north` (buildings, highways, footways, parking, via `compiler.real.sources_no.LonLatToRegion(6347)`), buffered exactly as CV-5 `prep_fells.py`.
  Lidar epoch vs NAIP epoch mismatch (lidar survey MD_4County_D24, DEDUCED earlier than 2023; leaf state at lidar acquisition unknown) is a stated limitation.
- Secondary information only (no bars): `raw/chmv2_fells/window_0320100330/chm_window.tif` (ETH-style canopy height window) if it covers blocks; WorldCover is NOT local (not tested).
- Rotterdam replicate: `raw/ortho_rotterdam` and `raw/pdok-luchtfoto-mark1` come from the PDOK RGB WMS (`luchtfotorgb`, manifest.json) = RGB only, no NIR. The NDVI method CANNOT be
  replicated locally; a CIR layer fetch is not covered by 11(d), so it is not fetched. Reported as NOT TESTABLE; what generalises is stated in the report only as HYPOTHESIS.

## 2. Common raster and blocks
0.6 m cells = exact 2x2 mean of native pixels (R,G,B,NIR as float, DN 0-255; pixels with all four bands 0 are no-data). Per cell: Y = 0.299R+0.587G+0.114B; NDVI = (NIR-R)/(NIR+R)
(NIR+R = 0 -> invalid); T = std of Y over the 3x3 cell neighbourhood (1.8 m). Truth is rasterised to the same 0.6 m cell centres (nearest 2 m lidar cell / polygon rasterisation).
Block = 50 m (owner request; CV-5 used 40 m; reason: NAIP geolocation is several m, DEDUCED), grid anchored at (362310, 4349100). A block is valid when >= 60 % of its cells have NAIP data,
are outside the private zone and (for truth classes) inside lidar coverage. DEV/TEST by checkerboard parity of (col+row) (DEV even, TEST odd). Thresholds chosen on DEV only; TEST is scored ONCE
(first TEST scoring is the run recorded in results_run1.json; a later change is an amendment and reported as such). 40 m block replicate reported informationally.

## 3. Cover rules (deterministic, non-learned)
Rule order per cell: water, vegetation (tree/grass), bare, else impervious.
- vegetation: NDVI >= nv and Y >= 25.  tree if (T >= tt or Y <= yt) else grass.   grid nv {0.10,0.15,0.20,0.25,0.30}, tt {2,4,6,8,12}, yt {40,60,80,100}.
- water: not vegetation, NIR <= nw and Y <= yw.   grid nw {20,30,40,60}, yw {50,70,90}.
- bare: not vegetation/water, 0.02 <= NDVI < nv, Y >= 90 (fixed, no tuning). No bare truth exists in Fells: bare is reported as a share but NOT claimed (cannot pass).
- impervious: the rest (bare excluded from it).
Selection on DEV per class by maximising (1 - median abs block share error); ties by grid order. Impervious uses the water+vegetation parameters already selected.
Truth per 0.6 m cell, priority water > tree > impervious > open: water = class-9 return or OSM water; tree = 2 m lidar cell with >= 3 class-1 returns at height above ground in [2.5, 40] m, outside
OSM buildings buffered 1.5 m (as CV-5); impervious = union(OSM buildings, carriageways at CV-5 half widths, sidewalks/footways 0.6 m, parking), a known LOWER BOUND (misses driveways, yards, boat yards);
open (residual) = rest, an UPPER bound for grass+bare. Truth bias is reported, not hidden.
Bars on TEST blocks (valid, truth coverage, N >= 12 else "not testable"):
- B-N0 band-order gate (before everything else, no DEV/TEST): median NDVI of lidar-tree cells (outside the 60 m zone) exceeds median NDVI of OSM-building cells by >= 0.15. Fail = STOP, report.
- B-C1 tree share: median |share error| <= 0.08, p90 <= 0.20, Pearson r >= 0.85, region-level |error| <= 0.03 (CV-5 bars unchanged).
- B-C2 water: >= 3 TEST blocks with truth water share > 0.05, median |error| <= 0.10 and region |error| <= 0.05, else "not testable".
- B-C3 impervious: median |error| <= 0.10, r >= 0.80 (CV-5 bars unchanged; lower-bound truth means a failure caused by bias alone is reported as such, the bar is not relaxed).
- B-C4 open share (grass + bare) vs residual truth: median |error| <= 0.10 and region |error| <= 0.05 (truth is an upper bound; pass means grass is at least not grossly wrong, a pass is labelled "bias-bounded").
- B-C5 tree-vs-grass: not separately testable (no grass truth: lidar open ground includes unmapped impervious); reported as information (pixel F1 of tree vs lidar tree, AUC of NDVI/Y/T/rule on DEV).
- B-C6 negative control: truth shares permuted across TEST blocks (seed 7): permuted median error >= 2 x real median for each passing class.
- B-C7 fixtures: synthetic cells (all neutral grey, NIR = R) give tree 0 and veg 0; synthetic NDVI 0.5 + noise T 8 gives tree >= 0.95; zero-band cells are no-data.
- B-C8 determinism: two runs byte-equal canonical JSON (values rounded to 0.001).
- B-C9 position tolerance: classification raster translated 3 m in 8 compass directions: TEST median error of each passing class increases by <= 0.03 (max over directions), and region share changes by <= 0.03.
A class passes only if every bar listed for it holds (B-N0 mandatory, B-C6..C9 apply to passing classes).
Colour tables (roof/pavement) are NOT re-tried: the owner asked for cover/colour region statistics; roof/pavement colour from NAIP at 0.3 m would be 10-30 pixels per building and
is out of scope; stated as not attempted.

## 4. Fact format if a class passes (spec, integer-only)
`{"schema":"o3e.cover_region.v1","source":{"id":"naip_2023-05-25_m_3907644_sw_18_030","sha256":<tif>},"rule":{"nv_milli":int,"tt":int,"yt":int,"nw":int,"yw":int,"cell_mm":600},
"blocks":[{"x_mm":int,"y_mm":int,"size_mm":50000,"tree_permille":int,"grass_permille":int,"imperv_permille":int,"water_permille":int,"bare_permille":int}],"region":{... same permille fields}}`;
permille floor with the remainder to the largest class so each row sums to 1000; JSON canonical (sorted keys, no spaces) and the file sha256 is pinned in a registry entry. Consumption is opt-in
(compiler reads the pinned file to tune region-level vegetation share priors; default output byte-identical). A hook is wired ONLY if a class passes and the hook is simple, in a new module, not in
`compiler/real/kerb_osm.py` or `scene_osm.py`.
