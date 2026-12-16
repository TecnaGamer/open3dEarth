# R2-4a review (uncommitted slice: raw facade packer, `o3e_tile_add_raw`, ABI 3)

- Task: R2-4a-review. Role: reviewer (read-only). Model: Fable 5.2. Date: 2026-12-16.
- Reviewed: working tree on top of 8bff5da: `native/o3e-reader/src/{abi,pack,tile,error}.rs`, `src/bin/r2_blob.rs`,
  `compiler/instr/js/core_glue.mjs`, `compiler/tests/test_r24a_facade.{py,mjs}`, `research/places/r2/R2-4a_NOTES.md`,
  `handoffs/R2-4a-1.md`. Spec: `research/places/r2/R2-4_DESIGN.md` 1.4, 2.3, 4.2, 4.3, 9, 10.
- All commands: `nice -n 19 taskset -c 15`, cargo `--offline --locked -j1`, target dir
  `/tmp/claude-1000/r2-4a-review-target`. No network, no GPU, no edits to the working tree.

## Verdict: CHANGES-REQUIRED

The Rust slice itself meets criterion 4a. The verdict is CHANGES-REQUIRED only because moving the export to ABI 3
left two existing gate scripts on ABI 2, so `compiler/tests/test_reader_core_r2.py` is red in this tree
(2 failed, 5 passed). Both fixes are one-line fixture updates.

### Must-fix (exact)

1. `compiler/instr/js/r2_digest.mjs:15`: `assert.equal(version, 2, "reader ABI mismatch")` must expect 3.
   LOCAL-MEASURED: `test_reader` fails with `3 !== 2`.
2. `compiler/instr/js/r2_tile_test.mjs:15`: the wrong-version fixture list `[1,3]` must no longer contain 3
   (use `[1,2]` or `[2,4]`). LOCAL-MEASURED: `test_tile_abi` fails with "Missing expected exception", because a
   module exporting version 3 is now accepted by `instantiate`.
3. After 1 and 2, rerun `compiler/tests/test_reader_core_r2.py` and require 7 passed. I did not verify that these
   are the only stale spots in the two scripts: each stops at its first assertion.

## Evidence per review item

### 1. T-A1 compares against the independent JS reference: confirmed
- LOCAL-MEASURED: `node compiler/tests/test_r24a_facade.mjs <wasm> <r2_blob> <site>` printed
  `count 1790, floats 874, digest cceaef73726e0e26f8e37f362135eefdf0d1b2704a5b2213557df160d2dcb333`.
- DEDUCED from the test source: the expected side is `quantise()` from `compiler/instr/js/facade_quant.mjs`
  (committed in 1d7c2a9, not modified in this tree) applied to meshes expanded by the JS `decodeTileObject`.
  The actual side is the blob made by wasm `o3e_tile_add_raw`. `compare()` checks per draw: src, material name,
  `lo` x3 and `step` (strict `deepEqual`, so -0 and +0 differ), format 7 or 3, index width, vertex and index
  counts, the pos, nrm and uv bytes, and every index value after rebasing. Rust is not compared with itself.
- Additional independent anchors in the same run: each of the 33 blob hashes equals `R2-3b_tiles.csv` (written
  before this slice), equals the packed control (JS quantise fed through `add_packed`), and equals native
  `r2_blob --raw`.
- Fail-first: the test substitutes another two-part mesh through the real `add_raw` and requires
  `T-A1 frame` to fail.

### 2. ABI 3 additions
- Descriptor lengths (the old "descriptor has no byte lengths" concern): resolved for raw input. Every array
  must be a live `o3e_alloc` allocation whose pointer AND length equal the length derived from the counts
  (`Inputs::input`). On wasm32 the descriptor itself must be a live 40-byte allocation, so a dangling or
  truncated descriptor gives 601 instead of a trap (tested with 0 and 0xfffffff0).
- Counts: `nv` 0 or above 1<<20, `ni` 0, not a multiple of 3 or above 3<<20, name above 255, non-null runs or
  `n_runs != 0` all give 209 before any pointer is read. `product()` guards the multiplications.
- Unsafe blocks: the four casts to `[f32;3]`, `[f32;2]`, `[u32;3]` are sound. `o3e_alloc` aligns to 8, lengths
  are exact (`ni % 3 == 0`), every bit pattern is valid, and the borrow cannot outlive the synchronous call.
  `read_unaligned` on the descriptor is covered by the live check on wasm32. On native it stays a caller
  precondition (documented).
- `trait Inputs`: a pure move of `input()` with no behaviour change. `add_packed` goes through the same `add`
  helper as before.
- Error 209 `RawInput`: matches DESIGN 1.4 and the 2.3 row "Non-finite or out-of-range raw input: 209; no blob".
  207 and 208 are correctly absent (R2-4b).
- Panics: the workspace has `overflow-checks` on, so I read every arithmetic site in the new code. All use
  checked, wrapping or saturating forms, every slice access is `.get()`, and scratch is allocated with fallible
  reserves. I found no panic path. The 12 fault fixtures ran with 0 traps.
- Fault behaviour: `add` swaps the state to `Failed` before the call, so any error poisons the handle.
  LOCAL-MEASURED by the fixtures: finish gives 601, blob length 0, free succeeds, the stale handle gives 601 on
  the next generation. A second add on the same handle appends further draws with consecutive `src`. There is
  no id to collide.
- Weld probe cap plus overflow map: first-occurrence identity holds, because slots are never deleted. A key
  that overflowed once always overflows, and a key stored in a slot is always found within 32 probes.

