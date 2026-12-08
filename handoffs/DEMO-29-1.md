# DEMO-29-1: design note (facade shapes with real depth), written before code

Role designer+implementer (opus). Inputs read: AGENTS.md, adapter DESIGN.md 15-15.3 and 19, handoffs DEMO-19/20/23-FIX/27/28
final, facade.py, facade_tex.py, test_demo10/12/20/23. Photos looked at (demo29/work crops): 02695, 02384, the tram
terrace, 02476, 02618/02619/02620.

## Root invariants (unchanged, and what each new shape must respect)
- F1 collision untouched: every new shape is visual only (detail atlas or a wall material), nothing goes to collision.
- F2 wall kept exactly minus openings: an arched opening is still cut as its bounding rectangle (the one hole rule of
  `_wall_pieces`); the two spandrels between the arch and the rectangle's top corners are re-emitted as wall, lifted
  through the released triangles like every other wall piece. Area bookkeeping: hole area = rectangle - spandrels, so
  wall + holes = released area still holds (the existing test).
- F3 element inside its wall region with margins: oriels, arch trims and round balconies are placed only when their
  whole extent (incl. cap / archivolt) plus margins passes `rect_inside`. A pediment above the released wall top
  (02619) would need geometry outside the region: NOT done (residual).
- F4 mass probes in front of every new protrusion (oriel, balconies) as for balconies.
- F5 one overhead-room rule: an oriel's underside and every balcony (round, single, run) go through
  `Facades._headroom` over the full footprint rectangle (a superset of a round plan) and the LaneGuard; drops are
  counted (`oriel_low`, `balcony_low`, `lane_guard`). The build's `route_obstruction` gate still covers all
  generated triangles. Arch trims are shallow trims of an opening (like lintels), not overhead protrusions.
- F6 / byte identity: every new behaviour is reached only through a new fact (or new value of an existing fact).
  No new random draw happens on the old path; record fields and report keys appear only when used.
- Untrusted input: the observation file is read by spec.py as before; each new fact value is range-checked in
  `_check_fact_value` (fail closed); new record fields are checked in `check_layout`.

## One mechanism per shape (all through the layout record; the builder reads only the record)
1. Arches. Fact `arches {kind round|segmental, floors? [k>=0], top? bool, openings? all|windows|doors, trim? bool}`.
   Record: opening field `arch {rise, trim {material, h, out} | null}`; the crown is the element's v1, the spring is
   v1 - rise. Builder: arched reveals (intrados strip), glass/door panel polygon, frame ring following the arch with a
   transom at the spring, archivolt (front + both edges + end caps) replacing the lintel/door head, spandrel wall fill.
   Rise: round = half the width, segmental = 0.22 x width (ESTIMATE); both capped at 0.45 x the opening height.
2. Oriels / bay windows. Fact `oriels {shape box|canted|round, floors [k>=1], bays? middle|first|last|ends|all,
   width_bays? 1-3, depth? 0.3-1.2, wall? {material, rgb}}`. Record element `oriel {u, v [bottom, top], depth,
   shape, material (wall type), windows [[v0, v1]...], frame, glass, cap}`. Placed per street-facing (or front) wall
   on bay groups; storeys k0..k1 of the oriel span get no wall window there. Closed body (faces, soffit, cap), one
   recessed window per face per storey with reveals and frame ring (round: glass band per facet).
3. Balconies: `bays` gains `middle` (the centre bay or two) and `door` (bays of this wall's ground-floor doors:
   single balcony over an entrance); `run: true` gives a continuous slab run along a punched storey (02384);
   `shape: round` (half-ellipse slab and curved railing; headroom over the bounding rectangle); `slab: light`.
4. Frame colour: `frame` (and zone `frame`) also accepts a palette name (`white cream alu brown dark_grey
   dark_green`); no atlas change (adding a black cell would change the shared atlas for every build; dark_grey
   (50,52,55) is the nearest to black: residual).
5. Ground-storey glazing: fact `ground_windows: "band"`: the ground storey of every wall becomes the DEMO-20 band
   (mullions at bay lines, a transom when taller than 3.2 m), with the band's F3/F4 checks plus the ground check.
6. Pediment: not done (see F3 above).

## Failure cases considered
Short/narrow openings (rise capped; arch dropped if the spring would fall below the sill + 0.4 m), oriel on a short or
gabled wall (F3 fails -> no oriel, windows stay), oriel over a low ground storey (headroom -> dropped, counted), lane
in front (guard), party walls (F4), supplied layouts with bad arch/oriel fields (check_layout refuses), rounding of
the record (builder works from the rounded record; rect check with 1 mm), zones (spandrels take the zone material at
their height), arches on band windows (not applied), oriel + awning overlap (oriel bottom at the storey floor,
awnings end 0.15 m under it).

## Acceptance (measured, not weakened)
- test_demo29.py fail-first on HEAD; tests 10, 12, 19, 20, 23, 28 still pass.
- A/B: HEAD vs new code with the demo27 inputs and flags: identical package/report/layouts (diff -rq empty).
- demo29 build exit 0, references OK, route passes, facade lane clearance 0 hits, `check --obstruction` passes.
