# R2-3e: CPU profile of the reader's warm path (Windows PC, RTX 3060)

Role: MEASUREMENT. No repo sources were edited. The work ran on 2026-12-16, 2:46 AM to 2:56 AM EST, at HEAD 342d3d6. The site's
reader.js and fly.js match the repo byte for byte (sha256 cb997a59... and 36eb6528...). three.js is r147 three.min.js (sha256
f34446bf...). It is minified, so its functions were named by hand from the minified text at each profile position
(`results_cpuprof/tools/labels.json`). These labels are DEDUCED.

Platform: the Windows PC (Windows 11, Ryzen 5 3600, RTX 3060). It used headless Chrome for Testing 159 and
`ANGLE (NVIDIA ... RTX 3060 Direct3D11)`, which is hardware, not SwiftShader. No BeamNG process was running before or during
the runs. One browser ran at a time, at BelowNormal priority. No chrome, node or python processes were left behind.
Each result comes from a single run.

## Method
- Driver: `results_cpuprof/tools/cpuprof_drive.mjs`, a scratch tool derived from `results_r2_3_win/tools/win_drive.mjs`. It
  uses the same Chromium flags and window, and checks for a renderer and a busy machine. It loads `index.html?<query>`
  top-level (no suite iframe). It starts a fresh browser and user-data-dir for each invocation, so the GPU program cache
  starts cold. It uses the CDP `Profiler` with `setSamplingInterval(100 us)` from navigation to the end of the fly (boot,
  settle and run, about 36 s).
  - The **effective interval was about 517 us.** Windows timer resolution is the likely cause (HYPOTHESIS). Per-unit
    numbers below about 1 ms come from aggregates, not from single units.
- Runs (street 30 m/s, stream, default flags, no prof, no pop):
  - `core=0` and `core=1`: the two required runs.
  - `core=0&sms=1.5` and `core=1&sms=1.5`: the M1 budget without prof, for comparison with the R2-3 M1 rows.
  - `core=1&sms=1.5` profiled as the second run in one browser (`repeat` mode, warm GPU program cache).
  - One Chrome trace (`trace` mode, core=0, dur=10) to name the large `(program)` bucket.
- Every run loaded 33 tiles (L0 4, L1 4, L2 25), 2251 warm meshes and 76.8 MB. There were 10 programs, 0 evictions and
  0 errors. The fly stats match the R2-3 head runs: work p50/p99 3.1-3.4 / 6.5-7.5 ms. The profiler did not visibly
  perturb the run.
- Analyser: `results_cpuprof/tools/cpuprof_analyse.mjs`. Each sample's duration is the time to the next sample. Phases
  come from the nearest reader.js ancestor; "warm" means the sample is inside `warmRun`.
  - Each sample also gets a stage: the nearest three.js stage function from the leaf up. GL natives are leaves with no
    URL, counted inside their stage.
  - Check: the profile's warm subtree agrees with the reader's own `S.r1.units.warm` ms. For sms=1.5 it was
    1050 vs 1065 ms on core0 and 1133 vs 1158 ms on core1.
- Outputs:
  - `results_cpuprof/<run>.summary.txt`: phases, top self and inclusive tables, stage splits, warm episodes, the top 15
    tables, and three.min.js snippets.
  - `trace_core0_dur10.summary.txt`.
  - `raw/`: the .cpuprofile files (about 0.6 MB each) and meta JSON. The 110 MB trace is in
    `<data>/r2win/results/cpuprof/` only.
- "Per tile" below means the 33-tile mean, about 68 meshes per tile. A typical L2 tile has about 98 meshes (M1 p50 VAOs),
  so multiply per-object costs by about 1.44 for an L2 tile.

## Results (LOCAL-MEASURED, the Windows PC, single runs)

### 1. Warm subtree, whole run
| run | warm total ms | first-use program compile ms (episodes) | steady warm ms | ms/tile | us/mesh |
|---|---|---|---|---|---|
| core0 (sms 0) | 1077 | 953 (609, 201, 137, + 9 small) | 122 | 3.7 | 54 |
| core1 (sms 0) | 1130 | 958 (480, 198, 141, 133) | 170 | 5.1 | 75 |
| core0 sms 1.5 | 1051 | 896 (299, 199, 138, 131, 126) | 153 | 4.6 | 68 |
| core1 sms 1.5 | 1133 | 957 (473, 198, 153, 129) | 174 | 5.3 | 77 |
| core1 sms 1.5, warm GPU program cache | 234 | 70 (30, 13, 12, 9) | 164 | 5.0 | 73 |

- "Steady" excludes first-use program compile and PMREM. The PMREM environment prefilter is about 75 ms once in the first
  warm unit; its own shader compiles are counted under compile.
- The steady 68-77 us/mesh at sms 1.5 matches M1's "59-81 us per mesh outside GL". Scaled to 98 meshes it is 6.7-7.6 ms
  per L2 tile, against M1's 5.9-7.3 ms with prof=1.

