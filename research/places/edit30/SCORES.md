# EDIT-30 scores

All rows LOCAL-MEASURED on 2026-12-13 unless labelled. Base HEAD eabc726. Machine load average was 12 to 18 during the runs (other work on the
machine), so the wall times are not benchmarks.

## Tests

| run | result |
|---|---|
| Existing suites after the core split, before any new test (test_ui_contract, test_ui1, test_editor3d, test_edit9, 10, 11, 12, 15, 19, 21, 25, 27, 29) | 236 passed, 0 failed, 206 s |
| Final run: the same suites + `compiler/tests/test_edit30.py` (23 tests, 4 of them one headless Chromium run) | 259 passed, 0 failed, 355 s (236 + 23) |
| `test_ui_contract.py` | 19 tests (18 before; 1 new: the core files are the served split and the facade holds no copy) |

Fail-first records:
- Reload (finding 7), browser: the driver's reload scenario against the page of HEAD eabc726 (its four static files served from a scratch
  copy): 6 of 7 cases changed the page (`place` and / or the raw change log), 7 uncaught exceptions, no card
  (`failfirst_reload_head.json`). Against the new page: 7 of 7 cases leave every observed field identical, card shown, no exception.
- Reload, node: `TestReloadNode.test_f7_the_fixture_detects_the_old_load` runs the old `load()` body in the same fixture and sees the refused
  answer installed.
- Contrast: `TestContrast.test_the_check_fails_on_the_tokens_before_edit30` (old `--muted` on a hovered control: 4.08 dark, 4.22 light).
- First full run with the new tests: 256 passed, 1 failed. The failure was a wrong expectation of mine about the Shift step (9.8 m + Shift
  gave 11.0 m: "add 1 m, then snap"). I changed the RULE, not the bound: a press now goes to the next grid line (9.8 -> 10.0 -> 11.0).

## Browser run, toy region (headless Chromium, software GL, 1500 x 900, real key and pointer events)

Driver `compiler/tests/browser/edit30_drive.mjs`; log `shots/log.json`; 15 screenshots in `shots/`. The screenshots and the log are from a run on the final code (after the last view change); the same driver run is what `TestBrowser` asserts on.

