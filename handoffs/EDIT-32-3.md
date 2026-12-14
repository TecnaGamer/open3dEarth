# EDIT-32 checkpoint 3 (still under PAUSE: no pytest, no compile run so far)

Done since checkpoint 2: static/core/terrain.js (evaluator port), ops.js/session.js/refusals.js/index.html/app.css edits, editor3d.js sculpt view + Terrain pane,
compiler/tests/test_edit32.py (written, NOT yet run), test_ui_contract CORE_FILES + terrain.js, research/places/edit32/DESIGN_NOTES.md.
Browser (Chrome, real pointer) on the Fells window release open3dearth-data/edit31fells/out served with a region copy that has terrain_sculpt 'ops'
(open3dearth-data/edit32/fells_sculpt.region.json; my server pid in open3dearth-data/edit32/serve.pid, port 41932; restart: open3dearth-data/edit32/serve.sh <region>):
brush ring, drag = 1 pending stroke + 1 chip + layer "Hand sculpting (1 stroke)", undo/redo, red ring + "cannot sculpt here", stroke into refused ground refused whole with card,
region without the flag: tool off with the one-line reason. Shots in research/places/edit32/shots/.

Remaining (need 'clear'): run test_edit32 and fix; Save -> compile -> verified line and the bump refusal card in the browser (each save compiles the Fells window);
toy region drive; fail-first on git archive of HEAD; the regression groups; handoffs/EDIT-32-final.md.
