# DESIGN M3-B2: building parts, roof steps, part lineage (root-cause round, TASK M3-B2, 2026-12-03)

Labels: LOCAL-MEASURED (LM), DEDUCED (D). ownership_exact.py and compiler/validate/ are not edited.

## Root cause (second repair round on the same gate interplay -> reassessed, not patched)
Three validator facts fix the design space (D, from the code):
1. The exact gate's owner is the FEATURE id; between owners a shared-xy step is legal only as a stacked piece with
   |dz| > T and one sign per owner pair. A step that fades to 0 along a shared edge is always a conflict.
2. validate.geometry `self_overlap_2p5d` and `prism_open_above_base` are PER FEATURE. Up-facing triangles are
   projected along the frame's up axis, which differs from the local plumb line by up to ~3.5e-4 rad (M3-B LM). A
   plumb (vertical) step of rise dz and length L inside ONE feature leans by ~tilt x dz and overlaps the lower roof by
   ~tilt x dz x L (1 m x 3 mm already exceeds the 1e-6 m2 floor) on half of all step orientations.
3. A closed prism per feature is required (open edges above the base FAIL).
Consequences: (a) inside one feature no vertical step of any length may exist; (b) between features no fading step;
(c) parts as SEPARATE FEATURES need a closed shell each, i.e. both parts carry the interface wall below the lower
roof: coincident opposite-facing walls inside one source volume (R2-05), or an open shell (FAIL). So "one owner per
part" cannot satisfy fact 3 and the no-coincident-wall rule at the same time. M3-B's demotions came from its
mechanism leaving vertical steps inside a feature (two height clusters at a vertex at band ends), i.e. fact 2.

## ONE mechanism (replaces M3-B's per-vertex height clusters + raw-plane bands + step demotion)
**One height per (building, vertex)** in the delivered roof ("continuous"): every vertex of a building carries one
value (the max of its faces there, then the monotone ground / owner-pair rules of M3-B unchanged). A vertical step
inside a feature is therefore impossible by construction; every step is ONE steep ramp surface on shared nodes,
owned by the pand (no wall pair, nothing coincident). Ramp width only affects accuracy, never validity:
- probe passes (M3-B clusters, after the construction rules) find step edges, step vertices and raises > T; their
  band curves are noded in raw, crossing existing edges transversally (offset line of the step chain into the lower
  face, width max(0.20 m, 0.09 x rise), with end caps; a strip along every party ring edge raised > T by the pair /
  ground rules; a disk of the same width at every step vertex and raised interior vertex); band vertices take the
  max non-band value there (top on the step line, the lower face on the band boundary).
