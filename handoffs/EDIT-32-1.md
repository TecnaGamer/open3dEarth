# EDIT-32 checkpoint 1 (reading done, nothing edited yet)

Done: read AGENTS.md, edit22 UI_DESIGN + MIGRATION, compiler/ops/sculpt.py, api.py, ui/{server,compile_job,privacy}.py, static/*, merge.apply_terrain, pipeline_real._sculpt_gate.

Findings (LOCAL-MEASURED by reading HEAD d93c1d7):
- `api._editor_channel` blocks only zone.set / rule.set (S.V3_OPS). terrain.sculpt is a V2 op: the ONLY thing that keeps it out of the editor is server.REQ_KEYS. No api.py change is needed; a test pins both facts.
- No `VERIFY_*` code exists in the compiler. A verifier refusal reaches the caller as OpsError `OPS_TERRAIN_NEIGHBOUR_CHANGED` (violation codes such as UNCOVERED_CHANGE are in its problem list).
- `compile-region` does not catch OpsError: the child dies with a traceback, so the editor only ever sees "compile failed (exit 1)". Needs a JSON error line in compiler/cli.py `_region_cmd` and a vetted `code` on the job.
- privacy.safe_problems maps every code outside SAFE_COMPILE_CODES to OPS_BAD_VALUE: the terrain codes must be added (static text) or /api/check shows the wrong card.
- A layer with strokes may hold only strokes, notes and review marks (schema.experimental_exclusive, code OPS_TERRAIN_REFUSED at plan time). The editor has ONE layer, so strokes and building/material/tree edits cannot be mixed: the editor must say so before the gesture.
- The op log is evaluated in ascending op id order: the client must give strokes ids that sort in stroke order (server default ids are random).
- frame.fitFrame gives rotation/scale only; the brush needs absolute region mm <-> world, so the server sends an affine fit (new read-only GET /api/terrain).
- tests load only `core/*.js` + editor3d.js (test_editor3d.editor_scripts asserts it): view code stays in editor3d.js, maths in a new core file.

Plan: core/terrain.js (integer evaluator port, check, windows, preflight, stroke builder, availability), server (/api/terrain, REQ_KEYS + sculpt validation, session.sculpt, job code + verification counts), cli JSON error, refusals table, editor3d.js sculpt view + Terrain pane, tests test_edit32.py, browser drive on toy then Fells.

Continuation: start with compiler/ops/ui/static/core/terrain.js.
