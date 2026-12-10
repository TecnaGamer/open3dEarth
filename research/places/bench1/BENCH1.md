# RESEARCH REPORT: BENCH-1, the Pendry hotel building as a building-generator benchmark (tier 1 of a ladder)

- Task: BENCH-1   Workstream: places / facades   Author model: Claude Opus   Date: 2026-12-09
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION
- `<data>` = the local data root. Images, crops, renders and scripts stay in `<data>/bench1/` (photo crops are from
  CC BY-SA 4.0 Mapillary images; not in the repository). This file holds only text and numbers.
- One reader (Claude Opus, by eye). FINAL 8.2 asks for two independent readers before any reading is used as a gate:
  every hand-read count here is a dev reference, not a frozen label set.

## 1. Executive summary
- The benchmark building is the Pendry hotel building on Thames Street: OSM relation 11506239 (outer ring plus one
  courtyard ring; no height or levels tags), release feature `f-o3e-default-0000000043` in the PIER-1 and FELLS-8
  releases. It is the "large pier building" of LIDAR-1 and FELLS-6 (footprint 4,430 m2). LOCAL-MEASURED.
- It has two masses: a 1914-style brick and limestone head house on the street (about 20 m to the parapet, 24 m to
  the roof monitor) and a long pier wing over the water (8 m walls, pitched roofs with dormers, flat terraces, a
  glazed atrium). The generator draws one flat 13.3 m box with 4 equal storeys and 1,005 identical windows.
- Headline errors (section 5): wall tops -6.8 m on the head house and +5.3 m on the wing (length-weighted
  |error| 4.3 m); 3.7-6.2 times too many openings per side; bay pitch 1.8 m against 5.2-6 m; 4 storey rows against
  3; 1 of 4 roof forms right; 3 of 13 listed features present. The footprint (IoU 0.91) and, in the PIER-1 build,
  the deck height next to it (within 0.02-0.23 m) are right.
- The building is a step above the box/rowhouse tier, not the top of the ladder (section 2.2). The missing
  capabilities are ranked by benefit over all tiers in section 9. The top three are: lidar massing reaching the
  facades, bay rhythm and opening density scaled to building class and wall size, and storey profiles with unequal
  storeys.

## 2. Requirements and problem
### 2.1 Goal
The user wants a building that is complex on all sides to test the general building generator. This report gives
(a) a per-side spec of what a faithful generated version must show, with evidence and labels, (b) metrics that can
be scored on any build, (c) the current output scored, and (d) the general mechanisms that are missing. No place
hacks: every shortfall is stated as a mechanism that other buildings need too.

### 2.2 Ladder of building complexity (user addendum: the Pendry is a step up, not the final boss)
| Tier | Examples | What it needs beyond the tier below | Status in the generator (DESIGN.md 15.x) |
|---|---|---|---|
| 0 | Rowhouses, LoD1 boxes, small shops | storey grid, regular bays, doors, shopfronts, cornice, stoops, per-wall grid | built (15, 15.6-15.8) |
| 1 (this benchmark) | Civic and commercial blocks: stations, post offices, banks, schools, market halls, warehouses, piers, hotels in old buildings | several masses with their own heights and roofs; unequal storeys (tall ground, mezzanine, main floor, attic); wide bays with a composed centre and ends; giant pilasters or columns; large arches; pediments and parapets above the wall top; dormers, roof monitors; a material per mass; glazed atria | mostly missing (section 6) |
| 2 | Towers with setbacks, podium plus tower, office slabs, glass curtain walls, balcony stacks | per-level footprints (setback terraces), curtain-wall facade family (mullion grid, spandrels, reflective glass), rooftop plant and crowns | missing (no curtain-wall family; lidar shells give setbacks but G gates and the facade grid limit them) |
| 3 | Curved and domed buildings: rotundas, cylinders, domes, drums, spires, turrets, curved street fronts | facades on curved or many-faceted walls with radial bays; roof primitives (dome, cone, spire, drum) | partial: facets are drawn as released; no roof primitives |
| 4 | Churches and cathedrals | part grammar (nave, aisles, transept, apse, towers), buttresses, tracery and rose windows, steep roof assemblies | missing |
| 5 | Stadiums, arenas, bridges, industrial (cranes, silos, tanks, gas holders), open frames | lattice and truss generators, open structures, non-building classes; mostly outside a facade generator | missing, likely a separate owner |
Tier assignments and examples are DEDUCED from the capabilities each needs; how many buildings fall in each tier is
not measured here (section 10).

