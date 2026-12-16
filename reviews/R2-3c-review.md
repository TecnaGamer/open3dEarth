# R2-3c review: reader.js chunk path behind `?core=1`

- Task: R2-3c-review. Role: reviewer, read-only. Date: 2026-12-16, 12:50 AM EST. My model family differs from the implementer's (Codex).
- Scope: the uncommitted tree. That covers compiler/web/static/reader.js (`git diff HEAD`), research/places/r2/tools/make_site_r2.sh,
  compiler/tests/test_reader2_chunks.{py,mjs}, research/places/r2/R2-3c_NOTES.md and handoffs/R2-3c-1..3.md.
  Spec: R2-3_DESIGN.md (sections 1.2, 2.3-2.5, 4.3 and 5), DECISIONS AF 1-8, and R2-3b_NOTES.md.
- Conditions: `nice -n 19`, no GPU, no browser, no network, cargo `--offline --locked -j1`. All scratch work went under the session
  scratchpad (/tmp/claude-1000/-home-tecnagamer-Documents-open3dearth/8a88a05b-.../scratchpad). There was no HOLD file. I changed nothing in the repo:
  `git status` was identical before and after.

## Verdict: ACCEPT-WITH-RESIDUALS

There are no P1 findings. The chunk path is correct on every check I could reproduce, and core-off behaviour is byte-identical to HEAD.
The residuals are test gaps for invariants that the notes claim (F1-F3). 6 of my 23 mutants survive. There is also one gap in how
results are exported for the acceptance gate (F4). I recommend fixing F1-F4 before commit, or in the same commit. None of them blocks
the GPU window, because the code itself checks out.

## 1. Reproduced evidence (LOCAL-MEASURED unless labelled)
| Check | Result |
|---|---|
| Six-file pytest run as assigned (background, nice 19) | **83 passed, 1 skipped in 76.34 s**. I needed no stdout workaround here: the EPERM that Codex saw did not happen in this environment |
| Scratch wasm build (`cargo build --offline --locked -j1 --release -p o3e-reader --lib`) | sha256 `6c9e5281…cdac1`, the same as in the notes |
| Scratch site (two-argument make_site_r2.sh, O3E_DATA_ROOT under the scratchpad) | built. The links and run.log behave as specified |
| test_reader2_chunks.mjs baseline against that site | pass. 33/33 tiles, 190 chunks, 2251 draws, 36 oversize, 0 fallbacks, 0 badBlob, mem 80,507,314 on both arms |
| Core-off replay: HEAD (126e41f) reader against the working-tree reader in the R1 sim, for 4 queries (`sms=1.5`; `sms=1.5&prof=1`; default 13.9; `sms=0&prof=1&fix=8`) | **all 4 serialized results equal**. This is independent of Codex's 6 replays |
| three r147 vendor source (three.min.js) | `onGeometryDispose` removes the index and every attribute through `attributes.remove` (deletes on first dispose, a no-op afterwards). `Mesh.raycast` clamps to `drawRange`. `WebGLAttributes` chooses HALF_FLOAT through `isFloat16BufferAttribute` and throws on WebGL1. These are the facts DESIGN 1.2 relies on, now confirmed from source (the R2-3b row "DEDUCED from memory" is resolved) |

## 2. Review by item

1. **Core off is unchanged (PASS).** Diff reading: every new branch is gated on `CORE` (which needs `core=1` and no `fix=off`),
   on `coreConfig`, or on `m.core`. JS worker messages never carry a `core` key. The other differences are an added `ci:0` field in
   the build job, the `creates/uploads` resets, and `spawnTileWorkers` terminating already-started workers when a constructor throws.
   None of them is observable on success. `streamStep`'s `b>0&&d>0.02` is equivalent when `CORE` is false. In `flyEnd`, `r.core` is
   exported only under PROF, as before. The wasm and glue are not fetched with core off. The FX[8] worker prespawn is unchanged.
   There is no always-on cost beyond 3 constant initialisations. The replays above and test_reader2_prof (12 tests) pass.
