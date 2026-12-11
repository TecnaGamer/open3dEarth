# ACC-2 checkpoint 2
Done: producer baseline reproduces PIER-1 sha 7196a55b (C1) and remap(pier1->28b) reproduces 450c3567 exactly. Ladder run (<data>/build/tmp/acc2/ladder, sha 557995c7...): corrected 542 -> 693 (+108 unregularised rung, +43 form-aware G3 only); G6-refused 0254, 0689, 1969 get unregularised shells (pass G6 on their own outline); Pendry (0043) still box. C7 MISSED: shell triangles 136,132 -> 168,488 (+23.8 % vs bar +10 %); to be reported with options (level-wide effect measured in build).
Footprint check: 11 buildings differ from the PIER-1 release by <= 0.003 m2 (rounding), all pre-existing except 1076 (kept->corrected, 0.0007 m2).
Running: chain (compile, remap, pav, roof, build, check, zipcheck, det) tag acc2, level o3e_fellspoint_29, log <data>/build/tmp/acc2/chain.log, out <data>/out/acc2.
Remaining: ident12.sh runs (Rotterdam + Fells release), ACC-1 scripts on new build, renders (6 buildings), SCORES.md, ACC-2-final.md, check_public_text.
