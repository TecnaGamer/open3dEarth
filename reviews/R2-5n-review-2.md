# R2-5n Re-Review (Revision 2): Invariant Note for the Facade Rules Port

- TASK: `R2-5n-review-2`. Role: REVIEWER (read-only on repo; wrote only `reviews/R2-5n-review-2.md`).
- Reviewed: `research/places/r2/R2-5n_NOTE.md` (revision 2, 449 lines; handoff says 448 lines), `handoffs/R2-5n-2.md` (34 lines), `reviews/R2-5n-review.md` (110 lines).
- Verified against source: `native/o3e-reader/src/{out,abi,bytes,error,fmath,lib,names,streams,tile}.rs`, `native/Cargo.toml`, `native/o3e-reader/Cargo.toml`, `compiler/instr/js/{facade_expand,o3i_facade,reader_hook,core_glue}.mjs`, `compiler/instr/js/facade_tables.json`, `compiler/instr/records.py`, `compiler/tests/test_reader_core_r2.py`, `research/places/r2/{R2-56_PLAN,R2-3_DESIGN}.md`.
- Light CPU: no builds, browsers, or test suites were run. All claims are `DEDUCED` from static source inspection or `LOCAL-MEASURED` (from read-only `rg` / file reads), unless labeled `PUBLISHED`. External `<data>/instr5/site_r24c2` corpus census figures are taken from Fable's `LOCAL-MEASURED` report in the note (insufficient direct access under read-only light-file rules).

**Verdict: CHANGES-REQUIRED**

Revision 2 resolves almost all issues from `reviews/R2-5n-review.md`, including the `L-D` masked header set, the `S_valid` / `S_hostile` / `S_invalid` partition, `V4` / `V7` (`H:30` and `FMAT` schema), `D1` / `D2` (`wasm32` arithmetic and pre-loop bounds), `O4` / `O5` guards, arched `part 11` in `6b`, and the 9 provably dead mutants dropped from revision 1 (`DEDUCED`). However, two `MAJOR` test-contract defects and three `MINOR` gaps must be fixed before `R2-5b`/`5c`/`6c`/`6d` proceed: `T-5b-4` requires slice `5b` to refuse rule-level `S_invalid` fixtures whose validators do not exist until `5c`/`6a`-`6c`, and three mutants in Section 7 (`chainPhase` 3-segment corner, `sticky ru, rv` reset, and `cornice` `spacing == 0` with `c - a <= bw`) cannot fail their named inputs (`DEDUCED`).

---

## Numbered Findings

### 1. [MAJOR] `T-5b-4` gates slice `5b` on `S_invalid` fixtures enforced only in `5c`/`6a`/`6b`/`6c`
- **Evidence:** `R2-5n_NOTE.md:280` (`T-5b-4 every S_invalid fixture refused with its code`), `R2-5n_NOTE.md:377-379` (`S_invalid`: `RO-1, RO-2, RO-6, V6, V7, N5, S1, Z3`, `unknown element type (406)`, `zone material absent from the tables (407)`), `R2-5n_NOTE.md:117-120, 134, 143` (`V5`: `missing depth, u of length 3, ped absent`, `V6`: `portal without arch`, `K1`: `wall material constructor`, `R5`: `steps 2.5; balconette spacing 0`, `Z3`: `arch rise 0`), `R2-56_PLAN.md:150-154, 182-186` (`5b` implements `value.rs`, `facade/records.rs`, `facade/shell.rs`, `tables.rs` with generic `Value`, not typed record structs or rule emitters).
- **Problem (`DEDUCED`):** Slice `5b` decodes `FACD` into generic `Value` (`value.rs`) and does not yet implement `Builder`, `emit`, `archGeom`, `stoop`, or `balconette` (`5c`/`6a`/`6b`/`6c`). Therefore `5b` cannot enforce `V5` (`missing depth`, `ped absent`), `V6` (`portal without arch`), `R5` (`steps 2.5`, `spacing 0`), `Z3` (`arch rise 0` -> `409`), `RO-8` (`406`, `407`), or `K1` (`wall material constructor`), yet `T-5b-4` assigns all of `S_invalid` to `5b` and none of `T-5c-*` or `T-6x-*` re-runs `S_invalid`. Also, `S_hostile`'s refused subset (`K2`, `K3`, `N3`, `L1 depth 65` at `lines 121-122, 127, 155`) is not named in `T-5b-4`.
- **Required change:** Partition `S_invalid` by slice: keep `tables.rs` (`403` `N5`/`S1`), `FMAT` schema (`408`/`411` `V7` and `K1` FMAT keys), and decoder/refused-`S_hostile` (`3xx`, `400`, `401` `K2`/`K3`/`N3`/`L1`, `402`) in `T-5b-4`; assign `FACD`/`RO` rule refusals (`406`, `407`, `409`, `410`, `411` `V5`/`V6`/`R5`/`K1` wall, `412`) to the slice (`5c`, `6a`, `6b`, or `6c`) that implements each check, plus `T-6d-7`.

