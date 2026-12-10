# AERIAL-1 report: generated sidewalks and streets against satellite imagery (Fells Point)

Task AERIAL-1, measurement/comparison agent (Claude Sonnet 5.5), 2026-12-10. Labels: OBSERVED (read from an image),
MEASURED-APPROX (scaled from an image, about +/- 1 m), DEDUCED. Words and numbers only. No imagery, tile or texture is in
the repo or any build; all screenshots (viewer and ours) are in the private data dir `aerial1/` outside the repo.

## 1. Method and limits
- Viewer: Google Maps satellite (2D raster, owner permission 2026-12-10), headless Chromium, GPU disabled
  (`--disable-gpu`, SwiftShader), niced, 1600x1000, zoom 20 (about 0.116 m per pixel at this latitude, DEDUCED from the
  Web-Mercator formula; the on-screen scale bar was not used). Imagery credit line read "Airbus, Vexcel Imaging US" 2026.
  The imagery is slightly off-nadir (tall buildings lean), so widths next to buildings carry the lean error.
- Ours: level `o3e_fellspoint_16` (`out/mark2/fells16_head`), one niced software pass of `web_view.py`, plan view at
  118 m height, pitch -89.5, north up, about 0.136 m per pixel. This level has MARK-2 markings but is not the PAV-1 or
  HGT-1 level, so its brick extent is the older one (relevant to the PAV-1 verdict below).
- Six views done: 1 Broadway Square, Thames St with the benchmark hotel (view 2), Fleet St block at Broadway (view 3), 4 Broadway
  south to the water, 6 promenade and Broadway pier, 7 mid-block with trees (numbering as in PLAN.md). No 45-degree
  oblique (the 2D viewer has none). View 5 was NOT done: the first frames drifted toward the private
  exclusion zone, so they were deleted unrecorded and the view was dropped (private-area rule).
- Positions are eyeballed, not registered: kerb alignment offset in metres could not be measured to better than a few
  metres. Plan imagery cannot show height, so GROUND-3 P2 is not assessed here.

## 2. Per-view records
### 1 Broadway Square and pavilion
- Real (OBSERVED): the whole plaza floor is dark red-brown brick, with a light-grey paved band along the pavilion
  and two light bands in the middle; the pavilion roof is a blue-grey hip; two rows of street trees (about 8-10 each,
  autumn colour) on the median-side; the S Broadway carriageways on both sides are grey sett with parked cars; brick
  walks line the building fronts (about 3-4 m, MEASURED-APPROX). Crosswalk paint is hard to see on the sett.
- Ours (OBSERVED): plaza floor is a pale grey-white regular grid (no brick), pavilion only a dark box on the plan,
  benches and lamps plausible in count and spacing, no trees. Carriageways are mid-grey; side walks along the building
  fronts are a 2-3 m grey strip.
- Gap: plaza brick missing in this level (PAV-1 level fixes extent, COLOR-1 fixes tone: real is deep red-brown, ours
  salmon where brick exists).
### View 2: Thames St, benchmark hotel block
- Real: north walk is brick, 3.8 m deep from the facade to the first car (MEASURED-APPROX), with outdoor-seating
  platforms on it; cars park head-in against the walk (about 5 m deep) on grey sett; a second row of cars on the
  south side with a tree row on the water side; the carriageway between is about 9-10 m. Brick plaza triangle (about
  25 m x 25 m) at the south end of Broadway.
- Ours: a salmon band on the north walk and a thin salmon band on the south; a light-grey wide carriageway (about
  20 m including parking), no head-in parking structure, no trees, a smaller brick triangle.
- Gap: walk widths and parking-lane edges; brick tone.
### View 3: Fleet St at Broadway (one block)
- Real: brick walks are very wide here (about 4-6 m, MEASURED-APPROX), the Broadway intersection has a dark red brick
  paving pad with white painted crosswalk outlines (box-style, two parallel bars with an end bar), a stop line, a
  planted island with two trees and a rounded brick kerb; side-street walks (Bethel St side) are grey concrete, not
  brick; sidewalks have tree pits; corner ramps visible at all four corners (light tan pads).
