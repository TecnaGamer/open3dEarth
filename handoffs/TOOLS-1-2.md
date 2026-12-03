# TOOLS-1 checkpoint 2 (2026-12-03)
Evidence (all under /home/tecnagamer/open3dearth-data/build/tools1/):
- pdal/analysis.json: window 620x620 m (9.13 M pts) on Erasmusbrug. SMRF/PMF/CSF (defaults) and SMRF window=40 label 82/66/82/61 % of
  AHN class-26 deck points inside the BGT deck polygon as ground. Deterministic (same sha256 twice). 8-23 s, 1.15-1.6 GB RSS per filter.
  AHN4 class 26 in deck polygon: 10 m cell median Z 8.05..16.7 m (p50 14.47); our compiler plateau 15.321 m (flat rule).
- reproj/: filters.reprojection silently falls back to ballpark when grids absent (Z unchanged: 15.0 instead of 58.61 RD+NAP; 50.0 vs 95.03
  Bergen). filters.projpipeline with explicit +grids logs an error but exits 0 and writes header-only output. `pixi run` activation forces
  PROJ_NETWORK=ON (conda-forge proj4-activate.sh) so PDAL must be invoked directly with explicit env. Grids fetched by PROJ CDN (3 files) into
  reproj/projcache only. A stray ~/.local/share/proj/cache.db created by my first projinfo call was removed.
- roofer/compare.json: v1.1.0-beta.2: 215 footprints, 209 LoD1.2/1.3/2.2 solids, 6 skipped (pointcloud unusable); 31-39 s at -j6, 69 s at -j2,
  RSS 0.27-0.53 GB, 1.9 MB CityJSONSeq. Geometry identical across 2 runs and -j6 vs -j2; only rf_t_run and metadata.referenceDate (wall-clock date)
  differ -> not byte-identical. v1.0.0: geometry differs between two identical runs (170/215 boundaries; volumes differ for 10).
  Versus 3D BAG: roof 50p median diff -0.015 m, p95 |d| 0.49 m; rf_rmse_lod22 median 1.35 vs 3D BAG 0.29 (3D BAG mostly AHN5; default params).
- 3dfier v1.5.0 linux bundle: segfaults in ld.so (bundled glibc; also with glibc and libstdc++ removed from the bundle path). Next: source build.
Next steps: pixi build env (cmake, cxx-compiler, cgal-cpp, boost, gdal, pdal, yaml-cpp, eigen, geos, nlohmann_json, spdlog, pugixml) -> build
3dfier, val3dity, City4CFD from cache/tools1/src; run 3dfier on build/tools1/3dfier/config.yml; val3dity on roofer output; City4CFD if cheap;
SUMO netconvert (pip eclipse-sumo) only if cheap; then write research/tools/TOOLS-1.md. Delete pdal/out_*_r1.las at end (reproducible).
