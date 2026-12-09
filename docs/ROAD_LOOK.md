# ROAD-1: road and ground look at driver height (design note)

Opt-in flag `run.py build ... --road-look [STYLE]`. Owner: `compiler/adapters/beamng/road.py`. It is section 21 of
`compiler/adapters/beamng/DESIGN.md`. Labels follow AGENTS.md.

## 1. What hurts realism most (DEMO-33 shots, release da5521ef)
The shots are `shots_demo33`, cameras 1-10 at 1.2 m eye height.

1. **No kerb anywhere.** Asphalt meets paving in one texture seam, with no kerb stone, no gutter and no edge line.
   - LOCAL-MEASURED: within 30 m of the route, 2545 m of road edge meets footway paving. The height change across it
     is median 2 mm (p10 -1, p90 5 mm).
   - Kerb-face area of all road and footway features together: 0.4 m2.
   - So the release is flat at every kerb, and nothing at the edge tells the eye "street".
2. **Paving runs on world axes.** `mesh.corner_uvs` is planar in world X/Y, so block rows run diagonally to any kerb
   that is not north-south or east-west. Visible in cam01 and cam07.
3. **Large plain asphalt.** No gutter grime, no edge dirt (cam02 and cam08). Wheel-track wear would help too, but needs
   soft blending. That would need a second UV set or a detail map, and both are unverified in game (DESIGN.md 18.3),
   so it is not done.
4. **Markings.**
   - Only 40 m of edge line lies within 15 m of the route. That is the release's own decision (boundary states
     "unknown-convention" or "none" for NL erftoegangsweg), so it is not changed here.
   - The adapter drops all 39 released arrow symbols: `Release.marking_runs` keeps lines only. That is an adapter gap.
   - Lane-arrow symbols are rendered under the flag.
5. Asphalt albedo is plausible and is left alone: linear luminance 0.172, against 0.331 for the paving.

## 2. One mechanism per concern
| Concern | Rule (one owner: road.py) |
|---|---|
| Where kerbs are | Boundary edges of the released carriageway surface: up-facing triangles of class `road`, inside `CORRIDOR_M` of the route. An edge used once is a boundary edge. It is dropped if carriageway is found 5 cm outward, which is a seam between road features. |
| What is beside the edge | A probe 0.10 m outward, then 0.30 m, finds the nearest released surface in height. Its class and material go through `NEIGHBOUR_RULES` (first match wins) to `kerb` or `none`. No surface (slice edge), road, water and buildings give `none`. Counted per label. |
| Kerb step | dz = neighbour minus edge height. Below `FACE_MIN_DZ_M`: flush, top band only. From there up to `FACE_MAX_DZ_M`: also a vertical kerb face, visual only, which fills the released step (the face follows the collision). Above that it is a wall or quay, so no kerb (counted). |
| Kerb band | Lies on the neighbour side of the edge, `top_w` wide, lifted `LIFT_KERB_M` above the delivered collision floor (sampled per vertex). |
| Gutter band | Lies on the carriageway side, `w` wide, lifted `LIFT_GUTTER_M`. Only on stochastic sets (asphalt family, concrete). On a patterned carriageway (setts, Belgian block) the joint pattern would break at the band edge, so there is no band there. |
| Style | One table, `STYLES`: kerb kind, top width, stone lengths, albedo, gutter kind and width. `COUNTRY_STYLE` picks it from the release's lane-table `country` (majority). `--road-look STYLE` overrides it. An unknown name refuses the build. |
| Paving direction | For a paving set (paving_block, paving_brick_red, open_paving), UVs are rotated per feature. The angle is the length-weighted direction of the kerb edges that the feature touches (doubled-angle mean). Otherwise it is the feature's own principal axis when it is elongated (eigenvalue ratio at least 3). Otherwise world axes, as before. |
| Arrows | `Release.marking_symbols` gives closed outlines. These are ear-clipped and draped like the line markings (run z + `MARKING_LIFT_M`). A non-simple or non-finite outline refuses the build. |

