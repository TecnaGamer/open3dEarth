# EDIT-22: UI/UX design for the 3D world editor (design + clickable mockup only)

Role: UI/UX designer. Date 2026-12-13. Nothing in `compiler/` was edited, nothing committed.
Labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS.
Inputs read: AGENTS.md; USER_DIRECTIVE_2026-12-09 items 28-32; `compiler/ops/ui/static/{index.html,app.js,editor3d.js,app.css}` (structure and
function inventory, not every line); screenshots edit19/shots; edit7/DESIGN.md (sections 0-2.3), edit14/DESIGN.md (sections 0-2.4),
edit16/DESIGN.md (sections 0-3.1); test files that read the static UI (test_editor3d, test_edit9, test_edit11).
Not read in full (stated so nobody assumes otherwise): edit11/edit12 design notes, edit15/edit19 findings, edit7 SKETCH.html, server.py beyond its route table.

Companion files:
- `mockup/index.html` clickable mockup (one file, vanilla JS/CSS, no network; LOCAL-MEASURED: 0 non-file requests, 0 console errors in the driver run).
- `shots/` 20 screenshots + `shots/log.json` (headless Chromium, driver `shoot.mjs`).
- `MIGRATION.md` migration plan and risks. `OWNER_QUESTIONS.md` five questions with defaults.

What the mockup is NOT: it draws a fake isometric scene on a 2D canvas, with a fake compile timer and float maths. It proves layout, vocabulary and
gesture flow. It proves nothing about three.js performance, real compile times, preview accuracy or the real op schema.

---------------------------------------------------------------------------------------------------------------------------------------

## 0. The problem with the current UI, in one paragraph

(LOCAL-MEASURED from edit19/shots/1_pending_height.png and index.html.) The live page is a form beside a viewer. The right column stacks eight
blocks (selection header, save/compile buttons, state line, compile result, "Selected", tool buttons, undo row, look sliders, op log, result JSON,
notes, last error). The tools live in the inspector, not next to the view. State is a sentence
(`APPROXIMATE preview, not compiled | pending 1 | saved, not compiled 0 | compiled 0`) the user must read. Explanations of what cannot be edited
are permanent paragraphs. Errors are a verbatim JSON `<pre>`. It is honest and it works, but it reads as a debugging console; item 28 asks for
"a form of art ... powerful but easy and straightforward".

## 1. Design principles

P1 The world is the page. The viewport takes all space the three thin bars do not need. Nothing explanatory is permanently on screen.
P2 Chrome has no colour. Every saturated colour in the chrome means STATE (pending, saved, compiled, refused) or MASK. The scene owns all other
   colour, so the artist judges materials and light against neutral grey. (This is the one bold rule; everything else is quiet.)
P3 The page always says what you are looking at: an approximate preview or the final compiled world. One badge, one place, never hidden (edit7 E3).
P4 One gesture, one change. A drag, a stroke, a slider drag, a click-paint each become exactly one entry in the timeline, undoable as one.
P5 Direct first, numbers second. Every handle has a number tag while dragging and a field in the inspector; neither is required to use the other.
P6 Refusals teach. A refusal says what cannot be done in plain words, what to do instead, and shows the code small for bug reports. Where the
   refusal can be predicted, the tool shows it BEFORE the gesture (red brush ring, hatched no-sculpt ground).
P7 Power is depth, not clutter. Five tools on the rail; rules, stacks and the 138+ settings (LOCAL-MEASURED count from edit16) live one tab away,
   searchable, and use the same scope/mask objects as the simple tools.
P8 Target-neutral words. No engine name, logo, unit or material name in the editor chrome. A "preview target" is an adapter choice in one menu.
P9 The presentation is replaceable. The page is a thin view over a DOM-free core (section 12 and MIGRATION.md), so another UI, an agent, or a
   test harness drives the same functions.

## 2. Information architecture

```
+-------------------------------------------------------------------------------------------------+
| place, window                          Preview target [Neutral v]   Before   Light/Dark    ?    |  top bar, 40 px
+----+-------------------------------------------------------------------+------------------------+
|    | [truth badge] [tool options: only for the active tool]            | Inspect|Terrain|Rules|Look
| V  |                                                                   |------------------------|
| B  |                                                                   | contextual content:    |
| Z  |                 VIEWPORT, final look                              |  selection fields      |
| M  |                 handles, brush ring, masks                        |  or palette            |
| P  |                                                                   |  or stack + zones      |
|    |  (cursor readout)              [refusal card]     [coach card]    |  or rules + explain    |
+----+-------------------------------------------------------------------+------------------------+
| Undo Redo | timeline: one chip per change, oldest first | compile job | o pending o saved o compiled | Save changes |  48 px
+-------------------------------------------------------------------------------------------------+
```
(shots/state_select.png, state_stack.png)

