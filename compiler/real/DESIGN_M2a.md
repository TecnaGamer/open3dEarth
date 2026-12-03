# DESIGN M2-a: observed deck heights and continuous bridge ends (TASK M2-a, 2026-12-03)

Status: design note written before implementation. Labels are DEDUCED unless marked otherwise.

## Root invariants
I1 (observation): wherever a matched PC-1 deck fit has an observed knot interval (seg_code 1 or 4), the emitted deck
   vertex height equals the fit z within quantisation, unless a named, recorded edit changed it (clamp, landing blend).
   The height assertion of a deck feature is OBSERVED only if no vertex was edited or interpolated (meet over vertices).
I2 (continuity): at every bridge end that the scene detects as a landing, the walkable deck surface meets the approach
   road without a vertical step. The deck edge height equals the road surface height at that point (to mm).
I3 (gate): the exact ownership gate is unchanged (compiler/ownership_exact.py is not edited). Every construction below
   must pass it as is.

## Why the old construction cannot meet I2 (the key finding)
The gate rejects any shared plan edge between two owners where the vertical step is in (0, T], or fades from 0 to more
than 0. The reason is the V-up tilt (about 2e-4 rad, ADR-reassessment xiii), which turns such an edge into a positive-area
wedge with |dz| <= T. At a zero-step landing the deck/road step is 0, and the deck/lateral-ground step must grow from 0 at
the landing corner. The > T step curves cannot end at a vertex where only two single-valued surfaces meet. They can only
continue through triple points or run to the region edge. As a result, a ramp with open sides whose lateral boundary is
SHARED with the ground beside it is impossible under the gate.
M1 avoided this with a clamp: deck >= level0_upper + min_gap everywhere. That clamp is the source of the >= 0.3 m
Rotterdam landing step. The Bergen equivalent (deck mask = cells clearing thickness + gap) gives the ~1.5 m step.

## ONE mechanism: at-grade zone + deck joint (replaces the global ground clamp at landings)
Per deck component (same-level BGT union, scene.build_decks):
1. z_free(x, y) is the deck height before any ground clamp. Where a fit matches the component and the code is 1, 2 or 4,
   z_free = the fit (pointcloud.DeckFit.z_at, ramps not applied). Elsewhere z_free = the M1 rule, blended to the fit over
   L = max(10 m, |dz| / 5 %). The blend is INFERRED.
2. Landing blend: at the scene's landings (same road-continuity rule as M1), dz_k = ground_z(edge point) - z_free(edge
   point). Landings with |dz_k| > 1.0 m are counted as elevated ends, not landings (PC-1 rule). The correction is
   IDW(dz_k) * max(0, 1 - d / L), with L = max(10 m, max|dz| / 5 %). It is INFERRED.
3. At-grade cells A: field-grid cells (2 m) inside the deck footprint, connected (4-neighbour) to a landing cell, where
   the sampled min(z) - level0_upper(cell) < min_gap. In A: level-0 faces inside the footprint are not emitted (the deck
   IS the surface there), and the deck is not clamped. Outside A the clamp reference is cell-local (implementation note below). Correctness does not depend on how A was sampled:
   clearance holds where ground exists, and ground does not exist inside A.
4. Joint: the deck is inset by a 5 mm strip (`deck_joint_mm`) along its outline portions inside A. The strip is a
   top-precedence candidate in the level-L partition, and its faces are released. Below the strip the level-0 faces are
   dropped (rule 3). So the deck never shares an edge with the lateral ground or the approach road where the step is
   small: the fading wedge of section "why" cannot arise. The joint is 5 mm wide, far above tilt x 25 m (5 um per m). It
   is a declared construction clearance in compiler/real, not a gate tolerance. Physically it is an expansion joint;
   the step across it is the road slope over 5 mm.
5. Level-0 arrangement: the outline of every elevated level's union is noded into the level-0 partition
   (`extra_lines`), so no level-0 face straddles a deck outline and rule 3 drops whole faces only.
