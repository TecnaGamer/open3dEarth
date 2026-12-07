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
   in [0.051, 0.25] (fitted value; assertion INFERRED, see REV-2 below), 0.051 where observed 0.040-0.050 (raised, INFERRED), else component median
   (INFERRED). Unobserved component touching a footway: h = kerb_default 0.083 (INFERRED). Otherwise flush: rest =
   G_C. Disagreeing votes are counted (kerbs over observed-flush vertices; flush over observed-kerb vertices).
K4 kerb wall = vertical quads on every shared C|R edge where rest > carriageway, from the carriageway's draped edge to
   the rest piece's draped edge, both evaluated by the same drape functions (shared vertices exact), facing the road.
   Class "kerb", collision physical, one feature per carriageway piece (key <wegdeel>#kerb), height assertion
   INFERRED, surface INFERRED (constructed face). No lip (visual-only, optional).
   REV-2 / M3-R-04 (supersedes "OBSERVED only if every edge is an observed kerb"): the exported height is a group median
   of fitted TIN evaluations, raised to kerb_gate_min when lower, and applied to every edge of the group including edges
   with no local observed step; group-level observation therefore never makes the height assertion OBSERVED. Evidence is
   split into two kinds of attribute on each kerb feature: OBSERVED SUPPORT (kerb_observed_length_mm = length of edges
   whose two end vertices are observed kerb votes; kerb_observed_support_permille = its share of kerb_length_mm;
   kerb_group_has_observed_steps) versus ASSIGNED HEIGHT (kerb_h_p50_mm / kerb_h_max_mm; INFERRED; kerb_height_floored =
   the gate floor, not the fitted value, was exported). Report counters: features_group_observed_steps replaces
   features_height_observed. Kerbs remain opt-in (params.kerbs); thresholds/gate unchanged.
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

## M3-K. Kerbs through the exact gate: face-affine kerb band (TASK M3-K, 2026-12-04; kerbs@2)
Evidence (LOCAL-MEASURED, smoke5 errors narrowed to single triangles by build/tmp/m3k/gate_diag.py):
- 3 of the 7 errors come from deck_clamp_ref "continuous" (abutment). The kerbs config now uses "cell", the default.
- 4 errors are road|own-kerb. In each, one road triangle has 3 near-collinear chain vertices: 0.16 mm wide with a 15 mm
  z deviation, or 7 cm of z change over 11 mm along the chain.

Root invariant (DESIGN_M3T2 invariant 1, per domain):
- Every draped face lies in ONE triangle of its TIN, so z is AFFINE on the face. Then every CDT triangle of the face is
  coplanar with that TIN triangle. A sliver is then exactly as steep as the ground, never steeper.
- kerbs@1 broke the invariant: its per-vertex lowering blends (nearest-edge interpolation x taper) are not affine inside
  faces. Its per-vertex target (observed d | 51 mm | median, switching between vertices mm apart) made the chain z jagged.
- The root fix restores the invariant near kerbs. It does not patch slivers.

ONE mechanism (replaces the _Blend c_offset/r_offset fields and the per-vertex targets of kerbs@1):
- K1' Group. Shared C|R components (K3) are merged when their R-bands overlap with positive area. The R-band of a
  component is buffer(chain, B + L) minus the carriageway domain, with B = kerb_band_mm and L = kerb_blend_mm. So at
  most one group acts at any rest point.
- K2' Decision. Each group gets ONE decision, by the K3 votes: kerb with ONE height h_g, or flush (h_g = 0).
  - h_g is the median of the observed in-range steps, raised to kerb_gate_min (51 mm). It is OBSERVED when the group has
    observed kerb votes.
  - Otherwise h_g = kerb_default (INFERRED), applied to unobserved groups that touch a footway.
- K3' Surfaces.
  - The carriageway drapes on pure G_C (no correction).
  - A rest point within B of its group's chain drapes on G_C + h_g (exact branch, so a flush group is bit-identical to
    G_C).
  - Between B and B + L the rest blends linearly in distance from G_C + h_g to G_R. Beyond that it is G_R.
  - The G_C TIN edges are noded into the level-0 arrangement inside buffer(cdom, B + L), not only inside cdom. So every
    rest face within B lies in one G_C triangle and is affine.
