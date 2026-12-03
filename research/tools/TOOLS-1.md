# RESEARCH REPORT: existing tools on our real slices (PDAL, Roofer, 3dfier, City4CFD, CGAL, val3dity, SUMO netconvert)

- Task: TOOLS-1   Role: tool evaluator   Author model: Claude Opus 5.5   Date: 2026-12-03
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION
- Scripts: `tools/eval/` (measure.py, pdal_bridge_eval.py, pdal_reproj_test.sh, make_footprints.py, roofer_eval.sh,
  roofer_compare.py, prep_3dfier.py, run_3dfier.sh, analyse_3dfier.py, build_cxx.sh, sumo_netconvert_eval.py).
  Outputs: `/home/tecnagamer/open3dearth-data/build/tools1/`. Envs: `/home/tecnagamer/open3dearth-data/envs/{pixi,pdal,cxxbuild,roofer,3dfier,sumo}`.
- Machine was shared (load average 5-20 from other jobs), so wall times are indicative only (LOCAL-MEASURED, noisy).
  Peak RSS = ru_maxrss of the largest child process. All runs `nice -n 19`, at most 6 threads.

## 1. Executive summary
1. **PDAL 2.10.2: REUSE** (BSD-3-Clause) as an external CLI for point-cloud reading, cropping, class selection and conversion.
   Its ground filters (SMRF, PMF, CSF, defaults and SMRF window=40) label **61-82 % of the Erasmusbrug deck points as ground**.
   They cannot find bridges, so bridges must come from vector authority (BGT, NVDB) plus AHN class 26. AHN4 class 26 directly
   gives the deck elevation: measured crown about 16.4-16.7 m NAP against our flat rule of 15.32 m (LOCAL-MEASURED).
2. **Datum grids: two silent-failure traps** (LOCAL-MEASURED). (a) `filters.reprojection` without grids falls back to a ballpark
   transform, keeps NAP or NN2000 heights as ellipsoidal (43.6 m and 45.0 m errors) and exits 0. (b) `filters.projpipeline` with explicit
   `+grids` logs an error, **exits 0 and writes a header-only file**. Also, `pixi run` (conda-forge proj activation) **forces
   PROJ_NETWORK=ON**. With grids present, PDAL honours nl_nsgi_rdtrans2018, nl_nsgi_nlgeo2018 and no_kv_HREF2018B. Coordinate with GEO-1.
3. **Roofer v1.1.0-beta.2: DEFER as an external process for Norway only.** The official binary ran first time. It produced LoD 1.2/1.3/2.2 for
   209 of 215 BAG footprints in 31-39 s at 0.5 GB. Geometry was identical across runs and thread counts, but the output is not byte-identical:
   `rf_t_run` and `metadata.referenceDate` (wall-clock date) change between runs. 3D BAG roof heights agree (median -0.015 m). v1.0.0
   is geometrically non-deterministic and gave 14 val3dity-invalid primitives against 1 for beta.2. For NL, 3D BAG (CC BY 4.0) already is
   Roofer output, so we do not need to run Roofer there. GPL-3.0.
4. **3dfier v1.5.0: REJECT as authority, keep as a reference baseline.** The official Linux bundle segfaults here. The source build works:
   72 s, 0.78 GB, byte-identical output. But it is not physically coherent: the Erasmusbrug deck has vertices at -1.36 m, and 11.4 % of
   primitives are val3dity-invalid. GPL-3.0.
5. **val3dity 2.7.0: REUSE as an external GPL oracle** (source build, 122 s compile). It detects deliberately invalid fixtures and
   separates Roofer versions.
6. **City4CFD 0.8.2 (AGPL-3.0): REJECT.** The source build works (310 s). In 49.6 s at 1.39 GB it reconstructs 113 buildings in a
   300 m radius, but two identical runs give different meshes, and it has no bridge concept. **CGAL 6.2.1** (conda-forge cgal-cpp, GPL/LGPL per file): builds fine as a dependency.
   DEFER direct use, because Manifold (Apache-2.0) is already present. **SUMO netconvert 1.28.0: DEFER**. It is deterministic except for a header
   comment and handles OSM `layer` only as synthetic heights (6 m per layer).

