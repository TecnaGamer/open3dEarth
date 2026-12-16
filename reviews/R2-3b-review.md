# R2-3b review: Rust tile blob (out.rs, tile.rs), ABI v2, core_glue, core_worker

- Task: R2-3b-review. Role: reviewer, read-only. Date: 2026-12-16, 12:12 AM EST. Model family differs from the implementer (Codex).
- Scope: the uncommitted working tree listed in the assignment. Spec: research/places/r2/R2-3_DESIGN.md, DECISIONS AF,
  and the single-draw exception correction in research/places/r2/R2-3b_NOTES.md.
- Conditions: cargo offline, `-j1`, `nice -n 19`. CARGO_TARGET_DIR is under /tmp/claude-1000/r23b-rev. No GPU, browser or network.
  BeamNG timing tests were running, so the benchmark was not re-run (see section 6). No HOLD file was present.

## Verdict: ACCEPT-WITH-RESIDUALS (for the code)

**Commit gate:** F1 must be resolved by the coordinator before this tree is committed, or in the same commit.
The implementation is correct on every check I could reproduce. The residuals are test gaps (F2-F4, F6) and one design risk (F5). F1 is a red pre-existing
test caused by the mandated one-line edit. Codex reported it correctly and did not weaken the test.

## 1. Reproduced evidence (LOCAL-MEASURED unless labelled)
| Check | Result |
|---|---|
| `pytest compiler/tests/test_reader_core_r2.py` (CARGO_TARGET_DIR=/tmp/claude-1000/r23b-rev/target) | 7 passed in 49.18 s |
| r2_blob_dump.mjs on a separate scratch build (wasm32 harness + native r2_blob) | 33/33 objects: JS-oracle compare passes, native sha256 = wasm32 sha256 for each, ordered digest `cceaef73…b333`, 461 geo + 1,790 fac draws, 80,507,314 GPU bytes, 36 oversize |
| research/places/r2/R2-3b_tiles.csv and R2-3b_exceptions.csv against my run | identical (33 per-tile sha256, 36 exception rows, largest 1,696,520 B) |
| Determinism | same digests from two independent builds (pytest target and mutation mirror) |
| Clippy `-D warnings --all-targets --release --locked --offline -j1`: native and wasm32, with and without `harness` | 4/4 clean |
| `cargo test -p o3e-reader --features harness` (native) | pass (out.rs and tile.rs have no Rust unit tests. They are covered from JS.) |
| tile_worker.mjs diff | exactly one added line `export { tile, tables };` (AF says `export { tile }`. `tables` is needed for the live binding. It is still one line.) |
| reader.js, DECISIONS, REQUIREMENTS, TASKS, PROJECT_STATE, compiler/real/regions | untouched. fellspoint_place3_ground13r.json is untracked with mtime 2026-12-11, which predates R2-3b. It was not touched. |
| target dirs under repo | none (`native/` has no target/) |
| network | none in new Rust or test code. core_worker's `fetch(tablesUrl)` mirrors tile_worker. Tests stub fetch. |

### Byte identity and chunk rules (code read plus the 33-object run)
- out.rs splits on class/fmt change, `bytes + draw > limit`, and `nv + draw.nv > 65535`. A draw over the limit therefore always opens
  a new chunk, and the next draw always leaves it. Every oversize chunk holds exactly one draw, and readBlob enforces
  `nDraws===1 || (nv<=65535 && bytes<=limit)`. This satisfies the AF correction.
- At most 4 arenas per chunk, each 8-aligned. Zero padding comes from `filled(end,0)`, and readBlob checks it. Index width is 4 only when chunk nv > 65535, which is
  only possible for a single draw with base 0, so the raw copy is correct. Rebasing reads u16 only when base > 0, which is sound because
  chunk nv <= 65535 implies every draw width is 2. pack.rs uses Short iff nv <= 65535, the same rule as the JS quantiser.
- Draw records: vtx_base and idx_start are chunk-relative and cumulative. The Fells compare checks `idx - vtxBase == JS idx` and reads
  indices at `idxOff + is*idxStart` for `idxCount`, which are the values setDrawRange will take.
