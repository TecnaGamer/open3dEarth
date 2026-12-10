# RESEARCH REPORT: GROUND-1, ground-level accuracy audit (roads, kerbs, sidewalks, markings, plazas), Fells Point

- Task: GROUND-1   Role: research/audit (read-only; no code changed)   Author model: Claude Opus   Date: 2026-12-10
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION
- `<data>` = the data root. Measurement scripts were run from the session scratch directory and are not kept in the
  repository. Their method is described in section 3.2, so they can be re-run. Checkpoints: handoffs/GROUND-1-1.md,
  handoffs/GROUND-1-2.md.
- Owner goal (2026-12-10): make sidewalks, roads and ground as accurate as possible. That covers sidewalk shape, road
  markings, kerb ramps, and bumps or potholes if the data allow. Scope addition: Broadway Square (S Broadway between
  Lancaster St and Thames St) is a benchmark for ground accuracy. The owner's two reference views of the square are
  private and stay in `<data>/bench1/`. They are not copied here; this report only describes what they show.

## 1. Executive summary

1. **Kerbs and carriageway width are the strongest part today.** KERB-1 measures kerbs from the lidar on 78 % of
   car-way length. The release has 6-20 cm kerb walls and 167 crossing ramps. Kerb step error is 3.2 cm (median
   |e|; same-data check). Width error is 0.48 m (median |e| per way, against an evaluation-only city layer).
   LOCAL-MEASURED (KERB-1, ACC-1).
2. **Fells Point has no road markings at all.** The markings product supports only the NO and NL profiles, and
   the US registry has no conventions. The adapter's own paint is a zebra, drawn only for `crossing:markings=zebra`,
   and Fells has no such tag. Yet OSM holds what markings need: 18 lines / 6 ladder / 8 yes crossing nodes, `lanes`
   on 67 of 77 car ways, and parking orientation tags. DEDUCED from code and counts.
3. **Sidewalk shape is a buffer, not a measurement.** Footways are OSM lines buffered to 2 m, and the leftover
   ground is "decided" visually. No sidewalk polygon source is held. The lidar kerb line plus building footprints
   bound the walk; this is ESTIMATE ±0.3-0.5 m and not yet built. Walks sit **+0.10 m above the lidar ground**
   because the kerb band is raised on top of a DEM that already holds the walk (ACC-1). This is the largest
   systematic ground error.
4. **The lidar resolves kerbs and slopes, not potholes or manholes.** LOCAL-MEASURED:
   - class-2 density is 5.0 /m2 on carriageways and 6.0 /m2 on walks (median);
   - robust vertical noise is 1.3 cm;
   - road cross-fall is -2.2 % and walk cross-slope +4.4 % (median).
   At 0.5 m cells, 3 cm features occur no more often than noise alone predicts (0.35 % vs 0.30 %). Flush covers
   have no geometric signal. Marked crossings are brighter only as a population.
5. **Broadway Square.** OSM maps it only as `place=square`, with no pedestrian area and no paving tag on the plaza.
   Most walks inside it are untagged, so the US default draws grey concrete panels; the owner's view shows red
   brick. OSM has no water feature, and nothing represents tree pits or edging strips. The 20 trees, 10 benches,
   18 lamps and 11 bollards are mapped. The steps are mapped as two 3 m lines; the lidar shows a ~0.25 m total
   drop but not the single risers. LOCAL-MEASURED / DEDUCED.
6. **Recommended first three tasks** (section 9):
   - (1) US markings in the generic profile, positioned against the lidar kerb lines;
   - (2) walk and plaza paving from evidence (ortho colour classes plus photo facts), including the square's brick;
   - (3) a kerb geometry pass: walk-bias fix, merged corner ramps, driveway aprons.

## 2. Requirements and problem IDs

Owner goal as above. Invariants that bind any fix:
- the one ground (K1, S1);
- exact ownership gate (K2): no 0 < dz <= 50 mm between owners;
- visual-only paint and surfaces (road.py I1, furniture F13-1);
- open data with recorded evidence labels;
- evaluation-only references never become inputs (ACC-1 leak check).

Problem IDs used here:
- G1 road surface;
- G2 kerbs and edges;
- G3 sidewalk shape;
- G4 crossings and ramps;
- G5 markings;
- G6 driveways;
- G7 utility covers;
- G8 surface defects (bumps, potholes);
- G9 ground cover and terrain under roads;
- G10 plazas (Broadway Square).

## 3. Existing implementation and local data

### 3.1 What the generator does today (code evidence)

Compiler (release; geometry and collision). Region `compiler/real/regions/fellspoint_place3_pier1.json`,
generic profile.

- **Terrain under roads (G9).**
  - The 1 m USGS DEM becomes ONE field, sampled at 2 m drape cells (block mean). Inside road footprints a
    box-smoothed copy is used; the docstring says "curbs/cross-fall are NOT modelled"
    (`compiler/real/terrain.py` lines 6-7 and 164-180).
  - Fells uses the uniform grid: `drape_cell_mm` 2000 and no `terrain_mode`.
  - Carriageway vs lidar ground: median +0.003 m, MAE about 2 cm (ACC-1, LOCAL-MEASURED).
- **Road surface (G1).**
  - Carriageway = OSM centreline buffered by a width ladder (`compiler/real/scene_osm.py` lines 11, 59, 103-115).
  - The first rung is the lidar per-side kerb offsets (KERB-1).
  - OSM `surface` is kept as an attribute (`OSM_KEEP`, line 60). No micro-relief, crown or defects exist beyond
    the DEM.
