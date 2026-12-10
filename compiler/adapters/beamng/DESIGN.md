# DEMO-2: thin BeamNG.drive export adapter (design note)

Status: design for TASK DEMO-2 (decision AA: drivable Rotterdam street in BeamNG). Target BeamNG.drive 0.40.6
(build 0.40.6.0.312033, the installed game's `integrity.json` buildinfo). Labels per AGENTS.md.

## 1. Goal and boundary
Turn one EXISTING released build (read only) into a BeamNG level package with a drivable 400-800 m route, plus an
offline package check. The adapter is a CONSUMER of released products; it never imports compiler geometry code
(`compiler/real/**`), never changes product bytes, never writes into the release directory.

Inputs (released products only, decoded with `compiler/product_formats.py`, the sole decoder of the binary products):
`visual.glb`, `collision.o3col`, `features.arrow` (road centrelines for the route only), `instances.arrow` +
`assets.glb`, `materials.json`, `markings.json`. Optional, never required: CC0 texture sets under
`<data>/raw/materials/<name>/` (+ `manifest.json`, DEMO-3) and an ortho under `<data>/raw/ortho_rotterdam/`.

Output: `<data>/out/demo2/` only (never the repo; compiled geography is never committed or published):
`package/levels/<level>/...`, `<level>.zip` (same tree), `README.md` (for the tester), `route.json`,
`cameras.json`, `check_report.json`.

## 2. Root invariants
- I1 Collision authority: every collidable triangle in the package comes from `collision.o3col`, never from the
  visual mesh; visual meshes are render-only. Changing a colour/texture cannot change collision bytes.
- I2 One coordinate rule: level coordinates = release-frame local ENU metres (x = east, y = north, z = up), no
  offset, no rotation, no scale. BeamNG is right-handed Z-up, so the map is the identity (DEDUCED from the shipped
  Collada `<up_axis>Z_UP</up_axis>` and the BeamNG.Earth DAE path). glTF products are converted (x, y, z)_gl ->
  (x, -z, y) once, in `release.py`. A shape's vertices are stored relative to its TSStatic position (an integer-metre
  tile origin), so every world vertex is reproduced identically in every tile that holds a copy (seams stay closed).
- I3 Winding: a front face is counter-clockwise seen from its normal side, in both products and DAE (DEDUCED:
  glTF/ENU are right-handed, the axis map is a proper rotation; BeamNG.Earth's DAE writer documents CCW-from-+Z as
  facing up and static collision as ONE-SIDED). The adapter does NOT reorient triangles: a wrongly wound drivable
  triangle is a product defect and must show up in the check (the check counts only up-facing hits).
- I4 Water (`physics_material = water_surface`) is a fluid boundary, not a floor: it is visual-only (no collision).
- I5 Every reference in the package resolves inside the package or to nothing optional: shapeName -> existing DAE,
  DAE material symbol -> a Material whose `mapTo` matches, texture map -> existing file. Checked offline.
- I6 Determinism: same release + same optional texture inputs -> byte-identical package (sorted iteration, fixed
  float formatting, uuid5 persistent ids, zip with fixed timestamps).

## 3. Owners (one mechanism each)
| Concern | Owner | Replaces |
|---|---|---|
| Decode products | `compiler/product_formats.py` (+ a tiny glb reader in `release.py`) | nothing new |
| Axis/winding/origin | `release.py` (glTF -> ENU), `dae.py` (tile-relative vertices) | - |
| Collision meshes | `dae.py` nodes named `Colmesh-1` from o3col triangles, grouped by physics class | - |
| UVs | `mesh.py`: world-space planar by dominant normal axis, tile = `uv_tile_mm` of the material (materials.json conventions say uv0 is computed by the consumer) | - |
| Normals | `mesh.py`: smooth over up-facing faces of one material, flat for steep faces (visual only) | - |
| Materials | `level.py` `MATERIAL_MAP` (o3e material id -> texture-set name + BeamNG groundType) | - |
| Route + cameras | `route.py` from a route file of NWB wegvak IDs (IDs only, no coordinates in the repo) | - |
| Package check | `check.py`, reading only the package (never the release) | - |

## 4. BeamNG level format used (evidence)
- Layout (shipped `smallgrid`, `small_island`, read only): `levels/<name>/info.json`; scene tree as NDJSON
  `main/items.level.json` (MissionGroup) and `main/MissionGroup/<group>/items.level.json` with `__parent`;
  classes `SimGroup`, `LevelInfo`, `ScatterSky`, `TimeOfDay`, `SpawnSphere`, `CameraBookmark`, `TSStatic`;
  materials in any `*.materials.json` under the level. PUBLISHED-by-artefact (shipped files), LOCAL-MEASURED reading.
- `rotationMatrix` (9 floats) lists the object's X, Y, Z axes as rows (DEDUCED: the smallgrid camera bookmark's
  second row points from its position at the origin). `spawn.lua` spawns with `spawnRot * quat(0,0,1,0)` (180 deg about
  Z), so a vehicle faces the spawn sphere's +Y (DEDUCED; tester confirms).
- Static mesh DAE: `<up_axis>Z_UP`, `base00/start01/<mesh>`; mesh names end in a letter then a number (LOD pixel
  size); the collision mesh is named `Colmesh-1` (official doc documentation.beamng.com/modding/levels/export_dae/,
  read 2026-12-07; several collision objects share that name, ids differ). TSStatic `collisionType "Collision Mesh"`
  (the default in shipped levels) uses it. Per geometry at most 65 532 unique vertex tuples (BeamNG.Earth finding:
  16-bit importer limit; ESTIMATE of the exact bound) -> the writer splits.
- Materials v1.5 PBR (`version: 1.5`, Stage 0 `baseColorMap/baseColorFactor/roughnessFactor/metallicFactor/
  normalMap/roughnessMap/ambientOcclusionMap`), `groundType` from `gameengine.zip art/groundmodels.json` names.
  Colour factors are written as the release's linear PBR factors (HYPOTHESIS that BeamNG treats them as linear).
- No TerrainBlock, no WaterPlane: Rotterdam streets sit near the water level; an infinite WaterPlane would flood them.

## 5. Tiling
128 m square tiles in level XY (integer origins). A triangle goes to the tile of its centroid (collision and visual
independently). Per tile one DAE: visual nodes per material (split to <= 60 000 unique tuples), collision nodes
`Colmesh-1` per physics class (split likewise). One TSStatic per tile at the tile origin.

## 6. Failure cases considered
- Release missing/corrupt product -> decoder raises (fail closed); adapter writes nothing into `out/` until the
  whole package is built in a temp dir, then renames (no partial package).
- Frame mismatch between products -> refuse (frame digests compared).
- Texture set missing or partial -> flat colour material, recorded in the report (never blocks).
- Vertex-limit overflow -> split; a geometry over the limit is a hard error (never silently truncated).
- Triangle straddling tiles -> copied once (centroid rule); seams exact by I2.
- Instance with unknown asset -> hard error. Instances whose feature also has a visual proxy: proxy skipped (no
  double trunk); collision proxies stay (I1).
- Route ID missing in release, or segments not joinable end to end (> 1 m) -> hard error.
- Re-run over an existing package -> replaced atomically.
- Windows/Linux: forward slashes in all package paths, LF line endings, ASCII names.

## 7. Package check (offline, `check.py`)
1. References (I5), spawn point named in info.json exists, 10 camera bookmarks exist.
2. Collision under the route, measured on the DELIVERED Colmesh triangles (parsed back from the DAEs, placed by
   their TSStatic positions): sample the lane path every 0.05 m at lateral offsets -0.8, 0, +0.8 m (wheel paths
   of a car), vertical ray from 1.5 m above the previous hit, nearest UP-facing hit within 3 m below.
   - gap = no up-facing hit (or only a down-facing hit: winding defect);
   - step = |dz| > 0.03 m between consecutive samples on the same line (0.05 m apart, so a smooth 60% grade would
     also trip it; real grades here are < 10%).
   Every gap/step is listed with arc length, position, dz and the ground types either side. Real kerbs are not hidden.
3. Reported, not gated: triangle and file counts, max DAE size, tuples per geometry.

## 8. Acceptance (DEMO-2)
Package builds from the reg4 Rotterdam release; check passes I5; route collision has 0 gaps and 0 steps > 3 cm on
all three wheel lines, or every violation is reported as a route defect (no compiler geometry change, no adapter
smoothing of collision). Synthetic tests show the check DETECTS a deliberate hole, a 5 cm step, a flipped triangle,
a missing texture and a dangling shapeName. In-game load/drive is outside this task (coordinator arranges it).

## 10. Building replacement hook (DEMO-4)
`replace.py`, enabled only by `--replacements <data>/out/demo4/index.json` (the producer's own index; format in the
`replace.py` docstring). Only groups marked usable are read; GLB sha256, release frame and feature ids are checked.
For every feature of a group the released visual node AND collision surface are dropped and the group's GLB triangles
become both. This is the only exception to I1. Atlases are resampled to power-of-two sides (need unconfirmed).
A package built with the Rotterdam index holds uncleared city textures: private, never publish (decision AB).

## 11. Import note
`compiler/adapters.py` (source-adapter module) owns the import name `compiler.adapters`; a
`compiler/adapters/__init__.py` would shadow it and break the pipeline. So this directory is a plain folder and the
adapter is imported as top-level package `beamng` with `compiler/adapters` (and the repo root) on `sys.path`
(`run.py`, `compiler/tests/test_demo2.py`). Moving the adapter under a non-clashing package name is a reversible
follow-up.

## 9. Not done / deferred
LODs, streaming, AI navgraph (DecalRoads), traffic, facade textures beyond material tiling, `.cdae` binary cache (the game
writes it on first load).