### 3. Layout 0 untouched: confirmed
- LOCAL-MEASURED: `cargo test --offline --release --features harness` native: all pass (12 tests).
- LOCAL-MEASURED: wasm32 target is installed. `cargo build --release --target wasm32-unknown-unknown` succeeds.
  The existing suite ran the wasm32 unit tests through the node runner (pass) and `test_tile_blobs` passed,
  which is the 33 layout-0 digests through the production `add_packed` path with the ABI-3 glue.
- LOCAL-MEASURED: clippy `--all-targets -D warnings` native: clean. I did not run clippy for wasm32.
- `out.rs` is not in the diff. The blob header `abi` stays 2 and `readBlob` still requires 2.

### 4. Mutants: 5 of 12 re-run on a scratch copy, all killed by the stated detector
Scratch copy at `/tmp/claude-1000/r2-4a-review-target/scratch`; the working tree was never mutated. The clean
control passed in mutant mode.

| Mutant | Stated detector | Observed |
|---|---|---|
| Mesh-wide UV minima | draw count 58 vs 92 | `58 !== 92` |
| Float part before half | T-A1 frame 0 | `T-A1 frame 0` |
| Binary16 midpoint always up | T-A1 UV 0 | `T-A1 uv 0` |
| 2 mm check raised to 2000 mm | 1000 m fixture accepted | `0 !== 209` on `position[6]=1000` |
| Zero vector instead of +Y | T-A1 nrm 0 | `T-A1 nrm 0` |

### 5. Timing claim 0.0774 x JS
- Method is sound for the gate. Timed on the wasm side: only the `o3e_tile_add_raw` calls. Timed on the JS
  side: the whole `quantise(t.meshes)` call. Excluded on both sides: expansion, staging copies, begin, finish
  and validation. Each side is warmed once on one tile, the order alternates per tile, and `compare()` runs on
  the timed output of every tile, so both sides produce the same bytes while timed.
- LOCAL-MEASURED (my single rerun, load 1.65): js 5821 ms, wasm 305 ms, ratio 0.052. The handoff has js 4037 ms,
  wasm 312 ms, ratio 0.0774. The wasm side repeats within 3%; the JS side moved 44% between the two runs.
  So "<= 0.4" passes with a margin of 5x or more, but the point value 0.0774 is not reproducible to two digits.
  Quote it as "about 0.05 to 0.08".
- Caveats: one pass, JS mostly cold and pinned to one niced core, where its GC shares the core. This is the
  quantise stage only. The raw path will add a larger staging copy (f32 input, about 8 MB on the largest tile)
  that the ratio does not include. The handoff already says it is not an end-to-end number.

### 6. What a Fells-only pass does not show
LOCAL-MEASURED over the 33 Fells tiles (JS expansion):

| Quantity | Fells maximum | Cap | Headroom |
|---|---|---|---|
| Raw vertices per tile (tile 2_1_1) | 216,161 | 1,048,576 cumulative | 4.9x |
| Raw indices per tile | 312,897 | 3,145,728 cumulative | 10x |
| Largest single mesh | 77,066 vertices, 115,926 indices | same caps | large |
| Draws per tile | 123 | 65,536 | large |
| Largest draw extent | 159.86 m | about 262 m (2 mm check) | 1.64x |

- The u32 index path is exercised (one draw has 77,051 vertices). No size is hard-coded to Fells.
- Residual: the raw path counts the tile budget in vertices BEFORE welding, `add_packed` counts them after
  (Fells: 216,161 against 195,916). The refusal codes also differ (209 against 312 Budget).
- Residual (ESTIMATE, no Maryland data measured): Fells is rowhouses. A dense downtown tile could approach the
  4.9x vertex headroom. A facade draw longer than about 262 m (a long terminal or mall) is a hard 209 here,
  while the JS `quantise` still returns a mesh and only the build-time `quant_check` refuses it. Measure both
  maxima on the first non-Fells build before the glue relies on `add_raw`.
- Residual: normal length is `sqrt(x*x+y*y+z*z)` in f64 against V8 `Math.hypot`. They can differ in the last
  bit. Fells shows no difference and an exact tie needs an input within about 1e-14 of a rounding boundary.
  The handoff states this.
- Residual: `add_raw` has no "half floats not allowed" mode (`quantise` has `half:false`). The glue must keep
  refusing the core when `msg.half === false`, as `core_worker.mjs` already does for WebGL1.

### 7. Old cached JS against the new wasm: clean
DEDUCED from `core_glue.mjs`, `core_worker.mjs` and `reader.js`: an ABI-2 `core_glue.mjs` meeting the ABI-3
wasm throws `CoreError(601,"abi")` inside `instantiate`. The worker's `init` catches it and posts
`ready {core:false, why:"abi"}`. The reader sets `S.core.why = "abi"`. Every tile then takes the JS path with
`fallback {code:601, stage:"abi"}`. The reverse mix (new glue, old wasm) gives the same reason. Nothing reaches
`o3e_tile_begin` with a version-2 header, so the begin rejection (601 at offset 0) is a second line only. Not
run in a browser.

## Other notes
- Production JS still calls `add_packed` with the JS quantise. This slice changes no production behaviour
  beyond the version number. That matches DESIGN 4.2.
- `compiler/tests/test_r24a_facade.py` defaults `CARGO_TARGET_DIR` to the implementer's
  `/tmp/claude-1000/r24a-target`. `test_reader_core_r2.py` uses a pytest work directory instead. Cosmetic.
- `compiler/real/regions/fellspoint_place3_ground13r.json` is untracked and not part of this slice. Keep it out
  of the R2-4a commit.
- Not checked: clippy on wasm32, induced out-of-memory, any browser run, any tile outside Fells.
