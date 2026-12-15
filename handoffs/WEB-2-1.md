# WEB-2 checkpoint 1 (2026-12-14)

## Done
- Part A code: compiler/web/build.py EdgePlan (blended zone edge, default `--zone-edge blend`; `hard` = WEB-1 patch).
  LOCAL-MEASURED: hard mode rebuild reproduces the WEB-1 build id 68b6ef0260d1c82a (site <data>/web2/site_hard).
  Blend site <data>/web2/site (build 1ee76a11714f0bf6): 326 zone buildings + 75 band massing buildings as base,
  131,086 adapter triangles on fade variants, scan_site clean (inside build). Script <data>/web2/site.sh blend|hard OUT.
- Part B probe: compile-region of a chunk box refuses: `dtm: raster origin != bbox corner` (sources.load_dtm checks the
  raster's NW origin against the bbox). Cropped rasters get new sha256 values, and compiler/terms/registry.json is
  product-scoped (us.usgs.3dep.dem1m / lpc_surface records list exact sha256 values) -> UNKNOWN_TERMS for any crop.
- Feature ids are sequential (f-o3e-default-NNN); stable identity = external_keys (+class); positions in ECEF quanta.
- Adapter build needs a route inside the release (RT.resolve) and id-bound derived inputs (remap_ids fails on missing ids).

## Plan / remaining
- B: chunk engine compiler/web/chunks.py: grid on the region frame's 128 m L2 grid, halo, raster crops + sidecars, run
  compile in a clean `git archive HEAD` copy whose terms registry gets LOCAL-PROOF product records for the crops (repo
  registry untouched), adapter build with a chunk-safe flag set + generated per-chunk route, owned-triangle conversion
  (centroid in core), delete intermediates, stitch; compare 1x1 vs 2x2; rebuild twice for byte identity.
- A: browser measurement (serve.py), screenshots research/places/web2/shots/, tests test_web2*.py, leak analysis.

## Checkpoint 2 (same file, appended)
- A done: blend site <data>/web2/site build bd859420bb637c0a (massing colours = site-wide area-weighted MEDIAN of the kept
  look, walls/roofs; also used for L1/L0 buildings in blend mode). Browser (127.0.0.1:8744, cold origin, pack path): first view
  15.91 MB / 234 requests, first frame 79 ms after reader t0 (t0 = 57 ms after navigation), view complete 280 ms, bench fps
  224.2 overview / 237.4 street 1. Shots research/places/web2/shots/01-03 (frustum check: 0 zone+band points visible).
- Edge looked at in the browser (NOT saved, private): with massing colours the core reads as simplified brick/grey massing,
  band massing interleaves; texture fade too subtle to see at 300 m.
- Leak (scratchpad leak.py, scalar errors only): simple centre estimators err 30.5/33.1 m on the hard site, 52.2/55.4 m on
  the blend site.
- Tests compiler/tests/test_web2_edge.py 13 OK; test_web1 19 OK. Servers stopped (own pids).
- Next: Part B chunk engine.
