# EDIT-24: editor layout shell, DOM-free core, auto-compile (implementation notes)

Role: UI implementer. Date 2026-12-13. Base HEAD 73b2a07. Nothing committed, nothing staged by this task.
Labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS.
Inputs: AGENTS.md; owner item 33b; research/places/edit22/{UI_DESIGN,MIGRATION,OWNER_QUESTIONS}.md, mockup, shots; handoffs/EDIT-22-final.md;
compiler/ops/ui/static/*; the editor suites (test_ui1, test_editor3d, test_edit9..12, 15, 19, 21).

Files changed (only these): `compiler/ops/ui/static/{editor3d.js,app.js,index.html,app.css}`, new `compiler/tests/test_ui_contract.py`,
`research/places/edit24/*`, `handoffs/EDIT-24-{1,final}.md`. No file under `compiler/real` or `compiler/ops/**/*.py` was edited.

## 1. Design note (written before the code)

Root invariants (not symptoms):
- I1 ONE source for every pure helper. Tests and drivers reach helpers through `window.O3E_EDITOR`; the core owns them; the facade re-exports
  the same function objects (checked by identity, not by behaviour).
- I2 ONE owner of pending state. `pending / undo / redo / saves / saving` live in the core session; `E.state` exposes them as live accessors.
  The view never pushes to the undo stack itself. One gesture = one step; a save freezes every mutation.
- I3 The view cannot write the badge. Kind and text come from `core.session.truth()` / `truthText()`; "Final" needs: not Before, nothing pending,
  compiled geometry loaded, compiled hash == log hash (the same inputs as the existing `showCompiled()`).
- I4 ONE write path (unchanged): `H.mutate('/api/batch')` in the editor, `mutate()` in app.js, base_sha on every write, `validOps` before any
  snapshot is believed.
- I5 ONE compile job at a time, at most one waiting request, the newest save replaces the waiting one (core queue). The server already
  refuses a second running job (OPS_STALE), so the queue is a courtesy, not the guard.
- I6 Refusal text is chosen by CODE from a client table. The view gets `{title, body, action, code}` only; it has no field, class or code
  constant by which it could treat the generic refusal differently (design A4).
- I7 A static file that exists is served AND scanned. (This is the S0 reason: the old suites name four files.)

Owners / readers / writers: session state (owner core session; writers `commit`, gesture begin/end/cancel, `undoStep/redoStep`, `endSave`;
readers panel, timeline, save planner, drivers through `E.state`). Op log (owner server; the page only through mutate). Compiled root
(owner `compileOnce`; reader `showCompiled`/`applyView`). Truth badge (owner core; reader DOM).

Failure cases considered: save during a drag (refused: `E.save` returns while `P.drag`); edit during a save (refused by the session);
save during a compile (allowed: the job compiled an older hash, `showCompiled()` stays false, the queue runs once more);
three saves during one compile (one further job, not two: LOCAL-MEASURED below); compile of a hash that is already compiled (skipped);
stale base on save (refused whole, pending kept, card with "Read the change log again"); uncertain write (existing reconciliation path,
unchanged); cancelled drag followed by the browser's click (was selecting whatever lay under the pointer: fixed, see 4); first edit after
Final (the compiled root stayed on screen: fixed, see 4).

## 2. What was built

S0 contract test first. `compiler/tests/test_ui_contract.py` (18 tests). On the untouched HEAD files: 13 failed / 5 passed (fail-first record,
handoffs/EDIT-24-1.md). It checks: every file under `static/` is in the server's route table and every `src/href` is routed; engine-name scan
over every static file (not four names); no storage API in any script; the number of `fetch(` calls per file; the 57 facade members of
HEAD; the HEAD DOM ids (index.html and editor-built); the shell ids; one write path; and the core / session / refusal behaviour below.

S1 core split. Constraint found (LOCAL-MEASURED, compiler/ops/ui/server.py line 24): static files are served from a fixed table of four
names, so a new `static/core/*.js` cannot reach the browser without a server edit, and the brief allows server edits for auto-compile only.
Decision: the core is ONE self-contained block at the top of `editor3d.js`, between `/*O3E-CORE-BEGIN*/` and `/*O3E-CORE-END*/`, exported as
`globalThis.O3E_CORE` with namespaces `ops`, `derive`, `frame`, `session`, `refusals`. The test extracts exactly that block and runs it under
node with no `window`, no `document`, no three.js, and scans it for page calls (`document.`, `window.`, `THREE`, `fetch(`, storage, `$(`).
The old suites still evaluate `editor3d.js` as one text and still cover the helpers, so no test loader had to change.
To finish the file split later (mechanical): cut the block to `static/core/core.js`, add one line to `STATIC_ROUTES`, one `<script>` tag
before `editor3d.js`, and prepend the file in the four node loaders; `test_every_static_file_is_served...` fails until the route exists.
Not done from MIGRATION section 3: `port/server_port.js` (the two fetch sites stay where they were), `view3d/` and `ui/` as separate units.

S2 session state machine. `core.session.create()`: `commit`, `beginGesture/endGesture/cancelGesture`, `undoStep/redoStep`, `beginSave/endSave`;
pure `truth`, `truthText`, `notCompiled`, `timeline`, `queue`; `core.derive.counts`. `editor3d.js` now goes through these (the old direct
`P.undo.push` / `P.snapshot` code is gone). Node tests: one gesture one step, click without movement and cancelled drag leave no step,
save freezes pending, truth over all 192 input combinations, counts with a stale compile, queue interleavings, timeline chips.

S3 refusal table and card. `core.refusals.TABLE` (18 codes) and `model(code)`. `OPS_NOT_ENABLED` (the code the server uses with its generic
sentence) and `UI_REFUSED` return exactly "This feature or location cannot be edited here", no body, no action. Unknown codes return
"That change was refused" + "Copy details". The card (`#ed-card`, `role="alert"`, bottom-centre of the view) is the same element with the
same (empty) class for every code. `showError()` in app.js still fills `#error` verbatim (now in the `?` sheet) and additionally shows the
card by code. No server sentence is printed in a card. No pre-flight hint of any kind exists in this step.

Shell (the visible part of the brief; MIGRATION S4/S5 scope, done here because the brief asks for it):
- Grid: top bar 40 px, tool rail 48 px, view, inspector 328 px, bottom bar 48 px. 3D is the default view; the plan canvas is the second view
  (`3D | Plan` in the top bar) and keeps review box and add tree as its tool strip.
- Rail, five tools: Select and shape (V), Sculpt (B, switched off: not built), Zone (Z, switched off: not built), Paint (M),
  Place (P: opens the plan view in "Add tree", today's only way to add a tree). Height and Move tree fold into Select: the height cone shows
  whenever a building is selected, a selected tree drags on the ground. `E.setTool('height'|'tree')`, keys H and T and the hidden buttons
  `#tool-height`, `#tool-tree` remain as aliases.
- Inspector tabs Inspect | Terrain | Rules | Look. Inspect is contextual (rows, Shape for a building, Size for a tree, the palette while
  painting, one sentence otherwise) with the old attribute forms under "Details". Terrain and Rules hold one sentence each (not built).
- Bottom bar: Undo, Redo | timeline | compile job line with progress + message | counters `pending / saved / compiled` + compiled hash |
  "Take back last save" (the old Undo last save) | "Save changes" (the one primary button). "Compile" appears only after a failed job or
  when saved changes exist that no job of this page covers (for example a log saved in an earlier session).
- Truth badge top-left of the view; number tag at the pointer while dragging; status line and plan hint bottom-left of the view.
- `?` sheet: shortcuts, the state words, About this session (the old header text), Notes, Session (check, diff, reload, raw result,
  raw change log with remove, recent messages, last error verbatim).
- Tokens from UI_DESIGN section 12, `data-theme="dark"` default, "Light"/"Dark" button and `?theme=light`. The theme is kept in no storage
  (the page still uses no storage API at all). Hover and selection highlights and the handle are white with dark edges / halo.

Auto-compile. `E.save` calls `E.compile()` after an applied save. `E.compile` asks the core queue; if a job runs, the request becomes the
waiting one (replacing an older waiting one); `pump()` runs jobs until the queue is empty; each job compiles the log hash current at its
start and is skipped if that hash is already compiled. No server change was needed. Saves are now allowed while a compile runs (the old
`P.job` guard in `E.save` is gone; `P.saving` still guards one save at a time).
Pause switch: not built. The owner chose Q2 option 1 (one button), not option 3 (with a pause switch), and MIGRATION lists no pause step.

## 3. Deviations from UI_DESIGN / MIGRATION (each is a choice, reversible)

- Core as a block in `editor3d.js`, not `static/core/*.js` (section 2, S1). Needs one server line to finish; I did not take it.
- A fourth badge text: "Compiled world <hash> as loaded. No changes yet" when the log is empty and nothing is pending. UI_DESIGN lists three
  texts; with an empty log "Approximate preview. 0 changes" would be false and "Final" would claim a compile this page never saw.
- Counters count FEATURES (as the live editor did), the timeline counts CHANGES. A feature with one compiled and one pending change counts
  as 1 pending. Saved ops without a feature key (review mark, new tree) appear as chips and in the badge number, not in the counters.
- "Revert" of an arbitrary saved change as a new pending change (UI_DESIGN 6) is not built. A chip of the last save offers
  "Take back last save" (the existing exact-postimage path); older chips point to the raw log in the `?` sheet. A pending chip offers
  "Drop the pending change of this feature" (the existing `clearOne`), not removal of one gesture out of the middle of the stack.
- Status line is in the view (bottom-left), not in the bottom bar (MIGRATION table) : UI_DESIGN section 2 puts the cursor readout there.
- Sculpt and Zone are shown switched off, and Terrain / Rules tabs exist with one sentence. MIGRATION says the UI never shows a tool whose
  op does not exist; the owner approved a five-tool rail. I kept the approved rail and marked the two "not built yet".
- Not built: coach card, preview-target menu, dashed amber outline on touched features, compile flash, plan as a camera mode,
  keyboard walk over features (Tab), arrow-key nudge of the handle, leave-page warning for pending changes, "+ N earlier" was built (60 chips).

## 4. Defects found and fixed while driving the real page

- First edit after Final left the COMPILED root on screen: `commit()` re-rendered the preview but never switched the displayed root
  (LOCAL-MEASURED: screenshot showed unpainted walls with a pending material). This predates EDIT-24 (old `commit` had the same body) but
  the new flow reaches Final on every save. Fix: `commit` calls `touchAll`, and `touchAll` applies the view first. Driver evidence:
  `rootsAfterEdit = [true,false]`.
- After Esc during a handle drag, the browser's click selected whatever lay under the pointer (the drag-moved flag was cleared). Fix: the
  flag stays set after a cancelled drag, so that click is swallowed.

## 5. Evidence (LOCAL-MEASURED; numbers in SCORES.md)

Headless Chromium (CDP, 1500 x 900 window, software GL), toy region, real pointer events; driver `research/places/edit24/drive.mjs`,
log `shots/log.json`, 15 screenshots in `shots/`. Server: `research/places/edit19/serve_toy.py` in a scratch directory outside the repository.

## 6. Caveats (do not drop)

- Other tasks changed `compiler/ops/ui/{compile_job,privacy}.py` and other compiler files in the working tree during this task. One test,
  `test_ui1.TestApi.test_only_api_writes_layers`, failed in my first full run on a string in `compile_job.py` that this task did not touch
  and passed in the final run after that file changed again (SCORES.md). The headless run used whatever server code was in the tree then.
- The generic refusal was exercised through `E.showRefusal('OPS_NOT_ENABLED')` in the page and in node, not through a real refused write
  against a denied place (the toy has none in reach). The server side is unchanged.
- Hover text for a node that is not an editable feature is unchanged from HEAD (class, key, class-level reason from the session table).
  I added nothing there and removed nothing; whether that readout is acceptable under A4 is a reviewer question, not settled here.
- `OPS_NOT_ENABLED` is also the server's code for "roofs are off" and "compile needs --out"; those now show the generic sentence too.
  The client must not tell them apart, so this is intended, but it is less helpful for those two cases.
- Contrast ratios were not measured. No person tested the layout. Only the toy region was driven; the Fells window was not opened
  (performance of the timeline with hundreds of ops, of `EdgesGeometry` on large selections, and of the 1 s compile poll: not measured).
- The plan view still draws with its old colours (yellow selection, red outline): it is a drawing of the scene, removed in MIGRATION S6.
- A page that shows Final cannot know that another writer changed the log until its next read or write (as before).
- The selected feature has no highlight while the Final view is shown (as before: highlights copy the preview meshes); the handle is shown.
