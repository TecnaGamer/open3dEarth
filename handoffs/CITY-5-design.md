# CITY-5 | Designer | Baltimore City on several devices

LOCAL-MEASURED (source review, 2026-12-17). Base `3e35fd8` with CITY-4 in progress.
This is a design only. No builds, tests, device probes or transfers were run.
Labels cover the paragraph, list or table they introduce.

**DEDUCED recommendation.** Start with the main PC and the second Linux PC if both pass
the same three-store comparison. Give each a private local queue. The coordinator on
the main PC prepares the crop plan once, assigns work, verifies returned stores **and
textures**, then runs one local format-2 stitch. Keep the single-PC path available.
The Mac and the Windows PC are conditional candidates. Native execution on either
needs platform work beyond this slice.

## 1. Invariants and launch gates

DEDUCED. For one frozen build, keep these invariants through planning, retries and stitch.

1. Registration alone defines the ordered active rows A, exclusion classes and proofs.
   Partition execution of A only. Every active rank has one current assignee or one
   accepted result. A complete merge has exactly one verified store per rank.
2. Every job sees the same full ownership geometry, input identities, crop registry,
   compiler and output rules as the reference build. Moving a job changes no geometry,
   attribution, build flags or stitch order.
3. Only the local scheduler owns its processes, reservations and mutable job table.
   Only the coordinator can accept results or change the assignment. No cross-device
   lock, lease, heartbeat, shared writable filesystem or timestamp arbitration.
4. A partially written, stale or untrusted result cannot become stitch input. Preserve
   completed work across interruption and keep the previous site recoverable.
   Keep all terms, open-only, privacy text, facade, memory and disk checks.

LOCAL-MEASURED (reported in the updated `handoffs/CITY-4-verification.md` and
`CITY-4-4.md`). The 693-row planning case preceded the completed water check.
Of 824 snapped rows, 131 are outside, zero void, three proof-backed water-only
and **690 active**. Counts at 1024, 768, 512, 384 and 256 m are now 118, 132,
120, 208 and 112. The third water box was `c+48-56`. Two further boundary
straddlers, `c+56-56` and `c+56-48`, lose all valid terrain after correction.
The real single-chunk scratch run reached store readback without a signed view.

DEDUCED. **Launch is blocked.** Both straddlers stay active. Resolve their
terrain prerequisite under CITY-4 and complete human review before distribution.
Sharding must preserve the named preflight refusal. The working `city/coverage.py`
and `CITY-4-design.md` also require the registered vegetation absence declaration.

DEDUCED. Freeze the reviewed CITY-4 result first. Require actual human terms sign-off,
the isolated registration and registry snapshot, successful real registered crop
through store readback, and the owner gates in
`requirements/USER_DIRECTIVE_2026-12-16_build_city.md` and
`research/places/r2/R2-56_PLAN.md` §17 (including tested C-0, C-2a, C-1a/b and
multi-chunk fixture). Reopen with `coverage.registered(..., building=True)`,
require a registered plan, reject ops, nonempty `active_without_dem`, unsupported
release declarations or over-budget rows before dispatch. Report all four counts
and the exact active digest. Never hard-code a count or drop a failed job.
Finish stitch prerequisites before stitch. No hosting or publication authority here.

## 2. Owners, interfaces and decision

LOCAL-MEASURED (current source). Paths below are relative to `compiler/web` unless qualified.

| Artifact or decision | Writer or owner | Readers and dependents |
|---|---|---|
| DATA-3 density, boundary, reviewed products and evidence | Source producers, human reviewer and `tools/city_register.py` | `city/coverage.py`, terms registry, plan, build and stitch |
| Frame, refined grid and budgets | `city/__init__.py`, `baltimore.json`, registration's `snap_edges` and `partition` | Registered active rows with `city3_region`, ownership and disk requests |
| OSM precuts, crop plan, scratch registry | `chunks._build_run`, `osm_precrop`, `chunk_region`, `scratch_repo` | Lazy second pass, compile-region, adapter, attribution |
| Local claims, completion and restart | `run_lock`, `JobTable`, `run_jobs`, `DiskBudget` | Scheduler, worker, resume, completed `run.json` and stitch |
| Geometry, records, facades, textures and attribution | `convert`, `owned_buildings`, `facade_owners`, `facade_objects`, `attribution` | `sections_from_owned`, `store.write_store`, material and text checks |
| Ordered stores, texture cache and run metadata | Chunk jobs and build finalizer | `coverage.stitch_names`, `stream._stitch`, `_store_hashes`, LookMean, texture encoder |
| Site, objects, checkpoints and index | `stream`, `tilewriter`, `object_store.DigestCache`, `stitch_cache`, `manifest.seal` | Scan, recovery, pointer verification and readers |

