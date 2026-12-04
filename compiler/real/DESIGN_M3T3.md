# DESIGN M3-T3: walkable-only class, kerbs, validator adjacency, TIN regressions (TASK M3-T3, 2026-12-03)

Labels DEDUCED unless marked. Builds on DESIGN_M3T2.md and decision P. compiler/ownership_exact.py, refline and
building modules not edited. Measured results: handoffs/M3-T3-final.md.

## 1. Walkable-only class (decision P)
Invariant: a surface is drivable iff its class is in validate.policy.DRIVABLE; footways are walkable, never drivable.
ONE rule (compiler/real/kerbs.surface_class, NL; scene_no WALK_ROLES, NO), switched by params.walkable_class:
BGT wegdeel functie voetpad / voetpad op trap / fietspad / voetgangersgebied / ruiterpad and NVDB Gangveg, Gagate,
Fortau, Trapp, (Gang- og) sykkelveg -> class "footway"; rijbaan*, parkeervlak, OV-baan, woonerf, inrit, NVDB car roles
stay "road". Replaces: footways emitted as "road" (drivable). Readers enumerated and updated (no verdict population
silently shrinks): validate policy WALKABLE/TRAVEL/UP_FACING (+footway, DRIVABLE unchanged), continuity joint kinds
(road_road = drivable|drivable; new "kerb" = drivable|walkable, limit walk_step_max 0.25 m, no grade-break rule),
coverage ROADLIKE, fidelity (wegdeel / NVDB road classes include footway), landing (deck classes, level-0 landing road =
road|footway: same population as before), clearance (headroom population and carriers unchanged incl. footway),
compiler/real continuity (landing roads), terrain_adaptive DRAPED_CLASSES, materials (footway paving_block, kerb
concrete), assets GROUND, viewer, scene relation lower classes. NOT updated (out of scope, residual): refline
(sites.DECK_CLASSES, scene_sites transport): do not combine walkable_class with refline_decks until refline knows it.
Connectivity: footways leave the drivable graph by design (component counts change; reported).

## 2. Kerbs (Rotterdam, params.kerbs = "dtm", TIN ground)
Evidence (LOCAL-MEASURED, M3-T2): AHN4 sidewalk above carriageway along 13.2 km of voetpad|rijbaan edges, p50 0.083 m.
The single TIN with the M2 grading (box mean over ALL wegdeel) smears it (fail-first test). Root invariants:
K1 one ground per domain: carriageway domain C = union of level-0 drivable wegdeel source polygons; rest R. Each
   domain's nodes are graded over their OWN observed nodes (masked box mean, same metric window), voided outside the
   domain and pull-push extended (INFERRED, never bound). G_C, G_R = greedy TINs (eps at own observed nodes).
K2 mesh == TIN per domain: G_C edges inside the closed domain, G_R edges outside its interior are noded into the
   level-0 arrangement (KerbTinField.lines). Carriageway pieces drape on G_C, every other draped piece on G_R.
K3 one decision per CONNECTED shared C|R boundary component (all-kerb or all-flush), applied to every vertex of it
   and used by BOTH sides and by the kerb wall. Reason (LOCAL-MEASURED, first Rotterdam compile with per-vertex
   decisions: exact gate ERROR, 413 terrain/road DOUBLE_OWNERSHIP, flat, min |dz| 0-48 mm): two flat surfaces sharing
   an edge at 0 < |dz| <= T (50 mm) overlap by micrometres in the gate's projection (the vertical at the vertex is not
   the frame's up axis) and are one surface; so a kerb must be >= kerb_gate_min = T + 1 mm and must not taper along a
   shared edge (representation limit of the gate, as EDGE-1's 51 mm pier gap). Votes per component: observed kerb
   (both domains observed within kerb_obs_reach 1 m, d = G_R - G_C in [kerb_min 0.04, kerb_max 0.25] m, kerb-eligible
   rest pieces: footway, verge, terrain) vs observed flush (|d| < 0.04). Kerb if kerb votes win: h = d where observed
   in [0.051, 0.25] (OBSERVED height), 0.051 where observed 0.040-0.050 (raised, INFERRED), else component median
   (INFERRED). Unobserved component touching a footway: h = kerb_default 0.083 (INFERRED). Otherwise flush: rest =
   G_C. Disagreeing votes are counted (kerbs over observed-flush vertices; flush over observed-kerb vertices).
K4 kerb wall = vertical quads on every shared C|R edge where rest > carriageway, from the carriageway's draped edge to
   the rest piece's draped edge, both evaluated by the same drape functions (shared vertices exact), facing the road.
   Class "kerb", collision physical, one feature per carriageway piece (key <wegdeel>#kerb), height assertion
   OBSERVED only if every edge is an observed kerb, surface INFERRED (constructed face). No lip (visual-only, optional).
Dropped kerbs / crossings: Rotterdam BGT carries no crossing objects (plus_functie only verkeersdrempel,
LOCAL-MEASURED) -> no explicit ramps; observed flush stretches are flush by K3. Bergen: footway class only; no kerbs
(NVDB road footprints are inferred centreline buffers; Gangfelt would give crossings: not implemented).
Clearance bounds: per 2 m cell max of G_C extrema (cells meeting C) and G_R extrema (cells meeting R): exact per surface.
Failure cases: voids (inferred kerbs only at footways; elsewhere flush), out-of-range steps (> 0.25 m: welded, counted:
a step that is not a kerb), triple points (decision per vertex, shared by all rest pieces), structures over a
carriageway source (draped on G_R without G_R edges: chord error, residual), determinism (sorted keys, exact lattice).

## 3. Validator adjacency (task 2): validator error, fixed
Root cause (LOCAL-MEASURED): continuity paired a boundary sample with every other boundary within joint_eps 0.02 m;
across a coincident sliver of a third feature the far boundary (13-20 mm away) was paired and dz = slope x offset read as
a step. continuity@2: a partner more than joint_occlusion_m (1 mm = partition snap) beyond the nearest SAME-LEVEL
partner is occluded (one level is a planar partition; other levels never occlude). wall_closure@3: an edge sample is
joined if a coincident (<= edge_adjacent_m 1 mm) opposite-side boundary edge of another up-facing surface is within
step_max_m (the 5 cm probe overshot neighbours narrower than 5 cm). Both judged by mutation tests (test_m3t3.py).

## 4. TIN regressions (task 3)
a) tunnel_mouth (Bergen) and most step_edge / void growth: validator probe artefact (above): TIN crossings split
   boundary edges, each short edge's midpoint is sampled, more samples fall within 5 cm of sliver apexes.
b) Rotterdam elevated_edge 666 -> 1417 m: 776 m is ONE feature (0499 steiger, open_surface) reclassified
   invalid_open_declaration because 2 near-vertical sliver triangles appeared (0.8 m rise over 1.3 cm). Mechanism: the
   deck clamp reference was a per-2 m-cell constant (max over touched cells); the TIN's exact closed-cell extrema
   (no shared node ring as in M3-T) make neighbour bounds jump more, a vertex 1.3 cm inside a cell reads a different
   bound than the cell-edge vertex. Fix (TIN mode): continuous reference = bilinear interpolation of corner maxima
   (corner = max of the 4 cells): >= the cell bound everywhere in the cell (rigour unchanged), continuous across cells.
