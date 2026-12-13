# EDIT-22: migration plan from the live editor to the designed UI

Design only. Labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS. Effort figures are ESTIMATES in agent-days and are not commitments.

## 1. What exists (LOCAL-MEASURED, 2026-12-13 working tree; other agents are editing these files now, so line counts will drift)

- `compiler/ops/ui/static/index.html` (about 30 lines): header, left `nav` + `#stage` (2D `canvas#plan`, `div#three`), right `aside` with
  `#ed-selhdr`, `#ed-top`, `#sel`, `#editor`, `#forms`, `#ops`, check/diff/reload buttons, `#result`, `#deferred`, `#error`.
- `app.js` (195 lines): session load, `api()`/`mutate()` (token header, re-read ops after a write), 2D plan drawing and picking, attribute forms,
  op list rendering, tab switch, 3D init (GLB fetch).
- `editor3d.js` (574 lines, one IIFE, `window.O3E_EDITOR`, 54 `E.*` members): pure helpers (snap, clamp, op builders `opFor`, `matOpFor`,
  `treeOpsFromEntry`, `fitFrame`, `mergeEntry`), state `P` (pending, undo, redo, saves, compiled, tool...), preview rendering
  (`showBuilding/showSurface/showTree/renderPreview`, roof preview fetch + cache), picking/hover, drag handlers, panel building
  (`buildPanel/refreshPanel/buildPalette`), state counting (`counts/ctxNow/showCompiled`), save/compile flow.
- Server routes (server.py): GET session, features, ops, diff, glb, materials, compile, compiled-glb; POST validate, append, batch, remove, check,
  compile, roof-preview. Unchanged by this plan.
- Tests that read the static files: `test_editor3d.py`, `test_edit9.py`, `test_edit11.py` load `editor3d.js` as TEXT, evaluate it in `node`
  with a stub `window`, and call `window.O3E_EDITOR` pure helpers; they assert literal strings in `index.html` (`id="ed-selhdr"`,
  `id="ed-status"`, `id="fp-deferred" disabled`); they run static scans (engine names, no file writes) over exactly these four file names;
  the server test fetches `/editor3d.js` with and without the token. `test_edit19.py` scans `app.js` and `editor3d.js`. Headless drivers in
  research/places/edit12..19 drive `E.onSelect`, `E.setHeight`, `E.save`, `E.focusOn`, `#ed-msg`, `#tool-tree`, `window.O3E_3D_READY`.

## 2. Component map (live -> new)

| live part | new component | note |
|---|---|---|
| header text (region, release, layer, author) | top bar: place + window; release/layer/author move to `?` sheet "About this session" | |
| `nav` Plan / 3D preview tabs | viewport view mode (perspective / top-down `T`) | plan canvas stays until S6 |
| `nav` Select / Draw review box / Add tree; inspector tool buttons Select, Height, Move tree, Material | tool rail: Select and shape, Sculpt, Zone, Paint, Place; review box becomes a Zone-tool sub-mode "Review box" | Height and Move tree fold into Select handles |
| `#fp-deferred` disabled button | footprint handles appear when the op exists; until then no control | test string must survive: keep the element, hidden |
| `#ed-selhdr` (orange selection header) | Inspect tab header: name + state chip | keep the id on the new header |
| Save edits / Compile edits / Undo last save | bottom bar: Save changes (compile follows); Revert on timeline chips | |
| state sentence ("APPROXIMATE preview, not compiled, pending 1 ...") | truth badge + three counters | `counts()`/`showCompiled()` logic reused as is |
| compile result `<pre>` | compile job line + status line; raw result under Details | |
| "3D editor" block: tool hint text, not-editable paragraph | tool options strip; refusal cards on demand | |
| Undo/Redo (pending), Before/After, Drop pending edit | bottom bar Undo/Redo; top bar Before; chip "Remove" | |
| Look sliders | Look tab | |
| palette (`buildPalette`) | Inspect tab when Paint is active | |
| roof controls (EDIT-12) | Inspect > Roof + ridge/pitch handles | |
| `#forms` attribute forms + intent/confidence/why | Inspect > Details disclosure (defaults: intent "style") | the generator still sets them through the same op fields |
| `#ops` op list + sha | timeline chips + hash in counters; raw list under Details | |
| Check / Diff / Reload buttons, `#result` | `?` sheet "Session" section (check, diff vs session start, reload) | rarely used; keep reachable |
| `#deferred` notes, `#error` verbatim JSON | refusal card (text by code) + "Recent messages" | raw JSON only via "Copy details" |
| `#ed-status` aria-live line | status line inside the bottom bar | keep the id |
| (new) | Terrain tab: stack + zones; Rules tab; coach card; shortcut sheet | need ops/3 pieces (EDIT-16 milestones) |

