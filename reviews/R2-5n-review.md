# R2-5n Review: Invariant Note for the Facade Rules Port

- TASK: R2-5n-review. Role: REVIEWER (read-only on repo; wrote only `reviews/R2-5n-review.md`).
- Reviewed: `research/places/r2/R2-5n_NOTE.md` (308 lines), `handoffs/R2-5n-1.md` (46 lines), `research/places/r2/R2-56_PLAN.md` (sections 2.4, 2.5, 4).
- Verified against source: `compiler/instr/js/facade_expand.mjs` (E, 1,102 lines), `compiler/instr/js/o3i_facade.mjs` (D, 214 lines), `compiler/instr/js/reader_hook.mjs` (H, 45 lines), `compiler/instr/js/facade_quant.mjs` (188 lines), `compiler/instr/js/tile_worker.mjs`, `compiler/instr/js/core_glue.mjs`, `compiler/instr/js/facade_tables.json`, `compiler/instr/{records,shell,facade_tables}.py`, `compiler/adapters/beamng/facade.py` (targeted grep), `native/Cargo.toml`, `native/o3e-reader/Cargo.toml`, `native/o3e-reader/src/{lib,fmath,error,bytes,streams,abi,names,pack,out,tile}.rs`, `research/places/r2/{DESIGN.md,R2-3b_tiles.csv}`.
- No builds, browsers, or test suites were run; all claims here are `DEDUCED` from static source inspection or `LOCAL-MEASURED` (via read-only `rg` counts/matches in the repo) unless noted as `PUBLISHED`. External `<data>/instr5/site_r24c2` corpus census figures in the note were not re-measured here (insufficient direct access under read-only light-file rules).

**Verdict: CHANGES-REQUIRED**

The core architecture (single `Value` model with `Num(f64)`, `setMath` injecting `o3e_sin/cos/atan2/hypot`, four-level identity `L-A..L-D`, `libm` with `default-features = false`, literal expression order without FMA) is sound (`DEDUCED`). However, five contract/test defects must be corrected before `R2-5b`/`5c`/`6d` land: a header-masking mismatch in `L-D`/`T-6d-2`, multiple dead/unreachable mutants in section 7 and `H2`, an incompatible mix of valid and invalid fixtures inside `S` plus missing `portal ** 2` and non-vacuousness gates, unguarded `wasm32` `usize` arithmetic in `BSHL`/`FACD` decoding, and an omitted `V4` rule for `H:30`.

---

## Verification of Listed Traps, Line Citations, and Replacement Gate

- **Line counts & grep census (Finding 1, 3, 4, `V1`, `H1`, `K1`, `A2`):** `LOCAL-MEASURED` (via `rg` and file reads):
  - `Math.sin` / `Math.cos`: 17 calls each across 14 lines (`E:283, 298, 545, 554, 705-707, 710-713, 750-752`); `Math.hypot`: 11 two-arg calls (`E:240, 305, 549, 570, 639, 661, 667, 734, 869, 908, 935`); `Math.atan2`: 1 call (`E:277`); `Math.sqrt`: 3 calls (`E:682, 689, 1064`); `**`: 2 sites in E (`E:682, 689`) plus 2 in D (`D:9, 116`).
  - `truthy()`: 32 call sites in E; `Map` iteration: only `Out.m` (`E:331` -> `H:18`) and `acc` (`H:15` -> `H:28`); `Out.m` creates empty entries at `E:960, 987, 997, 1034` before `E:965`; box faces use `faces.includes(...)` in fixed `f, t, b, l, r` order (`E:378-382`); `.sort()`: 5 sites (`E:94, 799, 959, 962, 1001`); no `for..in`, `Object.entries`, `JSON.stringify`, or record mutation (`A2` verified by assignment grep on E).
