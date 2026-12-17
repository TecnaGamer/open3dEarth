# R2-CITY-PREREQ: what must hold before the whole-Baltimore build starts

TASK: R2-CITY-PREREQ | role DESIGNER | model Fable 5.2 | 2026-12-17, about 2:30 AM EST | design note only, no code changed.
Labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION. "LOCAL-MEASURED (source)" means I
read the cited lines myself in this session; "(reviewer)" means reviews/O3E-BNG-01.md measured it and I did not rerun it.
Sizes: S = up to half a day, M = one day, L = two days or more (each including one review round). ESTIMATE.

Scope: the six items of the dispatch. Out of scope (still gates, owned elsewhere): owner decision O1 and track P
(R2-56_PLAN section 8), layout-2 fit, material library alpha, element classes outside Fells, index scale, the collision
and Earth-fixed datum contract (R2-56_PLAN section 7 items 3-9, section 12 last paragraph).

## 0. Findings that change the task wording (read first)

1. LOCAL-MEASURED (source). There is no "single-tile format-2 writer" on the Fells path to reuse as it is. The Fells
   path is three batch steps over ALL tiles held in memory: `geoms.Plan` collects every tile (geoms.py:80-93), then
   `write_objects` loops, brotli-compresses all pairs in one call and checks all in one node run (geoms.py:157-221),
   then `objects5.merge` decompresses, merges and re-checks all (objects5.py:53-123), called from build.py:1130-1149.
   Item 1 therefore needs an extraction first (slice C-1a), not only a call from the city path.
2. LOCAL-MEASURED (source). The city path: `__main__.py:136-139` routes city-stitch to `stream.stitch_streamed`; its
   `emit` writes a zlib GLB per tile (stream.py:381-391), packs (stream.py:510-532), INSTR-3 facade files with an
   optional frame (stream.py:458-493) and `requires` o3e-facade-frame@1 (stream.py:33, 550). Reviewer claim CONFIRMED.
3. LOCAL-MEASURED (source). "Format 2 refuses framed facades" is the site scan: scan.py:592-593. The classic JS reader
   already applies `fac.frame` in the object path (reader.js:257-259, 336, 390) and build.py:1146 already keeps a
   `frame` key. Whether the Rust core path of R2-6d honours a frame: NOT verified (native/o3e-reader is being edited by
   another job; I read only tile.rs:40-110).
4. LOCAL-MEASURED (source). The chunk stores are format-neutral: they hold L2 prims with normals and uv, L1 pieces, L0
   prisms, ground triangles and the facade chunks (stream.py:101-114, 318). The output format is decided at stitch
   time. DEDUCED: the long phase (chunk build) depends on the writer only through the store content.
