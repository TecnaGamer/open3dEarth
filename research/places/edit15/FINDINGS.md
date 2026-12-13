# EDIT-15 findings: reproduction and repair of the EDIT-13 Codex review (20 findings, all DEDUCED by Codex)

Labels: LOCAL-MEASURED = a test or run on this machine in this task. "Fail-first" = the test was run against `git archive HEAD` (or the old
file) and failed there, then passed after the repair. Tests: `compiler/tests/test_edit15.py` (23 tests) plus edits to test_ui1/edit9/10/11/12.

| # | Status | Evidence (LOCAL-MEASURED) | Repair |
|---|--------|---------------------------|--------|
| 1 | REPRODUCED | f1 x4: GLB node names/extras and a release whose region/bbox/source ids differ from the supplied region passed the old gate | `privacy.check_glb` (every GLB node, keys, accessors) + `check_release` (name, bbox, source ids, digests, features, GLB, arrow) at startup; roof-preview goes through the same gate |
| 2 | REPRODUCED | f2: a compile into the live `--out` advanced CURRENT before the parent check | job runs on a hard-link clone of the store in a per-job dir; live CURRENT never advanced; post-compile gate on the job output |
| 3 | REPRODUCED | f3 x2: planted symlink at `_ui_compile` was followed | per-job dir created exclusively (`safeio.mkdir_excl`, verified directory descriptor), `clone_tree_links`, no predictable name |
| 4 | REPRODUCED | f4 x4: existing layer, `/api/ops`, `/api/diff`, `/api/check`, compile error text exposed denied key or child stderr | `check_ops` at start and on every read/append; `scrub_check`; static safe codes (`SAFE_MSG`, `SAFE_COMPILE_CODES`); compile errors are fixed text |
| 5 | REPRODUCED | f5: wgs84_e7 layer skipped the mm guard | sessions are restricted to `region_mm` layers (refused otherwise) and bounds-checked against the region |
| 6 | REPRODUCED | `TestBind`: 3 ops to one tree, last silently won | `bind.tree_conflicts` keeps every earlier op per key |
| 7 | REPRODUCED | `test_f7`: fails on HEAD (second compile served the first GLB) | `PAINT_KEY_ATTRS` (adds material_surface, tint_surface_srgb) in the visual action key; `PAINT_VERSION` @3 |
| 8 | REPRODUCED | 24-roof byte fixture differs from HEAD on `roof_shapes`-absent hips (Lu-Lv<0.5) | 0.5 m hip-ridge rule only when `ext` (flag on); `fixtures_edit15_legacy_roofs.json` was produced from commit 771a903 and now compares byte-equal (`test_f8`) |
| 9 | REPRODUCED | `test_f9` (2 tests) fail on HEAD: `OPS_NEIGHBOUR_CHANGED` for an untargeted block member; source `o3e:roof_edit` tag trusted | edited set comes from the merge PLAN (`scene.roof_edit_keys`); in ops mode untargeted buildings are not candidates (never remeshed); source tag ignored |
| 10 | FIXED, not fail-first (browser behaviour; checked in the headless drive, see below) | | `P.saving` serialises saves; edits and drags are refused while a save is in flight; pending cleared only on OK |
| 11 | FIXED, same caveat | | save stores the exact postimage of its added ops; undo refuses (and drops the stack) unless every one still matches |
| 12 | REPRODUCED (node test fails on HEAD js) | `test_f15_supersede...` | `planSave` supersedes only ops whose fields overlap the pending fields; kept fields are re-emitted with their own intent/confidence/why; non-overlapping ops untouched |
| 13 | FIXED, same caveat | server side tested (`test_edit10`: `?job=` required, wrong id 404, header sha) | client sends `base_sha` on check/compile, follows the job id, fetches `?job=<id>`, requires `X-O3E-Layer-Sha` == the checked sha |
| 14 | FIXED, same caveat | | app.js picking filters on the displayed root (`E.isVisible`) |
| 15 | REPRODUCED (node test fails on HEAD js) | `test_f15_explicit_removal...` | pending `null` = explicit removal; `mergeEntry`, `stripEntry`, `opsFromEntry` honour it |
| 16 | NOT-REPRODUCED for legal roofs | roofs built through `building.set` are capped at 60 deg (n_y >= 0.5) and a 76 deg tag roof classified as roof on HEAD too (`test_f16` passes on HEAD) | hardened anyway: split by `ROOF_UP_NY = 0.1` (walls are 0, steepest plane >= 0.17), mirrored in editor3d.js. This moves painted GLBs only with `paint_materials` on. Carrying roles from the mesher was NOT done (residual) |
| 17 | REPRODUCED | f17 x2: non-dict/str ids gave 500; header silently repaired | `_load_valid`, type checks before grouping, append refuses an invalid existing document |
| 18 | REPRODUCED | f18 x2: post-replace fsync failure reported as plain failure | `CommittedWriteError` / `OPS_WRITE_UNCERTAIN` (HTTP 503); lock and I/O anchored on the directory descriptor; client re-reads and reconciles by sha |
| 19 | REPRODUCED | f19: append/batch/remove/check/compile without base_sha accepted | `need_sha` on every mutation |
| 20 | FIXED, same caveat | node run: NaN ignored without a pending change | `setRoofField` rejects non-finite numbers; roof controls recomputed from the selected feature |

## Identity and residuals
- Flags off: Fells pier1 and rotterdam_slice1 compiled with this tree and with `git archive HEAD`: every product file byte-identical
  (collision, features, ledger, ownership, provenance, visual.glb, and assets/materials/instances for pier1). Only `manifest.json` differs
  (the code digest covers the changed source files, as expected; therefore the release hash moves).
- CRS of the release is not verifiable from the manifest alone (only region name, bbox, source ids and digests are checked).
- 16: role-carrying from the mesher not implemented.
- 10, 11, 13, 14, 20: no fail-first JS harness exists for async browser flows; they were exercised once in headless Chromium.
