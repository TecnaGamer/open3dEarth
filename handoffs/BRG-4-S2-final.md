# BRG-4-S2 final (Sonnet 5.5, 2026-12-06). Stage S2: K_B chained single-route unit. Not committed. Labels LM/D/H.

## Changed (working tree, uncommitted)
- compiler/real/refline/scene_sites.py: `_extend` (the old per-Bru greedy chain, now module level, byte-identical use), `chain_units` (ONE generic source-key rule), `_unit_width`; `no_sites` builds one Site/Road per unit when `spec.units == "chains"`.
- compiler/real/refline/integrate.py: `Params.exact_centre_carve` (True), `cell_occupied_exact`; used only to drop CARVE_ON_CENTRELINE problems the conservative screen raises where the exact occupancy predicate is false.
- compiler/real/regions/bergen_slice1_brg4.json (NEW, = int3 + `refline_sites.units: "chains"`); committed configs untouched.
- compiler/tests/test_brg4_s2.py (NEW, 15 tests); compiler/real/DESIGN_BRG4.md section 10 (S2 addendum). No gate/policy file touched.
- Harness (not in repo): out/brg4s2/{cache_base,h376,h376b,h376c,hunit,hcmp,hbyte,hbyte2}.py, base.pkl, frozen/, chain.sh.
- integrate.py also: `stale_crossings` (+ `report.refline.groups[].stale_crossings_dropped`, key present only when non-empty): a declared crossing whose pair lost its flat-flat overlap because the accepted group CUT one of them is dropped and declared (the release gate reported CROSSING_WITHOUT_OVERLAP x3 on the first K_B compile; 1 dropped, 2 more were steep-only overlaps).

## Result (LM)
- Discovery: K_B's 10 Bergen rejections happen at PREFLIGHT; for 376/377 both are FREE_END_AT_FOREIGN_STRUCTURE with the OTHER Bru as blocker (correct verdict for singleton sites: deck-to-deck, no joint model). 376's 804742 coincidence (reproduced single-Bru, real gate): DOUBLE_OWNERSHIP 804742-2-7 | 804742-4-11 "steep"; cause = shared node 2904296 sits on the truncated end row, both segments get that vertex conformed to 9.171 m while neighbours are draped at 7.3-7.8 m (edits 1.8 / 3.06 m): two coplanar same-facing 3 m mm-wide walls. It is a free-end artefact, NOT a lateral road overlap: with the connector inside one Road the gate is OK, also at constant 10.5 m width. No lateral-neighbour rule was needed (the S0 hypothesis "needs cut-without-conform / stacked road" is not supported).
- Unit: Bergen has exactly ONE unit (376+377; strips disjoint, connector 549.6-571.6 m, 22 m); 374/379/383/420 declared "not a chain unit" (strip overlap = K_A, S3). Then CARVE_ON_CENTRELINE (start approach at tunnel bore 82297272, fit-knot shift of 9 cm) was a conservative-screen false positive -> exact centre carve. Result in harness (real window gate, real base scene): 376-unit + Nonnekloppen accepted, other 8 rejected with the same codes as REG-3.
- FULL compile (new region, frozen copy out/brg4s2/frozen, flock, nice 19, 2 threads): rc 0, wall ~230 s (first try) / ~4.5 min, exact release gate OK; release out/brg4s2/ber/releases/2fb4d4d7750a175b0844e449b094fde78e45e6f0eabf10cf880f30d6ac131ddf. Validate: overall FAIL, 32 failing subchecks vs 26 at REG-3, bridge_records_* all PASS.
- Validator deltas vs REG-3 (both directions, listed, NOT attributed to a feature by me except where stated):
  better: bridge_end_steps 15->14, bridge_support_observation_gap 6->4, elevated_edge_closure 11->10, road_headroom 25->17, elevated_edge_steps/portal_cut_edge_steps (NOT_CHECKED counts) 16->13 / 13->12.
  worse: new FAIL: kerb_steps 4, markings_on_surface 1 (dz 2.04 mm), markings_overlap 6, portal_cut_closure 1, portal_steps 1, tunnel_cover 4 (Floyfjellstunnelen Sor min cover -0.29 m, at the same point as portal_steps/portal_cut_closure, local (-48.8, 212.7)): D = 376's start approach at the tunnel portal; more failures: road_road_steps 14->26, void_edges 5->11, drivable_slope 208->212, ground_holes 1109->1110, ground_under_elevated 37->39, step_edge_closure 8->9, markings_inside_road 1->2.
  So the gate accepts K_B but the validators judge the delivered K_B worse in the portal/closure/marking categories. Not decided here whether to accept; the next defect is the BRG-3 level0_prism end at the 376 start (tunnel portal, the same for any 376 unit/site), not the S2 mechanism.
- Units OFF (committed configs): 11 Bergen sites identical to HEAD (signature compare), full integrate output (all feature vertices + report.refline) identical to HEAD (harness hbyte/hbyte2). Real Rotterdam/regression compile NOT run by me.
- Tests: test_brg4_s2 19 OK (new), test_brg4 15, test_brg3 26, test_ref2 8 OK. Fail-first honesty: exact_centre_carve and the singleton-rejection pin were shown red/old with the switch (exact_centre_carve=False, singleton sites); chain_units/stale_crossings tests were written after the implementation (no red run on the old tree: the symbols do not exist there).

## Not done / open
- S4 consumers: bridge records use the lowest member key, markings use chain; validators bridge_records PASS but the 377 record has no refline parts (D, unchecked).
- Not attributed: which refline feature causes the 6 new validator FAILs (needs per-feature diff of out/brg4s2/ber vs out/reg3/ber, e.g. by refline_site attrs).
- Possible next mechanisms: (1) tunnel-portal end of the 376 start (BRG-3 level0_prism end row vs tunnel_cover/portal_steps); (2) only if a later config shows a real lateral road: cut-without-conform for dz < T; (3) S3 multi-route.

## Commands for the coordinator regression
Frozen copy: rsync -a --delete --exclude __pycache__ compiler tools /home/tecnagamer/open3dearth-data/out/<dir>/frozen/ (after commit use git archive). Then, from a copy of out/brg4s2/chain.sh with O/tag changed:
  Bergen units ON  : REGIONS=bergen  out/brg4s2/chain.sh   (region bergen_slice1_brg4.json; compile + validate)
  Bergen units OFF : same with region bergen_slice1_int3.json  -> expect per-file sha256 identical to out/reg3/ber (cmp.py) and identical validator set
  Rotterdam        : region rotterdam_slice1_int3.json (no brg4 file; code-only change) -> expect identical to out/reg3/rot
Compare: python -I -B out/reg3/cmp.py <new release> <old release>; out/reg3/valcmp2.py <new validate_report> <old>; out/reg3/refcmp.py <new ber dir> <old>.
Heavy lock: flock /tmp/o3e-heavy.lock; nice -n 19; OMP/OPENBLAS/MKL threads 2.