- Sorting uses the key (class, fmt, src). src is unique within each class, so the order is total and the result is independent of sort stability.

## 2. ABI v2 misuse probes (my own script, base harness wasm, 59 probes)
LOCAL-MEASURED: all typed refusals except the deliberate out-of-bounds pointer probes.
- opts: abi 1, layout 1, level 3, flag bit0, flag bit2, pad, limit 0, and a non-zero reserved byte each give 601.
- A stale free of a slot reused by a new handle gives 601, and the new handle is still Open (finish gives 206). Bogus handles
  0xffffffff, 0xfffffff8, 7 and 8 give 601. blob and blob_len on a bogus or open handle give 0.
- Descriptor: arrays oversized by +1 byte, width 4 with nv 3, pad != 0, fmt 1, and a pointer to an unallocated interior address each give 601.
  ni=2 gives 304. NaN lo and step -1 give 500. index == nv gives 306. Invalid UTF-8 and a 256-byte name give 311. nv 2^20+1 gives 312. Each failed add poisons the
  handle (finish gives 601). nrm/uv aliasing one live allocation (half) is accepted and harmless.
- A ninth begin gives 600. Double free gives 601. o3e_free with the wrong length gives 601. alloc(64 MiB+1) gives 0. A noFacades facade-only object gives a 64-byte, 0-draw blob,
  and add is refused with 601.
- An out-of-bounds descriptor or object pointer gives a wasm RuntimeError (trap). This is the documented caller obligation in abi.rs (see F10).
- No arithmetic in out.rs, tile.rs or abi.rs can wrap on wasm32. I found no reachable panic in the new code.

## 3. Mutation testing (20 own mutants, one substitution each, scratch mirror, rebuilt per Rust mutant)
Tests run per mutant: r2_tile_test.mjs, r2_worker_test.mjs (with the Fells site), r2_blob_dump.mjs (33 objects).
| # | Mutant | Result | Detecting test |
|---|---|---|---|
| R1 | draws may join an oversize chunk | KILLED | blob (readBlob single-draw rule) |
| R2 | vtx_base not cumulative (`base = d.nv()`) | KILLED | worker digest, blob |
| R3 | vertex split at 65534 | KILLED | tile (T-C4) |
| R4 | nrm/uv arena data swapped | KILLED | worker digest, blob byte compare |
| R5 | facade index check `i > nv` | KILLED | tile (306) |
| R6 | float32 uv finiteness unchecked | **SURVIVED** | none (F4) |
| R7 | packed array extent `>= n` instead of `== n` | **SURVIVED** | none (F4) |
| R8 | o3e_tile_free ignores generation | **SURVIVED** | none (F4) |
| R9 | opts flags unchecked | **SURVIVED** | none (F4) |
| R10 | chunk idx width at `> 65536` | KILLED | tile (`is===4`) |
| R11 | rad2x4 from the last vertex only | KILLED | worker, blob |
| R12 | noFacades flag ignored | **SURVIVED** | none (F4) |
| J1 | fallback console.warn removed | **SURVIVED** | none (F6) |
| J2 | 256 MB re-instantiate removed | **SURVIVED** | none (F6) |
| J3 | cancel check before the fallback removed | **SURVIVED** | none (F6, near-equivalent) |
| J4 | inject hits the wrong ordinal | KILLED | worker |
| J5 | add_packed status ignored | KILLED | tile |
| J6 | readBlob: oversize single-draw rule removed | **SURVIVED** | none (F2) |
| J7 | readBlob: trailing bytes allowed | **SURVIVED** | none (F2) |
| J8 | decodeAsync: no `it.return()` on error (handle leak on cancel) | **SURVIVED** | none (F3) |

9/20 killed. The direct probes in section 2 show that the code paths behind R6-R9 and R12 behave correctly today. The survivors are test
gaps, not defects. Codex's own 24/24 table targeted different substitutions, and the two tables are complementary.