## 12. Aerial photo on ground and roofs (DEMO-6, opt-in `--ortho <data>/raw/ortho_rotterdam`)
Without `--ortho` the build path is untouched (`drape is None`); the package is byte-identical to the build without
this code (LOCAL-MEASURED on the reg4 Rotterdam build, handoffs/DEMO-6-final.md). Owner: `ortho.py`.

- I7 One georeference: level/release-frame ENU -> RD New (EPSG:28992) is DERIVED from the release's own forward
  path only: `compiler/real/geodesy.Converter` (its record must equal the manifest's `config.coordinate_conversion`,
  else fail closed) + `LocalFrame.ecef_q_to_local`, least-squares cubic in (x, y) with z terms, validated on an
  independent holdout grid (tolerance 2 mm). The adapter imports the geodesy authority (not geometry code) rather
  than carrying a second RD<->ETRS89 implementation. Rotterdam: the frame is rotated -0.712 deg from the RD grid
  (meridian convergence); a "subtract the origin" shortcut would misplace the photo by up to ~6 m at the slice edge.
- I8 Ortho pixels: tiles are sha256-checked against the ortho manifest; .jgw = centre of the top-left pixel, cross-
  checked against the manifest's corner geotransform. One bilinear sampler (`Ortho.sample`); texel/UV convention in
  the `ortho.py` docstring (row 0 = north, Collada v up).
- I9 Measured, not assumed: before anything is written, the photo is sampled through the delivered texture path and
  correlated (edge gradient projected on the boundary normal) with the RELEASED carriageway/other-ground boundary
  (kerb lines) in windows every 60 m along the route. Gate: |offset| <= 0.30 m (research/demo-3-assets.md section 8),
  peak inside the +-2.4 m search, distinct peak, and edge normals in both directions (isotropy >= 0.1). Any failure
  raises `OrthoError`: no package (a misregistered photo never ships).
- I10 Collision and groundTypes untouched (I1 holds): only visual triangles change material; collision is built
  from `collision.o3col` exactly as before. Tested: collision node triangles and groundType materials identical.
- Surfaces (up-facing faces, n_z >= 0.7, only): footway (paving, red asphalt cycle paths), terrain (grass, soil,
  paving, sand, shrub), road verge, unclassified ground: the photo shows their real layout and wear; at ground level
  the ortho is accurate. Roofs of buildings NOT replaced by DEMO-4 meshes, each shifted by its own measured lean
  (`roof_offset`: the ortho is not a true ortho, roofs lie up to ~5 m from their footprint, LOCAL-MEASURED);
  a roof is photo-textured only if its outline is found (peak inside a search of 0.15 h + 1 m, distinct >= 1.5,
  h <= 40 m); otherwise it keeps the CC0 roof. NOT: carriageway (asphalt + markings stay; the photo has parked
  cars and shadows on it), water (boats, glint), bridge decks/piers and other elevated structures (lean,
  research/demo-3-assets.md section 9), walls and kerb faces (planar top-down projection would smear), trees and
  street furniture (instances).
- Textures: one per 128 m level tile, window = tile + 32 m margin on each side (triangles are tiled by centroid;
  measured overhang <= 20 m; a triangle outside its window or outside the photo is returned to its normal material
  and counted). 2048 px (9.4 cm) when the window is within 64 m of the route lane, else 1024 px; `.color.png`
  (the game cooks PNG colour maps as sRGB; `.color.jpg` rendered washed out in game, DEMO-5). Report:
  `build_report.json` `ortho` (fit, registration, per-roof offsets, sizes, GPU upper bound).
- Known artefacts (accepted, reported in the package README): tall buildings lean over the pavement in the photo
  (facade and shadow painted on the ground beside them); parked bikes/cars and shadows on pavements.
- Attribution "Luchtfoto 2025: Beeldmateriaal.nl, CC BY 4.0" is written into the package README. The photo and
  every texture derived from it stay in the data root; never committed or published (repo is public).

`--ortho-roofs-only` keeps the photo off the ground: in game (2026-12-07) it was flat and blurry from driver height,
worse than the paving materials. This is the demo default.

## 13. Procedural trees (DEMO-7, opt-in `--trees`)
Without `--trees` the build path is untouched (`trees=False`; trees.py is never called, tested with the module made
to raise); the package is byte-identical to the build without this code (LOCAL-MEASURED on the reg4 Rotterdam build,
handoffs/DEMO-7-final.md). Owner: `trees.py`.

- I11 Released facts only: per tree instance the anchor, yaw, per-axis scale and the released asset's crown (foliage
  part bounds) and trunk (bark part bounds), scaled exactly like `Release.instance_meshes`, plus the crown class from
  the asset name (round / columnar / spreading / conifer). Everything else is INVENTED DETAIL and labelled so in the
  package README and `build_report.json` `trees`: trunk taper and lean, branches, leaf cards, leaf texture, colours.
  A tree whose asset lacks a foliage or bark part keeps its released parts (counted, never dropped).
- I12 Collision unchanged (I1): tree collision is the released `feature-proxy` in collision.o3col; only visual
  triangles of tree instances are replaced. Tested: collision nodes identical with and without `--trees`.
- I13 Determinism: per-tree randomness from sha256("o3e-demo7-tree:" + feature_id) (numpy PCG64); the leaf atlas
  from a fixed seed. Same release + same texture inputs -> byte-identical package.
- Geometry: trunk = 8-sided tapered tube from the released trunk bottom into the crown; 3-7 four-sided branches
  (+ one fork each on crowns >= 1.5 m radius) ending at ~0.8 of the crown ellipsoid; leaf cards = quads of side
  0.6-0.9 x crown radius (0.7-2.8 m) covering ~3.2 x the crown surface (16-100 cards per tree), 25% filling the
  interior with a darker cell; cards never rise above the released crown top by more than 0.15 card. Card normals
  point out of the crown ellipsoid (lit as a volume, not as flat planes).
- Two-sided by geometry: every card is written twice (both windings, same normals). This avoids depending on a
  `doubleSided` material flag and on how the engine lights back faces (both unverified for 0.40). Cost: 4 triangles
  per card.
- Material `o3e_v_tree_leaves`: `baseColorMap` = 2048 px RGBA `.color.png` (2 x 2 cells: two sunlit leaf sprays, one
  darker interior spray, one needle spray), binary alpha with colour bled into transparent texels; `opacityMap` =
  the same alpha as `.data.png`; Material-level `alphaTest: true`, `alphaRef: 110`. HYPOTHESES (field names from
  Torque3D/BeamNG material conventions, not verified against 0.40; the game folder is out of scope): alpha test from
  these fields, alpha kept when the game cooks the PNG, `opacityMap` accepted. Failure is visible (square cards),
  and the README asks the tester to report it. Mip erosion of alpha at distance is a known risk (not controllable
  from the package).
- Leaf sprites: the CC0 LeafSet024 leaves (`raw/materials/foliage`, colour + opacity, both sha256-checked against the
  manifest) composed procedurally into sprays; otherwise procedural leaf shapes (reported). Bark: the existing
  `o3e_v_bark` material (CC0 Bark014) with cylindrical UVs.
- Not done: LODs/imposters (every tree is full detail at any distance), seasonal colour, species.

## 14. Street details (DEMO-9, opt-in `--street <street_details.json>`)
Without `--street` the build path is untouched (`street=None`: street.py and the clearance check are never called,
tested with both made to raise); the package is byte-identical to the build without this code. Owner: `street.py`.

- I14 Positions from open vector data only, declared in ONE spec file (kind `o3e-street-details@1`, kept in the data
  root, never committed): every source has a sha256 that must match (fail closed) and is parsed as JSON only.
  Tracks = BGT `spoor` centrelines (current objects: `eind_registratie` empty; `relatieve_hoogteligging` 0;
  `functie` tram/sneltram), RD New -> level through `ortho.release_forward` (I7, exact forward, no fit). Rail gauge
  and electrification come from the OSM tram-way tags in the same spec (`gauge=1435`, `electrified=contact_line`);
  another gauge refuses the build, no contact line means no wires. OSM geometry is not used.
- I15 Visual only: rails, wires, arms and pollards add visual triangles; collision is never touched (I1), so rails
  cannot create a bump. Rails are flat strips lifted 2.5 cm above the delivered collision floor (sampled every 0.5 m
  along each rail line with `check.sample_line`; no strip across a floor jump > 0.2 m).
- I16 Photo observations are data, not pixels: which trees are pollarded is recorded in the spec with Mapillary image
  ids (CC BY-SA 4.0) and RD positions; trees are matched to released tree instances within `match_radius_m`
  (unmatched are counted). No Mapillary pixel enters the package.
- Labels: rail head/groove/lip widths and the 5.9 m wire height are ESTIMATES; that released streetlights 1.4-4.5 m
  from a wired track and tall enough carry a cantilever arm is a HYPOTHESIS; arm, dropper and pollard shapes are
  INVENTED. No open data places the dedicated catenary poles or span wires seen in photos (BGT has no class for them
  here; OSM has none in the corridor), so they are absent.
- Lane clearance check (`check.route_obstruction`, gated only when `obstruction=True`, which `--street` sets): no
  delivered collision triangle within +-1.1 m of the lane path between 0.25 m and 2.3 m above the floor under the
  lane. Each candidate triangle is sampled on a barycentric grid of pitch <= 0.1 m (vertices included), so walls with
  no vertex in the envelope are found. Synthetic tests: bollard, wall, low beam detected; side pole, kerb, wire not.
- Determinism: pollard randomness from sha256("o3e-demo9-pollard:" + feature_id); everything else is geometric.

