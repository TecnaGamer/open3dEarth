# DATA-2 checkpoint 1 (2026-12-15)
- Fetch running: research/places/data2/fetch_osm_tiles.py (pid in session scratchpad fetch.pid; nice 19, python -I) into
  <data>/downloads/city-stage1/osm_tiles/ (own new dir; MANIFEST.json per tile: URL, query, UTC, bytes, sha256, osm3s,
  headers; ODbL credit). 4x4 grid of the DATA-1 bbox; same query shape as DATA-1 (tagged nodes, all ways, all relations,
  out body geom), [timeout:240][maxsize:512 MiB]; >= 10 s gap, /api/status first (often 502 itself), backoff 30 s doubling
  on 429/502/503/504, max 6 tries, split into 4 on runtime remark or 2 gateway timeouts. Log osm_tiles_fetch_log.txt.
  Resume = rerun the same command (done tiles re-hashed). Generic UA "osm-tile-fetch/1.0 (...)".
- Finding: tile t00 = 99 MB (pretty JSON), 61 of 67 MB compact are ROUTE relations with full member geometry (train/rail
  routes), repeated in many tiles; raw total may reach 1-2 GB (ESTIMATE), merged much less. Cap guard 3 GB in the fetcher.
- Q3 implemented: compiler/web/city/__init__.py DensityGrid (summed-area table), allowed_core_sizes, est_rss_gb,
  rss_budget_gb (MiB/1024), plan_cores memory step-down per superblock (768/512/384/256) until every kept chunk box (core +
  halo, counted from cells) is within mem_job_mb; estimate uses per-chunk counts; chunks_over_budget reported.
  baltimore.json: "memory_safe" block. Tests compiler/tests/test_data2_plan.py: 6 failed on HEAD, 6 pass now.
- Proxy re-plan (area_eq) with the rule: 810 chunks (178x1024, 188x768, 252x512, 192x384), 45.8 core-h, 13.5 wall-h,
  disk peak 25.7 GB, max RSS 4.34 GB, 0 over budget; 18 superblocks stepped down.
- Scripts written, not yet run: merge_osm_tiles.py (<tiles_dir> <out_json>), density_osm.py (<osm> <proxy> <out_dir>).
- Next: wait for tiles; merge into downloads/city-stage1/osm/city_osm.json (+ .provenance.json; DATA-1 MANIFEST untouched);
  density_osm -> <data>/derived/data2_2026-12-15/; plan with density_osm.json (rule on and off); regression suites
  (city1, web2*, web3*); NOTES.md + DATA-2-final.md.
