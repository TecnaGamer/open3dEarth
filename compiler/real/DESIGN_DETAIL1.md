# DESIGN DETAIL-1: surface-attached detail on authoritative geometry (2026-12-06, Claude Sonnet 5.5)

Labels DEDUCED unless marked. Code: compiler/real/detail/ (opt-in, not wired into any pipeline). Tests:
compiler/tests/test_detail1.py (24, all OK). Measurements: handoffs/DETAIL-1-final.md. compiler/ownership_exact.py was
only called, never edited. Synthetic flat road patch; no real data, so nothing here is evidence about real roads.

## Root invariants
1. The parent feature surface is the ONLY owner of its area. Detail never claims area (a coplanar disc/decal feature is
   DOUBLE_OWNERSHIP in the exact gate; measured by an invalid fixture). Detail is expressed as (a) a displacement spec on
   the parent, (b) a triangle label (sub-feature id) on the parent's own mesh, or (c) an instance that claims nothing.
2. A detail's identity is f(parent id, kind, local KEY). The key is authored/quantised (1 m cell + slot), never the exact
   parameters or the geometry. Parameter edits inside the cell keep the id; moving to another cell is a new object.
3. Every property of a detail carries an evidence class (OBSERVED | DERIVED | INFERRED | PROCEDURAL | UNKNOWN) at the
   record AND its sub-features. OBSERVED requires a source {dataset, version, resolution_mm} with resolution <= the
   feature size (depth); otherwise the build refuses (never claim detail the source cannot resolve).
4. One SPEC (`Pothole.disp`, pure integer arithmetic, no libm, 16.16 fixed point) defines the height and the footprint
   region everywhere. Visual and collision meshes are two samplings of that spec; collision is checked against the spec,
   not against the visual mesh.
5. Stable procedural variation = pure function of the detail id (8 radius knots from sha256(id|"shape"), +-10 %). It never
   depends on tile, build order, thread, float libm or hash seed.
6. Tile bytes depend only on the details whose influence bbox (+ one transition cell) touches the tile.

## ONE mechanism (nested sub-features / surface-attached detail / material layers / variation)
`Scene(parent surface lattice, details[])`. A detail record = {detail_id, kind (open string), parent_id, key, params (ints),
evidence per property, basis, source, sub_features[{id = detail_id/<name>}], materials{sub -> material}}. The builder
resolves, per triangle of the parent mesh, a LABEL = id of the sub-feature whose spec region contains the triangle centroid
(None = parent). Material layers are bindings label -> material (base layer "asphalt", detail layers override, last wins);
material boundaries are the mesh edges between triangles of different resolved material, with stable ids
`<detail_id>/edge/<k>` (k = exact pseudo-angle order around the centre). Reusable assets are the same record shape with
asset_id + asset digest + parent binding (feature id, authored s,t) and a transform DERIVED from the delivered surface
(z sampled by vertical ray on the built mesh; yaw authored). There is no universal ontology: `kind` is an open string; a new
kind adds a `disp` (or nothing, for placements) and a material map.
Replaces/extends: MARK-1/INT-3 "derived product with provenance" pattern is reused (evidence classes, canonical integer
JSON, ids without tile/order); this adds the missing localized change of authoritative geometry (markings are VISUAL_ONLY
and never change geometry) and a sub-feature label channel on the parent mesh. Nothing existing is edited.

## Mesh construction (conformity)
Parent lattice 250 mm cells, 4 m tiles, flat integer z (an integer-exact tilted plane would need integer gradients;
real roads need a height-field sampler: untested here). Cells touching a detail's bbox are refined 4x4 (62.5 mm); coarse
cells next to refined ones are fan-triangulated from the cell centre over all boundary points, so the mesh has no
T-junctions (test: every directed edge occurs once, every undirected edge twice except the perimeter).

## Failure cases handled (each has an invalid-fixture test)
Missing/unknown evidence class; OBSERVED without source; OBSERVED below source resolution; duplicate id (same parent/kind/
key); foreign parent; param range; detail outside parent margin; pothole-vs-pothole and asset-on-pothole conflict (build
refuses); unknown asset; asset digest mismatch; floating/buried instance; coplanar "overlay feature" (gate DOUBLE_OWNERSHIP);
cracked mesh; collision without the depression; collision too coarse; order of input (sorted by id); hash seed / process.
Not handled (residual): details spanning more than the lattice margin or crossing parent features; non-flat parents;
rebase when the parent geometry itself changes (a parent digest should be part of every tile key: NOT implemented);
material boundary is lattice-approximate (jagged within one fine cell of the spec contour); dynamic properties; LOD.

---------------------------------------------------------------------------------------------------------------------
# DETAIL-2: delivered-parent surfaces, parent-keyed tiles, recessed cover (2026-12-07, Claude Sonnet 5.5)

