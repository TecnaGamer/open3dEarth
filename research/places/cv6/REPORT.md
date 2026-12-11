# CV-6 REPORT: hand control points, MD 3-inch ortho vs compiled geometry (2026-12-11)

Prereg: PREREG.md (original sha256 389b20b813c9e11068903848f261e9d760335de96c491e2a0f18810a986d9c92, amendments A1-A4 appended before any ortho reading). Points: points.json sha256 3dcaf155659a6bed4c854b977b41ffde4b051044147a6071d97d9f35d8aec5ee. Readings: readings_R1.json, readings_R2_stage1.json, readings_R2.json. Scripts: <data>/build/tmp/cv6/{common,cand,points,render,analyse,final}.py. Labels: LOCAL-MEASURED unless stated.

## What was measured
21 points (bar >= 20), spread over all 3x3 cells that have ortho coverage and are outside the private zone (x -217..236 m, y -228..354 m local; min spacing >= 25 m). Geometry G = exact vertex of a compiled-input OSM building footprint (convex ~90 degree corner), UTM, no render reading. Ortho position = a reader's position of the same roof-outline corner on a 12.5 px/m crop with metric grid (two stages: 32 m crop, then 10 m crop). R1 = me (Claude); R2 = Codex CLI (blind, public crops + written definitions only, no G, ring jittered +-2 m so it cannot anchor on G). Offset v = ortho minus geometry (east, north).

## Results (n = 21, mean of both readers)
- Reader agreement: median 0.08 m, mean 0.095, p90 0.18, max 0.33 (P14). Bar (median <= 0.15, p90 <= 0.30): MET. No point disputed (> 0.5 m). R1-R2 mean difference (0.03, 0.00) m.
- Offset |v|: median 0.277 m, mean 0.362, p90 0.752, max 1.457, RMS 0.486. 57 % <= 0.3 m, 81 % <= 0.5 m.
- Mean offset vector E -0.000, N -0.010 m (bootstrap 95 % CI E -0.18..+0.15, N -0.14..+0.11); median vector E +0.064, N +0.006 (CI E -0.06..+0.11, N -0.11..+0.13). std E 0.40, N 0.30. R1-only and R2-only give the same (mean vectors within 0.03 m; medians 0.27 / 0.24).
- So there is NO global shift: it is zero within about +-0.15 m. Pinned for the record only (not applied anywhere): the median vector E +0.064 N +0.006 m is not significant; points.json sha256 3dcaf155659a6bed4c854b977b41ffde4b051044147a6071d97d9f35d8aec5ee.
- Spatial structure: leave-one-out (LOO) residual median / p90: M0 no shift 0.277 / 0.752; M1 constant shift 0.267 / 0.796; M2 similarity 0.286 / 0.784; M3 affine 0.311 / 0.785. The affine drift is tiny (dN/dx -0.07 m per 100 m, others <= 0.03) and does not improve LOO (worse). No smooth drift; no radial/lean pattern (correlations of v with position |r| <= 0.31). The offsets are random scatter around zero.
- Largest offsets: P12 1.46 m (E, corner at a rounded kerb return with a stepped roof: shadowed, ambiguous corner, both readers medium confidence), P08 0.91 (stepped-roof notch, declared ambiguous before reading), P13 0.75 (parapet vs footprint edge), P11 0.55, P20 0.47. EXPLORATORY (post hoc, not a prereg bar): without the 3 largest, median 0.24, p90 0.41.

## Prereg verdict
- SHIFT-SOLVABLE: M1 LOO median 0.267 <= 0.30 met, p90 0.796 <= 0.50 NOT met -> not met.
- WARP-SOLVABLE: not met (M3 worse than M1).
- Therefore: GEOMETRY-OR-ORTHO SCATTER branch. Plain reading: there is no shift or warp to remove (mean 0, a shift would not help); the ortho and the footprints agree to a median 0.28 m with a heavy tail (about 20 % of points 0.5-1.5 m). A single shift/warp cannot bring the residual under 0.3 m at p90; at median level it is already there without any correction.

## Comparison with the failed automatic results
- CV-3 TEST median 0.84 m and CV-4 per-block peaks scattered +-4 m are NOT reproduced by the hand points (median 0.28 m, max 1.46 m, mean offset 0). DEDUCED: the automatic misfit came from the lidar-derived feature (3.4 pts/m2 class 2, paint/kerb unresolved) and the matcher, not from a real ortho-vs-OSM offset of that size.
- The hand test cannot say which of ortho or OSM carries the 0.3-0.7 m scatter; both are plausible and OSM footprints may well have been traced from aerial imagery of this kind (HYPOTHESIS), which would make agreement partly circular.

## Limits (honest)
1. Reference geometry is the OSM footprint vertex set, i.e. map xy; lidar is NOT tested. Lidar-to-ortho (the original CV-3/CV-4 question) is therefore only indirectly answered.
2. All 21 points are roof-outline corners of 2-4 storey buildings, none ground-level (PREREG A1; road polygons have no crisp ground vertices). Roof lean and OSM tracing at roof or wall are not separable; the absence of any radial pattern and mean ~0 argue against a big lean/trace bias, but a common bias of a few 0.1 m is not excluded.
3. Reader agreement measures repeatability, not accuracy: both read the same rendered crops and the same corner definition, and R2 agreed with me within 0.1 m on most points. R1 saw the first four R2 stage-1 lines (P04-P07) by accident before logging R1 (tail of a log); those 4 points are not independent for R1 (their agreements 0.09, 0.05, 0.03, 0.03 m). Excluding them changes nothing material in the agreement bar (median stays < 0.1 m) but I label it. R1 also saw G as a cross during selection (A1).
4. n = 21: a global shift larger than about 0.2 m would have been detected (CI half-width about 0.15); a smaller shift would not.
5. Public-text scan of the repo files passed; no private-zone data used (60 m blanked margin).

## Owner decisions
D1: accept that the ortho and the OSM geometry agree (mean shift 0, median 0.28 m) and drop the "ortho misregistration" hypothesis as the cause of CV-3/CV-4; further registration work is not needed for map xy.
D2: if the question is still lidar-vs-ortho, a hand set on ground points seen in lidar intensity/DSM (needs a lidar render I did not use) would be the next experiment; otherwise skip.
D3: use ortho facts at region level only (R3 from CV-4) with an error allowance of about 0.3 m median / 0.75 m p90 / 1.5 m max against map xy.
