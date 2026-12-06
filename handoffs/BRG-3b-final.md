# BRG-3b final (2026-12-05)
Files: compiler/real/refline/integrate.py, compiler/real/DESIGN_BRG3.md (addendum), compiler/tests/test_brg3.py (+10 fail-first tests, all failing before the fix). scene_sites.py unchanged (finding 2 Dutch section gap is caught downstream by the pocket rule).
Evidence (LOCAL-MEASURED): test_brg3.py 26 tests OK; test_ref2.py 8 OK. No compile, no full suite run.
Findings: 1 fixed (CARVED_CELL_OWNER_LOST, post-replan, owners uncapped). 2 fixed (emitted deck tops; member/group/pocket). 3 fixed (private Road copy). 4: connectivity fixed (APPROACH_DISCONNECTED); shared-area clearance residual (not small). 5 fixed (sorted before cap, rules.evaluated/skipped, tie reasons). 6 text corrected.
Risks to check in the coordinator regression compile (accepted Bergen group must stay byte-identical): per-member/pocket coverage uses deck-kind tops only (old elevated footprint beyond the deck rows now counts as loss); report additions appear only on rejected records (rules, scope, reasons on ties).
Residuals: DECK pocket thresholds (0.5 m2 / 5 cm) are ESTIMATE; production-gate fixtures, CARVE_ON_CENTRELINE, pier fixtures still absent.
