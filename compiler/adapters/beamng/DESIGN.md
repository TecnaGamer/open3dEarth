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
`replace.py`, enabled only by `--replacements <data>/out/demo4/index.json`. Contract: `{"frame": <release frame
digest>, "buildings": {<feature_id>: {"glb": <path relative to index>}}}`; each GLB in the release frame with the
release's glTF axes, no node transforms. For each listed feature the released visual node AND its collision surface
are dropped and the GLB triangles become both (groundType of the dropped surface). This is the only exception to I1,
explicit per feature, refused on a frame mismatch. Texture images embedded in the GLB (baseColorTexture) are written
into the package; TEXCOORD_0 is kept (v flipped to Collada). Not used for the first package.

## 11. Import note
`compiler/adapters.py` (source-adapter module) owns the import name `compiler.adapters`; a
`compiler/adapters/__init__.py` would shadow it and break the pipeline. So this directory is a plain folder and the
adapter is imported as top-level package `beamng` with `compiler/adapters` (and the repo root) on `sys.path`
(`run.py`, `compiler/tests/test_demo2.py`). Moving the adapter under a non-clashing package name is a reversible
follow-up.

## 9. Not done / deferred
LODs, streaming, AI navgraph (DecalRoads), traffic, ortho draping (hook only: ortho is used if present for ground
classes is NOT implemented in this pass), facade textures beyond material tiling, `.cdae` binary cache (the game
writes it on first load).
