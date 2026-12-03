# M1-fix checkpoint 1 | implementer Claude Opus | 2026-12-03 | nothing committed, nothing staged

## Root-cause assessment (DEDUCED)
Not the same root cause recurring in the gate: the reviewer confirms the exact predicates judge the shipped integers.
R01 is a non-conservative pre-validation filter (an implementation defect against ADR 1a.3, "scale never decides");
R08 is report-only; R09 is input-domain validation. R02/R03/R05 are missing source-fidelity / construction checks
(the declared coverage scope cut), R06/R07 are "declared instead of derived" labels/keys. Proceeding with repairs;
recurring pattern for R06/R07 is noted for the final hand-off.

## Done
- Fail-first: compiler/tests/test_m1_fix.py + fixtures_rca (m1r01_cancellation_flat_steep in MUST_FAIL,
  m1r08_skinny_stack). All 11 tests failed on HEAD code: build/tmp/m1fix/failfirst_gate_partition.txt.
- ownership_exact.py (@2): mixed_phase_mask = exact certified tilt exclusion (cos^2 tilt > cos^2(theta_F - alpha),
  integer predicate through _filtered); _brute disables exclusion (all-pairs reference); _approx_heights certified
  (FE quotient bound, exact Fraction recompute when > 2^14 V); domain checks |p| < 2^62 before subtraction, Policy
  bounds (mm <= 1e6, den <= 2^24), INVALID_CROSSING for out-of-domain clearance; validator_digest() added.
- meshing.py (mesh@3): _membership on set_precision(1 mm) snapped polygons (main + layers);
  check_owner_preservation (coverage, gain within buffer 2 mm, no face inside erode(higher-precedence, 2 mm)) run in
  conform_partition; raises OwnershipTransfer. Discriminating property test verified to fail with raw membership.
- New tests pass (11). Gate suite (test_ownership_exact/test_ownership/test_evidence) running ->
  build/tmp/m1fix/gate_suite.txt.

## Remaining
R07 (ownership key: validator_digest + library identities in scene key), R04/R05 (Bergen portal assertion, cull
derived sides), R03 (displacement provenance + bound), R06 (assertion vector required; OBSERVED footprint after
trim; relation order INFERRED), then clean compiles Rotterdam + Bergen (before numbers: handoffs/M0-S2-2.md), full suite.

## Checkpoint 2 (~60 tool calls)
Done since: R07 (ownership key += implementation_identity() {version, module sha256, numpy, shapely, GEOS} and
claim_rule; scene key += runtime_libraries() {numpy, shapely, GEOS, pyproj/PROJ, rasterio/GDAL}); R05 (interrupted
bore run rejected whole + reported `tunnel_runs_without_cover`; fp = emitted faces); R04 (test_bergen: mouth exemption
is now mouth_problems(): bore-ceiling/own-portal-floor pair, seam >= 0.9 w with THIS run's floor, overlap within
H*(tilt+D/R)*1.25+2 mm of the seam; mutation test for deep intrusion / tunnel road / other portal); R06 (assertion
vector must name exactly the defaults, legacy empty normalized; footprint OBSERVED only if emitted == source within
2 mm Hausdorff; Bergen relation order INFERRED; Rotterdam order INFERRED vs derived remainder); R03 (step_level_rule
lattice_round <= T / ground_lift / cap; per-feature z_source_mm, z_edits, z_displacement_mm; z_shore_lift_max_mm on
draped features; pond_below_{min,max}_ring_mm; report.displacement per rule; level0_upper includes shore_upper()).
Gate suite + test_m1_fix: 40 OK (build/tmp/m1fix/gate_suite2.txt) before the R03-R06 scene edits.
Next: unit tests for R03/R05/R06 in test_m1_fix, real-data assertions in test_real/test_bergen, clean compiles.
