# DATA-3 checkpoint 1 (2026-12-15)
Done (LOCAL-MEASURED unless marked):
- merge_osm_tiles.py fixed (refuse a tile with an Overpass "remark"; free strings before re-read; peak_rss_mb in provenance);
  synthetic test research/places/data2/test_merge_osm_tiles.py (OK; failed first on remark + rss).
- Merged: <data>/downloads/city-stage1/osm/city_osm.json 419,897,294 B, sha256 3193673e...; nodes 119,217 / ways 457,162 /
  relations 3,885 vs probe 119,215 / 457,161 / 3,885 (+2, +1, 0: edits between probe 13:23Z and tiles 14:23-15:28Z);
  elements in tiles 119,217 / 461,647 / 5,531 (4,485 ways + 1,646 relations deduped); 0 differing copies; 0 duplicate ids;
  peak RSS 3.66 GB, 46 s. Raw tiles kept (1,087 MB).
- compare_fells_osm.py: Fells file vs city file through chunks.osm_precrop + load_osm (and direct): building 1,181, highway 395,
  water 1 identical (keys, tags, geometry); coastline 1 vs 14 (precrop) vs 134 (direct) because load_osm does not clip coastline;
  sea_polygon_ways gives the same single way and identical sea polygon. Peak RSS 3.3 GB. Output scratchpad fells_cmp/.
- density_osm.py -> <data>/derived/data2_2026-12-15/density_osm.json + density_compare.json: 322,555 buildings (297,934 in
  frame), Fells centroid count 1,151 (held file 1,144). Proxy REJECTED: 10 of 16 dense superblocks within +-30% (ratios
  0.574..2.149); 5 superblocks change core size. Use OSM density directly. Local peak rho 2.00 (512 m box).
- Plans (OSM density) in derived/data2_2026-12-15/plan_osm_ms_{on,off}.json: ON 1,604 chunks (146x1024, 132x768, 270x512,
  192x384, 864x256), 71.3 core-h, 21.0 wall-h, disk peak 31.3 GB, max RSS 4.38, 0 over, 28 superblocks stepped.
  OFF 519 chunks (259/188/72), 46.0 core-h, 13.5 wall-h, disk 35.5 GB, max RSS 10.43 GB, 95 over budget.
Next: local refinement fix in plan_cores (split only over-budget cores, sizes dividing the parent, 128 m grid) with fail-first
test in compiler/tests/test_data2_plan.py; re-plan; suites; NOTES.md; DATA-3-final.md.
