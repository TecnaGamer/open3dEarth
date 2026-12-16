# R2-3f reader experiments

## DEDUCED design before implementation

Inputs are AF 1–8, R2-3_DESIGN §§0–1, R2-3c review and notes, handoffs
3d/3e and CPUPROF_NOTES. Keep scheduling, source data, blob ABI, hashed
worker and material ownership unchanged. Numeric opt-ins only. Bare all
continues to mean 1–9. S.fix and fly.fixes remain authoritative. Extend
prof only for experimental runs so existing serialized output stays stable.

10. r147 forces child updates even with matrixWorldAutoUpdate false.
Keep scene, sky, lights, root and camera live. At attachment let Three
compose static locals and worlds including the explicit CITY frame.
Freeze locals and guard the tile's updateMatrixWorld against unchanged
parent world. Refresh through Three on ancestor moves. L converts axes
once, there is no camera rebasing or animated tile transform writer.
Visibility, fade, shadow, picking and eviction consume the same objects.

11. out.rs owns order, indices and quantization. Only contiguous complete
triangles with identical material and lo/step in one chunk can share a
range. Groups cannot change model matrices. Keep source intervals for
CPU raycast faceIndex, union bounds, charge once and count actual meshes.
Reject cross-chunk, gaps and different transforms even on shared material.

12. JS worker messages store positions and lo/step but no per-mesh extrema
or radius. Index tile boxes cannot reproduce per-mesh culling. Reduce
stored XYZ directly at build time, skipping padding, then compute the
exact maximum squared distance from that box center. This trades two
tight reads for Three's lazy scans without changing content-addressed
workers. Leave GLB loader bounds and core blob bounds alone.

13. Limit synchronous warm traversal to selected static object meshes,
preserving parent links, lights, shadow settings, fog and environment.
Restore temporary lists and render state in finally. Fall back for
arbitrary GLB hierarchies. No queue or ownership change.

Failure boundaries include interrupted render, stale tile IDs on reload,
partial build, explicit frame matrices, hidden siblings, multiple tiles,
mixed workers, missing bounds, half UVs and oversize singletons. No
persistent state or new endianness assumptions. Verify serialized HEAD
replays, exact worlds through moves and eviction, 33 real tile partitions,
ray hits, exact bounds and sampled frusta, warm isolation, and >=6 killed
mutants. No GPU conclusions.

## ESTIMATE from the Windows profile

10 about 1.4–1.9 ms per mean tile warm and 0.3–0.4 ms/frame. 11 about
2.7 ms/L2 only if 98 objects become 15. 12 about 2.6 ms/L2 core=0 first
show before subtracting build work. 13 about 0.2–0.3 ms/tile after 10.

## DEDUCED implementation and review

Use e.g. `?core=1&fix=10,11,13&prof=1&sms=1.5` or
`?core=0&fix=12&prof=1`. R1 defaults 1,2 remain. As before, off
suppresses those defaults and disables core. S.prof.fixes mirrors S.fix
for experimental requests, including defaults and switches inapplicable
to a given tile. This and fly.fixes describe requests. Only bare
`all` expands to 1–9. In `all,10` the nonnumeric token is ignored,
leaving defaults and 10. An `off` token suppresses defaults and core,
so `off,12` still requests 12.

For experimental profiles S.prof.fixesEffective lists only 10–13, once
each in first-use order, on tile freeze, actual merge, nonempty stored
bounds calculation or successful narrow warm render respectively.
An empty list means none ran. Presence says nothing about speedup.
Historical runs already have fly.fixes. S.prof.matrixAutoUpdateOff
under 10 contains [frameNo, attached static object count] up to 20,000
frames. Attachment and eviction maintain the count without another scene
walk. Held callbacks without a frame are excluded. Unit columns keep their
ABI. Built and warmed meshes count physical objects. S.core.draws counts
source records.

10 uses a tile instance guard because the r147 implementation checks
force on the parent side of recursion. A guard on a mesh would still pay
for every visit. This requires immutable descendants. Any future local
animation or origin writer inside a tile must explicitly invalidate or
opt that subtree out. Parent world changes are supported. With 13 enabled
the refresh happens before narrowing a tile's children, so a changed
origin reaches omitted siblings too.

13 temporarily narrows root.children and selected tile.children during
the synchronous scissor render. No add/remove events or parent changes.
Only hidden flat object tiles with ordinary visible, culled leaf meshes
qualify. Nested frames and GLB jobs retain the old path. The same scene
keeps lighting and shadow program variants. Child arrays, visibility,
culling, shadow update and scissor state recover on a thrown render.
A renderer failure still aborts the operation, with no retry contract.
A future asynchronous or reentrant renderer would require redesign.

