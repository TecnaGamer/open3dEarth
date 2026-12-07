# VAL-1 final: two validator measurement errors fixed (Sonnet 5.5, 2026-12-07). Nothing committed.

Source: docs/VALIDATOR_TRIAGE.md A1 and A2. No policy value, threshold or tolerance was added or changed.
ownership_exact.py and validate/policy.py were not touched. All numbers are LOCAL-MEASURED unless labelled.

## Design
(a) Invariant: "is there a surface above or below this point" is a statement about plumb lines (the ellipsoid normal),
not about the tangent frame's z axis. `compiler/validate/mesh.py geodetic_plan(scene)` moves each vertex's x,y along
its ellipsoid normal to the frame origin height. z, topology and features are unchanged. Plumb walls then have no plan
width, so no wall is ever counted as cover and no width is forgiven. A gap keeps its true horizontal width.
Users: coverage (all subchecks, coverage@5) and source_fidelity.domain_coverage (source_fidelity@3; the region box is
already defined at the origin height). Other checks still use frame x,y (not examined for this effect).
A scene without a frame record (synthetic tests) is unchanged.
Rejected alternative (the triage suggestion): subtract the plan projection of walls attached to the rim. It needs an
attachment rule, it can mask a gap under a non-plumb wall, and it left a 0.19 mm residue at a Bergen tunnel portal.
It was used here only as an independent cross-check.
(b) `fidelity._bergen_roads` maps z == -999999 exactly (`sources.NVDB_Z_UNKNOWN`) to unknown. Any other value is
still used as a height. (The compiler treats <= -1000 as a sentinel; the Bergen raw file holds only -999999, 13 times.)

## Tests: compiler/tests/test_val1.py (9 tests)
Plumb building (artefact reproduced in frame x,y, PASS in the geodetic plan); cracks of 0.05 mm to 200 mm next to the
origin-facing and far walls, reported at true width; non-plumb walls (2 cm, 20 cm over 30 m) still holes; a plumb wall
standing in a ground crack does not cover it; road_surface_holes; domain_coverage; sentinel (all and mixed vertices);
road offsets of 4 m and 45 m still FAIL; a different absurd height is not masked.
Fail-first: on the HEAD validator the same file gives 13 failures (subtests counted). Far-side cracks narrower than the
lean were INVISIBLE to the old code, so the new measure is stricter there.
Other suites that import the validator: see "Regression" at the end.

## Before/after on out/reg4 releases (validator = HEAD + the four changed files, out/val1fix/frozen; run.sh)
Bergen 26 -> 25 FAIL. Rotterdam 22 -> 22 FAIL. Only these subchecks differ:

| subcheck | Bergen before -> after | Rotterdam before -> after |
|---|---|---|
| coverage.ground_holes | FAIL 1109 (6.239 m2) -> FAIL 19 (0.726 m2) | FAIL 499 (10.453 m2) -> FAIL 7 (2.820 m2) |
| coverage.ground_under_elevated | FAIL 37 -> FAIL 4 (6.158 -> 6.120 m2) | FAIL 19 -> FAIL 2 (29.565 -> 29.510 m2) |
| coverage.road_surface_holes | FAIL 1 -> FAIL 1 (same, deck, 0.587 m2) | FAIL 72 -> FAIL 1 (0.00015 m2) |
| coverage.border_coverage (info) | 32.54 -> 8.07 m2 | 1119.0 -> 1115.5 m2 |
| source_fidelity.domain_coverage | FAIL 30 -> **PASS** 0 | FAIL 30 listed (33 pieces) -> FAIL 4 |
| source_fidelity.road_vs_source | FAIL 80 -> FAIL 80 listed (cap); uncovered 607.5 -> 416.9 m, beyond reach 891.1 -> 0.0 m2 | n/a |

## Spot checks (independent method: plan projection of the near-vertical triangles in frame x,y)
- domain_coverage Bergen (turned PASS): all 33 former pieces checked, not only 30. Each is covered by building-wall
  projections to >= 99.7 % (residue below the 1 cm2 floor). Widths: median 0.54 mm, max 1.6 mm; local H*d/R median
  0.86 mm, max 2.2 mm. No real piece among them.
- domain_coverage Rotterdam: 29 removed (building and bank walls, >= 97.3 % covered, max 1.9 mm wide); the 4 that
  remain are 5 mm wide, have the same area before and after, and no wall covers them.
- ground_holes: of 1109 / 499 former findings, 1090 / 491 are wall-covered and gone, 15 / 4 real ones remain.
  Both methods disagree on only 3 removed items: 2 have a residue of about 2 um width; 1 (Bergen -375,-432) is a
  0.19 mm residue at a tunnel portal, where the terrain edge (+9 m) and road edge (0 m) vertex pairs coincide to the
  quantum in the geodetic plan (artefact). The other 2 / 3 former rings are wall-covered but lie within 3 cm of a remaining finding (a quantum sliver).
- road_surface_holes Rotterdam: all 72 former pieces are wall-covered.
- ground_under_elevated: status unchanged; its removed rings are a subset of the ground_holes rings (area change
  0.038 / 0.055 m2 in total).
- road_vs_source: 416.9 m and 0 m2 equal QUAL-1's independent recount with the sentinel set to NaN.

## Residuals
1. Quantisation slivers (DEDUCED: vertices are rounded to 2^-17 m, so plumb-aligned edges differ by up to ~13 um).
   4 Bergen and 3 Rotterdam ground_holes and the single remaining Rotterdam road_surface_holes finding are 2-4 um wide
   and 1.0-1.6 cm2. Two Bergen ones and the road one did not exist in frame x,y. Rings below the floor rise from
   433 / 273 to ~10 000 / 11 000 (0.033 / 0.022 m2 total); they are counted, not dropped. Filtering them needs a
   representation-resolution rule, which is a tolerance: NOT added. Owner decision. Without it, Rotterdam
   road_surface_holes stays FAIL on one 2 um sliver.
2. A missing wall between plumb-aligned roof and ground edges is not a plan hole. The old code showed it only by
   accident (a mm strip, one side of the building only). Detection of open building shells belongs to the geometry
   check (HYPOTHESIS: not tested here).
3. Finding coordinates of coverage/domain_coverage are now geodetic-plan x,y (up to 2.6 cm from frame x,y in Bergen).
4. Triage A1 said 17 Bergen / 5 Rotterdam real holes; this gives 15 / 4 plus the slivers of residual 1.
5. docs/VALIDATOR_TRIAGE.md was not edited.

## Regression
All suites that reference the validator pass (working tree, including others' uncommitted edits): test_val1 9,
test_validate 25, test_validate2 23, test_int3 47, test_m3t3 22, test_rev1 7, test_rev2 11, test_ref1 6, test_ref2 8,
test_brg1 25 (12 expected failures), test_m2c 8 (4 skipped), test_rust4 24. The full suite was not run.

## Files
compiler/validate/{mesh,coverage,fidelity,sources}.py, compiler/tests/test_val1.py, this file.
Reports: /home/tecnagamer/open3dearth-data/out/val1fix/{ber,rot}.validate_report.json (+ run.sh, frozen/).
