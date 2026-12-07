# VALIDATOR TRIAGE (QUAL-1, 2026-12-07)

Scope: every FAILING validator subcheck of the REG-4 releases (HEAD 76471b0; Bergen 3caa2ab6..., Rotterdam
da5521ef...; reports `out/reg4/raw/{ber,rot}_reg4_validate.validate_report.json`). Bergen 26, Rotterdam 22.
Root causes were checked by inspecting the offending features in the delivered geometry (collision mesh + features),
not by subcheck name. Coordinates are local frame metres (x east, y north), as in docs/SLOPE_ANALYSIS_BERGEN.md.
Severity S1..S4 is the VAL-2 triage rubric (docs/VALIDATION_REGISTER_INT1.md section 2; ESTIMATE). It orders work
and never turns a FAIL into a pass. No validator, policy or threshold was changed.

Labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS.
Root-cause classes, as requested: **TERR-3** (needs the parked road/terrain height mechanism, including bridge work
that BRG-4b deferred to it) | **COMPILER** (independent compiler bug or gap) | **DATA** (data limitation) |
**ARTEFACT** (the validator is wrong; evidence and counterexample given).

## 1. All failing subchecks

n = the report's n_findings (some lists are capped at 200). "Root" points to section 2.

| # | subcheck | Bergen n / sev | Rotterdam n / sev | root (section 2) |
|---|---|---|---|---|
| 1 | coverage.ground_holes | 1109 / S2 | 499 / S2 | A1 ARTEFACT: Bergen 1092, Rotterdam 494. Rest: Bergen 17 in B1, Rotterdam 1.66 m2 C1 (**fixed**), 3 in B2, 1 tiny |
| 2 | coverage.ground_under_elevated | 37 / S3 | 19 / S2 | B1 (Bergen) / B2 (Rotterdam) |
| 3 | coverage.road_surface_holes | 1 / S3 | 72 / S3 | Bergen B1. Rotterdam: A1 ARTEFACT (68 of 72 checked) |
| 4 | continuity.bridge_end_steps | 15 / S1 | 54 / S1 | B1 / B2 |
| 5 | continuity.road_road_steps | 14 / S3 | 4 / S3 | T1 TERR-3 |
| 6 | continuity.elevated_internal_steps | 4 / S1 | 17 / S3 | B1 / B2 |
| 7 | continuity.bridge_ends | 8 / S1 | 6 / S1 | B1 / B2 |
| 8 | continuity.centreline_profile | - | 54 / S3 | B2 (17 in the bridge zone) + D3 (rest, not fully verified) |
| 9 | clearance.road_headroom | 25 / S1 | 2 / S1 | B1 / B2 |
| 10 | clearance.bridge_support | 11 / S2 | - | B1 (10 rejected bridges) + C3 (Floyfjell sor) |
| 11 | clearance.bridge_support_observation_gap | 6 / S2 | - | D2 DATA (+ B1) |
| 12 | clearance.bridge_carried_road | 11 / S2 | - | C4 COMPILER gap (representation) |
| 13 | ground_contact.buildings_ground | 1 / S3 | 4 / S3 | C5 COMPILER (low value) |
| 14 | connectivity.drivable_graph | 1 / S1 | - | C3 (Floyfjell sor) |
| 15 | connectivity.elevated_dead_ends | 3 / S2 | - | B1 + C3 |
| 16 | connectivity.drivable_slope | 208 / S1 | 142 / S2 | T1 TERR-3 (Bergen 41 of 200 listed in bridge zones: B1) |
| 17 | wall_closure.elevated_edge_closure | 11 / S2 | 19 / S2 | B1 / B2 |
| 18 | wall_closure.bank_closure | 4 / S2 | - | B1 (3) + T1 (1) |
| 19 | wall_closure.overhang_edge_closure | 20 / S2 | 6 / S2 | B1 / B2 |
| 20 | wall_closure.step_edge_closure | 8 / S2 | 11 / S2 | B1 (6) + T1 (2) / B2 |
| 21 | wall_closure.void_edges | 5 / S3 | 1 / S3 | B1 / B2 |
| 22 | source_fidelity.road_vs_source | 80 / S3 | - | A2 ARTEFACT (3 segments, 891 m2 "beyond reach") + D1 DATA (Gangfelt) |
| 23 | source_fidelity.domain_coverage | 30 / S4 | 30 / S4 | A1 ARTEFACT (Bergen 30 of 30, Rotterdam 26 of 30) |
| 24 | source_fidelity.building_vs_source | - | 1 / S4 | C6 COMPILER scope (elevated pand, declared) |
| 25 | source_fidelity.pier_vs_source | - | 1 / S4 | C1 + D4 DATA (pier with no deck above it) |
| 26 | landing_crosscheck.landing_steps | 12 / S1 | - | B1 |
| 27 | markings.markings_inside_road | 1 / S4 | 5 / S4 | C7 COMPILER (markings, not verified in depth) |
| 28 | markings.markings_direction | 1 / S4 | - | C7 |
| 29 | markings.markings_continuity | 1 / S4 | - | C7 |
| 30 | markings.markings_overlap | - | 2 / S4 | C7 |
| 31 | geometry.manifold_edges | - | 2 / S3 | B2 (both in the Erasmusbrug zone; pand 2534 under-deck split parts, one pier) |
| 32 | geometry.orientation_consistency | - | 1 / S3 | B2 (Erasmusbrug deck 1779) |