6. Abutment: where A meets non-A cells inside the footprint, a vertical wall runs from the emitted level-0 height to the
   deck height (`bridge_abutment`, INFERRED, step abutment-wall@1). This is physically justified: it closes the space
   under the deck end where the embankment ends.

## Sources, keys, datum
- `deck_fits` input (kind deck_obs, source nl.ahn4.deckfit). Its sha256 is pinned in the region JSON. open_input
  hard-fails when the pin is missing or differs. It also fails when the sidecar's BGT/NWB digests differ from the region
  inputs (stale fit). The compiler never calls PDAL. The digest enters the scene key through declared_inputs.
- Terms registry record nl.ahn4.deckfit: CC0-1.0 AND CC-BY-4.0 (AHN CC0, GeoTiles sub-tiling CC BY 4.0, BGT/NWB CC0).
- Datum: the fits are NAP. NAP is the native vertical of the NL scene (RD New + NAP working space). Every scene height
  goes through geodesy profile nl-rdnap2018 (EPSG:7415 -> 4937) in encode_scene. No offset is added. PC-1's "datum
  pending" therefore resolves to "native, transformed by the shared converter".

## Property-level provenance
Assertion vectors gain an optional `width` name for features with linear-derived horizontal geometry. Allowed name sets
are {footprint, height, surface} or {footprint, height, surface, width}. A partial vector is still INCOMPLETE and kind is
still the meet. Deck features carry footprint (BGT: footprint_kind), width (equal to footprint for BGT polygons),
height (OBSERVED iff every vertex is fit code 1/4 with zero blend/correction and no clamp) and surface. Attributes:
deck_z_source, deck_fit_group, fit n / rmse / MAD / robust_sd, deck_z_observed_permille, deck_z_edits.

## Failure cases considered
Stale sidecar (fail), missing pin (fail), mismatching group membership (rule + counted), poor_fit or insufficient
evidence (rule), clamp on an observed vertex > 0.3 m (reported), landing step > 1 m (elevated end, reported), at-grade
deck over a building or pier (the existing deck_ceiling rule drops them; counted), water under an at-grade cell
(counted), region-clipped deck ends (marked clipped_by_region, no landing).

## Acceptance
Fail-first tests: a synthetic bridge whose end step exceeds the tolerance is detected by the step measurement, deck
heights equal the fit within quantisation, a missing pin fails hard, determinism, the ownership gate is OK on real data,
and test_real determinism passes. The bridge-end step table (before/after) comes from compiler/real/continuity.py,
measured on emitted meshes.

## Implementation notes (after the first real-data runs, LOCAL-MEASURED)
- Clamp reference: the M1 clamp used field.upper, the 3x3 neighbourhood max. The at-grade test used the cell-local
  bound. Together they produced a near-vertical deck "riser" at the A boundary (a clamp jump of up to 3.8 m over one
  cell). It coincided with the abutment wall: 6 DOUBLE_OWNERSHIP (steep) errors in the gate, 2026-12-03 run 2.
  Fix (ONE rule): the clamp reference of a deck vertex is the max of level0_cell_max over the footprint cells it touches
  that are not at-grade. This is rigorous because every deck triangle and every level-0 triangle lies inside one field
  cell. The gate then passed.
- An edge height that is not observed (fit code 0, i.e. rule) never makes an elevated end. Only an OBSERVED deck edge
  more than 1 m from the road does (PC-1 rule).
- Landing IDW weight 1 / (d^2 + 0.01 m^2): near-exact at landing points.
- Bergen (scene_no): the deck mask is fixed at the source. The top now needs only min_gap clearance, measured against
  the cell-local bound; the slab underside and walls need thickness + gap. Linked roads are cut back by the 5 mm joint
  instead of 1 m. The Rotterdam at-grade mechanism is NOT ported to Bergen yet, so the residual step at a Bergen deck
  end is about the clearance gap or more (measured in handoffs/M2-a-3.md).