- **Kerbs (G2).** `compiler/real/kerb_osm.py` with `compiler/real/DESIGN_KERB1.md` (K1-K5):
  - carriageway pieces stay on `ground_z`;
  - other draped level-0 faces get `ground_z + o`, where o = h within 2.5 m of a kerb line, blending to 0 over 2 m;
  - class `kerb` walls are built on every carriageway|raised edge;
  - h per car way is the lidar median from `compiler/real/places/kerb_measure.py`, else 150 mm (ESTIMATE).
  - Known residual: the DEM's own smeared kerb is not removed, which gives the +0.10 m walk bias.
  - Kerb walls within 100 mm of a facade are skipped (93 m of open step).
- **Crossings and kerb ramps (G4).** `kerb_osm.ramp_sites` (line 125) and `ramp_rects` (line 220); design section 5:
  - crossing points come from OSM crossing ways and nodes;
  - `kerb=raised` gives no ramp; `lowered`/`flush`/untagged give a 2.0 x 1.8 m flush ramp (ESTIMATE sizes);
  - KERB-1 built 167 ramps (120 tagged, 47 INFERRED), and 69 were dropped where two ramp zones overlap at one corner.
- **Sidewalks (G3).**
  - `footway`/`path`/`pedestrian`/`steps` lines are buffered at fixed widths (footway 2 m) and classed `footway`
    (`scene_osm.py` lines 52-53; region `highway_widths_mm`).
  - Highways with `area=yes` are skipped (`scene_osm.py` lines 301-302), so pedestrian areas are never built as
    areas.
  - Steps are a flat buffered strip on the ground field, with no riser geometry (DEDUCED from the role table and
    K1).
- **Driveways (G6).**
  - `service=driveway` ways are car ways (buffered 4 m).
  - Under K1-K4 the driveway strip stays at road level across the walk, with kerb walls along both sides
    (DEDUCED). There is no apron or lowered kerb across its mouth, and no tag-driven rule exists.
- **Quays and piers (G9).** PIER-1 (`compiler/real/shore_surface.py`, `corrected_dtm` line 131): lidar deck and
  quay-band heights enter the one DEM array. Quay band within 0.3 m went from 0.86 to 0.98 (ACC-1).
- **Markings (G5).**
  - `compiler/real/markings/release.py` builds `markings.json` only for profile `no` (NVDB) or NL (OSM lanes plus
    BGT); see lines 76 and 323.
  - The conventions registry (`markings/conventions.py`) has entries for NO and NL only.
  - No Fells region declares `derived_products.markings`. Fells releases therefore carry **no markings**
    (DEDUCED; consistent with handoffs/ROAD-1-1.md, where the 387 markings were Rotterdam).
- **Street objects.** `compiler/real/assets/furniture.py` lines 111-121: OSM `natural=tree`, `highway=street_lamp`,
  `amenity=bench`, flagpoles and poles become release instances (positions PUBLISHED by OSM; shapes from the asset
  library). Bench is visual-only (`assets/instances.py` line 45).

BeamNG adapter (visual only unless stated):

- **`compiler/adapters/beamng/road.py`** (ROAD-1/2, FELLS-2/5/6/7/8; opt-in `--road-look`):
  - Kerb top bands, gutter bands and stepped kerb faces are drawn along released carriageway edges (lines 1-15,
    28-88). US style `concrete_curb_gutter` has a 0.5 m pan; `granite_curb` is chosen by flag (ESTIMATE
    dimensions).
  - One surface decision per walk feature and per pocket of unclassified ground (lines 90-122, `surface_parts` line
    1125, `_ground_parts` line 1137):
    - OSM `surface=concrete` or an untagged walk gives the US "sidewalk" look: 5 ft concrete panels, `sidewalk_maps`
      line 1909;
    - `paving_stones` gives palette `o3e.mat.paving_block` (grey blocks);
    - `sett`/`cobblestone` give a procedural sett look (`sett_maps` line 1844);
    - `bricks`/`brick` give brick (`brick_maps` line 1891);
    - `wood` gives boards.
  - Lane arrows are drawn from released symbols only (`symbols`, line 1436).
- **`compiler/adapters/beamng/build.py`** lines 37 and 296-316: released marking runs are draped at +0.02 m; Fells
  has none.
- **`compiler/adapters/beamng/furniture.py`** (DEMO-13; opt-in `--furniture`):
  - Zebra paint is drawn only for `crossing:markings=zebra` or `crossing=zebra` (lines 118, 464-468). There is no
    US ladder/lines pattern.
  - Manhole discs come only from NL BGT `put` (line 125). There is no OSM manhole rule.
  - Bollards, bins and hydrants (pillar type) come from OSM (lines 80-116).
- **`compiler/adapters/beamng/waterfront.py`** (FELLS-5): per-OSM-id paving overrides with photo-observed looks and
  measured colours (sett, brick, sidewalk, asphalt, kerb).
  - Scope is the Thames St stretch. It overlaps the south part of Broadway Square, but only one walk way inside the
    square (way/277743010) has a brick override.
- **`compiler/adapters/beamng/ortho.py`** (DEMO-6): ortho draping is built on RD New (EPSG:28992, line 30, `RDMap`
  line 82). There is no US path, so the held Fells ortho is not draped (DEDUCED).