- **Listed JS-semantics traps (`DEDUCED` from source):**
  - `Math.sign(+-0)` (`M5`): real trap (`E:1072` vs `f64::signum` returning `+-1.0`); `js_sign` (`> 0 -> 1`, `< 0 -> -1`, else `x`) matches ECMAScript `Math.sign` on `+-0`, `NaN`, `+-Inf`.
  - `-0` and `Set.add` (`Z1`): real trap (`E:177, 356` negate via `-x` not `0.0 - x`; `Set.add` at `E:956-958, 962` normalizes `-0` to `+0` per ECMAScript `SameValueZero`, `PUBLISHED`).
  - Sort stability / comparators (`H1`): real trap (`slice::sort_by` is stable; `total_cmp` wrongly orders `-0 < +0`, whereas `cmpTuple` and `(x, y) => x - y` treat them equal and preserve order).
  - `Out.m` material order (`J1`): real trap (`Vec` + index created at `get()`, never `BTreeMap`).
  - Box face order (`S5`): real correction to `R2-56_PLAN.md:190` (`E:378-382`).
  - `truthy` vs `present` vs own-key `get` (`V1`-`V3`): real traps and accurate rules (`E:26-32, 475, 511, 615, 644`; `portal` `wtype === null` at `E:517` matches `compiler/adapters/beamng/facade.py:4443`).
  - Half-even vs half-up (`R1`, `R2`): real traps; literal `E:33-38` port (`pyRound`) and `fmath::js_round` (`fmath.rs:5-15`, checked at `0.49999999999999994`, `-0.5`, `-1.5`, `+-0`, `NaN`) match ECMAScript `Math.round`. Latent Python/JS mismatch at `shell.py:69,141` vs `D:158` is real.
  - `Math.max` with `NaN` (`M4`): real trap (`E:774` `Math.max(2, NaN)` is `NaN`, whereas `f64::max` returns `2.0`; `fmath::js_min`/`js_max` at `fmath.rs:16-33` match `NaN` and `-0 < +0`).
  - No-FMA guarantee (`O3`, `O4`): sound in principle (`libm 0.2.16` `default-features = false` verified in `native/o3e-reader/Cargo.toml:14`; `overflow-checks = true`, `opt-level = 3`, `codegen-units = 1` in `native/Cargo.toml:12-16`; `x86` and `big-endian` refused in `lib.rs:7-8`; `no_fma` canary required for `aarch64`), with minor flag-enforcement gaps noted in Finding 6.
  - Trig determinism via `setMath` (`o3e_sin/cos/atan2/hypot` in `abi.rs:130-144`): sound; argument order (`atan2(y, x)`, `hypot(x, y)`) and 46 call sites match `E`.
- **33 pinned digests (`DEDUCED`):** The claim that `R2-3b_tiles.csv` (33 tiles, 24 with facades) cannot be promised bit-identical against engine-math hybrid blobs is sound. `DESIGN.md:285-290` (`LOCAL-MEASURED`) shows Node `Math` differs from `libm 0.2.16` on 63 of 8,448 fixed-angle `sin/cos` values and 38% of `hypot` samples, and `pack.rs` / `facade_quant.mjs:50` weld on exact `f32` bits. Replacing the gate with equality against the CORE-math hybrid run (`T-6d-2`) + `facade_check` (`T-6d-4`) + reporting diffs against `R2-3b_tiles.csv` (`T-6d-3`) is sound in concept, except for the header-masking defect in Finding 1 and `T-6d-5` in Finding 8.

---

## Numbered Findings

### 1. [MAJOR] `L-D` and `T-6d-2` mask only `TileOut` header bit 3, which fails if `6d` changes `abi` or `rules_version`
- **Evidence:** `R2-5n_NOTE.md:72` (`TileOut bytes, header bit 3 masked | hybrid: JS meshes -> o3e_tile_add_raw | core alone | 6d`), `R2-5n_NOTE.md:240` (`T-6d-2`: `both layouts, bit 3 masked`; `T-6d-7`: `abi 3 blob refused by the abi 4 parser`), `R2-56_PLAN.md:201` (P6: `The blob header's rules_version field carries it`), `native/o3e-reader/src/out.rs:187-191, 251-260`, `compiler/instr/js/core_glue.mjs:188-198`.
- **Problem (`DEDUCED`):** In `out.rs:254-260`, `TileOut` stores `abi` (`2` or `3`) at bytes `4..6`, `flags` (bit `3` = `8` for host facades) at bytes `12..16`, and `rulesVersion` (`0` today, asserted `!h.rulesVersion` by `core_glue.mjs:197`) at bytes `16..20`. If `R2-6d` changes `TileOut`'s `abi` field to `4` or populates a non-zero `rules_version` in core-alone blobs while comparing against an abi-3 hybrid run (with `rulesVersion == 0`), masking only `flags` bit 3 leaves `abi` and `rulesVersion` unequal on every tile. Additionally, `L-D` (`line 72`) names only `o3e_tile_add_raw` (layout 2), whereas `T-6d-2` (`line 240`) covers both layouts (layout 0 uses `o3e_tile_add_packed`).
- **Required change:** State explicitly in `R2-5n_NOTE.md` which `TileOut` header bytes change in `6d` (`abi`, `flags` bit 3, `rules_version`), normalize/mask those exact bytes in `L-D` / `T-6d-2` (or state that `TileOut` blob `abi` stays `2/3` and only `o3e_abi_version()` bumps to `4` if that is the intent), and list both `o3e_tile_add_raw` and `o3e_tile_add_packed` in `L-D`.