- K4' Walls. Vertical quads on the shared edges that remain in the final pieces, after the at-grade deck drops. They run
  from z_c to z_r, so the wall height is h_g exactly: no taper, >= 51 mm or absent.
- K5' Order and bounds.
  - The decisions run at the end of build_ground, BEFORE the decks. Deck clamps and landings then see the final ground
    (kerbs@1 changed the ground after the decks and had to be lowering-only).
  - Per 2 m cell bounds: _tmax = max(_tmax, tc._tmax + h_g) and _tmin = min(_tmin, tc._tmin + h_g) on the cells that the
    group's band meets. These stay exact majorants and minorants of the blend, which is a convex combination.

Owners, readers and writers:
- kerbs.py owns the decisions and r_fn. KerbTinField.sample_r reads r_fn, and sample() follows it.
- Readers of sample(): buildings and pier bottoms, deck landings, at-grade drops, validators via the shipped mesh.
- KerbTinField.lines writes the noding band.
- scene.py: the setup hook moves from compose to build_ground (2 lines).

Failure cases:
- Two groups' bands overlap: merged (one decision, majority).
- A kerb group mixed with flush stretches: the majority decides; disagreeing votes are counted.
- Transition-zone slivers are non-affine, but they lie at least B > T from any kerb face. They can still meet a building
  wall within B + L (the same exposure kerbs@1 had; measured by the gate).
- Kerb edges within kerb_wall_clear of a building: no wall. The facade closes the step, as in kerbs@1.
- Faces dropped under at-grade decks: their edges are dropped from the walls (recomputed on the final pieces).
- Snap rounding moves vertices up to 0.7 mm across a G_C edge: a sub-mm non-affinity, the same residual as the default
  TIN.
- Determinism: sorted keys, STRtree nearest with a fixed tie order (lowest edge index).
- Fidelity cost (declared): the band is an INFERRED edit. The rest within B + L of a kerb follows the road surface plus
  one height per group. |d_obs - h_g| percentiles and the band area are reported.

Acceptance:
- Rotterdam exact gate OK with kerbs on.
- Validators not worse than out/m3t3/rotterdam on every check (default kerbs off).
- Kerb counts and heights (observed vs inferred) reported.
- Tests (compiler/tests/test_m3k.py):
  - fail-first: the kerbs@1 field is non-affine on a sliver face and the gate rejects it;
  - kerbs@2: affine on every face within B;
  - a deliberately invalid fixture (a 30 mm taper) is rejected by the gate;
  - flush vertices are bit-identical;
  - group merging.

### M3-K results (LOCAL-MEASURED, Rotterdam, 2026-12-04; details in handoffs/M3-K-final.md)
Exact gate: OK on every kerbs@2 compile (k1, k2, k3). kerbs@1: 7 errors.

Changes found necessary by measurement:
- (k1) Per-component GEOS buffers took 555 s and 15 GB (bad_alloc at a 14 GB cap). They are replaced by BandRaster, a
  conservative 0.5 m raster aligned with the field grid, which decides the groups and the bounds. BandField got a raster
  prefilter (exact).
- (k2) The rest band raised footway landings at decks. Groups within kerb_deck_clear_mm (15 m) of a level >= 1 outline
  are now flush.
- (k3) compose releases pand faces under decks to unowned ground AFTER the setup. They draped on raw G_R next to G_C, a
  2.6 m joint. C|pand edges now enter the band chain; they are not eligible for votes.

Residuals versus the default (kerbs off), so kerbs are NOT in the default configs:
- ground_under_elevated 30 -> 54 m2, centreline_profile 54 -> 65 lines (grade breaks where 2 m line samples cross kerbs;
  no crossing data);
