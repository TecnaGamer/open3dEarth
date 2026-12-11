# SPEED-1: cold-build profile of the Fells ramp-only region (Phase 2, speed)

Role: measurement agent. Nothing in the compiler was changed; this report only measures and proposes. Date 2026-12-11.
Labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS.

## 1. Setup (what was cold, what was warm)
- Region: compiler/real/regions/fellspoint_place3_ground11r.json (level 25, ramp-only). Bbox 500 m x 750 m = **0.375 km2** (DEDUCED from the region bbox). 1,179 buildings (about 3,150 per km2, a dense place), 25 build tiles.
- Chain (same as GROUND-11 run11.sh): compile-region, remap, pav (pavilion measure), roof (roof re-measure), build, check --obstruction, check --zip. Harness: <data root>/build/tmp/speed1/chain.py (per-stage wall/user/sys/peak RSS from wait4), run under `flock /tmp/o3e-heavy.lock nice -n 19`, OPENBLAS_NUM_THREADS=OMP_NUM_THREADS=2, one benchmark at a time, machine otherwise idle (game closed).
- Cold: every cache lives inside the output dir (compile/cache, CAS, commits); run A wrote a fresh out/speed1 and derived outputs to out/speed1/derived. Shared read-only inputs were warm in the OS page cache after use (DEM/lidar crops, frame.npz, materials, ground8 release). First run, so not a cold disk cache for those inputs; the largest input is the lidar frame.npz read by pav/roof.
- NOT measured: the derive/acquire step (LAZ to DEM, lidar surface, frame.npz, vegetation, kerb observations) because those inputs were pre-derived by earlier tasks; the determinism second build ("det"); viewer/render. So the numbers below are "compile + measure + build + check", not acquisition.
- Profilers: run A clean timing (the headline numbers). Run B (out/speed1p) py-spy 50 Hz raw stacks per stage. One extra cProfile compile (out/speed1c) because py-spy slowed compile 2.7x (69 s to 187 s, mostly fsync-heavy code), so its compile proportions are biased; build under py-spy ran 316 s vs 297 s clean, so build proportions are trustworthy. Run B and cProfile timings are not benchmarks.

## 2. Stage timing (run A, LOCAL-MEASURED, single core, no parallelism inside any stage)
| stage | wall s | user s | sys s | peak RSS MB | share of wall |
|---|---|---|---|---|---|
| compile-region | 69.1 | 57.5 | 2.9 | 823 | 16.8 % |
| remap | 0.4 | 0.4 | 0.1 | 140 | 0.1 % |
| pav measure | 11.2 | 11.0 | 0.2 | 604 | 2.7 % |
| roof re-measure | 24.3 | 24.1 | 0.1 | 628 | 5.9 % |
| **build** | **296.6** | 250.0 | 43.9 | **3,815** | **72.0 %** |
| check --obstruction | 7.5 | 7.1 | 0.3 | 195 | 1.8 % |
| check --zip | 2.7 | 2.7 | 0.1 | 274 | 0.7 % |
| **total** | **411.8** | 352.8 | 47.6 | 3,815 | 100 % |
- CPU about equals wall in every stage (400 s CPU of 412 s wall): all stages are single-threaded Python/numpy/shapely. The 8.7 s gap in compile is I/O wait (fsync, see below). The pipeline's own timing file agrees (out/speed1/build.build_timing.json 295.0 s wall, 292.3 s CPU).
- Outputs: compile release 45 MB (153 MB incl. cache/CAS); build 515 MB unpacked, zip 191 MB. That is about 1.37 GB per km2 unpacked (509 MB per km2 zipped), above the ROADMAP's "about 400 MB per km2" (this region is dense and ships collision plus textures; ROADMAP figure not reproduced).
- Counts: facades 1.74 M tris, visual 2.24 M tris, collision 0.455 M tris.

