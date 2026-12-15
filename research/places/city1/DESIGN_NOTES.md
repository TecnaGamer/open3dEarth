# CITY-1 design notes: making the Baltimore City chunked build safe to start (2026-12-15)

Labels per AGENTS.md. Sections 1-8 were written BEFORE the code (invariant-first); section 9 holds the measured results.
Inputs read: requirements/USER_DIRECTIVE_2026-12-14_baltimore_demo.md, research/places/demo30/PLAN.md, web2/web3/web5/instr3
DESIGN_NOTES, compiler/web/chunks.py, build.assemble, facades.py, scan.py, compiler/terms.py, compiler/attribution.py.
No city build was started and nothing was downloaded. The owner's street address is never written here.

## 1. Root invariants
1. **Bounded stitch.** The stitch's peak RSS does not grow with the number of chunks: it holds at most one L2 tile's prims,
   one L1 cell, one L0 cell (its ground triangles and prisms), the material library and the index metadata (a few hundred
   bytes per node). Target < 8 GB at any city size (measured: section 9).
2. **Same site.** For the same chunk outputs, the streaming stitch writes the SAME site bytes as the WEB-3 stitch (build id
   included), with one documented exception that can only appear where the old result depended on GEOS tree order (L0
   ground-quad material when two ground triangles of the same priority and different materials both contain a sample
   point; section 4.4). Measured on Fells.
3. **One owner per output.** Every chunk output is written once, atomically, under its job; a chunk counts as done only
   after its output is renamed into place and its sha256 is in the job table; nothing else of a chunk (crops, OSM extract,
   compile, build, truth dump) survives the chunk (done, failed or released).
4. **Exact resume.** Killing the scheduler (SIGTERM, SIGINT, hard HOLD, power loss) and rerunning the same command gives a
   byte-identical site: a released or stale job restarts from its inputs; done jobs are re-verified by sha256; a table of
   another plan or another code version is refused.
5. **Same acceptance as the single build.** A chunk level passes the same open-only gate, photo-section and fact-source
   acceptance (WEB-5) and attribution.build(distributable=True) as build_site; facade instruction objects (INSTR-3) pass
   the same identity, quantisation and text checks per chunk; the stitched site passes scan_site.
6. **Flags-off identity.** build_site, the WEB-2/3 `chunk-build`/`chunk-stitch` defaults, the adapter, compiler/real,
   verify, the rules registry and export_package give unchanged bytes (reader.js may change; it is not part of the build id).

## 2. Owners, readers, writers
| Item | Writer (ONE) | Readers |
|---|---|---|
| city config `compiler/web/city/baltimore.json` | reviewed edits only | `chunks.city_plan`, `plan` / `city-build` / `city-stitch` commands |
| job table `<work>/jobs.json` | `JobTable` (flock + atomic) | scheduler, `plan`, resume |
| chunk store `<work>/<chunk>.o3cs` | `store.write_store` from `convert` (atomic) | `stream.stitch_streamed`, `compare`, tests |
| per-chunk temporaries `<work>/<chunk>/`, `<work>/inputs/<chunk>/`, `<work>/tmp/<chunk>` | the chunk job | the job's own steps; deleted by the job |
| facade objects (per region L2 tile) | chunk job (inside its store) | stitch (copied to `f/`), scan_facades, reader |
| site `<out>` | stitch (stage + rename) | reader, scan_site |

## 3. Chunk store (`compiler/web/store.py`, replaces the WEB-2 `<chunk>.owned.pkl` for new runs)
- One file per chunk: magic, sections, JSON footer {section: [offset, length, raw length, sha256]}, footer length, end magic.
  Section payload = zstd-10 of a pickle in which every numpy array is lossless-narrowed (float64 stored as float32 only when
  every value round-trips bit-exactly; int64 stored as int32/int16 when in range) and restored to its original dtype.
