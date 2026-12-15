# CITY-1 final hand-off (2026-12-15) — implementer, nothing committed

Goal: make the Baltimore City chunked build SAFE TO START (no city build started, nothing downloaded).
Design + measured results: research/places/city1/DESIGN_NOTES.md (sections 1-8 written before the code, 9 results).
Data, scripts and logs: <data>/city1/ (a3.sh, f.sh, killtest.sh, f3x3_term.sh, synth*.sh, rss_run.py, frame_check.py).

## Done (all opt-in; defaults of build_site, chunk-build and chunk-stitch unchanged)
1. Streaming stitch `compiler/web/stream.py` from chunk stores `compiler/web/store.py` (zstd, lossless narrowing,
   per-cell sections). Same bytes as the WEB-3 stitch (s2x2v2: every file, build 166cc4929475498e; 16-chunk synthetic with
   4 L0 cells: every file). Peak RSS 165 MB vs 1,103 MB (4 chunks); 370 MB vs 4,205 MB (16); 424 MB at 64 chunks.
2. Compaction: stores 89 MB vs 347 MB pickles; packs-only sites (`tile_files: false`, scan_site scans packs; sha256 per
   tile instead of raw tiles); every per-chunk temporary deleted per chunk; OSM parsed once and cut per chunk (+500 m).
   City disk peak ESTIMATE about 28 GB (WEB-3 mix) / 87 GB (upper bound), 305 GB free.
3. Crop terms: rule designed in compiler/terms/derived_products.json and HELD (WEB-2 owner question 1, restated below);
   chunks.verify_crops proves crops are pure windows; runs/stitches report terms LOCAL-PROOF, publishable false.
4. Scheduler: SIGTERM/SIGINT (steps' own sessions stopped, jobs released, not counted, exit with a resume message);
   SIGKILL-safe resume (step pidfiles; orphans of our own earlier run stopped by session + start time); memory watchdog
   (newest job released under the floor); load-aware worker count; disk admission; nice 19 (scheduler reniced); version lock
   in the plan digest; unique chunk names (c1_11 / c11_1); atomic writes remove their tmp on failure.
5. WEB-5 gate in chunks (chunk_gate + attribution with sections, fact keys, interim usgs_3dep mapping) and INSTR-3 facade
   objects through the chunks (facade_dump --continue: build + truth from one adapter run, byte-identical build sections;
   objects per REGION L2 tile from the owning chunk, records in the chunk frame, `fac.frame` + requirement
   o3e-facade-frame@1 in index, reader.js and scan_facades). Placement error median 0.10-0.24 mm.
6. City config compiler/web/city/baltimore.json + `plan` / `city-build` / `city-stitch` commands.

## Evidence (LOCAL-MEASURED)
- Fells 2x2 city mode with the s2x2v2 flags: site build id = WEB-3's (credits.json: 2 provenance digests differ, reader.js).
- Fells 2x2 city flags (facade truth): 1,179 facade buildings owned once, 24 objects, scan clean, 19.6 MB site.
- SIGKILL mid-build, rerun: 3 orphan processes per killed step stopped, site byte-identical to the uninterrupted run,
  93/93 store sections identical. SIGTERM mid-run (3x3): stopped in 15 s, 2 jobs released (attempts 0), resumed: 9/9 done, 1,179 facade buildings,
  site bb9aa711e49cf390 19.2 MB, scan clean, stitch 164 MB.
- Tests: compiler/tests/test_city1.py 25 (all 25 fail on HEAD: 6 failures, 19 errors), test_city1_real.py 1; regression
  suites listed in DESIGN_NOTES 9.5: all OK (test_web3_seed 1 expected failure as before).

## Residuals
- LocalFrame is limited to 8,192 m; the city site frame (16.5 x 21 km) uses chunks.site_local (no guard, same floats
  inside 8,192 m). Tiles 10 km from the centre sit about 8 m below the tangent plane (correct 3D, ENU); reader precision
  untested at 10 km (camera-relative matrices: DEDUCED fine).
- No city region JSON yet (city mosaics of DEM and lidar surface, OSM, shore cells): city-build refuses until it exists
  with the configured bbox and CRS; it follows the staged downloads (owner approval).
- Chunks with different photo inputs produce different attribution docs: the stitch refuses (fail closed) until a reviewed
  merge rule exists; the id-bound photo facts (Mapillary facade facts, pavilion order) still need per-chunk id remapping
  (WEB-2 blocker 4), so the city flags carry none of them.
- credits.json cites one chunk's release manifest and build report (WEB-3 behaviour, unchanged).
- The site is one area per build; R2 byte ranges for packs-only sites unverified (HYPOTHESIS until the owner's hosting check).

## Owner questions
1. Crop rule (compiler/terms/derived_products.json held.window_crop.question).
2. Density input for the plan: approve the footprint layer download first (about 0.5-2 GB) so chunk sizes follow density
   instead of the upper bound (1,400 chunks / 165 core-hours vs about 420 / 44 with the WEB-3 mix)?
