# PAV-1 checkpoint 4 (round 1 built and scored; fix round running), 2026-12-10

- Round 1 build `<data>/out/pav1` (o3e_fellspoint_14), 251.9 s wall. Scores `<data>/build/tmp/pav1/round1/`.
  V1 met (4 planes, 26.35 vs lidar 26.09-26.71 deg), V2 NOT met (apex 8.314 vs lidar ridge 7.743, 0.571 > 0.5),
  V3 met (0.04), V4 met by INFERRED prior 0.8 m (footprint is the roof outline), V5 met (0.06 m, top 9.57),
  V6 met (12), V7 met, V8 met, P1 met (brick 90.7 %), T1 met (+0.087 %, bench 1,392 tris), T2 equal per tile,
  I1 met, I3 (Fells no-flag diff -rq) empty, check/zip ok. Tests: pav1 18 OK; gen4, gen1, tex1, roof1, demo29,
  fells5, fells8 OK; fail-first on HEAD: import error.
- Look (round 1): pavilion reads as a hipped pavilion; defect: sky visible in the 0.8 m ring between the inset walls
  and the footprint (no ground under released footprints). Fix: stone apron ring at max(base, lidar ground)+0.01.
- 2 pavilions: the kiosk and f-...1039 (hip hut on a raised deck, ground 9.76); view `o1039` added for the look.
- E3 tag learning made 18 paving_stones walks brick (2,954 m2) incl. the Waterfront Promenade: INFERRED, unverified.
- Remaining: fix-round results, Rotterdam identity (`rot.out`), section 6 of DESIGN_PAV1.md, PAV-1-final.md.
