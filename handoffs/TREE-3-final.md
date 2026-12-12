# TREE-3 final (2026-12-12): opt-in look-canopy tree policy; precision bar MISSED
Details: research/places/tree3/SCORES.md, DESIGN.md. Nothing committed. Checkpoints TREE-3-1, -2.
- Built: `--tree-policy look-canopy --tree-canopy-facts F --tree-canopy-facts-sha256 S` (default OFF), tree_canopy.py (offline measure + fail-closed loader, exact release key), tree_policy.py/build.py/run.py hunks, tests test_tree3 (13 OK, fail-first, mutations 28/31 + 3 equivalent).
- Level 29f <data>/out/tree3/build/o3e_fellspoint_29f.zip: 216 trees (18 OSM + 198 look); collision +4,752 (=24 x 198), visual +49,896 (+2.25 %); ownership/obstruction/zip checks pass; second build identical; default 29d and demo35 diff -rq empty.
- B1 MISSED: false-tree rate 0.375 (designer) / 0.35 (blind reader) vs 0.15 bar, mostly "unclear" not clearly false (N 4 and 0 of 40); controls 0/10 trees. One round, no re-tuning.
- Owner decisions: accept look policy as opt-in density filter only? or one new round on the centre/edge rule (needs a new pre-registered bar)? commit editor work first (release digest moves).
Files: compiler/adapters/beamng/{tree_canopy.py,tree_policy.py,build.py,run.py}, compiler/tests/test_tree3.py, compiler/real/regions/fellspoint_place3_tree3r.json, research/places/tree3/*.
