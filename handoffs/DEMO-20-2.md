# DEMO-20 checkpoint 2: code, tests and observation file done; heavy steps waiting for the shared-PC gate

## Done
- Design note: handoffs/DEMO-20-1.md.
- Code (uncommitted):
  - `compiler/adapters/beamng/facade.py`:
    - `windows: band`;
    - `zones` fact (`_zones_plan`, `_zone_plan`, `_wall_zones`, record `wall_zones`);
    - builder zone materials (`_zone_mat` in `_build` / `_wall_pieces`);
    - band frames with `mullions`;
    - balcony runs;
    - the `awning` dict form (`_layout_awnings_obs`);
    - balconies `floors` / `bays`;
    - load checks.
  - `facade_tex.py`: `concrete_black`, observed-only.
  - `DESIGN.md` 15.2.
- Tests: `compiler/tests/test_demo20.py`, 14 tests, passing in the working tree (LOCAL-MEASURED). test_demo12 and
  test_demo19 also pass (22).
- Fail-first: on HEAD, 13 of 14 fail (`<data>/build/demo20_bytes/failfirst_head.log`). The bad-value test also passes on
  HEAD, because HEAD refuses unknown facts.
- Awning root cause (LOCAL-MEASURED from the demo19 record):
  - 02614 has ground_m 3.68, which makes its shop openings 2.38 m tall;
  - that is under the 2.5 m shop-height precheck in `_layout_shop_trims`;
  - the drop is silent.
- Observation file `<data>/derived/demo20_facade_obs_2026-12-07/facade_observations.json` (sha256 e897e24e...),
  written by `<data>/demo20/scripts/make_obs.py`:
  - 8 buildings, with 7 new and 5 replaced OPEN photo facts;
  - open-only load gives 354 buildings, 418 OPEN facts and 110 PRIVATE dropped.
- Photo views used: `<data>/demo20/work/v_*.jpg` (made by `demo20/scripts/view.py`).
- HEAD references: `build/demo19_bytes/new` (demo17 flags) and `out/demo19` (demo19 flags) were built from source
  equal to HEAD 84325a9 (`diff -rq` shows only DESIGN.md differs).

## Remaining (heavy; on hold by coordinator)
Each step runs as `flock /tmp/o3e-heavy.lock timeout <s> bash scratchpad/demo20_step.sh <step>`, in this order:
1. `src`;
2. `tests` (test_demo10/12/19/20 from new_src);
3. `ab17` and `ab19` (byte identity);
4. `demo20` build;
5. `check`.

Then renders: compare.py adapted to demo19 vs demo20 (photo | before | after). Last, the final handoff.