- **TEX-1** (`matlib.py`): CC0 material library for facades and roofs only; ground looks are generated in road.py.
- **Defects (G8) and utility covers (G7):** nothing in the US path.

Scorecard (`tools/eval/scorecard.py`, ACC-1):
- ground median/MAE/share > 0.3 m by group (carriageway, walk, other; lines 862-903);
- kerb step error and edge offset (lines 907-975);
- street width vs EoP, evaluation-only (lines 1035-1062);
- quay band/deck (lines 1083-1120);
- drive gaps/steps (lines 1378-1413).

There are no metrics for markings, ramps, sidewalk shape, surface material, cross-slope or plaza objects.

### 3.2 What the local data can supply (MEASURED this task unless stated)

**Lidar** (`<data>/raw/lidar_fellspoint_2026-12-08`, USGS 3DEP MD_4County_D24, Dec 2024, public domain; box LAS of
classes 1-2 extracted by KERB-1, 500 x 750 m):

- Box totals: 3.78 M points, class 1 2.69 M, class 2 1.09 M; box-average density c1 7.2, c2 2.9 /m2.
- Method: strips at the 2,110 KERB-1 accepted station sides (both sides of a station counted separately).
  - Road strip: across [e-2.0, e-0.5] m of the lidar kerb edge e.
  - Walk strip: [e+0.5, e+1.5] m.
  - Both are ±2 m along the way.
  - Per strip, one plane is fitted to the class-2 points, with one 3-sigma robust refit.

| Quantity (median, p10-p90) | Carriageway strip | Walk strip |
|---|---|---|
| class-2 density /m2 | 5.0 (1.2-8.0) | 6.0 (1.75-8.5) |
| class-1 density /m2 | 4.2 (1.5-11.2) | 5.25 (1.25-13.75) |
| class-1 within ±5 cm of the ground plane, /m2 | 1.5 | 1.75 |
| class-1 more than 0.3 m above ground (share) | 0.33 | 0.40 |
| vertical noise, 1.4826 MAD of residuals (m) | 0.0127 (0.009-0.018) | 0.0125 (0.008-0.020) |
| cross-slope (+ = rising away from the centreline) | -2.2 % (-6.0 to +1.5) | +4.4 % (+1.0 to +8.7) |
| share with \|cross-slope\| > 2.08 % | 0.60 | 0.83 |
| along-grade \|slope\| | 1.1 % | 1.1 % |
| class-2 intensity | 12.7k | 17.9k |

Interpretation, kerbs and slopes:
- **Kerb height.** Noise of 1.3 cm with 10-20 returns per window gives a step standard error of about 0.5 cm
  (DEDUCED). KERB-1 accepted steps p10/50/90 are 0.059 / 0.125 / 0.192 m. A 0.15 m kerb is therefore resolved in
  height.
  - Position is smeared over about ±0.3 m. A sharp-step model measured 6 cm, so the transition-band model is
    needed (KERB-1).
  - Edge offsets have 0.25 m sampling in the scorecard.
- **Class-1 ground-level returns** add about 1.5 /m2, about +30 % over class 2. That is not the doubling KERB-1
  hypothesised.
- **Road cross-fall** has its median at -2.2 %, falling towards the kerb. This is the shape of a normal crowned
  street. The released carriageway does not model cross-fall: the DEM is box-smoothed at 2 m cells.
- **Walk cross-slope** has its median at +4.4 % (falling towards the kerb). This is steeper than the 2 % (1:48) cross
  slope commonly cited in US accessibility guidance (that figure was not re-read for this audit and is unverified).
  - HYPOTHESIS: part of this is contamination, from stoops or steps at the building line on narrow walks, or an
    underestimated e that leaves kerb smear in the strip.
  - Treat it as an upper bound until a narrower strip or a façade-distance cut is tested.

Interpretation, defects, paint and covers:
- **Bumps and potholes ≥ 3 cm.** 6,365 carriageway sub-cells of 0.5 m were tested, with a median of 3 returns each.
  - Share with |median residual| ≥ 3 cm: 0.35 %. A Gaussian null with each strip's own sigma gives 0.30 %. At
    ≥ 5 cm: 0.031 % vs 0.016 %.
  - There is no detectable excess over noise.
  - DEDUCED: a 3 cm defect smaller than about 1 m2 cannot be separated from noise at 5 returns /m2. A 1 m2, 3 cm
    depression is near 5 sigma in principle (about 5 returns, se 0.6 cm), but none stands out in the population.
  - Insufficient evidence of any pothole map from this lidar.
  - OSM has 2 `traffic_calming=hump` nodes and 17 `smoothness=bad` ways (11 of them car ways); these are tags, not
    geometry.
- **Paint.**
  - KERB-1 found no centreline paint signal (0.7 % vs 0.8 % of returns above 30k).
  - New here: class-2 returns within 1 m of OSM crossing nodes, median intensity:
    - marked `lines`: 19.5k (n=18);
    - `ladder`: 15.6k (n=6);
    - `yes`: 14.1k (n=8);
    - signalised: 19.0k (n=20);
    - unmarked `no`: 12.7k (n=74);
    - carriageway strips: 12.7k.
  - The share of returns above 30k stays at 0-9 %.
  - So intensity separates marked from unmarked crossings only as a population (small n). It cannot draw stripes:
    about 24 returns per 3.1 m2, stripes about 0.3 m wide.
- **Manholes and covers.** They are flush, so there is no height signal. No intensity reference positions exist
  (no OSM `manhole` tags, no utility layer held). Not measured; insufficient evidence.