2. **Geometry equality (PASS).** The test checks every one of the 2251 draws against the JS mesh with the same (class, src).
   It checks material name, the fac/geo flag, the world matrix (exact), drawRange `{start: idxStart, count: JS index count}`,
   the attribute key set, itemSize, normalized, the half flag, the array type, and the vertex bytes at `vtxBase`. It checks the index
   width and the values minus `vtxBase`. Box and sphere must equal the JS-computed ones (`equals`, exact). It checks
   identity sharing (every attribute and the index are the first draw's objects on the blob) and per-class byte charges.
   API use is correct for r147:
   - shared `BufferAttribute`s across geometries upload once (WeakMap keyed by attribute)
   - one VAO per geometry and program
   - the index buffer is shared and offset by `drawRange.start * bytesPerElement` in `renderBufferDirect`
   - the bounds are preset, so `computeBoundingSphere` is never called
   - the CPU copy is kept, so raycast works and honours drawRange
   - disposal happens only in `evict`, which removes the whole tile. The first dispose deletes the chunk's buffers and the
     rest delete only their VAOs, so there is no double free.

   There are no interleaved buffers, so InterleavedBuffer does not arise.
3. **Fallback (PASS, with F4).** Per-tile `m.fallback` is pushed to `S.core.fallbacks` with the tile id. A missing glue gives
   `coreFallback('glue')`. A missing or failed wasm gives the worker `no-module` plus per-tile fallbacks. A failed pool init
   triggers one retry with tile_worker before any job is transferred: `objReady` is replaced and `objW` reset. The worker spawns only
   after `await coreP`, and the test asserts that order. Cancel and stale handling is reader-owned and unchanged; the core_worker
   `cancelled` reply is ignored because `objWait` was already deleted. A bad blob is a hard tile error, counted in `badBlob`; this is
   a documented deviation, since the input was already transferred. coreinject=2 is detected with code 901 and the tile id.
4. **Scheduling (PASS, with F2 and F3).** A build unit is one chunk. A warm unit is at most `WARM_N`=24 chunk meshes.
   Continuation units with 0 bytes are counted but do not update the rate. An oversize chunk is selected only as the first mesh
   of a unit, and `oversizeFrame` stops the rest of that frame. There is at most one warm call per frame (`streamStep` or
   `warmStep`), so the gate cannot spin. The texture gate, fade, ring and cancel paths are untouched. Memory: `mem`, `S.gpu()` and
   `warmBytes` equal the JS arm.
5. **`?prof=1` under core=1 (PASS).** The 18-column rows are kept. `createBuffer[]` and `bufferData[]` are ordinal-aligned with
   `units`. Build rows give `row[5]` = draws in the chunk and `row[6]` = 1. Warm `row[6]` counts first-draw chunks. Asymmetry: with
   `sms=0`, core=1 adds per-unit warm rows and increments `S.r1.units.warm`, while core=0 has none. The notes document this (F6).
6. **Mutation testing.** 23 single-substitution mutants of reader.js, each run with test_reader2_chunks.mjs against the scratch site:
   **17 killed, 6 survived**. Details are in section 3.
7. **Hygiene (PASS).** The changes are only in the assigned paths. compiler/real/regions/fellspoint_place3_ground13r.json is
   untouched (mtime 2026-12-11, before this task, still untracked). The test fakes every fetch from local files and uses cargo
   `--offline`. There is no network use. The production manifest and build.py are unchanged.

## 3. Mutation kill table (LOCAL-MEASURED; scratch copies of the site, repo reader.js not edited)
| # | Mutant | Result |
|---|---|---|
| M1 | index view offset +3 elements, count -3 | killed (index values) |
| M2 | `setDrawRange(idxStart+1, …)` | killed (drawRange) |
| M3 | `setDrawRange(…, idxCount-1)` | killed (drawRange) |
| M4 | evict skips dispose of continuation draws (VAO leak) | killed (buffers+VAOs = 0) |
| M5 | continuation geometry disposed right after its warm (shared buffer freed early) | killed (upload count) |
| M6 | `m.fallback` not pushed to `S.core.fallbacks` | killed (inject record) |
| M7 | oversize detection removed (`big=false`) | killed ("two oversize uploads in a frame") |
| **M8** | **core default flipped (`Q.get('core')!=='0'`)** | **SURVIVED** (also not caught by any sim test; see F1) |
| M9 | WARM_N limit removed | killed |
| M10 | `wb = c.bytes` on every draw | killed |
| **M11** | **reader's blob-vs-index/options check disabled** | **SURVIVED** |
| M12 | `badBlob++` removed | killed |
| M13 | uv2 alias dropped | killed |
| M14 | `isFloat16BufferAttribute` flag dropped | killed |
| **M15** | **evict: warmQ removal removed** | **SURVIVED** |
| M16 | bounding-sphere radius x2 | killed |
| **M17** | **`oversizeFrame=frameNo` removed (oversize no longer warms alone)** | **SURVIVED** |
| M18 | profiler build `row[6]=0` | killed |
| M19 | zero-byte continuation unit not counted | killed |
| M20 | facade class test `===1` | killed |
| **M21** | **only the `h.level!==n.lvl` term removed** | **SURVIVED** |
| M22 | module not awaited (null) | killed |
| **M23** | **evict: waitT removal removed** | **SURVIVED** |

## 4. Findings

### P2

**F1. The "default off" invariant has no automated test.** DESIGN 5.2 T-R8 requires an automated old-against-new replay.
M8 (core default on) passes test_reader2_chunks. Under the R1 sim, the non-profiled outputs with M8 are byte-equal to the
current ones (LOCAL-MEASURED: the sim cannot load the glue, so it silently falls back). Every query in test_reader2_prof pins
`core=0`. Codex's 6 HEAD replays were manual.

Exact fix, in compiler/tests/test_reader2_prof.py:
- add `test_core_default_off`, which asserts
  `simulate("fly=street&speed=30&dur=2&sms=1.5&prof=1")["result"]["core"]["why"] == "off"`
- add `test_core_off_replay`, parametrized over the 4-6 queries of the notes without a `core` parameter. It asserts
  `simulate(q, OLD) == simulate(q)`, with `OLD` = `git show 126e41f:compiler/web/static/reader.js`. Pin the commit rather than HEAD,
  or check the old file in as a fixture.

**F2. Two claimed scheduling rules are untested.** The notes say "Oversize draws warm alone, even with sms=0" and "isolate each
oversize singleton". M17 survives, because the mock only asserts at most 1 oversize per frame, not that it is alone. The CORE-only
evict cleanup (warmQ/waitT splice, `warmM=null`) is a deviation from DESIGN 4.3 ("unchanged: evict"), and M15 and M23 survive.

Exact fix, in test_reader2_chunks.mjs:
- In the mock `render`, count the meshes drawn per warm render. When any of them has `wb>524288`, assert the count is 1.
- Add an evict-mid-warm case with `sms=1`. Load an L2 tile and step until `0<n.warmI<n.warmM.length`. Then evict, assert
  `!warmQ.includes(n)` (expose warmQ and waitT in the `boot` hook), reload, and finish. Assert that the second load's
  `S.r0.warmMeshes` delta equals that tile's draws and that `n.state==='ready'`.
- If the cleanup is not wanted, remove it so that evict matches the design and the JS path.

**F3. The reader's blob-against-index check is untested (M11, M21 survive).** The check is
`!h.nChunks || h.level!==n.lvl || h.chunkLimit!==CHUNK_LIMIT || flags against n.fac/n.geo`.

Exact fix: add faults to the `open()` fetch/worker shim.
- `level`: patch blob byte 7 to `(lvl+1)%3` in the worker `message` hook. readBlob accepts levels up to 2, so only the reader
  check can refuse it.
- `parts`: delete `fac` from one node of the index.json that the reader fetches.

Each fault must give `[badBlob, mem, errors.length]` = `[1, 0, 1]`.

**F4. The fallback record can be missing from fly results.** `flyEnd` exports `r.core` only `if(PROF||coreConfig)`.
`coreConfig` is null after a glue failure (`coreFallback('glue')`) and after the worker-init retry, which sets it to null. A
non-profiled `core=1` fly run in either case therefore carries no `core` object, so neither its `fallbacks` nor its `why`
reaches the result (LOCAL-MEASURED in the sim: M8 non-prof result has no `core`). The acceptance line "fallbacks = 0 on every run"
then depends on the analyser treating a missing key as a failure.

Exact fix: in reader.js, change it to `if(PROF)r.prof=S.prof;if(PROF||CORE)r.core=S.core;`. In test_reader2_prof.py
`test_disabled`, compare the core=1 result after `result.pop("core")` and assert that it has `on is False`. Also state in RUN_PLAN
or the analyser that a missing `r.core` on a `core=1` run is a failure.

### P3

**F5. CORE-only rules apply to JS-fallback tiles and to startup fallback.** `warmRun`'s `oversizeFrame` gate (which blocks any
mesh, including JS ones, for the rest of the frame), the evict cleanup and the sms=0 profiler wrapper are keyed on `CORE`
(requested), not on `coreConfig`/`S.core.on`. So "Preserve JS scheduling on fallback" in the notes is not strictly true. The effect
is small: it applies only after an oversize chunk warmed in the same frame. Fix: gate on `coreConfig`, or limit the frame gate to
`x.userData.chunk`, or correct the sentence in the notes.

