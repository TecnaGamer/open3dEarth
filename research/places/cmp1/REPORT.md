# RESEARCH REPORT: CMP-1, generated Fells Point against Google Earth 3D and Street View (where we still fall behind)

- Task: CMP-1   Workstream: place quality (Fells Point)   Author model: Claude Opus   Date: 2026-12-10
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION
- `<data>` = the data root.
- Owner request 2026-12-10: compare with Google Earth 3D and Street View in the browser, as a comparison aid only.
  Google is not a truth source and not a texture source. All screenshots (Google and ours) stay in `<data>/cmp1/`.
  This report describes them in words only.
- Checkpoints: handoffs/CMP-1-1.md, CMP-1-2.md, CMP-1-3.md.

## 1. Executive summary
Ranked by visual impact (L/M/S, ESTIMATE from 10 viewpoints):

1. **Trees: none (L).** All 787 released candidates are dropped (`--drop-trees all`). Google shows canopy
   everywhere.
2. **Nothing beyond the 500 m x 750 m box (L).** There is no Harbor East tower skyline down Thames St or Aliceanna
   St, and no far shore.
3. **Ground colours (M-L).** Setts are too light, regular and clean. Brick is pale salmon instead of red-brown.
   The extent is mostly right.
4. **Flat roofs are one mid-grey (L aerial, S street).** The real roofs are mostly light membranes, with black slate
   rows.
5. **Pendry is one uniform brick block (L at its views).** The real building is a historic head building plus a
   dark modern pier wing.
6. **No street lamps, signals, signs or poles away from the square and promenade (M).** Those two areas compare
   well.
7. **Windows (M).** They are single sky-mirror panes with no muntins, there are no shop signs, and one brick
   texture is speckled.
8. **Markings (S with MARK-2).** The pattern is right. The yellow is too pale and the paint has no wear.

Good already:
- Rowhouse massing and storey counts.
- Several painted-house colours.
- The Broadway Square layout, with its pavilion, lanterns, benches and bollards.
- The brick promenade and the Broadway pier.
- Kerb lines.

## 2. Requirements and problem IDs
- **Goal.** Rank the gaps against a familiar reference, with cause and cheapest fix. This is input to task choice,
  not acceptance.
- **Private-area constraint.** The owner's private area was kept out of all viewpoints and aerial frames
  (details withheld here on purpose).

## 3. Existing work used
- GROUND-1 audit, TEX-1, ROOF-1, FAC-FP, FACT-1, FELLS-1 (DESIGN_FELLS1.md), PAV-1 (DESIGN_PAV1.md, PAV-1-3),
  HGT-1 (HGT-1-3), MARK-1/MARK-2 (us_markings.py).
- Google Earth web (mesh imagery dated 2023-08-26) and Street View panoramas. Their dates are in
  `<data>/cmp1/google/INDEX.txt`.

## 4. Viewpoints
- Levels (LOCAL-MEASURED, `<data>/cmp1/ours_level.txt`):
  - `o3e_fellspoint_14` (`<data>/out/pav1`: GEN-4 base, PAV-1 pavilion and plaza paving), the main set.
  - `o3e_fellspoint_16` (`<data>/out/mark2/fells16`, `--us-markings`).
  - No HGT-1 level existed when this ran.
- Position conversion: level metres to latitude/longitude through the release frame. The frame origin is the
  bbox centre, UTM 18N 362580 E 4349475 N (DEDUCED from the features.arrow frame record).

| id | viewpoint | Google (capture) | our pose x, y, z, heading, pitch |
|---|---|---|---|
| v1 | Pendry front from Thames St | Street View (2026-09) | 107, -207, 4.25, 180, 0 |
| v2 | Pendry from the harbour, low oblique | Earth 3D (2023) | -72.7, -335.4, 41, 75, -10 |
| v3 | Pendry roofline aerial from SE | Earth 3D (2023) | 276.9, -384.5, 126.9, 300, -32 |
| v4 | Broadway Square and pier aerial | Earth 3D (2023) | 154, -349.3, 108, 305, -30 |
| v5 | Broadway Square and pavilion, street level | Street View (2020-11) | -5, -180, 4.57, 135, 0 |
| v6 | Thames St rowhouses west of Broadway | Street View (2023-09) | -30, -233, 4.61, 240, 0 |
| v7 | Broadway / Aliceanna St corner | Street View (2019-07) | -22, -34, 5.17, 45, 0 |
| v8 | Promenade by the Broadway pier | user photosphere (2018-08) | NOT MATCHED (see 6) |
| v9 | Broadway median at Lancaster St | Street View (2020-11) | -20, -150, 4.74, 5, 0 |
| v10 | Aliceanna St looking west | Street View (2019-07) | -60, -26, 4.96, 270, 0 |