**DEM** (`<data>/raw/dem_fellspoint_2026-12-08`, 1 m, same flight):
- it smooths kerbs over about 2 cells (KERB-1);
- carriageway agreement is +0.003 m median;
- walk bias (+0.10 m) comes from the KERB-1 raise on top of it (ACC-1).

**OSM** (`<data>/raw/osm_fellspoint_north_2026-12-08/overpass.json`, the region's input; counts inside the region box,
ODbL):

Ways and lengths:
- Footways total 10.2 km:
  - `footway=sidewalk`: 121 ways, 7.40 km;
  - `footway=crossing`: 106 ways, 1.59 km;
  - `footway=traffic_island`: 8 ways.
- Car ways (non-service): 77 ways, 6.48 km.
- Service ways: alleys 2.57 km, driveways 9 ways (0.41 km), parking aisles 0.38 km.
- Other: cycleway 0.69 km; 2 steps ways.

Crossings:
- Way `crossing`: unmarked 59, traffic_signals 28, marked 9, uncontrolled 9.
- Way `crossing:markings`: no 59, lines 23, yes 9, ladder 7, ladder:skewed 3.
- Node `highway=crossing`: 127.
- Node `crossing:markings`: no 74, lines 18, yes 8, ladder 6.
- `crossing:island=yes`: 9 ways, 14 nodes.

Kerbs and paving tags:
- `kerb=lowered` 241, `kerb=raised` 9, `barrier=kerb` 172 (nodes).
- `tactile_paving`: yes 55, no 149.
- No `kerb:height`, no sidewalk `width` on any sidewalk way, no `area:highway`, no `man_made=manhole`.

Car-way lanes and parking:
- `lanes`: 2 on 49 ways, 1 on 13, 3 on 5; none on 10.
- `turn:lanes`: 1 way.
- Parking: `parking:both` on 56 ways (yes 23, no 18, lane 15), `parking:lane:both` on 12, and per-side
  `parking:left` / `parking:right` / `parking:lane:*` tags on 32 ways (sides may overlap). Orientation is tagged (parallel, perpendicular,
  diagonal).
- Speed: `maxspeed` 25 mph on 68 ways.

Surfaces (tag counts):
- Car ways: asphalt 49, sett 19, concrete 8, cobblestone 1. Smoothness: good 13, bad 11, intermediate 9.
- Sidewalks: concrete 62, paving_stones 28, untagged 21, paved 6, sett 2.
- Crossings: asphalt 31, concrete 28, sett 13, paved 12, paving_stones 8.
- `surface=brick(s)` is used on **no** way, although red brick walks are observed (FELLS-5 photo facts, owner view).

Other:
- 3 disused/abandoned railway ways (tracks in the street; FELLS-5 draws them).

**Mapillary** (three manifests under `<data>/raw/mapillary_*`; CC BY-SA 4.0; measurement-only):
- 3,837 records, 3,072 unique ids, 221 panoramas, years 2014-2024 (mostly 2016-2020).
- The manifests record pose and capture fields only. There are **no detection or segmentation fields**, so no
  marking, sign or cover detections are held.
- Fetching Mapillary's own detections would need a new API call. That is outward network use and is not authorised.

**Ortho** (`<data>/raw/ortho_fellspoint_2026-12-08`, MD iMAP ThreeInch 2025):
- 20 tiles of 120 m at 1500 px, so 0.08 m GSD, covering 600 x 480 m.
- Terms quoted in the manifest: free distribution with the metadata kept, and derived data must acknowledge the
  State of Maryland. DATA_SOURCES.md section 8 lists MD iMAP imagery among sources that allow any use. This is not
  legal advice.
- At 0.08 m a 0.3 m stripe spans about 4 px and a 0.6 m cover about 7 px. Markings, crosswalks, parking bay lines,
  brick vs concrete colour and covers are therefore **visible in principle** (HYPOTHESIS: not tested here).
- Tree shadow and parked cars occlude part of the surface.
- Not used by any US code path today.

**City GIS** (`<data>/raw/city_gis_fellspoint_2026-12-08`):
- Edge of Pavement: 155 polygons — RDPVD 73, PRKNG 35, RDINT 32, DWPVD (paved driveway) 14, ALYPVD 1.
  - **No sidewalk subtype in this box.**
  - The project treats it as EVALUATION-ONLY (source date 2000-2011).
- Also held: street centreline, 24 hydrants, 4 signals, 67 parking meters, trees, real property.
- Not held: no kerb-height, crosswalk geometry, sidewalk, ADA ramp or pavement-condition layer. The city's
  `sidewalk_slices` and `ada_*` layers exist but are not cleared (DATA_SOURCES.md section 5).

### 3.3 Broadway Square (benchmark; scope addition)

The owner's views (aerial and street level; read by one reader, OBSERVED):
- a rectangular plaza between the two one-way S Broadway carriageways;
- red brick paving on the plaza and the surrounding walks, with pale stone edging strips;
- steps along the south side;
- four rows of trees, many in pits;
- a long rectangular water feature in the south-centre and a planter at the north end;
- lamp posts, bollards, benches;
- a market pavilion (kiosk) at the south-east corner;
- grey stone-textured carriageways with angled or perpendicular parking bays marked on both carriageways.

