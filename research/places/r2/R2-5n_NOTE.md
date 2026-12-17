# R2-5n: invariant note for the facade rules port (JS -> Rust), revision 2

- TASK: R2-5n, revision R2-5n-2. Role: designer (read-only on code). Model: Claude Fable 5.2. Revision 1: 2026-12-16,
  8:55 PM EST; revision 2: 2026-12-16, about 9:45 PM EST, after `reviews/R2-5n-review.md` (Gemini, CHANGES-REQUIRED).
- Makes exact: R2-56_PLAN.md sections 1, 2.4, 2.5, 4. Owner decision O1 (plan section 8): rules fully in Rust, no
  JavaScript facade code shipped.
- Read in full: R2-56_PLAN.md; `compiler/instr/js/facade_expand.mjs` (E, 1,102 lines), `o3i_facade.mjs` (D, 214),
  `reader_hook.mjs` (H, 45), `facade_quant.mjs`; r2/DESIGN.md 2.6-2.10; `native/o3e-reader/src/{error,fmath,lib,bytes,
  streams}.rs`, `Cargo.toml`, `native/Cargo.toml`; the review. Read in part: `abi.rs`, `out.rs`, `tile.rs`, `pack.rs`,
  `names.rs`, `core_glue.mjs`, `core_worker.mjs`, `compiler/instr/{records,shell,facade_tables}.py`,
  `compiler/web/facades.py`, `adapters/beamng/facade.py`, `compiler/tests/test_r24a_facade.mjs`.
- Site references are `E:line`, `D:line`, `H:line`. Labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE |
  HYPOTHESIS | SPECULATION. "LOCAL-MEASURED (here)" = a grep or a node/python snippet run for this note (nice 19, one
  core, seconds; records decoded, nothing expanded). No cargo build, no browser, no test suite was run.

**What changed against revision 1** (every review finding is in the disposition table of section 10):
1. L-D / T-6d-2: the masked header bytes are now an exact set, and both layouts' entry points are named (section 1).
2. Mutants: 9 dropped as provably dead, 8 moved to the slice where their code lives, the rest got a named input; a
   stub mode gives 5c an L-B gate (section 7).
3. S is split into S_valid, S_hostile, S_invalid, with non-vacuousness checks; portal mullions and transoms and the
   window, door, cornice sub-branches are in S_valid (section 8). One revision-1 sentence about portals was wrong
   and is corrected (section 9).
4. New rows V7 (FMAT schema), D1, D2 (wasm32 arithmetic and bounds in the decoders), RO-9; V4, K1, K4, N5, R5, Z3,
   H1, H2, L2 corrected; O4/O5 guard is now a `compile_error!` plus a wider lint; arched part 11 moved to 6b.
5. T-5a-4 uses 2,000,000 values; T-6d-5 compares GPU bytes with the core-math hybrid; empty-FACD rule stated.

## 0. Findings that change the plan's wording (read first)

1. LOCAL-MEASURED (here, grep): `Math.sin` and `Math.cos` are each called 17 times on 14 lines (E:283, 298, 545, 554,
   705-707, 710-713, 750-752), not "9 lines" (plan 0.5). `hypot` 11 sites, `atan2` 1, `sqrt` 3, `**` 2: as the plan says.
2. DEDUCED: plan 2.5 criterion 6d ("blobs byte-equal to the hybrid blobs, 33 digests unchanged") cannot be promised.
   The pinned hybrid digests were made with ENGINE math; the Rust rules use libm. The two differ by 1 ulp of float64 at
   some sin/cos/hypot results (DESIGN.md 2.8). After float32 conversion almost every difference vanishes (ESTIMATE:
   about 2^-29 per affected value, so an expected count well below 1 on Fells), but the weld works on exact float32
   bits, so one flip moves a digest and can move a vertex count. Corrected criterion in section 7 (6d): equality
   against the hybrid run with CORE math is the gate; the pinned engine-math values are reported against, not gated.
3. DEDUCED: plan P4 says "box faces in the order of the `faces` string". The JS emits faces in the fixed order
   f, t, b, l, r (E:378-382); the string is only a set. Section 2 row S5.
4. DEDUCED: of the maps the plan lists as reaching output order, only `Out.m` (E:331) does. `targets`, `foreign`,
   `spans` (E:428) are read only by `.get(si)`; `_aff` (E:196) is a cache. And `Out.m` order is the order of the first
   `get()` call (E:344-349), including calls that emit nothing (E:960, 987, 997, 1034), not of the first vertex.
5. LOCAL-MEASURED (here, census of the 24 facade tiles of build 11d01dc0870ed760): 1,177 buildings, 12,833 walls,
   41,826 elements. Element types absent from Fells: `balcony_door`, `balcony`, `oriel` (0 each). Section 8 has the table.
6. LOCAL-MEASURED (here): negative zero is live on Fells: 15 values, all in `walls[].plane.n` (they are the whole raw
   float stream of FACD). 3 rest-soup triangles are degenerate, which makes `Math.sign(+-0)` (E:1072) live.
7. DEDUCED: a latent Python/JS difference exists today and is not caused by the port: `shell.py:69,141` rounds
   `z0 / q` with Python `round` (half to even); D:158 uses `Math.round` (half up). They differ only on an exact tie.
   Rust follows the JS (the oracle). HYPOTHESIS: no Fells building has such a tie (F-I1 passes). For the coordinator.
8. DEDUCED: `facade_quant.mjs` has no `setMath` and uses a 3-argument `Math.hypot` (lines 113, 119); `pack.rs:419`
   uses `sqrt(x*x + y*y + z*z)`. T-A1 holds on 1,790 draws (R2-4a) because the int8 rounding absorbs it. Outside this
   port; named so nobody extends `setMath` to it by reflex.

## 1. Root invariant, the ONE mechanism, the oracle

**Owners.** The meaning of a layout record is owned by `adapters/beamng/facade.py` (Python, generator). For BITS the
oracle of record is the JS trio E + D + H run with the core's math. After R2-6d the only shipped implementation is
`o3e-reader/src/facade/*` behind `o3e_tables_load` + tile decode; it replaces E, D, H on the shipping path (they stay
in the repo as test oracles). F-I1 (`facade_check.mjs` against the Python emitter, tolerances of plan 1.2) stays the
semantic gate and is fed the Rust output from 6d on.

**I-1 identity.** For every input (tables, FACD, BSHL, FMAT, origin) inside the strict domain (section 2, "RO" rows)
on which the oracle finishes with all output floats finite, the Rust output equals the oracle's bit for bit at the four
levels below. **I-2 fail closed.** Everywhere else Rust returns one code of section 5 and no blob. Rust never returns
output where the oracle throws. Rust may refuse where the oracle does not, but only in the RO classes listed here, each
with a fixture. **I-3 targets.** wasm32 output = x86_64 output, digest for digest (aarch64 when first built).

