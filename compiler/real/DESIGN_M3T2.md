# DESIGN M3-T2: error-bounded adaptive TIN ground surface (TASK M3-T2, 2026-12-03)

Labels DEDUCED unless marked. Builds on DESIGN_M3T.md. compiler/ownership_exact.py and compiler/validate/ not edited.

## Problem (LOCAL-MEASURED, M3-T handoff)
M3-T (quadtree on the 2 m clearance cell, node lines at the finest level) met eps = 100 mm at source resolution but
could only refine: nothing coarser than the 2 m cell, and a failing 2 m cell got lines through all node rows/columns
(2 triangles per pixel). Release size 53 -> 171 MB (Bergen), 88 -> 155 MB (Rotterdam). Walkable joint step 0.241 m
(Rotterdam) and road_road 67-76 mm (Bergen) appeared.

## Root invariants
1. ONE ground surface G(x, y), piecewise linear (PL), with ALL its edges noded into the level-0 arrangement. Then every
   level-0 face lies inside one triangle of G, every draped vertex samples G, and every draped triangle is a planar
   piece of G: the delivered draped surface IS G (to the 1 mm snap rounding), whatever feature boundaries cut it.
2. Error bound vs the RAW DTM: |G(n) - z_n| <= eps at every observed node n (DTM pixel centre; graded road nodes are
   the M2 grading of the observations, void-filled nodes are not bound), by construction of G.
3. Clearance bounds (cell_max / upper / lower per 2 m cell) are exact extrema of G over closed cells, so they stay
   rigorous when triangles are larger than the cell.

## ONE mechanism (replaces M3-T quadtree lines + bilinear node field when terrain_mesh = "tin")
compiler/real/terrain_tin.py + terrain_adaptive.TinField:
- Nodes = DTM pixel centres (raw observations, pull-push void fill INFERRED, M2 road grading), one ring of linearly
  extrapolated virtual nodes so the hull covers the region.
- Greedy insertion (Garland-Heckbert) in batches: GEOS Delaunay of the vertex set on exact integer node coordinates
  (< 2^13: in-circle exact in doubles); each new triangle evaluated in exact int64 (point-in-triangle by edge
  cross products); triangle passes iff max |z_n - plane_T(n)| over observed nodes inside closed T <= eps; else the worst
  free node inside T is inserted. Terminates: a failing triangle has a failing non-vertex node (vertices have residual
  0), each insertion destroys it. Initial lattice every terrain_tin_step_mm (64 m): max edge 64 sqrt(2) m.
- TinSurface: exact point location (per node-square candidate lists, SAT in doubled integer units), barycentric
  sampling; per-triangle flags inferred (any void-filled node inside) / graded; exact per-cell extrema (cell corners,
  TIN vertices inside, TIN edge x cell side crossings: the extrema of a PL function on a convex cell).
- Lines: every TIN edge + the four sides of every GUARD cell (2 m cells meeting a water boundary: the shore rule raises
  shore vertices and bounds only the cells they touch; cells within terrain_deck_margin_mm of an elevated outline or
  inside a deck: landing / at-grade logic is resolved per cell, M2-a/b). Level-0 arrangement gets no global 2 m grid
  (meshing.conform_partition(cell = 0) for level 0 only; elevated levels unchanged).
Replaces: AdaptiveField.sample (bilinear) -> TIN; refine_cells lines -> TIN edges; Field cell bounds -> exact TIN
extrema. Owner/precedence/partition unchanged (the lines own nothing).

## Joint steps: root cause (Rotterdam 0.241 m, LOCAL-MEASURED on the M3-T release)
Diagnosed with build/tmp/m3t2/topjoints.py (read-only use of compiler.validate.continuity) + joint_diag2.py: the joint
terrain 704 / terrain 749 at (-77.645, 370.879): 704 has a boundary vertex V (a deck-outline triple point) lying
~2 mm off a 2.05 m straight boundary edge of 749 that drops 2.4 m; V samples the field at 7.381 m, the chord of 749 at
that point is 7.140 m. NOT a weld/degenerate-triangle drop (weld hypothesis refuted: GEOS CDT emits no zero-area
triangles on collinear boundary vertices, tested; the two boundaries are 2 mm apart, a sliver face separates them).
Root cause: the M2/M3-T ground field is BILINEAR (curved) inside node squares / cells, mesh edges are straight chords,
so any vertex present on one side of a seam and absent on the other (T-junction, triple point across a sliver) reads
the curved field off the other side's chord; raw relief (M3-T) made the curvature large. Invariant 1 removes the class:
with G PL and its edges in the arrangement, every chord lies on G, so any vertex on any seam has the same height on
both sides, independent of which vertices each side has. No tolerance involved.

## Failure cases
DTM voids (care = observed only; void triangles flagged INFERRED); graded roads (bound vs graded nodes; road error vs
raw = grading, as M2, INFERRED); region > 8191 nodes per axis (ValueError: split into tiles); flat water (no observed
nodes, coarse triangles, water faces flat anyway); shore lift (declared M1 rule: shore vertices at wl + 51 mm, the
only measured exceedances of eps); determinism (sorted vertex set, exact predicates, lexsort tie-breaks).