- Eye height is about 2.5 m.
- The viewer has a 55 deg vertical FOV. Earth was set to 55 deg and Street View to 80 deg. Compare content, not
  pixels.

## 5. Gaps (size, what the pairs show, likely cause, cheapest fix)

### 5.1 Trees and vegetation (L)
- **Shows.** Canopy along Broadway, two rows in the square and trees in most yards (v3/v4). Street trees appear in
  v5, v6 and v9. Ours has none in any view.
- **Cause.**
  - `--drop-trees all` (tree_evidence.py, FELLS-1). The 787 released instances are leaf-off lidar candidates.
  - The release has no OSM tree instances: instances.arrow is 787 rows, all class tree (LOCAL-MEASURED).
    GROUND-1 counted 20 mapped trees in the square alone.
- **Fix.** `--drop-trees unconfirmed` with an `o3e-tree-evidence@1` file (place_evidence.py trees). It would match
  candidates to OSM tree nodes and/or a crown test, plus `--trees` (trees.py). Flags and a data file only.

### 5.2 Skyline and context beyond the box (L)
- **Shows.** v6 and v10: Harbor East high-rises close the street view in Google. Ours has empty sky. v2-v4: Canton,
  the marinas and the far shore against our hard water edge and void.
- **Cause.** The release bbox is 500 m x 750 m with nothing outside it (package README).
- **Fix.** A visual-only, collision-free context ring of about 1-2 km:
  - plain extrusions from OSM footprints and height tags, or lidar max-z where held, in a neutral material;
  - the water plane extended.
  It needs one owner (release or adapter product) and must stay out of the drivable tiles. Largest effort, second
  largest gain.

### 5.3 Ground materials: setts and brick (M-L)
- **Shows.**
  - Real setts (Thames St, the Pendry forecourt, lower Broadway) are dark grey, irregular, rounded and worn. Ours
    are light grey, uniform and clean (v1, v5, v6).
  - Real brick is a deeper red-brown with grey/buff borders and herringbone or diamond bands. Ours is pale
    salmon-pink, one tone (v4, v5).
  - Extent is mostly right. Exceptions:
    - Broadway west carriageway at Lancaster St: setts in the 2020 panorama, asphalt in ours (v9). Check the OSM
      surface split.
    - The Broadway median at Aliceanna St: an asphalt parking aisle in reality, plain pale ground in ours (v7).
- **Cause.** Tint and pattern constants in road.py (sett, brick: ESTIMATE/INVENTED) and the PAV-1 brick override in
  paving.py. TEX-1 item 7 already proposed a CC0 sett set.
- **Fix.**
  - Setts: about 30-40 % lower albedo plus per-stone value variation.
  - Brick: toward red-brown, less saturated.
  - Evidence rules unchanged. Constants and one texture swap.
  - Later: edging and soldier bands.

### 5.4 Roofs from above (L aerial, S street)
- **Shows.** Google: mostly white or light-grey membranes, black slate pitched rows with dormers on Thames St, roof
  decks and HVAC. Ours: every flat roof the same mid-grey and pitched roofs darker grey, so the aerial looks
  monotone (v3, v4).
- **Cause.** The flat roof is the `roof_flat` asphalt proxy (TEX-1 item 6). ROOF-1 elements exist (689 chimneys,
  134 dormers, 364 parapets and plant boxes) but are small at this scale.
- **Fix.**
  - A light membrane material for flat roofs, by an INFERRED rule (era or area).
  - Later: a per-roof brightness class from an open orthophoto with a cleared licence (the iMAP 2023 imagery is
    EXCLUDED, FACT-1).

### 5.5 Pendry: massing, roofline, facade (L at v1/v2/v3)
- **Shows.**
  - Real:
    - a taller historic head building on Thames St: brick with a stone giant column order, an open recessed
      arched portal, arched windows with fanlights, balconettes, lanterns and a raised central roof block;
    - a long, lower modern pier wing: dark charcoal frame, large glazing, a light standing-seam roof, a glazed
      courtyard with trees, and a pool terrace at the harbour end.
  - Ours:
    - one uniform-height extrusion, brick with arched windows all round;
    - an open courtyard hole;
    - two small brick sheds on a bare concrete pier apron;
    - at v1, a glazed arch with a red voussoir band instead of an open portal, and pilasters drawn as flat bands.
