# CV-7 PREREG AMEND1 (post-run-0, LABELLED POST-HOC)

Trigger: B-N0 as written (median NDVI of lidar-tree cells exceeds median NDVI of OSM-building cells by >= 0.15) was run first and FAILED: tree 0.221, building 0.105, diff 0.116
(LOCAL-MEASURED, `<data>/build/tmp/cv7/results_run1.json` stub; run stopped as pre-registered). A diagnostic of band means (not a bar statistic) showed the NIR band is clearly NIR
(RGB-green cells: R 75, G 88, B 76, NIR 186; water NIR 87 vs land ~150), and that 40 % of lidar-tree cells have NDVI < 0.06 (p25 0.055, p75 0.427): the failure is attributed (DEDUCED) to
the lidar-tree truth (earlier epoch, up to several m position offset, class-1 returns >= 2.5 m include non-canopy objects), NOT to the band order. B-N0 as written stays recorded as FAIL.
Change (one repair round only): the band-order gate is replaced by a truth-free test, B-N0b: among valid cells with G > 1.1 R and G > 1.1 B ("RGB-green"), median NDVI >= 0.30 AND >= 0.20 above the
median NDVI of cells with |R-G| < 4 and |G-B| < 4 ("neutral"). Nothing else changes: all bars B-C1..B-C9, grids, blocks, seeds unchanged. Consequence for B-C1: the lidar-tree truth noise
lowers achievable agreement; the bars are NOT relaxed. A second failed gate/repair stops the task.
