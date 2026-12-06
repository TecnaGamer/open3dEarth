# BRG-4-S0 discovery report (Sonnet 5.5, 2026-12-05). Report only; no code, config or product touched.
Method: read-only `python -I -B` passes (nice 19, one thread) over /home/tecnagamer/open3dearth-data/raw/nvdb/bergen_slice1
(veglenkesekvenser_segmentert.json, vegobjekter_60_bru.json) plus out/brg3/diag/bergen_diag_new.json, and a code read.
No compile was run (out/int3/ber_ab does not exist; nothing needed it). ~17 tool calls. Labels: M = LOCAL-MEASURED,
D = DEDUCED, H = HYPOTHESIS.

## 1. Where the K_B road-coincidence defect is (and which stage owns it)
Facts (M):
- diag D_conflicts_ignored/C_free_ends_allowed for 376: window gate rejects with DOUBLE_OWNERSHIP, owners
  `no.nvdb.vegnett|804742-2-7` and `...|804742-4-11`, geometry "steep". Both owners are consecutive segments of the SAME
  road (shared node 2904296). 377 alone (trial C/D) is accepted: the defect is on 376's END side only.
- 376 approach end truncated at s=571156 (deck end 549656 + 21.5 m; blocker = 377 at min_dz 19 mm). That 21.5 m is the
  connector 805617-12-14 (21.29 m, nodes 2906761 -> 2906755), preceded by 805617-11-14 (34 m, 820642 -> 2906761).
