# VIEW-1 final: browser viewer for built BeamNG levels, 2026-12-08

Role: implementer (browser viewer). Model: Claude Sonnet. Nothing committed. No downloads, no new dependencies.
`<data>` = the data root. No adapter module and not `compiler/real/viewer.py` edited.

## 1. Result
- Open: `<data>/viewer/o3e_fellspoint_2/index.html` (from `<data>/out/fells2`, release a8717c2f...).
  `<data>/viewer/o3e_fellspoint_1/` (from fells1) is also there; it predates the last exposure tweak.
- New: `tools/beamng/web_view.py`, `compiler/tests/test_view1.py` (3 tests, OK).
- Walk (eye 1.65 m on the delivered collision), fly, orbit; buttons for the 10 route cameras and the `--spot` names;
  sun from the level's Sky object, gradient sky, shadows (toggle), route line (toggle), x/y/z/heading read-out,
  attribution box. The folder is self-contained (three.js r147 and its licence copied in); no network.
- Size 44.9 MB, 1.75 M triangles, 319 draw calls, 61 textures (colour 1024 px, normal/roughness/AO 512 px, JPEG)
  (LOCAL-MEASURED). The DAE/PNG package is about 197 MB for fells1.
- Load to first frame: 1.2 to 1.6 s, 5.3 s on the first run, headless Chromium 157 with SwiftShader on this machine
  (LOCAL-MEASURED). Frame rate on a real GPU: NOT measured.

## 2. Exact command (repository root)
```
D=<data>
OMP_NUM_THREADS=2 flock -w 900 /tmp/o3e-heavy.lock nice -n 19 timeout 900 prlimit --as=8000000000 \
  $D/envs/py/bin/python -I -B tools/beamng/web_view.py --out $D/out/fells2 \
  --release $D/out/rev4/fells_final/releases/a8717c2f786065c9d98297dd962e5b003d17a092110b15cbb1b2a4a797b16ed2 \
  --spot 'route start:-20.9,239.7,6.0,178' --spot 'waterfront east:81.5,-86.5,3.35,267'
# optional screenshots: add  --screens <dir> --shots 'cam:o3e_cam03;spot:route start;orbit;ui'
#   and drop prlimit (Chromium reserves more address space than 8 GB; runs with it omitted)
# tests
O3E_TEST_TMP=$D/build/tmp nice -n 19 $D/envs/py/bin/python -I -B -m unittest discover -s compiler/tests -t . -p test_view1.py
```
`--spot name:x,y,z,heading`: eye position in level metres (x east, y north, z up), heading = compass degrees.
`--release` must be the release the level was built from (checked by id): the level output carries no OSM or USGS
attribution. `--attribution TEXT` can replace it.

## 3. Verification
- Screenshots looked at: route cameras 2, 3, 6, 7, 8, two spots, a downward kerb view, orbit, and the panel.
  Textures, facades, sett, sidewalks, kerbs, shadows and sky show; no browser console errors.
- Walking: holding W for 6 s of simulated time moved 18 m and the eye stayed 1.65 m above the collision ground.
- Input handlers, with synthetic events on a scratch copy of the page: camera and spot buttons, drag look, W, key 2
  then Space (fly up), orbit and back. Leaving orbit for walk now lands at the point being looked at (changed after
  that probe and not re-probed).
- A first screenshot set showed shadow speckle rings in the wide view; the shadow offset now scales with the box.

## 4. Limits
- Not the game's renderer: lighting, sky, fog and tone mapping are the viewer's own. Normal maps are read as DirectX
  green (the adapter's stated, unverified convention).
- No wall collision: the walker passes through buildings. Over water or off the map the height is held.
- Collision has no separate step logic: surfaces more than 0.7 m above the feet are ignored.
- Real mouse and keyboard, pointer lock and a real GPU were not exercised. Firefox and Safari untested (needs
  `DecompressionStream`).
- Attribution lists sources as the build recorded them. A level built with PRIVATE facts is labelled on screen as
  "terms NOT cleared" only for the sources in `build_report.json` credits; the viewer folder is for local use only.
- The packed folder is a derived copy of the level: same distribution limits as the level itself.
- A newer level (FELLS-3 photo facts) needs only a rerun of the command with its `--out` and `--release`.
