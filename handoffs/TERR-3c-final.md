# TERR-3c final (design agent, Claude Opus 5.5, 2026-12-06). Design revision only; nothing committed; no production code/config/gate edits.
Deliverable: compiler/real/DESIGN_TERR3.md rev 2 (change log Appendix B maps every R-TERR3 finding to sections). Checkpoint: handoffs/TERR3c-1.md.
Root-cause reassessment (AGENTS.md, second round) [D]: rev 1's findings share one root: heights, ownership, carriageway mesh, walls,
junction attribution and the validator footprint were separate emitters/derivations. Rev 2 adds two authoritative objects:
L0C (one snapped level-0 arrangement; one owner + one evaluator per face; corridor surfaces continuous, walls = escalated steep
envelope faces 1:10; discontinuities only on structure/kerb/water/building edges with two traces and ONE emitter) and F_I
(intended footprint from source + versioned width_rules, recomputed by the validator, never from the candidate).
Evidence [M]: /home/tecnagamer/open3dearth-data/out/terr3c/envelope_check.{py,json} (synthetic, numpy, nice 19, 1 thread, python -I):
reviewer counterexample: rev-1 F>C at 9/9 samples; rev-2 escalation (upper fill + lower cut -> m_w 10) closes it, H(A)=0, H(B)=4,
observed smeared DTM preserved between; 40 random 5-segment sets: 0 F>C after escalation, 0.0 m permutation difference over all
120 orders, 4 sets declared NO_CLOSURE; smoothstep peak dw/du 1.5 (added grade 1.5|delta|/L_w), Hermite slope term max 1 (+|gamma|).
Folded in coordinator TERR-3-W [M]: NVDB has 0 % observed width on K/P roads (94.4 % of over-limit area); width provenance contract
838 Kjorebane -> 583 Kjorebane -> 838 Dekke (DERIVED upper bound) -> default_lanes (INFERRED, never OBSERVED); D_g <= 0.30 m [E]
displacement limit with WIDTH_UNSUPPORTED fallback (legacy in default build); expected [D]: C1 cannot be default on NVDB + 1 m DTM.
DR-1 used only as [P?] priors (N200 slopes); no N100 number encoded (all NOT FOUND).
Partially resolved / open: (1) width truth: blocker made explicit but unlifted (needs user decision on FKB/OSM/point cloud/design rule;
licence NLOD 1.0 vs 2.0 open); (2) battered 1:10 walls are a representation choice (wall top position off by h/10) chosen to avoid the
(0,T] taper gate limit; vertical corridor walls stay unsolved; (3) portal cut-wall end and M3-K kerb-group end at corridor run ends are
specified as rules + fixtures, not proven; (4) junction rank and Hermite gamma term are priors [H] (may flatten real steep approaches,
measured by G2 junction windows); (5) F_I independence is data-path only (same rule logic), covered by mutation fixtures;
(6) cost of L0C unmeasured; (7) per-face classification by active term needs switching-line tracing (mixed faces counted).
Assumptions: numeric defaults marked [E] fixed before measurement (d_max 8 m, m_w 10, mf/mc 0.67, dg_max 0.30 m, L_w0 10 m,
dz_merge 0.5 m, tolerances in 6.2). Failed attempts: first Lipschitz metric ignored segment grade (fixed; residual excess 0.11 is a
central-difference artefact). Next: independent review of rev 2 (different family), then S0 (measurement + fail-first on current path).
