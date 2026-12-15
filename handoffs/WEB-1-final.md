# WEB-1 final (2026-12-14, round 2): M1 built, scanned and verified in a real browser

## Done (LOCAL-MEASURED unless marked)
- Open-only level `<data>/web1/build` (script `<data>/web1/build_open.sh`): cv9 flag set on release 88c56ad7 + `--facade-observations-open-only`,
  without --waterfront / --pavilion-facts / --plaza-paving (files licence_class PRIVATE) and --roof-colour-facts (MD iMAP 3-inch, EXCLUDED);
  --no-zip. 224 s, check references_ok, route pass, 25 tiles, 2.17 M visual tris. `scan.open_only_problems` = [] on it; the cv9 report is rejected (test).
- Site `<data>/web1/site` (build 33d13e8f60f5d860, 57 MB on disk incl. tiles stored twice): L0 4 tiles 0.17 MB, L1 4 tiles 3.2 MB, L2 25 tiles
  22.3 MB (zlib), textures 186 WebP 6.8 MB, 4 packs. 46 s build. scan_site: 33 tiles = 33 pack tiles, 14 text files, 2.19 M tris; all clean.
  attribution.build(distributable=True) OK (7 required credits, 6 terms records) -> credits/index.html + credits.json.
- Private zone (Z = denylist + 45 m): 326 buildings drawn as public base at L2, 490,760 adapter triangles cut. Scanner first caught a
  real defect (quantisation moved a cut-edge triangle 2 mm into Z) -> cut region grown by 0.05 m; now clean.
- Tests: compiler/tests/test_web1.py 19 tests OK (incl. the real site scan with the owner denylist and the open-only check of the web1 build); tools/check_public_text.py clean on all new files.
- Frame check: region frame digest == report frame; region corners map onto release bounds.

## Browser verification (round 2, LOCAL-MEASURED; table in research/places/web1/DESIGN_NOTES.md 6)
- Pack path via compiler/web/serve.py (stdlib + byte ranges): mode packs; file path via python -m http.server: mode files. Both 0 errors.
- First view (Overview east, cold): 15.6 MB, first frame 0.30 s (pack) / 0.13 s (files), view complete 0.52 / 0.38 s. Bench fps 155.8
  (overview orbit) and 233.4 (street level). All M1 bars met.
- Fixed: base colours linearised + magenta kerb placeholder, stuck Loading label, view names, build id covers views.
- Shots: research/places/web1/shots/01_overview_east.jpg, 02_street1.jpg, 03_street3.jpg, 04_credits.jpg (zone not in any frustum).
- Site rebuilt after the fixes (build 68b6ef0260d1c82a), scan_site clean, test_web1 19 OK, check_public_text clean. Server pids stopped.

## NOT done / residuals
- L1 (release, flat colours) still reads paler than the L2 look: visible LOD change in the distance.
- Measured on one desktop only; phone and the R2 range path untested.
- INTERIM fact-source mapping `usgs_3dep -> us.usgs.3dep@3` pinned in compiler/web/build.py (one HGT-1 height fact; ATTR-4 refused it as
  FACT_SOURCE_UNKNOWN; dropping --height-facts breaks the roof-observation binding). Needs review / adding to compiler/terms/attribution.json.
- attribution DISTRIBUTION_STATUS stays BLOCKED (constant); credits page says so. Publishing needs the owner's go and that change.
- 326 of 1,179 buildings fall in the zone rule: the flat-massing patch is visible and may itself reveal the zone's location (owner question).
- Editor not switched to compiler/web/static/view.js (editor files under edit by another lane).
- `<data>/web1/build` (296 MB, needed only to rebuild the site) can be deleted after browser verification.
- Flags-off identity: no existing file changed by WEB-1 (git status: only new files) - DEDUCED, no rebuild comparison run.

## Owner questions
1. Zone = flat massing over about 28 % of Fells buildings is visibly different: accept, or make the whole demo flat near it / shrink buffer?
2. Accept the interim usgs_3dep fact mapping (or drop that one height fact and re-measure roof observations)?
