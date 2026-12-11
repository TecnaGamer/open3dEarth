# CV-5 PREREG amendment 1 (labelled; made AFTER run 1, results of run 1 stay in REPORT.md as the registered outcome)

Prereg sha256 6ac42179dca407c90c8dcb7e7622bff715d6e169c532518fa4ab60addcdca813. Run 1 output (canonical JSON sha256 d3c0b3b9...) is kept as `<data>/build/tmp/cv5/out1.json`.
Run 1 outcome: cover rules fail everywhere; roof split-half (B-R4) and pavement bars fail; see report.
Amendments (each a defect fix or a post-hoc addition; none relaxes a bar):
- A1 (defect fix, my implementation omitted a prereg condition "inside the truth overlap"): the Fells impervious truth (OSM) is valid only inside the OSM query boxes
  (39.2803..39.2873 N, -76.5964..-76.5903 E); outside them OSM is empty, which inflated the run-1 impervious bias. Run 2 applies the mask. Tree truth already used the lidar overlap.
- A2 (the single permitted repair round, on B-R4 roof split-half): class shares are building-weighted instead of cell-weighted, each building contributing at most
  2500 cells (400 m^2) of weight (weight per cell = min(1, 2500 / n_cells_of_building)), because a few very large flat roofs dominate cell counts. Applied to B-R2..B-R4 shares and the reported table
  shares. Bars unchanged. If B-R4 still fails the task stops on that finding; no further repair round.
- A3 (post-hoc diagnostic, information only): specificity control for roofs: the same footprints translated by 25 m in 8 directions; if the class-share L1 vs the real placement
  is <= 0.10 the roof table is not roof-specific (the aerial colours of everything are alike) and roof colour is declared not attributable to roofs. Also an AUC diagnostic of
  tree-vs-open-ground separability of single colour/texture features (DEV blocks, run before this amendment) is reported.