Labels DEDUCED unless marked. New code: compiler/real/detail/parent.py. Still opt-in and not wired into any pipeline;
synthetic parents only. Basis: DESIGN_TERR3 8.1 (INV-C10) and the R-TERR3b notes (re-triangulating from samples changes
the delivered surface; sheet and tie rules must be stated). Measurements: handoffs/DETAIL-2-final.md.

## Invariants (added)
7. The parent's DELIVERED triangles are the baseline surface. A detail mesh is a REFINEMENT of them (bisection of
   their own edges), never a re-sampling on another triangulation. Outside every influence region the delivered surface
   equals the parent within vertex rounding (about 1 q = 7.6 um).
8. One sheet, one tie rule. The parent must be one conforming single-valued sheet in plan: every triangle CCW with
   positive plan area, no plan overlap, no T-junction, no two vertices at one (x, y). Anything else is refused (never a
   "topmost wins" choice). Exact-duplicate vertices (tile cuts) are welded. P(x, y) = plane of the lowest canonical
   triangle containing (x, y) (closed), exact rational, rounded once (floor(v + 1/2)). On a shared edge all incident
   planes agree, so the rule only fixes which one is named. Canonical order depends on coordinates only.
9. A tile is a pure function of its TileInput: (builder code digest, kind, tile, parent id, digest of the parent
   triangles the tile descends from, the tile's refined base triangles, records of the potholes whose bbox touches them).
   key = sha256(TileInput). Incremental build = reuse bytes on equal key, so incremental == clean by construction; it is
   also tested. The whole-parent revision goes into detail records (rebase trace), not into tile keys.
10. Every plan area has exactly one owner. A recess is a PARTITION: the parent mesh is cut along the cover outline and
   loses that area; the cover instance owns the lowered floor and the vertical wall ring. (A lowered cover under an uncut
   parent is closer than T = 50 mm and is DOUBLE_OWNERSHIP in the exact gate.)

## Mechanism (ONE; what it replaces)
`ParentScene(parent_id, ParentMesh, potholes, placements)`: weld/validate/canonicalise -> longest-edge bisection of the
triangles touching an influence bbox until plan edge <= 88 mm (62.5 mm legs) -> optional recess cut -> tile by triangle
centroid -> z = base z (parent plane) + pothole displacement (plumb, not surface-normal) -> labels as DETAIL-1.
This replaces the DETAIL-1 flat lattice `build.Scene` for any parent with shape. The lattice builder stays only as the
DETAIL-1 reference fixture; it gets no new features and refuses the recessed asset.
Boundary rule (revised during implementation): parent boundary edges are NEVER split, so the perimeter and every
neighbouring interface are unchanged. They are left out of the longest-edge ordering, and propagation never walks into a
triangle that holds one (only the shared edge is split there). The first rule (split a boundary edge only at an exact
integer midpoint, else BOUNDARY_SPLIT) refused 72 of 200 irregular-parent scenes [LOCAL-MEASURED]. Excluding the edges but
still propagating walked an apex onto the boundary (REFINE_DEGENERATE, two-triangle fixture). No termination or angle
proof for the final rule: it fails closed (REFINE_DEGENERATE / REFINE_STUCK).
Any detail within 125 mm of a recess circle is refused (ring vertices must be undisplaced).
Recess: vertices are inside / on (within 1 mm) / outside the circle; in-out edges get one crossing point computed from
the canonically ordered edge (shared by both neighbours, on the parent edge); the outline is that chord polyline, which
must be one closed loop or the build refuses. New asset `o3e.asset.manhole_cover_600_recessed@1` (PHYSICAL,
OWN_SURFACE) with Placement.recess_mm > 0; position and depth keep their declared evidence (PROCEDURAL in fixtures).

## Alternatives rejected
Lattice re-sampling with a height-field sampler (changes the surface where diagonals differ: R-TERR3b); one fixed
whole-parent digest in every tile key (sound but every parent edit dirties every tile); snapping parent vertices onto
the circle (moves crown/breakline vertices off the parent); a coplanar or slightly lowered cover claim (gate error).

## Failure cases
Multi-sheet / inverted / vertical / T-junction / stepped parent; detail anchor outside parent (ORPHANED) or too close to
its edge; unrefinable parent; detail crowding a recess; broken recess outline; recess without recess_mm or recess_mm on a flat asset; stale
reuse (parent edit not in the key: invalid-key fixture); diagonal flip with unchanged vertices; input order and hash seed.
Residuals: tiles are assigned by centroid, not clipped; plumb displacement; refinement is recomputed globally on every
incremental build (only tile emission is reused); slivers down to 0.2 mm altitude on irregular parents; no junction-warp or real-data parent tested; cover outline is a chord polyline; no LOD.

## Acceptance (set before measuring)
Collision error <= 20 % of depth on flat, sloped, crowned and twisted parents; outside influence |z - P| <= 2 q; mesh
(parent + cover + wall) closed except the parent perimeter; exact gate OK; incremental bytes == clean bytes for every
edit class; DETAIL-1 tests unchanged and green.
