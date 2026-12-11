# CV-6 PRE-REGISTRATION: hand control points, Maryland 3-inch ortho vs our compiled geometry (2026-12-11)

Written and hashed BEFORE any point was chosen or measured. Hash in PREREG.sha256 and handoffs/CV-6-1.md.
Amendments are appended below the line "AMENDMENTS" and labelled; the original text is never edited.

## Question
Is the offset ortho-minus-geometry solvable by one shift (or a smooth warp) with residual < 0.3 m, or is the scatter in our own geometry (OSM-derived xy; lidar heights)? Context: CV-3 TEST median 0.84 m; CV-4 per-block peaks scattered +-4 m; five automatic attempts failed. (Hand points are the owner-chosen alternative.)

## Frames
- Ortho: 5x5 tiles 1500 px = 120 m, gsd 0.08 m (12.5 px/m), EPSG:26918 (UTM18N), row 0 north, bbox = outer corners; plus windows A,B,C (north strip, same gsd) from windows.txt. Pixel (col,row) in tile with SW origin (x0,y0): E = x0 + col/12.5, N = y0 + 120 - row/12.5 (pixel-corner convention; (0,0) is the outer NW corner, a pixel centre is +0.5).
- Geometry: the compiler's inputs for level 23 (OSM way polygons for carriageways/walkways/footprints, as in build/tmp/ground6/ctx2.pkl used by the level 23 build), UTM18N; local x = E-362580, y = N-4349475. Geometry coordinates are taken from vertex arithmetic or exact line intersections of those polygons, never read off a render. Heights are not used (2D question).

## Point selection rules (made before looking)
1. Target 20-24 points; keep >= 20 after rejections. Spread: the area is divided into a 3 x 3 grid of the compiled bbox clipped to ortho coverage; >= 1 point per non-empty cell, no cell > 4 points, minimum spacing 25 m.
2. Ground-level, well defined in BOTH sources: a point is an intersection of two straight ground-level linear features visible in the ortho at ground level and also defined as a vertex/intersection of the geometry (e.g. kerb-line / building-base corner at a street corner, where a footprint edge meets the carriageway outline, outer corner of a low (1-storey or lower, or garage/shed) building whose roof lean is small, crosswalk stripe end if the geometry has a crossing node polygon).
3. Roof-edge points of buildings taller than ~2 storeys are NOT allowed (lean). Low buildings allowed only with the roof eave visible and flagged class "low-roof"; analysed separately.
4. Each point carries a written definition (what, where, relative to what) usable by a second reader without coordinates; and a feature class (kerb, building-base, building-low-roof, paint, other).
5. Private zone: the 40 m buffer around the owner's private home (list8.py PRIV polygon) is excluded; as a margin my own images blank a 60 m radius. No point, crop, statistic or text includes it.
6. Photos/ortho are measurement-only.

## Readers
- R1 (Claude, me): not blind to the ortho at selection time (needed to choose visible points). Measures the pixel position in the ortho by eye on crops with 1 px = 0.08 m, cross-checked by zoomed crop; records at 0.5 px.
- R2 (independent, non-Claude model via Codex or Gemini CLI): blind. Receives only public ortho crops (with the private zone excluded) and written point definitions plus an approximate pixel marker area (a circle of radius 2.5 m drawn around the expected location, NOT a cross at the answer, and NOT the geometry coordinates). Returns pixel position in the crop. No R1 answers, no geometry coordinates, no offsets given. If R2 CLI is unavailable, the study reports R1-only with the agreement test marked NOT RUN (no substitution by another Claude call).
- Geometry position G is deterministic; both readers are compared against the same G.