- slope rule (raise-only, inside the same monotone fixed point as the ground / owner-pair rules, so convergence is
  kept): on the plan CDT of every roof face (computed before heights), z_j - z_k <= 12 x altitude_k for every
  triangle vertex k. It puts band-interior vertices on the ramp and flattens CDT slivers; evidence planes
  (|n_z| >= 0.17, gradient <= 5.8) never trigger it. (An inverse-distance band interpolation was tried first and
  dropped: steep slivers next to the band's low boundary, LM on the synthetic fixtures.)
- slope rule, exact form (the edge-only and max-rise forms were tried and dropped: plan slivers, LM it7/it8): for
  each vertex k with plan altitude alt_k to the opposite edge and foot height z_foot (interpolated on that edge),
  |z_k - z_foot| <= 12 x alt_k; a low vertex is raised, else both ends of the opposite edge are raised. Slivers
  become flat. KNOWN DEFECT (LM): through CDT slivers and obtuse band triangles the rule chains raises far beyond
  a physical ramp (rot n5: a 57 m tower raised its low wing by up to 60 m; roof RMSE 12 -> 35 m). Capping the rule
  at the Euclidean envelope max_u(z_u - 12 |uv|) left slivers steep (n9: 66 demotions), so the envelope is a
  fail-closed guard instead: a detailed building with > max(50 m2, 10 % of its footprint) of roof raised > 2 m above
  the envelope is demoted ("slope rule flooded", 14 buildings, n11). Root fix, not built: a sliver-free ramp
  triangulation (Steiner points across each band) or ramp heights as a distance field from the step line.
- fail-closed per building (demoted to its flat LoD1 top, block re-meshed): a roof triangle (rise > T) with
  alt_k < TILT_MAX (1e-3 rad, 3x the measured tilt) x |z_k - z_foot| (could cross its edge in the shipped quanta);
  steep contact with another owner is judged by `steep_conflicts` below. With the slope rule satisfied
  this is a guard only (0 trips on Rotterdam, LM it9).
- owner-pair rule, steep clause (LM, rot n1: 4 gate DOUBLE_OWNERSHIP steep pairs): the gate judges S-class (>60 deg)
  triangles along a HORIZONTAL axis, so a vertical stack of dz separates two steep roofs by only dz / gradient. Where
  a roof triangle at the pair's shared vertices has plan gradient > 1.5, stacking is kept only if every shared vertex
  differs by > (T + 10 mm) x that gradient; otherwise the pair is equalized (sticky). A float re-implementation of the
  gate's steep rule (`steep_conflicts`, 10 mm margin) runs on every block result and demotes a building fail-closed.
- needle removal (LM, rot n2/n3: 20-21 down-facing band needle triangles flipped by quantization). Band curves
  snap to arrangement vertices within 5 mm. Then curve-made vertices merge within 2 mm (`_merge_close`). Ring and
  base vertices never move, and a crossing on a ring only slides along its own ring segment. A band roof triangle
  still thinner than 20 um in plan (band or not, detailed buildings) demotes its building (fail closed).
- per block ladder: continuous -> M3-B rung (raw-plane bands + demotion) -> LoD1 path (reported).

## Parts and lineage (R2-05)
The pand (BGT key) stays the ONE authoritative feature. Parts = the 3D BAG evidence faces (stable external ids
`<BuildingPart id>:<face index>`) that own each roof region: `roof_part_ids` + `roof_part_areas_dm2`. Every
replacement is named in `part_lineage` (ramp band, uncovered extension, construction edit, or demotion to the flat
LoD1 top with its reason) and the band area in `roof_band_mm2`; steps add provenance step `roof-step-band@1`
(INFERS). Identity does not depend on part order or count (feature key = pand key; part ids are external).
Bergen: no OSM `building:part` exists in the local Overpass extract (LM: 0 elements) -> unchanged (M3-B rung).

## Semantics (property level)
`roof_content_class`, `wall_content_class` = PHYSICAL (shell, collision); facade grid = VISUAL-ONLY
(`facade_channel` MATERIAL-LEVEL, no geometry). `roof_shape_prov`, `height_prov`, `material_prov` in
{observed, inferred, procedural, unknown}: observed = evidence faces without edit/band/extension; inferred = edited,
banded, template from a tag, or demoted flat top; unknown = flat default without evidence; material unknown in NL.

## Failure cases covered
Band end at the ring / at a fading vertex / at a lower-face switch (disk caps); curves crossing other bands
(band-interior blend); party edge raised to a taller neighbour (raise disk); thin CDT slivers (tilt test, demote);
float noding mismatch (block ladder); non-convergence (cap 50 rounds -> ladder); demoted flat neighbour.

## Acceptance
>= 90 % of Rotterdam candidate buildings with LoD2.2 roofs (per-building reasons for the rest); exact gate OK on
the shipped integers; geometry / ground / coverage / fidelity not worse than M3-B (rot_f1, ber_f2); Bergen
unchanged; roof error vs AHN4 class 6 (not independent of 3D BAG), triangles, size, compile cost reported.

## M3-B3: ramp heights without chaining, sliver-free ramp triangulation (TASK M3-B3, 2026-12-04)
Labels as above. Root cause of the M3-B2 KNOWN DEFECT (D, from the code + LM plan views): the slope rule took
EVERY plan-CDT triangle edge as a ramp source, including unconstrained CDT diagonals and sliver edges, and its
"high vertex vs low edge" branch raised both ends of the opposite edge. A raise therefore justified further raises
through any connectivity, not through geometry: floods of 2-60 m over whole faces (n5), spiky fins in the shipped
n6 (LM offline, tools/eval/m3b3_spike.py: 212 of 310 LoD2.2 roofs deviate > 1 m from the evidence ramp target on
>= 2 m2). The flood guard (demotion) treated the symptom.

ONE mechanism (replaces the per-triangle slope rule, the envelope cap and the flood guard):
- Ramp field (`_RampField`): per building, the smallest SLOPE_MAX-Lipschitz (plan, Euclidean) function above
  (a) the evidence: the vertex evidence values plus the segment cones of every UPPER step edge (an edge whose twin
  face of the same building has a lower raw plane value by > T), carrying raw plane values (a band face's vertex
  values are constructions, never sources; LM tee fixture: +0.2 m otherwise); other face edges cannot raise anything
  (planes <= 5.8-Lipschitz < 12); (b) point cones of vertices raised by the ground / owner-pair rules; (c) the
  current linear heights of locked ring / party edges with a raised endpoint (LM, test_m3b crossing party:
  without them low interior points sat 5 cm from a tilted party edge -> near-vertical slivers -> steep_conflicts).
  Evaluated at vertices inside the same raise-only fixed point as the ground / pair rules (rounding to nearest mm).
  Invariant: every raise is justified by a real source (step edge, rule raise, locked edge) within raise / 12 in
  plan; CDT diagonals are never sources, so raises cannot chain across a roof. Floods cannot occur; the flood guard
  and its demotions are removed.
- Bands of the continuous pass: width rise / 12 x 1.001 (BLEND_SLOPE_NL = the cone foot, so a straight band ramp is
  linear and exact); disk octagons circumscribe the cone foot (radius w / cos(pi/8)). The M3-B rung (Bergen) keeps
  BLEND_SLOPE 0.09: Bergen geometry unchanged.
- Triangulation after heights (`_refine_roofs`, `_FaceTin`): per face, its plan CDT is refined by Bowyer-Watson
  Steiner points where |linear surface at the centroid - field| > max(250 mm, 0.02 x triangle rise) or the
  gradient exceeds 1.5 x 12: circumcentre if inside the face and clear of every face edge's diametral circle; an
  encroached INTERIOR edge of the same building is split at its midpoint in both faces (Ruppert); else the
  centroid. Ring / party edges are locked (shared with walls, neighbours, the gate). Points keep >= 5 cm from face
  edges and vertices and every new triangle a plan altitude >= 1.25 cm from the new point (no needles). Heights of
  Steiner points = the field there (one height per (building, vertex) holds; arrangement vertices never change).
- Near-vertical slivers (second repair round, LM n1): 95 roof triangles in 41 roofs were steeper than 89 deg, the
  validators' vertical class, so ground / void probes found a plan gap next to them (void_edges 0.012 -> 0.889 m,
  ground holes 493 -> 566). They are arrangement slivers (alt mm-cm) the refinement cannot reach and that a
  Lipschitz field cannot flatten (linear interpolation along their long edge). ONE rule for them: `_sliver_relax`,
  the M3-B2 raise rule restricted to base-CDT triangles thinner than 5 cm and capped at gradient 40 (88.6 deg,
  instead of 12 on every triangle), inside the same fixed point; Steiner insertions / splits that would create a
  triangle steeper than 40 are refused; a delivered detailed roof triangle within 1.05 deg of vertical demotes its
  building (fail closed, reason "near-vertical roof triangle").
- Tilt and needle checks and steep_conflicts stay fail closed. Observed vs inferred unchanged (bands / edits ->
  roof_shape_prov = inferred; detail_version buildings-detail@3 for Rotterdam, Bergen stays @2).
Failure cases: concave footprints (Euclidean cones may cross a courtyard narrower than reach = rise / 12: accepted,
bounded by the reach); a raised ring vertex next to a long locked ring edge (unsplittable: tilt check fails
closed, demotion reported); needle FACES of the arrangement (no interior room: needle check, demotion); clamp of a
3D BAG plane (clamped planes stay <= 5.8-Lipschitz); non-convergence (cap -> ladder, unchanged); determinism
(sorted keys, no set iteration in emitted order).
