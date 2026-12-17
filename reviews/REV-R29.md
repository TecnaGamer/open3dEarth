# REV-R29: independent adversarial review of the reader track (R2-4f 56f6222, R2-9 a534390)

Role: reviewer, read-only (this file is the only write in the repository). Date: 2026-12-17, about 3:30 PM EST.
HEAD 5e4228c. Scratch (outside the repository): /home/tecnagamer/open3dearth-data/r29/rev3/.

## Verdict: ACCEPT-WITH-RESIDUALS

**O1 ("facade rules fully in Rust and NO JavaScript facade code shipped"): MET for the format-2 site**, which is the
only form the city path can write (compiler/web/__main__.py:174 hard-codes `instr_format=2`). It is met by an
inventory plus a test-time lint, not by a build or scan rule, and the single-region build still defaults to format 1
(F1). R2-9 "default on / fail closed": MET in Node/CPU checks; every start-up and per-job fault I tried ends in an
error and zero tiles. NOT verified by anyone yet: a real browser on a real host (F2). R2-8: no native change since
71345ca (LOCAL-MEASURED, `git diff --stat 71345ca HEAD -- native` is empty), so REV-R28-C3B stands; not re-reviewed.

## Evidence I produced (LOCAL-MEASURED, nice 19, core 15)

| Check | Result |
| --- | --- |
| Prebuilt site /home/tecnagamer/open3dearth-data/r29/site, build 5c76d8acffb5f63c: sha256 of the 5 `instr/` files, reader.js, view.js, fly.js, index.html against the repository | all equal; `objects.files` has exactly the 5 pins and all 5 match the bytes on disk |
| Same site: file census | JS = reader.js, view.js, fly.js, 3 vendor files, 3 `instr/*.mjs`; no `.map`, no symlink, no `sourceMappingURL`, `eval(`, `new Function`, `importScripts` or forbidden module name in any text file; test lint (names + markers) clean |
| Same site: index | 33 nodes, 33 objects, 0 GLB/pack tiles; 33/33 stored objects match `obj.sha256` and `obj.bytes`; manifest digest matches latest.json through the shipped `canonicalManifest`; all 33 have bake layout 2 |
| rev3/decode33.mjs: decode all 33 objects with the SHIPPED core_glue.mjs + o3e_reader.wasm, layouts 0 and 2, sha256 of each blob against research/places/r2/R2-6e_digest_map.csv column r26e | 66/66 equal, `readBlob` accepts all 66; wrong root refused (119), one flipped object byte refused (114), one flipped table byte refused (404) |
| pytest test_r24f_ship.py, test_reader_manifest.py, test_r24e0_flags.py (rev3/pytest1.log) | 14 passed, 0 skipped, 8.8 s |
| rev3/mutants.py: 22 single-guard mutants of scratch copies of reader.js, core_worker.mjs, core_glue.mjs, tile_worker.mjs against both entry points of test_reader_manifest.mjs (rev3/mutants.log); none is one of the implementer's five | 18 killed, 4 survived (F4); clean replay passed before and after |

Not run by me: test_reader2_chunks (test_default_fells), test_r24c_bake (about 500 s), test_reader1/2 stream and
profile suites, any browser, any GPU, any HTTP server. Their results below are the implementer's, read from the
handoffs, not independent evidence.

## Findings, by severity

### F1 (MEDIUM, gate wording). "No JavaScript decoder shipped" holds only when the operator asks for format 2
- DEDUCED. compiler/web/build.py:629 (`instr_format=1`) and compiler/web/__main__.py:72 (`--instr-format` default 1):
  the single-region build still writes format 1. That path stages compiler/web/facades.py:37-38 (`facade_worker.mjs`,
  `classic.mjs`, glue, tables, wasm) and, with instruction classes, compiler/web/geoms.py:34 (`geom_worker.mjs`,
  `geom_decode.mjs`, `geom_l0.mjs`, `o3i_read.mjs`), which are JavaScript geometry decoders. Facade RULES are Rust
  there too (classic.mjs:20-21 calls the core), so the facade half of O1 holds in both formats; the geometry
  decoders and the descriptor transport do not leave a format-1 site.
- DEDUCED. The format-1 facade worker compiles a wasm with no digest (classic.mjs:32-42 `legacyAssets`), and
  reader.js still carries the whole format-1 path (reader.js:292-391, 613, 1309 `S.core.why='format-1'`): a
  latest.json with only `build` and an index without `objects` is accepted with no manifest check (reader.js:110-123,
  143-145; exercised as `start({legacy:true})` in test_reader_manifest.mjs:330-333). On the shipped format-2 site
  those worker files are absent (LOCAL-MEASURED), so such a release fails with a worker error, not a JS decode.
- DEDUCED. Plan rows H1 (scan rule) and GEN-F2 (format 2 as the build default; R2-56_PLAN.md:116-117, 147) are not
  implemented: compiler/web/scan.py:615-623 checks that the 5 pinned files exist and match, and nothing rejects an
  extra `.mjs`, a format-1 block, or a decoder left in `instr/`. `lint_site` lives only in
  compiler/tests/test_r24f_ship.py:24-31 and runs on test-built sites.
