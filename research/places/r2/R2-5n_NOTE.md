# R2-5n: invariant note for the facade rules port (JS -> Rust), revision 3

- TASK: R2-5n, revision R2-5n-3. Role: designer (read-only on code). Model: Claude Fable 5.2. Revisions 1 and 2:
  2026-12-16 (reviews `reviews/R2-5n-review.md`, `reviews/R2-5n-review-2.md`, Gemini, both CHANGES-REQUIRED).
  Revision 3: 2026-12-16, about 11:35 PM EST, a root-cause reassessment (AGENTS.md second-repair rule), not a third patch round.
- Makes exact: R2-56_PLAN.md sections 1, 2.4, 2.5, 4. Owner decision O1 (plan section 8): rules fully in Rust, no
  JavaScript facade code shipped.
- Read: R2-56_PLAN.md; `compiler/instr/js/{facade_expand (E), o3i_facade (D), reader_hook (H), facade_quant,
  core_glue}.mjs`; r2/DESIGN.md 2.6-2.10; `native/o3e-reader/src/*.rs` (in part); both reviews; my two hand-offs.
- Site references are `E:line`, `D:line`, `H:line`. Labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE |
  HYPOTHESIS | SPECULATION. "LOCAL-MEASURED (here)" = a grep or a node/python snippet run for this note (nice 19, one
  core, seconds; records decoded, nothing expanded). No cargo build, no browser, no test suite was run.

## Root cause of the repeated findings

Evidence. Review 1: 10 dead or misplaced mutants, a fixture set mixing valid and invalid input, a slice boundary.
Review 2, after the repair: again a gate in the wrong slice (finding 1), 3 dead mutants (2), a vacuous coverage
check (4), two places of the note contradicting each other (3.2, 5.2). Both reviews confirmed the semantic rows of
section 2, the oracle and the L-D byte set against the source. One of review 2's dead mutants (cornice, `spacing`
0) was the reviewer's own proposal in review 1.

- **RC-1 (the hypothesis, confirmed).** The mutant table and the slice gates are claims about what a program does
  on an input, and nobody ran them: the designer runs no builds or tests, and the Rust rules, the tap and the S
  fixtures do not exist yet. Each revision replaced unexecuted claims by new ones with the same error rate. Neither
  author nor reviewer can settle by reading whether a mutant is alive (the cornice case shows it).
- **RC-2.** One fact stood in up to three places (fixture column of section 2, tables of section 7, sets of section
  8); each repair changed one and left another: V4 against RO-8, `powi(2)`, T-5b-4 against the S_invalid list.
- **RC-3.** Over-reach: "equal to the JS" was gated on about 25 (ESTIMATE) hostile inputs that no valid record produces, where
  the goal is byte-identity on Fells and S_valid and fail-closed elsewhere. 2 of review 2's 3 dead mutants hung there.

Structural fix: (1) rule M-EXEC (7.2): a mutant is evidence only after it has been run and seen to fail; the list
here is the implementer's to-do list. (2) One owner per fact: mutants in 7.2, refusal fixtures in 7.3, branch
targets in section 8; section 2 only names fixtures. (3) Gates against residuals (7.0). A paper review of revision 3
can check rules, citations and consistency; mutant liveness is checked by the runner's output in each slice.