## 3. Invariants
- **R1 Collision is untouched.** Everything here is visual (kerb faces too). The route floor report does not change.
  The flag turns the lane check on, which covers all added triangles, so `run.py check --obstruction` must pass.
- **R2 Default output is byte-identical.** Without the flag, road.py is never called (the test makes it raise).
- **R3 Determinism.** Edges are sorted. Stone tints and grime come from seeds of the style and set names. PNGs are
  written with fixed settings.
- **R4 Licence-clean.** Textures are derived only from the CC0 sets under `raw/materials` (kerb_stone = Concrete046,
  asphalt, concrete) and their manifest sha256 is checked. If a set is missing, a procedural fallback is used and
  recorded. Nothing is downloaded.
- **R5 Generic.** Nothing names a city. Country comes from released data, the style from one table, and the neighbour
  kinds from release classes. Fells Point (US) would use `concrete_curb_gutter` by country, or `granite_curb` by flag.

## 4. Failure cases
- Non-conforming road features (T-junctions, overlapping primitives) are dropped by the 5 cm seam probe.
- A branching or non-manifold boundary: the walk stops at a branch, and the next chain starts there.
- A chain shorter than `MIN_CHAIN_M` is dropped (counted).
- A vertex with no collision floor below it splits the strip.
- At a sharp corner the mitre is clamped to 2x.
- A self-overlapping offset at a concave corner is the same material at the same lift. That is acceptable: the
  bands are narrow (0.15-0.5 m) and corner radii are metres.
- A missing texture set gives a procedural fallback (reported). An unknown style or a bad symbol refuses the build.
- Z-fighting: the lifts are 0.8 cm (gutter) and 1.2 cm (kerb). Markings and paint (2 cm), covers (1.5 cm) and rails
  (2.5 cm) stay above them.
- At the inner edge of the gutter band, the band's grain is not the road's grain. The grime profile reaches 1.0
  there, but the road's macro brightness field (daylight, plus or minus 10 %) is not in the band. A faint line can
  show where that field is far from 0. This is a residual; a second UV set would remove it.

## 5. Labels
- Kerb top widths, stone lengths, gutter widths, albedos and the face thresholds are ESTIMATES (typical NL
  trottoirband 13/15 and 1 m stones; typical US curb and 0.45-0.6 m gutter pan).
- Grime, stone tint and granite speckle are INVENTED.
- Where a kerb is: DEDUCED from released surfaces.
- That Rotterdam streets have a raised kerb that the release flattened is OBSERVED in street photos generally, but not
  measured here. Real kerb steps need the compiler to model kerb heights in collision (follow-up, not the adapter).

## 6. Acceptance
- Tests: `compiler/tests/test_road1.py`, synthetic. They check:
  - kerb and gutter on the correct sides, lifted on the floor;
  - a kerb face only where the release has a step;
  - no kerb at a seam between road features, nor at the slice edge;
  - an unknown style refuses;
  - the paving angle follows a 30 degree kerb;
  - an arrow is triangulated with the same area, and a bad outline refuses;
  - the build without the flag is byte-identical with road.py made to raise;
  - the build with the flag passes the package check including obstruction;
  - output is deterministic.
- Real build: `out/road1`, the demo33 flag set plus `--road-look`. The package check passes, including obstruction.
  Generated textures were rendered to PNG and inspected.

## 7. Results (LOCAL-MEASURED, `out/road1`, 2026-12-08)
- Style `concrete_kerb`, chosen from the release lane tables (country NL).
- Edges and strips:
  - 9429 m of kerb band and 9429 m of gutter band in 67 chains (19 chains under 1 m dropped).
  - 8.9 m of kerb face: the release is flush almost everywhere.
  - Edge lengths per neighbour are in `build_report.json` `road_look.edges_m`: footway paving 6373 m, grass 1388 m,
    verge soil 965 m, red cycle track 435 m, no surface 463 m, seams between road features 40 m.
