# GROUND-12 checkpoint 1
Done: located geometry via in-process capture (scratchpad cap.py/cap.pkl; compile of ground11r region). Findings so far (LOCAL-MEASURED, ramp08 = way/1017844034#ramp1~2, centre local (197.59,-220.20)):
- Black strip = ordinary/flare-wedge kerb walls (feature way/<id>#kerb, material kerb_stone, 52-67 mm high lip along the ramp's road edge); the GROUND-11 walk-material change only covered the returned walls (ramp#kerb), not the flare wedge walls. Dark wedge walls at ramps 09/10 same cause (hypothesis, to verify).
- Returned walls: facing correct (166/166), vertices coincide with surface vertices (400/400), edges exist in surface mesh (171/172): no cracks there.
- A real hole: ramp08 surface has an open 0.10 m step along local (-1.26,1.91)->(-0.92,1.86) (high triangle 1.80 vs low sheet 1.70-1.73) with no wall; 16 uncovered stepped boundary pairs on 4 ramps (5-102 mm). Suspect F|M (flare to margin) edges have no wall (ret = C|M, ret_f = C|F only).
Remaining: confirm with group capture (cap2.py), implement fix (walls for F|M edges + flare wedge walls walk material), tests, builds.