**What changed vs revision 2** (disposition of review 2: section 10). New: this section, 7.0 (gates / residuals),
M-EXEC and its runner (7.2), the refusal table per enforcing slice (7.3, replaces T-5b-4's single gate and S_invalid),
the tap `sub` byte (section 4) and the hand-written targets file (section 8). Changed: the 34-row mutant table became
a must-demonstrate list of 22 with F, S_valid or unit inputs; hostile-only mutants are residual; rows V4, R5, H2, A3;
O5; core_glue.mjs:282 in the 6d edits; one statement on `powi(2)`. Removed: sticky `ru, rv` and the 3-segment chain
fixture; the review-1 disposition table (verified line by line in review 2; kept in git, commit 66fdd3a).

## 0. Findings that change the plan's wording (coordinator answers: R2-56_PLAN.md 466-471)

1. LOCAL-MEASURED (grep): `Math.sin` and `Math.cos` are each called 17 times on 14 lines (E:283, 298, 545, 554,
   705-707, 710-713, 750-752), not "9 lines" (plan 0.5). `hypot` 11 sites, `atan2` 1, `sqrt` 3, `**` 2.
2. DEDUCED: plan 2.5's 6d criterion ("byte-equal to the hybrid blobs, 33 digests unchanged") cannot be promised: the
   pinned digests were made with ENGINE math, Rust uses libm, they differ by 1 ulp at some sin / cos / hypot results
   (DESIGN.md 2.8), and the weld works on exact float32 bits. Gate: equality with the hybrid run on CORE math
   (accepted by the coordinator); the pinned map is reported (R-b).
3. DEDUCED: plan P4 says "box faces in the order of the `faces` string". The JS emits faces in the fixed order
   f, t, b, l, r (E:378-382); the string is only a set (row S5).
4. DEDUCED: of the maps the plan lists, only `Out.m` (E:331) reaches output order, and its order is that of the
   first `get()` call (E:344-349), including calls that emit nothing (E:960, 987, 997, 1034), not of the first vertex.
5. LOCAL-MEASURED (census of the 24 facade tiles of build 11d01dc0870ed760): 1,177 buildings, 12,833 walls, 41,826
   elements; `balcony_door`, `balcony`, `oriel` absent (section 8).
6. LOCAL-MEASURED: negative zero is live on Fells (15 values, all in `walls[].plane.n`); 3 rest-soup triangles are
   degenerate, which makes `Math.sign(+-0)` (E:1072) live.
7. DEDUCED: a latent Python / JS difference, not caused by the port: `shell.py:69,141` rounds `z0 / q` half to even,
   D:158 half up. Rust follows the JS. HYPOTHESIS: no Fells building has such a tie (F-I1 passes). Residual R-f.

## 1. Root invariant, the ONE mechanism, the oracle

**Owners.** The meaning of a layout record is owned by `adapters/beamng/facade.py` (Python, generator). For BITS the
oracle of record is the JS trio E + D + H run with the core's math. After R2-6d the only shipped implementation is
`o3e-reader/src/facade/*` behind `o3e_tables_load` + tile decode; it replaces E, D, H on the shipping path (they stay
in the repo as test oracles). F-I1 (`facade_check.mjs` against the Python emitter, tolerances of plan 1.2) stays the
semantic gate and is fed the Rust output from 6d on.

**I-1 identity.** For every input (tables, FACD, BSHL, FMAT, origin) inside the strict domain (section 2, "RO" rows)
on which the oracle finishes with all output floats finite, the Rust output equals the oracle's bit for bit at the four
levels below. **I-2 fail closed.** Everywhere else Rust returns one code of section 5 and no blob. Rust never returns
output where the oracle throws (gated on F, S_valid and 7.3; reported on S_hostile: 7.0, R-a). Rust may refuse where the oracle does not, but only in the RO classes listed here, each
with a fixture. **I-3 targets.** wasm32 output = x86_64 output, digest for digest (aarch64 when first built).

**Oracle set-up (one, test-side).** node; the wasm under test is instantiated; `setMath({sin, cos, atan2, hypot})` gets
`o3e_sin/cos/atan2/hypot` (abi.rs:130-142) of THAT instance; the tap of section 4 is installed. `setMath` contract
(R2-5a): module-level object `M`, default the engine's four functions; all 46 call sites of finding 1 read `M.x(...)`
at call time (no caching at import); `hypot` has exactly two arguments; `setMath(null)` restores the default; a
missing function throws. `sqrt` is not in the hook: see row M2. A second test-only switch `setStub(true)` makes
`Builder.emit` (E:470) return at once (holes and fills stay live): it gives 5c an L-B oracle (T-5c-1b).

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
if it must, both sides are produced by the same wasm build so the change is common to both. `readBlob` edits in 6d,
with the parser fixture of T-6d-7: core_glue.mjs:194 (`abi`), 197 (`!rulesVersion`) and 282 (`flags|=[1,2,12][d.class]`
recomputes bit 3 = 8 for class 2; line 288 then requires `flags===h.flags`, so 282 must follow the cleared bit).

Tools (names proposed): `src/bin/r2_facade.rs` (feature `harness`) and a harness-only wasm export write the L-A / L-B /
L-C streams; `compiler/instr/js/r2_facade_dump.mjs` writes the same from the oracle; `compiler/tests/
test_r25_facade.{py,mjs}` compares per-building sha256 and on a mismatch prints building, record, tag, float index
and both 16-digit hex values. Checked in: `research/places/r2/R2-5_digests.csv`, one row per (tile, level, tag).
**Link to facade_quant.mjs:** L-C is exactly the `RawDesc` content; from there `pack.rs` is already byte-identical to
`facade_quant.mjs` (F-I6, T-A1). So L-C identity + T-A1 gives blob identity; L-D checks the composition anyway.

## 2. Every JS semantic that can differ in Rust

Value model (plan P3, amended; coordinator-level): `Value = Null | Bool | Num(f64) | Str | List(Vec) | Dict` with
`Dict` = unique keys in file order. One number type, because the oracle has one and cannot observe `Int` against
`Float` (D:100 and D:116 both return a JS number). All access goes through helpers defined once in `value.rs`.
Fixture sets: F = Fells, V = S_valid, Ho = S_hostile (residual tier, 7.0), I = refusal fixture. The last column only
NAMES fixtures: the slice and code of every refusal are in 7.3, mutants in 7.2, branch targets in section 8.

| # | JS semantic, sites | Rust rule (exact) | Fixture / test |
|---|---|---|---|
| V1 | Python truthiness `truthy()` E:26-31 (32 call sites) | `truthy(Option<&Value>)`: false for missing, Null, false, Num == 0 (both zeros), "", [], {}; NaN is TRUE | 14-value truth table against the JS helper (T-5b-5) |
| V2 | "present" = `x !== null && x !== undefined` E:475, 511, 615, 644 | `present()`: key exists and is not Null. NOT `truthy` (`sill: {}` and `transom: 0` are present) | Ho: sill `{}`, transom 0 |
| V3 | `get(o,k,dflt)` own-key test E:32; uses E:531, 533, 588, 600, 623, 633, 787, 838, 918 | `get_or`: key exists (even Null) -> the value; default only when absent | Ho: `sides: null` |
| V4 | JS `\|\|` truthiness E:314, 318, 332, 339, 341, 434, 437, 453, 465, 985; H:30 | typed per site. List-or-empty: 314, 318, 434, 437, 453, 465. `mats` (332, 1091): Dict (even empty) = library mode, Null or absent = plain `Out`. Name-or-key (339, 341): non-empty Str, else the key. E:985: the material of the zone that covers `vm` (E:313-316; after RO-8 always a table name; `tables.rs` refuses an empty `wall_repeat` key, 403, so it is never ""), and the result of `spanMat` only when NO zone covers `vm` (never the key). H:30: own-key lookup in `lib.uv_scale`; absent -> `[1.0, 1.0]`; a value must be a pair of finite Num (V7), so an empty list is 411, not the fallback | V: `mats: {}`, mats absent, mat value null (11 on F); V: zone-gap fixture (two zones that leave a v gap, x two spans); Ho: mat value ""; I: zone material "" (the JS throws at E:996 or E:1033 before E:985 sees it) |
| V5 | implicit coercion (undefined -> NaN, null -> 0, string `+`, `Number()` E:962) | none. `num()`, `pair()` (exactly 2), `str()`, `list()`, `dict()` return 411 on any other type or length. RO-1 | I: band without `depth`, `u` of length 3, surround without `ped` (JS draws no pediment; Python raises) |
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
| R5 | loop bounds that are doubles: E:701 (`ring.n`), 775, 877 (`steps`), 906, 926, 943, 280 | `count(n)`: NaN or <= 0 -> 0 passes; record-given counts must be integers (411); a count > 4,096 -> 412. `count()` is called AT THE LOOP, never where n is assigned: E:926 is inside `if (c - a > bw)`, so a huge n from E:924 with `c - a <= bw` must pass as in the JS. Inside the loop the index is `f64::from(i)`. RO-6 | I: stoop `steps` 2.5; balconette `spacing` 0 with c > a (n = Infinity: the JS loop E:775 never ends, so the oracle is not run on it); Ho: cornice with `c - a < bw` and `spacing` -1e-5 must NOT be refused (LOCAL-MEASURED here: n = 10,000, loop not entered; `spacing` +0 gives n = 1 or NaN and shows nothing) |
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
| H2 | span pick rule E:430-433; `todo.pop()` E:249 | literal: `ki < kb \|\| (ki == kb && i < best)`; chain walk is last-in first-out, j ascending | Ho: two coplanar overlapping segments; V: closed ring of 4 walls (LOCAL-MEASURED here on a copy of E:236-260, rectangle 4 x 3: phases 0, 4, -7, -3 with `pop`, 0, 4, 7, -3 with `shift`; 3 segments never differ) |
| A1 | array holes / undefined | none reach a rule: `new Array(n)` is filled at once (E:40, 112; D:12, 103); list lengths are checked by V5 | - |
| A2 | shared objects: a back-reference returns the same object D:104 | may clone or share: DEDUCED the rules never write into a record (all field writes are on Segment, Region, Out, Builder; confirmed by the review) | - |
| A3 | sticky state in `wallPieces`: `ru, rv, d` reassigned inside closures E:953-997, 1033 | DEDUCED (review 2 finding 2.2; E:977, 985-988, 996-997, 1033-1034): every `emitOne` is preceded by an assignment made for its own band, clipped part or fill, so mutable state and passing (ru, rv, d) as arguments give the same output; either is correct. NOT free: the `get()` at each assignment point (E:960, 987, 997, 1034) creates the `Out.m` entry even when nothing is emitted (row J1) | row J1 |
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
- O5. Lint (source test in 5c, fails the build). Purely by TOKEN, after comments and string literals are stripped,
  inside `facade/`, `tables.rs`, `value.rs`; no type knowledge is needed. Banned identifiers wherever they stand
  (method, path, `use`): `mul_add`, `powi`, `powf`, `pow`, `sin`, `cos`, `tan`, `asin`, `acos`, `atan`, `atan2`,
  `hypot`, `cbrt`, `exp`, `ln`, `log`, `to_radians`, `to_degrees`, `max`, `min`, `round`, `signum`, `clamp`,
  `rem_euclid`, `libm`, `sort_unstable`, `sort_unstable_by`, `sort_unstable_by_key`, `total_cmp`, `HashMap`,
  `HashSet`, `BTreeMap`, `BTreeSet` (the types themselves, so no iteration method needs listing: `Dict` and `Out.m`
  are Vecs with linear lookup; a faster lookup-only wrapper may be allow-listed after the 6d profile, with review);
  `f32` outside `facade/meshes.rs`; and `as` followed by ANY integer type name (`u8`..`u128`, `i8`..`i128`,
  `usize`, `isize`), whatever the operand. Exemptions: an identifier directly preceded by `fmath::`; and the
  checked-in allow-list `compiler/tests/r25_lint_allow.txt` of `file:function` entries, at the start exactly
  `value.rs:count` (the one float-to-integer conversion), `value.rs:imin` and `value.rs:imax` (integer min / max).
  Integer conversions use `try_from` or `streams::size`. Second net where clippy already runs: deny
  `cast_possible_truncation`, `cast_sign_loss`, `cast_precision_loss` in these modules. Lint self-test (T-5c-4):
  a fixture file with one banned construct per line, every line must be reported.
- O6. f32 exists only in `facade/meshes.rs` (row R4). No flush-to-zero mode is ever set.

## 4. The tagged element tap

Hook points in E (the only three places that push vertices): `_emitRaw` (E:368), `emitOne` (E:964), `soup` (E:384).
`Out` gets `tap = null` and a context `{wall, elem, etype, part}` that the Builder sets before each group of calls;
`get()` stores the renamed name on the entry so `emitOne` can report it. With `tap === null` no extra work is done.

Record (canonical bytes): `u8 kind` (0 fan polygon, 1 triangle soup), `u8 etype`, `u8 part`, `u8 sub`, `u32 seg`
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

`sub` (0 unless listed) separates guarded sub-branches that share one (etype, part), so that a guard that silently
never fires shows as a missing census row (review 2 finding 4). 5a may add numbers (recorded in its hand-off), never
change these:

| part | sub values |
|---|---|
| 1, 2, 3 | 0 no cuts (E:977); 1 material from a zone at E:985 (left operand truthy); 2 material from `spanMat` at E:985 |
| 23 | 1 mullion quad E:686 with `m - 0.5 fw > a && m + 0.5 fw < c` (both `ytop` calls take the arch branch, E:682); 2 other mullion quads; 3 transom quad E:692 with `t <= vs`; 4 transom quad with `t > vs` (E:689) |
| 25 | 1 transom bar E:646; 2 the quads under `truthy(fr.mullion)` (E:647 on) |
| 27 | 1 the pediment quads under `ped > 0` (E:731 on) |
| 32 | 1 window glass and its two reveal quads (E:807-810) |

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

Evidence -> layout record (all of `adapters/beamng/facade.py` outside `_emit` and what it calls, with the admission
validators and the `supplied=True` probes, E:4-5); the encoders and gates (`records.py`, `shell.py`,
`facade_file.py`, `facade_tables.py`, `facades.py` `Plan`); `facade_check.mjs` and the budget check (test side);
`facade_quant.mjs` (already `pack.rs`); material choice; IDS / FEAT (6e only); level filters and rectangle records
(R2-7); the clock in H:13, 44; the `inp.segments` shortcut (E:1090) and the returned `segments` (E:1101).

## 7. Acceptance per slice (measurable; none may be weakened)

### 7.0 Gates and residuals

**Gates (each blocks its slice).** G1 identity at the slice's levels on F and S_valid, wasm32 = native. G2 the
slice's row of 7.3 refused with the stated code. G3 fault set and every S_hostile fixture: Rust returns a blob or a
3xx / 4xx code; 0 traps, 0 panics, no 419, heap back to baseline. G4 the slice's mutants of 7.2 shown killed under
M-EXEC. G5 (from 5c) lint O5 with its self-test and the `+fma` build refusal O4.
**Residuals (run, reported in the slice hand-off, do not block the slice; a difference is a recorded finding with an
owner; all are closed or accepted by the coordinator before R2-9 takes the JS path off the site).** R-a "Rust = JS
oracle" on the S_hostile fixtures that Rust accepts (was the gate T-6x-4; I-2's "never output where the oracle
throws" is therefore gated on F, S_valid and 7.3 only, and reported on S_hostile), and mutants whose only known
input is hostile (7.2). R-b the pinned engine-math digest map (T-6d-3). R-c the 50 ms timing (T-6d-6). R-d the
aarch64 `no_fma` canary. R-e the size of the 4,096 loop cap. R-f the Python / JS `z0` tie (finding 7).
This tiering is a scope cut made in revision 3 (root cause RC-3); it needs the coordinator's confirmation.

### 7.1 Tests per slice

| Slice | Tests (gates unless marked) | Fail-first shown before landing |
|---|---|---|
| 5a | T-5a-1 old vs new E, engine math: L-B digests equal on F (1,177 buildings) and on S_valid. T-5a-2 hook live: with core math the number of changed L-B floats is reported per part and is > 0. T-5a-3 tap neutral: L-B equal with the tap on and off; stub mode off = unedited output. T-5a-4 `sqrt` parity = 0 differences and `x ** 2` = `x * x`, each on 2,000,000 seeded values. T-5a-5 census per (etype, part, sub) on F and on S_valid, checked in. T-5a-6 S_valid exists, the UNEDITED E expands it, `facade_check` accepts it against the Python emitter, and the non-vacuousness checks of section 8 pass, all BEFORE the hook is added. One build-id move, old site kept | T-5a-1 against E with one `M.cos` wired to `sin`; T-5a-3 with a tap that reverses one polygon |
| 5b | T-5b-1 canonical re-serialisation of decoded FACD, FMAT, IDS, BSHL (keys sorted by UTF-8 bytes, row K4; numbers as 16 hex digits, -0 kept, Null distinct from absent): one sha256 from Rust native, Rust wasm32 and the JS decoder, on F and S_valid (accepted S_hostile: R-a). T-5b-2 every table number bit-equal to `JSON.parse`. T-5b-3 fault set of DESIGN.md test 6 per chunk plus rows D1, D2 (G3). T-5b-4 = 7.3 row 5b. T-5b-5 helper truth tables V1-V4 equal the JS helpers | 7.2 |
| 5c | T-5c-1 L-A identical for parts 1-5 on F and S_valid (elements stubbed, holes and fills live). T-5c-1b L-B identical against the oracle in stub mode (`setStub`), F and S_valid: this is what sees triangle indices and material order. T-5c-2 wasm32 = native. T-5c-3 `fmath` / helper units: `no_fma`, `js_sign`, `py_round`, PI bits, `sort_tuples` on signed zeros. T-5c-4 = G5. T-5c-5 digest repeated 3 times in one process and in two processes. T-5c-6 = 7.3 row 5c | 7.2; the neighbouring building's stream; the oracle with ENGINE math (count of failing buildings reported, must be > 0) |
| 6a, 6b, 6c | T-6x-1 L-A and L-B identical per part of the slice on F. T-6x-2 the same on S_valid, with the non-vacuousness checks of section 8. T-6x-3 wasm32 = native. T-6x-4 (residual R-a) the S_hostile fixtures of the slice. T-6x-5 = 7.3 row of the slice | 7.2 |
| 6d | T-6d-1 L-C identical, 24 tiles. T-6d-2 L-D with the masked set of section 1, both layouts (layout 2 hybrid through `add_raw`, layout 0 hybrid through `facade_quant.mjs` + `add_packed`), hybrid on CORE math; the unmasked core-alone digests are the new pinned map. T-6d-3 (R-b) reported: equal or not to the pinned engine-math map; each differing tile listed with its first differing draw (finding 2). T-6d-4 `facade_check` (F-I1) passes on the Rust output. T-6d-5 GPU bytes equal to the core-math hybrid's; the difference from the engine-math 80,507,314 is reported (0 expected). T-6d-6 (R-c) worker time per L2 tile p95 <= 50 ms on the 25 tiles (one core, node, paired with the hybrid in one pass) or reported with a profile. T-6d-7 = 7.3 row 6d | 7.2; the hybrid blob of another tile |
| 6e | as plan 2.5: runs cover each draw's index range exactly once; feature rows = FACD building order on 1,177 buildings; `pick().feature` on 1,000 seeded rays per L2 tile; IDS absent -> "none" and the tile renders | 7.2 |

### 7.2 Mutants: rule M-EXEC and the must-demonstrate list

**M-EXEC (requirement on the implementer of every slice).**
1. A mutant counts only when it has been RUN: one substitution applied to the code under test, the named test run on
   the named input, and the test seen to fail. Unexecuted mutants, this list included, are not acceptance evidence.
2. Mechanism: one patch file per mutant, `compiler/tests/r25_mutants/<slice>/<id>.patch` (3 changed lines at most).
   The runner `compiler/tests/r25_mutants.py --slice <s>` copies `native/` to a temporary directory, applies ONE
   patch (it must apply cleanly and compile, else the mutant is reported BROKEN, which is a failure), builds, runs
   the named test and prints one line: `<id> KILLED <test> <input> building=<n> record=<n> float=<n> js=<16 hex>
   rust=<16 hex>` or `<id> SURVIVED`. The same runner is run once with no patch and must print `clean PASS`.
3. The slice hand-off contains that output verbatim, checked in as `research/places/r2/R2-5_mutants_<slice>.txt`.
   The reviewer of the slice re-runs the command; reading the table is not a review of it.
4. A SURVIVED must-demonstrate mutant blocks the slice until it is dispositioned in the hand-off: either a new input
   that kills it (added to S_valid if the Python validators admit it, else to S_hostile), or an executed
   equivalence check with a written reason, moving it to the dead list. Never a silent removal, never a weakened test.
5. The runner is not part of the default pytest run (one build per mutant; `nice`, one at a time).

**Must be demonstrated** (inputs are F, S_valid or a unit test only). "F" rows are HYPOTHESIS from the census until
run; a count of failing buildings is printed. Only M5b-1's arithmetic, M5c-2 and M6b-1 were run, on copies of the JS, not on Rust.

| Id | Mutant | Test | Input |
|---|---|---|---|
| M5b-1 | `n / POW10[d]` replaced by `n * 1e-d` | T-5b-1 | F (LOCAL-MEASURED here: `n / 1e3 != n * 1e-3` for 671 of n = 1..4,999) |
| M5b-2 | raw float -0 normalised to +0 | T-5b-1 | F (15 values, finding 6) |
| M5b-3 | one decimal column count off by one | T-5b-1 | F |
| M5b-4 | `truthy` used for `present`; Null treated as absent in `get_or` | T-5b-5 | the truth tables |
| M5c-1 | `signum` for `js_sign` | T-5c-1 | F (3 degenerate triangles) |
| M5c-2 | chain walk as a queue (`remove(0)` for `pop`) | T-5c-1 | V: closed ring of 4 walls (row H2); F expected as well |
| M5c-3 | fan written `0 1 3, 1 2 3` | T-5c-1b | F |
| M5c-4 | materials in name order | T-5c-1b | F (roof + wall on 90 buildings: `..._roof_...` sorts before `..._wall_...`) |
| M5c-5 | `Out` entry made at the first vertex, not at `get()` | T-5c-1b | V: zone-gap fixture (the band `get()` at E:997 emits nothing) |
| M5c-6 | `f64::sin` for `fmath::sin` in `arc` (lint switched off for the patch) | T-5c-1 | F (part 3: 213 arched openings) |
| M5c-7 | Set keeping -0 | T-5c-1 | V: wall from z = -1 with an element at `v[0] = -0.0` |
| M5c-8 | zone boundary `<=` for `<` (E:314) | T-5c-1 | V: band midpoint exactly on a zone edge |
| M6a-1 | box face order permuted | T-6x-1 | F (10,928 bands) |
| M6a-2 | twoSided normal as `0.0 - x` | T-6x-1 | F (275 awnings: N holds -0) |
| M6a-3 | `fmath::hypot` as `sqrt(x * x + y * y)` | T-6x-1 | F (shutter louvres E:908, jack arches E:869) |
| M6b-1 | arch step count without `- 1e-9` (E:278) | T-6x-2 | V: arch 0.86 wide, rise 0.43 (LOCAL-MEASURED with engine `atan2`: quotient 6.000000000000004, so 7 steps for 6; to be re-run on core math) |
| M6b-2 | `(pi - 2 ta) * (i / (2 nh))` regrouped (E:280) | T-6x-1 | F (203 arched windows) |
| M6c-1 | `pyRound` half-up | T-6x-2 | V: balconette 1.25 wide, spacing 0.5 (2.5 -> 2; half-up gives 3) |
| M6c-2 | oriel `wins` unsorted | T-6x-2 | V: oriel with two windows given upper first |
| M6d-1 | f32 cast before the origin subtraction | T-6d-1 | F |
| M6d-2 | `acc` in name order; `nv == 0` material kept | T-6d-1 | F; V: zone-gap fixture |
| M6e-1 | FEAT runs taken before the half / float partition | 6e run test | F (874 float-uv draws, R2-4a) |

**Residual tier (R-a): run when the fixture exists, result reported, a survivor is a finding, not a blocker.** Input
in brackets. `js_round` half-even at D:158 [Ho: z0 tie]; BOM kept [Ho: BOM]; depth limit 63 [Ho: depth 64]; pick with
`ki <= kb` [Ho: two coplanar overlapping segments]; faces in string order [Ho: `faces: "rf"`]; `get_or` default on
Null [Ho: `sides: null`]; `f64::max` for `js_max` [Ho: balconette `c == a`, spacing 0: NaN count, 0 balusters, the
mutant draws 3]; `cmpTuple` on the first element only [Ho: two oriel windows with equal sill]; `count()` hoisted out
of `if (c - a > bw)` [Ho: cornice `c - a < bw`, spacing -1e-5, row R5]; `merge` tolerance 1e-3 [two wall triangles
0.5 mm apart in u]; a rejected element cutting its own hole, a rejected opening not cutting foreign segments [the
two rejection fixtures]; `clip` boundary on the other side, `solve3` without pivoting, `2 * nh + 1` off by one [F].

**Dead (no input can fail them; do not re-add).** `POW10` via `powi`; `linspace` last element (n = 17 only, E:545,
554); `Math.trunc` as `floor` in dentils; `pyRound` with `trunc`; edge skip `L < 1e-6` as `<=`; "uv scale before the
frame change"; unstable sort below about 20 items; De Morgan rewrites of E:397, 1017; pick without `i < best`
(reasons: revision 2, confirmed by review 2). New: sticky `ru, rv` reset per polygon (row A3); chain walk as a
queue ON 3 SEGMENTS OR AN OPEN CHAIN (row H2); cornice `count()` hoisted WITH `spacing` +0 (row R5). `x * x` as
`powi(2)` or `powf(2.0)` is not a mutant: no numeric input is known to show it; the O5 ban and its self-test line
are the whole guard.

### 7.3 Refusal fixtures, by the slice that enforces them (the only list; no blob in every case)

Each fixture is an accepted parent record (from S_valid, or the real tables) with exactly ONE named change. The test
first asserts that the parent is ACCEPTED, then that the fixture gives the stated code, so a refusal for another
reason cannot pass. The JS oracle is not run on these. A slice cannot be asked to refuse what its code cannot see:
5b has `value.rs`, `records.rs`, `shell.rs`, `tables.rs` (plan 2.5) and no rule code.

| Slice, test | Fixture -> code |
|---|---|
| 5b, T-5b-4 | `tables.rs`: other kind, `1e400`, 18 significant digits, duplicate key, non-ASCII prefix (S1), empty `wall_repeat` key: 403; one changed byte: 404; other `style_version`: 405. FMAT schema (V7): `uv_scale: null`, `stone_repeat: [0, 1]`, `roof: 5`, `uv_scale` value `[]`, mat value `toString` (K1): 411; `b` length not the layout count: 408. Decoders: forward back-reference, shape key `__proto__` (K2), duplicate shape key (K3), raw NaN (N3), depth 65 (L1): 401; non-canonical varint: 301; a count of 2^32 - 1: 302 / 304; X one value short: 402 |
| 5c, T-5c-6 | building driver, before anything is emitted (RO-8): unknown element type, also on an element that finds no segment: 406; zone or span material absent from the tables, zone material `""`: 407; wall material `constructor` or `__lookupGetter__` (K1, tested before the table lookup): 411; element `u` of length 3 (V5, read at E:443): 411; window with arch `rise` 0 (Z3; LOCAL-MEASURED here on a copy of E:273-283: R is infinite and all 10 arc coordinates are non-finite; DEDUCED from E:462, 965 that the spandrel fill reaches `Out` although elements are stubbed): 409 |
| 6a, T-6x-5 | band without `depth` (V5, E:531): 411; stoop `steps` 2.5 (R5, E:875-877): 411 |
| 6b, T-6x-5 | portal without `arch` (V6, E:518): 411; surround without `ped` (V5, E:722): 411 |
| 6c, T-6x-5 | balconette `spacing` 0 with c > a (R5, E:774-775): 412 |
| 6d, T-6d-7 | through the exports: the three `tables.rs` codes 403, 404, 405 by `o3e_tables_load`; a facade tile before the tables: 413; empty FACD: 205 on both sides (section 5 rule 5); an old-abi blob refused by the new `readBlob` and the reverse; one fixture from each row above through the tile entry point: same code, no blob |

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
null, E:517); shop with a frame; column; console; stoop with rail; the zone-gap wall (two zones leaving a v gap, x two spans); a closed ring of 4 walls; and the fixtures named
"V:" in sections 2 and 7.2.
**Non-vacuousness (asserted in T-5a-6 and in every T-6x-2; this paragraph is its only statement).** Two checked-in
files. `R2-5_targets.csv` is written BY HAND from the S_valid list above, before any census exists: one row per
target branch = name, etype, part, sub, fixture ids. `R2-5_census.csv` is generated from the oracle tap (T-5a-5):
etype, part, sub, records on F, records on S_valid. Checks: (1) every target row is hit by at least 3 tap records
with `nv >= 3`, counted over ITS OWN fixtures only: a guard that never fires leaves its `sub` row at 0 and fails even
when the same (etype, part) emits elsewhere; a target branch without a (etype, part, sub) of its own gets a new
`sub` number in 5a. (2) Per record `rejected == 0`, except the two rejection fixtures (`rejected == 1`). (3) The
zone-gap fixture's L-B material name list, empty entries included, equals the list written in the fixture file.
(4) Every part number of section 4 and every etype 1-16 appears in the union of F and S_valid. The Rust side needs
no count of its own: L-A identity includes the `sub` byte.