### 2. [MAJOR] Three mutants in Section 7 cannot fail their named inputs
- **Evidence:** `R2-5n_NOTE.md:134, 303, 304, 319`, `compiler/instr/js/facade_expand.mjs:236-260, 923-926, 952-1037`.
- **Problem (`DEDUCED`):**
  1. `5c`: `chain walk as a queue` -> `T-5c-1` on `Ho: three segments meeting at one corner` (`line 303`): In `chainPhase` (`E:244-259`), popping the first segment `0` visits all `j` (`0, 1, 2`), marks both `1` and `2` `done`, and assigns `segs[1].phase` and `segs[2].phase` on the first loop iteration. With only 3 segments, no unvisited segment remains for `todo.pop()` vs `todo.shift()` to claim differently; stack and queue produce identical `phase` values on every 3-segment graph.
  2. `5c`: `sticky ru, rv reset per polygon` -> `T-5c-1` on `V: two zones x two spans` (`line 304`): In `wallPieces` (`E:952-1037`), whenever `cuts.length > 0` (`uSpans` non-empty, as in `two zones x two spans`), `emit` (`E:985-988`) already reassigns `[ru, rv] = wallRep(m)` and `d = this.out.get(wallMat(m))` on every single clipped `part`. Whenever `cuts.length === 0`, `E:996` and `E:1033` already set `ru, rv` for the whole band or fill (where all polygons in that band/fill share `zt`). Thus recomputing `ru, rv` per polygon produces identical output on `V: two zones x two spans` and on all inputs. (Empty `Out.m` entry creation order is already tested separately at `line 306`.)
  3. `6c`: `count() hoisted out of if (c - a > bw)` -> `T-6x-4` on `Ho: cornice spacing 0 with c - a <= bw` (`line 319`, and `R5` at `line 134`): In `E:924`, `n = Math.max(1, pyRound((c - a - bw) / br.spacing))`. When `br.spacing == +0` and `c - a <= bw`: if `c - a == bw`, `0 / 0 = NaN` -> `pyRound(NaN) = NaN` -> `Math.max(1, NaN) = NaN` -> `count(NaN + 1) = 0`; if `c - a < bw`, `(-neg) / 0 = -Infinity` -> `pyRound(-Infinity) = -Infinity` -> `Math.max(1, -Infinity) = 1` -> `count(2) = 2`. Neither case yields `n + 1 > 4096`, so hoisting `count(n + 1)` out of `if (c - a > bw)` does **not** raise `412` on `br.spacing == +0`. (Note: this trap was proposed in `reviews/R2-5n-review.md` Missed Trap 3 without checking the sign of `c - a - bw`.)
- **Required change:**
  1. Change the `chainPhase` fixture (`line 303`) to at least 4 segments (e.g., `0` meets `1` and `2`, and `3` meets both `1` and `2` with different `u` sums so stack via `2` and queue via `1` give `segs[3]` different `phase` values).
  2. Drop the `sticky ru, rv reset per polygon` mutant (`line 304`) as provably identical (keeping `A3` and `line 306` `entry at first vertex instead of at get()`).
  3. Change the `cornice` `R5` fixture (`lines 134, 319`) to `c - a < bw` with negative spacing (e.g., `br.spacing = -1e-6` or `-0.0` if `-0.0` is preserved), so `(c - a - bw) / br.spacing > 4096` triggers `412` when hoisted while JS skips the loop.

