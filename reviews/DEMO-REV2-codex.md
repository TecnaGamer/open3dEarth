# DEMO-REV2: Codex read-only review of compiler/ changes 74ac88d..70f814b (2026-12-08)
Static review only (all findings DEDUCED). VERDICT: CHANGES-REQUIRED
Earlier findings: 1, 3, 4, 7 closed; 2 and 5 partial; 6 dismissed.

1. HIGH facade.py:347: open-only filters on the fact's class only; an OPEN-marked fact citing a PRIVATE source is applied and reaches report, layouts and README.
2. HIGH check.py:295: lane envelope measures distance to discrete route samples; thin geometry between samples inside 1.1 m passes.
3. MEDIUM facade.py:1482: band storeys ignore oriel spans; balcony railing can cut through an oriel.
4. MEDIUM facade.py:615/827: a narrow deep canted oriel (2 m wide, 1.2 m deep) gives self-intersecting caps.
5. MEDIUM facade.py:347/1142: non-string `source` passes validation and crashes credit collection.
6. LOW facade.py:1433: rounding after the headroom check can emit geometry marginally below 2.5 m.

Coordinator disposition: fix all six (DEMO-30-FIX). Second repair round on clearance and input handling, so fix the root rules rather than the cases.
