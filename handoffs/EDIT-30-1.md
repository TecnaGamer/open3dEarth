# EDIT-30 checkpoint 1 (about 20 tool calls)

Role: UI implementer. Base HEAD eabc726. Nothing committed, nothing staged.

## Done so far (code written; full suite run in progress)
- (1) Core split: `compiler/ops/ui/static/core/{derive,ops,frame,session,refusals}.js` (each attaches to `globalThis.O3E_CORE`, load order
  derive first). `editor3d.js` is facade + view only and throws without the core. `server.py`: five `STATIC_ROUTES` entries, nothing else.
  `index.html`: five script tags before `editor3d.js`. Test loaders: `compiler/tests/test_editor3d.py` `editor_scripts()` / `editor_bundle()`
  read the script order from `index.html`; used by test_editor3d, test_edit9, test_edit11, test_edit15, test_ui_contract.
- (2) Keyboard: canvas is one tab stop; Tab / Shift+Tab walk features (`derive.walkOrder/walkNext`, no wrap, Esc Esc Tab leaves);
  arrows nudge (building height, tree position), Shift = 1 m; one key hold = one gesture; two-tone focus ring on the view.
- (3) Revert: `ops.canRevert/revertPatch/applyPatch`, `E.revert(id)`, button `#ed-pop-revert` on saved chips; pending until saved.
- (4) Coach card: `session.coach`, `#ed-coach`, `localStorage` key `o3e.coach` in `app.js` only.
- (5) Finding 7: `validSession`, `validFeatures`, `readAll()` in `app.js`; `load()` commits only when all three are valid.

## Evidence
- test_ui_contract: 19 passed (LOCAL-MEASURED) after the split.

## Assumptions
- An appended inverse op is impossible in the op schema (two ops on one field = OPS_CONFLICT, no unset op), so the revert is a pending
  patch saved through the existing planner (supersede in ONE batch). Only this author's feature ops are revertible.
- Coach step 2 of the design (sculpt) is replaced by paint, because sculpt is switched off.

## Remaining
- New tests `compiler/tests/test_edit30.py` (node: revert invariant, walk, nudge, coach, readAll; browser harness: reload after refusal).
- Contrast computation and token fixes (6). Headless driver + screenshots on toy and Fells window (7).
- Docs `research/places/edit30/{NOTES,SCORES}.md`, `handoffs/EDIT-30-final.md`.

## Continuation
Scratch copy of the pre-task `editor3d.js`: session scratchpad `editor3d.head.js` (also `git show HEAD:compiler/ops/ui/static/editor3d.js`).
Tests: `TMPDIR=/tmp nice $PY -m pytest -p no:cacheprovider compiler/tests/test_ui_contract.py ...`.
