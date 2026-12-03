# M1-fix hand-off 2 (final) | implementer Claude Opus | 2026-12-03 | nothing committed, nothing staged

## Root-cause verdict (DEDUCED): repair, not redesign
The ADR root cause was "a gate checks a stand-in for the shipped output". The reviewer confirmed (DEDUCED) that the
exact predicates judge the shipped integers. The findings do NOT show the gate checking a proxy again:
- R01 is one non-conservative pre-validation filter (float tilt), an implementation defect against ADR 1a.3
  ("scale never decides"); fixed by an exact predicate, and brute mode is now a true all-pairs reference.
- R08 is report-only; R09 is input-domain validation.
- R02/R03/R05 are missing source-fidelity / construction checks OUTSIDE the gate (coverage was a declared scope cut);
  R06/R07 are "declared instead of derived" labels and keys.
Recurring pattern worth watching (DEDUCED): R06/R07 are the same family as review-2 J/E: a value DECLARED (a version
string, a label by source type) instead of DERIVED (code digest, meet over actual effects). Fixed here by derivation
(validator sha256, library identities, footprint fidelity test). If a third round finds another declared-not-derived
key/label, recommend a single derivation registry (each assertion and key computed from its inputs, never written).

## Repairs (ADR-reassessment.md status items xiv-xxi)
- R01 ownership_exact.mixed_phase_mask: exact integer exclusion cos^2 tilt > cos^2(theta_F - alpha) through the
  float-filter/exact-fallback path; `_brute=True` includes every triangle. VALIDATOR_VERSION ownership-exact@2.
- R08 _approx_heights: FE quotient + rigorous bound; rows with bound > 2^14 V (~30 um) recomputed with Fraction.
- R09 |p|,|o| < 2^62 before int64 subtraction; Policy mm <= 1e6, ratio den <= 2^24; INVALID_CROSSING.
- R02 meshing (mesh@3): membership = lowest rank covering > 1/2 of the face area (raw source); fail-closed
  check_owner_preservation (coverage; face within buffer(owner, 2 mm); no face inside erode(higher-precedence, 2 mm)),
  on the main level and the tunnel layer. FAILED ATTEMPT: snapped-polygon point membership (set_precision) failed
  the new check on real Bergen data (3 wedge faces 2.06-2.41 mm outside their owner, mismatch between per-polygon
  snapping and the shared arrangement): replaced by the area rule (61 of 324,445 Bergen faces change owner).
- R04 test_bergen: key-prefix exemption replaced by mouth_problems(): pair must be (bore ceiling, floor of a portal
  of the same tunnel), seam with THIS run's floor >= 0.9 w, overlap within H*(V-up tilt + D/R)*1.25 + 2 mm of the
  seam; mutation test: ceiling extended 3 m over the approach, tunnel road as upper, another tunnel's portal: all
  rejected. Gate unchanged.
- R05 scene_no._bore: a run with any uncovered floor vertex is rejected whole + `tunnel_runs_without_cover` + note;
  fp = emitted faces. (Bergen has no such run: output unchanged.)
- R03 per-feature z_source_mm / z_edits / z_displacement_mm (buildings NL+NO, piers), z_shore_lift_max_mm (draped),
  pond_below_{min,max}_ring_mm, report.displacement {rule: count, max_abs_mm}; declared bound: step_lattice_round
  <= T = 50 mm; step_ground_lift / step_cap / min_height_clamp / deck_clamp / slope_raise are named, height INFERRED;
  level0_upper includes shore_upper() (cells touched by a shore vertex).
- R06 assertion vector must name all assertions (legacy empty normalized, partial -> INCOMPLETE_ASSERTIONS);
  footprint OBSERVED only if emitted == source within 2 mm Hausdorff (both ways); NVDB pair order INFERRED; BGT order
  INFERRED against the derived remainder.
- R07 ownership key += implementation_identity() (version, module sha256, numpy, shapely, GEOS) + claim_rule; scene
  key += runtime_libraries() (numpy, shapely, GEOS, pyproj, PROJ, rasterio, GDAL).

## Fail-first evidence (LOCAL-MEASURED)
build/tmp/m1fix/failfirst_head.txt: compiler/tests/test_m1_fix.py run against a HEAD (5247a0d) copy of compiler/:
20 of 21 fail (10 FAIL on behaviour: R01 fixture OK on HEAD, R02 transfer, layer transfer, random R02, R05 strip,
R06 partial vector + NVDB order, R08 clearance report 0 mm, R09 wrap + domain; 10 ERROR = new API or warning-as-error);
the passing one is the covered-run positive control. Mutation checks: float prefilter reinstated -> R01 conflict
lost (test); raw point membership -> 4 R02 tests fail (scratch mut.py); version-only ownership key -> R07 test fails
(scratch mut2.py).

