# VAL-2 hand-off 2 (final) | implementer Claude Opus 5.5 | 2026-12-03 | nothing committed, nothing staged

Earlier checkpoints: handoffs/VAL-2-1.md (incl. failed attempts). Design: compiler/validate/DESIGN_VAL2.md. Results +
defect table: docs/VALIDATION_BASELINE.md "After VAL-2". Labels: LOCAL-MEASURED unless marked.

## Files
New: compiler/validate/{closure.py, sources.py, fidelity.py, landing.py, DESIGN_VAL2.md}, compiler/tests/test_validate2.py.
Changed: compiler/validate/{artifacts.py (Scene.ext/assertions, manifest meta), coverage.py (coverage@2),
ground.py (ground_contact@2), policy.py (val-policy@2: closure/source/landing fields, provisional list), run.py
(CHECKS)}, compiler/tests/test_validate.py (deck-hole test rewritten for decision O; measured key rename),
docs/VALIDATION_BASELINE.md (appended). Not touched: compiler/real/*, compiler/ownership_exact.py.
Tests: O3E_TEST_TMP=... python -B -m unittest discover -s compiler/tests -t . -p "test_validate*.py": 38 OK.
Mutations (scratch copy): M1 probe-z, M2 no enclosed rule, M3 no undersides, M4 sea side flipped, M5 VAL-1 hole
semantics, M6 landing midpoints only: each fails the suite (M4 first appeared to survive: my sed pattern did not
apply; re-run correctly, it fails).
Runs: out/val2/{rotterdam,bergen}/build (318bcf368e3b..., c2cadbe87cef...: identical to M2-b after_*);
reports out/val2/reports/{rotterdam,bergen}.json + .summary.txt; cache out/val2/reports/validate-cache.

## Suspected construction defects (for the coordinator / M2 owners; validator verdicts, not fixes)
1. Rotterdam north approach: 3 BGT pand (G0599.16fd01722b03.., ..228dc.., ..22ad21..; 2860/2272/435 m2) are absent
   (manifest dropped.building_no_admissible_top = 3) and nothing replaces them: 1213 of the 1214 m2 no-surface ground
   lies inside them; 4354 m2 of elevated deck lies over them; wall_closure shows 385 m of void edges and 283 m of
   unclosed overhang edges (roads/terrain under the deck). M2-b-4 item 3 describes only a 168 m2 trim of the first.
2. Rotterdam landing steps: vertex-exact steps up to 107 mm within 0.25 m of a declared landing station (3 ends > 50 mm:
   107/82/52 mm); M2-b claimed <= 37 mm from 1 m samples. Deck matched at stations, not at off-station road vertices
   (DEDUCED from a probe at (486.71, -24.58): deck road level 3 at 3.940 m, road level 0 at 3.835 m).
3. Rotterdam elevated thin surfaces: level-1 BGT `structure` surfaces 3.2-7.3 m above water/ground with no fascia and
   no underside (774 / 487 / 394 m of unclosed edge; 4162 m elevated unclosed in total, 47 features).
4. Rotterdam wegdeel area removed without provenance: 3 roads lose 11.3 / 8.2 / 2.0 m2 vs their BGT polygon with
   trimmed_mm2 ~ 0 (at-grade drop not recorded per feature).
5. Bergen bridge_structure side edges: 412 m unclosed (up to 8.1 m) along landing blends: no side face below the deck
   top where the deck leaves the ground. Bergen Nonnekloppen full-landing cap: 62.6 mm (claim <= 50 mm).
6. Bergen NVDB roads not covered: 117 segments < 95 % covered (3027353-3-3 Enkel bilveg 139 m with 0 %; 3027353-1/2-3);
   Gangfelt only 57 % covered; 891 m2 of road > 12 m from any centreline.
7. Pier tops: gaps 0.21-0.42 m in both regions; 5/9 (Rotterdam) and 23/33 (Bergen) exceed the declared 0.20 m
   construction gap by > 0.05 m (lattice), i.e. not only the validator's 0.10 m policy. 4 Rotterdam piers have no
   adjacent ground probe (base undecided).
8. M2-b-4's "count OBSERVED" (Bergen supports) is not supported by the source: NVDB Bru has no span count; the release
   correctly labels the piers INFERRED.

## Assumptions / caveats
- sources.py reuses pyproj + the verified grids (independent call path: EPSG-registered operation vs the compiler's
  pinned pipeline; GEO-1 measured them identical). OSM lat/lon read as ETRS89 (HYPOTHESIS). Plan error from the
  assumed height is second order (<= ~1 mm here).
- Expected-source rules are the validator's own (current BGT records; level < 0 out of scope; OSM skip types from the
  release config; min area 0.5 m2). Bergen road IoU is undefined (no source polygons).
- wall_closure is sampled (0.5 m) and its kind labels are heuristics; the per-sample interval test is exact on planes.
- Timings were taken at machine load 17-23 (other agents): noisy.

## Open for coordinator
Policy values marked provisional (closure_tol 0.05 m, wall_eps 0.02 m, src_iou_min 0.98, centreline cover 0.95,
road reach 12 m, ground_under_elevated rule). Whether ground_under_elevated should FAIL (it does now). Whether
domain-edge slivers (1.05 / 0.40 m2, mm-wide) should fail. Independent review of the landing-population question
(decision O note, M2-R) now has a delivered-geometry measurement to compare against.