### 2. [MAJOR] Multiple mutants in Section 7 and Row `H2` are dead or test the wrong slice/level
- **Evidence:** `R2-5n_NOTE.md:121` (`H2`), `R2-5n_NOTE.md:247-252` (mutants table), `facade_expand.mjs:33-48, 374, 397, 430-436, 545, 554, 774, 924, 942, 960, 1001, 1017`, `reader_hook.mjs:35-37`.
- **Problem (`DEDUCED`):** The following mutants cannot fail their named test:
  1. `5b`: `` `POW10` via `powi` -> T-5b-1 `` (`line 247`): for `d in 0..=15`, `10^15 < 2^53`, so every intermediate product in `10.0_f64.powi(d)` is an exact integer `< 2^53` and produces the identical IEEE-754 bits as `POW10[d]` (`DEDUCED`).
  2. `H2` (`line 121`): `mutants: no tie rule` for `pick` (`E:430-433`): `cand` is built in ascending `i` order (`E:436`). Removing `|| (ki === kb && i < best)` leaves `ki < kb`, which still keeps the smallest `i` on ties and produces identical output (`DEDUCED`).
  3. `5c`: `` `linspace` last element computed -> T-5c-1 `` (`line 248`): `linspace` (`E:39-44`) is called only in `hood` (`E:545, 554`), which is in slice `6b`, not `5c`.
  4. `5c`: `` `fan` as `0 1 3, 1 2 3` ``, `` `materials in name order` ``, `` `entry at first vertex instead of at get()` `` -> `T-5c-1` (`line 248`): `T-5c-1` (`line 238`) gates only `L-A` (tap records in emission order, with implied `0, k, k+1` fan indices per `line 168`, not `T` or `Out.m` order!).
  5. `5c`: `` `cmpTuple` first element only -> T-5c-1 `` (`line 248`): in `5c`, `cmpTuple` runs only in `merge` (`E:94`) and `hsSorted` (`E:1001`); equal `x[0]` intervals merge or advance `cur = max(cur, e)` identically regardless of 2nd-element order (unless `b1 = -0.0, b2 = +0.0` in `merge`); its main effect is `oriel` `E:799` in `6c`.
  6. `5c`: `` `f64::max` for `js_max` -> T-5c-1 `` (`line 248`): `NaN` does not reach `Math.max` in `5c` (`RO-5` and `Z3` forbid `NaN` in inputs/`Set`; `E:774` is in `6c`).
  7. `6a`: `` `pyRound` half-up; `pyRound` with `trunc` -> T-6x-1/2 `` (`line 249`): `pyRound` (`E:33-38`) is called only in `balconette` (`E:774`) and `cornice` (`E:924`), both in `6c`.
  8. `6c`: `` `Math.trunc` as `floor` in dentils -> T-6x-1/2 `` (`line 251`): at `E:942` (`m = Math.trunc((gap1 - gap0 + 0.07) / 0.16); for (let j = 0; j < m; j++)`), `trunc` and `floor` agree for `x >= 0`, and for `x < 0` both `trunc(x) <= 0` and `floor(x) <= 0` run 0 iterations (`DEDUCED`).
  9. `6d`: `` uv scale before the frame change -> T-6d-1 `` (`line 252`): `H:35-37` applies the frame change only to `P` and `N`, never to `UV`.
  10. `5c`/`6b`: `De Morgan on E:1017` (`line 248`) and `De Morgan on E:397` (`line 250`) differ only if `NaN` reaches those lines, which never happens on Fells or valid `S`.
- **Required change:** Remove `powi` from the `5b` `POW10` mutant (keep reciprocal multiply) and remove `Math.trunc as floor in dentils`; change `H2` mutant to `ki <= kb` (or reversed scan without `i < best`); move `linspace` to `6b` and `pyRound` / `f64::max` (with NaN spacing) to `6c` (or add `L-B` checks in `5c` for `fan`, `Out.m` order, and empty `get()`); specify a live `NaN` test or drop the unreachable De Morgan mutants; replace `uv scale before frame change` with `origin subtraction after f32 cast` (or remove as duplicate of `f32 one step early`); require `S` in `H1` to place `[+0.0, 1.0]` before `[-0.0, 1.0]` with `cur < 0.0`.