- **Cause.**
  - One OSM footprint for the complex.
  - HGT-1 refused a height fact (HGT_MULTI_PART, homogeneity 0.338, median 11.70 m).
  - The facade generator gives the whole complex the masonry_old family.
- **Fix.**
  - Split into parts by lidar height clusters (lidar_shapes).
  - Add per-part family facts (head: civic masonry with a portal; wing: `modern` glazed). These must come from an
    open or owner source, not Google.

### 5.6 Street furniture, traffic control, poles (M)
- **Shows.**
  - Google: lantern lamps along Thames St (v6); signals on mast arms, street-name and no-stopping signs, and a
    canopy market shed (v7); lanterns on the Broadway median (v9); wooden utility poles, overhead wires,
    cobra-head lights and school signs (v10).
  - Ours: none of these on the streets. The square and promenade lanterns, benches and bollards match well (v4,
    v5).
- **Cause.**
  - The release has no OSM furniture instances here.
  - `--furniture` (furniture.py) is not used in Fells, and it works only within 60 m of the route.
  - waterfront.py covers only the waterfront: 37 lanterns, 17 benches and 60 bollards in the build log.
- **Fix.**
  - Lantern posts at OSM `highway=street_lamp` nodes, reusing the waterfront shape.
  - Mast-arm signals at `highway=traffic_signals` nodes and crossings (GROUND-1: 28 traffic-signal crossing ways),
    as one INVENTED US shape.
  - Poles and wires need a source. OSM `power=pole` coverage is unknown (HYPOTHESIS).

### 5.7 Windows, facade detail, signage (M)
- **Shows.**
  - Real: white sashes with muntins and low reflectance. Ours: big single panes with a bright sky reflection that
    read as modern glass (v5, v6, v9, v10).
  - Real shops have signboards, gooseneck lamps and awnings (v6). Ours do not.
  - The `brick_yellow` texture looks speckled (v10).
  - Dormers are visible on most real Thames St roofs.
  - Good: several wall colours match. The green painted house at Broadway / Lancaster St is right.
- **Cause.** Glass and window layout in facade_tex.py and facade.py. There is no signage element. TEX-1 has one
  brick relief, recoloured.
- **Fix.** Muntin bars in the window texture and lower glass reflectance. A plain signboard band over `shop`
  ground floors.

### 5.8 Road markings (S, after MARK-2; was M without it)
- **Shows.** Level `o3e_fellspoint_16` with `--us-markings`.
  - v10: a double yellow centreline on Aliceanna St, the same pattern as the 2019 panorama, and no edge lines in
    either.
  - v7: crosswalk lines and a stop bar at Broadway / Aliceanna St. The real ones are worn and faint in 2019.
- **Remaining gaps.**
  - Our yellow is a pale cream. The real paint is a deeper amber.
  - Our paint is crisp and unworn.
  - The angled stalls in the Broadway median are not visible at v7, because the median is plain pale ground.
  - Without the flag (`o3e_fellspoint_14` and earlier) there are no markings at all.
- **Cause.** The us_markings.py colour constant (INFERRED), no wear model, and the median surface (5.3).
- **Fix.** A deeper yellow and a low-contrast wear mask. Make `--us-markings` default for Fells once MARK-2 is
  accepted.

### 5.9 Colours (S-M)
- **Shows.** Painted colours are plausible and several match. Unpainted brick is a bright, uniform orange-red where
  the real brick is darker, browner and varies by house.
- **Cause.** Palette entries (`brick_red`, `brick_salmon`) and the single relief.
- **Fix.** Darker, desaturated entries and per-house value variation keyed by house id (deterministic).

### 5.10 Water and piers (S-M)
- **Shows.**
  - Ours: flat dark-teal water. The Broadway pier and promenade are present and well placed (v4).
  - Real bulkheads have timber fenders.
  - The real Pendry pier deck is almost all building, while ours has a bare apron (part of 5.5).
  - Boats and marinas are out of scope.
- **Cause and fix.** The viewer's water is not the game's, so check in BeamNG first. Fenders along OSM bulkhead
  lines would be a small waterfront.py addition.