### 3. [MINOR] `core_glue.mjs:282` omitted from `6d` edit list; `V4` `"zone material \"\""` conflicts with `RO-8`
- **Evidence:** `R2-5n_NOTE.md:93-94` (`core_glue.mjs:194, 197 (abi, !rulesVersion) are edited in 6d`), `R2-5n_NOTE.md:116` (`Ho: mat value "", zone material ""`), `R2-5n_NOTE.md:160` (`RO-8`), `compiler/instr/js/core_glue.mjs:282, 288`, `compiler/instr/js/facade_expand.mjs:958-959, 985, 995-996`.
- **Problem (`DEDUCED`):**
  1. `core_glue.mjs:282` (`readBlob`) hardcodes `flags |= [1, 2, 12][d.class]` (bit 3 = `0x08` on `d.class == 2`) and line `288` asserts `flags === h.flags`. If `6d` clears `TileOut` `flags` bit 3 on core-alone tiles (`R2-5n_NOTE.md:91`), `core_glue.mjs:282` must also be updated alongside lines `194, 197`.
  2. `RO-8` (`line 160`) refuses any `Str` zone material absent from `wall_repeat` (`407`) upfront, which refuses `zone material ""` before `E:985` runs (and in JS `E:995-996` throws on `""` for any non-empty zone inside `[reg.v0, reg.v1]`). In practice, `E:985` falls back to `spanMat` when `zoneMat(zones, vm, null)` returns `null` because no zone covers `vm`.
- **Required change:** Add `core_glue.mjs:282` to the `6d` edits at `line 93`; replace `"zone material \"\""` in `V4` (`line 116`) with an uncovered `vm` gap between/outside zones (so `zoneMat` returns `null` at `E:985` and falls back to `spanMat`), or explicitly list `zone material ""` under `S_invalid` (`407`).

### 4. [MINOR] `S_valid` non-vacuousness check cannot distinguish sub-branches sharing `(etype, part)`
- **Evidence:** `R2-5n_NOTE.md:200-202, 279, 367-370`, `compiler/instr/js/facade_expand.mjs:645, 685, 691, 798-807`.
- **Problem (`DEDUCED`):** Tap records (`lines 200-202`) carry `(etype, part)` without a `branch` identifier. Asserting `>= 3 tap records with nv >= 3` per target `(etype, part, branch)` (`lines 368-369`) can pass vacuously when a sub-branch guard evaluates to `false` and emits 0 quads while the enclosing element emits `>= 3` tap records for the same `(etype, part)` — specifically `portal` mullions/transoms (`part 23`, `E:685` `top > v0 + fw` and `E:691` `x1 - x0 > 0.2`), `frameArched` transom (`part 25`, `E:645` `t - 0.03 > v0i + 0.2`), `oriel` window cuts (`part 32`, `E:807`), `surround` `ped > 0` (`part 27`, `E:731`), and `two-zone x two-span` (`part 1`, `E:985`).
- **Required change:** Require `S_valid` non-vacuousness (`T-5a-6`, `T-6x-2`) to assert expected tap-record counts (and expected `Out.m` material count for `two-zone x two-span`) per target branch record so silent branch-skipping fails.

### 5. [MINOR] `O5` lint gaps and `powi(2)` wording contradiction
- **Evidence:** `R2-5n_NOTE.md:185-191, 315, 326`.
- **Problem (`DEDUCED`):**
  1. `O5` (`line 189`) allows `HashMap` lookups and bans `HashMap`/`HashSet`/`BTreeMap`/`BTreeSet` iteration without covering `for _ in &map`, `.into_iter()`, `.keys()`, `.values()`, `.drain()`, `.retain()`, and specifies a textual ban on float-to-int `as` casts without explaining how a textual check distinguishes float operands from integer operands (e.g., `clippy::cast_possible_truncation` + `clippy::cast_sign_loss`, or banning `as <int>` outside `count()`/`streams::size()`).
  2. `line 315` keeps `x * x` written as `powf(2.0)` or `powi(2)` mapped to `T-5c-4`, while `line 326` lists `powi(2)` under `"Dropped from revision 1 as dead"`.
- **Required change:** Ban `HashSet`/`BTreeMap`/`BTreeSet` entirely in `facade/`/`tables.rs`/`value.rs`, ban all iteration methods/for-loops on `HashMap`, specify `clippy::cast_possible_truncation` / `clippy::cast_sign_loss` (or a blanket `as <int>` allow-list) for float casts, and remove `powi(2)` from the `line 326` dropped-list wording (noting only its numeric test was dropped while `T-5c-4` keeps it).

---

## Verification of `L-D` Masked Set & `portal ** 2` Partial Rejection

