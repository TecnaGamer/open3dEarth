# DEMO-12 checkpoint 4: compiler side done and tested; extractor waiting for the heavy lock

## Done
- facade.py: `load_observations` (kind o3e-facade-observations@1; fails closed on kind, release frame, unknown fact,
  missing source/licence class; `open_only` drops PRIVATE facts), `nearest_wall` (CIELAB, within material class),
  `Facades(..., observations=, open_only=)`, `_observe` (runs after every DEMO-10 draw; facts: wall, floors,
  storey_m, bay_m, win_frac, shop, frame, construction_year), record `observed` + source suffix, report
  `observations` + `summary.observed`.
- build.py / run.py: `--facade-observations FILE`, `--facade-observations-open-only` (needs `--facades`). DEMO-13
  edits the same files concurrently (furniture); my edits were applied as exact-string replacements on the current text.
- Palette fix (facade_tex.WALL_TYPES + FAMILIES): darker warmer mortar, 9 new wall types (brick orange/redbrown/
  purple/yellow, render ochre/sand/grey, concrete_light, glass_curtain), warmer family weights (>= 60% warm per
  family). glass_curtain only via observation.
- tests: compiler/tests/test_demo12.py 13 tests OK; test_demo10 25 OK after the palette change.
- Extractor `<data>/demo12/scripts/o4_extract.py` written (raw values + confidence features), queued behind the
  heavy lock (DEMO-13 build holds it).

## Caveat
- DEMO-13's running build imports facade.py/facade_tex.py from the working tree, so its `--facades` output may
  include my palette change (whatever state the files had at its import time).

## Next
o5: set gate thresholds on NON-GT walls (written to `<data>/demo12/work/thresholds.json` + checkpoint 5 before
scoring), score vs gt_v1, build the observation file (passing facts only), build demo12, render, iterate.
