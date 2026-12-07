# DEMO-4 final: Rotterdam textured LOD2 buildings placed in the reg4 Rotterdam release frame

Role: implementer. PRIVATE (decision AB): nothing derived from the textures is in the repo. Nothing committed.

## Deliverables
- Code (untracked, not committed): `compiler/adapters/beamng/appearance_rdam.py` (standalone script and module;
  imports only compiler.product_formats, compiler.coordinates, compiler.real.geodesy). Design note in its docstring.
  `compiler/tests/test_demo4.py`: 12 tests, synthetic fixtures only, pass in about 1 s (pytest, `-I -B`).
- Output `/home/tecnagamer/open3dearth-data/out/demo4/` (181 MB): `buildings/BAG_<id>.glb` (344), `index.json`,
  `README.txt`, `renders/` (3 views x {ours, textured, side_by_side} + views.json).
- Rerun: `nice -n 19 timeout 3000 flock /tmp/o3e-heavy.lock <py> -I -B compiler/adapters/beamng/appearance_rdam.py`
  (about 110 s), then `... --render-only` (about 35 s). `--texel-cap N` lowers texture density.

## Frame conversion and datum correction
- Chain (LOCAL-MEASURED to be the right one): b3dm glTF node matrices -> y-up to z-up -> + RTC_CENTER (ECEF) ->
  quantize -> release `LocalFrame.ecef_q_to_local`. Without the y-up step the geometry is nonsense.
- Their heights are NAP heights written as ellipsoidal heights (DEDUCED from the measurements): before correction every
  building is 43.6 m too low.
- Correction = ONE constant ENU translation (-0.002, +0.033, +43.633) m: the median of per-building offsets over the
  298 groups whose footprint shapes agree (IoU after best shift >= 0.8). Horizontal: footprint cross-correlation,
  0.10 m raster drawn with 4x anti-aliasing (synthetic accuracy about 1 cm). Vertical: median roof height difference,
  0.5 m raster. Bootstrap 95% CI of the median: x [0.001, 0.005], y [-0.034, -0.032], z [-43.645, -43.622].
  The NLGEO2018 geoid height at the slice centre is 43.609 m, so the vertical part matches -N to 2.4 cm. The
  horizontal part is 3 cm (rule: applied when its CI excludes 0); immaterial. Buildings were never moved one by one.

## Alignment after correction (LOCAL-MEASURED; full distributions in index.json)
| | all 344 matched | 253 usable |
|---|---|---|
| horizontal residual of best fit, p50 / p90 / p95 | 0.013 / 0.198 / 1.33 m | 0.010 / 0.036 / 0.090 m |
| footprint IoU, p10 / p50 | 0.648 / 0.970 | 0.908 / 0.980 |
| median roof dz, p5 / p50 / p95 | -0.50 / -0.005 / +0.12 m | -0.17 / +0.004 / +0.11 m |
| base dz (their lowest vertex minus ours), p50 / p95 | +0.06 / +0.39 m | +0.06 / +0.39 m |
| max roof dz, p5 / p95 | -0.94 / +4.58 m | -0.46 / +0.51 m |
Before correction: roof dz p50 -43.633 m; horizontal p50 0.04 m.

## Matching and usable flags
- Our 354 building features = 348 BAG ids (attribute `src_bag_pnd`); their tile ids are `BAG_<16 digits>`. Matched:
  344 groups (350 features); 4 features have no BAG id in the textured tiles. 115 of their buildings are not ours
  (outside our slice, or not in our release).
- Usable: 253 groups (253 features). The other 97 matched features are flagged unusable. A group can have several
  reasons: FOOTPRINT_IOU 44, ROOF_SHAPE 56, HORIZONTAL_RESIDUAL 28, ROOF_HEIGHT 14, TEXTURE_COVERAGE 6.
  101 features are listed in `index.json` `no_textured_match`: they keep the flat or CC0 material.
