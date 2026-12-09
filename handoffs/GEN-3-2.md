# GEN-3 checkpoint 2 (2026-12-09)

Done since GEN-3-1:
- Regression: gen1, demo10, demo12, demo19, demo20, demo28, demo29, demo30, facfp, fells4, fells6, use1 OK (demo30 first
  failed: my `_ok_bays` had been inserted between `@_fail_closed` and `check_layout`; fixed, rerun OK).
- Fail-first: test_gen3 on a HEAD archive: 3 setUpClass errors, 0 of 9 run (`<data>/build/tmp/gen3/failfirst_head.txt`).
- Driver `<data>/build/tmp/gen3/build_gen3.py`, run script `run_gen3.sh`, Rotterdam folds `make_folds.py` ->
  folds.json (A test: 2460 [12.8 m reading, not scored], 2622, 2626; B test: 2577, 2625; fold A's civic pool has 2
  buildings < 3, so fold A test buildings fall back to the draw by the pre-registered rule).
- Scorer `score_gen3.py` (fells / rot / s1). S1 scored (secondary): prior 0.671 vs draw 0.658 m median |error|,
  n 50, paired median diff 0.0, CI [0, 0]: prior does NOT beat the draw (`score_s1.json`).

Running: `run_gen3.sh build check zipcheck rot_foldA rot_foldB rot_g3 rot_ident rot_scale_ident` (background,
`run_all.txt`). Then: score fells/rot, render, section 6 results, final handoff.
