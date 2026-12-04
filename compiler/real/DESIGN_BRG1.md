# DESIGN BRG-1: bridge taxonomy, quality-level contract, regression corpus (2026-12-04)

Scope: the user's addendum of 2026-12-04 on bridges and markings. This note is a contract and a corpus only. No
compiler code is changed. Labels are DEDUCED unless marked otherwise. Sources: research/BRG1_SOURCES.md. Corpus:
compiler/tests/fixtures_brg1/, runner compiler/tests/test_brg1.py.

## 1. Root invariant
A bridge is a STRUCTURE that carries one or more reference-line roads over an s-range. It is not a surface type.
- Its drivable surfaces belong to the carried road's single z(s, t) owner (REF-1/2).
- The structure owns everything below or beside the carriageway: slab, girders, supports, members, parapets.
- The structure record states, for every property, how it is known.
- No element may enter the carriageway envelope, the required clearance of any crossed feature, or the plan or
  volume of another owner.
- Procedural detail may complete the look of a structure. It may never invent a structure type, support positions
  or clearance.

## 2. Taxonomy (engine-independent `structure_type`, plus separate axes)
- `structure_type` is the load path: slab | girder | box_girder | truss | arch | cable_stayed | suspension |
  cantilever | culvert | portal_lid | retaining | unknown.
- `movable`: none | bascule | lift | swing | other | unknown.
- `form`: single_span | multi_span_viaduct | ramp | stacked.
- `carries`: road | rail | tram | footway | cycleway | mixed.
- `crossed[]`: road | rail | water | deck | terrain, each with a `required_clearance_m` property.

Category mapping. Viaduct, interchange ramp and pedestrian/bicycle bridge are values of `form` / `carries`, not
types. A railway overpass is `carries=rail`.

Boundaries with neighbouring owners:
- Culvert = a road at grade on fill over a barrel. The road keeps level 0, with no deck and no slab.
- portal_lid / cut-and-cover = the tunnel side of a structure (NVDB "Tunnelportal"). The road passes under it into
  a bore, so its ends are not landings.
- Retaining wall (NVDB "Støttemur") is not a deck.

Source mappings (UNVERIFIED code lists):
- NVDB Byggverkstype: Kassebru -> box_girder; Platebru -> slab; Kulvert -> culvert; Tunnelportal -> portal_lid;
  Støttemur -> retaining.
- OSM bridge:structure (wiki values PUBLISHED): beam -> girder; arch, truss, suspension and cable-stayed map to
  themselves; humpback / clapper -> slab; floating -> new value only if needed.
- OSM bridge:movable maps to `movable`.

## 3. Quality levels and the record contract (checked by test_brg1.check_record)
Every property is `{value, basis: measured | inferred | procedural | unknown, source}`.
- `unknown` holds exactly when the value is null.
- Any basis other than unknown names a source. For procedural, the source is the rule.
- `structure_type_basis` may never be procedural (R4). If it is measured, it needs `structure_type_source`.

Content classes:
- PHYSICAL has collision.
- VISUAL_ONLY never has collision. Examples: stays and hangers at the far LOD, railing infill, lamps.
- MATERIAL_LEVEL has no geometry. Examples: joint plates as markings/material, surface texture, rust/paint state.
- Collision proxies for PHYSICAL members can be coarser than their visual form, but are never omitted.

| level | adds | required evidence |
|---|---|---|
| L0 | surface only: the road is continuous (at grade or on the structure); type may be unknown | none beyond the road |
| L1 | deck top + approaches + slab on ONE station set (REF-2); declared crossings with clearance per crossed feature | carried road s-range and level; a clearance requirement (any basis other than unknown) per crossed feature |
| L2 | + supports and abutments | support positions measured (LiDAR/inventory) or inferred (inventory span count/length). **Never procedural (no "evenly spaced pillars")** |
| L3 | + girders, parapets/railings, expansion joints, type members | railing and joints may be procedural; type roles must exist (cable_stayed: pylon + stay; suspension: pylon + main_cable + hanger; arch: arch_rib; truss: truss_chord) |
| L4 | observed structural geometry | every structural element measured (LiDAR members, inventory drawings) |

Other record fields:
- span_lengths_m, support_positions_s_m, clearance_min_m, deck_width_m, railing_type, expansion_joints_s_m,
  pedestrian_facilities, material, built_year, lanes.
- conflicts[]: property, at least 2 sources, resolution. Source disagreements are recorded, never silently resolved.
  Example: BNE #65 drew a replaced bridge from a stale type.
- The claimed level must satisfy its row and every row below it. An over-claim is a contract violation.