**Oracle set-up (one, test-side).** node; the wasm under test is instantiated; `setMath({sin, cos, atan2, hypot})` gets
`o3e_sin/cos/atan2/hypot` (abi.rs:130-142) of THAT instance; the tap of section 4 is installed. `setMath` contract
(R2-5a): module-level object `M`, default the engine's four functions; all 46 call sites of finding 1 read `M.x(...)`
at call time (no caching at import); `hypot` has exactly two arguments; `setMath(null)` restores the default; a
missing function throws. `sqrt` is not in the hook: see row M2. A second test-only switch `setStub(true)` makes
`Builder.emit` (E:470) return at once (holes and fills stay live): it gives 5c an L-B oracle (section 7).

**Corpus.** F: the 24 L2 objects with FACD of `<data>/instr5/site_r24c2`, build 11d01dc0870ed760, roots from its
index.json (LOCAL-MEASURED here: 24 tiles, 1,177 buildings). S: the three synthetic sets of section 8.

**Comparison levels and digests** (all sha256 over a canonical byte stream; floats as raw little-endian bits):

| Level | Unit | Canonical bytes | JS side | Rust side | Gate of |
|---|---|---|---|---|---|
| L-A tap | building | section 4 records in emission order, then `u32 rejected` | tap in E | `emit.rs` | 5c, 6a-c |
| L-B arrays | building, material in `Out.m` order | name, nv, P, N, UV as f64, T as u32 | `expandBuilding().mats` | `Out` | 5a, 5c (stub mode), 6a-c |
| L-C meshes | tile, mesh in `acc` order (H:15-43) | name, nv, ni, P, N, UV as f32, I as u32 | `facadeMeshes()` | `facade/meshes.rs` | 6d |
| L-D blob | tile, per layout | `TileOut` bytes outside the masked set below | hybrid, core math: layout 2 through `o3e_tile_add_raw` (core_glue.mjs:124-128), layout 0 through `facade_quant.mjs` + `o3e_tile_add_packed` (core_glue.mjs:130) | core alone | 6d |

**L-D masked set (exact).** `TileOut` header today (out.rs:251-260, core_glue.mjs:188): bytes 4-5 `abi` u16 (2 for
layout 0, 3 for layout 2), 6 layout, 7 level, 8-11 total length, 12-15 flags (facade host input = 8, out.rs:187-191),
16-19 `rules_version` (0 today; core_glue.mjs:197 requires 0), 60-63 FEAT (0). 6d changes exactly three fields:
`abi` (if the wire version moves with abi 4), flags bit 3, `rules_version`. So: masked = bytes 4-5, the 0x08 bit of
byte 12, bytes 16-19. Each masked field is asserted on its own on both sides (hybrid: old abi, bit 3 = 1, version 0;
core alone: new abi, bit 3 = 0, version = the compiled rules id). EVERY other byte is compared, including total
length, all offsets, names, chunk and draw tables, bytes 60-63 and the data. 6d may not change the header length;
if it must, both sides are produced by the same wasm build so the change is common to both. core_glue.mjs:194, 197
(`abi`, `!rulesVersion`) are edited in 6d with the parser fixture of T-6d-7.

Tools (names proposed, layout as the existing `r2_geo` / `r2_blob` harness bins): `src/bin/r2_facade.rs` (feature
`harness`, native) and a harness-only wasm export write the L-A/L-B/L-C streams; `compiler/instr/js/r2_facade_dump.mjs`
writes the same from the oracle; `compiler/tests/test_r25_facade.{py,mjs}` compares per-building sha256 first and on a
mismatch prints building, record number, tag, float index and both 16-digit hex values. Checked-in list
`research/places/r2/R2-5_digests.csv`: one row per (tile, level, tag) so a moved digest names its rule class.
**Link to facade_quant.mjs:** L-C is exactly the `RawDesc` content; from there `pack.rs` is already byte-identical to
`facade_quant.mjs` (F-I6, T-A1). So L-C identity + T-A1 gives blob identity; L-D checks the composition anyway.

## 2. Every JS semantic that can differ in Rust

Value model (plan P3, amended; coordinator-level): `Value = Null | Bool | Num(f64) | Str | List(Vec) | Dict` with
`Dict` = unique keys in file order. One number type, because the oracle has one and cannot observe `Int` against
`Float` (D:100 and D:116 both return a JS number). All access goes through helpers defined once in `value.rs`.
Fixture sets: F = Fells, V = S_valid, Ho = S_hostile, I = S_invalid (section 8). Mutants are in section 7 only.

