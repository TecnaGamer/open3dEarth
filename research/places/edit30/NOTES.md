# EDIT-30: core in its own files, keyboard path, revert from the timeline, coach card, safe Reload, contrast

Role: UI implementer. Date 2026-12-13. Base HEAD eabc726 (after EDIT-29). Nothing committed, nothing staged by this task.
Labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS. Numbers are in `SCORES.md`.

## 1. Design note (written before the code)

Root invariants (unchanged from EDIT-24 unless marked NEW):
- I1 The op log is the only truth. The page writes through ONE path (`mutate()` in `app.js`, `H.mutate('/api/batch')` in the editor), always
  with `base_sha`, and believes a snapshot only after it passed its validator.
- I2 One gesture is one undo step and one timeline chip. NEW: one HOLD of an arrow key is one gesture, exactly as one drag is.
- I3 The pure logic exists once, in the core, and the page, the tests and any other host run the same files in the same order.
  NEW: the order is read from `index.html` by the test loader, so a script tag and a test cannot drift apart.
- I4 NEW: a read is all or nothing. Session, features and change log are installed together or not at all (review EDIT-23 finding 7).
- I5 NEW: a revert writes nothing by itself. It is a pending change; only the ordinary save writes, through the ordinary planner.
- I6 Privacy: no pre-flight hint. The keyboard walk steps only through features the server sent and that have a node in the scene, in an
  order built from class and key alone; nothing is skipped "visibly" and no text says why a feature is absent.
- I7 NEW: the browser stores one fact (`o3e.coach` = `done`), in one file (`app.js`). No change, key, place or server answer is stored.

Owners / readers / writers of what this task touched:
- Core files (owner: `static/core/*.js`; readers: `editor3d.js`, tests through `editor_bundle()`, the route table). `editor3d.js` holds no copy
  and throws at load when the core is missing.
- Pending set (owner: core session). New writers: `nudge()` (inside `beginGesture`/`endGesture`), `E.revert` (through `commit`).
- Page snapshot `S.session / S.feats / S.byId / S.ops / S.sha` (owner: `app.js`). Writers after this task: `load()` (from `readAll()` only),
  `reloadOps()` and `mutate()` (change log only, each behind `validOps`). `S.session` is assigned in exactly one place.
- Coach state (owner: core `session.coach`; the stored flag: `coachStore` in `app.js`; reader: the card in `editor3d.js`).

Failure cases considered: a refused / half / unknown / missing answer on any of the three reads (page unchanged, card shown); one good answer
next to a bad one (not installed); Reload while changes are pending (kept); Reload with a selection (re-bound by feature id); a save, an undo,
a pointer press, a tool change or a loss of focus while an arrow key is held (the hold ends first, as one step); Esc during a hold (restored
exactly, no step); a revert asked twice (refused with a message); a revert of an op whose feature is not in the window, of another author's op
or of an op without a feature key (not offered); a revert that shares a material part with another op of the same author (that op is written
back with its own metadata); storage refused by the browser (the card shows again; nothing else depends on it); a browser without `:has()`
(the white ring alone shows).

## 2. What was built

(1) Core split. `compiler/ops/ui/static/core/{derive,ops,frame,session,refusals}.js`. Each file attaches to the one namespace object
`globalThis.O3E_CORE`; `derive.js` loads first (the others need `C.derive` and `C.clone` and throw if it is missing). `editor3d.js` is the
facade and the view only. `compiler/ops/ui/server.py`: five entries added to `STATIC_ROUTES`, nothing else changed. `index.html`: five script
tags before `editor3d.js`. Test loaders: `compiler/tests/test_editor3d.py` gained `editor_scripts()` (script order read from `index.html`) and
`editor_bundle()`; test_editor3d, test_edit9, test_edit11, test_edit15 and test_ui_contract evaluate that bundle. `test_ui_contract.py` still
proves facade identity (`E.x === O3E_CORE.ns.x`) and now also that the facade holds no copy, that every file under `core/` is scanned for page
calls, and that the route table lists each file with the JavaScript type.

(2) Keyboard (design A5). The 3D view is one tab stop (`tabindex=0`, `role=application`, a label that names the keys). Inside it Tab and
Shift+Tab walk the features: buildings, then trees, then surfaces, by key with numbers compared as numbers (`derive.walkOrder`). The walk does
not wrap: past the last feature Tab moves on to the inspector. To leave earlier: Esc (deselect), Esc, Tab. A feature selected off screen is
brought into view by moving the orbit target only. Arrow keys nudge the selected item when the view or nothing has focus: up / down move a
building height to the next 0.1 m line, with Shift to the next whole metre (the drag's own grids; from 9.8 m Shift+Up gives 10.0 m, then
11.0 m); the four arrows move a tree 0.1 m (Shift 1 m) along the region axis nearest to the screen direction. Focus ring: the existing 2 px ring in text colour on every control; on the view a white ring with a dark
inner line, inside the view's box, so it reads on any scene. The switched-off tools are not tab stops.

(3) Revert. Choosing a saved or compiled chip offers "Revert" when the op is a feature op of this author. `E.revert(id)` asks the core for
the inverse (`ops.revertPatch`: every field the op set becomes what the rest of the log says for it, or `null` = taken back), puts it into the
pending set as one step and one chip ("way/101: height reverted"), and the preview shows the feature without that change. Undo takes the
revert back. Save sends the ordinary batch. "Take back last save" stays next to it for chips of the last save.

