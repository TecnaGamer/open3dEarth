# EDGE-1 checkpoint 2 | 2026-12-03 | nothing committed

## Done
- compiler/validate/landing.py -> landing_crosscheck@2: verdict = policy.landing_step_interim_m (50 mm, labelled
  INTERIM in policy.interim + measured.tolerance_status); M2-b claims -> measured.historical_claims (keyed by M2-b
  manifest, diagnostic only). Population: every contact sample (|dz| < passage clearance) within r of every station
  of an end (Rotterdam) / within full AND partial caps (Bergen); no nearest-elevated-station exclusion; UNRESOLVED
  ends fail; undeclared centreline crossings of deck/road contacts judged; per-end min/median/p90/max collision AND
  visual (visual evaluated on visual.glb vertices at the same matched triangle pairs); declared_discontinuities attr
  (JSON, bounded, evidence required, reported). artifacts.visual_scene added.
- On M2-c releases (LOCAL-MEASURED): Rotterdam 14 ends all PASS (max 40.8 mm, median of end maxima 22.6 mm), but one
  undeclared centreline crossing (-52.7, 440.7) 91-101 mm -> FAIL. Bergen: full caps PASS (24.8/0.1/0.1 mm), partial
  caps FAIL (6 of 7 > 50 mm: 1542/531/515/460/409/134 mm) + 1 UNRESOLVED (II Venstre partial, no contact samples).
- policy val-policy@3 (interim, landing_crossing_r_m, discontinuity_r_m, open_surface_classes).
- closure.py -> wall_closure@2 semantic classes (SEMANTIC_OK / SEMANTIC_FAIL); M2-c Rotterdam before decl: undeclared
  3810.7, uncarried_travel_surface 449.4, missing_structure_solid 7.8, region_clip 22.7 m; Bergen
  missing_structure_solid 411.6 m.
- scene.py: surface_model attrs (bridge solid; structure open_surface + reason; other level>=1 carried_surface);
  scene_no.py bridge solid.
- tests: test_validate2 landing (5) + open-surface semantics; test_m2c release tests moved to landing@2 fields,
  Bergen partial caps = expectedFailure (known defect, R2-03). 45 validator tests OK.

## Remaining
C pier bearing (pier_top_gap 200 -> ?; as-built bearing; derived count labels), D cache keys R2-08, E R2-06
provenance, compile out/edge1/{rotterdam,bergen}/build x2, validate, baseline table, renders, full suite.