### 2. Steady warm split, us/mesh (sms 1.5; core0 / core1)
| stage | core0 | core1 | what it is |
|---|---|---|---|
| traversal | 23.4 | 29.8 | `Object3D.updateMatrixWorld` plus `Matrix4.multiplyMatrices`, then `projectObject` and the render list |
| uniforms/material | 12.2 | 16.0 | `setProgram`: `WebGLUniforms`, `refreshUniformsCommon`, `setMaterial` |
| buffers | 16.2 | 10.3 | `WebGLAttributes.update`, `createBuffer` and `bufferData`; GL is 14.5 / 8.2 of it |
| VAO | 5.9 | 9.4 | `WebGLBindingStates.setup`, `createBindingState`, `createVertexArray`; GL is 3.3 / 5.5 of it |
| reader.js | 4.2 | 4.1 | `warmRun`, the hide/show traverse, `geoBytes`, `scissorRender` |
| render other | 2.8 | 3.4 | lights setup and clear |
| draw | 1.4 | 1.8 | `renderBufferDirect` and `drawElements` |
| texture | 1.3 | 2.2 | |
| per-object matrices | 0.6 | 0.3 | |

- The traversal row is the scene graph walk inside each warm unit's full-scene render.
- Split for core1 sms 1.5 (174 ms):
  - scene traversal: 39 %
  - three.js object, material and program setup (JS): 29 %
  - GL calls: 21 %, about 1.1 ms/tile, the same as M1's 0.6-1.3 ms timed GL
  - reader.js: 5 %
  - texture: 3 %
  - other: 3 %
- Geometry build (the build subtree, outside warm) is small: 1.1-1.6 ms/tile. The texture phase is 119-134 ms per run.
- Top self in steady warm: `Matrix4.multiplyMatrices` is 17-21 us/mesh, 25-27 % of steady warm. The next entries are
  `bufferData` (7-12), `updateMatrixWorld` (4-5.5) and `createVertexArray` (1.5-4.1).
  - Callers of `multiplyMatrices`: `WebGLRenderer.render` -> `scene.updateMatrixWorld`. That is 47 ms in warm and 551 ms in
    main frames for core1 sms 1.5. The per-object modelView multiply is only about 40 ms.
- **Root cause (DEDUCED from r147 code and the profile):** the `root` group and each tile group keep `matrixAutoUpdate=true`.
  `updateMatrix()` sets `matrixWorldNeedsUpdate` each time, so every `render()` recomputes the world matrix of every loaded
  object, hidden or not. This happens in every warm scissor render and in every frame.
  - Per warm unit it costs 0.37-0.43 ms (61 ms / 168 units on core1, 47 ms / 109 on core0) and grows with the number of
    loaded objects.
  - This is why core=1 did not get faster. It has more warm units (168 vs 109, from the WARM_N=24 cap and oversize chunks
    warming alone), so it pays this per-unit cost more often. That cancels the GL it saved (DEDUCED).

### 3. Full main thread, run window (31.35 s wall)
- JS plus GL is 19-21 % of wall, 3.1-3.3 ms per frame, about 8.4 us per draw at about 390 draws per frame.
  - Top self per frame: `WebGLBindingStates.needsUpdate` 0.40 ms, `multiplyMatrices` 0.36, `WebGLUniforms.copyArray` 0.21,
    `bindVertexArray` 0.19, `BindingStates.setup` 0.19, `updateMatrixWorld` 0.13, `renderBufferDirect` 0.12,
    `uniformMatrix4fv` 0.12.
  - `updateMatrixWorld` inclusive is 0.42-0.45 ms per frame.
  - GC is 48-95 ms per run, about 0.2 %.
- `(program)` is 57-59 % of wall, about 9.7 ms per frame. The trace names it:
  `BeginMainFrame > Commit > LayerTreeHost::DoUpdateLayers > GLES2::ReadPixels > CommandBufferHelper::Finish > WaitForGetOffset`.
  That chain is 5.37 s of 9.5 s, with 560 rAF callbacks.
  - In this headless setup the compositor reads the WebGL canvas back on every frame and blocks the main thread until
    the GPU finishes.
  - It lies outside the rAF callback, so the fly `work` metric does not include it.
  - That it is a headless software-compositing artifact, absent in a headed GPU-composited browser, is a HYPOTHESIS. It
    probably affects dt and late frames on this PC (HYPOTHESIS). Whether the Linux headless runs do the same was not
    checked.

