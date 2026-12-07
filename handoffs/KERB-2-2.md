# KERB-2 checkpoint 2 (2026-12-07 09:20, opus)

## Evidence (LOCAL-MEASURED unless labelled; work dir /home/tecnagamer/open3dearth-data/out/kerb2/)
- rot_k (HEAD, int3 + kerbs): exact gate ERROR, 3 DOUBLE_OWNERSHIP steep: tree|kerb x2, streetlight|kerb, all on one
  kerb feature G0599.170ade24...#kerb at RD (92321, 436323) (gate_diag_rot_k.log: real triangles, same-facing, 17 mm
  apart). Root cause 1: assets/instances.py _site tests exclusion by plan point-in-triangle; a vertical kerb wall has
  no plan area, so a BGT lamp post 3 cm from the kerb line and two AHN trees are placed straddling it.
- rot_flush (frozen_flush: all kerb groups forced flush = two-domain ground alone, no walls): gate OK; validators vs
  REG-3 base: landing_steps PASS -> FAIL (1 end, 67 mm), ground_under_elevated 29.6 -> 53.7 m2, centreline 54 -> 61,
  elevated_internal 17 -> 20, manifold 5 -> 7 edges, sunk buildings 4 -> 5, holes_below_floor 273 -> 245 (NOT the
  6867 of the kerb build). drivable_slope 142 -> 49 and road_road 4 -> 1 (improvements) also come from the ground.
  => most "kerb regressions" are two-domain-ground regressions, not kerb-wall regressions.
- field_diag (in-process field, kerbs config): at NW-bridge carriageway node (-69.5, 360.5) both domains are DTM void:
  G_C 3.12, G_R 5.38 (base road surface there 5.43). Landing point (-35.6, 388.3): rest observed 6.105, G_C
  (void-extrapolated) 4.52. Root cause 2: KerbTinField filled voids per domain from own observed nodes only; nothing
  bounds |G_C - G_R| where neither is observed, and the band welds rest to G_C + h_g across that difference.
- probe (ground_z vs emitted drape): residual H1: rest/unowned vertices inside the carriageway SOURCE union get G_C
  from ground_z (56 + 55 vertices, max 1.1 m at slice edge y = 436400); snapped carriage vertices just outside cdom
  get the band value (max 112 mm). Not fixed yet.
- default-release instance clearance (inst_clear.py on REG-3 release): 0 proxies within clearance of bank_wall /
  abutment / portal walls; 3 within 0.3 m of building walls by <= 21 mm (8-point ring sampling, latent, default).

## Code (working tree, not committed)
- compiler/real/assets/instances.py: Ground.kerb_tree + near_kerb (exact segment distance), _site(physical=...)
  reason "near_kerb" (KERB_CLEAR_MM = PROXY_GAP_MM), RELOCATABLE = on_carriageway | near_kerb in tree + registry paths.
- compiler/real/terrain_adaptive.py: kerb-domains@2: void nodes bound to the shared pull-push fill in both TINs
  (TinField.from_nodes optional care mask; default path unchanged).
- compiler/tests/test_kerb2.py: 11 tests; on HEAD code 6 fail/error (fail-first), on the fix all pass; test_m3k,
  test_m3t3, test_m3t2, test_m3t OK.
- NOTE: other agents have uncommitted edits in compiler/build.py, pipeline_real.py, native_bridge.py (not mine).

## Running (flock queue)
- chain_fix.log: rot_kfix (HEAD + instances fix, int3 + kerbs) then rot_basefix (default int3, identity check).
- field_diag base values (field_diag.log), chain_void.log: rot_kvoid (HEAD + both fixes, int3 + kerbs).
## Next: compare kfix / kvoid vs base; default identity; holes_below_floor location; final handoff + recommendation.