### 3. [MAJOR] Synthetic set `S` mixes valid and RO-refused fixtures, omits `portal ** 2`, and lacks a non-vacuousness check
- **Evidence:** `R2-5n_NOTE.md:62, 94-96, 110, 128, 236, 239, 274-280, 289`, `compiler/instr/records.py:152`, `o3i_facade.mjs:48, 60`, `facade_expand.mjs:445, 455-456, 682, 689`.
- **Problem (`DEDUCED`):**
  1. `T-5a-6` (`line 236`) and `T-6x-2` (`line 239`) define `S` as Python-encoded records accepted by `facade_check` against the Python emitter and bit-identical between Rust and JS. Yet section 2 labels RO-refusal / JS-throw fixtures as `S`: `missing depth, u of length 3, ped absent` (`V5`, `line 94`), `portal without arch` (`V6`, `line 95`), `wall material constructor` (`K1`, `line 96`), `steps 2.5; spacing 0` (`R5`, `line 110`), and `string with BOM` (`S2`, `line 128`, where Python `records.py:152` retains `\uFEFF` while `D:60` strips it). Putting these in `S` would fail `T-5a-6` and `T-6x-2`.
  2. Section 9 (`line 289`) states `"S is the only cover for oriel, balcony and the portal ** 2 lines"` (`E:682, 689`), and Fells has 5 `portal` instances (`line 265`), which escapes `T-6x-2`'s `< 5 Fells instances` trigger (`line 239`). Yet Section 8's explicit list for `S` (`lines 274-278`) omits `portal` with `frame.mullions` (`E:682`) and `frame.transoms` (both `t <= vs` and `t > vs` at `E:689`)! Section 8 also does not verify Fells or `S` coverage for `arched window` (`rise < 0.2`, `fr.transom`, `fr.mullion`), `window.frame.mullions`, `door.head`/`step`, and `cornice` without `brackets`.
  3. No test asserts that `S` is non-vacuous: an `oriel`, `balcony_door`, or `portal` in `S` that fails `E:445` or `E:456` (`rectInside`) increments `rejected` and emits 0 triangles, passing `T-6x-2` vacuously.
- **Required change:** Partition `S` into `S_valid` (Python-encoded, `facade_check`-clean, `T-5a-6` / `T-6x-2` targets) vs `S_hostile` (hand-built decoder-only fixtures: `K2, K3, N3, R2 tie, L2, S2 BOM, N2 2^53`) vs `S_invalid` (`RO-1..8` refusals in `T-5b-4`). Add `portal` (`mullions` and `transoms` with `t <= vs` and `t > vs`) and the unlisted window/door/cornice sub-branches to `S_valid`. Add an acceptance check on `S_valid` asserting `rejected == 0` (except on explicit rejection fixtures) and `>= 3` emitted instances with `> 0` triangles per target `(etype, part, branch)`.

### 4. [MAJOR] `V4` omits `H:30` (`uv_scale`), and `V5` omits `FMAT` schema validation
- **Evidence:** `R2-5n_NOTE.md:93-94` (`V4`, `V5`), `reader_hook.mjs:26, 30` (`H:30`: `const sc = scaleOf[name] || [1, 1];`), `o3i_facade.mjs:205-212` (`fm.lib.stone_repeat`, `fm.lib.uv_scale`, `fm.b[i].mats`, `fm.b[i].roof`).
- **Problem (`DEDUCED`):** Row `V4` (`line 93`) lists `H:30` in column 2, but column 3 gives rules only for `314, 318, 434, 437`, `332, 1091`, and `339, 341, 985`, leaving `H:30` unspecified. Likewise `V5`/`FMAT` does not explicitly specify validation for `fm.lib.stone_repeat` (`pair`, non-zero/finite), `fm.lib.uv_scale` (`Dict` of `pair` or `Null`), `fm.b[i].mats` (`Dict | Null | absent`, values `Str | Null`), and `fm.b[i].roof` (`Str | Null | absent`). Also `V4`'s label `"name-or-key: non-empty Str, else key (339, 341, 985)"` misdescribes `E:985`, which falls back from `zoneMat` (`null` or `""`) to `spanMat`, not to `key`.
- **Required change:** Add the explicit Rust rule for `H:30` in `V4` (own-key lookup in `fm.lib.uv_scale`; absent or `Null` -> `[1.0, 1.0]`, wrong type/length -> `411`), correct `V4`'s description of `E:985`, and specify `411` schema checks for `fm.lib` and `fm.b[i]`.