- nonmanifold 5 -> 7 (building 1225), void 1 -> 7 mm, landing_steps 0 -> 1 (67 mm), step_edge 17.2 -> 19.8 m
  (10 kerb edges blocked by facades).
- Mostly at the NW bridge.

Group majority (and pand-edge merging) turns 29026 observed-kerb vertices flush in k3. Kerb length: 16.1 km (k1) ->
7.9 km (k3).

## KERB-2. Kerb regressions: root causes and the default decision (2026-12-07; details handoffs/KERB-2-final.md)
Experiments (LOCAL-MEASURED, Rotterdam, committed rotterdam_slice1_int3.json + kerbs=dtm, band 250 / blend 750 mm,
HEAD 7351bc1, one compile each, quiet machine): base = REG-3 release 4bdb5d50; flush = same code with every kerb group
forced flush (two-domain ground alone, no walls); kfix = kerbs + the instance fix below.
- RC1 (blocker): kerbs on the INTEGRATED config fail the exact gate (3 DOUBLE_OWNERSHIP steep: tree|kerb x2,
  streetlight|kerb on one kerb feature). instances._site excluded sites by plan point-in-triangle hits; a vertical kerb
  wall has no plan area, so a BGT lamp post 3 cm from the kerb line and two AHN trees straddled it. FIXED: ONE rule in
  _site, "near_kerb" = exact plan distance to any kerb wall segment < r + KERB_CLEAR_MM (= PROXY_GAP_MM 100 mm > T),
  relocatable like "on_carriageway" (tree and registry paths), PHYSICAL proxies only. Without kerb features the rule
  never fires: default Rotterdam products byte-identical to REG-3 (all 11 product files; manifest differs only by code
  digests). Cost in the kerb build: +4 relocated, 2 trees dropped (tree_near_kerb_no_site).
- RC2 (most of the "kerb regressions"): the flush build, which has NO kerb wall and NO kerb height, already shows
  landing_steps FAIL (67 mm), ground_under_elevated 29.6 -> 53.7 m2, centreline 54 -> 61, elevated_internal 17 -> 20,
  nonmanifold 5 -> 7, sunk buildings 4 -> 5 (and the improvements drivable_slope 142 -> 49, road_road 4 -> 1). They come
  from the two-domain ground (KerbTinField) being a SECOND global terrain model: per-domain void fill (NW bridge node:
  G_C 3.12 m, G_R 5.38 m, default 5.45 m; synthetic fixture: |G_C - G_R| = 3.0 m at void nodes), per-domain grading
  (landing point: default 6.70, G_R 6.11 m), and ground_z choosing G_C by membership in the carriageway SOURCE union
  rather than by the emitted owner (probe: 111 rest/unowned vertices inside it disagree with their drape, max 1.1 m;
  snapped carriage vertices just outside it, max 112 mm).
  Two shared-void-fill repairs (both TINs bound to one fill where neither domain is observed) were measured and
  REVERTED: sunk 5 -> 1 and bridge-end grade breaks 48 -> 37/39, but centreline 65 -> 73/76, drivable_slope 49 ->
  148/128 features, landing unchanged. Third repair round on this mechanism (M3-T3, M3-K, KERB-2) -> root-cause
  reassessment instead of more patches: kerbs should be a LOCAL edit of the one default ground (observed kerb groups
  only, inside their band), not a replacement of the ground by two global TINs. Invariant kept as an expected-failure
  test (test_kerb2.SharedVoidFill).
- RC3 (holes_below_floor 273 -> 6906): validator plan-union artefact, not holes: 6387 of 6891 below-floor rings lie
  within 1 mm of a kerb wall, median width 1.6 um (the two sides of a kerb edge differ in z, so their local-frame plan
  coordinates differ by micrometres; DEDUCED). Counted below the hole floor, never a FAIL.
- RC4 (centreline +4 beyond flush): 26 lines get new grade breaks; at every worst break a footway / verge lies within
  0.6 m (NWB lines sampled across kerb/band edges; no crossing data).
Decision recommended: kerbs stay OPT-IN (not default). Default output unchanged.