- Suggest: before "reader ready" is used as the gate for anything other than the city path, either make format 2
  the default and add the inventory rule to `scan_objects` (exact `instr/` set, no other `.js/.mjs` outside the
  static list and vendor), or record that format 1 is a test-only format that must never be published.

### F2 (MEDIUM, operational; unmeasured on any real host). What a Cloudflare R2/Pages deployment can break
- DEDUCED. Reader JS is at stable site-level URLs and its pins are decorative at run time: reader.js:135-137 only
  checks that `objects.files` HAS a sha for core_glue.mjs, core_worker.mjs and the worker (my mutant X1 confirms the
  presence check is tested; nothing hashes the JS). A cached older reader.js, glue or worker mixed with a new index
  is detected only if the wasm/table digest or the `READER_ABI` constant differs. Fail-closed still holds for the
  one case that matters to O1: a stale R2-4f worker that answers with descriptors is refused (reader.js:525-528,
  mutant C killed). Needs `Cache-Control: no-cache` (or versioned URLs) for index.html, `*.js`, `*.mjs` on the host.
- DEDUCED. Publishing locally replaces the whole site (stitch_cache.py:217), but an additive upload (sync without
  delete) leaves the previous release's `instr/classic.mjs`, `geo2_decode.mjs`, `geom_decode.mjs`, `geom_l0.mjs`,
  `o3i_read.mjs` on the bucket. They would be "shipped" although nothing current imports them. The deploy step
  needs a delete of unlisted `instr/` files and a lint of the remote listing.
