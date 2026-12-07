# DEMO-6 checkpoint 1 (implementer, opus)

Done
- `compiler/adapters/beamng/ortho.py` (new): RDMap (local ENU -> RD New fitted to the release's own forward path:
  geodesy.Converter record == manifest config.coordinate_conversion, then frame.ecef_q_to_local), Ortho (sha256 +
  .jgw checked tiles, bilinear sampler), raster (per-tile window texture), register (kerb-edge alignment, fail
  closed), roof_offset (per-building lean), Drape (selection, UVs, textures, report).
- build.py wired behind `ortho_root` (None = old path); run.py `--ortho`; README section only when used.
- Baseline (HEAD 24f79ab, no flag) built to `<data>/out/demo6/baseline_head` (69 s).

Evidence so far (LOCAL-MEASURED)
- local->RD fit: 0.13 mm max (1323 pts), holdout 0.14 mm (1200 pts at other heights); rotation -0.712 deg vs
  naive offset (would misplace by up to ~6 m at the slice edge).
- Ground registration (13 windows along route): offset (0.092, -0.020) m, distinct 1.60 -> pass. Injected shifts on
  real data are recovered within ~0.2 m ((1,0) -> (-0.90,-0.19) relative) and all fail the gate.
- Roofs: 101 non-replaced buildings with roofs; 45 measurable; lean mostly 1-3.5 m south for 18-29 m buildings
  (overlays checked visually in scratch). >40 m buildings excluded.

Remaining
- run no-flag build and compare bytes to baseline_head; run flagged build into out/demo6/package.
- tests compiler/tests/test_demo6.py (synthetic RD fixture, misregistered photo must fail), DESIGN.md section 12,
  renders (out/demo6/renders), handoffs/DEMO-6-final.md.
