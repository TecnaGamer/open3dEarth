# R2-4c plan: reader `?bake=1` (chunk meshes with material groups, per-tile layout, verdict in the index)

- TASK: R2-4c-plan. Role: designer/planner. Model: Claude Fable 5.2. Date: 2026-12-16. Plan only: no code, no commit.
- Base: 04648f0 (R2-4a facade pack ABI 3, R2-4b layout 2 + per-tile frame verdict in the gates).
- Read: R2-4_DESIGN.md (1.4, 1.6, 1.7, 2, 3.4-3.6, 4.2-4.4, 10.7, 10.8), R2-4pre/4a/4b notes, reviews/R2-4b-review.md and
  review2, handoffs/R2-4b-1.md, reader.js, core_glue.mjs, core_worker.mjs, frame_check.mjs, out.rs/abi.rs (layout 2),
  test_r24b_frame.mjs (`parse`), test_reader2_chunks.{py,mjs}, build.py 1095-1224, objects5.py, scan.py 560-625,
  tools/make_site_r2.sh, tools/make_probe_site.py (probe arms P1a/P3).
- Labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS. Nothing here was run; LOCAL-MEASURED items
  are quoted from the named documents.
- No handoffs/ checkpoint file was written (the dispatch allows this file only).

## 0. Findings that change the task wording (read first)

1. DEDUCED (reader.js): there is no `pick()` today. The double click (line 1202) uses `hit.point` only. The only
   identity mapping is `userData.ranges`, which exists only under `fix=11`. So item 4 is a new function, and
   "pick results identical" needs a layout-0 `pick` too (same function, per-draw branch).
2. DEDUCED (core_glue.mjs line 64, core_worker.mjs): the production glue refuses `layout != 0` and feeds facades
   through `add_packed` (JS quantiser). Layout 2 refuses packed input (207). So R2-4c must add the `add_raw` path
   to the production glue and worker. This is not reader.js work and is half of the slice.
3. DEDUCED (build.py 1149-1170): the build id hashes object sha256s, shipped JS hashes, the material library and
   the views. It does not hash index.json node fields and not reader.js. An additive index field moves no build id.
   core_glue.mjs and core_worker.mjs are not in `SITE_JS` (objects5.py line 25), so editing them moves no id either.
   frame_check.mjs is gate-only and not shipped. No reference-site churn is expected from R2-4c (verify in S5).
4. DEDUCED: design K1 says "index.json is not changed by R2-4". Decision 10.8 (later) records the verdict in the
   tile index. This plan follows 10.8 and narrows K1 to: objects, roots and build id unchanged; the index gains one
   optional additive block.
5. DEDUCED (test_r24b_frame.mjs `parse`): the test validator copies the blob into a layout-0 shaped buffer and
   recomputes bounds over all vertices. Neither is acceptable on the main thread. The production validator must
   parse in place and check bounds from records only.
6. DEDUCED: the existing per-draw builder works unchanged on a layout-2 blob (draw records keep `lo`/`step` as a
   bit copy of the frame and keep per-draw bounds, design 1.4). This gives a cheap, exact path for chunks that must
   not become one Mesh (section 1.4 below).
7. Working tree note: `compiler/tests/test_instr{3,4,5}.py`, `R2-4b_NOTES.md`, `data4/fetch_s3.py` and the region
   json are modified/untracked by others. The implementer must not touch or stage them.

## 1. Design (ONE mechanism per question)

### 1.1 Root invariants
- B1. **The blob header decides how a tile is built.** `chunkBuild` dispatches on `m.core.header.layout` of that
  tile's validated blob, never on `?bake`, never on the index. A scene may hold layout-2 tiles, layout-0 tiles and
  JS-path tiles (existing `m.fac`/`m.geo` fallback) at once; nothing global depends on the layout.
- B2. **The index decides what is requested.** `layoutFor(n)` = 2 iff `?bake=1` AND core on AND
  `index.objects.bake.v === 1` AND `n.ob.bake.layout === 2`; else 0. Missing or stale evidence means 0.
- B3. **The core is the final guard.** A layout-2 request that the core refuses with 208 is retried once at layout 0
  in the worker, reported, and gated to 0 occurrences in every acceptance run (index and core disagreeing is a
  defect, not a normal path). Other error codes keep the R2-3 rule (JS path for that tile).
- B4. Groups and draws are a bijection inside a chunk Mesh (K9): group k of the Mesh is draw `firstDraw + k`,
  `materialIndex = k`, material array dense with one entry per group.
- B5. A chunk Mesh is uniform: no transparent material, and all groups agree on `alphaTest > 0`. A chunk that is not
  uniform in alphaTest is built per draw by the existing builder (replaces the two-geometry partition of 1.6, see 1.4).
- B6. `core=1` without `bake` and `core=0`: same requests, units, show sequence and GL calls as the reader at 04648f0
  (K12). `bake` and `warmup` are default off until R2-4d.
- B7. GPU bytes, vertex bytes, index bytes, triangle order and triangle count per tile equal layout 0 (K7, K8).
- B8. Whole-tile transaction: a tile is complete or absent (K13). A refusal while building leaves nothing of the tile
  in `root`.
- B9. Identity leaves a tile only as (tile id, class, src, material name); never group index, chunk number or offsets (K10).