## Statistics (computed by one script, hash of script recorded)
- Reader agreement d_i = |R1_i - R2_i| (m). Bar: median <= 0.15 m, p90 <= 0.30 m. A point with d_i > 0.5 m is "disputed" and excluded from the primary fit, kept in a sensitivity run.
- Ortho position O_i = mean(R1_i, R2_i) for the primary analysis (also report R1-only and R2-only).
- Offset v_i = O_i - G_i (east, north) in metres. Report mean, median, p90 of |v|, per-axis std, MAD, scatter about the median vector.
- Models, compared by leave-one-out cross-validation (LOO) residual |v_i - model_{-i}(x_i)|: M0 zero shift; M1 constant shift (median vector); M2 shift + rotation/scale (similarity, 4 par); M3 affine (6 par); M4 (only if n >= 20) affine + quadratic is NOT fitted (overfit); instead report a spatial trend test: Spearman-free, simply LOO of M3.
- Decision bars:
  - SHIFT-SOLVABLE: M1 LOO median residual <= 0.30 m AND p90 <= 0.50 m AND the reader-agreement bar met.
  - WARP-SOLVABLE: M1 fails, M3 (or M2) LOO median <= 0.30 m AND p90 <= 0.50 m AND improvement over M1 LOO median >= 30 %.
  - GEOMETRY-OR-ORTHO SCATTER: neither bar met although reader agreement bar met. Then label by class: if the residual is class-dependent (road/kerb vs building) note it. This design cannot split ortho error from geometry error; no claim is made on which one it is except by class comparison and the independent-feature argument.
  - INCONCLUSIVE: reader agreement bar missed, or fewer than 20 usable points.
- Comparison with the failed automatic results: report CV-3 TEST median 0.84 m and CV-4 block scatter +-4 m next to the hand residuals; state whether the CV-3 value is consistent with the hand median shift.
- A shift, if found, is pinned (value + sha256 of points.json) and NOT applied anywhere.
- Nothing is weakened after seeing data; any change is a labelled amendment.

## Outputs
research/places/cv6/{PREREG.md,PREREG.sha256,points.json,REPORT.md}; handoffs/CV-6-final.md; scripts in <data>/build/tmp/cv6/.

AMENDMENTS (appended 2026-12-11, before any ortho position was measured by either reader; the original text above is unchanged and its hash 389b20b8...9c92 is recorded)

A1 (selection class). Candidate generation was done by script, not by hand: convex roughly 90 degree corners of the compiled OSM footprints (edges >= 5 m, no other footprint within 1.5 m, outside the 60 m private margin, crop fully non-black), 5 random picks per 3x3 cell (seed 6 and 11), then I discarded ambiguous ones by eye on 24 m crops. DURING SELECTION I SAW the geometry location as a red cross on those crops (so R1 is not blind to G at selection; selection only, see A3). Result: ALL points are footprint-corner points (class "roof-corner"); NO pure ground-level paint/kerb points were obtained (footprint corners are the only crisp vertices in the compiled geometry; the road polygons are buffered centreline shapes with no ground-defined vertices). Heights are unknown to me, so the "no tall roofs" rule 3 is enforced only by eye (rowhouse scale, 2-4 storey). This is a deviation from the owner's ground-level preference and is reported as a limitation: roof-lean error cannot be separated from true offset except via the spatial pattern (lean points away from the nadir point, so a lean signal would show as a radial pattern about the flight-line, a global shift would not).
Points that fall in the same ~9 m or in the pair 18 m apart were de-duplicated (min spacing 25 m enforced after A1).
A2 (reader protocol). Reader crops are centred on a deterministic random jitter (seed 20261211, up to +-2.0 m each axis) of G, with a ring of radius 3.0 m drawn at the jittered centre, NOT at G, so a ring cannot anchor a reader to G. Crops carry a labelled metric grid in crop-local coordinates (not UTM). Two-stage reading for both readers: stage 1 on a 32 m crop (3x upscale, grid 2 m), stage 2 on a 6 m crop (12x, grid 0.5 m) centred on the stage-1 estimate; the final answer is the stage-2 reading, in crop metres. R1 and R2 get the same crops and the same written definitions. R1 does not compute any offset until all R1 and R2 readings are logged to disk.
A3 (blindness bookkeeping). The R1 selection crops (with the red cross) are not used for measurement. R1 readings are logged in readings_R1.json before R2 results are opened; R2 results are logged in readings_R2.json without edits.
A4 (point count). 21 points after discarding 3 of 24 for spacing/ambiguity; spread cells: see REPORT. Bar for usable points (>= 20) unchanged.