## 3. Existing evidence and implementations (all local)
- Generator: `compiler/adapters/beamng/facade.py`, DESIGN.md 15-15.8. What exists: per-wall storey grid (15.8),
  arches by storey (15.4), oriels, balconies, pilaster bands of 4 cm, hoods, `wall_layout` facts with up to 16 bays and
  explicit bay centres (15.7), material spans per wall. Stated as not done: pediments or gables above the released
  wall top (15.4), dormers and chimneys (15.6: "need roof geometry, which the generator does not own").
- Massing: LIDAR-1 plane shells (`lidar_shapes.py`); for this building the shell fits (held-out MAE 3.78 -> 0.47 m)
  but G6 refuses it (footprint change 0.113 m2 of 4,430 m2). The G6-DESIGN work on a size-relative gate is open.
- PIER-1: deck and quay heights from lidar (opt-in), used in the `o3e_fellspoint_6` package.
- Facts already on this building (FELLS-3/4, carried by OSM key; PRIVATE class because read from CC BY-SA photos):
  brick wall (brown), cream plain cornice, stone lintels, dark grey frames, string courses, round arched windows on
  storey 1, no balconies, no shop; construction year 1920 from the city assessor (OPEN; may be a placeholder value).
- No external literature was surveyed for this report.

## 4. Benchmark spec: what a faithful version must show
Sides are named by the direction they face. "Head" = the street block (level y about -254 to -224), "wing" = the pier
wing (y about -343 to -254), "south end" = the last 6-7 m over the water. Level frame = release frame (x east, y north).

### 4.1 Evidence used
| Source | What | Label |
|---|---|---|
| OSM `<data>/raw/osm_fellspoint_2026-12-08` | relation 11506239: outer ring 29 nodes, inner (courtyard) ring 5 nodes; `building=yes`, `tourism=hotel`; no `height`, `building:levels`, `roof:*` | LOCAL-MEASURED |
| Lidar 2024-12-23 (LIDAR-1 frame, 9.5 points/m2 on roofs) | 0.5 m max-z grid, per-edge wall tops, cross-sections (`<data>/bench1/work/{lidar_measure,sides}.json`) | LOCAL-MEASURED |
| Lidar shell record (`building_shapes.json`, PIER-1 run) | 19 roof planes (15 sloped, max 33 deg), 79 roof objects, parapet median rise 0.74 m | LOCAL-MEASURED |
| MD iMAP 3-inch ortho (`<data>/raw/ortho_fellspoint_2026-12-08`, tiles r3/r4 x c2/c3) | roof plan: monitor, pitched wing roofs, hip, terraces, dormer rhythm, atrium glass, deck and gangway | read by eye; capture date not recorded here |
| Mapillary, 718 images within 130 m (`<data>/bench1/work/photos_near.json`) | nearly all on Thames Street (north). None from the water (south), none into the courtyard; one interior photo, not used | LOCAL-MEASURED (positions), photos read by eye |

Photos read (by side, camera position in the OSM-local frame relative to the building, view direction):
| Side | Image id | Date | Type | Camera, view |
|---|---|---|---|---|
| North (front) | 508689473877178 | 2018-04-08 | 360 pano | 22 m north of the front, centre; crop facing south, 110 deg |
| North | 911744179605433, 820071995586337, 3686195178153842 | 2018-04-08 | 360 pano | 21-22 m north, west/centre/east of centre (same sequence; not all cropped) |
| North + east (oblique) | 840611263207194 | 2018-04-08 | 360 pano | 37 m NE; crop facing SW |
| North + west (oblique) | 794890448066239 | 2018-04-08 | 360 pano | 39 m NW; crop facing SE (west side of the head readable) |
| North (oblique, east end) | 461312468293623 | 2018-07-22 | perspective | 28 m NE, facing west |
| North (oblique, west end) | 2931105843844575 | 2020-01-22 | perspective | 38 m NW, facing east |
| West wing | 302520528139314 | 2020-01-20 | perspective | about 50 m west across the water, facing SSE |
| East side | 1381477322252012 | 2018-04-08 | 360 pano | 84 m east: building hidden by other buildings (not usable) |
| South, courtyard | none | | | NOT EVALUABLE from photos |