## 3. Top 15 costs, with classification
Seconds are stage wall x profiler fraction (ESTIMATE-quality: fractions are LOCAL-MEASURED samples, seconds derived). Build fractions from py-spy (run B); compile from cProfile (24 to 47 % range for kerb walls between the two profilers, see caveat).
| # | cost (stage, function) | approx s | % of chain | evidence | class |
|---|---|---|---|---|---|
| 1 | build: Facades.generate (facade.py: _building/_layout/_wall_pieces/_emit/Out.quad, Region.rect_inside, _clip) | 109 | 26 % | py-spy 36.8 % of build; pure-Python per-building loops, shapely only 4 % | parallelisable per building/tile; vectorisable (_clip, _line_hits, band spans); native-code candidate |
| 2 | build: RoadLook.write_maps / varied_maps / _periodic2 (road.py) | 38 | 9 % | py-spy 12.9 % of build, _periodic2 self 9.0 % | vectorisable; cacheable (depends on look parameters, HYPOTHESIS: not on position) |
| 3 | build: tile_dae (dae.py, text DAE formatting: _fmt, _geometry, _source) plus read_dae | 26 | 6 % | py-spy 8.8 % | parallelisable per tile (25 tiles); native-code candidate (string formatting) |
| 4 | build: numpy unique/isin (np.unique self 8.3 %, isin 5.3 % of build) in road maps and mesh dedup | about 25 | 6 % | py-spy self time | vectorisable (sort-free hashing / avoid repeated isin) |
| 5 | build: lidar_shapes.apply / load_shapes (5.0 % of build) | 15 | 3.6 % | py-spy | cacheable: the same function costs again in pav (52 % of 11 s = 5.8 s) and roof (29 % of 24 s = 7 s); about 28 s repeated three times in the chain (DEDUCED) |
| 6 | build: look.write_textures plus Image.save/PNG encode (4.5 % + 2.8 %) | 13 | 3.2 % | py-spy | parallelisable per image; cacheable by content hash (must keep the same zlib level for identical bytes) |
| 7 | build: Facades.__init__ and RoadLook.__init__ (4.2 % + 3.5 %) | 23 | 5.6 % | py-spy | cacheable / vectorisable setup (surface unions, ground lookups) |
| 8 | build: sys time (file writes, allocation) | 44 | 10.7 % of chain | sys 43.9 s | inherent I/O; fewer, larger writes helps; 515 MB output |
| 9 | build: in-build check_package / level_identity / Ground.heights | 11 | 2.7 % | py-spy 2.2 + 1.5 % | cacheable (verification of what was just written); keep in the release path |
| 10 | compile: KerbField.walls via _kerb_emit (kerb_osm.py: ramp_z_for/flare_z_for closures, _match, _quads, _left_of, np.isin / intersect1d / unique) | 17 to 32 | 4 to 8 % | cProfile cumulative 24.4 of 101 s; py-spy 47 %; numpy _unique_hash 16.4 s self (16 %) plus argsort 8.4 s in the cProfile run | vectorisable (repeated isin on the same arrays inside per-segment closures); per-ramp independent |
| 11 | compile: store fsync (CAS.put, atomic_write_bytes, _fsync_dir; 12,018 fsyncs for 2,935 objects) | up to 8.7 (clean-run I/O wait); 33 s in the cProfile run (disk state differs) | 2 to 8 % | cProfile posix.fsync tottime 33 s; run A wall minus CPU = 8.7 s | cacheable / restructure durability (one fsync per commit instead of per object and per directory); inherent for crash safety but batchable |
| 12 | compile: scene_no.compose (terrain, roads, footways, drape_faces 5.3 s, conform_partition 4.9 s, shapely union_all 2.5 s, STRtree 1.6 s) | about 15 | 3.6 % | cProfile 22 % of compile | parallelisable per tile; partly native (shapely is already C) |
| 13 | compile: ownership_exact.validate / run_ownership | 3.6 to 5.7 | 1 to 1.4 % | cProfile 5.3 s of 101 | inherent (exact arithmetic invariant); native candidate |
| 14 | compile: canon._check (recursive canonical-form validator, 5.2 M calls) | 2.5 | 0.6 % | cProfile 2.7 s self, 3.6 cum | native-code candidate or skip re-validation of trusted values |
| 15 | roof re-measure: measure_building (shapely buffer 20 %, distance 7.7 %) | 24 total (about 12 on these) | 3 % | py-spy 60 % of 24 s | parallelisable per building; shapely calls already C, reduce call count |
Other: pav and roof stages together 35.5 s (8.6 % of chain), all per-building independent. check stages 10.2 s (2.5 %), inherent verification.
Caveats: py-spy and cProfile disagree on kerb-walls share (47 % vs 24 %) and fsync share; py-spy blocking sampling inflates fsync-heavy phases. Report ranges, not points, for compile functions. Build ranking is robust.
Hypothesis check (ROADMAP: "measured-input processing and mesh writing dominate"): NOT supported. Measured-input processing (lidar load_shapes, pav, roof) is about 10 to 12 % of the chain; the dominant cost is build-side geometry generation (facades 26 %, road maps 9 %), then DAE text writing (6 %). Mesh writing itself is 6 to 10 %.

