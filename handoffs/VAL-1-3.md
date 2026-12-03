# VAL-1 hand-off 3 (final) | implementer Claude Opus | 2026-12-03 | nothing committed, nothing staged

## Delivered
- NEW package compiler/validate/: DESIGN_VAL1.md (design note), policy.py (declared thresholds + class semantics),
  artifacts.py (release resolve, sha256 vs manifest, o3col/glb/features/provenance parsers, Scene, legacy frame
  fallback), report.py (results, profile, cache), mesh.py (exact weld, edge incidence), geometry.py, coverage.py,
  continuity.py, clearance.py, ground.py, connectivity.py, run.py (orchestration, summary, CLI handler).
- compiler/cli.py edit (only edit outside the package): `validate` subparser (lines 58-65) + dispatch (67-69).
- compiler/tests/test_validate.py: 22 tests, OK (O3E_TEST_TMP=... $PY -I -B -m unittest discover -s compiler/tests
  -t . -p test_validate.py, 0.16 s). Defect fixtures + clean controls for every check, plus an end-to-end release
  built with products_real writers (product consistency, cache HIT/MISS/policy/corrupt entry, tampered product ->
  integrity FAIL). Mutation evidence (scratch copies): opposite-side rule removed -> 1 FAIL; gap touching
  exclusion removed -> 2 FAIL; probes 0.3 m outside -> 1 FAIL.
- docs/VALIDATION_BASELINE.md: defect table, known-defect mapping, profile, failed attempts, NOT_CHECKED list.
- Reports: /home/tecnagamer/open3dearth-data/out/val1/reports/{rotterdam,bergen}.json (+ summary, legacy/).
- Fresh builds: out/val1/{rotterdam,bergen}/build (releases f71562498c17..., 8edc373a994e...).

## Assumptions / caveats (DEDUCED unless marked)
- Judged geometry = collision.o3col after an exact consistency proof against features.json (glb <= 1 mm).
- Class semantics (walkable/drivable/travel/elevated by bgt_level|level) are read from scene*.py emission rules.
  Rotterdam "road" includes footways/cycle paths (functie not filtered).
- `passage_clearance_m` = 2 m separates landing steps (FAIL) from overpass edges or floating ends (decided per
  cluster). This is a policy, provisional.
- Bridge length = long side of the minimum rotated rectangle (overestimates for curved viaducts).
- Ground-contact probes are sampled every 1 m plus outline vertices; clearance/cover/steps are complete over pieces.
- The single-run timings are noisy (other agents running).

## Open for coordinator
Policy decisions: uphill building embedding limit; values of the provisional thresholds; whether passage-clearance
splitting is acceptable; whether to implement the wall-closure test (portal-cut / elevated-edge steps) and the
independent source reader (road source coverage) next. The Rotterdam SE-end deck gap is not detected as a near-miss
(the cluster is flagged floating and at the region edge); confirm visually.