### 5.11 Sidewalks and kerbs (S)
- **Shows.** Kerb lines, walk widths and corner ramps compare well (v7, v10). Walk materials match: brick on Thames
  St and Broadway, concrete on Aliceanna St. Real granite kerbs are darker. The tint is covered by 5.3.

### 5.12 Massing and heights in general (S)
- **Shows.** The street walls on Thames St (v6) and Aliceanna St (v10) match well.
- **Gaps.**
  - Broadway Market (v7) is a lower, plainer hall without its gable and sign.
  - The Harbor East offices at the box edge are white grid boxes in ours, while the real ones are brick and glass.
  - These are the civic-composition gap of BENCH-1.

### 5.13 Lighting (not judged)
The viewer's light is not BeamNG's, and Google shows photographs. No claim is made here. Compare in the game.

## 6. Failure modes and limitations (including where Google is wrong or blurry)
- **Earth 3D is a photogrammetric mesh.**
  - Low obliques (v2) melt facades.
  - Trees are blobs, and parked cars are baked into the ground.
  - Lamps, bollards and signs are missing or melted.
  - Do not judge furniture or facade detail from Earth.
- **Street View dates are mixed:** 2019-07 (v7, v10), 2020-11 (v5, v9), 2023-09 (v6), 2026-09 (v1).
  - The 2020 median at v9 shows temporary outdoor-dining enclosures. Those are not a target.
- **v8 failed to register.**
  - The user photosphere's GPS position falls inside released building f-...1729.
  - A second pose about 40 m away looked into a courtyard.
  - Its view (water to the left, Bond Street Wharf across) was not found in two tries. It is left unmatched.
  - The promenade and pier comparison rests on the v4 aerial instead.
- **Matching is approximate.**
  - Street View snaps 1-8 m to the nearest panorama, and once changed heading and FOV (v9).
  - Ours has a fixed 55 deg FOV.
- **The ranking rests on 10 views** (ESTIMATE). The viewer is not the game.

## 7. Cross-system dependencies
- **Trees:** FELLS-1, DEMO-7 trees.py, compiler/real/assets/furniture.py.
- **Skyline:** a new context product with a single owner.
- **Ground:** road.py, paving.py (PAV-1), matlib.py (TEX-1). Coordinate with PAV-1.
- **Pendry:** HGT-1, lidar_shapes, facade.py, BENCH-1.
- **Lamps:** furniture.py and waterfront.py. Only one owner may draw an object at a given position.

## 8. Experiments and acceptance criteria (set before running)
- **Trees.**
  - All 20 mapped square trees present within 1.5 m.
  - Kept candidates farther than 3 m from any OSM tree counted and reported.
  - The lane check passes.
  - Re-compare v4, v5 and v6.
- **Ground tint.** The mean luminance of sett and brick areas in v1, v5 and v6 should be within 15 % of the Google
  frames. This is a sanity bound only, because Google's exposure is not truth.
- **Flat roofs.** In v3 and v4, the bright flat-roof pixel share should go from about 0 to a majority (ESTIMATE).
- **Pendry.** After the part split, the head building top should be within 1 m of the lidar, and the wing family
  should be `modern`.

## 9. Recommendations
Order of work:
1. Trees (5.1).
2. Sett and brick tint plus brick palette (5.3, 5.9).
3. Flat-roof membrane (5.4).
4. Muntins and glass (5.7).
5. Markings colour and default (5.8).
6. OSM lamps and signals (5.6).
7. Pendry part split (5.5).
8. Context skyline ring (5.2).

Google views must never become geometry or texture inputs.

## 10. Unresolved questions
- Counts of OSM `natural=tree`, `highway=street_lamp`, `highway=traffic_signals` and `power=pole` inside the box.
- Is there an open orthophoto with a cleared licence for roof classes?
- Is the Broadway median in OSM as `amenity=parking`?
- Do BeamNG colours match the viewer's (sRGB is a TEX-1 HYPOTHESIS)?

## 11. References
- Google Earth web (earth.google.com/web) and Google Maps Street View, viewed interactively 2026-12-10. Comparison
  aid only. No imagery is stored in the repository.
- Repository build logs and READMEs of `o3e_fellspoint_14` and `o3e_fellspoint_16` (LOCAL-MEASURED counts), and
  the handoffs named above.
