# BRG-2 checkpoint 2 | Claude Opus 5.5 | 2026-12-04 | nothing committed | PAUSED by coordinator (no runs)

## Done since BRG-2-1
- compiler/real/DESIGN_BRG2.md: design note (invariants I1-I5, solver, type rules, density, clearance, failure cases,
  limits).
- compiler/real/bridges/: __init__.py, params.py, facts.py, density.py, structure_type.py, supports.py.
  - supports.py: exact DP. Smoke test before the pause (LOCAL-MEASURED, 2.2 s for 3 solves):
    - 3-span 60/180/60 with bands only: main-span position ambiguous, both supports unknown, margin 0;
    - with stable returns at 60 / 240: both measured;
    - Viad V (Lc 488.7, S 41.35 +- 0.5): K = 12 unique, intervals about 14 m, all unknown.
  - Added afterwards: the w_abutment cost (abutments stay at the measured ends). NOT re-run yet (pause).

## Pause state
No process running. The coordinator asked for no compiles, tests, sweeps or downloads until RESUME. Writing code only.

## Remaining (exact continuation)
1. Write bridges/clearance.py, bridges/record.py, bridges/real.py (Bergen: NVDB + release m3b2 report.piers windows;
   Rotterdam: deck_fits groups with BGT overbruggingsdeel members + BGT pijler footprints + GAR coverage; fixtures
   eval).
2. Write compiler/tests/test_brg2.py.
3. After RESUME:
   - run the smoke test again;
   - run test_brg2 and test_brg1 (expect 25 / 12 xfail unchanged);
   - run `python -I -B -m compiler.real.bridges.real --out out/brg2`.
4. Write out/brg2/REPORT.md; append the BRG-2 section to research/BNE_REUSE.md; final hand-back.
