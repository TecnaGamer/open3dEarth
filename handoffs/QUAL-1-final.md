# QUAL-1 final (Opus 5.5, 2026-12-07). Nothing committed.

## Deliverables
- docs/VALIDATOR_TRIAGE.md: all 26 Bergen and 22 Rotterdam failing subchecks, with n and severity, grouped by verified
  root cause: TERR-3, COMPILER, DATA or ARTEFACT.
- Fix C1: compiler/real/scene.py (`_plan_level0_structures`, `_release_level0`, compose() calls them) and
  compiler/tests/test_qual1.py (6 tests, fail-first).
- Validator artefacts are reported with counterexamples (section "Counterexamples" below). No validator code was
  changed, and ownership_exact.py, policy.py and compiler/real/corridor/ were not touched.

## Headline findings
1. ARTEFACT A1 (LOCAL-MEASURED): 1092 of 1109 Bergen and 494 of 499 Rotterdam ground_holes are the plan strip under
   plumb building walls, which lean by d/R_earth in the tangent ENU frame. The lean matches n_z = -(n_h . r)/R with
   corr 0.989 and median relative error 0.8 % (Bergen). The same mechanism explains 68 of 72 Rotterdam
   road_surface_holes and most domain_coverage slivers. There are 17 real holes in Bergen (0.71 m2) and 5 in
   Rotterdam (2.82 m2).
2. ARTEFACT A2 (LOCAL-MEASURED): Bergen road_vs_source does not mask the NVDB z sentinel -999999 (np.nan_to_num leaves
   it), which shifts 3 Lungegardskaien segments 42-50 m in plan. With it masked, uncovered length goes from 607.5 to
   416.9 m and road beyond reach from 891.1 to 0 m2. The subcheck still FAILs on Gangfelt (DATA).
3. Most bridge-related failures come from rejected bridge groups: Bergen Nygardstangen (BRG-4b, deferred to TERR-3)
   and Rotterdam Erasmusbrug (BRG-3/REF-3). drivable_slope and road_road_steps (grade breaks only, steps <= 8 mm) are
   TERR-3.
4. COMPILER bug fixed (C1): a BGT pijler at level >= 1 (precedence -1) cut pand 2534, was then dropped as
   pier_no_headroom, and left a 1.66 m2 shaft with no surface at any level. It is the largest real hole in either
   region.

## Fix: tests
- Fail-first: scratch failfirst.py monkeypatches `_release_level0` to a no-op, which reproduces the pre-fix behaviour
  (the dropped pier stays in level 0 unplanned). 5 of 6 tests FAIL (196 of 200 m2 covered; wall levels left on the
  vanished ring). With the fix, 6 of 6 pass. Regression suites test_m1_fix (21), test_edge1 (2), test_m3t3 (22),
  test_detail1 (24) and test_perf2 (14) all pass. The full suite was not run.

## Real data (out/qual1/, run.sh; working-tree code = a8d678c + this diff; compiler code otherwise equal to REG-4's 76471b0)
- Rotterdam (release 4c24b06d..., compile 756 s, 2.72 GB): exactly one feature changes, pand 2534
  (1029 -> 982 triangles; the pier's 1659778 mm2 is now part of its roof). The other 5233 features are byte-identical.
  assets.glb, instances.arrow, ledger.json and materials.json are sha256-identical. bridges.json and markings.json
  differ only in input digests. ownership.json differs only in that stack's stats. The manifest gains
  scene.report.released_level0. Validator: 22 -> 22 FAIL. ground_holes 499 -> 498, no-surface area 10.45 -> 8.79 m2,
  largest hole 1.66 -> 0.91 m2. pier_vs_source is unchanged (the pier is still not built: D4).
  Details: out/qual1/cmp_rot.txt and raw/rot_qual1_validate.validate_report.json.
- Bergen: Bergen does not use this code path (NorwaySceneBuilder has its own compose). The 2-thread build (as REG-4) is sha256-identical to REG-4 in all 11 product files except manifest.json (code digests only). The validator gives 26 -> 26 FAIL with identical statuses, counts and measures. Compile 160 s, 1.79 GB.
- NEW finding (LOCAL-MEASURED, not caused by this change): Bergen markings.json depends on the BLAS/OMP thread count. At 1 thread, 868 runs_q integers differ from the 2-thread build by exactly 1 quantum (2^-17 m), and every surface product is identical. Rotterdam markings coordinates are thread-independent in this pair of runs. This is a determinism-contract defect in the markings drape (owner: MARK/RUST determinism). Root cause not isolated.
- Note: the shared working tree is being edited concurrently by another agent (native_bridge.py, pipeline_real.py,
  scene_no.py, tests, workflows). Its native_bridge.py had a SyntaxError at 11:22, so compiles run from
  out/qual1/frozen (git archive a8d678c + my scene.py and test_qual1.py). My diff in the working tree touches only
  compiler/real/scene.py (2 hunks) and adds compiler/tests/test_qual1.py, docs/VALIDATOR_TRIAGE.md and
  handoffs/QUAL-1-*.md.

## Counterexamples (validator unchanged)
Scripts (cex.py, failfirst.py, holes.py, sliver*.py, tilt.py, realholes.py, rsh.py, rvs.py, zone.py): /home/tecnagamer/open3dearth-data/out/qual1/scripts/ (load.py caches scenes; run from that dir).
- Plumb wall: a 10 x 10 m building, 20 m high, at x = 250..260 m with its top ring shifted +x by H*x0/R (0.785 mm).
  Terrain is a box with exactly the base ring cut out, triangulated with constrained Delaunay. `coverage.run` gives
  ground_holes FAIL, 1 hole, 0.00785 m2 = H*d/R x 10 m. There is no physical gap.
- Sentinel: `S.ToFrame(frame_record, crs).enu(x, y, np.nan_to_num([-999999.]))` against `h = 2` for the first vertex
  of 3027353-3-3 gives a 50.13 m plan shift (|xy| 320 m).

## Assumptions / open
- Severities are the VAL-2 rubric (ESTIMATE). Markings (C7), buildings sunk (C5) and Rotterdam centreline_profile
  outside bridges (D3) were not root-caused per item.
- Residuals of the fix: (1) when released faces go to a draped non-water receiver next to water, set_shore is
  recomputed, but deck clamps were already computed with the old shore set (does not occur in either region).
  (2) building_no_admissible_top drops (0 in both regions) still orphan their faces.
- Shared lock: the first attempt timed out after 600 s waiting for other agents' compiles (lic3, terr3v1). It was
  re-queued with a 3600 s wait.
