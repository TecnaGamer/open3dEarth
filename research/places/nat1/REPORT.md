# RESEARCH REPORT (short form): NAT-1 natural-environment first experiment, 2026-12-10

Written by the coordinator from the agent hand-off `handoffs/NAT-1-final.md` (the agent could not write this path).
Pre-registration, size estimates and the tile amendment: `handoffs/NAT-1-1.md`, `NAT-1-3.md` and their `.sha256` files
(hashed before any fetch or score). Labels: LOCAL-MEASURED unless stated.

## Question
Can canopy cover, p95 canopy height and tree-top density be predicted from open global layers (ESA WorldCover class,
ETH 10 m canopy height) or a small learned model, using lidar canopy height as truth? Target is statistically right
(owner decision 2026-12-10), not instance-right.

## Data
- Tile A: USGS 3DEP OR_McKenzieRiver_1_2021, 800 m, leaf-on 2021-07, 13.5 pts/m2 (forest).
- Tile B: USGS 3DEP NE_Northeast_1_2020, 1200 m, leaf-off 2020-03-31, 4.4 pts/m2 (open land). The first B window failed
  pre-registered gate G2 (river) and was replaced before any score.
- About 190 MB fetched (each fetch size-estimated first), 92 MB on disk under the data root. No NC data used.
- Licences re-read: WorldCover CC BY 4.0; ETH canopy height CC BY 4.0; 3DEP "without use restrictions" / public domain.
  NASADEM primary page returned 403: UNVERIFIED. 3DEP per-project use-constraint text: UNVERIFIED.

## Results on tile B (bars set in advance)
| Metric | R0 class table | R1 R0 + ETH height | R2 learned (trained on A) | Bar |
|---|---|---|---|---|
| Cover MAE | 0.093 | 0.283 | 0.050 | 0.15 |
| p95 height MAE (m) | 11.0 | 6.05 | 6.80 | 3 |
| Tops density rel. error | 1.67 | 8.46 | 3.39 | 0.30 |
Supplementary: a fitted-in-tile arm R0f reaches cover 0.058 and density 0.344.

Verdict: R2 NOT adopted (beats R0 and R1 on 1 of 3 metrics, needed 2 of 3). Every arm misses the p95 and density bars.
ETH height overstates canopy over open land (R1 worst on cover on both tiles). Within a tile, cover and density can be
fitted; p95 height never reaches 3 m, even with reverse (B to A) and spatial-block checks.

## Determinism
Whole chain run twice at 1 and 2 BLAS threads: 10 files byte-equal; truth recomputed twice identical; perturbed
fixtures detected. Cross-machine re-run NOT done. The learned model is the agent's own numpy GBM (no sklearn).

## Caveats
Two tiles only; tile B is leaf-off with low point density; lidar vertical datum unknown (tile A NASADEM offset +26 m,
uninterpretable); transfer between regions is the open problem.

## Reading
Cover is predictable from a class table plus a small correction; height and tree density are not, from these layers
alone. Next steps worth testing: use more tiles per biome and fit per biome, treat height as a distribution (class
mean and spread) instead of a point value, and compare ETH after correcting its open-land overstatement.
Results and scripts are outside the repo (see the hand-off for paths).
