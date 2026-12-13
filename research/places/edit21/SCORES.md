# EDIT-21 scores (LOCAL-MEASURED)
| Criterion | Result |
|---|---|
| EDIT-20 findings fail-first at HEAD | 1-6 reproduced (15 of 16 new tests fail at de66465; the Arrow-only vertex shift was already refused: fixture added) |
| Suites | 263 passed, 1 failed (test_edit11 V2_OPS: TERRAIN-1 added terrain.sculpt) |
| Flags-off identity (pier1, rotterdam_slice1) | all product files identical; manifest differs (code digest, TERRAIN-1 real edits) |
| Residual | child reads full sources (terms registry is digest-scoped, cannot register cut files); ops binding is window-scoped |
