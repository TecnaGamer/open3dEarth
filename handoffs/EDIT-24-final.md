# EDIT-24 final handoff: editor layout shell, DOM-free core, auto-compile

Role: UI implementer. Date 2026-12-13. Base HEAD 73b2a07. Nothing committed, nothing staged by this task.

## Done
- S0 `compiler/tests/test_ui_contract.py` (18 tests) written first; 13 failed / 5 passed on the untouched files.
- S1 DOM-free core (`ops`, `derive`, `frame`, `session`, `refusals`) as ONE delimited block at the top of `compiler/ops/ui/static/editor3d.js`,
  exported as `globalThis.O3E_CORE`; `window.O3E_EDITOR` re-exports the same functions. Runs alone under node.
- S2 session state machine in the core (one gesture one step, save freezes pending, truth, counts, timeline, compile queue).
- S3 refusal table and card; `#error` kept and still filled, now in the `?` sheet.
- Shell: top bar, 5-tool rail, contextual inspector with tabs, bottom bar (undo, timeline, job, counters, one primary Save), truth badge,
  dark default and light tokens. Save starts the compile by itself; a newer save replaces a waiting job.
- Detail, deviations, caveats: `research/places/edit24/NOTES.md`. Numbers: `research/places/edit24/SCORES.md`. Driver and 15 shots:
  `research/places/edit24/{drive.mjs,shots/}`.

## Evidence
Final run: 187 passed / 0 failed over the editor suites + contract test. Headless Chromium on the toy region with real pointer events:
select, drag, undo/redo, save -> compile by itself -> Final, 3 saves -> 2 compiles, stale save refused with card, light theme
(`shots/log.json`).

## Not done (state plainly)
- The core is not in its own files: the server serves a fixed table of four static names (`compiler/ops/ui/server.py`, `STATIC_ROUTES`) and
  the brief allowed server edits for auto-compile only. Needs one route line + one script tag + four test-loader lines.
- No `port/server_port.js`, no separate `view3d/` and `ui/` units.
- No pause switch (owner chose the one-button option; MIGRATION lists no pause step).
- Sculpt and Zone tools, Terrain and Rules tabs: placeholders marked "not built".
- Revert of an arbitrary saved change, coach card, preview-target menu, amber outline on touched features, feature walk by Tab,
  handle nudge by arrow keys, plan as a camera mode, leave-page warning.
- No run on the Fells window; no contrast measurement; no test with a person.
- The generic refusal was not exercised against a real denied place.

## Assumptions
- Showing two switched-off tools and two one-sentence tabs is acceptable because the owner approved the five-tool rail (MIGRATION would hide them).
- A fourth badge text for an empty log ("Compiled world <hash> as loaded. No changes yet") is acceptable.
- Allowing a save while a compile runs is intended by "a newer save replaces a waiting job".

## Open questions for the coordinator / reviewer
1. May `STATIC_ROUTES` get one entry so the core becomes `static/core/core.js`?
2. Hover text for nodes that are not editable features is unchanged from HEAD (class, key, class-level reason). Acceptable under A4?
3. `OPS_NOT_ENABLED` now always shows the generic sentence, also for "roofs are off" / "compile needs --out". Acceptable?

## Failed attempts / defects found
- First driver run: after Esc during a drag the following click selected the ground tile; fixed (the click is swallowed).
- First edit after Final left the compiled root on screen (older defect in `commit`); fixed.
- `test_ui1.TestApi.test_only_api_writes_layers` failed once on `compile_job.py`, which another task was editing; passed in the final run.

## Continuation
Start the toy: `$PY -B research/places/edit19/serve_toy.py <scratch dir outside the repo>`; drive:
`node research/places/edit24/drive.mjs "<printed url>" research/places/edit24/shots way/101`. Next step per owner item 33b: terrain brush
(MIGRATION S7) on top of `core.session` (one stroke = one `commit`).
