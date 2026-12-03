# RESEARCH BACKLOG (20 workstreams) with dependencies and priority

Priority = architectural impact (H/M/L). "Needs" = findings required first. Wave 1 = proposed first dispatch.

| WS | Topic | Issues | Impact | Needs | Wave |
|---|---|---|---|---|---|
| 01 | Canonical world representation, semantic geometry | A1,A3,A8,B1,B6 | H | - | 1 (2 families) |
| 02 | Multi-source fusion, conflation, uncertainty | D1-D3,C3 | H | 14 (rights) | 1 |
| 03 | Road alignment, cross-sections, junctions | A1,A2,A5,A7,A9 | H | 01 (interface) | 1 |
| 04 | Bridges, interchanges, grade separations | A1,A2,A6,D2 | H | 03 | 2 (with 03 partial) |
| 05 | Tunnels, underground, excavation | A3,A4 | H | 01 | 2 |
| 06 | Terrain, cliffs, cuttings, walls | A5,A8,B1 | H | 01 | 2 |
| 07 | Water, coast, rivers, bathymetry | A4,B5 | M | 01,14 | 2 |
| 08 | Photogrammetry, LiDAR, alternative 3D | B1,C1 | M | 14 | 3 |
| 09 | Street-level imagery, localization, CV | A9,C3 | M | 14 | 3 |
| 10 | Buildings, roofs, facades | C1,C2 | M | 01,02 | 3 |
| 11 | Vegetation, ecosystems | B6 | L | 01 | 3 |
| 12 | Materials, procedural detail | A8,A10,C2,B8 | L | 01 | 3 |
| 13 | Navigation, traffic, dynamic environments | A11,B7,C5 | M | 03 | 3 |
| 14 | Datasets, licensing, acquisition, redistribution | D1-D5 | H (gates everything) | - | 1 |
| 15 | Geodesy, planetary coordinates, spatial indexing | B3,B4,E4 | H | - | 1 |
| 16 | Offline compilation, distribution, incremental builds, determinism | E1-E4 | H | 01 | 1 |
| 17 | Storage, compression, dedup, hosting economics | E1,E6 | H | 01,16 | 1 (survey) |
| 18 | Planetary rendering, streaming, client perf | E5,E6 | M | 17 | 2 |
| 19 | Interoperability standards, SDKs | F1-F10 | M | 01 | 1 (survey) |
| 20 | Validation, verification, QA | all, E7 | H | - | 2 |

## Highest-impact research questions
1. Which representation family can hold stacked roads, tunnels, cliffs and water volumes with one owner per surface, within storage budget? (WS01, 17)
2. Can road geometry be solved as parametric alignment constraints first and terrain derived, without per-tile dependence? (WS03/04/06)
3. What coordinate/index scheme gives exact antimeridian/pole behaviour and tile-invariant domains? (WS15)
4. Which sources are legally usable for redistributable derived products (OSM ODbL, Overture, Copernicus DEM, Mapterhorn/lidar, imagery, Mapillary)? (WS14)
5. What reproducibility contract is achievable for geometry solving across CPUs/threads? (WS16)
6. Bytes per km2 by environment for candidate representations. (WS17)
7. How should conflation/identity survive source updates? (WS02)

## Experiment candidates (Phase 3, not yet authorized)
Synthetic stacked interchange with invalid fixtures; tile-shift invariance; rebase invariance; cross-arch rebuild diff; byte-density sample for 8 environment types; antimeridian/pole round-trips.
Benchmark sites to verify (location + data availability): Almondsbury, LA Four Level, Fort Pitt, Miami, I-405, Nurburgring, Stelvio, Stuttgart, Elbtunnel, Fort McHenry, Burnley, DC, Manhattan, Brazil coarse-DEM roads, polar.
