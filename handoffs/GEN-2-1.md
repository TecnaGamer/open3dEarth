# GEN-2 checkpoint 1 (2026-12-09)

- Done: pre-registration `compiler/adapters/beamng/DESIGN_GEN2.md` written and hashed before fitting/scoring
  (`<data>/build/tmp/gen2/prereg.sha256`, snapshot `DESIGN_GEN2_prereg.md`; later edits only add results sections).
- k fit (Rotterdam FIT set, procedure 2.2, `<data>/build/tmp/gen2/fit_k.{py,json}`): civic n=4, k=0.78, in-sample
  mean |err| 0.285 m (median about 0.28), LOO median |err| 0.56 m; commercial n=0 -> family module. LOCAL-MEASURED.
  The simulation already predicts F1 (<= 0.17 m) FAILS; per protocol no tuning, implement and score once.
- Code (facade.py): K_FIT, mezz_row, compositions, _comp_doors, _bay_grid fallback, mezzanine row in _layout_wall,
  class door size in _layout_element, record/validation (floors.mezz_m, wall floors.mezz_m, scale.module).
- Tests: compiler/tests/test_gen2.py 12 OK; test_gen1 2 assertions updated for the mezzanine row (26 OK together).
  Fail-first: HEAD tree 8 errors (missing names); behavioural (HEAD + shimmed constants) 5 of 9 integration tests
  fail (`failfirst_head.txt`, `failfirst_head_shim.txt`).
- Remaining: regression suites; Fells build (o3e_fellspoint_9 into <data>/out/gen2) + check --obstruction + zip;
  Rotterdam no-flag identity + flag run; scoring (H1-H6, F1, F2) once; renders + look; reassessment if a primary bar
  fails; GEN-2-final.md.
