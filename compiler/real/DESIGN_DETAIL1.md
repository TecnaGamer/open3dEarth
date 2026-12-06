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
