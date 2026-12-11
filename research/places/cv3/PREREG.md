# CV-3 pre-registration (STEP 1: alignment of aerial orthophoto to lidar/BGT geometry). Written and hashed BEFORE the new method was run on any data.

Context: CV-2 gates failed (building-edge median 1.81 m, 13/34 at the +-2 m search edge; ground-kerb gate inconclusive). Reading of those
results (HYPOTHESIS, labelled): the MD three-inch product is probably not a true ortho, so roof edges lean radially by about 0.12 m per metre of
height at 150 m from the frame nadir; per-component whole-edge shifts therefore scatter by +-2 m and look like failed registration. This round
changes the MEASUREMENT MODEL (lean-aware, fit over all components), not the bar. The CV-2 numbers stay on record; the 34 CV-2 components were
already seen, so this is not a blind re-test on fresh data; the DEV/TEST split below is the protection. Scripts: `<data>/build/tmp/cv3/`.
Heavy steps: `flock -w 900 /tmp/o3e-heavy.lock nice -n 19`, OPENBLAS_NUM_THREADS=2, CPU only. Nothing is fetched. Nothing leaves the machine.

## 0. Private exclusion
Same mask as CV-2 (`<data>/build/tmp/cv2/private_mask_utm.wkt`, 40 m buffer): a component touching it is dropped BEFORE any pixel is read. No crop,
view, count by location or statistic of that area. No addresses in any file.

## 1. Data, features, heights (PART A = Fells, PART B = Rotterdam)
- A: MD iMAP 2025 three-inch mosaic (25 tiles, 7500x7500 px, 0.08 m, EPSG:26918) and lidar crop as CV-2 `common.py`. Components = CV-2 rule L1
  (class 1, last-or-only return, HAG >= 2.0 m, 0.5 m grid cell >= 2 points, polygonise, area >= 100 m2, >= 3 m inside lidar crop and mosaic, clear of
  mask). Per edge sample (ring densified 0.25 m) roof height h = max over the 3x3 0.5 m cells around the sample of the max HAG of class-1
  last-return points (m, capped at 60). Samples with h < 2 m are dropped.
- B: PDOK 2025 orthoHR 8 cm mosaic (12500x12500, EPSG:28992, tiles in `raw/ortho_rotterdam/tiles`), BGT `pand.geojson` polygons
  (eind_registratie null, status bestaand, area >= 40 m2, >= 3 m inside the mosaic); h per polygon = 3D BAG `b3_h_dak_50p - b3_h_maaiveld`
  linked by BAG id (`bag_pnd` = CityObject id suffix); polygons without a link or with h < 2 m are dropped (counted).
  Note: BGT pand is a ground-level outline, so lean applies to the roof edge seen in the image (the model below).
- Image edge strength: Y = 0.299R+0.587G+0.114B, Gaussian blur, gradient magnitude by central differences, bilinear lookup.

## 2. Model (ONE rule; shift-only is the nested special case)
Image position of a true point p (metres, same CRS) at roof height h: p + s + h*(g + k*(p - c0)), with c0 = mosaic centre, s (2) = ground shift
(the quantity wanted), g (2) = lean per metre of height at c0, k (1) = lean gradient (nadir location and 1/flight height). Fit (deterministic):
objective = mean over fit components of (mean image edge strength over the component's edge samples at the displaced positions).
Stage 0 exhaustive grid at blur sigma 16 px: s in +-3 m step 1 m, g in +-0.2 step 0.1, k in +-0.0007 step 0.00035 (A); the same grid in B.
Then Hooke-Jeeves pattern search (initial steps s 0.25 m, g 0.02, k 0.0001, halve until s step < 0.01 m) at sigma 8, 4, 3 px in order. Ties: first
in row-major grid order. Model M0 = shift only (g = k = 0, same procedure). M1 = full. Both run; the model is chosen on DEV (below): M1 if its DEV
median held-out residual is lower than M0's by >= 0.10 m, else M0.

## 3. Split and held-out score
Spatial checkerboard: block parity = (floor((x-X0)/120) + floor((y-Y0)/120)) mod 2 at the component centroid (A: X0,Y0 = 362310, 4349560; B: block
size 100 m, X0,Y0 = 92300, 435400). DEV = even, TEST = odd. Model choice and any threshold use DEV only (fit on DEV, residual on DEV by 2-fold
inside DEV is NOT used; DEV choice = fit on DEV, score on TEST-blind is forbidden: DEV choice uses leave-one-component-out residual on DEV).
Primary result: fit on DEV, residual on TEST, scored once. Swap (fit TEST, score DEV) is reported as information.
Held-out residual per held-out component: edge samples displaced by the fitted model, then a local search of an extra shift in +-1.0 m step 0.08 m
at sigma 3 px, first max in row-major order; residual = that shift's Euclidean length. (An edge-ambiguous component scatters; it is not removed.)
Also reported: the uncorrected CV-2-style residual (zero model, search +-4 m), the M0 residual, the fitted s, g, k, and median residual vector.

## 4. Bars (TEST; all must hold; a miss stops step 2)
G1: N_test >= 10 components. G2: median residual <= 0.50 m. G3: p90 residual <= 1.00 m. G4: fraction of residuals at the +-1.0 m search edge <= 0.20.
G5 fixtures (full pipeline rerun on a modified image): F1 the mosaic is rolled by +10 px east and -8 px south (0.80 m, 0.64 m); the fitted s must
move by that vector within 0.15 m. F2 (invalid fixture) the mosaic is mirrored left-right; G2 must FAIL (median residual > 0.50 m), else the
gate is declared non-discriminating. G6 determinism: two runs give byte-equal canonical JSON (values rounded to 0.001).
Part B uses the same bars (N >= 10 per region). Part A failing stops everything (rule); Part B runs only if A passes, and a B miss is reported as
"does not generalise yet" without voiding A.
A bar missed is reported as missed; the bars are not weakened. A second repair round on the same finding stops and goes to the owner.
