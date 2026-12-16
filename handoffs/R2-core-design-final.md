# R2-core-design final hand-off (2026-12-15, 9:30 PM EST). Nothing committed. No production code. No browser, no GPU.

Written: research/places/r2/DESIGN.md (464 lines), this file. Nothing else in the repo was touched.
Untracked files seen that are NOT mine (another task): compiler/instr/js/bench_browser_*.mjs,
compiler/tests/test_r0bench_browser.py, research/places/r0/wasm_browser/ (looks like the R0 browser-benchmark
residual; DESIGN slice R2-0 lists that benchmark, so it may already be covered).

## Done
1. Breakdown of the main-thread streaming work (DESIGN 1): per unit type from the R1 GPU run, per tile from a new node
   measurement, classification main thread vs worker, minimum per tile (ESTIMATE).
2. Core crate design `native/o3e-reader` (DESIGN 2): invariants, owners, modules, ABI, output blob, facade element
   stream / rectangle records / levels, determinism rules, arithmetic policy, error model, versioning, failure cases.
3. Risks (DESIGN 3), what replaces what (4), test strategy (5), slices R2-0..R2-9 with acceptance and families (6),
   self-review (7), decisions (8).

## Evidence
- Quoted (LOCAL-MEASURED, R1 GPU run, research/places/r1/results/analysis_r1_rhead.json, sms=1.5, street 30):
  tex 206 units x 0.71 ms = 146 ms (44 %), build 2,284 x 0.025 = 57 ms (17 %), warm 96 x 1.38 = 132 ms (39 %);
  80,507,314 bytes, 2,251 meshes warmed.
- New (LOCAL-MEASURED, node v22.23.5, nice 19, load 1.3, best of 3, `<data>/instr5/site` build 5b04c17b6c86582b):
  L2 tile median 83 facade + 15 geometry meshes, 2.72 + 0.55 MB, worker 197 ms (max 283): expand 78.5, weld +
  quantise 94.4, GEO2 11.6, brotli 2.2, check 1.5. L1 45 ms, L0 2.9 ms. Byte and mesh totals equal the GPU run's.
  874 of 1,790 facade meshes use float32 uv. Main thread per median L2 tile today: 2.5 + 5.4 = 7.9 ms (DEDUCED).
- New (LOCAL-MEASURED smoke): libm 0.2.16 digest over 2,000,000 samples identical on native x86_64 and wasm32
  (31402a9a97a99c17). Node `Math` vs libm: sin 18,089 and cos 18,865 mismatches of 2,000,000 (1 ulp), hypot 760,728,
  atan2 0; 63 of 8,448 fixed-angle sin/cos values differ. Copy of 3.3 MB out of a buffer: 0.63 ms median.
- Toolchain: rustc/cargo 1.98.0; wasm32-unknown-unknown installed; `cargo generate-lockfile --offline` resolved
  sha2, crc32fast, libm, half, bytemuck, brotli-decompressor (24 packages) from the user cargo cache; a libm-only
  crate built offline for native and wasm32. No wasm-bindgen CLI, wasm-opt, wasm-pack, wasmtime (not needed).
- Scratch files (may vanish):
  /tmp/claude-1000/-home-tecnagamer-Documents-open3dearth/8a88a05b-3176-41c7-b985-71d6af2ca9bc/scratchpad/stage.mjs
  /tmp/claude-1000/-home-tecnagamer-Documents-open3dearth/8a88a05b-3176-41c7-b985-71d6af2ca9bc/scratchpad/det/
  /tmp/claude-1000/-home-tecnagamer-Documents-open3dearth/8a88a05b-3176-41c7-b985-71d6af2ca9bc/scratchpad/deps/

## Main findings
- The 3.4-3.6 ms p99 is the size of the largest routine unit (4 MB warm per frame + 3 ms textures), not the total:
  steady need is 43 KB per frame at 30 m/s, 117 KB at 82 m/s. Bounded units fix p99; the core fixes it by emitting
  one blob with a draw table and <= 512 KB chunks. That is a layout change; Rust itself does not lower main-thread cost.
- Rust's gains: worker time (197 ms per L2 tile, 48 % weld + quantise), one implementation for browser and BeamNG,
  bit-exact output.
- Textures are 44 % of the streaming work and have units up to 9 ms; outside the core. The 2 ms line cannot be
  guaranteed without delivered mips (GPU-compressed textures) or a waiver for first-use uploads.
- Byte-for-byte against the JS expander is impossible with the engine's own Math; it needs the oracle run with the
  core's math (test-side `setMath` hook). Integer stages (container, GEO2, HGRD, pack) can be byte-exact directly.
- No SharedArrayBuffer needed, so no COOP/COEP hosting requirement (Cloudflare header support stays UNVERIFIED).

## Assumptions and limits
- The split inside a warm unit (bytes vs per-mesh overhead vs render) is NOT measured; DESIGN 1.3 is an ESTIMATE and
  1.5 depends on it. Measurement M1 (wrap GL calls behind `?prof=1`) is proposed for the next GPU window.
- All GPU numbers: one machine, headless Chromium 157, 60 Hz, single runs, Fells only.
- Rectangle record (24-32 bytes) and levels E0-E2 are candidates; facade GPU 24.6-30.4 MB is an ESTIMATE (target 25).
- WASM speed on the real expander is extrapolated from the K1-K3 proxies in node.
- `WebAssembly.Module` posted to workers, WebGL2 details, Cloudflare headers: not verified (no web access used).
- Windows build of the helper not attempted (linker for x86_64-pc-windows-gnu not checked).

## Failed attempts
None. (The task named compiler/instr/geo2_vectors as a directory; it is compiler/instr/geo2_vectors.py, which writes
research/places/instr5/test_vectors.json.)

## Open questions / decisions (DESIGN 8)
1. Arithmetic policy: explicit wrapping in range-guarded kernels with a checked `paranoid` twin (refines the
   overflow contract in native/Cargo.toml; needs a DECISIONS.md entry) or everything checked.
2. R2 order and scope (pipeline + blob first, facade port inside R2) against REVIEW 9; and the 2 ms line vs textures.
3. No JS fallback after R2-9; `setMath` hook in the JS oracle; vendoring crates into native/vendor (coordinator).

## Continuation
Coordinator: decide 1-3; schedule M1 in a GPU window; dispatch R2-0 (Codex implements, Opus reviews) with DESIGN
2.3, 2.4, 2.7, 2.9, 5 and 6 as the brief; check whether the untracked browser-benchmark files already close the R0
residual listed in R2-0.