- Top bar: where am I (place, window size), preview target, Before/After, theme, help. No tools.
- Tool rail (48 px, left): Select and shape (V), Sculpt ground (B), Zone (Z), Paint materials (M), Place (P). Icons with a letter; tooltips name them.
  Room for at most 8; a ninth tool is a sign the tool set needs regrouping, not a taller rail.
- Tool options strip (floating, top of viewport, next to the truth badge): only the active tool's live parameters (brush mode, radius, hardness,
  strength; zone drawing mode; current material). Empty for Select. This keeps the pointer near the work.
- Inspector (328 px, right), four tabs:
  - Inspect: contextual. Nothing selected = one sentence + window summary. Building = shape, roof, materials, a "Details" disclosure for ids,
    source and provenance. Paint tool = the palette. Not-editable feature = the generic sentence only.
  - Terrain: the modifier stack (section 4.5) and the zone list.
  - Rules: scope selector, rule rows, "Why this value?" (precedence explain), search over all settings.
  - Look: sun, exposure, presets, preview detail. Marked "never saved with the world".
- Bottom bar: Undo/Redo, the change timeline (op log made readable), the background compile job, the three state counters with the compiled hash,
  and the single primary button "Save changes".
- Overlays inside the viewport, each in a fixed corner so they never fight: truth badge top-left, cursor readout bottom-left, refusal card
  bottom-centre, coach card bottom-right, drag number tag at the pointer.
- Plan view (the current 2D tab) becomes a view mode of the viewport (top-down orthographic camera, key `T`), not a second canvas. HYPOTHESIS:
  one camera switch is enough for the review-box workflow; to confirm in migration step S6.
- Narrow screens (< 900 px): inspector shrinks to 260 px and state labels collapse to dots + numbers; below about 700 px the inspector becomes a
  bottom sheet. Not designed for phones (ESTIMATE: the gestures need a pointer with hover).

## 3. State vocabulary (always visible)

Four words, used identically everywhere (badge, counters, chips, inspector, messages). They map 1:1 to the live editor's states.

| word | meaning for the artist | where it lives | colour / mark | live editor term |
|---|---|---|---|---|
| pending | on this page only; lost if the page closes | browser memory | amber dot | PENDING (this page only, not saved) |
| saved | written to the change log; not yet in the compiled world | op log layer | blue dot | saved, not compiled |
| compiled | in the compiled world named by the hash | release | green dot | compiled |
| approximate preview | the view is showing at least one change the compile has not confirmed | viewport | amber hatch swatch + dashed amber outline on touched features | APPROXIMATE preview |

Rules:
- The truth badge (top-left of the viewport) has exactly three texts: "Approximate preview. N changes are not in the compiled world yet",
  "Final. Compiled world <hash>", "Before: the last compiled world without your changes".
- "Final" appears only when pending + saved = 0 AND the displayed geometry is the compiled release of the current op-set hash (edit7 E3;
  the live `showCompiled()` condition). A stale compile is never called final.
- The counters are in the bottom bar at all times: `o 1 pending  o 2 saved  o 4 compiled c41d2e7`. Each has a tooltip with the sentence above.
- Every timeline chip and every stack layer carries the dot of its own state. A feature's inspector header shows the "worst" state of its changes.
- Colour is never the only carrier: the word is always next to the dot; approximate uses a hatch; refused uses a card with text (section 9).
- A fifth, transient word, "compiling", is a progress line in the bottom bar with the step name; editing continues during it.
- Rules whose effect cannot be previewed in the browser carry a "compile to see" chip; rules that can carry "live preview" (edit16 2.5).

## 4. The tool set and how each should feel

### 4.1 Select and shape (V)
Hover lightly outlines what a click would select and the cursor readout names it. Click selects; the selection is a white outline with a dark halo
(visible on any material). Esc deselects. Tab / Shift+Tab walks buildings in a stable order (keyboard path).
Building handles (shots/state_select.png, live_1_height_drag.png):
- white squares on footprint corners: drag to move a corner on the ground plane; snaps 0.5 m, to neighbours and right angles (edit7 T1); Alt = free.
  The mockup uses axis-aligned boxes; real footprints are polygons with edge-midpoint handles (edit7 T1). The live editor has this deferred
  (`fp-deferred` button), so the handles appear only once the op exists.
