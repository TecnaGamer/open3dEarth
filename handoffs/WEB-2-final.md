# WEB-2 final (2026-12-14): blended zone edge (A) + chunk engine (B). Nothing committed.

Detail and tables: research/places/web2/DESIGN_NOTES.md (sections A, B, 5). Labels: LOCAL-MEASURED unless marked.

## A. Blended privacy-zone edge (owner decision "blend the edge")
- compiler/web/build.py: EdgePlan (default `--zone-edge blend`; `hard` = WEB-1). Outside Z, over 90 m, buildings turn into
  public-base massing with probability 1 - smoothstep(d/90) (hash of the building's own footprint), other look triangles
  get downsampled-texture variants (4 levels); massing uses two flat colours = site-wide area-weighted median of the kept
  look (also for L1/L0 buildings). Z and the scanner are unchanged (fail-first test: variant triangle 2 mm inside Z rejected).
- Identity: `--zone-edge hard` rebuild = WEB-1 build id 68b6ef0260d1c82a (byte identity of the site), also after the
  build_site -> assemble refactor.
- Site <data>/web2/site (build bd859420bb637c0a): 326 zone + 75 band massing buildings, 131,086 faded triangles, scan clean.
  Browser (Chrome via claude-in-chrome, serve.py ranges, cold origin): first view 15.91 MB / 234 requests, first frame
  79 ms after reader start (start 57 ms after navigation), view complete 280 ms, 224.2 fps overview / 237.4 fps street.
- Looked at the edge in the browser (not saved: private): the old white patch became brick/grey massing that interleaves
  with the look; the texture fade is barely visible from 300 m. The core is still recognisable as "simplified".
- Leak (DEDUCED + measured): fade depends on distance to Z only; core unchanged, so the centre is as recoverable as in WEB-1.
  Naive centre estimators err 30.5/33.1 m (hard) vs 52.2/55.4 m (blend); not a proof against a careful observer.

## B. Chunk engine (compiler/web/chunks.py; CLI chunk-build / chunk-stitch / chunk-compare)
- Ownership: cores on the region frame's 128 m grid; whole building -> chunk of its footprint's representative point;
  other triangles by centroid; compile box = core + 128 m halo (UTM, clipped to the region). One chunk at a time;
  compile + build dirs deleted after conversion; stitch through build.assemble (same zone rule and scans).
- Fells 2x2 vs 1x1 of the same box, same engine and flags: buildings 1,179 = 1,179 (missing 0, extra 0, owned twice 0,
  2 differ in geometry hash), trees 786 = 786 (1 differs), footway/road/kerb/water area per key identical, terrain total
  identical (split into more keys), 0 L2 triangles kept by two chunks, seam ground gap 0.09 m2 + 3.3 m2 extra in an
  8,961 m2 band, seam overlap 186.8 vs 95.4 m2. Owned buildings clipped by their box: 0.
- Byte-identical rebuild: second full 2x2 run -> identical stitched site (build 179bb1d99c3a6aa2) and identical owned data.
- Time: 1x1 329 s (14.6 min/km2), 2x2 727 s (32.3 min/km2; boxes 2.1x the region because of the halo). Tiles 25.1 vs
  26.3 MB (67 vs 70 MB/km2). Peak intermediates 306 MB per chunk.
- Blockers found and how handled (no compiler/real, adapter, verify, rules or export_package change; flags-off output of
  the compiler untouched): raster origin check -> window crops; product-scoped terms registry -> LOCAL-PROOF records in a
  clean `git archive HEAD` copy only (repo registry untouched); shore_obs on the region DEM grid -> re-indexed copy; compile
  DOUBLE_OWNERSHIP at chunk edges -> edges snapped to the region's 2 m terrain grid + fewest building cuts, and buildings
  crossing inner edges dropped from the chunk's OSM extract; adapter needs a route -> generated per chunk.
- NOT solved (design notes B3): facades are seeded by the sequential feature id, so the chunked look differs from the single
  build (only 19 % of L2 triangles match at 1 cm) and depends on the grid; id-bound derived inputs (observations, shapes,
  roof elements, height facts, pavilion order, tree evidence) and OSM furniture are not in the chunk-safe flag set, so the
  chunk proof is NOT the WEB-1 open-only look.

## Files
- Code: compiler/web/build.py, compiler/web/chunks.py (new), compiler/web/__main__.py.
- Tests: compiler/tests/test_web2_edge.py (13 OK), compiler/tests/test_web2_chunks.py (10 OK incl. real runs), test_web1 19 OK.
  tools/check_public_text.py clean on all new files.
- Shots: research/places/web2/shots/01_overview_east_blend.jpg, 02_street2.jpg, 03_street3.jpg,
  04_chunked_seam_x_street.jpg, 05_chunked_seam_x_above.jpg, 06_chunked_seam_y_building_across.jpg.
- Data (<data>/web2, 1.6 GB): site, site_hard, chunks/{g1x1,g2x2,g2x2_rebuild} (owned .pkl + texcache + crops),
  chunks/site_g1x1, site_g2x2, site_g2x2_rebuild, compare_1x1_2x2.json. Deletable after review: site_hard, g2x2_rebuild,
  site_g2x2_rebuild (about 0.5 GB); <data>/web1/build still needed to rebuild the Fells site.
- Servers stopped (own pids only), browser tabs closed.

## Owner / reviewer questions
1. Terms registry: accept a reviewed rule "a window crop / re-index of a listed product inherits its terms (parent sha256
   in the sidecar)" for city chunks, instead of one product record per chunk?
2. Facade seed: add an opt-in adapter flag to seed by class + external key (changes the look of every building; needed
   for grid-independent chunked builds and stable community edits)?
3. Zone edge: is the blended massing core acceptable for the public demo, or should the zone be hidden further (larger Z,
   decoy blends, or a whole district in massing)?
