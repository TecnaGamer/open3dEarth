# R2-5n: invariant note for the facade rules port (JS -> Rust)

- TASK: R2-5n. Role: designer (read-only on code). Model: Claude Fable 5.2. Date: 2026-12-16, 8:55 PM EST (machine clock).
- Makes exact: R2-56_PLAN.md sections 1, 2.4, 2.5, 4. Owner decision O1 (plan section 8): rules fully in Rust, no
  JavaScript facade code shipped.
- Read in full: R2-56_PLAN.md; `compiler/instr/js/facade_expand.mjs` (E, 1,102 lines), `o3i_facade.mjs` (D, 214),
  `reader_hook.mjs` (H, 45), `facade_quant.mjs`; r2/DESIGN.md 2.6-2.10; `native/o3e-reader/src/{error,fmath,lib,bytes,
  streams}.rs`, `Cargo.toml`, `native/Cargo.toml`. Read in part (grep): `abi.rs`, `out.rs`, `pack.rs`, `names.rs`,
  `compiler/instr/{records,shell,facade_tables}.py`, `compiler/web/facades.py`, `adapters/beamng/facade.py`,
  `compiler/tests/test_r24a_facade.mjs`, R2-4_DESIGN.md section 10 table.
- Site references are `E:line`, `D:line`, `H:line`. Labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE |
  HYPOTHESIS | SPECULATION. "LOCAL-MEASURED (here)" = one grep or one node/python snippet run for this note (nice 19,
  one core, about 2 s; records decoded, nothing expanded). No cargo build, no browser, no test suite was run.

## 0. Findings that change the plan's wording (read first)

1. LOCAL-MEASURED (here, grep): `Math.sin` and `Math.cos` are each called 17 times on 14 lines (E:283, 298, 545, 554,
   705-707, 710-713, 750-752), not "9 lines" (plan 0.5). `hypot` 11 sites, `atan2` 1, `sqrt` 3, `**` 2: as the plan says.
2. DEDUCED: plan 2.5 criterion 6d ("blobs byte-equal to the hybrid blobs, 33 digests unchanged") cannot be promised.
   The pinned hybrid digests were made with ENGINE math; the Rust rules use libm. The two differ by 1 ulp of float64 at
   some sin/cos/hypot results (DESIGN.md 2.8). After float32 conversion almost every difference vanishes (ESTIMATE:
   about 2^-29 per affected value, so an expected count well below 1 on Fells), but the weld works on exact float32
   bits, so one flip moves a digest. Corrected criterion in section 7 (6d): equality against the hybrid run with CORE
   math is the gate; equality with the pinned engine-math digests is reported, and a difference is listed, not failed.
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
   port; named so nobody extends `setMath` to it by reflex (DESIGN.md 2.8 says it would get one).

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
missing function throws. `sqrt` is not in the hook: see row M2.

**Corpus.** C1: the 24 L2 objects with FACD of `<data>/instr5/site_r24c2`, build 11d01dc0870ed760, roots from its
index.json (LOCAL-MEASURED here: 24 tiles, 1,177 buildings). C2: the synthetic set S of section 8 (checked-in bytes
under `native/o3e-reader/tests/fixtures/facade/`, written by the Python encoders `records.py` / `shell.py`).

**Comparison levels and digests** (all sha256 over a canonical byte stream; floats as raw little-endian bits):

| Level | Unit | Canonical bytes | JS side | Rust side | Gate of |
|---|---|---|---|---|---|
| L-A tap | building | section 4 records in emission order, then `u32 rejected` | tap in E | `emit.rs` | 5c, 6a-c |
| L-B arrays | building, material in `Out.m` order | name, nv, P, N, UV as f64, T as u32 | `expandBuilding().mats` | `Out` | 5a, 6a-c |
| L-C meshes | tile, mesh in `acc` order (H:15-43) | name, nv, ni, P, N, UV as f32, I as u32 | `facadeMeshes()` | `facade/meshes.rs` | 6d |
| L-D blob | tile | `TileOut` bytes, header bit 3 masked | hybrid: JS meshes -> `o3e_tile_add_raw` | core alone | 6d |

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