- DEDUCED. No `Content-Encoding: br` on `.o3i.br` (Pages default; R2 without object metadata): the reader verifies
  the stored sha and then needs `DecompressionStream('brotli')` (reader.js:305-309, 517-521). HYPOTHESIS: most
  current browsers lack that format. The error is clear and reaches the status line ("... host dropped
  Content-Encoding: br ..."), but it says "facade object" for every tile kind. With the header present the stored
  sha is skipped and root, raw length and key bind the bytes (same as REV-R28-C3B F7).
- DEDUCED. No secure context (plain http by address): `crypto.subtle` is undefined, core_glue.mjs:20 throws a
  TypeError inside `verifyManifest` (reader.js:132, outside the `unavailable()` wrapper), and the user sees
  "Could not load: Cannot read properties of undefined (reading 'digest')". Fail-closed, not a clear message.
  One guard (`if(!globalThis.crypto?.subtle)throw Error('this map needs https')`) would fix it. REV-R28-C3B F9, open.
- DEDUCED. `.mjs` served with a non-JavaScript MIME type: the glue import fails and is reported as "reader core
  unavailable: ..." (reader.js:127-131), the worker as "tile worker: failed" (reader.js:485). Clear enough. The wasm
  MIME type does not matter (compiled from checked bytes, core_glue.mjs:32-45).
- DEDUCED. A worker that never answers `init` has no timeout (reader.js:465-497): the page stays on "Loading" with
  no error. Fail-closed, silent.
- All of this is the "browser checks owed" item of both commits. Until one real-browser run over HTTPS with the
  production headers is recorded, R2-9's visible-message claim is LOCAL-MEASURED only in a Node simulation.

### F3 (LOW, tests). The lint is sound for today's files and blind to four shapes
- LOCAL-MEASURED. Every JavaScript decoder in compiler/instr/js carries at least one marker, so a renamed copy of
  any of them is caught (facade_expand, facade_quant, o3i_facade, o3i_read, geo2_decode, geom_decode, geom_l0,
  legacy_tile_worker, oracle_tile, geom_worker). classic.mjs and facade_worker.mjs have no marker and are caught by
  name only; both are transport, not rules.
- DEDUCED (test_r24f_ship.py:24-31). Not seen: an identifier-renaming minified bundle; content in `.map`, `.json`,
  `.txt`, extension-less or compressed files; a decoder with none of the 15 names (o3a.mjs, 295 lines, has none).
  The three negative fixtures (test_r24f_ship.py:34-41) all use facade_expand.mjs, so the geometry markers
  (`decodeGeo2`, `decodeGeom`, `hgrdMeshes`, `readO3I`, `gpuMesh`) have no fail-first witness.
- DEDUCED. `EXPECTED` pins the `instr/` directory exactly (test_r24f_ship.py:46-47); JS added at the site root or
  under vendor/ is covered by markers only.

### F4 (LOW, tests). 4 of my 22 mutants pass test_reader_manifest; all four are second-line checks behind the verified core
- LOCAL-MEASURED (rev3/mutants.log). Survived in that one file: D (reader.js:537 blob level/chunk limit/flags against
  the index), E (reader.js:535 layout consistency), Q (core_worker.mjs `unsupported` refusal for `fq=0`/WebGL1),
  Z (core_glue.mjs:298 blob ABI field). The implementer reports Q and layout cases in test_r24c_bake, which I did
  not run; D and Z have no witness that I found. HYPOTHESIS: unreachable with the pinned wasm; they guard a future
  core/glue mismatch, which is exactly the mixed-cache case of F2.
- Killed, for the record: pool activation with a `core:false` worker, stored-object digest, descriptor/fallback
  reply, downgraded pointer, frame and table acknowledgements, glue ABI, tables pin, raw size, GLB digest, pin
  presence, placement preflight, swallowed table-install failure, material digest, wasm ABI export, worker name,
  digest compare, empty entry module. No vacuous assertion found among the ones I exercised.

### F5 (LOW). Leftover switches and dead paths in the shipped files
- DEDUCED. `?core=` is gone (no `'core'` query read in reader.js; LOCAL-MEASURED by grep). `?bake=0` (reader.js:48)
  still selects Rust layout 0, and `?fq=0` (reader.js:284) makes every job fail as "unsupported": both stay in Rust
  or fail, neither reaches JS decoding.
- DEDUCED. `?coreinject=<n>` is honoured in production (reader.js:1307, core_worker.mjs `inject`): a test hook
  that fails the n-th job of each worker. Self-inflicted only, fail-closed; should be behind the fly/test harness.
- DEDUCED. core_worker.mjs keeps `warmfac` and a lazy `fetch(source.tablesUrl)` with no JS digest (core_worker.mjs
  9-16). Format 2 never sends `tablesUrl` (reader.js:487) and Rust still checks the table pin, so it is dead, not
  open. reader.js:1-13 and 282-283 comments still describe the pre-R2-9 reader.
- DEDUCED. After a worker `onerror` the pending jobs are rejected but `w.busy` is not decremented and the worker
  stays in the pool (reader.js:485-486): tiles routed to it can wait for ever. Availability only.
- DEDUCED. vendor/GLTFLoader.js (103 KB) ships and is constructed at reader.js:152 although the Fells release has
  0 GLB tiles (LOCAL-MEASURED). It is the baked-geometry path, not facade code; relevant to the hosting gate, not O1.

### F6 (INFO). What "33 Fells tiles decode byte-identically" means
- LOCAL-MEASURED. True as "identical to the pinned Rust outputs": the CSV columns are r26d and r26e, both Rust
  runs. It is a regression pin, not a fresh comparison with the JavaScript oracle; equality with the JS expander
  rests on the earlier R2-6d/6e work. I reproduced 66/66 on the fresh site's own objects with the shipped files.

### F7 (INFO). Earlier reviews
- LOCAL-MEASURED. REV-R28-C3B F6 to F9 are carried as open in handoffs/C-3c-1.md:157-165 and again as residuals in
  handoffs/R2-9-1.md:311-317; `grep` finds no mention of them in PROJECT_STATE.md or TASKS.md. Content still
  accurate: F7 (stored sha skipped under Content-Encoding br) is now reader.js:517-521, F8 (unbounded brotli
  fallback buffer) reader.js:305-309 with the size check after it at 522, F9 core_glue.mjs:20. The line numbers in
  REV-R28-C3B are stale; the findings are not. REV-CITY-1 F9 (one canonical form implementation) is closed by the
  shared vectors (test_reader_manifest.py:19-34 and the Rust side per 71345ca; Rust side not re-run here).
- No regression found against either review.

## What I tried to break and could not (DEDUCED from source unless marked)
- Integrity after use: wasm and tables are hashed before `WebAssembly.compile` (core_glue.mjs:32-45; mutant AA
  killed), the same checked buffers go to every worker (reader.js:487), each worker must acknowledge frame and
  table sha before the pool is active (reader.js:474-480; mutants G, P, A killed).
- Partial init / mixed pool: one failed worker rejects and terminates the whole pool and the rejected promise is
  kept (reader.js:488-496); `start()` never reaches `requestAnimationFrame` (reader.js:1308, 1339-1340).
- Per-job faults: a non-blob reply, a `fallback` field, a bad blob, a wrong key/frame/root each fail that tile only
  and build nothing (LOCAL-MEASURED through the killed mutants and the clean run).
- Swallowed exceptions: the only silent catches on the format-2 path are the early materials fetch
  (reader.js:116, refetched and digest-checked) and `warmfac` (dead).

## Not verified (insufficient evidence)
- Any browser behaviour: module workers, WebCrypto, Brotli content decoding, HTTP caching, status line visibility,
  pixels, picking, GPU upload. The R2-8 host on this HEAD. The implementer's 5 mutants and the 500 s bake suite.
- Whether `DecompressionStream('brotli')` exists in the browsers the owner cares about.

## Conditions for a plain ACCEPT
1. One recorded real-browser run over HTTPS with the intended host headers, including the two failure cases
   (no Content-Encoding, stale cached `instr/` file) showing a readable message (F2).
2. F1 decided and written down (format 2 default plus scan inventory rule, or format 1 declared test-only).
3. The secure-context guard and a deploy rule that deletes unlisted `instr/` files (F2).
