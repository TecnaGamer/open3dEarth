# TERR-3-V3 checkpoint 1 (Opus 5.5, ~35 tool calls). Not committed.
Done:
- Root-cause reassessment written FIRST: compiler/real/DESIGN_TERR3_V1.md section 7 (hypothesis confirmed for findings
  3/4/5, rejected as cause of 1 (incomplete single-valuedness precondition), 2 = scope cut, 6 = reporting).
- compiler/tests/test_terr3v3.py: R-TERR3V2 reproductions; on HEAD f7ca926 7 of 9 fail exactly as reported
  (360 mm vs register 295; +0.0013 m2; owner A at x=80; no footway receiver; spiral jump; no headline tool); controls pass.
- Implemented: corridor_v1.judge (delivered legacy vs corridor arrangement: acceptance dg, feature_set_change,
  nonlocal_change, inferred_widens, receivers), plan() judged loop, CoreMap.single_valued (strip_overlap), INFERRED
  platform cut to legacy, join_continuations/dg_step/dg_report refused, displacement()/touching()/_units removed;
  scene_no: level0_setup, partition_l0 (side-effect-free), _adopt_l0, _tile_ij shared, receivers lookup.
- tools/eval/terr3v3_compare.py (all-class headline). test_terr3v1/2 adapted (fake builders get the real partition).
- 40/40 corridor tests pass.
Remaining: HEAD fail-first rerun on an archive; frozen tree; Bergen default byte-identity vs reg4; V1 + lanes/w50/w40
compiles (gate) + validate; eval; final handoff.
