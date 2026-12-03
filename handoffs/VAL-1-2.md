# VAL-1 checkpoint 2 | implementer Claude Opus | 2026-12-03 | nothing committed

Done: compiler/validate/{__init__,policy,artifacts,report,mesh,geometry,coverage,continuity,clearance,ground,
connectivity,run}.py + DESIGN_VAL1.md; cli.py `validate` subcommand (one parser block + dispatch, lines ~58-70).
Bergen val1 release runs end to end (~25 s total, ~1 GB RSS).
Failed attempts (kept as evidence):
1. building ground probes 0.3 m OUTSIDE the footprint: 312/583 Bergen buildings "floating" = offset x slope bias;
   probes moved ONTO the outline (dwithin 5 mm, plane z at the probe) -> 0 floating. LOCAL-MEASURED.
2. prism "open above base" with a raw ENU z test: 8027 edges flagged = Earth curvature (level base drops r*dr/R,
   ~7 mm per 100 m at 470 m); spherical correction r^2/2R + 10 mm tol -> 0.
3. joints = any plan-coincident boundaries: tunnel floor 170 m below terrain counted as a 170 m "portal step";
   now require opposite sides (antiparallel outward normals), >= 1 shared segment, and underground features meet
   only portal approaches / other underground surfaces. Portal-cut side edges split out (measured, NOT_CHECKED).
Remaining: Rotterdam run + profile, fail-first synthetic tests (compiler/tests/test_validate.py), cache test, old
(out/current) release run, docs/VALIDATION_BASELINE.md, final handoff VAL-1-3.md.