### 5. [MINOR] Slice `6a` vs `6b` boundary contradiction on arched `part 11` (`E:479, 495`)
- **Evidence:** `R2-5n_NOTE.md:182-183, 266`, `R2-56_PLAN.md:153`, `facade_expand.mjs:478-479, 494-495`.
- **Problem (`DEDUCED`):** Section 4 (`line 183`) assigns all of `part 11` (`pane`), including `E:479` and `E:495` (arched windows/doors with non-modelled frames), to slice `6a`, whereas `R2-56_PLAN.md:153` puts `archOutline` in `6b` and Fells has 5 arched doors hitting `E:495` (`line 266`). `6a` cannot pass `T-6x-1` on `part 11` without `archOutline` or deferring arched `part 11` to `6b`.
- **Required change:** Mark `E:479, 495` in `part 11` as `(arched branch 6b)`, matching `part 10` (`line 182`).

### 6. [MINOR] `O4` build-flag enforcement and `O5` source lint leave bypasses
- **Evidence:** `R2-5n_NOTE.md:151-157` (`O4`, `O5`, `O6`), `native/o3e-reader/src/lib.rs:7-8`.
- **Problem (`DEDUCED`):**
  1. `O4` inspects only `RUSTFLAGS`, which Cargo bypasses via `CARGO_ENCODED_RUSTFLAGS`, `CARGO_TARGET_<TRIPLE>_RUSTFLAGS`, or `.cargo/config.toml`, and `O4` does not name which build script asserts it.
  2. `O5` bans `.sin(`, `.max(`, etc., and `as u32`/`as usize` outside `count()`, but misses UFCS calls (`f64::sin(`, `f64::max(`, etc.), direct `libm::` calls outside `fmath.rs`, `.pow(` / `.cbrt(` / `.asin(` / `.acos(` / `.atan(` / `.to_radians(` / `.to_degrees(`, float casts `as i8/u8/i16/u16/i32/u32/i64/u64/isize`, `BTreeMap`/`BTreeSet`/`HashSet` iteration, and `f32` / `as f32` outside `facade/meshes.rs` (`O6`).
- **Required change:** Add compile-time `#[cfg(any(target_feature = "fma", target_feature = "relaxed-simd", target_feature = "simd128"))] compile_error!(...)` in `lib.rs`, check all Cargo rustflag env vars/configs in the build script, and close the `O5` UFCS/cast/collection/f32 gaps.

### 7. [MINOR] `tables.rs` (`N5`) allows non-finite JSON numbers like `1e400`; `Z3`/`409` say `NaN` instead of non-finite
- **Evidence:** `R2-5n_NOTE.md:105, 119-120, 210` (`N5`, `Z3`, `H1`, `409`).
- **Problem (`DEDUCED`):**
  1. In `N5`, `"at most 17 significant digits (403 otherwise), then str::parse::<f64>"` permits `"1e400"` (1 significant digit), which `str::parse::<f64>` parses to `Ok(f64::INFINITY)`.
  2. `Z3` (`line 119`) and `409` (`line 210`) say `NaN` in a sort key or `Set`, whereas `H1` (`line 120`) says `keys checked finite first` (preventing `Infinity - Infinity = NaN` in `E:959, 962`).
- **Required change:** Require `tables.rs` (`403`) to refuse `!x.is_finite()` and clarify significant-digit counting (leading zeros in `0.000...` excluded); align `Z3` and `409` with `H1` to refuse all non-finite (`NaN` and `+-Infinity`) sort keys and `Set` members.

### 8. [MINOR] `T-5a-4` vs `M2` sample count mismatch; `T-6d-5` hard-pins engine-math GPU bytes; minor `L2`/`S4`/`K1` gaps
- **Evidence:** `R2-5n_NOTE.md:96, 112, 132, 165-167, 178, 236, 240`.
- **Problem (`DEDUCED`):**
  1. `M2` (`line 112`) specifies `2,000,000` seeded values for `sqrt` parity, while `T-5a-4` (`line 236`) specifies `1,000,000`.
  2. `T-6d-5` (`line 240`) hard-gates `GPU bytes 80,507,314` (measured under engine math, `DESIGN.md:42`); if `libm` shifts even one `weld` bit or `EH > 1/2048` boundary, `T-6d-5` would fail even when matching CORE-math hybrid.
  3. `L2` (`line 132`) cites `D:34-44` for `readU`, missing `D:57` (`sl.push(readU(sub, pos))`) and `D:37` (`n > 1 << 20`).
  4. Section 4 (`lines 166, 178`) does not state explicitly whether `part 3` (`wall_fill`, emitted in `wallPieces` at `E:1029-1035`) sets tap `wall`/`elem` to `0xFFFFFFFF` or the source arch element's indices.
  5. `K1` (`line 96`) names 8 `Object.prototype` properties in `RO-2`; V8/Node `Object.prototype` also has `__defineGetter__`, `__defineSetter__`, `__lookupGetter__`, `__lookupSetter__` (`DEDUCED`).
