# TERR-3-S0 final (Sonnet 5.5, 2026-12-06). Not committed. Stage S0 = measurement + fail-first fixtures only; no compiler change.
Files: tools/eval/terr3_s0_extract.py (deterministic extractor, read-only on releases); compiler/tests/terr3/{__init__,common,test_s0_c1,test_s0_control,test_s0_encroach,test_s0_kb,test_s0_rules}.py;
compiler/tests/terr3/fixtures/{c1_cluster,kb_reg3,kb_s2b}.npz (71 KB, 291 KB, 273 KB; extraction re-run gives identical sha256).
Run: `O3E_TEST_TMP=... $PY -I -B -m unittest discover -s compiler/tests/terr3 -t . -p 'test_s0_*.py'` -> 29 tests, 19 pass, 10 expected-fail, 0.7 s.
Sources: REG-3 Bergen a538dbd8 (before), BRG-4 S2b 88ce3587 (after). Frame = validator local ENU.

## Fixtures (label; pass condition; current result)
1. C1 cluster (r 80 m at (161,261); 4 features, 3650 drivable tris, 2528 m2) [LOCAL-MEASURED]. Intended (DESIGN 6.3 [D]): no area > 0.31 and none > 45 deg (conservative; fixture has no source z). Current: 1216 m2 (48.1 %) > 0.15, 1003 m2 > 0.31, 304 m2 > 45 deg. 2 xfail (>0.31, >45 deg), pin + digest tests pass.
2. Known-width control [DEDUCED model of current path on LOCAL-MEASURED arithmetic]: 45 deg hill, 4.0 m bench, 1 m DTM blurred [1 2 1]/4, strip drape with <=2 m lateral stations. 4.0 m strip: max grade 0.125, 0 % over (expected); 6.5 m strip: 50 % over 0.15, max 0.67. Distinguishes supported vs unsupported; 1 xfail (6.5 inferred must not deliver silently).
   Note: the blur alone puts 0.25 m D_g at the 4.0 m edge (passes 0.30 only narrowly): D_g margin on a 1 m blurred DTM is thin.
3. Encroachment [pure D_g function, DEDUCED]: flat corridor law vs 1 m bilinear B_obs over node lattice + strip edge + between stations. 4.0 m observed: 0.25 (<=0.30 pass); 6.5 inferred: 1.25 (fail). 1.5 m terrace wall at t=3: 4 m road 0.0, 6.5 m strip 1.5. Wall only between stations: station-only check 0.0 (misses), area check fails. Edge-only failure (width 4.6: lattice 0.25, edge 0.475) needs edge sampling. Current path D_g == 0 by construction (blind). 1 xfail: compiler.real.corridor (D_g + register) absent; flips when S1a lands.
4. K_B cliff/open edge [LOCAL-MEASURED, windows from validator joints()/closure.run()]: REG-3 windows: 0 road_road joints over 0.05 m step, 0 interior void edges. S2b: 5 over-step joints (start 1.63, 4.22; connector 0.85, 1.35; far 1.29 m) and 4 interior void edges (start 3, connector 1). Whole-release historical 14->24 / 5->14 not recomputed (needs full validate; windows reproduce direction and the 0.85-3 m range, plus a 4.22 m step at the trimmed start). 2 xfail (steps, void edges not above REG-3).
5. R-TERR3b counter-examples as pure functions of the rule text [DEDUCED]: bilinear diagonal (corners 1,0,0,0: centre 0.5 vs 0.0), signed g_long -1.2 passes `<= g_src+0.02`, 40.26 m2 (0.02 x 2013 m) and a 32.5 m2 5 m full-width hole pass the G1 perimeter allowance. 4 xfail; pins that the rule works on legit/gross cases pass.

## Caveats
- Fixture 2/3 use a model of the current path, not the compiler (a real compile of a synthetic scene is outside S0 scope); the C1 fixture is real data.
- K_B windows exclude trees/buildings/lights; void edges counted only inside r-10 m to avoid window-cut artefacts.
- G7/G1 functions encode the DESIGN text as written (6.3, 6.2); if the text is reinterpreted (e.g. |g_long|, boundary length of the longitudinal edges only), edit common.py and the xfail flips.
- Not done (outside the 4 deliverables + rules): graph/node-merge reports, width_source report, F_I builder, G2 population, 6.3 buckets on REG-3 (design S0 list items); graph fixtures (d) and mutation fixtures.
- No edits to ownership_exact.py, policy.py, designs or default output. Disk/CPU: negligible; extraction ran under flock + nice 19.
