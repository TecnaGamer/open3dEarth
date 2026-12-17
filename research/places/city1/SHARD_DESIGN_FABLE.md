# CITY-5-F: splitting the Baltimore chunk compile across the owner's machines (independent design + critique)

TASK: CITY-5-F | role: independent designer/critic | model: Fable 5.2 | 2026-12-17, about 6:45 PM EST | design note only.
No code changed, nothing run except read-only source reading, one `df`/`uptime`, one version print of the build
environment and one read of an existing Fells chunk store. No remote machine was contacted. Sections 1-8 were written
WITHOUT reading the parallel Codex design (handoffs/CITY-5-design.md); section 9 compares the two afterwards.

Labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION.
"LOCAL-MEASURED (source)" = I read the cited lines today in the working tree (CITY-4 is editing chunks.py, coverage.py and
city_register.py, so line numbers may move). "PUBLISHED (memory)" = public documentation I know but did NOT re-fetch in
this session (no network); treat it as a pointer to verify, not as a checked citation.
"Owner note" = facts about the other machines given by the owner earlier; none was re-measured here.
Names: "the primary" = this PC; "the second Linux PC"; "the Mac"; "the Windows PC". "Helper" = any machine but the primary.

## 0. Short answer

1. DEDUCED. Sharding is safe to design because every cross-chunk decision is already geometric and plan-bound: a building
   belongs to the core that holds its representative point, and every chunk job computes that from the FULL chunk list
   (chunks.py:187-199, 498, 583, 1289-1309). Which machine runs a job does not enter the rule. What sharding adds is
   (i) the plan, code, inputs and environment must be provably the same on every machine, and (ii) stores made
   elsewhere must enter the primary's job table through one verified door.
2. Recommended ONE mechanism (section 2): **one registered plan and one authoritative job table on the primary; a helper
   runs the unchanged scheduler on a named subset of rows of the same plan; a single `import` step on the primary is the
   only way a helper's store becomes "done"**. No shared network work directory, no shared job table.
3. LOCAL-MEASURED (source) + DEDUCED. Byte-for-byte equality between machines is NOT something the present code can
   promise; section 3 lists eleven concrete places where it can break, eight of them present in the code path. On the
   second Linux PC it is plausible but unproven; on the Mac (arm64) I expect it to fail (HYPOTHESIS); macOS and
   Windows cannot run the scheduler at all without a Linux layer (LOCAL-MEASURED (source), 3.12).
4. ESTIMATE (section 6). One machine 15-17 h; two machines about 8-10.5 h; a third machine saves about 1 h more.
   The safe version of this feature costs more agent time than the 6-8 h it saves on this one city, so its real value
   is the next, larger build (Maryland). The owner should choose with that in view (section 8, Q1).