**S_hostile** (hand-built bytes or records the Python validators would not admit; no Python check): the fixtures
named "Ho:" in sections 2 and 7.2. Gate G3 on all of them; "equal to the JS oracle" is residual R-a. Those that
Rust must refuse (K2, K3, N3, L1 depth 65) are refusal fixtures and are listed in 7.3.

**Refusal fixtures** (the former S_invalid): 7.3 only.

The census is rerun on the first city chunks (plan section 7 item 5).

## 9. Adversarial self-review

- Revision 3 still holds unexecuted claims: 19 of the 22 must-demonstrate inputs, the 409 for arch `rise` 0 in 5c,
  every code of 7.3, and that some S_valid fixtures (zone-edge midpoint, 0.5 mm gap, ring of 4) pass the Python
  validators. They are labelled; M-EXEC and the parent-accepted rule make the slice the place that proves or moves them.
- The scope cut (7.0) turns "Rust = JS on hostile input" from a gate into a report. A hostile but decodable record
  may give a Rust picture that differs from the JS one. It cannot trap (G3) and no generator output is hostile, but
  it is a weaker promise than I-2 as first written: the coordinator must confirm it.
- The strict domain (RO-1..9) makes Rust stricter than its oracle: a real record that hits an RO refusal loses its
  tile. The Fells census shows none; a city may differ.
