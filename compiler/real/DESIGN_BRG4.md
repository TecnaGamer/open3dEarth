# DESIGN BRG-4: junction complexes as ONE ownership unit with ONE surface (design only, 2026-12-05, Opus 5.5)

Follows DESIGN_REF2.md and DESIGN_BRG3.md. Evidence: handoffs/BRG-3-final.md, out/brg3/diag/bergen_diag_new.json,
rot_groups.json (path: /home/tecnagamer/open3dearth-data/out/brg3/diag), plus a read-only pass over the Bergen NVDB
inputs (raw/nvdb/bergen_slice1: vegobjekter_60_bru.json stedfesting, veglenkesekvenser_segmentert.json start/slutt
nodes). Labels: PUBLISHED (P), LOCAL-MEASURED (M), DEDUCED (D), HYPOTHESIS (H). Nothing here is implemented.
compiler/ownership_exact.py and compiler/validate/ stay the only acceptance authority and are not edited. No gate or
threshold changes: coincide T = 50 mm, deck_sep_m 1.5, prism_overlap_m2 0.5, deck_cover_tol 0.02, gap 0.20 m, and the
landing goal 0 mm by construction (interim validator tolerance 50 mm) all stay as they are.

## 0. What the evidence says (facts the design must fit)
1. (M, diag register) The 9 rejected Nygardstangen Bru form TWO joint components, not one:
   - K_A = {214 V, 374 Viad H, 379 IV, 381 II V, 383 I V, 386 II H, 420 I H} (7 Bru);
   - K_B = {376 Viad V, 377 III} (2 Bru).
   No register entry links K_A and K_B. They meet only through the at-grade NVDB node 820769 (D; to confirm in
   stage 0).
2. (M, NVDB stedfesting and nodes; sequence 805616 is about 9.78 km long, so 0.001 of it is about 9.8 m, D)
   - **805616, mainline.** 420 [0.24518, 0.25019] and 383 [0.24876, 0.25371] overlap on the SAME sequence for about
     14 m. 383 overlaps 379 [0.25357, 0.27281] by about 1.4 m. 379 ends exactly where 374 [0.27281, 0.32018] starts.
   - **Diverge.** The 804830 ramp (386 II H) diverges at node 820647 (805616 at 0.2496). That node lies inside both
     420 and 383. Lanes: 805616 carries felt [1,3,5] before the node and [1] after it.
   - **Merge.** The 804832 ramp (214 V) merges through a 3 m KONNEKTERING at node 820498 (805616 at 0.2644), which
     is inside 379.
   - **Lateral neighbours.** 381 runs on 804835, which shares no node with 804830. 381 and 386 are side-by-side
     carriageways (243 m2 plan overlap at 2 mm). That link is geometric only.
   - **K_B.** 376 [0.83797, 0.93906] and 377 [0.94362, 0.98733] are on the same sequence 805617. The gap between them
     is exactly segment 805617-12-14 (21.3 m), which matches the 22 m truncation distances in the diag. Lanes are
     [1,3] before node 2906755 and [1] after it.
   - No Bru in the complex has kjorefelt in its stedfesting. Which lanes each Bru carries is NOT sourced.
3. (M) Every in-complex plan overlap has separation < deck_sep:
   - 2, 10, 11 and 13 mm: below T, so the gate sees one surface with two owners;
   - 160, 191, 277 and 609 mm: above T, so a step or stack.
   Abutment dz is 2..218 mm at 0.5 m, or 606/1287/1336 mm at 22..31.5 m (approach extrapolation). One line per Bru
   cannot make these steps zero. Two independent fits never share a row (BRG-3; REF-2 trial: 823 / 1435 mm).
4. (M) Trial-gate defects in single-Bru trials (BRG-3 trial D):
   - 386: terrain conformed onto deck 381 (flat DOUBLE_OWNERSHIP);
   - 374: terrain onto portal floor 82299002 (steep);
   - 376: vegnett 804742-2-7 and -4-11 made coincident (steep);
   - 379: refline deck vs its own piers 3 and 7 (flat) plus INCONSISTENT_STACK_ORDER.
   Bergen piers are INFERRED by an M2 rule that places them only where the deck is elevated (scene_no.build_piers).
