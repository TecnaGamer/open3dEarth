# GROUND-12 scores (2026-12-11): open slits at flare | margin edges of flared ramps
Labels per AGENTS.md. Level 27 = level 25 flags (ramp-only, ramp_shape flared, corners OFF) + the fix; region compiler/real/regions/fellspoint_place3_ground12r.json (copy of ground11r, name only).

## Finding (LOCAL-MEASURED, in-process capture of the level 25 compile, 171 ramp pieces)
- Walls existed only for central|margin (C|M) and central|flare (C|F) edges. Flare|margin (F|M) edges with a height step had none: 269 such edges (step up to 164 mm), plus 51 C|F and 6 C|M steps over 1 mm without a wall. An unwalled step is an open slit (viewer: sky-coloured sliver; game: dark crease). Example: one ramp with a 100/76 mm step over 0.35 m.
- Not the cause (LOCAL-MEASURED): returned walls face the lower side 166/166; their 400 vertices coincide with surface vertices; 171/172 wall edges are edges of the surface mesh (no T-junction); flare kerb-line walls are watertight against the surface (118 edges).
- Dark strip along the flare lip and dark wedge walls: the flare's kerb-line wedge wall (52-67 mm lip) is emitted inside the ordinary per-way kerb feature with kerb_stone material. NOT changed: moving it to the walk-material ramp feature fails the exact gate (53 DOUBLE_OWNERSHIP pairs: it overlaps coplanar with another way's ordinary kerb wall, an overlap that was hidden because both sat in one feature).
- The crease dark colour in the game is HYPOTHESIS (open slit); not game-tested.

## Fix (flared only, default off identical)
`kerb_osm.step_wall` + `KerbField.ret_fm`: a wall on every F|M edge between min and max of the flare and margin heights, face toward the lower side, 1 mm tip rule as the returned walls, building clearance as the returned walls, emitted with the ramp's returned faces (walk material). Tests: compiler/tests/test_ground9.py StepWall (fail-first: AttributeError on HEAD; no-wall fixture detected as open).

## Results
- Unwalled steps over 1 mm: 329 -> 52 (F|M 261 -> 10, C|F 51 -> 36, C|M 6 -> 6). The residual 52 are not attributed (HYPOTHESIS: building-clearance skips); one neighbour ramp keeps a 36 mm, 2 m C|F step.
- Exact gate passes (compile OK), build OK, check --obstruction exit 0, check --zip exit 0, second-build `diff -rq` empty (level 27).
- Level 27 vs level 25 releases: 85 ramp kerb features changed (walls added), nothing else, except 2 trees relocated 500 mm by the tree obstruction rule (new walls occupy ground); feature set identical (2923).
- AMENDMENT (identity): default-off: Fells pier1 release differs only in manifest.json (code identity, as before); COMBO-1 flag build and Rotterdam demo35 `diff -rq` empty.
