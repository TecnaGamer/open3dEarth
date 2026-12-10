# COLOR-2 final (2026-12-10): S1 brick tint bounds, opt-in `--brick-tint-bounds`

Role: implementation, CPU only, software render only. Nothing committed. Labels as in AGENTS.md. `<data>` = data root.
Pre-registration (written after P1/P2/P8, before code): handoffs/COLOR-2-prereg.md, sha256 4f230ec6b693ac7c842aa6a557235d23ef67020e58b6d6dd8102193501332085 (checkpoint COLOR-2-1.md). Private local build (FELLS-6 PRIVATE photo facts, as level 19).
No numbers from private photos were added to any file; no prior table was created (S2 not in scope).

## Mechanism (one owner: matlib.MaterialLibrary.wall)
- `--brick-tint-bounds` (needs `--material-library`; build.py raises otherwise). CIELAB envelope on the final target of PRIOR brick walls only:
  unpainted L* [28, 62], C* <= 38; painted L* >= 30, C* <= 45 (ESTIMATE). Clamp: L* clipped, then (a*, b*) scaled to Cmax (hue kept).
  Observed walls (snapped observed colour) are never clamped; their materials are byte-identical to level 19.
- Under the flag also: prior value step 5 values (-2..+2) x 2.0 L* (was 3 x sL 2.98) and the `midatlantic_rowhouse` weights variant
  (`_ROW_WALLS_BOUNDED`: all doubled, salmon 3, orange 1; salmon share 12.5 % -> 6.8 %). Material names of bounded priors end in `c` and use letters n,m,0,p,q.
- Hooks: matlib.py (`check_bounds`, `clamp_lab`, `TINT_BOUNDS`), facade.py (weights variant, 3 lines, swapped only if `matlib.bounds`),
  build.py (param `brick_tint_bounds`, 4 lines), run.py (argument + one kwargs line). Invalid envelope fails closed (ValueError).

## Measured before (P1/P2/P8; details in the pre-registration)
- P1/P2: levels 12, 13 and 19 DID use measured ground colours (`waterfront.surface_colours`; recalibrated file: sett lin 0.2408, brick 0.3361/0.1732/0.1277,
  sidewalk 0.31/0.30/0.30, kerb 0.24). The pale-salmon GROUND brick is that measured colour (about sRGB 155/115/99), not a bug of S1; ground is not changed here.
- P8 unpainted brick prior targets (800 walls): L* p10/p50/p90 = 31.9 / 37.9 / 52.0 (min 21.0, max 73.1); C* p90 39.5, max 41.0. Only 3 walls (brick_dark) are below L* 28.
  Targets are therefore rarely extreme; the GAME-12 dark close shot is not explained by targets (HYPOTHESIS: engine exposure/AO).

## After (level 21, `<data>/out/color2/`, LOCAL-MEASURED by `<data>/build/tmp/color2/p8.py`, tables p8_before.json / p8_after.json)
| bar | result |
|---|---|
| G0 Fells default identity | MET: flagless build of the working-tree snapshot as level 19 vs `out/combo1`: `diff -rq` empty |
| G0 Rotterdam demo35 | MET: HEAD snapshot vs working-tree snapshot, no flag: `diff -rq` empty (ident_rot.txt, 0 bytes) |
| B1 envelope on prior unpainted | MET: L* 28.0-62.0, C* max 38.1 (PNG-mean rounding, 0.1); painted prior L* min 30.0, C* max 45.0; 19 of 19 observed colour PNGs identical (sha256) to level 19 |
| B2 clipped pixels <= 0.5 % per map | NOT MET: 8 of 82 prior maps exceed (worst salmon_old_red_q 5.0 %, salmon_p 2.3 %, orange_q 1.7 %, tan 0.8 %); before: 8 of 54. Clamping targets does not reduce map highlight clipping (as pre-registered). C* p95 of prior targets 38.0 (<= 38 MET) |
| B3 mean L* of brick maps >= 28 | MET (min 28.0). The design text said Lmin + 2; clarified before results (pre-registration) |
- Prior unpainted brick targets after (781 walls): L* p10/p50/p90 = 31.1 / 38.8 / 52.0 (range 28-62); C* p90 38.0. Facades by palette: salmon 160 -> 103, orange 47 -> 33, red 243 -> 278,
  redbrown 209 -> 219, brown 126 -> 133. The clamp itself moves few targets (3 dark, about 12-18 tan/yellow, red and orange chroma by 1.5-3); the weights do most of the visible change (DEDUCED).
- Cost: materials 103 -> 149 (+46), zip 173.2 MB -> 192.6 MB (+11 %, 512 px maps). Draw-call impact not measured. Triangles unchanged (visual-only colours; not recounted).
- Build 261.2 s wall. `check --obstruction` exit 0, pass, 0 gaps/0 steps; `check --zip` exit 0, level identity ok. Determinism: second flag-ON build `diff -rq` empty (det_diff.txt, 0 bytes).
- Zip: `<data>/out/color2/o3e_fellspoint_21.zip` sha256 8f1abfa5eaf846c465bf4e42444b26ff5f37fe2ceded4c8e50d5b6d48c5f9fd5.
- Renders (software WebGL via web_view.py, not the game; `<data>/build/tmp/color2/render/`): 00 Thames St row (30,-215), 01 Broadway south with plaza brick ground and close brick walls at the right edge,
  02 plaza (3,-128), 03 close view of a Thames St facade row and a street (30,-206). I looked at 01 and 03 only: brick reads deep red with orange/salmon fewer than before the weights change
  (not compared pixel-wise with level 19; no before/after pair made). No view near the private area. Separate "close brick wall" and "plaza brick" shots are within 01/02, not dedicated poses.
- Tests: compiler/tests/test_color2.py 10 OK; fail-first on HEAD (archive of HEAD plus the test): 4 setUpClass errors (`ML.TINT_BOUNDS` missing) `<data>/build/tmp/color2/failfirst_head.txt`.
  test_tex1 and other suites not re-run after the change (default path is verified by the identity diffs).

## Commands (`<data>/build/tmp/color2/run_color2.sh snap|on|check|zipcheck|off|det|rot_base|rot_new`; heavy steps under flock -w 3000, nice 19, prlimit 8 GB, 2 threads)
Fells flags = the committed COMBO-1 set (handoffs/COMBO-1-final.md) + `--brick-tint-bounds`, `--level o3e_fellspoint_21`, release `<data>/out/color2`.
Tests: `O3E_TEST_TMP=<data>/build/tmp nice -n 19 <data>/envs/py/bin/python -I -B -m unittest discover -s compiler/tests -t . -p test_color2.py`.
The snapshot tree used HEAD + my 4 files; another agent's uncommitted compiler/real/kerb_osm.py was reverted in the snapshot so it cannot enter the comparison.

## Failures / caveats
- B2 not met (see table); would need a highlight-preserving map scale (not in the design), not done.
- 46 extra materials and +11 % zip; owner decides if the look is worth it. No in-game check.
- Ground brick tone, sett, roofs, variants (S2-S5) not touched.

## Files (uncommitted)
Modified: compiler/adapters/beamng/{matlib,facade,build,run}.py. New: compiler/tests/test_color2.py, handoffs/COLOR-2-{1,prereg,final}.md.