## 4. Findings
**F1 (P1, commit gate, coordinator-owned).** T-W5 fails. INSTR-5 `RealBuild5.test_format2_deterministic`
(test_instr5.py:449) is red. The one-line export changes the sha256 of tile_worker.mjs from `1ef15ce5…` (HEAD) to `e54b30fe…`, and the pinned
`<data>/instr5/site/tiles/fellspoint/5b04c17b6c86582b/index.json` holds the HEAD hash. This is LOCAL-MEASURED (hash and grep). The build id is
content-addressed, so this change is unavoidable once the export lands. I did not re-run INSTR-5 because its build writes under the data root.
*Fix:* before or in the commit, the coordinator re-pins the INSTR-5 site to the new build id (expected `ee48fd8e8a4d0761` per the notes) by updating `latest.json`,
keeps the `5b04c17b6c86582b` directory (test_reader_core_r2.py, r2_blob_dump.mjs and r2_worker_test.mjs pin it), and records this
in DECISIONS AF. Do not commit with an unacknowledged red test.

**F2 (P2, before R2-3c / T-R1).** `readBlob` is the reference validator for T-C3, and T-R1 will hold reader.js to it, but it has zero
negative fixtures (J6 and J7 survive). AGENTS.md requires greenfield validators to be shown to detect deliberately invalid input. *Fix:* in
r2_tile_test.mjs, take a valid blob (`pack([a,a],108)` and one multi-chunk blob) and apply at least 12 single corruptions, each expected to throw
`CoreError 601 badBlob`:
- trailing byte (totalLen kept, then totalLen+1)
- a non-zero padding byte
- a 2-draw chunk with `bytes` above the limit (lower `chunkLimit` in the header)
- nv > 65535 in a 2-draw chunk
- vtxBase+1
- idxStart+1
- material = nMaterials
- draws out of (class,fmt,src) order
- a flags mismatch
- an nOversize mismatch
- rad2x4 >= 2^36
- a reserved word != 0

**F3 (P2).** Release on cancellation is untested (J8 survives). Without `it.return()`, each running job cancelled after `begin` leaks a slot
and the object copy, and every test still passes. After 8 such leaks every tile falls back. *Fix:* in r2_worker_test.mjs, in one worker,
cancel 9 consecutive jobs at turn 2 (after begin), then send a normal job and assert that it returns a `blob` with no `fallback`. Also assert
`memoryBytes`, or the `begins` and instance counts, as stable.

**F4 (P2).** Several add and opts checks are not pinned by tests (R6, R7, R8, R9, R12 survive). The code is correct per section 2. *Fix:* add to
r2_tile_test.mjs:
- `{...mesh(3,false), uv: new Float32Array(6).fill(NaN)}` gives 500 at stage add
- direct-ABI arrays allocated at n+1 give 601
- opts byte 4 = 1, byte 6 = 1, byte 31 = 1, level 3, layout 1 and limit 0 each give 601
- begin, free, begin on the same slot, then free(stale) gives 601, and finish on the new handle still gives 206
- `noFacades:true` on `fac` gives a 0-draw blob, and a direct add on that handle gives 601

**F5 (P2, design risk, coordinator).** The single-draw exception is recorded only in R2-3b_NOTES.md. R2-3_DESIGN T-C3 still says
`n_oversize = 0`, and DECISIONS AF does not mention the exception. The 36 exception chunks hold 38,254,912 of the 75,453,872 L2 bytes (50.7 %, LOCAL-MEASURED),
and the largest is 1,696,520 B. The design argues "unit <= 512 KB, so <= 1.0 ms" (sections 1.5 and 5.4). That argument does not cover these units: at R1's 1.64 ms/MB warm rate, the
largest is about 2.8 ms (ESTIMATE). *Fix:* record the correction in DECISIONS AF and in the T-C3 text. Before M1 and reader integration, decide how oversize
units are handled: report them separately and leave them ungated, split oversized facade meshes in the generator, or upload them with bufferSubData across frames. Do not count them as passing the 1.0 ms unit line.

**F6 (P3).** Worker behaviour that no test asserts:
- The fallback `console.warn` (J1).
- The >256 MB re-instantiate (J2).
- The cancel check before the JS fallback (J3). J3 is near-equivalent: the reply is still `cancelled`, but it costs a wasted JS decode and a spurious fallback log line.