- Sections: `meta` (materials, adapter materials, daylight, attribution, counts, bounds of the owned release geometry, the
  key lists, facade materials), `recs` (feature records for `compare`), `l2/<x>_<y>` (adapter prims of one L2 cell in
  convert order), `l1/<x>_<y>` (release pieces of one 512 m cell in feature order), `g/<x>_<y>` (ground triangles whose
  xy bbox meets one 512 m block grown by 1 m, with priority, material and the triangle's sequence number in the chunk),
  `p0` (L0 prisms of owned buildings in feature order), `fac/<x>_<y>` (facade object bytes + info).
- A reader opens the footer and reads only the sections it needs (seek + decompress): memory is one section.
- The WEB-2 pickle can be converted to a store (`store.from_owned`) for the identity proof.

## 4. Streaming stitch (`compiler/web/stream.py`, `privacy_zone` off only; zone tooling keeps the WEB-3 stitch)
1. Pass 0: footers + meta of every store (bounds, key lists, materials, attribution; the same consistency refusals as the
   WEB-3 stitch: one material two definitions, chunks disagree on the required attribution).
2. Pass A (L2 order = sorted keys; per key: chunk order, then grouped by material, sorted): LookMean.add, used materials,
   facade drops; nothing kept. Same call order as `assemble`, so the massing colours are the same floats.
3. Pass B: the same sequence again; each tile: merge_prims -> gltf.write_tile -> scan_tile -> zlib-9 -> written to the
   stage at once; only {id, bbox, sizes, sha256} kept. L1 per 512 m cell (pieces of every store in chunk order = the old
   feature order). L0 per 2048 m cell: the 16 m ground lattice of the WHOLE site (same xs, ys as `ground_grid`) sampled per
   512 m block from the `g/` sections; quads in row-major order; prisms in feature order.
4. L0 tie-break: `ground_grid` takes, per sample point, the max z of every containing triangle (order-free) and the
   material of the last containing triangle of the highest priority in STRtree query order. That order is GEOS tree order
   (LOCAL-MEASURED: not ascending, and different for a subset), so a per-block query cannot reproduce it. The streaming
   L0 takes the highest priority, then the LAST triangle in global sequence (chunk order, then the chunk's own order).
   Differences appear only for same-priority ties with different materials; counted on Fells (section 9).
5. Index, packs, build id, views, credits, static files: as `assemble`. Packs are written from the staged tile files.
   Opt-in `tile_files=False` (city config: compaction) writes packs only and no `t/` files: index nodes keep `pack/off/len`
   and lose `file`; the reader already prefers packs and needs a range-capable host (R2: HYPOTHESIS until the owner checks;
   serve.py: yes). scan_site then scans the tiles from the packs. Default True = unchanged.
6. scan_site keeps a sha256 per tile instead of the raw tile (same check, memory O(nodes)).

## 5. Facades through the chunk pipeline (INSTR-3 residual)
- Per chunk the adapter runs ONCE under `compiler/instr/facade_dump.py --continue` (the dump wraps the adapter as before but
  lets the build finish: build + truth from one run; adapter unchanged). Without facade truth: the plain adapter as before.
- `convert` checks the truth against the chunk level (`facades.Plan`: layout records identical; per facade material the
  chunk DAE triangles equal the emitter's output) BEFORE ownership; facade triangles stay in the store flagged by the
  chunk's own facade material set (they still feed LookMean, as in build_site).
- Objects: the owned buildings only, grouped by the REGION L2 tile of their footprint's representative point (the ownership
  rule; a region L2 tile lies inside one core, so one object comes from one chunk). Records stay in the chunk frame; the
  BSHL origin number is the region tile index (zigzag deltas, any offset). A subset truth (owned buildings only) is written
  and the INSTR-3 identity + quantisation checks run on exactly these objects, per chunk.
- Placement: index node `fac.frame` = the rigid chunk->region map in glTF axes (16 numbers, column-major, three.js
  Matrix4); present only when it is not the identity; the index then also requires `o3e-facade-frame@1` (an older reader
  refuses the site instead of drawing facades in the wrong place). The node bbox grows by the transformed object bbox.
- Stitch refusals: two chunks give an object for one tile; an object tile without an L2 node; a material dropped as facade
  in one chunk and kept as baked triangles in another.

## 6. Scheduler (chunks.run_jobs, chunks.build_run)
- Signals: SIGTERM and SIGINT in the scheduler -> stop: no new claim, every running step's own session is terminated
  (kill_session: only processes of sessions this scheduler started), the job is released (attempt not counted), the table
  is written atomically, the scheduler exits non-zero. A second signal during the stop is ignored (no half state).
- HOLD file: soft (no new chunk) / hard (stop as above), as WEB-3; checked every poll.
- RSS watchdog: admission needs MemAvailable >= per-job budget + reserve (WEB-3); new: when MemAvailable falls under the
  floor (reserve / 2) while jobs run, the most recently started job is released (stopped, not counted) so the others can
  finish; claims pause until memory recovers.
- Load-aware workers: before each claim, allowed = min(workers, max(1, floor((ncpu - load1 + running*threads) / threads)))
  so another user's load (BeamNG tests) lowers our concurrency; never more than the configured count (<= 4 by default).
- Disk admission: free space on the work filesystem >= per-job disk budget + reserve, else no claim (and a running job whose
  write fails with ENOSPC fails, its temporaries deleted).
- `nice`: the scheduler process renices itself to 19; every heavy step runs under `nice -n 19` (HEAVY) and `prlimit`.
- Lazy temporaries: crops, OSM extract and shore cells are made inside the job (crops are re-made and checked against the
  sha256 planned up front: deterministic bytes, WEB-2 test) and deleted with the job. The OSM extract is the region OSM
  cut to the chunk box + 500 m by element bounds (whole elements; buildings crossing an inner edge dropped as WEB-2).
- Stale versions: the plan digest includes the code version (HEAD + overlay digests + the digests of compiler/web/*.py);
  a table of another version is refused (start a new work dir or rerun with the same code).
- Duplicate chunk ids: chunk names are unique by construction (`c<i>_<j>` for city plans; WEB-2 names kept for nx, ny <=
  10) and checked; a duplicate is refused before any job is created.

## 7. Crop terms rule (WEB-2 owner question 1, still open)
- Today the chunk crops are new products for the product-scoped 3DEP records; WEB-2/3 added LOCAL-PROOF records in a
  scratch registry. The rule "a window crop (values, CRS label and pixel grid unchanged) of a listed product inherits the
  parent's terms record" is DEDUCED; the registry's own 3DEP note says "any other tile or product needs its own evidence"
  and WEB-2 put the decision to the owner. That decision is NOT taken here.
- Implemented without deciding: `compiler/terms/derived_products.json` (schema o3e.derived_products@1) with the rule under
  `held` and no accepted entry; `chunks.verify_crop` proves a crop is a pure window of its parent (re-read, value-equal,
  same CRS/transform grid); the scratch registry records say "LOCAL-PROOF" unless the rule is accepted; the stitch result
  and the `plan` output carry `terms: LOCAL-PROOF (crop rule held)` and `publishable: false` until then.

## 8. City configuration and plan
- `compiler/web/city/baltimore.json`: frame (UTM 18N box = the region box that fixes the 128 m grid forever), superblock
  3072 m (the least common multiple of 512, 768 and 1024), core sizes by density (rho = buildings per km2 / 3,150:
  >= 0.6 -> 512, >= 0.25 -> 768, else 1024; WEB-3 memory model), halo 128 m, workers 4, per-job memory and disk budgets,
  flags (stable seed ON, privacy zone OFF, facade truth ON, packs only ON), the source list (PLAN 2.3) with sizes.
- `plan` prints the chunk table (name, core, box, density class), the time and disk estimates from the Fells measurements,
  and the needed source files with sizes; no network. Without a density file every superblock is assumed dense (upper
  bound) and the WEB-3 area mix is printed beside it.

## 8b. Failure cases -> handling
| Case | Handling |
|---|---|
| crash or kill mid-chunk | stale owner -> pending (counted); released by signal/HOLD -> pending (not counted); temporaries removed when the job is re-claimed |
| restart | same command; recover(); done outputs re-hashed |
| disk full | disk admission; write error -> job failed, tmp removed |
| duplicate chunk ids | refused at planning |
| stale versions | plan digest includes the code version -> refused |
| store truncated or edited | footer/section sha256 -> stitch refuses; the job table's sha256 -> recover re-runs it |
| object for a tile from two chunks | stitch refuses |
| two definitions of one material | stitch refuses (as WEB-3) |
| chunks disagree on attribution | stitch refuses (as WEB-3) |
| memory pressure | admission + watchdog release |

## Acceptance (measurable)
A1 streaming stitch of the WEB-3 s2x2v2 chunk outputs = WEB-3 stitch bytes (diff -r) or every difference explained by 4.4;
A2 peak RSS of the streaming stitch flat in the number of chunks (Fells 2x2 and a synthetic grid of translated copies),
< 8 GB; A3 Fells 2x2 rebuilt through the new pipeline with the s2x2v2 flags gives the same stitched site as A1's baseline;
A4 Fells 2x2 and 3x3 with the city flags (stable seed, facade truth, packs only) build, stitch and scan; A5 a deliberately
killed run (SIGTERM mid-chunk) resumed by the same command gives a byte-identical site; A6 fail-first tests
compiler/tests/test_city1*.py; A7 the regression suites listed in the task pass.

## 9. Results (LOCAL-MEASURED 2026-12-15 unless labelled; data under <data>/city1/, scripts beside the data)
Machine shared with BeamNG test lanes (load average 2-10 during the runs); times are noisy, not benchmarks.

### 9.0 Finding before the code ran: the compiler's LocalFrame is limited to 8,192 m
`LocalFrame.ecef_q_to_local` refuses points more than 8,192 m from the frame origin; the city frame box is 16.5 x 21 km.
Every chunk is still compiled in its own frame (inside the contract); only the SITE frame of the whole city goes past it.
`chunks.site_local` repeats the same arithmetic without the guard (bit-identical inside 8,192 m: tested) and is used for
the site-frame placement (UTM affine fit, feature records, facade ownership). UTM -> site-local is affine within 0.31 m
over the city box (5 cm over Fells): used only for chunk boxes that carry a 128 m halo and for the clipped-building count.

### 9.1 Streaming stitch: same bytes, bounded memory
| run | chunks | WEB-3 stitch peak RSS | streaming stitch peak RSS | identical |
|---|---|---|---|---|
| s2x2v2 (WEB-3 pickles -> stores) | 4 | 1,103 MB, 23.5 s | 165 MB, 21.2 s | yes: every file (diff -r), build 166cc4929475498e |
| synthetic 2x2 copies of s2x2v2 (2 x 2 L0 cells) | 16 | 4,205 MB, 60.8 s | 370 MB, 44.9 s | yes: every file, build 35a04b4f0522705d |
| synthetic 4x4 copies (packs only) | 64 | not run (about 16 GB by the linear trend) | 424 MB, 121 s | - |
| synthetic 6x6 copies (packs only; 3.1 GB of stores, 13.5 km2 of Fells-density content) | 144 | not run (about 37 GB) | 435 MB, 270 s | - |
Peak RSS is the child's maxrss (getrusage) and a 0.5 s sampled tree RSS (<data>/city1/rss_run.py). It levels off
(424 MB at 64 chunks, 435 MB at 144). The growth from 165 to 424 MB is per-cell content (the synthetic copies pack more Fells per 1 km pack block and per 2 km L0 cell than
Fells itself) plus the per-node index (about 0.5 kB per tile node); pass 0 keeps only a light per-chunk record and prisms are
read per L0 cell. DEDUCED for the city: peak = per-cell content at the densest place (Fells density) + about 0.5 kB per node
(about 20,000 nodes -> 10 MB): well under 1 GB, against the 8 GB target.
- No L0 tie difference appeared on Fells (4 L0 cells in the 2x2 copies): the deterministic tie-break gave the same quads.

### 9.2 Compaction and disk
| item | WEB-3 | CITY-1 |
|---|---|---|
| owned output, Fells 2x2 (0.375 km2 core) | 347 MB pickles | 89.4 MB stores (3.9x smaller, lossless) |
| site on disk, same tiles | 67 MB (files + packs) | 41.2 MB packs only (`tile_files: false`); served bytes unchanged |
| facade-truth site (city flags), Fells 2x2 | - | 19.6 MB packs only, 24 facade objects 0.65 MB |
| per-chunk temporaries | compile + build deleted on success; crops for every chunk made up front and kept | crops, OSM extract, shore cells, compile, build, truth, objects all deleted per chunk (compile kept only after a failed attempt, for reuse) |
| OSM per chunk | whole region file copied per chunk (city: about 450-1,400 x 0.1-0.3 GB) | region file parsed once, cut per chunk box + 500 m: 1.19 MB for the 4 Fells chunks (zstd) |
Disk peak for the city (ESTIMATE from these numbers): stores 240 MB per km2 of core at Fells density + site 52 MB per km2 +
temporaries about 1.5 GB per km2 of box at Fells density x 4 running chunks + texture cache (105 MB on Fells; shared):
WEB-3 area mix over 210 km2 of land: about 20 GB stores + 4.6 GB site + about 3 GB temporaries = **about 28 GB**; upper bound
(rho 0.8 over the whole 346 km2 frame box): about 87 GB. 305 GB free. The stores can be deleted after the site is accepted.

### 9.3 Fells through the city pipeline
- A3 (Fells 2x2, s2x2v2 flag set, city mode: stores, lazy inputs, OSM cut, signals, version lock, 2 workers): 417 s wall,
  scheduler tree peak 4.0 GB (two builds), stitched site: build id 166cc4929475498e = the WEB-3 site; every tile, pack,
  index and material file identical; credits.json differs in two provenance digests only (the cited chunk's release
  manifest and build report: other HEAD code and the per-chunk OSM extract), reader.js by design.
- Facade truth under `facade_dump.py --continue`: the 73 l2/l1/ground/prism/record sections of the 4 chunk stores are
  byte-identical to the plain adapter build (A3): the wrapper does not change the build. Build time 501 s vs 490 s.
- Fells 2x2 with the city flags (stable seed, facade truth, privacy off, packs only): 4 chunks done at the first attempt;
  1,179 facade buildings = 289 + 218 + 230 + 442 (each owned once), 24 objects; INSTR-3 identity and quantisation checks
  passed per chunk; stitched site 6dc6831744eae082, 33 tiles + 24 objects, scan_site clean, stitch 20 s, 165 MB.
- Frame placement (numeric, <data>/city1/frame_check.py): expanded object triangles mapped through the stored frame vs the
  chunk's own facade triangles in the site frame: median 0.10-0.24 mm, 95th percentile 0.26-0.40 mm, 99.9th 93-234 mm
  (re-triangulated slivers whose centroids move; INSTR-3 7.1) over 12 objects of 2 chunks.
- Fells 3x3 with the city flags (3 workers, SIGTERM mid-run, resumed): 9 chunks, 1,179 facade buildings owned once,
  24 objects with frames, stores 87.3 MB, boxes 1.35 km2 in all (halo overlap 3.6x at this tiny core), build steps 944 s,
  compile 315 s, convert 179 s (sums), largest build step 2.75 GB; site bb9aa711e49cf390, 19.2 MB packs only, scan clean,
  stitch 19 s / 164 MB.

### 9.4 Scheduler under kill, signal and HOLD
| case | what happened |
|---|---|
| SIGKILL of the scheduler during two adapter steps (Fells 2x2, city flags) | both steps' sessions (flock, timeout, facade_dump) kept running as orphans; the rerun of the same command stopped them through the step pidfiles ("stopped 3 processes left by an earlier run" per step), rebuilt the two stale jobs (attempt 2: a crash counts), the site is byte-identical to the uninterrupted run and 93 of 93 store sections (tiles, L1, ground, facade objects, records) are identical |
| SIGTERM to the scheduler (Fells 3x3, 1 job done, 3 running) | stopped in 15 s: the job in its in-process conversion finished and was kept (done), the 2 jobs in heavy steps were stopped and released with attempts back to 0; no process left; exit with "stopped by signal 15 ... rerun the same command to resume"; the rerun finished the 7 others |
| soft HOLD file present, then SIGTERM | no claim while held; SIGTERM ends the scheduler cleanly; the second start reuses the cached per-chunk input plan (inputs_plan.json, keyed by region, chunks, input file sha256 and code) |
| memory watchdog, load-aware count, disk admission, tmp removal on ENOSPC, orphan pid reuse | unit tests (fake workers): test_city1.SchedulerTests |
Load-aware count and the watchdog did not trigger in the real runs (load average 3-10 on 16 threads; MemAvailable >= 30 GB).

### 9.5 Tests (bash runner <data>/city1/tests.sh, nice 19; logs tests.log, tests2.log)
test_city1 25 OK (on a clean HEAD archive all 25 fail: 6 failures, 19 errors), test_city1_real 1 OK (streaming = WEB-3
stitch, every file), test_web1 19, test_web2_edge 13, test_web2_chunks 10, test_web3_jobs 18, test_web3_seed 12 (1 expected
failure, as WEB-3), test_web3_zone 21, test_web4 16, test_web5 17, test_instr1 20, test_instr2 14, test_instr3 20,
test_attr4 10: OK; test_rules_coverage (pytest) 22 passed. tools/check_public_text.py clean on every new or changed file.
Not touched: compiler/real, the adapter, verify, the rules registry, terms registry.json, attribution.json,
export_package, build.py.

### 9.6 Residuals
- The city region JSON does not exist (city mosaics of DEM and lidar surface, OSM extract, shore cells): it follows the
  staged downloads; `city-build` refuses a region whose bbox_mm or CRS differ from the configuration.
- The crop rule is held (owner question); every city run and site is labelled LOCAL-PROOF, publishable false.
- Chunk attribution docs must agree (fail closed). The id-bound photo inputs (Mapillary facade facts, pavilion order,
  building shapes, height facts) still need per-chunk id remapping (WEB-2 blocker 4); the city flags use none of them, so the
  WEB-5 acceptance in chunks is proven by tests and identical gates, not by a chunk build that carries those facts.
- credits.json of a stitched site cites one chunk's release manifest and build report (WEB-3 behaviour).
- The site frame of the city exceeds the compiler's 8,192 m LocalFrame contract: tile placement uses site_local (same
  floats inside 8,192 m); reader precision at 10 km from the origin is DEDUCED fine (camera-relative matrices), not tested
  in a browser. The facade frame path was checked numerically (9.3), not in a browser.
- Memory per cell grows with local density; the measured plateau (435 MB) is at about 65 % of Fells density per pack
  block; at Fells density everywhere DEDUCED below 1 GB.
- Time estimates reuse the WEB-3 rates (contended machine); facade truth adds about 5 % to build steps and about 35 % to
  conversion (LOCAL-MEASURED on Fells 2x2).
