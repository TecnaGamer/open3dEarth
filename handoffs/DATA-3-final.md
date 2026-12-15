# DATA-3 hand-back (2026-12-15): DONE, nothing committed
Details: research/places/data2/NOTES.md. Checkpoint: handoffs/DATA-3-1.md. Labels LOCAL-MEASURED unless marked.

## Done
1. Merge: merge_osm_tiles.py fixed (an Overpass `remark` tile is now refused; strings freed before the re-read; peak RSS
   recorded). Synthetic test research/places/data2/test_merge_osm_tiles.py failed first, passes now. Output
   <data>/downloads/city-stage1/osm/city_osm.json, 419,897,294 B (+ .provenance.json). Counts 119,217 / 457,162 / 3,885 vs
   probe 119,215 / 457,161 / 3,885 (+2/+1/0, DEDUCED to be OSM edits made between 13:23Z and 15:28Z). 0 differing copies,
   0 duplicate ids. Peak RSS 3.66 GB, 46 s. Raw tiles kept (1.09 GB).
2. Reader: compare_fells_osm.py checked the Fells window three ways: the held Fells file, the city file via osm_precrop +
   load_osm, and load_osm on the whole city file. Buildings 1,181, highways 395 and water 1 are identical in all three.
   Coastline record counts differ (1/14/134) because load_osm does not clip coastline. The sea polygon and its contributing
   way are identical.
3. Density: 322,555 OSM buildings (297,934 in the frame). Proxy NOT accepted: 10 of 16 dense superblocks are within +-30%,
   and the ratios run 0.57 to 2.15. OSM density is used directly:
   <data>/derived/data2_2026-12-15/density_osm.json (plan format) + density_compare.json.
4. Plan (OSM density, ESTIMATE):
   - Rule OFF: 519 chunks, 46.0 core-h, 13.5 wall-h, disk 35.5 GB, max RSS 10.43 GB, 95 chunks over budget.
   - Rule ON with the DATA-2 rule: 1,604 chunks (864 x 256 m), 71.3 core-h.
   - Rule ON with the DATA-3 local split: 824 chunks (237x1024, 132x768, 135x512, 208x384, 112x256), 58.8 core-h,
     17.3 wall-h, disk 31.8 GB, max RSS 4.39 GiB (budget 4.395), 0 over.
5. Residual fixed: compiler/web/city/__init__.py plan_cores.refine now splits only the over-budget cores. Each one is cut
   into an allowed size that divides it (largest size that fits; recursive), so cores stay on the 128 m grid inside the
   parent. The partition and unique-name checks are unchanged. baltimore.json memory_safe note updated.
   Tests: 3 new tests in compiler/tests/test_data2_plan.py failed on the DATA-2 code and pass now. The old
   single-size-per-superblock assertion encoded the residual and was relaxed to "the neighbour keeps 768 m".
   Suites test_city1, test_web2*, test_web3*, test_data2*: 108 ran, OK, 1 expected failure (already there before DATA-3).

## Open / owner
- The RSS model is a 2-point Fells fit. The max planned chunk (4.39 GiB) sits right at the 4.395 GiB budget.
- The config estimate for the OSM source is 0.1-0.3 GB; the real merged file is 0.42 GB. Not edited.
- Uncommitted: city/__init__.py, baltimore.json, test_data2_plan.py, research/places/data2/*, handoffs/DATA-2*, DATA-3*.
