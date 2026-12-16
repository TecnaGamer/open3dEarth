# R2-4c-1 review: verdict, validator, glue, worker, index (S1-S5)

- TASK: R2-4c-1-review. Role: reviewer (read-only). Model: Claude Fable 5.2. Date: 2026-12-16, about 3:30 PM EST.
- Object: uncommitted working tree on base 671f578 (11 modified files, 2 new code files, notes, 2 handoffs).
- Spec: research/places/r2/R2-4c_PLAN.md S1-S5; R2-4_DESIGN.md section 10 items 7-9.
- Scratch: /tmp/claude-1000/r2-4c-1-review (scripts, logs, mutant copy). Nothing in the tree was edited.
- Not run by me: the full pytest suite (coordinator: 244 passed, 2 skipped, 2 socket-EPERM failures) and
  `test_build_index` (full site build; replaced by my own build-id replay, section 2).

## Verdict: ACCEPT-WITH-RESIDUALS

No defect found in the shipped behaviour. The residuals are test gaps and one consistency point; R1 and R2
should be closed before or inside R2-4c-2 because reader.js will rely on them.

## 1. Spec coverage (DEDUCED from the diff unless marked)

| Item | Result |
|---|---|
| S1 `checkFrame` never throws on non-finite / zero-triangle input | Done. LOCAL-MEASURED: NaN, Infinity, out-of-range index, empty list give `fits:false` with a reason, facade and geometry classes; `strict` throws 208. |
| S2 `readBlob(buf, expect)` validates both layouts in place | Done. All layout-0 checks are kept (diff read line by line). All plan checks for layout 2 are present with their own reason token. |
| S3 `transaction` layout 0 or 2, `add_raw`, `max_groups` | Done. `layout` 1, 3, `"2"` and bad `maxGroups` give 601 `opts`. Default `maxGroups` equals 24 (bytes equal, 33 tiles). |
| S4 worker: one retry at layout 0 on 208 only | Done. One retry, only when `asked === 2` and code 208; expansion memoised in the job; posts the real layout. |
| S5 index fields, scan, stamp tool | Done. `bake_entry` is the only layout rule; build.py and stamp_bake.py both call it. |
| 10.9 O2 single constant `BAKE_LEVELS` | Done (objects5.py). Killed by my mutant `levels`. |

One mechanism per rule:
- Layout rule: `objects5.bake_entry` only. OK.
- Frame verdict: `checkFrame` + `tileFrames` only; the worker and the glue hold no frame-fit logic; the core's 208
  is the final guard as designed (B3). OK.
- Three notes, none blocking: (a) `readBlob` holds a third copy of the budget numbers (2000 / 3100) for the `ferr`
  sanity bound, as the plan asked; whoever changes D2 must change Rust, frame_check.mjs and core_glue.mjs.
  (b) `indexFrames` in test_r24b_frame.mjs is a test-local copy of the layout rule that ignores `BAKE_LEVELS`.
  (c) Empty-class handling is decided at the call sites, not in one place (residual R3).

## 2. Invariants (LOCAL-MEASURED by me)