## 15. Generated facades (DEMO-10, opt-in `--facades [STYLE_SET]`)
Bottom rung of the walls ladder (docs/DATA_AVAILABILITY.md): buildings without a photo mesh get a generated facade
instead of one repeated window texture. Without `--facades` the build path is untouched (`fac is None`; facade.py is
never called, tested with it made to raise); the package is byte-identical to the build without this code. Owners:
`facade.py` (geometry, plan, report), `facade_tex.py` (textures).

- Inputs: the released building triangles only (walls = |n_z| < 0.01; roofs and eaves), released road surfaces
  (which walls face a street: a road within 24 m in front), the delivered ground (collision without buildings), and
  release attributes when present (`floors`, `usage`, construction year keys). Usage and era fall back to INFERRED
  draws (era class from roof form and height), labelled per building in `build_report.json` `facades.buildings`.
  Nothing is specific to one city; the regional choice is one parameter, the style set (`STYLE_SETS`: family weights
  per era class, wall palettes per family; `temperate_brick` default, `rendered` alternative).
- F1 Collision untouched (I1): only visual wall triangles are rebuilt.
- F2 Walls stay where they were: vertical triangles are grouped into planar segments (normal within 0.5 deg, corners
  within 3 cm, split where the plane has a gap); each segment's triangles form a 2D region (u along the wall, v = z).
  The wall is re-emitted as the region minus the openings (horizontal bands at opening edges, cut at opening sides),
  every piece mapped back through its own source triangle, so released vertices are reproduced exactly.
- F3 Nothing crosses a wall or roof edge: floors are fitted to the eave (ground storey + n storeys + 0.30 m roof-edge
  zone; release `floors` used when it gives a storey of 2.6-4.2 m), bays to each segment length; an element (opening
  with its frame, sill, lintel; a balcony; fascia; plinth, string course or cornice run) is placed only if its full
  extent plus margins (0.12 m sides, 0.30 m top) lies inside the region (exact clipped-area test plus point grid).
  Gables, roof steps, corners and short walls therefore get fewer or no windows, never cut ones.
