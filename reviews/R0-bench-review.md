# R0-bench · Adversarial review · Claude (Opus) · 2026-12-15

**Verdict: ACCEPT-WITH-RESIDUALS**

Scope: native/o3e-bench/{Cargo.toml,src/lib.rs}, compiler/instr/js/{bench_kernels,bench_run,rect_count}.mjs,
compiler/tests/test_r0bench.py, research/places/r0/BENCH_NOTES.txt, against research/places/reader2/REVIEW.md §8.1-8.2.
Reviewer was read-only. The only file written is this one. Scratch output stayed in the session scratchpad.

**LOCAL-MEASURED (this review, Node v22.23.5, nice 19, load about 1.7, no HOLD present):**
- `pytest compiler/tests/test_r0bench.py`: 3 passed in 4.50 s. The node run took 3397 ms, under the 5 s limit. All
  12 rows matched the pinned SHA-256 digests.
- Rerun ratios (JS/WASM). Warm: K1 scalar-on 1.565, K2 scalar-on 2.933, K3 scalar-on 1.055, K3 simd-on 1.085,
  K3 scalar-off 2.429, K3 simd-off 2.384. Cold, K3: scalar-on 1.681, simd-on 1.163, scalar-off 2.403.
  Overflow cost on K3, warm: +125.7 % scalar, +121.8 % simd.
- The rerun also produced cold outliers. K1 scalar-on cold was 29.8 ms against 9.17 ms for JS, a ratio of **0.307**.
  It was the first WASM compile in the process. K2 simd-on cold was 0.952.
- `rect_count.mjs` reproduced every published total exactly in 2.66 s. Totals: 1,638,235 triangles, 1,456,348 paired
  (88.8974 %), 604,878 box triangles (36.9225 %), 41,816 elements, 21,119 shapes, top 20 = 2,371 (5.6701 %).
- I checked how sensitive the shape counts are to rounding, using a scratch copy with only the rounding changed.
  Top-20 coverage was 6.67 % at 1 mm, 11.70 % at 1 cm and 38.57 % at 10 cm. All are below 50 %, so the decision to
  skip templates holds up.

## Spec conformance (§8.2), checked item by item
- K1 (uvarint, zigzag, row delta, vertical prefix), K2 (u16x4 / i8x4 / f16x2, 16 B per vertex) and K3 (5 faces, 10
  triangles per record, 86,000 triangles, 2,752,000 B) are implemented identically in JS and Rust. I traced each one by
  hand (DEDUCED). The full output is hashed and agrees across all variants (LOCAL-MEASURED).
- Both sides use one LCG seed, 0x381a5eed. The fixture is generated once in JS and copied into the WASM arena, so the
  inputs are identical by construction.
- All four variants are present: scalar and +simd128, each with overflow checks on and off. Checks are set with
  `cargo rustc ... -- -C overflow-checks=on|off`, which is appended after the profile's `overflow-checks=true`, and the
  last flag wins. Evidence that the switch takes effect: the on/off wasm sizes differ (7044 vs 5567 B scalar, 6974 vs
  5522 B simd), and K3 slows by 120-130 %. These are real checked versus wrapping builds. The profile matches
  native/Cargo.toml [profile.release] field for field.
- Cold runs in a fresh worker and includes compile, instantiate, input copy and the first call. A distinct custom
  section defeats V8's process-wide wasm module cache. Warm uses 4 warm-ups, then 30 interleaved pairs with
  alternating order and rotating builds; the ratio is the median of the paired ratios. Both ratios and raw ms are
  reported.
- Fail-first: bias=0 truncates positions instead of rounding them, and `verify` throws "hash mismatch". The f16
  ties-to-even case is pinned at vertex 0 (0x3c023c00), so the JS/Rust hash equality also covers ties.

## Findings

1. **P2 · LOCAL-MEASURED / DEDUCED · The cold gate rests on one sample, and the comparison is asymmetric.**
   - Each build's cold time is one worker observation. The JS cold value is measured once per kernel and reused as
     the numerator for all four builds.
   - The spread is large. K3 scalar-on cold read 1.534, 1.342 and 1.681 across three runs. The first WASM compile in
     the process can cost about 30 ms (K1 0.307 above).
   - JS cold includes `import()` of bench_kernels.mjs from disk (read and parse). WASM receives its bytes already in
     memory and excludes fetch and streaming compile. In a browser reader the JS kernel is usually parsed already,
     so this setup favours WASM.
   - The `pass` field checks only K3 cold. The spec's "cold first-tile time not worse" applies to the whole first
     tile, which uses K1, K2 and K3 and pays the one-time first-wasm cost.

   **Required before the gate is relied on:**
   - At least 10 cold samples per build, each in a fresh process or worker, reported as median and minimum.
   - The same load path for both sides: either both from fetch, or a pre-parsed JS module against a WASM compile that
     excludes the bytes.
   - A whole-first-tile cold comparison, K1+K2+K3, including the first-in-process wasm initialisation.

