# DATA-2 / DATA-3 notes: Baltimore City OSM extract, real density, memory-safe plan (2026-12-15)

Labels: LOCAL-MEASURED unless marked. `<data>` = /home/tecnagamer/open3dearth-data. Nothing here is committed data.

## 1. OSM extract (DATA-2 fetch, DATA-3 merge)
- Fetch: `fetch_osm_tiles.py`, 4x4 tiles of the DATA-1 bbox (-76.72423, 39.18302, -76.51674, 39.3841), query shape of DATA-1
  (tagged nodes, all ways, all relations, `out body geom`), overpass-api.de only, sequential, backoff on 429/502/503/504.
  16 of 16 tiles OK, 1,086,958,189 B raw in `<data>/downloads/city-stage1/osm_tiles/` (MANIFEST.json: URL, query, UTC, bytes,
  sha256, osm3s per tile). Raw tiles KEPT (1.09 GB < 2 GB cap).
- Merge: `merge_osm_tiles.py` (by element id; differing copies -> the newest osm_base; checks sha256, Overpass `remark`,
  duplicate ids). Synthetic test `test_merge_osm_tiles.py` (edge-crossing way deduped, differing copy -> newest, node on a
  shared edge, relation in 3 tiles; refuses bad sha256, incomplete manifest, a tile with a runtime remark). Before DATA-3 it
  failed on: remark not refused, peak RSS not recorded. Both fixed; the strings are freed before the re-read.
- Output `<data>/downloads/city-stage1/osm/city_osm.json`: 419,897,294 B (sha256 3193673e5b9f...eac8) + `.provenance.json`.
  Peak RSS 3.66 GB, 46 s. Config `sources` entry 3 estimated 0.1-0.3 GB: the real file is 0.42 GB (route relations with full
  member geometry are most of the bytes, DATA-2 finding).

| | merged | in tiles | DATA-1 probe (13:23Z) | diff |
|---|---|---|---|---|
| tagged nodes | 119,217 | 119,217 | 119,215 | +2 |
| ways | 457,162 | 461,647 | 457,161 | +1 |
| relations | 3,885 | 5,531 | 3,885 | 0 |

Differing copies 0, duplicate ids 0, ways without geometry 0. The +2/+1 are DEDUCED to be OSM edits between the probe and the
tiles (osm_base 14:23Z..15:28Z); tiling loses nothing (per-type union equals the single-bbox count within edit noise).