5. (M, rot_groups.json) Multi-centreline decks also exist in Rotterdam:
   - dcd5 has 3 NWB lines of about 21 m (600676461, 600728314, 600728312);
   - Erasmus has 3 of about 770-780 m.
   The model below is region-independent. NL use is a later stage (section 6).

## 1. Root invariants
- **INV-1, one ownership unit.** A junction complex K is a connected component of the JOINT graph over candidate
  decks. K is accepted or rejected as a whole. On reject every member keeps M2-c. This is the correct use of
  whole-unit rejection (BRG-3 section 7).
- **INV-2, one surface per sheet.** K's owned plan footprint U_K is plan-injective: no two members overlap with
  separation >= deck_sep_m. The delivered top of K is ONE triangulation with ONE shared vertex array over U_K, and
  every vertex has exactly ONE height. Consequences:
  - internal joints (Bru to Bru, side by side, merge, diverge) have step 0 by construction (shared vertices), not
    by tolerance;
  - no plan point inside K is owned twice (U_K is a union, and each triangle is emitted once).
- **INV-3, heights from one coupled fit.** Each route r (one vegnett veglenkesekvens or NWB wegvak chain) keeps the
  REF-2 form z_r(s,t) = a + b t + c t^2. All routes of K are fitted in ONE least-squares system, with hard equality
  constraints z_A(p) = z_B(p) at every vertex p on an interface between route cells. Every observation stays as
  observed or is a declared contradiction. Nothing is bent silently.
- **INV-4, one partition for identity, independent of geometry.**
  - U_K is split into owner cells: route cells by nearest route centreline (ties broken by route key); inside a route
    cell, member attribution by nearest Bru line (ties broken by Bru key).
  - Semantics (lanes, markings, bridge-record parts) attach to these cells.
  - Heights do not depend on attribution. Heights depend only on the route-cell partition (which z_r applies), and
    the coupling makes them equal on interfaces.
- **INV-5, closure with the outside unchanged.** K's outer boundary is conformed level-0 (approach end rows and
  outer edges, road-first) or a declared free end. BRG-3 rules apply to K as to a group:
  - free end at a foreign ELEVATED surface: reject;
  - prism occupation: carve or truncate;
  - coverage: DECK_FOOTPRINT_NOT_OWNED;
  - per-unit exact window gate: reject only.