| check | measured |
|---|---|
| Tab from the top of the page to the view | tab-3d, tab-plan, ed-before, b-theme, b-help, tool-select, tool-material, rail-place, view (9 stops; the switched-off tools are skipped) |
| View focus ring | `:focus-visible` true; outline solid 3 px white; inner line solid 2 px #101214 |
| Tab walk | first Tab = way/101, second = way/102, Shift+Tab = way/101; equals `derive.walkOrder` of the served features |
| Three separate ArrowUp presses | 3 undo steps, 3 chips, height 9.0 -> 9.3 m |
| One hold of ArrowUp (1 press + 4 repeats) | +0.5 m, ONE undo step (0 added while the key is down) |
| Shift+ArrowUp | 9.8 -> 10.0 m (next whole metre), one step |
| Esc during a hold | height and undo count unchanged |
| ArrowLeft on a building | nothing (no step) |
| Ctrl+Z / Ctrl+Shift+Z after the nudges | 9.8 m / 10.0 m |
| Coach card | step 1 at start; step 2 after the first change; step 3 after the first material; gone after the first save; `localStorage` keys = [`o3e.coach`]; a new visit with the key removed shows step 1; Skip stores `done`; reload after Skip shows no card |
| Revert of the oldest saved change (first save of two) | chip chosen with the pointer, Revert has keyboard focus, Enter presses it |
| ... while pending | change log hash unchanged, 0 additional batch posts, badge "Approximate", pending = {way/101: {height_mm: null}}, chip "way/101: height reverted", saved chips all still shown |
| ... Ctrl+Z / Ctrl+Shift+Z | pending 0 / 1, chips 3 / 4 |
| ... after Save | log 3 -> 2 ops, the reverted op gone, the other feature's op byte-identical, the paint op of the same feature kept, 0 posts to `/api/remove`, then "Final" |
| Reload with a pending change, 7 answers (features 403; session 500; ops error body with HTTP 200; all three 403; features `{}`; session half; network down) | 7 of 7: page identical (hash, raw log, header, badge, counters, chips, pending, saved, selection); card "The page could not read the session" |
| Reload once the server answers again | page identical to before |
| Save after the refused reloads | applied: log 2 -> 3 ops (the kept base hash was still the real one) |
| Whole-page tab-through (A5) | reaches header buttons, tools, view (one feature selected by Tab, left with Esc Esc Tab), the four inspector tabs, Details, timeline chips, Compile; wraps to the top; the view is entered once |
| Page errors / requests to another origin | 0 / 0 (two requests to `chrome-extension://` by the browser's own component script are not counted) |

## Fells public window: NOT RUN (not feasible with the current tree)

- `$D/ui1fells/out` (compiled 2026-12-12/13) is refused at server start: "the release was built from other inputs than this window pins"
  (its current release was compiled with an owner layer; I did not use or write the owner's layers).
- A fresh compile of the same window into a scratch directory (15.8 s, under the heavy lock, nothing written to `$D`) is refused at server
  start too: "the visual product has an unexpected z_rule" (`compiler/ops/ui/privacy.py`, the typed check of the visual product's node
  extras). That is a mismatch between the current compile output for this region and the editor's startup gate. Both files are outside
  this task's write scope (`compiler/real`, `compiler/ops/*.py`), so I did not touch them. The scratch output was deleted.
- Consequence: no measurement of the timeline, the Tab walk or the focus ring on about 700 features; all screenshots are of the toy region.

## Contrast, WCAG 2.1 AA (computed from the token values in `app.css`; `TestContrast` recomputes them)

4.5 = text (1.4.3). 3.0 = state marks, field boundary, focus ring (1.4.11).

| theme | foreground | background | ratio | need | use | before EDIT-30 |
|---|---|---|---|---|---|---|
| dark | text #e7e8ea | bg #17191b | 14.38 | 4.5 | text |  |
| dark | text #e7e8ea | panel #212427 | 12.72 | 4.5 | text |  |
| dark | text #e7e8ea | panel2 #292c30 | 11.44 | 4.5 | text |  |
| dark | text #e7e8ea | ctl #2f3338 | 10.37 | 4.5 | text |  |
| dark | text #e7e8ea | ctl-h #3a3f45 | 8.66 | 4.5 | text |  |
| dark | muted #a9afb7 | bg #17191b | 7.98 | 4.5 | text | 6.77 |
| dark | muted #a9afb7 | panel #212427 | 7.06 | 4.5 | text | 5.99 |
| dark | muted #a9afb7 | panel2 #292c30 | 6.35 | 4.5 | text | 5.39 |
| dark | muted #a9afb7 | ctl #2f3338 | 5.75 | 4.5 | text | 4.88 |
| dark | muted #a9afb7 | ctl-h #3a3f45 | 4.81 | 4.5 | text | 4.08 FAIL |
| dark | on-text #17191b | on #e7e8ea | 14.38 | 4.5 | active tool / pressed button |  |
| dark | bg #17191b | text #e7e8ea | 14.38 | 4.5 | primary button |  |
| dark | pending #e2a336 | panel / panel2 / ctl | 7.08 / 6.36 / 5.77 | 3.0 | state mark |  |
| dark | saved #5a9be0 | panel / panel2 / ctl | 5.35 / 4.81 / 4.36 | 3.0 | state mark |  |
| dark | compiled #4fb286 | panel / panel2 / ctl | 5.98 / 5.37 / 4.87 | 3.0 | state mark |  |
| dark | refused #e0604f | panel / panel2 / ctl | 4.42 / 3.98 / 3.61 | 3.0 | state mark |  |
| dark | edge #7b818a | panel / panel2 | 3.97 / 3.57 | 3.0 | form field boundary | `--line` 1.36 / 1.23 FAIL |
| dark | text #e7e8ea | bg / panel / panel2 / ctl / surround | 14.38 / 12.72 / 11.44 / 10.37 / 6.94 | 3.0 | focus ring |  |
| light | text #1c1f23 | bg #dfe1e4 | 12.62 | 4.5 | text |  |
| light | text #1c1f23 | panel #f4f5f6 | 15.15 | 4.5 | text |  |
| light | text #1c1f23 | panel2 #e9ebed | 13.84 | 4.5 | text |  |
| light | text #1c1f23 | ctl #e2e5e8 | 13.08 | 4.5 | text |  |
| light | text #1c1f23 | ctl-h #d5d9dd | 11.66 | 4.5 | text |  |
| light | muted #555c65 | bg #dfe1e4 | 5.16 | 4.5 | text | 4.57 |
| light | muted #555c65 | panel #f4f5f6 | 6.20 | 4.5 | text | 5.48 |
| light | muted #555c65 | panel2 #e9ebed | 5.66 | 4.5 | text | 5.01 |
| light | muted #555c65 | ctl #e2e5e8 | 5.35 | 4.5 | text | 4.73 |
| light | muted #555c65 | ctl-h #d5d9dd | 4.77 | 4.5 | text | 4.22 FAIL |
| light | on-text #f4f5f6 | on #1c1f23 | 15.15 | 4.5 | active tool / pressed button |  |
| light | bg #dfe1e4 | text #1c1f23 | 12.62 | 4.5 | primary button |  |
| light | pending #a86a00 | panel / panel2 / ctl | 4.07 / 3.72 / 3.51 | 3.0 | state mark |  |
| light | saved #1f66b8 | panel / panel2 / ctl | 5.27 / 4.81 / 4.55 | 3.0 | state mark |  |
| light | compiled #1c7a53 | panel / panel2 / ctl | 4.86 / 4.44 / 4.20 | 3.0 | state mark |  |
| light | refused #b83a2a | panel / panel2 / ctl | 5.23 / 4.78 / 4.52 | 3.0 | state mark |  |
| light | edge #7d838b | panel / panel2 | 3.50 / 3.20 | 3.0 | form field boundary | `--line` 1.46 / 1.34 FAIL |
| light | text #1c1f23 | bg / panel / panel2 / ctl / surround | 12.62 / 15.15 / 13.84 / 13.08 / 5.15 | 3.0 | focus ring |  |

Also computed, outside the token table:
- Key letter on a rail button, drawn at opacity 0.6 before: 4.84 (dark control), 4.26 (dark, hovered), 4.30 (dark, active tool), 4.05 (light
  control), 3.89 (light, hovered): FAIL for text. The opacity is removed; the letter now has the button's own text ratio (8.66 or more).
- White status text on the dark strip (#111 at 80 %) over the brightest possible scene (white): 10.21.
- NOT fixed, stated: button fill against the panel is 1.23 (dark) and 1.16 (light); buttons rely on their label or icon. Disabled controls
  (opacity 0.45): 3.41 (dark), 2.58 (light); inactive controls are exempt from 1.4.3.

Tokens changed: `--muted` dark #9ba1a9 -> #a9afb7, light #5d646d -> #555c65; new `--edge` dark #7b818a, light #7d838b. The state colours,
text, panels and controls are unchanged from UI_DESIGN section 12.

## Size (lines)

`core/derive.js` 73, `core/ops.js` 99, `core/frame.js` 27, `core/session.js` 93, `core/refusals.js` 37, `editor3d.js` 646 (818 before, with the
core inside), `app.js` 231 (212), `test_edit30.py` 419, `browser/edit30_drive.mjs` 161. `server.py`: 5 route entries added, nothing else.
