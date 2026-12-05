# DESIGN BRG-3: per-cell ownership for reference-line groups (2026-12-04)

Follows DESIGN_REF2.md. Evidence: handoffs/BRG-3-final.md (root-cause table over all 13 candidates). Labels: DEDUCED
unless marked. compiler/ownership_exact.py and compiler/validate/ are unchanged and remain the only acceptance
authority. The per-group exact window gate still runs on every group: it can reject a group, never accept one.

## What the evidence says about the REF-2 integration (LOCAL-MEASURED, out/brg3/diag/*.json)
1. Masking: the rules ran one after another and stopped at the first that fired. All 10 Bergen rejections read
   FREE_END_AT_FOREIGN_STRUCTURE. When every rule is evaluated, 8 of the 10 also have deck-deck overlaps or abut
   another Nygardstangen Bru (2..218 mm vertical separation), and 3 conflict with tunnels.
2. The prism test was plan-only. NVDB tunnel roads and bores 5-8 m BELOW Floyfjell sor / Viad V were counted as
   contact conflicts. The exact gate accepts that stack (trial D).
3. Any truncation was rejected as a free end, including truncation at a level-0 prism. But an approach end row
   is conformed: the level-0 surfaces beyond it are cut and take the refline height. Only an end against a foreign
   ELEVATED surface leaves a step that is not zero by construction.
4. Whole-group rejection for local contacts. An approach strip with an INFERRED width that sweeps a few cells
   into a building rejected the whole group.
5. NL site selection was manual. dcd5 was skipped because its wvk was blank, although the PC-1 deck fit already
   records its NWB axis (nwb:600676461). With that axis the group passes the window gate.
Items 1-5 are integration defects. They are not the dominant blocker, though: 8 of 11 Bergen groups are a junction
complex, and Erasmus is blocked by building-under-deck lineage (R2-05). Both need model work this note does not
claim (see Residuals).

## Root invariant (unchanged from REF-2, now enforced per cell)
Each plan point of a group's strip has exactly ONE owner: the group's single surface z(s,t), or a foreign feature.
The group owns one connected strip, from its deck to each approach end row, on ONE node grid. Shared rows keep the
landing step at 0 by construction.

## ONE mechanism and what it replaces
- ONE prism predicate, `integrate.occupies(z_prism, z_ref) := z_prism >= z_ref - gap`. A level <= 0 prism
  (building, pier, structure, tunnel road/bore/portal) matters only where it reaches the refline band. It replaces
  the plan-only tests in truncate_approaches() and conflicts().
- Truncation: an approach ends at the first station where an occupying prism is on the central third of the
  cross-section, or where any non-group elevated surface is within deck_sep. Only the second case is a rejected free
  end (junction / road-link model missing). A prism-end row is a conformed end and is reported in
  approach_truncation.
- Carve: an approach cell (contact, not touching a deck row) that an occupying prism triangle overlaps with
  positive area is CARVED. It is owned by the prism, and the owners are declared in report.refline.groups[].carve.
  Carved cells leave the top mesh, C and F. Every edge between an owned contact cell and a carved cell becomes an
  outer edge: the level-0 surfaces left in the carved cell are cut and conformed there, with corner insertion into
  the refline boundary as before. A carve needed on a centreline column is a declared conflict
  (CARVE_ON_CENTRELINE), which keeps the strip connected. Deck cells are never carved: a prism occupying a deck
  contact cell is still CONTACT_OVER_LEVEL0_PRISM.
- ONE conflict register per group. Every rule is evaluated, and the register is reported with conflict_codes. Any
  entry rejects the group, so it keeps its M2-c geometry.
- Coverage rule (DESIGN_REF2 invariant 4, which was report-only): the up-facing footprint of the replaced elevated
  features must be inside the owned strip F. An uncovered share above `deck_cover_tol` (0.02) is a
  DECK_FOOTPRINT_NOT_OWNED conflict. Under the REF-2 rule Rotterdam dcd5, once configured, was accepted while 483 of
  its 594 m2 of deck were removed without an owner.
- NL sites: a blank wvk takes the deck fit's own `axis_source` nwb:<id>, recorded as wvk_basis. Nothing is guessed
  from geometry.
- `Params.cell_ownership = False` reproduces the REF-2 rule exactly. It is used only by the fail-first tests.

## Failure cases
- Prism under the approach (tunnel, basement): a stack. Not carved, not a conflict. The gate judges the stack.
- Prism at the strip edge: carved. The strip stays connected because the centreline is never carved.
- Prism on the centreline: the approach is truncated before it. Inside the deck rows the group is rejected.
- Foreign deck at the approach end, or overlapping the strip: rejected (junction). Never carved, because a carve
  boundary against a drivable surface at a different height would be an unowned step.
- Carve next to the deck end or a slab transition: impossible by construction (deck-adjacent cells are excluded).
- Partial writes / restarts / reruns: no state outside the scene step. Sorted, fixed iteration, so deterministic.
- Unreferenced vertices after a carve: compacted.

## Acceptance (measurable)
- The exact ownership gate passes on both delivered releases (the only authority).
- Every group that the cell rule accepts and the REF-2 rule rejected passes the per-group window gate.
- Nonnekloppen output is byte-identical to before. Without prisms the mechanism changes nothing (test).
- Synthetic fail-first fixtures: tunnel below, edge sliver, centreline building. Each is rejected by REF-2 and
  accepted by the cell rule. The junction end and the building through the deck stay rejected by both.
- Per-file double compile is byte-identical. Validator category deltas are reported in both directions.

## Residuals (not solved here)
- Junction complexes (Nygardstangen I-V, Viad H/V): one reference line per NVDB Bru cannot own merges, diverges or
  shared decks. This needs a road-link / junction model: several reference lines sharing junction surfaces.
- R2-05: building parts under decks (Erasmus south ramp) and refline deck width over buildings.
- Approach width is INFERRED. Bergen uses the deck's Bredde for 60 m of approach (Floyfjell 28.4 m: 362 m2
  carved). An observed carriageway width source would shrink carving.