- **INV-6, conformance is ownership-aware (detects trial defects a and b).** A level-0 boundary vertex is conformed
  only if its feature is the unique owner, within the band [z_conf - T, z_conf + T] ∪ [the vertex's old z, z_conf],
  of the plan area of its incident triangles.
  - The test is positive-area plan overlap, so features that only SHARE a canonical corner (Canon) are adjacent, not
    competing.
  - If any other non-unit surface (elevated deck, portal floor, prism, or another level-0 feature stacked in plan) is
    in that band, the edit is a declared conflict: CONFORM_INTO_FOREIGN or CONFORM_COLLAPSES_STACK. The gate no
    longer has to find it later as an anonymous DOUBLE_OWNERSHIP.
  - T is read from the gate policy; it is not a new constant.
  - This makes the cause explicit and attributable. It is NOT a geometric repair:
    - the 386/381 instance disappears because 381 becomes a member;
    - the 374 portal instance needs a tunnel-road link;
    - the 376 / 804742 instance needs S0 to locate it (section 7, S2).
- **INV-7, supports follow their own placement rule (fixes trial defect c).** An INFERRED pier is placed only under
  an elevated deck (scene_no.build_piers). Under the unit's surface, a pier whose exact top polygon intersects the
  contact region C with positive area loses its premise. It is withdrawn and declared (pier_under_contact). A pier
  under slab only bears on the minimum underside over its exact footprint polygon, including every underside vertex
  inside it. Today the bearing is computed from 5 sample points.

## 2. Owners, readers, writers, interfaces
| element | role today | BRG-4 change |
|---|---|---|
| NVDB Bru (vegobjekt 60: line, Bredde, stedfesting) | one Site per Bru (scene_sites.no_sites) | member of K (edges come from the physical register). Stedfesting gives route membership and corroboration (J1). The line gives attribution and the footprint (line +/- Bredde/2) |
| NVDB vegnett (segments, startnode/sluttnode, felt) | greedy geometric chaining < 35 deg, 60 m (no_sites.extend) | route graph by NODE ids (source topology, already read by markings/release.py). Routes = veglenkesekvens chains through K. Connectors between members (805617-12-14, 22 m; 804830 between 420 and 386, about 32 m D) are route sections inside K |
| deck fits (NL PC-1 deck_fits, nwb_inside) | one NWB axis per group | later: one route per NWB line inside the group (dcd5, Erasmus) |
| M2-c emitted decks/abutments/piers | replaced per Site | replaced per K (union of members' replace sets). Piers follow INV-7 |
| refline/scene_sites.py (writer) | Site per Bru | + `units()`: J1/J2 joint graph, union-find over sorted keys, sheet check, route extraction. Singletons stay Sites, unchanged |
| refline/integrate.py (writer) | per Site: truncate, mesh grid, carve, conflicts, cut, conform, gate | single-route units: the existing grid path, with chained sections for K_B. Multi-route units: new `junction.py` (coupled fit, core CDT, slab/contact/abutment on triangles), and the approaches reuse the grid strips. Conformer gains the INV-6 predicate (both paths) |
| ownership gate (ownership_exact.py; window gate in the builder) | authority; reject-only window gate per group | unchanged. The window gate runs once per unit |
| report.refline | groups[], rejected[] per site | + units[]: members, routes, joints {kind J1/J2, pair, overlap_mm2, dz_mm}, interface stats, attribution overlaps. groups[] stays per Site for single-route units |
| bridge records INT-3 (bridges/release.py, group.py, real.py) | parts by key `bru<id>#refline-*`; deck_s from `#refline-deck-<s_mm>` on ONE line | unit features carry member attribution in the key (section 4). deck_s becomes a per-route s range. refline_group gains {unit, routes, members, shared_with} |
| markings INT-3 (markings/release.py ref_sup, proto.py) | segment in group chain -> the group's approach/deck features | route cells carry `refline_route` = veglenkesekvens and the segment keys. Junction zones at degree >= 3 nodes coincide with K's interfaces at the same node ids |
| validators (landing_crosscheck, bridge_carried_road, bridge_records, markings, coverage, closure) | read delivered features | not edited. They judge, and the deltas are reported in both directions |

## 3. Alternatives (evidence-weighed) and the ONE mechanism
- **A1. Drop overlap duplicates by source priority.**
  - (M) No priority exists: all 9 are Vegbru Kassebru (415) from the same NVDB pull.
  - Dropping 420 or 383 removes up to 167 m2 of deck. The coverage rule then fires, or the remaining strip must be
    widened (fabrication).
  - It does nothing for end-to-end steps (2..218 mm), merges or diverges.
  - REJECTED.
- **A2. Per-Bru lines plus junction patches, heights by precedence (pin the lower-rank line to the higher).**
  - Results depend on the order. The patch between two independently fitted edges is a ramp whose slope is not
    bounded by construction (609 mm across an overlap in the diag).
  - Side-by-side overlaps of 167-243 m2 need clipping of grids by other grids.
  - REJECTED as the primary mechanism. Its useful parts (shared boundary vertices, insert_on_boundary) are kept.
- **A3. Merge all Bru into one reference line.** A Y (diverge at 820647, merge at 820498) has no single reference
  line. Works only for pure chains. KEPT as the degenerate case (K_B).
- **A4. One global bivariate height field Z(x,y) per complex.**
  - One function, but no route frame. On narrow curved ramps (kappa up to 0.237 /m, M) observed only on the
    centreline, a minimum-curvature field makes up cross slopes. REF-2 instead declares b as INFERRED with a flat
    prior.
  - Loses the per-route superelevation and lane semantics.
  - REJECTED.
- **A5. Raise tolerances** (deck_sep, T, landing). Forbidden.
- **CHOSEN.** INV-1..INV-7: the unit, coupled route fit (A3 generalised to several routes), core CDT, and ownership
  -aware conformance.
- **Replaces:**
  - per-Bru Sites for joint members;
  - FREE_END_AT_FOREIGN_STRUCTURE and DECK_DECK_OVERLAP between MEMBERS (these become internal joints; against
    non-members they stay rules);
  - the geometric < 35 deg chain for members (node topology instead);
  - pier 5-point sampling;
  - topology-blind conformance.
- **Kept:** BRG-3's prism predicate, carve, register, coverage rule and window gate; REF-2's z(s,t) form,
  cut_pass1/2, Canon and insert_on_boundary.
- **Dispatch rule.**
  - A unit with ONE route (singletons, K_B) uses the existing grid path, so Nonnekloppen is byte-identical by
    construction (code path unchanged).
  - A unit with >= 2 routes uses junction.py.
  - Converging the two paths is a later, reversible, measured step.

## 4. Mechanism details
- **Joint graph** (deterministic: sorted keys, union-find).
  - Edges are PHYSICAL only. They are exactly the BRG-3 register relations between two candidates:
    - DECK_DECK_OVERLAP (plan overlap, separation < deck_sep_m);
    - FREE_END_AT_FOREIGN_STRUCTURE whose blocker is another candidate's elevated surface.
  - Closure property: after unitisation, no member is rejected because of another member.
  - Source topology (J1: shared veglenkesekvens intervals, shared vegnett node ids) does NOT create edges. It builds
    the routes and corroborates each edge, and each edge is reported as J1-corroborated or geometric-only (expected
    geometric-only: 381|386).
  - Reason (D): a node-distance edge rule is fragile on this data. 377's end is about 61 m from node 820769 (route
    length estimate), so a 60 m rule would decide whether K_A and K_B merge by 1 m.
  - Single-sheet check: any member pair overlapping in plan with separation >= deck_sep_m leads to
    COMPONENT_MULTI_SHEET (declared reject; sheet splitting is a later step).
- **Routes.**
  - Car-network veglenkesekvens chains (detaljniva != Vegtrase, as today) that carry a member, or that connect
    members within K.
  - Open route ends (not at another route of K) get approaches exactly as BRG-3 (truncation, carve, free-end rules).
  - Connector sections between members (no Bru) are route sections with width interpolated linearly between the
    adjacent members' Bredde (INFERRED, declared), level by clearance as for decks.
- **Footprint.**
  - U_K = union of member strips (Bru line +/- Bredde/2 projected on its route) ∪ connector strips ∪ approach
    strips.
  - The gore stays open where the strips separate, so no pavement is invented.
- **Coupled fit.**
  - One sparse system with all routes' (a, b, c) splines (h = 5 m, the REF-2 observations and weights, robust IRLS
    with fixed iterations).
  - Exact equality constraints (KKT/null-space, as Spline1D pins) at the interface vertices.
  - Report per route: residual max/p95 at NVDB 3D (or NWB+DTM) observations, robust rejections by source, plan
    deviation.
  - An NVDB 3D observation rejected inside a junction zone (5 m of an interface) is JUNCTION_OBS_CONTRADICTION, which
    rejects the unit.
