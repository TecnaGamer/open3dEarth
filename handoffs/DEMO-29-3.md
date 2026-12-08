# DEMO-29-3 checkpoint

- A/B (code at facade.py sha 02cb888b..., before the main-facade oriel rule): HEAD vs new with the demo27 inputs and
  flags (+ --daylight, --no-zip): `diff -rq` empty, 185 files, sha lists equal (`<data>/build/demo29_bytes`).
- Since then: oriels restricted to the main facade (street wall nearest a road, then the longest); DESIGN.md 15.4
  written; test_demo20 bad-value case `bays: middle` -> `centre` (middle is now a defined value).
- Tests 10 (25), 12 (13), 19 (9), 20 (15), 23 (21), 28 (6), 29 (19) OK (`<data>/build/demo29_bytes/logs`).
- Observation file `<data>/derived/demo29_facade_obs_2026-12-08/facade_observations.json` (sha 9784291d...),
  `<data>/demo29/scripts/make_obs.py`: 13 buildings, 15 new + 4 replaced OPEN facts; loads open-only as 354 buildings,
  482 OPEN, 110 PRIVATE dropped.
- Running: scratchpad `demo29_chain.sh` (final-code A/B again, out/demo29 build, check --obstruction, renders);
  log `<data>/build/demo29_bytes/chain.log`.
- Remaining: read chain results, look at renders, final handoff.
