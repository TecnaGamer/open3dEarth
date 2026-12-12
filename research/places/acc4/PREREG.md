# ACC-4 pre-registration: aerial road-marking test (written before any aerial pixel was read by this task)

Task ACC-4, 2026-12-11. Build under test: level 28b = out/ground16 (release 88c56ad7..., us-markings@1, OSM sha256 9b3a459e...).
Level 29b/acc3 uses the same marking planner (no marking change in ACC-2/3); 28b is the reference. Owner decisions (requirements item 21 d, e):
aerial test allowed, measurement only (no pixel and no colour from the imagery enters the world); OSM "unmarked" crossings must be verified on a sample.
Labels: LOCAL-MEASURED for everything below unless marked. Imagery: MD iMAP 3-inch (0.076 m/px, 120 m tiles of 1500 px, 25 tiles on disk,
raw/ortho_fellspoint_2026-12-08, no download). Tile r{r}_c{c}: east origin 362310+120c, SOUTH edge 4349560-120r (r0 = north row). (ACC-1b used
4349560+120r, which is the cause of its "paint on roofs"; this task uses the manifest bbox_utm18n.)

## Privacy / scope
- A tile is opened only if the distance from its rectangle to the private zone centre is > 135 m (22 of 25 tiles; 23 under the centre rule); the other tiles are never read.
  The list of skipped tiles stays in the data root (build/tmp/acc4/tiles_usable.json), not in the repo.
- Any record, crossing node or detection within 45 m of the private zone centre is dropped from every count. No private address is used or written.

## Inputs (no imagery)
- G1 generated geometry: us_markings.plan() re-run on the build's inputs (scripts/gen_geom.py), strips converted level -> UTM by an affine fit (residual < 1 mm).
  52 crosswalks, 32 stop lines, 42 centrelines (+ 11 lane lines, 26 parallel and 8 angled stall rows, reported only).
- Road mask: released road visual/collision triangles (class road) rasterised in UTM. Roof mask: released building footprints (shell/box triangles), dilated 0.4 m.
- Georef: tile -> UTM exactly by the manifest bbox. CV-6 (PUBLISHED-local, research/places/cv6): no global shift, median 0.28 m, p90 0.75 m, max 1.46 m.

## Step 0: georeference sanity check (gate; must pass before any bar below is read)
S1 positive control: rasterise all generated paint (white+yellow) with the correct mapping; the fraction of its area inside the roof mask must be <= 2 %, and
  the mean brightness of the paint pixels minus the mean of a 0.5-1.5 m ring on the road must be >= +20 grey levels (best-shift allowed within +-1.5 m).
S2 negative control: the same paint with the ACC-1b mapping (south edge 4349560+120r): the contrast must be < +8 and the roof fraction is reported (expected high).
S3 detected-paint check: of the detector's raw thin bright components (below, unmasked by road), report the fraction whose centroid lies on roofs, on road, elsewhere,
  with the area share of each class as reference. Gate: the fraction on roofs must be <= its area share + 5 percentage points after the roof mask is NOT applied (i.e. the detector is not
  matching roof paint to roads by a misregistration).
If S1 or S2 fails: stop, report GEOREF-FAIL, and no recall bar is evaluated.

## Detector D (fixed now; no threshold changed after results)
Per tile, per pixel (RGB 0-255, L = grey): local background B = median of L over a 21 px (1.6 m) window. White paint candidate: L - B >= 40 and L >= 140 and max(R,G,B)-min(R,G,B) <= 45.
Yellow paint candidate: R >= 150, G >= 110, R - B >= 70, G - B >= 40, R >= G. Both restricted to the road mask (dilated 0.3 m) and outside the roof mask.
Thin-line test: remove any 8-connected component that contains a pixel surviving a 9 px (0.72 m) min filter of the candidate mask (cars, wide bright patches); remove components < 12 px.
Shadow/vegetation/indeterminate pixel: B < 60, or green-dominant (G > R+10 and G > B+10). A record whose strip area has > 50 % indeterminate pixels is INDETERMINATE and
excluded from its recall denominator (reported).

## Matching rules
M1 generated record -> evidence: strip polygons (centre polyline +- width/2, per colour) rasterised; search shifts within +-1.2 m (step 0.08 m, whole record rigid);
  coverage c = share of the strip pixels (not indeterminate) lying within 1 px of detected paint of the right colour (white for crosswalk, stop line; yellow for centreline;
  a white centreline (marking colour white) counts as white). Record SUPPORTED if best c >= 0.35.
M2 null control (specificity): the same statistic for each record displaced along its own way by +-(6..14) m and +-3 m across (8 fixed displacements, deterministic order) onto road; null rate =
  share of displaced copies with c >= 0.35. The recall bars are valid only if the null rate <= 0.15 for that type; otherwise the type's verdict is NOT-MEASURABLE.
M3 aerial paint -> generated: a detected component is "explained" when within 1.2 m of any generated strip of the same colour. Unexplained components are clustered:
  crosswalk-like = >= 3 parallel (<= 10 deg) components of width 0.3-0.7 m, length 1.5-5 m, spacing 0.5-1.6 m;
  stop-line-like = single white component, length 2.5-8 m, aspect >= 6, near (<= 10 m) a crosswalk-like cluster or an intersection; long yellow = yellow component or chain >= 6 m;
  everything else "other paint" (arrows, stall ticks, parking/bike symbols, text). Coordinates are given in level metres.

## Acceptance bars (each is fixed now; the verdict names the bar)
B1 crosswalk generated -> aerial (precision of generated crosswalks): supported / (supported + unsupported) among determinate records >= 0.80 (null rate <= 0.15).
B2 crosswalk aerial -> generated (recall): crosswalk-like aerial clusters (road, outside the privacy rules) that have a generated crosswalk within 6 m >= 0.80.
B3 centreline recall (generated centrelines supported) >= 0.70, and for yellow paint detected as long chains >= 12 m, share explained by a generated centreline >= 0.70.
B4 stop-line recall (generated stop lines supported) >= 0.70.
B5 OSM "unmarked" verdict. Population U: crossing nodes tagged crossing=unmarked or crossing:markings=no that lie in usable tiles, on a way that has a released road surface, outside the privacy rules.
  Sample: sort by OSM node id, take min(|U|, 46) in order of the id with stride ceil(|U| / n) where n = min(|U|, 46) (all if |U| <= 46; the task text names 46). Required n >= 20, else the verdict is INSUFFICIENT.
  Each sampled node gets (a) automated: crosswalk-like cluster or two parallel white transverse lines >= 2.5 m long, 1.5-5 m apart, within 8 m of the node, after the best +-1.2 m registration;
  (b) a single human-style reading by me of a 12 m crop with the node marked (HYPOTHESIS-level: one reader, not blind). Visible paint = (a) or (b) positive. Positive control: the same (a) on the drawn
  (marked) crossings must be positive for >= 80 % (else the detector cannot see crossings and B5 is NOT-MEASURABLE).
  Verdict: share visible paint <= 10 % -> TRUST-OSM; > 10 % and <= 25 % -> TRUST-WITH-EXCEPTIONS (list them); > 25 % -> DO-NOT-TRUST. Wilson 95 % interval reported; with n = 46 a 10 % bar is informative only when the upper limit is also <= 25 %.
Determinism: all scripts are pure, seeded by nothing random; two runs must give byte-identical result JSON and PNG.
Report also (not a bar): counts and coordinates of unsupported generated records and of unexplained aerial paint clusters, and lane lines / stall rows with their own support rate.