## 4. Throughput for this region (single core)
- Whole chain: 0.375 km2 / (411.8 s / 3600) = **3.28 km2 per core-hour** (18.3 min per km2) (LOCAL-MEASURED, area DEDUCED).
- compile-region only: 0.375 / (69.1/3600) = **19.5 km2 per core-hour** (3.1 min per km2).
- build only: 0.375 / (296.6/3600) = **4.55 km2 per core-hour** (13.2 min per km2).
- Comparison with ROADMAP ("about 13 min per km2 compile only", 23 to 215 core-years for 3 million km2): the 13 min figure matches the **build** step here (13.2 min), not compile-region (3.1 min); I think the ROADMAP label "compile only" meant the BeamNG build step (DEDUCED from the build timing json note "compile step only (B.build)"). The whole chain is 18.3 min per km2, 40 % above the ROADMAP number.
- Extrapolation to 3 million km2 of built-up land (ESTIMATE, this one dense place; density varies, built-up land is mostly less dense than this block grid, but includes larger cities and heavier inputs): at 3.28 km2 per core-hour that is about 0.91 M core-hours, about 104 core-years; build-only 75 core-years. ESTIMATE range 50 to 200 core-years (bracketing density, plus unmeasured acquisition, download, and verification repeats; the ROADMAP range 23 to 215 is consistent). On 1,000 machines of 8 cores: roughly 5 to 9 hours of pure compute, but peak RSS 3.8 GB per build process limits cores per machine (HYPOTHESIS: 8 GB memory per worker needed unless the build is made tile-streaming).
- Not included: raw data acquisition (lidar/OSM download) and derive step; those may dominate wall time at scale (UNMEASURED).