- F4 No windows into neighbours: probes 0.5 m in front of an element (incl. its sill) must not lie under any released
  building roof (party walls stay blind up to the neighbour's roof, photo-mesh neighbours included); ground-floor
  windows and doors are dropped when the ground outside is above their bottom.
- F5 Overhead room and lane clear: balconies (slab 1.2 m deep), awnings (1.2 m), shop fascias, string courses and
  cornices are visual only, their underside at least 2.5 m above the ground below their whole footprint (one
  function, `Facades._headroom`, section 19). Balconies and awnings are dropped otherwise (a DEMO-19 awning may first
  be mounted up to 0.2 m higher); bands and fascias are cut back to the parts that clear. Plinth and door step start
  at the ground by design; sills, lintels and door heads are shallow trims of an opening: none of these is an
  overhead protrusion. Door steps (and shop kick plates deeper than 0.1 m) of generated and supplied records alike are
  decided by `Facades._ground_parts`: off the road, outside the ground-level lane envelope, a step standing on the
  ground. Protrusions are dropped when they would enter the lane envelope (`check.CLEAR_*` + 0.15 m). The build
  then runs `check.route_obstruction` on all generated visual triangles and refuses the package if any is inside
  (report `facades.lane_clearance`); the package check gates the collision clearance as with `--street`.
- F6 Deterministic: per-building randomness from sha256("o3e-demo10-facade:" + feature_id); sorted iteration;
  textures from fixed seeds.
- Layout record, separate from the mesh builder (decision AD): the generator makes decisions only into one
  JSON-able record per building, kind `o3e-facade-layout@1`; the builder (`Facades._build`) reads nothing else, so a
  layout observed from photos can drive the same builder (`Facades.generate(layouts={feature_id: record})`).
  A build writes the records it drew to `facade_layouts.json` (kind `o3e-facade-layout@1-set`, next to
  build_report.json, not in the package). Units metres; frame = release-frame ENU. Record:
  `{kind, feature_id, source (INVENTED / OBSERVED ...), wall_material (a WALL_TYPES name), floors {z0, ground_m,
  storey_m, upper}, walls: [{plane {n: [nx, ny] outward unit, d: n.xy of the plane}, u: [u0, u1], elements: [...]}]}`.
  Wall frame: u = xy . r with r = (-ny, nx) (to the right seen from outside), v = z, w = outward distance.
  Element: `{type, u: [u0, u1], v: [v0, v1], depth, material, ...}`, type one of
  `window | balcony_door | door | shop | shop_door` (openings: cut from the wall, recessed by `depth`),
  `balcony` (slab v range, `depth` out, `kind` slab/french, `rail` cell, `rail_h`), `band` (`role`
  plinth/course/cornice/fascia, protrudes `depth`, `faces`), `awning` (v = [bottom, top], `depth` out, `valance`).
  Windows carry `frame {style modelled|painted, material, width, depth, sides, mullion, transom}`, `glass`, `sill
  {material, h, over, out}` or null, `lintel {...}` or null; doors `head`, `step`; shops `kick`. Materials are
  detail-atlas cell names (`facade_tex.CELLS`). The builder matches each record wall to one released segment
  (normal within 1 deg, offset within PLANE_TOL, element centre inside its u range), cuts the opening also out of
  near-coplanar released slivers, and rejects (counts `rejected`) any opening not inside the segment region, so a
  supplied layout cannot cut a wall open (F2/F3 hold for any record). `check_layout` fails closed on a wrong kind,
  unknown type or degenerate interval.
- Depth on every floor: all windows and balcony doors have a reveal (0.12-0.20 m), a modelled frame ring proud of
  the glass with mullion/transom, a projecting sill and (family) a lintel; floors 0-1 also close the frame's inner
  sides (6 cm proud), higher floors have the ring 3 cm proud without inner sides (saves ~8 triangles per window).
  `MODELLED_FLOORS` (None = all) is the switch to painted frames above a floor, the first LOD step if needed.
- Detail: ground floor with doors (one per ~14 m of street frontage, or on the longest wall if no wall faces a
  road) or shopfronts (glass bays, a glass shop door, a fascia, optional awnings); floors 0-1 have modelled frames
  (ring, inner sides, mullion, transom), sills and lintels with depth (see above for higher floors); balconies (slab + railing, or French balconies); plinth, string courses, cornice/coping
  along horizontal wall tops. Steep roof faces (0.2 <= n_z < 0.7) get the CC0 roof tile set; near-vertical roof
  steps the building's wall material; up-facing roofs stay on the normal path (CC0 roof or aerial photo).
- Materials (shared by every building): up to 8 tiling wall textures `o3e_v_gen_wall_*` (brick types recoloured from
  the CC0 Bricks051 structure, sharing its normal map; render and concrete procedural), one 2048 px detail atlas
  `o3e_v_gen_detail` (+ roughness map) and `o3e_v_gen_roof_tile`. All `.color.png`, power-of-two sides. No pixel
  from the city model, the aerial photo or street photos; street photos were only looked at to set palette and
  proportions by eye.
- Report: `walls_rung` per building (`photo_mesh` / `generated` / `released_flat`), `facades.summary` (counts,
  triangles), `facades.skipped` (blind walls, below ground, lane guard, no fit).
- Labels: everything drawn is INVENTED appearance; family/use are INFERRED unless the release has the attribute;
  `floors` is the release's own (INFERRED by the compiler) value when used.
- Palette (DEMO-12 fix, changes `--facades` output): DEMO-10 bricks carried light grey mortar (about 21% of the
  texture), which washed them out at distance, and the family tables drew neutral walls for about 40% of buildings.
  Mortar is now a darker tone of each brick; the table has 17 wall types (adds orange, red-brown, purple-brown and
  yellow brick; ochre, sand and warm-grey render; light concrete; a glass curtain wall used only when observed);
  every family table is at least 60% warm (CIELAB b* > 8).

### 15.1 Observed facts (DEMO-12, opt-in `--facade-observations <obs.json>`, needs `--facades`)
One mechanism: a separate observation step (outside the repo) writes per-building facts to a file of kind
`o3e-facade-observations@1`; `Facades._plan` makes every DEMO-10 draw as before and then `_observe` replaces a
drawn value with an observed one. Without the flag `self.obs is None` and nothing changes; an empty file gives the
same layouts as no file (tested).
- File: `{kind, frame (release frame digest), sources, buildings: {feature_id: {bag_id, facts: {name: {value,
  source, licence_class OPEN|PRIVATE, label, ids?, confidence?}}}}}`. Facts: `wall` ({material, rgb?}: nearest
  palette entry in CIELAB within the material class; class only -> the family's own weights within that class),
  `floors` (used only when `fit_floors` accepts it for the eave, else the fit stands and the fact is not recorded),
  `storey_m`, `bay_m`, `win_frac`, `shop`, `frame` (light/dark), `construction_year` (family by year).
  `load_observations` fails closed on a wrong kind, another release frame, an unknown fact, or a fact without source
  or licence class.
- PRIVATE facts (anything read from the city textures, decision AB) are marked per fact; the report counts
  buildings with PRIVATE facts. `--facade-observations-open-only` drops them at load, giving the build without them
  (tested equal to a file holding only the OPEN facts).
- Record and report: the layout record gets `observed` (fact -> value, source, licence class, ids) and a source
  suffix; `build_report.json` `facades.buildings[fid].observed`, `facades.observations`, `facades.summary.observed`.
- Every F1-F6 invariant still holds: observations change plan parameters only; the builder and its region, mass,
  ground and lane checks are unchanged (tested with the DEMO-10 edge and area checks).
- Which facts ship is decided in the observation step against hand-annotated walls with bars set before scoring
  (handoffs/DEMO-12-2.md; result in handoffs/DEMO-12-final.md): the 2026-12-07 file carries `construction_year`
  (BAG, OPEN) and `bay_m` (city texture, PRIVATE) only.
- DEMO-19 arrangement facts (opt-in by presence in the file; same mechanism): `windows` (`punched` | `ribbon`:
  upper-floor windows as continuous bands), `balconies` (`{kind none|slab|french, rail? glass|bars|sheet,
  every_bay? bool}`: presence, kind, rail and alternation of the generator's balconies), `course` (bool: string
  courses) and `awning` (bool: shop awnings). They set plan values only and make no random draw, so a file without
  them gives exactly the DEMO-12 plan (A/B build of the demo17 flag set measured byte-identical). Values are checked
  on load (fail closed). Two palette entries, `brick_charcoal` and `render_blue`, are observed-only
  (`facade_tex.OBSERVED_ONLY`, with `glass_curtain`): never in a family table or the class fallback, reached only
  through an observed wall colour. The DEMO-19 photo facts are OPEN (Mapillary, CC BY-SA 4.0, ids and creators per
  fact), labelled as visual readings by eye, not measurements; buildings were identified by eye because the photo
  poses are metres off (research/demo-16-photo-poses.md).

### 15.2 Storey zones, glazing bands, observed awnings, balcony limits (DEMO-20, same mechanism, opt-in by fact)
The DEMO-19 plan had one wall material and one window rule for every storey, made openings at most one bay wide,
hung awnings at a fixed 1.3 m below the ground storey top, and applied balconies to every storey and bay. New facts
(checked on load, fail closed) and two optional record fields lift this; a file without them takes exactly the
DEMO-19 code path with no new random draw (A/B builds of the demo17 and demo19 inputs measured byte-identical:
handoffs/DEMO-20-final.md).
- `windows: "band"` (`ribbon` keeps its DEMO-19 meaning): per upper storey every bay cell gets the per-window checks
  (F3 region with top margin, tested 2 cm inside the bay lines because released walls are not exactly vertical at
  their ends; F4 probes); neighbouring accepted cells merge into one opening with the side margins at its ends and a
  mullion at each bay line (and mid-bay over 1.8 m); each merged run is region-tested whole, else it falls back to
  single cells. Record: optional `frame.mullions [u ...]`
  (strictly inside the opening; the builder then draws one glass panel per interval). With balconies the storey gets
  slab balcony runs merged from per-cell balcony checks (F3, F4, 2.5 m above the ground, lane guard).
- `zones: {lower?: Z, upper?: Z}`, `Z = {floors >= 1, wall? {material, rgb?}, windows? punched|ribbon|band|none,
  win_frac?, frame? light|dark, balconies?}`: `lower` = storeys k < floors; `upper` = storeys whose bottom is at or
  above z0 + g + (n_up - floors) s (tower storeys above the eave included); lower wins on overlap. The storey's plan is
  the building plan overridden by its zone (no random draw: zone wall = nearest palette entry, or the family's
  heaviest entry of the class). Record: optional top-level `wall_zones [{v: [lo, hi], material}]`; the builder splits
  wall pieces at the zone edges and takes each band's material, reveals take the material at the opening's centre.
  Region, area and edge invariants are unchanged (tested).
- `awning` may be a dict `{kind? stripe_green|stripe_red|black|burgundy|white, run? bool}`: an observed awning,
  mounted 0.15 m under the ground storey top (sloping 0.5 m over 1.2 m, 0.2 m valance), per shop window or, with
  `run`, per run of shop openings; its lowest point must be at least 2.5 m above the ground outside (F5, the same
  function as every protrusion); drops are counted (`skipped.awning_low` etc.). `white` uses the existing
  atlas cell `solid_stone_light`, so the atlas is unchanged. Root cause of the DEMO-19 loss (02614): a 3.68 m ground
  storey makes the shop opening 2.38 m tall, under the bool path's 2.5 m shop-height precheck.
- `balconies` gains `floors [k ...]` (storeys allowed) and `bays all|ends` (first and last bay of each wall).
- Palette: observed-only `concrete_black` (black stone / panel podiums).

### 15.3 Report values and credits (DEMO-28)

- `build_report.json` `facades.buildings[].wall/frame` have one writer: `_plan` copies them from the final plan (the
  values the layout is made from) after all draws and observations. `_observe` does not write them.
- Credits have one writer: `_observe` records source, licence, licence class and `attribution` of each fact at the
  point it applies it (so after open-only filtering; a `floors` count that does not fit is not credited).
  `build_report.json` `facades.observations.credits` holds them; the package README lists them from there. They are
  not copied into layout records, so layouts and the level are unchanged.
- `attribution` (text or list of text) and `licence` (text) are validated on load; the README keeps each on one line.
- Whether share-alike reaches facts read from CC BY-SA photos is unresolved, and the README says so.

### 15.4 Shapes with depth: arches, oriels, balcony placement, frame colour, glazed ground storey (DEMO-29)
Same mechanism (opt-in by fact, checked on load; new record fields checked by `check_layout`). A file without the new
facts or values takes the DEMO-28 code path with no new random draw, record field or report key (A/B build of the
demo27 inputs measured byte-identical: handoffs/DEMO-29-final.md). Design note: handoffs/DEMO-29-1.md.
- `arches {kind round|segmental, floors? [k >= 0], top? bool, openings? all|windows|doors, trim? bool}`: windows,
  balcony doors and doors of the chosen storeys get an arched head. Record: opening field `arch {rise, trim
  {material, h, out} | null}`; the crown is the opening's v1, the spring v1 - rise (round: half the width; segmental:
  0.22 x width, ESTIMATE; both at most 0.45 x the opening height). The wall hole is still the bounding rectangle (F2's
  one hole rule); the two spandrels above the arch are re-emitted as wall through the released triangles, and the
  area bookkeeping counts them as wall. The builder draws the curved reveal (full depth), the glass or door panel
  under the arch, a frame ring following the arch with a transom at the spring, and an archivolt (0.15 m wide,
  3.5 cm proud) in place of the lintel or door head; F3 is tested with the archivolt's extent. Arched doors are 2.4 m
  plus the rise when the storey allows. Not arched: shop openings and band windows.
- `oriels {shape box|canted|round, floors [k >= 1], bays? middle|first|last|ends|all, width_bays? 1-3, depth? 0.3-1.2,
  wall? {material, rgb}}`: closed oriel bodies on the main facade only (the street-facing wall nearest a road, then the
  longest), on bay groups counted from the left seen from outside, from the floor of the lowest observed storey to
  just under the top of the highest. Record element `oriel {u, v, depth, shape, material, windows [[v0, v1]...],
  frame, glass, cap}`. Checks: F3 (body and 5 cm cap inside the region with the side and top margins), F4 probes in
  front, F5 `_headroom` over the full footprint (cap included), lane guard; drops counted (`oriel_fit`, `oriel_low`,
  `blind_wall`, `lane_guard`); where no oriel is built the wall windows stay. Wall windows and balconies behind an
  oriel are left out. One recessed window per face and storey (8 cm reveals, frame ring); a round oriel has a glass
  band per facet. The builder rejects a supplied oriel whose wall rectangle is not inside the segment region.
- `balconies` gains `bays: middle` (centre bay, or the two centre bays of an even count) and `door` (the bays of this
  wall's ground-floor doors: a single balcony over an entrance; alternation does not apply), `run: true` (one slab run
  along a punched storey, the windows stay), `shape: round` (half-ellipse slab and curved railing; `_headroom` is
  judged over the bounding rectangle, a superset) and `slab: light` (`solid_stone_light`).
- `frame` and a zone's `frame` also take a palette name (`white cream dark_grey brown dark_green alu`), with no draw.
  No black entry was added: a new atlas cell would change the shared atlas (and every build); dark_grey is used.
- `ground_windows: band`: the ground storey of every wall becomes a DEMO-20 band (sill 0.35 m, top 0.45 m under the
  storey top, a transom at mid-height above 3.2 m) with the band's F3/F4 checks and the ground check; no doors or
  shopfronts on those walls.
- Not done: a pediment or gable top rising above the released wall top (02619) needs geometry outside the wall
  region (against F3); rounded building corners stay the released facets.
- Report: per building `oriels` / `arches` counts and the summary keys only when present; skipped counters as above.
- Tests: `compiler/tests/test_demo29.py`.

### 15.5 Building use (USE-1, same mechanism, opt-in by fact)
Without it a release with usage "unknown" gives offices and workshops residential balconies. Fact `use`, value
`{"main": C, "also"?: [C, ...]}` (distinct, none equal to main), C one of `residential office retail commercial
industrial assembly lodging education healthcare sport other` (`facade.USE_CATEGORIES`; no register's own words, so
parcel land use of another city can feed it). Checked on load, fail closed; no random draw; a file without it takes
the previous code path.
- Applied after `construction_year` (the family redraw) and before every fact about what is seen, so observed `shop`,
  `balconies`, `zones`, `awning`, `ground_windows` win over the register.
- Ground floor: `retail` present -> shop; else `assembly` or `commercial` present -> the draw stands; else no shop.
- `main` not `residential`: no guessed balconies, curtain and net glass replaced by blind / plain glass, and a glazed
  entrance door unless the family is masonry_old or the main use is industrial / other (ESTIMATE).
- Producer for the Netherlands: `tools/acquire/bag_use.py` (BAG verblijfsobject gebruiksdoel per pand, PDM 1.0).
  `main` is residential when homes hold at least half the unit floor area, else the largest other use (DEDUCED);
  a pand without a standing unit, or with a listed unit outside the download, gets no fact. Units are fetched 200 m
  beyond the building box (units are points).
- Limits: use is per pand, not per storey; a mixed building whose main use is not residential loses balconies on its
  dwellings too; a register's retail unit gives a shop front on every street wall.
- Tests: `compiler/tests/test_use1.py`.

### 15.6 Rowhouses, stoops, shutters, bracketed cornices (FAC-FP, `--facades midatlantic_rowhouse` or by fact)
For narrow Mid-Atlantic brick rowhouses (docs/places/FELLS_POINT.md 4; that character is partly unsourced and every
proportion and weight here is ESTIMATE). Nothing is tied to a city: the style set is one choice of `--facades`, and
every part is also an observed fact that works under any style set. With the older style sets and no new fact there is
no new draw, record field, report key or atlas pixel (A/B on synthetic and Rotterdam inputs: handoffs/FAC-FP-final.md).
- Style set `midatlantic_rowhouse`: overrides the `masonry_old` family (tall sashes, 14 cm reveals, lintel and sill on
  every window, no balconies), adds wall colours (`FT.STYLE_WALL_TYPES`: salmon and painted brick) to the colours
  observed readings may snap to, and a `rowhouse` table of per-house variation.
- Houses: only with evidence (FELLS-4: before, every matching building of at most 4 storeys was split, which drew one
  large building as several): an observed `houses` fact (a reading, or two or more whole property lots inside the
  footprint, written by tools/beamng/place_evidence.py). Then the street-facing walls within 45 degrees of the longest
  one are split into equal houses 3.8-5.0 m wide with 2 or 3 bays. Each house
  draws from its own seed (building id, wall plane, house number): wall material (neighbours differ), frames, door,
  sill height, lintel kind, stoop, shutters, cornice colour, height and drop. Flanks and backs keep the ordinary
  layout and the building's wall. Observed facts override the draw (an observed `wall` gives every house that wall).
  Record: optional `walls[].spans [{u, material}]` (ordered, disjoint); the builder splits wall pieces and takes
  reveal materials by span; a storey zone wins over a span. The released wall region and eave are unchanged, so
  houses cannot differ in roof height.
- Elements: `stoop {u, v [foot, door sill], depth, steps, material, rail}` (one slab per riser, iron handrails; the
  door sill is raised to the top step, with cellar windows where the rise is 0.5 m or more); `shutter {u, v, depth,
  material, style louvred|panel}` (one open leaf: rim and slats or raised panels); `cornice {u, v, depth, material,
  brackets {spacing, width}|null, dentils}`. Doors may carry `transom {h, material, glass}`, lintels `splay` (flat
  jack arch). `check_layout` bounds every field.
- Facts (strict, fail closed, no random draw): `houses {width_m?, bays?, colours? [wall], vary?}`, `stoop {steps 0-6,
  material? marble|stone|brick, rail?}`, `cornice {kind bracketed|plain|none, colour?}`, `shutters {kind
  louvred|panel|none, colour?, floors?}`, `lintels stone|brownstone|brick`, `door_transom bool`.
- Placement: all three go through `Facades._admit`, supplied layouts included. Cornices keep the 2.5 m rule. Stoops
  stand on the ground and shutters are trims at most 10 cm deep, so for them the headroom rule is replaced by: no
  road surface within 0.1 m of the plan footprint; outside the lane envelope extended 1 m below the lane floor (the
  package envelope starts 0.25 m up and would miss low steps); a stoop's foot at most 0.3 m above the ground. A
  refused stoop is tried with fewer steps, then left out (`skipped.stoop_road|stoop_lane|...`).
- Visual only, like all facade geometry: stoops and rails have no collision.
- Atlas: new flat cells (`FT.EXTRA_CELLS`) are painted only when a layout uses one.
- Not done: dormers and chimneys (need roof geometry, which the generator does not own), Formstone, Flemish bond,
  window hoods, Fells Point shopfronts (the generic ones are used), cellar hatches.
- Tests: `compiler/tests/test_facfp.py`.

### 15.7 One building per footprint, observed walls, painted shopfronts, hoods (FELLS-4, same mechanism, opt-in by fact)
Added to express what street photos showed that the older facts could not. Every new fact is checked on load
(fail closed) and makes no random draw; a file without them, and every style set other than `midatlantic_rowhouse`,
takes the previous code path (Rotterdam demo35 A/B: handoffs/FELLS-4-final.md). Tests: `compiler/tests/test_fells4.py`.
- One footprint is one building (defect fix, changes `midatlantic_rowhouse` output): houses only on a `houses` fact
  (15.6). Fells Point PLACE-3: 1,025 of 1,179 buildings were split into 2,956 invented houses before, 9 into 40 after
  (LOCAL-MEASURED). Reverse case: fact `group {key}`: footprints of one property record draw their appearance from one
  seed (the key) instead of their own id; place_evidence writes it for two or more footprints that each lie at least
  60 % on one Real Property lot (DEDUCED; 325 footprints in 123 groups on PLACE-3).
- Storeys under the eave (style set key `lower_ground`, only `midatlantic_rowhouse`): when the drawn ground storey
  leaves no whole number of 2.6-4.2 m storeys, the ground storey may shrink to `GROUND_MIN_M` 3.2 m (ESTIMATE) and the
  count whose storey is nearest the drawn one is taken; an observed `floors` count is fitted the same way instead of
  being refused. Before, a 9.5 m three-storey rowhouse got one 9 m ground storey (9 m shop windows). PLACE-3: the
  tall-ground fallback fell from 352 to 101 buildings (LOCAL-MEASURED).
- `wall {material: painted, rgb}`: painted masonry snaps only among the painted entries (`FT.PAINTED`: the style
  set's painted bricks plus observed-only `FT.OBSERVED_PAINT` vermilion, coral, teal, turquoise, pink, sky, mustard;
  ESTIMATE colours). Older classes never reach the new entries, so older observations snap as before.
- Trim paints (`TRIM_COLOURS` + royal_blue, sky_blue, teal, yellow, cream: second-tier atlas cells `FT.EXTRA2_CELLS`,
  after every older cell, painted only when a layout uses one). `frame` also takes a paint (modelled frames;
  `trim_cell`); `trim {colour}` paints sills, lintels and door heads; `lintels: none`; `cornice.frieze` colours the
  frieze board; `win_h` (0.3-0.8) is the upper window height as a fraction of the storey.
- `shopfront {colour, fascia?, kick?, mullions? 0-4, transom?, cornice?}`: shop windows and shop doors get a modelled
  frame in the paint (record field `frame` on shop elements), a kick panel to the ground (3 cm trim, `KICK_CELLS`),
  pilasters (band role `pilaster`, 4 cm, from the ground like a plinth, lane-guarded, `GROUND_BANDS`), the fascia in
  the observed colour and an optional small bracketed cornice on it (an overhead protrusion: `_admit`).
- `wall_layout [{facing, tol?, len?, bays?, at?, ground?, hoods?, wall?}]`: per released wall segment, selected by the
  compass bearing of its outward normal (within `tol`, default 30 deg) and optionally its length: the upper-storey bay
  count (0 = no openings) and bay centres as fractions of the segment from its left end seen from outside; the ground
  storey as explicit items `{kind window|door|shop|shop_door, at, w?}` (no door/shop draw; shop trims over the shop
  items only); hoods `{kind round|flat, floors}`; the wall's own material (one span). A wall with an entry is not split
  into houses; a segment of 1.0-1.6 m is laid out only through an entry. All placement checks are the generated ones
  (`_layout_element`, F3/F4/F5); facing and length are data, not constants.
- Window hood (record field `hood {kind, rise, out, material, oculus}` on a window, replacing its lintel): a half-
  ellipse tympanum 4 cm proud with a dark oculus, or a flat capped board; the window is shortened so the hood ends
  0.12 m under the next storey; F3 is tested with the hood's extent.
- Not done (named generator residuals): a canted (chamfered) corner entrance under the upper corner
  (needs geometry inside the footprint corner), a lower rear section of the long wall (the released wall top is flat),
  multi-pane and coloured upper sashes, smooth paint (painted entries keep the brick texture).

### 15.8 A storey grid per wall where walls have their own eaves (FELLS-6, default path of `--facades`)
Problem (LIDAR-1 section 3): one storey grid per building, fitted to the building eave (length-weighted median wall
top over all walls). With shaped roofs (lidar shells, `--building-shapes`; any release with stepped masses or gables)
the walls have different tops: a long low rear wing pulls the building eave down, the fit falls back to a tall ground
storey or few storeys, and the main front loses rows (Fells Point, 541 corrected buildings: openings x0.65).
- Invariant: the storeys of a wall are fitted to that wall's own eave; walls of one eave share one grid.
- One owner: `Facades._wall_plan(seg, B)`, called once per wall in `_layout`; every consumer on that wall (storey
  loop, houses, bands, oriels, shop trims, zones) reads the plan it returns. Rule: a wall keeps the building plan when
  its own eave (`eave_of([seg])`, the same statistic on that wall alone) is within `EAVE_SAME_M` (0.05 m) of the
  building eave, or when the building grid has fitted upper storeys and leaves whole storeys under the wall's eave
  with at most `TOP_MARGIN + GRID_SLACK_M` (0.3 + 0.5 m, ESTIMATE) above the top storey (`grid_fits`: floors stay
  aligned around a building). Otherwise the wall is fitted to its own eave by `fit_floors` with the building's own fit
  inputs (drawn ground storey, storey target, release or observed storey count, lower-ground rule). A fallback grid
  (one tall storey, nominal 3.0 m) is never extended to a taller wall. Family, materials and draws stay the building's.
- Record: such a wall carries `floors {eave, ground_m, storey_m, upper, source}` (checked by `check_layout`, not read
  by the builder: elements carry their own extents, so a supplied record rebuilds the same); the building report
  counts them (`wall_grids`, summary key present only when used).
- Identity: a building whose walls share one eave takes exactly the old path (test with `_wall_plan` patched out).
  Released LoD1 boxes mostly have one eave; trimmed walls can differ (Fells PLACE-3 without shapes: 3 walls).
- Residuals: one segment with two tops (a flush front of a tall block and a low wing) gets one eave (the median),
  so one part is still fitted to the other's eave; walls of 5-6 m keep the tall-ground-storey fallback (the 2.6 m
  storey and 3.2 m ground minima); gable attic windows are only those that fit under the slope.
  Tests: `compiler/tests/test_fells6.py`.