| # | JS semantic, sites | Rust rule (exact) | Fixture / test |
|---|---|---|---|
| V1 | Python truthiness `truthy()` E:26-31 (32 call sites) | `truthy(Option<&Value>)`: false for missing, Null, false, Num == 0 (both zeros), "", [], {}; NaN is TRUE | 14-value truth table against the JS helper (T-5b-5) |
| V2 | "present" = `x !== null && x !== undefined` E:475, 511, 615, 644 | `present()`: key exists and is not Null. NOT `truthy` (`sill: {}` and `transom: 0` are present) | Ho: sill `{}`, transom 0 |
| V3 | `get(o,k,dflt)` own-key test E:32; uses E:531, 533, 588, 600, 623, 633, 787, 838, 918 | `get_or`: key exists (even Null) -> the value; default only when absent | Ho: `sides: null` |
| V4 | JS `\|\|` truthiness E:314, 318, 332, 339, 341, 434, 437, 453, 465, 985; H:30 | typed per site. List-or-empty: 314, 318, 434, 437, 453, 465. `mats` (332, 1091): Dict (even empty) = library mode, Null or absent = plain `Out`. Name-or-key (339, 341): non-empty Str, else the key. E:985: zone material when it is a non-empty Str, else the result of `spanMat` (never the key). H:30: own-key lookup in `lib.uv_scale`; absent -> `[1.0, 1.0]`; a value must be a pair of finite Num (V7), so an empty list is 411, not the fallback | V: `mats: {}`, mats absent, mat value null (11 on F); Ho: mat value "", zone material "" |
| V5 | implicit coercion (undefined -> NaN, null -> 0, string `+`, `Number()` E:962) | none. `num()`, `pair()` (exactly 2), `str()`, `list()`, `dict()` return 411 on any other type or length. RO-1 | I: missing `depth`, `u` of length 3, `ped` absent (JS draws no pediment; Python raises) |
| V6 | JS TypeError on property of null/undefined (e.g. `e.frame.style` E:476, `ar.rise` E:518) | 411 | I: portal without `arch` |
| V7 | FMAT is read without checks D:205-212, H:26-30, E:362, 408 | schema, 411 on violation: `lib` Dict; `lib.stone_repeat` pair of finite non-zero Num; `lib.uv_scale` Dict whose values are pairs of finite Num; `b` List of Dict, length = layouts (else 408); `b[i].mats` Dict, Null or absent, values Str or Null; `b[i].roof` Str, Null or absent. RO-1 | I: `uv_scale: null`, `stone_repeat: [0, 1]`, `roof: 5`, `uv_scale` value `[]` |
| K1 | prototype-chain lookup `obj[name]` without own test: E:264, 270, 323, 338, 426, 783; H:30 | own keys only; a miss is 410 / 407 where the JS throws. The 12 names `__proto__`, `constructor`, `toString`, `valueOf`, `hasOwnProperty`, `isPrototypeOf`, `propertyIsEnumerable`, `toLocaleString`, `__defineGetter__`, `__defineSetter__`, `__lookupGetter__`, `__lookupSetter__` are refused as a material, palette or cell name (411). RO-2 | I: wall material `constructor`; FMAT mat `toString`; `__lookupGetter__` |
| K2 | `d[k] = ...` with k = `__proto__` sets the prototype D:112 | shape key `__proto__` -> 401. RO-3 | Ho (refused by Rust) |
| K3 | duplicate keys in a shape: last value, first position D:112 | 401. RO-4 (the Python encoder cannot write one) | Ho (refused by Rust) |
| K4 | integer-like keys enumerate first in JS | no rule in the rules: no `for in`, `Object.entries`, `JSON.stringify` on the path; `Object.keys` only counts (E:29); spread D:207 is order-free. LOCAL-MEASURED (here): 0 such keys in the tables. The T-5b-1 writers sort keys by UTF-8 BYTES on both sides; the JS writer must encode each key with `TextEncoder` and compare bytes (default `.sort()` orders by UTF-16 units, which differs for U+E000..U+FFFF against U+10000 and above) | Ho: keys U+FFFF and U+10000 in one dict |
| K5 | column and back-reference paths are strings joined with U+0000 / U+0001 D:82, 103, 112 | build the identical byte string (do not use tuples: a key holding U+0000 collides in JS) | Ho: key with U+0000 |
| N1 | `n / 10 ** d` D:116 | `POW10[d]`, 16 exact f64 literals, d in 0..=15, ONE division | oracle self-check: engine `10 ** d` bits = table; F |
| N2 | integers and deltas are doubles D:19, 77, 135, 160, 170 | varint as `Reader::uvar` (bytes.rs:44: <= 8 bytes, canonical, <= 2^53-1: same limits as D:21-22); running sums of VALUES in f64 in the JS order | F; Ho: a column sum crossing 2^53 |
| N3 | raw float64 D:63-64 | bits kept, -0 kept; NaN and infinities -> 401. RO-5 (the oracle accepts them) | Ho (refused by Rust) |
| N4 | number -> string | only inside error messages (E:265, 324, 426, 536, 784; D:117): codes, text never compared | - |
| N5 | tables: `JSON.parse` (tile_worker.mjs:58) | strict RFC 8259 parser in `tables.rs`; no BOM, no duplicate key; a number must match the JSON grammar, have at most 17 significant digits (leading zeros, also after the point, are not counted) and parse to a FINITE f64 (`1e400` -> 403); then `str::parse::<f64>` | every table number bit-equal to `JSON.parse` (T-5b-2); HYPOTHESIS until then; I: `1e400`, 18 digits |
| R1 | `pyRound` E:33-38, uses E:774, 924 (both slice 6c) | literal port (`floor`, subtract, `f % 2.0 == 0.0`); NaN in -> NaN out | unit table incl. -2.5, -1.5, 0.5, 2.5 (T-5c-3); V: balconette tie |
| R2 | `Math.round` D:158 | `fmath::js_round` (fmath.rs:5) | Ho: `z0 / q` on a tie (finding 7) |
| R3 | `Math.trunc/ceil/floor` E:34, 278, 287, 704, 905, 942 | `f64::trunc/ceil/floor` (IEEE-exact) | V: arch 0.86 wide, rise 0.43 |
| R4 | Float32Array store H:29-37 | compute in f64 (subtract origin, multiply scale), then `as f32` | L-C on F |
| R5 | loop bounds that are doubles: E:701 (`ring.n`), 775, 877 (`steps`), 906, 926, 943, 280 | `count(n)`: NaN or <= 0 -> 0 passes; record-given counts must be integers (411); a count > 4,096 -> 412. `count()` is called AT THE LOOP, never where n is assigned: E:926 is inside `if (c - a > bw)`, so a huge n from E:924 with `c - a <= bw` must pass as in the JS. Inside the loop the index is `f64::from(i)`. RO-6 | I: `steps` 2.5; balconette `spacing` 0; Ho: cornice `spacing` 0 with `c - a <= bw` (must NOT be refused) |
| M1 | `sin, cos, atan2, hypot` (finding 1; E:240-935) | `fmath::{sin, cos, atan2, hypot}` only = crate `libm =0.2.16`, `default-features = false` (Cargo.toml:14; LOCAL-MEASURED here: that switches off libm's `arch` feature, its only default). No own routines. A libm version change is a digest-list change with review | smoke digest 270c6f2f... native = wasm (DESIGN.md 2.7.6) |
| M2 | `Math.sqrt` E:682, 689, 1064 | `f64::sqrt`. DEDUCED: IEEE-754 squareRoot on wasm (`f64.sqrt`) and x86_64. ECMAScript does not promise it for the engine, so: parity test engine vs core on 2,000,000 seeded values through a harness-only export; a non-zero count moves `sqrt` into `setMath` | T-5a-4 |
| M3 | `x ** 2` E:682, 689 | `x * x` on both sides (5a edits the JS) | engine `x ** 2 === x * x` on 2,000,000 seeded values (LOCAL-MEASURED here on node, 1,000,000 values: 0 differences) |
| M4 | `Math.min/max`, 2 to n arguments, spread E:91 | left fold of `fmath::js_min/js_max` (NaN wins, -0 < +0). Hand-written `<` tests stay hand-written | Ho: balconette `c == a`, `spacing` 0 (`Math.max(2, NaN)` E:774) |
| M5 | `Math.sign` E:1072 | new `fmath::js_sign`: 1, -1, else x itself (+-0, NaN). `f64::signum` is wrong: it gives 1 for +0 | F (3 degenerate triangles) |
| M6 | `Math.PI`; `%` E:37, 700; D:28 | `core::f64::consts::PI` (bits asserted); `%` on f64 (exact, sign of the dividend, as JS) | unit |
| Z1 | -0 | kept everywhere: negate with `-x` (E:177, 356), never `0.0 - x`; no `+ 0.0`; `==` treats both zeros equal (E:85, 432). ONE place changes it: `Set.add` turns -0 into +0 (E:956-958, 962) and the port must too | F (finding 6; awnings); V: wall from z = -1, element `v[0] = -0.0` (shows in UV v) |
| Z2 | infinities as start values E:113, 182, 1021; an empty segment keeps u0 = +inf, u1 = -inf (E:197) | IEEE; no early error on a non-finite INTERMEDIATE | Ho: segment with 0 triangles |
| Z3 | NaN and infinities | refused (409) when NON-FINITE at: any sort key, any Set member, every float given to the tap / `Out`. RO-9 for infinite sort keys (the JS orders them). Elsewhere IEEE: guards written `!(a < b && ...)` (E:142, 155, 397, 1017, 1044) keep that exact form (review rule; no test can reach it, section 7) | I: arch rise 0 |
| H1 | `.sort(cmpTuple)` E:94, 799, 1001; numeric sort after a Set E:959, 962 | one helper `sort_tuples` = `sort_by` (stable) with `cmp_tuple` (first `<` or `>` decides, then length), keys checked finite first. Never `sort_unstable`, never `total_cmp` | unit: `[+0.0, 1.0]` then `[-0.0, 1.0]`, and the reverse, keep input order (T-5c-3) |
| H2 | span pick rule E:430-433; `todo.pop()` E:249 | literal: `ki < kb \|\| (ki == kb && i < best)`; chain walk is last-in first-out, j ascending | Ho: two coplanar overlapping segments; three segments meeting at one corner |
| A1 | array holes / undefined | none reach a rule: `new Array(n)` is filled at once (E:40, 112; D:12, 103); list lengths are checked by V5 | - |
| A2 | shared objects: a back-reference returns the same object D:104 | may clone or share: DEDUCED the rules never write into a record (all field writes are on Segment, Region, Out, Builder; confirmed by the review) | - |
| A3 | sticky state in `wallPieces`: `ru, rv, d` reassigned inside closures E:953-997, 1033 | one mutable `cur` (material, ru, rv) with the same assignment points; not recomputed per polygon | V: two zones x two spans |
| J1 | `Out.m` Map E:331 | `Vec<(name, mesh)>` + index; entry made at `get()` (finding 4); never a sorted map | F (roof + wall, 90 buildings); V: zone whose first `get()` emits nothing |
| J2 | `acc` Map H:15; skip `nv == 0` H:19 | Vec in first-seen order over buildings | L-C on F |
| S1 | string length and slicing: only `PREFIX.length` E:338 and `"solid_".length` E:363 | tables check (403): the three prefix constants and every `stone_boxes` name are ASCII, names start with `solid_`; then byte slicing = UTF-16 slicing. No other length, index, case or ordering of strings exists on the path | I: tables with a non-ASCII prefix |
| S2 | `TextDecoder("utf-8", {fatal: true})` D:48 | `str::from_utf8` (strict), then strip ONE leading U+FEFF (the decoder drops a BOM; names.rs:92 already does this; `records.py:152` keeps it, so this fixture cannot go through the Python check) | Ho: string with BOM |
| S3 | string equality `===` | byte equality (both sides well-formed) | - |
| S5 | `faces.includes(c)` E:378-382 | `Str` required; test membership in the fixed order f, t, b, l, r (finding 3) | Ho: `faces: "rf"` |
| L1 | recursion: `walk` depth > 64 refused D:95 | same limit (depths 0..=64 pass); rules are iterative | Ho: depth 64 passes, 65 refused |
| L2 | `readU` accepts non-canonical and unbounded varints: stream table D:29-44 (cap `n > 1 << 20` D:37), string lengths D:57 | `Reader::uvar` + `streams::size` (u32) at all three places; stream count cap 2^20 kept. RO-7. Needs a variable-count `split` (>= 7 streams, types 1..7 then 8 or 9: D:51, 75) | fault set |
| D1 | counts are doubles; `6 * nb`, `3 * nt`, `9 * nt`, `ic + 3 * nt`, `jz + nz`, `ju + nu`, `iv + nv`, `8 * c`, `k + 1 + n` D:62, 68, 138-141, 157, 164-167, 181, 186 | every count goes through `streams::size` (u32, 302 otherwise) and every product or sum of counts through `streams::{product, sum}` (304) BEFORE any allocation or index. wasm32 `usize` is 32 bits and `overflow-checks` is on: a plain `3 * nt` on crafted input is a trap, which is a test failure. RO-7 | fault set: each count field set to 2^32 - 1 and to 2^53 - 1; 0 traps on wasm32 |
| D2 | late bounds checks: `X[jv + T[i]]` is read inside the loop D:188 and only `jv !== X.length` is tested at the end D:196; same pattern for `cd`, `IU`, `PU`, `PZ`, `s3` | check `sum(jv, nv)? <= X.len()` (and the equivalents) before the loop; every violation is 402, never 419 | fault set: X, Y, ZZ each one value short |

RO-8: every element `type` and every Str zone or span material is checked before anything is emitted (406 / 407). The
JS throws only when it reaches the element (E:536), so an unknown type on an element that finds no segment passes there.

## 3. Operation order, fused multiply-add, build flags

- O1. One JS expression becomes one Rust expression with the same grouping. JS and Rust share precedence and left
  associativity for `+ - * /`, so a literal transcription is correct; `a * b / c` is `(a * b) / c` (E:271, 280, 298,
  702-703, 744, 776, 926, 944). Reassociation, distribution, replacing `x / y` by `x * (1 / y)` and hoisting a
  division out of a loop are review findings. Constants are never pre-divided (`Math.PI / 12` stays a division).
- O2. `x -= a * b` is `x = x - (a * b)` (E:213, 217, 220). Sums run in loop order (E:69, 983, 1031).
- O3. No fused multiply-add. Sources of proof, all needed: (a) code: `mul_add` is banned; (b) rustc emits separate
  multiply and add and never contracts them (DEDUCED: it sets no fast-math or contract flag; not re-read in the
  reference here); (c) wasm32-unknown-unknown has no fused instruction without `relaxed-simd`, and x86_64 baseline has
  none without `+fma`; (d) a canary test `no_fma`: three f64 triples where `a * b + c` and the fused result differ,
  through `std::hint::black_box`, asserted on every target in `fmath` tests and exported in the harness build.
  aarch64 has a fused instruction in its baseline, so (b) + (d) are the only guard there: the canary must pass before
  an aarch64 build is trusted (no aarch64 run exists today: residual).
- O4. Build flags, ONE guard that no flag route can bypass: in `lib.rs`, next to the existing refusal at lib.rs:7,
  `#[cfg(any(target_feature = "fma", target_feature = "relaxed-simd", target_feature = "simd128"))] compile_error!`.
  It sees the final feature set whatever set it (`RUSTFLAGS`, `CARGO_ENCODED_RUSTFLAGS`,
  `CARGO_TARGET_<TRIPLE>_RUSTFLAGS`, `.cargo/config.toml`, `target-cpu`). Secondary, in the place that runs
  cargo today (LOCAL-MEASURED here: the pytest wrappers, `compiler/tests/test_reader_core_r2.py` and its siblings; no
  shell build script exists; 5c gives them one shared helper): refuse a build when any of those three variables is
  set or a `.cargo/config.toml` with `rustflags` exists. Profile as `native/Cargo.toml`
  (opt 3, codegen-units 1, overflow-checks on). T-5c-4 includes a build with `-C target-feature=+fma` that must fail.
- O5. Lint (source test in 5c, fails the build). Inside `facade/`, `tables.rs`, `value.rs`, as a method call AND as a
  path call (`x.sin()` and `f64::sin(x)`): `mul_add`, `powi`, `powf`, `pow`, `sin`, `cos`, `tan`, `asin`, `acos`,
  `atan`, `atan2`, `hypot`, `cbrt`, `exp`, `ln`, `log`, `to_radians`, `to_degrees`, `max`, `min`, `round`, `signum`,
  `clamp`, `rem_euclid`; any `libm::` path outside `fmath.rs`; `sort_unstable`, `total_cmp`; `HashMap`, `HashSet`,
  `BTreeMap`, `BTreeSet` iteration (lookups are allowed); a cast `as` to any integer type from a float outside
  `count()`; the token `f32` outside `facade/meshes.rs`. Integer `min`/`max` on `usize` is written `usize::min` in an
  allow-list of named lines so the float ban can stay textual.
- O6. f32 exists only in `facade/meshes.rs` (row R4). No flush-to-zero mode is ever set.

## 4. The tagged element tap

Hook points in E (the only three places that push vertices): `_emitRaw` (E:368), `emitOne` (E:964), `soup` (E:384).
`Out` gets `tap = null` and a context `{wall, elem, etype, part}` that the Builder sets before each group of calls;
`get()` stores the renamed name on the entry so `emitOne` can report it. With `tap === null` no extra work is done.

Record (canonical bytes): `u8 kind` (0 fan polygon, 1 triangle soup), `u8 etype`, `u8 part`, `u8 0`, `u32 seg`
(0xFFFFFFFF for soups), `u32 wall`, `u32 elem` (indices in record order; 0xFFFFFFFF when not an element), `u32 nv`,
`u32 name_len`, name (UTF-8, after `rename` and the stone rule E:359-364), then per vertex 8 f64: P (world), N, UV.
Triangles are implied: fan `0, k, k+1` (E:374, 974); soup `3i, 3i+1, 3i+2` (E:389). Because they are implied, L-A
cannot see index or material-order errors: L-B does (section 7). Parts 1, 2 and 3 carry `etype` 0 and `wall` = `elem`
= 0xFFFFFFFF: the JS keeps no element identity for a spandrel fill (E:462 pushes bare polygons), so the tap does not
invent one.

`etype` (fixed numbers; dispatch E:473-536): 0 none, 1 window, 2 balcony_door, 3 door, 4 shop, 5 shop_door, 6 portal,
7 column, 8 balconette, 9 console, 10 balcony, 11 oriel, 12 stoop, 13 shutter, 14 cornice, 15 band, 16 awning.

`part` (fixed numbers; the rule that emits):

| part | Name | JS site | Slice | part | Name | JS site | Slice |
|---|---|---|---|---|---|---|---|
| 1 | wall (band rectangles) | E:1006, 1009 | 5c | 21 | hood (+ oculus) | E:539-558 | 6b |
| 2 | wall_gap (clipped source triangles) | E:1025 | 5c | 22 | voussoir | E:696 | 6b |
| 3 | wall_fill (arch spandrels; needs `archGeom`, `arc`) | E:1035 | 5c | 23 | portal_infill | E:672 | 6b |
| 4 | rest_wall | E:1095-1099 | 5c | 24 | column | E:740 | 6b |
| 5 | steep_roof | E:1095-1099 | 5c | 25 | frame_arched | E:621 | 6b |
| 10 | reveal | E:560 | 6a (arched branch E:563-573: 6b) | 30 | balconette | E:766 | 6c |
| 11 | pane (glass, door leaf, flat infill) | E:480, 499, 500, 504, 513 | 6a (arched panes E:479, 495: 6b) | 31 | balcony | E:837 | 6c |
| 12 | frame | E:585 | 6a | 32 | oriel | E:781 | 6c |
| 13 | sill | E:482 | 6a | 33 | cornice | E:915-921 | 6c |
| 14 | lintel | E:485 | 6a | 34 | bracket | E:929-938 | 6c |
| 15 | jack_arch | E:865 | 6a | 35 | dentil | E:940-948 | 6c |
| 16 | transom_bar, 17 head, 18 step, 19 kick | E:501-503, 506, 508, 514 | 6a | 36 | console, 37 stoop, 38 shutter | E:524, 874, 891 | 6a |
| 20 | archivolt, 26 keystone, 27 surround | E:653, 717, 721 | 6b | 39 | band, 40 awning | E:531, 533 | 6a |

6a's identity test therefore runs on parts 10 and 11 only for elements without an arch; the arched instances of those
two parts (F: 203 windows through `frameArched`, 5 doors through E:495) are gated in 6b. A stubbed element in 5c still
cuts its hole and adds its spandrel fills (E:460-463). The same numbers are what the R2-7 level filters read
(DESIGN.md 2.6), so they are assigned once, here, and never by a size test at run time.

## 5. Error codes and fail-closed behaviour

New in `error.rs` (400-419 are free today: LOCAL-MEASURED here from the enum):

| Code | Name | Raised for (JS site when one exists) |
|---|---|---|
| 300-304 | existing | truncated, non-canonical, range, stream table, counts (D:17-25, 37-42; rows D1, L2) |
| 400 | RecordStream | stream set, string table, raw float length, shape table, column table, not fully consumed (D:51-91, 120) |
| 401 | RecordToken | unknown token, id or back-reference out of range, depth (D:95-117); RO-3, RO-4, RO-5 |
| 402 | ShellCounts | every BSHL check except the two in 408 (D:129, 138-176, 196; row D2); `q_um` = 0 |
| 403 | TablesParse | kind (E:21), JSON or schema error, non-ASCII prefix, more than 17 digits, non-finite number |
| 404 | TablesSha | sha256 of the bytes differs from the 32 bytes the host passes from the index |
| 405 | RulesVersion | `style_version` is not the compiled `RULES = "o3e-facade@1"` |
| 406 | ElementType | E:536, checked up front (RO-8) |
| 407 | WallMaterial | E:324, 426, 784, checked up front for zones and spans |
| 408 | RecordMismatch | building, segment or FMAT counts differ from the records (D:133, 157, 206) |
| 409 | RuleNonFinite | non-finite value in a sort key or Set, non-finite float at the tap / `Out` (before pack; 500 stays pack's own) |
| 410 | Cell | unknown cell (E:265; E:270 has no check in the JS and would throw a TypeError) |
| 411 | RecordShape | missing key, wrong type or wrong length in FACD or FMAT (RO-1, RO-2, RO-6; JS TypeError or silent coercion) |
| 412 | RuleLimit | loop count over 4,096 |
| 413 | NoTables | facade tile before `o3e_tables_load` (E:1088); the glue loads and retries once |
| 419 | RuleInternal | an index the rules prove in range is not (never a panic; `clippy::indexing_slicing` is denied). Never reachable from input bytes: a 419 in the fault set is a test failure |

Rules: (1) a tile is one transaction: any code from any building means no blob (as the JS: the exception leaves
`expandTile`). (2) A rejected element (E:445, 456) is NOT an error: it is counted in `rejected`, emits nothing and cuts
no hole on its own segment, but its opening still cuts the other candidate segments (`foreign`, pushed at E:448 before
the rejection at E:456): port literally. (3) Tables: sha first, then parse, then version; a failed load leaves the
instance with no tables. (4) Error text is never compared with the JS; only "refused" against "accepted". (5) A tile
whose FACD has 0 layouts, or whose buildings all emit nothing, gives 0 facade draws and therefore the existing 205
(`tile.rs` `finish`: `require_fac && fac_count == 0`), exactly as the hybrid does today; the `{}` fallback of H:26 is
then never used. Fixture in T-6d-7: both sides return 205.

## 6. What is NOT in the Rust port

Decision rules: evidence -> layout record, all of `adapters/beamng/facade.py` outside `_emit` and what it calls,
including the admission validators and the `supplied=True` probes (E:4-5); they stay Python in the generator.
Encoders and gates: `records.py`, `shell.py`, `facade_file.py`, `facade_tables.py`, text and zone gates, `facades.py`
`Plan`. The F-I1 checker `facade_check.mjs` and the budget check (test side, JS). `facade_quant.mjs` (already
`pack.rs`). Material choice (FMAT content, `uv_scale` values). IDS / FEAT (6e only). Level filters E0/E1 and rectangle
records (R2-7). The clock in H:13, 44. The `inp.segments` shortcut (E:1090) and the returned `segments` (E:1101).

## 7. Acceptance per slice (measurable; none may be weakened)

| Slice | Tests (all must pass) | Fail-first shown before landing |
|---|---|---|
| 5a | T-5a-1 old vs new E, engine math: L-B digests equal on F (1,177 buildings) and on S_valid. T-5a-2 hook live: with core math the number of changed L-B floats is reported per part and is > 0. T-5a-3 tap neutral: L-B equal with the tap on and off; stub mode off = unedited output. T-5a-4 `sqrt` parity = 0 differences and `x ** 2` = `x * x`, each on 2,000,000 seeded values. T-5a-5 census per (etype, part, branch of section 8) on F and on S_valid, checked in. T-5a-6 S_valid exists, the UNEDITED E expands it, `facade_check` accepts it against the Python emitter, and the non-vacuousness checks of section 8 pass, all BEFORE the hook is added. One build-id move, old site kept | T-5a-1 against E with one `M.cos` wired to `sin`; T-5a-3 with a tap that reverses one polygon |
| 5b | T-5b-1 canonical re-serialisation of decoded FACD, FMAT, IDS, BSHL (keys sorted by UTF-8 bytes, row K4; numbers as 16 hex digits, -0 kept, Null distinct from absent): one sha256 from Rust native, Rust wasm32 and the JS decoder, on F, S_valid and the accepted part of S_hostile. T-5b-2 every table number bit-equal to `JSON.parse`. T-5b-3 fault set of DESIGN.md test 6 per chunk plus rows D1, D2: 100 % refused with 3xx or 4xx (never 419), 0 traps on wasm32, heap back to baseline. T-5b-4 every S_invalid fixture refused with its code. T-5b-5 helper truth tables V1-V4 equal the JS helpers | a decoder with one decimal count off by one; a decoder that multiplies by `1e-d` |
| 5c | T-5c-1 L-A identical for parts 1-5 on F and S_valid (elements stubbed, holes and fills live). T-5c-1b L-B identical against the oracle in stub mode (`setStub`), F and S_valid: this is what sees triangle indices and material order. T-5c-2 wasm32 = native. T-5c-3 `fmath` / helper units: `no_fma`, `js_sign`, `py_round`, PI bits, `sort_tuples` on signed zeros. T-5c-4 lint O5 and the `+fma` build refusal O4. T-5c-5 digest repeated 3 times in one process and in two processes | the neighbouring building's stream; the oracle with ENGINE math (count of failing buildings reported, must be > 0) |
| 6a, 6b, 6c | T-6x-1 L-A and L-B identical per part of the slice on F. T-6x-2 the same on S_valid, with its non-vacuousness checks. T-6x-3 wasm32 = native. T-6x-4 the S_hostile fixtures of the slice: Rust = JS oracle | as 5c, per part |
| 6d | T-6d-1 L-C identical, 24 tiles. T-6d-2 L-D with the masked set of section 1, both layouts (layout 2 hybrid through `add_raw`, layout 0 hybrid through `facade_quant.mjs` + `add_packed`), hybrid on CORE math; the unmasked core-alone digests are the new pinned map. T-6d-3 reported: equal or not to the pinned engine-math map; each differing tile listed with its first differing draw (finding 2). T-6d-4 `facade_check` (F-I1) passes on the Rust output. T-6d-5 GPU bytes equal to the core-math hybrid's; the difference from the engine-math 80,507,314 is reported (0 expected), not gated. T-6d-6 worker time per L2 tile p95 <= 50 ms on the 25 tiles (one core, node, paired with the hybrid in one pass) or reported with a profile. T-6d-7 404, 405, 413 fixtures; empty-FACD 205; an old-abi blob refused by the new parser and the reverse | the hybrid blob of another tile; tables with one byte changed |
| 6e | as plan 2.5: runs cover each draw's index range exactly once; feature rows = FACD building order on 1,177 buildings; `pick().feature` on 1,000 seeded rays per L2 tile; IDS absent -> "none" and the tile renders | a run table shifted by one triangle |

**Mutants.** One substitution each. Every mutant names the input that must make its test fail. The slice report shows
each one failing; a mutant that survives its named input is a finding (repair the fixture, or drop the mutant with the
reason written down), never a silent removal. Input "F" is an expectation from the census, to be confirmed in the run.

| Slice | Mutant | Test | Input that must fail it |
|---|---|---|---|
| 5b | divide replaced by multiply with `1e-d` | T-5b-1 | F (LOCAL-MEASURED here: `n / 1e3 != n * 1e-3` for 671 of n = 1..4,999) |
| 5b | `js_round` half-even at D:158 | T-5b-1 | Ho: z0 tie |
| 5b | BOM kept; depth limit 63; raw -0 normalised | T-5b-1 | Ho: BOM; Ho: depth 64; F (15 values) |
| 5b | Null as absent in `get_or`; `truthy(NaN)` false; `truthy` for `present` | T-5b-5 | the truth tables |
| 5c | `clip` boundary on the other side; `solve3` without pivoting; `2 * nh + 1` off by one; `f64::sin` | T-5c-1 | F (part 3 uses `arc` on 213 arched openings) |
| 5c | `signum` for `js_sign` | T-5c-1 | F (3 degenerate triangles) |
| 5c | `merge` tolerance 1e-3 | T-5c-1 | V: two wall triangles 0.5 mm apart in u |
| 5c | Set keeping -0 | T-5c-1 | V: wall from z = -1 with an element at `v[0] = -0.0` |
| 5c | zone boundary `<=` for `<` | T-5c-1 | V: band midpoint exactly on a zone edge |
| 5c | a rejected element cutting its own hole; a rejected opening not cutting foreign segments | T-5c-1 | V: the two explicit rejection fixtures |
| 5c | pick with `ki <= kb` (takes the last on a tie) | T-5c-1 | Ho: two coplanar overlapping segments |
| 5c | chain walk as a queue | T-5c-1 | Ho: three segments meeting at one corner |
| 5c | sticky `ru, rv` reset per polygon | T-5c-1 | V: two zones x two spans |
| 5c | fan as `0 1 3, 1 2 3`; materials in name order | T-5c-1b | F (roof + wall on 90 buildings: `..._roof_...` sorts before `..._wall_...`) |
| 5c | entry at first vertex instead of at `get()` | T-5c-1b | V: zone whose first `get()` emits nothing |
| 5c | `total_cmp` in `sort_tuples` | T-5c-3 | the signed-zero unit |
| 6a | box face order permuted | T-6x-1 | F (10,928 bands) |
| 6a | faces iterated in string order | T-6x-4 | Ho: `faces: "rf"` |
| 6a | `truthy` for `present`; `get_or` default on Null | T-6x-4 | Ho: sill `{}`; Ho: `sides: null` |
| 6a | twoSided normal as `0.0 - x` | T-6x-1 | F (275 awnings: N holds -0) |
| 6a | `hypot` as `sqrt(x*x + y*y)` | T-6x-1 | F (shutter louvres E:908, jack arches E:869) |
| 6b | arch step count without `- 1e-9` | T-6x-2 | V: arch 0.86 wide, rise 0.43 (LOCAL-MEASURED here with engine `atan2`: the quotient is 6.000000000000004, so 7 steps instead of 6; to be re-run on core math) |
| 6b | `(pi - 2 ta) * (i / (2 nh))` regrouped; `hypot` as sqrt | T-6x-1 | F (203 arched windows) |
| 6b | `x * x` written as `powf(2.0)` or `powi(2)` | T-5c-4 | the lint only (no numeric input is known to show it) |
| 6c | `pyRound` half-up | T-6x-2 | V: balconette 1.25 wide, spacing 0.5 (2.5 -> 2, half-up gives 3) |
| 6c | `f64::max` for `js_max` | T-6x-4 | Ho: balconette `c == a`, spacing 0 (NaN count: 0 balusters, the mutant draws 3) |
| 6c | oriel `wins` unsorted; `cmpTuple` first element only | T-6x-2; T-6x-4 | V: oriel with two windows given upper first; Ho: two windows with equal sill |
| 6c | `count()` hoisted out of `if (c - a > bw)` | T-6x-4 | Ho: cornice spacing 0 with `c - a <= bw` |
| 6d | f32 cast before the origin subtraction; f32 cast before the uv scale | T-6d-1 | F |
| 6d | `acc` in name order | T-6d-1 | F |
| 6d | `nv == 0` material kept | T-6d-1 | V: the empty-`get()` zone fixture (the core then meets a 0-vertex mesh) |
| 6e | FEAT runs taken before the half/float partition | 6e run test | F (874 float-uv draws, R2-4a) |

**Dropped from revision 1 as dead (they cannot fail any test; the lint or a review rule guards them instead):**
`POW10` via `powi` (every power of ten up to 1e15 is exact in f64, so the bits are equal); `powi(2)` for `x * x`
(the same product); `linspace` last element computed (only used with n = 17, E:545, 554: 16 * (pi / 16) is exactly
pi, checked here, and the 2 pi list drops its last element); `Math.trunc` as `floor` in dentils (both give no
iterations below 1); `pyRound` with `trunc` (every use is clamped by `max(1, ..)` or `max(2, ..)`); edge skip
`L < 1e-6` as `<=`; "uv scale before the frame change" (H:35-37 never reframes UV); unstable sort (Rust's unstable
sort is an insertion sort, hence stable in effect, below about 20 items, and no rule sorts more); De Morgan rewrites
of E:397 and E:1017 (they differ only when a NaN reaches the guard, and no input does that with finite output).
The pick-rule mutant "no tie rule" is replaced by `ki <= kb`: candidates come in ascending order (E:436), so
dropping `i < best` changes nothing.

**Invalid fixtures the core must refuse (no blob)** = S_invalid plus: tables of another kind (403), another
`style_version` (405), one changed byte (404), `1e400` (403); FACD forward back-reference (401), non-canonical varint
(301), counts of 2^32 - 1 (302 / 304), short X stream (402); a facade tile before the tables (413).

## 8. Where Fells cannot prove the port: census and the three synthetic sets

LOCAL-MEASURED (here), instances on the 24 tiles: window 27,828; band 10,928; door 1,646; shop 593; shop_door 285;
awning 275; shutter 94 (louvred 84, panel 10); cornice 84 (brackets 62, without brackets 22, dentils 84, frieze 7);
balconette 30; stoop 19 (rail 6); column 18; console 11; portal 5 (all 5 with mullions and with transoms);
**balcony_door 0; balcony 0; oriel 0**. Branches: arched window 203 (all with a modelled frame -> `frameArched`),
arched door 5, keystone 35, jack arch 31, surround 9 (all with `ped` > 0), hood 2 (both round with oculus), door
transom 20, door head 1,641, door step 1,466, shop with a frame 3, window `frame.mullion` 6,975, window
`frame.mullions` 3, `frame.transom` null 18, wall_zones 1 building, spans 36 walls, rest_wall 688 and steep_roof 90
buildings, mats value null 11, roof name 85 / null 5 / absent 1,087.
Never taken on F (0 instances): a window with a non-modelled frame, flat or arched (E:477-480); frame `width` /
`depth` / `sides` defaults; hood kind `flat`; surround with `ped` = 0; balcony slab, french and round; every oriel
shape; `mats` absent (plain `Out`); an empty segment; a non-ASCII string; a non-integer count.
NOT measured here (needs expansion; T-5a-5 must count them): `rejected` elements; arched window with rise < 0.2,
with `frame.transom` null, with `frame.mullion`; portal mullion inside against outside the arch (E:682) and transom
below against above the springing (E:689); the `L < 0.7` oriel edge; per-part triangle counts.

**S_valid** (Python-encoded with `records.py` / `shell.py`; accepted by the Python admission validators; the Python
emitter checks it through `facade_check`; target of T-5a-1, T-5a-6, T-5c-1, T-6x-2). At least 3 records, with
different numbers, for each: balcony_door; balcony x {slab, french, round}; oriel x {box, canted, round} with 0, 1
and 2 windows and one edge shorter than 0.7; window with a flat and with an arched non-modelled frame; frame
`width` / `depth` / `sides` defaults; arched window with rise below and above 0.2, with and without `frame.transom`,
with `frame.mullion`; window with `frame.mullions`; hood flat and round; surround with `ped` 0 and > 0; door with
and without head, step, transom; cornice with and without brackets, dentils, frieze; portal with mullions inside and
outside the arch span and transoms below and above the springing (E:682, 689), with and without zones (wall type
null, E:517); shop with a frame; column; console; stoop with rail; two-zone x two-span wall; and the fixtures named
"V:" in sections 2 and 7.
**Non-vacuousness (asserted in T-5a-6 and again in every T-6x-2):** per record `rejected == 0`, except the two
fixtures built to be rejected, which assert `rejected == 1`; every target (etype, part, branch) is hit by at least 3
tap records with `nv >= 3`; every part number of section 4 and every etype 1-16 appears in the union of F and
S_valid; the census of T-5a-5 lists S_valid beside F so an empty cell is visible.

**S_hostile** (hand-built bytes or records the Python validators would not admit; no Python check; compared Rust
against the JS oracle, or refused by Rust where the row says RO): the fixtures named "Ho:" in sections 2 and 7,
among them K2, K3, K5, N2, N3, R2 tie, S2 BOM, L1, the tie and NaN-count cases. Each states its expected result:
"equal to JS" or a code.

**S_invalid** (must be refused with the stated code, T-5b-4; never part of an identity test): the fixtures named
"I:" in section 2 (RO-1, RO-2, RO-6, V6, V7, N5, S1, Z3) and unknown element type (406), also on an element that
finds no segment (RO-8); a zone material absent from the tables (407).

The census is rerun on the first city chunks (plan section 7 item 5).

## 9. Adversarial self-review

- The strict domain (RO-1..9) makes Rust stricter than its oracle. That is deliberate (the Python authority raises in
  most of those cases; the JS coerces), but it means "Rust = JS" is not the whole contract. If a real record ever
  hits an RO refusal the tile is lost, not degraded. The Fells census shows none; a city may differ.
- Correction to revision 1: it said S is the only cover for the portal `** 2` lines. LOCAL-MEASURED (here): Fells has
  5 portals, all with mullions and transoms, so E:682 and E:689 do run on F. Which branch of each line they take is
  not measured, so S_valid still carries all four.
- The oracle is edited in the same slice that creates it (5a). T-5a-1 proves "no change" only where a class occurs;
  S_valid is the only cover for oriel and balcony, and it is expanded by the very file under edit. The independent
  check there is the Python emitter through `facade_check`, with its 1 mm tolerance, not bits. `setStub` is one more
  edit of that file; T-5a-3 covers it.
- The review showed that 9 of my revision-1 mutants were dead. Most replacement inputs (every "F" row, the chain-walk
  fixture, the 1e-9 guard on core math) are still expectations, not runs; the survive-means-finding rule in
  section 7 is what keeps them honest. Some S_valid fixtures (zone-edge midpoint, 0.5 mm gap) may turn out not to
  pass the Python validators; they then move to S_hostile and lose the Python check.
- Rows K1, K4 and finding 4 rest on reading and grep, now confirmed by the reviewer's independent grep. I did not
  list every one of the 54 `Math.min/max` sites singly (row M4 covers them by rule).
- "rustc never contracts" (O3 b) and "Rust's decimal parser is correctly rounded" (N5) are stated from knowledge,
  not from a document read here; both are backed by a test and are HYPOTHESIS until those run. The ECMAScript limits
  (sqrt not exact by specification, 20 significant digits) are PUBLISHED but cited from memory.
- The 4,096 loop cap (R5) is an ESTIMATE of "far above any real facade"; no measurement of the largest real count.
- Whether 6d changes the blob's `abi` field at all is not decided by the plan; the masked set covers both answers.
- The oracle design itself (JS trio on core math, four digest levels) was not shown wrong by the review; the defects
  were in the test contract around it.
- Not designed here: the abi 4 signatures, `facade/meshes.rs` run counting for FEAT, speed of the generic `Value`.

## 10. Review and disposition

Written by Claude Fable 5.2. AGENTS.md requires a reviewer of a different model family: **Codex or Gemini**,
read-only, verdict in `reviews/`. Revision 1 was reviewed by Gemini (`reviews/R2-5n-review.md`, CHANGES-REQUIRED);
revision 2 needs a re-review by Codex or Gemini.

| Finding | Verified against | Disposition | Change made |
|---|---|---|---|
| 1 L-D mask | out.rs:251-260, 187-191; core_glue.mjs:124-130, 188-197 | accepted | exact masked set, per-field asserts, both entry points (section 1, T-6d-2) |
| 2.1 `powi` | arithmetic: 10^15 < 2^53 | accepted | dropped; multiply-by-`1e-d` kept with a measured input |
| 2.2 pick tie | E:430-436 | accepted | mutant is now `ki <= kb` with a fixture |
| 2.3 `linspace` in 5c | E:545, 554 | accepted, and further: dead in 6b too (16 * (pi/16) = pi exactly) | dropped |
| 2.4 L-B mutants under L-A | section 4 record format | accepted | `setStub` + T-5c-1b |
| 2.5 `cmpTuple` | E:94, 799, 1001 | accepted | moved to 6c with a hostile fixture; signed-zero order is a unit test |
| 2.6 `f64::max` | E:774 | accepted | moved to 6c with a NaN-count fixture |
| 2.7 `pyRound` in 6a | E:774, 924 | accepted | moved to 6c with a tie fixture; the `trunc` variant dropped as dead |
| 2.8 dentil `trunc` | E:942-943 | accepted | dropped |
| 2.9 uv scale / frame | H:35-37 | accepted | replaced by two f32-cast mutants |
| 2.10 De Morgan | E:397, 1017 | accepted | dropped as mutants; kept as a review rule (Z3) |
| 3.1 S mixes valid and invalid | records.py:152; D:48, 60 | accepted | S_valid / S_hostile / S_invalid (section 8) |
| 3.2 portal `** 2`, sub-branches | E:682, 689; census | accepted in part: F does run both lines (5 portals), revision 1's sentence was wrong | S_valid extended; section 9 corrected |
| 3.3 non-vacuous | E:445, 456 | accepted | checks in section 8, T-5a-6, T-6x-2 |
| 4 V4 / H:30, FMAT schema, E:985 | H:26-30; D:205-212; E:985 | accepted | V4 rewritten, new row V7 |
| 5 6a/6b boundary | E:478-479, 494-495 | accepted | arched part 11 in 6b (section 4) |
| 6 O4 / O5 bypasses | lib.rs:7-8 | accepted | `compile_error!` on target features; wider lint |
| 7 `1e400`; non-finite | N5, Z3, 409 | accepted | finite check, digit counting, RO-9 |
| 8.1 sample count | M2, T-5a-4 | accepted | 2,000,000 in both |
| 8.2 T-6d-5 | DESIGN.md 2.8 | accepted | gated against the core-math hybrid |
| 8.3 L2 citations | D:37, 57 | accepted | cited |
| 8.4 part 3 tap ids | E:462, 1029-1035 | accepted | stated: no element identity |
| 8.5 legacy accessors | V8 `Object.prototype` | accepted | 12 names in K1 |
| M1 wasm32 arithmetic | D:138-186; streams.rs:17-28; native/Cargo.toml:14 | accepted | row D1 |
| M2 late bounds | D:188, 196 | accepted | row D2; 419 never from input |
| M3 cornice `count()` | E:924-926 | accepted | R5 rule + fixture + mutant |
| M4, M5, M6, M7 | duplicates of 7, 4, 1, 6 | accepted | as above |
| M8 UTF-16 sort | K4 | accepted | writers compare UTF-8 bytes; fixture |
| M9 empty FACD | tile.rs `finish` (`require_fac && fac_count == 0`); H:26 | accepted | section 5 rule 5, T-6d-7 fixture |

No finding was rejected. Open after this revision: the "F" mutant inputs are expectations until run; whether the
blob `abi` field moves in 6d; coordinator answers to the five questions of `handoffs/R2-5n-1.md`.