11 stays off by default. Per-draw transforms can differ, so equal
materials alone do not permit merging. R2-4 would need out.rs to group
compatible opaque draws by layout and material across current chunk
boundaries, then bake each draw’s transform into quantised positions in
the blob. Decode each stored position with its own lo and step, map it
to a common frame, then requantise with one shared lo and step. Pack
contiguous complete index intervals. Keep transparent draws separate to
preserve sorting. Only the synthetic pick reads userData.ranges today. Retain source IDs and index intervals, recompute bounds,
rebase indices, check index width and chunk/oversize caps, and version
the blob and validator together. A common quantization step changes
precision and needs new error, seam, picking and image checks. Float
positions would change the byte budget. AF currently defers this choice.
Geometry groups by themselves still issue separate draws.

## LOCAL-MEASURED CPU validation

Node v22.23.5, Three r147, Fells 5b04c17b6c86582b, offline Cargo and real
worker transfers with fake GL. All 33 tiles retained 2,251 source ranges
and 80,507,314 attribute bytes. Zero adjacent same-material pairs within
a chunk, hence 2,251 physical meshes after 11. No reduction on this site.
Verified a real CPU ray hit on each tile and the second triangle of a
synthetic merged pair. All JS boxes and spheres matched Three exactly,
including vertex enclosure. Twelve close camera views gave 10,306
intersections and 16,706 rejections with zero disagreements. The first
distant camera set gave only one outcome and was replaced.

The simulated 82 m/s street flight uses a 30 MB budget to force eviction,
moves root every 11 frames and compares each tile object to Three's
parent world times local matrix, checking the counter against traversal.
The revised probe also moves root immediately before attachment and
checks composition separately for previously automatic locals.
The initial short flight caused no eviction. The all replay required a
null getExtension stub for shader warm-up.

### LOCAL-MEASURED mutation kills

Each in-memory substitution must fail the specified assertion. The
unmodified synthetic fixture runs first in test_reader2_chunks.mjs.

| Mutation | Detection | Result |
|---|---|---|
| Disable merges | synthetic partition | killed |
| Ignore material | synthetic partition | killed |
| Ignore scale | synthetic partition | killed |
| Ignore translation | synthetic partition | killed |
| Omit merged maximum | second ray hit | killed |
| Zero JS radius | Float32 reference sphere | killed |
| Remove unchanged-parent guard | descendant update count | killed |
| Skip refresh before pruning | omitted sibling world | killed |
| Lose root child list | restoration after render exception | killed |

## DEDUCED limits

The exact bounds scan moves work to build on the main thread. No
pre-stored per-draw bounds exist on the JS wire. Measure build and
first-show together. The mock does not establish GPU timings, shader
compilation, image parity, real driver teardown or the 1/3 ms gates.

LOCAL-MEASURED. Counting unique (chunk, material) pairs over each tile
also found zero repeats even without the adjacency condition. No pair
shared chunk, material, lo and step. Transform differences alone therefore
cannot explain the absence of merge opportunities. DEDUCED. R2-4 needs
to examine batching across current chunk boundaries or material
consolidation as well as transform baking. Reordering inside these chunks
alone cannot save a draw.

LOCAL-MEASURED. Six R2-3a fake-GL raw stdout comparisons to b9a2bfa
passed for street default, all, off, prof with sms 1.5, 82 m/s with
sms 1 and smsnow 3, and oracle. First five-file regression returned
80 passed, one browser skip and nine paired R1 failures, all empty
nested child JSON. Rerun uses the prior handoff's temporary Node preload
for sim.cjs child stdout only, with ignored stdin and inherited stderr.

LOCAL-MEASURED. Rerun 89 passed, 1 optional browser skip in 55.62 s
with capture disabled. Separate scratch isolation probe passed each
numeric switch on core=0. Only 13 entered warmOnly, only 10 emitted
the frozen counts and every warm row matched fake draw calls. All tests
ran in background at nice 19, with a descendant RSS monitor and no
virtual memory limit. No RSS abort. git diff --check clean.

## DEDUCED R2-3f-fix design before edits

Use execution sites as the sole evidence of experimental effects, since
core requests can fall back and even valid chunks can have zero merges.
Keep the existing request list and add a per-run list for 10–13 only.
The flight test owns freeze-time snapshots by object identity until
eviction. Check immutable local matrices, TRS and child order after
temporary warm lists recover, including explicit frames via matrix
multiplication. A late child or local writer requires rebuilding and
re-freezing the tile or opting out. Force a dirty root at attachment
and require one refresh per rebase, zero on repeated scene updates.
Check visible selection during render and restoration on throw. Require
gap isolation and enclosure over referenced vertices, six survivor
mutations detected, and byte-identical nonexperimental replays.