## 4. Composition with REF-1/2 and MARK-1
- The carried road owns the deck top, approaches, slab and abutment walls (REF-2: one node grid; a joint step of 0 by
  construction). The structure attaches below that road: `carried[]` = (road_id, s_range, level).
- Lanes and markings (MARK-1) are lane-table semantics on the same road and s-range. On a structure, marking
  geometry is sampled from the same z(s, t). Expansion joints are s-positions that MARK-1 must not paint across as
  solid geometry.
- Levels are per s-section of ONE road, not per road. A ramp mapped 3 -> 2 -> 1 keeps every section's own crossing
  requirement. This is the BNE #866 failure mode, covered by stacked_levels_along_ramp.
- Envelope: the carriageway width times the policy height above z(s, t) is reserved. Members are checked against it
  with validate.clearance.min_separation (test_brg1.envelope_intrusion).
- The bridge/tunnel boundary is a road-link question (REF-2 FREE_END_AT_FOREIGN_STRUCTURE). It is owned by the
  future junction/road-link model, not by the bridge record.

## 5. Regression corpus (16 fixtures, 160 KB; schema brg1-fixture@1)
Each fixture contains:
- design truth (plan, profile, crossfall, widths, sections);
- optional observation synthesis (noise, unobserved gap, contamination);
- crossed features, members, the contract record and expected invariants;
- deliberately invalid geometry/record variants with the detector named;
- the capability status and its reason;
- BNE references.

Test layers:
- CONTRACT: valid records pass; invalid records are rejected.
- INTEGRITY: the truth passes compiler/validate; every invalid variant is detected.
- CAPABILITY: the refline fit from observations, or the delivered REF-2 report.

Unsolved cases are `expectedFailure` with the reason. Status (LOCAL-MEASURED, light single-thread run):

| fixture | capability |
|---|---|
| curved_banked_deck | solved: joint 0 mm, truth p95 7.5 mm. Crossfall max error 3.3 permille vs a 3.0 target (xfail, observation limit) |
| varying_width_deck | solved: width error <= 0.05 m, truth p95 8.1 mm |
| approach_grade_break | solved: 12 m vertical curve within 23.8 mm of truth |
| stacked_levels_along_ramp | solved at mechanism level. Residual: REF-2 does not declare refline crossings |
| real_bergen_nonnekloppen | solved (REF-2 accepted group; NVDB Z fit max <= 50 mm) |
| ramp_merge_on_deck | UNSOLVED: no junction/road-link model (435 m2 same-level overlap). compiler/validate does not flag cross-feature same-level overlap (xfail; ownership_exact is the authority) |
| road_over_rail_sparse_obs | UNSOLVED: unobserved 70 m span fitted 4.57 m above the rail vs 5.5 m required (no inequality constraint) |
| rail_over_road | UNSOLVED: no rail reference-line owner, no rail grade policy |
| bridge_over_water | UNSOLVED: navigational_clearance NOT_CHECKED |
| cable_stayed_pylon / tied_arch / through_truss | envelope intrusion detected (integrity). UNSOLVED: no load-path model (bridge_support verdict identical with and without members) and no type generator |
| culvert_under_fill | PARTIAL: the release keeps the road at grade (never_clears_ground) but emits no culvert feature |
| dem_filled_underpass | UNSOLVED: the robust single-source fit follows a contiguous 14 m deck-height block (6.26 m error) |
| real_bergen_viaduct_portal | UNSOLVED (REF-2 FREE_END_AT_FOREIGN_STRUCTURE). The real lid-over-bore cover check passes |
| real_rotterdam_erasmusbrug | UNSOLVED (REF-2 GATE_WINDOW). Type and movable span are unobserved, so the record is honestly L1 / unknown |

## 6. Failure cases the contract covers
- A type claimed without a source.
- Evenly spaced procedural piers.
- Visual-only geometry with collision.
- An over-claimed level.
- A stale type (conflicts[]).
- A whole ramp promoted to its highest level.
- A culvert modelled as a deck.
- A member in the lanes.
- A deck sagging into a crossed envelope where data is missing.
- DEM-filled underpasses.
- Deck-deck overlap at merges.

## 7. Next (BACKLOG BRG-2.., REF-3)
1. Junction/road-link model: the merge, the Nygardstangen complex and the portal ends.
2. Inequality-constrained profile: a clearance floor per crossed feature. This needs a QP or active-set solver in
   numpy. A solver install is gated.
3. Class-level observation rejection before the fit: AHN class 26 vs 2. Class 26 holds 1.03 M points inside the
   Erasmusbrug deck (LOCAL-MEASURED). This needs the point cloud.
4. Load-path-aware bridge_support, plus a navigational clearance policy fed by a fairway source.
5. A culvert feature class.
6. Type generators (L3) driven by the record. They are not engine assets.