## 2. Requirements and problem IDs
Bridge and stacked-surface authority (DESIGN_M1 deck rule, DESIGN_M1b), determinism (byte-identical L0 compiles; ban on wall-clock
decisions, SYNTHESIS s1.4), licence separation (GPL/AGPL outside the compiler package, RESOURCE_REQUEST), datum correctness (DESIGN_M1/M1b
constant geoid offsets, owned by GEO-1), building LoD (M1 uses LoD1 from 3D BAG attributes).

## 3. Decision table
| tool | version | licence (file read) | install result | test result | time / peak RSS | verdict | reason | evidence path |
|---|---|---|---|---|---|---|---|---|
| PDAL | 2.10.2 (git 11cc07), conda-forge; GDAL 3.13.3, PROJ 9.9.0 | BSD-3-Clause (`libpdal-core` LICENSE.txt; no GPL clauses in it) | OK. pixi 0.85.0 standalone (sha256 verified against release .sha256 and the GitHub digest); post-link scripts not run; env 946 MB | read/crop/convert OK; SMRF/PMF/CSF run but put 61-82 % of deck points in ground; deterministic (same sha256 twice) | crop 9.1 M pts 13 s / 145 MB; SMRF 8 s / 1.15 GB; PMF 8 s / 1.16 GB; CSF 22 s / 1.6 GB | **REUSE** (external CLI) | permissive, fast, deterministic; ground filters are not a bridge solution | build/tools1/pdal/analysis.json, run_results.json |
| PDAL + PROJ grids | as above | PROJ MIT; grids per PROJ CDN | grids fetched on demand by PROJ CDN into build/tools1/reproj/projcache (3 files, about 0.8 MB of chunks) | grids honoured when present; silent ballpark fallback or empty output when absent (see s5.2) | under 1 s | **REUSE with guards** | must invoke without `pixi run` activation, set PROJ_NETWORK explicitly, and check point counts and Z | build/tools1/reproj/*.log, *.out.csv |
| Roofer | v1.1.0-beta.2 (commit 4c7e183 = source tag) and v1.0.0, official linux-x86_64 binaries | GPL-3.0 (repo LICENSE) | OK (sha256 verified against the GitHub digest; chmod +x needed) | 215 footprints: 209 LoD1.2/1.3/2.2, 6 "pointcloud unusable"; beta.2 geometry identical over 3 runs (j6, j6, j2); v1.0.0 geometry differs run to run | beta.2: 31-39 s at -j6, 69 s at -j2; 0.27-0.53 GB; output 1.9 MB CityJSONSeq | **DEFER** (Norway, external process, pin beta.2 or later) | NL has 3D BAG; Bergen has no point cloud or official footprints yet; GPL; output not byte-identical | build/tools1/roofer/compare.json, *.measure.json, val3dity/*.report.json |
| 3dfier | v1.5.0 | GPL-3.0 (repo LICENSE) | official bundle: **segfault** (see s6); source build OK (25 s compile) | 1602 BGT polygons into CityJSON 1.0 + OBJ; byte-identical twice; val3dity 88.6 % valid; bridge deck z_min -1.36 m | 72-75 s / 0.78 GB; 14 MB CityJSON, 13 MB OBJ | **REJECT** (as authority); keep as a comparison baseline | no grade-separation inference, invalid primitives, deck dropped to water at edges; GPL | build/tools1/3dfier/analysis.json, run_a.log, val3dity/3dfier_run_a.report.json |
| City4CFD | 0.8.2 (commit b0763985) | AGPL-3.0 (repo LICENSE) | source build OK, 310 s at -j6, 2.7 GB (no official linux binary) | 113 LoD2.2 buildings + 3 failed in the 300 m radius; terrain, water and domain OBJ; **two runs differ** (OpenMP); no bridge handling | 49.6 s / 1.39 GB; 9.8 MB OBJ | **REJECT** | AGPL, non-deterministic, CFD-domain product with no stacked structures | build/tools1/city4cfd/run_{a,b}/, run_a.log, cxx/City4CFD-0.8.2.build.log |
| CGAL | 6.2.1 (conda-forge cgal-cpp) | GPL-3+/LGPL-3+ per file; some BSL files (pkg LICENSE) | OK (header library in envs/cxxbuild) | compiled into val3dity, 3dfier and City4CFD without patches | n/a | **DEFER** (direct use) | no current need beyond val3dity; GPL packages (e.g. PMP, Nef) need a licence decision; Manifold already covers booleans | envs/cxxbuild/pixi.lock |
| val3dity | 2.7.0 (tag commit fbe9e4d) | GPL-3.0 (repo LICENSE) | not on conda-forge or PyPI; source build OK, 122 s, 2.5 GB peak | open-cube fixture -> 302 SHELL_NOT_CLOSED; Roofer beta.2 1 of 845 invalid, v1.0.0 14 of 839 | about 1 s per file, 37-138 MB | **REUSE** (external oracle, CI-only) | detects defects, fast; GPL stays outside the package | build/tools1/val3dity/ |
| SUMO netconvert | eclipse-sumo 1.28.0 wheel (hash-pinned; 1.29.0 was published today and not chosen) | EPL-2.0 (wheel LICENSE; PyPI: "EPL-2.0 OR GPL-2.0-or-later") | OK (own venv, --only-binary, --require-hashes; wheel 148.5 MB) | Rotterdam 959 edges, Bergen 2364 edges; identical except header comment; Z = layer x 6 m (synthetic) | 0.4-0.7 s / 90 MB | **DEFER** | useful later for lane topology and OpenDRIVE export; no absolute elevation | build/tools1/sumo/summary.json |
| ASAM OpenDRIVE QC | - | - | not attempted | - | - | **DEFER** | we produce no OpenDRIVE yet; not cheap in this task | - |

## 4. Inputs used (real slices)
- AHN4 point cloud: the publisher (basisdata.nl hwh-ahn) offers only whole sheet LAZ files (about 8 GB). **No COPC or EPT was found.**
  The Rotterdam slice lies in sheet **37HN1**, not the 37E* sheets that DATA-2 HEADed (sheet extents read from the GeoTiles lasinfo
  summaries: 37E* covers x 80-90 km, 37HN1 covers x 90-95 km and y 431.25-437.5 km). I downloaded GeoTiles sub-tile `AHN4_T/37HN1_08.LAZ`
  (TU Delft GeoTiles, sub-tiling CC BY 4.0, AHN data CC0 per DATA-2): 374,365,486 B, sha256 8d6f03b5...22c3, extent x 91980-93020 and
  y 434980-436270, 38.2 M points, LAS 1.4 PDF 8, AHN classes 1/2/6/9/26. Provenance:
  `cache/tools1/dl-ahn4t-37HN1_08/37HN1_08.LAZ.provenance.json`. It covers about 0.6 km2 of the 1 km2 slice, including the north half of
  the Erasmusbrug.
- BGT and BAG footprints from raw/ (current-version filter, same rule as `compiler/real/sources.is_current_bgt`): 215 BAG footprints
  fully inside x 92300-93000 and y 435400-436250; 1602 BGT polygons intersecting the same window.
- No Bergen point cloud was acquired (DATA-3; Hoydedata LAZ not attempted here). **All point-cloud tests are Rotterdam-only.**
  Bergen was used only for the datum test and SUMO.

## 5. Comparative evaluation (measurements)
### 5.1 PDAL ground filters on the bridge (LOCAL-MEASURED; window x 92400-93020, y 435650-436270, 9,133,296 points)
Reference = AHN4's own classes. 685,515 points lie inside the BGT deck polygons (levels 1 and 3); 669,686 of them (97.7 %) are AHN class 26.
| filter | deck class-26 points labelled ground | recall of AHN ground | precision* | wall / RSS | deterministic |
|---|---|---|---|---|---|
| SMRF defaults | 548,685 (81.9 %) | 0.998 | 0.574 | 8.3 s / 1.15 GB | yes |
| PMF defaults | 439,128 (65.6 %) | 0.957 | 0.602 | 7.8 s / 1.17 GB | yes |
| CSF defaults | 551,335 (82.3 %) | 0.975 | 0.599 | 22.3 s / 1.60 GB | yes |
| SMRF window 40 | 406,745 (60.7 %) | 0.998 | 0.598 | 10.5 s / 1.15 GB | yes |
*Precision is depressed mainly by AHN class 9 (water, 1.32 M points), which every filter calls ground. That is acceptable for a DTM.
DEDUCED: a ground filter on its own would produce a DTM with the Erasmusbrug deck draped in as terrain, which is the exact failure our
ownership gate blocks (COLLAPSED_STACKED_CROSSING). Bridges need vector identity (BGT overbruggingsdeel, NVDB Bru). For NL, AHN class 26
already separates them. Parameter tuning beyond one SMRF variant was not explored.

**Deck elevation (LOCAL-MEASURED):** AHN4 class 26 inside the main Erasmusbrug deck polygon (n = 665,427). The 10 m cell median Z ranges
8.05-16.7 m NAP (185 cells, median of cells 14.47). Raw percentiles: p5 8.65, p50 14.92, p75 16.44, p95 32.5, p99 61.0 (pylon and cables).
Our compiler emits a flat plateau at **15.321 m** (rule g_ref + 4 m x level). So the real crown is about 1.1-1.4 m higher, and the real
deck ramps by about 8.6 m inside this window, where ours is flat. 3dfier on the same deck: p50 10.74, max 15.24, min -1.36 m.
Recommendation (DEDUCED): for NL, derive deck Z from AHN class 26 per cell (robust median) inside the BGT deck polygon, and keep the rule
only as a fallback. This is a candidate for the compiler owner, not a change made here.

### 5.2 PDAL and the official datum grids (LOCAL-MEASURED; build/tools1/reproj)
Points: RD (92900, 436000, NAP 15.0) and UTM33 (-31170, 6733600, NN2000 50.0), transformed to EPSG:4937 (ETRS89 3D).
| case | result Z | exit code | note |
|---|---|---|---|
| filters.reprojection, grids absent, PROJ_NETWORK=OFF | 15.000 / 50.000 | 0 | **silent ballpark**: height unchanged; horizontal shift about 4 cm |
| filters.reprojection, grids via CDN | 58.608 / 95.033 | 0 | grids used: nl_nsgi_rdtrans2018.tif, nl_nsgi_nlgeo2018.tif, no_kv_HREF2018B_NN2000_EUREF89.tif |
| filters.projpipeline with explicit +grids, absent | header-only file | **0** | PROJ error 1029 is logged but the exit code is still 0 |
| filters.projpipeline, grids via CDN | 58.608 | 0 | same as reprojection with grids |
- `pixi run` sources the conda-forge `proj4-activate.sh`, which **overrides PROJ_NETWORK to ON** unless proj-data is installed.
  My first test therefore wrongly appeared to work offline. Consumers must call the binary directly with an explicit environment
  (as done in pdal_reproj_test.sh) or install the grids.
- Side note for GEO-1 (DEDUCED): the compiler constants (NAP + 43 m, NN2000 + 47 m) differ from the grid values at these points by
  0.61 m and about 1.97 m. GEO-1 owns the fix. I did not install grids into any env.
- Housekeeping: my first `projinfo` call (network forced ON) created `~/.local/share/proj/cache.db` (98 KB). I removed it after
  confirming its creation time matched my call. All later runs set PROJ_USER_WRITABLE_DIRECTORY under build/tools1.

### 5.3 Roofer against 3D BAG and our scene (LOCAL-MEASURED)
- Inputs: 215 BAG footprints and the AHN4 sub-tile, with default parameters plus `--lod12 --lod13 --lod22`. Results: 209 reconstructed, 6
  "skip" (pointcloud unusable); roof types slanted 189, horizontal 11, multiple horizontal 9, unknown 6.
- Agreement with 3D BAG on the 209 matched buildings (3D BAG point-cloud source: AHN5 187, AHN4 19, AHN3 3):
  roof 50p difference median -0.015 m, p95 |d| 0.49 m; ground difference median -0.016 m, p95 0.45 m. Outliers reach 17.7 m on 50p and
  168 m on roof max (single buildings, not investigated).
- Roofer's own rf_rmse_lod22 has median 1.35 m (p95 2.89) against 3D BAG b3_rmse_lod22 median 0.29 m. HYPOTHESIS: the gap comes from
  default parameters and AHN4 instead of AHN5. It was not tuned. 37 buildings were flagged `_HIGHEST_YET_INSUFFICIENT_COVERAGE`.
- Determinism: beta.2 had 0 geometry differences and 0 attribute differences except `rf_t_run` (168-173 buildings), across
  j6 against j6 and j6 against j2. File sha256 differs, and `metadata.referenceDate` is the run date. v1.0.0 had 170 of 215 buildings with
  different boundaries and 10 with different volumes between two identical runs. This confirms the published v1.1 wall-clock fix
  (EXTSYN-A) on our data.
- val3dity: beta.2 has 214 of 215 features valid (one 303 NON_MANIFOLD); v1.0.0 has 14 invalid primitives (102, 104, 302, 303, 307).
- Compared with our scene: our M1 compile emits 346 LoD1 buildings for the whole 1 km2 (3D BAG height attributes, 3D BAG LoD2.2 unused),
  147 s in total and 1.9 GB peak for all layers. Roofer gives LoD2.2 at 3D BAG quality. For NL, consuming the 3D BAG LoD2.2 solids directly
  gives the same benefit with no GPL tool in the chain (DEDUCED; licence status of tool outputs is not legal advice).
- To reuse Roofer as an external process: strip `rf_t_run` and `referenceDate` (or normalise them) before hashing, pin beta.2 or later, and
  run outside the compiler package. Process separation does not by itself settle GPL questions (RESOURCE_REQUEST).

### 5.4 3dfier (LOCAL-MEASURED)
- Output: 1602 objects (Road 606, PlantCover 324, Building 284, LandUse 274, GenericCityObject 87, Bridge 16, WaterBody 11), 187,576
  vertices, CityJSON 1.0, 14.1 MB (OBJ 13.2 MB). Runs a and b are byte-identical (sha256 1a0866c6... and baef61ee...).
- Bridges: the Erasmusbrug deck is a LoD1 MultiSurface with Z from -1.36 to 15.24 m (p50 10.74). The level-1 deck runs 5.61-13.14 m.
  The negative minimum means some deck vertices are pulled down to water or ground level (`handle_multiple_heights` with
  class-26 points). This is not a stacked, clearance-respecting deck. Many "CDT update; point location ... on vertex" warnings appear.
- val3dity (-p MultiSurface for non-solids): 1420 of 1602 valid (88.6 %). Errors: 151 x 104 RING_SELF_INTERSECTION,
  39 x 102, 7 x 306, 6 x 303. 2 BGT input polygons were invalid ("Hole lies outside shell").
- Input quirk: 3dfier's PDAL reader rejects our LAS 1.4 PDF 8 sub-tile with the verbatim message "readers.las: Extra byte specification
  exceeds point length beyond base format length." / "ERROR: corrupt file", although PDAL 2.10.2 itself reads it. Converting it to LAS 1.2
  PDF 1 (PDAL, 57.6 MB LAZ, overlap flags dropped) works around this.

### 5.5 City4CFD 0.8.2 (LOCAL-MEASURED)
- Build: the source build at tag 0.8.2 with the pixi cxxbuild env (CGAL 6.2.1, Boost 1.90, GDAL 3.13.3, GEOS 3.15.1, Eigen 5.0.1, GCC 15.3)
  succeeded without patches: 126 targets, 310 s wall at -j6, 2.7 GB peak. City4CFD bundles its own copies of roofer, val3dity, LAStools and CSF
  under thirdparty/.
- Input: AHN ground (classes 2 and 9) and building (class 6) points from the LAS 1.2 window; 215 BAG footprints; BGT water as a
  SurfaceLayer. The config was the TUDCampus example with point of interest (92650, 435825), influence region 300 m, LoD 2.2,
  complexity 0.7, and a rectangular domain with a 300 m top.
- Result: 113 buildings reconstructed and 3 failed ("Found no points belonging to the building"). It writes separate OBJ meshes for
  Buildings (30k vertices), Terrain (64k), Water (46k) and the domain boundary faces, all translated by -(92650, 435825). Total 9.8 MB.
  49.6 s wall, 86 s user, 1.39 GB peak.
- **Not deterministic:** two identical runs gave different Buildings (30,436 against 30,440 vertices) and Terrain (64,160 against 64,123)
  meshes, and a different byte order for Water. OpenMP was enabled. OMP_NUM_THREADS was not set, so the run may have used more than
  6 threads (user/wall ratio 1.7). This is a process deviation, noted here.
- No bridge concept: `grep -i bridge` over src/ gives 0 hits. Its terrain is a CFD-oriented smoothed surface, with water as a flat layer.
- Verdict **REJECT** for our compiler (AGPL-3.0, non-deterministic, CFD domain product with no stacked structures). It remains a possible
  external generator of CFD domains if a wind-simulation use case appears (SPECULATION).

### 5.6 SUMO netconvert (LOCAL-MEASURED)
Our Overpass JSON was converted to OSM XML (highway ways only) and run with `--osm.layer-elevation 6 --osm.elevation true`.
Rotterdam: 529 ways (35 bridge, 6 tunnel, 45 layer-tagged) gave 959 edges, Z -6..12 m. Bergen: 1332 ways (25 bridge, 32 tunnel) gave
2364 edges, Z -12..12.19 m. It warned about 138 edges with an implausible grade. Two runs are identical once the XML header comment
(which contains a timestamp) is removed. Z is relative synthetic layer height, not terrain-referenced. It is not a geometry authority.

## 6. Failure modes and limitations
- 3dfier official Linux bundle (verbatim): the bundle ships `libc.so.6`, `libm.so.6`, `libdl.so.2` and `libresolv.so.2`. With
  `LD_LIBRARY_PATH=<bundle>/lib`: `--version` gives exit 139 (SIGSEGV), and running the config gives SIGSEGV after 0.1 s. Shell tools under
  that path fail with "version `GLIBC_2.38' not found". With glibc removed (envs/3dfier/v1.5.0/lib-noglibc), and also with libstdc++ and
  libgcc_s removed, it still gets SIGSEGV. The stack trace sits inside ld-linux-x86-64.so.2 (relocation, via __gettimeofday of the bundled
  libc). The system has glibc 2.42 and GCC 16. Source build: no errors.
- Roofer outputs depend on the run date (referenceDate) and run time (rf_t_run). PDAL `projpipeline` reports failure only in the log.
  `filters.reprojection` falls back silently. `pixi run` changes PROJ_NETWORK.
- Point-cloud coverage is 0.6 km2 of one slice, in one city, from one AHN epoch. No Bergen point cloud. Ground filters were not tuned
  beyond one variant. Wall times are noisy because the machine was shared.
- The GeoTiles sub-tile is third-party re-tiling (CC BY 4.0 attribution to GeoTiles is required if redistributed). It is for evaluation
  only and was not added to raw/.

### Resource accounting (LOCAL-MEASURED)
- Network, ESTIMATE from on-disk sizes: about 3.4 GB. That is conda-forge packages at about 2.2 GB compressed cache (the
  `cache/pixi` size), the AHN sub-tile at 374 MB, git clones at 456 MB, the SUMO wheel at 149 MB, Roofer x2 plus 3dfier at 111 MB,
  pixi at 33 MB, and PROJ grid chunks under 1 MB.
- Disk under the data root: envs (new) 3.8 GB, cache 3.3 GB, build/tools1 0.9 GB (the 2 GB of reproducible filter LAS outputs were
  deleted). /home free: 645 GB.

## 7. Cross-system dependencies
GEO-1 (datum grids: silent-fallback findings, PROJ_NETWORK override, constant-offset errors). Compiler owner (deck Z from AHN class 26;
3D BAG LoD2.2 use). DATA (37HN1 sheet correction; GeoTiles sub-tiles as a bounded AHN source, under 1 GB each; no AHN COPC found).
Licence register (BACKLOG LIC): PDAL BSD-3; Roofer, 3dfier and val3dity GPL-3.0; City4CFD AGPL-3.0; CGAL GPL/LGPL; SUMO EPL-2.0 or GPL-2+.

## 8. Experiments and acceptance criteria (set before running)
- PDAL bridge test: pass if a filter keeps at least 90 % of deck class-26 points out of ground. **All four failed** (lowest leak 60.7 %).
- Datum: pass if the tool either applies the grid or fails loudly (non-zero exit). **Fail** for both filters when grids are absent.
- Determinism: pass if two identical runs are byte-identical. PDAL, 3dfier and SUMO (minus header) pass. Roofer beta.2 passes on geometry
  only. Roofer v1.0.0 fails.
- Validity: val3dity must flag the open-cube fixture (it does: 302).

## 9. Recommendations supported by evidence
1. Adopt PDAL (pinned 2.10.2 conda-forge) as the point-cloud I/O and crop tool, called directly (not via `pixi run`). Always assert
   output point counts and a known-point Z after any reprojection.
2. Do not use ground filters to find or remove bridges. For NL, use AHN class 26 within BGT deck polygons for deck Z. For Norway, this
   remains untested (Hoydedata class scheme and point cloud not acquired).
3. Use val3dity as a GPL external CI oracle on any CityJSON or OBJ we emit.
4. Roofer: defer until Bergen has a point cloud and a footprint licence decision. Pin v1.1.0-beta.2 or later, and normalise the time
   attributes before hashing.
5. Do not build on 3dfier. Its outputs are a useful "naive baseline" for screenshots and metrics.

## 10. Unresolved questions
AHN licence (CC0 per DATA-2, not re-verified here); whether 3D BAG LoD2.2 meets our ownership invariants; Hoydedata point cloud
access and classes; Roofer parameters that reproduce the 3D BAG RMSE; whether City4CFD is deterministic with OMP_NUM_THREADS=1 (not tested);
whether ASAM OpenDRIVE QC adds value once we emit OpenDRIVE.

## 11. Primary-source references (accessed 2026-12-03)
- pixi release v0.85.0: https://github.com/prefix-dev/pixi/releases/tag/v0.85.0 (asset sha256 e3c34f16...cab)
- PDAL conda-forge package pdal 2.10.2 / libpdal-core 2.10.2 (LICENSE.txt in the package, BSD-3-Clause)
- Roofer releases: https://github.com/3DBAG/roofer/releases (v1.1.0-beta.2 sha256 d9535d34...17a1; v1.0.0 85834b28...a0a1); LICENSE GPL-3.0
- 3dfier releases: https://github.com/tudelft3d/3dfier/releases/tag/v1.5.0 (linux sha256 142f14d1...e5b); LICENSE GPL-3.0
- City4CFD tag 0.8.2: https://github.com/tudelft3d/City4CFD (commit b0763985); LICENSE AGPL-3.0
- val3dity tag 2.7.0: https://github.com/tudelft3d/val3dity (commit fbe9e4d6); LICENSE GPL-3.0
- CGAL conda-forge cgal-cpp 6.2.1 (package LICENSE)
- eclipse-sumo 1.28.0 wheel: https://pypi.org/project/eclipse-sumo/1.28.0/ (sha256 ec704279...c977); LICENSE EPL-2.0
- GeoTiles: https://geotiles.citg.tudelft.nl/ (licence text on the page; sub-tile 37HN1_08 URL in provenance)
- PROJ CDN grids: https://cdn.proj.org/ (nl_nsgi_rdtrans2018.tif, nl_nsgi_nlgeo2018.tif, no_kv_HREF2018B_NN2000_EUREF89.tif)
