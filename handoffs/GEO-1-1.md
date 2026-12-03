# GEO-1 checkpoint 1 | implementer Claude Opus | 2026-12-03 | nothing committed

## Done
- Read utm.py, rd.py, terrain.py, sources*.py, pipeline_real.py, coordinates.py, terms.py, region JSONs.
- Converter is applied ONCE per scene in pipeline_real.encode_scene (conv.to_ecef_q on native RD+NAP / UTM+NN2000
  verts) -> a single transform module already sits on the only path; constants live in region params geoid_offset_mm.
- Downloaded (network: cdn.proj.org only, 800,691 B total) to /home/tecnagamer/open3dearth-data/cache/proj-data/<stem>/:
  nl_nsgi_rdtrans2018.tif 278218 B sha256 7653831191b424e715a906468962fc60071cfb71a3186b2a58f098bab8bf41de
  nl_nsgi_nlgeo2018.tif 246181 B sha256 f8e32c56bf8940fc3fefbc0e413eb4546633ed598b669c63856cddf8328992c0
  no_kv_HREF2018B_NN2000_EUREF89.tif 269504 B sha256 112a42506e079a9c3f7a7a134729e4160494b101f5a9a8bcd6f5e99852b52275
  nl_nsgi_README.txt 1820 B, no_kv_README.txt 4968 B (licence: CC BY 4.0 for all three; also in TIFFTAG_COPYRIGHT).
- PROJ 9.8.1 EPSG choice with grids: 7415->4937 "Inverse of RD New + Amersfoort to ETRS89 (9) + Inverse of ETRS89 to
  NAP height (2)" acc 0.001; 5973->4937 "Inverse of UTM zone 33N + Inverse of ETRS89-NOR [EUREF89] to NN2000 height (1)"
  acc 0.02. rdtrans2018 TIFF tag: target ETRF2000 (EPSG:9067).

## Remaining
geodesy.py (pinned grids+pipelines, hard fail), rd/utm shims, pipeline_real make_converter + step registration,
coordinates SUPPORTED_CRS EPSG:4936, region JSON geoid removal, provenance.json per grid, tests, old/new numbers.

## Checkpoint 2 (same file; ~40 tool calls)
- DONE: compiler/real/geodesy.py (pinned GRIDS/PROFILES, verify_grid hard fail, Converter, Wgs84ToRegion,
  STEP_EVIDENCE crs-transform=PRESERVES); rd.py/utm.py -> shims; sources_no.LonLatToRegion -> geodesy.
- FORCED edits outside the listed files (all minimal): compiler/real/pipeline_real.py (make_converter -> geodesy,
  step_effects() = scene STEP_EVIDENCE + geodesy step used in gate + both keys, encode_scene appends conv.step to every
  feature provenance, removed 2 unused `sm` lines); compiler/coordinates.py SUPPORTED_CRS ("EPSG:4936" replaces
  "EPSG:4936-approx"); regions/{rotterdam,bergen}_slice1.json (geoid_offset_mm param + note removed);
  compiler/tests/test_real.py (frame via make_converter); tools/geodesy/validate_geodesy.py (new).
- Validation: handoffs/GEO-1-validation.json. Extra download nl_nsgi_rdcorr2018.tif 369,848 B (variant-1 check only).
- NEXT: compiler/tests/test_geodesy.py; run suite; A/B scene measurement; recompile both regions; final handoff.