**OSM in a 66 x 98 m box around the square (LOCAL-MEASURED counts):**
- The square itself:
  - `place=square` polygon of 2,468 m2, covering the block between the carriageways, including the parking bays.
  - No `highway=pedestrian` area, no `area:highway`, no `surface` on the plaza.
- Walks:
  - Sidewalks inside it: way/1234274287, /88, /89 (about 60 m each) and five short ones carry no surface tag.
    way/819475923 is `paving_stones`; way/277743010 is `paving_stones` but has a FELLS-5 brick override.
  - Steps: 2 `highway=steps` ways of 3.0 and 3.5 m.
  - Crossings: 8 crossing nodes: 6 `crossing:markings=no`, 1 untagged, 1 `yes` at the west edge.
- Objects: 20 `natural=tree` nodes; 10 benches (wood); 18 street lamps; 11 removable bollards; 2 bicycle-parking
  bollards; 3 waste baskets; one `building=kiosk` (61 m2); one `amenity=marketplace` node.
- Parking and carriageways:
  - 3 `amenity=parking street_side` polygons (332-337 m2; one with `surface=sett`).
  - Car ways tagged `parking:*:orientation=perpendicular` and `surface=sett`, `smoothness=bad`.
- Missing: **no water feature tag** (no `natural=water`, `amenity=fountain` or `water=*`), no tree-pit tags, no
  kerb or edging lines.

**Lidar on the square (LOCAL-MEASURED):**
- Density: class 2 is 6.0 /m2 and class 1 4.8 /m2 inside the polygon.
- North-south profile on the centre line (±3 m, 1 m bins):
  - Thames St at 1.63-1.71 m;
  - a 0.17-0.20 m kerb rise to 2.00 m;
  - a 2.5 % rise to 2.42 m over the south 17 m;
  - a near-flat plaza (2.45-2.54 m);
  - a 0.19 m drop at the Lancaster St kerb.
- A ~6 m long element sits about 0.3 m above the plaza at the water feature's location, with sparse returns
  (7, 14 and 1 return per 1 m bin at its edges). HYPOTHESIS: the pool basin or rim, possibly drained or covered in
  the December flight. Not verified.
- At both OSM steps ways the class-2 ground drops about 0.25 m over about 1.5 m, with 0-3 returns per 0.5 m bin on
  the risers. The total rise is measured; individual risers (likely 2 of about 0.13 m, DEDUCED) are not.
- The north planter shows as a 2-3 m gap with no class-2 returns.

**Today's rendering of the square (DEDUCED from code and tags; not checked in a built level):**
- Surfaces:
  - untagged walks get the US concrete "sidewalk" look;
  - the `paving_stones` walk gets grey paving blocks;
  - only way/277743010 is brick;
  - the plaza pockets between walks inherit the dominant bordering walk surface (FELLS-8), so mostly concrete.
- The plaza is raised by the KERB-1 band only within about 2.5-4.5 m of the kerb lines; its own height comes from
  the DEM.
- Objects:
  - trees, lamps and benches become instances at the OSM positions;
  - bollards appear only with `--furniture`;
  - the kiosk is a building (BENCH1 tracks its roof).
- Absent: the water feature, the tree pits, the edging strips, the steps' risers and the parking-bay paint.

## 4. Candidate approaches (per gap; at least two where they exist)

- **Sidewalk shape (G3):**
  - (a) walk = land between the lidar kerb line and building footprints, minus other owners (geometry from data
    already held);
  - (b) hand- or tool-digitised walk polygons from the 0.08 m ortho (evaluation, or input if terms allow);
  - (c) the city `sidewalk_slices` layer (not cleared).
- **Markings (G5):**
  - (a) rule-generated from OSM topology (lanes, oneway, crossing:markings, parking orientation, stop/signals
    nodes) through a verified US convention registry, positioned against lidar kerb lines;
  - (b) ortho-derived positions (detector or hand labels) for the visible paint;
  - (c) Mapillary detections (needs an API fetch; not authorised).
- **Paving material (G1/G3/G10):**
  - (a) per-feature photo facts (FELLS-5 pattern, by hand, does not scale);
  - (b) an ortho colour classifier per walk polygon or pocket (red brick vs grey concrete vs sett are separable by
    hue: HYPOTHESIS);
  - (c) OSM tags only. These fail here: no `brick` tags exist.
- **Ramps and driveways (G4/G6):**
  - (a) OSM `kerb=*` nodes (241 lowered), with corner-zone merging;
  - (b) the lidar step profile at each crossing and driveway: a lowered kerb shows h < 5 cm;
  - (c) EoP DWPVD polygons for evaluation only.
- **Defects (G8):**
  - (a) lidar: not achievable (section 3.2);
  - (b) photo-observed facts per location (qualitative, sparse);
  - (c) a procedural roughness texture keyed to the `smoothness` tag. It is visual-only and labelled INVENTED, so
    it is not "accurate".
- **Covers (G7):**
  - (a) ortho detection;
  - (b) Mapillary detections (not authorised);
  - (c) none. Insufficient evidence today.

## 5. Comparative evaluation: gap table

Achievable accuracy is ESTIMATE throughout unless marked.