- 804742 branches off 805617 at node 820642 (z 10.207, one coordinate for both: all 728 nodes in the slice have a single
  coordinate, spread 0.000 m, so node z agreement is exact, M). 804742-1-7 (12 m) is coincident with 805617-10/11-14
  at its start; 804742-2-7 (22.9 m, z 9.81->9.11) and 804742-4-11 (34.9 m, z 9.11->8.11) then run PARALLEL to
  805617-11-14/-12-14 (z 10.2->8.7) at a plan distance of 3.9-5.7 m (min 5.7 m along 12-14), dz about 0 +/- 0.1 m, and
  7.8-10 m from 805617-13-14 (377's first approach). So 804742 is a lateral neighbour carriageway at the same level,
  not a duplicate of 805617.
- 376 Bredde 10.5 -> half width 5.25 m; the 804742 centreline is 5.7 m away. Any road width of 804742 > 0.9 m puts its
  level-0 footprint under the 376 approach strip / contact region on exactly the 21.5 m connector stretch.
Deduction (D, not run): the cut/conform step (cut_pass2 + Conformer) clips both 804742 segments by C and conforms
their boundary vertices onto the strip edge z; the two clipped pieces then share corner geometry at node 2904296 at
the same height as the strip, which the exact gate reads as two owners on one steep surface. Confirming the exact
vertex needs one single-Bru trial of 376 with a debug dump; NOT run (load ~12, no compile authorised).
Owner: the coincidence sits on the 22 m connector that S2 assigns to K_B, so the design's S2 hypothesis holds
(the defect is NOT on K_B's outer approach). BUT S2 only makes the connector part of the unit; it does not remove the
neighbour. Required order:
1. S1 INV-6 (ownership-aware conformance) DECLARES it (CONFORM_INTO_FOREIGN/CONFORM_COLLAPSES_STACK) instead of the
   anonymous gate failure.
2. A real fix needs lateral-neighbour handling at S2 (carve/cut 804742 by the strip WITHOUT conforming it where it is a
   level-0 carriageway at the same z, or a stacked-road rule). That is a design addition: S2 must not claim acceptance
   of K_B on INV-6 alone. Flag to coordinator: S2 scope is bigger than the note says (H on size).
Also noted (M): 376's greedy chain is `+805617-12-14,+805617-13-14,-805617-10-14,-805617-9-14`, i.e. it crosses
377's own deck (13-14), and 377's chain runs back through 12-14/11-14/10-14. S2's node-based K_B route replaces both.

## 2. K_A / K_B membership and meeting nodes (M, NVDB stedfesting)
- K_A (7 Bru): 214 on 804832 [0.82810,0.97368]; 374 on 805616 [0.27281,0.32018]; 379 on 805616 [0.25357,0.27281];
  381 on 804835 [0.26996,0.52177]; 383 on 805616 [0.24876,0.25371]; 386 on 804830 [0.17069,0.44039];
  420 on 805616 [0.24518,0.25019]. Widths 6.8-17.25 m. Matches design note section 0.
- K_B (2 Bru): 376 on 805617 [0.83797,0.93906] (two stedfesting lines, split at 0.93220), 377 on 805617
  [0.94362,0.98733]. Gap = segment 805617-12-14 exactly (0.93926->0.94367, 21.29 m, nodes 2906761 -> 2906755).
- No kjorefelt in any stedfesting (all []): lane-to-Bru is UNKNOWN, as the note states.
- Shared NVDB nodes inside members: only 383/420 share 820647 (the diverge node of 804830; also inside both).
  820498 (merge of 804832, seg 805616-23/24-12) lies in 379. 820642 (z 10.207) is inside 376 and is the start of 804742.
- Meeting node K_A/K_B: 820769 (-31528.9, 6733131.3, z 8.307) touches 805616-17-13, 805616-18-14, 804835-6-9 and
  805617-16-9. Route distance to it: 377 end 61.05 m (D from segment lengths), 420 start about 46 m on 805616,
  381 end 118.9 m on 804835. So K_A and K_B meet at-grade at 820769, 61 m (>= 46 m) from the nearest members; the physical-only
  edge rule keeps them separate, as designed. Node-distance rule at 60 m would indeed be 1 m from flipping (377).
- Node z: 0 spread over all 728 nodes (M), so hypothesis "NVDB nodes carry one coordinate" is CONFIRMED for this slice.
  Whether member Bru lines agree with node z at joints, and stacking inside K_A, are NOT yet measured (needs the
  S0 units() run on built geometry; see section 5).

## 3. Readers/writers of bridge groups that S1-S4 touch
Writers:
- compiler/real/refline/scene_sites.py `no_sites` (l.61-178): one Site per Bru; greedy < 35 deg / 60 m chain
  (`extend`, l.78-110); lane/width/obs/fit; `replace` and `piers` sets. S0/S2/S3 add `units()` here; S2 changes chain
  logic for K_B (node topology). `nl_sites` (l.186) later for NL.
- compiler/real/refline/integrate.py: `Site` (l.118), `Params` (l.133), `occupies/prism_index/truncate_approaches`
  (l.156-220), `carve_*` (221-288), `mesh_group` (289), `Conformer` (422) + `cut_pass1/2` (464/525) + `Canon` +
  `insert_on_boundary` (584), `conflicts` (638, register codes), `group_features` (716, feature keys
  `<site>#refline-<kind>-<s_mm>`, `#refline-abutment-<s_mm>`, attrs refline_kind/refline_site), `replan_pier` (816),
  `replan_band` (785), `window_gate` (835), `integrate` (854-1068: loop per Site; reports groups[]/rejected[]).
  INV-6 changes Conformer/cut_pass2 call site (l.~940-960); INV-7 changes replan_pier + pier loop (l.~914-925).
- compiler/real/scene_refline.py (switch `params.refline_decks`, step table, code digest) and pipeline_real.py l.98,
  247, 268 (digest keys): any new refline module/file must be in `refline_code_digest` (dir hash) - it is, by directory.
- compiler/real/scene_no.py `build_piers` (l.464): the INFERRED pier placement rule (elevated only); read by INV-7 as
  premise, NOT changed.
Readers:
- compiler/real/bridges/group.py `refline_groups` (l.74): group dict -> {site, chain, road_id, deck_s from feature names
  via regex `_DECK/_NEXT`}. S4 changes deck_s to per-route and reads units[].
- compiler/real/bridges/release.py l.117-126: parts by key `bru<id>#refline-*`; `brg2.refline_group = {site, chain}`.
- compiler/real/bridges/real.py l.196-215: loads ref2 manifest report.refline, calls refline_groups, makes
  `brg2:refline:<site>` records (extra refline_chain).
- compiler/real/markings/release.py l.356-367 `ref_sup`: features with attrs refline_site + refline_kind in
  (approach, deck); chain segments from properties.chain and bref overlap. markings/proto.py only imports RefLine/Datum.
- compiler/real/refline/sites.py (older REF-1 prototype; feature ids `refline-<tag>-...`, l.340-449): not on the
  BRG-4 path; confirm unaffected.
- Validators (not edited): ownership_exact, landing_crosscheck, bridge_carried_road, bridge_records, markings,
  coverage, closure. Tests that pin report shape: tests/test_ref2.py, test_brg3.py (24), test_brg1/2.py,
  test_int3.py (reads refline groups for records), test_mark*.py.
Unchanged-by-design: report.refline.groups[]/rejected[] keep their shape for single-route units; units[] is additive.

## 4. Fail-first test plans (new file compiler/tests/test_brg4.py; reuse test_brg3 helpers _road/_terrain/_box/_run)
Note: the coordinator wrote "ground-snap rule". No document uses that term; I read it as INV-6, the conform ("snap")
of a level-0 boundary vertex onto the refline edge, made ownership-aware. If something else was meant, tell me.

### 4a. Ground-snap (INV-6) rule
Add `Params.conform_ownership` (default off in the red phase = current behaviour); each test is red with it off.
Default for the new behaviour is switched on only after Nonnekloppen byte-identity is shown (section 5).
1. `conform_into_foreign_deck` (defect a, 386/381): road with deck [60,140], a second elevated deck plate
   (_deck_plate) stacked in plan within T=50 mm of a level-0 road strip edge. Old: gate DOUBLE_OWNERSHIP at window gate
   (assert code). New: rejected earlier with CONFORM_INTO_FOREIGN naming the foreign feature; assert the gate is never
   reached (no GATE_WINDOW in conflict_codes).
2. `conform_into_portal_floor` (defect b, 374): same with a tunnel_portal-class prism whose top is within the band.
3. `conform_collapses_stack` (376/804742): two level-0 roads (_box, level 0) at the same z, side by side, whose
   boundary vertices at a shared canonical corner would conform onto one edge. Old: GATE_WINDOW DOUBLE_OWNERSHIP
   steep. New: CONFORM_COLLAPSES_STACK, register names both owners.
4. `snap_unique_owner_ok`: single level-0 road at the strip end (the Nonnekloppen case): accepted, conformed vertices
   count identical to OLD (compare report conformed_vertices and every vertex byte-wise).
5. `snap_adjacent_corner_not_competing`: two level-0 features that only share a Canon corner (no positive-area plan
   overlap): accepted; assert they are not flagged (positive-area test, not touch).
6. `snap_band_limits`: foreign surface at +T+1 mm (outside band): accepted; at +T-1 mm: conflict. Band
   [z_conf - T, z_conf + T] U [old z, z_conf], T read from the gate policy (assert no new constant: patch policy T to
   20 mm and see the boundary move).
7. INVALID (must reject): a level-0 vertex whose conform edit would exceed the band AND leave a stack; must give
   a conflict code, never silently accept.
8. Determinism: run twice, identical codes/vertices. Regression: all test_brg3 (24) and test_ref2 pass unchanged.

### 4b. Pier rule (INV-7)
Fixtures on a `_road` whose deck is elevated, plus a pier built like scene_no.build_piers output
(cls bridge_pier, in site.piers):
1. `pier_half_under_contact` (379 #3/#7): pier top polygon straddles the deck/approach contact region C with positive
   area. Old (5-sample bearing, replan_pier l.816): pier kept, refline deck vs pier flat DOUBLE_OWNERSHIP at the
   gate (assert) or a head computed from few samples. New: pier withdrawn, declared `pier_under_contact`
   in report.refline.groups[].piers.dropped (key), feature removed from output and from site.piers bookkeeping.
2. `pier_fully_under_slab_ok`: pier wholly under slab, same as old result byte-for-byte on a polygon where the 5-sample
   min equals the exact min.
3. `pier_exact_min_underside`: underside with a dip (single underside vertex) inside the pier polygon but between the
   5 sample points. Old head too high (assert head > floor_mm(min) - gap, i.e. pier pokes through). New: head =
   floor_mm(min over exact footprint polygon incl. every underside vertex inside) - gap. Assert the gate passes.
4. `pier_touch_only_edge`: polygon touching C along an edge only (zero area): NOT withdrawn (positive-area test).
5. `pier_no_underside` / `pier_too_short`: existing codes unchanged.
6. INVALID: contact region overlapping a pier but pier not in site.piers (foreign pier): not touched, left to the gate.
7. Regression: Nonnekloppen pier counts (`piers.replanned`) identical; test_ref2/test_brg3 unchanged.

### 4c. K_B diagnostic (S2 precondition, fail-first)
Synthetic: two decks on one road (22 m gap) + parallel level-0 road 5.7 m off at the same z. Must assert the
chosen S2 behaviour for the lateral neighbour (declared cut without conform, or declared reject), not accept silently.

## 5. What S0 still needs that this report did NOT do
- units() report on built geometry (stacking inside K_A; Bru-line z vs node z at joints; sheet check). Needs the
  scene step run once (a compile under `flock /tmp/o3e-heavy.lock`); not done here (load ~12; the task said prefer
  reuse - no reusable build with refline report found in out/int3/ber_ab, which does not exist).
- Single-Bru 376 trial with vertex dump to confirm the 804742 deduction in section 1.
- Nonnekloppen byte-identity baseline hash (must exist before S1 flips defaults).

## Continuation
Next: implement `units()` report-only in scene_sites.py + one Bergen scene run (heavy lock) producing units[]; then S1
tests above as test_brg4.py (red first).