DEDUCED. Choose a separate local CLI, provisionally `tools/city_shards.py` with
`prepare`, `probe`, `assign`, `run`, `export`, `merge`. It never connects to another
machine. Reuse the registered build bridge and extract shared plan, preparation,
execution and finalization helpers from the existing engine. Add one internal
selection interface accepting a verified assignment and slot. No free-form name
filter. Ordinary `city-build` continues to select all rows.

DEDUCED. A bare `--shard K/N` cannot express unequal capacities or fenced reassignment.
An independent `--only-chunks FILE` cannot prove complete, disjoint coverage. Both
still need a coordinator for crop identity and return admission. A network queue
would also conflict with local process recovery. Replace only the assumption that
the scheduler's job list must equal the geometry list. Preserve the planner,
snap, ownership, release, store format, streaming writer and reader contracts.

DEDUCED. The coordinator owns one immutable assignment document per revision,
bound **to** the registered view. Keep it beside the run outside the sealed view.
Editing coverage to add device information would invalidate the region and registry
and make device selection affect store bytes. Workers read the assignment, export
receipts and write only local state. A single coordinator ledger records the current
revision, accepted receipts and final merge identity. Merge alone writes the
complete stitch work tree. Transport has no authority to mark a job done.

## 3. Freeze the build before dividing it

LOCAL-MEASURED. `chunks._build_run` hashes sorted Python JSON of the region, ordered
chunks, flags, halo, overlay, selected city fields and `code_version`. The flags
contain data-root paths. Its lazy cache key also includes the work-relative input
path. The compile child currently omits `--data-root` and falls back to a local
default. `scratch_repo` adds crop products in iteration order. In
`compiler/real/pipeline_real.py` the registry digest enters the release identity.
`compiler/attribution.py:build` includes both registry digests, release manifest
and build report in the attribution stored in `meta`.
`tools/city_smoke.py` already passes the child data root and full owner list
but expands the scratch registry with one selected crop's products.

DEDUCED. Preparing only a shard's products can change every store in it even when
all triangles agree. Keep the one-row smoke as a diagnostic. The determinism
gate needs the full catalog. Use this sequence.

1. **Freeze the reference.** Extract the exact existing whole-run plan constructor
   and digest function. Compute G, the ordinary full `jobs.plan` on the main PC
   with its actual flags. Keep that checkout and root fixed through merge. Require
   the same clean dedicated Git HEAD and tree everywhere, empty overlay, matching
   tracked bytes including nested city, adapter, real, terms, instruction and tool
   files, and no local import shadows. Verify `code_version`, registry bytes against
   HEAD, matching view registry, current snapshot and retained snapshots. No live
   development checkout. Pin the actual runtime dependencies separately.
2. **Prepare once.** Under the local run lock and disk checks, run the existing full
   ordered OSM and lazy first pass on the main PC. Preserve whole-element order,
   500 m margin, both pier readers, building removal, window bit checks and cleanup.
   Seal a fresh complete crop catalog with each global rank, name, chunk region,
   four payload and provenance hashes, ordered product triples and the expected
   expanded scratch registry hash. Preserve duplicate handling and insertion order
   exactly. Verify coverage and inputs again before sealing. An unsealed cache is
   disposable. Never take `inputs_plan.json` or a stamp on faith from another run.
3. **Make the identity portable.** Define B as `manifest.digest` of a versioned
   record containing G, the full plan with only known flag path operands rendered
   as data-root-relative POSIX paths, raw region, coverage, evidence, registry,
   snapshot, code, crop catalog, expanded registry and input inventory SHA-256s,
   geometry and output config, common environment and privacy-policy pins.
   Bind all four ordered coverage lists and water proofs via coverage. Keep the
   original plan serializer for G. Workers compare G to the coordinator pin and
   independently regenerate the portable fields and B. The coordinator recomputes
   G at admission. Reject ambiguous paths, extra flags or unknown schema fields.
   Use strict UTF-8 JSON, duplicate-key rejection, finite safe numbers and full
   hashes. Keep resource settings separate except where they affect planning or bytes.