- Ours: grey asphalt plus 2 m grey walk strips; the island exists as a rounded grey shape; no crosswalk outlines
  visible at this zoom; no brick pad.
- Gap: biggest at this view: width, brick pad, crosswalk outline style, ramp pads.
### 4 Broadway south to the water
- Real: brick walk and a very wide brick pier approach (about 7-9 m wide, MEASURED-APPROX) with inlaid grid pattern on the
  pier; carriageway is grey sett about 7 m with a median edge; the west walk is brick and sometimes light concrete.
- Ours: a light-grey broad shape for the pier, salmon only for a small strip; carriageway too light.
- Gap: brick extent on the pier approach; sett tone.
### 6 Waterfront promenade and the Broadway pier
- Real: promenade about 7-8 m wide (MEASURED-APPROX): brick field with a lighter concrete band (about 1.5 m) along the
  water edge and a lamp row; the pier deck is brick in a grid of lighter inlays.
- Ours: promenade drawn as a 5-6 m salmon strip with an inner pale line and lamp posts; the pier deck is light grey.
- Gap: width a little short, tone, pier deck brick.
### 7 Mid-block with trees
- Real: Broadway median/side street trees every about 8-10 m, many yard trees; narrow brick walks on the east side.
- Ours: none; side street grey walks plausible; yards drawn as pale ground without trees or vegetation.
- Gap: trees (TREE tasks, outside the listed designs).

## 3. Ranked gap table (visual impact x fixability)
| # | Gap | Views | Owner design | Fix status |
|---|---|---|---|---|
| 1 | Brick extent: plaza, Broadway corridor walks, pier approach, pier deck are brick; ours grey or sparse salmon | 1,2,4,6 | PAV-1 (extent), COLOR-1 (tone) | PAV-1 level needed; rule limited to this corridor |
| 2 | Brick tone: real deep red-brown, ours pale salmon | all | COLOR-1 1.x brick tint | pending COLOR-1 |
| 3 | Walk width: real 3.5-6 m where brick, ours 2 m strip | 1,2,3 | GROUND-3 P1 (shape / fill) | pending |
| 4 | Intersection: brick pad, white box crosswalks, stop lines, corner ramps (light pads) | 3 | MARK-2 (crosswalk style), GROUND-3 P3 (ramps) | MARK-2 crosswalk box style check; P3 pending |
| 5 | Sett carriageway tone too light and smooth | 1,2,4 | COLOR-1 (sett) | pending |
| 6 | Head-in parking against the north walk on Thames St, parking-lane edges | 2 | MARK-2 / parking rule (outside listed designs) | new item |
| 7 | Trees: street rows, tree pits, yard trees | 1,2,3,7 | tree work (not these designs) | known |
| 8 | Tactile pads: not resolvable at 0.12 m per pixel | 3 | GROUND-3 P4 | unclear |
| 9 | Walk height | none | GROUND-3 P2 | not assessable from plan imagery |

## 4. PAV-1 inferred brick walks (18 walks, 2,954 m2, incl. Waterfront Promenade)
Verdict: UNCLEAR as a set, with split findings, so keeping the rule OFF is right.
- CONFIRMED (OBSERVED): the Waterfront Promenade, the pier approach and deck, the plaza, the Broadway walks next to
  the plaza and at the Fleet intersection, and the Thames St north frontage walk are all brick.
- REJECTED as a blanket rule (OBSERVED): side-street walks seen (Bethel St side at Fleet, the Fleet walk west of the
  brick intersection, walks of Lancaster/Shakespeare side streets) are grey concrete. A rule "paving_stones => brick" is
  wrong there.
- UNCLEAR: I could not map the 18 OSM way ids to the frames (no id lookup was possible without registration), so the
  count confirmed or rejected out of 18 is not known. Suggestion (DEDUCED): enable brick only for walks inside the
  Broadway / Thames / waterfront corridor polygons that the views above show as brick.

## 5. Overall verdict
Layout and building massing are right. Ground differs most in brick (extent and tone), walk widths and the
intersection treatment. The top two fixes (brick extent via PAV-1 corridor polygons, and COLOR-1 tone) cost least.