- Layout maps through the production glue only (`/tmp/claude-1000/r2-4c-1-review/maps.mjs`, 33 Fells tiles, wasm
  sha256 3a597c79...0e13, identical to the implementer's build):
  - layout 0: cceaef73726e0e26f8e37f362135eefdf0d1b2704a5b2213557df160d2dcb333
  - layout 2, cap 24: d57edab3a5bc7ce30d3a688d3bb97a982b108ad5deced1a6f1cde0c8264be9a9
  - 2,251 draws; GPU bytes 80,507,314 in both layouts.
- Full driver `test_r24b_frame.mjs` (33 tiles, native hash compare): exit 0, same layout-2 map.
- `r2_worker_test.mjs` with the pinned site: exit 0 (pinned layout-0 blob hash and stats unchanged).
- `test_r24c_index.py` without `test_build_index`: 7 passed. Stamped index sha256 reproduced:
  7925babbbab87ababadb83a6324c99c4af9b7ef526419b0a97fca6105f579208.
- Build ids, my own replay of build.py 1149-1170 (`replay.py` in the scratch dir) with the working-tree JS:

| Site | Saved id | Replayed id |
|---|---|---|
| instr3/site_r24b | db4f186839b0dbd9 | db4f186839b0dbd9 |
| instr4/site_all_r24b | 81653a5dd7d1aa32 | 81653a5dd7d1aa32 |
| instr5/site_r24b | 11d01dc0870ed760 | 11d01dc0870ed760 |

  - DEDUCED: the hash takes GLB bytes, object bytes, the `SITE_JS` manifests, the material library and
    views/daylight/attribution/disclaimer. It does not take index node fields or the `objects` block, so the new
    `bake` fields cannot move an id.
  - Changed JS files: core_glue.mjs, core_worker.mjs, frame_check.mjs, quant_check.mjs, r2_worker_test.mjs.
    None is in `SITE_JS` of facades.py, geoms.py or objects5.py, and none is in build.py `STATIC`. So no file
    shipped by a build changed. reader.js is untouched.
  - Caveat: daylight is not stored whole in the index; like the implementer I took it from
    web5/build_look/build_report.json. The match of all three ids confirms that value.
  - Note: core_glue.mjs and core_worker.mjs reach r2 site children as symlinks (make_site_r2.sh). Existing local
    r2 children now serve the new files while their run.log holds the old sha256. Re-pin before any R2-4d run.

## 3. Failure cases

| Case | Finding |
|---|---|
| 208 retry loop | DEDUCED: impossible. The retry is outside `attempt`, runs once, and a second 208 goes to the JS fallback. LOCAL-MEASURED: mutants `retry`, `asked0`, `memo` killed. |
| Cancel between attempts, trap, non-208 code | Covered by the existing T-W3 block; passes. |
| Index says 2, blob is 0 | Worker posts `layout: 0` and `stats.bake = {asked:2, got:0, code:208}`; `readBlob(buf, {layout:2})` refuses with `lay`. LOCAL-MEASURED both ways on 33 tiles. |
| Index says 0, tile would fit | Layout 0 is requested and built. The worker never upgrades. |
| Stale index fields | scan.py refuses a hint without the `objects.bake` block, a wrong `v`, `layout: 2` with `fits: false`. The reader rule (`v === 1`, else 0) is R2-4c-2 work. |
| Corrupt layout-2 blob | LOCAL-MEASURED fuzz (`fuzz.mjs`): 66,396 single-byte edits and truncations of the header and tables of a real L2 blob. Every refusal was `CoreError 601 badBlob`; no RangeError or TypeError. 6,887 edits were accepted, all in fields the validator cannot check without vertices: `chunkLimit`, material name bytes, `max_err_um` inside the budget, chunk `rad2x4`, interior draw boxes, draw `rad2x4`, a material id. Same exposure as layout 0; the blob comes from the site's own worker. |
| Stamp: second run, index already has `bake` (block or node) | Refused, `tiles` symlink left in place (test + mutant `stampref` killed). |
| Stamp: wrong shape (not an r2 child, no pinned build, wrong tables hash, report/index mismatch) | Refused before any change (DEDUCED). Missing keys raise KeyError, not ValueError: exit is still non-zero. |
| Stamp: partial write | Staged in a temp directory inside the child, then `unlink` + `rename`. A crash between the two leaves a child without `tiles`; a rerun refuses. Documented as "discard the child". The run.log line is written after the swap, so a failure there leaves a stamped child with a non-zero exit. Acceptable for a one-off tool. |

## 4. Tests and mutants (LOCAL-MEASURED, scratch copy `/tmp/claude-1000/r2-4c-1-review/mut`)

Fail-first: the implementer's red logs exist and show the right failures (invalid frame input, badBlob on a valid
baked blob, `opts`, missing `bake_entry`, scan not raising, KeyError `bake` in the real build, empty facade).

Controls on the scratch copy: driver 0, worker 0. Mutants (single substitution each):

