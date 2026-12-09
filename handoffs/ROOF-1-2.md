# ROOF-1 checkpoint 2 (2026-12-09)

Done since -1:
- compiler/adapters/beamng/roof_elements.py (producer `measure` + builder `RoofElements`), hook in build.py
  (`roof_elements=` param, after facades; visual only, added to added_visual; changes_geometry includes it), run.py
  `--roof-elements [ROOF_OBS_JSON]` (const "prior").
- compiler/tests/test_roof1.py: 16 OK on the working tree. Fail-first on a HEAD archive: import error
  (`<data>/build/tmp/roof1/failfirst_head.txt`).
- Script `<data>/build/tmp/roof1/run_roof1.sh` (snap, measure [SUB=even|odd], rot_measure, build, check, zipcheck,
  ident_rot, ident_fells); evaluator `<data>/build/tmp/roof1/eval_roof1.py` (heldout, prior).
- Running: Fells measure (all) under the heavy lock; related tests (demo2/10/14, lidar1, fells8, pier1) -> tests_related.txt.

Assumptions: Fells build uses PIER-1 flags (no --facade-scale), level o3e_fellspoint_10. Identity is checked on one
snapshot of the working tree (GEN-2 is editing facade.py concurrently): base = snapshot with HEAD build.py/run.py.

Remaining: measure even/odd (+ Rotterdam all/even/odd), eval heldout + prior, build/check/zipcheck, identity
(snap, ident_rot, ident_fells), renders (tools/beamng/render_package.py --extra views), final handoff.

## Update (checkpoint 3)
- Fells measure (all): 1,161 of 1,179 observable; objects chimney 792, dormer 166, plant_box 474; 391 parapet edges;
  refused: roof offset 180, massing 119, multi-return 16, below local rise 31. File
  `<data>/derived/roof1_2026-12-09/fells_roof_obs_all.json` sha256 ba9ac430...15ab.
- Fixed before the build: `shapely.polylabel` -> `shapely.ops.polylabel` (prior path for detached domestic roofs);
  test added (17 OK). Added the local-rise refusal (DESIGN_ROOF1.md 6) before the full run.
- Prior skill (A3, descriptive): `<data>/build/tmp/roof1/eval_prior_fells.json`: chimney position precision 0.024,
  recall 0.03; building level: prior chimney on 993 roofs, observed on 342 of them. Priors are weak.
- Queued under the lock: Fells even/odd, Rotterdam all/even/odd measures; identity builds; main build+check+zipcheck.
- Render views: `<data>/build/tmp/roof1/views_roof1.json`.