- Paving: 279 features turned (192 by their kerb, 87 by their long axis).
- Arrows: all 39 released arrow symbols are drawn; none was refused.
- Package check:
  - References OK. Route floor lines are identical to demo33: 0 gaps, 0 steps, max dz 4.5 / 7.5 / 11.1 mm.
  - Obstruction passes with 0 hits.
- Geometry inspected in top-down renders of the package DAEs around cam01 and cam07: kerb outside, gutter inside,
  following curves and corners.
- Textures inspected as PNG next to the packaged asphalt and paving maps:
  - the kerb shows 1 m stones with joints and a darker arris;
  - gutter brightness falls from 113 (inner edge) to 99 (at the kerb); the packaged asphalt mean is 115.
- Not yet seen in game. See the README "Road look" section for what to check.

## 8. ROAD-2 (in-game report demo35; follow-up)
**8.1 Lane arrows: present, all off route (LOCAL-MEASURED; release da5521ef, package demo35).**
- All 39 release arrows are in the package. Every triangle of every arrow matches a triangle of
  `o3e_v_marking_white` within 0.1 mm. They are up-facing (counter-clockwise) and 2 cm above the outline.
- The interior is at least 3.4 mm above the collision floor. The outline is draped at its vertices only, so the
  surface bulges up to 16.6 mm above the chord.
- None lies near the route. The nearest is 84 m from the route lane, at the far end of Willemsplein (s 751). Groups
  sit at 86-94, 117-125, 155-173, 209-217, 231, 467, 538 and 616-621 m.
- At 1.2 m eye height, paint more than 80 m away at a grazing angle, mostly behind buildings, cannot be seen. They
  are not buried, culled or wrong-facing; they are simply off route.
- The release puts arrows only on roads with OSM `turn:lanes`. The route's own roads have none.
- Hardening: `symbols()` now raises an arrow so that its interior keeps the full lift above the released carriageway.
  It samples triangle centroids and edge midpoints. The report records `raised_to_clear_surface` and
  `nearest_to_route_lane_m`.

**8.2 cam06 frame rate.**
- Visual geometry within 250 m ahead of cam06 (DAE nodes, LOCAL-MEASURED):
  - demo33: 185 nodes, 575k triangles;
  - demo35: 201 nodes (+16, of which 16 are road materials) and 592k triangles (+17k road, -1k facade).
- So ROAD-1 added about 9 % of draw nodes and 3 % of triangles in that view. That can explain a few percent, not 21 %.
  In the same session cam03 rose 11 %, and the background load and the building content differed (HYPOTHESIS: most of
  the -21 % is not the road look).
- Cheap reduction done: kerb and gutter are now ONE atlas material per style and carriageway set (`ATLAS_V`). That
  halves the road nodes per tile. The build path is also faster: one corridor test instead of one per mesh.
- Not possible from road.py: no shadows for these flat bands. That needs a Material field written by
  `level.material_json` (`castShadows`, HYPOTHESIS that the engine honours it).

**8.3 Setts / Belgian block.**
- The Fells Point release (generic profile) keeps the OSM tag on every road feature, as attribute `osm_surface`
  (OBSERVED). It also records `osm_highway`. Its material is only "paved" (paving_block), because the palette has no
  sett.
- road.py now reads these attributes from `features.arrow`:
  - `osm_surface` in sett / cobblestone / unhewn_cobblestone gives a sett overlay;
  - bricks / brick gives a brick overlay (CC0 paving_brick_red).
  - The overlay copies the carriageway's own triangles, 5 mm up, with UVs along the feature's long axis.
  - The sett texture is procedural: granite courses across the road, blocks 0.20-0.30 m, 1.2 cm dark joints, rounded
    worn tops (INVENTED pattern, ESTIMATE sizes).
