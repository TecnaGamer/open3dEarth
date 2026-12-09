# ROAD-1 checkpoint 2, 2026-12-08

Done since checkpoint 1:
- Design note `docs/ROAD_LOOK.md` (DESIGN.md is being edited concurrently by the facade agent; a short pointer
  section 21 is appended at the end only).
- New module `compiler/adapters/beamng/road.py`.
- Hooks:
  - `build.py`: `road_look=None` parameter; RoadLook built after furniture; paving UVs in `_add_feature_visual`
    (rl path only); arrow symbols after the line markings; strips after furniture; `mi["road"]` texture branch;
    `changes_geometry` includes road_look; README lines.
  - `run.py --road-look [STYLE]`.
  - `release.py`: `Release.marking_symbols()`.
- Tests: `compiler/tests/test_road1.py`, 11 tests, all pass (LOCAL-MEASURED).
- Real build started: `out/road1`, demo33 flags + `--road-look`, under flock; log in the session scratchpad.

Open: byte identity versus HEAD (fixture, adapter copy); real build result; texture PNG inspection; README/DESIGN
pointer; final handoff.
