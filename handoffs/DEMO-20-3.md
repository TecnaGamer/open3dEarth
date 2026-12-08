# DEMO-20 checkpoint 3: builds measured, renders running

## Done since checkpoint 2
- Tests on the isolated new source (`<data>/build/demo20_bytes/new_src` = HEAD + the DEMO-20 files): test_demo10, 12,
  19 and 20 all OK (`tests_demo*.log`). LOCAL-MEASURED
- Byte identity (LOCAL-MEASURED):
  - demo17 flags: the new code vs the HEAD-equivalent reference `build/demo19_bytes/new` gives 177 files and an empty
    `diff -rq` (`diff17.txt`);
  - demo19 flags: the new code vs `out/demo19` gives 180 files; package, build_report, facade_layouts, route, cameras,
    README and check_report are all identical (`diff19.txt`).
  - The A/B outputs were deleted afterwards to save disk.
- Built `<data>/out/demo20` (level `o3e_rotterdam_demo20`, with zip); log `out/demo20_build.log`.
  - References OK, route passes.
  - Facade lane clearance: 70 candidates, 0 hits.
  - `run.py check --obstruction` passes (`out/demo20_check.log`).
  - Only the 8 observed buildings changed against demo19.

## Running
`<data>/demo20/scripts/compare.py` renders photo | demo19 | demo20 for the DEMO-19 views into `out/demo20/renders`
(log `out/demo20_renders.log`).

## Next
Look at the renders, write the honest comparison and the final handoff.