- Rule set before looking at the corrected numbers: textured area >= 90%, IoU >= 0.75, |residual| <= 0.5 m,
  |median roof dz| <= 1 m. POST-HOC TIGHTENING (documented in code): ROOF_SHAPE (more than 10% of roof cells differ by
  more than 2 m). It was added after the first render showed their 72 m tower on our 16 m LoD1 flat top
  (BAG 0599100100020123), which had passed on the median. 28 groups were usable before this rule.
  17 LoD2 groups fail only on ROOF_SHAPE, with their roof 2 to 3.5 m lower on 10-25% of cells. The coordinator may want
  to review this threshold. It is a judgement call, not tuned.
- Findings about OUR release, not fixed (no compiler changes): LoD1 "demoted" flat tops are often wrong. For example,
  BAG 0599100100020122 has our 190.7 m flat top over the whole footprint, where theirs is a podium plus a tower
  (median roof dz -170 m). The renders also show our needle roof spikes. FOOTPRINT_IOU cases are mostly our feature
  covering only a fraction of their building (for example 11 m2 against 5010 m2).

## Textures
- One JPEG atlas (quality 88) per group, built from UV islands (vertex-connected; overlapping boxes merged). Images are
  only ever scaled down. Cap 20 texels/m; atlas side at most 4096 (13 atlases reached the cap and were scaled further).
- Output density per group: p50 19.9 texels/m, p5 16.0, p95 20.0 (about 5 cm per texel). Source p50 is about 19.7.
- Size: all 344 groups 832 Mpx, 180 MB JPEG (185 MB glb). Usable only: 459 Mpx, 101 MB. ESTIMATE of GPU memory for the
  usable set as BC1 with mips: about 300 MB. Use `--texel-cap 10` for about a quarter of that.
- glb: glTF 2.0 y-up (x = east, y = up, z = -north). The node translation is the ENU position, rounded to the metre.
  No normals are written (the client computes flat normals). Atlas sizes are multiples of 4, not powers of 2 (note this
  for DDS conversion). The flat grey second primitive holds their few untextured triangles.

## Renders (no installs: numpy z-buffer plus PIL)
`out/demo4/renders/view{0,1,2}_side_by_side.png`: left is the release as it is (flat buildings), right is the same
camera with the usable groups replacing our features. Views 0 and 1 are at street level, view 2 is oblique. Visually
the placement matches our roads and kerbs. Weaknesses already known from DEMO-1 are visible: trees baked onto
facades, and dark shaded sides.

## Bridges: NOT done
The bridge tiles have municipal ids (br05A040 Erasmusbrug, br18A058 Rijnhavenbrug), not BAG ids, so there is no id
join with our bridge records. Placement would work with the same chain and correction; acceptance would need a
spatial match against our deck_surface features. Left as a follow-up.

## Tests and evidence that they detect defects
The synthetic tests cover: b3dm round trip with and without a node rotation, gzip and corrupt input, measured
offsets, a correction that is one constant (an outlier is ignored; zero noise gives no horizontal correction), each
usable reason code, UV islands, shelf packing, the glb round trip, and an end-to-end run with 16 groups (12 good,
4 deliberately bad, plus 1 BAG id missing). That run checks the atlas colours per wall and roof island, determinism,
and the atomic replace. Mutation runs (scratch copies) were all caught: a flipped atlas v (colour error 190), no
correction (every group unusable), and a missing y-up step (round trip and end-to-end fail).

## Incident (handled)
During the first mutation run, a scratch copy of the module had the wrong repo root. Its old repo guard
(`startswith(REPO)`) did not fire, and the old guard test called `main()` with the real defaults. That wrote 178 MB of
derived output into `<repo>/out_demo4_should_not_exist/` as untracked files. It was deleted within minutes and was
never staged or committed. Fix: `check_out_dir` refuses any path that has a `.git` in it or in an ancestor, wherever
the module lives, and the test now calls only that pure check. Please verify with `git status` that nothing is left.

## Open
Review of ROOF_SHAPE (2 m / 10%); bridges; the texel cap for BeamNG (DEMO-2 decides how much VRAM to spend); how
DEMO-2 consumes `index.json` (use only `usable: true`; collision stays ours, per I1 of DEMO-2).
