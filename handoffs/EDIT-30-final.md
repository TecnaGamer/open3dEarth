# EDIT-30 final handoff: core files, keyboard path, revert, coach card, safe Reload, contrast

Role: UI implementer. Date 2026-12-13. Base HEAD eabc726. Nothing committed, nothing staged by this task.
Detail: `research/places/edit30/NOTES.md`. Numbers: `research/places/edit30/SCORES.md`. Checkpoints: `handoffs/EDIT-30-1.md`, `-2.md`.

## Done
1. Core split: `compiler/ops/ui/static/core/{derive,ops,frame,session,refusals}.js`; `editor3d.js` is facade + view and throws without the
   core; `server.py` got five `STATIC_ROUTES` entries and no other change; five script tags in `index.html`; test loaders read the script
   order from `index.html` (`compiler/tests/test_editor3d.py` `editor_scripts()` / `editor_bundle()`), used by test_editor3d, test_edit9,
   test_edit11, test_edit15, test_ui_contract. Facade identity and "no copy in the facade" are asserted.
2. Keyboard: the view is one tab stop; Tab / Shift+Tab walk the features (no wrap; Esc Esc Tab leaves); arrow keys nudge (building height,
   tree position), Shift = large step; one key hold = one undo step; two-tone focus ring on the view.
3. Revert of any saved change of this author from its timeline chip: a pending inverse change, written only by the next ordinary save.
4. Coach card, three steps, Skip; `localStorage` key `o3e.coach` in `app.js` only.
5. Finding 7: `readAll()` + `validSession` / `validFeatures` / `validOps`; `load()` installs all three snapshots or none. Browser test.
6. Contrast computed for both themes; `--muted` moved, `--edge` added, translucent key letter fixed. `TestContrast` recomputes.

## Evidence (LOCAL-MEASURED)
- Final run: 259 passed, 0 failed (the listed suites, 236, + `compiler/tests/test_edit30.py`, 23, of which 4 are one headless Chromium run).
- Toy region, real key and pointer events: `research/places/edit30/shots/` (15 screenshots, `log.json`).
- Fail-first: old Reload changed the page in 6 of 7 cases (`research/places/edit30/failfirst_reload_head.json`); new: 0 of 7.

## Not done (state plainly)
- (7) Fells public-window run: not feasible. The server refuses the existing window release ("built from other inputs than this window
  pins") and a fresh scratch compile of the window ("the visual product has an unexpected z_rule", `compiler/ops/ui/privacy.py`). Both sides
  are outside this task's write scope. All browser evidence is from the toy region.
- Revert is not an appended inverse op: the schema refuses two ops on one field and has no unset op. The saved revert supersedes the op in
  the one `/api/batch` write (no `/api/remove`, nothing written before Save). Needs a coordinator decision whether that meets "never history
  rewriting"; an append-only form needs a schema change.
- Revert does not cover review marks, new trees, sculpt strokes or other authors' ops.
- Coach step 2 teaches paint instead of sculpt. Sculpt / Zone / Rules stay switched-off placeholders, unchanged.
- No `port/server_port.js`, `view3d/`, `ui/` split, no `core/keys.js` (keys are still code, not a table); no preview-target menu, no
  leave-page warning, no plan-as-camera mode.
- Buttons have no 3:1 boundary of their own (only form fields got one). No person and no screen reader tested anything.
- Tree nudge by arrow keys and "Take back last save" right after a saved revert were not driven in the browser.

## Assumptions
- Allowing `localStorage` for one constant key in `app.js` is what "remembered in localStorage only" asks for; the contract test now pins it.
- Walking all editable features with Tab (not buildings only) is acceptable; on a large window it is a long walk.
- One card (`READ_REFUSED`) for every failed read, whatever the server's code, is the right amount of detail.

## Open questions for the coordinator / reviewer
1. Is the supersede-on-save form of Revert acceptable, or should Revert wait for an "unset" op in the schema?
2. Who owns the z_rule mismatch that blocks the Fells window in the editor (compile output or the editor's startup gate)?
3. Should Shift+arrow be "next whole metre" (built) or "exactly +1 m"?

## Failed attempts / defects found
- My first Shift step added 1 m and then snapped (9.8 -> 11.0 m). Changed to "next grid line" (9.8 -> 10.0 -> 11.0) in the core and the test.
- A key readout in the status line stayed after another action; cleared on select, commit, undo and redo.
- After a manual Reload the 3D editor kept the old change log (older defect); `load()` now re-derives it.
- One of my test runs was stopped by me mid-run; I stopped its own driver and browser processes by their profile directory.

## Continuation
Toy server: `$PY -B research/places/edit19/serve_toy.py <scratch dir outside the repo>`; driver:
`node compiler/tests/browser/edit30_drive.mjs "<printed url>" <out dir>`. Tests:
`TMPDIR=/tmp nice $PY -m pytest -p no:cacheprovider compiler/tests/test_edit30.py compiler/tests/test_ui_contract.py`.
