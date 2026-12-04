# MARK-2 final (2026-12-04, Claude Sonnet 5.5)
Done: conventions.py v2 (value records source/verified/evidence; N302:2025 Table 3.1-1; NL by road category; unknowns None;
2015-draft + blanket NL "no edge lines" removed; Vasteland measurement kept as MEASURED-ONE-ROAD); generate.py (Ctx,
width/centre/edge rules, boundary_states, provenance, guide lines, arrow length by speed, structure warnings); model.py
(PROVENANCE, may_confirm_topology); check.py (phase_joins, boundary_state, provenance, guide-line zone rule, report-only
measurements); proto.py (Ctx, --guide); tests compiler/tests/test_mark2.py (28) + test_mark1 (18) all OK
(PYTHONPATH=. python -B -m unittest ...; note `-I` ignores PYTHONPATH); DESIGN_MARK1.md "MARK-2" + "MARK-2 hooks".
Outputs: /home/tecnagamer/open3dearth-data/out/mark2/{bergen,bergen_guide,rotterdam,rotterdam_guide}/{markings,summary}.json,
unverified_report.json (the repo has no out/ dir; out/ lives under the data root). No screens rendered.
Dash phase: global road-key s (no per-tile reset); verified by phase_joins (max jump 0 mm); requires stable s=0 origin.
Remaining: pipeline hooks (proposal only), real connectors (lane connectivity), stop/give-way generation (no control nodes),
buffer P/R vs reference paint, re-reading N302 Table 3.3-1 and CROW sections at primary to upgrade REPORTED-UNVERIFIED.
