# RULES-5 final (designer+implementer; NOTHING COMMITTED)
Design: research/places/rules1/DESIGN.md section 11. Notes: research/places/rules1/FIX_NOTES2.md (finding table, fail-first, residuals).
Changed: compiler/rules/{isolation.py NEW, registry.py (Snapshot, pinned, scan hardening), resolve.py (Trap pickle/copy)}; compiler/ops/{merge,schema,api,check_region}.py; compiler/real/pipeline_real.py (compile_region holds one registry snapshot); tests test_rules5.py NEW, test_rules3.py (weak tests removed), test_rules1.py (1 expectation).
Evidence: see FIX_NOTES2.md. Continuation if anything is open: rerun the suite list from the TASK line; HEAD archive at the session scratchpad/head.
Suites: 511 passed + 1 fixed regression (terrain3 f7, compile_region source) -> rerun subset 252 passed. Flags-off identity (Fells pier1, rotterdam_slice1) identical but adapter.version.code. Fells zone: 1/2947 changed (way/336291784 isolated, still works).
Fail-first on HEAD archive: test_rules5 23 failed / 5 passed (about 10 of the 23 are API absence).
