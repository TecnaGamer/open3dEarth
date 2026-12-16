# R2-2-review · Adversarial review of slice R2-2 (geo2, names, hgrd, geometry pack) · Claude (Opus, reviewer; implementer was Codex) · 2026-12-15, 9:58 PM EST

**Verdict: ACCEPT-WITH-RESIDUALS.** All three acceptance items in DESIGN section 6 for R2-2 are met. I reproduced
them myself, and the timing is fair. A line-by-line comparison with geo2_decode.mjs, geom_decode.mjs
(decodeNames, gpuMesh) and geom_l0.mjs found no divergence on any input that both sides accept. Hostile input
cannot reach a panic, a trap or unchecked arithmetic. One condition applies before R2-3 turns the core on for any
build other than Fells: P2-1 (the reader's limits have no owner on the writer side). Three of my 20 mutants
survive and two more are equivalent. The code is correct in all five cases; P3-2 adds the missing tests.

Scope: the uncommitted work on top of 8025a6d: native/o3e-reader/src/{geo2,names,hgrd,pack,streams,geo_harness}.rs,
bin/r2_geo.rs, plus the changes to abi.rs, error.rs, lib.rs and Cargo.toml; compiler/instr/js/r2_geo_dump.mjs;
compiler/tests/test_reader_core_r2.py; the DESIGN.md edits; R2-2_NOTES.md; handoffs/R2-2-{1,2}.md. I checked them
against DESIGN sections 2.7, 2.10, 5 and 6, DECISIONS AE, geom2.py, geom_l0.py and grid.py, and the JS oracles.
I worked read-only and wrote only this file. The mirror, the mutants and the build output are in the session
scratchpad under /tmp/claude-1000/…/scratchpad/r22rev. Everything ran under nice 19. Load average was 0.5–1.9.
There was no HOLD.

## 1. Evidence produced by this review (LOCAL-MEASURED)
- **pytest** (the command from the brief) gave **3 passed in 16.32 s**. `git status --short` was the same before and
  after every step. native/Cargo.lock md5 stayed `b21eaf8a…`, equal to HEAD. `--locked` builds succeed, and
  no target/ directory is left inside the repo.
- **Clean scratch build**: `cargo test --offline --locked --release --features harness` passed (5 test binaries).
  Clippy with `-D warnings` passed for `--all-targets` (x86_64) and for `--lib` on wasm32. The crate-wide denies
  were active.
- **Differential harness** (clean wasm + native, Fells 5b04c17b6c86582b): 33 objects, 461 meshes, 3,440 arrays and
  4 grids. Refusals: RAW2 2, GEO2 668, HGRD 601, GMAT 8, giving **1,279** across 13 code classes. Manifest digest
  `4bbdf9c6…26b7fb`. These match the notes exactly.
- **The oracle is the production path.** GPU arrays, lo, step and err come from `tile_worker.decodeTileObject`
  (readO3I → decodeNames/decodeGeo2 → gpuMesh, plus hgrdMeshes). Raw arrays come from the same decodeGeo2 and
  hgrdDecode functions the worker imports. The golden vectors (welded_quad, cube_corner_flat, uv_seam_smooth,
  positions_only_box; P/N/UV/T) are checked JS == vector, then Rust == JS on both targets. Native == wasm therefore
  holds by transitivity.
- **Timing split** (my own script; 30 interleaved, order-alternated rounds after 6 warm-up rounds; medians; ms):

| L1 tile | JS whole | JS check | JS geometry | WASM TILE | WASM GEO2 only | copy-out of GPU bytes |
|---|---|---|---|---|---|---|
| 1_-1_-1 | 41.37 | 1.89 | 39.50 | 21.23 | 17.56 | 0.10 (1.17 MB) |
| 1_-1_0 | 40.70 | 1.82 | 38.91 | 21.11 | 17.61 | 0.10 |
| 1_0_-1 | 41.06 | 1.87 | 39.15 | 21.25 | 17.66 | 0.10 |
| 1_0_0 | 47.43 | 2.24 | 45.36 | 24.28 | 20.09 | 0.12 (1.35 MB) |

  The whole-tile ratio is **0.513**, the same as the notes. Geometry alone is about **0.45×**. The WASM container
  stage (TILE minus GEO2, about 3.6 ms) is about 1.9× slower than WebCrypto in JS (1.9 ms). Neither side counts
  instantiation. The WASM side counts its input alloc, copy and free, and the JS side has no equivalent. That
  biases the result against WASM, so the comparison is fair. Copying the output out, which R2-3 needs, costs about
  0.1 ms and does not change the result. The spread between rounds is under 3 %. The 0.513 is robust against a
  0.65 bar. Caveat: this was measured in Node v22, not in a browser. The R2-3 M1 browser run must confirm it.
- **Memory**: 300 consecutive TILE decodes of 1_0_0 held wasm memory at 128 pages (8 MiB) after the first decode.
- **Worst case accepted** (my fixture: 4,096 triangles × 256 duplicates, nt = 2^20, a 3.19 MB GEO2 body, incidence
  work exactly at budget): WASM takes **1.15–1.21 s** and grows linear memory to 57 MB; JS takes 2.3 s. With 257
  duplicates, nt exceeds 2^20 and the input is refused with 312 in 0.3 ms.
- **Real-data maxima against the reader's budgets** (all 33 objects, decoded with JS):

| Quantity | Fells max (object) | Reader limit | Headroom |
|---|---|---|---|
| GEO2 vertices per chunk | 83,303 (1_0_0) | 2^20 = 1,048,576 | 12.6× |
| GEO2 corners per chunk | 340,857 (1_0_0) | 3·2^20 | 9.2× |
| meshes per chunk / GMAT names | 37 (2_0_-2) | 65,536 | large |
| incidence work / budget (worst mesh) | 0.030 (2_0_-1, nt 131); max valence 40 | 1.0 (code 312) | 33× |
| longest name (UTF-16 units) | 37 | < 200 (same as JS) | n/a |
| HGRD grid corners | 129 × 129 = 16,641 (2,048 m L0 / 16 m) | 2^18 = 262,144 | 15.8× |

- **My mutants** (each a single change, built native, checked by r2_geo_dump.mjs against the clean wasm, including
  the site):

| # | Mutation | Result |
|---|---|---|
| M01 | far reference: distance `code-31` | caught (0_-1_-1) |
| M02 | far reference not removed from its MRU slot when present | **SURVIVED** |
| M03 | a new vertex rotates only 31 MRU slots | caught (0_-1_-1) |
| M04 | BFS edge order (x,y),(z,x),(y,z) | caught (cube_corner_flat) |
| M05 | incidence lists descending | caught (0_0_0) |
| M06 | parallelogram computed as a−c+b | caught (intermediate rounding) |
| M07 | seed prediction ignores `last` | caught (0_-1_-1) |
| M08 | bary projection tie `x > y` | caught (2_-1_-1) |
| M09 | bary bound 100 instead of 1000 | caught (2_-1_-1) |
| M10 | uv seam detected on u only | caught (cube_corner_flat) |
| M11 | face normal `round()` instead of `floor(x+0.5)` | survived (practically equivalent, see P3-2) |
| M12 | u/v residual streams swapped | caught (welded_quad) |
| M13 | HGRD name table reversed | caught (masked) |
| M14 | HGRD height predictor drops the diagonal term | caught (masked) |
| M15 | pack `lo` updated on `<=` (signed zero) | survived (equivalent, see P3-2) |
| M16 | pack error without f32 rounding | caught (uv_seam_smooth) |
| M17 | pack minimum extent 1e-4 instead of 1e-3 | caught (intermediate rounding) |
| M18 | pack uv divided in f32 | **SURVIVED** |
| M19 | GMAT/HGRD BOM not stripped | **SURVIVED** |
| M20 | GMAT names mapped to meshes in reverse | caught (0_-1_-1) |

## 2. What holds (checked, not only claimed)
- **Parity, line by line.**
  - MRU: `used = min(next, 32)` is the JS `mru.length` in every reachable state. Splice-and-unshift is the same as
    `rotate_right(..=k)`. Far distance: `next − (code − 32)` equals `h − (code − 33)`.
  - CSR incidence lists ascend: they are filled backwards from inclusive end offsets.
  - BFS edges are visited in the same order. Position prediction is `(a + b) − c` in f64, in JS order, and the
    range check follows it.
  - Barycentric projection, ties and the |λ| ≤ 1000 bound all match. uv is checked against the parent's attribute
    vertex. A normal is copied across a seam only when the uv differs; otherwise the face normal is computed as
    `floor(127·c/len + 0.5)`. The int8 normal range is checked in geo2 itself, so a separate test of RAW2 covers it.
  - HGRD: `((r + up) + left) − diag` per row. Cells are grouped per material in raster order, with corners a, a+1,
    d+1, d and triangles (q,q+1,q+2), (q,q+2,q+3). Empty groups are dropped, as in JS.
  - gpuMesh: frame (x, z, −y)·s; step `max(…, 1e-3)/65535`; `js_round` with a saturating u16 cast, which equals
    the JS clamp; error through an f32 cast; nrm (x, z, −y, 0); uv `f64/units → f32`; u16 indices for
    nv ≤ 65,535.
  - names: same JSON whitespace, escapes and BOM handling as JS (TextDecoder strips one BOM). Length is
    < 200 UTF-16 units, the same as JS.
  - The DESIGN 2.7 rewrite (float reconstruction, not i64) is correct. The intermediate-rounding fixture shows that
    an exact-integer sum would differ from the worker.
- **Panic, trap and allocation surface.**
  - `unsafe` appears only in abi.rs; the bins use `forbid`.
  - Every index goes through `get`/`get_mut`. The only fixed-index write is `recent[0]` on a `[u32; 32]`.
  - Every length passes through `size()`, which caps at u32 on both targets, so native and wasm refuse the same
    inputs. Every sum and product is checked.
  - No `wrapping_*`, no `mul_add`, no HashMap or HashSet. This complies with AE.
  - `split()` refuses `count > byte length` for every stream. Every count-driven allocation is therefore bounded by
    the input, and the vertex, corner and grid budgets are checked before any per-mesh allocation.
  - The harness export sits behind the `harness` feature, which closes R2-1 P3-5 for this export. On a refusal the
    caller's buffer is left untouched; the harness checks this.
- **Determinism.** Floats use only + − × ÷, sqrt and floor (all IEEE-exact) and the R2-1 `js_round`/`js_max`.
  Iteration orders are all vectors. Native and wasm are byte-equal on all 1,279 + 33 + 9 cases.
- **Hygiene.** The lock and dependencies are unchanged; Cargo.toml adds only the `harness` feature and the `r2_geo`
  bin. No target/ or other junk is inside the repo. One exception: `compiler/real/regions/fellspoint_place3_ground13r.json`
  is still untracked and not ignored. It is unrelated to this slice and must stay out of the commit.

## 3. Findings

**P2-1: The reader's limits and stricter rules have no owner on the writer side.** Two cases are affected:
- The new budgets: 2^20 vertices and 3·2^20 corners per GEO2 chunk, 65,536 meshes or names, incidence work of
  768·nt per mesh (312), and 2^18 HGRD grid corners.
- The rules that are stricter than JS: count fields on HGRD streams 2, 3 and 5, no internal zero mask runs, names
  as non-empty strings with no lone surrogates, and HGRD coordinates and heights ≤ 2^53.

None of these exist in geom2.py, geom_l0.py, grid.py or FORMAT_V2.md. Fells has 9–33× headroom on each budget.
Dense Baltimore or Maryland L1/L2 tiles have not been measured. A valid build that exceeds a limit would ship, and the
core would then refuse it at read time. The user would see a hole in the map instead of a build error. This breaks
the one-owner rule in the invariant-first method.

Fix, before R2-3 enables `?core=1` on any build other than Fells:
(a) add a "Reader limits" section to research/places/instr5/FORMAT_V2.md with these numbers and rules;
(b) raise `InstrError` with the same bounds in `geom2.encode_tile` and `geom_l0.encode`. That includes the work sum:
the sum over triangles of the position valences of each corner, for edges with a ≠ b, must be ≤ 768·nt per mesh;
(c) add a build-report line that prints the per-chunk maxima against those limits.

**P3-2: Test gaps that my mutants expose. The code is correct; nothing guards these cases against regression.**
Add these cases to r2_geo_dump.mjs, all oracled against JS:
(a) M02: an index stream that sends a far code (≥ 33) for a vertex still in the MRU, for example 34 vertices
introduced and then a far reference to vertex 33. The writer never emits this, but JS accepts it, so Rust must
produce the same T and the same MRU state afterwards. Follow it with an MRU code that depends on that state.
(b) M18: a positive GEO2 case with uv value 16,777,217 and uv_units 10,000. f64-then-f32 gives 1677.7216796875;
f32 division gives 1677.7215576171875.
(c) M19: GMAT and HGRD names with a leading U+FEFF. Expect acceptance with the BOM removed, as TextDecoder does.
Two survivors need no action. M15 is equivalent, because a decoded P never holds −0, so signed zeros are uniform
on each axis. M11 differs only when 127·c/len is exactly a negative half-integer; a search over all integer edges in
[−7,7]^6 found no such case.

**P3-3: The format's semantics fork above 2^53 (DEDUCED).** The Python writer and reference decoder (geom2.pos_pred)
predict with exact Python integers. JS and Rust predict in f64. They agree only while |a + b| ≤ 2^53. Rust correctly
follows the worker, but the three implementations do not share one authoritative meaning. Fix: bound positions in
FORMAT_V2 to |P| ≤ 2^51, so that a + b − c is exact everywhere. Enforce the bound in geom2.encode and in all three
decoders. The intermediate-rounding fixture then becomes a refusal case. Real coordinates are about 10^7 units, so
no data is affected.

**P3-4: The bounded worst case is still about 1.2 s.** A 3.2 MB authenticated GEO2 body can hold the wasm worker for
about 1.2 s and leave 57 MB of linear memory reserved, because wasm memory never shrinks. JS needs 2.3 s and has no
bound at all, so this is an improvement, and it requires a compromised build. Option: lower the work multiplier from
256 to 32, since the measured real maximum is 3 % of the current budget. Or record the worst case in the notes and
in the 2.9 policy.

**P3-5: DESIGN 2.10 does not list codes 303–312.** Code 312 ("Budget") is a configured limit, which 2.10 assigns to
the 6xx family. Either move it to 6xx or list 303–312 with their meanings in 2.10. The same code covers five
different budgets; adding a sub-reason in the error `tag` would help field diagnosis.

**P3-6: Timing notes for R2-3** (not a defect). Geometry alone runs at 0.45×. The WASM SHA-256 stage costs about
1.7 ms more per L1 tile than WebCrypto. Record the split in R2-2_NOTES.md so that the R2-3 M1 browser run can be
compared against it. Memory has now been shown stable on an L1 tile (300 decodes). Add that line to the notes in
place of, or next to, the welded_quad-only claim.

## 4. Before commit
Coordinator: keep `compiler/real/regions/fellspoint_place3_ground13r.json` out of the commit. Nothing else is needed
for hygiene: the lock is unchanged, no target/ is in the repo and no dependency changed.
Implementer: P3-2 (about 15 lines in the harness). P2-1 is writer-side work in compiler/instr plus FORMAT_V2.md. It
does not block committing R2-2, but it must land before R2-3 turns `?core` on beyond Fells. P3-3 to P3-6 can be
done as DESIGN or FORMAT edits along with R2-3.