### 4.2 Massing and roof (lidar unless stated)
| Part | Spec | Label |
|---|---|---|
| Whole | outer ring 5,169 m2, courtyard 739 m2, net 4,430 m2; base z 1.55 | LOCAL-MEASURED |
| Head | about 46.5 m (E-W) x 29 m (N-S); wall tops 20.4-23.6 z = 18.8-22.0 m above base (west and front higher than east); flat roof at z 22.0-22.5 with a raised central roof monitor to z 25.5 (24 m above base); parapet | LOCAL-MEASURED (heights), ortho read (monitor) |
| Head front top | central attic with a low triangular pediment and a carved cartouche; end pavilions rise as attic blocks | photos 508689473877178, 461312468293623 |
| Wing | about 42 m wide; outer walls 8.1 m above base (z 9.6); outer roof slopes rise about 5.2 m over 8 m (about 30-33 deg) to z about 14.5; flat inner terraces at z 13.2-13.6; courtyard walls about 12 m; dormers on the outer slopes | LOCAL-MEASURED (section at y -300), ESTIMATE (slope) |
| South end | wall tops z 9.2-10.5 (about 8 m), lower centre z 5.6-7.6; the two pitched roofs join in a hip at the south (ortho) | LOCAL-MEASURED, ortho read |
| Courtyard | not an open hole to the deck: lidar returns at 9-16 m over 558 of 739 m2; the ortho shows a gridded glass roof over at least its north part with trees below | LOCAL-MEASURED; glass roof HYPOTHESIS-strength reading of the ortho |
| Waterfront | stands on the pier deck: deck z 1.85 (west ring 1-4 m out), 1.73 (east), 2.69 (south plaza, furniture included); promenade on both long sides; gangway to a floating dock on the east; pool on the deck south of the building (ortho) | LOCAL-MEASURED (deck), ortho read |

### 4.3 Facades per side (photos by eye; one reader)
| Side | Storeys / rows | Bays and openings | Special elements | Materials | Label |
|---|---|---|---|---|---|
| North (head front) | 3 window rows: ground, mezzanine, tall main floor; then entablature, attic, pediment. Proportions ESTIMATE: ground zone (ground + mezzanine) about 7.5 m, main floor about 9.5 m, entablature and parapet about 3 m | 9 bays, symmetric: outer bay (tall round-arched window), pavilion bay (aedicule window over a small square mezzanine window over a door), 5 central bays between 6 giant columns (round-arched tall windows; two hidden by banners, DEDUCED arched), mirrored. Ground: one portal arch spanning about the 5 central bays (span ESTIMATE 14-17 m, single rectified view), 2 doors, 2 windows. About 16 openings | giant columns in antis (6), aedicule surrounds (2), portal arch with glazed infill, cartouches/shields on the ground storey, keystones, modillion cornice, central pediment, projecting end pavilions | red-brown brick; limestone (cream) columns, cornice, trim, base | photos above |
| West (head) | 3 rows as north | 5 bays: 1 in the end pavilion, 4 under a low pediment; per bay: tall ground window, small square mezzanine window, tall round-arched main-floor window. 15 openings | pediment on the side, string courses at the ground/mezzanine line and at the arch springing, stone base, pilasters at the pavilion | brick, limestone bands | photo 794890448066239 (crop) |
| East (head) | DEDUCED as west (backlit, 2048 px pano) | DEDUCED 5 bays, 15 openings | as west | as west | low confidence |
| West (wing) | 2 wall storeys (about 4 m each, ESTIMATE) + 1 roof storey of dormers | about 16-17 bays at 5.5-6 m (ESTIMATE: ortho dormer rhythm, one oblique photo); per bay one large multi-pane window per wall storey and one dormer: about 48-51 openings | piers or pilasters between bays, a railing along the eave (terrace), stone plinth on the deck edge | light buff masonry or painted concrete; dark grey pitched roof | photo 302520528139314 + ortho |
| East (wing) | DEDUCED as west | ortho dormer rhythm as west | as west | as west | DEDUCED |
| South end | lidar: about 8 m, lower centre | NOT EVALUABLE | NOT EVALUABLE | NOT EVALUABLE | no photos |
| Courtyard (4 walls) | about 12 m walls under a glass roof | NOT EVALUABLE | atrium | NOT EVALUABLE | no photos |

