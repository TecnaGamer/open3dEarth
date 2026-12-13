# EDIT-15 scores (LOCAL-MEASURED unless stated)

| Criterion | Result |
|---|---|
| Findings reproduced fail-first (test failed on HEAD / old file, passes now) | 1-9, 12, 15, 17, 18, 19 (15 of 20) |
| Fixed without a fail-first test (browser flows; one headless-Chromium drive on the toy region) | 10, 11, 13, 14, 20 |
| NOT-REPRODUCED (hardened anyway) | 16 (legal roofs are capped at 60 deg; a 76 deg tag roof was already painted as roof on HEAD) |
| Accepted as design risk | none |
| Flags-off byte identity vs `git archive HEAD` | Fells pier1 and rotterdam_slice1: all product files identical; only manifest.json differs (code digest moves with the edited sources) |
| Legacy roof byte fixture (24 roofs, `roof_shapes` absent) | identical to commit 771a903; differs from HEAD before the repair |
| Headless drive (toy, way/101) | save + simultaneous edit: second edit refused (pending stayed 15000); save, second save, undo-last-save OK (log back to empty); NaN roof input ignored; compile OK, "AFTER" view; screenshots in `shots/` |
| Test suites run at the end | test_edit15 (23), edit9, edit10, edit11, edit12, ui1, editor3d, ops, real, rev1, rev2, rev4: 261 passed, 151 subtests, 0 failed (400 s) |