- **Mesh.**
  - Core = U_K minus the approach strips.
  - Constrained Delaunay with input points = each route's grid nodes inside its cell (same ds_max / max_dt as REF-2),
    plus interface vertices, outer-boundary crossings, and the first rows of the approach strips (shared, so no
    T-junction with the grids).
  - Refine until |z_owner - linear| <= z_tol (2 mm, Road.stations value) at edge midpoints and centroids.
  - Each vertex z comes from its owner route. Interface vertices take the canonical value of the lowest route key,
    and their coupling residual must be <= 1e-6 m (assert, numerical only).
- **Slab / contact on triangles.**
  - clearance(triangle) uses the REF-2 rule: dense samples plus every lower-surface vertex inside.
  - slab where clearance >= gap + slab_min.
  - Thickness at a vertex = floor_mm(min over incident slab triangles) - gap, clipped to slab_max.
  - Abutment walls on slab/contact interface edges. Fascias on the outer edges of slab.
  - Joint gap on diverging edges, generalised to "outer contact edge with an end at a transition vertex", which is
    the M2-b/REF-2 rule.
- **Stable identity** (DECISIONS V): feature key `jc:<route_key>:<member|conn>:<kind>[:<side>]`.
  - Examples: `jc:805616:bru272321379:deck`, `jc:804830:conn:approach:start`.
  - source_id stays no.nvdb.bru for members and no.nvdb.vegnett for connectors and approaches.
  - Keys use only source identities, so adding or removing ANOTHER Bru changes geometry, not keys.
  - The unit id in reports is the sorted member key list (informational, never a key).
  - Interfaces are sub-features with ids `jc-if:<routeA>|<routeB>` (lateral) or `jc-node:<nvdb node id>`
    (merge/diverge). Bru-to-Bru abutments are `jc-joint:<bruA>|<bruB>` (the expansion-joint candidates: attach
    points, no geometry now).