Bergen: 26 FAIL. Rotterdam: 22 FAIL. Plus NOT_CHECKED subchecks, which are not counted here: Bergen
elevated_edge_steps (16) and portal_cut_edge_steps (13), Rotterdam elevated_edge_steps (50). They are measured only
and are judged through wall_closure.

Spatial attribution (LOCAL-MEASURED): a finding is "in the bridge zone" if its location lies within 30 m of any
level >= 1 surface. Bergen: every listed finding of bridge_end_steps, elevated_internal_steps, road_headroom,
bridge_support, its observation_gap, elevated_edge_closure, overhang_edge_closure, void_edges and landing_steps is in
the zone. So are 3 of 4 bank_closure and 6 of 8 step_edge_closure findings. Rotterdam: the same holds for
bridge_end_steps, elevated_internal_steps, road_headroom, ground_under_elevated, every wall_closure finding,
manifold_edges and orientation_consistency.

## 2. Root-cause groups

### A1 ARTEFACT: plumb walls in a tangent-plane frame read as ground holes (ground_holes, road_surface_holes, domain_coverage)
- LOCAL-MEASURED: Bergen 1143 level-0 interior rings are >= 1 cm2. Of these, 1111 have an inscribed radius < 1 mm and
  18 more < 5 mm. Rotterdam: 416 < 1 mm and 90 < 5 mm out of 516. Over these slivers, 99.7 % (Bergen) and 99.98 %
  (Rotterdam) of the area is the plan projection of wall triangles. The validator counts a triangle as a wall when
  it is within 1 degree of vertical, and it excludes walls from the plan cover. Nearly all of this area is under
  building walls: 5.50 of 5.56 m2 in Bergen and 7.45 of 7.65 m2 in Rotterdam. The rest is bank_wall, pier and
  portal walls.
- LOCAL-MEASURED: the walls lean by 0.002 degrees (p50; max 0.023 degrees in Bergen). Over 67,872 Bergen building wall
  triangles, the lean matches a plumb line in a tangent-plane ENU frame, n_z = -(n_h . r)/R_earth, with
  correlation 0.989 and median relative error 0.8 %. In Rotterdam the median relative error over 83,622 triangles is
  0.5 %. Walls on the side of a building that faces the frame origin lean inward, and their roof outline lies up to
  H*d/R inside the base outline: 0.9 mm for a 25 m wall 230 m from the origin. That plan strip is the "hole". In 3D
  the strip is covered by the wall, which runs from the shared terrain edge to the roof edge. No surface is missing.
- After excluding the strips that a wall covers, the validator's 1109 / 499 failing holes reduce to 17 real holes in
  Bergen (0.707 m2) and 5 in Rotterdam (2.82 m2). My recount reproduces the validator's totals exactly.
- road_surface_holes in Rotterdam: of the 72 findings, 68 can be matched to a hole. All 68 are covered by building
  walls (67) or a pier wall (1): 0.2684 of 0.2685 m2. domain_coverage: every one of the 30 listed Bergen pieces lies
  against a building wall. In Rotterdam, 22 lie against building walls, 4 against bank walls and 4 are unexplained
  (0.07-5 mm wide).
- Counterexample: a closed building that is plumb 250 m east of the origin, 20 m high and 10 m x 10 m, on terrain cut
  exactly along its base ring. `coverage.run` returns ground_holes FAIL with 1 hole of 0.00785 m2. That equals
  H*d/R x 10 m = 0.00785 m2, and the scene has no physical gap. The script is out/qual1/scripts/cex.py (see handoffs/QUAL-1-final.md).