| # | JS semantic, sites | Rust rule (exact) | Fixture / test; mutant that must fail |
|---|---|---|---|
| V1 | Python truthiness `truthy()` E:26-31 (32 call sites) | `truthy(Option<&Value>)`: false for missing, Null, false, Num == 0 (both zeros), "", [], {}; NaN is TRUE | 14-value truth table against the JS helper; mutant: NaN false |
| V2 | "present" = `x !== null && x !== undefined` E:475, 511, 615, 644 | `present()`: key exists and is not Null. NOT `truthy` (`sill: {}` and `transom: 0` are present) | S: sill `{}`, transom 0; mutant: `truthy` for `present` |
| V3 | `get(o,k,dflt)` own-key test E:32; uses E:531, 533, 588, 600, 623, 633, 787, 838, 918 | `get_or`: key exists (even Null) -> the value; default only when absent | S: `sides: null`; mutant: Null treated as absent |
| V4 | JS `\|\|` truthiness E:314, 318, 332, 339, 341, 434, 437, 453, 465, 985; H:30 | typed per site: list-or-empty (314, 318, 434, 437); `mats`: Dict (even empty) = library mode, Null/absent = plain `Out` (332, 1091); name-or-key: non-empty Str, else key (339, 341, 985) | S: `mats: {}`, mats absent, mat value null (11 on Fells) and ""; mutant: empty `mats` as plain |
| V5 | implicit coercion (undefined -> NaN, null -> 0, string `+`, `Number()` E:962) | none. `num()`, `pair()` (exactly 2), `str()`, `list()`, `dict()` return 411 on any other type or length. RO-1 | S: missing `depth`, `u` of length 3, `ped` absent (JS draws no pediment; Python raises) |
| V6 | JS TypeError on property of null/undefined (e.g. `e.frame.style` E:476, `ar.rise` E:518) | 411 | S: portal without `arch` |
| K1 | prototype-chain lookup `obj[name]` without own test: E:264, 270, 323, 338, 426, 783; H:30 | own keys only; a miss is 410 / 407 where the JS throws; names `__proto__`, `constructor`, `toString`, `valueOf`, `hasOwnProperty`, `isPrototypeOf`, `propertyIsEnumerable`, `toLocaleString` are refused as material or cell names (411). RO-2 | S: wall material `constructor`; FMAT mat `toString` |
| K2 | `d[k] = ...` with k = `__proto__` sets the prototype D:112 | shape key `__proto__` -> 401. RO-3 | hand-built FACD |
| K3 | duplicate keys in a shape: last value, first position D:112 | 401. RO-4 (the Python encoder cannot write one) | hand-built FACD |
| K4 | integer-like keys enumerate first in JS | no rule needed: no `for in`, `Object.entries`, `JSON.stringify` on the path; `Object.keys` only counts (E:29); spread D:207 is order-free. LOCAL-MEASURED (here): 0 such keys in the tables. Test writers sort keys by UTF-8 bytes on both sides | 5b canonical writer |
| K5 | column and back-reference paths are strings joined with U+0000 / U+0001 D:82, 103, 112 | build the identical byte string (do not use tuples: a key holding U+0000 collides in JS) | S: key with U+0000, Rust = JS decoder |
| N1 | `n / 10 ** d` D:116 | `POW10[d]`, 16 exact f64 literals, d in 0..=15, ONE division. Never `powi` | oracle self-check: engine `10 ** d` bits = table; mutant: `n * 1e-d` |
| N2 | integers and deltas are doubles D:19, 77, 135, 160, 170 | varint as `Reader::uvar` (bytes.rs:44: <= 8 bytes, canonical, <= 2^53-1: same limits as D:21-22); running sums in f64 in the JS order | 5b digests; S: sum crossing 2^53 |
| N3 | raw float64 D:63-64 | bits kept, -0 kept; NaN and infinities -> 401. RO-5 (the oracle accepts them) | hand-built FACD |
| N4 | number -> string | only inside error messages (E:265, 324, 426, 536, 784; D:117): codes, text never compared | - |
| N5 | tables: `JSON.parse` (tile_worker.mjs:58) | strict RFC 8259 parser in `tables.rs`; no BOM, no duplicate key, numbers by the JSON grammar and at most 17 significant digits (403 otherwise), then `str::parse::<f64>` | every table number bit-equal to `JSON.parse` (plan 5b); HYPOTHESIS until then |
| R1 | `pyRound` E:33-38, uses E:774, 924 | literal port (`floor`, subtract, `f % 2.0 == 0.0`); NaN in -> NaN out | unit table incl. -2.5, -1.5, 0.5, 2.5; mutants: half-up; `trunc` for `floor` |
| R2 | `Math.round` D:158 | `fmath::js_round` (fmath.rs:5) | S: `z0 / q` on a tie (hand-built; finding 7); mutant: half-even |
| R3 | `Math.trunc/ceil/floor` E:34, 278, 287, 704, 905, 942 | `f64::trunc/ceil/floor` (IEEE-exact) | arch step count; mutant: drop `- 1e-9` |
| R4 | Float32Array store H:29-37 | compute in f64 (subtract origin, multiply scale), then `as f32` | L-C; mutants: scale before frame; f32 one step early |
| R5 | loop bounds that are doubles: E:701 (`ring.n`), 775, 877 (`steps`), 906, 926, 943, 280 | `count(n)`: NaN or <= 0 -> 0 passes; record-given counts must be integers (411); any count > 4,096 -> 412. Inside the loop the index is `f64::from(i)`. RO-6 | S: `steps` 2.5; `spacing` 0 (JS never ends) |
| M1 | `sin, cos, atan2, hypot` (finding 1; E:240-935) | `fmath::{sin, cos, atan2, hypot}` only = crate `libm =0.2.16`, `default-features = false` (Cargo.toml:14; LOCAL-MEASURED here: that switches off libm's `arch` feature, its only default). No own routines. A libm version change is a digest-list change with review | smoke digest 270c6f2f... native = wasm (DESIGN.md 2.7.6); mutant: `f64::sin`; `hypot` as `sqrt(x*x+y*y)` |
| M2 | `Math.sqrt` E:682, 689, 1064 | `f64::sqrt`. DEDUCED: IEEE-754 squareRoot on wasm (`f64.sqrt`) and x86_64. ECMAScript does not promise it for the engine, so: parity test engine vs core on 2,000,000 seeded values through a harness-only export; a non-zero count moves `sqrt` into `setMath` | T-5a-4 |
| M3 | `x ** 2` E:682, 689 | `x * x` on both sides (5a edits the JS) | engine `x ** 2 === x * x` on 1,000,000 seeded values and on S portals; mutant: `powi(2)` |
| M4 | `Math.min/max`, 2 to n arguments, spread E:91 | left fold of `fmath::js_min/js_max` (NaN wins, -0 < +0). Hand-written `<` tests stay hand-written | mutant: `f64::max` (changes `Math.max(2, NaN)` E:774) |
| M5 | `Math.sign` E:1072 | new `fmath::js_sign`: 1, -1, else x itself (+-0, NaN). `f64::signum` is wrong: it gives 1 for +0 | Fells (3 degenerate triangles); mutant: `signum` |
| M6 | `Math.PI`; `%` E:37, 700; D:28 | `core::f64::consts::PI` (bits asserted); `%` on f64 (exact, sign of the dividend, as JS) | unit |
| Z1 | -0 | kept everywhere: negate with `-x` (E:177, 356), never `0.0 - x`; no `+ 0.0`; `==` treats both zeros equal (E:85, 432). ONE place changes it: `Set.add` turns -0 into +0 (E:956-958, 962) and the port must too | Fells (finding 6); S: element `v[0] = -0.0`; mutants: `0.0 - x`; Set keeping -0 |
| Z2 | infinities as start values E:113, 182, 1021; an empty segment keeps u0 = +inf, u1 = -inf (E:197) | IEEE; no early error on a non-finite intermediate | S: segment with 0 triangles |
| Z3 | NaN | refused (409) at: any sort key, any Set member, every float given to the tap / `Out`. Elsewhere IEEE: guards written `!(a < b && ...)` (E:142, 155, 397, 1017, 1044) keep that exact form | S: arch rise 0; mutant: De Morgan rewrite of E:397 |
| H1 | `.sort(cmpTuple)` E:94, 799, 1001; numeric sort after a Set E:959, 962 | `sort_by` (stable) with `cmp_tuple` (first `<` or `>` decides, then length); keys checked finite first. Never `sort_unstable`, never `total_cmp` (it orders -0 before +0; JS calls them equal and keeps input order) | S: holes at u = -0.0 and +0.0; mutants: unstable sort; first element only; `total_cmp` |
| H2 | span pick tie rule E:430-433; `todo.pop()` E:249 | literal: `ki < kb \|\| (ki == kb && i < best)`; chain walk is last-in first-out, j ascending | mutants: no tie rule; queue for stack |
| A1 | array holes / undefined | none reach a rule: `new Array(n)` is filled at once (E:40, 112; D:12, 103); list lengths are checked by V5 | - |
| A2 | shared objects: a back-reference returns the same object D:104 | may clone or share: DEDUCED the rules never write into a record (all field writes are on Segment, Region, Out, Builder) | reviewer greps assignments |
| A3 | sticky state in `wallPieces`: `ru, rv, d` reassigned inside closures E:953-997, 1033 | one mutable `cur` (material, ru, rv) with the same assignment points; not recomputed per polygon | wall_zones + spans fixtures |
| J1 | `Out.m` Map E:331 | `Vec<(name, mesh)>` + index; entry made at `get()` (finding 4); never `BTreeMap` | mutants: name order; entry at first vertex |
| J2 | `acc` Map H:15; skip `nv == 0` H:19 | Vec in first-seen order over buildings | L-C |
| S1 | string length and slicing: only `PREFIX.length` E:338 and `"solid_".length` E:363 | tables check (403): the three prefix constants and every `stone_boxes` name are ASCII, names start with `solid_`; then byte slicing = UTF-16 slicing. No other length, index, case or ordering of strings exists on the path | tables fixture with a non-ASCII prefix |
| S2 | `TextDecoder("utf-8", {fatal: true})` D:48 | `str::from_utf8` (strict), then strip ONE leading U+FEFF (the decoder drops a BOM; names.rs:92 already does this) | S: string with BOM; mutant: BOM kept |
| S3 | string equality `===` | byte equality (both sides well-formed) | - |
| S5 | `faces.includes(c)` E:378-382 | `Str` required; test membership in the fixed order f, t, b, l, r (finding 3) | S: `faces: "rf"`; mutant: iterate the string |
| L1 | recursion: `walk` depth > 64 refused D:95 | same limit (depths 0..=64 pass); rules are iterative | S: depth 64 passes, 65 refused |
| L2 | stream table D:34-44: `readU` accepts non-canonical and unbounded varints | `Reader::uvar` + `streams::size` (u32). RO-7. Needs a variable-count `split` (>= 7 streams, types 1..7 then 8 or 9: D:51, 75) | fault set |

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
- O4. Build flags: profile as `native/Cargo.toml` (opt 3, codegen-units 1, overflow-checks on). `RUSTFLAGS` must hold
  no `target-cpu`, no `target-feature` (so no `+fma`, no `+relaxed-simd`, no `+simd128`), no `-Z` flag; the build
  script asserts it. `lib.rs:7` already refuses big-endian and x87.
- O5. Lint (source test in 5c, fails the build): inside `facade/`, `tables.rs`, `value.rs` none of `mul_add`, `powi`,
  `powf`, `.sin(`, `.cos(`, `.tan(`, `.atan2(`, `.hypot(`, `.exp(`, `.ln(`, `.max(`, `.min(`, `.round(`, `.signum(`,
  `.clamp(`, `sort_unstable`, `total_cmp`, `HashMap` iteration, ` as u32` / ` as usize` on a float outside `count()`.
- O6. f32 exists only in `facade/meshes.rs` (row R4). No flush-to-zero mode is ever set.

## 4. The tagged element tap

Hook points in E (the only three places that push vertices): `_emitRaw` (E:368), `emitOne` (E:964), `soup` (E:384).
`Out` gets `tap = null` and a context `{wall, elem, etype, part}` that the Builder sets before each group of calls;
`get()` stores the renamed name on the entry so `emitOne` can report it. With `tap === null` no extra work is done.

Record (canonical bytes): `u8 kind` (0 fan polygon, 1 triangle soup), `u8 etype`, `u8 part`, `u8 0`, `u32 seg`
(0xFFFFFFFF for soups), `u32 wall`, `u32 elem` (indices in record order; 0xFFFFFFFF when not an element), `u32 nv`,
`u32 name_len`, name (UTF-8, after `rename` and the stone rule E:359-364), then per vertex 8 f64: P (world), N, UV.
Triangles are implied: fan `0, k, k+1` (E:374, 974); soup `3i, 3i+1, 3i+2` (E:389).

`etype` (fixed numbers; dispatch E:473-536): 0 none, 1 window, 2 balcony_door, 3 door, 4 shop, 5 shop_door, 6 portal,
7 column, 8 balconette, 9 console, 10 balcony, 11 oriel, 12 stoop, 13 shutter, 14 cornice, 15 band, 16 awning.

`part` (fixed numbers; the rule that emits):

| part | Name | JS site | Slice | part | Name | JS site | Slice |
|---|---|---|---|---|---|---|---|
| 1 | wall (band rectangles) | E:1006, 1009 | 5c | 21 | hood (+ oculus) | E:539-558 | 6b |
| 2 | wall_gap (clipped source triangles) | E:1025 | 5c | 22 | voussoir | E:696 | 6b |
| 3 | wall_fill (arch spandrels) | E:1035 | 5c | 23 | portal_infill | E:672 | 6b |
| 4 | rest_wall | E:1095-1099 | 5c | 24 | column | E:740 | 6b |
| 5 | steep_roof | E:1095-1099 | 5c | 25 | frame_arched | E:621 | 6b |
| 10 | reveal | E:560 | 6a (arched branch 6b) | 30 | balconette | E:766 | 6c |
| 11 | pane (glass, door leaf, flat infill) | E:479, 480, 495, 499, 500, 504, 513 | 6a | 31 | balcony | E:837 | 6c |
| 12 | frame | E:585 | 6a | 32 | oriel | E:781 | 6c |
| 13 | sill | E:482 | 6a | 33 | cornice | E:915-921 | 6c |
| 14 | lintel | E:485 | 6a | 34 | bracket | E:929-938 | 6c |
| 15 | jack_arch | E:865 | 6a | 35 | dentil | E:940-948 | 6c |
| 16 | transom_bar, 17 head, 18 step, 19 kick | E:501-503, 506, 508, 514 | 6a | 36 | console, 37 stoop, 38 shutter | E:524, 874, 891 | 6a |
| 20 | archivolt, 26 keystone, 27 surround | E:653, 717, 721 | 6b | 39 | band, 40 awning | E:531, 533 | 6a |

A stubbed element in 5c still cuts its hole and adds its spandrel fills (E:460-463). The same numbers are what the
R2-7 level filters read (DESIGN.md 2.6), so they are assigned once, here, and never by a size test at run time.

## 5. Error codes and fail-closed behaviour

New in `error.rs` (400-419 are free today: LOCAL-MEASURED here from the enum):

| Code | Name | Raised for (JS site when one exists) |
|---|---|---|
| 300-304 | existing | truncated, non-canonical, range, stream table, counts (D:17-25, 37-42) |
| 400 | RecordStream | stream set, string table, raw float length, shape table, column table, not fully consumed (D:51-91, 120) |
| 401 | RecordToken | unknown token, id or back-reference out of range, depth (D:95-117); RO-3, RO-4, RO-5 |
| 402 | ShellCounts | every BSHL check except the two in 408 (D:129, 138-176, 196); `q_um` = 0 |
| 403 | TablesParse | kind (E:21), JSON or schema error, non-ASCII prefix, more than 17 digits |
| 404 | TablesSha | sha256 of the bytes differs from the 32 bytes the host passes from the index |
| 405 | RulesVersion | `style_version` is not the compiled `RULES = "o3e-facade@1"` |
| 406 | ElementType | E:536, checked up front (RO-8) |
| 407 | WallMaterial | E:324, 426, 784, checked up front for zones and spans |
| 408 | RecordMismatch | building, segment or FMAT counts differ from the records (D:133, 157, 206) |
| 409 | RuleNonFinite | NaN in a sort key or Set, non-finite float at the tap / `Out` (before pack; 500 stays pack's own) |
| 410 | Cell | unknown cell (E:265; E:270 has no check in the JS and would throw a TypeError) |
| 411 | RecordShape | missing key, wrong type or wrong length (RO-1, RO-2, RO-6; JS TypeError or silent coercion) |
| 412 | RuleLimit | loop count over 4,096 |
| 413 | NoTables | facade tile before `o3e_tables_load` (E:1088); the glue loads and retries once |
| 419 | RuleInternal | an index the rules prove in range is not (never a panic; `clippy::indexing_slicing` is denied) |

Rules: (1) a tile is one transaction: any code from any building means no blob (as the JS: the exception leaves
`expandTile`). (2) A rejected element (E:445, 456) is NOT an error: it is counted in `rejected`, emits nothing and cuts
no hole on its own segment, but its opening still cuts the other candidate segments (`foreign`, pushed at E:448 before
the rejection at E:456): port literally. (3) Tables: sha first, then parse, then version; a failed load leaves the
instance with no tables. (4) Error text is never compared with the JS; only "refused" against "accepted".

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
| 5a | T-5a-1 old vs new E, engine math: L-B digests equal on 1,177 buildings and on S. T-5a-2 hook live: with core math the number of changed L-B floats is reported per part and is > 0. T-5a-3 tap neutral: L-B equal with the tap on and off. T-5a-4 `sqrt` parity = 0 differences and `x ** 2` = `x * x` on 1,000,000 seeded values. T-5a-5 census per (etype, part) checked in. T-5a-6 S exists, the unedited E expands it and `facade_check` accepts it against the Python emitter BEFORE the hook is added. One build-id move, old site kept | T-5a-1 against E with one `M.cos` wired to `sin`; T-5a-3 with a tap that reverses one polygon |
| 5b | T-5b-1 canonical re-serialisation of decoded FACD, FMAT, IDS, BSHL (keys sorted by UTF-8 bytes, numbers as 16 hex digits, -0 kept, Null distinct from absent): one sha256 from Rust native, Rust wasm32 and the JS decoder, 24 tiles + S. T-5b-2 every table number bit-equal to `JSON.parse`. T-5b-3 fault set of DESIGN.md test 6 per chunk: 100 % refused with 3xx or 4xx, 0 traps, heap back to baseline. T-5b-4 each RO fixture refused with its code. T-5b-5 helper truth tables V1-V4 equal the JS helpers | a decoder with one decimal count off by one; `POW10` by multiplication; BOM kept |
| 5c | T-5c-1 L-A identical for parts 1-5 on 1,177 buildings and S (elements stubbed, holes and fills live). T-5c-2 wasm32 = native. T-5c-3 `fmath` units: `no_fma`, `js_sign`, `py_round`, PI bits. T-5c-4 lint O5. T-5c-5 digest repeated 3 times in one process and in two processes | the neighbouring building's stream; the oracle with ENGINE math (count of failing buildings reported, must be > 0) |
| 6a, 6b, 6c | T-6x-1 L-A and L-B identical per part of the slice on 1,177 buildings. T-6x-2 the same on S, which holds at least 3 records for every (etype, part, branch) of section 8 with fewer than 5 Fells instances. T-6x-3 wasm32 = native | as 5c, per part |
| 6d | T-6d-1 L-C identical, 24 tiles. T-6d-2 L-D: blobs equal the hybrid run with CORE math, both layouts, bit 3 masked; the unmasked digests are the new pinned map. T-6d-3 reported: equal or not to the pinned engine-math map; each differing tile listed with its first differing draw (finding 2). T-6d-4 `facade_check` (F-I1) passes on the Rust output. T-6d-5 GPU bytes 80,507,314. T-6d-6 worker time per L2 tile p95 <= 50 ms on the 25 tiles (one core, node, paired with the hybrid in one pass) or reported with a profile. T-6d-7 404, 405, 413 fixtures; abi 3 blob refused by the abi 4 parser | the hybrid blob of another tile; tables with one byte changed |
| 6e | as plan 2.5: runs cover each draw's index range exactly once; feature rows = FACD building order on 1,177 buildings; `pick().feature` on 1,000 seeded rays per L2 tile; IDS absent -> "none" and the tile renders | a run table shifted by one triangle |

**Mutants** (one substitution each; "F" = must fail on Fells, "S" = on the named synthetic fixture):

| Slice | Mutant -> failing test |
|---|---|
| 5b | `POW10` via `powi` or reciprocal multiply -> T-5b-1 (F). `js_round` half-even at D:158 -> T-5b-1 (S z0 tie). BOM kept -> (S). Null as absent in `get_or` -> T-5b-5. `truthy(NaN)` false -> T-5b-5. Depth limit 63 -> (S). Raw -0 normalised -> T-5b-1 (F: 15 values) |
| 5c | `linspace` last element computed; `cmpTuple` first element only; unstable sort; `total_cmp`; `merge` tolerance 1e-3; `clip` boundary on the other side; `solve3` without pivoting; `hypot` as sqrt; `f64::sin`; `f64::max` for `js_max`; `signum` for `js_sign` (F, 3 triangles); `0.0 - x` for `-x`; Set keeping -0 (S); fan as `0 1 3, 1 2 3`; materials in name order; entry at first vertex instead of at `get()`; zone boundary `<=` for `<`; a rejected element cutting its own hole; a rejected opening not cutting foreign segments; `pick` without the `i < best` rule; chain walk as a queue; sticky `ru, rv` reset per polygon; De Morgan on E:1017 -> T-5c-1 |
| 6a | `pyRound` half-up; `pyRound` with `trunc`; box face order permuted or taken from the string; `truthy` for `present` (S sill `{}`); `get_or` default on Null; twoSided normal as `0.0 - x` (F: 275 awnings) -> T-6x-1/2 |
| 6b | arch step count without `- 1e-9`; `2 * nh + 1` off by one; `powi(2)`; `(pi - 2 ta) * (i / (2 nh))` regrouped; `linspace` step recomputed; De Morgan on E:397 -> T-6x-1/2 |
| 6c | `pyRound` half-up in brackets; oriel `wins` unsorted; edge skip `L < 1e-6` as `<=`; `Math.trunc` as `floor` in dentils -> T-6x-1/2 (oriel: S only) |
| 6d | uv scale before the frame change; f32 one step early; `acc` in name order; `nv == 0` material kept -> T-6d-1 |
| 6e | FEAT runs taken before the half/float partition -> 6e run test |

**Invalid fixtures the core must refuse (no blob):** tables of another kind (403), another `style_version` (405), one
changed byte (404); FACD forward back-reference (401), non-canonical varint (301), `__proto__` key (401), duplicate
key (401), raw NaN (401); unknown element type (406), also on an element that finds no segment; wall material absent
from the tables (407); BSHL segment count differing from the record's walls (408); arch with rise 0 (409); `steps`
2.5 (411); `spacing` 0 with c > a (412: the count becomes infinite); missing `depth` (411); a facade tile before the tables (413).

## 8. Where Fells cannot prove the port (census + synthetic set S)

LOCAL-MEASURED (here), instances on the 24 tiles: window 27,828; band 10,928; door 1,646; shop 593; shop_door 285;
awning 275; shutter 94 (louvred 84, panel 10); cornice 84 (brackets 62, dentils 84, frieze 7); balconette 30;
stoop 19 (rail 6); column 18; console 11; portal 5; **balcony_door 0; balcony 0; oriel 0**. Branches: arched window
203 (all with a modelled frame -> `frameArched`), arched door 5, keystone 35, jack arch 31, surround 9 (all with
`ped` > 0), hood 2 (both round with oculus), door transom 20, shop with a frame 3, wall_zones 1 building, spans 36
walls, rest_wall 688 and steep_roof 90 buildings, mats value null 11, roof name 85 / null 5 / absent 1,087.
Never taken on Fells (0 instances): a window with a non-modelled frame, flat or arched (E:477-480); frame `width` /
`depth` / `sides` defaults; hood kind `flat`; surround with `ped` = 0; balcony slab, french and round; every oriel
shape; `mats` absent (plain `Out`); an empty segment; all strings are ASCII; no non-integer count.

So bit-identity on Fells says nothing for: etypes 2, 10, 11; parts 31, 32; the branches just listed; rows V2, V4
(plain mode), R2, R5, S2, K1-K3, K5, Z1 (Set), H1 (equal keys). S must hold, each at least 3 times with different
numbers: balcony_door; balcony x {slab, french, round}; oriel x {box, canted, round} with 0, 1 and 2 windows and one
edge shorter than 0.7; window with a flat and with an arched non-modelled frame; frame defaults; hood flat; surround
`ped` 0; portal with and without zones (wall type null, E:517); shop with a frame; column; console; stoop with rail;
two-zone and two-span walls; the V/K/N/R/Z/H/S fixtures named in section 2. S is written by the Python encoders, so
the Python emitter can check it (T-5a-6); the hostile ones (K2, K3, N3, R2 tie, L2) are hand-built bytes and are
compared Rust against JS decoder or refused. The census is rerun on the first city chunks (plan section 7 item 5).

## 9. Adversarial self-review

- The strict domain (RO-1..8) makes Rust stricter than its oracle. That is deliberate (the Python authority raises in
  most of those cases; the JS coerces), but it means "Rust = JS" is not the whole contract, and a future generator
  that starts writing, say, a count as 2.0 from a float path still passes while 2.5 does not. If a real record ever
  hits an RO refusal the tile is lost, not degraded. The Fells census shows none; a city may differ.
- The oracle is edited in the same slice that creates it (5a). T-5a-1 proves "no change" only where a class occurs;
  S is the only cover for oriel, balcony and the portal `** 2` lines, and S is expanded by the very file under edit.
  The independent check there is the Python emitter through `facade_check`, with its 1 mm tolerance, not bits.
- Rows K1, K4, A2 and finding 4 rest on my reading and grep of three files, not on a run. The plan's own criterion
  applies: the reviewer repeats the greps and must find no unlisted site. I did not list every one of the roughly 55
  `Math.min/max` sites singly (row M4 covers them by rule); a reviewer may ask for the full list.
- "rustc never contracts" (O3 b) and "Rust's decimal parser is correctly rounded" (N5) are stated from knowledge,
  not from a document read here; both are backed by a test (canary, T-5b-2) and are HYPOTHESIS until those run.
  The ECMAScript limits (sqrt not exact by specification, 20 significant digits) are PUBLISHED but cited from memory.
- The 4,096 loop cap (R5) is an ESTIMATE of "far above any real facade"; no measurement of the largest real count.
- The tap adds about 40 context assignments to shipped JS that O1 will delete at R2-9; a wrong context assignment
  cannot change geometry but can make a tag digest pass for the wrong reason if Rust copies the same mistake. The
  per-part triangle counts of the census (T-5a-5) should be read by a person once.
- Finding 2 weakens a plan criterion. It is the honest form; if the coordinator needs the 33 pinned digests to stay,
  the only route is to keep engine math in the reader, which O1 excludes.
- Not designed here: the abi 4 signatures, `facade/meshes.rs` run counting for FEAT, speed of the generic `Value`.

## 10. Review

This note is written by Claude Fable 5.2. AGENTS.md requires a reviewer of a different model family: **Codex or
Gemini**, read-only, verdict in `reviews/`, with an independent grep of E, D and H against section 2.
