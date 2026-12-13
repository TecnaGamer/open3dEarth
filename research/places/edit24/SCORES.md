# EDIT-24 scores (all LOCAL-MEASURED on 2026-12-13 unless labelled; toy region only)

## Tests
Command: `TMPDIR=/tmp nice $PY -B -m pytest -p no:cacheprovider compiler/tests/test_ui_contract.py compiler/tests/test_{editor3d,edit9,edit10,edit11,edit12,edit15,edit19,edit21,ui1}.py -q`

| run | result | note |
|---|---|---|
| contract test on untouched HEAD 73b2a07 static files | 13 failed / 5 passed | fail-first record for S0 (core, session, refusal, shell checks fail; file, route and scan checks pass) |
| first full run after the implementation | 186 passed / 1 failed in 132 s | the failure: `test_ui1.TestApi.test_only_api_writes_layers`, a string scan of `compile_job.py`, a file another task was editing |
| final full run (final static files) | 187 passed / 0 failed in 343 s | machine load average about 19 to 25 from other tasks, hence the time |

`test_ui_contract.py`: 18 tests. Not run: `test_ops.py`, `test_terrain*.py`, `test_edit25.py` (not editor suites; other tasks own them).

## Headless run (driver `drive.mjs`, log `shots/log.json`, final run)

| check | result |
|---|---|
| requests to anything but the local server | 0 |
| uncaught exceptions | 0 |
| console errors | 2: `favicon.ico` 404 (as before this task), and the 409 of the deliberately stale save |
| 3D view is the default, rail shows 5 tools, 2 switched off, 2 alias buttons hidden | yes |
| select by a real click | `Building way/101`, chip "unchanged" |
| height drag, 12 pointer samples | tag "height 9.0 m to 13.0 m (4 storeys)"; 1 undo step; 1 timeline chip; 1 pending |
| Esc during a second drag | still 1 step, height unchanged, selection unchanged |
| Ctrl+Z / Ctrl+Shift+Z | 0 chips and badge back to "as loaded"; then 1 chip again |
| Save (one click) | 1 saved, compile job line running without another click, badge stays Approximate |
| 2 more saves while that compile ran | 3 batch writes, 2 compile starts in total (the newest replaced the waiting one) |
| after the jobs | "Final. Compiled world <hash>", 1 compiled, word "Approximate" nowhere in the visible page |
| any state with pending or saved changes | word "Final" nowhere in the visible page (10 such states sampled, of 16) |
| first edit after Final | badge Approximate at once; preview root shown, compiled root hidden (`[true,false]`) |
| stale save (another writer appended an op) | refused; op count unchanged; pending kept; card "The change log moved on" from the client table |
| card action "Read the change log again", then Save | applied, compiled, Final |
| generic refusal vs unknown code | same element, same attributes, same (empty) class; generic has the sentence, Dismiss and the code only |
| paint (M, first palette entry) | 1 pending chip "material asphalt" |
| light theme | `data-theme="light"`, state hues darkened, layout unchanged |
| totals of the run | 5 batch writes (1 refused), 3 compile starts |

Compile wall time on the toy: 3.3 to 3.7 s on a quiet machine, 10 to 20 s under load (same code).

## Screenshots (`shots/`)
0_start_dark, 1_select, 2_drag_height, 2b_pending, 3_saved_compiling, 3b_saved_twice_more, 4_compiled_final, 4b_timeline_chip, 5_refusal,
5b_generic_refusal, 6_paint, 7_light, 8_sheet_light, 9_plan_light, 10_end_dark_pending_paint.

## Acceptance criteria of UI_DESIGN section 13

| id | status | evidence |
|---|---|---|
| A1 Final / Approximate never wrong | met for the sampled states | node test over 192 truth inputs; driver states |
| A2 one gesture, one chip, one undo step | met for height drag, button edits, paint | node session tests; driver. Tree drag: same code path, not driven |
| A3 refused gesture changes nothing, card text from the table | met for a stale save | driver; node table test |
| A4 privacy refusal generic only | met at the card and the model; NOT checked against a real denied place; hover text unchanged from HEAD | node test, static scans, driver comparison |
| A5 keyboard reach of everything | NOT met | tools, undo, save, before, sheet have keys; feature walk and handle nudge are not built |
| A6 no engine name in static files | met | scan over every static file |
| A7 core runs without a page | met, as a block inside `editor3d.js`, not as files | node run with no page objects; token scan |
| A8 existing tests stay green | met in the final run | table above |

## Not measured
Contrast ratios; use by a person; the Fells window (real size); timeline with hundreds of changes; frame rate.
