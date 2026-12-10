# TREE-1 checkpoint 4 (2026-12-10): round-1 build done

- o3e_fellspoint_18 round 1 built (<data>/out/tree1, wall 344.8 s, cpu 321.4 s, under the shared lock).
  Released 787: kept 18 (class osm), 767 below, 2 refused (carriageway); 18,456 proxy collision tris removed.
  Look: 18 trees, 252 tris max/tree, 4,536 tris total; level visual 2,212,692 (vs GEN-4 2,208,156 at level 13).
- P1 (LOCAL-MEASURED, offline truth): admitted 7/18 = 0.389, Wilson [0.20, 0.61]: MISSED (bar 0.85).
  One-to-one recall 7/346 = 0.020 (was 0).
- Admitted positions: 14 in the Broadway median rows (y -192..-142), 2 on Broadway north, 2 near Aliceanna.
- Pending: check --obstruction and zipcheck (queued on lock), renders r1 (tree1) / r0 (gen4) with
  <data>/build/tmp/tree1/views.json, then the ONE fix round (planned text fix: report says "held-out bar" but the
  rule failed on the development half), then `again ident_fells ident_rot`, eval_tree1.py, final.
