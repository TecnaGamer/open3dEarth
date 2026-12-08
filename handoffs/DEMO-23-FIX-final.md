# DEMO-23-FIX final (implementer, sonnet). Round 1 committed as 4558942; follow-up below NOT committed.

Findings 1, 2, 3, 4, 5, 7 of `reviews/DEMO-REV-codex.md`. Each was checked against the code first; all are real
(LOCAL-MEASURED by the fail-first run). 6 left as dispositioned.

## Fixes (round 1)
- **Input (1, 4):** new `compiler/adapters/beamng/spec.py` is the one reader for shapes, observations, street and
  furniture specs and sources, replacement index, route: size limits (16 MiB spec, 256 MiB source), no NaN, Infinity,
  overflow, over-long integers or deep nesting. Shells: bounded counts, integer indices in `[0, n)` (also enforced in
  `mesh_closed`), finite bounded coordinates. Every observed fact value is now range-checked on load.
- **Lane rule (2):** replacements, shapes, trees, street, facades or furniture turn the lane check on. Trees,
  pollards, rails and wires (no collision) are checked too. `run.py build` exits 3 when the route then fails
  (obstruction, gap or step), 2 for broken references. Package and reports are still written on exit 3. The facade and
  furniture gates still raise. Shells must stay within 3 m of the released building's XY bounds (new threshold, my
  choice; the real file passes).
- **Awnings (3):** observed awnings need 2.5 m headroom over the whole footprint (underside above a point minus ground
  there, exact; surfaces up to 60 degrees steep), in addition to the old probes.
- **Open-only sources (5):** a source record is copied only on positive evidence that it is open (dict
  `licence_class: OPEN`, or text naming PD/CC0/CC BY/CC BY-SA/ODbL and not PRIVATE / NOT cleared).
- **7:** the assertion now expects `brick_tan`.
- DESIGN.md section 19 records the rules.

## Evidence
- Tests 2, 6, 7, 9, 10, 12, 13, 14, 19, 20, 22, 23: 182 tests, all OK on the final tree.
- Fail-first: `test_demo23.py` on bf2676b gives 11 failures + 3 errors of 17. The 3 that pass there are controls (good
  shell loads; steep sliver is not ground; headroom judged where the ground is). The old assertion of finding 7 passes
  with a deliberately wrong `nearest_wall`; the new one fails.
- Byte check: demo23 flags built to `<data>/build/demo23fix` (exit 0, route pass) against `<data>/out/demo23/package`.
  179 files each; **only `items.level.json` differs**, by `ScatterSky` `elevation` 45.1 / `azimuth` 247.5. That is
  DEMO-24 (042481d, committed while I worked), not this change. `route.json`, `cameras.json`, `check_report.json`,
  `facade_layouts.json` are identical. `build_report.json`: the PRIVATE `city` source removed, plus DEMO-24's
  `daylight` fields. `README.md`: DEMO-24 text only. The zip was not compared separately.

## Follow-up: one overhead-room rule (second clearance round; NOT committed)
Round 1 left balconies and drawn awnings on point probes. Root cause of both rounds: clearance was decided at each
element's own sample points. Now `Facades._headroom` is the only rule (DESIGN.md 15 F5 and 19): exact least headroom
over the footprint, used by balconies (both paths), drawn and observed awnings, fascias, courses and cornices. Bands
had no ground check before. `_ground_under` and the protrusion probes are gone (floor probes remain only for z0 and
ground-floor doors and windows). 2.5 m everywhere; drawn awnings were previously allowed 2.3 m.
Second defect found on the way: ground higher than the element was treated as "another level" (a raised street read
as no ground). Surfaces now count up to 2.5 m above the element's top.

Choices for the coordinator:
- A drawn awning short by at most 0.2 m (the former allowance) is mounted that much higher, its top then overlapping
  the fascia by up to 0.15 m. Without this, the 115 moved awnings would be dropped and DEMO-19's test would fail.
- Bands and fascias are cut back (0.5 m pieces) instead of dropped whole.
- Exempt: plinth and door step (start at the ground), sills, lintels, door heads (shallow opening trims).

Measured (LOCAL-MEASURED, `<data>/build/demo23fix` -> `<data>/build/demo23fix2`, 64 of 354 buildings change):
- balconies 6481 -> 6418: 63 dropped, each door becomes a window;
- drawn awnings 295 -> 284: 115 moved up, 11 dropped; observed awnings 37 unchanged;
- cornice runs: 130 dropped, 24 shortened; courses: 21 dropped, 6 shortened; fascias: 38 dropped, 8 shortened
  (1067 m of band removed in all). Low walls (cornice underside under 2.5 m) are part of the cornice number.
- Per building (id suffix): 002678 34 balconies, 8 fascias dropped + 1 cut; 002463 17 balconies, 11 fascias + 1 cut;
  002551 30 awnings moved, 1 dropped, 8 cornices dropped; 002535 38 cornices; 002580 24; 002579 16; 002489 15 awnings
  moved. Full per-building list: rerun a layout diff of the two `facade_layouts.json`.
- Independent check (5 cm point grid, not using `_headroom`): protrusions under 2.5 m went from 415 on 64 buildings
  (63 balconies, 126 awnings, 46 fascias, 27 courses, 153 cornices) to none.
- Build exit 0, route pass, facade lane gate pass. Facade generation CPU 79 s -> 86 s (one run each).

Building 002678 (LOCAL-MEASURED heights, relative to its z0; cause DEDUCED): the wall base is at -0.4 m. Along the
south walls released footway, road and terrain lie flat at +3.5 to +3.8 m out to 40 m; along the north walls the
ground is at -0.3 to +1.5 m. So the building stands against a raised street (dike or embankment type, split level),
not on a podium, and the ground mesh there is the street itself. One z0 per building (median of the wall probes)
counts storeys from the low side, so first-floor balconies on the south side sat at 0 to 1 m. Not checked against
imagery. Terrain also reaches inside the footprint along one wall.

Evidence: tests 2, 6, 7, 9, 10, 12, 13, 14, 19, 20, 22, 23: 186 tests, all OK. Fail-first: the 4 new tests in
`test_demo23.py` fail on 4558942 (balcony, drawn awning, fascia/course/cornice with a raised strip off the probes;
ground above the element).
Not covered: layouts supplied through `generate(layouts=...)` are built as given (no command-line path uses it);
ground-floor openings below a raised street are still judged by one probe each. No in-game check, no review.

## Failed attempts (why the awning rule has this shape)
1. Max ground over the footprint for all protruding elements, any up-facing triangle: near-vertical footway slivers
   read as ground up to 5 m high and removed valid elements.
2. Max ground against the awning's lowest point: removed 3 valid awnings whose high ground was at the wall, where the
   awning is 0.7 m higher.

## Residuals and notes for the committer
- Builds without any geometry option are still not lane-checked, and exit 0 on route gaps or steps (as before).
- A geometry-option build of a release with an existing route gap or step now exits 3 (not seen on demo23).
- `lidar_shapes.py run/render` CLI inputs (route, source and expected-walls JSON) and the ortho manifest do not go
  through `spec.py`; GLB and release files are covered by their own sha256 checks, not by size limits.
- No in-game check; no independent review of these changes yet.
