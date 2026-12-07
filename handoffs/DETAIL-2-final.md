# DETAIL-2 final (2026-12-07, Claude Sonnet 5.5). Labels: LOCAL-MEASURED unless marked.
Design: compiler/real/DESIGN_DETAIL1.md (DETAIL-2 section). Code: compiler/real/detail/parent.py (new); small edits to
build.py (validate_records split out; lattice refuses recessed asset) and model.py (Placement.recess_mm, recessed asset).
Tests: compiler/tests/test_detail2.py (24, OK); test_detail1.py (24, OK). Not committed; gate/policy untouched; opt-in,
imported by no pipeline; DETAIL-1 fixture product digest identical to HEAD (a70f682c...). Synthetic parents only.

1 Sloped/crowned parents: ParentMesh = one conforming sheet (overlap, inversion, T-junction, step all refused; exact tile-cut
  duplicates welded); sampler = lowest canonical delivered triangle, exact, rounded once. Detail mesh = bisection of the
  parent's own edges (no re-triangulation); perimeter never split. Outside influence |z - P| <= 1 q (7.6 um).
  Collision error vs parent + plumb displacement, same on flat / 8 % slope / crown / twist: 80 mm pothole max 11.5 mm (14 %),
  p95 4.8, rms 2.1; 60 mm max 8.4 (14 %). Worst over 200 irregular parents 18.3 % of depth (criterion 20 %).
2 Tile keys: key = sha256(code digest, kind, tile, parent id, local parent-triangle digest, refined base triangles, nearby
  pothole records); emit_tile reads only that. Incremental == clean for depth, move, add, remove, recess depth, parent
  vertex under/away from a pothole, crossfall law, diagonal flip, and 150 random edit scenes. Fail-first: a key without
  parent geometry reuses stale tiles (detected). Far parent edit dirties 1 of 8 tiles.
3 Manhole recess: achieved inside the unchanged exact gate. The parent is cut and loses the area; the instance owns the
  lowered floor and wall ring (asset ..._600_recessed@1, PHYSICAL, OWN_SURFACE; evidence still PROCEDURAL). Gate OK, mesh
  closed. Fail-first: lowered cover over the uncut road = DOUBLE_OWNERSHIP. Collision error < 0.01 mm (20 mm recess,
  samples away from the outline); outline within 1 mm radially at its vertices (chords up to ~3 mm inside, DEDUCED).
Stress: 200 + 150 irregular-parent scenes built, no gate error, no crack, open edges == parent perimeter (second set).
Cost (16 x 8 m crowned strip, 256 parent tris, 1 thread, load ~1.7, median of 7):
  parent only 256 tris, vis 10.0 kB, col 9.2 kB, 3 ms | 2 potholes 1938, 54.3, 49.6, 66 ms | 1 recess 594, 19.6, 18.0 kB
  + instance 310 tris / 22 kB raw, 17 ms | all 2274, 63.8, 58.5, 83 ms. ParentMesh validation 17 ms (once).
  Incremental depth edit 73 ms vs clean 83 ms (14/16 tiles reused): refinement (~36 ms for the potholes) and the rest of
  the global work is not reused, so incremental gives byte stability more than speed.
  (DETAIL-1 lattice, 2 potholes, flat: 5856 tris, 160 kB; different baseline density, not a like-for-like speed-up.)
Residuals: slivers on irregular parents (min altitude 0.2 mm; 372 of 122646 tris < 2 mm; physics-engine suitability
untested); no termination/angle proof for refinement (fails closed); tiles assigned by centroid, not clipped; plumb (not
normal) displacement; collision criterion not enforced at build (narrower or steeper potholes than fuzzed could exceed
20 %, ESTIMATE); cut_disc not tested for assets other than r = 300 mm; no junction-warp or real-data parent; no LOD or
dynamics; not wired to markings/kerbs; independent review not done.
Note: the shared session scratchpad contains another agent's inspect.py at its top level; it shadows the stdlib for any
script run with that folder on sys.path (mine are in scratchpad/detail2/).
