# REF-1 checkpoint 2 | 2026-12-03 | nothing committed/staged

Code (new only): compiler/real/refline/{__init__,core,build,sites}.py. Scratch runners + results:
/home/tecnagamer/open3dearth-data/build/tmp/ref1/{run_rot.py,run_ber.py,run_gate2.py} -> rot_results.json,
ber_results.json, rot_<wvk>.pkl, ber_<key>.pkl.
Results so far (LOCAL-MEASURED, releases out/m2c/rot_a5 + ber_a5 as the M2-c side):
- deck/approach joint (validate.landing.deck_road_samples on prototype features): 0.0 mm at every joint, 5 roads;
  negative control (independent deck/ground profiles on the same nodes): 159 / 195 mm (Rotterdam), 5604 / 3463 /
  1012 mm (Bergen) -> the validator detects what the shared-row construction removes.
- Rotterdam fidelity vs PC-1 (accepted obs): refline p95 6.8 / 5.9 mm, release p95 57 / 21.5 mm, max 616 / 200 mm.
  vs DTM on approaches: refline p95 53 / 45 mm vs release 40 / 40 mm (refline slightly worse: smoother).
- grade breaks per 0.5 m (centre): refline max 0.31 / 0.34 % vs release 3.0 / 1.9 %; edges 0.6-0.8 vs 3.8-9.7 %.
- gate (window, replace deck group + level-0 road/verge triangles intersecting the footprint): OK both carriageways
  after the slab-clearance taper fix (first runs: DOUBLE_OWNERSHIP slab underside vs terrain at at-grade ends).
  deck-only replacement fails (release level-0 road under the refline deck at the SE end: footprints differ).
  Removed area 14.1-14.7k m2 vs prototype 6.4-6.8k m2: other bridge pieces (cycle paths, verges) not rebuilt = holes.
- Bergen (robust IRLS 8 rounds): deck vs NVDB Z p95 27.5 / 68.9 / 28 mm (release 64 / 4105 / 5622 mm); refline
  rejects 24-41 NVDB Z and 44-185 DTM obs as contradictory; approach edges vs release level-0 p95 2.2-11 m
  (approaches chain into neighbouring Nygardstangen structures / NVDB Z vs DTM conflicts: a terrain/structure problem).
- Plan: chained NWB has junction kinks -> kappa max 0.15-0.18 1/m and plan dev 0.17 m > 0.10 m tol (residual).
Remaining: Bergen gate, renders, test_ref1, DESIGN_REF1.md, research/BNE_REUSE.md, final handoff REF-1-3.md.