## 3. Target code structure: core separate from presentation

```
static/
  core/                      # NO document, NO window (except one export shim), NO THREE. Runs under plain node. Reusable by any UI or agent.
    ops.js                   # op builders from gestures (today: E.opFor, matOpFor, treeOpsFromEntry, withMeta); one gesture -> op batch
    session.js               # state machine: pending / saved / compiled, undo/redo stacks, coalescing, counts, truth ("approximate" | "final" | "before")
    derive.js                # effective entry per feature = merge(saved, pending) (today: E.mergeEntry, effective, curEntry)
    refusals.js              # code -> {title, body, action} table; family classification; privacy codes -> generic only
    terrain_eval.js          # the integer sculpt/stack evaluator, bit-parity with compiler/ops/sculpt.py (EDIT-14 parity vectors)
    masks.js                 # zone ring validity, point-in-ring, feather weights, paint-to-ring tracing
    rules.js                 # registry view: search, scope candidates, EXPLAIN list formatting (data from the server)
    keys.js                  # key table (data)
  port/
    server_port.js           # the ONLY module that calls fetch: session, features, ops, batch, remove, check, compile, roof-preview
  view3d/                    # three.js only: scene loading, preview meshes, picking, handles, brush ring, mask overlay. Speaks core types.
  ui/                        # DOM only: rail, tool options, inspector tabs, timeline, state bar, cards, coach, sheet
  editor3d.js                # kept as a FACADE: builds window.O3E_EDITOR from core + view3d so existing tests and drivers keep working
  app.js, index.html, app.css  # shell; ids kept
```
Rules that keep it separable (each is checkable by a static scan, in the style of the existing scans):
- C1 `core/*` contains none of: `document`, `window.`, `THREE`, `fetch(`, `localStorage`. Test: grep + run every core file under `node`.
- C2 Only `port/server_port.js` contains `fetch(`. The view and UI never build an op; they call `core/ops.js`.
- C3 `view3d/*` and `ui/*` never mutate session state directly; they call `session.dispatch(action)` and re-render from `session.snapshot()`.
- C4 Core speaks region millimetres and op-schema field names; the view converts to metres/world axes at its boundary (today `fitFrame`).
- C5 No engine name anywhere under `static/` (existing scan, extended to the new paths). Adapter-specific preview notes arrive as data from the server.
The same core then serves: this page, a future redesigned page, a headless agent harness (node), and an embedded editor inside another host
(only `view3d` + `port` are replaced). The compiler-side truth stays `compiler/ops/api.py`; the JS core is a client of it, never a second
authority (edit7 E1-E3).

Module loading: the page is served by the local Python server with a token; no bundler is installed and installing one is not authorized.
Use plain `<script>` files that attach to one namespace object (`O3E.core.session = ...`) in dependency order, exactly as `editor3d.js` and
`app.js` load today. ES modules (`type="module"`) are an option if the server serves the correct MIME type with the token (HYPOTHESIS, not tested).

## 4. Incremental steps (each leaves every existing test green)

Gate for every step: `python -m unittest` over `compiler/tests/test_{ui1,editor3d,edit9,edit10,edit11,edit12,edit15,edit19,ops}.py` passes
unchanged, plus the newest editor tests present at that time (test_edit21 exists untracked today), plus one headless driver run with screenshots.

- S0 Freeze the contract (0.5 d). Write down the `window.O3E_EDITOR` members and DOM ids that tests and drivers use (list in section 1) as a
  test `test_ui_contract.py` (asserts they exist). This turns an implicit contract into an explicit one before anything moves.
- S1 Extract core without behaviour change (1.5 d). Move the pure helpers to `core/ops.js` + `core/derive.js`; `editor3d.js` re-exports them on
  `E`. Because tests evaluate `editor3d.js` as a single text, the facade must either stay self-contained (helpers copied by a tiny build-free
  concat at serve time is NOT acceptable: two sources) or the tests' loader is extended to prepend the core files. Recommended: add the core
  files to the test loader in the same commit (a one-line change per test helper, not a weakening: the same assertions run). Add scan C1.
- S2 Session state machine (2 d). Move `P.pending/undo/redo/saves/compiled`, `commit`, `counts`, `showCompiled` into `core/session.js` with
  node tests: one gesture = one undo step; save freezes pending; "final" only when sha matches and nothing pending (A1); coalescing.
  `E.state` stays as a live view of the session for the drivers.
- S3 Refusal table + card (1 d). `core/refusals.js`; replace `#error` JSON rendering with the card; keep `#error` in the DOM (hidden, still
  filled) until tests that read it, if any, are ported. Privacy scan test A4.
