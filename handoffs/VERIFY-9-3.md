# VERIFY-9 checkpoint 3 (nothing committed). PAUSED on coordinator HOLD; my Inventory pytest (pid 3085908) was killed.
Done (LOCAL-MEASURED): test_verify_v9 -k "not Inventory": 88 passed, 2 failed (both test bugs, fixed, re-run 3 passed) => Gate compile controls PASS through compile_region: road stroke across Toy Lane, two disjoint strokes on one tile, holed loop, 9 parts, typed refusals (parts/area/verifier/cache), gate wiring, M3 GC.
`verify_sites regenerate` done: 245 emission sites, 102 with detectors, 143 waived as KNOWN GAP with reasons (release.py decoder guards 74+, delta/law validation, defensive refusals, rule-layer branches) in compiler/tests/verify_sites.json.
Remaining (exact commands, all `TMPDIR=/tmp nice -n 19 /home/tecnagamer/open3dearth-data/envs/py/bin/python`):
1 -m pytest -p no:cacheprovider -q compiler/tests/test_verify_v9.py -k Inventory   (site-off for 102 sites; slow; fix silent sites by tests or reasoned waivers)
2 fail-first: copy test_verify_v9.py + verify_sites.py (+json) into /tmp/v9head/compiler/tests, run there -k "not Inventory" (count FAIL vs controls)
3 real Fells flata/flatb ACCEPT, bump15 REFUSED (research/places/verify1/real_run.py; see handoffs/VERIFY-7-final.md for regions/outdirs), gated pier1 timing + du of <out>.verify
4 flags-off byte identity pier1 + rotterdam_slice1 vs clean git archive of 6bf5a4c
5 full pytest list (test_verify* test_ops test_terrain1 test_terrain3 test_rules1 test_rules3 test_rules5 test_rules7 test_rules_coverage test_edit15 test_edit19 test_ui_contract)
6 fill FIX_NOTES3.md results, write handoffs/VERIFY-9-final.md
