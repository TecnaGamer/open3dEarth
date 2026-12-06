# INT-3b final (Claude Sonnet 5.5, 2026-12-05) - nothing committed, no compiles, no full suite
Findings F1-F6 of reviews/R-INT3.md fixed; mechanisms in compiler/real/DESIGN_INT3.md "INT-3b addendum".
Fail-first: all new tests were written and run RED against the INT-3 code (12 failures + 19 errors), then GREEN:
compiler/tests/test_int3.py 47 tests OK (LOCAL-MEASURED); test_mark1 + test_mark2 OK (one label-format assertion in
test_mark2.py:191 updated to the new `@registry path` form).
Files: markings/{conventions,generate,product,release,check}.py, bridges/release.py, code_closure.py (new),
pipeline_real.py, validate/{markings,bridge_records}.py, release_integrity.py, build.py (DERIVED_PRODUCT_GROUPS), tests.
Regression evidence (LOCAL-MEASURED, saved v3 releases, check.run only): Bergen 3 findings, Rotterdam 7 findings = same
as INT-3 (per-run carriers add none); both saved products still decode under strict shapes; derived_snapshot() section ==
derived_identity() on both int3 configs. 392 generated NL markings over category/speed/mode combos: 0 label problems.
Not done: no recompile / re-derive (forbidden); saved releases have old-format labels, so the new value_labels check
FAILS them until the two derived actions are re-run (code digest changed -> they are STALE anyway); the F3 race itself is
tested at snapshot level (not a live compile); Bergen/Rotterdam geometry findings untouched; arrows/edge values are
ESTIMATE/registry bound but registry records still cite sources only by text.