### 15.9 Building scale class, storey profiles, class bay module (GEN-1, opt-in `--facade-scale`)
Full note: `DESIGN_GEN1.md`. One class per building (`scale_class`: domestic / civic / commercial, from the released
footprint area, family after the year fact, and use evidence); `domestic` is the old path, byte-identical. For the
other classes: unequal storeys (`fit_profile`: tall ground storey, attic from 4 storeys; an observed count is taken
when its storey fits the class bounds, also where the domestic 2.6-4.2 m bounds refused it), every storey consumer
reads the lines through `storey_z` / `storey_rows`; the bay module is k x the wall plan's storey (`_bay_grid`, odd
counts on walls of three or more modules, equal bays, doors mirrored about the wall centre); observed `bay_m` and
`wall_layout` win. No random draw added. Record fields `floors.profile`, `scale`; report `scale`, `summary.by_scale`.
Tests: `compiler/tests/test_gen1.py`.

### 15.10 Maryland property-assessment (CAMA) facts (FACT-1; producer only, facade.py unchanged)
Full note: handoffs/FACT-1-1.md, results handoffs/FACT-1-final.md. `tools/beamng/place_evidence.py facades --md-cama`
replaces the FELLS-1 PRIVATE `md_parcels` path (`--maryland-parcels` is refused).
- Facts `floors`, `wall`, `shop` under source key `md_cama`. OPEN only through terms record `us.md.imap-cama@1`
  (compiler/terms/registry.json, user decision 2026-12-09). The producer resolves that record and fails closed without
  it. The file source record is an object `{licence_class OPEN, terms, terms_text, decision, attribution}` and has no
  free `licence` text, so `fact_class` keeps the facts OPEN (DEMO-REV3: a record object with no licence text is
  judged by its class).
