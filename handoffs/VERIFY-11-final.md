# VERIFY-11 final (implementer; nothing committed). Details: research/places/verify1/FIX_NOTES4.md
- M1: D_KIND_MEET (recomputed); toy width-tagged road commits via compile_region; 5 kind mutants REJECT. Fells 130 ways: DEDUCED all pass, not run on real data.
- H1/H2/M2/(5): class-level + classmethod-aware inventory, content-keyed waivers, tests for the hidden mechanisms, StaticValidation table.
- Inventory: 250 sites; 148 detectors (was 72); 102 waivers = 83 unreached, 3 unreached_out_of_scope, 16 reached_unasserted, 0 fail_closed_proved.
- Fail-first vs 98398c2: test_verify_v11 8 fail / 25 pass (controls).
- Inventory tests: 8 cheap ones pass; the switch-off run (587-629 s) was run to derive the silent set (equal to the 16 waivers) after which waivers were adjusted; not re-run once more after the last waiver edit.
- Files touched: compiler/verify/{release,laws}.py, compiler/tests/{verify_sites.py,verify_sites.json,test_verify.py (setUpVerdicts),test_verify_v9.py (Inventory),test_verify_v11.py}. No compiler/real or ops change: no byte-identity check needed. Groups A/B/C not run (coordinator).

Full test totals (coordinator run after the last edit, nice -n 19, single process, in groups): test_verify* 340 passed, 147 subtests; test_ops + terrain1/3 + rules1/3/5/7 + rules_coverage + edit15/19/21/25/27/29/31 + test_ui1 + test_ui_contract 437 passed. 0 failed.