## 5. Metrics and the current output
Builds scored: `<data>/out/pier1/beamng` (`o3e_fellspoint_6`, PIER-1) and `<data>/out/fells8` (`o3e_fellspoint_5`).
The facade layouts of this building are the same in both except the storey base z0 (1.6338 vs 1.6258), so every
facade metric is the same; only the deck metric differs. Numbers: `<data>/bench1/work/{layout_beamng,sides,
lidar_measure,pkg_pier1,pkg_fells8}.json`. Bars are ESTIMATE starting values, to be fixed before a later build is
scored and never lowered afterwards.

| # | Metric (how) | Reference | Current (pier1) | Bar (ESTIMATE) | Result |
|---|---|---|---|---|---|
| M1 | Footprint IoU: released outer ring vs lidar cells above z 4.5 within 6 m (0.5 m cells) | lidar | 0.911 (release-not-lidar 28 m2; lidar outside ring 284 m2: cornices, gangway, edge cells) | >= 0.90 | pass |
| M2 | Courtyard state: open / covered | ortho + lidar | open to the deck | covered where the lidar shows a roof | fail |
| M3 | Wall-top height per part, length-weighted error (lidar median in a 0.75-2.5 m inward band per edge >= 3 m) | lidar | head -6.82 m (13.3 vs 20.2 m above base); wing outer walls +5.26 m; south end +5.53 m; courtyard +1.21 m; all edges 4.28 m | <= 0.5 m per part | fail |
| M4 | Roof surface MAE vs lidar, held-out cells (LIDAR-1 method) | lidar | 3.78 m (released LoD1 kept); the refused shell scores 0.47 m | <= 0.5 m | fail (gate, not the fitter) |
| M5 | Roof form per part (head flat + monitor, wing pitched + terraces, south hip) | lidar + ortho | flat everywhere: 1 of 4 forms (head flat) | 4 of 4 | fail |
| M6 | Window rows per side (exact) | photos | 4 rows on every side; reference 3 (N, W head), 2 + dormers (W wing) | exact on every evaluable side | 0 of 3 read sides |
| M7 | Openings per side, generated / reference | photos + ortho | N 99 / about 16 = 6.2; W head 60 / 15 = 4.0; E head 56 / 15 = 3.7 (DEDUCED ref); W wing 204 / about 50 = 4.1; E wing 216 / about 50 = 4.3 (DEDUCED ref); south 74 / NOT EVALUABLE; courtyard 300 / NOT EVALUABLE | 0.8-1.25 | fail on all read sides |
| M8 | Bay pitch per side, median centre-to-centre | photos + ortho | 1.73-1.85 m on every wall; reference about 5.2 (N), 5.5 (W head), 5.5-6 (wing) | median error <= 0.3 m (AUTO_FACTS bays bar) | fail (-3.4 to -4.2 m) |
| M9 | Feature checklist, present on the right side (13): portal arch, giant columns, end pavilions, aedicules, central pediment, side pediments, modillion cornice, string courses, stone base, round-arched main-floor windows, dormers, roof monitor, atrium glass roof | photos + ortho | string courses (3 bands), a plain cornice, round heads on storey row 2 (on every side, rowhouse-sized): 3 of 13 | >= 10 of 13 | fail |
| M10 | Material per part (head brick + limestone trim; wing light masonry; wing roof dark metal/slate pitched) | photos + ortho | brick_brown with stone trim everywhere: 1 of 3 parts | 3 of 3 | fail |
| M11 | Deck height next to the building, package top surface minus lidar, rings 1-4 m out (W, E, S) | lidar | pier1 -0.14, -0.02, -0.23 m; fells8 -1.19, -0.57, -1.95 m | <= 0.15 m | pier1 pass W/E, S marginal (plaza furniture in the lidar ring, HYPOTHESIS); fells8 fail |
| M12 | Symmetry of the north front about its axis (openings mirrored within 0.3 m) | photos | not scored: the generated front is split into 5+ wall segments with doors on 4 of them; reference symmetric | mirrored | not scored |

