# GEN-1 checkpoint 2 (2026-12-09)

Done since GEN-1-1:
- Code (uncommitted): facade.py (scale_class, profile_weights, fit_profile, storey_z/storey_rows/storey_of,
  profile_fits, odd_bays, sym_doors; Facades(scale=), take() footprint area, _scale_plan, _credit_fact,
  _wall_plan_scale, _bay_grid; consumers read storey lines through the one function; check_layout accepts
  floors.profile, scale, wall floors.profile), build.py/run.py `--facade-scale` (needs --facades).
- Tests: compiler/tests/test_gen1.py 13 OK (`<data>/build/tmp/gen1/tests_gen1.txt`); fail-first on HEAD tree
  (`<data>/build/tmp/gen1/base_tree`): 6 errors covering all 13 tests (`failfirst_base.txt`). Regression OK:
  demo10, demo12, demo19, demo20, demo28, demo29, demo30, facfp, fells4, fells6, use1 (`tests_regress.txt`).
- Builds started (background): `<data>/build/tmp/gen1/run_gen1.sh rot_ident build check zipcheck rot_scale`
  (output `run_all.txt`; logs in the same folder).
Remaining: identity diff result, Fells metrics on the benchmark (b1_layout/b1_pkg), held-out per-class evaluation
(Rotterdam bay_m reference, Fells photo hand-checks), renders and looking, DESIGN.md pointer, final handoff.