| Mutant | Where | Result |
|---|---|---|
| bits (implementer's) | core_glue: f64 compare by number | killed (`dfrm`) |
| retry (implementer's) | core_worker: no retry | killed |
| memo (implementer's) | core_worker: expand twice | killed |
| lay | core_glue: ignore `expect.layout` | killed |
| dcls | core_glue: drop draw/frame class check | killed |
| gotpost | core_worker: post `layout: asked` | killed, but only when the wide object is passed as argv[4] (pytest path) |
| asked0 | core_worker: retry also when layout 0 was asked | killed |
| qguard | quant_check: restore the `meshes.length` guard | killed |
| levels | objects5: drop `BAKE_LEVELS` | killed |
| scanimpl | scan: allow `layout 2` with `fits false` | killed |
| stampref | stamp: drop the "already has bake" refusal | killed |
| gpuasked | core_worker: stats stride from `asked`, not `got` | **survived** |
| classes | core_glue: drop the "every frame has draws" check | **survived** |
| scanpolicy | scan: allow a node hint without the `objects.bake` block | **survived** |
| stamproot | stamp: drop the root comparison | **survived** |

11 of 15 killed. The 14 listed mutants are meaningful (the 3 I re-ran die for the stated reason). The 4 survivors
are checks that exist in the code and are correct, but have no test.

## 5. Privacy and public text

- No home address, no LAN host or address, no token in the diff, the new files, the notes or the handoffs
  (grep over added lines). handoffs/R2-4c-1-1.md names the local data path under the home directory; the user name
  is already the public git user. Nothing to remove.
- `compiler/real/regions/fellspoint_place3_ground13r.json` is untracked and not part of this slice. Do not stage it
  with this commit.

## 6. Residuals

Fix before R2-4c-2 builds on this (small):
- R1. Worker test gap on the retry path. Add `retry.layout === 0` and `retry.stats.gpu_bytes === m.stats.gpu_bytes`
  to the site block of r2_worker_test.mjs. Today a wrong stride after a 208 retry (`gpuasked`) passes, and the
  posted layout is checked only in the pytest-only wide path. reader.js S7 accepts tiles on exactly these two fields.
- R2. One source for the group cap. 24 now lives in `objects5.BAKE`, in the glue default, and the plan adds a
  reader constant `MAX_GROUPS`. R2-4c-2 must pass `index.objects.bake.max_groups` to `coreConfig.maxGroups` and to
  `readBlob(..., {maxGroups})`, or the index field is dead and a later cap change splits writer and reader.
- R3. Empty-class rule differs by gate (DEDUCED, not reproduced): geom_check.mjs skips an empty class;
  quant_check.mjs reports `empty class` for an empty GEO2 and now for an empty facade set, but still guards HGRD
  with `grid.length`. The builder (one gate per part) and the stamp tool (quant_check on the merged object) can
  then disagree on a tile with an empty GEO2 plus HGRD; the stamp is the conservative side. Put the rule in one
  place. No effect on Fells (33 of 33 fit on both paths).

Can wait:
- R4. Add tests for the three other survivors (`classes`, hint without block, stamp root mismatch).
- R5. `checkFrame` judges positions only: a NaN normal or uv gives `fits:true` (LOCAL-MEASURED). If the core
  refuses such input at layout 2 with a non-208 code, the tile takes the JS path (plan risk 5), not layout 0.
- R6. A non-baked blob with layout byte 1 or 3 now carries the tag `lay`; the plan said layout-0 refusals keep the
  empty tag. Nothing reads the tag today.
- R7. Layout 2 ignores `msg.half` (Rust chooses the uv format). Equal bytes to layout 0 hold only with
  `half: true`, which is the only case where the core runs today (WebGL2). R2-4c-2 should not request layout 2
  otherwise.
- R8. `test_worker_wide` builds with cargo inside pytest without `nice`, and its default target directory is a
  session scratch path (same pattern as test_r24b_frame.py).
- R9. Builder path for a tile that does not fit is covered only at gate level and by the truth table, not by a
  real build (Fells has no such tile). The stamp path is covered by `test_stamp_wide`.

## 7. Limits of this review

- Same model family as the plan author (Fable); the implementer was Codex. Agreement with the plan is not
  independent evidence.
- Timings (A7) were not re-measured. Sizes are inside the 1.5x line of A9 (core_glue about +137 changed lines
  against an estimate of 120).
- Browser, GPU and reader.js behaviour are outside this slice.
