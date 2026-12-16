# R2-3c reader integration

## DEDUCED — design before implementation

AF 1–8 and R2-3_DESIGN §§1, 2.5, 4.3, 5 govern. R2-3a/b reviews
and M1 control results motivate retaining per-unit measurements. The JS
control fit cannot predict a speedup. Keep the same 18 columns and add
parallel per-unit createBuffer and bufferData counts on the core arm.

Only the format-2 standard pool may switch. Load glue dynamically on opt-in
and reuse readBlob, avoiding two ABI validators and parser drift. Resolve
compilation before spawning workers, including fix 8. Missing wasm uses
core_worker's JS fallback. Missing glue uses the original worker with a
logged fallback. Reject malformed or mismatched blobs before building.
Worker errors, cancellation and IDs stay under the existing pool. No
persistent state across page restarts. Use the optional wasm argument in
make_site_r2.sh per RUN_PLAN §0, leaving the hashed objects5 manifest alone.

out.rs owns chunking. Each chunk owns up to four attribute views on its
transferred blob. Draws keep distinct matrices, material, bounds and ranges
for culling, shadow, fade, textures and picking. Groups cannot express the
different matrices. Commit per-class memory only after the whole build.
Evict only whole tiles. Charge bytes on first draw, bound warm mesh count,
count continuation units even with zero bytes and isolate each oversize
singleton across frames. Preserve scheduling with core off. On opt-in, the frame gate after an
oversize upload also applies to JS fallback meshes. Queue cleanup and the
sms=0 profiler wrapper likewise follow CORE even after startup fallback.
Little-endian typed views required. Stale ABI, corrupt tables, partial jobs,
missing files, worker initialization failure and unsupported capabilities
must never silently count as successful core tiles.

Acceptance requires 33 real Fells tiles, exact JS per-source attributes,
rebased indices, transforms, materials and ranges, same memory, 36 isolated
exceptions, zero normal fallbacks or bad blobs, detected injected failure,
fake GL counts and core-off replay. Browser timing, images and GPU resource
lifetime remain separate gates. No timing thresholds changed.

## DEDUCED — interfaces and failure boundaries

Use the two-argument form of research/places/r2/tools/make_site_r2.sh with a
fresh site path and a locally built release o3e_reader.wasm. The links and
hash log cover the worker, glue and wasm. Keep the binary fixed for a run.
compiler/web/build.py delegates the content-addressed file list to objects5.
As specified in R2-3_DESIGN §4.2 the production site does not ship wasm yet.

The reader imports glue alongside index loading before requesting wasm.
Compilation can consume an ArrayBuffer when streaming MIME is unavailable.
Only the standard object worker is replaced. A failed core pool startup
is retried once with tile_worker before transferring jobs. The worker owns
per-job fallback and logs the reason, including code 901 for coreinject
(worker-local ordinal). S.core.fallbacks.length counts returned fallback
tiles plus startup switches. An error in both paths remains a load error.
After transfer, a worker process crash cannot reuse a detached input.
Invalid blobs are separate hard errors. No parser runs on the JS path.
Admission requires core.on, core.tiles matching expected object loads,
no load errors, badBlob zero and an empty fallbacks array.

With core=1&prof=1&sms=1.5 inspect S.prof.units as in M1. Column 5 counts
draws, 6 newly built or first-warmed chunks, 7 bufferData plus bufferSubData,
8 transferred bytes, 10 VAO creations (zero-based). S.prof.createBuffer[i]
and S.prof.bufferData[i] count those methods separately for units[i].
The original 18-column schema, mixed-tile flags and outside-frame rows
remain. A continuation can have zero bytes and nonzero VAOs. It is timed
but cannot update the byte rate. Default warmn is 24. Oversize draws warm
alone, even with sms=0. With sms=0 only warm work has per-unit core rows,
because construction is synchronous per tile. Blob validation adds to SW
outside build units. Compare whole-frame work too. The early control-only
plan generator and analyser still target JS. Core window orchestration and
acceptance analysis remain with the coordinator.

## LOCAL-MEASURED — CPU verification

On Fells build 5b04c17b6c86582b, Node v22.23.5, three r147, production wasm
SHA-256 6c9e5281c462d2699e823eaf863d0e85c56f95155c143b35c725de31ce8cdac1,
test_reader2_chunks ran real reader startup, worker_threads with transferred
buffers and local file responses, real JS tile worker and real core worker.
All 33 tiles matched by class and source, 2251 draws, 190 chunks, 36 oversize
on distinct frames, 80507314 bytes on both paths. Zero fallbacks and zero
bad blobs on the normal path. Positions, normal and UV bytes, types,
normalization, half flag, AO alias, index width and values after removing
the base, ranges, materials, world matrices, exact boxes and spheres and
per-class byte charges checked after warm. Geometry attributes referenced
the received blob. Simulated geometry uploads were 8880 JS and 718 core,
2251 core VAOs. Whole-site eviction then 100 reload/evict cycles of the
first L0 tile balanced mock resource counts. Separate sms=0 fix=8 run
covered an oversize tile, injected second-job fallback and recovery.
Missing wasm logged no-module. Stale ABI on a returned blob failed before
scene attachment. Legacy indexes and fix=off kept core disabled.

