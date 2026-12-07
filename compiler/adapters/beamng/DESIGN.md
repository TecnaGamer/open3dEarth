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
