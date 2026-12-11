# GROUND-9: rounded kerb corners and a redesigned lowered-kerb ramp (opt-in)

Labels per AGENTS.md. Bars (pre-registered, hashed in BARS.sha256): BARS.md. Scripts: `<data>/build/tmp/ground9/` (copies in `tools/`).
Private zone (40 m around the priority building) is excluded from every image and count of results; no location is recorded here.

## 1. Diagnosis
### 1.1 Corners (LOCAL-MEASURED)
- Our corner: the carriageway is the union of per-way buffers (`scene_osm.build_roads`: `buffer(width/2, cap round)`, box-clipped). A
  junction of two buffers has an exactly sharp concave corner: the block (sidewalk) corner is the corner of a polygon union, radius 0.
  The raised walk, kerb wall and ramp all inherit it. Of 195 block corners (turn > 20 deg) in the region, 149 turn 80-100 deg (square); all have radius 0.
- Real corner (lidar class-2 returns, 0.3 m cells, kerb = largest 6-35 cm step along rays/profiles, `corners_lidar.py`): 189 corners
  outside the private zone; 125 yield >= 12 kerb points; the legs are straight enough (leg rms < 0.5 m, fitted corner within 5 m of
  ours, interior 70-110 deg) for a radius at 26 corners (17 at the strict setting). Two estimators:
  apex distance of the kerb curve from the intersection of the fitted legs, r = d / (1/sin(a/2) - 1); and a circle fit to the arc points.
  n = 26: apex 10/25/50/75/90 % = 1.8 / 2.1 / 3.7 / 4.9 / 5.8 m; circle 1.5 / 2.0 / 2.4 / 3.6 / 4.4 m. The two disagree by about 1 m in the median
  (the 0.3 m / 3x3 smoothing blurs the kerb; the apex estimator is biased up, the circle fit down: ESTIMATE +-1 m). Mean of both used (n = 26): mean 3.35 m, median 3.06 m (apex: mean 3.59 / median 3.72; circle: mean 3.11 / median 2.44), one outlier 8.4 m. (An earlier draft said median 2.8 m: wrong.) Strict set (n = 17) gives the same medians (3.4 / 2.6).
  Aerial 3-inch image (measurement only): by eye 3 of 4 corners at site A read about 2-2.5 m (ESTIMATE, shadows). Real corners here are tight
  (2-4 m), not wide arcs. Level 23: 0 m. Limits: 26 of 189 corners, side streets and alley mouths mostly unmeasurable (short legs, trees, parked-car noise).
### 1.2 Ramps (renders of level 23 at 4 sites, by eye; DEDUCED from the code)
1. Shape: a 2.0 x 2.1 m rectangle (`ramp_rects`) laid on the kerb line; its sides are vertical returned faces to the raised walk (`ret` walls), so
   the ramp looks like a rectangular notch cut into the walk, with no side flares and square corners; at a corner it sits on the sharp
   block corner and is not aligned with the crosswalk or the curve.
2. Slope: height lerps `o * min(1, d/1.8)`: 1:12 only when the kerb is 0.15 m; any other kerb height gives another slope (0.25 m -> 1:7).
3. Texture/material: same 'paved' material as the walk, no tactile band: the ramp is almost invisible from street level; flatness against lidar unmeasured (a 12 cm slope over 1.8 m is below the 0.3 m / 3-5 cm lidar resolution; width and flare of real ramps are NOT recoverable from this lidar).
4. Edge transitions: the abrupt vertical side returns (up to 0.15 m) are steps for a wheel passing the edge; the rectangle gives no lateral transition.
Real ramp width/flare/slope are taken from the accessibility standard (US ADA 2010 s406, PUBLISHED, recalled): running slope <= 1:12, flare <= 1:10, width >= 0.915 m. Local practice (width of real ramps here) is NOT measured: ESTIMATE 1.5 m.

## 2. Mechanism (ONE authoritative rule for each)
### 2.1 Kerb corner (`kerb_osm.round_corners`; param `kerb_corner_radius_mm`, default 0 = off, code path not entered)
Invariant: the carriageway outline has no sharp convex block corner except where the geometry forbids it. Rule: for every block corner (hole ring of the carriageway union, Douglas-Peucker 0.15 m skeleton vertex, interior 50-140 deg) take the radius from the pinned lidar measurement within 3 m
(`corners` key of the kerb_obs document, clamped 1.2-6.5 m) else the default 3.0 m; fillet = block - opening(block, r) restricted to the corner; shrink r by 25 % until tangent length <= half of each skeleton leg and 0.5 m clear of every building footprint; if min 1.2 m
does not fit, the corner stays sharp (counted by reason). The fillet piece is added to the carriageway geometry of the nearest car way (so ownership, kerb height, kerb wall, offset field all follow the existing code) with a 5 cm overlap into the old carriageway (no sliver). Ramp sites are planned on the rounded outline.
Replaces: the sharp corner of the buffer union. Does not touch: crossing/ramp site generation (E1 reach 2.5 m handles a crossing end that falls inside the fillet).
### 2.2 Flared lowered-kerb ramp (`kerb_osm.flared_frame`, `KerbField.ramp_z_for`, kerb wall extension; param `ramp_shape` = "flared", default "rect" = unchanged)
Site frame as before (axis n out of the carriageway at the crossing way / outline crossing, t lateral). Central width 2a = `ramp_width_mm` (1.5 m); running slope sr = 1/12 (83 permille); flare slope sf = 1/10. Nominal kerb height hs = highest kerb height of the car ways within 12 m. Height above the carriageway at any ramp vertex:
`z = min(o, max(sr*d, sf*(|v| - a)+))` (o = the existing walk offset field, d = distance to the kerb line, v = lateral offset), min over the sites of a merged cluster. Extent: ramp polygon R = rectangle |v| <= a + hs/sf, u from -0.5 to hs/sr (= 1.8 m at hs 0.15), margin 0.4 m beyond (zone Z). At R's edge the formula equals o, so R meets the raised walk with no step and no returned wall (K2: no taper between owners kept). Planes: central ramp + two flare triangles; crease lines are partition lines. Kerb line vertices inside the central width are exactly flush (lattice-exact, as before); along a flare the kerb wall becomes a wedge (tip exactly 0, any height under the gate distance 51 mm is snapped to 0). Replaces: `ramp_rects` rectangle + `ret` side returns (zero-length in this mode).
Failure cases handled: cluster of sites (min over frames, creases of all sites); kerb heights > nominal (hs is a max over 12 m); curved kerb at a rounded corner (d to the true kerb: the ramp follows the curve, creases are straight so the interpolated surface is within the Lipschitz bound 0.1); water/box-edge sites dropped as before; sites near buildings are clipped by the partition (precedence). Not handled: a ramp whose axis is not the crossing axis (diagonal ramps use the same axis = the crossing way), tactile paving material (library has none).
### 2.3 Residual risks: gate tolerance (sub-51 mm wedge ends), triangle slivers raising slope above bars, level budget; measured in the scoring report (SCORES.md).
