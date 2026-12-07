# DEMO-7 checkpoint 1 (implementer, opus)

Done:
- `compiler/adapters/beamng/trees.py` (new): released dims -> procedural tree (tapered trunk, 4-sided branches,
  two-sided alpha-tested leaf cards with crown-volume normals), seeded by sha256(feature_id); leaf atlas 2048 RGBA
  composed from the CC0 LeafSet024 sprites (sha-checked) or procedural leaves.
- `level.py`: `material_json(alpha_ref=)` adds alphaTest/alphaRef (HYPOTHESIS field names); `TextureSets.extra_files`
  (unverified paths of non-map kinds such as foliage opacity; verified in build `_write_tree_atlas`).
- `build.py`: `trees=False` arg; tree instances replaced by trees.py meshes (bark = o3e_v_bark set, leaves =
  o3e_v_tree_leaves); report["trees"]; README section labelled INVENTED. `run.py --trees`.
- Out-of-repo tools: `<data>/out/demo7/renders/render.py` (perspective numpy z-buffer, back-face cull, mip alpha test),
  `lineup.py` (mini package of 6 released trees + proxies). lineup_v2.png reads as trees.

Remaining: test_demo7.py; DESIGN.md section 13; full build with/without --trees (byte-identity vs HEAD code without
flag); street-level comparison render from a route camera; tri totals; final handoff.
