# WEB-2 checkpoint 2 (2026-12-14, ~20:20)

## Done since WEB-2-1.md
- build.py refactored into build_site (load) + assemble (site from loaded inputs); LOCAL-MEASURED both build ids unchanged
  (hard 68b6ef0260d1c82a = WEB-1, blend bd859420bb637c0a).
- compiler/web/chunks.py: plan_grid (cores on the R-frame 128 m grid, UTM boxes + Euclidean halo), raster crops + sidecars,
  scratch `git archive HEAD` repo with LOCAL-PROOF registry products, per-chunk route, convert (ownership rule), build_run
  (one chunk at a time, deletes compile + build after conversion, resumable compile), stitch (build.assemble), compare.
  CLI: chunk-build / chunk-stitch / chunk-compare. Tests compiler/tests/test_web2_chunks.py 7 OK + 3 real-run skips.
- research/places/web2/DESIGN_NOTES.md drafted (sections A, B; section 5 numbers pending).

## Running / next (exact continuation)
- 1x1 reference: `chunk-build --grid 1x1 --halo 0 --work <data>/web2/chunks/g1x1` (pid file g1x1.pid, log g1x1.log).
- Then: `chunk-build --grid 2x2 --halo 128 --work <data>/web2/chunks/g2x2`, then again as g2x2_rebuild; `chunk-stitch` each
  into <data>/web2/chunks/site_g2x2 and site_g2x2_rebuild (and site_g1x1); `chunk-compare --single g1x1 --chunked g2x2`;
  rerun test_web2_chunks.py (real-run checks); fill DESIGN_NOTES 5 + handoffs/WEB-2-final.md.
- CLI form: W='import sys; sys.path.insert(0, "."); from compiler.web.__main__ import main; sys.exit(main(sys.argv[1:]))';
  <venv python> -I -B -c "$W" chunk-build --region compiler/real/regions/fellspoint_place3_cv9r.json ...

## Findings so far
- Blockers recorded in DESIGN_NOTES B3 (raster origin, product-scoped registry, facade seed by sequential id, id-bound inputs).

## Checkpoint 3 (appended)
- 1x1 run done (<data>/web2/chunks/g1x1, run.json; stitched site_g1x1 build 52dc5366bc466862, scan clean).
- 2x2 blockers met and handled in the ENGINE (no compiler change): shore_obs is on the region DEM grid and names piers
  -> per-chunk re-index (chunk_shore_obs); compile refused chunks with DOUBLE_OWNERSHIP (building/building steep,
  building/terrain flat) -> (a) OSM extract per chunk without buildings crossing an inner box edge (chunk_osm), (b) box
  edges snapped outward to the fewest building cuts AND to the region's 2 m terrain grid (terrain.build_field anchors its
  2 m grid at the box SW corner; c01's y0 was 1 m off-grid). --us-markings gets the chunk's OSM file (chunk_flags).
- Probe compiles of the 4 aligned chunks running in <data>/web2/chunks/probe (delete after). Then relaunch run2x2.sh.
