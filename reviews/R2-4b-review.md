# R2-4b review (layout 2: class frame, 64 B chunk record, max_groups, codes 207-209)

- TASK: R2-4b-review. Role: reviewer (read-only). Model: Claude Fable 5.2. Date: 2026-12-16, 1:45 PM EST.
- Scope: uncommitted slice on top of b8877c8 (12 modified files, frame_check.mjs, test_r24b_frame.{py,mjs},
  R2-4b_NOTES.md, handoffs/R2-4b-1.md). Spec: R2-4_DESIGN.md 1.2, 1.4, 1.6, 2, 3.5, 4.2, 4.3, 9, 10.
- Method: sources copied to /tmp/claude-1000/r2-4b-review/{clean,mut,base}; builds offline, `nice -n 19 taskset -c 15`,
  target /tmp/claude-1000/r2-4b-review-target. Working tree never modified (18 status lines before and after).

## Verdict: CHANGES-REQUIRED

The Rust core, the blob layout and the test driver are sound and every acceptance number reproduces. One must-fix
is outside the core: the new frame budget is wired into the production build gates as an uncaught refusal, and the
budget cannot be met by a full-size L0 or L1 tile of any site larger than Fells.

## Must-fix

**M1. Build gates refuse every site with a full L1 or L0 tile, with layout 2 still opt-in and unshipped.**
- LOCAL-MEASURED: `checkFrame(0, 1, <512 m class>)` throws `208 frame over budget ... max_err_um 3907, limit 3100`;
  `checkFrame(0, 0, <2048 m class>)` gives 15625 um. 400 m at L1 passes (3052), 128 m and 160 m at L2 pass.
- DEDUCED: the tile grid is 2048 m at L0, 512 m at L1, 128 m at L2 (index.json origins `[-2048,..]`, `[-512,..]`,
  `[-128,..]` for index -1). Fells passes only because the area (about 500 x 760 m) is cut at the origin into
  pieces of at most 257 x 380 m. The design text "a place with L0 tiles wider than 406 m fails" (1.2) describes
  every place that fills one L1 tile.
- DEDUCED: `geom_check.mjs` and `quant_check.mjs` now call `checkFrame` unconditionally and it throws. These
  scripts are the production gates (`compiler/web/geoms.py:262`, `compiler/web/facades.py:207`). A site that built
  at b8877c8 and has an L1 class wider than about 404 m now fails the build although the shipped reader path is
  layout 0 (glue refuses `layout != 0`). In geoms.py the throw leaves stdout empty, so the message is
  "geometry identity check failed to run: <last stderr line>", not a budget message.
- Required: (a) in both gates make the layout-2 frame result report-only (keep `frames` in the report, add an
  over-budget flag) or put the refusal behind an explicit option that the default site build does not set; no
  uncaught throw; (b) a test with a synthetic 512 m L1 GEO2 object showing the default build gate passes and the
  report flags the frame; (c) a coordinator decision on D2 for full-size L0/L1 tiles before R2-4c (per-tile
  layout-0 fallback on 208, level-scaled budget, or sub-tile frames). The 3.1 mm value itself is not weakened by (a).

## Checks requested

1. **T-B1..T-B8 (LOCAL-MEASURED, reproduced on a clean build of the slice).** Full driver exit 0 in 32 s: 2,251
   draws, GPU bytes 80,507,314, 33 native = wasm32 hashes under key (5b04c17b6c86582b, 3, 2, 524288, 24), map
   d57edab3...; T-A1 driver on the same build: layout-0 map cceaef73..., 874 float draws. `cargo test --offline
   --locked --features harness` native: 14 passed, 0 failed (includes `measured_budgets`, `shared_ties_clamp_and_snap`).
   - T-B1 expected side is the JS reference: `frame_check.classFrame` + `gpuMesh(..., frame)` / `quantise(..., {frame})`;
     no Rust output feeds the expectation. Position, normal, uv, index bytes, `lo`/`step` bits, material, fmt compared
     per draw for both caps. `step` is `max(...)/QMAX` (`* stepScale` = 1 in `part()`).
   - T-B2: normals, uvs, indices minus base, counts, class, src, material compared against the layout-0 blob of the
     same build; chunk shapes equal at cap 0. T-B7: cap 24 enforced by the parser on all tiles; 25-draw fixture gives
     [25], 25 x [1], [24, 1].
   - T-B5: K5 and K6 per axis over every vertex of every (tile, class) at cap 24; grid check on every frame;
     fail-first on layout 0 (0_0_-1 height grid, with a real shared-xyz seam). T-B6: old ratio 1.15 > 1.05 recorded.
   - T-B8 error table: measured over all vertices of all 61 (tile, class) frames of all 33 tiles; the Rust
     `max_err_um` is asserted equal to the JS value per frame. Recomputed maxima: L0 GEO2 3071 (0_-1_0), L0 HGRD
     2808, L1 2993, L2 GEO2 1198, facades 1222. 0_0_-1 is included (2919 / 2799, ratio 1.15).
   - Margin at L0 (29 um): robust between targets. The formula is f64 with one explicit f32 cast, no fused
     operations; JS (V8), x86_64 and wasm32 agree bit for bit (frame records are inside the hashed blob). DEDUCED
     caveat: 15 um of the 3071 is the f32 rounding term, and the margin is smaller than one f32 ulp at 256-512 m
     (30.5 um). The number is a statement about the reference formula, not about GPU arithmetic (same as layout 0).
