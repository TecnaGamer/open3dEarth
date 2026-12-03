# GEO-1 hand-off 2 (final) | implementer Claude Opus | 2026-12-03 | nothing committed, no git commands run

## What changed
- NEW compiler/real/geodesy.py: the ONE transformation authority. Pinned PROFILES (EPSG operation text + EPSG
  accuracy + PROJ pipeline) and pinned GRIDS (name, bytes, sha256, licence, URL, version). verify_grid() hard-fails
  (GRID_MISSING / GRID_DIGEST_MISMATCH / GRID_NOT_PINNED); the pipeline runs with ABSOLUTE grid paths after
  verification, so PROJ can neither pick another copy nor fall back to ballpark/Helmert. Network disabled before any
  transformer is built. Grid dir: $O3E_PROJ_GRID_DIR or /home/tecnagamer/open3dearth-data/cache/proj-data/<stem>/<file>.
  Converter.record (keyed + manifest config.coordinate_conversion): source/target CRS, EPSG operation, pipeline
  (basenames only, no host path), grid records with sha256, accuracy_mm {horizontal, vertical, basis}, realization,
  residuals, PROJ/pyproj versions. Converter.step = "crs-transform@<profile>:<16 hex of record digest>" is appended
  to EVERY feature's provenance in encode_scene; STEP_EVIDENCE {"crs-transform": "PRESERVES"}.
  Wgs84ToRegion: OSM WGS 84 -> region CRS (ballpark, honestly labelled; unchanged maths).
- compiler/real/rd.py, utm.py: thin shims (RDConverter() / ProjConverter(epsg)) over geodesy; versions bumped.
- compiler/real/sources_no.py: LonLatToRegion delegates to geodesy.Wgs84ToRegion.
- FORCED edits outside the listed files (minimal, please review):
  * compiler/real/pipeline_real.py: make_converter -> geodesy.converter_for_region; new step_effects(region) =
    scene STEP_EVIDENCE + geodesy step, used by terms gate, scene key and dependency identity; encode_scene adds
    conv.step to each feature provenance; 2 now-unused `sm = scene_module(region)` lines removed.
  * compiler/coordinates.py: SUPPORTED_CRS "EPSG:4936" (ETRS89, vertical "ETRS89 ellipsoid (GRS80)") replaces
    "EPSG:4936-approx" (withdrawn; a test asserts it is rejected).
  * compiler/real/regions/{rotterdam,bergen}_slice1.json: geoid_offset_mm param + its ESTIMATE note removed.
  * compiler/tests/test_real.py: frame built with make_converter (old call passed the removed param).
  * NOT edited (stale text, coordinator to decide): compiler/real/DESIGN_M1b_bergen.md lines 21, 51 still describe
    the constant 47 m offset; handoffs M1-a-2 / M1-b-3 history unchanged.
- NEW tests compiler/tests/test_geodesy.py (18 tests); NEW tools/geodesy/validate_geodesy.py, ab_scene_shift.py.
- No M1-fix file touched (ownership_exact.py, scene*.py, meshing.py, observations.py, build.py).

## Downloads (network used ONLY for cdn.proj.org, 1,170,539 B total; provenance.json beside each file)
| file | bytes | sha256 | licence (evidence) | use |
|---|---|---|---|---|
| nl_nsgi_rdtrans2018.tif | 278218 | 7653831191b4...41de | CC-BY-4.0 (PROJ-data README + TIFFTAG_COPYRIGHT) | EPSG "Amersfoort to ETRS89 (9)" |
| nl_nsgi_nlgeo2018.tif | 246181 | f8e32c56bf89...92c0 | CC-BY-4.0 (same) | EPSG "ETRS89 to NAP height (2)" |
| no_kv_HREF2018B_NN2000_EUREF89.tif | 269504 | 112a42506e07...2b75 | CC-BY-4.0 (README + tag, Kartverket) | EPSG "ETRS89-NOR [EUREF89] to NN2000 height (1)" |
| nl_nsgi_rdcorr2018.tif | 369848 | 978fb0caf002...bab | CC-BY-4.0 | validation only (RDNAPTRANS2018 variant 1) |
| nl_nsgi_README.txt / no_kv_README.txt | 1820 / 4968 | 2a1f5517... / b8119afd... | docs | licence evidence |
Attribution required (CC BY 4.0): NSGI; Kartverket. Not yet added to compiler/terms/registry.json or release
attribution text (shared registry; follow-up).

## Verification (LOCAL-MEASURED unless labelled; full JSON: handoffs/GEO-1-validation.json)
No externally published RDNAPTRANS2018 / Kartverket test points were used: they are not on cdn.proj.org and the
network was authorised only for grid downloads. Instead:
- A pinned pipeline vs PROJ's EPSG-registered operation (grids on search path): bit-identical (0.0 m h and v) at
  441 slice points per region; description and EPSG accuracy match (NL 0.001 m, NO 0.02 m: PUBLISHED, EPSG dataset).
- B independent second path NL: hybrid (rdtrans2018) vs NSGI-recommended variant 1 (rdcorr2018 + 7-parameter
  similarity of EPSG (8)), 3286 points on a 5 km lattice over NL: max 0.13 mm, p99 0.12 mm (wrong grid sign: 0.45 m,
  so the check discriminates).
- C vertical: PROJ vgridshift vs independent numpy bilinear interpolation of the same GeoTIFFs: max 4e-14 m.
- D NO horizontal: PROJ inverse UTM33 vs independent Krueger n^6 series: max 7e-9 m (PROJ evenden_snyder algo
  differs 2.8 cm at 9.7 deg from the central meridian: PROJ default exact algorithm is the one used).
