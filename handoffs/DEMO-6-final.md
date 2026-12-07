# DEMO-6 final: 2025 aerial photo on ground and roofs (BeamNG adapter), implementer opus

## Result
- Opt-in `run.py build ... --ortho <data>/raw/ortho_rotterdam`. Code: `compiler/adapters/beamng/ortho.py` (new),
  `build.py` (+ drape hooks, README section), `run.py` (flag), `DESIGN.md` section 12 (decisions and reasons),
  `compiler/tests/test_demo6.py` (13 tests). Not committed (per task).
- Package: `<data>/out/demo6/photo/` (package/, o3e_rotterdam_demo6.zip, README.md with attribution
  "Luchtfoto 2025: Beeldmateriaal.nl, CC BY 4.0", build_report.json `ortho` section). Renders:
  `<data>/out/demo6/renders/0{1,2,3}_*.png` (panels: no photo | photo | photo + released kerb lines in red;
  render.py beside them reads only the packages). All outputs are under the data root; nothing derived from the
  photo is in the repo.

## Evidence (LOCAL-MEASURED unless labelled)
- No flag = unchanged: baseline = current tree with ONLY the DEMO-6 hunks reverted (scratch copy, HEAD run.py),
  built into `out/demo6/baseline`; the no-flag build with DEMO-6 code in `out/demo6/noflag`: all 380 files
  byte-identical (sha256 lists `out/demo6/{baseline,noflag}.sha256`). Caveat: the coordinator edited `replace.py`
  at 15:38, after these builds (15:31-15:35); the packages do not contain that edit.
- Georeference: local -> RD New fitted to the release's own forward path (geodesy.Converter record == manifest
  `config.coordinate_conversion`, digest-checked; then frame.ecef_q_to_local): fit 0.132 mm max (1323 pts),
  holdout 0.137 mm (1200 pts, other heights). Frame is rotated -0.712 deg vs RD grid (a naive origin shift would be
  wrong by up to ~6 m at the slice edge).
- Alignment, measured on the delivered texture path vs released carriageway/other-ground boundaries, 13 windows along
  the route: offset (+0.013 E, +0.072 N) m, |d| 0.073 m (gate 0.30 m), distinct 1.63, edge isotropy 0.88 -> pass.
  Resolution about half a texel (4 cm; synthetic aligned case reads 0.055 m). Injected real-data shifts were recovered
  to ~0.1-0.2 m and all failed the gate (scratch run before the rasterizer fix; synthetic tests cover it now).
- Collision and groundTypes unchanged: collision triangles of all 64 tiles hash-equal between noflag and photo
  (921 529 tris), groundType materials equal, asphalt material equal, route check identical (747.5 m, pass).
- Surfaces: up faces (n_z >= 0.7) of footway (paving, red cycle paths), terrain (grass/soil/paving/sand/shrub),
  road verge, unclassified ground: 240 332 m2, 438 335 tris; 2 996 tris outside the photo kept their material.
  Roofs: 47 of 101 non-replaced buildings (31 751 m2) take the photo shifted by their own measured lean
  (median 1.5 m, max 6.1 m, mostly southwards, grows with height); 54 keep the CC0 roof (36 outline too short /
  partly outside photo, 11 taller than 40 m, 7 inconclusive). Carriageway, water, bridges, structures, walls, kerb
  faces, trees, furniture: unchanged (reasons in DESIGN.md 12).
- Textures: 50 `.color.png` (18 x 2048 px within 64 m of the route = 9.4 cm/texel, 32 x 1024 px), 112.8 MB;
  package 448 -> 552 MB, zip 359 -> 464 MB. GPU upper bound if uncompressed RGBA8 + mips: 555 MiB (ESTIMATE; real
  use depends on the game's cooker). Changed from JPEG to PNG after the coordinator's in-game result (jpg not cooked).
- Tests: `-p test_demo6.py` 13 OK; `-p "test_demo[2-6].py"` 39 OK. Fixtures: synthetic junction + synthetic RD photo
  through a known rotated map. Invalid fixtures detected: photo misregistered by 1.0 m E and by 0.5 m N (register
  fails, offset recovered within 0.15 m; build raises OrthoError and writes no package), one-direction kerbs
  (isotropy gate), world file vs manifest mismatch, sha256 mismatch, non-smooth forward map. Mutation check: v-flip,
  dropped roof shift, missing rotation, reversed texel rows each make at least one test fail.

## Assumptions / open
- HYPOTHESIS: BeamNG cooks the photo PNGs like the DEMO-5 facade PNGs (sRGB); not seen in game yet.
- Known artefacts (accepted, in the package README): tall buildings lean over the pavement in the photo (facade and
  shadow painted on the ground beside them); parked bikes, cars and shadows on pavements and squares.
- The adapter imports `compiler/real/geodesy` (the georeference authority) as a declared exception to "no
  compiler/real imports" (geometry code); grids must be present (fails closed otherwise).
- Reproduce: `nice -n 19 ... flock /tmp/o3e-heavy.lock <py> -I -B compiler/adapters/beamng/run.py build --release
  <reg4 rot release> --out <data>/out/demo6/photo --materials <data>/raw/materials --replacements
  <data>/out/demo4/index.json --level o3e_rotterdam_demo6 --ortho <data>/raw/ortho_rotterdam` (about 3.5 min wall).