### 1.2 Owners, readers, writers
| Thing | Only writer | Readers | Replaces |
|---|---|---|---|
| frame verdict per (object, class) | `frame_check.checkFrame` / `tileFrames` via geom_check, quant_check | facades.py, geoms.py, stamp tool | throwing on empty or non-finite input (review2 residual 2) |
| `obj.bake = {fits, layout}` per node, `objects.bake = {v, max_groups}` | `objects5.bake_entry` + `index_block`, called by build.py and by `tools/stamp_bake.py` | reader.js `layoutFor`, R2-4d report, scan.py (type check) | nothing (new, additive) |
| request layout per tile | reader.js `layoutFor(n)` -> `postJob` message | core_worker | implicit layout 0 |
| layout-2 transaction (Opts, `add_raw`) | core_glue `transaction` | core_worker | `opts.layout` refusal at line 64 |
| 208 retry at layout 0 | core_worker `run` | reader (`m.stats.bake`) | design 2.3 row "208 -> JS path" (superseded by 10.8) |
| blob validation, both layouts | core_glue `readBlob(buf, expect)` | reader.js `loadObject`, node tests, BeamNG helper later | test-only `parse` in test_r24b_frame.mjs (becomes a thin wrapper) |
| Meshes, groups, material arrays | reader.js `chunkBuild` | warmRun, fade, texNeed, `S.gpu`, evict, `S.pick` | `fix=11` range merging |
| identity of a hit | reader.js `S.pick(hit)` | editor later, tests | `userData.ranges` |
| warm selection | reader.js `warmRun` (R2-3 rule, unchanged) | - | design 1.6 unit rule (rejected, 10.7) |
| upload-only warm render | reader.js `warmRender` behind `?warmup=1` | warmRun, warmOnly | two direct `scissorRender(Lk.scene)` calls |

### 1.3 Index field: where and who (item 9). Decision: in R2-4c, build side, not R2-4e
- Shape: node `obj.bake = {"fits": bool, "layout": 0|2}`; index `objects.bake = {"v": 1, "max_groups": 24}`.
  `layout` = 2 iff `fits` (all levels; a level policy constant `BAKE_LEVELS = (0, 1, 2)` lives next to it so the
  coordinator can restrict to L2 without a reader change). `fits` = every part of the tile (facade object, geometry
  object) reported `frameFits === true`; a missing report is `false`. Classic is recorded explicitly (`layout: 0`).
- Why R2-4c and not R2-4e (DEDUCED):
  - 10.8 and R2-4b_NOTES assign it here; R2-4e moved to R2-6 (10.6) and has no date.
  - R2-4d must report which tiles baked. Without the field the reader would have to probe by requesting layout 2
    everywhere and taking 208 at `finish`, which doubles worker time on every full-size L0/L1 tile of a real site.
  - The verdict needs the generator-side JS oracle; the reader must not ship or rerun it.
- Why two callers of one function: the pinned Fells site 5b04c17b6c86582b (used by about ten tests and by the
  Windows copy) has no field and must not be rebuilt. `tools/stamp_bake.py` computes the same verdicts with the same
  oracle (quant_check on the merged objects, as review2 did: 33 of 33 fit, LOCAL-MEASURED) and writes a new
  index.json into a fresh r2 site child. One rule (`bake_entry`), one oracle (`tileFrames`), two entry points.
- The reader treats the field as a request hint only (B2, B3). A wrong `layout: 2` costs one retry and is counted;
  a wrong `layout: 0` costs performance only. Neither can show wrong geometry.

### 1.4 Chunk Mesh rule and the two refusals (items 1, 5)
- Group Mesh (layout-2 tile, uniform chunk): 1 BufferGeometry, 2-4 attributes on views of the blob, `addGroup(idxStart,
  idxCount, k)` per draw, `material = [material(names[d.material]), ...]`, `uv2 = uv` once when any material has an
  aoMap, box from the chunk record `qmin/qmax`, sphere = box centre and `sqrt(rad2x4)/2` (same integer formula as
  draws; confirm against out.rs before coding), `position = origin + frame.lo`, `scale = frame.step`,
  `userData = {fac|geo, chunk:true, wb:c.bytes, ng:n, draws:[...]}`.
- alphaTest-mixed chunk: built per draw by the existing loop (0 such chunks on Fells: 0 alphaTest materials, F9,
  LOCAL-MEASURED). Counted in `S.core.bake.demoted`. This replaces the two-geometry partition: same pixels and
  same depth-material behaviour as layout 0 by construction, about 10 lines instead of about 90, and it is testable
  without a GL depth pass. Cost: object count on such chunks only. Reversible (the partition can return if a real
  library has many mixed chunks). **Coordinator decision D-4c-1.**
- Transparent material in a layout-2 tile: refused for the whole tile before any Mesh is created
  (`transparent-in-chunk`, tile state `failed`, `S.core.bake.transparent++`), as design 1.6/2.3 and T-R15 require.
  Checked at the first chunk of the tile, after the material library is loaded (`load()` awaits `libP` before build).
  Open question O1 (section 8): demotion to per-draw would be today's behaviour; the plan keeps the decided refusal.
- `first_run` / `n_runs` / `feat_off`: reserved, must be zero; the validator refuses nonzero (`runs`, `feat`).
  `S.pick().feature` is always `null` until R2-4e.

