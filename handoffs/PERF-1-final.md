# PERF-1 final: where the Python compiler spends time and memory (measurement engineer, Sonnet 5.5)

Subject: git HEAD d92a2a9d3647be828548ceb7c3c658c26f46c1f2, `compiler/` frozen copy (uncommitted edits by other agents excluded), code_digest
sha256:641ce4507c225bff6f1a48d8f7389cfb1c0f4a5670875e5a214d11f085f5fcca (m3v assets sha256:88fc8863555392869e19ce7dd8aba6a188353d9d931cc6299ac79b6531fac61f, refline sha256:cb181f7623e1ba87e2236360879e717773326a86eae3b227c17f0bd71db5535d).
Releases: Bergen tin 06776fe2953bb8d01feea74a16c1ec91212ccf04983a39977535f412cb590500, Rotterdam tin 40de75ebd4086e3d0e5add00528ca9d529a918f1718f3fe8eb36ae64deacb5e7.
Stack: Python 3.14.10, numpy 2.5.5, shapely 2.2.0/GEOS 3.14.1, pyproj 3.8.0/PROJ 9.8.1, rasterio 1.5.2/GDAL 3.12.2, pyarrow 26.0.1; zstd = stdlib `compression.zstd`.
All numbers LOCAL-MEASURED on a SHARED 16-core box (load 3-10 during most runs, 2 threads max, nice 19); treat +-10 % as noise (Bergen cold plain 93.2 / 88.6 s, Rotterdam 349 / 370 s). Invalid/suspect: `rot_var_inst` (load 34), `rot_rebuild1_touch` (load 24.5), the first `rot_cold_tracemalloc` (spanned a 52 min pause; re-run, 443 s valid for memory only). Raw data: out/perf1/{raw,spy,prof}/, summary.json, runs.csv, subsystems.csv; reproduce with tools/perf/ (env.sh, run_matrix.sh, analyze.py).

## 1. Cold compile per subsystem (hooks run, exclusive time; tin config, 1 km^2)
| subsystem | Bergen wall s (%) | Rotterdam wall s (%) | CPU~wall? | peak RSS (B / R) |
|---|---|---|---|---|
| partition (conform_partition, GEOS overlay) | 27.3 (29) | 85.9 (25) | yes | 1.6 / 1.8 GB |
| terrain (adaptive field, TIN, tiles) | 24.8 (26) | 25.5 (7) | yes | 1.6 / 1.4 |
| bridges/decks (+tunnels NO) | 6.7 (7) | 133.1 (38) | yes | 1.6 / 2.2 |
| ownership exact gate | 11.0 (12) | 39.0 (11) | yes | 1.8 / 2.4 |
| roads/compose/kerbs | 4.2 (4) | 24.1 (7) | yes | 1.6 / 1.6 |
| products (arrow, glb, o3col, provenance) | 5.1 (5) | 11.4 (3) | yes | 1.8 / 1.8 |
| CAS put + build dispatch | 9.1 (10) | 16.8 (5) | NO: CPU 2.3 / 5.0 s, rest = fsync wait | |
| feature records, buildings, ingestion, scene blob, identity, commit | 6.2 (7) | 10.8 (3) | yes | |
| total | 94.5 wall / 86.6 CPU | 346 wall / 334 CPU | GC 1.2 / 2.3 s | 1.76 / 2.33 GB |
Rotterdam bridges: `elevated/abutment` 90 s + `make_comp` 29 s + `build_decks` 13 s; cProfile pins 87 s (25 % of the run) on ONE call site: shapely `distance` (measurement.py:51, 2827 calls) under `scene.py:zrule` (545 calls). STRtree.query 55 s (2609 calls) is the next item.

## 2. Interpreter vs native (DEDUCED from three instruments)
- py-spy `--native` (100 Hz, 12.6k / 37k samples, leaf frame): GEOS 44 % / 65 %, numpy kernels 34 % / 28 %, libc (alloc, memcpy, free) 14 % / 4 %, shapely C 4 % / 2 %, json/hash/ext 2 % / 1 %, PROJ 0.3 %, arrow 0.5 %, CPython bytecode 0.9 % / 0.2 %. PROJ, GDAL, pyarrow, zstd are negligible in the compile (ingestion <1 %).
- cProfile (distortion small: wall 101.7 vs 93.2 s): shapely wrappers 40 %, numpy builtins 12 %, `py:compiler` self time 25 % (includes numpy operators executed inline, so it is an UPPER bound for interpreter cost), fsync 8 %. Interpreter-bound share is therefore between 1 % (py-spy) and ~30 % (cProfile bound); best guess ~10 %.
- No pure-Python hot loop dominates: biggest are canon._check (5-7 M calls, 3.4-5.4 s) and ownership_exact._orient (1.8-7 s).
- Memory: tracemalloc sees only 98 MB (B) / 141 MB (R) of Python/numpy allocations against 1.8-2.9 GB RSS, so ~95 % of resident memory is native heap (GEOS geometries, numpy buffers freed late), outside any Python-object optimisation. Highest traced stage peaks: ownership gate, visual glb, TIN field.

