# GROUND-16 scores (fix round for the four GROUND-15 review findings)

All numbers LOCAL-MEASURED. Level 28b = out/ground16 (region fellspoint_place3_ground16r.json, same flags as ground15r, corners off). Baseline: level 28 = out/ground15.

## Design (no release schema change beyond int attrs, present only when a wedge exists)
- New int attribute `wedge_tri_sig` next to `wedge_tri_from` / `wedge_tri_count`: CRC32 (zlib) of the little-endian int64 ECEF-quanta bytes of the wedge triangles, in order, 9 values per triangle (compiler/product_formats.py wedge_signature). Index-free, so re-indexing stages do not change it. Computed in encode_scene on the FINAL emitted block (after the degenerate-triangle drop).
- Build (build.py check_wedge, called from the one dispatch paint_visual) fails closed unless: glb triangles == feature record triangles, glb vertices == record quanta in the frame (2 mm), and the recomputed signature of the block equals the compiled one. The rewrite guard now rejects any change of the triangle array (same-length too).
- encode_scene validates the original range against the INPUT triangle count before remapping (overrun, negative, zero count raise). wedge_attrs: from/count/sig must be all present or all absent (partial raises, in the encoder and in wedge_ranges); a block that vanishes entirely drops all three.

## Tests (compiler/tests/test_ground16.py, 13+ tests; test_ground9/4/5/6 unchanged-green: 63 tests OK)
Real chain: scene encoder -> features.arrow + visual.glb writers -> B.build() -> built DAE triangles per material equal the expected sets (wedge triangles in paving_block, ordinary in kerb_stone, degenerate triangles inside and before the block).
Fail-first, verified by temporary source mutations (each made the named tests fail, then restored): remove the degenerate remap (6 failures); remove the signature compare (swapped-blocks and unmoved-range tests fail); drop wedge= from the dispatch (real-build test fails); remove range validation (3 tests fail); remove the rewrite guard (same-length test fails). Mock mutations inside the tests: dispatch without wedge, split start +1, wrong material: all detected.
Swapped blocks fixture (P1): now raises "signature mismatch" in check_wedge and through B.build().

## Level 28b results
- compile, remap, pav, roof, build, check --obstruction, check --zip: all exit 0 (check pass true, level_identity_ok true). First build attempt failed only because the level id argument was "28" instead of o3e_fellspoint_28 (script argument, not code).
- Second build vs first: diff -rq empty.
- vs level 28 (out/ground15), 2923 features: same ids; 0 features with a different triangle set; 0 with different vertex/triangle arrays; 84 features (the wedge features) differ only by the added attribute wedge_tri_sig, whose value re-verified independently; from/count equal to level 28.
- Built package: 1128 material nodes, identical names, triangle multiset per node identical (2,700,664 triangles both), i.e. the painted triangle set per material equals level 28.
- Identity: Rotterdam demo35 diff -rq empty; COMBO-1 diff -rq empty; Fells default-off release differs only in manifest.json.
- Renders not redone (not needed: geometry and painted sets are identical to level 28, whose renders are in out/ground15/render).

## Residual
- The signature proves the block is the compiled one; it cannot prove the compiled wedge is what the owner wants (game look remains the owner's check). 52 unwalled steps of level 27 remain, as in GROUND-15.