## Acceptance (measured; see handoffs/M3-T2-final.md)
Unit (compiler/tests/test_m3t2.py): planar fixture unrefined; bound at every node and mesh == TIN through a real
conform_partition; fail-first: replacing TIN edges by the 2 m grid breaks the bound; exact cell extrema vs dense
sampling; guard faces stay in cells, others span cells; determinism. Delivered: exact gate OK both regions, error vs
independent raw DTM (tools/terrain_eval/m3t_measure.py, python -I), sizes, joint steps, double-compile identity.

## Deck margin (goal 3): exception removed in TIN mode
M3-T declared terrain_deck_margin_mm = 4000 (2 m cells within 4 m of an elevated outline kept the M2 tessellation of the
source-resolution field, so the bound did not hold there: max error 1.22 m) after a Rotterdam gate failure (steep
DOUBLE_OWNERSHIP graded pavement vs deck_fit_blend road). With the TIN ground both regions pass the exact gate with
margin 0 (LOCAL-MEASURED: out/m3t2/{rotterdam,bergen}/build_m0 status OK; validator verdicts identical to margin 4 m;
releases 1.3 / 1.6 % smaller), so the TIN default is 0 and the eps bound now also holds next to decks (Bergen terrain
max 0.100 m incl. those cells). Guard cells remain for deck interiors and outline-crossing cells: that is the per-cell
at-grade/landing ownership logic (M2-a/b), not an accuracy exception (mesh == TIN inside them too). Mechanism of the
M3-T failure: HYPOTHESIS, not re-run: deck_fit_blend vertices sampled the bilinear (curved) source field while the
node-resolution pavement faces followed its curvature between them, the chord-vs-curve class diagnosed for the joint
steps; the PL ground removes the curvature between vertices.

## Breaklines (goal 4): status
Feature boundaries (BGT/NVDB road edges, water edges, deck outlines, building outlines, bore corridors) are constrained
edges of the one arrangement, as before. DTM ridge/valley/cliff/ditch lines are NOT extracted as polylines: the greedy
TIN places vertices where |z - plane| exceeds eps, which concentrates node-scale triangles along exactly those lines
(wireframe renders), and the bound holds across them. TIN edges are not forced ALONG road edges (no CDT with
constraints: GEOS has no point+segment CDT; installs gated), so a slope kink at a road edge is resolved within one
pixel rather than on the edge itself. Reversible: a constrained TIN would drop the residual pixel-wide ramp.

## Kerbs and sidewalks (goal 5): evidence and joint model (NOT implemented in M3-T2)
Evidence (LOCAL-MEASURED, build/tmp/m3t2/kerb_evidence.py, raw AHN4 0.5 m, Rotterdam): along 13.2 km of BGT voetpad |
rijbaan/parkeervlak shared edges, sidewalk minus carriageway at +-0.75 m: p25 / p50 / p75 = 0.038 / 0.083 / 0.116 m,
68 % of 11,807 stations in 0.05-0.25 m. Kerbs are observed; the M2 grading (box mean over the union of ALL wegdeel,
voetpad included) smears them; no BGT kerb-line object was found in the slice (insufficient evidence for IMGeo-plus
kerb lines; not assumed).
Joint model (design, DEDUCED): two grading/TIN domains, carriageway (rijbaan*, parkeervlak, OV-baan) and rest; each a
TIN of its own nodes (care = own domain), both TINs' edges in the arrangement. Kerb vertex = vertex on a carriageway |
voetpad shared edge where (rest - carriageway) in [h_min, h_max] (declared policy, e.g. 0.04-0.30 m): two heights,
kerb wall (class kerb, vertical, owned, collision) between them, height basis OBSERVED (both sides fitted to observed
nodes within eps) else no kerb (flush, single height = rest domain): never a fabricated default height. Prerequisites
found: voetpad is class "road" (validate.policy DRIVABLE), so any kerb would fail road_road_steps (limit 0.05 m);
pavement must become walkable-not-drivable (e.g. road_verge or a new sidewalk class added to WALKABLE) - a semantic
change outside this task's hooks; validator joint census/closure need the kerb class. Not started for that reason.

## Collision near physical features (goal 6)
The collision product is the same mesh (mesh == TIN), so the eps bound holds at every observed pixel centre including
next to road edges, ditches, embankments and walls; graded road nodes deviate from raw by the M2 grading (INFERRED).
No separate coarse collision LOD exists; LOD below must never coarsen collision.

## LOD note (planetary)
Greedy TIN error is a per-vertex insertion order: a coarser LOD = the TIN of the first k inserted vertices with its
own measured max error (geometric-error metadata). Tile edges: refine per tile with the tile border nodes forced as
vertices along shared edges (both sides insert the union of border vertices, so edges conform); LOD may only remove
TIN refinement vertices, never feature boundaries, owner faces or collision-required edges (identity unchanged).
Collision keeps the finest TIN. Hierarchy: quadtree tiles at power-of-two node lattices; eps per level doubles.
