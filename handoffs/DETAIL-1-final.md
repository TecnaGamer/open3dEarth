# DETAIL-1 final (2026-12-06, Claude Sonnet 5.5). Labels: LOCAL-MEASURED unless marked.
Design: compiler/real/DESIGN_DETAIL1.md. Code: compiler/real/detail/{__init__,model,build}.py. Tests: compiler/tests/test_detail1.py
(24 tests, 4 s, `nice -n 19`, 1 thread, O3E_TEST_TMP set; all OK). Nothing committed; gate/policy untouched; no region compiles.

Scene: synthetic flat road 24 x 8 m = 12 tiles (4 m), pothole A (R 350 mm, floor 200, depth 80, rim 150 x 15 mm), pothole B
(R 300, depth 60), manhole cover asset (o3e.asset.manhole_cover_600@1). 8034 visual triangles (6144 flat baseline), visual
220 KB, collision 203 KB.

1 Identity: id = sha256(parent|kind|key)[:16], key = 1 m cell + slot. Depth/radius/move-in-cell keep id; other cell/slot/parent
  change it; duplicates refused; sub ids detail_id/{floor,wall,rim}; material edge ids detail_id/edge/k (stable under depth change).
2 Provenance: pothole existence/position/geometry PROCEDURAL, material INFERRED, synthetic=true (also on sub-features);
  OBSERVED without source, or with source resolution coarser than depth, or missing/unknown class -> build refuses (tested).
3 Asset: record = asset id + digest + parent binding + derived transform; z on delivered surface within 1 mm; floating (20 mm),
  digest mismatch, unknown parent/asset detected; asset claims nothing (VISUAL_ONLY, collision = parent surface).
4 Gate (real ownership_exact.validate on the built road claim): OK with and without potholes (8034 tris). Fail-first: the
  manhole as a coplanar claimed disc -> DOUBLE_OWNERSHIP; duplicate claim -> ERROR. Mesh conforming (no T-junction/crack).
5 Collision (vertical rays, 5041 samples/pothole at 15.6 mm step vs analytic spec): A max 11.9 mm (14.8 % of depth), p95 4.2,
  rms 1.9; B max 10.1 mm (16.9 %), centre depth error <0.01 mm. A-priori criterion 20 % of depth. Fail-first: no-detail collision
  misses the full 80 mm; collision at 2x refinement (125 mm) = 25.5 mm max (32 %) FAILS, so collision uses the same 4x.
  (Error is chord/smoothstep-wall error, scales with cell^2/curvature: resolution must follow depth and wall width. ESTIMATE.)
6 Material: labels floor/wall -> asphalt_base_course, rim/parent -> asphalt; boundary = closed loop(s) (A 49 edges, B 40) with unique
  ids; loop radius deviates from spec contour by up to ~±45 mm (lattice-approximate; residual).
7 Determinism: two builds byte-identical; input order shuffled identical; two subprocesses with PYTHONHASHSEED 1 and 977 give the
  same product digest. Spec uses integer math only.
8 Incremental: depth 80 -> 110 on A changes exactly tile (2,0) (visual+collision) and detail A: 3 of 27 digests; B, manhole,
  all other 11 tiles byte-identical; changed tiles == tiles with nonzero vertices within the predicted dependency set
  (bbox + 1 cell); move across a tile edge changes only the predicted tiles; remove B+manhole leaves A identical; revert restores digest.
Residuals/open: flat parent only (no slope/crown/curvature, no real-road sampler); parent-geometry digest not part of tile keys;
manhole is not a recess/ring hole (z-fight handling is a renderer concern); no LOD / dynamic properties; measurement from one scene.
