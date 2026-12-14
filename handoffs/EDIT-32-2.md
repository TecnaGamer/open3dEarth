# EDIT-32 checkpoint 2 (PAUSE received; no heavy process of mine was running, nothing killed)

Done (edited, syntax-checked only, NOT yet tested):
- compiler/ops/ui/server.py: STATIC_ROUTES + /core/terrain.js; GET /api/terrain (grid, affine fit, no-sculpt polygons clipped to the window, clipped coverage box, limits);
  REQ_KEYS |= sculpt.FIELDS; build_op closed-world for terrain.sculpt (SCULPT_REQ, region opt-in -> OPS_TERRAIN_NOT_ENABLED, sculpt.check_op); session.sculpt {enabled, why}.
- compiler/ops/ui/privacy.py: SAFE_MSG + OPS_TERRAIN_REFUSED, OPS_TERRAIN_NEIGHBOUR_CHANGED (static text).
- compiler/ops/ui/compile_job.py: job.code (vetted) on failure, job.verification (ACCEPT + 3 counters) on success.
- compiler/cli.py `_region_cmd`: OpsError -> one JSON line with `code`, exit 2 (was a traceback).

Remaining: static/core/terrain.js (evaluator port), ops.js planSave + session.js chips for strokes, refusals.js cards, editor3d.js sculpt view + Terrain pane,
index.html script tag + pane, app.css, compiler/tests/test_edit32.py, browser drive (toy, then Fells), docs research/places/edit32/DESIGN_NOTES.md, handoffs/EDIT-32-final.md.

Waiting for the coordinator's 'clear' before any pytest / compile. Commands to run then (each: TMPDIR=/tmp nice -n 19, single process):
  /home/tecnagamer/open3dearth-data/envs/py/bin/python -m pytest -p no:cacheprovider -q compiler/tests/test_edit32.py
  ... then the groups: test_ui1 test_ui_contract | test_edit15 test_edit19 test_edit21 | test_edit25 test_edit27 test_edit29 test_edit31 | test_ops test_terrain1 test_terrain3
