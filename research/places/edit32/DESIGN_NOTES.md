# EDIT-32: Sculpt ground (B), the first terrain brush of the editor

Role: designer-implementer. Date 2026-12-14. HEAD d93c1d7, nothing committed. Labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS.
Design it implements: research/places/edit22/UI_DESIGN.md 4.2, 4.5 (one layer only), 9; MIGRATION.md step S7.

## 0. Design note (written before the code)

Root invariant: **the op log is the only truth and the compile is the only judge.** The brush adds whole `terrain.sculpt` ops to the pending set; the
preview is a client of the same arithmetic; every refusal the page shows before a gesture is advisory and can only be stricter than the compile.

Owners, readers, writers:
| thing | ONE owner | readers |
|---|---|---|
| stroke schema and limits | `compiler/ops/sculpt.py` (`check_op`, constants) | server `build_op` (calls `check_op`), JS `core/terrain.js` (port, parity-tested) |
| height delta of a stroke set | `sculpt.evaluate` (compile) | JS `T.evaluate` (preview; port, parity-tested) |
| "may this stroke compile" | `merge.Ctx.apply_terrain` (plan), `pipeline_real._sculpt_gate` (verifier) | page pre-flight `T.preflight` (subset: window edge, structures, survey coverage) |
| pending strokes | `core/session.js` pending map, key `@terrain` -> `{strokes: [op]}` | timeline, counters, save planner, preview |
| request allowlist of the editor | `server.REQ_KEYS` + `SCULPT_REQ` | `Session.build_op` |
| which sentence a refusal shows | `core/refusals.js` table, by code | the one card element |

What it replaces: the "not built" sculpt rail button and the placeholder Terrain tab. Nothing in the compiler's sculpt path was changed.

Failure cases considered: stroke refused mid-drag (whole gesture cancelled, pending restored exactly, card shown); save refused (pending kept); compile refused
(saved strokes stay saved, card by code, "Take back last save" removes them); page closed with pending strokes (lost, as every pending change);
server restarted (token changes; READ_REFUSED card, existing behaviour); ids reused (stroke ids carry a millisecond stamp and a sequence, and are bumped
past every id already in the log); stale base (existing OPS_STALE path); strokes from another writer whose ids sort after ours (the preview still
evaluates in id order, as the compile does; only "my new stroke is applied last" is lost); ground the page cannot read (tool off, with the reason).

## 1. What was built

Server (`compiler/ops/ui/server.py`, `privacy.py`, `compile_job.py`; `compiler/cli.py`):
- `REQ_KEYS` grows by exactly `sculpt.FIELDS`. A `terrain.sculpt` request is closed-world on its own (`SCULPT_REQ`: op, id, why, intent, confidence, base_sha,
  author, author_class + the sculpt fields), must pass `sculpt.check_op` (the ops validator's own function), and is refused with `OPS_TERRAIN_NOT_ENABLED`
  when the region has not opted in. A sculpt field on any other op is `OPS_UNKNOWN_FIELD`.
- `api._editor_channel`: **no change was needed** (LOCAL-MEASURED): it refuses only `zone.set` / `rule.set` (schema `V3_OPS`); `terrain.sculpt` is a /2 op that was
  kept out of the editor by `REQ_KEYS` alone. Zone and rule ops stay refused (tested).
- `GET /api/terrain` (read-only): the compile's node grid (window corner, `drape_cell_mm`, nx, ny), an affine fit region mm -> release frame (so the page can
  place the brush; LOCAL-MEASURED rms 0.108 mm on the Fells window), the no-sculpt ground (the compile's own structure survey buffered by clearance + locality
  margin + 0.2 m, simplified by <= 0.1 m, **clipped to the window**), the survey's coverage box clipped to what a stroke of this window can ask about, limits.