- a round arrow above the roof: push-pull height. Tag reads "height 15.0 m to 27.2 m (9 storeys)" (LOCAL-MEASURED in shots/log.json).
  Snap 0.1 m, Shift = whole storeys.
- a diamond at the ridge end: roof pitch; a second diamond rotates the ridge (edit12 has `rotateRoof`; not in the mockup).
Feel: the mesh follows the pointer every frame; release commits one change; Esc during the drag restores the previous shape exactly.
Trees and objects: move on the ground by dragging the object itself; a ring for size (height/crown). Delete = Del.
Roads, footways, kerbs, water: selectable (so the artist can ask "what is this"), but no handles; clicking shows the OPS_NOT_EDITABLE card with
"Open rules" (section 9), which is the one place their look can change.

### 4.2 Sculpt ground (B)
The brush is drawn ON the ground, following its relief (shots/state_brush.png):
- solid ring = radius (where the effect ends); dashed inner ring = hardness (inside it the effect is full); faint concentric bands show the
  smoothstep falloff between them (the edit14 weight function, so the picture is the maths).
- a vertical stem with a dot at the centre shows strength as a real height (raise 1.5 m = a 1.5 m stem). Level shows the target height plane instead.
- the small square on the ring is the radius grip: drag it, or `[` `]`, or Shift+wheel. Shift+`[` `]` = hardness. `1 2 3 4` = raise, lower, level, smooth.
- strokes are capsules along the path with ONE weight per stroke (edit14 1.2), so slow and fast drags give the same result; the preview uses the
  same integer evaluator as the compiler (edit14 parity test), which is why sculpt can be previewed honestly.
- no-sculpt ground (bridges, road structures, corridors) is hatched red while this tool is active, and the ring turns red with "cannot sculpt here"
  BEFORE the click (shots/state_refusal.png). A stroke that still reaches it is refused whole, never clipped (edit14: fail closed).
- one stroke = one change = one `terrain.sculpt` op. Strokes are grouped in the stack as the layer "Hand sculpting (n strokes)".
Feel: clay, not a slider. Target preview latency for a stroke sample under 16 ms on the 2 m grid within the edit window (ESTIMATE; edit14 gives
about 1 ms per 1e4 nodes in numpy, JS not measured).

### 4.3 Zone = mask (Z)
A zone is the one mask object used by sculpt areas, stack layers and rules (edit16 `zone.set`). Two ways to make one, same result:
- Corner by corner: click on the ground to add corners, click the first corner or Enter to close (shots/state_mask.png). Corners are draggable
  afterwards with the Select tool.
- Paint it: brush over the ground; on release the painted area is traced to a simple polygon (<= 256 vertices, edit16 bound) and the traced
  outline is what is shown and saved (shots/live_7_painting_a_mask.png). HYPOTHESIS: tracing + simplification gives outlines artists accept;
  the alternative (raster masks as declared inputs) is owner question Q3.
Masks are violet, the only non-state colour in the tool layer, shown only when the Zone tool or the Terrain/Rules tab is open (P1). The soft edge
(feather) is a slider on the zone and is drawn as the fading tint. Slope/height/noise mask terms (edit16 3.1) are per-layer sliders
("Only slopes under 25°"), not separate objects.

### 4.4 Paint materials (M)
The inspector becomes the palette: 16 to 20 neutral swatches with plain names (shots/state_material.png). Click a swatch, then click a wall or a
roof (face groups, not triangles: edit7 T4) or drag on the ground. The active material rides in the tool options strip. Alt+click = pick the
material under the pointer. Tint is a colour chip on the swatch. Materials are `o3e.mat.*`; the palette never shows a target's material names.