- Patterned carriageways get no gutter band, pan or grime.
- Also from these attributes:
  - Roads whose `osm_highway` is a walk or cycle type (WALK_HIGHWAYS) count as footways. The generic profile puts
    footways in class `road`; without this they were treated as carriageway and got no kerb.
  - When the release has no lane tables, the country comes from the frame datum (`DATUM_COUNTRY`: NAD83(2011) gives
    US).
- LOCAL-MEASURED on the Fells Point release (RoadLook run directly; no level yet):
  - 22 sett features and 10.8k overlay triangles;
  - 10.7 km of kerb;
  - 166 paving features aligned;
  - style chosen by datum: `concrete_curb_gutter`. The user's granite curbs need `--road-look granite_curb`.
- Better than an overlay (for FELLS-1, who owns build.py) is a hook in `_add_feature_visual`: ask
  `rl.surface_look(fid)` and use that material instead of the released one, with no duplicate triangles. The
  overlay was chosen because it needs no change outside road.py.
- What a release should carry so that no adapter rule is needed: a palette entry per surface (sett, brick pavers,
  concrete pavers) in materials.json, assigned from `osm_surface`, or from BGT `fysiek_voorkomen` in NL.
  - Rotterdam: 71 carriageway pieces, 221 parking bays and 7 tram-bed pieces are BGT "open verharding" (element
    paving). The release renders them as asphalt. This is NOT changed here: BGT does not say whether the paving is
    clay brick or concrete block, so the colour would be a guess.

**8.4 ROAD-2 build (LOCAL-MEASURED, `out/road2`).**
- Same flags as `out/road1`, with the current road.py.
- Results:
  - one edge material, `o3e_v_road_edge_concrete_kerb_asphalt`, with 83.5k triangles (kerb, face and gutter);
  - visual DAE nodes 1031 for the whole level (demo35 had 1050). Within 250 m ahead of cam06: 8 road nodes (demo35
    had 16), same road triangles;
  - 39 arrows, 10 of them raised to clear the surface, the nearest 84.2 m from the lane;
  - route floor lines identical to demo33 and demo35. The build's package check passes, with obstruction and 0 hits.
- The atlas was rendered against the packaged asphalt and paving. The look is unchanged from ROAD-1.

## 9. FELLS-2 (surfaces as a swap; ground; kerb fit)
Design note: `compiler/adapters/beamng/DESIGN_FELLS2.md`. In short:
- The 8.3 overlay is replaced by the material swap: `RoadLook.surface_parts` decides each released road, footway
  and unclassified-ground triangle once; build.py draws it once with that material. Sett and brick now apply to every
  tagged feature of the release, not only the route corridor.
- Walk and cycle ways: the OSM surface tag (OBSERVED) picks the material; untagged ways and unclassified ground in a
  built-up area take a country default (US: concrete sidewalk panels; INFERRED). Red cycle asphalt is kept only in NL.
- Kerb atlas: a gutter set whose repeat does not divide the kerb period is fitted with whole repeats, the grain scaled
  by at most 15 % (`granite_curb`, 6.0 m, over a 1.1 m asphalt set: 5 repeats, scale 1.091). Before, the build stopped.

## 10. Data-file overrides and measured colours (FELLS-5, `--waterfront`)
- `RoadLook(..., overrides=)` takes surface decisions from a data file (compiler/adapters/beamng/DESIGN_FELLS5.md):
  a walk feature by OSM key, unclassified ground by polygon (first polygon wins), each with the file's own label.
  They are applied before the rules of section 9; without the option nothing changes (byte-identical).
- A ground polygon declared as the adjoining carriageway's own surface (e.g. setts up to a building front) is a seam,
  not a kerb edge: no kerb band there (`edges_m` "continues as the same surface (data file), no kerb").