### 1.5 Unit rule (item 3) and upload-only warm (item 6)
- Unit rule: the shipped R2-3 rule stays (10.7: P1b rejected, U1 not met by any arm, reported and not claimed).
  - `sms=0` path (the measured P1a arm): no code change. The cap `WARM_N` counts Meshes and the byte limit binds
    first (4 MB, about one L2 tile). DEDUCED: this is exactly what stage B measured as Go.
  - `WARM_AUTO` path (`sms>0`): the predicted cost and `learnWarmDraw` count draws, so a chunk Mesh counts its
    groups (`x.userData.ng || 1`). Without this the learned per-draw cost would be per Mesh and off by about 10x.
- `?warmup=1` (needs `core=1`; works with and without `bake`): the warm render draws each selected Mesh once with one
  cheap ShaderMaterial over 3 indices, exactly as probe arm P3 (make_probe_site.py lines 22-41): set
  `scene.overrideMaterial`, set `x.material = cheap` (collapses the material array to one render item), set the draw
  range to (start, 3), render, restore all three in `finally`. With `fix=14` the boot compile adds one cheap triangle
  so the cheap program is not compiled in the first warm unit. Adopted only by R2-4d: show-frame increase < 1.0 ms
  and 0 late frames at 82 m/s (10.7).

### 1.6 Failure cases
| Case | Behaviour | Test |
|---|---|---|
| index has no `objects.bake` or `v != 1` (old site, stale rule) | every tile requested at layout 0; `S.core.bake.noVerdict` = nodes with objects | T-C6 |
| node says `layout: 2`, core returns 208 | worker retries layout 0 (facade expansion memoised, not repeated); blob layout 0; `S.core.bake.refused.push({tile, code})` | T-W2, T-C6 |
| node says `layout: 0` on a tile that would fit | layout 0; performance only | T-C6 |
| worker reports `layout` different from the blob header, or a layout the reader did not ask for without a 208 record | `badBlob`, tile failed | T-C7 |
| corrupt layout-2 blob (frames differ in a class, box smaller than a draw, nonzero run fields, abi 2 header, bad frame index, non-finite step, cap exceeded) | `CoreError(601, "badBlob", reason)`, tile failed | T-G2 |
| transparent material on a layout-2 tile | whole tile refused before build; nothing in `root` | T-C8 |
| alphaTest-mixed chunk | per-draw build for that chunk | T-C8 |
| build throws at chunk k > 0 (sms>0, tile spread over frames) | `buildOne` rejects; `o` was never added to `root`; no GL object exists yet | T-C8 |
| cancel between worker attempts | `check(job)` after each await; no post | T-W3 |
| trap or non-CoreError in the layout-2 attempt | existing rule: instance dropped, JS path | T-W3 |
| evict while warming, reload | existing whole-tile dispose; one geometry per chunk Mesh | T-C5 |
| warm render throws under `warmup=1` | materials, draw ranges, override, children restored in `finally` | T-C4 |
| material missing from materials.json | as today: `material()` throws, tile failed (design 2.3 row is not today's code; unchanged here) | - |
| empty facade class or non-finite facade position in the gate | `fits:false` with `reason`; gate run continues | T-F1 |
| interrupted stamp tool | writes to a temp name then renames; a partial site child is discarded | T-I3 |
| WebGL1, `fq=0` | `unsupported` -> JS path as today; `bake` has no effect | T-C1 |
| Windows line endings / symlinks in the site copy | stamp tool output is real files for index.json and latest.json; run recipe verifies sha256 | R2-4d |

## 2. File-by-file diff plan (ordered; each step lands green alone)

Split into two Codex tasks. **R2-4c-1** = S1-S5 (no reader.js; node and pytest only). **R2-4c-2** = S6-S12
(reader.js and its simulations). 4c-2 needs 4c-1 merged. One review each. Sizes are ESTIMATES.

### R2-4c-1: verdict, validator, glue, worker, index

**S1. `compiler/instr/js/frame_check.mjs` (item 10; about 15 lines)**
- `classFrame`: stop throwing. Return `{reason:"non-finite input"}` on the first non-finite sample and
  `{reason:"empty class"}` when no sample was taken.
- `checkFrame`: when `classFrame` returns a reason, return `{report:{class, reason, verdict:{fits:false, errorUm:null,
  budgetUm:limit, level, extent:null}}}` (same shape as the existing "unsupported quantum" return). Under
  `options.strict` throw `208 frame over budget` with the report (tests only).
- geom_check.mjs and quant_check.mjs need no change (`tileFrames` already reduces on `verdict.fits`).
- Test T-F1.

**S2. `compiler/instr/js/core_glue.mjs` `readBlob(buf, expect = {})` (item 8, validator; about 70 lines)**
- Keep the layout-0 branch behaviour exactly (abi 2, header 64, chunk stride 40, `u(60) === 0`).
- Parameterise the shared loops by `hdr` (64|72) and `stride` (40|64); no blob copy.
- Layout 2 (`b(6) === 2`): abi 3; `totalLen >= 72`; `namesOff === 72`; `u(60) === 0` (`feat`); `u(68) === 0`;
  `framesOff = u(64) === align8(72 + namesLen)`; `n_frames <= 3`, pad 0; frame record 48 B at `framesOff + 8 + 48 i`:
  class u32 at 0 (ascending, <= 2), u32 0 at 4, `lo` f64 x3 at 8, `step` f64 at 32, `max_err_um` u32 at 40, u32 0 at 44;
  all finite, `step > 0` (`fval`); `max_err_um <= (class 2 or level 2 ? 2000 : 3100)` (`ferr`);
  `chunksOff === framesOff + 8 + 48 n_frames`; `drawsOff === chunksOff + 64 nChunks`.
- Chunk extension: `qmin` u16 x3 at 40, `qmax` u16 x3 at 46, frame index u32 at 52 (`< n_frames`, `fidx`),
  `rad2x4` u64 at 56 (`< 2^36`). Offsets as written by out.rs; confirm against out.rs line 225 onward before coding.
- Per draw: `class === frame.class`; `lo`/`step` equal the frame bit for bit, compared as u32 pairs (not as numbers:
  -0 and NaN) (`dfrm`); chunk box contains every draw box and equals their union (`box`; R2-4b_NOTES: the writer
  emits the exact union). `first_run`/`n_runs` zero (`runs`). `nDraws <= expect.maxGroups` when it is > 0 (`cap`).
  Set of classes in draws equals the set of frames.
- `expect.layout` given and different from the header: `lay`.
- Every layout-2 refusal is `new CoreError(601, "badBlob", reason)`; layout-0 refusals keep the empty tag.
- Returns `{header, names, chunks, draws, frames}`; chunks carry `frame`, `qmin`, `qmax`, `rad2x4`.
- Update the file's first comment line (it says "classic layout").
- `compiler/tests/test_r24b_frame.mjs`: `parse` becomes `readBlob(blob, {layout:2, maxGroups:cap})` plus the
  test-only vertex recomputation of bounds and the library flags. The eight corrupt-blob expectations become
  `{code:601, stage:"badBlob", chunk:<reason>}` (closes review R1 and R2).
- Tests T-G1, T-G2.

**S3. `core_glue.mjs` `transaction` (about 50 lines)**
- `opts.layout` in {0, 2} else 601 `opts`. Opts bytes: u16 abi 3 at 0, u8 layout at 2, u8 level at 3, u16 flags at 4,
  u16 `max_groups` at 6 (layout 2: `opts.maxGroups ?? 24`; layout 0: 0), u32 limit at 8 (abi.rs 222-241).
- `facadeFn(payloads, layout)`: layout 0 returns packed meshes as today; layout 2 returns the raw meshes of
  `facadeMeshes` (`material`, `position`, `normal`, `uv` Float32Array, `index`).
- New `addRaw`: validate types and counts like `add`, stage `RawDesc` (10 u32: name, name_len, nv, ni, pos, nrm, uv,
  idx, 0, 0; R2-4a_NOTES and `stage()` in test_r24a_facade.mjs), call `o3e_tile_add_raw`, free in `finally`.
  If `index` is not a Uint32Array, copy once and charge it to `ms_copy`.
- test_r24b_frame.mjs line 200 (`decode(..., {layout:2})` must throw `opts`) is replaced by `layout: 1` and `layout: 3`.
- Test T-G3.

**S4. `compiler/instr/js/core_worker.mjs` (item 8, fall-back; about 35 lines)**
- `run`: `asked = msg.layout === 2 ? 2 : 0`. Memoise the `facadeMeshes` result in the job so a retry does not expand twice.
- Attempt `asked`; on `CoreError` with `code === 208` and `asked === 2`: `check(job)`, attempt layout 0, set
  `stats.bake = {asked:2, got:0, code:208}`. Any other failure: existing fallback block unchanged.
- Post `{type:"tile", id, blob, stats, layout: got}`. The `gpu_bytes` loop uses stride 64 when `got === 2`.
- Layout 2 quantises in Rust, so `ms_quant` is 0 and the time is in `ms_core`: note it in the stats comment (R2-4d
  must compare `ms_total`).
- Tests T-W1..T-W3 (extend `compiler/instr/js/r2_worker_test.mjs`, the existing worker harness).

**S5. Index writer and stamp tool (item 9; about 60 lines Python + 70 lines tool)**
- `compiler/web/facades.py`, `geoms.py`: carry `frameFits` of each checked object into the info dict as
  `frame_fits` (trace `write_objects` -> `check()` report `objects[]`; no gate decision changes).
- `compiler/web/objects5.py`: `BAKE = {"v": 1, "max_groups": 24}`, `BAKE_LEVELS = (0, 1, 2)`,
  `bake_entry(level, parts) -> {"fits": all(p is True for p in parts) and bool(parts), "layout": 2 or 0}`;
  `index_block` adds `"bake": BAKE`; `merge` passes the two `frame_fits` values through `info`.
- `compiler/web/build.py` line 1142: `n["obj"]["bake"] = O5.bake_entry(lv, v["frame_fits"])`.
- `compiler/web/scan.py` (format-2 block near 583): when present, `fits` is bool, `layout` in (0, 2), `layout == 2`
  implies `fits`, `objects.bake.v == 1`; absent is accepted (old sites).
- `research/places/r2/tools/stamp_bake.py SITE_CHILD`: for a child made by make_site_r2.sh, replace the `tiles`
  symlink by a real tree `tiles/<area>/{latest.json copy, <build>/{index.json new, every other entry symlinked}}`;
  verdicts from `quant_check.mjs` on the brotli-decoded merged objects, mapped by file, through `O5.bake_entry`;
  refuse an index that already has `bake`; temp name + rename; append sha256 of the new index to `run.log`.
  Read the site data with `python -I`.
- Tests T-I1..T-I3.

### R2-4c-2: reader.js

**S6. Remove `fix=11` and dead code (item 7; first, so new code never coexists with ranges)**
- Fail-first evidence before deleting: run the chunks simulation at 04648f0 with `core=1&fix=10,11,12,13&prof=1` on all
  33 Fells tiles and record whether `fixesEffective` contains 11 (HYPOTHESIS: it does not; per-draw frames differ).
- reader.js: line 19 `KNOWN_FIXES` -> `FIXES.concat([10,12,13,14])`; delete lines 345-358 (comment and the `FX[11]`
  loop, `userData.ranges`, `effectiveFix(11)`); line 323 comment stays.
- `compiler/tests/test_reader2_chunks.mjs`: `experiment` query -> `fix=10,12,13`; delete the asserts `merge barriers`,
  `merge profile`, `second pick` and the 10 mutant rows that substitute deleted text (`if(FX[11])while`, the three
  barrier conditions, both `expandByPoint`/`getBoundingSphere` rows, `next.idxStart!==`, `radius/=2`,
  `effectiveFix(11);`, `g.drawRange.count+=`). Keep the `draw enclosure` assert and the storedBounds, freeze, warmOnly
  and `fac.frame` mutants. Line 641: drop 11 from the `merged` arm and the merge-only counters after it.
- `compiler/tests/test_reader2_prof.py` lines 227 and 294: drop 11.
- Historical analysers under `research/places/r2/results_*` stay untouched.
- Gate: all existing reader tests pass; `fix=11` in a URL is ignored like any unknown number.

**S7. Flags, request and acceptance of the blob (items 2, 8; about 35 lines)**
- Near line 45: `BAKE = CORE && Q.get('bake') === '1'`, `WARMUP = CORE && Q.get('warmup') === '1'`, `MAX_GROUPS = 24`.
  `S.core.objects = 0`; `S.core.bake = {on:BAKE, ok:false, tiles2:0, tiles0:0, refused:[], noVerdict:0, demoted:0,
  transparent:0, groups:0}`; `S.core.warmup = WARMUP`.
- `start()` after the index loads (line 1182): `S.core.bake.ok = index.objects.bake?.v === 1`; `coreConfig.maxGroups`.
- `layoutFor(n)` per B2 (counts `noVerdict` once per node). `postJob`: add `layout: coreConfig ? layoutFor(n) : 0`
  and remember `n.job.layout`.
- core_worker reads `config.maxGroups` (S4 passes it to the glue).
- `loadObject` (lines 448-459): `m.core = readBlob(m.blob, {maxGroups: MAX_GROUPS})`; require
  `h.layout === m.layout` and (`h.layout === asked` or (`asked === 2 && h.layout === 0 && m.stats.bake?.code === 208`)),
  else throw (existing `badBlob++` catch). Count `tiles2`/`tiles0`; push `refused`.
- Test T-C1, T-C6, T-C7.

**S8. `chunkBuild` group branch (item 1; about 45 lines)**
- Keep the attribute creation (lines 329-333). Compute `ds`, `mats`, `nAlpha`.
- First chunk of a layout-2 tile (`j.ci === 1` after the increment): if any name of `m.core.names` resolves to a
  transparent material, `S.core.bake.transparent++` and throw `Error('transparent-in-chunk ' + n.id)`.
- `if (header.layout === 2 && (nAlpha === 0 || nAlpha === ds.length))` build the group Mesh of 1.4, `j.built = 1`;
  else run the existing per-draw loop unchanged (count `demoted` when layout 2). Per-draw Meshes gain
  `x.userData.draw = d` (for `S.pick`; no effect on sequences).
- `blobDone`: `S.core.objects += Meshes of the tile`, `S.core.bake.groups += h.nDraws` for layout-2 tiles.
- `load()`: `o.userData.tile = n.id`.
- Test T-C2, T-C8.

**S9. Material-array consumers (about 25 lines)**
- `texNeed` (558): iterate `Array.isArray(m) ? m : [m]`.
- `fadeSet` / `fadeClear` (951-956): for an array, map each entry to the slot clone by name and store the base
  array in `userData.bm`; `customDepthMaterial = slot.depth` unless the first base material has `alphaTest > 0`
  (uniform by B5); clear restores the same array object.
- `installProfile`: keep the M1 row ABI; add `p.groups = []` aligned with units by ordinal (the existing pattern for
  extra counters) so R2-4d can fit `chunks x b + groups x g + MB x u` (design 3.5).
- Test T-C3.

**S10. Warm (items 3, 6; about 40 lines)**
- `warmRun`: keep selection as is. Under `WARM_AUTO` replace `sel.length + 1` in the cost line (620) by the group
  count selected so far plus `x.userData.ng || 1`, and pass the group count to `learnWarmDraw` (line 770 region).
- `warmRender(sel)`: `if (!WARMUP) return scissorRender(Lk.scene)`; else the override sequence of 1.5 with `finally`.
  Both call sites (`warmOnly` line 594, legacy path line 637) call it.
- `bootCompile`: with `WARMUP`, add one triangle Mesh with the cheap material to the boot scene.
- Test T-C4.

**S11. `S.pick(hit)` (item 4; about 20 lines)**
- Walk `hit.object` up to the Object3D that has `userData.tile`. Group Mesh: `d = userData.draws[hit.face.materialIndex]`.
  Per-draw Mesh: `d = userData.draw`. JS-path Mesh: no draw record.
- Return `{tile, class: d ? d.class : null, src: d ? d.src : null, material: <material name of the hit>, feature: null}`.
- `S.pickAt(ndcX, ndcY)`: the raycast of the dblclick handler factored into one helper; the handler keeps its
  behaviour (moves to `h.point`).
- Test T-C5.

**S12. Simulation and replay tests, self-review**
- New `compiler/tests/test_r24c_bake.{py,mjs}` on the pattern of test_reader2_chunks (real reader.js, r147,
  production wasm, real workers through worker_threads, simulated GL), site made by make_site_r2.sh + stamp_bake.py.
- Default-off replay through `test_reader2_prof.simulate` against `git show 04648f0:compiler/web/static/reader.js`.

## 3. Tests

Node only, no Chrome (all of these):
| Id | What | Fail-first / mutants (one substitution each must fail the named test) |
|---|---|---|
| T-F1 | `checkFrame(2, 2, ...)` with a NaN position and with zero triangles: `fits:false`, reason set, no throw; strict throws 208; both gate CLIs exit 0 on such an object if a fixture builder exists (else stated as not covered) | fail-first at 04648f0 (throws); mutants: guard removed; `fits:true` on a reason |
| T-G1 | `readBlob` layout 2 on all 33 Fells blobs at cap 24 and cap 0: parses; frames, chunk and draw fields equal the test-side recomputation over vertices; layout-0 map digest still cceaef73...b333 | mutant: stride 40 for layout 2 |
| T-G2 | the eight corrupt edits plus the four invalid fixtures of design 4.3, each refused with its own reason token; a layout-0 blob with `expect.layout = 2` refused (`lay`) | mutants: frame bit compare by number; box check removed; cap check removed; run-field check removed |
| T-G3 | production glue `decode(obj, root, {layout:2, maxGroups:24}, fn)`: 33 sha256 equal R2-4b's layout-2 blobs (map d57edab3...e9a9, key (5b04c17b6c86582b, 3, 2, 524288, 24)); `layout: 0` map unchanged; `layout: 1`/`3` -> 601 | fail-first at 04648f0 (`opts`); mutants: `add_packed` on layout 2 (207); `max_groups` not written (chunk tables differ) |
| T-W1 | worker, `layout: 2` on a Fells L2 tile: posts `layout: 2`, blob bytes equal T-G3, `stats.gpu_bytes` equal the layout-0 run | mutant: stride 40 in the stats loop |
| T-W2 | worker, `layout: 2` on the synthetic 512 m L1 GEO2 object of test_r24b_frame.py (`write_case`): posts `layout: 0`, `stats.bake.code === 208`, blob bytes equal a direct layout-0 decode; `facadeMeshes` called once on a facade tile forced to retry (inject) | mutants: retry removed (tile takes the JS path); retry on every code |
| T-W3 | cancel between attempts posts `cancelled`; a non-208 CoreError keeps the JS fallback | - |
| T-I1 | `bake_entry` truth table: ([True, True]) 2; ([True, False]) 0; ([None]) 0; ([]) 0; level outside `BAKE_LEVELS` 0 | mutant: `any` for `all` |
| T-I2 | site build (pattern of test_instr5, skips without data): every node with `obj` has `bake`; Fells 33 of 33 `fits`, `layout` 2; index minus the `bake` keys equals the index built without the change; build id unchanged; scan accepts; scan refuses `layout: 2` with `fits: false` | - |
| T-I3 | stamp tool on the 5b04 site child: 33 entries; other entries still symlinks to the same targets; second run refused; the 512 m L1 object of T-W2 placed in a synthetic index gives `layout: 0` | - |
| T-C1 | `core=1` (no bake) and `core=0`: the four replay queries of `test_core_default_off_replay` give JSON identical to the 04648f0 reader; every worker message has `layout: 0`; `bake=1` with `fq=0` or WebGL1 takes the JS path | mutant: `layoutFor` ignores `BAKE` |
| T-C2 (T-R9) | `core=1&bake=1`, all 33 tiles: Meshes = geometries = sum of `nChunks` (0 demoted on Fells); sum of groups = 2,251; for every draw matched by (tile, class, src): material object identical to the layout-0 run, group range = (idxStart, idxCount), index values and attribute bytes identical except position, decoded positions within the D2 budget of the layout-0 decoded positions; box and sphere enclose every vertex | fail-first: at 04648f0 `bake=1` builds 2,251 Meshes; mutants: `materialIndex` = material id; one material for the chunk; groups not added; frame from the first draw's `lo`; sphere radius halved |
| T-C3 | fade on a layout-2 tile (`fade=200`): every group's material is the slot clone of its own base; after `fadeClear` the Mesh holds the identical base array; `texNeed` lists the textures of every group | mutants: clears with the wrong array; `texNeed` reads only entry 0 |
| T-C4 (T-R10) | warm: with chunk Meshes the cap, byte limit and oversize isolation hold exactly as in test_reader2_chunks `boundaries`; `S.gpu().total` and `mem` equal the `core=1` run; under `WARM_AUTO` the predicted cost counts groups. `warmup=1`: inside the warm render every selected Mesh has the cheap material and draw range count 3; afterwards material identity (array included) and draw range are restored, also when render throws; with `fix=14` the boot scene holds the cheap triangle | mutants: restore skipped; material array not collapsed; draw range not narrowed; group count ignored in the cost |
| T-C5 (T-R11, T-R13) | pick: 1,000 seeded rays per tile x 33 tiles, aimed at interior points of seeded layout-0 triangles; `S.pick` identity (tile, class, src, material) equal between `core=1` and `core=1&bake=1`; rules in section 4 A3. Evict/reload 100 times in the mixed scene: simulated buffers and vertex arrays created = deleted, `S.gpu().total` returns to the same value | fail-first: group table shifted by one; mutants: `draws[materialIndex + 1]`; `userData.draw` not set |
| T-C6 | mixed scene: stamped index edited so that one L0, one L1 and one L2 facade tile say `layout: 0`, one tile takes the JS path (`coreinject`), one node has no `bake`, one says 2 for an object that 208s: all load in one scene; each tile's Mesh kind follows its blob header; counters `tiles2`, `tiles0`, `refused`, `noVerdict` exact; totals 2,251 draws and 80,507,314 bytes for the unedited part | mutant: dispatch on `BAKE` instead of the header (T-R14 "bake used on a layout-0 blob") |
| T-C7 | worker message `layout` edited to disagree with the header; layout 0 returned without a 208 record: `badBlob`, tile failed, nothing in `root` | mutant: check removed |
| T-C8 (T-R12, T-R15) | synthetic material library: (a) a transparent material on a layout-2 tile: tile failed with `transparent-in-chunk`, 0 Meshes of it in `root`, other tiles unaffected, also with `sms=1.5` when the material is in a later chunk; (b) an `alpha_test > 0` material sharing a chunk with opaque ones: that chunk is per-draw Meshes with the layout-0 depth behaviour under fade, the other chunks are group Meshes | mutants: transparency check removed; uniformity test removed |

Needs a browser (headless Chromium on the pattern of test_r0bench_browser.py / compiler/tests/browser, software GL,
skipped when Chromium or the network namespace is missing; correctness only, no timing):
- T-B1: oracle view of all 33 tiles, `core=1` against `core=1&bake=1`: `renderer.info.render.triangles` equal;
  `calls` not higher; no GL error; no console error; `S.core.bake.tiles2 === 33`, `refused` empty, `badBlob` 0.
- T-B2: three static shots (one framed on road markings at L2): pixel difference <= 0.06 % against `core=1`
  (the R2-4d line, run here on software GL as an early warning; the gate itself is R2-4d on the Windows GPU).
- T-B3: `warmup=1`: same final image as without it; `S.pickAt` at five fixed screen points equal in both layouts.
- HYPOTHESIS to settle in T-B1: r147 draws a material-array Mesh in the shadow pass per group with the Mesh's
  `customDepthMaterial`, and adding `uv2` for a chunk does not change any program key. The simulation cannot show either.

## 4. Acceptance criteria (none may be weakened to pass)

- A1 bytes. T-G3: 33 of 33 layout-2 blobs from the production glue equal R2-4b's (digest d57edab3a5bc7ce30d3a688d3bb97a982b108ad5deced1a6f1cde0c8264be9a9);
  layout-0 digest cceaef73726e0e26f8e37f362135eefdf0d1b2704a5b2213557df160d2dcb333 unchanged, native and wasm32.
- A2 scene, Fells 33 tiles, `core=1&bake=1` against `core=1`: draws (groups + per-draw Meshes) 2,251 = 2,251;
  `S.gpu().total` 80,507,314 = 80,507,314; triangles equal (sum of `header.triangles`, value recorded);
  Meshes = sum of chunks (design ESTIMATE: 9-10 per median L2 tile against 99; report the measured counts per level);
  `tiles2` 33, `tiles0` 0, `refused` 0, `noVerdict` 0, `demoted` 0, `badBlob` 0, fallbacks 0.
- A3 pick. Identity equal on 100 % of non-ambiguous rays; hit/miss agreement 100 %; hit points within 2 steps of the
  layout-2 frame of that class. A ray is ambiguous when its layout-0 hit has a barycentric weight < 0.02 or a second
  hit within 3 steps of the first; ambiguous rays <= 5 % per tile, count reported. Positions cannot be bit-identical
  (one shared lattice against per-draw lattices): this is the honest form of "pick results identical".
- A4 default off. T-C1 identical JSON on four queries; test_reader2_chunks, test_reader2_prof, test_reader_core_r2,
  test_r24a_facade, test_r24b_frame green after their listed edits.
- A5 mixed scene and lifetime. T-C6 exact counters; T-C5 created = deleted over 100 evict/reload rounds.
- A6 refusals. T-G2 twelve refusals with distinct reasons; T-C7; T-C8.
- A7 local cost (node, `nice`, one run at a time; not a GPU claim): `readBlob` layout 2 p50 on the 25 L2 tiles not
  above layout 0 + 0.05 ms; production worker `ms_total` per L2 tile at layout 2 not above layout 0 + 2 ms (R2-4b
  T-B8 method, alternating order, 100 samples per side, dispersion reported).
- A8 mutants. Every mutant listed in section 3 killed by its named test; control run green.
- A9 size. reader.js about +170 / -15 lines; core_glue about +120; core_worker about +35; Python about +60; tool
  about 70; tests about 500. More than 1.5x any of these is reported before review, not hidden.
- Not claimed by R2-4c: per L2 tile <= 3.0 ms, show-frame work, late frames at 82 m/s, the unit line U1, static shots
  on a GPU. Those are R2-4d on the shipped reader.

## 5. R2-4d run recipe pointer (Windows PC)

- Operator recipe to reuse: `research/places/r2/tools/R2-4pre_RUN.md` (pins, scratch server, driver, reducer rules);
  table to fill: R2-3_RUN_PLAN.md section 5.4 with design 3.5's formula; gates: design 4.3 row 4d and 10.7.
- Site: `make_site_r2.sh <child> <wasm>` then `stamp_bake.py <child>`; pin sha256 of reader.js, core_glue.mjs,
  core_worker.mjs, the wasm and the stamped index.json; verify again on the Windows copy.
- Arms, ABAB, 3 reps, `prof=1`, street 30 (per-tile numbers) and 82 (late frames, pop against the oracle):
  C0 `core=1&fix=10,14`; B1 `core=1&bake=1&fix=10,14`; B2 `core=1&bake=1&warmup=1&fix=10,14`.
- Read from each run: `S.core.bake` (which tiles baked), `prof.units` + `prof.groups`, per-tile build + warm sum,
  show-frame first-use work, late frames, fallbacks, `badBlob`. R2-4d writes its own run file; this plan adds no arm
  definitions beyond the three above.

## 6. Risks

1. HYPOTHESIS: r147 handles material arrays in the shadow pass and program keys as assumed. Settled only by T-B1.
   If false, bake Meshes would need `castShadow` handling or a per-group depth path: stop and report, do not patch.
2. DEDUCED: frustum culling becomes per chunk. Steady frame draw calls can rise for views that used to cull single
   draws. T-B1 gates the full view only; R2-4d must report steady `calls` and frame time per arm.
3. ESTIMATE: the stage B saving (P1a 2.64 ms against P0, LOCAL-MEASURED) came from a scratch patch with emulated
   chunking. The real chunk tables (cap 24, sort by class, fmt, src) differ slightly; R2-4d may not reproduce it.
4. DEDUCED: `stamp_bake.py` and build.py must stay on one rule. T-I2 and T-I3 compare both on Fells; a site built
   elsewhere with an older gate has no field and silently runs at layout 0 (`noVerdict` reports it).
5. DEDUCED: raw facade input at layout 2 goes through the Rust quantiser, layout 0 through the JS one. Equality is
   proven on Fells only (T-A1, 1,790 draws). Another city can hit 209 at layout 2 and then takes the JS path, not
   layout 0 (B3 keeps the retry narrow). Counted in `S.core.fallbacks`.
6. DEDUCED: picking walks every triangle of a chunk (up to 524,288 B of data). Fine for double clicks; an editor
   hover pick needs an index later.
7. DEDUCED: `WARM_AUTO` learning changes meaning (per group). Only `sms>0` arms are affected; R2-4d's default arms
   are `sms=0`. Any `sms>0` arm in R2-4d must be compared against a fresh control, not against R2-3 numbers.
8. Second repair round on related findings triggers the root-cause reassessment of AGENTS.md (stop patching).
9. Process: one timing run at a time, `nice -n 19`, `CARGO_TARGET_DIR` and scratch under the session scratch
   directory, no downloads, no commits by the implementer unless the coordinator asks.

## 7. Adversarial self-review

- "The index field is a second source of truth beside the blob." It is a request hint. B1 makes the header the only
  build-time authority and B3 makes the core the only budget authority. T-C6 covers all four disagreements.
- "Retrying on 208 hides a broken gate." It is counted, logged with the tile id, and A2 gates it to 0.
- "Demoting mixed chunks deviates from the reviewed design 1.6." Yes, deliberately (D-4c-1). It removes the only
  part of the slice that cannot be exercised on real data or in the simulation, and it is the layout-0 behaviour.
  If the coordinator rejects it, add step S8b (two geometries over shared attributes, design 1.6) and T-R12 as
  written in design 4.3; estimate +90 lines reader.js, +120 tests.
- "Counting Meshes against `WARM_N` is not the R2-3 unit rule." With per-draw Meshes the two readings coincide. Under
  bake the Mesh reading is the one stage B measured (P1a); the group reading was P1b-like pacing and was rejected.
- "A4 compares against 04648f0, but S6 removes fix 11." The replay queries do not request 11; a URL that does now
  runs unmerged. If the fail-first check of S6 shows real merges on Fells, report before deleting.
- "T-C5 can pass by discarding hard rays." The 5 % cap and the reported count bound that; hit/miss agreement is
  gated separately.
- "Box equality in the validator could refuse a valid blob." R2-4b_NOTES states the writer emits the exact union and
  T-G1 checks all 33 tiles at two caps. If one valid blob fails, the finding goes to review; the rule is not relaxed
  by the implementer.
- Not verified by me: out.rs record offsets beyond what `parse` shows; that `frameFits` reaches `fac_info`/`geo_info`
  (S5 says trace it); the shape of `facadeMeshes` index arrays; whether a gate fixture builder for an empty facade
  class exists.

## 8. Open questions for the coordinator

- D-4c-1: accept per-draw demotion of alphaTest-mixed chunks in place of the two-geometry partition (recommended).
- O1: transparent materials. The plan implements the decided refusal. Demotion to per-draw Meshes for the chunk
  would equal today's layout-0 behaviour and never fail a tile; `bake=1` is otherwise less capable than layout 0
  for a future library. Recommend revisiting when the first transparent material exists.
- O2: `BAKE_LEVELS`. The plan writes `layout: 2` wherever the frame fits (Fells: 33 of 33). 10.8 says "L0/L1 stay on
  layout 0 for now" for full-size tiles; restricting to L2 is a one-constant change if wanted.
- O3: `S.pickAt` is exposed on `O3E_STATS` for tests only; a public picking API is an editor decision.
