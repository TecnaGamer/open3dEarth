# GEN-3 checkpoint 1 (2026-12-09)

Done:
- Read GEN-1/GEN-2 notes and handoffs, BENCH-1, FACT-1, ACCURACY. Lidar wall-return density measured on Fells walls
  (median 0.065 pts/m2; periodicity not measurable; `<data>/build/tmp/gen3/wall_density.py`).
- DESIGN_GEN3.md sections 1-5 written and hashed BEFORE any place run or scoring: sha256 2b092feff91e929c...
  (`<data>/build/tmp/gen3/prereg.sha256`, snapshot DESIGN_GEN3_prereg.md).
- facade.py: `BAY_MODES`, `compositions`, `family_of_year`, `bay_prior`, `comp_grid`, `_ok_bays`, check_layout
  fields; `Facades(bays=...)`, `_bay_pool`, `_bay_evidence`, `_comp_plan`; `_layout` / `_layout_wall` /
  `_bay_grid` read the composition grid on the evidence path only.
- compiler/tests/test_gen3.py 9 OK.

Remaining: regression tests (running), fail-first on HEAD, build driver (build.py/run.py are ROOF-1's: mode passed by
a driver), Rotterdam no-flag identity, `--facade-scale` alone identity, Rotterdam open-only + folds A/B, Fells
o3e_fellspoint_11 build + check + render, scoring per DESIGN_GEN3.md 4-5, results section 6, final handoff.
