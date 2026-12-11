# GROUND-15 scores: D1c "paint the wedge in place" (level 28, region fellspoint_place3_ground15r, corners off)

Labels: LOCAL-MEASURED unless stated. Design: research/places/ground14/DESIGN.md.

| Check | Result |
|---|---|
| Unit tests (ground9/4/5/6) | 49 OK (Ground15Wedge: 7 tests, real exact gate: one feature OK, split into two features DOUBLE_OWNERSHIP) |
| compile (exact gate) | status OK, 2923 features (same as level 27) |
| level 28 vs 27 geometry | same feature ids; triangle SET of all 2923 features identical; 84 kerb features carry wedge_tri_from/count (2542 triangles = 1271 wedge quads) |
| wedge range sanity | all 2542 range triangles vertical; 0 wedge triangles overlap an ordinary same-facing wall triangle (50 mm, 1.79 deg, area > 1 mm^2) anywhere, including the same feature |
| build, check --obstruction, check --zip | exit 0, 0, 0 (level o3e_fellspoint_28.zip) |
| second build, diff -rq | empty |
| identity: Rotterdam demo35 | diff -rq empty |
| identity: COMBO-1 | diff -rq empty |
| identity: Fells (pier1 default-off) release | differs only in manifest.json (as in GROUND-12) |
| renders | out/ground15/render (ramps 08, 09, 10, 01, 05, 06; top-down + 2 street angles; same pose list as GROUND-12, private zone excluded) |

Finding (triangle order hypothesis): emit -> scene encoding -> release -> glb preserves order, BUT encode_scene drops 602 exactly-degenerate triangles per release, which shifted the range indices. Fixed in compiler/real/pipeline_real.py (range follows the drop, only for features with the wedge attrs; default-off untouched). The build check (range inside the feature, every triangle vertical) did not fire.
Not measured: how the wedge looks in the game (owner check); the renders were not inspected by the agent for colour.
