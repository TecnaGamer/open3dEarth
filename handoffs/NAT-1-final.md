# NAT-1 final hand-off (E5 NAT-0 and E6 NAT-1), 2026-12-10

Verdict: R2 (own integer-table GBM, trained on forest tile A, tested on open-land tile B) NOT adopted: beats R0 and R1 on
1 of 3 metrics (cover MAE 0.050 vs 0.093 / 0.283); loses p95 height (6.80 m vs R1 6.05 m; bar 3 m missed by all arms)
and tops density (rel. error 3.39 vs R0 1.67; bar 0.30 missed by all; R0f supplementary 0.344). LOCAL-MEASURED.
Tiles: A = 3DEP OR_McKenzieRiver_1_2021 (800 m, leaf-on July 2021, 13.5 pts/m2); B = 3DEP NE_Northeast_1_2020 (1200 m,
leaf-off 2020-03-31, 4.4 pts/m2). First B window failed pre-registered gate G2 (river) and was replaced before any score
(handoffs/NAT-1-3.md). Pre-registration hash: handoffs/NAT-1-1.sha256 (written before fetch and scoring).
Determinism: whole chain run twice (1 and 2 BLAS threads) byte-equal (10 files); truth recomputed twice identical;
perturbed model table and truth detected. Cross-machine re-run NOT done.
Downloads: about 190 MB network (EPT nodes 88.1 + 49.0 rejected + 51.4 MB, estimated by HEAD before each fetch) plus tiny
raster windows; 92 MB on disk under /home/tecnagamer/open3dearth-data/raw/nat1/. Licences re-read (quotes in report):
WorldCover CC BY 4.0, ETH CC BY 4.0, 3DEP "without use restrictions" / public domain; NASADEM primary page 403: UNVERIFIED.
Caveats: tile B leaf-off; own GBM (no sklearn); ETH overstates canopy over open land; lidar vertical datum unknown for A.
Coordinator note on NC licences: noted; nothing NC used; no extra fetch.
Scripts: /home/tecnagamer/open3dearth-data/build/tmp/nat1/. Results: /home/tecnagamer/open3dearth-data/derived/nat1_2026-12-10/.
Report: NOT written to research/places/nat1/REPORT.md (the write tool refused for subagents); full text is in the
hand-back message instead. Nothing committed. check_public_text not yet run on the report (file absent).