- **`L-D` masked-byte set (`R2-5n_NOTE.md:86-94`, `DEDUCED`):** Exact against `native/o3e-reader/src/out.rs:251-260` and `compiler/instr/js/core_glue.mjs:188-198`. `out.rs:252-259` writes `[3, 0, 2, level]` (baked, layout 2) or `[2, 0, 0, level]` (unbaked, layout 0), placing LE `u16` `abi` at bytes `4-5`; `out.rs:260` calls `words(&mut w, &[end, flags as usize, 0])`, placing LE `u32` `flags` at bytes `12-15` (with `out.rs:187-191` setting `flags |= 12` = `0x04 | 0x08` on `d.class >= 2`, so bit `3` is `0x08` in byte `12`) and LE `u32` `rules_version` at bytes `16-19`; bytes `60-63` (`FEAT`) are `0` (`out.rs:275`, `core_glue.mjs:195`). Both `L-D` (`line 84`) and `T-6d-2` (`line 283`) now cover layout 2 (`o3e_tile_add_raw`, `core_glue.mjs:124-128`) and layout 0 (`facade_quant.mjs` + `o3e_tile_add_packed`, `core_glue.mjs:129-131`).
- **Fable's partial rejection of Finding 3.2 (`R2-5n_NOTE.md:344, 388-390, 430`, `DEDUCED` from `E:518, 682-693` and Fable's `LOCAL-MEASURED` census):** Correct. Fells has 5 `portal` instances, and per Fable's `LOCAL-MEASURED` census (`line 344`) all 5 carry `mullions` and `transoms`, so `E:682` (`(u - uc) ** 2`) and `E:689` (`(t - cy) ** 2`) are exercised on `F`. Keeping all four sub-branches (`mullions` inside/outside arch span, `transoms` `t <= vs` / `t > vs`) in `S_valid` (`lines 363-364`) remains appropriate because the branch distribution on `F` was not measured.

---

## Disposition Check of Original Findings & Missed Traps (`reviews/R2-5n-review.md`)

