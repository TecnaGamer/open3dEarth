# DEMO-28 final: facade report values and README attribution (implementer, sonnet)

Nothing committed. Design note: `compiler/adapters/beamng/DESIGN.md` 15.3.

## Changed
- `compiler/adapters/beamng/facade.py`
  - `_plan` is the only writer of report `wall`/`frame`; it copies the final plan values after all draws and
    observations. The two partial writes in `_observe` are removed.
  - `_observe` records credits at the point each fact is applied; `generate` writes them to
    `facades.observations.credits`. New `credit_readme_lines`.
  - `load_observations` now refuses a non-text `attribution` or `licence`.
- `compiler/adapters/beamng/build.py`: README gets the attribution section; the "sky uses engine defaults" text only
  appears without `--daylight`.
- `compiler/tests/test_demo28.py` (new, 6 tests).

## Evidence (LOCAL-MEASURED)
- Fail-first: all 6 new tests failed on the unchanged code.
- Tests pass: demo10 (25), 12 (13), 19 (9), 20 (15), 22 (10), 23 (21), 28 (6).
- Build `<data>/build/demo28` (log `<data>/build/demo28.log`): exit 0, references OK, route pass.
  - Flags: the demo17 set (`--materials`, `--ortho` roofs only, `--trees`, `--street`, `--furniture`,
    `--building-shapes` with sha) plus `--facades temperate_brick`, the demo27 observation file, open-only and
    `--daylight`. The level name is kept as `o3e_rotterdam_demo27` so paths can be compared.
  - Against `<data>/out/demo27` (renders left out): 186 files on both sides, 179 of them package files. Only
    `README.md` and `build_report.json` differ. Zip sha256 is the same (aec89f8183f903b0...), as are
    `facade_layouts.json`, route, cameras and check report.
  - Report keys that differ: per-building `wall`/`frame`, `summary.by_wall`, `observations.credits` (new).
  - Report against layouts, before -> after: wall mismatches 184 -> 0 of 354; frame mismatches 157 -> 0 of 338
    (buildings with modelled windows and no zone frame override). The task's 188 is the demo19-26 count; demo27
    had 184.
  - Credits: 113 Mapillary facts (CC BY-SA 4.0) with creators and image ids, 354 BAG facts.

## Residuals
- Share-alike for facts read from CC BY-SA photos is unresolved; the README says so.
- The pollard observation (`--street`) cites Mapillary image ids with CC BY-SA but **no creator names**: its spec
  carries none. Not changed (outside this task; it is not a facade fact).
- BAG facts carry no `licence` field, so the README says "no licence field in the facts". The observation file's
  top-level `sources` text says Public Domain Mark 1.0.
- The older README facade paragraph still calls wall, frames etc. "made up"; the new section says observed facts
  replace those values on the buildings concerned. Wording not merged.
- Credits cover facts that were applied to the plan. A fact can be applied and still not visible (for example an
  awning dropped for headroom); it is still credited.
- The new daylight sentence in the README has not been checked in game.
- No independent review yet.
