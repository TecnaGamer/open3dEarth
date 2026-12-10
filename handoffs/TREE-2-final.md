# TREE-2 final (2026-12-10): CHMv2 street trees for Fells Point: INSUFFICIENT EVIDENCE
Model: Claude (research+measurement). Nothing committed. Full detail: research/places/tree2/REPORT.md, PREREG.md.
- Terms (PUBLISHED): AWS v2 registry, YAML, Zenodo, paper = CC BY 4.0; arXiv text says "DINOv3 license"; coordinator addendum read it (likely applies to the model, unresolved); Maxar imagery underneath. Nothing enters a build until settled in writing.
- Coverage: tile 0320100330 (129.5 MB, not downloaded); only the 55 KB window range-read. Integer-metre heights, 1.19 m px, acquired 2019-03-12 (78 %) / 2019-10-05.
- PRIMARY (pre-registered, zero shift): street-zone base precision 0.04-0.07 (3/55 dev, 2/48 held-out), below lidar base 0.34. 288-rule grid: no rule at 0.90 (best n>=25: 3/32). Held-out not run. Verdict: insufficient evidence.
- Diagnostic: map is displaced about 4-7 m from the register. EXPLORATORY shift fitted on dev truth (-4,+5 m): best n>=25 is 28/45 = 0.62 (selected of 288, optimistic), still far from 0.90, about equal to the best lidar rule (0.56). No recall/height-bias numbers (no admitted set).
- Scripts: <data>/build/tmp/tree2/measure_chm.py, diag_reg.py (read the owner-only layer; outputs aggregate only). No admit-policy design proposed.
