# DEMO-2 final: thin BeamNG export adapter + Rotterdam test package

## Result
- Package built at /home/tecnagamer/open3dearth-data/out/demo2/ (never in the repo): `package/levels/o3e_rotterdam_demo2/`,
  `o3e_rotterdam_demo2.zip` (120 MB, 121 files, mod-zip layout), `README.md` (tester notes: level, spawn, route,
  what to look at, 10 camera positions/directions, target 0.40.6), `route.json`, `cameras.json`, `check_report.json`,
  `build_report.json`. Source release: reg4 rot `da5521ef...` (read only).
- LOCAL-MEASURED: 64 tile shapes (128 m), 1 538 569 visual tris, 1 292 943 collision tris (o3col minus 74 264 water
  tris), largest DAE 10.8 MB, max 54 137 vertex tuples per geometry, 13 CC0 texture sets used (DEMO-3 manifest,
  sha256-checked, PNG 1024 px), package 234 MB unpacked. Build about 1 min wall clock on this machine (nice 19).
- Offline check (package only, delivered Colmesh triangles): references OK, spawn + 10 CameraBookmarks present,
  route 747.5 m, wheel lines -0.8/0/+0.8 m every 0.05 m: 0 gaps, 0 steps > 3 cm, 0 down-facing-only samples; max
  |dz| between samples 1.1 cm. Independent cross-check on the RELEASED o3col (scratch script, not the package path)
  agrees: 0 steps, 0 gaps, also on +-1.5 m lines.

## Route defects (reported, not fixed)
- s 632-682 m (Gedempte Zalmhaven, around (-140..-184, 339..322) level m): all three wheel lines on terrain/grass.
  Cross-profile shows the delivered carriageway 3-9 m LEFT of the lane path: the NWB centreline lies about 5 m off
  the BGT road surface there (data alignment; the 1.6 m right-lane offset makes it worse). Collision is continuous and
  flush (no step), so it is drivable; the car should simply be steered onto the asphalt. Listed in README and
  check_report (`non_asphalt_runs`).
- s 107-114 m (left wheel line, Westplein/Westerstraat junction): footway/asphalt surface (BGT footway class, same
  ASPHALT ground type, flush). s 193-197 m: footway paving only on the -1.5 m line. No kerb steps were found on the
  route: either flush crossings or kerbs not modelled there (not verified against reality).

## Code (uncommitted, as instructed)
- compiler/adapters/beamng/: DESIGN.md (design note, invariants I1-I6, failure cases, acceptance, sections 10-11),
  release.py (reads products; the one glTF->ENU conversion), mesh.py (normals, world UVs, tiling, splitting),
  dae.py (Collada writer base00/start01/<mesh>_a2 + Colmesh-1; reader for the check), level.py (MATERIAL_MAP,
  groundTypes, textures, scene tree, info.json), route.py (route from NWB IDs, search tool), check.py (offline check),
  replace.py (DEMO-4 building replacement hook, contract in DESIGN.md section 10; not used), build.py, run.py (CLI),
  routes/rotterdam_demo2.json (12 NWB wegvak IDs + 10 camera fractions; no coordinates in the repo).
- compiler/tests/test_demo2.py: 14 tests OK (1.2 s). Detection fixtures: hole, vertical 5 cm step, flipped winding,
  missing texture + dangling shapeName, lane on footway, bad replacement frame. Also exact o3col reproduction,
  axes/UVs, instance yaw/scale, determinism (byte-identical zip), route join errors.
  Run: `O3E_TEST_TMP=... nice -n 19 <py> -I -B -m unittest discover -s compiler/tests -t . -p test_demo2.py`
  (dotted `-m unittest compiler.tests...` fails under -I: cwd not on sys.path).
- Rebuild: `<py> -I -B compiler/adapters/beamng/run.py build --release <rel> --out <data>/out/demo2 --materials <data>/raw/materials`
  (under flock /tmp/o3e-heavy.lock, nice 19). Check only: `run.py check --package <out>/package --route <out>/route.json`.

## Caveats / unverified (nothing was run in the game)
- DEDUCED/HYPOTHESIS, to be confirmed by the tester: shape layout (visual + Colmesh-1 in one DAE, TSStatic
  "Collision Mesh"); spawn heading (car faces sphere +Y, from spawn.lua's 180 deg flip); rotationMatrix rows = axes
  (from a shipped camera bookmark); normal maps green-flipped (DirectX assumption); baseColorFactor treated as linear;
  groundType mapping (paving->COBBLESTONE, concrete->ASPHALT); 65 532-tuple importer limit (BeamNG.Earth finding).
- Water is visual only (falls through by design); no terrain/void outside the 1 km slice; no AI navgraph/traffic;
  ortho (raw/ortho_rotterdam) not used yet; road centrelines not rendered; markings are visual ribbons lifted 2 cm.
- Building facades use one tiled window texture (13 m), roofs a proxy asphalt texture: placeholder look, labelled.
- Import name: `compiler/adapters.py` owns `compiler.adapters`, so no `compiler/adapters/__init__.py` exists; the
  adapter imports as top-level `beamng` (DESIGN.md section 11). `compiler/adapters/` also holds DEMO-4's
  appearance_rdam.py (not mine).
- Route selection used my own scoring (route.search); "recognisable" is a judgement (Willemskade along the Maas with
  the Erasmusbrug in view), not measured.
