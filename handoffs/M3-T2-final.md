# M3-T2 final hand-back (2026-12-03)
Design: compiler/real/DESIGN_M3T2.md. Checkpoints: handoffs/M3-T2-{1,2,3}.md. Numbers LOCAL-MEASURED unless labelled.
Table: out/m3t2/table.md (regenerate: build/tmp/m3t2/mktable.sh). Load average 6-33 from other agents: timings noisy.

## (1) Size: adaptive both ways, error-bounded (implemented, terrain_mesh = "tin")
compiler/real/terrain_tin.py (new) + terrain_adaptive.TinField: greedy Garland-Heckbert TIN on the DTM pixel-centre
nodes (batch insertion, GEOS Delaunay on exact integer coordinates, exact int64 point-in-triangle), accept iff
max |z_n - plane| <= eps over observed nodes inside each triangle; ALL TIN edges noded into the level-0 arrangement, so
the delivered draped mesh IS the TIN; exact per-2 m-cell extrema for clearance bounds. Library evaluation (no
installs: gated): triangle (non-free commercial), CGAL (GPL/LGPL review), pydelatin/martini (MIT/ISC, not in env,
heightfield-only), scipy (absent) -> numpy + GEOS (present, LGPL already used).
| build (default = margin 0) | terrain err vs raw rmse / p99 / max m | terrain tris | release MB | status |
|---|---|---|---|---|
| Bergen M2-c | 0.153 / 0.643 / 4.03 | 391,569 | 52.8 | OK |
| Bergen M3-T eps100 | 0.013 / 0.028 / 1.22 | 1,767,775 | 171.3 | OK |
| Bergen TIN eps50 / 100 / 250 | 0.015/0.045/0.074* ; 0.032/0.089/0.100 ; 0.078/0.213/0.250 | 538k / 363k / 209k | 71.9 / 55.0 / 39.3 | OK x3 |
| Rotterdam M2-c | 0.068 / 0.271 / 2.00 | 122,518 | 87.5 | OK |
| Rotterdam M3-T eps100 | 0.017 / 0.041 / 0.94 | 644,551 | 154.7 | OK |
| Rotterdam TIN eps50 / 100 | 0.018/0.046/0.348* ; 0.033/0.086/0.348* | 215k / 132k | 92.2 / 79.5 | OK x2 |
| Rotterdam TIN eps250 | exact gate ERROR (buildings, see residuals) | | no release | ERROR |
(*) every pixel over eps is a shore-rule vertex (declared M1 rule, z = wl + 51 mm; Bergen eps50 10 px of 616,813)
except one Rotterdam pixel whose node is graded by the raw wegdeel mask but owned by a terrain face.
Recommended default: eps = 100 mm, margin 0: release at M2-c size (Bergen +4 %, Rotterdam -9 %) with max error
bounded (was 4.0 / 2.0 m) and rmse 5x / 2x lower; collision 13.0 / 16.7 MB. Wall 117 s / 1.64 GiB Bergen, 285 s /
2.52 GiB Rotterdam (M3-T 185 s / 4.16 GiB, 827 s / 2.94 GiB; noisy). Triangles are up to 90 m on flat ground and
node-scale on relief (screens). Trade-off: terrain dihedral p95 21-26 deg (M2-c 19.5 / 5.5): planar facets with
sharper kinks at TIN edges; glb crease normals (35 deg) smooth them visually. Determinism: Bergen compiled twice from a
frozen snapshot (build/tmp/m3t2/tree) -> identical release acb9821b... .

eps250 RESIDUAL: Rotterdam eps250 fails the exact gate: steep DOUBLE_OWNERSHIP building f-..1224 vs f-..1226 /
f-..1227 (same-facing coincident walls; reproduced from the frozen snapshot, so not a concurrent-edit artefact).
HYPOTHESIS: a coarser ground changes the footprint ground heights used by building planning (_plan_building /
_plan_building_bands parts) so two building solids share same-facing walls; building module, not analysed. eps <= 100
mm passes both regions; do not ship eps250 for Rotterdam until analysed.

