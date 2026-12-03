# PLN-1-1: planetary-continuity regression tests and gap list (test engineer, 2026-12-03)

Files: compiler/tests/test_planetary.py, compiler/tests/fixtures_planetary/{extremes,antimeridian_feature}.json. No production code edited.
Run: `O3E_TEST_TMP=/home/tecnagamer/open3dearth-data/build/tmp nice -n 19 <envs/py python> -I -B <runner adding repo to sys.path> compiler.tests.test_planetary`
(`-I` ignores PYTHONPATH and cwd, so unittest -m cannot import `compiler`; use a runner that sys.path.inserts the repo root.)
Result: 32 tests, 27 pass, 5 expectedFailure (real gaps), 0 fail.

## Measured (LOCAL-MEASURED)
- Quantum 2^-17 m; domain |k|<2^40 = |x|<8388.608 km. Differences <2^41: int64 headroom 2^22. Surface/pole/antipode points: round trip <= q/2. float64 ulp at 2^23 = 2^-30 << q.
- q(-x) == -q(x) (half-even symmetric): antipodes stay exact antipodes on the grid.
- 2e-7 deg across the antimeridian at the equator = 0.0223 m in ECEF; strip crossing 180 deg: max edge ~111 m, east monotone, winding consistent; observation->ledger path preserves positions bit-exactly.
- Frame round trip (52N, 4.5E), local->q->local, bound sqrt(3)*q/2 = 6.607 um: 0 m: 0; 1 km: 5.50 um; 8 km: 5.46 um. Frame extent is 8.192 km max, so 10 km / 100 km are refused (FrameError), not degraded.
- Tangent-plane departure above ellipsoid (why extent is capped): 1 km 0.078 m, 8 km 5.0 m, 10 km 7.82 m, 100 km 782 m.
- Polar policy: frames refused if < 100 km from polar axis (lat > ~89.1 deg) or |h| > 15 km; 89.0 deg accepted and obeys the same round-trip bound; 90, 89.9999, 89.5, 89.2 refused.
- Identity: one shared ledger keeps IDs when the same source key arrives with different clip/`bounds` attribute (observation_id and geometry_digest change, fid and created=[] do not). IDs are f-<authority>-<10-digit serial>, no geometry/bounds content.

## Gaps (expectedFailure tests, all flip to pass when closed)
1. test_GAP_10000km_altitude_representable: max representable altitude is ~2010 km at the equator (~2032 km at the poles); orbit-scale (10,000 km, GEO) fails closed with PrecisionError (no wrap). Decision needed: widen K_LIMIT (int64 has room to 2^62), or declare a separate space tier.
2. test_GAP_polar_frame_available: no local frame within ~100 km of a pole; polar regions cannot go through the local-frame pipeline. Options: polar-stereographic frame, or ENU with a declared reference meridian.
3-5. test_GAP_manifest_has_bounds / geometric_error / lod-hierarchy slot: manifest (o3e.manifest v1, pipeline.py ~L143) has schema, fixture, frame, identity, terms, observations, relations, products only. Not present anywhere: bounds, geometric error, LOD/hierarchy. features.json records also carry no bounds.
Not testable (no concept exists): bounds that wrap the antimeridian or enclose a pole (no bounds type at all).

## Notes (DEDUCED, not defects)
- Independent ledgers can assign different IDs to the same real feature (serial allocation is per ledger); cross-region ID agreement needs a shared ledger or distinct authorities (test documents this). Relevant to PLN-2 / distributed regional compile.
- ECEF positions at the pole are fine; only ENU frames are the problem.

## Minimal additive-compatible manifest proposal (HYPOTHESIS; not implemented)
Add top-level optional keys to o3e.manifest, null allowed, no semantics beyond declaration, keeping schema_version 1 readers working (extra keys) or bump to 2 via canon.migrate adding nulls:
- "bounds": null | {"crs": "EPSG:4978", "kind": "ecef_aabb_q", "min_q": [i,i,i], "max_q": [i,i,i]} (integer quanta; AABB in ECEF is antimeridian- and pole-safe since it uses no lon/lat). Optional second member "geodetic": null | {"lat_min_mdeg","lat_max_mdeg","lon_west_mdeg","lon_east_mdeg"} where west > east means antimeridian wrap; poles enclosed via explicit "contains_pole": "N"|"S"|null. Integers only (canon forbids floats).
- "geometric_error": null | {"unit": "um", "value": int} (max deviation of delivered geometry from the finest source, integer micrometres), per product if needed.
- "hierarchy": null | {"level": int, "parent": null | manifest-digest, "children": []}; semantics deferred.
- Rule (assert in tests when added): bounds/geometric_error/hierarchy are excluded from feature identity and never touch collision-required geometry.
Whichever fields are added, flip the three GAP tests (remove expectedFailure) and add a bounds-containment check against products.
