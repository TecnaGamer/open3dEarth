# BRG-2 checkpoint 1 | Claude Opus 5.5 | 2026-12-04 | nothing committed

## Done
- Read AGENTS.md, DESIGN_BRG1, BRG1_SOURCES, test_brg1 (12 xfails), DR1/DR2, VERIFY-1, BRG-1-3, VALIDATION_BASELINE.
- Real facts located (read-only): NVDB raw/nvdb/bergen_slice1/vegobjekter_60_bru.json (NLOD 2.0); latest Bergen
  release out/m3b2/bergen (report.piers: 33 placed, count_basis per bridge); Rotterdam PC-1
  derived/pointcloud/rotterdam_slice1/deck_fits.json (+ work/*.deckcrop.las, laspy 2.7 available, no lazrs/scipy).
- Dutch inventory (LOCAL-MEASURED, 2026-12-04):
  - PDOK WEGGEG OGC API (api.pdok.nl/rws/weggegevens/ogc/v1) has only wegvak_max_snelheden + wegvak_rijstroken.
  - RWS host WEGGEG: geo.rijkswaterstaat.nl/services/ogc/gdr/weggeg/ogc/features/v1 kunstoverweg_kenmerk (3736),
    kunstinweg_kenmerk (3384): Rotterdam slice bbox = 0 features (no Rijksweg in slice).
  - GAR (replacement of KernGis kunstwerken): geo.rijkswaterstaat.nl/services/ogc/gdr/geografische_areaalregistratie/
    ogc/features/v1 kunstwerk_vlak 57047, kunstwerk_lijn 41409, kunstwerkdeel_vlak 178791. Licence CC0 1.0 PUBLISHED
    on data.overheid.nl (80494 vlakken, 82917 lijnen). Rotterdam bbox: kunstwerk_vlak 67 (213 KB; Erasmusbrug parts
    typed only "Vaste brug"), kunstwerkdeel_vlak 128 (378 KB; 4 Landhoofd, 1 Pijler).
  - Downloads + provenance: /home/tecnagamer/open3dearth-data/raw/rws-kunstwerken-brg2/*/items.json(.provenance.json)

## Remaining
Design note, package compiler/real/bridges (facts, structure type, density, DP supports, clearance), tests,
out/brg2 sidecar + report, BNE_REUSE append, final handback.
