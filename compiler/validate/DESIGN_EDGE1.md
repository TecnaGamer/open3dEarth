# DESIGN EDGE-1: edge semantics, landing contacts, pier bearing, cache identity (2026-12-03)

Labels: DEDUCED unless marked. Folds review findings M2-R2-03/04/06/07/08 (reviews/M2-review.md). M2-R2-01/02/05 are
NOT addressed here (construction, they overlap REF-1): they stay open.

## Root invariants
1. Landing verdicts come from declared policy alone, applied to explicitly matched contact geometry. Historical claims
   are diagnostics. The tolerance is an INTERIM 50 mm (policy.interim). The goal is a shared continuous boundary
   with no avoidable step.
2. Every expected contact has matched geometry or is UNRESOLVED (a fail). The population is the release's declared
   ends plus centreline crossings of deck/road joints. The interval is every contact sample of the end. A sample is
   separated only by the physical passage rule (|dz| >= passage clearance: something can pass between, so it is an
   overpass edge). It is never separated by the release's own step classification.
3. A free edge has one declared meaning per geometry type:
   - a solid (bridge slab, own underside) must be closed;
   - a travel surface must be carried by a delivered structure;
   - a thin top-only surface may have physical free edges, but only for classes that may declare it, and only over
     water or at least the passage clearance above anything;
   - the region clip is open.
   A declaration is checked against the feature's own geometry: an open_surface with an underside or walls is
   invalid. A declaration never hides a step.
4. A pier supports a span only if it bears on the deck. Support counts from NVDB are DERIVED lower bounds. Every
   candidate is accounted for, from derivation through placement to emission and bearing.
5. A cached verdict is valid only for the same validator code, shared decoder code, runtime, effective policy,
   artifacts and (for source checks) raw-file and grid identity.

## ONE mechanism per invariant (and what it replaces)
- landing_crosscheck@2 replaces landing@1. It drops the CLAIMS-gated status, the nearest-elevated-station exclusion
  and the centreline-only partial caps. It reports min/median/p90/max per end for collision and visual. Visual is
  evaluated at the same matched triangle pairs on the glb vertices. `declared_discontinuities` is a feature attribute
  (JSON). It needs evidence and a bound, is reported separately, and invalid or exceeded declarations fail.
- wall_closure@2 classes (closure.semantic_classes), from the construction attribute `surface_model`
  (solid | open_surface | carried_surface). Without the attribute, a feature is classed by its geometry and class.
- ground_contact@3 pier_bearing (shared by clearance@2). Spans are measured between bearing piers only. Causes are
  split: bridge_support = measured structural defect; bridge_support_observation_gap = span over the observed NVDB
  limit where the source has no positions and the candidates were not placed.
- Cache key: the whole policy record, plus shared_code_digest (transitive relative imports outside validate/), plus
  runtime_identity, plus source_identity (sha256 of raw files and PROJ grids) for source_fidelity and
  landing_crosscheck.

## Construction edits (compiler/real, minimal)
- scene.py and scene_no.py declare `surface_model`. BGT kunstwerkdeel/overigbouwwerk above level 0 =
  open_surface + reason: BGT and PC-1 give the top only. No fascia is invented.
- Pier bearing: the exact gate makes two FLAT surfaces closer than T = 50 mm one surface (DOUBLE_OWNERSHIP).
  Back-to-back contact is accepted for steep pairs only. LOCAL-MEASURED: gap 0 failed the Bergen gate at
  min |dz| 7 mm. So the closest admissible bearing is T + 1 mm: pier_top_gap_mm = 51. The head sits at the exact
  minimum of the deck underside over the footprint (deck_ceiling(exact=True) clips triangles to the footprint) minus
  51 mm, floored to the mm, with no 2T lattice. The 51 mm void is a representation limit of the gate, declared in
  the region notes. Physics says 0. Validator bearing allowance: pier_top_gap_max_m = 0.10 (provisional, unchanged).
- scene_no build_piers: a `count_basis` report row per bridge (DERIVED, centreline length, Lengste spenn, NVDB
  Lengde, candidates). Pier attributes centreline_length_mm and support_count_basis.
- M2-R2-06: load_deck_fits requires DECK_FIT_DEPENDENCIES; an empty or missing map fails. PC-1 provenance is kept
  whenever the fit influences a vertex (code 1-4 or blend weight < 1): step deck-z-fit-influenced@1, attribute
  deck_fit_influence_permille.

## Failure cases considered
- A declared end with no joint (UNRESOLVED).
- A deck over a road at the plan boundary (passage, not contact).
- An end whose samples are all declared (reported, judged against the bound).
- Malformed or evidence-free declarations (fail).
- A thin surface declared open on a travel class (invalid).
- An open declaration with an underside (invalid).
- A low thin edge over ground (fail).
- A floating deck with unplaced candidates: a structural defect first, not an observation gap.
- A raw file altered, removed or restored after a warm run (key changes, recompute, restore = original key).
- A cached verdict across a pyarrow/PROJ change (key changes).

## Acceptance
- compiler/tests/test_validate2.py: landing (5), open-surface semantics, pier bearing / observation gap.
- compiler/tests/test_validate.py: warm vs cold across shared code, runtime, policy and raw-source changes.
- compiler/tests/test_edge1.py: sidecar dependency set; exact footprint minimum.
- Each fails on the pre-EDGE-1 code: claim-gated 40 mm, no UNRESOLVED, no semantic classes, no bearing, raw change
  returning HIT, empty dependency map accepted, no exact parameter.
- Delivered releases: docs/VALIDATION_BASELINE.md "After EDGE-1".