4. **Reproduce locally.** Give each independent run a private data root with the
   same relative work suffix and `inputs/<name>` layout. Different absolute roots
   are allowed only after the probe. Pass the resolved local `--data-root`
   explicitly to compile-region, including retries. Resolve material flags locally
   and preserve `chunk_flags` substitution of the chunk OSM for `--us-markings`.
   Rebuild the scratch registry from **all** catalog products and compare its hash
   before any compile. Cut only selected names locally, using the original parents.
   On each job verify the regenerated region, products, sidecars and windows against
   the catalog. A difference is fatal. Never rewrite a release to force agreement.

DEDUCED. The coordinator's preparation outputs are private run data. Keep original
product and catalog order when serializing and reconstructing objects, even where
a digest sorts keys. Pin the serialized bytes too. Use `manifest.digest` for control
records, since `manifest.canonical` omits a top-level `build` field.

## 4. Input pack and machine gate

ESTIMATE (owner sizes). Send the two mosaic TIFFs and merged OSM once per additional
machine, about 0.8 + 1.4 + 0.42 = 2.62 decimal GB before other inputs. One OSM
payload can populate both required paths by verified local copy. Budget both copies.
Per-shard crops duplicate halo areas and remove the parents needed for registered
hash and window checks. Prefer whole parents plus the compact crop catalog.

DEDUCED. Build an allowlist of relative paths, lengths and SHA-256s. Include
`derived/city3/region.json`, every `city3.files` entry including review, sign-off,
coverage and raw leaf provenance, all four registered payloads including shore
observations, registry and snapshot, original OSM and density at `coverage.OSM`
and `coverage.DENSITY`, both material libraries used by `chunk_safe_flags`,
required transformation grids and runtime data. Check exact files on receipt.
Keep the private denylist and its companion pin separately provisioned by the
owner on trusted machines only. Require the same successful pinned `Zone.load`
and text gate. Never print its contents, substitute an empty list or include it
in return packages. Keep logos, site reader assets and site output on the main PC.

LOCAL-MEASURED. Registration clones the raw tiles. Registered reopen hashes the
listed evidence and direct inputs. Attribution's `_upstream` reads leaf sidecars.
CITY-4's earlier smoke used 282 leaf sidecars without raw leaf payloads.
DEDUCED. Prove the reduced pack with a real isolated end-to-end probe before
omitting raw payloads in production. Keep originals on the main PC. Missing reads
block the candidate pending a reviewed inventory change. No rerun of registration,
PDAL mosaic production or new downloads on workers.

DEDUCED. Check in order on **every** device, including the second Linux PC.

1. Require the actual Linux primitives used by `diskbudget.py` and `chunks.py`
   (supported local pool, mount checks, flock, directory fsync, atomic rename,
   procfs including boot and process identity, signals, wait4, nice, timeout,
   prlimit, Git and tar). For the Mac or the Windows PC consider only an existing
   suitable Linux guest with local storage and verifiable host headroom. Native
   macOS and Windows do not implement this complete path. Reject shared folders,
   unknown pools, unverifiable guest backing space or unbounded guest growth.
2. Match exact `compiler.build.tool_versions()` and `pipeline_real.runtime_libraries()`
   including Python implementation and patch, byte order, NumPy, PyArrow,
   Shapely/GEOS, rasterio/GDAL, pyproj/PROJ. Also pin converter record, grid and
   PROJ database hashes, numerical backend and thread policy, relevant image,
   TIFF and compression versions including zstd, Node and Brotli, JS checks and
   facade tables. Require versions to match, no unavailable entries. Record OS,
   architecture, CPU dispatch and binary fingerprints per slot for drift checks.
   Keep the same compiler execution mode. No Rust or Wasm toolchain build is
   needed for chunk work. Node runs compression and facade checks.
3. Use isolated Python, offline PROJ, fixed locale and thread settings. Check the
   actual child settings. `HEAVY` forces two OpenMP and OpenBLAS threads today.
   Changing only the parent environment or `threads_per_job` cannot override it.
   Do not rely on hash-seed environment settings under isolated Python.