| Item | Disposition in Note Sec. 10 | Verification Result (`DEDUCED` against source) |
|---|---|---|
| 1 (`L-D` mask & layouts) | Accepted (`lines 84-94, 283`) | **Verified** on `out.rs:251-260` & `core_glue.mjs:188-198`; minor omission of `core_glue.mjs:282` in `6d` edit list (Finding 3.1). |
| 2.1 (`POW10` `powi`) | Accepted (`lines 292, 326`) | **Verified** (`10^15 < 2^53` exact; `n / 1e3 != n * 1e-3` live on `F`). |
| 2.2 (`pick` tie) | Accepted (`lines 302, 333-334`) | **Verified** (`ki <= kb` vs `E:432` on coplanar overlapping segments). |
| 2.3 (`linspace` in `5c`) | Accepted & dropped (`lines 327-328`) | **Verified dead** (`16 * (PI / 16) == PI` in IEEE f64 at `E:545`; `.slice(0, -1)` drops last at `E:554`). |
| 2.4 (`L-B` mutants in `5c`) | Accepted (`lines 71-72, 281, 305-306`) | **Verified** (`setStub` + `T-5c-1b` tests `fan`, `Out.m` order on `90` `steep_roof` buildings, and empty `get()`). |
| 2.5 (`cmpTuple`) | Accepted (`lines 144, 307, 318`) | **Verified** (`oriel` equal-sill `Ho` fixture in `6c`; signed-zero unit in `T-5c-3`). |
| 2.6 (`f64::max`) | Accepted (`line 317`) | **Verified** (`Ho: balconette c == a, spacing 0` -> `NaN` count `0` vs `f64::max(2.0, NaN) = 2.0` -> `3`). |
| 2.7 (`pyRound` in `6a`) | Accepted (`lines 316, 329`) | **Verified** (half-up moved to `6c` on `1.25 / 0.5 = 2.5`; `trunc` variant provably dead because both callers clamp with `max(1/2, ..)`). |
| 2.8 (dentil `trunc`) | Accepted & dropped (`lines 328-329`) | **Verified dead** (`E:942-943`: `trunc(x) <= 0` and `floor(x) <= 0` for `x < 0`). |
| 2.9 (`uv` scale / frame) | Accepted (`line 320`) | **Verified** (replaced by `f32` cast before origin subtraction and before `uv_scale` in `T-6d-1`). |
| 2.10 (De Morgan `E:397, 1017`) | Accepted & dropped (`lines 143, 331-332`) | **Verified** (dropped as mutants; kept as `Z3` review rule). |
| 3.1 (`S` valid vs invalid) | Accepted (`lines 357-379`) | **Mostly verified** (`S_valid`/`S_hostile`/`S_invalid` split fixes `records.py:152` vs `D:60`); `T-5b-4` slice mismatch remains (Finding 1). |
| 3.2 (`portal ** 2`, branches) | Accepted in part (`lines 344, 360-366, 388-390`) | **Verified** (Fells runs `E:682, 689` on 5 portals; `S_valid` covers all sub-branches). |
| 3.3 (non-vacuousness) | Accepted (`lines 279, 367-370`) | **Partially verified** (`rejected == 0` and `nv >= 3` added; sub-branch distinction within same `(etype, part)` needs count check, Finding 4). |
| 4 (`V4`/`H:30`, `FMAT`, `E:985`) | Accepted (`lines 116, 119`) | **Verified** (`H:30`, `V7`, `E:985` exact); `Ho: zone material ""` conflicts with `RO-8` (Finding 3.2). |
| 5 (`6a`/`6b` arched `part 11`) | Accepted (`lines 221, 229-230`) | **Verified** (`E:479, 495` moved to `6b`). |
| 6 (`O4`/`O5` bypasses) | Accepted (`lines 177-191`) | **Mostly verified** (`compile_error!` on `fma`/`relaxed-simd`/`simd128` + pytest env/config check); minor `O5` lint holes remain (Finding 5). |
| 7 (`1e400`, non-finite `Z3`/`409`) | Accepted (`lines 129, 143-144, 244, 250`) | **Verified** (`!is_finite()` -> `403`, leading zeros excluded, `409` non-finite keys/Set/Out). |
| 8.1 (`T-5a-4` vs `M2` count) | Accepted (`lines 136, 279`) | **Verified** (`2,000,000` in both). |
| 8.2 (`T-6d-5` GPU bytes) | Accepted (`line 283`) | **Verified** (gated on core-math hybrid; `80,507,314` reported only). |
| 8.3 (`L2` citations) | Accepted (`line 156`) | **Verified** (`D:37`, `D:57`, variable-count `split`). |
| 8.4 (`part 3` tap IDs) | Accepted (`lines 204-206`) | **Verified** (`etype = 0`, `wall = elem = 0xFFFFFFFF`). |
| 8.5 (`K1` legacy accessors) | Accepted (`line 120`) | **Verified** (all 12 names listed). |
| M1 (`wasm32` arithmetic) | Accepted (`line 157`, `D1`) | **Verified** (`streams::{size, product, sum}` before allocation/index; `D1` fault set `2^32 - 1` and `2^53 - 1`, `0` wasm32 traps). |
| M2 (late bounds `D2`) | Accepted (`line 158`, `D2`) | **Verified** (pre-loop `sum(jv, nv)? <= X.len()` and equivalents -> `402`, never `419`). |
| M3 (`cornice` `count()`) | Accepted (`lines 134, 319`) | **Incomplete** (`br.spacing == +0` with `c - a <= bw` does not produce `n > 4096`; needs negative spacing, Finding 2.3). |
| M4-M7 (duplicates of 7, 4, 1, 6) | Accepted | See items 7, 4, 1, 6 above. |
| M8 (UTF-8 sort in `T-5b-1`) | Accepted (`lines 123, 280`) | **Verified** (`TextEncoder` UTF-8 byte sort + `U+FFFF`/`U+10000` fixture). |
| M9 (empty `FACD` -> `205`) | Accepted (`lines 261-264, 283`) | **Verified** (`tile.rs:274-276` `205`, `T-6d-7` fixture). |

---

## New Defects Introduced by Revision 2

1. **`T-5b-4` assigns `5c`/`6a`/`6b`/`6c` rule-level `S_invalid` fixtures (`406`, `407`, `409`, `V5`, `V6`, `R5`) to slice `5b`** (Finding 1).
2. **`chainPhase` queue mutant (`line 303`) uses a 3-segment fixture**, which cannot distinguish stack from queue (Finding 2.1).
3. **`sticky ru, rv reset per polygon` mutant (`line 304`) on `V: two zones x two spans`** cannot fail because `E:985-988` already sets `ru, rv` per polygon when `uSpans` is present (Finding 2.2).
4. **`cornice` `count()` hoisted mutant (`line 319`) uses `spacing 0` with `c - a <= bw`**, which evaluates to `NaN` or `-Infinity` (`count = 0` or `2`), never triggering `412` (Finding 2.3).
5. **`V4` (`line 116`) includes `Ho: zone material ""`**, which conflicts with `RO-8` (`line 160`, `407` upfront) and JS `E:996` (Finding 3.2).
6. **`line 315` vs `line 326` contradiction** on whether `powi(2)` is kept under `T-5c-4` or dropped (Finding 5.2).