*Fix:* capture `console.warn` in the shim, then:
- Assert exactly one line with {code, stage} per fallback.
- Assert no line for a cancelled job.
- Stub memory size above 256 MB and assert that `instances` increments.

**F7 (P3).** A non-CoreError thrown by `facadeFn` (for example, an O3IError from `facadeMeshes` on a hostile FACD) reaches `failed()`, which drops the
wasm instance. Each such tile then re-instantiates. This fails safe, but it causes needless churn. *Fix:* in `transaction`, wrap facadeFn rejections as
`CoreError(900,"host")` and drop the instance only on `WebAssembly.RuntimeError`.

**F8 (P3).** core_worker never passes `opts.level`, so the glue uses `obj[72]` (the level byte of the first chunk-table entry). Fells asserts
`header.level === lvl`, but the value depends on a container detail. *Fix:* send the node level in the tile message and pass it, or have
`Tile::begin` derive the level from the chunk entries and require them all to match.

**F9 (P3).** core_worker posts `error: String(e)` ("Error: …"), while tile_worker posts `e.message`. reader.js only displays the string. *Fix:*
`error: String(e?.message ?? e)` for exact protocol parity.

**F10 (P3, residual).** Out-of-bounds descriptor or object pointers trap instead of returning a refusal. This is the documented `unsafe` contract. The glue never
does this, and a trap discards the instance (tested with o3e_test_trap). Keep design section 7: `add_packed` must not ship in the BeamNG helper.

**F11 (P3).** If a FACD set expands to 0 meshes, finish gives 206 and the tile falls back on legitimate data, which breaks the fallbacks=0 gate.
This was not seen on Fells. *Fix:* the generator asserts that it writes no empty facade set, or the worker passes `noFacades` when expansion returns `[]`.

## 5. Protocol check (core_worker.mjs against tile_worker.mjs)
- Inputs are the same (init, tile, cancel, warmfac). Outputs are a superset: `ready.core` and `ready.why`, the `{blob, stats}` tile, and fallbacks keep the JS shape plus
  `fallback`. Init errors keep `id: undefined`, which reader.js lines 143 and 240 rely on. tile_worker sets `self.onmessage` at import, and core_worker replaces it,
  so there is one property handler.
- Jobs run serially on one promise chain. Cancel is checked when a job is taken from the chain, before begin, after begin, after expansion, after quantise, and before post. A cancelled
  job frees its handle through `it.return()`, but no test covers that release (F3). A queued cancel makes no core call (tested).
- On fallback, core_worker warms tables through its own `warm()`, then calls tile_worker's `tile(msg)` on the untouched `msg.buf`. tile_worker's
  internal `cancelled` set is inert under core_worker. Cancellation during a fallback is honoured at the following `pause()`.
- The coreinject hook is `config.inject` with an ordinal and fires before begin with 901 (killed by J4). `quant:false` and webgl2 false give the stage `unsupported`.

## 6. Timing claims
- I recomputed all R2-3b_pairs.csv statistics from the raw 580 pairs. They match the notes exactly: L1 median 42.007 vs 24.948 ms
  (ratio 0.594), L2 191.390 vs 184.844 ms (median paired difference -4.961 ms).
- The T-W6 gates hold: L1 <= 0.65x, and L2 is not slower than JS + 2 ms.
- The numbers are plausible. The L1 gain is consistent with R2-2's 0.513x decode, and the L2 time is dominated by the shared JS facade expansion.
- They are labelled LOCAL-MEASURED with their exclusions (worker messaging, GPU, I/O) and are not over-claimed.
- I did not re-run the benchmark because the machine was busy with BeamNG timing tests (one timing benchmark at a time). Independent reproduction is pending.

## 7. Scratch
- Mirror: /tmp/claude-1000/r23b-rev/mirror.
- Mutant logs: /tmp/claude-1000/r23b-rev/logs/ and /tmp/claude-1000/r23b-rev/{rust,js}_mutants.log.
- Probes: /tmp/claude-1000/r23b-rev/probe/probe.mjs.
- Nothing was written to the repository except this file.