## 5. Failure cases
| case | handling |
|---|---|
| partial writes, crash, rerun | none possible: no state outside the scene step; content-addressed products unchanged (D) |
| crop border cuts a component | a member or route leaving the region box: the edge is the region edge (clipped_by_region, DECISIONS M). A J1 partner outside the emitted set but inside the box is a declared reject (UNIT_INCOMPLETE) |
| diverge / merge | route-cell partition by nearest centreline from the shared node. The node z is the same for both segments (H: NVDB nodes carry one coordinate; measured in stage 0); coupling makes it exact |
| differing widths (6.80-17.25 m) | union footprint. Connectors interpolate (INFERRED). Attribution overlaps reported per Bru pair |
| height mismatch 2..218 mm (and 609 mm in overlaps) | old M2-c members are all replaced. The new heights come from the coupled fit and are compared with OBSERVATIONS only; the old mismatch is not a criterion. A contradiction above robust rejection rejects the unit. T = 50 mm is never used as an acceptance band inside K |
| stacked members inside K (spiral ramp) | COMPONENT_MULTI_SHEET reject (stage 3); sheet split later |
| unknown source duplicate (420/383: 14 m linear and 167 m2 plan overlap) | not decided. The union owns the area once. Both bridge records list the overlap as shared_with; nothing is dropped |
| two components' approaches meet at grade (node 820769) | no edge (physical-only rule, so K_A and K_B stay separate). Units are processed in sorted order. A later unit's approach treats an accepted unit's approach as foreign level-0: cut + conform under INV-6. Window gate on both |
| edge evidence changes when params change (ext_mm) | edges come from the register at the configured ext_mm. The unit list is reported, and a change in membership shows up as a report diff, never silently |
| unit partially rejectable (one member blocked by a building) | whole unit rejected (INV-1). The register lists the member and the cause |
| pier under contact (379 #3/#7) | INV-7: withdrawn and declared, exact polygon test |
| conform into foreign deck / portal floor / coincident roads | INV-6 conflict codes. The 386/381 case disappears (381 becomes a member). The 374 portal case needs a tunnel road link (declared reject until then) |
| deterministic ordering | sorted members, routes and vertices; fixed IRLS iterations; exact CDT library already used by cut_pass2; integer reports |
| stale IDs when Bru sets change | keys from source identities (section 4). A new NVDB vintage changes geometry, and the provenance vintage changes with it |

## 6. Acceptance criteria (measured on delivered releases; never by weakening)
1. Exact ownership gate OK, Bergen and Rotterdam (authority). The per-unit window gate stays reject-only.
2. Accepted units/Bru before -> after, reported honestly. Today Bergen has 1 of 11 groups. Targets are not criteria:
   K_B after stage 2, K_A after stage 3. Each remaining rejection names a real cause in one register.
3. Landing:
   - validator landing_crosscheck and bridge_carried_road on accepted units: 0 mm at every internal joint sample;
   - shared-vertex test: every internal edge between differently attributed triangles references identical vertex
     indices;
   - sum of feature areas = area of U_K (relative 1e-6).
4. Coverage: the uncovered replaced footprint is <= deck_cover_tol (0.02) per unit.
5. Observations: per route, report rejected_by_source and max residual. No NVDB 3D observation is rejected inside a
   junction zone.
6. Validator category deltas, every subcheck, both directions:
   - expected decreases: landing_crosscheck 12, bridge_carried_road 11 (Bergen, in the complex, M BRG-3);
   - any increase is listed with its cause, never hidden.
7. Determinism: double compile, release digest and every file byte-identical.
8. Regression set (defined now):
   - Nonnekloppen: products byte-identical;
   - Floyfjell: same BRG-3 register (CONTACT, OSM way/375966018);
   - Rotterdam Erasmus and dcd5: same registers;
   - every non-refline product byte-identical in both regions when no unit is accepted;
   - committed region configs untouched: the switch `params.refline_junctions` lives in NEW region files only, the
     INT-3 pattern;
   - test_ref2 + test_brg3 (24) still OK.
9. Fail-first fixtures (each fails under BRG-3, passes after; plus invalid fixtures that must be rejected):
   - two Bru end to end with dz 218 mm;
   - side by side, 2 mm overlap;
   - Y diverge and merge at a shared node;
   - conform into a foreign deck within T;
   - two level-0 roads collapsed by conformance;
   - a pier whose footprint is half under contact;
   - INVALID (must reject): 1 m observed disagreement at a merge (JUNCTION_OBS_CONTRADICTION);
   - INVALID: stacked members > deck_sep inside one component (COMPONENT_MULTI_SHEET).

## 7. Staged plan (sizes are ESTIMATES; BRG-3 said 2-3 rounds; honest total 3-4 rounds)
- **S0. Discovery, report only. Small (about 0.3 round). No geometry change.**
  - units(): joint graph and routes; report units[] with J1/J2 edges, sheet check, per-route node z agreement.
  - Proves the K_A/K_B split, locates the 804742 coincidence (start or end of 376), and measures stacking inside K_A.
  - Byte-identical products are expected; only manifest/report change.
- **S1. Trial defects, in this order. Small-medium (about 0.5-1 round). Existing path, fail-first tests first.**
  1. INV-6 ownership-aware conformance (defects a and b: one predicate). Needed by K_B (376's gate failure) and by
     K_A's portal end (374).
  2. INV-7 pier exact-footprint and contact test (defect c, 379, K_A).
  These change no accepted group today (H, because Nonnekloppen does not trigger them), and that is verified by
  byte comparison.
- **S2. Single-route chained units. Medium (about 0.5-1 round).**
  - K_B as one Road on 805617: sections approach | deck 376 | connector 22 m | deck 377 | approach.
  - Uses the existing grid path. First real acceptance candidate (2 Bru). Gate decides.
  - Conditional (H): the 804742 coincidence seen in 376's single-Bru trial must lie on the 22 m end that the connector
    now owns. If S0 places it on K_B's outer approach, INV-6 only declares it. K_B then needs a real fix there (for
    example, the lower stacked road cut by the upper one's footprint), so a stacked-road design comes before
    acceptance.
- **S3. Multi-route units. Large (about 1.5-2 rounds).**
  - junction.py: coupled fit, core CDT, triangle slab/contact/abutment, attribution, stable keys, unit register.
  - K_A (7 Bru). Its 374 portal end needs the tunnel-road link or stays a declared reject. If so, K_A as a whole stays
    rejected (INV-1), and that is reported, not worked around.
- **S4. Consumers. Small-medium (about 0.5 round).**
  - bridges/group.refline_groups per-route deck_s; release.py parts by member attribution; markings ref_sup by route
    cells.
  - Validators unchanged, deltas reported.
- **Later, NL.** dcd5 / Erasmus as multi-route units over the NWB lines inside the deck fit (could address dcd5's
  483/594 m2 uncovered). Erasmus also needs R2-05 first.

## 8. Detail readiness (DECISIONS V)
- **Sub-feature identity.**
  - Unit, route cell, member attribution, interface (`jc-if`, `jc-node`) and joint (`jc-joint`) are named
    sub-features with source-derived ids. Nested detail (expansion joints, barriers, gore markings, drainage) can
    attach to an interface or joint without new ownership claims.
- **Surface attachment.**
  - Each triangle knows (route, member, kind). Lane tables and markings stay in the route's (s,t) frame on its own
    cells. INT-3's drape-onto-delivered-triangles rule is unchanged.
- **Provenance.**
  - Heights are INFERRED from the coupled fit, with per-route observation statistics.
  - Connector widths are INFERRED (interpolated).
  - Attribution rule `nearest_bru_line` is declared.
  - Lane-to-Bru assignment is UNKNOWN (no kjorefelt in source, M). It is never synthesised.
- **No universal ontology.** These are additive fields on existing features and reports.

## 9. Open questions / risks
- (H) NVDB node z agreement between connected segments, and possible stacking inside K_A: measure in S0 before S3.
- (H) The about 32 m ramp stretch of 804830 between 420 and 386 (no Bru) may be elevated fill or a missing Bru.
  Treated as a connector with clearance-decided level, and declared.
- The 374 end at tunnel 82299002 requires a road link into tunnel_road (not scoped). It may keep K_A rejected after
  S3.
- The CDT core is a second meshing path next to the grid path, accepted to keep Nonnekloppen byte-identical. The
  convergence decision comes after S3 measurements.

## 10. S2 addendum: chained single-route units (Sonnet 5.5, 2026-12-06). Labels: LM local-measured, D deduced, H hypothesis
Evidence (LM, out/brg4s2 harness on the REG-3 Bergen base scene; handoffs/BRG4-S2-1.md, BRG-4-S2-final.md):
- **K_B's two rejections are CORRECT for singleton sites and are preflight verdicts.** 376: FREE_END_AT_FOREIGN_STRUCTURE
  (end, s 571156, blocker 377's deck); 377: FREE_END_AT_FOREIGN_STRUCTURE (start, s 39468, blocker 376). Deck-to-deck at a
  22 m connector needs ONE owner of the whole route (INV-1/INV-3 degenerate case), not a joint model.
- **The 804742 coincidence is created by the truncated end row, not by a lateral road.** Single-Bru 376 with
  reject_free_ends off reproduces DOUBLE_OWNERSHIP 804742-2-7 | 804742-4-11 "steep" (exact gate). Vertex level: the two
  consecutive segments of one road share node 2904296, which lies ON the truncated end row of the 376 approach. Both get that
  vertex conformed to the strip height (9.171 m) while their draped neighbours stay at 7.3-7.8 m (conform edits 1.8 and 3.06 m),
  so each owns a 3 m tall mm-wide sliver wall, and the two walls are coplanar and same-facing. With the connector inside the
  unit the strip runs on through the node, there is no end row there, and the gate is OK, also with the connector at the
  untapered 10.5 m width (LM). So no lateral-neighbour rule is needed for K_B (the "lateral neighbour" of S0 is
  cut by C and conformed like any level-0 feature; INV-6 finds no conflict).
- **Second preflight blocker after unitisation: CARVE_ON_CENTRELINE** (start approach, row 5 col 3, tunnel bore
  82297272#bore). Singleton 376 carves two OFF-centre cells there. In the unit the fit knots move (h = L/n, L 612 -> 843 m) and
  z shifts 9 cm at s = 5..10 m, enough to flip the conservative screening (highest prism vertex vs lowest cell node).

ONE mechanism, S2:
1. **Unit rule** (scene_sites.chain_units; source keys only, no ids). Bru X and Y are JOINED iff X's vegnett continuation
   (the same greedy < 35 deg chain, within ext_mm) reaches Y's near end within 1.5 m and Y runs on in the travel direction,
   and the same holds from Y towards X (mutual). A component is a UNIT iff it is a simple chain (each end joined at most once)
   and no member strip (line +/- Bredde/2) overlaps ANY other candidate Bru strip (> 0.01 m2). Otherwise it is NOT a unit,
   every member stays a single-Bru site and the reason is declared in report.refline.skipped ("not a chain unit: ..."). Bergen: K_B is the
   only unit; 374/379/383/420 are declared (strip overlap, K_A, S3).
2. **One Road per unit.** Line = member cores in route order joined by the vegnett connector, then the usual outward
   continuation. Sections approach | deck | connector (road, level 0) | deck | approach. Site id and feature keys use the
   lowest member key (bru<key>#refline-*), attrs nvdb_bru_members lists all. Heights: ONE fit on one line (INV-3 degenerate case).
   Width: each member's Bredde on its span (OBSERVED), smoothstep over the connector (INFERRED, declared), end widths on the outer
   approaches; max error on member spans reported (1 mm). Lanes: union of the members' lane fractions; the lane table per member span,
   the connector takes the previous member's felt (INFERRED, declared).
3. **Exact centre carve** (Params.exact_centre_carve, integrate.cell_occupied_exact). A CENTRELINE cell flagged by the conservative screen
   is decided on the exact BRG-3 occupancy predicate: on every positive-area overlap piece of the cell triangles and the prism triangle
   (prism - refline + gap) is linear, so its maximum is at a piece vertex; occupied iff >= 0. This only removes problems (never carves more).
4. **Replaces**: the greedy per-Bru chain for unit members; FREE_END between members of a unit (an internal deck-to-deck joint).
   Unchanged: every other rule, the exact gate, Params gates (T, deck_sep, prism_overlap, deck_cover_tol, gap), INV-6/7, singleton sites
   (units OFF = byte-identical: 11 Bergen sites and the full integrate output equal HEAD, LM).
5. **Switch**: refline_sites.units = "chains" only in a NEW region file (bergen_slice1_brg4.json); committed configs untouched.

Failure cases: members joined only by one direction (not a unit); gap > ext_mm (not joined); strips overlap (not a unit, declared); branch at an
end (declared); chain reversal (flip, tested); connector width of unequal members (taper, declared); carve occupied for real (still rejected,
tested); foreign elevated deck on the connector (rejected, tested); key stability (a third unrelated Bru does not change the unit, tested).
Consumers NOT yet adapted (S4): bridges release/records (_no, refline_groups: site key = lowest member only, so the other member's record has no parts,
deck_s spans the connector) and markings ref_sup (chain lists both Bru; segment mapping works). Their validators judge the delivered release.
Next mechanism if the gate had rejected K_B: stacked-road rule (cut the lower level-0 road by the strip WITHOUT conforming where dz is below T), then a
node-coupled multi-route unit (S3). Not needed by the evidence.

## 11. S2b addendum: tunnel-portal start of the K_B unit (Sonnet 5.5, 2026-12-06). Labels LM / D / H
Evidence (LM, handoffs/BRG-4-S2b-final.md). The 6 new portal/marking FAILs of the S2 release (tunnel_cover, portal_steps, portal_cut_closure,
kerb/markings_on_surface, markings_inside_road) all sit at the s=0 end of the unit: the vegnett continuation runs ~7 m INTO the
Floeyfjellstunnelen Sor plan (tunnel_road/bore/portal0). There NVDB Z = 7.1-7.6 m but the DTM samples (25 vs 6 per 5 m, DTM = hill / portal
headwall, 13.9-14.6 m) win the unit fit: z(0)=14.36, 30% grade to z(20)=8.0, the approach surface crosses the bore roof (12.1 m).
ONE mechanism: **an outward continuation ends where its centreline enters a tunnel feature plan** (scene_sites.tunnel_plan_union / trim_at_tunnels;
the member core is never cut; z interpolated, not invented). Switch refline_sites.trim_at_tunnels (new region bergen_slice1_brg4b.json only;
default off = default path unchanged, signature compare of the 11 Bergen sites identical to HEAD, LM). Result: start z 7.52, tunnel cover min 2.22 m,
those 6 FAILs gone, failing subchecks 32 -> 28 (26 at REG-3). NOT fixed: neighbour-road cliffs at approach ends (section 11 of the handoff).

## 12. S4 addendum: markings consumer for chain units (Sonnet 5.5, 2026-12-07). Labels LM / D
Evidence (LM, S2b release 88ce3587). All 5 markings_overlap pairs are END-TO-START overlaps (0.08-0.4 m long, 6-220 cm2) at the shared
nodes of consecutive NVDB segments 805617-11..15 on the K_B route. Each segment paints in its OWN reference frame; their end headings differ
by 0.2-3 deg, so the offset lines of the two frames cross on the inner side. The unit gave them one continuous carrier (REG-3 had no road
there). ref_sup (every route segment is supported by all approach/deck features of its unit) is unchanged and correct.

Invariant: **on a unit's surface every plan point is painted from at most one route segment's frame.**
ONE mechanism (markings/release.py, route cells): where two segments of one unit route share an NVDB node and one continues the other
(< 35 deg, the chain rule), the plane through the node, normal to the bisector of the two end headings, separates their cells. Each
segment's corridor ends where its cross-section (both edges) reaches that plane minus JOINT_MARGIN_M = 0.02 m; the exact end station is
solved and inserted (no 0.5 m station quantisation). Only stations within JOINT_REACH_M of that end are judged (a segment looping back is
untouched). Identity (road keys, marking_id rule, dash phase origin, lane tables) is unchanged; no geometry or tolerance changes.
Active ONLY for report.refline.groups with properties.unit: units off = identical markings bytes.
Replaces: nothing for single-Bru groups or ordinary joints; for unit routes, the implicit "frames never overlap" assumption.
Failure cases: segment digitised against the route (node matched by id, headings taken outward/inward per end); non-continuing branch
(not partitioned, junction zones as before); fork with two continuations (each pair cut, the two branches are NOT partitioned against each
other, declared); segment shorter than the cut (no interval, existing "none:no-valid-interval" state); paint gap at a joint of about
2 x (|t| tan(angle/2) + margin) (declared, not bridged).
Acceptance: unit-route markings_overlap findings 0; no new validator finding; default markings bytes unchanged; double derivation identical.
Not part of S4 here: bridges release/records for the second member (separate consumer).