- Precedence: OSM and photo facts win. A differing CAMA value goes to top-level `conflicts`, not to the building.
- Names the loader lacks (`basement`, `half_storey`, `wall_class` frame/masonry) and classes not applied go to
  top-level `unapplied`, with the same strict record schema (`check_cama_record`). The loader ignores these keys
  (tested).
- `--exclude` (private list) is required. Excluded buildings get no CAMA record of any kind.
- Labels: OBSERVED only for classes that passed the photo validation bar. None passed on 2026-12-09, so all are
  INFERRED and the default apply set is empty.
- Tests: `compiler/tests/test_fact1.py`.
- Proposal for the facade owner (not done here):
  - resolve a source's `terms` in the registry inside `_open_source`;
  - stop the README credits text calling non-photo attributions "read by eye from photos".

## 16. Street furniture, fences and painted crossings (DEMO-13, opt-in `--furniture <spec.json>`)
Without `--furniture` the build path is untouched (`fu is None`; furniture.py is never called, tested with it made to
raise); the package is byte-identical to the build without this code. Owner: `furniture.py`.

- F13-0 One table, any area: OSM tags (`OSM_POINT_RULES`, `OSM_LINE_RULES`, crossing markings) and BGT IMGeo types
  (`BGT_POINT_RULES`, `BGT_LINE_RULES`) map to object kinds (`KINDS`: shape, size, flat material, collision
  groundType or none). First matching rule wins; a rule with kind None records "seen, not guessed" (e.g. a bicycle
  parking of an unknown design). Nothing is specific to one city. Sources are declared in ONE spec file (kind
  `o3e-street-furniture@1`, data root only): each with `format` (`osm-overpass-json` | `bgt-geojson` + `collection`)
  and sha256 (fail closed); JSON only. Georeference = the release's own coordinate record (`furniture.georef`: region
  CRS from `source_crs`, OSM WGS 84 through `geodesy.Wgs84ToRegion`), so any region works; BGT sources are used only
  for an RD New release. BGT is the better rung: the same kind from OSM within 2 m of a BGT object is dropped.
- F13-1 Paint is visual only: zebra crossings (OSM `highway=crossing` + `crossing:markings=zebra` or `crossing=zebra`
  on a road way; stripes along the road, 0.5 m / 0.5 m / 3 m ESTIMATE; width = the released road surface walked
  across from the node, DEDUCED) and manhole covers (BGT `put`), draped per vertex on the delivered collision floor,
  lifted 0.02 m (paint) / 0.015 m (covers); a piece is dropped across a floor jump > 0.15 m. No collision: paint cannot
  make a bump (route floor report identical with and without the flag).
- F13-2 Collision only for objects a car would hit (bins, bollards, cabinets, lockers, shelters, fences, walls ...):
  closed proxies (sides + top, outward winding, no bottoms) under a declared groundType; added after the released
  collision (declared exception to I1, like replacements). Objects are not built when closer to the lane path than
  `check.CLEAR_HALF_W_M + 0.3 m` + their radius, with no floor, under a released roof, or (collidable) standing on an
  asphalt road surface; fence/wall polylines are clipped to the same distance. The build then runs
  `check.route_obstruction` on everything furniture.py made and refuses the package on any hit (synthetic test: a
  fence across the lane with the pre-filter disabled is refused); the package check also gates the clearance.
- Orientation: OSM `direction` when present, else front towards the nearest released road vertex (DEDUCED). Shapes are
  INVENTED, sizes ESTIMATES (labelled in build_report.json `furniture.labels` and the README).
- Determinism: sorted inputs, no randomness. Report: per kind built / dropped reasons, per rule hits, each object.

## 17. Lidar-corrected building shapes (DEMO-14/14b, opt-in `--building-shapes <shapes.json>`)
Building-shape ladder rung "lidar roof model" (docs/DATA_AVAILABILITY.md). Producer: `lidar_shapes.py`, standalone,
run outside the build. The build only loads its result file.

Without the flag, `LS.apply(rel, None)` returns the Release object itself, so the path is untouched and the package is
byte-identical (measured).

- One mechanism. `lidar_shapes.ShapedRelease` wraps the Release:
  - `visual_meshes()` yields the corrected shell in place of a listed building's primitives;
  - `collision_soup()` drops that building's released triangles and appends the shell, with the building's own
    physics material.
  - Every reader sees the corrected building: facades, ortho drape, street, furniture, trees and the checks.
  - This is a DECLARED exception to I1 for listed buildings only, like section 10. A building both replaced
    (section 10) and lidar-corrected is refused.
- File `o3e-building-shapes@1`:
  `{kind, version, frame, release, source, capture {first, last}, params, datum, summary, buildings: {feature_id:
  {status corrected|kept, reasons, measure, error_before, error_after, levels, wall_planes, lane_clearance, mesh {V, T}
  (corrected only)}}}`.
  - Units are metres, release-frame ENU.
  - `load_shapes` fails closed on a wrong kind, another frame, a sha256 mismatch, a feature that is not a building,
    or an open or inverted mesh.
- Shape:
  - flat terraces from 1 m cell medians of ASPRS class-6 points (OBSERVED heights, INFERRED shape), on the released
    footprint (kept within 0.05 m2);
  - vertical walls; a closed 2-manifold shell, bottom-capped at the released base.
  - Level outlines are regularised (DEMO-14b): chord directions are snapped to one direction family per outline
    (the footprint's dominant directions or the outline's own), with least-squares line offsets.
  - The overlay of the regularised outlines is reassigned by the original cells, so it stays an exact coverage.