5. One thing must be decided BEFORE the city build starts even if helpers join later: the shard-aware code has to be in
   the pinned run commit, because the version lock refuses a job table after any change to compiler/web/*.py
   (chunks.py:1176-1187, 1523-1526; R2-CITY_PREREQ_NOTE finding 5).

## 1. Root invariants (a)

I1 **One plan.** Every machine builds from the same registered region pin, coverage plan (active, void, outside_city,
   water_only), chunk list in the same order, flags, halo and code. Proof = equal digest, not equal file names.
   Today's proof object is the job-table `plan` digest (chunks.py:1519-1529). It is not portable yet (3.9).
I2 **Exactly-once ownership of content.** Each building, ground triangle, tree and facade object appears in exactly one
   accepted store. This rests on: the same full `chunks` + `outside_city` lists in every job (I1); the half-open core
   test (chunks.py:182-184); and the SAME representative point for one building in every chunk that sees it in its
   halo, which in turn needs the building's quantised geometry to be the same bits in both compiles. On one machine
   that is LOCAL-MEASURED on Fells only (DESIGN_NOTES 9.3: 1,179 = 289 + 218 + 230 + 442). Across machines it is the
   determinism question of section 3. A point that moves across a core edge gives a building owned twice or by nobody.
I3 **Exactly-once ownership of jobs.** One chunk name has at most one accepted store, pinned by sha256 in the
   primary's table. A second store for the same name is accepted only if its sha256 is equal; otherwise the run stops.
I4 **Same inputs.** Every input file (DEM mosaic, lidar surface mosaic, OSM, shore observations, material libraries,
   denylist, density, terms registry) has the same sha256 on every machine, and every per-chunk crop / OSM extract /
   shore re-index has the sha256 the primary planned.
I5 **Same code and environment.** Same commit, empty overlay, same interpreter and library binaries, same pinned
   CPU-dispatch and thread settings, same node. Recorded as an environment fingerprint; a mismatch is a refusal.
I6 **Deterministic store bytes.** The same chunk gives the same `.o3cs` bytes on every accepted machine. This is what
   keeps CITY-1 invariant 4 (exact resume, same build id) true once more than one machine exists.
I7 **Resume and merge safety.** Killing any scheduler, any copy, or the import at any point and repeating the same
   command converges to the same table and the same site. No transition is taken on the word of another machine
   without re-hashing the bytes locally.
I8 **No silent holes.** The stitch already requires every active name to be done with the recorded sha256 in plan order
   (stream.py:248-273) and coverage.stitch_names requires run.json rows == plan active rows (coverage.py:294-306).
   Sharding must not add any path that marks a row done without a store, and must add a check for ownership holes at
   seams (I2), which nothing checks today at city scale.
I9 **Per-machine floors.** Each machine enforces its own RAM admission (per-job budget + reserve), its own disk floor
   and its own load rule. Resource policy stays out of geometry and out of the plan digest (city/__init__.py:340).
I10 **Flags-off identity.** Without the shard option every existing command gives unchanged bytes.

## 2. The ONE authoritative mechanism (b)

### 2.1 Rule
- **Authority for "done": the primary's `<work>/jobs.json`.** Its only writers stay `JobTable` methods under the table
  flock. A new method `adopt` is the single cross-machine transition (pending -> done for a store produced elsewhere).
- **Authority for "who builds what": `<work>/shards.json`** (schema o3e.city.shards@1), written once per revision on the
  primary by a new `city-shard-plan` command: `{run: <portable run identity>, revision, parent, shards: {A: [names in
  claim order], B: [...]}}`. Labels are letters, never host names. Every active name is in exactly one list (checked).
- **A scheduler claims only names of its own shard** (`claim(token, only=...)`), in that list's order. Rows of other
  shards stay pending in its local table. "My shard is finished" is a distinct, successful exit that does NOT write
  run.json; run.json is still written only when all rows are done (chunks.py:1692-1700 unchanged for the full set).
- **A helper ends (or checkpoints) by writing `<work>/shard-<label>.receipt.json`** (o3e.city.shard_receipt@1): run
  identity, plan digest, shards.json digest, environment fingerprint, and per done chunk {sha256, bytes, result}; plus
  the list {texture file name: bytes} of its texture cache. Atomic write. The receipt is a claim, not evidence.
- **`city-import` on the primary** (holding the work run-lock, so never beside a live primary scheduler) for each
  receipt row: checks run identity, shard membership and revision; re-hashes the store file it received; opens it
  (footer, every section sha256, `meta.chunk == name`); compares the material definitions and the mandatory attribution
  with those already in the table's done stores (early version of the stitch refusals, stream.py:393-407); copies
  missing texture files and verifies each name equals the sha256 of its content; checks the disk budget; copies the
  store with tmp + fsync + rename; then `adopt` records state done, the PRIMARY's output path, sha256 and result.
  Idempotent: an already-done row with the same sha256 is a no-op; with another sha256 it is a CONFLICT (stop, keep
  both files for the diff tool, no choice is made by the tool).
- After the last import the ordinary `city-build` command is repeated on the primary: `recover()` re-hashes every done
  store (chunks.py:920-934), nothing is pending, run.json is written, then `city-stitch` runs unchanged.
- **Stealing, deterministic and bounded.** When the primary's own list is finished, it imports what the helper has, and
  a new shards revision may move only rows that are still pending in the primary table and not yet in any receipt, from
  the END of the helper's list to the primary. The helper reads the new revision at its next claim. A row built twice
  because of a race is harmless (I3) and is a free determinism sample.

### 2.2 What it replaces
- It replaces nothing on the single-machine path (I10).
- It replaces three tempting designs, which I recommend rejecting:
  1. *A shared work directory / shared jobs.json over a network file system.* LOCAL-MEASURED (source): the table uses
     `fcntl.flock` (chunks.py:849-862), whose behaviour over network file systems is not something this code tests;
     `owner_alive` treats an owner on another host as alive forever (chunks.py:806-814), so a helper that dies leaves
     its rows "building" with no recovery; the disk budget identifies ONE local filesystem (diskbudget.py:52-80); the
     orphan killer reads the local /proc (chunks.py:678-721). Every safety property of CITY-1 section 6 is per host.
  2. *Copying `.o3cs` files and editing jobs.json by hand.* A copied table carries the other machine's absolute
     `output` paths (chunks.py:964); `recover()` would find them missing and silently reset those rows to pending
     (chunks.py:927-931): hours of work rebuilt without an error.
  3. *A central queue where the primary runs each chunk on a helper over SSH.* It keeps one table (good) and balances
     load by itself (good), but it puts new remote process-lifecycle code into the most delicate part (run_cmd, session
     kill, pidfiles, admission by remote memory/disk/load) and makes a 10-hour run depend on a live connection. Worth
     reconsidering for Maryland; not for the first sharded run.

### 2.3 Owners, readers, writers
| Item | Writer (ONE) | Readers |
|---|---|---|
| registered region, coverage.json, registry (run commit) | tools/city_register.py on the primary (CITY-3/4), copied read-only | every scheduler via coverage.registered(building=True) |
| portable run identity | computed, never stored alone; embedded in shards.json and receipts | scheduler start, import |
| shards.json (revisions) | `city-shard-plan` on the primary | every scheduler (claim filter), import |
| primary jobs.json | JobTable on the primary (claim/done/fail/adopt) | scheduler, import, stitch |
| helper jobs.json | JobTable on that helper | that helper only; never copied |
| chunk store `<name>.o3cs` | the chunk job on the machine that claimed it | import (re-hash), stitch |
| shard receipt | helper scheduler at exit/checkpoint | import |
| texture cache `<work>/texcache` | chunk jobs (content-addressed), import adds missing files | stitch |
| inputs_plan.json + `<work>/osm/` pre-cuts | primary (first start); copied read-only to helpers | every chunk job (`cr2 != cr`, chunks.py:1564-1567) |
| environment fingerprint | fingerprint tool on each machine | scheduler start, receipt, import |
| machine policy (workers, memory, disk floor, hold files) | a per-machine file outside the plan | that machine's scheduler |

### 2.4 Two bindings that already exist and should be used
- LOCAL-MEASURED (source). `coverage._registered(building=True)` re-hashes every region input against region.json,
  checks the evidence files, the registry against HEAD and regenerates the grid (coverage.py:227-284); the region pin
  is written into every active row and so into the plan digest (coverage.py:281-283). A helper that runs the same
  entry point proves I4 for the parent inputs with no new code.
- LOCAL-MEASURED (source). Each lazy job re-makes its crops, OSM extract and shore cells and refuses when the result
  differs from the planned chunk region, which carries their sha256 (chunks.py:1564-1567). But the planned values are
  computed per machine and are NOT in the plan digest (chunks.py:1519-1526). DEDUCED: shipping the primary's
  inputs_plan.json (and the pre-cuts) to the helper turns that check into a cross-machine proof of I4 for every
  per-chunk input, and saves the helper the up-front cut of 693 chunks. Its cache key contains the work path relative
  to the data root and the sha256 of chunks.py (chunks.py:1497-1501), so the helper must use the same relative path.

## 3. Where byte-for-byte determinism can break (c)

Environment of the primary today (LOCAL-MEASURED): CPython 3.14.10 from the distribution (the build venv points at the
system interpreter, so it is not relocatable), numpy 2.5.5 (SIMD baseline X86_V2, dispatch found X86_V3, no AVX-512),
shapely 2.2.0 / GEOS 3.14.1, pyproj 3.8.0 / PROJ 9.8.1, rasterio 1.5.2 / GDAL 3.12.2, libzstd 1.5.7 behind
`compression.zstd`, node v22.23.5, glibc 2.44, 16 hardware threads, 62 GB RAM.

| # | Source | In the code? | Risk on the second Linux PC | Mitigation |
|---|---|---|---|---|
| 3.1 | numpy runtime SIMD dispatch: transcendental ufuncs take different code per CPU | PRESENT: sin/cos/exp/log/arctan2/hypot calls in about 25 modules of the compile and adapter path (LOCAL-MEASURED, grep counts: road.py 30, lidar_shapes.py 27, facade.py 24, buildings_detail.py 22, kerb_osm.py 21, coordinates.py 12, ...) | HIGH if that CPU offers AVX-512 (unknown), LOW if it is the same generation as the primary. HYPOTHESIS | pin with NPY_DISABLE_CPU_FEATURES to the common set on every machine (PUBLISHED (memory): numpy CPU-dispatch docs); record `found` features in the fingerprint |
| 3.2 | libm through `math.*` and numpy scalar fallbacks: glibc version differs between distributions | PRESENT (same modules) | MEDIUM. HYPOTHESIS: a few functions differ in the last bit between glibc versions | same interpreter + libc is only achievable with one relocatable environment or a container (Q3); otherwise only the gate can tell |
| 3.3 | BLAS kernel chosen by CPU model and thread count: `pos @ M.T + t` and `nrm @ M.T` in convert (chunks.py:486-487, 527-528), `np.linalg.inv` | PRESENT. Also: convert runs IN the scheduler process (chunks.py:1610), which does not get the OMP/OPENBLAS thread pins of HEAVY (chunks.py:39-40) | MEDIUM-LOW. HYPOTHESIS: a 3-term dot per element should not depend on threads, but FMA use depends on the kernel | set OPENBLAS_NUM_THREADS/OMP_NUM_THREADS for the scheduler too; pin the OpenBLAS core type on x86 (PUBLISHED (memory): OPENBLAS_CORETYPE) |
| 3.4 | GEOS / PROJ / GDAL builds | PRESENT, and already bound: the release manifest records numpy, shapely, GEOS, pyproj, PROJ, rasterio, GDAL versions (pipeline_real.py:70-91), its digest is in the attribution stored in the store meta (attribution.py:872). DEDUCED: two machines with different library versions can never give equal stores, by construction | LOW with the same wheels (they bundle the native libraries); CERTAIN failure with different versions | install the identical wheel set from one hash-pinned list; fingerprint the site-packages tree digest |
| 3.5 | libzstd version behind `compression.zstd` (store.py:29-37, level 10; chunks.py:1239) | PRESENT. PUBLISHED (memory): the zstd format is stable, compressor output is not guaranteed equal across library versions | MEDIUM: the helper's Python build may link another libzstd. Store sha256 feeds store_plan_sha256 and so the build id (stream.py:273, manifest.py:68-75) | fingerprint `zstd_version`; refuse a mismatch; the diff tool compares decoded sections so that a pure compressor difference is identified as such |
| 3.6 | pickle bytes of a section (store.py:93-94): memo layout depends on object sharing, which can differ between interpreter versions | PRESENT | LOW with the identical CPython version; HYPOTHESIS | require the exact interpreter version; gate |
| 3.7 | textures: PNG/JPEG encoders and LANCZOS resize via Pillow (build.py:773-774, 820; ortho.py:318; facade_tex.py:405-407); files are content-addressed and the hash enters the material definition (chunks.py:549-569) | PRESENT. A one-byte texture difference makes "one material name, two definitions" and the stitch refuses (stream.py:393-396): fail closed, but only at the very end | LOW with the same Pillow wheel | import compares material definitions per store on arrival (2.1), so the failure is hours earlier |
| 3.8 | node: the facade emitter and checks run under `node` from PATH (facades.py:54, facade_file.py:176-179) | PRESENT. Owner note: the second Linux PC has no node | BLOCKER until a node of the same version exists there; then LOW (PUBLISHED (memory): V8 implements Math functions in software) | same node build in a project folder; version in the fingerprint; absolute node path instead of PATH |
| 3.9 | absolute paths in identities: the adapter flags hold `str(data_root / ...)` (chunks.py:1835-1838) and enter the plan digest (chunks.py:1519, 1526); job rows store absolute output paths (chunks.py:964); run.json stores the region path (chunks.py:1695) | PRESENT. LOCAL-MEASURED today on one Fells 3x3 store: the stored attribution, materials, adapter materials, daylight and extra hold no home-directory path. NOT checked: whether build_report.json (its sha256 is in the store meta) holds the flag paths. HYPOTHESIS: it may | none if the data root and work path are the same absolute paths on the helper; certain digest mismatch otherwise (Mac, Windows) | portable run identity = the plan with data-root-relative flags; perturbation test P4 (3.14) answers the build_report question on one machine |
| 3.10 | set / dict / directory order | The lines I read sort before use (chunks.py:516, 523, 541, 550, 1586; stream.py:74, 93, 123-126, 417-418). `-I` ignores PYTHONHASHSEED, so hash order is random per process and the byte-identical resumes of DESIGN_NOTES 9.4 are LOCAL-MEASURED evidence of order-independence on Fells content. Directory listing order differs between file systems; the compiler and adapter were NOT audited for unsorted listings (HYPOTHESIS: some may exist) | LOW-MEDIUM | grep audit as a slice; perturbation test P5 on another file system |
| 3.11 | locale, time zone, timestamps | I found no clock value in the store path: `t` and timing live in jobs.json/run.json only (chunks.py:948, 965, 1638). The stored attribution holds four ISO date-times (LOCAL-MEASURED); DEDUCED they are source acquisition dates from sidecars, not build times (not traced). Node-side locale use not audited | LOW | LC_ALL=C.UTF-8 and TZ=UTC everywhere; P6 |
| 3.12 | operating system | The scheduler needs /proc, `fcntl.flock`, `os.wait4`, sessions, and the `flock`, `nice`, `timeout`, `prlimit` programs (chunks.py:39-40, 678-695, 770-794, 996-1000); the disk budget returns no pool id off Linux (diskbudget.py:61-62) | n/a | Mac and Windows need a Linux layer (VM, WSL2): a system install, see Q5 |
| 3.13 | arm64 float paths (the Mac) | all of 3.1-3.4 with other wheels and another libm. PUBLISHED (memory): C compilers on arm64 commonly contract a*b+c into fused multiply-add by default, x86-64 baseline builds cannot | HYPOTHESIS: byte equality with x86 fails | do not plan on the Mac as a producer |

Other observations (LOCAL-MEASURED (source)): `timeout 5400` per heavy step and `prlimit --as=8 GB` (chunks.py:39-40)
are sized for the primary; a slower or busier helper turns slowness into counted failures (max_attempts 2). The heavy
lock files live in /tmp and are per host (chunks.py:1558), which is correct for sharding. The Rust gate library is off
by default (native_bridge.py:10), so it is not a determinism input unless someone enables it.

### 3.14 Determinism gate (concrete)
G0 **Fingerprint** (new read-only tool, about 1 s): interpreter version and build string, digest of the site-packages
   tree, numpy `found` SIMD list and the pin in force, GEOS/PROJ/GDAL versions and PROJ data digest, Pillow feature
   versions, libzstd version, node version and binary sha256, libc version, CPU flags, thread pins, locale, time zone,
   file-system type of the work directory, commit, overlay (must be empty). Canonical JSON + digest.
G1 **Micro tripwire** (same tool): sha256 of fixed-input results of sin/cos/exp/log/arctan2/hypot (numpy and math), a
   float64 `N x 3 @ 3 x 3`, a shapely buffer/union/triangulation/representative_point set, one pyproj transform of
   the city CRS, one Pillow resize + PNG encode, one zstd-10 compress, one pickle. Equal digests are necessary, not
   sufficient. The scheduler refuses to start in shard mode when G0 or G1 differs from the values in shards.json.
G2 **Perturbation tests on the primary alone** (fail-first proof that the gate can see a difference, and the cheapest
   way to learn which sources matter; one Fells chunk each, a few CPU-minutes): P1 NPY_DISABLE_CPU_FEATURES down to
   the baseline; P2 another OpenBLAS core type; P3 scheduler BLAS threads 1 / 2 / 16; P4 another absolute data root and
   work path (symlink-free copy); P5 work directory on another file system; P6 another locale and time zone; P7 a
   second interpreter build if one exists. Expected: stores byte-identical in every case; each case that differs is a
   named source to pin or fix BEFORE a helper is involved.
G3 **Canary chunks**: 6 chunks chosen from the plan before the run and listed in shards.json: the densest 256 m core,
   one 1024 m sparse core, one harbour chunk with shore cells and piers, one chunk at the city boundary with an
   outside_city neighbour, and one pair of neighbours across a core edge. The primary builds them as part of its own
   shard; each helper builds them first. Pass = identical sha256 of all 6 store files and identical texture file sets.
   A failure stops that helper before it spends hours; the diff tool (decoded sections: which section, max absolute
   difference, meta JSON diff) names the cause.
G4 **Seam ledger** (I2, I8; useful on one machine too): each job writes a small sidecar listing owned buildings
   {stable key: geometry hash} (already in `recs`, chunks.py:571-584) and seen-but-not-owned halo buildings {stable
   key: geometry hash, owner name it computed}. Import/stitch pre-pass: no stable key owned by two stores; every
   seen-not-owned key is owned by exactly the named store; where both sides hold a geometry hash, count the
   differences. The duplicate half needs no new data (a read-only pass over `recs` of all stores). Whether halo
   geometry hashes agree across chunks on ONE machine is not measured (HYPOTHESIS: mostly); measure that baseline first
   so that the cross-machine reading means something.
G5 **End audit**: about 3 % of the helper-built chunks, picked by a seed fixed in shards.json, are rebuilt on the
   primary after its shard (about 10 chunks, under 1 core-hour, ESTIMATE). Any sha256 difference = CONFLICT.
Acceptance for a helper: G0-G3 pass before its first productive chunk; G4 and G5 pass before the stitch.

## 4. Failure cases and recovery (d)

| Case | Handling |
|---|---|
| helper crashes, is switched off or loses its disk | nothing on the primary depends on it; rows not adopted stay pending; a new shards revision returns them to the primary. No hole is possible: the stitch needs all 693 rows done with sha256 |
| network down during the run | no effect: no shared state while building; copies happen at checkpoints |
| truncated or corrupted copy | receipt sha256, end magic, per-section sha256 (store.py:141-176); import re-hashes locally and refuses |
| receipt from another plan, commit, shard revision or environment | refused on run identity / fingerprint; nothing is copied |
| same name, two different stores (race after stealing, or a determinism break) | CONFLICT: import stops and keeps both; no automatic choice. Root-cause with the diff tool. This is the signal that I6 is false |
| same name, two equal stores | no-op |
| import killed half-way | stores arrive by tmp + rename; `adopt` is per row under the table flock; repeating the import skips equal rows |
| primary scheduler running during import | impossible: both need the work run-lock. Procedure: soft HOLD, wait for running jobs, SIGTERM (clean stop is LOCAL-MEASURED, DESIGN_NOTES 9.4), import, resume |
| helper store imported without its textures | import requires every texture named by the store's material definitions to be present and hash-equal to its name |
| a commit lands on the primary during the run | already a refusal on resume (version lock). With helpers it is worse, because two checkouts must match: every machine runs from a dedicated clean checkout of the run commit; overlay must be empty in shard mode (today's working tree has 21 modified tracked files, so `dirty_overlay()` would differ between machines) |
| helper jobs.json copied to the primary by mistake | import never reads a helper table; the receipt is the interface |
| the primary's code or config differs only in resource policy | allowed: policy is outside the digest; geometry is inside |
| slow helper hits `timeout 5400` or the 8 GB address-space limit | counted failure, then failed after 2 attempts; the row returns to the primary by revision. Do not raise limits per machine silently: they are part of what "the same step" means for memory failures |
| helper disk below its floor | its own disk admission stops it cleanly (DiskStop), resumable; rows can be moved by revision |
| building owned twice or by nobody at a seam between machines | G4 at import and before stitch; facade objects already refuse "two chunks give an object for one tile" (DESIGN_NOTES 5) |
| reused chunk names | names are grid coordinates of the registered plan; the digest binds them |
| stale store from an earlier run in the helper's work directory | helper `recover()` re-hashes against ITS table; a table of another plan is refused at init (chunks.py:880-881) |
| clocks differ between machines | times are informational only |
| private inputs on a helper (denylist) | needed by every facade-truth job (chunks.py:1542-1545): owner decision Q4; without it a helper cannot build |

Second-round rule (AGENTS.md): if the gate fails on the second Linux PC and one environment repair does not fix it,
stop repairing and take the fallback in Q2 instead of patching sources one by one.

## 5. What to ship first, and machine order (e)

Slices, each small, reviewed by another model family, fail-first where code exists:
- S0 (no code, needs the coordinator's go-ahead for read-only remote commands): inventory of the second Linux PC: CPU
  model and flags, distribution and libc, free space and file system under its data root, whether an interpreter of
  the same version and node can be placed in a project folder, its usual load. Decides 3.1, 3.2, 3.8, I9.
- S1: fingerprint + micro tripwire tool (G0, G1) and the store diff tool. Read-only, outside compiler/web.
- S2: perturbation tests G2 on the primary with one Fells chunk. This is the most informative day of the whole work
  and needs no second machine. Any failing case is fixed or pinned before going on.
- S3: portable run identity; `claim(only=...)`; shard-finished exit; receipt; machine policy file. Tests: flags-off
  identity (existing suites unchanged), fake-worker scheduler tests, a table of another shards revision refused.
- S4: `adopt` + `city-import` with fail-first fixtures: wrong run, wrong shard, truncated store, wrong sha256,
  conflicting duplicate, missing texture, two material definitions, stale revision, kill in the middle.
- S5: seam ledger G4 (duplicate half first: no store change).
- S6: rehearsal = Fells 3x3 with the city flags split 5 + 4 between the primary and the second Linux PC, imported and
  stitched. Acceptance: site byte-identical (diff -r) to the same commit's single-machine site, and a deliberately
  wrong helper (one pin changed) is refused by G1 or G3.
- S7: the city run with canaries, G4 and G5.
S3 + S4 must be in the run commit before the city build starts if a helper is ever to join that run (section 0.5);
S1, S2, S5 do not touch the version-locked files if placed under tools/.

Machine order: (1) the primary alone remains the reference. (2) The second Linux PC first and only after G0-G3.
(3) The Windows PC only through a Linux layer and only if the owner wants the last hour; as an x86-64 machine with the
same wheels it is the more likely of the two small machines to pass the byte gate (HYPOTHESIS). (4) The Mac last, and
I do not expect it to pass (3.13); its better use is unrelated work that does not need byte equality.

## 6. Wall-time estimate (f)

Inputs: 52 core-hours for the 693 active chunks and 15-17 h on the primary with 4 workers (given by the dispatch;
consistent with the plan formula core_hours / (workers x 0.85), city/__init__.py:270). The rates are an uncontended
Fells fit while both PCs are shared with other work, so every figure below is an ESTIMATE that leans optimistic.

Assumptions: second Linux PC per-core speed 0.7-1.0 of the primary (unknown CPU: SPECULATION for the range);
4 workers there by default, 6 if the owner allows it and its load is low (16 threads / 2 threads per job = 8 is the
ceiling; memory allows it: 6 x 4.5 GB + 6 GB reserve = 33 GB of 59 GB); gate, input copy (about 3.5 GB of inputs and
materials plus the environment) and imports add 0.7-1.2 h; static split leaves a tail imbalance of about 5-10 %,
reduced by stealing; the stitch afterwards is unchanged and not counted.

| Machines | Throughput (core-h per h) | Chunk wall time | With overheads |
|---|---|---|---|
| 1: primary, 4 workers | 3.4 | 15.3 h | 15-17 h |
| 2: + second Linux PC, 4 workers, speed 0.7-1.0 | 5.8-6.8 | 7.6-9.0 h | **8.5-10.5 h** |
| 2: + second Linux PC, 6 workers, speed 0.7-1.0 | 6.6-8.0 (SMT efficiency 0.9 assumed) | 6.5-7.9 h | **7.5-9.5 h** |
| 3: + the Windows PC under a Linux layer, 1-2 workers (RAM and layer overhead; SPECULATION) | +0.6-1.3 | about 1 h less | **6.5-9 h**, after a setup that costs more than it saves |
| 3: + the Mac, 1-2 workers in 16 GB | +0.8-1.6 if it passed the gate | about 1 h less | not recommended (3.13) |

Cost side (ESTIMATE): S1-S6 with reviews is 1.5-3 days of agent work plus the owner's answers. For this one city the
saving is 6-8 h of wall time.

## 7. Adversarial critique of this design
1. **Canaries prove six chunks, not 693.** A rare path (a bridge deck, a tie resolved by GEOS tree order, an unsorted
   directory listing) can differ only in chunks nobody built twice. G4 catches the dangerous consequence (double or
   missing ownership) and the material check catches texture drift; what can still slip through is a structurally
   valid site whose bytes depend on which machine built which chunk. The site stays self-consistent (store hashes are
   in the manifest), but CITY-1 invariant 4 would then be false without anyone knowing. G5 lowers the chance; only
   building everything twice removes it. The owner should know this residual exists (Q2).
2. **The fingerprint cannot make two environments equal, it only notices that they are not.** If the second Linux PC
   cannot run the same interpreter binary and libc, the honest prior is that strict equality may fail (SPECULATION:
   I would not put it above 60-75 % even with identical wheels) and that the first repair attempt may not be the last.
3. **Static shards waste the faster machine at the end**; stealing by revision is manual-ish in the first version.
4. **Two job tables exist** (primary and helper). I argue the helper's is private working state and the receipt is the
   interface, but a reviewer may call this two authorities. The test that settles it: nothing on the primary ever
   opens a helper's jobs.json.
5. **Import only while the primary scheduler is stopped** costs a stop/resume cycle (minutes: `recover()` re-hashes
   20-30 GB of stores; ESTIMATE 1-3 min) and loses nothing if the stop waits for running jobs. Adoption beside a live
   scheduler is possible later but touches disk-budget accounting; not in the first version.
6. **The feature may not pay for itself on this city** (section 6). The strongest argument for building it now is that
   the Maryland build is many times larger; the strongest argument against is that it delays the first whole-city
   result and adds risk to the run commit.
7. **Hard-coded primary policy**: the 100 GB floor is on `/home` (diskbudget.py:14-15) and `workers <= 4` is enforced
   when the city config loads (city/__init__.py:38-39). A helper with another layout or more free cores needs the
   machine policy file; until then the helper silently inherits the primary's limits, which is safe but slow.
8. **What I did not verify**: anything on a helper; build_report.json content for paths; unsorted listings in the
   compiler and adapter; node-side locale use; whether halo geometry hashes agree across chunks on one machine;
   numpy/zstd/arm64 statements marked "PUBLISHED (memory)".

## 8. Questions for the owner (g)
- Q1. Is the goal to shorten THIS Baltimore run, or to have sharding ready for Maryland? If the first: I recommend
  starting the single-machine run as soon as CITY-4 is accepted, with the shard-aware code already in the run commit
  only if S3 + S4 are reviewed in time, and otherwise not sharding this run at all.
- Q2. If the second Linux PC cannot be made byte-identical: (a) no sharding for now; (b) put ONE relocatable
  environment (or a container image) on every machine including the primary, which needs downloads/installs and a
  re-validation of the Fells bytes on the primary; (c) accept "structurally valid, not byte-reproducible across
  machines" as an explicit, recorded exception. I recommend (b) for Maryland and (a) for this run; I advise against
  (c) unless you decide that reproducibility is not a requirement of the demo.
- Q3. May a project-folder interpreter of the same version, the pinned wheel set and a node of the same version be
  installed on the second Linux PC (no system-wide install)? This is a dependency install, which AGENTS.md currently
  does not authorize.
- Q4. May the private denylist file and the source data (about 3.5 GB: DEM and lidar surface mosaics, OSM, shore
  observations, material libraries, density) be copied to the second Linux PC over the local network, and the run
  commit moved there as a local bundle (no push)? Remote access is currently not authorized for dispatched agents.
- Q5. Mac and Windows need a Linux layer (system install) and add about one hour of saving. Drop them for this work?
- Q6. On the second Linux PC: how many workers may it use (4 or 6), what disk floor applies there (the 100 GB rule is
  the primary's), is anything else using it (an earlier owner note says it may be another job's build host), and
  which HOLD file should stop it?
- Q7. Is a 3 % end audit (under one extra core-hour) acceptable, and do you want a larger one for the first run?

## 9. Differences and conflicts with the Codex design (handoffs/CITY-5-design.md), read only after sections 0-8

Both designs read the same source files, so where they agree that is one reading confirmed twice, not two independent
proofs (AGENTS.md rule 4). Nothing above was changed after reading the other design; corrections are listed here.

Agreement (DEDUCED): private local queue per machine, no shared file system or network lock; one coordinator-side
admission step is the only door for results; full ownership geometry in every job; immutable assignment document with
revisions, bound to the registered view but outside it; portable identity with data-root-relative flag paths; exact
whole-file store comparison on sample chunks with no tolerance; textures travel with stores and are hash-checked;
second Linux PC first; native macOS/Windows cannot run the scheduler; a sample gate cannot prove city-wide equality.

Things the Codex design has and mine missed (I accept all four):
1. **Scratch registry order.** `scratch_repo` appends the crop products of ALL chunks to the terms registry in
   iteration order, and the registry digest enters the release identity (chunks.py:385-412). A helper that prepared
   only its own crops would change every store. My design is safe only because the helper keeps the full chunk list
   and the full product list; that must be an explicit test, and the expanded registry hash belongs in the run identity.
2. **The compile child gets no `--data-root`** (chunks.py:1578-1579) and falls back to a built-in default. With a
   different root it could read other files without an error. This strengthens my 3.9: first run = identical absolute
   paths, and the explicit argument is a prerequisite for anything else.
3. **Stores are pickles** (store.py:176). Import deserialises bytes made on another machine; a matching checksum does
   not make that safe. Accept stores only from the owner's own qualified machines over an authenticated copy.
4. **Current state**: it reports from CITY-4-4 that the active count is now 690 (three water-only boxes) and that the
   launch is blocked by two boundary chunks without usable terrain. I did not verify this; my numbers use the 693 of
   the dispatch. It also notes a serial first pass of about 1.9 h (9.95 s per chunk crop x 693, one observation) that
   sharding does not shorten; my section 6 did not count it. If it is not already inside the 15-17 h, add it to every row.

Things mine has and the Codex design does not:
- the concrete source list of section 3 with what is present (SIMD dispatch pin, conversion running without the
  thread pins, libzstd, missing node on the helper, pickle memo, texture-hash chain into the late stitch refusal);
- single-machine perturbation tests (G2) before any helper exists, and the one-second tripwire (G1);
- the seam check (G4): ownership is decided per chunk from that chunk's own compile, so a last-bit difference between
  machines at a core edge can give a building two owners or none. The Codex design keeps the rule but adds no
  detection for this; I consider it the one new correctness risk that sharding introduces;
- the end audit (G5) and the cost-versus-saving point (0.4, Q1).

Conflicts for the coordinator to settle:
| Topic | Fable (this file) | Codex | My view after reading both |
|---|---|---|---|
| Where the merged run lives | helpers' stores are adopted into the primary's live table; the ordinary `city-build` finalizer writes run.json | every machine incl. the main PC is a slot with its own table; a merge command assembles a FRESH work tree and writes jobs.json and run.json itself, marked as merged | Codex's is cleaner about symmetry and leaves no half-merged tree visible; mine adds no second writer of jobs.json/run.json and reuses `recover()`. If the merge writer is chosen, it must be the same code path as the finalizer, not a re-implementation |
| Shipping `inputs_plan.json` | ship the primary's file so that every job checks its crops against it | never trust another run's cache; seal a crop catalog with hashes inside the portable identity | compatible: ship it, but bind its sha256 (or the catalog's) in the run identity. My text did not say "bind"; it should |
| A second store for a name with EQUAL bytes | no-op, counted as a determinism sample | refused; late returns fenced by revision | I keep mine (it makes stealing safe and gives free evidence) but agree that it must be logged per name |
| Workers on the second Linux PC | 4, or 6 with the owner's consent | 4; never count SMT threads as workers | take 4 for the first run; my 6-worker row is then moot |
| Disk floor on helpers | owner question (Q6) | 100 decimal GB on every machine | take the stricter rule unless the owner says otherwise |
| Wall time, two machines | 8.5-10.5 h incl. overheads and an unknown helper speed | 7.7-8.2 h compile only, equal speeds | same arithmetic, different inclusions; neither is measured |
| Gate sample | 6 canaries inside production + 3 % audit | 3 probes, twice per device, outside production | use the Codex "twice, cold" repeat on the reference (it also tests the primary against itself) with my chunk classes |
