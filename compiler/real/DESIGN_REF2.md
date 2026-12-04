# DESIGN REF-2: reference-line decks + approaches as ONE owner per group, integrated into a full release (2026-12-03)

Follows compiler/real/DESIGN_REF1.md (ADOPT-PARTIAL) and reviews/M2-review.md (R2-01/02/05). Labels: DEDUCED unless
marked. compiler/ownership_exact.py and compiler/validate/ are not edited; they are the only acceptance authority.

## Root invariant
For a configured deck/approach group there is ONE surface function z(s, t) = a(s) + b(s) t + c(s) t^2 on ONE
reference line, ONE station set and ONE lateral fraction set. Every emitted surface of the group (deck top, approach
top, slab underside, fascias, abutment wall) and every level-0 vertex that touches the group's at-grade outline is
derived from those nodes. Therefore:
1. deck/approach landing step = 0 at every node by construction (bit-identical rows), not by tolerance;
2. approach/level-0 step = 0 on the conformed outline (level-0 boundary vertices take the piecewise-linear height of
   the refline edge they lie on: road-first conformance);
3. no plan point is owned twice at level 0: level-0 surfaces are cut by the at-grade (contact) region C of the group;
4. nothing is removed without a declared owner: every removed level-0 area is inside C (owned by the refline top),
   every removed elevated feature is a member of the group (replaced by the refline deck), and the difference between
   the group's old elevated footprint and the refline deck footprint is reported per group (area, both signs).

## ONE mechanism and what it replaces (for configured groups only; other decks stay M2-c)
compiler/real/scene_refline.py wraps the profile's scene builder (scene.SceneBuilder / scene_no.NorwaySceneBuilder)
and post-processes its output in the source CRS (RD+NAP / UTM33+NN2000) with compiler/real/refline/integrate.py:
- Remove: the group's elevated features (M2-a/b/c deck pieces, slab, walls, M2 abutments). Replaced: at-grade zone,
  taper (R2-01), per-station correction, at-grade removal predicate (R2-02) and deck ticks for the group.
- Add: refline deck top (class road, level = deck level), approach tops (class road, level 0), slab
  (bridge_structure: underside + fascias, thickness(s) = clip(clearance - gap, 0, t_max)), abutment walls on every
  contact->slab transition row (bridge_abutment), all on the shared nodes.
- Contact region C = top cells not covered by a slab cell (approaches, plus deck rows whose clearance is too small for
  a slab). Level-0 surfaces are cut by C (exact polygon difference on a 0.1 mm grid, constrained Delaunay
  re-triangulation of the cut triangles only). Boundary vertices on the refline outer edge / end rows are conformed;
  vertices on internal transition rows keep the ground height (the abutment wall closes the gap).
- Piers under the refline slab are re-planned with the EDGE-1 bearing policy (head = floor_mm(min underside over the
  pier footprint) - pier_top_gap_mm). A pier with no refline underside above it keeps its geometry and is declared.

## Conflicts are declared, never fabricated
Per group, before replacing: a candidate is REJECTED (falls back to M2-c, listed in report.refline.rejected with the
reason) if (a) a non-group elevated surface overlaps the refline top in plan with vertical separation < the gate's
flat tolerance (deck-deck junction: needs a road-link model, not built), (b) C intersects a level-0 prism (building,
pier, structure prism) or water, or (c) a level-0 prism under the slab would rise above the underside. Observation
contradictions are counted per group (robust IRLS weight 0 by source) and conformance edits (|conformed z - ground z|)
are reported (max, area over 0.5 m = an embankment/cut that a later wall/slope mechanism must own).

## Properties with provenance (per group, attrs + report)
plan: OBSERVED centreline (NWB wegvak chain / NVDB veglenke chain) + C2 smoothing (INFERRED); max deviation reported.
Smoothing tolerance 0.10 m; where the chain's junction kink needs more (NWB 0.17-0.18 m in REF-1), the tolerance is
raised only up to the source's stated geometric accuracy (region param refline_plan_tol_mm) and the achieved deviation
is recorded; never silently. elevation / crossfall (= superelevation, atan b) / lateral shape c: OBSERVED where accepted
observations exist within one knot interval, else INFERRED; permille of each recorded. width: INFERRED (ray-cast to
the group outline / transport polygons) or OBSERVED (NVDB Bredde). lanes: OpenDRIVE-like lane table as semantic
data (type, side, width, basis OBSERVED / INFERRED); NVDB feltoversikt gives OBSERVED counts; BGT functie polygons
crossed by the cross-section give OBSERVED lane types with INFERRED widths; NWB carries no lane data (declared).
Structure: deck thickness(s), underside, fascias, abutments, content class refline_kind = deck | approach | slab |
abutment, and s ranges.

## Failure cases handled
Partial at-grade deck rows; deck top below the DTM (contact; conformance edit reported); approach crossing other
level-0 roads (cut + conformed: road-first junction); repeated compile (no randomness, fixed iteration counts, sorted
iteration, grid-snapped overlays); a site whose inputs are missing (rejected with reason); relations that referenced a
removed feature (dropped and re-derived for the refline slab).

## Acceptance (delivered release, compiler validate; not the builder's own numbers)
Exact ownership gate OK in both regions; landing joint samples on refline groups 0 mm; no new ground holes
(coverage.ground_holes not above M2-c); double compile byte-identical; comparison table appended to
docs/VALIDATION_BASELINE.md ("After REF-2").

## Results (LOCAL-MEASURED on delivered releases; detail in handoffs/REF-2-3.md and docs/VALIDATION_BASELINE.md)
- Mechanisms that the exact gate forced (no area floor; gate up axis within 2^-12 rad of ENU up): canonical corner
  points AND heights for vertices shared by several cut level-0 features; conformed corners inserted into the refline
  top boundary (no T-junction); a declared 2.5 mm joint gap on diverging edges (contact cell next to a contact/slab
  transition), the M2-b 5 mm joint idea; slab clearance bounded by every level-0 vertex inside a cell; a per-group
  exact window gate inside the builder that REJECTS (never accepts) a group.
- Bergen (auto over 11 NVDB Bru): 1 accepted (Nonnekloppen). Rejected and declared: 6 DECK_DECK_OVERLAP
  (Nygardstangen complex: needs road links/junctions), 3 CONTACT_OVER_LEVEL0_PRISM (OSM buildings, tunnel roads),
  2 FREE_END_AT_FOREIGN_STRUCTURE (Nygardstangen V and III: their approaches end at a foreign deck; when accepted in a
  trial compile those ends measured 823 / 1435 mm landing steps, worse than M2-c, so the rule rejects them).
- Rotterdam: 0 accepted. Erasmusbrug (one full-width cross-section, deck outline ray-cast) fails the window gate on
  the M2-c banded building parts under the south ramp (R2-05: building lineage/walls under decks must be redesigned
  first); the small group deckgrp-dcd5 has no NWB reference line configured (skipped, declared).
- R2-01 / R2-02 are absorbed for accepted groups only (no taper, no at-grade removal predicate there); R2-05 is NOT
  absorbed (it blocks Rotterdam).
