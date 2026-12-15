# WEB-3 checkpoint 3 (2026-12-14 ~22:30)

Done since checkpoint 2: generic-core site <data>/web3/site (build 8a0941139ad21e71, scans clean) after two scanner-found
fixes (quantisation margin of the proof set; tint alias for zone-only generic materials); leak estimators (no simple
estimator beats guessing); browser numbers + shots research/places/web3/shots/01-03 (frustum-checked); stable-seed 1x1 vs
2x2: L2 triangles 89.4 % at 1 cm (WEB-2 19 %), building triangles 97.6 % within 1 cm (12.7 % without the flag); facade
signature only 73 % equal -> signature fixed (ints counted as numbers), runs s1x1v2/s2x2v2 in progress (heavy2.sh,
heavy2b.out); baseline runs b1x1/b2x2 dropped (orphan build step of b1x1 stopped by its own session). Regression 91 pass +
1 expected fail (RealRuns test points at the old runs; switch it to s*v2). DESIGN_NOTES C2 + section 5 B written.

Remaining: compare s1x1v2 vs s2x2v2 (and diagnose residual signature mismatches from stored layouts), update RealRuns test
dirs, A results into DESIGN_NOTES, delete intermediates (chunks/s1x1, s2x2, gen_off_*, headtree, ident outputs), df,
WEB-3-final.md, report.
