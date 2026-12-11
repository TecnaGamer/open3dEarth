# CV-4 pre-registration: registering the Maryland three-inch ortho to ground-level lidar/OSM features (no height lean)

Written and hashed BEFORE any ortho pixel is correlated with any ground feature. Owner decision 2026-12-10: "Register on ground features"
after CV-2 (3 rounds) and CV-3 (1 round, TEST median 0.841 m vs 0.5, mirrored control nearly as good as real). Roof-edge matching is NOT reused.
CV-2/CV-3 numbers stay on record. One round only: if a gate fails, STOP and report; no second repair round. Scripts: `<data>/build/tmp/cv4/`.
Heavy steps `flock -w 900 /tmp/o3e-heavy.lock nice -n 19`, OPENBLAS_NUM_THREADS=2, CPU only, numpy/PIL/shapely only (envs/py; no scipy).
Nothing fetched. No ortho or lidar image is viewed or cropped (statistics only). Labels per AGENTS.md.

## 0. Private exclusion
A block whose footprint plus 5 m margin touches the CV-2 private mask (`<data>/build/tmp/cv2/private_mask_utm.wkt`, 40 m buffer) is dropped
BEFORE any pixel is read. No statistic, count by location, crop or address for that area. No addresses in any repo file.

## 1. Data and rasters (all on one 0.125 m grid, origin (362310, 4349560), the ortho-lidar overlap, EPSG:26918 for ortho vs region 6347 for lidar/OSM:
the sub-0.2 m datum difference is absorbed in the fitted global shift, DEDUCED)
- Ortho: MD iMAP 2025 three-inch mosaic as CV-2 `common.py` (25 tiles, 0.08 m). Luminance Y = 0.299R+0.587G+0.114B, Gaussian blur sigma 0.35 m,
  bilinear resample to the 0.125 m grid. 6-inch product: `raw/mdimap_more_2026-12-09` holds only vendor metadata (no pixels), so not testable (DEDUCED from README).
- Lidar `derived/lidar1_2026-12-08/work/crop.npz`, class 2 returns only (density 3.4 pts/m2 in the overlap, LOCAL-MEASURED). Gaussian splat, sigma 0.35 m,
  coverage W = sum of kernel weights; a cell is valid when W >= 1.5. Intensity I = weighted mean; ground z = weighted mean.
- Pavement mask (fixed before any score): lidar-valid cell AND no class-1/5 return with height-above-local-ground >= 2 m within 4 m (HAG from the
  class-2 grid) AND ortho (blur 0.5 m, nominal position) not green (G - max(R,B) < 8) AND Y_blur >= 40 (no deep shadow).
- Feature F_A (paint/pavement texture): lidar intensity vs ortho luminance, both high-passed (minus normalised-convolution local mean, sigma 1.5 m).
- Feature F_B (kerb/gutter steps): lidar ground-z gradient magnitude (central differences on the splat, 0.125 m) vs ortho Y gradient magnitude, both
  high-passed the same way. Sub-0.25 m-wide features are unresolved at 3.4 pts/m2 (DEDUCED); the test measures what is resolved.
- Feature F_C (OSM road edges): OSM highway ways in `raw/osm_fellspoint_2026-12-08/overpass.json` (converted with `compiler.real.sources_no.LonLatToRegion(6347)`),
  carriageway classes primary/secondary/tertiary/residential/unclassified/service/tertiary_link, buffered by half width (width tag else primary 12, secondary 10,
  tertiary 8, residential/unclassified 7, service 4 m), boundary rasterised and blurred sigma 0.5 m (high-passed like the others) vs ortho Y gradient magnitude.
  Expected to be limited by OSM accuracy; it is a candidate, not an assumption.
- Manhole / flat-pavement texture (item c): subsumed by F_A on the flat-pavement mask; individual manholes are unresolvable at this point density (DEDUCED); no separate test.
- Mask: the correlation uses the pavement mask only (weights w in {0,1}).

## 2. Estimator (one rule for all features)
Units: 40 m x 40 m blocks on the grid anchored at the ortho origin. A block is used when it has >= 3000 mask cells (of 25 600) and passes section 0.
Per block: masked normalised cross-correlation of lidar-side feature a(x) with ortho-side feature b(x+s) for s on the 0.125 m lattice within +-4.0 m,
exact via FFT (numerator sum w*a*b_s; denominator sqrt(sum w*a^2 * sum w*b_s^2)). Convention: ortho position of a true point p is p + s.
Block peak: lattice maximum (first in row-major order), refined by separable 3-point parabola; per-block surface kept.
Global fit: sum of the block surfaces (equal weights) over the blocks of a half, peak refined the same way; a peak on the +-4 m boundary = fit failed (G0).
Optional warp: model W1 = affine map of position -> shift fitted by least squares to the block peak vectors of the half (blocks' peaks restricted to +-1.0 m of the
shift model W0); W1 is chosen over W0 only if DEV leave-one-block-out median residual improves by >= 0.05 m. W0 = global shift.
Held-out residual of a block: block peak searched within +-1.0 m (8 lattice steps) of the model shift at the block centre; residual = |peak - model|; "at edge" = peak
index on the +-1.0 m boundary. Blocks with weak peaks are NOT removed.

## 3. Split, selection, scoring
DEV/TEST parity = (floor((x-X0)/40) + floor((y-Y0)/40)) mod 2 of the block (X0,Y0 = 362310, 4349560); DEV even, TEST odd.
Feature and model choice use DEV only: for each feature the DEV leave-one-block-out median residual (refit on the other DEV blocks, residual of the left-out block).
Chosen feature = lowest DEV LOO median. TEST is scored ONCE, for the chosen feature (and chosen W0/W1) with the model fitted on all DEV blocks.
The two unchosen features are scored on TEST only AFTER the primary result is written, labelled information, not a second chance.
Also reported: swap (fit TEST, score DEV), fitted shift and its difference between halves (stability), residual distribution, whether W1 is needed.

## 4. Bars (all on TEST for the chosen feature; every one must hold; a miss stops the task)
G0: the DEV and TEST global fits are not at the +-4 m boundary.   G1: N_test >= 10 used blocks (and N_dev >= 10).
G2: median held-out residual <= 0.25 m.   G3: p90 <= 0.50 m.   G4: fraction of residuals at the +-1.0 m search edge <= 0.10.
G5 negative controls (same pipeline, ortho changed, scored with the REAL model shift): mirrored left-right; rotated 180 deg; rolled by 5.04 m (63 px) east.
Each must give TEST median residual >= 3 x max(real median, 0.05 m) (not as good), i.e. degradation >= 3x. A control that fails to degrade declares the gate non-discriminating.
G6 injected-shift fixtures (pipeline fully rerun on the rolled source mosaic): (+0.80, -0.64) m and (-1.52, +2.00) m; the DEV global fit must move by the injected vector within 0.15 m each.
G7 stability: |fit(DEV) - fit(TEST)| <= 0.25 m (Euclidean).   G8 determinism: two runs give byte-equal canonical JSON (values rounded to 0.001).
Part B (Rotterdam PDOK 8 cm independent replicate): only if G0..G8 all pass for Fells; with its own fresh DEV/TEST split and the same bars; a B miss is reported as
"does not generalise yet" without voiding A. If B cannot be done light, it is not claimed.
Bars are not weakened. If the gate passes: registration artefact with the fitted shift (and warp coefficients if W1) pinned by sha256 and a downstream spec only; no fact extraction.
