# TERR3c-1 checkpoint (design agent, Opus 5.5, 2026-12-06)
Done: read R-TERR3 (6 blocking/other findings), DESIGN_TERR3 rev1, directive, SLOPE_ANALYSIS, DR-1, core.py, BRG4 s4-11, M3T3 (K3/M3-K),
DETAIL1, scene_no PREC (road_car 2 beats water 7), scene.ground_z shore lift, terrain.build_field grading, terrain_adaptive
(face-in-cell rule), validate policy/closure/connectivity, ownership_exact header; coordinator TERR-3-W result (NVDB: 0 % observed
width on K/P roads; 12.1 % slice length observed, all E/F/R; 94.4 % of over-limit area on K/P).
Evidence: /home/tecnagamer/open3dearth-data/out/terr3c/envelope_check.py (+ .json): v1 counterexample F>C at all 9 samples;
v2 escalation (upper fill + lower cut -> m_w 10) leaves 0 conflicts, H(A)=0, H(B)=4, H = smeared DTM between; 40 random
5-segment sets: 0 F>C points after escalation, permutation diff 0.0 m, 4 sets declared NO_CLOSURE; smoothstep peak 1.5,
Hermite slope term max 1.0.
Root-cause reassessment: findings 1/2/3/4 share one root: v1 had heights (H), ownership (arrangement), carriageway (Road.strip),
walls and validators as separate emitters/derivations without ONE level-0 complex and without an independent footprint.
Rev 2 introduces L0C (one arrangement, one evaluator per face, walls as battered envelope faces, discontinuities only at
structure/kerb edges with one emitter) and F_I (independent source footprint).
Remaining: write DESIGN_TERR3.md rev 2 (Write whole file, keep uncriticised text), final handoff handoffs/TERR-3c-final.md.
Continuation: write file; then handoff; hand back <= 8 lines.