- Measured colours (`surface_colours`, linear albedo from photo patches, LOCAL-MEASURED / ESTIMATE): the sett, brick
  and sidewalk looks are then drawn by `varied_maps` (2048 px over `VARIED_SCALE` base periods, patches, per-stone or
  per-panel tone, micro relief) with their mean matched to the measurement; the kerb stone band likewise; the
  asphalt set file in the package and the asphalt gutter grime are scaled by the same factor.
- Not done: wear along wheel paths (needs a per-vertex mask or a second UV set).

## 11. Released curb walls (FELLS-6)
- A release with curbs (KERB-1, class `kerb`: vertical walls on every carriageway | raised-walk edge) already has the
  step the visual kerb face (section 3, 3-30 cm rule) was made to fill. Both were drawn in the same plane: coplanar
  faces flicker in the game. Rule, in `RoadLook.strips` (one owner of the drawn kerb): where the base line of a
  released vertical `kerb` triangle lies within about 0.1-0.2 m of the edge (`_wall_cells`, 0.1 m cells, dilated by
  one), no face is drawn; the released wall stays (its own material) and the kerb top band and gutter are drawn as
  before. Report `strips.face_released_kerb_m`. A release without class `kerb` takes the old path unchanged.

## 12. A step that reads, and polygon edges that follow the polygon (FELLS-7)
In-game report on `o3e_fellspoint_4` (handoffs/FELLS-6-gametest.md): the released 8-19 cm curb step reads as a thin
line from the driver's seat; a brick ground polygon has a stair-stepped edge (2-4 m steps).

**12.1 Curb walls (release class `kerb`).** Before, the released walls were drawn with the release's concrete and
planar world-XY UVs (degenerate on a vertical face); the granite colour was only on the top band. Rule, in road.py
(still the one owner of the drawn kerb):
- `RoadLook.wall_parts` swaps every vertical triangle of a released `kerb` feature to ONE material per style,
  `o3e_v_road_kerb_step_<style>` (no copy: same triangles; collision untouched). UVs: v = height over the wall
  (0 at its foot, 1 at its top: the per-plan-point base and top heights of all released walls, `_wall_z`); u = arc
  length along the kerb chain the wall stands on, the same u as the kerb top band, so stone joints line up
  (`_wall_u`: all three corners within 0.3 m of ONE chain and an arc-length span that matches the triangle's own
  length; otherwise u runs along the triangle's own base direction; counted `kerb_walls.tris_u_*`).
- The atlas (`kerb_step_maps`, rows as ATLAS_V): face = the kerb stone of the top band (same set, stones, joints,
  measured colour), shaded x0.72 (a vertical face sees about half the sky), grimier towards the foot (x0.55 at the
  foot), a light worn arris in the top 10 % (x1.30); the second row is a dark silt / contact-shadow strip.
- Strip: `strips` draws a 6 cm strip on the carriageway at the foot of every released wall within the corridor
  (gutter lift, the strip's own rows); the gutter band of those runs then starts at -6 cm (no two bands in one
  place: the total band width is unchanged).
- Kerb top band of a release with curb walls: the road-side arris is light (x1.25) instead of dark (x0.8): a real
  step's top edge catches the light.
- All shading factors and the 6 cm are INVENTED / ESTIMATE. A release without class `kerb` (Rotterdam, older Fells)
  takes none of these paths (byte-identical).
- README: the road-look text said "the release has no kerb step here" unconditionally (generator
  `road.readme_lines`); it now says the step is real (and felt) when the release has curb walls.

**12.2 Ground polygons cut along their outline.** FELLS-5 decided each unclassified ground triangle (about 2 m) by
its centroid, so a polygon's outline was a saw tooth. `RoadLook._split_at_polygons` (only when a data file declares
ground polygons) replaces every triangle that the outline of any ground polygon crosses by the triangulated pieces
(shapely: per polygon, first polygon wins, and the rest; constrained Delaunay per piece); new corners lie on the
original triangle's plane (z and normal interpolated), so nothing moves, and a cut point on a shared triangle edge
is the same from both sides (no T-junction). The centroid rule then classifies whole pieces. Report
`ground_polygon_cut`. Visual only; the released triangle count of the swapped surface grows, its area does not
(test_fells5 now asserts area, not count).