- **Required change:** Align `T-5a-4` with `M2` (`2,000,000`), gate `T-6d-5` against CORE-math hybrid GPU bytes while reporting delta from `80,507,314`, cite `D:57` and `D:37` in `L2`, specify `(wall, elem)` for `part 3`, and include the 4 V8 legacy accessor names in `RO-2` (or enforce `TB` membership).

---

## Missed Traps

1. **`wasm32` 32-bit `usize` arithmetic overflow with `overflow-checks = true` in `BSHL`/`FACD` decoding (`D:138, 141, 157, 164, 167, 181, 186, 188` vs `native/Cargo.toml:14`):** `D:22` admits uvarints up to `2^53 - 1` (`N2`), and `JS` evaluates `6 * nb`, `3 * nt`, `9 * nt`, `ic + 3 * nt`, `jz + nz`, `ju + nu`, `iv + nv` in `f64`. On `wasm32` (`32-bit usize`) with `overflow-checks = true`, any of these panics/traps on crafted inputs unless routed through `streams::{size, sum, product}` before indexing/allocating (`DEDUCED`).
2. **Truncated `X/Y/ZZ` soup arrays in `decodeShell` (`D:188, 196`):** `D:188` indexes `X[jv + T[i]]` inside the building loop and only checks `jv !== X.length` at the end (`D:196`). In Rust (`clippy::indexing_slicing` denied), failing to check `sum(jv, nv)? <= X.len()` before indexing turns malformed BSHL (`402 ShellCounts`) into `419 RuleInternal` (`DEDUCED`).
3. **Unintended `count()` trigger in `cornice` (`E:924-926`) when `c - a <= bw` and `br.spacing == 0`:** In JS, `for (let i = 0; i < n + 1; i++)` is inside `if (c - a > bw)`, so `br.spacing == 0` with `c - a <= bw` does NOT hang; calling `count(n + 1)` outside that `if` would wrongly raise `412` (`DEDUCED`).
4. **Non-finite JSON numbers in `tables.rs` (`N5`):** `1e400` satisfies the 17-significant-digit cap and parses to `Ok(f64::INFINITY)` via `str::parse::<f64>`, requiring an explicit `is_finite()` check (`403`) (`DEDUCED`).
5. **`H:30` `uv_scale` fallback and `FMAT` `fm.lib` validation (`D:207`, `H:30`):** Missed in `V4` column 3 and `V5` (`DEDUCED`).
6. **`TileOut` header bytes `abi` and `rulesVersion` in `L-D` / `T-6d-2` (`out.rs:254-260`, `core_glue.mjs:188-198`):** Masking only bit 3 (`flags`) misses `abi` (`4..6`) and `rulesVersion` (`16..20`) if `6d` updates them (`DEDUCED`).
7. **Cargo flag bypasses (`O4`) and UFCS/cast/`BTreeMap`/`f32` lint holes (`O5`):** `CARGO_ENCODED_RUSTFLAGS`, `CARGO_TARGET_*_RUSTFLAGS`, `f64::sin(`, `libm::`, `as i32`/`i64`, `BTreeMap`, and `f32` outside `meshes.rs` (`DEDUCED`).
8. **`Object.keys(d).sort()` in `T-5b-1` JS test writer (`K4`):** Default JS `.sort()` sorts by UTF-16 code units, which differs from UTF-8 byte order for supplementary-plane (`U+10000+`) vs `U+E000..U+FFFF` strings; the `T-5b-1` JS writer must explicitly sort by UTF-8 bytes (`PUBLISHED` / `DEDUCED`).
9. **Empty `FACD` (`layouts.length == 0`) / 0-draw tiles in `tile.rs:274`:** `tile.rs:274` returns `205 MissingFacade` when `fac_count == 0`, which interacts with `H:26` if a tile has `FACD` with 0 buildings (`DEDUCED`).
