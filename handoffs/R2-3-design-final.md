# R2-3-design final hand-off (2026-12-15, 10:35 PM EST). Designer. Nothing committed. No browser, no GPU, no build run.

Written: research/places/r2/R2-3_DESIGN.md (design note + interface spec), research/places/r2/R2-3_RUN_PLAN.md (GPU
window, M1), this file. No other file touched.

## Done
- Blob `O3TO` (abi 2): 64-byte header, names, 40-byte chunk records, 88-byte draw records, per-chunk arenas
  (pos / nrm / uv / index), 8-byte alignment, chunk rules (512 KB, 65,535 vertices, class and format cuts,
  oversize counter), host-side structural validation, error model.
- ABI 2: `o3e_tile_begin` / `o3e_tile_add_packed` / `o3e_tile_finish` / blob / free; chunk-set rules as codes 200-206.
- core_glue.mjs and core_worker.mjs protocol (superset of tile_worker.mjs), serial jobs, cancel check points,
  trap handling, per-tile fallback to the JS path inside the same worker, memory ownership, format-1 handling.
- reader.js diff plan with the exact three r147 calls; Codex / reader.js split; tests (T-C, T-W, T-R), fail-first
  list, about 30 mutants, acceptance table; risks and 7 decisions.

## Evidence
- LOCAL-MEASURED (string searches in `<data>/instr5/site/vendor/three.min.js`, revision 147): GL buffers keyed by
  the attribute object and created with `bufferData(target, array, usage)`; vertex array per (geometry, program,
  wireframe); `Float16BufferAttribute` constructor copies (`new Uint16Array(t)`); half-float chosen by the
  `isFloat16BufferAttribute` flag; `computeBoundingSphere` only when `boundingSphere === null`.
- Everything else is DEDUCED or ESTIMATE from the R1 GPU run and DESIGN.md; labelled in the note.

## Findings the coordinator should not miss
1. DESIGN.md 2.5's "one geometry with groups per chunk" is not buildable with today's formats (per-draw `lo`/`step`
   = per-draw matrix). The design shares GPU buffers per chunk but keeps one geometry + mesh + vertex array per
   draw. `bufferData` calls drop about tenfold; objects per L2 tile do NOT drop to 8.
2. So the "<= 3 ms per L2 tile" line is at risk (ESTIMATE 2.5-4 ms if per-buffer work dominates, 5-6.5 ms if bytes
   dominate). The "<= 1 ms per unit" line is the robust one. Criteria were not lowered.
3. Blob indices are chunk-relative: "byte-identical" holds for vertex data; indices are equal after subtracting
   `vtx_base`.
4. Today's reader copies every half-float uv array on the main thread through `Float16BufferAttribute`.

## Assumptions (unverified)
- `geometry.dispose()` deletes shared attribute buffers (r147 `WebGLGeometries`, from memory): test T-R6 + M1 counters.
- The shadow pass does not call `onBeforeRender` in r147 (reason a shared geometry with per-mesh draw range was
  rejected): from memory.
- Chromium coarsens `performance.now()` to 100 us without cross-origin isolation: from memory.
- A compiled `WebAssembly.Module` can be posted to module workers (R2-0 acceptance listed it; not re-checked).
- 7-10 chunks per median L2 tile and `n_oversize` = 0 on Fells: estimates until T-C3 runs.

## Open questions (decisions 1-7 in R2-3_DESIGN.md section 6)
Chunk path accepted? What if 3 ms fails (carry to R2-7 or per-chunk quantisation)? ABI 2 three-call shape (DESIGN.md
2.4/2.5 and DECISIONS are coordinator-owned and now out of date)? Wait for the module before worker init? Keep the
CPU copy? Run M1's control arm in an early short window before Codex starts on reader.js? One-line export in
tile_worker.mjs?

## Failed attempts
None (design only). Rejected alternatives are in the note: sparse material arrays with groups, a JS blob writer,
a second fallback worker pool, a CRC in the blob.

## Remaining steps / exact continuation
1. Coordinator: decide 1-7; edit DESIGN.md 2.4, 2.5, 6 (row R2-3) and DECISIONS accordingly.
2. Optional early window: profile patch only (RUN_PLAN section 3), then RUN_PLAN step 2.
3. Codex: Rust (`out.rs`, `tile.rs`, `abi.rs`, codes 200-206), then core_glue.mjs, core_worker.mjs,
   r2_tile_dump.mjs, tests T-C and T-W with fail-first evidence and the mutant table.
4. reader.js chunk path per section 4.3, sim.cjs extension, tests T-R; Fable reviews (read-only).
5. Implementer delivers research/places/r2/tools/{gen_plans_r2.py, analyse_r2.mjs, make_site_r2.sh}; coordinator
   runs R2-3_RUN_PLAN.md in a granted window and applies its section 5.
