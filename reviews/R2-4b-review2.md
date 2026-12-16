# R2-4b review 2 (M1 repair: frame budget as a verdict, gate tests, site build ids)

- TASK: R2-4b-review2. Role: reviewer (read-only). Model: Claude Fable 5.2. Date: 2026-12-16, 2:25 PM EST.
- Scope: only the four re-check points of the dispatch, on the uncommitted tree on top of b8877c8. Previous review:
  reviews/R2-4b-review.md (CHANGES-REQUIRED, M1). Decision applied: R2-4_DESIGN.md section 10 item 8.
- Method: node-only checks, no pytest. Offline release build of the unchanged Rust sources into
  /tmp/claude-1000/r2-4b-review2-target (`nice -n 19 taskset -c 15`). Mutants on a copy under
  /tmp/claude-1000/r2-4b-review2/mut. Working tree not modified (19 status lines before and after; only this file added).

## Verdict: ACCEPT-WITH-RESIDUALS

M1 is fixed. No new must-fix. The three site-id failures are a legitimate consequence of editing shipped JS and need a
reference-site refresh by the coordinator, not a code change.

## 1. M1 fixed

- DEDUCED (code): `checkFrame` throws 208 only under `options.strict`. `geom_check.mjs` and `quant_check.mjs` never pass
  `strict`; they store `checkFrame(...).report` and add `frames` and `frameFits` to each object. The only `strict:true`
  calls are in compiler/tests/test_r24b_frame.mjs. `geoms.py:262` and `facades.py:207` do not read the new keys, so the
  verdict is report-only in production until R2-4c.
- LOCAL-MEASURED (both gate CLIs, fixtures made with `write_case`, three 1 m draws sharing one frame):

  | Fixture | exit | verdict |
  |---|---|---|
  | L1 512 m | 0 | fits false, errorUm 3907, budgetUm 3100, level 1, extent 512 |
  | L0 2048 m | 0 | fits false, errorUm 15625, budgetUm 3100, level 0, extent 2048 |
  | L2 128 m | 0 | fits true, errorUm 977, budgetUm 2000, level 2, extent 128 |
  | L1 400 m (extra) | 0 | fits true, errorUm 3052 |
  | L2 263 m sparse (extra) | 0 | fits true, errorUm 733 (eligibility is by measured error, not extent) |

  geom_check and quant_check give identical verdicts for every fixture.
- LOCAL-MEASURED (33 merged Fells objects of 5b04c17b6c86582b through quant_check): exit 0, 33 of 33 `frameFits` true,
  maxima 3071 (L0 GEO2), 2808 (L0 HGRD), 2993 (L1), 1198 (L2 GEO2), 1222 (facades) um. Same numbers as the first review.
- Layout 0 unaffected, LOCAL-MEASURED:
  - test_r24a_facade.mjs on the new build: exit 0, 1,790 draws, digest cceaef73...b333 (the pinned layout-0 map).
  - test_r24b_frame.mjs: exit 0 (asserts layout-2 map d57edab3... and the 33 native = wasm32 hashes).
  - quant_check on the 24 facade-only objects of the saved INSTR-3 site, HEAD JS against working-tree JS: per-object
    records and totals/budget/over_budget are equal once `frames`, `frameFits` and the two timing fields are removed.
  - DEDUCED: `gpuMesh` and `part()` take the old branch when `frame` is undefined; the diff adds no other change.

## 2. Tests and mutants

- Fail-first, LOCAL-MEASURED: with the old behaviour restored on the scratch copy (throw whenever the frame does not fit),
  both gates exit 1 with no JSON on the 512 m L1 and 2048 m L0 fixtures, so 4 of the 6 parametrised cases fail. The 128 m
  L2 case does not fail under that change; the handoff says it failed before because the verdict key was absent. I have no
  pre-repair copy, so that part is not reproduced.