### 4. Answers
- **Is shader program compile/link on first draw the cause of the 30-35 ms units? Yes (LOCAL-MEASURED).**
  - All warm episodes over 20 ms (17 over the 5 profiles) contain a first-use program compile: three r147
    `WebGLProgram` blocks in `getProgramInfoLog` (the sync GPU wait). No episode over 20 ms lacks one.
  - With a cold GPU program cache these units take 126-609 ms, about 0.9-1.0 s per run. With a warm cache (a second run in
    the same browser, as M1's later runs were) they take 9-30 ms, with an r1 warm unit max of 33.9 ms. That is the M1
    30-35 ms unit.
  - In these runs every compile fell in boot/settle; the run window had none.
  - Excluding compile, warm episodes are at most 5-9 ms, with p90 1.2-2.3 ms at sms 1.5.
- **Is computeBoundingSphere/Box a cost?** Box: not seen.
  - Sphere: 60-62 ms per run on core0, about 27 us per mesh, about 2.6 ms per 98-mesh L2 tile. It runs in frustum culling
    in the main render, in the frame where a tile first shows (warm sets `frustumCulled=false`).
  - core1 already precomputes it (0.6 ms per run).
- **Is the material cloned per mesh? No.** `material()` caches by name, and Material.clone totals about 1 ms per run with
  the fade off.
- **Are there avoidable per-mesh allocations?** Not material: GC is about 0.2 %. The avoidable per-mesh and per-unit work is
  the forced world-matrix cascade and per-object setup, not allocation.
  - core0 build also pays a `Float16BufferAttribute` copy: 6-11 ms per run.

## DEDUCED recommendations (expected savings; per tile = 33-tile mean, L2 ~x1.44 for per-object terms)

**(d1) Stop the forced world-matrix cascade. Do this first; it is the biggest steady warm term.**
- Change: set `matrixAutoUpdate=false` on `root`, the tile groups and the scene, and update matrices only on change.
  Alternatively, set r147 `scene.autoUpdate=false` and call `updateMatrixWorld` explicitly; tiles already call it at load.
- Expected warm saving: about 47-61 ms per run, 1.4-1.9 ms per tile. That is 0.37-0.43 ms per warm unit, growing with
  the number of loaded objects.
- Expected main-render saving: about 0.3-0.4 ms per frame. The recursion check stays, at about 0.05-0.1 ms (ESTIMATE).
- Risk: an object whose transform changes (sky, shadow light, fades) must be updated explicitly.

**(a) Fewer Mesh/material objects per tile (merge by material per tile or chunk).**
- The per-object warm cost is about 30-35 us: uniforms/material 12-16, VAO 6-9, reader traverse about 4, draw about 2,
  projectObject 1-2.
- Expected warm saving: about 32 us x (objects removed). From 98 to about 15 objects per L2 tile (ESTIMATE of distinct
  materials) that is about 2.7 ms per L2 tile.
  CORRECTION 2026-12-16 (R2-4 design, reviewed): the "about 15" was wrong. LOCAL-MEASURED on the 33 Fells objects: a median L2 tile
  has 99 draws and 59 distinct materials (all 2,251 draws are already unique per class, material, uv format); a material group costs about
  the same as a separate draw in three r147, so this saving estimate is NOT supported. See R2-4_DESIGN.md and reviews/R2-4-design-review.md.
- Expected main-render saving: about 8 us per visible draw per frame.
- The bytes and bufferData calls do not change. core=1 keeps one Mesh per draw (2251), so it did not cut this.

**(b) Precompile programs.**
- Steady per-tile saving is about 0 ms. It removes the over-20 ms units:
  - cold cache: 0.9-1.0 s per run, in 4-5 units of 126-609 ms
  - warm cache: about 70 ms, in units of 9-30 ms
  - plus the PMREM prefilter, about 75 ms once
- `renderer.compile` at boot (reader fix #3 exists, off by default) moves the cost before tiles need it. It still blocks:
  one link waits 100-600 ms in a single call, and the SHADER_MS split cannot divide that.
- Taking it off the main thread needs KHR_parallel_shader_compile with a COMPLETION_STATUS poll before first use. Three
  r147 cannot do this without a patch or upgrade; `compileAsync` exists from r158 (ESTIMATE of version).

**(c) Skip bounding computations.**
- core0 path: about 1.8 ms per tile, about 2.6 ms per L2 tile, in the swap frame (main render, not warm).
- core1: 0, already precomputed from the blob.

**(d2) Warm only the selected meshes.**
- Use a warm-only scene or list with the same lights, fog and environment instead of `render(Lk.scene)`. This removes the
  per-unit scene setup and traversal beyond d1: render-other and projectObject, about 3-5 us/mesh equivalent, about
  0.2-0.3 ms per tile (ESTIMATE).

**(d3) Fewer warm units.** The per-unit fixed cost is about 0.4 ms today, about 0.1 ms after d1 (ESTIMATE). Raising WARM_N or
the warm byte cap trades unit length for count; this matters only until d1 lands.

**(d4) Harness.** The per-frame canvas readback (about 9.7 ms per frame of main-thread blocking) should be confirmed or removed
before any frame-pacing or late-frame comparison on this PC. Options: a headed run, or flags that keep GPU compositing in
headless.

## Caveats
- Single runs on one machine. The sampling interval was about 0.5 ms, not 100 us.
- three.js function names are hand labels on minified code. GL natives are attributed only when V8 logged them: in the
  warm-cache `repeat` profile the GL time is folded into the calling three.js function (that file's GL column is 0).
- Per-L2 figures scale per-mesh costs by 98 meshes, which is DEDUCED.
- The default-flag runs differ from M1 (sms 0, no prof). The sms 1.5 runs are the closest match.
- The trace is from a separate, shorter run (dur=10).
- The drivers and analysers are scratch tools and have not been reviewed.