## 5. Proposed optimisation plan (no implementation; each step keeps output byte-identical)
Acceptance test for every step (the existing A/B diff -rq): build the same Fells level-25 region with the old and new code into two dirs, then `diff -rq old/build new/build` and `diff -rq old/compile/releases new/compile/releases` must show nothing, plus identical release id sha (1a2e9458dea8... for this region, run A) and identical zip sha256; run check --obstruction and check --zip on the new one; also run Rotterdam demo35 and the Fells combo (both are in the GROUND-11 identity set). Also run each build twice (determinism, as in the det stage). Any diff is a failed step, no tolerance.
Order by expected gain per risk (ESTIMATE; gains are fractions of the 412 s chain):
1. **Cache/dedupe load_shapes across pav, roof, build** (about 28 s, up to 7 %). Key: sha256 of release id + frame.npz sha + building-shapes sha + params. Lowest risk: pure memoisation, outputs identical by construction. Test: A/B diff plus a cache-hit run equals cold run.
2. **Facades.generate** (26 % of chain; ESTIMATE 2 to 5x on that part, so 13 to 20 % of chain). Step 2a: per-building independence: confirm each building's emit depends only on its own inputs plus a read-only context, then run buildings in a process pool and merge in sorted-id order (wall time falls; CPU per km2 does not). Step 2b: vectorise _clip/_line_hits/band_spans with numpy; step 2c: native (C/Rust/numba-free) kernel for the layout loop once 2a/2b show the remaining hot spots. Test: A/B diff; additionally per-building mesh hash table old vs new to localise any diff.
3. **Road maps (write_maps, _periodic2, unique)** (9 % of chain; ESTIMATE 3 to 10x vectorised, so 6 to 8 % gain). Replace repeated unique/isin by single-pass operations; if the maps depend only on look parameters, cache by hash of those parameters (HYPOTHESIS; must be proven by hashing the produced PNG bytes across two regions). Test: byte diff of every map PNG.
4. **tile_dae and PNG encoding** (about 9 % of chain). Parallel per tile and per texture (25 tiles, independent by construction since each tile file is separate), keep float formatting and zlib level identical. Gain: wall only unless a native formatter is written (ESTIMATE 2x CPU for native formatting, 3 % of chain).
5. **Compile: KerbField.walls and store fsync** (4 to 12 % of chain combined). Vectorise isin/unique inside the per-segment closures (compute the segment-id lookup once); batch fsync to one per commit (the crash-safety invariant, "never expose a partial release", must be re-argued in the design note: write all objects, fsync once, rename the commit last). Test: A/B diff of release dir; crash test (kill mid-compile, rerun) must still pass.
6. **Parallel pav/roof per building** (8.6 % of chain; wall only).
7. **Native hot kernels** (canon._check, ownership_exact, drape/conform) only after 1 to 6, and only where the profile still shows them (together below 8 % of chain now).
Expected total (ESTIMATE): per-core chain time 412 s to about 250 to 300 s (1.4 to 1.65x) from items 1, 3, 5 plus algorithmic parts of 2; with per-building/per-tile process parallelism wall time on an 8-core machine could fall below 100 s, subject to the 3.8 GB build RSS (each worker needs its own copy unless tiles stream).
Per-tile independence ideas: compile-region is a single DAG over the whole region (2,932 nodes, one scene builder); build already emits 25 tiles. Make a tile the unit of work: tile id = fixed grid cell in the region CRS; each tile worker gets the inputs clipped to the tile plus a halo (kerbs, buildings crossing edges, ownership across tile seams are the hard part: GROUND-5/9 seam rules and the ramp seam rule would need halo handling and a seam-stitch step). Start with the build step (already tiled output) and the per-building measure steps, not the compile scene.
Cache keying ideas: key = sha256(stage name, code version of the stage module set, canonical hash of pinned input shas, parameters, tile id). Store under the existing CAS (content-addressed); a tile whose key matches is skipped, and outputs are verified by hash on read. The code version must be part of the key or A/B identity cannot be trusted; use a manifest of per-module hashes.
Measurement method for Phase 2 target (proposal): fixed reference region (this one) cold on an idle machine, report per-stage wall/CPU/peak RSS from chain.py, three repeats, median, plus the A/B diff verdict; target to be set by the owner (suggest: 5x on single-core km2 per core-hour, i.e. above 16 km2 per core-hour whole chain, as a stretch; 1.5x as a first milestone).

## 6. Owner decisions needed
1. Choose the throughput target (milestone 1.5x per core from steps 1 to 5; stretch 5x needs native facade/DAE kernels and tile parallelism).
2. Approve measuring acquisition/derive stages (download, LAZ to DEM) as a separate task, since they were not in this chain.
3. Approve the fsync batching design note (touches the crash-safety invariant).
4. Memory budget per worker (3.8 GB build peak) for the fleet plan.

## 7. Residuals
- Single run per configuration (no repeats): timing noise not quantified. Run A and the build_timing.json agree within 1 %.
- py-spy compile run is distorted (187 s); function shares for compile come from one cProfile run (101 s, itself inflated by profiler and by higher fsync cost) and disagree with py-spy on kerb walls (24 vs 47 %).
- Seconds per function are derived by multiplying fractions by stage wall (ESTIMATE).
- det build, derive/acquire, viewer not measured. Page cache was warm for shared inputs.
- Facade internals (which of the 37 % is geometry vs emission) need a function-level cProfile of build before step 2 design.
## 8. Artefacts
- research/places/speed1/REPORT.md, handoffs/SPEED-1-final.md
- Data root (open3dearth-data): build/tmp/speed1/{chain.py,fold.py,runA.log,runB.log}; out/speed1 (run A outputs, speed1.stages.json), out/speed1p (py-spy *.spy.txt), out/speed1c (cProfile compile.prof). All.