Generated record (LOCAL-MEASURED, `facade_layouts.json`): floors z0 1.63, ground 3.77 m, 3 upper storeys of 3.06 m
(top 14.89, base 1.55); 37 wall segments (18 of them under 1.7 m long); 1,005 windows (median 0.84 x 1.96 m, one module),
267 with round heads on storey row 2; 4 doors (north, 1.15 m); 116 bands (string courses and cornice); no arches over
openings wider than a window, no columns, no pediment, no dormers, no roof elements.

Renders (flat-colour software splats, NOT the game; `<data>/bench1/img/render_pier1/`, `render_fells8/`): front,
NW and NE obliques, west wing from across the water, south from the water, east from the water, top. Side-by-side of
the north front: `<data>/bench1/img/pair_north.png`. What they show: a uniform 4-storey brick box with rows of small
windows on every side, an open courtyard, a flat dark roof; the real head house is about 1.5 times taller with
three composed tiers, and the real wing is lower, lighter and has a pitched dormered roof.

### 5.1 What cannot be measured yet
- South end and courtyard facades: no imagery (NOT EVALUABLE). The east walls only DEDUCED from symmetry.
- Storey heights and opening sizes in metres: no registered pose for these panoramas was checked here (REG-1 accepted 15 of 32 panoramas elsewhere),
  and no facade lidar density; FINAL 8.2 says metric opening gates are NOT EVALUABLE without an independent metric
  reference. Proportions above are ESTIMATE from one view (about +-1.5 m).
- Colours (CIEDE2000) without calibrated photos; ornament depth (capitals, modillions, cartouches) beyond presence.
- Courtyard roof extent: the lidar mixes glass, frame and trees.
- Inter-reader agreement: one reader only.
- Photo dates 2015-2020 vs lidar 2024: later changes not checked.

