# DEMO-14b final: regularised lidar shapes, integrated (implementer, opus)

## Result
- Acceptance was fixed before any result (handoffs/DEMO-14b-1.md). Hand counts of expected wall planes were made
  from nadir lidar maps for 6 buildings.
- Regularisation (`lidar_shapes.py`):
  - each level outline is resampled; chord directions are snapped to ONE direction family (the footprint's
    dominant directions, the outline's rectangle, or its own chord mean);
  - runs become lines at least-squares offsets;
  - the overlay of all levels is reassigned by the original lidar cells, so it stays an exact coverage;
  - A1 (wall planes) and A2 (error against the staircase fit) are gated per building in `produce`.
- Result file: `<data>/derived/demo14b_shapes_2026-12-07/building_shapes.json`.
  - sha256 4744a5d9c323e162244c95ca8c3039b90411cebd1521f426c4d8e7a9e1f01118.
  - Hand counts: `expected_walls.json`.
- 7 buildings use the regularised shell. Ranks are visibility ranks; "planes" is regularised vs staircase vs hand
  count.

| Rank | Building | MAE released -> lidar (m) | Planes |
|---|---|---|---|
| 2 | 02551 | 6.40 -> 0.71 | 9 vs 93, E 11 |
| 9 | 02349 | 7.97 -> 0.40 | 22 vs 59, E 14 |
| 10 | 02479 | 5.71 -> 0.12 | 13 vs 46 |
| 12 | 02477 | 1.07 -> 0.30 | 19 vs 51 |
| 33 | 02615 | 3.73 -> 0.77 | 9 vs 26 |
| 62 | 02353 | 7.29 -> 0.45 | 39 vs 144 |
| 65 | 02584 | 4.31 -> 0.22 | 16 vs 62 |

**Scope cut (criteria not loosened).** The towers stay as released in demo17:
- 02469 (rank 1): planes 40 vs E 14; MAE 1.99 vs staircase 0.52.
- 02679 (rank 3): planes 76 vs E 16; MAE 2.90 vs 1.31.
- 02673 (the 190.7 m block, rank 8): planes 88 vs E 28; footprint change 0.056 m2.

Also stay as released: 02480 (A1), 02481 and 02354 (A2), 02523 (G6).

Root cause:
- 1 m cell medians blur 80-190 m height jumps by 0.5-1 m (mixed edge cells).
- Any straight wall through that band misplaces whole cells at a huge height difference.
- No-data fills and rooftop clutter add levels.

Proposed redesign (not done): place tower walls from the height-cluster boundary points at sub-cell precision,
instead of from cell unions. This is the second repair round, so it needs a decision, not more patching.

## Integration (done; opt-in)
- build.py:
  - `rel = LS.apply(rel, building_shapes, building_shapes_sha256)` right after `Release()`;
  - a building both replaced (section 10) and lidar-corrected is refused;
  - `report["building_shapes"]`.
- run.py: `--building-shapes`, `--building-shapes-sha256`.
- DESIGN.md: section 17.
- Tests (synthetic):
  - test_demo14, 21 tests: a rotated tower regularised to 4 walls; A1/A2 reject a worse or busier shape; build
    with the flag; the conflict with a replacement is refused;
  - test_demo2, 4, 10 and 13 pass.

## Builds (LOCAL-MEASURED)
**A5 byte identity.**
- Full demo17 flag set (below), without `--building-shapes`: HEAD (`git archive`) and the working tree give
  identical output, 177 files, `diff -rq` empty.
- Location: `<data>/build/demo17_bytes/{head,new}`.

**demo17 build.** Output `<data>/out/demo17`, level `o3e_rotterdam_demo17`, with zip.
- Flags:
  - `--materials <data>/raw/materials`;
  - `--ortho <data>/raw/ortho_rotterdam --ortho-roofs-only`;
  - `--trees`;
  - `--street <data>/derived/demo9_street_2026-12-07/street_details.json`;
  - `--furniture <data>/derived/demo13_street_2026-12-07/furniture.json`;
  - `--facades --facade-observations <data>/derived/demo12_facade_obs_2026-12-07/facade_observations.json`;
  - `--facade-observations-open-only`;
  - `--building-shapes <data>/derived/demo14b_shapes_2026-12-07/building_shapes.json --building-shapes-sha256 4744a5d9...`.
- Checks:
  - references OK;
  - route: 0 gaps, 0 steps; max |dz| 8.3 / 8.4 / 11.1 mm per wheel line, unchanged;
  - facade lane clearance: 94 candidates, 0 hits;
  - `run.py check --obstruction` passes;
  - the report lists the 7 corrected buildings.
  - Logs: `<data>/out/demo17_build.log`, `demo17_check.log`.

**A3 passes** (`<data>/out/demo17_a3.txt`). On the 7 buildings, against the same build without shapes:
- openings 6.53 -> 6.94 per 100 m2 of wall (ratio 1.06);
- balconies 0.41 -> 0.44 per 100 m2 (ratio 1.06);
- raw totals: openings 1 501 -> 1 498, balconies 94 -> 94.
- Exception: 02584 alone drops from 5.9 to 3.0 openings per 100 m2. Its curved wall gets no windows in either
  version (a generator limit).

**A4 passes:** all 7 shells are closed; footprint change <= 0.04 m2; 0 lane hits.

**Renders.** `<data>/out/demo17/renders/*_facades_street.png`: the facade generator run in-process on the released
and on the lidar shapes, flat material colours, driver's-eye views; looked at.
- 02551: comparable facades.
- 02349: the facades are intact, but string courses and cornices break into dashes on the corrected shell, where
  wall segments split. This is cosmetic.
- No cut or floating elements seen.
- Not seen in game.

## Shared-PC
- The coordinator's 21:30-22:32 pause was respected. My chain was stopped after the build already running (started
  21:20) and before the demo17 build. The demo17 build ran from 22:22, after the pause was lifted, under flock.
- Peak RSS about 4 GB, 2 compute threads, nice 19.

## Files
- Code: `compiler/adapters/beamng/lidar_shapes.py` (regularisation, `wall_planes`, `shape_gates`; `produce
  --expected-walls`); `build.py`; `run.py`; `DESIGN.md` section 17.
- Tests: `compiler/tests/test_demo14.py`.
- Handoffs: `handoffs/DEMO-14b-{1,2,3,final}.md`.
- Nothing committed.