## 3. Other commands
| | Bergen | Rotterdam |
|---|---|---|
| rebuild, 0 changed (scene+all cached) | 1.4 s (verify 0.3 s) | 2.3 s (verify 0.4 s) |
| rebuild, 1 changed input | 70-75 s (78 % of cold; executed 688 of 1449 actions) | 240-397 s (>= cold; load-contaminated; executed 34 of 2959 actions, but the whole scene action reran) |
| validate (rc 1 = genuine check FAILs, same as before) | 36.4 s, 1.0 GB | 64.7 s, 1.8 GB |
| package zstd L19 / L3, release 55.0 / 79.5 MB | 8.8 s -> 23.2 MB / 0.3 s -> 27.2 MB | 17.3 s -> 30.5 MB / 0.5 s -> 37.6 MB |
| unpack L19 | 0.2 s | 0.3 s |
Incremental rebuild is monolithic: the scene action is one cache entry, so any input change repeats ~80-100 % of the compile; native code does not fix that, finer-grained keys would. validate cost: shapely `union_all` 25 s of 36 s (B), 25.6 of 64 s (R) (native GEOS).
Variants (hooks): refline decks B 52.5 s / R 255 s (bridges.refline_apply 41 s in R); +instances B 118 s (instances.apply 8.9 s, the rest is 4837 extra CAS actions: store/dispatch 29 s wall) / R 496 s (suspect, load 34; instances.apply 11.7 s).

## 4. Parallelism and scaling
No parallelism exists (grep: no multiprocessing/threads; GEOS and our numpy usage run single-threaded), so 1/2/4-thread scaling = none (1 core used; CPU ~ wall). ESTIMATE: tile-parallel partition+terrain+ownership gate and per-feature products are ~65-75 % of wall, giving about 2x at 4 cores by Amdahl; not measured.
Area scaling (centre crops of the 1 km^2 slice, rasters cropped; source data cover no larger area, so no 4x test; a synthetic tiled 4x was NOT built): Bergen wall 15.9 s (25 %), 35.9 s (49 %), 94.5 s (100 %) -> exponent ~1.26, extrapolated 4 km^2 ~540 s (ESTIMATE); RSS 0.58 / 0.94 / 1.76 GB (about linear, 0.8). Rotterdam crops compile only up to the ownership gate, where they FAIL with DOUBLE_OWNERSHIP at the crop border (4 and 10 errors; a finding about hard bbox cuts, not about speed): 20 s, 196 s, 346 s, non-monotonic because the cost follows content (the bridge/zrule hot spot), not area.

## 5. Ranked native (Rust) candidates (gain = on that component's own time; labels as marked)
1. Ownership exact gate (11-12 % of cold, 11 s / 39 s): exact int64 kernels plus Python loops; deterministic and self-contained; ESTIMATE 3-10x, i.e. 8-10 % of the total.
2. Terrain adaptive field + TIN numpy kernels (`_enumerate`, `_evaluate`, sort/unique, ~15 s B incl. Delaunay): ESTIMATE 3-8x on the non-GEOS part (Delaunay itself is GEOS, 9.7 s, no gain); 5-10 % of total.
3. Serialization/canonicalisation (canon._check, feature records, scene encode/decode, arrow/glb/o3col: ~8 % of cold): per-element Python-numpy glue; ESTIMATE 5-20x, 5-7 % of total.
4. Partition overlay (25-29 %): already GEOS C++; a Rust rewrite is not expected to beat OverlayNG (HYPOTHESIS); the achievable gain is fewer calls (463 k intersection, 465 k get_parts calls: batching/tiling), ESTIMATE 1.2-2x, plus tile parallelism.
5. Python-side first, not Rust: the Rotterdam `distance` hot spot (~25 % of the Rotterdam run) is algorithmic (nearest query without an index); a Python/STRtree fix likely removes most of it (DEDUCED), Rust would not help more.

No meaningful native gain: GEOS-bound work (validate union_all, partition core, STRtree queries), CAS/fsync waits (~9 % of Bergen wall, 5 % of Rotterdam; batching fsyncs in Python helps), PROJ/GDAL/pyarrow/zstd (<2 % combined), glue ingestion (<1 %), incremental rebuild granularity (architecture, not language).
Caveats: single machine, shared load; py-spy native unwinding may attribute inlined interpreter work to adjacent native frames; Rust estimates are ESTIMATE, not benchmarked.
