# VERIFY-7 final (implementer; nothing committed)

Docs: research/places/verify1/IMPLEMENTATION_V5.md, FIX_NOTES2.md. Checkpoints: VERIFY-7-1.md, VERIFY-7-2.md.

## Results (LOCAL-MEASURED)
- Real Fells through compile_region: flata ACCEPT (committed, 271 s), flatb ACCEPT (committed, 131 s), bump15 REFUSED OPS_TERRAIN_NEIGHBOUR_CHANGED (verdict REJECT,
  14 violations, no CURRENT). Out dirs: /home/tecnagamer/open3dearth-data/verify7fells/.
- Flags-off byte identity vs a clean `git archive HEAD` (products + ledger sha256, one process at a time): fellspoint_place3_pier1 IDENTICAL, rotterdam_slice1 IDENTICAL.
- Fail-first on the HEAD archive (test_verify_v7.py + test_verify_v5.py copied in): of 100 V7/RealFells tests 22 FAIL on HEAD (S1 registry, M-A, L-A, M-B, L-B, L-C,
  L6, L-E, L-F, M2 features-only, region law, RealFells producer); 78 pass on HEAD: controls and detectors of mechanisms HEAD already had
  (collision/glb-only M2, H1 consistent re-hash, schema type, seam, retired_gate_*, t5_*). Those are NOT claimed fail-first; their detection power is shown by
  MechanismOff (each mechanism off -> a detector fails; 29 verifier mechanisms) and test_terrain3.MechanismOffGate (gate off / block not published).
  MechanismOff on HEAD: errors (the switches do not exist there).
- Final pytest totals: see the last section.

## Retired items -> replacing test
| retired | replacing test |
|---|---|
| ops/release_diff.verify / diff / Release-based verdict | verify.compare.verify; test_terrain3 run_verify (re-hash + verifier) in every ported test; test_f7_there_is_one_verdict_and_it_is_the_gate_on_the_staged_products |
| release_diff.seam_violations; test_f3_tile_seam_crack_is_detected | V7.test_seam_opened_by_a_moved_vertex_is_rejected (V5.test_l2), test_terrain3.test_t5_glb_only_seam_crack_is_detected_on_real_bytes |
| test_t5_collision_only_seam_crack_is_detected | V7.test_m2_collision_only_z_change_on_a_moved_vertex + the shared seam loop (residual: no dedicated collision seam test) |
| release_diff.metadata_violations / HEIGHT_DERIVED exemption path; test_t5_metadata_whitelist_bounds | V7.test_t5_attribute_bounds_share_max_no_vertex_and_attribute_set, V7.test_t5_an_attribute_that_follows_no_moved_vertex_is_refused, V7.test_h1_a1b_*, test_terrain3.test_t5_undeclared_attribute_on_a_moved_ground_feature_is_refused |
| release_diff.z_only_violations | L-ZONLY / horizontal model: V7.test_mb_*, V7.test_retired_gate_* |
| sculpt.locality_violations, FeatureDelta; test_terrain1.Gate (4 tests) | V7.test_retired_gate_ground_near_passes_ground_far_fails, _ground_class_is_judged_per_vertex, _no_non_ground_feature_may_change_at_any_distance, _the_region_boundary_is_refused |
| test_terrain1 RD.verify / RD.Release decoder-failure | test_terrain1.test_a_gate_holds_on_real_released_artefacts..., test_k_decoder_failure_fails_closed (REFUSE) |
| test_terrain3 f6 margin via res["margin_m"] | test_terrain3.test_f6_margin_comes_from_the_compiles_pinned_params (producer region) |
| scene-level twin (already gone, TERRAIN-5) | test_f7_there_is_one_verdict_... pins `_collect_sculpt` absent |
| HEIGHT_DERIVED itself | KEPT: producer declaration read by verify.delta / SculptProducer |

## Research scripts
Fixed (support_local now in ops.sculpt): research/places/verify1/real_run.py, verify1/probes/probes.py. Marked HISTORICAL (need revision fbdfce9): verify1/old_gate_compare.py,
terrain1/fells_measure.py. Handoffs/docs mentioning release_diff are history and unchanged.

## Residuals
R1 no dedicated collision-only seam test. R2 loop-shaped stroke (union with a hole) is refused by the gate (fail closed). R3 `<out>.verify` sibling workspace.
R4 compile_region needs the layer file readable (snapshot bytes) and writes `<layer>.baseline.ops.jsonl` next to it only when the layer holds non-experimental ops.

## Final pytest totals (full task list, 21 files, `TMPDIR=/tmp nice .../python -m pytest -p no:cacheprovider`)
Full run: 643 passed, 1 failed, 96 subtests passed (1013 s). The one failure, test_verify_v3 Workflow.test_attach_recheck_ok_and_failures, was a stale premise
(the compile's b1 now carries the gate's block, so "no block" is no longer b1): fixed with an `unblocked()` helper; test_verify_v3.py re-run: 23 passed.
That test file is the only edit after the full run, so the list stands at 644 passed, 0 failed (the full list was not re-run after that one-test fix).