**12.3 Brick colour.** The FELLS-5 brick colour (0.326, 0.171, 0.175) has B >= G: from above it reads salmon-pink.
Cause (LOCAL-MEASURED on the FELLS-5 patches): raw photo chroma has B/G 0.77-0.81 in all three photos; the
calibration's cross-photo per-channel white balance (setts taken as neutral; the 2018 sett patches are green-tinted)
lifted B to G. The adapter's handling (`_match_mean`: per-channel scaling of the texture to the data file's mean) is
as designed. Fix in the data, not the code: the FELLS-7 data file keeps the measured luminance and takes the
chromaticity of the CC0 brick set (a top-down capture), labelled so.

## 13. Ground decided per pocket; one level id (FELLS-8)
**13.1 Cause of the stair-stepped brick edge (game test of the FELLS-7 build).** The brick patch with the stepped
north edge was not a data polygon (FELLS-7 cut those). It was a brick FOOTWAY band (straight in the release) plus
unclassified ground that took brick by the FELLS-2 rule "continues the nearest walk surface within 4 m": nearest walk
on a 1 m raster, applied to whole ground triangles (about 2 m, from the DEM) by their centroid. Sidewalk footways meet
the band at right angles, so the nearest-walk boundary between them runs at 45 degrees and the 4 m reach ends
parallel to the band; on whole triangles both became 2-4 m teeth (DEDUCED from the release and the package at that
spot; the FELLS-7 cut did not touch this path).

**13.2 Rule.** `RoadLook._ground_pockets` decides per pocket, a connected piece of unclassified ground (triangles
joined by shared plan edges; released features, buildings and water bound it). The pocket border is probed every
0.25 m, 0.2 m outside, for the released road/walk feature beyond; where that feature changes, the change point is found
to 1e-6 m (bisection). Built-up when the area-weighted share of its triangles passes the old test. Then:
- a walk surface ground may continue that holds >= 2/3 of the walk border (ESTIMATE) is the pocket's only walk
  surface: the other walks on its border do not grow into it (this removes the 45-degree teeth at the spot);
- otherwise each bordering walk surface takes the ground nearest to its border (Voronoi of the border samples, +-1 mm
  at change points: straight lines between straight walks, leaving the border exactly at the change point);
- a walk surface reaches 4 m from its own border (the FELLS-2 NEAR_WALK_M, kept); beyond, and in pockets without a
  walk border, the country default; where the continued surface is the default nothing is cut.
Region outlines cut the ground triangles exactly (`_cut_along`, the FELLS-7 mechanism, now shared with the override
polygons). Invariant: every edge between two drawn ground surfaces is a released feature edge, a data polygon outline,
a split line or the 4 m reach line, never a triangle staircase. The per-triangle walk raster is gone; the 1 m raster
remains for the built-up share and the pattern direction of override polygons. Pattern direction: the longest
bordering feature of that surface. Visual only; collision untouched; releases without a country ground rule
(Rotterdam) take none of this.

**13.3 One level id.** `run.py --level` is the one id: `levels/<id>/`, `<id>.zip`, preview, shape paths (already so),
and now the menu title of a place route (`<place title> [<id>]`) and the README. The build fails closed if the
package or zip names another id (`check.level_identity`: zip name, single folder, member paths, `levels/<x>/`
references and same-family ids such as o3e_fellspoint_4 in a _5 package), removes package zips of another id from
the output directory, refuses an id outside `[a-z0-9][a-z0-9_]*`, and a place route without `--level`.
`run.py check --zip <zip>` checks an installed (possibly renamed) zip. The game test's collision (zip _5, folder _4)
came from building with `--level o3e_fellspoint_4` and renaming the zip afterwards.
Tests: `compiler/tests/test_fells8.py`.