- Gates per building (handoffs/DEMO-14-1.md, DEMO-14b-1.md; fixed before results):
  - G1 coverage; G2 stale; G3/G4 error against the released shape on a holdout half; G5 closed; G6 footprint;
    G7 lane (`check.route_obstruction`); G8 no invented height;
  - A1 wall planes (the generator's own `wall_segments`) against hand counts or the staircase fit;
  - A2 error no worse than the staircase fit (20 % / 0.15 m).
  - A failing building stays as released.
  - Global D1/D2 datum checks abort the file.
- Not built: overhangs, balconies and arcades (aerial lidar has no undersides), and sloped roofs (flat terraces only).

## 18. Daylight look (DEMO-22, opt-in `--daylight`)
Goal: the level should load as a bright, realistic day and look less flat. Owner: `look.py` (one module). It owns
the three Sky objects (LevelInfo, ScatterSky, TimeOfDay) and the ground texture sets in `look.GROUND`. Without the
flag nothing in it runs. `level.scene_tree(..., sky=None)` writes the old sky byte for byte. Measured: full demo19
flag set, HEAD vs HEAD + DEMO-22, `diff -rq` empty (handoffs/DEMO-22-final.md).

**18.1 TimeOfDay semantics (evidence, not assumed).**
- Sibling project BeamNG.Earth (our user's own; it read `core/celestial.lua` on 0.39.4 and runs on 0.40.6):
  - `time` is the civil clock of the TimeOfDay's `utcOffset` as a day fraction with NOON = 0 (0.5 = midnight);
  - core_celestial draws sun, moon and stars from `latitude`, `longitude`, `year`, `month`, `day`, `utcOffset`
    (`dstRule` optional);
  - the BeamNG MCP tool text "0.5 = noon" is wrong;
  - at level start, core_environment `setState(init_env)` and freeroam's start time change the time within ~20 s.
  - Label: DEDUCED for us (we did not read the game files or run the game).
- Tester, 0.40.6: the level said 0.1; the game read 0.85 at load; after forcing 0.5 the shots are bright day.
  - Under the convention above, 0.85 is 08:24 (morning, not dusk) and 0.5 is midnight.
  - HYPOTHESIS that fits both: the level-start logic replaced the forced 0.5 inside the ~20 s window, so the shots show
    the game's own start time.
  - Not verified. README section A asks for a readback at +5 s and +30 s, and a 4-value convention test.
- Choice: `time` 0.125 with `utcOffset` = longitude / 15 (local mean solar time 15:00), date 2026-06-10.
  - The place comes from the release frame origin.
  - Three candidate engine sun models agree on ~44-45 deg for this one value:
    - celestial, noon = 0;
    - Torque simplified (latitude 0, declination = axisTilt 10);
    - Torque azimuthOverride (elevation = time x 360).
  - Only a midnight = 0 convention would give night. `look.sun_models` records all four in `build_report.json`.
- The game may still apply its own start time at load. A level file cannot stop that; nothing here is Lua.

**18.1b The sun is set on the ScatterSky itself (DEMO-24; replaces the reliance on TimeOfDay).**
- Measured in game (0.40.6, demo23, 2026-12-08): `time` read 0.875 at load (file 0.125); ScatterSky stayed at
  `elevation` 35, `azimuth` 0 for `time` 0, 0.25, 0.5 and 0.75, with the same shadows. `core_celestial` was not loaded.
- Cause of the fixed sun: our ScatterSky declared no `elevation` / `azimuth`, so it kept the engine defaults when
  nothing drove it. The BeamNG.Earth level file declares both.
- Why nothing drove it: NOT determined.
  - Class names, field names, the `__parent` chain and the group names of the three objects match the sibling level.
  - HYPOTHESIS: in this version `core_celestial` moves the sun, and it was not active in our level. The sibling's
    code treats it as something that may be off (`isEnabled`).
  - One difference outside the Sky group: the sibling `info.json` has `supportsTimeOfDay` true, ours lacks it.
    HYPOTHESIS that this matters; not changed.
- Load time equalled file time - 0.25 (mod 1) in two sessions (0.1 -> 0.85, 0.125 -> 0.875). The writer is unknown.
- Rule: `look.sun_position` (SKY_DATE, SOLAR_HOUR, release place) is the one source of the sun. Rotterdam: elevation
  45.1, azimuth 247.5.
- In game (session 6b): setting these two fields by hand moves the sun and shadows. Not yet seen: that the level-file
  values hold at load (README section A).
- Azimuth is clockwise from +Y = north: LOCAL-MEASURED. Shadows of the collision geometry were projected for 48
  headings and compared with the blue-shade mask of the ten session 6b shots. The free best fit is 247.5 (92.5 % of
  ground samples agree, phi 0.85; mirrored or north-default headings are near phi 0).
- If something does drive the sky from TimeOfDay, it overwrites these values with the same instant (under noon = 0).

**18.1c Shaded ground is blue: open, not fixed.**
- Measured (session 6b): sunlit road 167,163,159; shaded road 34,52,80 to 50,73,108, close to demo9's 40,59,89.
- So the warm `ambientScale` and the gradient files had no visible effect on shade. The sibling project saw the same
  for `ambientScale`, and its notes say ambient light comes from the sky itself (sky SH).
- A warmer asphalt colour cannot fix it without turning the sunlit road orange. No other lever is known well enough
  to ship. README section B asks for a live A/B of five candidates.

**18.2 Sky, haze, environment map.**
- ScatterSky gets the stock skeleton fields as found in a working 0.40.6 level (BeamNG.Earth):
  - `ambientScale` (warm), `colorize`, `fogScale`, `mieScattering`;
  - the six `art/sky_gradients/default/gradient_*.png` engine files (HYPOTHESIS that they ship; a missing file
    logs a warning);
  - black night colours, as the official levels have.
- LevelInfo fog 0.0004 with a 200 m height falloff (ESTIMATE between the official levels). It gives some aerial
  perspective on a 1 km slice and hides the level edge.
- Environment map: unchanged `BNG_Sky_02_cubemap` (the tester saw it resolve). A level-specific CubemapData is not
  attempted: its JSON fields are unverified, and a wrong one means black reflections.

**18.3 Ground materials (top causes of the flat look, from the shots and LOCAL-MEASURED texture statistics).**
1. **Too glossy.** Roughness map means: asphalt 0.53, grass 0.26, concrete 0.52, paving 0.62 (times a factor of
   0.8-0.95).
   - The shots show blue-grey asphalt, grainy sun glare (demo9 cam08) and soil mounds washed out to white by a
     forward sheen. That is the sky and the sun reflected by surfaces that should be matte.
   - Fix: each GROUND set keeps its own variation around a target mean (asphalt 0.88, grass 0.92; ESTIMATES), floor
     0.55. `roughnessFactor` is 1.0, so the result is the same whether the engine multiplies factor and map or not.
2. **No large-scale variation.** Every ground set repeats every 1-2.4 m with nothing at street scale (no wear,
   stains or dry patches).
   - Fix: for asphalt, asphalt_red, concrete, paving_block and grass, 4 x 4 base tiles are baked into one texture
     with a seamless, deterministic, low-frequency field (INVENTED):
     - colour x (1 + a·f), plus a dry tint on grass;
     - roughness + 0.04·f.
   - The UV repeat grows x4 through `look.Textures` (so the visible repeat is 8-10 m).
   - Cost: colour and normal maps at 2048 px, texel density halved (asphalt 256 px/m), roughness and AO at 1024 px.
   - Not used: v1.5 `detailMap`. Its colour space and centring are unverified, and a wrong guess shifts the whole road.
3. **Missing ambient occlusion.** Asphalt, concrete and roof_flat had no AO map. They get a cavity term from the
   colour (darker than its blurred neighbourhood; floor 0.65, INVENTED). Sets with an AO map keep it.
- Engine SSAO and contact shadows are global post-effects and not per level.
- Facade-side causes (owned by DEMO-20; proposals only, see handoffs/DEMO-22-final.md): window glass, wall normal
  and roughness maps, reveals and AO.

**18.4 Failure cases.**
- A missing generated map is caught by `check.py` (Material `*Map` references).
- Same input, same bytes (seeded fields, fixed PNG settings).
- Sets outside GROUND (facades, roof tiles, trees, photo) pass through `level.write_textures` unchanged.
- A set without `repeat_m` is not macro-tiled: `Textures.get` and `write_textures` both leave its repeat alone.
- Tests: `compiler/tests/test_demo22.py`.

## 19. Outside input and the lane rule (DEMO-23-FIX; reviews/DEMO-REV-codex.md)

- **One reader** (`spec.py`) for JSON from outside the release (shapes, observations, street, furniture, replacement
  index, route): size limit, no NaN/Infinity/overflow. Each loader then checks its own ranges. Shells: bounded sizes,
  integer indices in range, XY bounds within 3 m of the released building. Observed facts: every value range-checked.
- **One lane rule** (replaces the per-option choice of 14.x/15 F5): any of `--replacements`, `--building-shapes`,
  `--trees`, `--street`, `--facades`, `--furniture` turns the package's lane check on; option geometry without
  collision is checked too; `run.py build` exits 3 if the route then fails (obstruction, gap or step), 2 for broken
  references. The facade and furniture gates still refuse outright.
- **One overhead-room rule** (F5; replaces the separate point probes of balconies and awnings, and gives bands and
  signs the check they lacked): headroom = least (underside above a point - ground there) over the footprint
  [u0, u1] x [0, depth] plus the valance strip, exact by clipping triangles (`check.Ground.max_z_within`). Ground is
  every up-facing collision surface no steeper than 60 degrees, buildings and water excluded; surfaces wholly more
  than 2.5 m above the element's top are other levels; with no surface there the building's ground level z0 is used.
  Counted in `skipped`: balcony_low, awning_low, band_low (spans cut or dropped), awning_raised. Not covered: layouts
  supplied through `generate(layouts=...)` are built as given (only the region check applies).
- **`--facade-observations-open-only`** copies a file-level source record into the report only on positive evidence
  that it is open.
- Tests: `compiler/tests/test_demo23.py`.

## 20. Second repair round: one rule each (DEMO-30-FIX; reviews/DEMO-REV2-codex.md)

The second round on clearance, input handling and private-fact filtering. Each defect came from a rule that was
applied per call site; each is now one mechanism that every producer goes through (replacing the parts of 19 named).
- **Lane envelope** (`check.LaneEnvelope`; replaces nearest-sample distance and barycentric triangle sampling in
  `route_obstruction`, the facade `LaneGuard` points and furniture's `lane_d`): a point is inside when its planar
  distance to the lane POLYLINE (segments between the 0.25 m floor samples) is at most CLEAR_HALF_W_M and its height
  is in [min floor + CLEAR_LO_M, max floor + CLEAR_HI_M] of such a segment. A triangle is tested exactly: its edges
  clipped to the height band, its cross-sections at the two band levels, and its interior over a lane vertex. This is
  a superset of the old region (never weaker); the old exclusion of points nearest the route's first and last sample
  is gone. The facade guard is the same envelope widened by LANE_GUARD_MARGIN (0.15 m, 0.1 m, 0.1 m), asked about an
  element's emitted triangles. `candidates` in reports now counts every triangle within CLEAR_HALF_W_M + 0.5 m of
  the lane (all are tested exactly; the old count was after a heuristic height prefilter).
- **Placement decision** (`Facades._admit`; replaces `_headroom` on a planar model, per-path lane points and the
  `skip`/`ori_spans` arguments): every protruding element (oriel, balcony, awning, band except the plinth) is decided
  on its record rounded as stored (0.1 mm, z0 too) and the triangles the builder's own `_emit` makes from it:
  headroom exact per emitted triangle (vertical faces at their lowest z along their footprint line), then occupancy
  (wall-frame boxes; nothing enters an oriel, and oriels, balconies and awnings do not enter each other; openings of
  a storey behind an oriel are left out, punched and band storeys alike), then F4 probes where the element had them,
  then the lane guard. A drawn awning that is lifted is stored at the 0.1 mm value that passes. Layouts supplied to
  `generate(layouts=...)` go through the same decision in the builder (oriels first; refused elements count as
  rejected).
- **One layout schema** (`check_layout`, `_check_element`): type and range of every field the builder reads, unknown
  element fields refused; generated records are validated too. A canted oriel keeps a 0.6 m front
  (width - 2 x depth), as laid out, so its cap and soffit cannot fold over.
- **One observation schema** (`_check_fact_record`): known fact keys only; source a non-empty text, label text, ids a
  list of text, licence and attribution text; source records text or objects; building records facts and bag_id only.
- **One licence class per fact** (`fact_class`): the most restrictive of the fact's licence_class, its licence text
  and every file source it cites (`ids` entry `<source key>:...`; `wall:` names the release). A cited key the file
  does not declare, or a text without positive evidence of an open licence, is not OPEN. Every kept fact carries this
  class into the report, layouts and credits; `--facade-observations-open-only` keeps only OPEN.
- Tests: `compiler/tests/test_demo30.py`.

### 20.1 Accept only what producers write (DEMO-REV3; reviews/DEMO-REV3-codex.md)
- A fact is OPEN only if it also cites at least one declared open file source by id; the free `source` text is never
  parsed. A source record object is open only if its class and its licence text both are.
- The `plinth` band is exempt from placement, so the schema limits its depth to 0.05 m.
- A value of the wrong type anywhere in a fact or layout record is the same ValueError as any other defect.
- The lane envelope subdivides the delivered lane and keeps all of its vertices, so no bend is cut.
- LOCAL-MEASURED: the demo29 observations keep all 482 open facts (110 private dropped); its package check passes.

### 20.2 First in-game feedback on shop windows, walls and haze (DEMO-32; demo29 session 7)
- Shop glazing: a dim interior with muted display units; the saturated confetti read as a placeholder.
- Render and concrete: fainter, wider weathering streaks and mottling.
- `--daylight` sets the measured haze (look.py ATMO_MIE_*). NOT yet judged in game for the sky and far view.
- DEMO-33 (demo32 in game): the haze fields are vec3 and are written as such; wall texture `u` is chained across
  adjoining facets (`_chain_phase`), so columns and curved walls no longer sample a different strip per facet.

## 21. Road look (ROAD-1, opt-in `--road-look [STYLE]`; full note docs/ROAD_LOOK.md)
Without the flag road.py is never called (tested with it made to raise); fixture packages are byte-identical to
HEAD with and without `--daylight` / `--trees` (LOCAL-MEASURED, handoffs/ROAD-1-final.md). Owner: `road.py`.
- Kerb band, kerb face and gutter band along every carriageway edge that meets footway, verge or paving: boundary
  edges of the released `road` surface, classified by the released surface just outside (`NEIGHBOUR_RULES`); a kerb
  face only where the release has a step (3-30 cm). Visual only: the collision is as released (the Rotterdam release
  is flush at kerbs, median 2 mm), the flag turns the lane check on.
- One style table (`STYLES`), chosen by the release's lane-table country or by name; nothing names a city.
- Paving UVs per feature turned to the adjoining kerb (or the feature's long axis); released lane-arrow symbols
  (`Release.marking_symbols`) are drawn (dropped before).
- Tests: `compiler/tests/test_road1.py`.
- FELLS-7 (docs/ROAD_LOOK.md 12): released curb walls (class `kerb`) are drawn with one stepped-kerb material
  (`RoadLook.wall_parts`, a swap from `_add_feature_visual`), with a dark strip at their foot and a light top arris;
  ground polygons of a `--waterfront` file cut the ground triangles along their outline (`_split_at_polygons`).
  Releases without class `kerb` and builds without ground polygons take the old paths. Tests: `test_fells7.py`.
- FELLS-8 (docs/ROAD_LOOK.md 13): unclassified ground is decided per pocket (connected piece between released
  features): the dominant bordering walk surface, else split by nearest border, each within 4 m of its border, cut
  exactly; no surface edge on the triangle grid. One level id names zip, folder, title and every path (`check.level_identity`, build fails
  closed; `run.py check --zip`). Tests: `test_fells8.py`.

## 22. Roof-owned elements (ROOF-1, opt-in `--roof-elements [ROOF_OBS_JSON]`; full note DESIGN_ROOF1.md)
- One owner, `roof_elements.py`: parapets, chimneys, dormers, plant boxes and pediments that stand ON the drawn roof
  (the lidar shell when corrected, else the released mesh). Visual only; collision unchanged; the elements join the
  build's `added_visual` obstruction check. Closes the 15.4/15.6 "not done" notes on pediments, dormers and chimneys
  as a roof-owned mechanism (facade.py unchanged; it only reads the facade layout records).
- Evidence order: OBSERVED lidar bumps and parapet bands from `roof_elements.py measure` (offline; the file pins the
  release, frame, shapes sha and a digest of every drawn roof, refused when stale) over INFERRED priors by era, class
  and use, which apply only where the lidar cannot see the roof. Pediments are prior-only (civic class). No random
  draws. Tests: `test_roof1.py`.

## 23. Fitted class module, mezzanine row, entrances per composition (GEN-2, under `--facade-scale`; follows 15.9)

**STATUS: NOT MERGED.** The GEN-2 round failed its pre-registered bars; its code was not merged (see DESIGN_GEN2.md section 6, the root-cause reassessment). This section records what was tried. The facade code at HEAD is the GEN-1 state.
Full note `DESIGN_GEN2.md` (pre-registered calibration): k fitted per class (`K_FIT`; civic 0.78 from 4 Rotterdam
buildings, commercial without fit data keeps the family bay module, record `scale.module: "family"`); a mezzanine
row inside a ground storey >= 5.6 m of a multi-storey building (`mezz_row`, record `floors.mezz_m`); class doors sized
to the ground row; one entrance set per facade composition (`compositions`, `_comp_doors`). Held-out bars for the
module failed; the reassessment (DESIGN_GEN2.md 6) rejects class x storey as the bay-module abstraction. Tests:
`compiler/tests/test_gen2.py`.

## 24. Shared CC0 material library (TEX-1, opt-in `--material-library ROOT`, needs `--facades`; full note DESIGN_TEX1.md)
ONE owner `matlib.py`; one hook in facade.py (`matlib=None`: the library's `Out` subclass names the materials of each
building after `begin(fid, layout, info)`). Per building and wall palette entry: a CC0 structure set (old / clean /
mixed brick, painted brick, plaster) and a tint, in evidence order observed wall colour > ortho/lidar colour class
(not available for walls) > era prior with a per-building value step from sha256 of the building id; tint range
measured from the build's observed wall colours. Stone trim cells -> CC0 ashlar recoloured; pre-1940 steep roofs ->
CC0 slate. Geometry, collision and layout records unchanged; without the flag byte-identical. Sets are
manifest-checked; a missing or failing set refuses the build. Tests: `compiler/tests/test_tex1.py`.

## 25. Civic order vocabulary (GEN-4, opt-in `--facade-order`, needs `--facade-scale`; full note DESIGN_GEN4.md)
ONE owner `Facades._order_plan`: for civic buildings (class prior) or any non-domestic building with an observed
`order` fact, the order front (longest street-facing wall >= 12 m, >= 3 GEN-1 bays), its chain of parallel facets,
pavilions, ends and a mirrored bay grid for paired facets. New record types `portal` (multi-bay arch opening with a
voussoir ring, keystone and glazed infill), `column` (free-standing, base and capital), `balconette`, `console`;
window fields `surround` (aedicule) and arch `key`. Protruding parts go through `_admit`; columns only with an
admitted stylobate and entablature, balconettes only on an admitted sill band (no floating relief). Visual only;
collision unchanged; domestic buildings and the default path byte-identical. Tests: `compiler/tests/test_gen4.py`.
ROOF-1's pediment front also counts a portal as an entrance (`roof_elements._front`).

## 26. Pavilion class and plaza paving evidence (PAV-1, opt-in `--pavilion-order`, `--plaza-paving`; DESIGN_PAV1.md)
`pavilion.py` is the ONE owner of pavilion-class buildings: small, rectangular, free-standing buildings on the ground
whose lidar roof fits a hip/pyramid model (producer `pavilion.py measure` -> o3e-pavilion-observations@1; residential
OSM tags excluded). It draws all their visual geometry (plinth, base course, white posts and frieze, transom band,
shutters, fascia and soffit, curved brackets, standing-seam hip roof at the lidar eave and pitch, a louvred cupola
where the lidar sees one); facade.py and roof_elements.py skip them (`skip` set). Visual only; collision as released.
`paving.py` owns paving evidence (OBSERVED facts by OSM way or area, area surface tags, INFERRED material of
`paving_stones` walks learned from nearby observations) and hands road.py overrides (road.py draws). Needs
`--facade-order` + `--roof-elements OBS`, resp. `--road-look`. Tests: `compiler/tests/test_pav1.py`.