### 4.5 Modifier stack (Terrain tab)
A linear list read bottom to top (edit16 D4: linear stack, no node graph yet) (shots/state_stack.png):
```
  Terraces         Harbour hill   ^ v  On      <- top = applied last
  Rolling noise    Harbour hill   ^ v  On
  Hand sculpting   2 strokes                   <- the brush strokes, as one layer
  Measured ground  lidar, never changed        <- locked, dashed: sources are untouched
  [+ Rolling noise] [+ Terraces] [+ Smooth] [+ Raise or lower] ...
```
A layer row = state dot, name, mask zone, reorder, on/off. Opening a row shows its parameters, its mask ("Inside: zone", "Only slopes under"),
seed with "Re-roll" for noise, and "Remove layer". Every slider change previews at once and coalesces into one change per slider drag.
Reordering is one change. Dragging rows is the pointer path; the arrows are the keyboard path.
The same pattern serves a scatter stack later (trees, street objects) with the same zones.
Mapping to data: each layer is one area `terrain.sculpt` op (edit16 3.1), the visible order is the op order. DEDUCED consequence that needs a
compiler decision: reordering means re-issuing ops with new ids or an explicit order field; the UI does not care which (MIGRATION.md risk R6).
Authored ground (noise, terraces) carries a permanent one-line note: it is authored, not measured (edit16 D6, item 32e).

### 4.6 Rules (Rules tab)
"How the world is generated, as data." (shots/state_rules.png)
- Scope selector first: Whole region, a class, a zone (zone + class as a second select when the setting has classes).
- A rule row: plain name, current effective value, where it comes from ("Region default", "Class: residential", "Zone: Harbour hill"), a control
  typed by the registry (number with unit and bounds, enum, switch, material), and a chip "live preview" or "compile to see".
- "Why this value?" opens the precedence list (edit16 2.4 EXPLAIN): every candidate from built-in default to feature edit, the winner bold, losers struck.
  This is the answer to "why is this kerb 150 mm" without reading code.
- Search over all registered settings; tiers common / expert / structural (edit16 registry `tier`): expert is a disclosure, structural is
  region-scope only and says so.
- Setting a rule is a change like any other: one chip in the timeline, undoable, saved, compiled.
- Selecting a road or kerb and pressing "Open rules" lands here filtered to that feature's class, with its zone preselected.

### 4.7 Look (Look tab) and preview targets
Sun direction, sun height, exposure, four presets (morning, noon, evening, overcast). View-only: never written to the op log (the live editor's
"Look (preview only, not saved)"). The viewport surround and sky are neutral grey in both themes so colour judgement does not shift with the theme.
"Preview target" (top bar): Neutral reference is the default and the definition of "final look" (edit7 summary 3: glTF metallic-roughness,
neutral sun/sky/tonemapping). Other targets are adapters that may add a "how it will differ" note; the edits are identical for all (item 29).

### 4.8 Place (P)
Click to plant one tree or object from a small catalogue; drag while placing to rotate. For areas, the tool strip points to the density rule on a
zone (4.6) instead of offering a spray can: one mechanism for "many", which is data (a rule), and one for "this one" (an op).