(4) Coach card. Three steps in the bottom-right corner of the view; each advances when the user does the thing (first change, first material,
first save). "Skip" is always there. After the last step or Skip the card is gone for good in that browser.

(5) Reload (finding 7). `readAll()` reads session, features and change log and returns them only if `validSession`, `validFeatures` and
`validOps` all pass. `load()` commits page state only then; otherwise it writes the raw answer into the `?` sheet's error box, shows the card
"The page could not read the session" and changes nothing else. After a good Reload the selection is re-bound to the new feature object and
the editor re-derives its saved state (it did not before: the 3D view kept the old log after a manual Reload).

(6) Contrast. Every token pair in use was computed for both themes (table in `SCORES.md`, test `TestContrast`). Three things failed and were
fixed: `--muted` on a hovered control (dark 4.08, light 4.22; now 4.81 and 4.77), the translucent key letter on the rail buttons (4.05 on a
light control, 3.89 hovered; the opacity is removed), and the boundary of form fields (`--line` at 1.2 to 1.5 against the panels; new token
`--edge` at 3.2 to 4.0, used for text, number, select and colour fields only).

## 3. Deviations and choices (each reversible)

- Revert is NOT an appended inverse op. The op schema refuses two ops that set the same field of one feature (`OPS_CONFLICT`,
  `compiler/ops/schema.py` conflict pass) and has no op that unsets a field, so "as it was without that op" cannot be appended. The revert is
  a pending inverse change; its save is the existing planner's supersede in ONE `/api/batch` (the reverted op leaves the layer file in the
  same atomic write, with `base_sha`). No `/api/remove` call, no write before Save, no other op touched except own ops that share a material
  part (written back unchanged in content, with their own intent / why). The layer file is a set of ops, not a history; the page's history
  is the timeline, which shows the saved chip and the pending revert side by side until the save. If an append-only log is wanted, it needs a
  schema change (an "unset" op or last-writer-wins), which is compiler work and outside this task.
- Revert covers `building.set`, `material.set`, `tree.set`, `tree.move`, `tree.delete` of the session's author. Review marks, new trees
  (`tree.add`), sculpt strokes and other authors' ops show "cannot be reverted from here yet" and point to the raw change log.
- Coach step 2 of the design is "shape the ground". Sculpt is switched off, so step 2 teaches paint. The card names no switched-off tool.
- Tab walks ALL editable features (buildings, trees, surfaces), not buildings only as the design sentence says: the brief asks for
  "selectable nodes". On a large window that is a long walk; Esc Esc Tab leaves at any point.
- One hold of an arrow key is one change; separate presses are separate changes (three presses = three chips).
- The contract test now allows `localStorage` in `app.js` only, with exactly one `getItem` and one `setItem` on the constant key.
- `READ_REFUSED` is one card for every failed read, whatever the code, so the view cannot tell one refusal from another.

## 4. Caveats (do not drop)

- Buttons have no 3:1 boundary of their own (control fill against panel is 1.16 to 1.23); they are identified by their label or icon, which
  passes. Only form fields got the `--edge` boundary. Disabled controls (opacity 0.45) are below 4.5:1 and are exempt as inactive.
- The contrast numbers are computed from token values. Rendered pixels (font smoothing, the scene behind the translucent status strip) were
  not sampled. No person tested the layout or the keyboard path; no screen reader was run.
- "Take back last save" directly after a saved revert (which would put the reverted op back) uses the existing path and was not driven.
- A Reload that finds a DIFFERENT release than the one whose scene is on screen would install the new session next to the old scene. The
  local server fixes its release at start, so this needs a restart, and a restart changes the token, which makes the read fail safely.
- `E.save` still ignores a failed re-read of the change log after an applied save (older behaviour, not in this task's list).
- The tree nudge was exercised in node (`ops.nudgeAt`) and by reading the code, not in the browser driver (the driver nudges buildings).
- In the Final view the selected feature has no highlight (as before); the keyboard walk shows the handle and the header there.
- The browser driver reports requests to `chrome-extension://...` made by the system browser's own component script; they are filtered
  from the "foreign request" list as not coming from the page.

- (7) The Fells public-window run was NOT possible: the current server refuses both the existing window release and a fresh compile of it at
  start (details in `SCORES.md`). Everything in the browser was measured on the toy region only (a handful of buildings and trees). Behaviour on
  about 700 features (length of the Tab walk, timeline with many chips, cost of the per-feature scene index) is not measured.

## 5. Evidence

See `SCORES.md`. Driver: `compiler/tests/browser/edit30_drive.mjs` (`node edit30_drive.mjs "<printed url>" <out dir>`; the toy server:
`$PY -B research/places/edit19/serve_toy.py <scratch dir outside the repo>`). Screenshots and log: `research/places/edit30/shots/`
(toy region): `0_start_coach_dark`, `1_keyboard_focus_view`, `2_tab_walk_selected`, `3_arrow_nudge_coach_step2`, `4_paint_coach_step3`,
`5_saved_final_coach_gone`, `6_timeline_chip_revert_offered`, `6b_revert_pending`, `7_revert_saved_final`, `8_reload_refused_card`,
`8b_reload_ok_sheet`, `9_light_keyboard_focus`, `9b_light_chip_revert`, `9c_light_read_refused_card`, `10_light_start_coach`.
Fail-first record of the old Reload: `failfirst_reload_head.json`.