- `sub` is computed by a condition written twice (JS tap, Rust); the same mistake on both sides agrees. The
  hand-written targets file is the independent side.
- The oracle is edited in the slice that creates it (5a), and S_valid, the only cover for oriel and balcony, is
  expanded by the file under edit; the independent check there is `facade_check`, at 1 mm, not bits.
- HYPOTHESIS until their tests run: "rustc never contracts" (O3 b), "Rust's decimal parser is correctly rounded"
  (N5). ESTIMATE: the 4,096 cap. The O5 token lint will need allow-list entries not foreseen; each is a reviewed line.

## 10. Review and disposition of review 2

Written by Claude Fable 5.2. AGENTS.md requires a reviewer of a different model family (Codex or Gemini), read-only,
verdict in `reviews/`. Review 1's dispositions are in revision 2 (commit 66fdd3a) and were verified in review 2's own table.
How to check revision 3 by running: `handoffs/R2-5n-3.md` holds the node script for rows H2 and R5; every other
executable claim is deferred to a slice by M-EXEC and 7.3.

| Review 2 finding | Verified against | Disposition | Change made |
|---|---|---|---|
| 1 T-5b-4 in the wrong slice | R2-56_PLAN.md 150-154 (5b files); E:443, 518, 531, 722, 774, 877 | accepted | 7.3: one row per enforcing slice; T-5c-6, T-6x-5 added; the refused S_hostile cases (K2, K3, N3, L1) named in row 5b |
| 2.1 chain fixture, 3 segments | E:244-257; run here on a copy | accepted; a simpler fixture than the one proposed (closed ring of 4) | row H2, M5c-2, dead list |
| 2.2 sticky `ru, rv` | E:977, 985-988, 996-997, 1033-1034 | accepted | mutant dropped; row A3 rewritten |
| 2.3 cornice `spacing` 0 | E:924-926; run here | accepted (+0 is dead in both sub-cases; -1e-5 and -0.0 are live) | row R5; mutant in the residual tier with the new input |
| 3.1 core_glue.mjs:282 | core_glue.mjs:282, 288 | accepted | section 1, 6d edit list |
| 3.2 V4 zone material "" | E:313-316, 323-324, 985, 995-996, 1032-1033 | accepted | "" is a 407 refusal (7.3 row 5c); V4 fixture is the zone gap; empty `wall_repeat` key is 403 |
| 4 sub-branches share (etype, part) | E:645, 685, 691, 731, 807, 985 | accepted | `sub` byte (section 4); targets file and counts (section 8) |
| 5.1 O5 gaps | lib.rs:2-3 (existing deny list) | accepted | O5 by token: map types banned outright, every integer `as` banned, allow-list file, self-test |
| 5.2 `powi(2)` kept and dropped | revision 2 lines 315, 326 | accepted | one statement, in the dead list of 7.2 |
| "New defects" 1-6 | the same items | accepted | as above |

No finding was rejected. Open: (1) coordinator confirmation of the 7.0 scope cut; (2) every HYPOTHESIS row of 7.2 and
every code of 7.3 until its slice runs it; (3) whether the blob `abi` field moves in 6d (the masked set covers both).