| Feature | Needed for "as accurate as possible" | Current state | Best available source (held) | Achievable accuracy (ESTIMATE) | Blocker |
|---|---|---|---|---|---|
| Road surface height | carriageway within a few cm, crown and cross-fall | DEM 2 m block mean, box-smoothed; +0.003 m median, ~2 cm MAE (LOCAL-MEASURED); no crown | lidar class 2 (5 /m2, σ 1.3 cm) | ±2 cm height; cross-fall ±1 pp per 4 m strip | 2 m drape cell and box smoothing remove the crown; adaptive or TIN terrain exists but is not used for Fells |
| Road surface material | right look per way | OSM `surface` → sett/brick/asphalt looks (road.py); FELLS-5 overrides on one stretch | OSM tags (77/77 car ways tagged); ortho; photos | right class on most ways; sett vs asphalt from ortho hue | none for tags; ortho classifier not built |
| Kerb height | per segment ±2-3 cm | lidar per-way median or 150 mm default; step \|e\| 3.2 cm (same-data) | lidar class 2 (+ class 1 ground-level, +30 %) | ±3 cm where measured (78 % of length); default elsewhere | per-way median hides variation along the way; 22 % of length unmeasured |
| Kerb position | ±0.1-0.2 m | lidar per-side offsets; width \|e\| 0.48 m vs EoP | lidar step fits | ±0.25 m (smear ±0.3 m, 0.25 m sampling) | lidar smear; one curb pair per OSM way |
| Walk height | walk on the measured walk level | +0.10 m above lidar (double raise) | lidar walk strips | ±2-3 cm | KERB-1 band raises on top of the DEM's walk level |
| Sidewalk shape | polygon IoU > 0.8 with reality | 2 m buffers of OSM lines plus visual pocket decision | lidar kerb line + OSM/lidar building footprints; ortho | ±0.3-0.5 m edges (IoU 0.75-0.85) | no sidewalk polygon source; walk/ground ownership split |
| Sidewalk cross-slope | ±1 pp | flat on DEM + o | lidar walk strips (+4.4 % median, contamination caveat) | ±1-2 pp | measurement window to be validated |
| Crossings (position) | ±0.3 m | OSM ways/nodes used for ramps | OSM (127 nodes, 106 ways); ortho | ±1 m (OSM); ±0.2 m (ortho) | none for OSM |
| Kerb ramps | every lowered kerb, right width and slope | 167 built, 69 dropped at corners, fixed 2.0 x 1.8 m | OSM kerb nodes (241 lowered); lidar step at crossing | presence > 90 %; width ±0.5 m | corner zones not merged; lidar check not wired |
| Driveway aprons | lowered kerb at each driveway | road-level strip with kerb walls on both sides (DEDUCED) | OSM driveways (9); EoP DWPVD (14, eval-only); lidar step | presence ±1 per block | no rule; EoP is eval-only |
| Road markings | each painted line ±0.2 m, right type | **none** in Fells | OSM topology tags + lidar kerbs; ortho 0.08 m | ±0.3-0.6 m (rules + lidar kerbs); ±0.1-0.2 m (ortho-measured) | no US conventions registry (needs verified primary values); markings product limited to NO/NL |
| Crosswalk paint | type (ladder/lines) and extent | zebra only for `zebra` tag (none here) | OSM `crossing:markings` (32 marked nodes) | type right where tagged; extent ±0.5 m | US patterns not implemented |
| Parking bay lines | bays per side, angle | none | OSM parking orientation tags; ortho | angle class right; bay count ±1 | no generator |
| Manholes / covers | each cover ±0.3 m | none (NL BGT only) | ortho (HYPOTHESIS) | unknown | no held source; detection untested |
| Bumps / potholes ≥ 3 cm | real defects | none | none adequate (lidar at noise level) | insufficient evidence | data density; photos qualitative |
| Speed humps | geometry at tagged spots | none | OSM 2 `hump` nodes; lidar (a 7-10 cm hump over 3-4 m would be measurable: HYPOTHESIS) | height ±2 cm | no rule; must enter collision (gate rules apply) |
| Ground cover (non-road) | right class per pocket | FELLS-2/8 pocket rule; grass kept | OSM landuse; ortho; lidar vegetation | class right on most pockets | ortho not used in US |
| Quay / pier decks | ±0.1 m | PIER-1 lidar; 0.98 within 0.3 m | lidar | done | none |
| Square: paving | red brick plaza and walks | mostly concrete/grey looks (DEDUCED) | owner view (OBSERVED), photos, ortho hue | right material on > 90 % of plaza area | no `brick` tags; no plaza polygon owner |
| Square: water feature | basin at the right place and size | absent | owner view; lidar raised element (HYPOTHESIS); ortho | ±0.3 m outline from ortho | no OSM tag; no generator for water features |
| Square: tree pits | pits at the 20 trees | absent | OSM tree nodes + photos | pit size ESTIMATE | no generator |
| Square: steps | risers with measured total rise | flat strip | lidar total rise (~0.25 m), OSM steps | total ±3 cm; riser count from photos | flat-drape rule; gate needs steps > 50 mm per riser |
| Square: edging strips | stone strips along the plaza | none | owner view; ortho | ±0.2 m | no source tag |
| Square: furniture | positions | trees, lamps, benches as instances; bollards with `--furniture` | OSM (well mapped here) | ±1 m (OSM) | none |

## 6. Failure modes and limitations

- **Same-flight references.** Ground, kerb and slope checks use the same lidar flight as the DEM and KERB-1 (ACC-1
  caveat). Independence needs held-out stations, or an independent survey or game raycasts.
- **Strip contamination.** Walk strips can include stoops, tree pits, planters or kerb smear. Road strips can include
  parked-car shadows, which reduce density. Class 2 excludes vehicles, but the gaps remain.
