# R2-3g boot shader coverage

## DEDUCED design before implementation

Inputs include the 3e and 3f-win handoffs, CPUPROF and 3f notes, R2-3 design
§1, 3f review, reader.js, view.js and local r147. Keep one query parser.
With core=1 and no fix parameter add 10 to 1,2 even on JS fallback.
Any explicit fix parameter (including empty) suppresses implicit 10.
Keep off disabling core and 1,2, bare all expanding to 1–9, and 12–14 opt-in.
S.fix feeds fly and prof. Count effects only on execution.

Use #3's V.material enumeration with placeholder textures, shared unit
triangle and matching light types, fog and environment. #14 replaces the
incremental queue when both requested. Compile once after libP and before
the first frame. No worker or async continuation can interleave the pass.
Deduplicate the factory outputs by shader features. In r147 vertex UV use
depends on maps, flat shading on the material. Optional normal and UV
buffers, quantization, transform, emissive intensity and polygon offset
do not split programs. Object workers emit no tangent, color, morph or
skin variants. Include the actual sky shader. Use a small shadow render
because compile alone skips shadow depth materials. Cover ordinary and
fade depth with the same fade factory as slots. Retain representatives
for the renderer lifetime, independent of tile IDs and eviction. No real
texture requests, cache mutation, live reparenting or Three patch.

Missing library or compile failure follows startup failure. Restore shadow
and scissor state on throws. No serialized cache, stale versions, partial
writes or cross-platform binary state. Reload reconstructs everything.
Context restoration and arbitrary third-party GLB extensions remain outside
the coverage proof. Synchronous r147 may block boot. Report elapsed boot
work and renderer program count in prof outside streaming units.

Acceptance requires all real JS and core Fells materials covered at boot,
no duplicate representatives, light/sky/depth checks, explicit precedence,
at least six detected mutations and byte-identical core=0 replays against
7e471bc. Fake GL cannot prove driver link counts or timings.

## DEDUCED use and boundaries

Use `?core=1&fix=10,14&prof=1` for both changes. With `?core=1&fix=14`
the switches are 1,2,14. With `?core=1&fix=off` both core and the defaults
are disabled as before. Under #14, prof.bootCompileMs includes factory
enumeration, synchronous compile and the 1×1 scissored draw with a 16×16
shadow target. prof.bootPrograms is renderer.info.programs.length immediately
after that pass, including renderer-internal programs. Compare to fly.programs
at completion. Both values also populate the existing r0 shader statistics.
KHR availability is diagnostic only. An opt-in blocking boot can increase
first-frame latency. The previous Windows runs already put the large stalls
in boot or settle, so a faster steady flight cannot be inferred.

The color key uses type, sides, flat shading, vertex colors, positive alpha
test, the four map slots and custom shader key. V.material fixes fog, opacity
mode and texture encodings by slot. The sky uses the live shader material on
a separate mesh. r147 shadow selection copies map, alpha threshold and
shadow side from the caster. The scissor draw exercises ordinary casters
and, for positive fade duration, custom depth on non-cutout casters.
Recheck keys if view.js adds features or the worker starts supplying tangents.
Boot work belongs outside the unit and frame tables, so wrapped GL totals
can also include the dummy pass.

## DEDUCED assessment of #15

Leave 15 unassigned. The chunk path already shares attribute and index
identity across a chunk. Reusing buffers across eviction would need a
bounded pool with explicit lifetime, layout, update and disposal rules.
Three owns VAOs by geometry/program and checks attribute identity. Draws
use different index ranges and model matrices. Camera motion also changes
model-view uniforms. Skipping those checks or writes in reader.js risks
stale data across shadows, fades and reloading. No small safe public API
change emerged. A future experiment could measure fewer draws with shared
quantization frames and material grouping, including precision, picking,
culling and eviction checks described in the 3f notes.

## LOCAL-MEASURED CPU evidence

The pre-change precedence probe failed three cases on 7e471bc. The
corrected corpus fixture ran production reader code with view.js, real
r147 objects, offline WASM and worker transfers. Texture transport and
the environment canvas were stubbed. Each boot produced six distinct
standard material signatures for the 208 library records. All 2,251
meshes across 33 tiles in each of the JS and core paths matched the
respective boot set. The test checks key membership independently of
material names and compares texture encoding by slot. It separately
checks the sky, fog, environment, lights and depth pass. A synthetic
library exercises side, flat shading, cutout and fade cases. Eight
mutations were detected (handoffs/R2-3g-1.md). Core allocated 718 fake
buffers versus 8,880 on JS and still used 2,251 VAOs.

DEDUCED. The fake program list is a test sentinel. Six counts material
signatures only. Actual linked programs include depth and renderer
internals. Neither link reuse nor a timing improvement is established
without a real renderer. A new program can also replace a disposed one
without changing a final count.

LOCAL-MEASURED. Final requested five-file run passed 103, skipped the
optional browser test, and took 127.61 s. Six raw stdout replay cases
matched both 7e471bc and b9a2bfa with core disabled. The first run hit
empty nested R1 stdout and a test fixture that treated the sun as a mesh.
The corrected run used -s and the temporary nested stdout redirection
described in the handoff. No simulator source changes.

## R2-3gi-fix design and coordinator table text (DEDUCED)

For the knobs row add that core=1 implies 10 only when fix is absent.
Even fix= drops implicit 10. Use fix=10,14 to retain it. Fix 14 owns
boot exclusively over 3. Require one compile and equal boot and shader
times. Supersede the startup failure statement above for optional #14.
Catch at startup, clear any partial shader queue, record r0.bootCompileError
and warn. Keep normal loading and existing state restoration. Missing
library remains fatal. No retry, persisted cache or tile ownership change.

chunkBuild and geoMesh/facMesh use indexed quantised triangles. Exercise
the ABI formats 0/1/2/3/7 with both index widths in addition to the float
triangle. Share geometries across material representatives, skip incomplete
inputs for materials requiring those attributes. Test actual corpus layouts
and synthetic full layouts through compile and shadow render. This adds
bounded boot work. A driver benefit remains a hypothesis.
