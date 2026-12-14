# VERIFY-7 FIX_NOTES2: REVIEW2 findings -> fix -> test (all uncommitted; labels LOCAL-MEASURED)

| finding | fix | test (compiler/tests/test_verify_v7.py unless noted) |
|---|---|---|
| S1 freed fields without derivation | `laws.FREED` registry + `DERIVATIONS`; `registry_problems` refuses at import and per verify (FREED_REGISTRY); `unrun_derivations` -> FREED_NOT_DERIVED | V7.test_s1_* |
| M-A provenance positions not bound | `D_PROV_POSITIONS`; only `obs.0` fields freed, `obs.i>0` never | test_a2_*, test_s1_supporting_observations_and_other_fields_are_never_free |
| L-A assertions freed wholesale | aspect names fixed, only declared aspect kinds may change (`_aspect_violations`); feature vs observation compared (`D_ASSERTIONS_AGREE`) | test_a3_*, test_a3c_* |
| M-B fixed 500 um tolerance | `horizontal_allowed_m(dz, distance from origin)`; `tol_um` removed (refused as unknown param) | test_mb_* (5 m at 1 km ACCEPT, lateral REJECT) |
| M-C weak M2/H1 tests, no layer-ops digest test, no real producer test | M2 tests on a moved vertex assert CROSS_PRODUCT; H1 tests use a consistent re-hash; layer-ops digest test; RealFells with the real producer | test_m2_*, test_h1_*, test_layer_ops_with_the_same_region_but_other_bytes_are_refused, RealFells |
| S2 mechanism-off | `MechanismOff` (29 verifier mechanisms) + `MechanismOffGate` (compile wiring, test_terrain3) | MechanismOff.*, test_terrain3.MechanismOffGate.* |
| L-B bow-tie | `delta._ring_ok` (valid, positive area) | test_lb_bow_tie_ring_is_refused |
| L-C tied sort keys | `release.tied_runs` -> `#tied-order` record | test_lc_tied_sort_keys_get_an_order_record |
| L-D/L6 cache ignores time cap | `cache._expired`, deadline threaded through `cache.load` | test_ld_cached_load_honours_the_time_cap |
| L-E layer region vs compile | `ceilings.sculpt_region` empty unless `terrain_sculpt == "ops"` | test_le_* |
| L-F baseline_ops without layer ops | non-empty Delta without layer bytes refused (except test producer); baseline_ops bound to recipe | test_lf_* |

Found while testing (own bugs, fixed): a first M-B probe failed by 0.1 mm because my test used the wrong geodetic CRS (4979 vs the frame NAD83 6318); the law was right (an ENU_TOL*dz term, 1e-9, is kept); `run_derivations` must run ALL recomputed
derivations for a covered owner, not only those of changed fields (else a features-only change skips the collision/glb check).