### 4.9 Before / After
Hold `\` (or the Before button) to see the last compiled world without the session's changes; release to return. The badge says "Before".
A draggable swipe divider (edit7 T8) is a later refinement.

## 5. Shortcuts

Single letters select tools; nothing destructive is on a bare key. Full list in the mockup (`?`, shots/state_keys.png).

| key | action | | key | action |
|---|---|---|---|---|
| V B Z M P | Select, Sculpt, Zone, Paint, Place | | Ctrl+Z / Ctrl+Shift+Z | undo / redo pending |
| [ ] | brush radius | | Ctrl+S | save changes |
| Shift+[ ] | brush hardness | | \ (hold) | before / after |
| 1 2 3 4 | brush mode | | Tab / Shift+Tab | next / previous feature |
| Esc | cancel drag, then draft, then selection | | arrows | nudge the focused handle (Shift = large step) |
| Enter | close zone / commit field | | ? | shortcut sheet |
| Alt (hold) | free drag without snapping; Alt+click picks a material | | T | top-down plan view |
Compatible with the live editor's V/H/T/M where they overlap: V and M keep their meaning; H (height) folds into Select (the handle is always
there); T (move tree) folds into Select (drag the tree). Keys are data in one table so a remap panel is cheap later.

## 6. Undo model

One model, three levels, each with its own honest verb.
1. Pending changes: Undo/Redo (Ctrl+Z) walk a linear stack of gestures. Unlimited within the session. This is what the live editor does
   ("Undo (pending)").
2. Saved changes: cannot be un-typed, so the verb changes. Selecting a saved or compiled chip in the timeline offers "Revert". Revert adds a new
   pending change that removes/supersedes it (the live `/api/remove` and batch-supersede paths; edit7 T8 "forgiving rule"). It is itself
   undoable until saved, and the history keeps both. The live "Undo last save" button becomes "Revert" on the last saved group.
3. Compiled changes: same as saved; the compile simply follows the next save.
Ctrl+Z with nothing pending does nothing and says so in the status line ("Nothing pending to undo. Revert saved changes from the timeline.").
It must never silently remove a saved op (edit7 T8).
During a save the pending set is frozen (the live editor refuses edits mid-save, edit19 driver `race` check); the UI shows the Save button busy and
queues nothing.
Concurrency: a stale base (`OPS_STALE` / base_sha mismatch) is a refusal card with "Reload and keep my changes": pending changes are re-applied
on the fresh log and anything that no longer applies is listed, not dropped.

## 7. Timeline (the op log, readable)

One chip per change, oldest left, newest right, a thin divider where state changes (compiled | saved | pending). Chip = state dot + sentence
written from the op ("Depot: height 18.0 m", "Zone "Harbour hill"", "Tree density 40/ha in "Harbour hill""). Clicking a chip selects its feature
and offers Remove (pending) or Revert (saved/compiled). Hover shows id, op kind and state. A "Details" toggle shows the raw op JSON for people
and agents who want it (hidden by default, P7). Batches made by one gesture are one chip. Long histories collapse older compiled chips into
"+ 214 earlier" (ESTIMATE of need; cheap).

## 8. Compile and performance affordances

- Save writes the op batch, then the compile starts by itself in the background (item 30b). There is no separate "Compile" step to remember;
  a "Compile again" action appears only after a failed or cancelled job. (The live UI has two buttons, Save edits and Compile edits.)
- The job is a line in the bottom bar: step name + thin progress bar (shots/state_compile.png). Editing continues. Changes made during a
  compile stay pending/saved and the badge stays "Approximate" until a compile that includes them returns.
- When it returns: changed features are swapped in place, counters move from saved to compiled, the badge turns "Final", and the dashed amber
  outlines disappear. If the compiled result differs visibly from the preview on a feature, that feature flashes its outline once (motion that
  answers an action; disabled under reduced-motion) and the status line says "3 features changed shape in the compile".
- Expected times are stated, not hidden: about 15 s for the 0.375 km2 window, about 40 s per km2 (LOCAL-MEASURED / ESTIMATE, edit14, edit16 D5).
  For 2 x 2 km windows (item 32d) the compile is minutes (ESTIMATE about 160 s by the same linear rule) until incremental compile exists, so
  the preview has to carry the session; that is why "live preview" vs "compile to see" is labelled per rule.
- Preview detail: "Auto" renders full detail while idle and drops to a coarser terrain/instances LOD during a drag or stroke, restoring within
  about 200 ms of release (HYPOTHESIS; needs measurement in three.js on the real window). The Look tab exposes Auto / Always full / Fast.
- Far-field: outside the edit window the world is shown dimmed and coarser, never editable; the window edge is a thin line on the ground.
- Heavy evaluations (stack re-evaluation over 2 x 2 km: 1e6 nodes at 2 m) run in a Web Worker with the last result shown until the new one
  lands, and a small "updating" spinner on the layer row (ESTIMATE; edit16 budgets node evaluations at 2e8 per layer for the compiler).
- Nothing blocks on the network: every server call has a visible in-flight state and a timeout message.

## 9. Errors and refusals

One component, the refusal card (bottom-centre of the viewport, non-modal, `role="alert"`), three parts:
```
  Ground near a bridge or road structure cannot be sculpted          <- what, in plain words (title)
  The stroke reached a road that sits on a structure. Sculpt         <- why + what to do instead
  outside the hatched area, or shorten the brush radius.
  [Dismiss]                                   OPS_TERRAIN_REFUSED     <- action(s); code small, for bug reports