## (2) Joint steps: root cause (no tolerance)
Rotterdam 0.241 m: terrain 704 vertex V (deck-outline triple point) 2 mm off a 2.05 m chord of terrain 749 that
drops 2.4 m; V reads the BILINEAR (curved) field 0.241 m above the chord. Weld/degenerate hypothesis REFUTED (GEOS CDT
emits no zero-area triangles on collinear boundary vertices; tested). Root cause: curved field + straight chords ->
any vertex present on one side only (T-junction / triple point across a sliver) steps. Fix by construction: PL ground
with all edges in the arrangement (every chord lies on the surface). Fail-first unit test (bilinear > 5 mm, TIN < 2 mm).
After: the 0.241 joint is gone; Rotterdam walkable max 0.104, road_road 0.044; Bergen 0.071 / 0.071 (2 road_road
joints > 0.05; M2 same tree: 0). Remaining maxima are all boundaries 1-10 mm apart across a conforming sliver of a
third feature on near-vertical DTM steps (quay, rock cut): validator continuity.samples pairs non-adjacent boundaries
within joint_eps 0.02 m, so dz = slope x plan offset. SUSPECTED VALIDATOR ARTEFACT (not edited; compiler/validate out
of scope): joints should be adjacency-based or subtract slope x distance.

## (3) Deck margin: exception removed in TIN mode
terrain_deck_margin_mm default 0 for TIN: both regions pass the exact gate (build_m0), validator verdicts identical to
margin 4 m, eps bound now holds next to decks. Guard cells kept for deck interiors / outline cells / water edges
(per-cell at-grade + shore logic, not an accuracy exception). M3-T failure mechanism: HYPOTHESIS (chord-vs-curve), not re-run.

## (4)-(7)
(4) Feature boundaries are constrained edges (as before); DTM ridges/valleys/cliffs captured by error-driven vertex
placement (wireframes), no polyline extraction, TIN edges not forced along road edges (no point+segment CDT available).
(5) Kerbs NOT implemented. Evidence: AHN4 shows sidewalk above carriageway along 13.2 km of BGT voetpad|rijbaan edges,
p50 0.083 m (p25 0.038, p75 0.116), 68 % in 0.05-0.25 m (build/tmp/m3t2/kerb_evidence.py); grading smears it. Joint
model designed (DESIGN_M3T2.md); blocker: voetpad is class road (DRIVABLE), any kerb fails road_road (0.05 m) ->
needs a coordinator decision on a walkable-not-drivable pavement class + validator support.
(6) Collision == visual mesh == TIN: eps at every observed pixel incl. next to features (graded roads: INFERRED grading).
(7) LOD note in DESIGN_M3T2.md (insertion-order LODs with measured error; tile edges with shared border vertices; LOD
never removes feature boundaries/owner faces/collision).

## Validator, same tree (out/m3t2/reports; M3-T quadtree build_m3tq vs TIN build_m0, Rotterdam)
Better: inverted_normals, self_overlap_2p5d, bridge_support, pier_tops (5->0), landing_steps FAIL->PASS; bank_closure
unclosed 47.2->0.3 m; triangles 2.10M->0.88M. Worse: manifold_edges 1->5, elevated_edge_closure unclosed 666->1417 m
(largest new finding: level-1 structure f-...0499 at (-366,-4.6), 778 m edge), overhang_edge_closure 25->76 m,
step_edge_closure 34->74 m, void_edges 0.01->0.46 m, centreline_profile failing lines 40->54. Bergen (M2 grid same tree
vs TIN): tunnel_mouth_closure PASS->FAIL (0.40 m, one terrain edge at (-376.6,-428.2)), overhang 38->123 m, step_edge
10->21 m; better: ground_under_elevated 24.0->6.2 m2, bank_closure 11.4->4.5 m, drivable_slope over-limit 33.7k->26.7k
m2. NOT root-caused (HYPOTHESIS: walls/deck slabs segmentized at 2 m with bottoms on the ground meet ground edges whose
vertices are now the TIN crossings, plus changed ground heights in deck/building planning).

## Hooks (EDGE-1/REF-2 files; re-read before each edit)
scene.py: _partition(..., cell=None) + conform call uses it; partition_levels passes cell=terrain_adaptive.level0_cell(P).
scene_no.py: compose _partition(..., cell=terrain_adaptive.level0_cell(P)). Nothing else in shared files. My files:
terrain_tin.py (new), terrain_adaptive.py (TinField, level0_cell, prepare_field/refine_lines dispatch), DESIGN_M3T2.md,
compiler/tests/test_m3t2.py (8 tests; with test_m3t 21/21 OK). Canonical region files unchanged (TIN regions:
out/m3t2/regions_*/ via build/tmp/m3t2/mkreg.py). research/BNE_REUSE.md appended. Screens docs/screens/m3t2/ (4).
test_m2c error (landing.deck_road_samples signature, EDGE-1) not chased.
