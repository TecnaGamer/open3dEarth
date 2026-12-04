# M3-B3 final hand-off | implementer Claude Opus | 2026-12-04 | nothing committed/staged by me

Labels: LOCAL-MEASURED (LM) unless marked. Trees: tb = `git archive HEAD` 88776cf (M3-B2 module = baseline);
tn = tb + compiler/real/buildings_detail.py sha256 98b432f8a42549c156a723b2ac98e09d96b713d7c4c916e7fddfcf06599c1717
(= working copy). Configs build/tmp/m3b3/{rot,ber}_cfg.json = HEAD region files + params.building_detail (identical
to M3-B2's). Outputs: /home/tecnagamer/open3dearth-data/out/m3b3/. Compiles/tests/renders under flock, nice 19.
Releases: Rotterdam b0 b928b8884176a366..., n2 214655639f5c1e38...; Bergen b0 fd59eb26..., n2 67791ef9....

## Files for the coordinator to commit
- Modified: compiler/real/buildings_detail.py, compiler/real/DESIGN_M3B2.md (section "M3-B3"),
  compiler/tests/test_m3b.py (1 line: band width reads BLEND_SLOPE_NL).
- New: compiler/tests/test_m3b3.py (sha d1f92d81...), tools/eval/m3b3_spike.py (df85d0fa...),
  tools/eval/m3b3_roof_eval.py (34d164ce...), docs/screens/m3b3/rot_{m3b_12_close_NW,m3b3_s_close_S,
  m3b3_t_tower_N}_m3b2_vs_m3b3.png, handoffs/M3-B3-1.md .. M3-B3-4.md, M3-B3-final.md.
- No scene.py hunk; kerbs.py, markings/, bridges/, ownership_exact.py, compiler/validate untouched.

## Root cause -> ONE mechanism (DESIGN_M3B2.md "M3-B3")
- Cause (DEDUCED + LM plan views): the M3-B2 slope rule took EVERY plan-CDT edge (diagonals, slivers) as a ramp
  source and raised both ends of opposite edges, so raises chained through connectivity -> floods/fins; the flood
  guard only demoted the symptom.
- `_RampField`: smallest 12-Lipschitz function above the evidence (upper step edges, raw plane values), rule raises
  and tilted locked ring/party edges; raise-only inside the existing fixed point; every raise has a real source
  within raise/12. Flood guard + FLOOD_* removed. Band width = cone foot (BLEND_SLOPE_NL), octagons circumscribed.
- `_refine_roofs`/`_FaceTin`: Steiner refinement (inside faces, Ruppert split of interior same-building edges;
  ring/party edges locked; never creates a triangle steeper than 40).
- Second repair round (n1 -> n2, root-caused, not patched): n1 had 95 roof triangles > 89 deg (validators' vertical
  class -> void_edges 0.012 -> 0.889 m, ground holes +73). `_sliver_relax`: the old raise rule only on base-CDT
  slivers < 5 cm thick, capped at gradient 40; fail-closed demotion of any delivered roof triangle within 1.05 deg
  of vertical. Rotterdam detail_version buildings-detail@3; Bergen stays @2.

## Results (n2 vs b0 = M3-B2)
- Exact gate: ownership.json status OK, 0 errors. Double compile n2/n2b byte-identical (release 214655639f5c1e38...).
- Coverage: LoD2.2 314/345 candidates = 91.0 % (b0 310 = 89.9 %). Non-LoD2.2: needle 12, near-vertical guard 8,
  steep_conflicts 3, internal step 1, near-vertical edit 1, no 3D BAG match 6, LoD1 path 9 (flood 14 -> 0).
- Validators: no status change. inverted_normals / self_overlap / prism_open PASS; manifold/orientation FAIL 1 as b0;
  void_edges identical to b0 (0.012 m); ground_holes 493 -> 491 holes, no-surface 10.703 -> 10.244 m2;
  road_surface_holes same 72 holes, uncovered 0.245 -> 0.298 m2 (+0.053 m2, small residual regression).
- Roof error vs RAW AHN4 class 6, independent reader (m3b3_roof_eval.py: laspy + pyproj EPSG:7415->4937 +
  sources.geodetic_to_ecef + frame record; reproduces m3b_roof_error on M3-B2 b1/n6 within noise). AHN is not
  independent of the 3D BAG input, only of this code path.
  - LoD2.2 per release: MAE p50 0.463 -> 0.297 m; within 0.5 m 64.8 -> 81.2 %; RMSE p50 1.245 -> 1.122; p90 3.49 -> 3.01.
  - Paired LoD2.2 in both (290): MAE p50 0.449 -> 0.292 m; within 0.5 m 66.7 -> 84.1 %.
  - All 331: within 0.5 m 49.8 -> 64.0 %; MAE p50 0.545 -> 0.348 m; RMSE p90 4.93 -> 4.31 m; 229 better.
  - Worse by > 5 cm RMSE: vs M3-B (b1) 26 -> 6; vs M3-B2 11 (mostly roofs demoted to flat in n2).
    M3-B's own 98 LoD2.2 roofs: MAE p50 0.143 -> 0.129 m, within 84.8 -> 88.6 % (M3-B2 had 0.155 / 83.7 %).
- Spike metric (offline planner, same module; m3b3_spike.py; thresholds fixed before measuring): spike area
  (centroid > 1 m off the evidence ramp target) 17380 -> 2140 m2 (-88 %); roofs with spike >= 2 m2 170 -> 79;
  steep-sliver share 4.9 -> 1.4 %; "spiky roof" (either criterion) 210 -> 163 (the sliver criterion also counts
  straight band ramps); near-vertical roof triangles 0 (n1: 95); over-steep (> 12.6) triangles 1226 -> 23241
  (area 14 -> 268 m2 of ~100 k m2; p99 max gradient 15.9 -> 40.9).
- Fixtures (test_m3b3 oracles) vs the M3-B2 module: oblique flood 38 mm / spike 37 m2 -> 1 mm / 0; corner 1811 mm ->
  0; tee 1171 mm / 9 m2 -> 1 mm / 0; tower_zigzag demoted (flood) -> LoD2.2, 0 / 0; near-vertical 0.
- Cost: building triangles 356.8 k -> 562.9 k (+58 %); release 98.82 -> 109.96 MB (+11.3 %); compile wall
  516 s (3 thr) -> 839 s / 835 s (2 thr, throttled, load ~5); paired offline planner (same settings, flock):
  251.8 -> 485.1 s (+93 %).
- Bergen: features/visual/collision/ownership/provenance/ledger byte-identical b0 vs n2; validation summary identical.
- Tests: m3b/m3b2/m3b3 21 OK; full suite on the final module (live tree): 541 tests OK (6 skipped, 17 xfail).

## Residuals (honest)
1. Tall towers: with the ramp field they need 12:1 skirts (rise/12 wide); several towers are now demoted to their
   flat LoD1 top by the near-vertical guard (as M3-B2 demoted them for floods); n1 renders showed fluted skirts.
   Proposal (not done): steeper ramp slope (e.g. 40) after a gate/steep_conflicts analysis.
2. Over-steep (12.6-40) interpolation triangles allowed; sliver rule raises (mm-cm slivers, up to ~1.5 m near
   ring-clear connectors) are constructions; the test spike/flood oracles exclude the 0.5 m ring-clear zone.
3. 12 needle demotions unchanged (arrangement needle FACES); 3 steep_conflicts, 8 near-vertical demotions.
4. road_surface_holes +0.053 m2 uncovered (same hole count). Spike metric sliver criterion counts band ramps.