- **Pothole null model.** It uses each strip's own robust sigma; a strip holding a real defect inflates its sigma.
  The population result (no excess) is robust to that, but a single defect could hide.
- **Intensity.** Uncalibrated intensity; crossing-node positions carry OSM error (about 0.6-1 m). Marked-crossing
  samples are small (6-18 per type).
- **Ortho.** Not tested here. Shadows from rowhouses and trees and parked cars will hide paint and covers. Its terms
  need the attribution chain kept (non-advice).
- **Owner views.** They are third-party imagery. They are used as OBSERVED facts read by one reader and are never
  inputs or repository files.
- **OSM errors.** `paving_stones` where red brick is observed shows that tags can be wrong. Material evidence needs
  an observation rung above tags (FELLS-5 already does this per id).

## 7. Cross-system dependencies

- Markings in the generic profile:
  - touch `compiler/real/markings/*` (INT-3 owner) and the conventions registry (MARK-2/VERIFY-1 rules: US values
    must be primary-verified or stay UNKNOWN);
  - add a Fells region `derived_products.markings`;
  - the adapter reads them unchanged (`build.py`, `release.py`).
- Walk bias, ramps and driveways belong to KERB-1's owner (`kerb_osm.py`, `scene_osm.py`) and pass the exact gate
  (K2).
- Paving material belongs to road.py (ONE surface owner) and waterfront.py overrides. An ortho classifier would be a
  new offline derive tool writing a pinned document (the `kerb_obs` pattern).
- Plaza objects (water feature, tree pits, steps, edging) need a release class or an adapter spec. A water basin with
  a rim is collision-relevant, steps are collision-relevant, and edging is visual.
- Scorecard additions are ACC-1 owner work (`tools/eval/scorecard.py`). Evaluation-only references must stay out of
  releases (leak check).
- BENCH-1 (Broadway Square pavilion roof) is a separate building task; the square's ground items are here.

## 8. Proposed acceptance metrics for the ACC-1 scorecard (not implemented; set before any build)

Each metric carries ACC-1 fields: label, n, uncertainty, licence class, independence.

| Metric id (proposed) | Definition | Reference | Independence | Initial target (ESTIMATE) |
|---|---|---|---|---|
| `kerb.height_rms_m` | RMS of (package rise at kerb − lidar step) over station sides; also per-way p90 | kerb_obs | same-data; add an odd/even station holdout | ≤ 0.04 m |
| `kerb.height_holdout_mae_m` | as above on stations not used to set h (even stations when odd built h) | kerb_obs split | held-out | ≤ 0.04 m |
| `ground.walk_median_m` (exists) | walk gen − lidar ground | lidar | independent (same flight) | \|·\| ≤ 0.03 m (today +0.097) |
| `ground.cross_slope_error_pp` | per strip: package plane cross-slope − lidar strip cross-slope, carriageway and walk separately, median \|e\| | lidar strips (section 3.2 method) | same flight | ≤ 1.0 pp road, ≤ 1.5 pp walk |
| `walk.iou` | IoU of released walk-class area vs a reference walk polygon set on N blocks | ortho hand-labelled blocks (EVALUATION-ONLY until terms decided) or lidar kerb-to-facade polygons (consistency) | held-out if hand-labelled | ≥ 0.80 |
| `walk.edge_offset_m` | median distance from released walk outline to reference outline | same | same | ≤ 0.3 m |
| `ramp.recall` / `ramp.precision` | lowered-kerb nodes with a released ramp within 1.5 m; ramps with a lowered-kerb node or a lidar-flush crossing | OSM kerb nodes; lidar step h < 5 cm at crossing | consistency (OSM) / same-data (lidar) | recall ≥ 0.9 (today ≤ 167/241 nodes; DEDUCED upper bound) |
| `ramp.flush_step_m` | lidar-measured step at ramp centre − package step | lidar | same-data | ≤ 0.03 m |
| `driveway.apron_recall` | EoP DWPVD / OSM driveways whose mouth has a lowered kerb in the package | EoP (EVALUATION-ONLY) + OSM | held-out for EoP | ≥ 0.8 |
| `marking.presence_recall` | OSM-marked crossings and laned ways with package paint of the right type | OSM tags | consistency | ≥ 0.95 |
| `marking.lateral_error_m` | median lateral offset of package lines vs ortho-digitised lines on N sample streets | ortho labels | held-out | ≤ 0.3 m (rules), ≤ 0.15 m (ortho-fed) |
| `marking.type_accuracy` | crosswalk pattern (ladder/lines/none) and line role (centre/edge/stop/bay) agreement | ortho labels + photos | held-out | ≥ 0.9 |
| `surface.material_agreement` | share of walk + carriageway + plaza area whose drawn look equals the observed material class (photo facts, ortho class, owner views) | photo facts (build-input today), ortho class (held-out if not an input) | mark build-input vs held-out | ≥ 0.9 |
| `square.brick_share` | share of Broadway Square paved plaza area drawn as red brick | owner view (OBSERVED) + ortho hue | one-reader observation | ≥ 0.9 (today about 0.1, DEDUCED) |
| `square.object_recall` | OSM trees, benches, lamps, bollards with a package object within 1 m; water feature present with outline IoU | OSM; ortho outline | consistency / held-out | objects ≥ 0.95; pool IoU ≥ 0.7 |
| `square.steps_rise_m` | package total rise across each OSM steps way − lidar rise (about 0.25 m) | lidar | same flight | \|e\| ≤ 0.05 m, risers ≥ 2 |
| `defect.hump_height_m` | tagged humps: package height − lidar profile height | lidar | same flight | ≤ 0.02 m |
| `coverage.ground_evidence_share` | length/area shares carrying measured vs default kerb h, walk shape, material, markings | build report | consistency | reported, no target |