- E round trip national->ETRS89->national: <= 5e-9 m horizontal, <= 1.4e-14 m vertical.
- F EPSG:28992 natural origin (52 09 22.178 N, 5 23 15.500 E; PUBLISHED definition): 4.7e-9 m.

## Old vs new (LOCAL-MEASURED; handoffs/GEO-1-validation.json, GEO-1-ab-{rotterdam,bergen}.json)
| region | horizontal shift | vertical shift (new N - old const) | N range in 1 km slice | max |grad N| |
|---|---|---|---|---|
| Rotterdam | 3.6-4.5 cm (mean 4.1 cm; Helmert (8) -> RDNAPTRANS2018) | +0.603 .. +0.615 m (N 43.603-43.615 vs 43.0) | 12 mm | 0.011 mm/m |
| Bergen | 0 (same inverse UTM) | -1.989 .. -1.943 m (N 45.011-45.057 vs 47.0) | 46 mm | 0.036 mm/m |
Scene A/B (same native vertices, each in its own region frame): Rotterdam 1,028,035 vertices: absolute ECEF shift
0.604-0.617 m; local E/N change <= 4.4 mm, local U change <= 6.1 mm. Bergen 578,131 vertices: absolute 1.943-1.989
m; local E/N <= 0.2 mm, local U -22.2..+23.5 mm (geoid tilt now modelled; the constant ignored it).
Bridge/crossing effect: conservative bound on the change of over-minus-under separation (extreme U shifts over whole
over/under features): Rotterdam 22 crossings max 9.0 mm (median 4.0); Bergen 175 crossings max 17.1 mm (median 8.8).
For vertically stacked points the change is |grad N| x horizontal offset (DEDUCED: < 1 mm for offsets < 25 m).
Deck heights/clearances are computed in native NAP/NN2000 and are unchanged; only their ECEF placement moves.
Cache keys: conv.record (with grid sha256 + pipeline) is in the scene key and manifest; region params changed;
code_digest covers geodesy.py; RD/UTM versions bumped -> every existing scene/manifest is stale (intended).

## Full recompiles with the new transform (LOCAL-MEASURED, nice 19, machine shared, load 5-25)
Out dirs /home/tecnagamer/open3dearth-data/build/geo1/{rotterdam,bergen} (NOT the shared out/ dirs).
- Rotterdam: status OK, ownership gate OK, verify OK, 2948 features (INFERRED 2933 / OBSERVED 15), 22 relations,
  1398 stacked pairs, 166 s wall, release 82f808ec...; pre-GEO-1 run out/current (13:39, other agents' code of that
  time): same kinds, 1400 stacked.
- Bergen: status OK, verify OK, 1404 features (all INFERRED, same as the 13:40 pre-GEO-1 run: not caused by GEO-1),
  175 relations, 1150 stacked (pre: 1149), 48 s wall, release f3874fb4....
  Stacked-pair deltas (-2 / +1) are borderline overlaps in shipped quanta; geoid tilt (<= 23 mm) and concurrent M1-fix
  edits can both cause them; not separated (HYPOTHESIS).
- Manifests carry config.coordinate_conversion (profile, EPSG operation, accuracy_mm, grid sha256) and frame crs
  EPSG:4936; provenance.json has the crs-transform step on every feature (5896 / 2808 occurrences).

## Tests (LOCAL-MEASURED)
- compiler/tests/test_geodesy.py: 18 tests, all pass, 0 skipped: missing grid -> GRID_MISSING (Converter and
  pipeline_real.make_converter via $O3E_PROJ_GRID_DIR); one flipped byte -> GRID_DIGEST_MISMATCH; fail-first hazard:
  PROJ alone in a fresh process returns h == NAP height (43.6 m wrong, no error), the guard raises; control checks
  A-F above with tolerances 1e-6 m (EPSG identity, bilinear, round trip, RD origin), 1 mm (variant 1), 0.1 mm
  (Krueger n^5); old Helmert path detected (3-5 cm); pinned quanta digests; record/step/EPSG:4936-approx rejected;
  crs-transform registered and keeps OBSERVED, unregistered in scene table alone; grid sha256 change alters the scene
  key; no "geoid_offset" anywhere in compiler/*.py|*.json; rd/utm shims refuse offset arguments.
- Full suite: `O3E_TEST_TMP=... $PY -I -B -m unittest discover -s compiler/tests -t .` -> 174 tests OK in 706 s
  (nice 19, load 4-25, includes other agents' concurrent tests).
- Repro: `nice -n 19 $PY -I -B tools/geodesy/validate_geodesy.py`; `... tools/geodesy/ab_scene_shift.py <region>`.

## Honest residuals
- Accuracy numbers are EPSG transformation accuracies vs their definitions (NL 1 mm, NO 20 mm); they exclude source
  data: AHN4 DTM, Hoydedata DTM (vertical accuracy of the products not re-verified here), BGT 2D, NVDB, OSM.
- Bergen DTM vertical datum NN2000 is still a HYPOTHESIS (WCS does not state it; DATA-3); NVDB srid 5973 is NN2000.
- Kartverket published HREF2025A (NN2000:2025) — not in PROJ 9.8.1's EPSG dataset, not used, difference unknown.
- ETRS89 epoch of ETRF2000/EUREF89 coordinates not recorded (frame epoch "unspecified").
- OSM WGS 84 -> ETRS89 remains a ballpark (~0.9 m ESTIMATE), below OSM accuracy; no ITRF epoch transformation.
- Pinned quanta digests and bit-identity hold on this host/toolchain (PROJ 9.8.1, libm); cross-platform unverified.
- Grid attribution (CC BY 4.0) not yet in terms registry / release attribution.