Six 4-second R1 street simulations against git show 126e41f:compiler/web/static/reader.js
had byte-equal serialized results including request and trace logs. Cases
were default 13.9, 30 sms=1.5 core=0, 82 sms=1 smsnow=3 core=0, 30 fix=off,
30 oracle and 30 prof=1 sms=1.5 core=0. The existing 12 profiler tests passed.

LOCAL-MEASURED — Six isolated reader substitutions in scratch all failed
the new test. Removing drawRange gave Infinity, copying an arena broke
blob identity, charging every draw broke wb, disabling oversize deferral
warmed two in one frame, disabling the mesh limit lost continuation units,
and dropping fallback accounting lost the injected tile record.

LOCAL-MEASURED — Requested six-file background pytest first returned 74
passed, 1 skipped and 9 R1 pair failures. Standalone Node spawnSync with
default pipes returned EPERM. Repeated all six files with a temporary
NODE_OPTIONS preload routing only nested sim.cjs child stdout via a file,
stdin ignored and stderr inherited, as in handoffs/R2-3a-2.md. Result
83 passed, 1 optional browser skip in 64.02 s. No test or acceptance
assertion changed. Removed the preload. Cargo locked offline, nice 19,
CARGO_TARGET_DIR=/tmp/claude-1000/r23c/target.

## DEDUCED — residuals and adversarial review

The mock counts attribute identity and one VAO per geometry, excluding
program variants, textures, scene extras and driver work. M1 measured 8901
uploads on JS including extras. Do not compare mock counts to those as
timing evidence. The corpus test issues one tile at a time. It does not
prove core fly show sets under contention, actual GL deletion, browser
raycast interaction, image parity, dt, first-view latency or the 1 ms and
3 ms gates. GPU confirmation is outstanding. CPU views retain the whole
blob, including metadata and alignment, until references are released.
Eviction clears queued mesh references on opt-in. S.gpu reports attribute
bytes only. Stale object versions require a page reload and fresh pool.

## DEDUCED — R2-3c-fix design and review boundaries

Keep reader eviction as the sole owner of opt-in queue cleanup. Waiting
for a later frame to discard stale references races immediate reuse of the
same node. Exercise partial warm and a real texture wait separately, then
reload and require exactly one warm per mesh. Count all meshes in an
oversize frame, including ordinary neighbours. The worker shim changes a
valid level and the fetch shim drops geo independently. Only
reader admission knows both sources and must reject before attachment,
with one mismatch error and no memory charge. Keep readBlob unchanged.

Pin the pre-edit git reader for T-R8 and compare complete R1 simulation
outputs without a core parameter. flyEnd must export S.core whenever CORE
or PROF is enabled, independent of asynchronous startup outcome. Reject
missing core records on enabled acceptance runs. No persisted state, ABI
or platform changes. These CPU checks leave T-R4/T-R5 contention open.

DEDUCED — Count whole-blob worker statistics once via S.obj.worker.
S.fac.worker and S.geo.worker contain only JS class records. Their
lengths can therefore differ from the corresponding tile counts. With sms=0 the opt-in profiler records
warm rows and increments warm units while the JS control does neither.
Mixed worker initialization can still leave a healthy worker decoding
while core.on is false. Inspect S.core.workers by spawn slot for on
and why, and reject that run.

LOCAL-MEASURED — Deleting fac removed the origin needed by the worker,
causing fallback 601 before reader validation. Deleting geo instead sent
an intact blob to reader admission and produced the intended mismatch.

## DEDUCED — R2-3c-fix2 design before implementation

Keep graph objects out of assertion diagnostics. Compare scalar state
and counts, cap simulated frames per load and require progress on each
isolated warm step. Check HOLD during stepping. The parent timeout remains
the backstop for blocked promises. A stale warmM must fail without printing
meshes. Count all warm renders in a frame for oversize isolation.
Keep S.obj.worker as the only owner of blob stats. Preserve JS class
stats. Record startup outcomes by pool slot on opt-in so concurrent ready
messages cannot obscure partial failure. Exercise one failed and one
healthy slot, require aggregate rejection, and preserve no-module fallback.

## LOCAL-MEASURED — bounded failure diagnostics

In a scratch M26 reader, loading and evicting tile zero left seven meshes.
After closing its worker, passing that array and null to Node strict equal
raised RSS from 79,069,184 bytes to 608,580 KiB at forced stop. With the
Boolean assertion the failure printed immediately, peak sampled RSS
77,364 KiB. Node's internal assertion formatter uses depth 1000 and
unlimited array length. The fix2 test keeps the Boolean check already in
the working tree, adds a fixed message and bounds scheduler waits.

DEDUCED — The prior mutation order and this isolated reproducer implicate
failure formatting of a retained Three.js graph. No original heap trace
exists here to prove the exact 38 GB peak. The reproducer runs no fault
loop and no worker during formatting.

LOCAL-MEASURED — With a 12,000,000 KiB virtual limit, disabling Wasm
trap handling alone still left multiple large reservations. A failing run
reached VmSize 11,999,908 KiB at 171,624 KiB RSS. Adding a per-memory
8192-page ceiling (512 MiB) passed the real worker fixture. These flags
apply to the test process only. No reader or binary memory limits changed.

DEDUCED — F8 remains open. T-R4 show-set parity and T-R5 under competing
fly requests require a core-capable simulator or a separate acceptance
run. Neither the R1 core-off replay nor the single-tile mock proves those
properties. The R1 simulator and DECISIONS are outside this assignment.
