# DEMO-23-FIX final (implementer, sonnet). NOT committed.

Findings 1, 2, 3, 4, 5, 7 of `reviews/DEMO-REV-codex.md`. Each was checked against the code first; all are real
(LOCAL-MEASURED by the fail-first run). 6 left as dispositioned.

## Fixes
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

## Open: balconies and drawn awnings (not fixed, needs a decision)
Finding 3 names observed awnings. Balconies and drawn (non-observed) awnings still use point probes, and the same
defect shows in the demo23 geometry. LOCAL-MEASURED on the final layouts (0.1 m grid, surfaces up to 60 degrees):
- balconies (rule 2.5 m): 55 of 5826 under 2.3 m on 5 buildings; 28 under 1.0 m, all on one building (id ending
  002678, least 0.00 m: terrain reaches the slab);
- awnings (drawn rule 2.3 m): 4 of 332 under 2.3 m on 2 buildings, least 1.33 m.
Applying `_ground_under`-style logic to them changes visible output, so it breaks the byte-identity condition. I
recommend a follow-up task.

## Failed attempts (why the awning rule has this shape)
1. Max ground over the footprint for all protruding elements, any up-facing triangle: near-vertical footway slivers
   read as ground up to 5 m high and removed valid elements.
2. Max ground against the awning's lowest point: removed 3 valid awnings whose high ground was at the wall, where the
   awning is 0.7 m higher.

## Residuals and notes for the committer
- `DESIGN.md` holds DEMO-24's **uncommitted** 18.1b/18.1c hunks as well as my section 19: split when committing.
- Builds without any geometry option are still not lane-checked, and exit 0 on route gaps or steps (as before).
- A geometry-option build of a release with an existing route gap or step now exits 3 (not seen on demo23).
- `lidar_shapes.py run/render` CLI inputs (route, source and expected-walls JSON) and the ortho manifest do not go
  through `spec.py`; GLB and release files are covered by their own sha256 checks, not by size limits.
- No in-game check; no independent review of these changes yet.