4. Before assigning production work, pin three distinct active names and ranks
   from the final plan. Pick a dense facade-heavy small core, a mixed land/water
   shore core with usable terrain and a large sparse core at a boundary with a
   cross-core halo. Break ties by global rank. Confirm routes and actual feature
   coverage on the reference. Freeze the selection before comparing candidates.
   Run the real shard path, full registry and ownership, clean work, production
   options. Repeat from cold state on the main PC and each candidate with a
   different completion order where possible. Compare lengths and SHA-256s of
   **entire** `.o3cs` files, including compressed `meta`, and every referenced
   texture against the reference. Keep probes outside production receipts.
5. Require three of three exact matches on both runs, all checks successful,
   with machine fingerprint, B and sample results pinned. A failed reference
   repeat blocks distribution. Any candidate mismatch, missing prerequisite,
   resource failure or unverified copy excludes that device. No float tolerance,
   metadata stripping or section-only pass. Diagnose first differing crop,
   release, report, section or codec offline. A changed environment must requalify.

DEDUCED. This proves equality for the compared files only. It cannot establish
citywide equality across CPU vector paths, floating-point libraries or OS builds.
That requires comparison to an independent same-plan reference for every claimed
store. Logs, timing, owner records, local paths and transport sidecars can differ.
Provenance sidecars that feed a release remain pinned. No waiver for a path or
timestamp that changes bytes inside a store.

## 5. Assignment, capacity and time

LOCAL-MEASURED (source). DATA-3 refines individual cores on the 128 m lattice.
Names encode signed lower-left grid indices, e.g. `c+26+2`. A name alone does
not encode core size, frame or revision. `city.estimate` uses the facade factor
in the total and omits it in rounded `est_s`. `load_config` caps workers at four.

ESTIMATE. Use the configured model below with counts from **each** row. The
128 m halo is counted before snap. RSS is a prediction, not a measured bound.

- Work seconds w = 20 + 841 × 1.05 × n_box / 3150.
- Peak GiB = 0.35 + 7.3 × n_box / 3150. Reject above min(4.5, 4500/1024)
  without rounding. CITY-4's earlier maximum was modeled at 4.3893 GiB.
- Store MiB = 240 × n_core / 3150. Scratch MiB = 1500 × n_box / 3150.
  Reserve max(4000 MiB, 1.5 × (scratch + store)) rounded up to bytes.

DEDUCED. Derive a conservative worker limit from the minimum of four, available
physical cores divided by two, and available MiB after 6000 MiB reserve divided
by 4608 MiB (4.5 GiB), rounding down. Use measured idle headroom after OS,
scheduler and other loads, including guest limits. Zero means unavailable.
Keep the stricter 4500 MiB planning check. The existing per-claim MemAvailable
test of 4500 + 6000 MiB alone can admit several jobs before they allocate.
Retain it, load throttling, 3000 MiB watchdog, nice 19 and soft/hard holds.
Measure the separate full OSM parse peak. Never count SMT threads as full workers.

ESTIMATE (owner hardware). Main PC 4, second Linux PC 4 on 8 cores / 16 threads
and about 59 GB RAM. Four require at least 24,432 MiB available by this rule.
The Mac at 16 GB is at most a tentative one-worker guest after overhead
(10,608 MiB available required). The Windows PC with Ryzen 5 3600 is a tentative
two-worker guest if at least 15,216 MiB and four cores are available. RAM and
guest limits there are unknown. Measure before assigning.

DEDUCED. Compute each qualified slot's capacity as admitted workers × relative
per-worker rate, using pinned integer rate units from matched probe runtimes
(median reference/candidate ratio under equal concurrency, or a declared 1.0
assumption). Sort jobs by descending w, then ASCII name. Place each on the
eligible machine minimizing (assigned work + w) / capacity, tie by numeric slot.
Use integer-scaled weights and cross multiplication. Check cumulative store
space and peak reservations before placement. Refuse an infeasible partition.
Use the resulting order for local claims, preserve global rank for geometry.
Report predicted seconds and heavy-step lock occupancy by global rank modulo
workers, since `HEAVY` can serialize colliding ranks. Retain those locks.

DEDUCED. Seal the assignment with schema, B, unique run ID, revision, parent
digest, qualified slot fingerprints and probe receipts, capacity inputs, algorithm
version, ordered (global rank, name, weight, slot) rows and any already accepted
receipt pins. Hash the whole document. Validate the partition and independently
replay the algorithm. Pin the expected digest separately at dispatch. No slot
identifies a network endpoint. Never recompute from live load on restart.

