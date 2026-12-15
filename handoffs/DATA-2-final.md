# DATA-2 hand-back (2026-12-15, PARTIAL: forced hand-back while the fetch runs)
Status: (c) done and tested; (a) fetch IN PROGRESS; merge, (b) validation and the real-OSM plan NOT yet run.

## (a) Fetch (running, my pid 809914, nice 19, python -I; resumable)
- research/places/data2/fetch_osm_tiles.py -> <data>/downloads/city-stage1/osm_tiles/ (own new dir; MANIFEST.json per
  tile: URL, query, UTC, bytes, sha256, osm3s, headers; ODbL credit + licence). Log: city-stage1/osm_tiles_fetch_log.txt.
- 4x4 grid of the DATA-1 bbox, query = DATA-1 shape (tagged nodes, all ways, all relations, out body geom). Etiquette:
  sequential, >= 10 s gap, /api/status first (it often answers 502 itself), backoff 30 s doubling on 429/502/503/504,
  max 6 tries, split a tile into 4 on runtime remark or 2 gateway timeouts, generic UA, cap 3 GB. overpass-api.de only.
- At 14:30Z: 4 of 16 tiles OK (t00 99.4 MB, t10 29.0, t20 20.4, t30 4.4; 153 MB). Several 502 "at capacity", each
  recovered on try 2.
- Finding (LOCAL-MEASURED, t00): 61 of 67 MB compact are ROUTE relations (train/rail) with full member geometry, repeated
  in tiles. Raw total may reach 1-2 GB (ESTIMATE); merged far less. No reader uses route relations.
- To stop: kill 809914 (own pid). To resume: rerun the same command (done tiles re-hashed, skipped).

## Remaining steps (exact)
1. When the log says DONE: `python -I research/places/data2/merge_osm_tiles.py <data>/downloads/city-stage1/osm_tiles
   <data>/downloads/city-stage1/osm/city_osm.json` (writes city_osm.json.provenance.json; DATA-1 MANIFEST untouched;
   checks: sha256 per tile, id uniqueness, differing copies, counts vs probe 119,215 / 457,161 / 3,885).
2. `python -I research/places/data2/density_osm.py <city_osm.json> <data>/derived/data1_2026-12-15/density_city_area_eq.json
   <data>/derived/data2_2026-12-15/` -> density_osm.json (plan format) + density_compare.json (proxy acceptance +-30%).
3. `python -m compiler.web plan --density <derived>/data2_2026-12-15/density_osm.json --table`; record chunk table,
   core-h, wall-h, disk peak; also with memory_safe.enabled false for comparison.

## (c) Memory-safe chunk size (done)
- compiler/web/city/__init__.py: DensityGrid (summed-area table of the density file), allowed_core_sizes, est_rss_gb,
  rss_budget_gb (mem_job_mb MiB / 1024: stricter reading). plan_cores: the superblock mean picks the size as before; then
  the size steps down (768/512/384/256) until every kept chunk's box (core + 128 m halo, unclipped, counted from cells) has
  estimated RSS <= budget. Deviation from the suggested 95th percentile: the MAX over the actual chunk boxes (strict).
  estimate() uses per-chunk counts when a grid is given; new keys chunks_over_budget, rss_budget_gb, memory_steps, n_box.
  baltimore.json: "memory_safe" block (enabled, extra_core_m [384, 256]); load_config validates the sizes.
- Tests compiler/tests/test_data2_plan.py: 6 failed on HEAD, 6 pass. Suites: test_city1 (25), test_web2*, test_web3*,
  test_data2_plan: 104 passed, 1 xfailed (pre-existing expectedFailure in test_web3_seed). No-density plan unchanged.
- Area_eq proxy re-plan (ESTIMATE): rule OFF 527 chunks, 37.9 core-h, max RSS 6.4 GB, 50 chunks over 4,395 MiB (per-chunk
  counts; DATA-1 said 57 with its own method). Rule ON: 810 chunks (178x1024, 188x768, 252x512, 192x384), 45.8 core-h,
  13.5 wall-h at 4 workers, disk peak 25.7 GB, max RSS 4.34 GB, 0 over; 18 superblocks stepped down.
- Residual: the step-down is per whole superblock (one hot chunk shrinks all 36-144 cores of it): more chunks than needed.
- Note: with a density file, estimate() now uses per-chunk counts, so numbers differ slightly from DATA-1 even rule-off.
