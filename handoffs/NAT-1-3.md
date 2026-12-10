# NAT-1 AMENDMENT 1 to NAT-1-1.md (written before any scoring; no held-out number existed)

Reason: pre-registered gate G2 FAILED for the first tile B window (E 667200 N 4734500, 1200 m): only 89.1 % of 10 m
cells held a class 2 point (bar 95 %); the window contains the Missouri River (WorldCover water class and lidar class 9;
classes 1: 1.30 M, 2: 5.02 M, 9: 0.19 M points), where there is no ground class. G1 was 95.3 % (pass). Per the
pre-registration the window is replaced (no score had been computed for any arm; only the truth gates were seen).
New tile B: same project NE_Northeast_1_2020, UTM 14N, E 671400-672600, N 4731100-4732300 (1200 m). Chosen from a
WorldCover 30 m class scan: no water class, built-up below 1 %, tree class 10-25 %, cropland above 40 %; all four
corners and the centre confirmed to have lidar (2.3 to 8.9 pts/m2 in 60 m probes). Pre-flight size estimate for the
re-fetch: 51.4 MB, 262 nodes, depth 12, 9.3 M points in nodes (ept_size.py, LOCAL-MEASURED before the fetch). The rejected window data stays in
raw/nat1/rejected_B_G2fail_2026-12-10 (about 23 MB LAZ plus about 0.1 MB rasters) and counts against the budget.
Other clarifications (no change of any bar or arm):
- Classes 7 and 18 (noise) are removed in truth.py (the PDAL range filter used in the fetch did not remove them).
- A 1 m cell with no point gets CHM 0 (1 cell in 100 000 in tile A).
- Tile A truth was computed before this amendment and is unchanged (hashes in the report).
