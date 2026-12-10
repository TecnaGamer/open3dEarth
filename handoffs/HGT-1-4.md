# HGT-1 checkpoint 4 (2026-12-10)

## Build round 1 (LOCAL-MEASURED, `<data>/build/tmp/hgt1/builds.out`)
- REF (HEAD tree, no flag) exit 0, 272 s; NOFLAG (working tree, no flag) exit 0, 269 s; NOFLAG vs REF `diff -rq`
  empty (B5 Fells met). Rotterdam demo35 HEAD vs working tree `diff -rq` empty (B5 Rotterdam met; 1649 s for both).
- HGT and HGT2 FAILED (exit 1, deterministically): ROOF-1 `load_observations` refused the roof observation file:
  `f-o3e-default-0000000597 roof digest differs` (R2 staleness gate, fail closed, correct). My design note missed this
  reader: ROOF-1 observations are bound to the drawn roof digest, so a height fact makes them stale.
- Regression tests on the working-tree snapshot: hgt1 28, gen4 16, fells6 10, gen1 14, roof1 18, demo14 21, lidar1 9,
  attr4 10: all OK.

## Fix round (the one allowed)
- No code change: re-measure the ROOF-1 roof observations with the unchanged `roof_elements.measure` on the release
  the HGT build draws (shapes + height facts): `<data>/build/tmp/hgt1/roof_remeasure.py` ->
  `<data>/derived/hgt1_2026-12-10/fells_roof_obs_all_hgt1.json`; verify only 0597's record differs; rebuild HGT, HGT2
  with that file (`ROOFOBS` override), then diffs, check, zipcheck, eval_hgt1.py, renders.
- Follow-up code (not done; PAV-1 is editing roof_elements.py): `roof_elements.py measure --height-facts`.