## Measurements
LOCAL-MEASURED, single runs, sequential, nice 19, 6 threads, load 4-11 (other agents' processes; timings noisy).
"before" = a HEAD 5247a0d copy of compiler/ (scratch), "after" = working tree; fresh dirs build/tmp/m1fix/bench/,
log + per-run json/verify/warm there; summary script scratch summ.py.
| | Rotterdam before | Rotterdam after | Bergen before | Bergen after |
|---|---|---|---|---|
| clean compile wall | 118.1 s | 165.6 s | 32.3 s | 40.7 s |
| peak RSS (self) | 1,835,160 KiB | 2,307,684 KiB | 1,220,316 KiB | 1,226,156 KiB |
| release bytes | 136,416,745 | 136,864,158 | 79,806,203 | 80,092,478 |
| out dir bytes | 384,991,637 | 386,197,065 | 225,828,887 | 226,617,750 |
| features | 2,948 | 2,948 | 1,404 | 1,404 |
| OBSERVED / INFERRED (feature kind) | 15 / 2,933 | 15 / 2,933 | 0 / 1,404 | 0 / 1,404 |
| footprint OBSERVED / INFERRED | 2,579 / 369 | 2,460 / 488 | 585 / 819 | 582 / 822 |
| height OBSERVED | 21 | 21 | 782 | 782 |
| relation order | 22 OBSERVED | 22 OBSERVED | 175 OBSERVED | 175 INFERRED |
| stacked (declared) | 1,400 (22) | 1,398 (22) | 1,149 (175) | 1,150 (175) |
| verify / warm rerun | OK / 1.5 s, 0 actions | OK / 1.6 s, 0 actions | OK / 0.8 s, 0 | OK / 0.9 s, 0 |
Release digests after: Rotterdam 82f808ecd5a4..., Bergen f3874fb4a864...; identical in an independent earlier dev
compile (build/tmp/m1fix/dev_{rot,bergen}) and test_real/test_bergen byte-determinism tests pass.
Gate: mixed-phase triangles 111,934 (Rotterdam) / 79,413 (Bergen), tilt fallbacks 0; steep candidates 126,782 /
45,680 (before 126,786 / 47,083: the exact exclusion is at least as tight as the float one on real data).
Cost (DEDUCED + LOCAL-MEASURED on Bergen level 0: area membership 3.8 s + owner check 3.8 s for 324k faces): the
Rotterdam +47 s / +0.47 GB is mostly the area-majority membership and the owner-preservation overlays on every level;
not optimized (candidate: skip faces whose rep is > 2 eps from every candidate boundary).
Displacement (after): Rotterdam max |edit| step_lattice_round 50 mm (343), step_cap 99 mm (2), min_height_clamp
312 mm (6), deck_clamp 47,694 mm (1); Bergen step_lattice_round 50 mm (577), slope_raise 12,502 mm (251), shore lift
51 mm (7 features), pond 588 mm below its highest ring ground point (1).
Tests: test_m1_fix 21 OK; gate suite (test_ownership_exact, test_ownership, test_evidence, test_m1_fix) 40 OK
(build/tmp/m1fix/gate_suite2.txt); test_bergen + test_real 26 OK in 529 s (build/tmp/m1fix/suite_real.txt);
full suite (once, build/tmp/m1fix/suite_full.txt): 174 tests, 173 OK, 1 FAIL =
test_real determinism (r1 82f808ec... = the benchmarked release, r2 22ab16ed...). Cause (LOCAL-MEASURED timing,
DEDUCED mechanism): a concurrent agent (PC-1) created compiler/real/pointcloud.py at 14:30:17, between r1 and r2;
pipeline_real.code_digest() hashes every compiler/real/*.py, so the manifest identity changed. A solo rerun
(suite_det_rerun.txt) failed the same way: pointcloud.py was rewritten again at 14:35:55 during it (both digests now
differ from 82f808ec). Evidence that M1-fix output is deterministic: identical release digests in three independent
compiles of the same tree (dev_rot, bench after_rotterdam, GEO-1's run) and test_real/test_bergen passing in
suite_real.txt before pointcloud.py existed. Coordinator: rerun test_real once compiler/real/ is quiescent.

## Concurrent work in the same tree (affects attribution)
GEO-1 (geodesy transform: coordinates.py, rd.py, utm.py, sources_no.py, regions/*.json, pipeline_real.py,
geodesy.py) edited the working tree 13:51-13:57, during this task; PC-1 added pointcloud.py at 14:30. "after"
numbers are therefore M1-fix + GEO-1 vs HEAD; GEO-1 reports the same release digests (82f808ec / f3874fb4). The
stacked -2/+1 deltas and part of the time delta cannot be attributed between the two (HYPOTHESIS: time mostly M1-fix
membership/check, per the Bergen measurement). pipeline_real.py carries both agents' edits (mine: runtime_libraries,
_versions "libraries", ownership key implementation/claim_rule).

## Residuals / open
- Bergen decks are built before the shore set exists (scene_no run order), so level0_upper during deck construction
  omits shore lift; bounded by the shore rule to <= T + 1 mm above wl (DEDUCED); the gate still judges the output.
- footprint_kind is strict: features clipped by the region box get footprint INFERRED (DEDUCED honest, maybe
  over-strict; a declared tiling exemption would be a policy decision).
- Ground lift / deck clamp edits are unbounded construction choices (Rotterdam max deck_clamp 47.7 m on one building;
  Bergen max slope_raise 12.5 m): now recorded and INFERRED, not bounded; whether to reject large edits is a policy
  decision for the coordinator.
- OWNER_EPS_MM = 2 mm is a declared construction bound (snap displacement <= sqrt(2)/2 mm plus margin), not a gate
  tolerance; acute wedges could exceed it and would fail closed.
- Relation creation still uses a footprint-overlap area > 1 m^2 heuristic (pre-existing); a declared crossing with
  no overlap fails closed in the gate (CROSSING_WITHOUT_OVERLAP).
- Coverage obligations, steep interpenetration, undeclared-stack certification: still NOT_CHECKED (scope cut).