No pothole or cover metric is proposed: there is no reference source (insufficient evidence).

## 9. Recommendations supported by evidence (ranked first three tasks)

1. **GEN-MARK-US: road markings for the generic profile (US first).**
   - Visual payoff: HIGH. Fells streets currently show no paint at all; paint is the most visible missing ground
     feature at driver height.
   - Evidence available:
     - lanes on 87 % of car ways;
     - 32 marked crossing nodes with type;
     - parking orientation tags;
     - lidar kerb lines (78 % of length) to anchor lateral position instead of OSM centrelines (OSM vs reference
       centreline MAD 0.58 m, KERB-1).
   - Cost: M. Work items:
     - a US conventions registry with primary-verified values (VERIFY step; UNKNOWN stays empty);
     - generic-profile road keys in `markings/release.py`;
     - US crosswalk patterns (ladder/lines) in place of zebra-only;
     - parking-bay lines.
   - Risk: convention values must not be guessed (AGENTS rule 2; MARK-2 pattern).
2. **SURF-EVID: paving material from evidence for walks, plazas and carriageways.**
   - Visual payoff: HIGH locally, and Broadway Square is the benchmark. Today it is mostly concrete or grey where red
     brick is observed, and OSM has no `brick` tag at all.
   - Approach: an offline ortho colour/texture classifier (0.08 m) per walk feature and ground pocket, writing a pinned
     document that road.py reads as an observation rung above OSM tags. Photo facts stay the top rung.
   - Cost: S-M (one derive tool + a rung in road.py; visual only, so no gate risk).
   - Also add the square's plaza as an owned surface. A `place=square` polygon, or a lidar/ortho outline, becomes one
     pocket decision.
3. **KERB-2b: kerb geometry corrections.**
   - Items:
     - remove the +0.10 m walk double raise: raise only where the DEM is below the lidar walk level, or drape walks
       on the measured walk level;
     - merge corner ramp zones (69 dropped);
     - driveway aprons: lowered kerb across driveway mouths from OSM driveways plus the lidar step;
     - optionally, speed humps from tagged nodes with a lidar height.
   - Visual and drive payoff: MEDIUM. Kerb faces are visible at driver height; ramps and aprons change wheel
     contact.
   - Cost: M (collision geometry, exact-gate rules K1-K5 and 50 mm T apply).

Next after these:
- Broadway Square fixtures (water basin from ortho outline plus lidar rim height, stepped risers, tree pits, edging
  strips) as one plaza-details spec, cost M;
- road crown and cross-fall: use the adaptive or TIN terrain on carriageways, or a lidar cross-section rung; cost M;
  payoff low-medium.

Not recommended now:
- a pothole or bump map: the lidar is at noise level (section 3.2), so insufficient evidence;
- manhole covers: no held source; an ortho detection test first.

## 10. Unresolved questions

- Ortho terms for use as a build input vs evaluation (owner and licence review; non-advice here).
- Whether the city `sidewalk_slices` / `ada_*` layers can be cleared; they would give sidewalk polygons and ramp
  inventories directly.
- Whether Mapillary detection fetches (map features, traffic signs) are allowed. That is outward API use and needs the
  owner's approval.
- Cause of the +4.4 % walk cross-slope: real, or strip contamination? Test a façade-distance cut.
- Water feature state in the December 2024 flight (lidar element about 0.3 m high, sparse returns).
- Whether US carriageways in Fells have a concrete gutter pan (`concrete_curb_gutter`) or granite kerbs without a pan.
  Photos would settle it per street.

## 11. Primary-source references (local; accessed 2026-12-10)

Code:
- `compiler/real/terrain.py`
- `compiler/real/scene_osm.py`
- `compiler/real/kerb_osm.py`
- `compiler/real/DESIGN_KERB1.md`
- `compiler/real/places/kerb_measure.py`
- `compiler/real/shore_surface.py`
- `compiler/real/markings/release.py`
- `compiler/real/markings/conventions.py`
- `compiler/real/assets/furniture.py`
- `compiler/adapters/beamng/road.py`
- `compiler/adapters/beamng/furniture.py`
- `compiler/adapters/beamng/build.py`
- `compiler/adapters/beamng/waterfront.py`
- `compiler/adapters/beamng/ortho.py`
- `tools/eval/scorecard.py`

Records:
- `handoffs/KERB-1-final.md`
- `handoffs/PIER-1-final.md`
- `handoffs/ACC-1-final.md`
- `research/places/ACCURACY_BASELINE.md`
- `research/places/DATA_SOURCES.md`
- `research/places/LIDAR_USES.md`
- `research/places/bench1/BENCH1.md` (Addendum 3)

Data:
- USGS 3DEP MD_4County_D24 LPC and 1 m DEM (US public domain);
- OSM Overpass extract 2026-12-08 (ODbL);
- Mapillary manifests (CC BY-SA 4.0; metadata only read);
- MD iMAP ThreeInch ortho manifest (MD iMAP terms; images not analysed);
- Baltimore City GIS layers (City Code 9-8; Edge of Pavement treated as EVALUATION-ONLY).

No external web source was read for this audit.