2. **P2 · DEDUCED · "Ship WASM" follows only from the literal Node proxy gate. The K3 benefit under the project's
   overflow contract is close to parity.**
   - With overflow checks on, which BENCH_NOTES rightly prefers, warm K3 is 1.055-1.087. That is 17-21 % above the
     0.9 gate but only 5-9 % better than JS. Run-to-run spread is about 3 %.
   - The 2.4-2.5x K3 gain appears only with checks off.
   - Spec §8.2 calls Node a proxy whose V8 is older than Chrome 157's.

   **Before relying on the result:**
   - Run the same harness in Chrome (target version) and in Firefox, inside dedicated workers, with at least 5
     process restarts. Report the distribution of K3 warm and cold ratios, and require the minimum to clear the gate.
   - Record the decision in BENCH_NOTES and DECISIONS as PROVISIONAL (Node only).
   - Decide the overflow policy for hot kernels. One option keeps the "overflow is a bug" contract: validate record
     ranges once per record or tile, then use provably non-overflowing wrapping arithmetic in the inner loop. That
     would recover most of the 2.4x.
   - Note that the gate is "not worse", not "better". Shipping a second browser toolchain for a near-parity K3 is an
     owner trade-off; K1 at 1.55x and K2 at 2.9x are where the clear gains are.

3. **P3 · DEDUCED · K3 is a narrow proxy for the facade, kerb and roof expander.**
   - Directions come from only 8 integer 3-4-5 vectors with |d| = 5, so the normal is a fixed ×25.4 scale: no
     sqrt or divide, and no float world transform.
   - UVs are constant, and there is no index buffer (implicit 012/023).
   - The real expander (facade_expand.mjs `Out.box`, then `quad`, then `_emitRaw` with `seg.world`) is float-heavy and
     branchy.
   - K3 therefore measures integer pack and store throughput. It matches the spec text, but a real port of the hot
     expander path should be benchmarked before Rust-in-browser is committed to.

4. **P3 · DEDUCED · Test gaps.**
   - `test_rectangles` has no case with two right triangles that share a hypotenuse but whose fourth corner is not
     antipodal (a Thales kite). `opposite()` handles this correctly; the gap is only in the test.
   - Box and shape counting, and the guards on the real-data path (24 format-2 objects, tables SHA-256), are not
     unit-tested. The full run reproduces exactly, so this is a regression-protection gap only.
   - Fail-first perturbs only the JS variant (position bias). There is no injected wrong WASM build. This is
     acceptable under the spec's "one variant" wording.

5. **P3 · DEDUCED · rect_count definitions are sound and conservative.**
   - "Rectangle pair": both triangles have a right angle with |cos| ≤ 1e-7, they share a reversed-winding hypotenuse,
     and the fourth corner equals a+b−c within 1e-7 m per axis. That makes an exact planar rectangle. Pairing is
     limited to one building and one material.
   - "Box": a nonzero-volume `Out.box` call, counted as 2 triangles per distinct face. `box` always emits each face
     as a 4-point fan, which is 2 triangles, and the box is axis-aligned in the wall frame by construction.
   - Both counts err low: greedy matching, cross-material and inconsistent-winding pairs, and box-like assemblies
     built from separate quads are all missed. The 88.9 % result against the 80 % threshold therefore stands.
   - Shapes are counted at accepted `Builder.emit` calls, after the rejection `continue`s.
   - The in-memory data-URL monkeypatching of private classes is fragile. It breaks if facade_expand.mjs gains a
     relative import or renames `Builder`/`Out`. It does leave the files on disk untouched.

6. **P3 · LOCAL-MEASURED · Hygiene: passes, with one residual.**
   - Untracked files are only the allowed paths. `compiler/real/regions/fellspoint_place3_ground13r.json` predates
     the task (mtime Dec 11) and is not from Codex.
   - There are no network or registry fetches: `cargo --offline`, no crates, Node built-ins only.
   - Cargo output goes to the pytest tmp_path. There is no `target/` and no `Cargo.lock` in the repo.
   - nice 19 is enforced: bench_run refuses to run at any other priority. HOLD is checked between units.
   - **Residual:** .gitignore has no `target/` rule. Because o3e-bench is a standalone `[workspace]`, a manual
     `cargo build` in native/o3e-bench would create an un-ignored `native/o3e-bench/target/` and `Cargo.lock`.
     Add `native/**/target/` (and decide on the bench lockfile).

## Claim check (BENCH_NOTES.txt)
| Claim | Status |
|---|---|
| K1 warm 1.55x, K2 2.94x, K3 checked warm 1.09x | Supported (rerun 1.565 / 2.933 / 1.055) |
| K3 cold 1.53x | Supported as a single sample; varies 1.34-1.68 (finding 1) |
| Unchecked K3 2.51x scalar | Supported (rerun 2.429) |
| Overflow checks about +130 % on K3 | Supported (rerun +126 / +122); real checked builds |
| Rectangles 88.90 %, boxes 36.92 %, 21,119 shapes, top-20 5.67 % | Reproduced exactly |
| Option C go (≥80 %), templates skip (<50 %) | Follows; skip holds at tolerances up to 10 cm |
| "Ship WASM under the stated Node gate" | Literally true; must be marked PROVISIONAL until browser runs and the finding 1 fixes are done |
