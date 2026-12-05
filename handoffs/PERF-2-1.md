# PERF-2 checkpoint 1 (implementer, Opus 5.5)

## Done
- Hot spot identified: `measurement.py:51` is shapely's own `distance` wrapper; the call site is `compiler/real/scene.py`
  zrule `shapely.distance(shapely.points(x, y), self.water_union)` (79 s of 87 s; 8 s is run_correction, left as is:
  inverse-distance weighting needs every run's distance). LOCAL-MEASURED synthetic: GEOS distance is brute force,
  prepared geometry is not used (20k pts x 50k vertices: 12 s prepared or not).
- STRtree.query 55 s: 20 s `meshing._membership`, 22 s `check_owner_preservation`, 9 s `_box_pairs` (ownership_exact.py,
  forbidden). Cause DEDUCED: small faces are the prepared side, large source polygons are tested per pair.
- New `compiler/real/indexed.py`: `PolygonalDistance` (chunked ring segments + STRtree, inside via intersects_xy,
  ambiguity fallback to brute force) and `intersects_pairs` (swapped STRtree query when all geometries valid).
  Synthetic check: bit-identical, 48x faster (12.1 s -> 0.25 s).
- Wired: scene.py zrule (cached per water geometry object), meshing._membership, check_owner_preservation (failure path
  reproduces original order for identical messages), conform_partition extra_lines loop vectorised.
- Frozen pre-change copy: /home/tecnagamer/open3dearth-data/out/perf2/frozen_pre (git archive HEAD compiler).
- Capture run (pre-change code, real inputs/outputs of zrule distance and _membership) queued behind INT-1 on the heavy
  lock: out/perf2/scripts/capture.py -> out/perf2/capture/*.pkl, build out/perf2/builds/rot_capture.

## Remaining
1. Equivalence tests compiler/tests/test_perf2.py (random + degenerate + captured real data, skip if absent).
2. Back-to-back hooks runs pre/post Rotterdam and Bergen (out/perf2/raw), per-file sha256 compare of releases.
3. Crop DOUBLE_OWNERSHIP diagnosis (PERF-1 crops: out/perf1/regions, data_crop_*).
4. handoffs/PERF-2-final.md.