ESTIMATE. The requested 693-row case and CITY-4's revised 690-row case both
round to 52.3 core-hours. Assume equal worker speeds, 80–85% sustained
throughput, a balanced partition and no failures.
Compute hours = 52.3 / (workers × efficiency). Reprice the actual active rows.

| Machines that pass | Workers | Target work shares | Compile wall hours |
|---|---:|---|---:|
| Main PC | 4 | 100% | 15.4–16.3 |
| Main PC and second Linux PC | 4 + 4 | 50% each | 7.7–8.2 |
| Both Linux PCs and the Mac | 4 + 4 + 1 | 44.4%, 44.4%, 11.1% | 6.8–7.3 |
| Both Linux PCs and the Windows PC | 4 + 4 + 2 | 40%, 40%, 20% | 6.2–6.5 |

LOCAL-MEASURED (arithmetic exercise only). For the original 693 rows, replacing
each row by its size group's mean from the five rounded CITY-4 totals gives
52.4 hours. Greedy placement gave
347/346 jobs on two equal machines, 308/308/77 with one extra worker and
277/277/139 with two. ESTIMATE. This checks coarse balance only. Actual weights,
lock collisions and rates can change those splits.

ESTIMATE. Add preparation, probes, transfer, verification, merge and one stitch
to the critical path. At the one CITY-4 crop observation of 9.95 s repeated
693 times, serial first pass alone would be 1.9 h. At an assumed 50 MB/s,
2.62 GB takes 52 s and 10 GB of returned stores takes 200 s before hashing,
materials and contention. No measured network or full-city throughput here.
The Mac saves roughly 0.9 h in the equal-speed case. Skip it if incremental
setup, checks and transfer consume that saving.

## 6. Local execution, recovery and transfer

DEDUCED. On each machine use one private run at a time, work under the local
data root on the same verified pool as the home filesystem, no nested mounts.
Maintain **100,000,000,000 available bytes** per machine plus guard, reservations
and staged copies. Confirm host and guest floors independently. Include input
staging, OSM caches, textures, retained failures, source and destination stores,
merge stage, prior site, stitch output and scratch. Use existing `DiskBudget`
and serialized bounded reservations for transfers and merge. At four workers
the default guard is 4 × 5 s × 100,000,000 B/s = 2 GB. Stop admissions, drain
or release safely, return `disk_floor` (exit 3) on shortage, ENOSPC or quota.
Resume after restoring headroom. Independent writers can exhaust a sampled margin.

DEDUCED. Under local `city.lock`, check immutable identity before touching caches
or prior scratch. Require a fresh directory or an exact local identity match.
Create only assigned jobs. Bind local `jobs.plan` to B, assignment
digest, slot, local paths and effective runtime settings. Keep local table order
distinct from global k. Resolve k from the full A by name. Pass A, k and pinned
`outside_city` unchanged through conversion and facade ownership. Half-open active
cores own representatives, including neighbours on another device. Only explicit
outside cores permit the -1 result. Void, water-only and unknown owners cannot
substitute for an active owner. No resnap, retrim or core reindexing.

DEDUCED. Preserve the job flock, claim identity and reservation until completion.
Use same-directory temporary files, file fsync, rename and directory fsync.
Record done only after store replacement and hash. Reopen the same local path
and command after interruption. Recover dead local claims by boot, PID and start
identity, and rehash done outputs. Release cancellations without counting an
attempt. Respect the configured two-attempt failure limit. No moving PID files,
orphan cleanup across machines or clock-based release. Recheck textures on
resume and export. A corrupt cache entry must be rebuilt from verified sources
before dependent results qualify. Quarantine incompatible caches and work.

DEDUCED. A shard writes a distinct completion record `shard-run.json` only after
all its jobs succeed. Never write a stitchable `run.json` there, even for one
slot. Reject build against merged work and stitch against shard work. On a
quiescent interrupted shard allow a sealed partial export of revalidated done
rows under the same lock. Never export pending, failed or in-flight rows.

DEDUCED. The following is a proposed later coordinator procedure, subject to
owner authorization. No remote action belongs to the CLI or this design task.

1. Use the owner's existing authenticated SSH transport with endpoint verification
   and an explicit file list, e.g. resumable rsync over SSH. Stage in a new private
   directory per run, revision and slot. No forwarding, credentials in commands,
   copying private configuration, wholesale home or repository metadata sync,
   remote shell instructions from manifests, in-place overwrite or mirror deletion.
   Verify lengths and full hashes on both ends. Make verified inputs read-only.