- The check is wrong (DEDUCED) because decision O ("no owned surface at any level") is evaluated over up-facing,
  non-vertical triangles only. A wall that covers the strip is an owned surface. Building the walls vertical in ENU
  instead would make them non-plumb (a 3.5e-5 slope), so it is not a compiler fix. Suggested validator change, for
  the validator owner, not made: count the plan projection of near-vertical triangles as cover when their lower edge is
  shared with the rim. Do not raise hole_floor_m2, because that would also hide real small holes.

### A2 ARTEFACT: NVDB height sentinel not masked in road_vs_source (Bergen)
- LOCAL-MEASURED: NVDB writes z = -999999 when a height is unknown. `fidelity._bergen_roads` passes
  `np.nan_to_num(z)` to `ToFrame.enu`, so the sentinel goes through as h = -1e6 m. 3 of 922 segments carry it, all
  three Lungegardskaien 3027353-{1,2,3}-3. Through the validator's own ToFrame, one sentinel vertex moves 50.1 m in
  plan (|xy| 320 m). The delivered road polygons sit 42-47 m from the shifted "source" line. The compiler already
  handles the sentinel (attribute src_z_sentinel=1).
- Recomputed with the sentinel replaced by NaN, which the validator then maps to 0 as intended (validator code
  unchanged): uncovered centreline drops from 607.5 to 416.9 m and road_area_beyond_reach from 891.1 to **0.0** m2.
  Enkel bilveg cover rises from 0.986 to 0.997. The subcheck still FAILs, on D1.
- Counterexample: the first vertex of segment 3027353-3-3, transformed through the validator's ToFrame with
  h = -999999, lies 50.13 m in plan from the same vertex with h = 2 (|xy| 320 m).

### T1 TERR-3: road surface draped on terrain with no road profile
- drivable_slope (Bergen 208, 18.55 % of drivable area over 0.15; Rotterdam 142, 0.73 %): see
  docs/SLOPE_ANALYSIS_BERGEN.md and REG-4 (LOCAL-MEASURED, unchanged since REG-3).
- road_road_steps: in both regions these are grade breaks only. joints_over_step is 0, and the maximum step is
  8.3 mm (Bergen) and 0.04 mm (Rotterdam). Draped roads inherit DTM breaks. This is the mechanism TERR-3 owns.
- Bergen bank_closure (1 of 4) and step_edge_closure (2 of 8) findings outside bridge zones: road/terrain edges on
  steep ground (DEDUCED from location and class).

### B1 Bergen bridges: 10 rejected NVDB bridges (Nygardstangen group + Floyfjell sor) (TERR-3, via BRG-4b)
- LOCAL-MEASURED: the features in these findings are the bridge_structure decks 3079, 3084, 3093, 3104, 3112, 3119,
  3122, 3123 and 3127 (Nygardstangen V, Viad H, viad V, III, IV, II V/H, I V/H). REG-4 lists all of them as rejected
  refline groups. The one accepted group (Nonnekloppen, 3129/3130/3133) appears only in bridge_support.
- BRG-4b (BACKLOG, handoffs/BRG-4-S2b-final.md) deferred this group to TERR-3. Its finding: the neighbour roads of
  the unit conform only at their boundary vertices, which leaves 0.85-3 m steps. The cause is the absence of one
  authoritative road-versus-terrain height mechanism. Covers bridge_end_steps, elevated_internal_steps, bridge_ends,
  road_headroom, landing_steps, elevated_edge_closure, overhang/step/bank/void closure in the zone,
  ground_under_elevated, Bergen road_surface_holes (deck 3127), elevated_dead_ends and 17 real ground holes
  (0.707 m2, road/terrain around the landings).

### B2 Rotterdam Erasmusbrug: rejected refline group (COMPILER, BRG-3/REF-3; not chosen)
- LOCAL-MEASURED: the manifest reports the group as rejected with DECK_FOOTPRINT_NOT_OWNED x9 / x31 and
  CONTACT_OVER_LEVEL0_PRISM. The emitted deck is therefore the unintegrated M2-c deck clamp (deck 1779).
- Covers bridge_end_steps (54), elevated_internal_steps (17), bridge_ends (6), road_headroom (2),
  ground_under_elevated (19), all wall_closure findings, manifold_edges, orientation_consistency, 17 of 54
  centreline_profile, and 3 real ground holes (0.87 + 0.15 + 0.14 m2).