- Mutants, LOCAL-MEASURED, one substitution each in frame_check.mjs, clean wasm, control exit 0:

  | Mutation | Result | First detector |
  |---|---|---|
  | drop the `strict` condition | killed | default facade verdict threw 208 at 2015 um |
  | `<=` to `<` | killed | exact 2000 um control threw 208 |
  | `every` to `some` | killed | "mixed class refusal" |
  | drop `frames.length>0` | killed | "mixed class refusal" (empty evidence) |
  | L0 budget at L2 in the JS oracle | killed | "inclusive budget" |
  | strict never throws | killed | missing expected exception |

  The first three match the handoff's table; the last three are mine.
- Not run by me: the pytest wrappers themselves (coordinator's run). I ran the same node commands on the same fixtures.

## 3. Corrupt-blob asserts

- DEDUCED (test_r24b_frame.mjs lines 233-245) and LOCAL-MEASURED (driver exit 0): the eight edits now expect
  `badBlob ABI`, `T-B2 draw frame`, `T-B2 bounds`, `badBlob frame index`, `badBlob feat_off`, `badBlob frame values`,
  and for the two reserved run fields `{code:601, stage:"badBlob"}`. Six are unique messages. The two reserved-field
  cases share the classic parser's general 601/badBlob, which other faults also produce; acceptable, disclosed.

## 4. INSTR-3/4/5 site-id failures

- LOCAL-MEASURED: the saved reference sites ship `facade_quant.mjs` (INSTR-3) and `facade_quant.mjs` + `geom_decode.mjs`
  (INSTR-4 site_all, INSTR-5) byte-equal to HEAD and different from the working tree. Every other shipped file is equal.
  Replaying the build.py:1149-1170 formula on the saved objects with only the JS hashes swapped reproduces all six ids
  (bbc79b6e -> db4f1868, 1232a655 -> 81653a5d, ee48fd8e -> 11d01dc0). So the freshly built objects, GLBs, library and views
  are byte-equal to the saved ones.
- It did not happen at b8877c8: that commit touched core_glue.mjs, r2_digest.mjs and r2_tile_test.mjs, none of which is
  shipped. `facade_quant.mjs` was last committed at 1d7c2a9 and `geom_decode.mjs` at 303d84d. This slice (the first 4b
  round, not the M1 repair) is the first edit to either. My first review did not run these three tests and missed it.
- Precedent: R2-3b changed `tile_worker.mjs`, the INSTR-5 id moved 5b04c17b6c86582b -> ee48fd8e8a4d0761, and the
  reference site was rebuilt (both directories exist, latest.json names ee48...). See R2-3b_NOTES.md lines 121-133.
- Judgement (DEDUCED): legitimate, not a regression. The id is content-addressed over the shipped code by design, and the
  tests compare against local reference sites outside the repo, not against a pin in the tree.
- Coordinator action: after committing, rebuild the three reference sites (instr3/site, instr4/site_all, instr5/site) so
  latest.json names the new ids, and rerun test_instr3/4/5. Keep the 5b04c17b6c86582b directory: about ten reader tests
  and scripts pin it and its objects are unchanged. Do not change the id policy. If the id churn is unwanted, the
  alternative is to move the `frame` branch out of the two shipped modules into frame_check.mjs, at the cost of a second
  copy of the quantiser as oracle; I do not recommend it.

## Residuals

1. Until the sites are refreshed, the assertions after the id check in the three determinism tests have not run, and the
   two INSTR-3 Serve tests failed on socket EPERM in the sandbox. Both are unverified for this tree.
2. DEDUCED: two non-budget throws remain on the default path of `checkFrame`: "invalid frame input" (non-finite facade
   position) and "empty frame" (every facade mesh of a tile has zero triangles). HEAD's `quantise` tolerates the second.
   GEO2 cannot reach it (the writer refuses an empty mesh, LOCAL-MEASURED). R2-4c should return `fits:false` with a
   reason for both instead of failing the gate run.
3. DEDUCED: `ms_quant` in quant_check now includes the frame pass, and the facade and geometry gates quantise each tile
   twice. Timing fields only; `totals.ms_quant` in build_report.json is no longer comparable with older reports.
4. The verdict is not yet persisted or consumed (index, reader fallback): R2-4c, as stated in the notes.