2. Under lock, export only named regular stores, their referenced texture files
   and a strict receipt. Pin B, G, assignment, slot, probe and environment, region,
   registry, expanded registry and code digests, each global rank and name,
   catalog row digest, local done SHA-256 and size, texture inventory and sanitized
   result metrics. Use stable per-name receipts and an envelope listing their
   digests, so a later complete export can repeat a partial one. Recheck code
   and input pins. Seal the envelope last and obtain its
   digest directly from the trusted producer over the authenticated channel.
   Do not transfer live tables, logs, scratch repos, locks or process records.
3. Pull to quarantine on the main PC. Verify the independently expected receipt
   digest, exact allowlist, length and file hashes before opening any section.
   Reject absolute names, traversal, links, devices, duplicate keys, aliases and
   extras. Partial files stay invisible. Resume and rehash before admission.
   `Store.get` uses pickle. A matching self-reported checksum cannot make an
   untrusted pickle safe. Accept only authenticated outputs from trusted,
   qualified owner-controlled producers. Otherwise refuse without deserialization.

## 7. Admission, merge and stitch

DEDUCED. Under a single coordinator lock, compare every receipt against the
currently pinned assignment and recomputed reference. Require exact rank, active
name, assignee, plan, catalog, environment, code, input and registry identities.
Validate the store magic, footer, bounds, section names and hashes, then read
one section at a time. Check `meta.chunk`, attribution registry and source pins,
open-only result, section inventories and facade completeness. Resolve each
`meta.amats` stage-zero `MAP_KEYS` reference to a flat `texcache/<sha256><suffix>`
file, verify the actual bytes against its name and receipt. Deduplicate identical
textures only. Missing or conflicting texture bytes block merge.

DEDUCED. Replaying the same accepted per-name receipt is idempotent.
Any second claimant for a rank, even with equal bytes, a conflicting replay,
an old revision or a reused name with changed core or plan is refused. Investigate
conflicting hashes. Revoke a drifting producer and quarantine affected outputs.
When a machine dies, first accept available valid completed rows. Freeze accepted
receipt hashes, atomically advance the revision and reassign outstanding names
only to qualified slots with fresh local work. Fence late returns. Quiesce and
export survivors before the transition. Sync accepted files and the next immutable
assignment first, then atomically replace and sync the one ledger containing the
revision pointer and acceptance map. After a crash only that ledger is authoritative.
If B changes, start a new build and
repeat qualification. Never splice old receipts into that build.

DEDUCED. After exact set equality with A, assemble a fresh private sibling on
the target filesystem. Use verified copies and the normal finalizer with these
inputs, then sync the tree, rename to an absent destination and fsync its parent.
On restart revalidate accepted files, discard incomplete staging from consideration
and recognize an already complete merge only by its verified receipt set.

- Write `<name>.o3cs` and the complete texture union. Rehash destination bytes.
- Write `jobs.json` with `o3e.web.jobs@1`, plan G, exact active keys, state
  `done`, global zero-based order, SHA-256, final local output paths, no live
  owners or reservations, and actual results. Preserve shard history separately.
- Write a private merge receipt binding B, G, accepted receipts, ordered hashes,
  texture hashes and metadata. Pin its digest in the coordinator ledger before
  exposing the directory. Emit `run.json` last with exact registered A in
  order including region pins, grid [0,0], halo, reference flags, products, city
  fields, terms status, job summary and timing keyed by every active name.
  Never concatenate shard JSON or persist a staging path as a final path.

LOCAL-MEASURED. `coverage.stitch_names` checks ordered row equality. Format 2
checks the job set, state, order and store hashes. `stream._store_hashes` checks
the form of the plan digest and computes
`manifest.digest({"plan": G, "stores": ordered_name_hash_pairs})`.
DEDUCED. Mark merged runs in both metadata documents and require their pinned
receipt and ledger entry. Under the stitch work lock recheck the ordered rows,
G, receipt and actual file hashes before reading merged store payloads. A
syntactically valid digest alone is insufficient. Reject missing or inconsistent
merge markers instead of falling back to legacy mode.
Keep the existing work-lock then publisher-lock order and recovery path. Feed the
merged directory to ordinary `city-stitch`, with water names solely from coverage.
Preserve streaming order, ground tie-breaking, attribution agreement, material and
facade checks, digest cache, scan and manifest seal. Keep the destination separate
from work and source. Assignment and timing stay out of the site identity.

