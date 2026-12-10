# TREE-1 checkpoint 3 (2026-12-10): implementation done, builds running

## Done
- compiler/adapters/beamng/tree_policy.py (new): features from the release only, R0 street zone, refusals
  (building <= 0.3 m, carriageway surface, <= 1.1 + 1.0 m from the lane path), RULE = None (branch B, OSM-confirmed
  only), PROCEDURAL crowns (6-sided trunk + 3 icosphere lobes, 252 tris, cap 300; 4-green table).
- Hooks (minimal): build.py (import, kwarg `tree_policy`, exclusive with drop_trees, dropped set from TP, TP.draw before
  the instance loop, changes_geometry, README); run.py (`--tree-policy admit-credible`, kwarg pass-through).
- compiler/tests/test_tree1.py: 8 tests OK; fail-first on HEAD: import error (1 error). test_fells1/demo7/demo23 OK in
  the HEAD+TREE-1 snapshot.
- Snapshots: <data>/build/tmp/tree1/base_tree (git archive HEAD), mine_tree (HEAD + TREE-1 hunks only, via
  apply_tree1.py) so the parallel PAV-1/MARK-2/HGT-1/FURN-1 edits are excluded from every build.

## Running / remaining
`<data>/build/tmp/tree1/run_tree1.sh build check zipcheck` (o3e_fellspoint_18 into <data>/out/tree1), then
`again ident_fells ident_rot`, P4/P5/P6 evaluation (eval_tree1.py to write), renders (Broadway Square, rowhouse
street), one look-fix round, DESIGN_TREE1.md section 5, TREE-1-final.