- It does not obviously need TERR-3, but it is a multi-round bridge integration problem (BRG-3 and REF-3), not one
  bug.

### C1 COMPILER (FIXED here): a dropped pier left its footprint unowned
- LOCAL-MEASURED: BGT pijler G0599.16fd016ff3ab... has relatieveHoogteligging >= 1. M2-b turns it into a level-0
  pier with precedence -1, so it cut pand 2534 in the level-0 partition. compose() then dropped it
  (pier_no_headroom: no deck lies over it, so the 1 m default stub fails the step rule). Nothing re-owned its faces.
  The result is a 1.66 m2 shaft through the pand with no surface at any level. It is the largest no-surface hole in
  both regions. See section 3.

### C3 COMPILER: Floyfjell sor (272321285), refline rejected CONTACT_OVER_LEVEL0_PRISM
- It is an isolated elevated component with no traversable joint (drivable_graph), 0 piers over a 15.5 m span
  against a declared 9.4 m (bridge_support, measured_structural_defect), and 1 exit (elevated_dead_ends). Owner:
  BRG-3. Not verified further.

### C4 COMPILER gap: Bergen has no carried road on bridges (bridge_carried_road 11/11)
- LOCAL-MEASURED: carried_road_share is 0.0 for all 11 bridges, including the accepted Nonnekloppen. The Bergen
  scene emits the deck top as bridge_structure (a TRAVEL class) and never emits a level >= 1
  road/footway/deck_surface. The validator requires a carried surface. The travel surface exists; the semantics and
  lanes do not. Owner: INT-3/BRG-2.

### C5 COMPILER (low value): buildings "sunk" 0.80-1.03 m
- LOCAL-MEASURED: the base is the minimum of the field along the footprint ring. The validator's ground is the
  delivered neighbour surface, and in Rotterdam only 8 of 30 to 230 of 285 probes find ground. Walls are embedded,
  not floating, so there is no physical gap (DEDUCED). The exact cause per building was not isolated.

### C6 COMPILER scope: Rotterdam pand at relatieveHoogteligging 2 (29 m2) is not modelled (declared skip)

### C7 COMPILER: markings at junction approaches (visual only, not verified in depth)
- Bergen: one edge line lies 2477 mm2 outside the road, and one edge line has a 34.5 mm side offset and does not span
  4.5 m of its s-range. Rotterdam: 5 edge lines lie 2027-16766 mm2 outside the road. Two pairs of 1.5-5 m edge-line
  pieces overlap (3516 and 1396 mm2). These come from three OSM ways whose edge lines fall on one BGT wegdeel
  (s 8.5-13.5 m). DEDUCED: junction trimming between ways.

### D1 DATA: Bergen pedestrian crossings (Gangfelt) 57 % covered
- The compiler drops Gangfelt surfaces by design (crossings are markings; 122 dropped). 68 of the remaining
  road_vs_source findings are 8 m crossings. 44 of their representative points lie on terrain between the ESTIMATE
  carriageway polygon (lanes x 3.25 m) and the sidewalk polygon. Bergen has no observed widths (TERR-3-W).

### D2 DATA: bridge_support_observation_gap (Bergen 6)
- The check's own cause field is observation_unavailable. NVDB Bru carries no pier positions, and the inferred
  candidates are blocked by roads, buildings or cuts. All six are rejected B1 bridges.

### D3 DATA (DEDUCED, not verified): Rotterdam centreline_profile outside bridges (37 of 54)
- NWB centrelines are offset from, or run off, the BGT road surface: 24 lines have samples off the surface, and 3 are
  offset more than 0.30 m (max 1.0 m, the cyclist line on the Erasmusbrug). This needs per-line inspection before
  any decision.

### D4 DATA: the dropped pier itself (pier_vs_source)
- No surface at any level lies above the pier footprint in the delivered scene (LOCAL-MEASURED), so the compiler has
  nothing for it to carry. The finding remains after the fix. That is honest: the pier is not built.

## 3. Fix made: C1 (a dropped level-0 structure must hand its faces on)
Design note (invariant-first):
- Invariant: every level-0 arrangement face is emitted by exactly one owner. The owner is a draped piece, a planned
  structure, or the unowned remainder, which is emitted as ground_unclassified.