## 2. Reader check on the Fells window (`compare_fells_osm.py`)
Fells region box [362330000, 4349100000, 362830000, 4349850000] mm, EPSG:6347. A = the held Fells file
(raw/osm_fellspoint_north_2026-12-08, PLACE-3) -> `load_osm`; B = the city file -> `chunks.osm_precrop` (one chunk = the Fells
box, margin 500 m) -> `load_osm` (the city build's own path); C = `load_osm` on the whole city file.
- building 1,181 / highway 395 / water 1: A = B = C (same keys, tags, geometry exactly).
- coastline: A 1, B 14, C 134 records. Reason: `load_osm` does not clip coastline (by design, EDIT-25), so the record count is
  the input document's. `sea_polygon_ways` on A and B: the same single contributing way (way/187354126), 5 faces, identical sea
  polygon (22,271.7 m2). No generator difference. (fidelity._bergen_water also counts coastline ways but is Bergen-only.)
- The week between the files (2026-12-08 vs 12-15) changed nothing on this window.

## 3. Density (`density_osm.py`)
- Generator building set (closed ways >= 4 points + building multipolygon relations; building nodes not counted): 322,555
  (322,290 ways, 265 relations), 297,934 in the frame. Fells centroid count 1,151 (held file 1,144; rho 0.974).
- Files: `<data>/derived/data2_2026-12-15/density_osm.json` (plan format) and `density_compare.json`.
- Proxy acceptance (DATA-1 rule: OSM rho within +-30% on every dense superblock): **NOT accepted**. 10 of 16 dense superblocks
  (proxy or OSM rho >= 0.25) within; outside: [2,2] 2.15x, [1,1] 1.56x, [0,2] 1.34x, [-2,0] 1.33x, [1,2] 1.33x, [1,-1] 0.57x
  (and [0,0] 0.73x, [-1,-1] 0.71x just inside). 5 superblocks change core size. Frame total: OSM 297,934 vs proxy-equivalent
  252,120 (+18%). **OSM density is used directly.**
- Local peaks (OSM): 512 m box 1,655 buildings (rho 2.00), 768 m box 3,385 (rho 1.82).

## 4. Plan with OSM density (`python -m compiler.web plan --density density_osm.json --table`), ESTIMATE
Outputs in `<data>/derived/data2_2026-12-15/plan_*.json`. Budget 4,500 MiB = 4.395 GiB per chunk.

| plan | chunks (1024/768/512/384/256) | core-h | wall-h (4 w) | disk peak GB | max RSS GB | over budget |
|---|---|---|---|---|---|---|
| OSM, memory_safe OFF | 519 (259/188/72/0/0) | 46.0 | 13.5 | 35.5 | 10.43 | 95 |
| OSM, ON, DATA-2 whole-superblock step | 1,604 (146/132/270/192/864) | 71.3 | 21.0 | 31.3 | 4.38 | 0 |
| **OSM, ON, DATA-3 local split** | **824 (237/132/135/208/112)** | **58.8** | **17.3** | **31.8** | **4.39** | **0** |
| proxy area_eq, ON, local split | 677 (237/175/105/132/28) | 43.4 | 12.8 | 25.8 | 4.38 | 0 |
| proxy area_eq, ON, DATA-2 rule (DATA-2 record) | 810 | 45.8 | 13.5 | 25.7 | 4.34 | 0 |

Stores 23.5 GB, site 5.09 GB, intermediates peak 3.2 GB (OSM, ON, local split). 28 superblocks have split cores.

## 5. The "one hot chunk shrinks the whole superblock" residual: FIXED (DATA-3)
- Root cause: `plan_cores` stepped the core size of the whole superblock until its densest chunk fit.
- Rule now (ONE mechanism, `plan_cores.refine`): the superblock mean picks c0 (unchanged); each c0 core whose own box (core +
  128 m halo, counted from the 128 m cells, unclipped) is over the budget is split into cores of an allowed size that DIVIDES
  it (1024 -> 512/256, 768 -> 384/256, 512 -> 256), the largest size whose sub-cores all fit (recursively; sub-cores still over
  are split again); none fits -> the smallest split, counted in `chunks_over_budget`. Sub-cores stay on the 128 m grid and
  inside the parent core, so the superblock is still partitioned (the existing 64 m lattice partition check and the unique
  name check run unchanged). `memory_steps` now carries `split_cores` per superblock; `memory_step` is on split chunks only.
- Tests (compiler/tests/test_data2_plan.py): new `test_hot_chunk_shrinks_only_its_own_core`, `test_split_takes_a_size_that_fits`
  (768 core with 384 quarters over -> 3x3 of 256), `test_split_is_recursive` (1024 -> 512 quarters, one quarter -> 256): all
  three failed on the DATA-2 code. `test_hot_spot_steps_down_only_its_superblock` asserted one size per superblock (it encoded
  the residual); now it asserts the neighbour superblock keeps 768 and the hot one has a smaller core.
- Not changed: no-density plan, rule-off plan, uniform fields (sizes kept), unreachable peaks are reported.

## 6. Residuals
- Max planned RSS 4.39 GiB vs budget 4.395: on the edge, the RSS model is a Fells fit (ESTIMATE, 2 points); real peaks vary.
- Peak cells are counted by centroid; the box count is unclipped (conservative at the frame edge).
- Core-h rises 46.0 -> 58.8 with the rule on (more chunks: fixed 20 s each + halo overlap). Rule off would need 95 chunks at
  up to 10.4 GB each: not runnable within mem_job_mb.
- Config `sources[3].size_gb` [0.1, 0.3] is below the real 0.42 GB merged file (not edited: shared config; owner decision).