## 8. Acceptance and adversarial review

DEDUCED. Require recorded outcomes before implementation rollout. Demonstrate
failures first for existing behavior and invalid fixtures for new interfaces.

| Gate | Required observation |
|---|---|
| Reference and selection | Show subset-only ownership fails at a halo and subset crop products change registry identity. On a mixed-size fixture with active neighbours, outside, void and proof-backed water, one full run and 2- and 3-slot runs have identical ownership, registry and every store and texture hash. No jobs for exclusions. |
| Determinism | Require the three real probes twice per device. Inject one changed byte in metadata, geometry, texture and one library mismatch separately. Each excludes the candidate. Test different absolute roots with the compiler default unavailable. |
| Partition | Replay final registered rows with shuffled device input, equal weights and unequal capacities. Identical assignment for fixed inputs and run ID, no overlaps or gaps, zero budget violations. Report load per slot and predicted makespan. On the coarse equal-rate example require within one largest job of the ideal share per slot. |
| Drift and admission | Reject changed HEAD, overlay, grid, region, code, flags, registry, stale catalog, swapped names, wrong rank, duplicate claimant, forged plan, missing or extra store, damaged section, invalid path, missing texture and unauthenticated receipt. Verify zero untrusted pickle reads and zero incomplete merges. |
| Recovery | Inject interruption at claim, store rename, done write, copy, receipt seal, revision advance and directory rename. Exercise dead and reused PIDs, competing writers, clock skew, late returns, hard hold and disk exhaustion. Same accepted hashes after restart, no live claim stolen, no rerun of accepted rows, no visible partial tree. At 101 decimal GB free admit zero minimum-size jobs. |
| End to end | Compare unsharded and merged fixture on the same main-PC reference. Require identical G, ordered store-plan digest, water list, object hashes, canonical manifest, build ID and clean scan. Repeat with reversed arrival order and interrupted stitch. Run city, disk, format-2, manifest, object-store, publish recovery and legacy regressions. |

DEDUCED. The strongest remaining risks are undetected differences outside the
sample, trusted-producer dependence of pickle, and preparation or lock contention
erasing the expected savings. A reference mismatch stops distribution. A second
related repair round calls for root-cause reassessment. Preserve the local path.

## 9. Minimal implementation and owner decisions

ESTIMATE (one implementer, including focused tests, excluding device setup,
full-city compute and independent review). S is half a day, M one day, L two days.

| Order | Slice | Size |
|---|---|---|
| 1 | Extract full plan and crop catalog, explicit child data root, reference parity | L |
| 2 | Inventory, environment probe, assignment validator and capacity model | M |
| 3 | Selected local jobs with global ownership, isolated resume and sample runs | M |
| 4 | Receipt export, admission, texture union, revision recovery and atomic merge | L |
| 5 | Locked stitch preflight, fault fixtures, parity and coordinator runbook | M |

DEDUCED. Owner decisions needed before any later transfer or production run

- Who will complete the human terms review, and what terrain treatment is
  authorized for the two remaining straddlers if CITY-4 needs a policy change?
- Which devices are trusted for compiler outputs, reviewed inputs and separately
  provisioned private text checks? May the coordinator use the existing SSH setup
  for those devices and remove staged copies after verification?
- What local storage, RAM, CPU limits and uninterrupted hours may each contribute?
  Are suitable Linux guests already available on the optional devices?
- Is sample-gated equality sufficient for production, or is full independent
  byte comparison required? The latter adds a reference compile of every claimed
  store. Prefer the two Linux PCs first and add a third only for a net saving.

LOCAL-MEASURED (review trail). Also consulted `AGENTS.md`, `city/README.md`,
`handoffs/DATA-3-final.md`, `handoffs/CITY-3-verification.md`,
`reviews/REV-CITY-1.md`, `reviews/REV-CITY-2.md`,
`research/places/city1/DESIGN_NOTES.md` §§1–6 and 9 and
`research/places/r2/R2-CITY_PREREQ_NOTE.md` §§1–4, 6–7 and 9–12.
The current sources and later owner decisions supersede older proposed defaults.