- One mechanism: `SceneBuilder._plan_level0_structures` plans piers first. Each dropped pier is removed from level 0
  by `_release_level0`, which hands every face to the next owner under the partition's own rule
  (`meshing._membership`: the lowest-rank source covering more than half the face) among the remaining pieces in
  precedence order, or else to the unowned remainder. Faces are moved unchanged, so boundary vertices stay shared.
  Buildings are planned after the release, on their final footprint. This replaces the inline plan loop, which left
  the faces orphaned.
- Owners and readers: the partition (Piece.faces/geom/src/trimmed_m2), building planning (`_plan_building`, bands,
  `_wall_levels`), emission (draped faces, flat roofs, walls), ground_unclassified (`unowned[0]` and `_unowned`),
  shore (`water_union` and `set_shore`, recomputed only when released faces reach water or a draped non-water
  receiver next to water), and bank walls (`pier_union`, now built from emitted piers only). Recorded in
  manifest scene.report.released_level0.
- Failure cases considered: no lower source, so the faces go to the unowned remainder (test). Overlapping lower
  sources: the lower rank wins (test). A water receiver: the water outline and shore are recomputed (test). No drop:
  nothing changes (test). The receiver building is planned on its final ring, so no wall level remains on the
  vanished ring (test). Determinism: order-independent membership plus fixed level-0 order.
- Residuals, not handled: (1) deck clamps computed before compose() use the shore set from before a release. That
  matters only if a released face reaches a non-water draped receiver next to water; it does not occur in either
  region. (2) building_no_admissible_top drops (0 in both regions) still do not release their faces. A building
  receiver would be stale for already-planned piers, so this needs a precedence-aware second pass.
- Fail-first: compiler/tests/test_qual1.py. With the pre-fix behaviour simulated (`_release_level0` as a no-op, the
  dropped pier left in level 0 unplanned), 5 of 6 tests fail: the region is not covered (196 of 200 m2) and wall
  levels sit on the vanished ring. With the fix, 6 of 6 pass. test_m1_fix, test_edge1, test_m3t3, test_detail1 and
  test_perf2 still pass.
- Real data: see section 4.

## 4. Before/after on real data
LOCAL-MEASURED, out/qual1/ (frozen code = a8d678c + this scene.py diff; compiler code otherwise equal to REG-4's 76471b0;
one run, heavy lock, nice 19, 1 thread). Rotterdam release 4c24b06d... (REG-4 da5521ef...).
- Product bytes: assets.glb, instances.arrow, ledger.json and materials.json are identical. features.arrow,
  collision.o3col and visual.glb differ in exactly ONE feature, pand 2534 (G0599.16fd017228dc...): 1029 -> 982
  triangles, trimmed_mm2 54795418 -> 53135640, and its observation id. provenance.json differs only in that feature's
  observation. ownership.json differs only in the stats of its stack (pieces 261 -> 245, triangles -47).
  bridges.json and markings.json differ only in their input digests. In the manifest: code digests,
  scene.report.released_level0 (new: pier G0599.16fd016ff3ab... 1659778 mm2 -> pand 2534) and the pand's
  building_split_under_deck area (+1659778 mm2). The other 5233 features are byte-identical.
- Validator: overall FAIL -> FAIL, 22 -> 22 failing subchecks. ground_holes 499 -> 498, no-surface area
  10.453 -> 8.793 m2, largest hole 1.660 -> 0.909 m2. building_vs_source delivered +1.66 m2 (class IoU
  0.995135 -> 0.995147). pier_vs_source is unchanged (D4). No other subcheck changed status, count or measure.
- Cost: compile 756 s wall, 737 s CPU, 2.72 GB RSS (REG-4: 745 / 726 / 2.72). Validate 80 s.
- Bergen: Bergen does not use this code path (NorwaySceneBuilder has its own compose). The 2-thread build (as REG-4) is sha256-identical to REG-4 in all 11 product files except manifest.json (code digests only). The validator gives 26 -> 26 FAIL with identical statuses, counts and measures. Compile 160 s, 1.79 GB.
- NEW finding (LOCAL-MEASURED, not caused by this change): Bergen markings.json depends on the BLAS/OMP thread count. At 1 thread, 868 runs_q integers differ from the 2-thread build by exactly 1 quantum (2^-17 m), and every surface product is identical. Rotterdam markings coordinates are thread-independent in this pair of runs. This is a determinism-contract defect in the markings drape (owner: MARK/RUST determinism). Root cause not isolated.