- `session.sculpt = {enabled, why}` with `why` in `SCULPT_OFF | SCULPT_MODE | SCULPT_NO_SURVEY` (the page words it).
- compile job: `job.code` (vetted refusal code of a failed compile) and `job.verification` (`ACCEPT` + the three counters of the manifest's verification block).
- `compile-region` now prints one JSON error line with `code` for a refused op layer instead of dying with a traceback (before: the editor could only say
  "compile failed (exit 1)").
- `privacy.SAFE_MSG` + `OPS_TERRAIN_REFUSED`, `OPS_TERRAIN_NEIGHBOUR_CHANGED` (static sentences), so `/api/check` no longer turns them into `OPS_BAD_VALUE`.

Page:
- `static/core/terrain.js` (DOM-free): evaluator port, schema check, node windows and budgets, pre-flight, brush -> op, stroke ids, path simplification,
  availability and its sentences, verification sentence.
- `editor3d.js`: tool `sculpt` on the rail (key B); brush drawn on the ground (solid ring = radius, dashed ring = full-strength core, two faint bands for the
  falloff, a stem with a dot = the height of Raise/Lower, a level dashed ring = the Flatten target); modes Raise / Lower / Flatten / Smooth (keys 1-4);
  `[` `]` radius, `{` `}` core; options strip next to the truth badge; live preview on the release's own ground meshes; hatched no-sculpt ground and a red
  ring with "cannot sculpt here" before the press; a stroke that reaches such ground while dragging is refused whole on release; one stroke = one pending
  change = one timeline chip = one undo step; Terrain tab layer "Hand sculpting (n strokes)" with the label **authored**, the stroke list, the locked
  "Measured ground" row and, after a compile, "Verified: only ground inside the strokes changed. c of r released records changed, k of them inside the
  stroke area."; region not opted in: rail button stays visible, dimmed, `aria-disabled`, with the one-line reason in its tooltip, the status line and the
  Terrain tab.
- `core/refusals.js`: cards for OPS_TERRAIN_REFUSED (reworded), OPS_TERRAIN_NEIGHBOUR_CHANGED (reworded), OPS_TERRAIN_NOT_ENABLED, OPS_UNKNOWN_FIELD,
  SCULPT_MIXED, SCULPT_STROKES_FIRST, SCULPT_BUDGET.

Modes: the op has `offset`, `level`, `smooth`, `ramp`. The brush offers Raise and Lower (`offset`, sign of `dz_mm`), Flatten (`level`, target = the ground
under the first press) and Smooth (`smooth`, passes). `ramp` (two points, two heights) is ported and parity-tested but has no gesture yet.

## 2. Parity maths

`core/terrain.js` is a port of `sculpt.check_op`, `plan_windows`, `evaluate`, `_distance_um`, `_weight_ppm`, `_fdiv_round`:
- heights integer mm, weights integer ppm, distances integer micrometres; node (j, i) at (x0 + i cell, y0 + j cell); ops in ascending id order.
- distance = exact floor(sqrt(n) * 1000): a float estimate, trusted only when its fraction is further than max(1e-6, 1e-13 x) from an integer (the Python
  rule), otherwise BigInt `isqrt`. Line distance = exact floor(|cross| / sqrt(den) * 1000), same rule, BigInt `isqrt(cross^2 * 10^6 / den)`.
- weight: `u = ((r_um - d) * PPM) // span`, `w = (3u^2 PPM - 2u^3) // PPM^2` in BigInt (3u^2 PPM reaches 3e18, beyond 2^53).
- every other product is < 2^53 and done in doubles with an exact floor division (`fdiv` corrects the quotient by the remainder).
- `evaluate(..., delta0)` lets the drag evaluate only the newest stroke on the cached delta of the older ones; tested equal to one full run.
Test `Parity` (compiler/tests/test_edit32.py): 17 vectors (every mode, hardness 0 / 1000, negative and maximal dz, off-grid paths, 8 smooth passes, both ramp
directions, out-of-order ids, 12 overlapping strokes, 30 seeded random strokes, nodes at exactly the radius and exactly the core edge) on a 90 x 90 grid at
UTM-sized coordinates with integer relief: every node and the statistics equal. Also: constants, `check_op` codes on 27 ops, window refusals, margin and box.

What the preview is NOT exact about (said in the Terrain tab): (1) base node heights are rasterised from the displayed ground triangles (float32 release
geometry; ESTIMATE within a few mm of the compile's Field; nodes no ground triangle covers take the mean of their neighbours), which matters for Flatten
and Smooth, not for Raise/Lower; (2) the displayed meshes are the release's triangles moved by the bilinear node delta, the compile drapes again; (3)
buildings, trees and other features on changed ground do not move in the preview. The truth badge therefore stays "Approximate preview" until the compile.

## 3. Refusals on this path (LOCAL-MEASURED by reading the code)

There is **no `VERIFY_*` refusal code** in the compiler (the task text assumed some). A verifier refusal is `OPS_TERRAIN_NEIGHBOUR_CHANGED`; the verifier's
violation codes (UNCOVERED_CHANGE, ...) ride in its problem list and are not shown. Test `Cards` reads the codes out of `sculpt.py`, `apply_terrain`,
`_sculpt_gate`, `_sculpt_private_gate`, `build_op` and `gate`, and requires a plain-words card for each.
`OPS_TERRAIN_REFUSED` has two causes in the compiler: a structure (or unknown survey) near the stroke, and a change log that mixes strokes with other edits
(`schema.experimental_exclusive`). The page can see which and shows `SCULPT_MIXED` for the second.

## 4. Privacy

- The sealed window is at least 135 m clear of every zone; a stroke's support + margin reaches at most about 8 m beyond the window; the zone test of a
  stroke uses 45 m. DEDUCED: inside a sealed window no stroke can be refused for a private reason, so the pre-flight has nothing to hide; it also has no
  input that could say so (the server sends structures of the public survey only, clipped to the window). A private refusal, if one ever came, is the
  existing generic `OPS_NOT_ENABLED` card: no hatch, no red ring, no hint.
- `/api/terrain` leaves through the same egress scan as every JSON body. Residual: the clipped coverage box shows where the OSM acquisition box ends when
  that is within about 30 m of the window (Fells: 5.9 m west, 0.9 m south of the window).

## 5. Not built

Zones and Zone tool (Z); generated layers (rolling noise, terraces); rules tab; stack reorder, layer on/off; paint-to-polygon; ramp gesture; radius grip on
the ring and Shift+wheel; per-stroke revert of a SAVED stroke (use "Take back last save"); Web Worker evaluation; preview LOD; buildings/trees following
the ground in the preview; a second change log per session (see owner question 1).

## 6. Limits found (residuals)

R1 One change log per session + the compile's "strokes alone in their log" rule: the editor refuses to mix (brush off with the reason when the log holds
   building/material/tree changes; those changes refused with a card when the log holds strokes).
R2 Each editor compile of a stroke layer rebuilds the verifier's baseline inside the job store (deleted with it): always the cold time.
R3 On the Fells window the structure survey ends 5.9 m beyond the west edge and 0.9 m beyond the south edge, so a band of about 24 m (west) and 29 m
   (south) is hatched no-sculpt. A wider OSM acquisition removes it.
R4 The hatch is drawn per 2 m cell (blocky edge); the ring test is the exact one.

## 7. Owner questions (AskUserQuestion-ready; default first)

1. Strokes and building edits cannot share a change log today (compile rule). Until that is lifted: (a) keep one log, the editor refuses to mix and says why
   [built]; (b) give each session two logs (one for strokes); (c) wait for the compiler to allow mixing.
2. Brush strength: (a) a real height in metres per stroke, 0.5 m default, slider to 5 m [built]; (b) a 0-100 % strength with a separate maximum height;
   (c) pressure-like build-up while the pointer rests.
3. Falloff look: (a) solid ring + dashed full-strength core + two faint bands, white, red when refused [built]; (b) a soft filled disc; (c) ring only.

## 8. Evidence (LOCAL-MEASURED, 2026-12-14)

Browser: Chrome (the owner's, through the browser extension), real pointer and keys, on the REAL Fells window: release `open3dearth-data/edit31fells/out` served with a region copy
whose only difference is `params.terrain_sculpt: "ops"` (`open3dearth-data/edit32/fells_sculpt.region.json`; the seal compares identity and input digests, not params).
- B selects the tool, Terrain tab opens; ring follows the ground; hatch along the west edge (R3).  `shots/fells_1_brush_ring.jpg`
- drag = 1 pending stroke, 1 chip "Ground: raise 2.5 m, radius 12 m", layer "Hand sculpting (1 stroke)", badge Approximate; Undo -> 0 strokes, Redo -> 1.  `shots/fells_2_stroke_raise.jpg`
- Flatten (target 5.50 m = ground under the press) and Smooth strokes: 2 more chips. Red ring + "cannot sculpt here" before the press.  `shots/fells_3_red_ring_before_press.jpg`
- a drag from free ground into refused ground: refused whole on release, pending count unchanged, card.  `shots/fells_4_refused_whole_card.jpg`
- the pointer lands where aimed: a drag aimed at region mm (362400000, 4349806000) -> (362412000, 4349810000) saved path [[362400000,4349806000],[362411900,4349809900]].
- Save (Ctrl+S) of a 0.6 m raise across a street with kerbs: compile REFUSED, card "This stroke would move more than the ground under it", code
  OPS_TERRAIN_NEIGHBOUR_CHANGED small; "Take back last save" removed it.  `shots/fells_5_compile_refused_card.jpg`
- Save of a 1 m, 8 m dab at (362430000, 4349810000) (the same stroke as the verifier's accepted Fells case `flata`): compiled in 140.4 s on the shared machine, badge
  "Final. Compiled world 3ada154", Terrain tab "Verified: only ground inside the strokes changed. 8 of 7724 released records changed, 8 of them inside the stroke
  area."  `shots/fells_6_saved_compiled_verified.jpg`
- region without the flag (`fells_off.region.json`): B does not select the tool; rail button dimmed; reason in the status line and the Terrain tab.  `shots/fells_0_region_not_opted_in.jpg`
- one evaluation of a 60 m radius, 2-point stroke on the Fells grid (97 x 376 nodes): 3 ms in the page.
Toy region: driven through the server tests only (`Served`: write gates, /api/terrain, verified compile, refused compile, mixed log), not in the browser.

OBSERVATION worth the owner's attention: on Fells a modest stroke that crosses a street is refused by the compile (things that follow the ground sit there); open ground
between streets is accepted. The pre-flight cannot predict this refusal (it would need the verifier's dependency knowledge), so the artist learns it only after the compile.

Fail-first: `test_edit32.py` on a `git archive` of HEAD d93c1d7: 11 failed, 4 errors, 1 passed (the control `test_no_verify_code_is_invented`).

## 9. Tests (LOCAL-MEASURED; TMPDIR=/tmp nice -n 19, one process at a time)

New: `compiler/tests/test_edit32.py` 16 tests (28 subtests): Parity 4, Core 5, Cards 3, Served 4 (toy region with a synthetic bridge; one verified compile, one refused).
Changes to older test files (extensions, no assertion weakened):
- `test_ui_contract.py`: `CORE_FILES` + `core/terrain.js`; the list of read routes the editor may call + `/api/terrain`.
- `test_editor3d.py`: the same route list + `/api/terrain`.
- `test_ui_contract, test_editor3d, test_edit9, test_edit11, test_edit15, test_edit19, test_edit21, test_edit30`: the node helper passes the program on stdin (`node -`) instead of
  as one `-e` argument. Reason: the editor bundle (core + editor3d.js) is now 148 kB and Linux limits ONE argument to 128 KiB ("Argument list too long"). 10 call sites, same programs.
Two rules of older suites that caught my first version (fixed in the page, not in the tests): no class or markup named "locked" (privacy A4 scan) and no translucent text
(the dimmed rail button now uses the edge colour and a dashed border, not opacity).
After the last edit: test_edit32 + test_ui1 + test_ui_contract + test_edit15 + test_edit19 + test_edit21 = 128 passed; test_edit25 + 27 + 29 + 31 = 53 passed;
test_editor3d + test_edit9 + 10 + 11 + 12 + 30 = 99 passed. test_ops + test_terrain1 + test_terrain3 = 157 passed (run before the last two edits, which touched only
app.css and one test list; those suites read neither).
