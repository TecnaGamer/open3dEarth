# DEMO-2 checkpoint 1 (research done, no code yet)

## Done
- Read AGENTS.md, DECISIONS AA, direction-review SYNTHESIS (+ grep of codex.md/fable.md for BeamNG).
- Release under test: /home/tecnagamer/open3dearth-data/out/reg4/rot/releases/da5521ef.../ (visual.glb, collision.o3col v2,
  features.arrow, instances.arrow, assets.glb, materials.json, markings.json, bridges.json). Readers: compiler/product_formats.py.
- LOCAL-MEASURED on the release: collision 739k verts / 1.37M tris / 4859 surfaces; extent E,N +-506 m, U -2.2..190.7 m.
  Road/footway/terrain triangles all face up (CCW from +U); bridge_structure has 18.7k down-facing (underside); water
  surfaces 74k tris (physics water_surface = fluid, not floor). Instances 2281 (1444 trees, 622 streetlights, 87 poles,
  98 benches, 30 signs); assets.glb has trunk+crown meshes; visual.glb carries trunk proxies for the same feature ids.
- BeamNG facts (read-only): installed game build 312033 = target 0.40.6. Shipped smallgrid/small_island show level
  layout (info.json, main/MissionGroup/**/items.level.json NDJSON, SpawnSphere, LevelInfo, ScatterSky, TimeOfDay,
  CameraBookmark, TSStatic shapeName/collisionType, *.materials.json). DAE: Z_UP, base00/start01/<mesh_a#> + Colmesh-1
  (official doc export_dae confirmed naming). BeamNG.Earth docs: DAE CCW from +Z = front; static collision one-sided;
  per-geometry 16-bit vertex limit (<= 65532 verts).

## Next
Design note compiler/adapters/beamng/DESIGN.md, then route selection, writer, check, tests, build.
Coordinator: target 0.40.6; README next to package; nothing copied outside out/demo2/.