c) Non-manifold building 1222 (4 edges): building module (out of scope); reported only.

## 5. Breaklines (task 4)
Not implemented: ridge/valley polylines would need constrained edges inside the greedy TIN (no point+segment CDT in
GEOS; installs gated). The greedy insertion already places vertices along every DTM break that violates eps (M3-T2
wireframes); shorelines are water-polygon edges in the arrangement (constrained). Kerb lines are now explicit (K4).

## 6. Status after the gate iterations (LOCAL-MEASURED, Rotterdam, 2026-12-04)
| compile | exact gate |
|---|---|
| kerbs per vertex (smoke2) | ERROR 413, terrain/road flat 0-48 mm (sub-T steps, tapers) |
| per-component, >= 51 mm, rest-side vertex overrides (smoke3) | ERROR 7 steep (footway slivers by kerb faces / abutments; kerb face < 50 mm from building walls) |
| + lowering-only blend fields, only corrected edges indexed (smoke4) | ERROR 18 (bug: a vertex read a neighbour's correction) |
| + all shared edges indexed, building clearance on whole edge (smoke5) | ERROR 7 steep: 4 road|own-kerb, 2 abutment|footway, 1 bridge|abutment |
| kerbs off, continuous clamp (build) | ERROR 1 steep abutment|footway |
| kerbs off, cell clamp (= default *_slice1_tin.json) | OK |
Kerb residual mechanism (in-process diagnostic, build/tmp/m3t3/steep_diag.py): the per-face CDT leaves near-collinear
sliver triangles along boundary chains. Their normals are near-horizontal as soon as z along the chain is not linear
(TIN kinks at crossing vertices, or per-vertex kerb corrections), so the gate classes them steep. A vertical kerb face
on the same line, facing the same way within T, is DOUBLE_OWNERSHIP. Root fix candidates (not done): (a) triangulate
draped faces without boundary-only triangles (Steiner point / fan from an interior vertex) so no triangle has 3 chain
vertices; (b) emit the kerb face as part of the carriageway owner (one owner, no pair test); (c) gate policy for a
declared kerb (vertical face sharing its bottom edge with a flat owner). Decision needed: (b) or (c) changes ownership
semantics (coordinator); (a) is construction-only.
Continuous deck clamp: removes the 0499 slivers but raises abutment walls into coincidence with a steep footway
triangle (same sliver class). Default deck_clamp_ref = "cell"; "continuous" kept as a switch.
Default region pair compiler/real/regions/{rotterdam,bergen}_slice1_tin.json: TIN eps 100, walkable_class, kerbs off,
cell clamp. Experimental: rotterdam_slice1_tin_kerbs.json (kerbs dtm, continuous clamp): fails the exact gate (above).

## 7. Validator fixes folded from M3-V2
continuity@3: centreline_profile selects lines by class (LINE_CLASSES), not "zero triangles" (benches / signs are
VISUAL-ONLY line features). wall_closure@4 / coverage@4: INSTANCE_CLASSES (tree, pole, streetlight, sign, bench)
are obstacles like prisms (caps are not floors; not ground surfaces). Mutation tests in test_m3t3.py. Real residual
(M3-V2): one Bergen OSM tree proxy at a tunnel mouth leaves 0.09 m unclosed (reported, not a validator issue).
