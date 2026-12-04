# DESIGN M3-T: error-bounded adaptive terrain (TASK M3-T, 2026-12-03)

Labels DEDUCED unless marked. compiler/ownership_exact.py and compiler/validate/ are not edited.

## Assessment of the delivered terrain (LOCAL-MEASURED, M2-c builds, tools/terrain_eval/m3t_measure.py)
Ground Z = terrain.Field: nodes every 2 m (drape_cell), node = MEAN of the 0.5 m (AHN) / 1 m (Bergen) DTM cells in
a 2 m window, then bilinear sampling. The 2 m grid lines are noded into the level-0 arrangement, so a full cell is two
planar triangles: the mesh is a uniform 2 m TIN of a box-filtered DTM. Measured vs the raw DTM read separately
(every valid pixel centre under exactly one draped triangle): Bergen terrain RMSE 0.153 m, p99 0.64 m, max 4.0 m;
Rotterdam terrain RMSE 0.068 m, p99 0.27 m. Edge length p50 2.0 m (Bergen) vs 1 m source; 4x/16x fewer nodes than
source. Dihedral angle across interior edges: Bergen terrain p95 19.5 deg, 25 % of edges > 5 deg (Rotterdam 5.5 deg,
6 %). visual.glb has NO normals, so glTF viewers flat-shade every triangle. Both effects are real: the facets are
geometric (2 m planar pieces of a smoothed field, kinks up to 35 deg) AND amplified by flat shading.

## Root invariant
Every emitted draped level-0 vertex lies on ONE ground field built at source resolution, and inside every field cell
the delivered piecewise-linear surface differs from that field by at most `terrain_max_error_mm` (eps), whatever
feature boundaries cut the cell. Feature boundaries (roads, water, buildings, deck outlines, bores) remain explicit
constrained edges of the one arrangement (conformity, ownership and the exact gate unchanged). Clearance bounds stay
rigorous: per 2 m cell, the bound is the max/min over every field node in the closed cell.

## ONE mechanism (replaces the 2 m box-mean field + uniform 2 m tessellation when `terrain_mode = "adaptive"`)
1. terrain_adaptive.build_adaptive_field: one node per DTM pixel AT the pixel centre, value = the raw observation
   (a first corner-registered 2x2-mean variant was measured and dropped: alone it misses the raw DTM by p99 0.30 m in
   Bergen), pull-push void fill (INFERRED), road grading as before on the node lattice with the same metric window,
   graded mask from the raw level-0 road source footprint so the field is final BEFORE the level-0 partition. Linear
   extrapolation over the outer half pixel (virtual nodes). Field API kept: z/inferred/graded = 2 m corner view,
   sample() bilinear on the nodes, upper/lower/cell_max = max/min over every node whose patch touches the closed cell.
2. terrain_adaptive.refine_cells: a 2 m cell (then a 1 m half cell, Rotterdam) is split on its grid midlines while the
   max residual of the least-squares plane over the nodes touching the closed cell exceeds eps/2; a failing cell of
   <= 2 nodes per axis receives lines through its node rows/columns, so the raw observations become mesh vertices.
   Proof of the bound for unsplit cells: field minus plane is the bilinear interpolant of node residuals
   (|.| <= delta), and any triangulation with vertices on the field reproduces the plane: |mesh - field| <= 2 delta
   <= eps. Node-resolution cells interpolate the raw nodes. Water-covered cells are not refined. Collinear segments
   merged.
3. The lines join the level-0 arrangement as extra_lines (no ownership), so GEOS snap-rounding nodes them with every
   boundary: no T-junction, shared vertex sequences, owners unchanged.
4. Visual normals (products_real + normals.py, visual only): features flagged `shading = crease` (draped level-0
   in adaptive mode) get NORMAL = area-weighted average over incident triangles of ALL flagged features within
   `crease` deg (shared ECEF quanta weld); edges sharper than the crease keep split normals. Collision unchanged.
Declared exception: 2 m cells within `terrain_deck_margin_mm` (4 m) of an elevated outline keep the M2 tessellation
(landings and at-grade deck cells are built from level-0 nodes there; the first Rotterdam build without it failed
the exact gate: steep DOUBLE_OWNERSHIP of a graded pavement and a deck_fit_blend road, LOCAL-MEASURED). Reported
as cells_excluded_near_decks; the bound does not hold there (same as M2).
Not done: no subdivision/smoothing of geometry; no coarsening above 2 m (needs the cell-indexed clearance bounds
generalised; see LOD note); no explicit DTM-derived ridge/valley polylines (the bound is met at source resolution).

## Alternatives (licence; availability in envs/py)
GEOS CDT via shapely (LGPL, present): chosen, it is the arrangement's own triangulator. `triangle` (Shewchuk
core non-free for commercial use): rejected. CGAL (GPL/LGPL, TOOLS-1 DEFER): no need. pydelatin/terra greedy
insertion (MIT/ISC) and martini/RTIN (ISC; BNE algorithmic reference): heightfield-only, no constrained edges,
RTIN needs 2^k+1 tiles; usable as a triangle-count baseline only. mapbox-earcut (ISC): polygon fill, no error control.
None installed (not needed).

## Failure cases
DTM void (inferred nodes, kind INFERRED as before); DTM extent offset from bbox (ValueError as before); fine cell
not dividing the 2 m cell (ValueError); line explosion on noisy DTM (bounded: at most fine-cell density, measured);
road grading steps at road edges (fine lattice: real kerb-like breaks, measured); walls segmented at 2 m against a
finer ground edge (wall_closure validator measured); deterministic: lines sorted, merge order fixed.

## Acceptance
Fail-first unit tests: refinement detects deliberately non-planar fixtures, leaves planar fixtures unrefined; error
bound holds on a meshed synthetic cell cut by a feature; ownership gate on a conformed partition; double run
byte-identical lines. Delivered: compile status OK (exact gate) both regions, byte-identical double compile,
error vs raw DTM (terrain p99) lower than M2-c, validator verdict categories not worse, triangle/size/time reported.

## LOD note (planetary, later)
Quadtree cells are aligned to a global power-of-two lattice, so a coarser LOD = dropping the deepest refinement
levels; a tile edge carries the union of both sides' splits (noded line set), so tile edges stay consistent. LOD
may only remove refinement lines, never feature boundaries (identity, ownership, collision-required edges unchanged).
Collision keeps the finest level.
