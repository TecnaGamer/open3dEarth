# EDIT-18 final (implementer, nothing committed)
Done: compiler/rules/{__init__,registry,harvest,cli}.py; data registry.json, constants.json, ratchet.json, registry.pin; CLI `python -m compiler registry check|list|explain|pin|harvest`
(hook added to compiler/cli.py, lazy import); compiler/tests/test_rules_coverage.py (22 tests); research/places/edit18/{DESIGN_NOTES,SCORES}.md.
Evidence: see SCORES.md. Identity runs in /tmp/claude-1000/e18 (scratch, may vanish).
Assumptions: params-like receiver heuristics and two NOT_REGION_P exclusions (facade, bridges); seeded knobs have bounds null; the first 11 exempt entries are name-heuristic.
Open: curate bounds/docs/scopes (R1/R6); Rules.get runtime trace (R1); the untracked fellspoint_place3_ground13r.json is scanned (its keys are registered) so a rename/removal of it is harmless.
Editing workflow: add knob entry by hand in registry.json, `registry pin --write`; lowering legacy: remove from constants.json legacy, lower ratchet.json.
Not touched: compiler/ops/ui, editor JS. harvest.seed overwrites the data files; it is for the initial seed only (do not rerun).
