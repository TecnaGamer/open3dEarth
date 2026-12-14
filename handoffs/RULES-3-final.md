# RULES-3 final (implementer; NOTHING COMMITTED)
Notes: research/places/rules1/FIX_NOTES.md (finding table, deviations, residuals); design addendum research/places/rules1/DESIGN.md section 10.
Changed: compiler/rules/{resolve,registry}.py; compiler/ops/{schema,merge,api,bind}.py; compiler/real/{scene_osm,pipeline_real}.py (hooks only); tests: compiler/tests/test_rules3.py (new, 23), test_rules1.py (2 rewritten).
Evidence (LOCAL-MEASURED): requested suites 486 passed (518 s). test_rules3 on a clean git archive of HEAD: 20 failed / 3 passed (not reproduced: height_mm-vs-levels consistency, zone removal orphan report, one-sided shared wall).
Flags-off identity vs HEAD archive: Fells pier1 (10 files) and rotterdam_slice1 (7 files) byte-identical except manifest.json /adapter/version/code. Fells one zone + one rule: 1 of 2947 features changed (way/336291784 roof 11800 -> 17800, +zone_rule), as in RULES-1.
Residuals: ops/ui/server.py REQ_KEYS untouched (writer-side refusal only); shared-wall pairs refused (not recomputed baseline); runtime trap covers executed paths; equal-value rule = NO_EFFECT (deviation from literal "used = hit").