**F6. Per-class worker stats change shape on core tiles.** `blobDone` passes the whole-blob `m.stats` (`ms_core`, `chunks`, …) to
both `facDone` and `geoDone`. As a result `S.fac.worker` and `S.geo.worker` hold the same object, not JS per-class stats, and
summing both double-counts. With sms=0, the warm-row asymmetry from item 5 also applies. Fix: record core stats once (for example,
only in `S.obj.worker`), and list both points in the notes' profile section for the analyser.

**F7. Mixed pool state.** If one worker's `instantiate` fails and another's succeeds, `S.core.on=false` but core tiles are still
decoded by the healthy worker. Fix: when any `ready` reports `!m.core` while `config` is set, take the startup-fallback route for
the whole pool, or record `why` per worker.

**F8. Test scope (residual, documented by Codex).** T-R4 and T-R5 under contention (fly street/flight with core=1 in the sim,
show sets equal to core=0) are not implemented, because the sim cannot load the glue. Coverage is one tile at a time with a mock
GL. GPU deletion, VAO behaviour on a real driver, pixels, dt and the 1 ms / 3 ms lines remain GPU-window gates. Either extend
sim.cjs (`blobDir`, as DESIGN 5.2) or record the scope cut in DECISIONS.

**F9. Nit.** make_site_r2.sh `[ -f "$wasm" ] || exit 2` exits without a message. Fix: `|| { echo "not a file: $wasm" >&2; exit 2; }`.

## 5. Adversarial notes on my own review
- My replay used the same R1 simulator family as Codex's. The site, the queries (one of them, sms=0 with fix=8, was not in
  Codex's set) and the harness were independent. The three r147 checks come from the vendored minified source, not from memory.
- I tested M8 against the sim through test_reader2_prof.simulate only, not by re-running every sim-based test with the mutant
  (I did not edit the repo). It is DEDUCED that the full suite misses it: the non-prof outputs are equal and every prof query pins `core=0`.
- A mock GL that counts uploads by attribute identity models three's WebGLAttributes. It is not evidence about driver behaviour.
