# CV-7 PREREG AMEND2 (post-run-1, LABELLED POST-HOC, fixture-only)

Run 1 (`results_run1_fixturebug.json`, kept) reported fixture B-C7 green_tree = 0.941 < 0.95. Cause: the synthetic fixture was implemented wrongly (NDVI varied cell to cell with the added noise
instead of the pre-registered "NDVI 0.5 + noise T 8"). Correction: synthetic cells have NIR = 3 R (NDVI exactly 0.5) and a multiplicative luminance noise scaled so the 3x3 std of Y is about 8.
No rule, grid, bar, block, seed, selected threshold or TEST statistic changes (the TEST numbers are identical before/after; only the fixture code changed). This is a test-harness defect fix,
not a repair of a failed finding; it does not count as a repair round. If the corrected fixture still fails, B-C7 stays FAIL.