```
- Text is chosen by CODE from a fixed table on the client; the server sends code + op id only (this is the live privacy contract: messages chosen
  by code, static text; privacy.py). The card never prints server-provided free text.
- Privacy refusals show exactly the generic sentence "This feature or location cannot be edited here" with no reason, no hatch, no pre-flight
  hint, no distinguishing code beyond what the server already returns, and no handles or details in the inspector (shots/state_privacy.png).
  The UI must not make a protected place more findable than an unprotected one: a locked feature is drawn like any other feature until clicked.
  The mockup follows this (its locked building looks like any other until clicked). The red pre-flight ring is only for refusals that are
  public knowledge (bridges, corridors, window edge). Known mockup gap: its brush refuses near the locked building only on release, but a
  real pre-flight must also stay silent there, and repeated probing can still map a refused area; that residual is the server design's (EDIT-19) to bound.
- Refusal families and their presentation:
  | family (codes seen in compiler/ops) | where shown | action offered |
  |---|---|---|
  | not editable by design: OPS_NOT_EDITABLE, OPS_FOOTPRINT_DEFERRED | card on click | "Open rules" (the rule that controls that feature) |
  | place refused: OPS_TERRAIN_REFUSED, OPS_OUTSIDE_REGION, OPS_UNSUPPORTED_TERRAIN | pre-flight (red ring, hatch) + card on release | none; gesture leaves no change |
  | value refused: OPS_BAD_VALUE | inline at the field (red outline + bound: "0.5 to 500 m"); the handle stops at the bound | fix in place |
  | stale / conflict: OPS_STALE, OPS_CONFLICT, OPS_AMBIGUOUS | card | "Reload and keep my changes" |
  | compile-time: OPS_NEIGHBOUR_CHANGED, OPS_TERRAIN_NEIGHBOUR_CHANGED, OPS_NOT_REALISED, OPS_NOT_ENABLED | card + red dot on the chips of that save; feature outlined | "Show the change", "Revert it" |
  | write uncertain / network: OPS_WRITE_UNCERTAIN, NETWORK | card that stays until resolved | "Check again" (re-read the log; never auto-retry a write) |
  | privacy: UI_REFUSED and generic messages | generic card only | none |
  | anything unknown | generic "That change was refused" + code | "Copy details" |
- A refused gesture changes nothing and adds no chip (LOCAL-MEASURED in the mockup: ops stay at 3 after the refused stroke, shots/log.json).
- No permanent "last error" box. The last five refusals are in the `?` sheet under "Recent messages" for people who dismissed too fast.

## 10. Accessibility

- Every action reachable without a pointer: tools by key and by tab order; features by Tab; handles by arrow keys (height, pitch, corner nudge);
  stack reorder by buttons; zone corners by typed coordinates in the inspector. The mockup implements Tab/arrow height nudge as the pattern.
- Visible focus: 2 px outline in text colour on every control and on the viewport canvas.
- Live regions: truth badge, counters and compile job are `role="status"` (polite); refusals are `role="alert"`.
- State is never colour-only (section 3). Contrast: text on panel at least 4.5:1 in both themes (ESTIMATE from the token values, not yet measured
  with a checker); state hues are darkened in the light theme.
- Scene handles are white with a dark outline and at least 10 px, hit area 24 px; hatches and dashes distinguish approximate and masks for people
  who do not separate amber/green/violet.
- `prefers-reduced-motion` disables the compile flash and any transitions. No timed dismissals: cards stay until dismissed or superseded.
- Text scales with the browser font size; the inspector scrolls; the bars wrap their secondary items into the `?` sheet before they clip.
- Honest limit: a 3D sculpting tool is not fully usable with a screen reader; the Rules tab and the timeline are, and they reach every setting
  (DEDUCED from P7: rules are forms).

## 11. Onboarding: the first 60 seconds

No tour, no modal. A three-step coach card in the bottom-right corner that advances when the user DOES the thing (shots/state_onboard.png):
1. "Click a building. Then drag its white handles." (advances on the first change)
2. "Shape the ground. Press B and drag on the ground. The ring shows how far the brush reaches." (advances on the first stroke)
3. "Save when it looks right. Nothing is written until you save. ... the badge turns from Approximate to Final."
Skip is always there; the card never returns after Done/Skip (stored in localStorage, per browser). The empty states do the rest: the empty
inspector says what to click, the empty timeline says "Your changes appear here, oldest first", the empty zone list says "Press Z and outline an area".
Second-minute discovery: the Terrain and Rules tabs each open with one sentence that says what they are; `?` lists everything.
Target (HYPOTHESIS to test with the owner): a first-time user changes a building height, sculpts once and saves within 60 s without reading docs.

## 12. Visual language (tokens)

Subject: a surveyor's instrument crossed with a sculptor's bench. Quiet, exact, tool-like; the scene is the art, the chrome is the frame.

Colour (dark is the default for look-dev; light is equal, not an afterthought):
| token | dark | light | use |
|---|---|---|---|
| bg | #17191b | #dfe1e4 | page behind panels |
| panel / panel2 | #212427 / #292c30 | #f4f5f6 / #e9ebed | bars, inspector / rows |
| line | #363a40 | #c9cdd2 | 1 px separators only |
| text / muted | #e7e8ea / #9ba1a9 | #1c1f23 / #5d646d | |
| control / hover | #2f3338 / #3a3f45 | #e2e5e8 / #d5d9dd | |
| on (active tool, primary) | text colour inverted | same | the ONLY emphasis is inversion, never a hue |
| viewport surround | #4a4d50 | #8d9093 | neutral grey, no tint |
| state: pending / saved / compiled / refused | #e2a336 / #5a9be0 / #4fb286 / #e0604f | #a86a00 / #1f66b8 / #1c7a53 / #b83a2a | dots, hatch, card edge |
| mask | #b678e0 | #7d3fb0 | zones in the scene and zone dots |
In-scene tool graphics (handles, rings, outlines) are white with a dark halo: readable on any material and in any light, and still achromatic.
Range sliders and focus rings use the text colour (no browser blue).

Type: the system UI face (`system-ui` stack), one family, no web font (no downloads; also renders the user's script). 13 px body, 12 px
secondary, 15 px for sheet titles; weights 400 and 600 only; `tabular-nums` everywhere so numbers do not jitter while dragging. Monospace only
for things that are literally code: hashes, op ids, refusal codes. Sentence case. No all-caps labels.

Spacing and shape: 4 px unit; bars 40/48 px; rail 48 px; inspector 328 px; control radius 5 px, floating cards 8 px, panels square. Borders
are 1 px lines; no shadows except the text halo in the viewport. Icons: 20 px, 1.6 px stroke, drawn inline (no icon font).

Motion: none by default. Allowed: the compile progress bar, the one-time outline flash when the compile changes a feature. Nothing eases in.

Restraint checklist: no engine or product branding; no gradients in chrome; no badges that are not state; one primary button on the whole page
("Save changes"); explanations appear when relevant and leave.

Copy: plain verbs, the same word for the same thing everywhere (change, save, compile, zone, layer, rule, revert). "Op" appears only in Details.

## 13. Acceptance criteria for an implementation of this design (measurable)

A1 With any pending or saved-uncompiled change, the string "Final" appears nowhere; with none and a matching compile, "Approximate" appears nowhere.
A2 Every gesture type produces exactly one timeline chip and one undo step (driver test per tool).
A3 A refused gesture leaves the op count and the scene unchanged and shows a card whose text comes from the client table for that code.
A4 A privacy refusal renders the generic sentence only; DOM and canvas contain no reason, id or styling that differs from an ordinary
   not-yet-clicked feature (scan test over the rendered page, in the style of the EDIT-19 token scan).
A5 All tools and all inspector actions are reachable by keyboard (scripted tab-through reaches each control; height, pitch and stack order
   changeable by keys).
A6 No engine name in any static file (extend the existing engine-name scan to every new file).
A7 Core modules import nothing from the DOM or three.js and run under plain `node` (MIGRATION.md section 3).
A8 Existing tests stay green at every migration step (list in MIGRATION.md).

## 14. Evidence from the mockup run (LOCAL-MEASURED, shots/log.json, Chromium headless 1500 x 900)

- Real pointer events: select a building, drag the height handle (tag "height 15.0 m to 27.2 m (9 storeys)"), drag a corner, sculpt a stroke,
  attempt a stroke on the no-sculpt strip (refused, op count unchanged), undo twice + redo, save (2 saved, job running, badge "Approximate"),
  wait (2 compiled, badge "Final"), draw a 4-corner zone closed with Enter, add a Terraces layer bound to it, paint a second zone.
- 0 console errors, 0 uncaught exceptions, 0 requests that are not `file://`.
- Not measured: usability with a person, frame rate, any real compile.

## 15. Open points this design does not settle

U1 Footprint polygon editing (edge/vertex handles, snapping) is drawn only as box corners; the real op is deferred in the live editor.
U2 Stack reorder semantics in the op model (4.5).  U3 Painted mask tracing quality vs raster masks (Q3).
U4 Preview LOD and Worker budgets are estimates.  U5 Community editing (accounts, review, conflicts) is out of scope; the timeline, revert
and scope model were chosen so they extend to it (per-author chips, proposed/accepted as further states) but nothing here designs it.
