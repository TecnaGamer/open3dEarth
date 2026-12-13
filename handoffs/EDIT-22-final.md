# EDIT-22 final handoff: UI/UX design + clickable mockup for the 3D editor

Role: UI/UX designer (design + mockup only). Date 2026-12-13. Nothing under `compiler/` touched; nothing committed or staged.
All output is in `research/places/edit22/` plus this file.

## Done
- `research/places/edit22/UI_DESIGN.md` (371 lines): principles, information architecture, state vocabulary, tool set (select/handles, sculpt
  brush, zones/masks, paint, modifier stack, rules, look, place), shortcuts, undo model, timeline, compile/performance affordances,
  refusal presentation (incl. privacy), accessibility, onboarding, visual tokens, acceptance criteria A1-A8, open points U1-U5.
- `research/places/edit22/mockup/index.html` (580 lines, one file, vanilla JS/CSS, fake data, no network): building select with corner / height /
  pitch handles and number tag; terrain brush with radius ring, hardness ring, falloff bands, strength stem; zone by corners or by painting;
  terrain modifier stack (noise, terraces, smooth, offset; mask zone + slope; reorder; on/off); rules tab with a live tree-density rule and
  "Why this value?"; material palette; look tab; truth badge; state counters; op timeline with Remove/Revert; fake background compile;
  refusal cards (OPS_NOT_EDITABLE, OPS_TERRAIN_REFUSED with pre-flight, generic privacy); coach card; shortcut sheet; dark/light.
  Scripted states: `index.html#shot=<onboard|select|brush|mask|stack|rules|material|refusal|privacy|compile|final|light|keys>`.
- `research/places/edit22/shots/` 20 PNG + `log.json`; driver `research/places/edit22/shoot.mjs` (CDP, headless Chromium, 1500 x 900).
- `research/places/edit22/MIGRATION.md`: live-to-new component map, core/presentation split (core/, port/, view3d/, ui/, facade), steps S0-S10
  with the test gate, risks R1-R11.
- `research/places/edit22/OWNER_QUESTIONS.md`: Q1-Q5 with recommended defaults (layout, save flow, painted masks, colour/theme, build order).

## Evidence (LOCAL-MEASURED, shots/log.json)
Real pointer events in headless Chromium: select, height drag (tag "height 15.0 m to 27.2 m (9 storeys)"), corner drag, sculpt stroke, refused
stroke (op count unchanged), undo/undo/redo, save -> 2 saved + job + badge "Approximate" -> 2 compiled + badge "Final", polygon zone closed
with Enter, Terraces layer bound to it, painted zone. 0 console errors, 0 exceptions, 0 non-file requests.

## Assumptions and caveats (do not drop)
- The mockup is a 2D-canvas isometric toy with a fake compile and float maths. It validates layout, vocabulary and gesture flow only; nothing
  about three.js performance, preview accuracy, real compile time or the real op schema.
- I did not read edit11/edit12 notes, edit15/edit19 findings, edit7 SKETCH.html or server.py beyond the route table; the live JS was read as a
  function inventory, not line by line. The component map in MIGRATION.md is DEDUCED from that inventory and one screenshot.
- `app.js`/`editor3d.js` were being modified by other agents during this task; line counts and member lists will drift.
- Effort figures (about 20 agent-days UI, 10.5 of them without new compiler features) are ESTIMATES.
- Contrast ratios, preview LOD timings and Worker budgets are ESTIMATE/HYPOTHESIS, not measured.
- No usability test with a person was done; the "first 60 seconds" target is a HYPOTHESIS.

## Open questions (beyond the five owner questions)
- Stack reorder vs bytewise op-id order (MIGRATION R6): needs a compiler-side decision before the UI ships reorder.
- Privacy: repeated probing can still map a refused area whatever the UI does; that bound belongs to the server design (EDIT-19).
- Whether tests may have their JS loader extended to prepend core files (MIGRATION S1), or `editor3d.js` must stay one self-contained text.

## Failed attempts / notes
- A cleanup `rm` of old screenshots was blocked by the harness safety check; not needed (the driver overwrites the same file names). No stale
  files remain: the 20 PNG names are exactly the driver's set.
- First mockup pass had the tool-options strip overlapping the truth badge and greyed the privacy-locked building (a presentation leak);
  both fixed, and the brush pre-flight now stays silent for the privacy case.

## Remaining steps / continuation
1. Coordinator: show `shots/state_select.png`, `state_brush.png`, `state_stack.png`, `state_rules.png`, `state_refusal.png`, `state_light.png`
   to the owner and ask Q1-Q4 in one question call, Q5 in a second.
2. An independent reviewer (different model family) reads UI_DESIGN.md sections 3, 6, 9 and MIGRATION.md sections 3-5; the privacy presentation
   rule (UI_DESIGN 9, A4) deserves the closest look.
3. If Q1 = yes: start MIGRATION S0 (contract test) only after the current editor tasks land (R1).
Re-run the screenshots: `node research/places/edit22/shoot.mjs "$PWD/research/places/edit22/mockup/index.html" "$PWD/research/places/edit22/shots"`.
