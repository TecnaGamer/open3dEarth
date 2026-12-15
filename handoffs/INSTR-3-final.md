# INSTR-3 final hand-off (2026-12-15): facades from instruction objects in the browser reader

Design, every number and residual: research/places/instr3/DESIGN_NOTES.md (labels per AGENTS.md). Nothing committed or
published; no download. Own processes stopped at the end.

## Done (code; additive, opt-in)
- compiler/web/facades.py (new): the facade step of a site build. Truth dump pinned to the level (layout identity), facade
  materials dropped from L2 only if the emitter is their sole writer (per-material count + area), one O3I object per L2
  tile (FACD/BSHL/FMAT critical, IDS ancillary, raw chunks) brotli-11 as a whole (`f/2_<x>_<y>.o3i.br`), identity check
  against the generator (facade_check.mjs) and quantisation budget check (quant_check.mjs) on the published bytes.
- compiler/web/build.py: `build_site(..., facade_truth=None)` / CLI `--facade-truth`; objects enter the build id; index
  nodes get `fac` {file, root, bytes, raw, origin, gpu}, bbox grown; index `facades` block + `requires`; dropped facade
  triangles still feed LookMean (L0/L1 massing colour unchanged). Refused with privacy_zone on / generic core.
- compiler/web/scan.py: `scan_facades` (brotli, container, root/sizes vs index, allowed/critical types, keyed to its tile,
  denylist text + public-text on decoded records, pinned tables, orphans; zone optional); `.mjs` files text-scanned.
- compiler/web/serve.py: `*.br` served whole with `Content-Encoding: br`; `--no-br` for the fallback test.
- compiler/web/static/reader.js: facade worker pool (<= 4 module workers), magic check + brotli DecompressionStream
  fallback (absent in Chrome 157 -> fail closed), `requires` check, quantised geometry, `?fq=0` Float32 comparison,
  `O3E_STATS.gpu()` / `.shot()`, errors stay in the status line.
- compiler/instr/js (new): o3i_read.mjs (browser container reader), facade_quant.mjs, facade_worker.mjs, quant_check.mjs,
  br.mjs, quant_stats.mjs (analysis); facade_check.mjs takes several `--file` and `.br`.
- compiler/tests/test_instr3.py (new). Data scripts: <data>/instr3/{run_dump.sh, site.sh, tests.sh}.

## Evidence (LOCAL-MEASURED; details in DESIGN_NOTES 7)
- Site (<data>/instr3/site, build bbc79b6e81c2217f, deterministic): served 20.62 MB vs WEB-5 40.33 MB (-49 %); L2 28.49 MB ->
  7.52 MB tiles + 1.14 MB facade objects (24 objects, brotli-11, raw 3.53 MB). Estimate was 33 -> ~14 MB (other baseline).
- Identity: 1,177/1,177 buildings equivalent to the generator (0 decision diffs, detail 0.073 mm, wall area <= 5e-4); the
  emitter is the sole writer of its 149 materials (1,706,247 triangles); the reader draws 1,638,235 (-4 %, 1 mm shell slivers).
- Quantisation: 127.8 MB f32 -> 62.7 MB (max 1.22 mm, 0.37 deg, uv 4.88e-4 = budget); ~40 MB NOT reached (baked facades
  were already ~74.8 MB quantised: -16 %). Per tile node: expand median 81 ms, quantise median 98 ms.
- Browser (Chrome 157): native br decoded; Pendry 9.03 vs 11.35 MB, first frame 51-72 vs 54 ms, view complete 0.68-0.87 vs
  0.24 s, facade GPU 8.67 MB (f32 18.0 MB); Street 1 6.93 vs 12.92 MB, all-mesh GPU 30.1 vs 33.6 MB; overview
  pixel-identical; Pendry 0.28 % px differ > 24 (edges), PSNR 42.3 dB; fps at display cap both. No brotli
  DecompressionStream in Chrome 157: a host dropping the encoding fails closed (tested with serve.py --no-br).
- Shots: research/places/instr3/shots/01-09 (Pendry baked / quantised / float32 + diff mask, overview baked / INSTR-3,
  Street 1 baked / quantised + diff mask).
- Flags-off: build id 0f8838ac77c1fd03 = WEB-5; only reader.js differs.
- Tests (<data>/instr3/tests.sh, log tests.log): test_instr3 20 OK (fail-first: tampered brotli stream, tampered payload,
  swapped object, orphan, unknown critical chunk, denylisted text, changed tables, browser reader tamper/wrong root,
  expansion mismatch (2 mm window), dump of another level, foreign/missing facade triangles, coarse position quantum,
  half-float uvs over budget, missing logo still refuses); test_web1 19, test_web2_edge 13, test_web2_chunks 10,
  test_web3_jobs 18, test_web3_seed 12 (1 expected failure), test_web3_zone 21, test_web4 16, test_web5 17,
  test_instr1 20, test_instr2 14, test_attr4 10: OK; test_rules_coverage 22 passed. check_public_text clean.
- Not touched: adapter, compiler/real, verify, rules registry, export_package, attribution, terms.
- Data: <data>/instr3/truth (265 MB, cache: deletable, rebuilt by run_dump.sh in ~4 min; needed by the real-data tests),
  site (31 MB), shots_raw (27 MB PNG behind the pixel statistics). Intermediates deleted.

## Continuation
1. Owner: hosting checks (DESIGN_NOTES 6). 2. Adapter opt-in shell export to replace the truth dump. 3. If the GPU target
matters: octahedral normals / instancing (DESIGN_NOTES 7.3). 4. Wire facades into chunks.stitch for the city build.
5. Parametric roads/roofs/ground (owner's next size lever).

## Owner questions
1. GPU memory: accept 62.7 MB for Fells facades (-16 % vs baked) or spend a task on octahedral normals / instancing to
   approach 40 MB (default: accept; next size lever is parametric roads/roofs/ground).
2. View complete at street level is 0.7-0.95 s (expansion) vs 0.24 s baked: acceptable for the demo? (default yes)
3. At hosting setup: confirm R2 serves `.o3i.br` with `Content-Encoding: br` (DESIGN_NOTES 6), else serve them uncompressed.
