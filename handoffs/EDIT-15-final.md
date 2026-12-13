# EDIT-15 final handoff (implementer; nothing committed)

Status per finding and evidence: research/places/edit15/FINDINGS.md; scores: SCORES.md. Test file: compiler/tests/test_edit15.py.

## What changed
- Privacy: `ops/ui/privacy.py` (shared gate: `check_release`, `check_glb`, `check_ops`, `scrub_check`, safe codes); `ops/ui/server.py`
  (startup gates, `session_gate`, base_sha on every mutation, strict input checks, 503 on `OPS_WRITE_UNCERTAIN`, job-pinned compiled GLB);
  `ops/ui/compile_job.py` (isolated per-job dir on a hard-link clone of the store, post-compile gate, live CURRENT never advanced);
  `ops/safeio.py` (`mkdir_excl`, `clone_tree_links`, `CommittedWriteError`); `ops/api.py` (locked fd read/write, `_load_valid`);
  `ops/schema.py` (`OPS_WRITE_UNCERTAIN`); `ops/bind.py` (`tree_conflicts` keeps every earlier op).
- Compiler: `real/buildings_detail.py` (legacy hip rule only with `ext`; ops mode never remeshes untargeted block members),
  `ops/merge.py` (`roof_edit_keys` from the plan), `real/products_real.py` + `real/pipeline_real.py` (surface attrs in the visual key,
  PAINT_VERSION @3, `ROOF_UP_NY`).
- Client: `ops/ui/static/editor3d.js`, `app.js` (save serialised, exact-postimage undo, field-level supersede with own metadata, explicit null
  removal, job/sha-pinned check/compile/GLB, displayed-root picking, NaN rejection, roof controls from selection, UNCERTAIN reconcile).
- Old tests adapted to the stricter contract: base_sha required (test_ui1 `Base.req`), `?job=` on compiled-glb, planSave expectations (edit9, edit11).

## Residuals
- Release CRS cannot be verified from the manifest (name, bbox, source ids, digests are).
- 16: roles are not carried from the mesher; the painter splits by `ROOF_UP_NY`.
- Async browser flows (10, 11, 13, 14, 20) have no fail-first JS harness; covered by one headless drive only.
- The release hash of any region moves with the code digest (manifest.json only; product files byte-identical, flags off).
- Helper scripts: research/places/edit15/serve_toy.py, drive.mjs, mk_legacy_roof_fixture.py. Scratch under /home/tecnagamer/open3dearth-data/build/tmp/e15drive (outside the repo).
- Final suites: 261 passed, 151 subtests, 0 failed.
