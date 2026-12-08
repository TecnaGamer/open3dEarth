# DEMO-24 final: the daylight sun is set on the ScatterSky

`<data>` is the project data root. Not committed. Nothing seen in game by this agent.

## Cause
- **Why the sun sat at 35 / 0 (DEDUCED, confirmed by the tester's hand-set fields):** our ScatterSky declared no
  `elevation` / `azimuth`, so it kept engine defaults when nothing drove it. The BeamNG.Earth level declares both.
- **Why TimeOfDay does not drive it: NOT determined.**
  - Class names, field names, `__parent` chain and group names of the three Sky objects match the sibling level.
  - HYPOTHESIS: `core_celestial` is what moves the sun here, and it was not active.
  - HYPOTHESIS: the sibling `info.json` has `supportsTimeOfDay` true and ours does not. Changing it needs a flag passed
    to `level.info_json` from `build.py` (DEMO-23-FIX's file). Not done, not requested as required.
- **Load time 0.875 instead of 0.125:** in two sessions load time = file time - 0.25 (mod 1). Writer unknown.

## Fix (all inside `--daylight`)
- `look.sun_position` is the one source; ScatterSky gets `elevation` 45.1, `azimuth` 247.5.
- `build_report.json` `daylight.sun` records it. README sections A (sun readback) and B (blue shade A/B).
- Files: `compiler/adapters/beamng/look.py`, `compiler/tests/test_demo22.py`, `DESIGN.md` 18.1b and 18.1c.
  `level.py` and `build.py` unchanged by this task.

## Azimuth convention (LOCAL-MEASURED)
- Method: project demo23 collision geometry along 48 sun headings at elevation 45.1; compare with the blue-shade
  mask (B > 1.25 R) of the ten session 6b shots.
- Free best fit 247.5: agreement 92.5 %, phi 0.85. Next 240.0: phi 0.77. Heading 0: 0.05; mirrored 112.5: -0.25.
- So `azimuth` is clockwise from +Y (north). Script: session scratchpad `d24/sunfit.py` (not kept in the repo).
- Limits: FOV was also fitted (best at the largest tried, 100 deg); trees are not in the collision mesh.

## Blue shade: NOT fixed (insufficient evidence for a lever)
- Warm `ambientScale` and gradients left shade as in demo9. Albedo tint would turn the sunlit road orange.
- README B lists five live changes for the tester; the winner is then a small `look.py` change.

## Evidence
- Fail-first: HEAD `look.py` with the new test: 1 failure, `'elevation' not found` (9 others pass).
- Build, check and test_demo22: see "Build" below.
- Without `--daylight`: `look.py` is not called; `test_default_sky_unchanged` passes. No full no-flag rebuild diff was
  run in this task.

## Build
- `<data>/out/demo24`, level `o3e_rotterdam_demo24`, zip 288 MB, sha256 `b6c26966...`.
- Source: `git archive HEAD` plus this task's `look.py` and test (DEMO-23-FIX's uncommitted edits are NOT in it).
- Flags: as demo23 (demo20 facade observations, `--ortho-roofs-only`, `--daylight`).
- Against `<data>/out/demo23/package` (level name normalised): 179 files each, only
  `main/MissionGroup/Sky/items.level.json` differs.
- References OK, route pass; `run.py check --obstruction` rc 0; test_demo22 10/10 OK on the same source tree.
  Not run against the working tree with DEMO-23-FIX's edits; no other test files run.
- Logs: `<data>/out/demo24_build.log`, `demo24_check.log`.
- The package README line "sky uses engine defaults" comes from `build.py` and is stale for `--daylight` builds.

## Housekeeping
- I wrote `edit.py` and `edit2.py` into the shared session scratchpad, where files of those names already existed
  (older scratch scripts). Their previous content is lost. Nothing in the repo or data root was affected by that.
