# VERIFY-9 checkpoint 4 (paused on coordinator PAUSE; full pytest killed mid-run, my own pid 3547481)

## Done (LOCAL-MEASURED)
- Inventory: 245 sites, 72 detectors, 173 waivers; `-k Inventory` 5 passed (after adding laws._aspect_violations LAW_FIELD assertion and regenerating registry).
- Fail-first on HEAD archive (/tmp/v9head), test_verify_v9 non-Inventory: 34 failed / 65 passed (controls) / 5 deselected.
- Real Fells via compile_region: flata ACCEPT 45.4 s, flatb ACCEPT 21.5 s warm / 48.1 s rebuilt, bump15 REFUSED OPS_TERRAIN_NEIGHBOUR_CHANGED (xweld, 13 violations) 40.1 s; .verify 122 MB. Budget (73 / 44 s) met.
- Byte identity pier1 and rotterdam_slice1 vs HEAD archive: identical.
- First full pytest: 28 failed / 613 passed; causes fixed since: GC_KEEP_BASELINES moved to verify/recipe.py (rules coverage scan flagged it), v5 l7/h2 tests accept ring or multi, v7 harness: XY model patch covers direction check too + new mechanism law.horizontal_direction with V7 detector. Targeted reruns of those green (v5+v7+rules: 256 passed earlier, then v7 MechanismOff 4 passed).
- FIX_NOTES3.md results filled.

## Remaining
1. Final full pytest after last edit (was ~30% done when killed):
   cd /home/tecnagamer/Documents/open3dearth; TMPDIR=/tmp nice -n 19 /home/tecnagamer/open3dearth-data/envs/py/bin/python -m pytest -p no:cacheprovider -q compiler/tests/test_verify*.py compiler/tests/test_ops*.py compiler/tests/test_terrain1.py compiler/tests/test_terrain3.py compiler/tests/test_rules1.py compiler/tests/test_rules3.py compiler/tests/test_rules5.py compiler/tests/test_rules7.py compiler/tests/test_rules_coverage.py compiler/tests/test_edit15.py compiler/tests/test_edit19.py compiler/tests/test_ui_contract.py > /tmp/full.out 2>&1   (about 23 min)
2. Write handoffs/VERIFY-9-final.md (waiver categories: decoder 97, static validation 32, verifier defensive 19, rule-layer 16, recipe/record/gate 9 = 173) and send the one report.

## Update (second PAUSE)
The final full pytest was restarted after the CLEAR, ~30% done when killed again (my own pid 3736355); no totals yet. handoffs/VERIFY-9-final.md is written except the full-pytest totals line. Remaining: rerun the same full pytest command above (~23 min) uninterrupted, add the totals to VERIFY-9-final.md and FIX_NOTES3.md, then the one report.

## Update (third PAUSE)
Killed (mine): the full pytest list, pid 3924080, ~10% done (third attempt; earlier attempts killed at ~30% twice). Also stopped: its zsh wrapper and the log waiter. No other jobs. All Fells, timing, byte-identity, fail-first and Inventory results are final (above); only the full pytest totals remain.
Rerun (needs ~23 min uninterrupted):
cd /home/tecnagamer/Documents/open3dearth; TMPDIR=/tmp nice -n 19 /home/tecnagamer/open3dearth-data/envs/py/bin/python -m pytest -p no:cacheprovider -q compiler/tests/test_verify*.py compiler/tests/test_ops*.py compiler/tests/test_terrain1.py compiler/tests/test_terrain3.py compiler/tests/test_rules1.py compiler/tests/test_rules3.py compiler/tests/test_rules5.py compiler/tests/test_rules7.py compiler/tests/test_rules_coverage.py compiler/tests/test_edit15.py compiler/tests/test_edit19.py compiler/tests/test_ui_contract.py > /tmp/full.out 2>&1
Tip: it can be split by file groups so a hold costs less (test_verify*; then test_ops+terrain; then rules*; then edit/ui). Then add totals to VERIFY-9-final.md and FIX_NOTES3.md and send the report.