- S4 Shell and tokens (2 d). New `app.css` tokens (dark/light), grid layout (top bar, rail, viewport, inspector, bottom bar). Existing panels
  are re-parented into the Inspect tab unchanged; ids kept. Truth badge + counters read `session.snapshot()`. This is the first visible change.
- S5 Tool rail + tool options + timeline (2 d). Rail replaces the two tool button rows; Height and Move tree become handles under Select (the
  keys H and T keep working as aliases for one release); timeline chips replace `#ops` (raw list under Details). Save triggers compile.
- S6 Inspector tabs (1.5 d). Inspect (contextual), Look (existing sliders). Plan view as a camera mode; the 2D canvas is removed only after the
  review-box flow works in the 3D top-down view and `test_ui1` assertions about the plan (if any) are ported.
- S7 Sculpt tool UI (2 d + compiler work owned elsewhere). Brush ring, falloff bands, pre-flight no-sculpt hatch, `core/terrain_eval.js` with
  the parity vectors from the compiler (compiler/ops/sculpt.py exists untracked today: TERRAIN-1/EDIT-21 own it).
- S8 Zones + Terrain stack (3 d + EDIT-16 M-R milestones). Needs `zone.set` and area `terrain.sculpt` in the schema and server.
- S9 Rules tab (3 d + registry served by the server). Needs `rule.set`, registry JSON route, EXPLAIN route.
- S10 Onboarding card, shortcut sheet, keyboard paths for handles, accessibility pass, light theme check (1.5 d).
Total UI work ESTIMATE: about 20 agent-days, of which S0-S6 (about 10.5 d) need no new compiler feature and deliver the layout, state
vocabulary, timeline and refusal presentation on today's op set.

Order rationale (DEDUCED): S0-S3 change no pixels and make every later step safe; S4-S6 change presentation only; S7-S9 are each gated by a
compiler capability that other tasks own, so the UI never shows a tool whose op does not exist.

## 5. Risks

R1 Concurrent edits. Other agents are changing `app.js`/`editor3d.js` now (working tree shows both modified). Extraction commits will conflict.
   Mitigation: S0-S1 only after those tasks land; one owner for `static/` per step; extraction commits contain moves only.
R2 Tests bind to file text. Tests evaluate `editor3d.js` as one string and grep literal ids. Splitting files silently drops coverage if the
   loader is not extended (a scan over four named files would miss the new ones). Mitigation: S0 contract test; scans iterate `static/**/*.js`.
R3 Second authority creep. A JS core that validates and evaluates (terrain, masks, rules) can drift from the Python one. Mitigation: core
   validation is advisory (pre-flight only); the server remains the judge; parity vectors generated from Python are the JS tests; anything
   without a parity test is labelled "compile to see".
R4 Privacy leak through presentation. Pre-flight hints, hover text, greyed features, differing codes or timing could reveal protected places.
   Mitigation: privacy refusals have no pre-flight and no styling (UI_DESIGN 9, A4); the EDIT-19 response scan stays the last line; a reviewer
   from a different model family checks this step.
R5 "Final" shown wrongly. Auto-compile after save plus edits during compile is a race surface (EDIT-15/19 already fixed several).
   Mitigation: truth is a pure function in `core/session.js` of (pending count, saved sha, compiled sha, displayed root), with node tests for
   every interleaving; the view cannot set the badge text itself.
R6 Stack order vs op ids. The op log orders by id bytewise (edit14/16); a reorderable stack needs either re-issued ids or an order field.
   Unresolved in the compiler design; the UI must not ship reorder until it is. Mitigation: ship the stack with fixed order first (new layers
   on top), add reorder when the op model has it.
R7 Performance unknowns. Preview LOD, Worker evaluation at 2 x 2 km, three.js picking on large windows are ESTIMATES. Mitigation: measure on
   the Fells window at S7 before building S8; one benchmark at a time (AGENTS rule 13).
R8 Scope. The design is larger than the current tool. Mitigation: S0-S6 are a complete, shippable improvement on their own; S7-S9 each stand alone.
R9 Auto-compile cost. Saving often would queue whole-region compiles (about 15 s each today). Mitigation: one job at a time, newest save
   supersedes a queued (not running) job; owner question Q2 keeps a manual mode available.
R10 Mockup over-promise. The mockup's isometric drawing is not the product's renderer and its "live" terraces/noise are float toys. Mitigation:
   stated in UI_DESIGN header; acceptance is defined on the real editor (UI_DESIGN 13), not on the mockup.
R11 Second repair round rule. If S4-S6 trigger a second round of related review findings, stop and reassess the shell design (AGENTS method).