2. **Frame and snap.** One frame per present class, classes ascending, every draw bit-equal to its frame (parser).
   `lo` snapped by `floor(x*1000)/1000` for facades; geometry uses exact millimetre quanta (`q_um != 1000` is refused
   with Position, not 208). Chunk box = union of draw boxes, verified by recomputation over chunk vertices. Refusal:
   207 before the descriptor is read, 208 at finish, 209 for non-finite raw input; failed handles expose no blob and
   the same wasm instance packs layout 0 afterwards. **The reader fall-back to layout 0 does not exist in this
   slice** (reader.js untouched, glue refuses layout 2): it belongs to R2-4c and is untested here.
3. **Layout 0.** Bytes unchanged (map cceaef73... on the new build, native and wasm32). No stale ABI literal found
   in compiler/instr/js, compiler/tests, tools/native, native_bridge.py (`ABI_VERSION = 2` there is the separate
   o3e-core crate; `h.abi===2` in `readBlob` is the layout-0 wire version). `first_run`/`n_runs` written zero and
   refused when nonzero. All offsets multiples of 8, records 48/64/88 B, u64 radius 8-aligned, every write explicit LE.
4. **Invalid fixtures.** Two frames in a class, chunk box edit, nonzero run fields, abi 2 header, bad frame index,
   `feat_off`, NaN step: all refused; a layout-2 blob is refused by `readBlob`.
5. **Mutants (LOCAL-MEASURED, scratch copy, one substitution each, both targets rebuilt).** 8 of 8 killed by the
   stated test: no floor snap (T-B5 grid), chunk box from first draw (T-B2 bounds), cap + 1 (parser cap), L0 budget
   at L2 (T-B8 finish), packed guard removed (T-B8 add), facade error discarded (T-B6 single rounding), draw `lo`
   left local (T-B2 draw frame), round half down (T-B5 tie).
6. **Nine R1 paired simulations.** Harness artifact. The coordinator's run at /tmp/r4b.out is 151 passed, 2 skipped,
   exit 0 without the preload; the same symptom is recorded in R2-3gi-1.md and R2-3j-1.md; the simulations do not
   load the Rust core.
7. **Timing.** Method sound for the "not above R2-4a + 2 ms" gate (same driver, alternating order, 100 samples per
   side, JS expansion outside the timer). Reproduced against my own b8877c8 build: 23.34 -> 22.62 ms (-0.73) and
   23.33 -> 22.61 ms (-0.72); same binary layout 0 against layout 2: -0.92 ms. No dispersion is reported, so only
   "within the limit" is supported, not a speed-up claim.
8. **Fells-only artifacts.** M1 above. Also: the L2 limit (about 262 m) is met by 128 m tiles with overhang (Fells
   max 160 m), so L2 generalises; the frozen map digest and the counts 2251 / 80,507,314 / 33 are Fells pins by design.

## Residuals (not blocking)

- R1. The layout-2 validator lives only in the test (`parse` in test_r24b_frame.mjs). R2-4c must move it to the
  production parser and rerun the four invalid fixtures there, with the 208 fall-back.
- R2. Eight corrupt-blob edits use `assert.throws` without a matcher; a wrong failure reason would pass.
- R3. Run gaps and overlaps are covered only as "any nonzero run field" until R2-4e.
- R4. wasm32 `cargo test` was not run by me (no runner); wasm32 equality rests on the driver's 33 + 33 digests.
- R5. Layout 2 refuses geometry whose quantum is not 1000 um with a Position code; both gates throw on it.
