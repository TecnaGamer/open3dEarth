# MARK-2 (US road markings, 2026-12-10, Claude Opus) final (round 2 measured; 3 checks pending)

Labels as in AGENTS.md. Nothing committed; CPU only. Design + pre-registration: compiler/adapters/beamng/DESIGN_MARK2.md
(sections 1-5 sha256 55a5f6d83a7bbb708f4ca8740432b64fe1b8311f2324425b84ba04cc90f8c05a, hashed before any build).
Checkpoints MARK-2-1..4. Output is OSM-derived (ODbL layer if distributed; ODBL-1 design parked).

## Files (uncommitted)
New: compiler/adapters/beamng/{us_markings.py, us_markings_rules.json, DESIGN_MARK2.md}, compiler/tests/test_mark2_us.py
(20 OK). Hooks in build.py/run.py applied by <data>/build/tmp/mark2us/apply_hooks.py (import, us_markings=None kwarg,
one block after release marking runs, changes_geometry, README lines, --us-markings flag); PAV-1/HGT-1 hunks untouched.

## Round 1 (LOCAL-MEASURED, <data>/build/tmp/mark2us/eval_round1.json; level <data>/out/mark2/fells16_r1/o3e_fellspoint_16.zip
sha256 6ac844dba2577fedd7edf7e17fc54d5eb04755ef5a8c9eea1a2e723dc5719689)
Met: M1 32/32 marked crossings right style; M2 52 crosswalks in MUTCD ranges; M3 32 stop lines, min gap 1.52 m, all
controlled; M4 0 violations, 0 edge lines; M5; M7 +0.836 % tris (+18,460), max tile +2.09 %, zip +0.32 %; M8 collision
equal on 25 tiles; M9 check --obstruction exit 0, --zip ok; M13 172 records all INFERRED; M14 240.5 s vs base 256.1 s.
MISSED: M6 (456/18,460 centroids outside 0.010-0.030 m; vertices exact). Fail-first: test module errors on HEAD.

## Fix round (one round; no bar changed)
refine_strip (adaptive drape subdivision, tol 4 mm) -> in-memory centroid dz 0.0146-0.0283, 20,718 tris; centre/lane
runs < 3.05 m dropped (stray fragments inside intersections seen in renders). Two new tests fail on round-1 code.
Look (software renders <data>/build/tmp/mark2us/render_r1b): double yellow, transverse crosswalks, stop lines, square
east-side perpendicular stalls plausible. Still wrong: Broadway Square west carriageway has no stalls (street_side bays
lie outside the kerb: no_room); 26 parallel stall rows rest on the metered-street proxy (ESTIMATE); presence of all
paint is inferred, not observed.

## Round 2 (final build; DESIGN_MARK2.md section 6)
Level <data>/out/mark2/fells16/o3e_fellspoint_16.zip sha256 344e905cf9bd7f466a1f75a2717893a02d33825d14dc59f72a3fe646c09d2060
(252.5 s). Met:
- M1-M8 and M13: M6 0.0146-0.0283 m; +0.936 % tris, max tile 2.24 %.
- M11: two runs `diff -rq` empty.
- M10 Fells: HEAD vs working tree without the flag, `diff -rq` empty.
- check --zip ok.

PENDING at hand-back (queued, one at a time under the lock; logs <data>/build/tmp/mark2us/run3.out and run4.out):
- `check --obstruction` rerun (the first attempt timed out on the lock).
- Rotterdam demo35 HEAD build and `diff -rq` (ident_rot.txt).
- Round-2 renders (render_r2).

---
# Earlier record (different task, MARK-2 NO/NL 2026-12-04), kept verbatim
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