## 6. Where the generator falls short, and the general cause (DEDUCED from the record, DESIGN.md and the metrics)
1. **Massing.** One flat extrusion at 13.3 m: OSM has no height tags, so the release uses its fallback; the lidar shell
   that fixes both the 20 m head and the 8 m wing walls is refused by an absolute footprint-change gate (G6). General
   cause: large buildings fail an absolute area gate; untagged buildings get one height. Also the FELLS-6 residual: a
   wall segment whose top changes along its length gets one median eave (here the north front's pavilions and centre).
2. **Storey grid.** Four equal storeys from style defaults (3.77 m + 3 x 3.06 m), filled to the eave. No storey types
   (mezzanine, main floor, attic) and no link between storey height and building class. A 20 m civic front and an
   8 m warehouse wall both need fewer, unequal storeys.
3. **Opening density and size.** One window module (about 0.85 x 2 m at 1.8 m pitch) on every wall of every length.
   General cause: the bay and window module is the rowhouse module; nothing scales bays and openings to building
   class, wall length or storey height. The `wall_layout` fact can set bays (0-16) per wall, but nothing infers them,
   and 16 bays is below the wing's about 17.
4. **Composition.** Bays are a uniform row, not a composed front (centre bay group, end pavilions, symmetry about an
   axis). Short release facets (18 walls under 1.7 m from the outline jogs) each get their own fit; the 4 doors land on
   4 separate north facets, not on a composed centre.
5. **Large openings and orders.** Arches are only heads on window-sized openings; no multi-storey, multi-bay arch, no
   arcade; pilasters are 4 cm bands; no columns, entablature profile, aedicule or rustication.
6. **Above and on the roof.** No pediment or gable above the wall top (stated not done in 15.4), no parapet object, no
   dormers, monitors or chimneys (15.6: the generator does not own roof geometry), no glazed roof over a courtyard.
7. **One appearance per footprint.** Family, material and observed facts apply to the whole building, so the light
   pier wing gets the head house's brick and its round-arched storey; parts with different use and age are not split.
8. **Waterfront.** Fixed by PIER-1 for deck height (M11); the release still has no class for a covered atrium.

## 7. Cross-system dependencies
- Massing (items 1, 6) belongs to the shape rung (`lidar_shapes.py`, gates G1-G8, G6-DESIGN) and the compiler release,
  not facade.py. Roof elements need an agreed owner for roof geometry (DESIGN.md 15.6 note).
- Parts (item 7) could come from lidar height zones, from OSM `building:part` where mapped, or from a wall-top
  change rule; none is decided.
- Photo facts are PRIVATE class (share-alike unresolved, FELLS-3/4); anything learned here stays a capability, not data.

## 8. Acceptance for a later build (set before running)
- The metric set M1-M12 is run with the scripts in `<data>/bench1/scripts/` (b1_lidar, b1_sides, b1_layout, b1_pkg,
  b1_render) on any new package; references are frozen as written in section 4 (one reader; a second reader of a
  different family should label sections 4.3 N, W-head and W-wing before the bars become gates).
- Tier-1 pass on this building: M1, M3 (<= 0.5 m per part), M4 (<= 0.5 m), M5 4/4, M6 exact, M7 within 0.8-1.25 on
  read sides, M8 <= 0.3 m, M9 >= 10/13, M10 3/3, M11 <= 0.15 m.
- Overfitting guard: a change counts only if it also holds on a held-out set of tier-0 and tier-1 buildings that no
  designer looked at (FINAL 8.2 grouping rules), with no tier-0 regression (openings per 100 m2 of exposed wall, the
  FELLS-6 A3 count, and Rotterdam identity where the change is opt-in). Place constants are refused.

## 9. Recommendations: missing general capabilities ranked by expected benefit across tiers
Benefit = (share of buildings affected, all tiers) x (size of the visible error it removes). Shares are DEDUCED or
ESTIMATE unless a number is given.
| Rank | Capability (general mechanism) | Tiers | Evidence of reach | Fixes here |
|---|---|---|---|---|
| 1 | Lidar massing that reaches the facades: per-part heights and pitched roofs admitted by a size-relative gate; split a wall where its top changes (per-section storey grid) | 0-4 | Fells: 541 of 1,179 buildings corrected by shells, held-out MAE 1.65 -> 0.23 m (LIDAR-1); 7 buildings held back by G6 alone (FELLS-6) | M3, M4, M5 |
| 2 | Bay rhythm and opening module scaled by building class, wall length and storey height (wide bays, bigger openings), plus composition: axis symmetry, centre bay group, end bays | 1-2, and large tier-0 walls (warehouses, schools) | every non-residential wall; here openings 3.7-6.2x too many | M7, M8, M12 |
| 3 | Storey profiles with unequal storeys (tall ground, mezzanine, main floor, attic) chosen from wall height and class | 0 (commercial ground floors) to 2 | every wall over about 10 m and every shop ground floor | M6 |
| 4 | Roof-attached elements with a roof owner: parapets with copings, pediments and gables above the wall top, dormers, chimneys, roof monitors | 0-4 | Fells lidar: 765 dormer-sized and 1,106 chimney-sized objects, parapets on 177 buildings (LIDAR-1, measured only) | M5, M9 |
| 5 | Building parts: own family, material, storey profile and facts per part (from lidar height zones, OSM parts or a wall-top change) | 1-4, and tier 0 rear wings | composite and extended buildings; here head vs wing | M10, M9 |
| 6 | Glazed and curtain-wall families: curtain walls (mullion grid, spandrels), glazed roofs and atria | 2 mostly, some 1 | downtown offices; covered courtyards | M2 |
| 7 | Large openings: multi-bay and multi-storey arches, arcades, loggias, recessed entrances | 1, 4 | stations, markets, civic fronts, arcaded streets | M9 |
| 8 | Relief orders: columns and pilasters with depth, entablature profiles, aedicules, rustication, quoins | 1, 4 | historic civic and commercial cores | M9 |
| 9 | Non-planar walls and roof primitives: curved walls with radial bays, domes, cones, spires, drums | 3, 4 | landmarks; few per city but very visible | (none here) |
| 10 | Structural generators: trusses, lattices, open frames, tanks and silos | 5 | stadiums, bridges, industry; likely a separate owner | (none here) |
Ranks 1-3 also improve tier-0 buildings; ranks 6-10 mainly serve higher tiers. This ranking is not measured across
cities; section 10 names the count that would test it.

## 10. Unresolved questions
- Tier shares: how many buildings per tier in Fells Point and Rotterdam (a classification by height, footprint,
  OSM tags and lidar roof complexity would estimate it). Not done here.
- Who owns roof geometry (shape rung or facade generator) for rank 4.
- Whether the courtyard roof is fully glazed or partly open (needs a better ortho read or an independent source).
- South end and courtyard facades: need photos from the water or the atrium (a new capture or an open source with
  water-side coverage; none found in the local data).
- Second reader for section 4.3 (FINAL 8.2).

## 11. References (local)
- `compiler/adapters/beamng/DESIGN.md` 15-15.8; `handoffs/{FELLS-4,FELLS-6,FELLS-8,LIDAR-1,PIER-1,REG-1}-final.md`;
  `research/places/auto2/FINAL.md` 8.2; `research/places/LIDAR_USES.md`.
- Data (local, untrusted inputs read with `python -I`): OSM extract `raw/osm_fellspoint_2026-12-08` (ODbL);
  Mapillary `raw/mapillary_fellspoint_2026-12-08`, `raw/mapillary_fellspoint_north_2026-12-08` (CC BY-SA 4.0);
  USGS 3DEP lidar via `derived/lidar1_2026-12-08/work/frame.npz`; MD iMAP 3-inch ortho
  `raw/ortho_fellspoint_2026-12-08` (State of Maryland, attribution required).
- Scripts and outputs: `<data>/bench1/scripts/`, `<data>/bench1/work/`, `<data>/bench1/img/`.

## Addendum 2026-12-09: owner-supplied reference views (hand-read, one reader)

The project owner supplied four phone screenshots of Apple Maps Look Around views of the north (Thames St) front and its east corner. They are kept only
in the private data directory and are used for reading features, never as texture or training data (Apple's terms; image policy: measurement only). What they add or confirm
(LOCAL-MEASURED by eye, ESTIMATE for sizes):

- The ground-storey portal is one large round arch with radiating brick voussoirs (a header-course ring) under a stone string course, with a fully glazed infill and a second glazed
  storey visible through it to the courtyard behind. The arch is far wider than any window: it spans the central bays and is the entrance. It confirms the "portal arch" item (M9 feature 1).
- Above the arch, the first-floor bays are tall round-arched windows with multi-pane steel/dark frames, separated by full-height columns with capitals (the "giant columns", confirmed), each
  window with its own iron balconette at the sill line, set on a continuous stone cornice/string band. The columns stand clear of the wall face (an open order), not flat pilasters.
- End pavilions have square windows over a stone aedicule surround; the corner carries a stone bracket (console) under the cornice; brick is laid in banded courses with stone shield
  plaques (cartouches) and keystone blocks on the ground storey. Banners and flagpoles hang on the columns (removable detail).
- The head front reads as symmetric about the arch. The east return shows a low pediment above the cornice and a smaller door and window set in the brick base.

## Addendum 3 (owner reference views, 2026-12-10): Broadway Square pavilion and plaza
Source: two owner screenshots (aerial and street-level). The images are third-party imagery and stay only in the local private data dir (`<data>/bench1/user_refs_broadway_square`); this text is the owner's description plus our reading (labels: OBSERVED = owner view; DEDUCED = our reading).
- OBSERVED: the small market pavilion at the south end of the square is NOT a plain box. It has a hipped roof with standing-seam metal covering, a small louvered cupola on the ridge, deep overhanging eaves carried on curved timber brackets, white painted trim, a pale (cream) brick base course with a darker stone plinth, a row of small-paned transom windows, and shuttered service openings.
- OBSERVED: the whole square and the surrounding sidewalks are paved in RED BRICK (not grey concrete); the block is mostly red brick. Edging stone strips, steps along the south side, rows of trees in tree pits, a rectangular water feature (reflecting pool/fountain), lamp posts, bollards and benches.
- DEDUCED: the street surfaces around the square look like stone-textured paving (possibly setts) with angled parking bays marked on both sides of the south-north street; to be checked against lidar/OSM tags, not asserted.
- Checks to add: (1) pavilion roof reads as a hip with cupola, not a gable/box; (2) paving material over pedestrian areas is red brick from tags/evidence; (3) plaza furniture and water feature present as measured facts, not decoration.