5. LOCAL-MEASURED (source), NEW, not in the review. With `version_lock` (city/__init__.py:331) the plan digest
   contains HEAD and the digests of compiler/web/*.py, static/*.js, compiler/instr/*.py and instr/js/*
   (chunks.py:1038-1050, 1340-1342), and a table of another digest is refused (chunks.py:822-823). DEDUCED: any commit
   by the Rust facade track during a multi-day city build makes the next resume refuse the whole table. See section 7.
6. LOCAL-MEASURED (source), NEW. When disk admission fails, `run_jobs` waits forever (chunks.py:1006-1030;
   `max_wait_s` is None for the city, chunks.py:1468-1474). The owner rule says stop cleanly with resume.
7. LOCAL-MEASURED (here). `/home` has 469,181,407,232 B free (437 GiB, 89 % used, `df -B1 /home`, 2:00 AM EST).
8. LOCAL-MEASURED (here, replay of the reviewer's first script half, nice 19, core 15). The toy edit log passes on
   the full 300 m window; on the east half it gives OPS_OUTSIDE_REGION for `r-mark` and `t-add1`. CONFIRMED.

## 1. Root invariants

- I-W (one writer). Every published tile object, on every path, is produced by one function from one tile's inputs,
  checked by the same identity checks, with memory bounded by one tile (or one bounded batch), never by the site.
- I-D (disk floor). At no time does an action of the build make free space on the `/home` filesystem go under the
  floor; when the next bounded write could do so, the build stops with exit status "disk floor", all finished work
  kept and resumable by the same command. (Other processes on the disk cannot be controlled: see 3.4.)
- I-P (placement identity). A reader activates tile bytes at a place only if the manifest it pinned says those bytes
  (root digest) belong to that tile key in that frame, and the manifest itself is the one the release pointer names.
- I-U (immutable objects). An object URL names its bytes. Equal bytes have equal URLs in every release; a URL never
  changes content; a publish never removes an object a pinned release names.
- I-E (edits accounted). Every accepted op is applied by exactly one job or the build refuses; never silently dropped.
- I-R (reader recovery). A temporary transport fault never leaves a permanently missing tile; an integrity fault
  never activates.

## 2. Item 1: ONE shared bounded single-tile format-2 writer

### 2.1 Owners, readers, writers, dependents
| Thing | Writer today | Readers / dependents |
|---|---|---|
| Fells tile objects `o/<l>_<x>_<y>.o3i.br` | geoms.Plan.write_objects + facades.Plan.write_objects + objects5.merge (build.py:1095-1149) | reader.js loadObject (453-455), tile_worker.mjs, Rust core, obj_check.mjs, scan.py, BeamNG kit |
| City tiles | stream.emit (GLB) + facade files (stream.py:381-391, 458-493) | reader.js GLB/pack path (205-213), loadFacades (247-248) |
| Index nodes | build.py:1067-1146 and stream.py:388-391, 445-457, 485-493 (two copies of the same logic) | reader, scan, BeamNG host |
| Chunk stores | chunks.build_run via stream.sections_from_owned (chunks.py:1424-1429) | stitch only |

### 2.2 The ONE mechanism and what it replaces
New module `compiler/web/tilewriter.py` (name proposed):
`write_tile(key, mats, hgrd, fac_chunks, frame, deny) -> record`, where `key = (lvl, x, y)`, `mats` is
`{material: [(P level frame, N8, UV, T)]}`, `hgrd` the L0 grid payload and truth, `fac_chunks` the FACD/BSHL/FMAT/IDS
chunks already identity-checked for that tile, `frame` the rigid chunk-to-site map or None. It builds GMAT + GEO2
(+ HGRD) exactly as geoms.py:164-186, appends the facade chunks under the rules of objects5.py:75-88, writes ONE
container, and returns `{root, raw, bytes, sha256, origin, bbox_gl, gpu_bytes, frame_fits, frame}`.
Compression and the node identity check stay batched, but over a bounded batch (N tiles or B raw bytes, whichever
first), because one node start per tile for about 20,000 city nodes (city1/DESIGN_NOTES.md:169, ESTIMATE there) is
wasteful. A batch is a transaction: its tiles are recorded as finished only after compress + check pass.
It replaces: the per-tile body of geoms.Plan.write_objects, objects5.merge as a separate pass (the merge becomes the
normal case: one container written once, no decompress and re-merge), and stream.emit with gltf.write_tile, zlib, packs
and the `f/` files. `geoms.Plan` (Fells) becomes a collector that calls `write_tile` per tile; the stitch calls it per
tile from store sections. The index-node construction (parent links, bbox union, `obj`, `bake` entry) moves to one
shared function used by build.assemble and the stitch.
Reversible: the GLB path stays in the code behind the existing default (instr_format 1) until R2-9.

Framed facades. Options: (a) rewrite facade records into the site frame at chunk time; (b) keep records in the chunk
frame and carry the rigid frame as placement data in the manifest (today's mechanism: chunks.py:1216-1228, 1263-1272;
reader.js:257-259). Choice: (b). Reasons (DEDUCED): (a) would invalidate the facade identity check against the truth
dump, which is in the chunk frame; (b) keeps tile bytes reusable and matches the reviewer's "bind placement
independently of reusable tile-local bytes". Consequences: scan.py:592-593 changes from "refuse" to "accept only a
frame that equals the manifest-bound frame of that node and is rigid within 1e-9"; the frame enters the manifest
digest (item 3); every host (browser classic, Rust core after R2-6d, BeamNG host R2-8) must apply it. OPEN: whether
layout-2 bake (`frame_fits`, objects5.py:44-47) is still valid under a rotated group: HYPOTHESIS yes (a rigid map
after dequantisation does not change the 16-bit budget), to be shown by the fixture, else such tiles take layout 0.

### 2.3 Failure cases
| Case | Handling |
|---|---|
| crash or kill mid-tile or mid-batch | objects are written tmp + fsync + rename (pattern of chunks.py:767-784); a tile ledger (`stitch.json`, same lock and atomic write as JobTable) lists a tile only after its batch passed; restart redoes unlisted tiles only |
| partial write, ENOSPC | tmp removed, batch not listed, stop with the disk status (item 2) |
| store section damaged | StoreError already fails closed (store.py:159-164); stitch stops, names the chunk; that job returns to pending |
| two chunks give facade chunks for one tile | refused as today (stream.py:464-465) |
| tile with facades only, tile with HGRD only, empty cell | fixture cases; an empty cell writes nothing and has no node; a facade-only tile has no GEO2 (allowed by tile.rs:95-103) |
| material is a facade material in one chunk and tile geometry in another | refused as today (stream.py:335-336) |
| restart with other code or other stores | ledger key = digest of (store sha256 list, writer code digest, library digest); mismatch discards the ledger, never mixes |
| reused tile id with other content | the ledger stores root + sha256; an existing file with another digest is rewritten, never trusted |
| float differences between chunk order and single-region order | unchanged rule: chunk rank then feature order (stream.py:438); the 1x1 fixture pins equality |

### 2.4 Acceptance (measurable; none may be weakened)
A1. Fells single-region format-2 build before and after C-1a: all object roots and compressed sha256 equal, build id
    equal (same commit of the instr JS files).
A2. Fells as a 1x1 chunk plan through the store and the new stitch: every object root equals A1's (chunk box = region
    box gives the region frame, chunks.py:226-227, 1221-1222).
A3. Multi-chunk fixture (synthetic, at least 2x2 with one rotated frame): a road crossing a chunk edge, an empty cell,
    one asset repeated in two chunks, a facade-only tile, an L0 cell fed by several chunks. For every tile:
    geom_check and obj_check pass; decoded triangles equal the GLB path's triangles for the same stores (positions
    within the existing budgets, geoms.py:204-207); L1 triangle count and uv equal; IDS chunks byte-equal to the store.
A4. Output contains zero `.glbz`, zero `.o3p`, zero `f/` or `g/` files; `requires` is exactly the format-2 token (plus
    the frame token while it exists); scan_site passes.
A5. Deliberately invalid fixtures are refused: a chunk keyed to another tile, a facade chunk in two stores, a damaged
    section, a non-rigid frame, a GEOM v1 chunk. Each shown failing (rule M-EXEC of R2-56_PLAN section 14).
A6. Memory: stitch peak RSS on the 6x6 synthetic (144 chunks) within 10 % of the 2x2 value and under 2 GB absolute
    (today 424-435 MB with GLB, baltimore.json:44 and city1/DESIGN_NOTES.md:163-164, LOCAL-MEASURED by CITY-1; the
    2 GB figure is my ESTIMATE of a safe limit, to be replaced by the measured value plus margin).
A7. Kill at a random point 20 times: the resumed run ends with the same build id as an uninterrupted run.

## 3. Item 2: ONE byte budget per filesystem

### 3.1 What exists (LOCAL-MEASURED, source)
- Admission: a new job needs `disk_fn() >= disk_job_mb + disk_reserve_mb` (chunks.py:1006), with 4,000 + 60,000 MiB
  (baltimore.json:25-26, passed at city/__init__.py:334). 64,000 MiB = 67,108,864,000 B, under the owner's 100 GB.
  Reviewer claim CONFIRMED. In-flight jobs are not reserved: four workers can each be admitted on the same free value.
- `disk_fn` measures the work directory only (chunks.py:1472). The stitch stage is a temp directory beside `--out`
  (stream.py:353), possibly another filesystem; the stitch has no disk check at all (no call in stream.py).
- Stitch replacement: `rmtree(out)` then `rename` (stream.py:570-572; build.py:1242-1244): a crash between the two
  leaves no site; the old site is not retained. The stitch has no resume: any error removes the stage (576-578).
- While stitching, tile bytes exist twice (`.tiles/*.glbz` and the pack, stream.py:385, 529-537).
- Finished chunk: temporaries removed, the store kept (chunks.py:1447-1454); `store_bytes` recorded (1429).
- Owner rule: stop cleanly with resume if free on /home would drop under 100 GB
  (requirements/USER_DIRECTIVE_2026-12-16_build_city.md:12). Also a 250 GB aggregate cap on the data root
  (USER_DIRECTIVE_2026-12-09_gpu_and_cap.md:11); whether it still applies to the city build is an owner question.

### 3.2 The ONE mechanism and what it replaces
New module `compiler/web/diskbudget.py`: class `DiskBudget(ledger_path, floors)`; `floors` maps a filesystem
(identified by `st_dev` of a path) to a floor in bytes; `/home` is always present with the owner floor, whatever
directories are in use. One ledger file per run under the JobTable lock pattern (flock + atomic write).
- `reserve(owner, path, n_bytes) -> ok | DiskFloor`: under the lock, drop reservations whose owner is dead (same
  rule as chunks.py:756-764), then admit iff `free(fs) - sum(remaining of live reservations on fs) - n >= floor(fs)`,
  where `remaining = max(0, reserved - bytes the owner has already written under its paths)`. Integer bytes only.
- `check(path, n_bytes)` before every bounded write of the scheduler's own process (store write, tile batch, index).
- `release(owner)` at job end; the finished size (store bytes) is simply part of `free` from then on.
- A watchdog in the scheduler loop (same place as the memory watchdog, chunks.py:998-1004): if free minus live
  remaining falls under floor + guard band, release the newest job (not counted) and, if still under, stop the run.
- Stop: `run_jobs` returns status `disk_floor`; `build_run` raises `ChunkError("stopped at the disk floor ... rerun to
  resume")` with a distinct exit code; no waiting forever (replaces finding 0.6).
It replaces `disk_fn`, `disk_job_mb`, `disk_reserve_mb` (chunks.py:949-956, 1006-1012, 1472-1473; baltimore.json
25-26) and adds the guard the stitch lacks. Per-job reservation = the plan's own estimate for that chunk
(intermediates 1,500 MB per km2 of box at density 1, baltimore.json:41, plus store 240 MB per km2 of core, line 39)
times a safety factor 1.5 (ESTIMATE), never under the current 4,000 MiB. Stitch reservation = sum of ledger-known
object bytes still to write + one batch of raw temporaries + the index; with digest-named objects (item 4) nothing is
written twice.
Publish (replaces rmtree + rename): write the new site beside the old, fsync, rename old to `<out>.prev`, rename new
to `<out>`, then remove `.prev` only after the new index verifies; on restart a `.prev` without `<out>` is renamed
back. With item 4 this becomes "add objects, then replace one pointer", and `.prev` disappears.

### 3.3 Failure cases
| Case | Handling |
|---|---|
| four workers read the same free value | reservation under one lock; the second claim sees the first reservation |
| crash or kill with reservations held | dead owner (host, pid, start time) dropped at the next reserve or at recover |
| pid reused | owner identity includes the process start time (chunks.py:742-764) |
| estimate too small | watchdog releases the newest job; the run stops at the floor; the job's real peak is logged for the next plan |
| ENOSPC anyway | tmp files removed (chunks.py:777-779, store.py:118-120); job fails with `count=False` semantics; run stops with the disk status |
| child process (compile, adapter) writes without asking | covered by the job reservation and the watchdog only; see 3.4 |
| work and output on different filesystems | each has its own floor; `/home` floor always enforced |
| ledger file itself cannot be written | treated as floor reached: stop |
| restart | same command; ledger rebuilt from live owners; done jobs re-hashed as today (chunks.py:840-844) |
| stale ledger of another plan | ledger carries the plan digest; mismatch discards reservations, never the stores |

### 3.4 Limits stated honestly
DEDUCED: a hard guarantee is impossible while other programs write to the same disk and child steps do not check
before each write. The mechanism gives: no admission below the floor counting all of our own in-flight work, a check
before each of our own bounded writes, and a stop within one poll period (5 s default, chunks.py:954, 1474).
The guard band must cover poll period x worst write rate of our jobs; the rate is UNMEASURED, so C-2a measures it on
the Fells 2x2 run and sets the band (HYPOTHESIS: under 2 GB).

### 3.5 Acceptance
B1. Unit, fake free-space function: admitted at exactly floor + request; refused at one byte less.
B2. Two and four concurrent claimers against one snapshot: sum of admissions never exceeds free - floor.
B3. Kill a claimer; its reservation is gone at the next reserve; a reused pid with another start time is not honoured.
B4. Free drops under the floor mid-run (fake): newest job released, run exits with the disk status in under two
    poll periods, job table has no `failed` entry from it, rerun with space completes with the same store digests.
B5. Injected ENOSPC in store write and in a tile batch: no partial file remains, ledger unchanged, resume works.
B6. Stitch: refused to start when the reservation does not fit; killed between the two publish renames 10 times:
    after restart exactly one valid site exists (old or new), never none.
B7. With real config values: at 101 GB free on /home no job starts (today one would, chunks.py:1006).

## 4. Item 3: manifest-bound tile identity

### 4.1 What exists (LOCAL-MEASURED, source)
- Every O3I chunk entry carries level, x, y, and the root digest covers type, key and payload digest
  (container.py:12-16). The writer checks keys at build time (objects5.py:79-80).
- The JS worker takes `(bytes, root, facOrigin)` and no key (tile_worker.mjs:62-64, 103); reader.js posts no key
  (reader.js:444). The Rust `begin_layout` takes a level but no x, y (tile.rs:44-60). Reviewer claim CONFIRMED for
  the lines read; I did not rerun the swap replay (reviewer, LOCAL-MEASURED by them).
- The build id hashes object file names + sha256, the pinned JS file list, the material library, views, daylight and
  attribution (build.py:1150-1171; stream.py:494-508). Node bounds, children, origins, frames, `err` and `bake` are
  NOT in it. CONFIRMED. `latest.json` holds only the 16-hex build id (build.py:1226).
- A frame digest exists already: `region_frame(region)[1].digest` (stream.py:268-269).

### 4.2 The ONE mechanism and what it replaces
(a) Generator: new `compiler/web/manifest.py`. `canonical(index)` = deterministic JSON (sorted keys, integers where
    the value is integer, floats as shortest round-trip text) of the index WITHOUT its own digest field, covering:
    schema and format version, area, frame digest + CRS + axes, the level cell sizes and LOD policy (`err`), every
    node (id, lvl, children, bbox, obj root/raw/bytes/sha256, geo and fac origin, frame, bake), the objects block
    (pinned reader files, tables digest), the library digest and the store-plan digest (stale-version link to the
    inputs). `manifest_sha256` = sha256 of those bytes. `build` becomes its first 16 hex (one identity, not two).
    `latest.json` gains `manifest_sha256` and is written last, atomically.
(b) Readers (browser worker, Rust core, R2-8 host): the pointer gives the digest; the fetched index is hashed and
    refused on mismatch; each decode request carries the expected `(lvl, x, y)` and frame digest; the container check
    refuses any chunk whose key differs; a node id must parse to its own key and its level must be legal for its
    parent (L+1, cell nested).
It replaces the partial hash at build.py:1150-1171 and stream.py:494-508 (kept as inputs of the canonical form).
The key check uses bytes that the root already covers, so it needs no format change and no new instruction byte.

### 4.3 Failure cases
| Case | Result required |
|---|---|
| file + root of tile A placed under node B (the reviewer's swap) | index digest mismatch at load; and, with a forged pointer, key mismatch at decode |
| index edited (bbox, child list, origin, frame) with objects intact | manifest digest mismatch |
| stale index from a cache with a newer pointer | mismatch, one reload with cache bypass, then terminal "reload needed" |
| mixed revisions (index of build X, object of build Y for the same key) | root mismatch (exists today) |
| reused tile id after the city frame box changed | frame digest differs; refused |
| replayed worker reply for a cancelled or evicted request | request generation id checked by the reader before activation (exists in part: tile ids, reader.js:444; the generation check is to be confirmed in C-3b) |
| crash while writing index or pointer | atomic writes; pointer last; an index without a pointer is unreachable garbage, removed at next publish |
| two writers publishing at once | one publish lock per site directory |

### 4.4 Acceptance
C1. The reviewer's swap replay (review section 11, third script, last part) fails closed in the JS worker and in the
    Rust core; the intact case still passes.
C2. Mutants, each run and seen refused: one bbox digit, one child moved, one origin by 512 m, one frame element, one
    `err`, one object root, one node removed, level 2 under level 0.
C3. Two builds from the same stores give byte-equal canonical manifests (determinism), on two runs.
C4. Fells build: `build` equals the first 16 hex of the manifest digest; scan.py verifies it.

## 5. Item 4: digest-addressed object URLs

LOCAL-MEASURED (reviewer): two Fells releases hold 33 of 33 identical objects, 4,706,571 B, under different build
paths. LOCAL-MEASURED (source): objects live under `tiles/<area>/<build>/o/` (build.py:1172, 1204-1207; reader.js:455
fetches `base + n.ob.file`), while textures are already content-named at site level (build.py:1058, stream.py:370).
Mechanism: objects are stored once at `objects/<first 2 hex>/<sha256 of the stored bytes>.o3i.br` at site level; the
node keeps `root` (decoded identity) and gains nothing else; the reader resolves object paths from the site root.
The full 64 hex are used (the 32-hex texture names stay as they are; not part of this item).
It replaces build-relative object paths and the "replace the whole output tree" publish (build.py:1242-1244,
stream.py:570-572) by an additive publish: new objects, then index, then pointer; nothing a pinned release names is
removed. Removal is a separate, explicit garbage-collection command that takes the list of pinned manifests.
Note (DEDUCED): tile bytes contain their key (container.py:14-16), so two different tiles never share an object;
sharing is across releases only. That is what the review measured.
Failure cases: partial object (tmp + rename; a name always matches its content, verified at write and by scan);
an existing file under the right name with wrong bytes (verify on reuse, rewrite, report); crash before the pointer
(old release intact); garbage collection racing a publish (same publish lock); 2-hex fan-out with about 20,000 files
gives about 80 files per directory (DEDUCED).
Acceptance: D1 two Fells builds from the same inputs with a changed view list: 0 new object files, 33 reused.
D2 changing one building: only that tile's object and its ancestors' objects are new (count reported). D3 the old
build id still loads completely after the new publish. D4 the stitch resume (A7) reuses object files by name.
Synergy: the tile ledger of item 1 and the object store are the same thing (digest known means tile finished).

## 6. Item 5: editor op projection

LOCAL-MEASURED (source): `chunk_region` deep-copies the region, changes `bbox_mm`, crops rasters, shore cells and OSM
(chunks.py:223-250); an input of kind "ops" is passed through whole. The chunk compile then loads the layer against
the chunk box (ops/merge.py:233-236) and schema.py:574, 605, 609, 616 raise OPS_OUTSIDE_REGION. Replay: finding 0.8.
The city region JSON does not exist yet (baltimore.json:7-8), so no city build has an ops input today.
Today's behaviour with an ops input would be: every chunk that does not contain all ops fails its attempts and the
run ends incomplete. Fail-closed, but after hours of work and without a clear reason.
Mechanism, two steps:
(1) Guard (blocker, S): `city_build` refuses at plan time a region that declares an input of kind "ops", with one
    clear message. Nothing is dropped silently (I-E).
(2) Projection (follower, L, EDIT track): one function `project(doc, chunks) -> {chunk: view}` run once at plan time
    on the immutable approved log. Each op gets exactly one owner chunk (the core holding its anchor, the rule of
    `owner_of`, chunks.py:178-186); chunks whose box + halo intersect the op's support get it as read-only context;
    an op whose support fits no single box + halo forces that chunk group to be planned as one larger job or the
    build refuses naming the op. Area reviews are metadata and are not clipped. The per-job input digest (not the
    whole-plan digest) decides which jobs rerun after an edit; that needs the job table to key jobs by input digest,
    which is a job-table schema change (`o3e.web.jobs@2`).
Failure cases: op on a core edge (half-open ownership as `in_core`, chunks.py:173-175); op deleted or undone (view
digest changes, owner job reruns); duplicate op ids (schema refuses already); op outside the city frame (refused at
plan time once, not per chunk); a rule-level op touching everything (all jobs rerun; stated, not hidden).
Acceptance (2): every op id appears in exactly one owner view; union of applied ops over chunks equals the
single-region application on a fixture small enough to build both ways; parity after reordering chunks, retry of
one job and an undo; a stroke crossing a chunk edge gives the same terrain samples on both sides.

## 7. Seventh prerequisite found here: resume across commits

Problem: finding 0.5. Mechanism (one rule, no new code needed for the first build): the city build runs from a
dedicated clean checkout pinned to one commit, separate from the working tree that the Rust facade track edits.
`REPO` is derived from the module path (geoms.py:32; chunks imports the same root), so a second checkout isolates
HEAD and the file digests. The pinned commit is recorded in the run log. A wanted mid-run code change is then an
explicit decision: either it does not touch store content (then it is applied only to the stitch checkout) or the
affected jobs are reset. HYPOTHESIS: narrowing `CODE_FILES` to the files that affect store content (drop
`static/*.js`, the stitch and the reader JS) is the better long-term fix; it needs a per-file argument and is a
follower. OPEN for the coordinator: a second checkout is a local operation, no push; confirm it is acceptable.
Acceptance: a commit in the main tree, then kill and resume of the Fells 2x2 city-mode run from the pinned checkout:
table accepted, no job redone.

## 8. Item 6: bounded reader retry path

LOCAL-MEASURED (source): a non-abort load error sets `n.state='failed'` (reader.js:566); the selection issues only
`if(!n.state)` (reader.js:874, 908; ring `stamp`, 957; fly preload, 1136); "pending" excludes failed (875, 906),
so the view can be reported complete with a tile missing. Reviewer claim CONFIRMED by source trace.
Mechanism: one classifier at the single catch site: TRANSIENT (fetch rejected, HTTP 408/429/5xx, timeout),
INTEGRITY (root, key, manifest or decode error), UNSUPPORTED (`requires`). TRANSIENT: `n.state=null`, `n.retryAt =
now + backoff(tries)` with jitter, at most 4 tries (0.5, 1, 2, 4 s; ESTIMATE, to tune), issuers skip a node until
`retryAt`; after the last try the node is `failed` but is re-armed when it is wanted again after 30 s. INTEGRITY: one
refetch with cache bypass (a stale or damaged cache entry), then terminal for the session. UNSUPPORTED: terminal at
start, as today (reader.js:1230). The parent stays shown while a child is not ready (visit5, reader.js:886-891,
unchanged). The status distinguishes complete from degraded; `viewCompleteMs` is not set while a wanted node is
retrying or failed (a separate `viewDegradedMs` is). It replaces the terminal assignment at 566 and the two
`!=='failed'` tests. The native host (R2-8) needs the same three classes in its own I/O; listed as a requirement there.
Failure cases: retry storm on a dead server (bounded tries, backoff, the in-flight caps of reader.js:874 and 908 unchanged);
a cancelled load must not count as a try (566 first branch); a retry arriving after eviction (generation check);
two requests for one node (state machine allows one in flight).
Acceptance: F1 fault injection: one 503 then success: tile shown without reload, `S.errors` empty, retries = 1.
F2 persistent wrong root: never activated, exactly 2 fetches, status degraded. F3 server down 10 s then up: all
wanted tiles recover; request count bounded by tries x nodes. F4 fly suite unchanged (0 late frames at the three
speeds) with no faults injected. F5 `viewCompleteMs` stays null in F2.

## 9. Blockers or followers

| # | Item | Before the chunk build starts | Before the city stitch | Before hosting |
|---|---|---|---|---|
| C-2a | byte budget in the scheduler | BLOCKER (owner rule) | - | - |
| C-0 | ops guard + pinned checkout rule (sections 6(1), 7) | BLOCKER | - | - |
| C-1a/b | one writer, multi-chunk fixture | BLOCKER in practice: the fixture proves the store schema carries all that format 2 needs; a store change later means rebuilding every chunk | BLOCKER | - |
| C-1c | framed facades in format 2 | no | BLOCKER | - |
| C-2b | stitch guard, resume, publish keeping the old site | no | BLOCKER | - |
| C-3a | manifest digest in the generator | no | BLOCKER (the index is written once) | - |
| C-3b | key + digest checks in the readers | no | no | BLOCKER (also R2-8) |
| C-4a | digest-named object store | no | recommended (it is the stitch resume key); else follower | BLOCKER |
| C-4b | reader resolves the store | no | with C-4a | BLOCKER |
| C-5b | ops projection | no | no | before edits reach a city build |
| C-6 | reader retry | no | no | BLOCKER for hosting; whether it is part of "reader ready" (O1) is an owner question |

DEDUCED: strictly, only C-2a and C-0 guard the long phase; I still list C-1a/b as blockers because of the store
risk above. Known store risk not resolved here: R2-6e adds per-feature ownership (FEAT); if FEAT needs data that the
stores do not hold for geometry classes, stores built before it are incomplete. OPEN for the coordinator.

## 10. Slices, sizes, dependencies, files

| Slice | Content | Size | Depends on | Files (all outside native/o3e-reader) |
|---|---|---|---|---|
| C-0 | ops guard in city_build; pinned-checkout rule written into the city run instructions; test | S | - | compiler/web/city/__init__.py, compiler/tests/test_city1.py |
| C-2a | diskbudget.py, scheduler wiring, stop status, B1-B5, B7 | M | - | new compiler/web/diskbudget.py, chunks.py (run_jobs, build_run), city/baltimore.json, new test file |
| C-1a | tilewriter.py extracted; Fells path calls it; A1 | M | - | new compiler/web/tilewriter.py, geoms.py, objects5.py (merge body only, not SITE_JS), build.py:1095-1149 |
| C-1b | stitch writes format 2 through tilewriter; shared index-node function; tile ledger; A2-A7 | L | C-1a | stream.py, build.py (node function), new fixture + test file |
| C-1c | framed facades accepted in format 2; scan rule; fixture with a rotated chunk | S-M | C-1b; reader side after R2-6d | scan.py, tilewriter.py; reader/core part goes to the reader owner |
| C-2b | stitch reservation, publish keeping the old site, B6 | S-M | C-2a, C-1b | stream.py, diskbudget.py |
| C-3a | manifest.py, canonical form, pointer, scan check, C2-C4 | M | C-1b (one index builder) | new compiler/web/manifest.py, build.py, stream.py, scan.py |
| C-4a | object store layout, additive publish, gc command, D1-D4 | M | C-1b, C-3a | tilewriter.py, stream.py, build.py, scan.py |
| C-3b + C-4b + C-6 | reader slice: expected key, manifest check, store paths, retry; C1, F1-F5 | M + S + M | R2-6d landed (reader.js, tile_worker.mjs, core glue are in use by track P); C-3a, C-4a | compiler/web/static/reader.js, compiler/instr/js/tile_worker.mjs, core glue; Rust key check goes to the R2-8 owner |
| C-5b | ops projection, jobs@2 | L | EDIT track decision | compiler/ops/, chunks.py |

Total before the stitch: about 6-8 working days of one implementer (ESTIMATE: S 0.5, M 1, L 2-3, plus reviews).

## 11. Proposed order, in parallel with the Rust facade track

File rule: track P owns native/o3e-reader, compiler/instr/js/* and reader.js until R2-6d and R2-6e land; R2-9 will
edit objects5.SITE_JS and the site file list. The city slices stay in compiler/web Python until then.
1. Now, alongside R2-6d: C-0 and C-2a (disjoint from everything in track P), then C-1a (touches geoms.py,
   objects5.py merge body, build.py:1095-1149; tell the R2-9 owner that `merge` moves).
2. Alongside R2-6e and R2-7-0: C-1b, then C-2b and C-3a.
3. After R2-6d has landed: C-1c reader part and the reader slice (C-3b, C-4b, C-6) as ONE reader.js owner at a time,
   queued with R2-7 (which also edits reader.js) by the coordinator; the Rust key check is folded into R2-8.
4. C-4a after C-3a; C-5b when the editor track needs it.
Model families (AGENTS.md routing): implementer and reviewer from different families per slice; C-2a and C-3a want an
adversarial reviewer (races, canonical form).
Stop rule: a second repair round on C-1b or C-2a triggers the AGENTS.md root-cause reassessment.

## 12. Adversarial self-review

- I did not run any build, test or browser. Every "CONFIRMED" is a source read, except findings 0.7 and 0.8.
- The 2 GB memory limit, the 1.5 reservation factor, the guard band and the retry timings are ESTIMATE or
  HYPOTHESIS and are marked so; each has a slice that measures it.
- Item 2 cannot give a hard guarantee (3.4). If the owner wants one, the only mechanism is a dedicated filesystem
  or a quota for the build; that is an owner question, not designed here.
- Choice (b) for frames pushes work to every host. If R2-6d's core cannot apply a per-tile rigid frame cheaply, the
  fallback is layout 0 for framed tiles or option (a); undecided until the fixture runs.
- The manifest digest makes `build` change meaning (first 16 hex of the manifest digest). Every pinned build id in
  tests and in the BeamNG kit moves once. That is a one-time cost to announce, as with earlier id moves.
- Sixteen hex of build id is 64 bits; collisions are not a practical risk at this scale (DEDUCED), and the full
  digest is in the pointer.
- I did not verify the Rust core's handling of chunk keys beyond tile.rs:40-110, nor reader.js outside the lines
  cited; the reader slice must re-read both after R2-6d.
- Not designed here: collision payload, datum, hosting split of domains, texture streaming, index paging at city
  scale (one index for about 20,000 nodes is unmeasured in the reader; R2-56_PLAN section 7 item 8).

## 13. Open owner questions

1. Is the floor 100 GB decimal (100,000,000,000 B) or 100 GiB (107,374,182,400 B)? Proposed default: the larger.
2. Does the 250 GB data-root cap of 2026-12-09 still apply to the city build (stores + site ESTIMATE about 28 GB,
   upper bound about 87 GB, city1/DESIGN_NOTES.md:182-183)?
3. Is the reader retry path (item 6) part of "reader ready" under O1, or a hosting-time item?
4. May the chunk build phase start once C-0, C-2a and C-1a/b pass, before the stitch-side slices, or only when all
   stitch blockers are also done?
